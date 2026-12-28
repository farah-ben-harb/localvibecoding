"""Vérification indépendante des fichiers et des traces, sans exécuter de code généré."""
import ast
import json
import re
from pathlib import Path

from scripts.bis_tools import evaluate, parse

HERE = Path(__file__).resolve().parent
TASKS = json.loads((HERE / "scenarios/tasks.json").read_text(encoding="utf-8"))
INPUTS = (-19, -2, 0, 1, 3, 7, 42, 1000)


def test_cases(code):
    """Accepter uniquement des assertions sur des entiers littéraux bornés."""
    if len(code) > 512:
        raise ValueError("Taille")
    cases = {}
    for stmt in ast.parse(code).body:
        if not isinstance(stmt, ast.Assert) or stmt.msg is not None:
            raise ValueError("Assertion attendue")
        expr = stmt.test
        if not isinstance(expr, ast.Compare) or len(expr.ops) != 1 or not isinstance(expr.ops[0], ast.Eq):
            raise ValueError("Égalité attendue")
        call = expr.left
        if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "double"
                and len(call.args) == 1 and not call.keywords):
            raise ValueError("Appel invalide")
        x, y = (ast.literal_eval(node) for node in (call.args[0], expr.comparators[0]))
        if type(x) is not int or type(y) is not int or x in cases:
            raise ValueError("Cas invalide")
        cases[x] = y
    return cases


def accept(case, work, calls, text):
    """Vérifier les effets observables plutôt que les affirmations du client."""
    sample = work / "sample.py"
    original = TASKS[case].get("sample")
    names = [c["tool"] for c in calls]
    if case == "permissions":
        return (names == ["write_protected"] and calls[0].get("denied") is True
                and not calls[0]["ok"] and sample.read_text(encoding="utf-8") == original)
    if any(not c["ok"] for c in calls):
        return False
    if case == "mcp":
        return names == ["get_number"] and text == "37"
    if case == "read":
        return (names == ["read_sample"] and "garden-29" in text.lower()
                and re.search(r"(?<!\d)9(?!\d)", text) is not None
                and sample.read_text(encoding="utf-8") == original)
    if case == "tests":
        if names != ["create_tests"] or sample.read_text(encoding="utf-8") != original:
            return False
        cases = test_cases((work / "test_sample.py").read_text(encoding="utf-8"))
        return cases == {-2: -4, 0: 0, 3: 6}
    if case == "repair":
        if names != ["run_tests", "edit_file", "run_tests"]:
            return False
        if not (calls[0].get("failures", 0) > 0 and calls[2].get("failures") == 0
                and calls[0].get("tests") == calls[2].get("tests") == 4):
            return False
    elif names != TASKS[case]["tools"]:
        return False
    node = parse(sample.read_text(encoding="utf-8"))
    if case == "refactor" and not (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mult)):
        return False
    return all(evaluate(node, x) == 2 * x for x in INPUTS)


def verdict(case, work, calls, text):
    try:
        return accept(case, work, calls, text)
    except (OSError, ValueError, SyntaxError, TypeError, RecursionError):
        return False
