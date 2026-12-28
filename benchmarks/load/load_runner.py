"""Client OpenAI compatible, borné à la boucle locale. Exports sans contenu ni identifiants."""
import argparse
import asyncio
import csv
import json
import math
import os
import statistics
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

import httpx
import psutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))

from scripts.agent_protocol import CHAT

SCENARIOS = json.loads((HERE / "scenarios.json").read_text(encoding="utf-8"))
STOP = ROOT / ".gateway/stop-load"
MIN_START = 3072
MIN_RUN = 2048
CRITICAL = 1536


def endpoint(port):
    if not 1 <= port <= 65535:
        raise ValueError("Port invalide")
    return f"http://127.0.0.1:{port}"


def payload(config, local=True):
    body = {"model": config["model"], "messages": [{"role": "user", "content": config["prompt"]}],
            "max_tokens": config["max_tokens"], "temperature": config["temperature"],
            "stream": True, "stream_options": {"include_usage": True}}
    if local:
        body["reasoning_effort"] = "none"
    return body


def classify(status):
    if status in (401, 403):
        return "iam"
    if status == 429:
        return "rate_limited"
    if status in (502, 503, 504):
        return "unavailable"
    return "http_error"


def count(usage, name):
    value = usage.get(name)
    return value if type(value) is int and value >= 0 else None


async def consume(response, row, start, expected):
    visible = []
    characters = 0
    last = None
    finished = False
    async for line in response.aiter_lines():
        if not line.startswith("data:"):
            continue
        data = line[5:].strip()
        if data == "[DONE]":
            finished = True
            break
        event = json.loads(data)
        if event.get("error"):
            row["result"] = "stream_error"
            return
        usage = event.get("usage")
        if usage:
            row["input_tokens"] = count(usage, "prompt_tokens")
            row["output_tokens"] = count(usage, "completion_tokens")
        for choice in event.get("choices", []):
            value = (choice.get("delta") or {}).get("content")
            if isinstance(value, str) and value:
                characters += len(value)
                if characters > 65536:
                    raise ValueError("Réponse trop longue")
                last = time.perf_counter() - start
                if row["ttft_s"] is None:
                    row["ttft_s"] = last
                visible.append(value)
    if finished and visible:
        row["result"] = "ok"
        row["correct"] = " ".join("".join(visible).split()) == expected
        if last > row["ttft_s"]:
            row["visible_span_s"] = last - row["ttft_s"]


async def sample(client, key, body, expected, timeout, user, origin):
    start = time.perf_counter()
    row = dict(user=user, start_s=start - origin, status=None, result="incomplete", correct=None,
               ttft_s=None, visible_span_s=None, input_tokens=None, output_tokens=None)
    try:
        async def send():
            async with client.stream("POST", CHAT, json=body, headers={"Authorization": "Bearer " + key}) as res:
                row["status"] = res.status_code
                if res.status_code != 200:
                    row["result"] = classify(res.status_code)
                    return
                await consume(res, row, start, expected)

        await asyncio.wait_for(send(), timeout)
    except (asyncio.TimeoutError, httpx.TimeoutException):
        row["result"] = "timeout"
    except httpx.HTTPError:
        row["result"] = "transport"
    except (ValueError, KeyError, TypeError, AttributeError):
        row["result"] = "protocol"
    except asyncio.CancelledError:
        row["result"] = "stopped"
    row["latency_s"] = time.perf_counter() - start
    return row


def stats(values):
    values = sorted(v for v in values if v is not None)
    if not values:
        return {"n": 0, "median": None, "p95": None}
    return {"n": len(values), "median": statistics.median(values), "p95": values[math.ceil(0.95 * len(values)) - 1]}


def total(rows, field):
    values = [r[field] for r in rows]
    return sum(values) if values and None not in values else None


def vram_mib():
    from monitoring.exporter import gpu
    used = gpu().get("memory.used")
    return used / 1048576 if used is not None else None


def summarize(rows, elapsed, users):
    ok = [r for r in rows if r["result"] == "ok"]
    output = total(ok, "output_tokens")
    individual = []
    for user in range(1, users + 1):
        own = [r for r in ok if r["user"] == user]
        tokens = total(own, "output_tokens")
        individual.append({"user": user, "success": len(own), "output_tokens": tokens,
                           "tokens_s": tokens / elapsed if tokens is not None else None})
    return dict(users=users, elapsed_s=elapsed, attempts=len(rows), success=len(ok),
                correct=sum(r["correct"] is True for r in ok), success_rate=len(ok) / len(rows) if rows else None,
                requests_s=len(ok) / elapsed, input_tokens=total(ok, "input_tokens"), output_tokens=output,
                tokens_s=output / elapsed if output is not None else None, individual=individual,
                latency_s=stats(r["latency_s"] for r in ok), ttft_s=stats(r["ttft_s"] for r in ok),
                visible_span_s=stats(r["visible_span_s"] for r in ok),
                errors={name: sum(r["result"] == name for r in rows)
                        for name in sorted({r["result"] for r in rows} - {"ok"})})


async def watch(tasks, state):
    psutil.cpu_percent()
    gpu = None
    next_gpu = 0
    try:
        while any(not task.done() for task in tasks):
            vm = psutil.virtual_memory()
            available = vm.available // 1048576
            state["free_min_mib"] = min(state["free_min_mib"], available)
            state["ram_peak_mib"] = max(state["ram_peak_mib"], (vm.total - vm.available) // 1048576)
            state["cpu"].append(psutil.cpu_percent())
            if available < MIN_RUN or STOP.exists():
                state["stop"] = "manual"
                if available < MIN_RUN:
                    state["stop"] = "critical" if available < CRITICAL else "memory"
                for task in tasks:
                    task.cancel()
                return
            if gpu and gpu.done():
                used = gpu.result()
                if used is not None:
                    state["vram_peak_mib"] = max(state["vram_peak_mib"] or 0, used)
                    state["gpu_samples"] += 1
                gpu = None
            if not gpu and time.monotonic() >= next_gpu:
                gpu = asyncio.create_task(asyncio.to_thread(vram_mib))
                next_gpu = time.monotonic() + 1
            await asyncio.sleep(0.25)
    finally:
        if gpu:
            gpu.cancel()


async def stage(client, keys, cfg, local, warmup=False):
    users = len(keys)
    body = payload(cfg, local)
    free = psutil.virtual_memory().available // 1048576
    if free < MIN_START or STOP.exists():
        raise MemoryError("Démarrage suspendu")
    state = dict(free_start_mib=free, free_min_mib=free, ram_peak_mib=0, cpu=[], vram_peak_mib=None,
                 gpu_samples=0, stop=None)
    rows = []
    origin = time.perf_counter()

    async def worker(user, key):
        for _ in range(1 if warmup else cfg["requests_per_user"]):
            if state["stop"] or time.perf_counter() - origin >= cfg["duration_s"]:
                return
            row = await sample(client, key, body, cfg["expected"], cfg["timeout_s"], user, origin)
            rows.append(row)
            if row["result"] != "ok" or not row["correct"]:
                state["stop"] = state["stop"] or ("quality" if row["result"] == "ok" else row["result"])
                return

    tasks = [asyncio.create_task(worker(user, key)) for user, key in enumerate(keys, 1)]
    guard = asyncio.create_task(watch(tasks, state))
    try:
        done, _ = await asyncio.wait([*tasks, guard], return_when=asyncio.FIRST_EXCEPTION)
        for task in done:
            task.result()
    finally:
        guard.cancel()
        for task in tasks:
            if not task.done():
                task.cancel()
        await asyncio.gather(guard, *tasks, return_exceptions=True)
    elapsed = max((r["start_s"] + r["latency_s"] for r in rows), default=time.perf_counter() - origin)
    cpu = state.pop("cpu")
    state.update(cpu_mean=statistics.mean(cpu[1:]) if len(cpu) > 1 else None,
                 cpu_peak=max(cpu[1:]) if len(cpu) > 1 else None, cpu_samples=max(0, len(cpu) - 1))
    result = summarize(rows, elapsed, users)
    result.update(state, warmup=warmup, rows=rows)
    return result


def export(report, folder):
    folder.mkdir(parents=True, exist_ok=True)
    rows = [dict(warmup=stage["warmup"], users=stage["users"], **row)
            for stage in report["stages"] for row in stage["rows"]]
    if rows:
        with (folder / "results.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    (folder / "results.json").write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def readiness():
    with httpx.Client(trust_env=False, timeout=5) as client:
        for port, path in [(9090, "/-/ready"), (3000, "/api/health"), (4000, "/health/liveliness")]:
            client.get(endpoint(port) + path).raise_for_status()
        targets = client.get(endpoint(9090) + "/api/v1/targets").raise_for_status().json()["data"]["activeTargets"]
        if {t["labels"]["job"] for t in targets if t["health"] == "up"} != {"lab", "prometheus"}:
            raise RuntimeError("Collecte indisponible")
        models = client.get(endpoint(11434) + "/api/ps").raise_for_status().json()["models"]
        if any(m["name"] != "qwen3:1.7b" for m in models):
            raise RuntimeError("Autre modèle actif")
        return models[0].get("context_length") if models else None


def allow_next(previous, users):
    if previous["stop"] or previous["free_min_mib"] < MIN_RUN:
        return False
    if users == 4:
        return (previous["users"] == 2 and previous["free_min_mib"] >= 3072
                and psutil.virtual_memory().available >= 4096 * 1048576
                and previous["vram_peak_mib"] is not None and previous["vram_peak_mib"] < 1740)
    return True


async def campaign(args, cfg, folder):
    local = args.backend == "litellm"
    report = {"date": datetime.now(timezone.utc).isoformat(), "backend": args.backend, "model": cfg["model"],
              "duration_s": cfg["duration_s"], "timeout_s": cfg["timeout_s"], "max_tokens": cfg["max_tokens"],
              "requests_per_user": cfg["requests_per_user"], "temperature": cfg["temperature"],
              "planned": args.users, "stages": [], "stop": None}
    with ExitStack() as stack:
        if local:
            from scripts.diagnose_agents import exclusive_run
            from scripts.load_iam import temporary
            stack.enter_context(exclusive_run())
            readiness()
            if psutil.virtual_memory().available < MIN_START * 1048576 or STOP.exists():
                raise MemoryError("Démarrage suspendu")
            keys = [stack.enter_context(temporary(cfg["rpm"], cfg["tpm"])) for _ in range(max(args.users))]
            report.update(rpm=cfg["rpm"], tpm=cfg["tpm"])
        else:
            keys = [os.environ[f"LOAD_KEY_{i}"] for i in range(1, max(args.users) + 1)]
            if not all(keys) or len(set(keys)) != len(keys):
                raise ValueError("Une identité distincte par utilisateur")
        async with httpx.AsyncClient(base_url=endpoint(args.port), trust_env=False, follow_redirects=False,
                                    timeout=args.timeout, limits=httpx.Limits(max_connections=max(args.users))) as client:
            for users in [0, *args.users]:
                if report["stages"] and local and not allow_next(report["stages"][-1], users):
                    report["stop"] = "safety_or_previous_failure"
                    break
                if local:
                    context = readiness()
                    if context is not None:
                        report["context_tokens"] = context
                if psutil.virtual_memory().available < MIN_START * 1048576 or STOP.exists():
                    report["stop"] = "preflight"
                    break
                result = await stage(client, keys[:users or 1], cfg, local, warmup=not users)
                report["stages"].append(result)
                report["stop"] = result["stop"]
                export(report, folder)
                print("Préchauffage" if not users else f"Niveau {users}", result["success"], result["attempts"],
                      "libre min Mio", result["free_min_mib"], "VRAM Mio", result["vram_peak_mib"],
                      "arrêt", result["stop"], flush=True)
                if result["stop"]:
                    break
            export(report, folder)
    return report


def main():
    parser = argparse.ArgumentParser()
    defaults = SCENARIOS["capacity"]
    parser.add_argument("--users", nargs="+", type=int, default=defaults["users"])
    parser.add_argument("--duration", type=int, default=defaults["duration_s"])
    parser.add_argument("--timeout", type=int, default=defaults["timeout_s"])
    parser.add_argument("--requests", type=int, default=defaults["requests_per_user"])
    parser.add_argument("--backend", choices=("litellm", "vllm"), default="litellm")
    parser.add_argument("--port", type=int, default=4000)
    parser.add_argument("--model")
    args = parser.parse_args()
    if not (1 <= args.duration <= 600 and 1 <= args.timeout <= 180 and 1 <= args.requests <= 100):
        parser.error("Durée, délai ou plafond hors limites")
    if args.users != sorted(set(args.users)) or min(args.users) < 1 or max(args.users) > 30:
        parser.error("Paliers croissants de 1 à 30")
    cfg = dict(defaults, duration_s=args.duration, timeout_s=args.timeout, requests_per_user=args.requests)
    if args.backend == "litellm":
        if args.port != 4000 or args.model or args.users != cfg["users"][:len(args.users)] or args.requests > 10:
            parser.error("Le profil Windows impose les paliers 1, 2, 4 et dix appels maximum par utilisateur")
    elif not args.model:
        parser.error("Indiquer l’alias local vLLM")
    else:
        cfg["model"] = args.model
    folder = ROOT / ".gateway" / datetime.now().strftime("load-%Y%m%d-%H%M%S-%f")
    print(folder.name, flush=True)
    try:
        result = asyncio.run(campaign(args, cfg, folder))
        if result["stop"]:
            sys.exit("Campagne interrompue")
    except (Exception, KeyboardInterrupt) as exc:
        sys.exit(type(exc).__name__)


if __name__ == "__main__":
    main()
