"""Cycle de vie du cluster utilisateur et migrations officielles LiteLLM."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
import threading
from datetime import datetime

import psycopg
from psycopg import sql
if __package__:
    from .vault import STATE, database_url, read
else:
    from vault import STATE, database_url, read

BASE = Path(r"D:\localvibecoding-lab")
BIN = BASE / "pgsql" / "bin"
DATA = BASE / "data"
BACKUPS = BASE / "backups"
ADMIN = "lab_admin"
APP = "litellm_app"
HOST = "127.0.0.1"
HBA = """host postgres lab_admin 127.0.0.1/32 scram-sha-256
host litellm litellm_app 127.0.0.1/32 scram-sha-256
"""


def run(command, *args, **kwargs):
    return subprocess.run([str(BIN / (command + ".exe")), *args], check=True,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **kwargs)


def start():
    if (DATA / "pg_hba.conf").read_text().replace("\r\n", "\n") != HBA:
        raise ValueError("Politique HBA inattendue")
    run("pg_ctl", "-D", DATA, "-l", BASE / "postgres.log", "-w", "-t", "45",
        "-o", "-h 127.0.0.1 -p 5432", "start")


def stop():
    run("pg_ctl", "-D", DATA, "-m", "smart", "-w", "-t", "45", "stop")


def connect(admin=False):
    return psycopg.connect(host=HOST, port=5432, dbname="postgres" if admin else "litellm",
                           user=ADMIN if admin else APP, password=read("pg-admin" if admin else "pg-app"),
                           connect_timeout=5, autocommit=True)


def initialize_cluster(password, data=DATA, admin=ADMIN):
    import secrets
    import win32file
    import win32pipe

    name = r"\\.\pipe\lab-init-" + secrets.token_hex(16)
    pipe = win32pipe.CreateNamedPipe(name, win32pipe.PIPE_ACCESS_OUTBOUND,
                                     win32pipe.PIPE_TYPE_BYTE | 8,
                                     1, 256, 256, 0, None)
    try:
        with subprocess.Popen([str(BIN / "initdb.exe"), "-D", data, "-U", admin,
                               "--auth=scram-sha-256", "--pwfile=" + name, "--encoding=UTF8",
                               "--locale=C", "--data-checksums"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as process:
            timer = threading.Timer(90, process.kill)
            timer.start()
            try:
                try:
                    win32pipe.ConnectNamedPipe(pipe, None)
                except OSError as error:
                    if error.winerror != 535:
                        raise
                win32file.WriteFile(pipe, (password + "\n").encode())
                win32file.FlushFileBuffers(pipe)
                win32file.CloseHandle(pipe)
                pipe = None
                if process.wait(timeout=90):
                    raise RuntimeError("Échec initdb")
            finally:
                timer.cancel()
    finally:
        if pipe is not None:
            win32file.CloseHandle(pipe)


def init():
    if DATA.exists():
        raise FileExistsError("Cluster existant")
    password = read("pg-admin", create=True)
    initialize_cluster(password)
    (DATA / "pg_hba.conf").write_text(HBA, encoding="ascii")
    with (DATA / "postgresql.conf").open("a", encoding="ascii") as config:
        config.write("""
listen_addresses = '127.0.0.1'
port = 5432
password_encryption = 'scram-sha-256'
shared_buffers = '128MB'
max_connections = 30
log_statement = 'none'
log_min_error_statement = 'panic'
log_parameter_max_length = 0
log_parameter_max_length_on_error = 0
""")
    start()
    with connect(admin=True) as db:
        db.execute(sql.SQL("CREATE ROLE litellm_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                           "NOREPLICATION NOBYPASSRLS PASSWORD {}").format(sql.Literal(read("pg-app", create=True))))
        db.execute("CREATE DATABASE litellm OWNER litellm_app")
    with connect() as db:
        db.execute("REVOKE ALL ON DATABASE litellm FROM PUBLIC")
        db.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")


def prisma_environment():
    return dict(os.environ, DATABASE_URL=database_url(), PRISMA_BINARY_CACHE_DIR=str(STATE / "prisma"),
               npm_config_cache=str(STATE / "npm"), PRISMA_HIDE_UPDATE_MESSAGE="1",
               PATH=str(Path(sys.executable).parent) + os.pathsep + os.environ["PATH"])


def generate():
    schema = Path(sys.prefix) / "Lib/site-packages/litellm_proxy_extras/schema.prisma"
    subprocess.run([sys.executable, "-m", "prisma", "generate", "--schema", str(schema)],
                   env=prisma_environment(), check=True, timeout=600,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def migrate():
    generate()
    subprocess.run([sys.executable, "-m", "litellm.proxy.proxy_cli", "--skip_server_startup"],
                   env=prisma_environment(), check=True, timeout=600,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    check()


def check():
    with connect() as db:
        row = db.execute("SELECT current_user, current_database(), host(inet_server_addr()), "
                         "inet_server_port(), current_setting('password_encryption'), "
                         "rolsuper, rolcreatedb, rolcreaterole, rolreplication, rolbypassrls "
                         "FROM pg_roles WHERE rolname=current_user").fetchone()
        if row != (APP, "litellm", HOST, 5432, "scram-sha-256", False, False, False, False, False):
            raise RuntimeError("Configuration inattendue")
        count, pending = db.execute('SELECT count(*), count(*) FILTER (WHERE finished_at IS NULL '
                                    'AND rolled_back_at IS NULL) FROM _prisma_migrations').fetchone()
        expected = Path(sys.prefix) / "Lib/site-packages/litellm_proxy_extras/migrations"
        if count != len(list(expected.glob("*/migration.sql"))) or pending:
            raise RuntimeError("Migrations incomplètes")
        print("PostgreSQL", db.info.server_version, "SCRAM, compte limité, migrations", count)


def backup():
    BACKUPS.mkdir(exist_ok=True)
    path = BACKUPS / datetime.now().strftime("litellm-%Y%m%d-%H%M%S.dump")
    env = dict(os.environ, PGPASSWORD=read("pg-app"))
    run("pg_dump", "-h", HOST, "-p", "5432", "-U", APP, "-Fc", "-f", path, "litellm", env=env)
    run("pg_restore", "--list", path)
    print(path.name)


def restore(name):
    path = BACKUPS / name
    if path.parent != BACKUPS or not path.is_file() or path.suffix != ".dump":
        raise ValueError("Archive invalide")
    with connect() as db:
        if db.execute("SELECT count(*) FROM pg_tables WHERE schemaname='public'").fetchone()[0]:
            raise RuntimeError("La restauration exige une base vide")
    env = dict(os.environ, PGPASSWORD=read("pg-app"))
    run("pg_restore", "-h", HOST, "-p", "5432", "-U", APP, "-d", "litellm",
        "--no-owner", "--single-transaction", "--exit-on-error", path, env=env)
    check()


def usage():
    with connect() as db:
        rows = db.execute("""SELECT metadata->>'user_api_key_alias', count(*), sum(total_tokens)
                             FROM "LiteLLM_SpendLogs" GROUP BY 1""").fetchall()
        for alias, calls, tokens in rows:
            if alias and alias.split("-")[0] in ("opencode", "claude"):
                print(alias, calls, "appels", tokens, "tokens")


if __name__ == "__main__":
    actions = dict(init=init, start=start, stop=stop, generate=generate, migrate=migrate,
                   check=check, backup=backup, usage=usage)
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=[*actions, "restore"])
    parser.add_argument("archive", nargs="?")
    args = parser.parse_args()
    try:
        if args.action == "restore":
            restore(args.archive)
        else:
            actions[args.action]()
        print(args.action, "OK")
    except Exception as error:
        print(args.action, type(error).__name__, getattr(error, "sqlstate", ""), file=sys.stderr)
        sys.exit(1)
