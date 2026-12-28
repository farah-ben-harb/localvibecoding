"""Coût du schéma MCP sur une requête identique, sans exécuter les outils."""
import json
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mcp_servers.server import specification
from scripts.check_gateway import CHAT, request
from scripts.diagnose_agents import MODEL, Monitor, exclusive_run, memory, temporary_key
from scripts.vault import read


def measure(key):
    payload = {"model": MODEL, "messages": [{"role": "user", "content": "Reply OK. /no_think"}],
               "temperature": 0, "max_tokens": 1, "stream": False}
    for name in (None, "get_project_summary", "read_project_documentation", "get_pull_request_details"):
        if memory() < 2048:
            raise MemoryError
        if name:
            tool = specification(name)
            payload["tools"] = [{"type": "function", "function": {
                "name": name, "description": tool.description, "parameters": tool.input_schema}}]
        with Monitor() as monitor:
            status, data, _ = request(CHAT, key, payload)
        if status != 200 or monitor.critical:
            raise RuntimeError("Mesure interrompue")
        count = data["usage"]["prompt_tokens"]
        if name is None:
            reference = count
        print(json.dumps({"tool": name, "input": count, "extra": count - reference,
                          "output": data["usage"]["completion_tokens"], "free_min": monitor.min_free}), flush=True)


if __name__ == "__main__":
    try:
        with exclusive_run(), temporary_key("calibration", "phase7") as alias:
            measure(read(alias))
    except Exception as exc:
        sys.exit(type(exc).__name__)
