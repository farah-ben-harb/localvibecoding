"""Client ACP local pour attendre la découverte MCP avant le premier prompt OpenCode."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path


def send(process, request):
    process.stdin.write(json.dumps({"jsonrpc": "2.0", **request}) + "\n")
    process.stdin.flush()


def request(process, identifier, method, params):
    send(process, {"id": identifier, "method": method, "params": params})
    for line in process.stdout:
        message = json.loads(line)
        if "method" in message and "id" in message:
            send(process, {"id": message["id"], "error": {"code": -32601, "message": "Denied"}})
        elif message.get("id") == identifier:
            if "error" in message:
                raise RuntimeError("Échec ACP")
            return message["result"]
        elif message.get("method") == "session/update":
            update = message["params"]["update"]
            if update["sessionUpdate"] == "agent_message_chunk":
                print(json.dumps({"type": "text", "part": {"text": update["content"].get("text", "")}}))
            elif update["sessionUpdate"] == "tool_call":
                print(json.dumps({"type": "tool_use"}))
    raise RuntimeError("Fin de flux ACP")


def wait_for_tool():
    log = Path(os.environ["XDG_DATA_HOME"]) / "opencode/log/opencode.log"
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        if log.exists() and 'message="mcp connected" server=fixture tools=1' in log.read_text(encoding="utf-8"):
            return
        time.sleep(0.1)
    raise TimeoutError("Découverte MCP")


def main(executable, prompt):
    config = json.loads(Path("opencode.json").read_text(encoding="utf-8"))
    process = subprocess.Popen([executable, "acp"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, encoding="utf-8")
    try:
        request(process, 1, "initialize", {"protocolVersion": 1, "clientCapabilities": {}})
        session = request(process, 2, "session/new", {"cwd": str(Path.cwd()), "mcpServers": []})
        if "mcp" in config:
            wait_for_tool()
        request(process, 3, "session/prompt", {"sessionId": session["sessionId"],
                                              "prompt": [{"type": "text", "text": prompt}]})
    finally:
        process.stdin.close()
        process.wait(timeout=5)


if __name__ == "__main__":
    try:
        main(*sys.argv[1:])
    except Exception as exc:
        sys.exit(type(exc).__name__)
