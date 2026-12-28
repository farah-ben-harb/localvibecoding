"""Lancement isolé des agents avec un seul outil MCP ou un témoin sans outil."""
import argparse
import ctypes
import json
import re
import socket
import sys
import time
import uuid
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_servers import github, project, server
from scripts.agents import METRICS, counters, execute
from scripts.diagnose_agents import Monitor, exclusive_run, memory, temporary_key
from scripts.qualify_agents import response, setup
from scripts.vault import ROOT, STATE

AUDIT = STATE / "mcp-events.jsonl"
SUMMARY = "get_project_summary"
PROMPTS = {
    SUMMARY: "Use get_project_summary with empty arguments {} to read the project summary. Return its revision value.",
    "read_project_documentation": "Call read_project_documentation with path operations.md. Return its revision value.",
    "get_repository_info": "Call get_repository_info with empty arguments {}. Return the open_items count.",
    "list_github_issues": "Call list_github_issues with empty arguments {}. Return the issue numbers.",
    "get_issue_details": "Call get_issue_details with number 9. Return the state and the comments count.",
    "list_pull_requests": "Call list_pull_requests with state all. Return the pull request numbers.",
    "get_pull_request_details": "Call get_pull_request_details with number 8. Return the changed_files count.",
}


def github_destination(command):
    """Seul le processus Python du serveur public autorisé peut contacter GitHub."""
    hosts = {entry[4][0] for entry in socket.getaddrinfo(github.HOST, 443, type=socket.SOCK_STREAM)}

    def allowed(child, address):
        return (address in hosts and child.name().lower() == "python.exe"
                and child.cmdline()[1:] == command[1:])
    return allowed


def events(file, start, end):
    if not file.exists():
        return []
    return [event for event in map(json.loads, file.read_text(encoding="utf-8").splitlines())
            if start <= event["time"] <= end]


def run(profile, alias, tool, baseline, expected_files=None, campaign="phase7"):
    work = STATE / campaign / uuid.uuid4().hex / "workspace"
    work.mkdir(parents=True)
    command = [sys.executable, "-I", "-B", str(ROOT / "mcp_servers/server.py"), "--tool", tool]
    prompt = PROMPTS[tool]
    if baseline:
        prefix = "fixture_" if profile == "opencode" else "mcp__fixture__"
        prompt = prompt.replace(tool, prefix + tool)
    task = {"prompt": prompt, "tools": [] if baseline else [tool]}
    args, env = setup(profile, alias, tool, work, task=task, steps=2, mcp_command=command)
    if profile == "opencode":
        args = [sys.executable, "-I", "-S", str(ROOT / "scripts/opencode_acp.py"), args[0], args[-1]]
    allow = github_destination(command) if not baseline and tool in github.ROUTES else None
    free = memory()
    if free < 2048:
        raise MemoryError
    start = time.time()
    with Monitor() as monitor:
        result = execute(args, work, env, timeout=90, github_child=allow)
    end = time.time()
    text, attempted = response(result.stdout)
    calls = events(AUDIT, start, end)
    http = events(METRICS, start, end)
    for _ in range(25):
        count, inputs, outputs = counters(alias, start, end)
        if count >= sum(h["status"] == 200 for h in http) or monitor.critical:
            break
        time.sleep(1)
    success = sum(c["status"] == "ok" for c in calls)
    revision = None
    if tool in (SUMMARY, "read_project_documentation"):
        revision = project.document("overview.md" if tool == SUMMARY else "operations.md").revision
    integrated = bool(success and revision in text.lower()) if revision else None
    if expected_files is not None:
        integrated = bool(success and re.search(rf"(?<!\d){expected_files}(?!\d)", text))
    row = {"agent": profile, "tool": tool, "baseline": baseline, "elapsed": round(end - start, 3),
           "free": free, **monitor.metrics(), "http": [h["status"] for h in http],
           "exposed": [h["tools"] for h in http], "ttft": [h.get("ttft") for h in http],
           "input": inputs if count else None, "output": outputs if count else None, "accounted": count,
           "calls": len(calls), "ok": success, "attempted": attempted, "denied": sum(c["denied"] for c in calls),
           "github": sum(c["http_calls"] for c in calls), "tool_ms": [c["ms"] for c in calls],
           "integrated": integrated,
           "stop": result.stop, "exit": result.returncode, "ports": result.ports}
    if result.returncode:
        row["client_error"] = next((name for name in ("TimeoutError", "RuntimeError", "KeyError", "JSONDecodeError")
                                    if name.encode() in result.stderr), "client_failure")
    print(json.dumps(row), flush=True)
    with (STATE / (campaign + "-results.jsonl")).open("a", encoding="utf-8") as file:
        file.write(json.dumps(row) + "\n")
    if monitor.critical or result.stop or result.returncode:
        raise RuntimeError("Campagne interrompue")
    return row


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("agent", choices=["opencode", "claude-code"])
    parser.add_argument("tool", choices=tuple(server.TOOLS))
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--acceptance", action="store_true")
    parser.add_argument("--expected-files", type=int, help="Nombre de fichiers vérifié indépendamment pour la PR 8")
    options = parser.parse_args()
    if options.acceptance and (options.tool != SUMMARY or options.baseline):
        parser.error("La recette utilise le résumé du projet")
    if options.expected_files is not None and (options.tool != "get_pull_request_details" or options.expected_files < 0):
        parser.error("Référence de PR invalide")
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise PermissionError
    with exclusive_run():
        if memory() < 2048:
            raise MemoryError
        campaign = "phase10" if options.acceptance else "phase7"
        with temporary_key(options.agent, campaign) as alias:
            row = run(options.agent, alias, options.tool, options.baseline, options.expected_files, campaign)
            if options.acceptance and (not row["integrated"] or row["ok"] < 1 or 200 not in row["http"]):
                raise RuntimeError("Résultat MCP non confirmé")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit(type(exc).__name__)
