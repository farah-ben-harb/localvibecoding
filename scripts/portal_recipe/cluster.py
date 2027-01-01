"""Réservation des ressources et cluster temporaire pour la phase 11 bis."""

import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[2]
WINDOWS = sys.platform == "win32"
BIN = Path(
    "D:/localvibecoding-lab/pgsql/bin" if WINDOWS else "/usr/lib/postgresql/16/bin"
)
PG_CTL = BIN / ("pg_ctl.exe" if WINDOWS else "pg_ctl")
SCRIPTS = ROOT / (".venv312/Scripts" if WINDOWS else ".venv312/bin")
PACKAGES = ROOT / (
    ".venv312/Lib/site-packages" if WINDOWS else ".venv312/lib/python3.12/site-packages"
)
CACHE = ROOT / "artifacts/prisma"
PORTS = (55433, 4101, 4102, 4103, 4104, 8766, 11436, 46379)
MINIMUM = 4 * 1024**3


class Abort(Exception):
    """Le texte est limité à un identifiant d'étape sans données utilisateur."""


class Guard:
    def __init__(self):
        self.low = threading.Event()
        self.finished = threading.Event()
        self.minimum = psutil.virtual_memory().available
        self.check()
        self.thread = threading.Thread(target=self.monitor, daemon=True)
        self.thread.start()

    def monitor(self):
        while not self.finished.wait(0.25):
            free = psutil.virtual_memory().available
            self.minimum = min(self.minimum, free)
            if free < MINIMUM:
                self.low.set()
                return

    def check(self):
        free = psutil.virtual_memory().available
        self.minimum = min(self.minimum, free)
        if self.low.is_set() or free < MINIMUM:
            self.low.set()
            raise Abort("RAM")
        return free

    def close(self):
        self.finished.set()
        self.thread.join(1)


def listeners(*, ollama=False, edge=False):
    ports = (*PORTS, 11434) if ollama else PORTS
    if edge:
        ports = (*ports, 443)
    return [
        (c.laddr.ip, c.laddr.port, c.pid)
        for c in psutil.net_connections(kind="tcp")
        if c.status == psutil.CONN_LISTEN and c.laddr.port in ports
    ]


def check_ports():
    if listeners():
        raise Abort("ports occupés")


def environment(root):
    if WINDOWS:
        paths = (
            SCRIPTS,
            Path("C:/Program Files/nodejs"),
            Path(os.environ["SystemRoot"]) / "System32",
        )
        engine = "query-engine-windows.exe"
    else:
        paths = (
            SCRIPTS,
            Path(shutil.which("node")).parent,
            Path("/usr/bin"),
            Path("/bin"),
        )
        engine = "query-engine-debian-openssl-3.0.x"
    env = {
        k: os.environ[k]
        for k in ("SystemRoot", "WINDIR", "COMSPEC", "PATHEXT", "SYSTEMDRIVE")
        if k in os.environ
    }
    env.update(
        {
            "PATH": os.pathsep.join(map(str, paths)),
            "HOME": str(root),
            "TMPDIR": str(root),
            "LANG": "C.UTF-8",
            "TEMP": str(root),
            "TMP": str(root),
            "APPDATA": str(root),
            "LOCALAPPDATA": str(root),
            "USERPROFILE": str(root),
            "PYTHONUTF8": "1",
            "PYTHONNOUSERSITE": "1",
            "PRISMA_BINARY_CACHE_DIR": str(CACHE),
            "PRISMA_HIDE_UPDATE_MESSAGE": "1",
            "PRISMA_QUERY_ENGINE_BINARY": str(CACHE / "node_modules/prisma" / engine),
            "PRISMA_HEALTH_WATCHDOG_ENABLED": "false",
            "PRISMA_CLIENT_ENGINE_TYPE": "binary",
            "PRISMA_CLI_QUERY_ENGINE_TYPE": "binary",
            "CHECKPOINT_DISABLE": "1",
            "npm_config_cache": str(ROOT / "artifacts/npm"),
            "npm_config_offline": "true",
            "PRISMA_GENERATE_SKIP_AUTOINSTALL": "true",
            "HF_HUB_OFFLINE": "1",
            "LITELLM_LOCAL_MODEL_COST_MAP": "true",
            "LITELLM_TELEMETRY": "False",
            "NO_PROXY": "127.0.0.1,localhost",
            "HTTP_PROXY": "http://127.0.0.1:1",
            "HTTPS_PROXY": "http://127.0.0.1:1",
            "DO_NOT_TRACK": "1",
        }
    )
    return env


def run_command(args, env, guard, step, timeout=90):
    guard.check()
    with subprocess.Popen(
        args,
        cwd=env["TEMP"],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
    ) as child:
        deadline = time.monotonic() + timeout
        while child.poll() is None:
            if guard.low.wait(0.2) or time.monotonic() > deadline:
                child.kill()
                raise Abort(step)
        if child.returncode:
            raise Abort(step)
    guard.check()


def initialize(data, env, guard, password):
    if not WINDOWS:
        guard.check()
        subprocess.run(
            [
                str(BIN / "initdb"),
                "-D",
                str(data),
                "-U",
                "trial_admin",
                "--auth=scram-sha-256",
                "--pwfile=/dev/stdin",
                "--encoding=UTF8",
                "--locale=C",
                "--data-checksums",
            ],
            input=(password + "\n").encode(),
            env=env,
            cwd=data.parent,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=45,
        )
        guard.check()
        return
    import win32file
    import win32pipe

    guard.check()
    name = r"\\.\pipe\portal-init-" + secrets.token_hex(16)
    pipe = win32pipe.CreateNamedPipe(
        name,
        win32pipe.PIPE_ACCESS_OUTBOUND,
        win32pipe.PIPE_TYPE_BYTE | 8,
        1,
        256,
        256,
        0,
        None,
    )
    try:
        args = [
            str(BIN / "initdb.exe"),
            "-D",
            str(data),
            "-U",
            "trial_admin",
            "--auth=scram-sha-256",
            "--pwfile=" + name,
            "--encoding=UTF8",
            "--locale=C",
            "--data-checksums",
        ]
        with subprocess.Popen(
            args,
            cwd=env["TEMP"],
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            stdin=subprocess.DEVNULL,
        ) as child:
            timer = threading.Timer(45, child.kill)
            timer.start()
            try:
                try:
                    win32pipe.ConnectNamedPipe(pipe, None)
                except OSError as exc:
                    if exc.winerror != 535:
                        raise
                win32file.WriteFile(pipe, (password + "\n").encode())
                win32file.FlushFileBuffers(pipe)
                win32file.CloseHandle(pipe)
                pipe = None
                deadline = time.monotonic() + 45
                while child.poll() is None:
                    if guard.low.wait(0.2) or time.monotonic() > deadline:
                        child.kill()
                        raise Abort("initdb")
                if child.returncode:
                    raise Abort("initdb")
            finally:
                timer.cancel()
    finally:
        if pipe is not None:
            win32file.CloseHandle(pipe)
    guard.check()


class Cluster:
    def __init__(self, root, guard):
        self.env = environment(root)
        self.guard = guard
        self.data = root / "pgdata"
        self.log = root / "postgres.log"
        self.admin = secrets.token_urlsafe(34)
        self.password = secrets.token_urlsafe(34)
        self.env["DATABASE_URL"] = (
            f"postgresql://trial_app:{self.password}@127.0.0.1:55433/portal_trial?connection_limit=3"
        )
        self.started = False

    def setup(self, *, recovery=False):
        initialize(self.data, self.env, self.guard, self.admin)
        restore = "host portal_restore trial_app 127.0.0.1/32 scram-sha-256\n" if recovery else ""
        (self.data / "pg_hba.conf").write_text(
            "host postgres trial_admin 127.0.0.1/32 scram-sha-256\n"
            "host portal_trial trial_app 127.0.0.1/32 scram-sha-256\n" + restore,
            encoding="ascii",
        )
        with (self.data / "postgresql.conf").open("a", encoding="ascii") as config:
            config.write("""
listen_addresses = '127.0.0.1'
port = 55433
password_encryption = 'scram-sha-256'
shared_buffers = '32MB'
max_connections = 12
log_statement = 'none'
log_min_error_statement = 'panic'
log_parameter_max_length = 0
log_parameter_max_length_on_error = 0
""")
        if not WINDOWS:
            with (self.data / "postgresql.conf").open("a", encoding="ascii") as config:
                config.write("unix_socket_directories = ''\n")
        self.start()
        self.create_database()

    def start(self):
        if any(port == 55433 for _, port, _ in listeners()):
            raise Abort("port PostgreSQL occupé")
        self.started = True
        run_command(
            [
                str(PG_CTL),
                "-D",
                str(self.data),
                "-l",
                str(self.log),
                "-w",
                "-t",
                "30",
                "start",
            ],
            self.env,
            self.guard,
            "pg_ctl start",
        )

    def connect(self, admin=False, *, restored=False):
        import psycopg

        self.guard.check()
        return psycopg.connect(
            host="127.0.0.1",
            port=55433,
            dbname="postgres" if admin else "portal_restore" if restored else "portal_trial",
            user="trial_admin" if admin else "trial_app",
            password=self.admin if admin else self.password,
            connect_timeout=3,
            autocommit=True,
        )

    def create_database(self):
        from psycopg import sql

        with self.connect(admin=True) as db:
            directory = Path(
                db.execute("SELECT current_setting('data_directory')").fetchone()[0]
            )
            if not directory.samefile(self.data):
                raise Abort("cluster inattendu")
            db.execute(
                sql.SQL(
                    "CREATE ROLE trial_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                    "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                ).format(sql.Literal(self.password))
            )
            db.execute("CREATE DATABASE portal_trial OWNER trial_app")
        with self.connect() as db:
            db.execute("REVOKE ALL ON DATABASE portal_trial FROM PUBLIC")
            db.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")

    def migrate(self):
        run_command(
            [
                str(Path("C:/Program Files/nodejs/node.exe"))
                if WINDOWS
                else shutil.which("node"),
                str(CACHE / "node_modules/prisma/build/index.js"),
                "migrate",
                "deploy",
                "--schema",
                str(PACKAGES / "litellm_proxy_extras/schema.prisma"),
            ],
            self.env,
            self.guard,
            "migration",
            timeout=240,
        )
        with self.connect() as db:
            count, pending = db.execute(
                "SELECT count(*), count(*) FILTER (WHERE finished_at IS NULL AND rolled_back_at IS NULL) "
                "FROM _prisma_migrations"
            ).fetchone()
            expected = len(
                list(
                    (PACKAGES / "litellm_proxy_extras/migrations").glob(
                        "*/migration.sql"
                    )
                )
            )
            if count != expected or pending:
                raise Abort("registre de migrations incomplet")
        return count

    def stop(self):
        if not self.started or not (self.data / "postmaster.pid").exists():
            return
        pid = int((self.data / "postmaster.pid").read_text().splitlines()[0])
        if not any(
            port == 55433 and proc == pid and ip == "127.0.0.1"
            for ip, port, proc in listeners()
        ):
            raise Abort("identité PostgreSQL à vérifier")
        subprocess.run(
            [
                str(PG_CTL),
                "-D",
                str(self.data),
                "-w",
                "-t",
                "30",
                "-m",
                "fast",
                "stop",
            ],
            cwd=self.data.parent,
            env=self.env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=True,
            timeout=35,
        )
        self.started = False
