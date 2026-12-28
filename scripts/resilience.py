"""Fault drills for a dedicated local lab. No production service or profile changes."""
import argparse
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
import psutil

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import postgresql as pg
from scripts.check_gateway import CHAT, TEST, request
from scripts.diagnose_agents import exclusive_run, memory
from scripts.load_iam import temporary
from scripts.vault import ROOT, STATE

HOST = "127.0.0.1"
OLLAMA = 11435
PROM = "http://127.0.0.1:9090"


def command(script):
    subprocess.run(["pwsh", "-NoProfile", "-File", ROOT / "scripts" / (script + ".ps1")],
                   check=True, timeout=180, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def timed(label, action):
    start = time.monotonic()
    action()
    print(label, round(time.monotonic() - start, 3), "s", flush=True)


def wait_for(predicate, timeout=120):
    start = time.monotonic()
    while time.monotonic() - start < timeout:
        if predicate():
            return round(time.monotonic() - start, 3)
        time.sleep(1)
    raise TimeoutError


def engine():
    pid = json.loads((STATE / "server.json").read_text())["pid"]
    children = psutil.Process(pid).children(recursive=True)
    return next((p.pid for p in children if p.name() == "query-engine-windows.exe"), None)


def status(path, key=None, body=None, port=4000):
    headers = {"Authorization": "Bearer " + key} if key else {}
    try:
        with httpx.Client(base_url=f"http://{HOST}:{port}", trust_env=False, timeout=15) as client:
            response = client.request("POST" if body else "GET", path, headers=headers, json=body)
            return response.status_code
    except httpx.TimeoutException:
        return "timeout"
    except httpx.HTTPError:
        return "offline"


def alert(service):
    with httpx.Client(base_url=PROM, trust_env=False, timeout=5) as client:
        records = client.get("/api/v1/alerts").raise_for_status().json()["data"]["alerts"]
        return next((a["state"] for a in records if a["labels"].get("service") == service
                     and a["labels"]["alertname"] == "LabServiceDown"), "inactive")


def gateway_restart(key):
    before = engine()
    timed("Arrêt LiteLLM", lambda: command("Stop-LiteLLM"))
    print("Proxy arrêté", status("/health/liveliness"), flush=True)
    timed("Démarrage LiteLLM", lambda: command("Start-LiteLLM"))
    access = status("/v1/models", key)
    current = engine()
    print("Clé après redémarrage", access, "Prisma renouvelé", before != current, flush=True)
    if access != 200 or current is None:
        raise RuntimeError("Reprise incomplète")


def database_outage(key):
    original = engine()
    if original is None:
        raise RuntimeError("Moteur Prisma absent")
    with pg.connect() as db:
        other = db.execute("SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() "
                           "AND pid<>pg_backend_pid() AND (usename<>%s OR state<>'idle')", (pg.APP,)).fetchone()[0]
        if other:
            raise RuntimeError("Autre activité PostgreSQL")
    start = time.monotonic()
    pg.run("pg_ctl", "-D", pg.DATA, "-m", "fast", "-w", "-t", "30", "stop")
    try:
        print("PostgreSQL arrêté", status("/health/liveliness"), "cache", status("/v1/models", key),
              "Prisma vivant", psutil.pid_exists(original), flush=True)
        print("Alerte PostgreSQL active après s", wait_for(lambda: alert("postgresql") == "firing"), flush=True)
    finally:
        timed("Démarrage PostgreSQL", pg.start)
    print("Indisponibilité totale s", round(time.monotonic() - start, 3), flush=True)
    pg.check()
    try:
        elapsed = wait_for(lambda: status("/v1/models", key) == 200 and engine() is not None, 30)
        print("Accès proxy rétabli après s", elapsed, "Prisma identique", engine() == original, flush=True)
    except TimeoutError:
        print("Récupération automatique non confirmée", flush=True)
        gateway_restart(key)
    print("Alerte résolue après s", wait_for(lambda: alert("postgresql") == "inactive"), flush=True)


def monitoring_restart():
    timed("Arrêt supervision", lambda: command("Stop-Monitoring"))
    print("Services arrêtés", status("/-/ready", port=9090), status("/api/health", port=3000), flush=True)
    timed("Démarrage supervision", lambda: command("Start-Monitoring"))
    start = time.monotonic()
    with httpx.Client(base_url=PROM, trust_env=False, timeout=5) as client:
        def healthy():
            groups = client.get("/api/v1/rules").raise_for_status().json()["data"]["groups"]
            rules = [rule for group in groups for rule in group["rules"]]
            return len(rules) == 6 and all(rule["health"] == "ok" for rule in rules)

        wait_for(healthy, 65)
    command("Test-Monitoring")
    print("Collecte et panneaux rétablis s", round(time.monotonic() - start, 3), flush=True)


def launch_ollama():
    if status("/api/version", port=OLLAMA) != "offline":
        raise RuntimeError("Port de secours occupé")
    env = dict(os.environ, OLLAMA_HOST=f"{HOST}:{OLLAMA}", OLLAMA_NO_CLOUD="1")
    proc = subprocess.Popen(["ollama", "serve"], env=env, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        wait_for(lambda: status("/api/version", port=OLLAMA) == 200, 15)
        if not any(c.laddr.port == OLLAMA and c.laddr.ip == HOST and c.status == psutil.CONN_LISTEN
                   for c in psutil.Process(proc.pid).net_connections()):
            raise RuntimeError("Serveur non associé au test")
        return proc
    except BaseException:
        stop_ollama(proc)
        raise


def stop_ollama(proc):
    if proc.poll() is None:
        try:
            proc.send_signal(signal.CTRL_BREAK_EVENT)
            proc.wait(timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            proc.terminate()
            proc.wait(timeout=5)


def isolated_proxy(config):
    if (STATE / "server.json").exists() or status("/health/liveliness") != "offline":
        raise RuntimeError("Passerelle active")
    code = "import gateway,sys;from pathlib import Path;gateway.CONFIG=Path(sys.argv[1]);gateway.serve()"
    return subprocess.Popen([sys.executable, "-E", "-s", "-c", code, str(config)], cwd=ROOT / "scripts",
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def stop_proxy(proc):
    marker = STATE / "server.json"
    if marker.is_file():
        data = json.loads(marker.read_text())
        owned = {proc.pid, *(p.pid for p in psutil.Process(proc.pid).children(recursive=True))}
        if data["pid"] not in owned or not data["stop"].startswith("stop-"):
            raise RuntimeError("Instance inattendue")
        (STATE / data["stop"]).touch()
        proc.wait(timeout=35)
    elif proc.poll() is None:
        proc.terminate()
        proc.wait(timeout=5)


def ollama_outage():
    if memory() < 4096:
        raise MemoryError
    with exclusive_run(), tempfile.TemporaryDirectory(dir=STATE, prefix="isolated-") as directory:
        if request("/api/ps", port=11434)[1]["models"]:
            raise RuntimeError("Décharger le modèle avant le test")
        config = Path(directory) / "litellm.yaml"
        source = (ROOT / "config/litellm.yaml").read_text(encoding="utf-8")
        config.write_text(source.replace(f"http://{HOST}:11434", f"http://{HOST}:{OLLAMA}"), encoding="utf-8")
        command("Stop-LiteLLM")
        proxy = backend = None
        try:
            backend = launch_ollama()
            proxy = isolated_proxy(config)
            wait_for(lambda: status("/health/liveliness") == 200, 120)
            with temporary(8, 8192) as key:
                if memory() < 3072:
                    raise MemoryError
                before = status(CHAT, key, TEST)
                print("Avant panne", before, flush=True)
                if before != 200:
                    raise RuntimeError("Référence indisponible")
                timed("Arrêt Ollama isolé", lambda: stop_ollama(backend))
                offline = status("/api/version", port=OLLAMA)
                failure = status(CHAT, key, TEST)
                normal = status("/api/version", port=11434)
                print("Backend absent", offline, "chat", failure, "instance habituelle", normal, flush=True)
                if offline != "offline" or normal != 200 or failure not in (500, 502, 503, 504, "timeout"):
                    raise RuntimeError("Panne non confirmée")
                start = time.monotonic()
                backend = launch_ollama()
                print("API Ollama rétablie s", round(time.monotonic() - start, 3), flush=True)
                if memory() < 3072:
                    raise MemoryError
                recovered = status(CHAT, key, TEST)
                print("Chat rétabli", recovered, "s", round(time.monotonic() - start, 3), flush=True)
                if recovered != 200:
                    raise RuntimeError("Chat indisponible")
        finally:
            if proxy:
                stop_proxy(proxy)
            if backend:
                stop_ollama(backend)
            command("Start-LiteLLM")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("case", choices=["gateway", "postgres", "monitoring", "ollama"])
    case = parser.parse_args().case
    if memory() < 3072:
        raise MemoryError
    if case == "ollama":
        ollama_outage()
    elif case == "monitoring":
        monitoring_restart()
    else:
        with exclusive_run(), temporary(8, 8192) as key:
            if case == "gateway":
                gateway_restart(key)
            else:
                database_outage(key)


if __name__ == "__main__":
    try:
        main()
    except (Exception, KeyboardInterrupt) as exc:
        sys.exit(type(exc).__name__)
