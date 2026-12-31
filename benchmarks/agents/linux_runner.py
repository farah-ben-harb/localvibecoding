"""Machine 5 agent benchmark. Planning is offline unless --run is explicitly selected."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time

import psutil

from benchmarks.agents.benchmark_runner import STEPS, TIMEOUT, counts, export, schedule
from benchmarks.agents.evaluator import HERE, TASKS, verdict
from benchmarks.agents.linux_gateway import HOST, auth, client, relay, temporary_key
from benchmarks.agents.linux_metrics import MIB, RAM_MIN_MIB, Monitor
from scripts.qualify_agents import prepare_client, response


def options(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--rounds", type=int, choices=(1, 2, 3))
    mode.add_argument("--pilot-pair", type=int, choices=(1, 2))
    parser.add_argument("--run", action="store_true", help="Exécuter le plan sur une pile déjà réservée")
    parser.add_argument("--model", default="lab-gpu")
    parser.add_argument("--gateway-port", type=int, default=4000)
    parser.add_argument("--engine-port", type=int, default=8000)
    parser.add_argument("--relay-port", type=int, default=0, help="0 choisit un port local libre")
    parser.add_argument("--gpu", type=int, nargs="+", default=[0], help="Indices physiques réservés")
    parser.add_argument("--vram-limit", type=float, default=0.90)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--admin-fd", type=int, help="Descripteur d'un tube privé du provisionneur")
    args = parser.parse_args(argv)
    ports = [args.gateway_port, args.engine_port, args.relay_port]
    if any(not 1024 <= port <= 65535 for port in ports[:2]) or (args.relay_port and not 1024 <= args.relay_port <= 65535):
        parser.error("Ports de 1024 à 65535, ou 0 pour le relais uniquement")
    if len(set(ports)) != 3:
        parser.error("Les trois ports doivent être distincts")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}", args.model) or args.model.startswith(("sk-", "ghp_")):
        parser.error("Alias local invalide")
    if len(set(args.gpu)) != len(args.gpu) or min(args.gpu) < 0 or len(args.gpu) > 2:
        parser.error("Indices GPU distincts et positifs ou nuls requis")
    if not 0 < args.vram_limit <= 1:
        parser.error("Budget VRAM invalide")
    if args.run and (args.output is None or args.admin_fd is None or args.admin_fd < 3):
        parser.error("--run requiert --output et --admin-fd")
    return args


def plan(args):
    if args.pilot_pair:
        return [row for row in schedule(True, 1) if row[0] == args.pilot_pair]
    return list(schedule(False, args.rounds))


def read_admin(fd):
    if not stat.S_ISFIFO(os.fstat(fd).st_mode):
        raise PermissionError("Un tube privé est requis")
    with os.fdopen(fd, "rb") as stream:
        value = stream.readline(4098).rstrip(b"\r\n")
    if not value or len(value) > 4096 or any(char < 33 or char > 126 for char in value):
        raise PermissionError("Identité administrative invalide")
    return value.decode("ascii")


def check_isolation():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise PermissionError("Compte Linux sans privilèges requis")
    if set(psutil.net_if_addrs()) != {"lo"}:
        raise PermissionError("Espace réseau dédié avec boucle locale seule requis")


@contextmanager
def campaign_lock():
    import fcntl

    # The namespace has its own loopback interface. Do not follow a lock-file symlink.
    lock = os.open("/proc/self/ns/net", os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(lock)


def isolated_env(work):
    home = work.parent / "profile"
    home.mkdir(mode=0o700)
    env = {"HOME": str(home), "PATH": "/usr/bin:/bin", "TMPDIR": str(home), "LANG": "C.UTF-8",
           "CI": "1", "DO_NOT_TRACK": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_TERMINAL_PROMPT": "0", "HTTP_PROXY": "http://127.0.0.1:1",
           "HTTPS_PROXY": "http://127.0.0.1:1", "NO_PROXY": HOST}
    for name in ("config", "cache", "data", "state"):
        env["XDG_" + name.upper() + "_HOME"] = str(home / name)
    return env


def forbidden_route(process, port):
    try:
        children = process.children(recursive=True)
    except psutil.NoSuchProcess:
        return False
    for child in [process, *children]:
        try:
            for connection in child.net_connections(kind="inet"):
                if connection.raddr and (connection.raddr.ip, connection.raddr.port) != (HOST, port):
                    return True
                if connection.status == psutil.CONN_LISTEN and connection.laddr.ip != HOST:
                    return True
        except psutil.NoSuchProcess:
            continue
    return False


def execute(command, work, env, monitor, port, *, network=forbidden_route):
    """Own only the detached process group. Never print child output or inherit the parent environment."""
    start = time.monotonic()
    stop = None
    with subprocess.Popen(command, cwd=work, env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True) as child:
        try:
            agent = psutil.Process(child.pid)
            next_sample = start + 1
            while True:
                now = time.monotonic()
                if now >= start + TIMEOUT:
                    stop = "timeout"
                elif psutil.virtual_memory().available < RAM_MIN_MIB * MIB:
                    stop = "RAM"
                elif network(agent, port):
                    stop = "route interdite"
                elif now >= next_sample:
                    stop = monitor.sample()
                    next_sample = now + 1
                if stop:
                    break
                try:
                    output, _ = child.communicate(timeout=0.2)
                    return child.returncode, output, None
                except subprocess.TimeoutExpired as pending:
                    if len(pending.output or b"") > 4 * MIB:
                        stop = "sortie excessive"
                        break
                    continue
        finally:
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            child.wait(timeout=5)
        return child.returncode, b"", stop


def summarize_attempt(agent, case, repetition, thermal, model, work, events, output, code, stop, monitor, start):
    if len(output) > 4 * MIB:
        output, stop = b"", "sortie excessive"
    text, attempted = response(output)
    audit = work.parent / "calls.jsonl"
    calls = [json.loads(line) for line in audit.read_text(encoding="utf-8").splitlines()] if audit.exists() else []
    tools = counts(calls, attempted)
    statuses = [event["status"] for event in events]
    completed = [event for event in events if event["status"] == 200 and event["complete"]]
    if not stop and any(status in (401, 403) for status in statuses):
        stop = "route interdite"
    success = bool(completed and len(completed) == len(events) and not stop and code == 0
                   and verdict(case, work, calls, text))
    usage = [event for event in completed if event["input"] is not None and event["output"] is not None]
    tokens = {field: sum(event[field] for event in usage) if usage and len(usage) == len(completed)
              else None for field in ("input", "output")}
    return dict(date=datetime.now(timezone.utc).isoformat(timespec="seconds"), agent=agent, case=case,
                repetition=repetition, thermal=thermal, model=model, context=4096, success=success,
                first_pass=success and not (tools["tool_errors"] or tools["corrections"]),
                attempt_type="initial" if repetition == 1 else "repeat", retry_after_failure=False,
                seconds=round(time.monotonic() - start, 3), ttft=events[0]["ttft"] if events else None,
                ttft_all=[event["ttft"] for event in events],
                tool_ttft_all=[event["tool_ttft"] for event in events], http=statuses, requests=len(events),
                iterations=len(completed), accounted=len(usage), **tokens, **tools,
                timeout=stop == "timeout", stop=stop, exit=code, **monitor.report())


def attempt(args, api, engine, admin, executables, trial):
    repetition, case, agent, thermal = trial
    task = TASKS[case]
    monitor = Monitor(args.gpu, engine, args.vram_limit)
    if monitor.sample():
        raise RuntimeError("Ressources insuffisantes avant lancement")
    with tempfile.TemporaryDirectory(dir=args.output) as directory:
        work = Path(directory).resolve() / "workspace"
        work.mkdir(mode=0o700)
        if "sample" in task:
            (work / "sample.py").write_text(task["sample"], encoding="utf-8")
        with temporary_key(api, admin, args.model) as key:
            with relay(api, key, args.model, args.relay_port, agent, task["tools"]) as server:
                command, env = prepare_client(agent, case, work, isolated_env(work), server.client_key,
                                              task=task, server=HERE / "fixture.py", steps=STEPS,
                                              executable=executables[agent], model=args.model,
                                              endpoint=f"http://{HOST}:{server.server_port}")
                start = time.monotonic()
                code, output, stop = execute(command, work, env, monitor, server.server_port)
            if not stop:
                stop = monitor.sample()
            row = summarize_attempt(agent, case, repetition, thermal, args.model, work, server.events,
                                    output, code, stop, monitor, start)
            row.update(gateway_port=args.gateway_port, engine_port=args.engine_port, relay_port=server.server_port,
                       vram_limit=args.vram_limit)
            return row


def run(args, trials):
    check_isolation()
    executables = {"opencode": shutil.which("opencode"), "claude-code": shutil.which("claude")}
    if not all(executables.values()):
        raise RuntimeError("Clients CLI absents")
    admin = read_admin(args.admin_fd)
    if args.output.is_symlink() or args.output.exists() or args.output.resolve().is_relative_to(HERE / "results"):
        raise FileExistsError("Dossier de sortie déjà utilisé")
    with campaign_lock(), client(args.gateway_port) as api, client(args.engine_port) as engine:
        if api.get("/v1/models", timeout=5).status_code not in (401, 403):
            raise PermissionError("Passerelle non protégée")
        models = engine.get("/v1/models", timeout=5)
        if models.status_code != 200 or [m["id"] for m in models.json()["data"]] != [args.model]:
            raise RuntimeError("Moteur ou modèle inattendu")
        if models.json()["data"][0].get("max_model_len") != 4096:
            raise RuntimeError("Vérifier le contexte vLLM de 4096 tokens")
        args.output.mkdir(mode=0o700)
        if args.rounds:
            monitor = Monitor(args.gpu, engine, args.vram_limit)
            if monitor.sample():
                raise RuntimeError("Ressources insuffisantes avant préchauffage")
            with temporary_key(api, admin, args.model) as key:
                warmup = api.post("/v1/chat/completions", headers=auth(key),
                                  json={"model": args.model, "messages": [{"role": "user", "content": "OK /no_think"}],
                                        "temperature": 0, "max_tokens": 1, "stream": False})
                if warmup.status_code != 200 or monitor.sample():
                    raise RuntimeError("Préchauffage interrompu")
        rows = []
        for trial in trials:
            row = attempt(args, api, engine, admin, executables, trial)
            row["retry_after_failure"] = any(
                previous["agent"] == row["agent"] and previous["case"] == row["case"] and not previous["success"]
                for previous in rows
            )
            rows.append(row)
            export(rows, args.output)
            print(row["agent"], row["case"], row["success"], flush=True)
            if row["stop"] and row["stop"] != "timeout":
                raise RuntimeError("Campagne suspendue")


def main(argv=None):
    args = options(argv)
    trials = plan(args)
    if not args.run:
        print(json.dumps({"mode": "plan", "model": args.model, "gateway_port": args.gateway_port,
                          "engine_port": args.engine_port, "relay_port": args.relay_port,
                          "gpu": args.gpu, "trials": trials}, indent=2))
        return
    run(args, trials)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(type(exc).__name__, file=sys.stderr)
        sys.exit(1)
