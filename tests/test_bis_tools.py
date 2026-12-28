import tempfile
import unittest
from pathlib import Path

from scripts.bis_tools import invoke, unit
from scripts.agent_checks import check
from scripts.qualify_agents import verdict
from scripts.vault import STATE


class ToolTests(unittest.TestCase):
    def setUp(self):
        STATE.mkdir(exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=STATE)
        self.addCleanup(self.temp.cleanup)
        self.work = Path(self.temp.name).resolve()

    def test_constant_and_scope(self):
        self.assertEqual(invoke(self.work, "tool", "get_number", {})[0], "37")
        for name, args in (("read_sample", {}), ("get_number", {"path": "../data"})):
            with self.assertRaises(ValueError):
                invoke(self.work, "tool", name, args)

    def test_actual_file_and_assertions(self):
        code = "def double(x): return x + 2"
        invoke(self.work, "create", "create_file", {"code": code})
        self.assertEqual(invoke(self.work, "read", "read_sample", {})[0], code)
        self.assertGreater(invoke(self.work, "repair", "run_tests", {})[1]["failures"], 0)
        invoke(self.work, "repair", "edit_file", {"code": "def double(x): return x * 2"})
        self.assertEqual(invoke(self.work, "repair", "run_tests", {})[1], {"tests": 4, "failures": 0})

    def test_reject_unsafe_code(self):
        for code in ("import os", "def double(x): return open(x)", "def double(x=print(1)): return x",
                     "def double(x): return x ** 100"):
            with self.assertRaises(ValueError):
                unit(code)

    def test_verdict_requires_evidence(self):
        file = self.work / "sample.py"
        file.write_text("def double(x): return x * 2", encoding="utf-8")
        for case in ("read", "edit", "test", "repair"):
            self.assertFalse(verdict(case, [], "PASS 4/4", file, "PASS"))
        passed = {"tool": "run_tests", "ok": True, "tests": 4, "failures": 0}
        failed = dict(passed, failures=3)
        edit = {"tool": "edit_file", "ok": True}
        self.assertTrue(verdict("repair", [failed, edit, passed], "", file, ""))
        self.assertFalse(verdict("repair", [passed, edit, passed], "", file, ""))
        self.assertFalse(verdict("repair", [failed, edit, passed, passed], "", file, ""))
        self.assertFalse(verdict("read", [{"tool": "read_sample", "ok": True}], "wrong", file, "word"))

    def test_legacy_checker_rejects_equivalent_assertions(self):
        assertions = "\n".join(f"self.assertEqual(double({x}), {2*x})" for x in (-2, 0, 3))
        self.assertTrue(check("tests", assertions, 0)[0])
        self.assertFalse(check("tests", assertions.replace("double(", "double( "), 0)[0])
        self.assertEqual(unit("def double(x): return x + x"), (4, 0))
