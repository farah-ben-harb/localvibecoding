"""Supervise only the three local children created for this invocation."""
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from pathlib import Path

import psutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.vault import ROOT, STATE, read

INSTALL = Path("D:/localvibecoding-lab/monitoring")
CONFIG = ROOT / "monitoring"
MARKER = STATE / "monitoring.json"
PORTS = (9090, 9108, 3000)


def launch(children, name, args, env):
    proc = subprocess.Popen(args, cwd=INSTALL, env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    children[name] = proc


def shutdown(children):
    for proc in reversed(children.values()):
        if proc.poll() is None:
            try:
                proc.send_signal(signal.CTRL_BREAK_EVENT)
            except OSError:
                pass
    for proc in reversed(children.values()):
        try:
            proc.wait(timeout=12)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=5)


def supervise():
    if psutil.virtual_memory().available < 2 * 1024**3:
        raise MemoryError
    if any(c.status == psutil.CONN_LISTEN and c.laddr.port in PORTS for c in psutil.net_connections("tcp")):
        raise RuntimeError("Port occupé")
    STATE.mkdir(exist_ok=True)
    stop = STATE / ("stop-monitoring-" + uuid.uuid4().hex)
    children = {}
    env = {key: os.environ[key] for key in ("SystemRoot", "PATH", "TEMP", "TMP", "USERPROFILE", "APPDATA",
                                            "LOCALAPPDATA", "PROGRAMDATA", "ProgramFiles", "ProgramFiles(x86)",
                                            "ProgramW6432", "CommonProgramFiles") if key in os.environ}
    env.update(GOMAXPROCS="2", GOMEMLIMIT="192MiB", NO_PROXY="127.0.0.1,localhost")
    with MARKER.open("x", encoding="utf-8") as file:
        json.dump({"pid": os.getpid(), "stop": stop.name}, file)
    try:
        launch(children, "prometheus", [
            INSTALL / "prometheus/prometheus.exe",
            "--config.file=" + str(CONFIG / "prometheus/prometheus.yml"),
            "--storage.tsdb.path=" + str(INSTALL / "tsdb"),
            "--web.listen-address=127.0.0.1:9090", "--query.max-concurrency=2",
            "--query.max-samples=1000000", "--log.level=warn"
        ], env)
        launch(children, "exporter", [sys.executable, "-I", "-B", CONFIG / "exporter.py"], env)
        grafana = CONFIG / "grafana"
        data = INSTALL / "grafana-data"
        data.mkdir(exist_ok=True)
        if (data / "grafana.db").exists() and not (STATE / "grafana-admin.secret").exists():
            raise RuntimeError("Identifiants Grafana manquants")
        launch(children, "grafana", [
            INSTALL / "grafana/bin/grafana.exe", "server", "--homepath", INSTALL / "grafana",
            "--config", grafana / "grafana.ini"
        ], dict(env, GOMEMLIMIT="384MiB", GF_PATHS_DATA=str(data), GF_PATHS_LOGS=str(data / "logs"),
                GF_PATHS_PLUGINS=str(data / "plugins"), GF_PATHS_PROVISIONING=str(grafana / "provisioning"),
                LAB_DASHBOARDS=str(grafana / "dashboards"),
                GF_SECURITY_ADMIN_PASSWORD=read("grafana-admin", create=True),
                GF_SECURITY_SECRET_KEY=read("grafana-secret", create=True)))
        while not stop.exists():
            for name, child in children.items():
                if child.poll() is not None:
                    raise RuntimeError(name)
            time.sleep(0.5)
    finally:
        shutdown(children)
        stop.unlink(missing_ok=True)
        MARKER.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        supervise()
    except Exception as exc:
        sys.exit(type(exc).__name__)
