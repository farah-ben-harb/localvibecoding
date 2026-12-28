"""Restauration expérimentale dans un cluster neuf, sans connexion en écriture à la source."""
import os
import secrets
import sys
import tempfile
import time
from pathlib import Path

import psutil
import psycopg
from psycopg import sql

if __package__:
    from . import postgresql as pg
else:
    import postgresql as pg

PORT = 55432
USER = "restore_admin"
DATABASE = "recovery"


def counts(db):
    tables = db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'").fetchall()
    return {name: db.execute(sql.SQL("SELECT count(*) FROM public.{}").format(sql.Identifier(name))).fetchone()[0]
            for (name,) in tables}


def restore(folder, archive):
    password = secrets.token_hex(32)
    data = folder / "cluster"
    pg.initialize_cluster(password, data, USER)
    (data / "pg_hba.conf").write_text(
        f"host postgres,{DATABASE} {USER} 127.0.0.1/32 scram-sha-256\n", encoding="ascii")
    options = f"-h 127.0.0.1 -p {PORT} -c shared_buffers=32MB -c max_connections=8 -c log_statement=none"
    args = dict(host=pg.HOST, port=PORT, user=USER, password=password, connect_timeout=5, autocommit=True)
    try:
        pg.run("pg_ctl", "-D", data, "-l", folder / "recovery.log", "-w", "-t", "30", "-o", options, "start")
        with psycopg.connect(dbname="postgres", **args) as db:
            if db.execute("SELECT inet_server_port(), current_user").fetchone() != (PORT, USER):
                raise RuntimeError("Cible inattendue")
            db.execute("CREATE DATABASE recovery TEMPLATE template0")
        with psycopg.connect(dbname=DATABASE, **args) as db:
            if counts(db):
                raise RuntimeError("Cible non vide")
            started = time.monotonic()
            pg.run("pg_restore", "-h", pg.HOST, "-p", str(PORT), "-U", USER, "-d", DATABASE,
                   "--no-owner", "--no-privileges", "--single-transaction", "--exit-on-error", archive,
                   env=dict(os.environ, PGPASSWORD=password), timeout=90)
            elapsed = time.monotonic() - started
            result = counts(db)
            print("Restauration s", round(elapsed, 3), "tables", len(result), "migrations",
                  result["_prisma_migrations"], "clés", result["LiteLLM_VerificationToken"], flush=True)
            return result
    finally:
        if (data / "postmaster.pid").exists():
            pg.run("pg_ctl", "-D", data, "-m", "smart", "-w", "-t", "30", "stop")


def drill():
    if psutil.virtual_memory().available < 3072 * 1048576 or psutil.disk_usage(str(pg.BASE)).free < 5 * 1024**3:
        raise MemoryError
    if any(c.laddr.port in (PORT, 4000) and c.status == psutil.CONN_LISTEN for c in psutil.net_connections("tcp")):
        raise RuntimeError("Port occupé ou passerelle active")
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="lab-restore-", dir=pg.BASE) as tmp:
        folder = Path(tmp)
        archive = folder / "snapshot.dump"
        with pg.connect() as db:
            db.execute("BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY")
            source = counts(db)
            snap = db.execute("SELECT pg_export_snapshot()").fetchone()[0]
            pg.run("pg_dump", "-h", pg.HOST, "-p", "5432", "-U", pg.APP, "-Fc", "-f", archive,
                   "--snapshot", snap, "litellm", env=dict(os.environ, PGPASSWORD=pg.read("pg-app")), timeout=90)
            db.execute("ROLLBACK")
        print("Archive octets", archive.stat().st_size, flush=True)
        if source != restore(folder, archive):
            raise RuntimeError("Écarts de comptage")
        with pg.connect() as db:
            if counts(db) != source:
                raise RuntimeError("Source modifiée pendant l’exercice")
    print("Source et copie concordantes, durée totale s", round(time.monotonic() - started, 3))


if __name__ == "__main__":
    try:
        drill()
    except Exception as exc:
        sys.exit(type(exc).__name__)
