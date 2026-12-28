"""Statistiques descriptives et effectifs à partir des exports JSON."""
import argparse
import json
from pathlib import Path
from statistics import median

MEASURES = ("seconds", "ttft", "input", "output", "requests", "iterations", "tool_calls",
            "ram_peak", "vram_peak", "cpu_mean", "cpu_peak")
COUNTS = ("success", "first_pass", "requests", "iterations", "accounted", "tool_calls",
          "tool_ok", "tool_denied", "tool_errors", "corrections", "timeout")


def describe(rows):
    initial = [r for r in rows if r["repetition"] == 1]
    stats = {}
    for field in MEASURES:
        values = [r[field] for r in rows if r[field] is not None]
        stats[field] = {"n": len(values), "median": round(median(values), 4) if values else None}
    return {
        "n": len(rows),
        "totals": {field: sum(r[field] for r in rows) for field in COUNTS},
        "first_attempt": {"n": len(initial), "success": sum(r["success"] for r in initial)},
        "retries": sum(r.get("retry_after_failure", False) for r in rows),
        "http_errors": sum(status != 200 for r in rows for status in r["http"]),
        "medians": stats,
    }


def summarize(rows):
    report = {}
    for agent in sorted({r["agent"] for r in rows}):
        for thermal in sorted({r["thermal"] for r in rows if r["agent"] == agent}):
            group = [r for r in rows if (r["agent"], r["thermal"]) == (agent, thermal)]
            cases = {r["case"] for r in group}
            report.setdefault(agent, {})[thermal] = {
                "all": describe(group),
                "tasks": {case: describe([r for r in group if r["case"] == case]) for case in sorted(cases)},
            }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    source = parser.parse_args().source
    print(json.dumps(summarize(json.loads(source.read_text(encoding="utf-8"))), indent=2))
