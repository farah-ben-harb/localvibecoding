"""Opérations hors ligne sur des bases dédiées. Les sauvegardes demeurent sur un volume privé."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
from pathlib import Path

import psycopg
from psycopg import sql

from scripts import portal_runtime
from scripts.ubuntu import DATA, PG, SITE, command, profile
from scripts.ubuntu_service import credential, database, secret

PG_ROOT = DATA / "pg/data"
SOCKET = "/run/lv-pg"
ADMIN = "lvpg"


def init_pg():
    if PG_ROOT.exists():
        raise ValueError("Cluster existant")
    command(
        [
            str(PG / "initdb"),
            "-D",
            str(PG_ROOT),
            "--auth-local=peer",
            "--auth-host=scram-sha-256",
            "--encoding=UTF8",
            "--locale=C.UTF-8",
            "--username",
            ADMIN,
        ]
    )
    (PG_ROOT / "pg_hba.conf").write_text(
        "local postgres lvpg peer\nhost portal portal_app 127.0.0.1/32 scram-sha-256\n",
        encoding="utf-8",
    )
    with (PG_ROOT / "postgresql.conf").open("a", encoding="utf-8") as conf:
        conf.write(f"""
listen_addresses = '127.0.0.1'
port = 55433
unix_socket_directories = '{SOCKET}'
unix_socket_permissions = 0700
password_encryption = 'scram-sha-256'
log_statement = 'none'
log_min_error_statement = 'panic'
log_parameter_max_length = 0
log_parameter_max_length_on_error = 0
""")


def create_pg():
    with psycopg.connect(
        host=SOCKET, port=55433, user=ADMIN, dbname="postgres", autocommit=True
    ) as db:
        encrypted = db.pgconn.encrypt_password(
            secret("database").encode(), b"portal_app", b"scram-sha-256"
        )
        db.execute(
            sql.SQL(
                "CREATE ROLE portal_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE PASSWORD {}"
            ).format(sql.Literal(encrypted.decode()))
        )
        db.execute("CREATE DATABASE portal OWNER portal_app")
        db.execute("REVOKE ALL ON DATABASE portal FROM PUBLIC")


def migrate():
    cache = Path(sys.prefix) / "prisma"
    schema = (
        Path(sys.prefix)
        / "lib/python3.12/site-packages/litellm_proxy_extras/schema.prisma"
    )
    env = {
        "HOME": str(DATA / "worker"),
        "PATH": "/usr/bin:/bin",
        "DATABASE_URL": database(),
        "CHECKPOINT_DISABLE": "1",
        "PRISMA_CLI_QUERY_ENGINE_TYPE": "binary",
        "PRISMA_QUERY_ENGINE_BINARY": str(
            cache / "node_modules/prisma/query-engine-debian-openssl-3.0.x"
        ),
    }
    command(
        [
            "/usr/bin/node",
            str(cache / "node_modules/prisma/build/index.js"),
            "migrate",
            "deploy",
            "--schema",
            str(schema),
        ],
        env=env,
        timeout=240,
    )


def admit(*, expected=None):
    """Autorisation explicite, uniquement après contrôle du journal et des compteurs."""
    marker = secret("marker")
    with portal_runtime.connection(
        credential("redis-ca.crt"), secret("redis-password")
    ) as client:
        authorize(client, marker, DATA / "redis/initialized", expected=expected)


def authorize(client, marker, initialized, *, expected):
    info = client.info("persistence")
    if (
        info["aof_enabled"] != 1
        or info["aof_last_write_status"] != "ok"
        or client.info("memory")["maxmemory_policy"] != "noeviction"
    ):
        raise ValueError("Redis non conforme")
    with client.pipeline() as transaction:
        transaction.watch(portal_runtime.MARKER, portal_runtime.READY)
        run_id = client.info("server")["run_id"]
        if expected is None:
            if client.dbsize():
                raise ValueError("Base Redis occupée")
            initialized.touch(exist_ok=False)
        elif (
            expected < 2
            or not initialized.is_file()
            or client.dbsize() != expected
            or client.get(portal_runtime.MARKER) != marker.encode()
            or not client.get(portal_runtime.READY)
            or client.info("errorstats").get("errorstat_NOPERM")
        ):
            raise ValueError("Relecture à vérifier")
        transaction.multi()
        if expected is None:
            transaction.set(portal_runtime.MARKER, marker)
        transaction.set(portal_runtime.READY, run_id)
        transaction.execute()
    if not portal_runtime.probe(client, marker):
        raise ValueError("Coordination inactive")


def pg_archive(
    binary, password, path, *, restore=False, db="portal", user="portal_app"
):
    env = {"PGPASSWORD": password, "PGCONNECT_TIMEOUT": "5", "PATH": "/usr/bin:/bin"}
    args = [
        "-h",
        "127.0.0.1",
        "-p",
        "55433",
        "-U",
        user,
        "--no-password",
        "--no-owner",
        "--no-privileges",
    ]
    if restore:
        command(
            [
                str(binary / "pg_restore"),
                *args,
                "--single-transaction",
                "--exit-on-error",
                "-d",
                db,
                str(path),
            ],
            env=env,
            timeout=300,
        )
    else:
        if path.exists():
            raise ValueError("Archive existante")
        command(
            [str(binary / "pg_dump"), *args, "--format=custom", "-f", str(path), db],
            env=env,
            timeout=300,
        )


def copy_aof(source, destination):
    if (
        source.is_symlink()
        or not (source / "appendonly.aof.manifest").is_file()
        or any(item.is_symlink() or not item.is_file() for item in source.iterdir())
    ):
        raise ValueError("Journal AOF invalide")
    shutil.copytree(source, destination)


def checksums(root):
    hashes = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Lien interdit")
        if path.is_file() and path != root / "manifest.json":
            with path.open("rb") as stream:
                hashes[str(path.relative_to(root))] = hashlib.file_digest(
                    stream, "sha256"
                ).hexdigest()
    return hashes


def snapshot(root, db, aof, password, *, database_name="portal", user="portal_app"):
    root.mkdir(mode=0o700)
    pg_archive(PG, password, root / "postgres.dump", db=database_name, user=user)
    copy_aof(aof, root / "aof")
    with (
        sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as source,
        sqlite3.connect(root / "portal.sqlite") as dest,
    ):
        source.backup(dest)
        if dest.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Base portail corrompue")
    (root / "manifest.json").write_text(json.dumps(checksums(root)), encoding="utf-8")


def restore(root, db, aof, password, *, database_name="portal", user="portal_app"):
    if (
        db.exists()
        or aof.exists()
        or json.loads((root / "manifest.json").read_text()) != checksums(root)
    ):
        raise ValueError("Destination occupée ou archive incomplète")
    pg_archive(
        PG, password, root / "postgres.dump", restore=True, db=database_name, user=user
    )
    copy_aof(root / "aof", aof)
    shutil.copyfile(root / "portal.sqlite", db)


def health():
    import ssl

    from monitoring.portal_metrics import coordination_status, service_probes

    cfg = profile(SITE / "profile.json")
    probes = service_probes(
        "https://" + cfg["portal"],
        "https://" + cfg["agents"],
        ssl.create_default_context(cafile=str(credential("public-ca.crt"))),
        secret("channel"),
    )
    with portal_runtime.connection(
        credential("redis-ca.crt"), secret("redis-password")
    ) as client:
        state = coordination_status(client, secret("marker"))
    return all(probe() for probe in probes.values()) and all(
        state.get(key) for key in ("aof", "coordination")
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action",
        choices=[
            "init-pg",
            "create-pg",
            "migrate",
            "first-admission",
            "resume",
            "backup",
            "restore",
            "health",
        ],
    )
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--expected-entries", type=int)
    args = parser.parse_args()
    if sys.platform != "linux" or not os.getenv("CREDENTIALS_DIRECTORY"):
        raise ValueError("Contexte protégé requis")
    if args.action in ("first-admission", "resume"):
        if (args.action == "resume") != (args.expected_entries is not None):
            raise ValueError(
                "Nombre de références vérifiées requis pour la reprise"
            )
        if any(
            subprocess_status(unit) != "inactive"
            for unit in ("worker", "agents", "nginx")
        ):
            raise ValueError("Admission en maintenance uniquement")
        admit(expected=args.expected_entries)
    elif args.action == "health":
        if not health():
            raise ValueError("Contrôle de santé")
    elif args.action in ("backup", "restore"):
        if (
            not args.archive
            or not args.archive.is_absolute()
            or args.archive.is_symlink()
        ):
            raise ValueError("Archive privée requise")
        for unit in ("redis", "portal", "worker", "agents", "admin", "nginx"):
            status = subprocess_status(unit)
            if status != "inactive":
                raise ValueError("Arrêt préalable requis")
        operation = snapshot if args.action == "backup" else restore
        operation(
            args.archive,
            DATA / "portal/portal.sqlite",
            DATA / "redis/appendonlydir",
            secret("database"),
        )
    else:
        {
            "init-pg": init_pg,
            "create-pg": create_pg,
            "migrate": migrate,
        }[args.action]()


def subprocess_status(unit):
    import subprocess

    return (
        subprocess.check_output(
            [
                "/usr/bin/systemctl",
                "show",
                "-p",
                "ActiveState",
                "--value",
                f"lv-{unit}.service",
            ],
            timeout=5,
            stderr=subprocess.DEVNULL,
        )
        .decode()
        .strip()
    )


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except Exception:  # noqa: BLE001 - expurger les diagnostics des clients de bases de données
        raise SystemExit(
            "Opération interrompue. Vérifier les prérequis et les permissions."
        ) from None
