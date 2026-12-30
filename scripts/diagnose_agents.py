"""Sondes réelles du 1.7B, avec résultats numériques uniquement."""
import http.client
import json
import subprocess
import time
import threading
from contextlib import contextmanager
from uuid import uuid4

import psutil

if __package__:
    from .agent_protocol import CHAT, MESSAGES
    from .bis_tools import get_number
    from .check_gateway import request
    from .iam import issue, revoke
    from .vault import STATE, save, read
else:
    from agent_protocol import CHAT, MESSAGES
    from bis_tools import get_number
    from check_gateway import request
    from iam import issue, revoke
    from vault import STATE, save, read

MODEL = "local-qwen-1.7b"
NATIVE = "qwen3:1.7b"
FLOOR = 1536
SYSTEM = "Use the requested tool once. Answer only with its result."
PROMPT = "What is my secret number? Use the get_number tool to look it up. Reply with the number only."
TOOL = {"name": "get_number", "description": "Get the number",
        "parameters": {"type": "object", "properties": {}, "required": []}}


def memory():
    return round(psutil.virtual_memory().available / 1048576)


@contextmanager
def exclusive_run():
    import msvcrt

    with (STATE / "agent.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        status, data, _ = request("/api/ps", port=11434)
        if status != 200 or any(model["name"] != NATIVE for model in data["models"]):
            raise RuntimeError("Vérifier ollama ps avant de démarrer")
        yield


def gpu():
    try:
        line = subprocess.check_output(["nvidia-smi", "--query-gpu=memory.used",
                                        "--format=csv,noheader,nounits"], timeout=4)
        return int(line.splitlines()[0])
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def save_row(row):
    print(json.dumps(row), flush=True)
    with (STATE / "bis-results.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")


@contextmanager
def temporary_key(profile, campaign="bis"):
    alias = campaign + "-" + profile + "-" + uuid4().hex[:8]
    key = issue(alias, MODEL, 8, 8192, duration="30m")
    file = STATE / (alias + ".secret")
    try:
        save(alias, key)
        if request("/v1/models", read(alias))[0] != 200:
            raise RuntimeError("Clé refusée")
        yield alias
    finally:
        revoke(key)
        status = request("/v1/models", key)[0]
        if status not in (401, 403):
            raise RuntimeError("Révocation non confirmée")
        file.unlink(missing_ok=True)
        print("Révocation vérifiée", status, flush=True)


def check_access(alias, path):
    key = read(alias)
    body = {"messages": [{"role": "user", "content": "OK"}], "max_tokens": 8, "model": MODEL}
    for label, credential, model, expected in (
            ("absente", None, MODEL, 401), ("invalide", "sk-invalid", MODEL, 401),
            ("interdit", key, "local-qwen-4b", 403)):
        status = request(path, credential, dict(body, model=model))[0]
        print(path, label, status, flush=True)
        if status != expected:
            raise RuntimeError("Contrôle IAM")


class Monitor:
    def __init__(self):
        self.stop = threading.Event()
        self.min_free = memory()
        self.peak_ram = 0
        self.peak_vram = None
        self.cpu = []
        self.critical = False

    def sample(self):
        psutil.cpu_percent()
        while not self.stop.is_set():
            vm = psutil.virtual_memory()
            if self.peak_ram:
                self.cpu.append(psutil.cpu_percent())
            self.min_free = min(self.min_free, round(vm.available / 1048576))
            self.peak_ram = max(self.peak_ram, round((vm.total - vm.available) / 1048576))
            if self.min_free < FLOOR:
                self.critical = True
                subprocess.run(["ollama", "stop", NATIVE], capture_output=True, timeout=8)
                return
            used = gpu()
            if used is not None:
                self.peak_vram = max(self.peak_vram or 0, used)
            self.stop.wait(0.5)

    def __enter__(self):
        if self.min_free < FLOOR:
            raise MemoryError
        self.worker = threading.Thread(target=self.sample, daemon=True)
        self.worker.start()
        return self

    def __exit__(self, *exc):
        self.stop.set()
        self.worker.join(10)

    def metrics(self):
        return {"free_min": self.min_free, "ram_peak": self.peak_ram, "vram_peak": self.peak_vram}


def stream(path, key, payload, label):
    native = path == "/api/chat"
    headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
    if key:
        headers["Authorization"] = "Bearer " + key
    conn = http.client.HTTPConnection("127.0.0.1", 11434 if native else 4000, timeout=45)
    events, first = [], None
    row = {"layer": path, "case": label, "free": memory(), "vram": gpu()}
    if row["free"] < FLOOR:
        raise MemoryError
    monitor = Monitor()
    monitor.__enter__()
    start = time.perf_counter()
    try:
        conn.request("POST", path, json.dumps(payload), headers)
        response = conn.getresponse()
        row["http"] = response.status
        if response.status != 200:
            return [], row
        for line in response:
            if memory() < FLOOR:
                raise MemoryError
            if not native:
                if not line.startswith(b"data:"):
                    continue
                line = line[5:].strip()
                if line == b"[DONE]":
                    row["done"] = True
                    break
            event = json.loads(line)
            events.append(event)
            if native:
                delta = event.get("message", {})
                if event.get("done"):
                    row.update(done=True, input=event.get("prompt_eval_count"), output=event.get("eval_count"),
                               load_ms=round(event["load_duration"] / 1e6, 1),
                               engine_ms=round(event["total_duration"] / 1e6, 1))
                    if event.get("eval_duration") and event.get("eval_count", 0) > 1:
                        row["tps"] = round(event["eval_count"] * 1e9 / event["eval_duration"], 2)
            elif path == CHAT:
                delta = (event.get("choices") or [{}])[0].get("delta", {})
                if event.get("usage"):
                    row.update(input=event["usage"]["prompt_tokens"], output=event["usage"]["completion_tokens"])
            else:
                delta = event.get("delta", {})
                if event["type"] == "message_start":
                    row["input"] = event["message"]["usage"].get("input_tokens") or None
                if event["type"] == "message_delta":
                    row["output"] = event.get("usage", {}).get("output_tokens")
                if event["type"] == "message_stop":
                    row["done"] = True
            if not first and any(delta.get(k) for k in ("content", "text", "tool_calls", "partial_json")):
                first = time.perf_counter()
        return events, row
    except (TimeoutError, MemoryError, OSError) as exc:
        row["error"] = type(exc).__name__
        raise
    finally:
        row["seconds"] = round(time.perf_counter() - start, 3)
        row["ttft"] = round(first - start, 3) if first else None
        conn.close()
        monitor.__exit__()
        row.update(monitor.metrics())
        if monitor.critical:
            row["error"] = "RAM"
        save_row(row)
        if monitor.critical:
            raise MemoryError


def calibrate():
    """Mesurer le surcoût des blocs dans le gabarit Ollama, à requête égale."""
    data = {"model": NATIVE, "stream": True, "think": False,
            "options": {"temperature": 0, "num_ctx": 1024, "num_predict": 1},
            "messages": [{"role": "user", "content": PROMPT}]}
    stream("/api/chat", None, data, "base")
    data["messages"].insert(0, {"role": "system", "content": SYSTEM})
    stream("/api/chat", None, data, "system")
    data["tools"] = [{"type": "function", "function": TOOL}]
    stream("/api/chat", None, data, "system_tools")


def probe(path, key=None, context=1024):
    native, anth = path == "/api/chat", path == MESSAGES
    data = {"model": NATIVE if native else MODEL, "stream": True,
            "messages": [{"role": "user", "content": PROMPT}]}
    if native:
        data.update(think=False, options={"temperature": 0, "num_ctx": context, "num_predict": 96})
    else:
        data.update(max_tokens=96, temperature=0)
        if not anth:
            data["stream_options"] = {"include_usage": True}
    if anth and SYSTEM:
        data["system"] = SYSTEM
    elif SYSTEM:
        data["messages"].insert(0, {"role": "system", "content": SYSTEM})
    spec = {**TOOL, "input_schema": TOOL["parameters"]} if anth else {"type": "function", "function": TOOL}
    if anth:
        spec.pop("parameters")
    data["tools"] = [spec]
    events, row = stream(path, key, data, "outil")
    if not row.get("done"):
        return
    if native:
        calls = [c for e in events for c in e.get("message", {}).get("tool_calls", [])]
        name, args = (calls[0]["function"]["name"], calls[0]["function"]["arguments"]) if len(calls) == 1 else (None, None)
        assistant = {"role": "assistant", "content": "", "tool_calls": calls}
        result = {"role": "tool", "tool_name": "get_number"}
    elif anth:
        calls = [e["content_block"] for e in events if e["type"] == "content_block_start"
                 and e["content_block"]["type"] == "tool_use"]
        name = calls[0]["name"] if len(calls) == 1 else None
        raw = "".join(e.get("delta", {}).get("partial_json", "") for e in events)
        args = json.loads(raw) if raw else (calls[0]["input"] if name else None)
        assistant = {"role": "assistant", "content": calls}
        result = {"role": "user", "content": [{"type": "tool_result", "tool_use_id": calls[0]["id"]}]} if name else None
    else:
        calls = [c for e in events for choice in e.get("choices", []) for c in choice["delta"].get("tool_calls") or []]
        names = [c["function"]["name"] for c in calls if c.get("function", {}).get("name")]
        name = names[0] if len(names) == 1 else None
        raw = "".join(c.get("function", {}).get("arguments") or "" for c in calls)
        args = json.loads(raw) if raw else None
        call_id = next((c["id"] for c in calls if c.get("id")), None)
        assistant = {"role": "assistant", "content": None, "tool_calls": [
            {"id": call_id, "type": "function", "function": {"name": name, "arguments": raw}}]}
        result = {"role": "tool", "tool_call_id": call_id}
    valid = name == "get_number" and args == {}
    if not native and valid:
        valid = bool(result["content"][0]["tool_use_id"] if anth else result["tool_call_id"])
    save_row({"layer": path, "name_ok": name == "get_number", "args_ok": args == {}, "executed": valid})
    if valid:
        value = get_number()
        if anth:
            result["content"][0]["content"] = value
        else:
            result["content"] = value
        data["messages"] += [assistant, result]
        events, row = stream(path, key, data, "retour")
        text = "".join(e.get("message", {}).get("content", "") if native else
                       e.get("delta", {}).get("text", "") if anth else
                       "".join(c["delta"].get("content") or "" for c in e.get("choices", [])) for e in events)
        save_row({"layer": path, "final_ok": bool(row.get("done") and text.rsplit("</think>", 1)[-1].strip() == value)})


if __name__ == "__main__":
    import sys
    try:
        with exclusive_run():
            if sys.argv[1:] == ["calibrate"]:
                calibrate()
            elif sys.argv[1:] == ["native"]:
                SYSTEM = ""
                probe("/api/chat")
            elif len(sys.argv) == 1:
                probe("/api/chat")
            elif sys.argv[1:] in (["probe"], ["iam"]):
                SYSTEM = ""
                for profile, path in (("opencode", CHAT), ("claude-code", MESSAGES)):
                    with temporary_key(profile) as alias:
                        check_access(alias, path)
                        if sys.argv[1] == "probe":
                            probe(path, read(alias))
            else:
                raise ValueError("Commande inconnue")
    except Exception as exc:
        print(type(exc).__name__)
        raise SystemExit(1)
