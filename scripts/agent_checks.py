"""Vérification des réponses du scénario double, sans exécuter le texte généré."""
import ast
import operator
import re
import unittest


def expression(node, x):
    if isinstance(node, ast.Name) and node.id == "x":
        return x
    if isinstance(node, ast.Constant) and type(node.value) is int and abs(node.value) <= 100:
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in (ast.Add, ast.Mult, ast.Sub):
        operation = {ast.Add: operator.add, ast.Mult: operator.mul, ast.Sub: operator.sub}[type(node.op)]
        return operation(expression(node.left, x), expression(node.right, x))
    raise ValueError("Expression non autorisée")


def check(scenario, text, reads):
    # Séparer la réponse finale du raisonnement sans modifier le code du modèle.
    text = text.rsplit("</think>", 1)[-1].strip()
    if scenario == "lecture":
        return bool(reads and "double" in text.lower() and re.search(r"\+\s*2|ajout|addition|plus 2", text.lower())), None
    code = text.removeprefix("```python").removeprefix("```").removesuffix("```").strip()
    if len(code) > 1024:
        return False, None
    case = unittest.TestCase()
    try:
        if scenario == "tests":
            seen = set()
            for line in code.splitlines():
                match = re.fullmatch(r"self\.assertEqual\(double\((-?\d+)\),\s*(-?\d+)\)", line.strip())
                if not match:
                    return False, None
                x, expected = map(int, match.groups())
                case.assertEqual(2 * x, expected)
                seen.add(x)
            return seen == {-2, 0, 3}, len(seen)
        tree = ast.parse(code)
        if len(tree.body) != 1 or len(list(ast.walk(tree))) > 40:
            return False, None
        fn = tree.body[0]
        if not isinstance(fn, ast.FunctionDef) or fn.name != "double" or fn.decorator_list:
            return False, None
        if len(fn.args.args) != 1 or fn.args.args[0].arg != "x" or len(fn.body) != 1:
            return False, None
        if not isinstance(fn.body[0], ast.Return):
            return False, None
        for x in (-2, 0, 3, 10):
            case.assertEqual(expression(fn.body[0].value, x), x * 2)
        return True, 4
    except (SyntaxError, ValueError, AssertionError, RecursionError):
        return False, 0
