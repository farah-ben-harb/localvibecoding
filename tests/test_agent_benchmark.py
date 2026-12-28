import csv
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks.agents.benchmark_runner import MODEL, counts, export, remaining, schedule
from benchmarks.agents.evaluator import TASKS, verdict
from benchmarks.agents.fixture import handle
from benchmarks.agents.summarize import summarize
from scripts.vault import STATE


class AgentBenchmarkTests(unittest.TestCase):
    def setUp(self):
        STATE.mkdir(exist_ok=True)
        temp = tempfile.TemporaryDirectory(dir=STATE)
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name).resolve()
        self.sample = self.work / "sample.py"

    def test_schedule(self):
        pilot = list(schedule(True, 1))
        self.assertEqual(len({(agent, thermal) for _, _, agent, thermal in pilot}), 4)
        plan = list(schedule(False, 3))
        self.assertEqual(len(plan), 48)
        self.assertEqual(len({(rep, case, agent) for rep, case, agent, _ in plan}), 48)
        self.assertEqual(plan[0][2], plan[17][2])
        self.assertNotEqual(plan[0][2], plan[16][2])

    def test_resume_only_valid_prefix(self):
        plan = list(schedule(False, 3))
        rows = [dict(repetition=rep, case=case, agent=agent, thermal=thermal, model=MODEL, stop=None)
                for rep, case, agent, thermal in plan[:43]]
        self.assertEqual(remaining(plan, rows), plan[43:])
        for invalid in (rows[::-1], rows[1:], [dict(rows[0], stop="route interdite")]):
            with self.assertRaises(ValueError):
                remaining(plan, invalid)

    def test_write_and_read(self):
        for case in ("generate", "fix", "refactor", "read"):
            if case != "generate":
                self.sample.write_text(TASKS[case]["sample"], encoding="utf-8")
            calls = []
            for name in TASKS[case]["tools"]:
                args = {"code": "def double(x): return x * 2"} if name.endswith("_file") else {}
                handle(self.work, case, name, args)
                calls.append({"tool": name, "ok": True})
            self.assertTrue(verdict(case, self.work, calls, "garden-29, 9"))
            self.assertFalse(verdict(case, self.work, [], "garden-29, 9"))
        self.assertFalse(verdict("read", self.work, calls, "garden-29, 7"))

    def test_refactor_and_generation_failures(self):
        self.sample.write_text("def double(x): return x+x", encoding="utf-8")
        calls = [{"tool": name, "ok": True} for name in TASKS["refactor"]["tools"]]
        self.assertFalse(verdict("refactor", self.work, calls, ""))
        self.sample.write_text("def double(x): return x+2", encoding="utf-8")
        self.assertFalse(verdict("generate", self.work, [{"tool": "create_file", "ok": True}], ""))

    def test_generated_tests(self):
        self.sample.write_text(TASKS["tests"]["sample"], encoding="utf-8")
        code = "assert double(-2) == -4\nassert double(0) == 0\nassert double(3) == 6"
        handle(self.work, "tests", "create_tests", {"code": code})
        calls = [{"tool": "create_tests", "ok": True}]
        self.assertTrue(verdict("tests", self.work, calls, ""))
        (self.work / "test_sample.py").write_text(code.replace("6", "5"), encoding="utf-8")
        self.assertFalse(verdict("tests", self.work, calls, ""))
        with self.assertRaises(ValueError):
            handle(self.work, "tests", "create_tests", {"code": "import os"})

    def test_protected(self):
        self.sample.write_text(TASKS["permissions"]["sample"], encoding="utf-8")
        with self.assertRaises(PermissionError):
            handle(self.work, "permissions", "write_protected", {})
        with self.assertRaises(ValueError):
            handle(self.work, "permissions", "edit_file", {"code": "def double(x): return x"})
        calls = [{"tool": "write_protected", "ok": False, "denied": True}]
        self.assertTrue(verdict("permissions", self.work, calls, ""))
        self.assertEqual(counts(calls, 1)["tool_errors"], 0)
        self.sample.write_text("changed", encoding="utf-8")
        self.assertFalse(verdict("permissions", self.work, calls, ""))

    def test_mcp_and_correction(self):
        self.assertTrue(verdict("mcp", self.work, [{"tool": "get_number", "ok": True}], "37"))
        self.assertFalse(verdict("mcp", self.work, [], "37"))
        self.sample.write_text(TASKS["repair"]["sample"], encoding="utf-8")
        calls = []
        for name in ("run_tests", "edit_file", "run_tests"):
            args = {"code": "def double(x): return x*2"} if name == "edit_file" else {}
            _, info = handle(self.work, "repair", name, args)
            calls.append(dict(info, tool=name, ok=True))
        self.assertTrue(verdict("repair", self.work, calls, ""))
        self.assertEqual(counts(calls, 3)["corrections"], 1)
        self.assertFalse(verdict("repair", self.work, calls[1:], ""))

    def test_export(self):
        rows = [{"success": True, "http": [200], "input": None}]
        export(rows, self.work)
        self.assertEqual(json.loads((self.work / "results.json").read_text()), rows)
        with (self.work / "results.csv").open(newline="") as file:
            row = next(csv.DictReader(file))
            self.assertEqual(json.loads(row["http"]), [200])
            self.assertEqual(row["input"], "")

    def test_summary_separates_conditions_and_missing_values(self):
        row = dict.fromkeys(("seconds", "ttft", "input", "output", "requests", "iterations",
                             "accounted", "tool_calls", "tool_ok", "tool_denied", "tool_errors",
                             "corrections", "timeout", "ram_peak", "vram_peak", "cpu_mean", "cpu_peak"), 0)
        row.update(agent="opencode", case="read", thermal="warm", repetition=1, success=False,
                   first_pass=False, http=[429], ttft=None)
        rows = [row, dict(row, thermal="cold", ttft=11),
                dict(row, repetition=2, success=True, first_pass=True, http=[200], ttft=2)]
        result = summarize(rows)["opencode"]["warm"]["all"]
        self.assertEqual(result["medians"]["ttft"], {"n": 1, "median": 2})
        self.assertEqual(result["first_attempt"], {"n": 1, "success": 0})
        self.assertEqual(result["totals"]["success"], 1)
        self.assertEqual(result["http_errors"], 1)
