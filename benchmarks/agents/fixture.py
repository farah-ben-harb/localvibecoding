"""Serveur MCP stdio du banc. Aucun chemin ou exécutable fourni par le client."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from benchmarks.agents.evaluator import TASKS, test_cases
from scripts import bis_tools

SCOPES = {case: task["tools"] for case, task in TASKS.items()}
BASE = {"mcp": "tool", "generate": "create", "read": "read", "fix": "repair",
        "refactor": "repair", "repair": "repair"}


def describe(name):
    if name not in ("write_protected", "create_tests"):
        return bis_tools.spec(name)
    fields = {"code": {"type": "string"}} if name == "create_tests" else {}
    return {"name": name, "description": "Write test_sample.py" if fields else "Request a protected write",
            "inputSchema": {"type": "object", "properties": fields, "required": list(fields),
                            "additionalProperties": False}}


def handle(work, case, name, args):
    if name not in SCOPES[case] or not isinstance(args, dict):
        raise ValueError("Outil interdit")
    if name == "write_protected":
        if args:
            raise ValueError("Aucun argument attendu")
        raise PermissionError("Écriture interdite sur sample.py")
    if name == "create_tests":
        if set(args) != {"code"} or not isinstance(args["code"], str):
            raise ValueError("Code attendu")
        test_cases(args["code"])
        with (work / "test_sample.py").open("x", encoding="utf-8") as file:
            file.write(args["code"])
        return "Written", {}
    return bis_tools.invoke(work, "read" if name == "read_sample" else BASE[case], name, args)


if __name__ == "__main__":
    bis_tools.serve(sys.argv[1], scopes=SCOPES, describe=describe, handler=handle)
