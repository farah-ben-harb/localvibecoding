"""Exécution de scénarios locaux. Aucun contenu de conversation dans le rapport."""
import argparse
import ctypes
import json
import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import psutil

if __package__:
    from .agent_checks import check
    from .vault import ROOT, STATE, read
else:
    from agent_checks import check
    from vault import ROOT, STATE, read

SCENARIOS = ROOT / "benchmarks/agents"
CONFIG = ROOT / "config/agents"
METRICS = STATE / "agent-metrics.jsonl"
SYSTEM = "Réponds brièvement. Pour du code, renvoie uniquement le code Python demandé. Lis uniquement sample.py si nécessaire. N’utilise aucun shell."


def environment(work):
    profile = work.parent / "profile"
    profile.mkdir()
    system = Path(os.environ["SystemRoot"])
    env = {name: os.environ[name] for name in ("SystemRoot", "SystemDrive", "COMSPEC", "PATHEXT", "WINDIR")}
    env.update({"USERPROFILE": str(profile), "APPDATA": str(profile / "roaming"),
                "LOCALAPPDATA": str(profile / "local"), "TEMP": str(profile), "TMP": str(profile),
                "XDG_CONFIG_HOME": str(profile / "config"), "XDG_DATA_HOME": str(profile / "data"),
                "XDG_CACHE_HOME": str(profile / "cache"), "XDG_STATE_HOME": str(profile / "state"),
                "PATH": os.pathsep.join([str(system / "System32"), str(system), r"C:\Program Files\Git\cmd"]),
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "NUL", "GIT_TERMINAL_PROMPT": "0",
                "HTTP_PROXY": "http://127.0.0.1:1", "HTTPS_PROXY": "http://127.0.0.1:1",
                "NO_PROXY": "127.0.0.1,localhost", "CI": "1", "DO_NOT_TRACK": "1"})
    return env


def command(profile, work, env, prompt, *, key=None, model=None, executable=None,
            endpoint="http://127.0.0.1:4000"):
    if profile == "opencode":
        exe = executable or Path(os.environ["APPDATA"]) / "npm/node_modules/@opencode/cli/bin/opencode.exe"
        alias = model or "local-qwen-1.7b"
        shutil.copyfile(CONFIG / "opencode.json", work / "opencode.json")
        env.update(LAB_OPENCODE_KEY=key or read(profile), OPENCODE_DISABLE_AUTOUPDATE="true",
                   OPENCODE_DISABLE_MODELS_FETCH="true", OPENCODE_DISABLE_DEFAULT_PLUGINS="true",
                   OPENCODE_DISABLE_TELEMETRY="true")
        return [str(exe), "run", "--standalone", "--archived", "--title", "Test local", "--format", "json",
                "--model", "lab/" + alias, "--agent", "lab", prompt]
    model = model or "local-qwen-4b"
    exe = executable or STATE / "claude/node_modules/@anthropic-ai/claude-code-win32-x64/claude.exe"
    env.update(ANTHROPIC_AUTH_TOKEN=key or read(profile), ANTHROPIC_BASE_URL=endpoint,
               ANTHROPIC_MODEL=model, ANTHROPIC_DEFAULT_HAIKU_MODEL=model,
               ANTHROPIC_DEFAULT_SONNET_MODEL=model, ANTHROPIC_DEFAULT_OPUS_MODEL=model,
               ANTHROPIC_DEFAULT_FABLE_MODEL=model, CLAUDE_CODE_SUBAGENT_MODEL=model,
               CLAUDE_CONFIG_DIR=str(work.parent / "profile/claude"), CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
               DISABLE_AUTOUPDATER="1", DISABLE_TELEMETRY="1", DISABLE_ERROR_REPORTING="1",
               CLAUDE_CODE_DISABLE_EXPERIMENTAL_BETAS="1", CLAUDE_CODE_DISABLE_FEEDBACK_SURVEY="1",
               CLAUDE_CODE_MAX_OUTPUT_TOKENS="256", MAX_THINKING_TOKENS="0")
    if executable is None:
        env["CLAUDE_CODE_GIT_BASH_PATH"] = r"C:\Program Files\Git\bin\bash.exe"
    return [str(exe), "--print", "--output-format", "stream-json", "--verbose",
            "--no-session-persistence", "--strict-mcp-config", "--settings", str(CONFIG / "claude.json"),
            "--permission-mode", "dontAsk", "--tools", "Read", "--system-prompt", SYSTEM,
            "--model", model, "--max-turns", "2", "--", prompt]


def execute(args, work, env, timeout=90, github_child=None, *, guard=None):
    """Un Job Windows contient uniquement le client et ses descendants."""
    import win32api
    import win32job

    job = win32job.CreateJobObject(None, "")
    info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
    info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
    process = subprocess.Popen(args, cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    connections = set()
    reason = None
    try:
        win32job.AssignProcessToJobObject(job, int(process._handle))
        deadline = time.monotonic() + timeout
        while True:
            try:
                out, err = process.communicate(timeout=0.4)
                break
            except subprocess.TimeoutExpired:
                if time.monotonic() > deadline:
                    reason = "timeout"
                if guard and guard.low.is_set():
                    reason = "RAM"
                if psutil.virtual_memory().available < 1.5 * 1024**3:
                    reason = "RAM"
                try:
                    parent = psutil.Process(process.pid)
                    children = [parent, *parent.children(recursive=True)]
                except psutil.NoSuchProcess:
                    continue
                for child in children:
                    try:
                        for item in child.net_connections(kind="tcp"):
                            if item.raddr:
                                host, port = item.raddr
                                if host in ("127.0.0.1", "::1"):
                                    connections.add(port)
                                elif github_child and port == 443 and github_child(child, host):
                                    connections.add("github:443")
                                else:
                                    connections.add("externe")
                    except psutil.NoSuchProcess:
                        continue
                if guard and connections - {4103, 1}:
                    reason = "route interdite"
                if "externe" in connections or 11434 in connections or 5432 in connections:
                    reason = "route interdite"
                if reason:
                    win32job.TerminateJobObject(job, 1)
                    out, err = process.communicate(timeout=10)
                    break
        print("Ports observés", sorted(map(str, connections)), reason or "", flush=True)
        result = subprocess.CompletedProcess(args, process.returncode, out, err)
        result.stop = reason
        result.ports = sorted(map(str, connections))
        return result
    finally:
        win32api.CloseHandle(job)


def counters(profile, start, end):
    if __package__:
        from .postgresql import connect
    else:
        from postgresql import connect

    with connect() as db:
        return db.execute("""SELECT count(*), coalesce(sum(prompt_tokens),0), coalesce(sum(completion_tokens),0)
                             FROM "LiteLLM_SpendLogs" WHERE metadata->>'user_api_key_alias' LIKE %s
                             AND extract(epoch from "startTime"::timestamp) BETWEEN %s AND %s""",
                          (profile + "%", start, end)).fetchone()


def run(profile, scenario):
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError("Compte élevé")
    if psutil.virtual_memory().available < 1.5 * 1024**3:
        raise RuntimeError("RAM disponible insuffisante")
    work = STATE / "runs" / uuid.uuid4().hex / "workspace"
    work.mkdir(parents=True)
    shutil.copyfile(SCENARIOS / "sample.py", work / "sample.py")
    env = environment(work)
    subprocess.run(["git", "init", "-q"], env=env, cwd=work, check=True, capture_output=True)
    args = command(profile, work, env, scenario["prompt"])
    if profile == "opencode" and scenario["id"] not in ("lecture", "correction"):
        config = json.loads((CONFIG / "opencode.json").read_text(encoding="utf-8"))
        config["providers"]["lab"]["models"]["local-qwen-1.7b"]["capabilities"]["tools"] = False
        config["agents"]["lab"]["steps"] = 1
        config["permissions"] = [rule for rule in config["permissions"] if rule["action"] != "read"]
        (work / "opencode.json").write_text(json.dumps(config), encoding="utf-8")
    if profile == "claude-code" and scenario["id"] not in ("lecture", "correction"):
        args[args.index("--tools") + 1] = ""
        args[args.index("--max-turns") + 1] = "1"
    start = time.time()
    try:
        result = execute(args, work, env)
    except subprocess.TimeoutExpired:
        print(profile, scenario["id"], "timeout")
        return
    end = time.time()
    duration = round(end-start, 2)
    text, tools, errors, reads = "", 0, 0, 0
    for line in result.stdout.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "tool_use":
            part = event.get("part", {})
            tools += 1
            errors += int(part.get("state", {}).get("status") != "completed")
            reads += int(part.get("tool") == "read" and part.get("state", {}).get("status") == "completed")
        if event.get("type") == "text":
            text += event.get("part", {}).get("text", "")
        if event.get("type") == "assistant":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_use":
                    tools += 1
                elif block.get("type") == "text":
                    text += block.get("text", "")
        if event.get("type") == "user":
            for block in event.get("message", {}).get("content", []):
                if block.get("type") == "tool_result":
                    errors += int(block.get("is_error", False))
                    reads += int(not block.get("is_error", False))
        if event.get("type") == "result" and not event.get("is_error"):
            text = event.get("result") or text
    rows = []
    if METRICS.exists():
        for line in METRICS.read_text().splitlines():
            row = json.loads(line)
            if start <= row["time"] <= end:
                rows.append(row)
    if not text or result.stop:
        passed, checks = False, None
    else:
        passed, checks = check(scenario["id"], text, reads)
    # Attendre le flush asynchrone des compteurs LiteLLM.
    expected = sum(r["status"] == 200 for r in rows)
    for _ in range(30):
        counts = counters(profile, start, end)
        if counts[0] >= expected:
            break
        time.sleep(1)
    row = {"agent": profile, "scenario": scenario["id"], "success": passed and result.returncode == 0 and expected > 0,
           "seconds": duration, "requests": len(rows), "input": counts[1] if counts[0] else None,
           "output": counts[2] if counts[0] else None, "accounted": counts[0], "tools": tools,
           "errors": errors, "checks": checks, "http": [r["status"] for r in rows if r["status"] != 200],
           "system_chars": [r["system_chars"] for r in rows if r["status"] == 200],
           "exit": result.returncode, "chars": len(text), "stop": result.stop, "ports": result.ports,
           "thinking_marker": "</think>" in text, "started": start}
    print(json.dumps(row), flush=True)
    with (STATE / "agent-results.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")
    if result.stop in ("RAM", "route interdite"):
        raise RuntimeError("Arrêt de la campagne")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["opencode", "claude-code"])
    parser.add_argument("scenario")
    args = parser.parse_args()
    cases = json.loads((SCENARIOS / "scenarios.json").read_text(encoding="utf-8"))
    import msvcrt
    if args.scenario != "all" and not set(args.scenario.split(",")) <= {case["id"] for case in cases}:
        parser.error("Scénario inconnu")
    with (STATE / "agent.lock").open("a+b") as lock:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        for case in cases:
            if args.scenario == "all" or case["id"] in args.scenario.split(","):
                run(args.profile, case)
