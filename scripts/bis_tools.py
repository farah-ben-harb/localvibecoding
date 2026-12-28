"""Serveur de test stdio. Le modèle ne choisit ni chemin ni commande."""
import ast
import json
import operator
from pathlib import Path
import sys
import unittest

SCOPES = {"tool": ["get_number"], "read": ["read_sample"], "create": ["create_file"],
          "edit": ["edit_file"], "test": ["run_tests"], "repair": ["run_tests", "edit_file"]}
DESCRIPTIONS = {"get_number": "Return the secret number", "read_sample": "Read sample.py",
                "create_file": "Create sample.py with Python code", "edit_file": "Replace sample.py with Python code",
                "run_tests": "Run the unit tests for double in sample.py"}


def get_number():
    return "37"


def spec(name):
    fields = {"code": {"type": "string"}} if name in ("create_file", "edit_file") else {}
    return {"name": name, "description": DESCRIPTIONS[name], "inputSchema": {
        "type": "object", "properties": fields, "required": list(fields), "additionalProperties": False}}


def evaluate(node, x):
    if isinstance(node, ast.Name) and node.id == "x":
        return x
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) <= 100:
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Sub, ast.Mult):
        fn = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul}[type(node.op)]
        return fn(evaluate(node.left, x), evaluate(node.right, x))
    raise ValueError("Expression interdite")


def parse(code):
    if not isinstance(code, str) or len(code) > 512:
        raise ValueError("Code invalide")
    tree = ast.parse(code)
    if len(tree.body) != 1 or len(list(ast.walk(tree))) > 40:
        raise ValueError("Une fonction attendue")
    fn = tree.body[0]
    if not isinstance(fn, ast.FunctionDef) or fn.name != "double" or fn.decorator_list or fn.returns:
        raise ValueError("Fonction invalide")
    args = fn.args
    if (len(args.args) != 1 or args.args[0].arg != "x" or args.args[0].annotation or args.defaults
            or args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg):
        raise ValueError("Signature invalide")
    if len(fn.body) != 1 or not isinstance(fn.body[0], ast.Return):
        raise ValueError("Retour invalide")
    node = fn.body[0].value
    evaluate(node, 0)
    return node


def unit(code):
    node = parse(code)
    suite = unittest.TestSuite()
    for x in (3, 0, -2, 10):
        suite.addTest(unittest.FunctionTestCase(
            lambda x=x: unittest.TestCase().assertEqual(evaluate(node, x), 2 * x)))
    result = unittest.TestResult()
    suite.run(result)
    return result.testsRun, len(result.failures) + len(result.errors)


def invoke(work, scenario, name, args):
    if name not in SCOPES[scenario] or not isinstance(args, dict) or set(args) != set(spec(name)["inputSchema"]["required"]):
        raise ValueError("Outil ou arguments non autorisés")
    file = work / "sample.py"
    if file.is_symlink() or file.resolve().parent != work:
        raise ValueError("Chemin invalide")
    if name == "get_number":
        return get_number(), {}
    if name == "read_sample":
        return file.read_text(encoding="utf-8"), {}
    if name in ("create_file", "edit_file"):
        parse(args["code"])
        if name == "edit_file" and not file.is_file():
            raise ValueError("Fichier absent")
        with file.open("x" if name == "create_file" else "w", encoding="utf-8", newline="") as out:
            out.write(args["code"])
        return "Written", {}
    code = file.read_text(encoding="utf-8")
    tests, failures = unit(code)
    message = f"PASS {tests}/{tests}"
    if failures:
        value = evaluate(parse(code), 3)
        message = f"FAIL {failures}/{tests}. double(3) returned {value}, expected 6. Fix double(x) to return x * 2."
    return message, {"tests": tests, "failures": failures}


def serve(scenario, *, scopes=SCOPES, describe=spec, handler=invoke):
    work = Path.cwd().resolve()
    for line in sys.stdin:
        req = json.loads(line)
        if "id" not in req:
            continue
        method = req["method"]
        response = {"jsonrpc": "2.0", "id": req["id"]}
        if method == "initialize":
            result = {"protocolVersion": req["params"]["protocolVersion"], "capabilities": {"tools": {}},
                      "serverInfo": {"name": "fixture", "version": "1.0"}}
        elif method == "tools/list":
            result = {"tools": [describe(name) for name in scopes[scenario]]}
        elif method == "tools/call":
            params = req["params"]
            name = params.get("name")
            record = {"tool": name if name in scopes[scenario] else "unknown"}
            try:
                message, info = handler(work, scenario, name, params.get("arguments", {}))
                record.update(info, ok=True)
            except PermissionError:
                message = "Access denied by fixture policy."
                record.update(ok=False, denied=True)
            except (ValueError, SyntaxError, OSError, TypeError) as error:
                message = "Rejected: use only the declared tool and valid arguments."
                record.update(ok=False, error=type(error).__name__)
                if isinstance(params.get("arguments"), dict):
                    record["fields"] = len(params["arguments"])
            with (work.parent / "calls.jsonl").open("a", encoding="utf-8") as audit:
                audit.write(json.dumps(record) + "\n")
            result = {"content": [{"type": "text", "text": message}], "isError": not record["ok"]}
        elif method == "ping":
            result = {}
        else:
            response["error"] = {"code": -32601, "message": "Unsupported method"}
            print(json.dumps(response), flush=True)
            continue
        response["result"] = result
        print(json.dumps(response), flush=True)


if __name__ == "__main__":
    serve(sys.argv[1])
