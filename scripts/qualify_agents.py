"""Campagne locale de phase 5 bis. Aucun contenu généré n’est publié."""
import ctypes
import json
import secrets
import subprocess
import sys
import time
import uuid

if __package__:
    from .agents import CONFIG, METRICS, SCENARIOS, command, counters, environment, execute
    from .bis_tools import SCOPES, unit
    from .diagnose_agents import MODEL, Monitor, exclusive_run, memory, save_row, temporary_key
    from .vault import STATE, read
else:
    from agents import CONFIG, METRICS, SCENARIOS, command, counters, environment, execute
    from bis_tools import SCOPES, unit
    from diagnose_agents import MODEL, Monitor, exclusive_run, memory, save_row, temporary_key
    from vault import STATE, read

CASES = json.loads((SCENARIOS / "phase5bis.json").read_text(encoding="utf-8"))
FIXED = "def double(x):\n    return x * 2\n"
BROKEN = "def double(x):\n    return x + 2\n"


def setup(profile, alias, case, work, *, task=None, server=None, steps=None, mcp_command=None):
    env = environment(work)
    return prepare_client(profile, case, work, env, read(alias), task=task, server=server,
                          steps=steps, mcp_command=mcp_command)


def prepare_client(profile, case, work, env, key, *, task=None, server=None, steps=None,
                   mcp_command=None, executable=None, model=MODEL, endpoint="http://127.0.0.1:4000"):
    subprocess.run(["git", "init", "-q"], env=env, cwd=work, check=True, capture_output=True)
    tools = task["tools"] if task else SCOPES.get(case, [])
    prompt = (task["prompt"] if task else CASES[case]) + " /no_think"
    if steps is None:
        steps = 4 if case == "repair" else 2 if tools else 1
    if tools:
        names = {t: ("fixture_" if profile == "opencode" else "mcp__fixture__") + t for t in tools}
        for name, full in names.items():
            prompt = prompt.replace(name, full)
    if not key:
        raise ValueError("Identité de test absente")
    args = command(profile, work, env, prompt, key=key, model=model, executable=executable, endpoint=endpoint)
    server = server or CONFIG.parents[1] / "scripts/bis_tools.py"
    tool_server = mcp_command or [sys.executable, "-I", "-S", str(server), case]
    if profile == "opencode":
        config = json.loads((CONFIG / "opencode.json").read_text(encoding="utf-8"))
        provider = config["providers"]["lab"]
        provider["settings"]["baseURL"] = endpoint + "/v1"
        if model != MODEL:
            provider["models"] = {model: provider["models"][MODEL]}
            provider["models"][model]["name"] = model
            config["model"] = "lab/" + model
            config["agents"]["lab"]["model"] = config["model"]
        config["agents"]["lab"]["system"] = "Use <tool_call> tags for tools. Reply briefly."
        if not task and case in ("text", "tool"):
            config["agents"]["lab"]["system"] = "No explanation. Use <tool_call> tags if needed. Output only the requested value."
        config["agents"]["lab"]["steps"] = steps
        config["permissions"] = [p for p in config["permissions"] if p["action"] != "read"]
        if tools:
            config["mcp"] = {"servers": {"fixture": {"type": "local", "command": tool_server,
                                                      "codemode": False, "cwd": str(work)}}}
            config["permissions"] += [{"action": name, "resource": "*", "effect": "allow"}
                                      for name in names.values()]
        (work / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
    else:
        args[args.index("--tools") + 1] = ""
        args[args.index("--system-prompt") + 1] = "Follow the task. Use only the requested tool. Reply briefly."
        args[args.index("--max-turns") + 1] = str(steps)
        if tools:
            config = json.loads((CONFIG / "claude.json").read_text(encoding="utf-8"))
            config["permissions"]["allow"] = list(names.values())
            config["permissions"]["deny"].remove("mcp__*")
            config["permissions"]["deny"].append("Read")
            settings = work.parent / "settings.json"
            settings.write_text(json.dumps(config), encoding="utf-8")
            args[args.index("--settings") + 1] = str(settings)
            path = work.parent / "mcp.json"
            path.write_text(json.dumps({"mcpServers": {"fixture": {
                "type": "stdio", "command": tool_server[0], "args": tool_server[1:]}}}), encoding="utf-8")
            args[1:1] = ["--mcp-config", str(path)]
    return args, env


def response(stdout):
    text, attempted = "", 0
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "text":
            text += event.get("part", {}).get("text", "")
        elif event.get("type") == "tool_use":
            attempted += 1
        elif event.get("type") == "assistant":
            attempted += sum(block.get("type") == "tool_use" for block in event["message"]["content"])
        elif event.get("type") == "result" and not event.get("is_error"):
            text = event.get("result", "")
    return text.rsplit("</think>", 1)[-1].strip(), attempted


def verdict(case, calls, text, file, word):
    if any(not call["ok"] for call in calls):
        return False
    completed = [call["tool"] for call in calls if call["ok"]]
    if case == "text":
        return not completed and text == "OK"
    if case == "tool":
        return completed == ["get_number"] and text == "37"
    if case == "read":
        return completed == ["read_sample"] and word in text
    if case == "test":
        return completed == ["run_tests"] and calls[0].get("tests") == 4 and calls[0].get("failures") == 0
    if case == "repair":
        return (completed == ["run_tests", "edit_file", "run_tests"]
                and calls[0].get("failures", 0) > 0 and calls[-1].get("failures") == 0
                and unit(file.read_text(encoding="utf-8")) == (4, 0))
    expected = "create_file" if case == "create" else "edit_file"
    return completed == [expected] and file.is_file() and unit(file.read_text(encoding="utf-8")) == (4, 0)


def run(profile, alias, case):
    free = memory()
    if free < 2048:
        raise MemoryError
    work = STATE / "bis" / uuid.uuid4().hex / "workspace"
    work.mkdir(parents=True)
    file = work / "sample.py"
    word = secrets.token_hex(3)
    if case == "read":
        file.write_text("# " + word + "\n" + FIXED, encoding="utf-8")
    elif case in ("edit", "repair", "test"):
        file.write_text(FIXED if case == "test" else BROKEN, encoding="utf-8")
    args, env = setup(profile, alias, case, work)
    start = time.time()
    with Monitor() as monitor:
        result = execute(args, work, env, timeout=90 if case == "repair" else 65)
    end = time.time()
    text, attempted = response(result.stdout)
    audit = work.parent / "calls.jsonl"
    calls = [json.loads(line) for line in audit.read_text().splitlines()] if audit.exists() else []
    rows = [r for r in map(json.loads, METRICS.read_text().splitlines()) if start <= r["time"] <= end]
    expected = sum(r["status"] == 200 for r in rows)
    for _ in range(25):
        count, inputs, outputs = counters(alias, start, end)
        if count >= expected:
            break
        time.sleep(1)
    success = bool(expected and not result.stop and result.returncode == 0 and verdict(case, calls, text, file, word))
    row = {"agent": profile, "case": case, "success": success, "seconds": round(end-start, 2),
           "free": free, **monitor.metrics(), "requests": len(rows), "accounted": count,
           "input": inputs if count else None, "output": outputs if count else None,
           "ttft": [r.get("ttft") for r in rows], "http": [r["status"] for r in rows],
           "system_chars": [r["system_chars"] for r in rows], "exposed": [r["tools"] for r in rows],
           "tools": calls, "thinking": "</think>" in result.stdout.decode("utf-8", errors="replace"),
           "textual_call": '"arguments"' in text and '"name"' in text,
           "attempted": attempted, "errors": max(attempted, len(calls)) - sum(c["ok"] for c in calls),
           "stop": result.stop, "exit": result.returncode, "ports": result.ports,
           "gateway_seconds": [r.get("seconds") for r in rows],
           "response": bool(text), "file": file.is_file()}
    save_row(row)
    if result.stop in ("RAM", "route interdite") or monitor.critical:
        raise MemoryError


def main():
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError
    profile, *cases = sys.argv[1:]
    if profile not in ("opencode", "claude-code") or not cases or set(cases) - CASES.keys():
        raise ValueError
    if len(cases) > 3 or ("repair" in cases and len(cases) > 1):
        raise ValueError("Isoler la correction et limiter chaque série à trois scénarios")
    with exclusive_run():
        with temporary_key(profile) as alias:
            for case in cases:
                run(profile, alias, case)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(type(error).__name__)
        sys.exit(1)
