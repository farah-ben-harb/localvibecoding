#!/usr/bin/env python3
"""Merge separate sequential model runs into the canonical benchmark outputs."""

from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

from benchmark_runner import (
    PromptCase,
    load_prompt_cases,
    metadata_path,
    normalize_response_text,
    validate_response,
    write_csv,
    write_report,
)


def read_rows(path: Path, cases: dict[str, PromptCase]) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            api_success = row.get("api_success", "").lower() == "true"
            response_text = normalize_response_text(row.get("response_text", ""))
            row["response_text"] = response_text
            case = cases[row["scenario_id"]]
            valid, detail = validate_response(case, response_text) if api_success else (False, "api_error")
            row["api_success"] = api_success
            row["validation_pass"] = valid
            row["success"] = api_success and valid
            row["validation_detail"] = detail
            rows.append(row)
    return rows


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--first-run", required=True, type=Path)
    parser.add_argument("--second-run", required=True, type=Path)
    parser.add_argument("--prompts", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cases_list = load_prompt_cases(args.prompts)
    cases = {case.id: case for case in cases_list}
    first_rows = read_rows(args.first_run / "benchmark_results.csv", cases)
    second_rows = read_rows(args.second_run / "benchmark_results.csv", cases)
    # A second run is authoritative for a repeated model/scenario/repetition
    # key; this removes rows left by an interrupted attempt.
    by_key = {(str(row["model"]), str(row["scenario_id"]), int(str(row["repetition"]))) : row for row in first_rows}
    by_key.update({(str(row["model"]), str(row["scenario_id"]), int(str(row["repetition"]))) : row for row in second_rows})
    rows = list(by_key.values())
    rows.sort(key=lambda row: (str(row["model"]), str(row["scenario_id"]), int(str(row["repetition"]))))

    first_metadata = json.loads((args.first_run / "benchmark_metadata.json").read_text(encoding="utf-8"))
    second_metadata = json.loads((args.second_run / "benchmark_metadata.json").read_text(encoding="utf-8"))
    args.output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(args.output_dir / "benchmark_results.csv", rows)
    write_report(
        args.output_dir / "benchmark_report.md",
        rows=rows,
        warmups=first_metadata.get("warmups", []) + second_metadata.get("warmups", []),
        models=["qwen3:1.7b", "qwen3:4b"],
        cases=cases_list,
        repetitions=3,
        timeout=float(first_metadata.get("timeout_seconds", 180)),
        min_free_memory_gib=float(first_metadata.get("min_free_memory_gib", 1.5)),
        started_at=min(first_metadata.get("started_at", ""), second_metadata.get("started_at", "")),
        ended_at=max(first_metadata.get("ended_at", ""), second_metadata.get("ended_at", "")),
        aborted_reason=None,
    )
    combined_metadata = {
        "run_type": "combined_sequential_runs",
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "models": ["qwen3:1.7b", "qwen3:4b"],
        "prompts_file": metadata_path(args.prompts),
        "output_dir": metadata_path(args.output_dir),
        "repetitions": 3,
        "request_parameters": first_metadata.get("request_parameters", {}),
        "source_runs": [metadata_path(args.first_run), metadata_path(args.second_run)],
        "rows_written": len(rows),
        "api_errors": sum(not bool(row["api_success"]) for row in rows),
        "quality_successes": sum(bool(row["success"]) for row in rows),
        "no_generated_code_executed": True,
    }
    (args.output_dir / "benchmark_metadata.json").write_text(json.dumps(combined_metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Merged {len(rows)} rows into {args.output_dir.resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
