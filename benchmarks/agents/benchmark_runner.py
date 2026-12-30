"""Campagne Windows, un profil neuf et une clé temporaire par tentative."""
import argparse
import csv
import ctypes
import json
import statistics
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from benchmarks.agents.evaluator import HERE, TASKS, verdict
from scripts.agents import METRICS, execute, counters
from scripts.check_gateway import request
from scripts.diagnose_agents import MODEL, NATIVE, Monitor, exclusive_run, memory, temporary_key
from scripts.qualify_agents import response, setup
from scripts.vault import STATE

AGENTS = ("opencode", "claude-code")
TIMEOUT = 90
STEPS = 4
RESULTS = HERE / "results"


def schedule(pilot, rounds):
    if pilot:
        for index, pair in enumerate((AGENTS, AGENTS[::-1]), 1):
            for position, agent in enumerate(pair):
                yield index, "mcp", agent, "cold" if position == 0 else "warm"
        return
    for repetition in range(1, rounds + 1):
        for index, case in enumerate(TASKS):
            for agent in (AGENTS if (index + repetition) % 2 else AGENTS[::-1]):
                yield repetition, case, agent, "warm"


def model_state():
    status, data, _ = request("/api/ps", port=11434)
    if status != 200 or any(item["name"] != NATIVE for item in data["models"]):
        raise RuntimeError("État Ollama inattendu")
    return data["models"][0] if data["models"] else None


def unload():
    if model_state():
        subprocess.run(["ollama", "stop", NATIVE], check=True, capture_output=True, timeout=15)
        if model_state():
            raise RuntimeError("Modèle encore chargé")


def prepare_model(target, alias):
    if target == "cold":
        unload()
    if target == "warm" and not model_state():
        from scripts.vault import read
        if memory() < 3072:
            raise MemoryError
        with Monitor() as monitor:
            status, _, _ = request("/v1/chat/completions", read(alias), {
                "model": MODEL, "messages": [{"role": "user", "content": "OK /no_think"}],
                "max_tokens": 1, "temperature": 0, "stream": False})
        if monitor.critical or status != 200 or not model_state():
            raise RuntimeError("Préchauffage interrompu")
    if memory() < 2048:
        raise MemoryError
    return "warm" if model_state() else "cold"


def counts(calls, attempted):
    accepted = sum(c["ok"] for c in calls)
    denied = sum(c.get("denied", False) for c in calls)
    total = max(attempted, len(calls))
    corrections = sum(
        a.get("failures", 0) > 0 and b["tool"] == "edit_file" and b["ok"] and c.get("failures") == 0
        for a, b, c in zip(calls, calls[1:], calls[2:]))
    return {"tool_calls": total, "tool_ok": accepted, "tool_denied": denied,
            "tool_errors": total - accepted - denied, "corrections": corrections}


def attempt(agent, case, repetition, target, alias):
    work = STATE / "phase6" / uuid.uuid4().hex / "workspace"
    work.mkdir(parents=True)
    task = TASKS[case]
    if "sample" in task:
        (work / "sample.py").write_text(task["sample"], encoding="utf-8")
    args, env = setup(agent, alias, case, work, task=task, server=HERE / "fixture.py", steps=STEPS)
    thermal = prepare_model(target, alias)
    free = memory()
    if free < 2048 or thermal != target:
        raise MemoryError
    start = time.time()
    with Monitor() as monitor:
        result = execute(args, work, env, timeout=TIMEOUT)
    end = time.time()
    text, attempted = response(result.stdout)
    audit = work.parent / "calls.jsonl"
    calls = [json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []
    events = [r for r in map(json.loads, METRICS.read_text().splitlines()) if start <= r["time"] <= end]
    statuses = [r["status"] for r in events]
    iterations = statuses.count(200)
    for _ in range(25):
        accounted, inputs, outputs = counters(alias, start, end)
        if accounted >= iterations or monitor.critical:
            break
        time.sleep(1)
    model = model_state() or {}
    tools = counts(calls, attempted)
    stop = "RAM" if monitor.critical else result.stop
    success = bool(iterations and not stop and result.returncode == 0 and verdict(case, work, calls, text))
    return {"date": datetime.fromtimestamp(start, timezone.utc).isoformat(timespec="seconds"),
            "agent": agent, "case": case, "repetition": repetition, "thermal": thermal,
            "model": MODEL, "context": model.get("context_length"), "success": success,
            "first_pass": success and not (tools["tool_errors"] or tools["corrections"] or iterations < len(events)),
            "attempt_type": "initial" if repetition == 1 else "repeat",
            "retry_after_failure": False,
            "seconds": round(end - start, 3), "ttft": events[0].get("ttft") if events else None,
            "ttft_all": [r.get("ttft") for r in events], "system_chars": [r["system_chars"] for r in events],
            "http": statuses, "requests": len(events), "iterations": iterations, "accounted": accounted,
            "input": inputs if accounted else None, "output": outputs if accounted else None,
            **tools, "timeout": stop == "timeout", "stop": stop, "exit": result.returncode,
            "free": free, **monitor.metrics(), "cpu_mean": round(statistics.mean(monitor.cpu), 1) if monitor.cpu else None,
            "cpu_peak": max(monitor.cpu, default=None), "ports": result.ports}


def export(rows, folder):
    folder.mkdir(parents=True, exist_ok=True)
    json_file = folder / "results.json"
    csv_file = folder / "results.csv"
    json_pending = json_file.with_suffix(".json.tmp")
    csv_pending = csv_file.with_suffix(".csv.tmp")
    json_pending.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    with csv_pending.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys())
        writer.writeheader()
        for row in rows:
            writer.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in row.items()})
    csv_pending.replace(csv_file)
    json_pending.replace(json_file)


def remaining(plan, rows):
    """Reprendre uniquement un préfixe exact du plan, sans rejouer les essais."""
    completed = [(r["repetition"], r["case"], r["agent"], r["thermal"]) for r in rows]
    if not rows or completed != plan[:len(rows)] or any(
            r["model"] != MODEL or r["stop"] == "route interdite" for r in rows):
        raise ValueError("Série incompatible")
    return plan[len(rows):]


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--pilot", action="store_true")
    mode.add_argument("--rounds", type=int, choices=[1, 2, 3])
    parser.add_argument("--resume", action="store_true", help="Continuer la campagne interrompue")
    args = parser.parse_args()
    if args.resume and args.pilot:
        parser.error("La reprise est réservée à la campagne à chaud")
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError
    folder = RESULTS / ("pilot" if args.pilot else "campaign")
    if folder.exists() and not args.resume:
        folder = RESULTS / (folder.name + "-" + uuid.uuid4().hex[:8])
    print("Résultats", folder.name, flush=True)
    rows = []
    with exclusive_run():
        if model_state():
            raise RuntimeError("Démarrer avec Ollama sans modèle chargé")
        plan = list(schedule(args.pilot, args.rounds))
        if args.resume:
            rows = json.loads((folder / "results.json").read_text(encoding="utf-8"))
            plan = remaining(plan, rows)
            if not plan:
                raise ValueError("Campagne déjà terminée")
            print("Reprise après", len(rows), "essais", flush=True)
        else:
            folder.mkdir(parents=True, exist_ok=False)
        try:
            for repetition, case, agent, target in plan:
                if memory() < 2048:
                    raise MemoryError
                with temporary_key(agent, "phase6") as alias:
                    row = attempt(agent, case, repetition, target, alias)
                previous = [r for r in rows if r["agent"] == agent and r["case"] == case]
                row["retry_after_failure"] = bool(previous and not previous[-1]["success"])
                rows.append(row)
                export(rows, folder)
                print(agent, case, repetition, row["success"], row["seconds"], row["free_min"], flush=True)
                if row["stop"] in ("RAM", "route interdite") or memory() < 2048:
                    raise RuntimeError("Campagne suspendue")
        finally:
            unload()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(type(error).__name__, file=sys.stderr)
        sys.exit(1)
