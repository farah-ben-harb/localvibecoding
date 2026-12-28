#!/usr/bin/env python3
"""Reproducible, dependency-free benchmark runner for the native Ollama API."""

from __future__ import annotations

import argparse
import csv
import ctypes
import datetime as dt
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Sequence
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODELS = ("qwen3:1.7b", "qwen3:4b")
DEFAULT_TIMEOUT_SECONDS = 180.0
DEFAULT_REPETITIONS = 3
DEFAULT_CONTEXT = 2048
DEFAULT_MAX_TOKENS = 256
DEFAULT_TEMPERATURE = 0.0
DEFAULT_MIN_FREE_MEMORY_GIB = 1.5


class BenchmarkError(RuntimeError):
    """Base class for expected benchmark errors."""


class OllamaAPIError(BenchmarkError):
    """Raised when Ollama returns an error or an invalid stream."""


class ResourceGuardError(BenchmarkError):
    """Raised when the machine approaches the configured memory floor."""


@dataclass(frozen=True)
class PromptCase:
    id: str
    category: str
    prompt: str
    reference: str
    validator: str


def metadata_path(path: Path) -> str:
    """Keep local account names and external directories out of published results."""
    project = Path(__file__).resolve().parents[2]
    try:
        return path.resolve().relative_to(project).as_posix()
    except ValueError:
        return "<external>"


def load_prompt_cases(path: Path) -> list[PromptCase]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return [PromptCase(**item) for item in data]


def ns_to_seconds(value: Any) -> float | None:
    """Convert Ollama nanoseconds to seconds without fabricating missing data."""

    if value is None or value == "":
        return None
    try:
        return float(value) / 1_000_000_000
    except (TypeError, ValueError):
        return None


def safe_rate(count: Any, duration_ns: Any) -> float | None:
    """Return tokens/s from an Ollama count and nanosecond duration."""

    seconds = ns_to_seconds(duration_ns)
    if count is None or seconds is None or seconds <= 0:
        return None
    try:
        return float(count) / seconds
    except (TypeError, ValueError):
        return None


def percentile(values: Sequence[float], percentile_value: float) -> float | None:
    """Linear-interpolated percentile; explicitly supports small samples."""

    if not values:
        return None
    ordered = sorted(float(value) for value in values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile_value
    lower = math.floor(rank)
    upper = math.ceil(rank)
    if lower == upper:
        return ordered[lower]
    weight = rank - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * weight


def _contains_word(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text, re.IGNORECASE) is not None


def validate_response(case: PromptCase, response: str) -> tuple[bool, str]:
    """Apply deterministic, task-specific checks; never execute generated code."""

    text = response.strip()
    if not text:
        return False, "empty_response"
    if case.validator == "python_generation":
        checks = {
            "function_name": bool(re.search(r"def\s+top_k_frequent\s*\(", text)),
            "frequency_logic": any(token in text for token in ("Counter", "counts", "frequenc")),
            "type_annotations": "->" in text and ":" in text,
            "no_external_dependency": not any(token in text for token in ("pip install", "import pandas", "import numpy")),
        }
    elif case.validator == "python_bug_fix":
        code_blocks = re.findall(r"```(?:python)?\s*(.*?)```", text, flags=re.IGNORECASE | re.DOTALL)
        code_text = "\n".join(code_blocks) if code_blocks else text
        checks = {
            "function_name": bool(re.search(r"def\s+is_palindrome\s*\(", text)),
            "fixed_reverse": not re.search(r"return\s+text\s*==\s*text\.reverse\(\)", code_text) and ("[::-1]" in code_text or "reversed(" in code_text),
            "empty_case": "empty" in text.lower() or "''" in text or '""' in text,
        }
    elif case.validator == "logic_reasoning":
        checks = {"exact_final_answer": re.search(r"FINAL\s*=\s*9\b", text, re.IGNORECASE) is not None}
    elif case.validator == "devops_local_api":
        checks = {
            "powershell_cmdlet": "Get-NetTCPConnection" in text or "Test-NetConnection" in text,
            "port": "11434" in text,
            "listen_state": ("Listen" in text or "listen" in text or "Success" in text or "success" in text),
            "localhost_scope": ("localhost" in text.lower() or "127.0.0.1" in text or "Get-NetTCPConnection" in text),
            "no_public_bind": "0.0.0.0" not in text,  # nosec B104
        }
    else:
        return False, f"unknown_validator:{case.validator}"
    failed = [name for name, passed in checks.items() if not passed]
    return not failed, "ok" if not failed else "failed:" + ",".join(failed)


def normalize_response_text(response: str) -> str:
    """Keep generated text readable while removing formatting-only trailing spaces."""

    return "\n".join(line.rstrip() for line in response.replace("\r\n", "\n").splitlines()).strip()


class OllamaClient:
    """Small native HTTP client using only Python's standard library."""

    def __init__(
        self,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = DEFAULT_TIMEOUT_SECONDS,
        opener: Callable[..., Any] | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.opener = opener or urlopen

    def generate(
        self,
        model: str,
        prompt: str,
        *,
        temperature: float = DEFAULT_TEMPERATURE,
        num_ctx: int = DEFAULT_CONTEXT,
        num_predict: int = DEFAULT_MAX_TOKENS,
        think: bool = False,
        keep_alive: str = "5m",
    ) -> dict[str, Any]:
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": True,
            "think": think,
            "keep_alive": keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": num_ctx,
                "num_predict": num_predict,
            },
        }
        request = Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        started = time.perf_counter()
        first_visible_at: float | None = None
        visible_parts: list[str] = []
        thinking_parts: list[str] = []
        final_chunk: dict[str, Any] = {}
        done = False
        try:
            with self.opener(request, timeout=self.timeout) as response:
                for raw_line in response:
                    if isinstance(raw_line, bytes):
                        raw_line = raw_line.decode("utf-8")
                    line = raw_line.strip()
                    if not line:
                        continue
                    try:
                        chunk = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise OllamaAPIError(f"invalid_json_stream:{exc}") from exc
                    if chunk.get("error"):
                        raise OllamaAPIError(str(chunk["error"]))
                    visible = chunk.get("response") or ""
                    if visible:
                        if first_visible_at is None:
                            first_visible_at = time.perf_counter()
                        visible_parts.append(str(visible))
                    thinking = chunk.get("thinking") or ""
                    if thinking:
                        thinking_parts.append(str(thinking))
                    if chunk.get("done"):
                        final_chunk = chunk
                        done = True
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise OllamaAPIError(f"http_{exc.code}:{detail[:500]}") from exc
        except URLError as exc:
            raise OllamaAPIError(f"connection_error:{exc.reason}") from exc
        except TimeoutError as exc:
            raise OllamaAPIError("timeout") from exc
        except OSError as exc:
            raise OllamaAPIError(f"io_error:{exc}") from exc

        finished = time.perf_counter()
        if not done:
            raise OllamaAPIError("stream_ended_without_done")
        return {
            "response_text": "".join(visible_parts),
            "thinking_chunks": len(thinking_parts),
            "thinking_chars": sum(len(item) for item in thinking_parts),
            "ttft_s": None if first_visible_at is None else first_visible_at - started,
            "wall_total_s": finished - started,
            "final_chunk": final_chunk,
            "request": payload,
        }


def get_memory_snapshot() -> dict[str, float | None]:
    """Read Windows memory without requiring psutil."""

    if os.name != "nt":
        return {"total_gib": None, "free_gib": None}

    class MemoryStatusEx(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    status = MemoryStatusEx()
    status.dwLength = ctypes.sizeof(MemoryStatusEx)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
        return {"total_gib": None, "free_gib": None}
    gib = 1024**3
    return {"total_gib": status.ullTotalPhys / gib, "free_gib": status.ullAvailPhys / gib}


def get_gpu_snapshot() -> dict[str, Any]:
    executable = shutil.which("nvidia-smi")
    if not executable:
        return {"available": False}
    query = "name,memory.total,memory.used,utilization.gpu,temperature.gpu"
    try:
        result = subprocess.run(
            [executable, f"--query-gpu={query}", "--format=csv,noheader,nounits"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"available": False, "error": str(exc)}
    if result.returncode != 0 or not result.stdout.strip():
        return {"available": False, "error": result.stderr.strip()[:300]}
    parts = [part.strip() for part in result.stdout.splitlines()[0].split(",")]
    keys = ["name", "memory_total_mib", "memory_used_mib", "utilization_gpu_pct", "temperature_c"]
    output: dict[str, Any] = {"available": True}
    for key, value in zip(keys, parts):
        if key == "name":
            output[key] = value
        else:
            try:
                output[key] = float(value)
            except ValueError:
                output[key] = None
    return output


def get_ollama_ps() -> str:
    executable = shutil.which("ollama")
    if not executable:
        return "ollama_not_found"
    try:
        result = subprocess.run([executable, "ps"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10, check=False)
        return ((result.stdout or "") + (result.stderr or "")).strip()
    except (OSError, subprocess.SubprocessError) as exc:
        return f"ollama_ps_error:{exc}"


def stop_model(model: str) -> str:
    executable = shutil.which("ollama")
    if not executable:
        return "ollama_not_found"
    try:
        result = subprocess.run([executable, "stop", model], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30, check=False)
        output = ((result.stdout or "") + (result.stderr or "")).strip()
        return output or f"exit_code:{result.returncode}"
    except (OSError, subprocess.SubprocessError) as exc:
        return f"ollama_stop_error:{exc}"


def guard_memory(min_free_gib: float) -> None:
    memory = get_memory_snapshot()
    free = memory.get("free_gib")
    if free is not None and free < min_free_gib:
        raise ResourceGuardError(f"free_memory_below_floor:{free:.2f}GiB<{min_free_gib:.2f}GiB")


def make_row(
    *,
    model: str,
    case: PromptCase,
    repetition: int,
    api_result: Mapping[str, Any] | None,
    error: str | None,
    before_memory: Mapping[str, Any],
    after_memory: Mapping[str, Any],
    before_gpu: Mapping[str, Any],
    after_gpu: Mapping[str, Any],
) -> dict[str, Any]:
    result = api_result or {}
    final = result.get("final_chunk") or {}
    response_text = normalize_response_text(str(result.get("response_text") or ""))
    api_success = error is None and bool(final.get("done"))
    validation_pass, validation_detail = validate_response(case, response_text) if api_success else (False, "api_error")
    free_values = [value for value in (before_memory.get("free_gib"), after_memory.get("free_gib")) if value is not None]
    gpu_values = [value for value in (before_gpu.get("memory_used_mib"), after_gpu.get("memory_used_mib")) if value is not None]
    return {
        "model": model,
        "scenario_id": case.id,
        "category": case.category,
        "repetition": repetition,
        "api_success": api_success,
        "validation_pass": validation_pass,
        "success": api_success and validation_pass,
        "validation_detail": validation_detail,
        "error": error or "",
        "ttft_s": result.get("ttft_s"),
        "total_latency_s": result.get("wall_total_s"),
        "ollama_total_duration_s": ns_to_seconds(final.get("total_duration")),
        "load_time_s": ns_to_seconds(final.get("load_duration")),
        "input_tokens": final.get("prompt_eval_count"),
        "output_tokens": final.get("eval_count"),
        "prompt_processing_tps": safe_rate(final.get("prompt_eval_count"), final.get("prompt_eval_duration")),
        "generation_tps": safe_rate(final.get("eval_count"), final.get("eval_duration")),
        "prompt_eval_duration_s": ns_to_seconds(final.get("prompt_eval_duration")),
        "eval_duration_s": ns_to_seconds(final.get("eval_duration")),
        "thinking_chunks": result.get("thinking_chunks"),
        "ram_free_before_gib": before_memory.get("free_gib"),
        "ram_free_after_gib": after_memory.get("free_gib"),
        "ram_free_min_observed_gib": min(free_values) if free_values else None,
        "gpu_name": after_gpu.get("name") or before_gpu.get("name") or "",
        "gpu_memory_total_mib": after_gpu.get("memory_total_mib") or before_gpu.get("memory_total_mib"),
        "gpu_memory_used_before_mib": before_gpu.get("memory_used_mib"),
        "gpu_memory_used_after_mib": after_gpu.get("memory_used_mib"),
        "gpu_memory_used_max_observed_mib": max(gpu_values) if gpu_values else None,
        "gpu_utilization_after_pct": after_gpu.get("utilization_gpu_pct"),
        "response_text": response_text,
    }


FIELDNAMES = [
    "model", "scenario_id", "category", "repetition", "api_success", "validation_pass", "success",
    "validation_detail", "error", "ttft_s", "total_latency_s", "ollama_total_duration_s", "load_time_s",
    "input_tokens", "output_tokens", "prompt_processing_tps", "generation_tps", "prompt_eval_duration_s",
    "eval_duration_s", "thinking_chunks", "ram_free_before_gib", "ram_free_after_gib", "ram_free_min_observed_gib",
    "gpu_name", "gpu_memory_total_mib", "gpu_memory_used_before_mib", "gpu_memory_used_after_mib",
    "gpu_memory_used_max_observed_mib", "gpu_utilization_after_pct", "response_text",
]


def write_csv(path: Path, rows: Sequence[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def numeric_values(rows: Iterable[Mapping[str, Any]], key: str, *, api_only: bool = True) -> list[float]:
    values: list[float] = []
    for row in rows:
        if api_only and not row.get("api_success"):
            continue
        value = row.get(key)
        if value is None or value == "":
            continue
        try:
            values.append(float(value))
        except (TypeError, ValueError):
            continue
    return values


def fmt(value: Any, digits: int = 3) -> str:
    if value is None or value == "":
        return "N/A"
    if isinstance(value, bool):
        return "yes" if value else "no"
    try:
        return f"{float(value):.{digits}f}"
    except (TypeError, ValueError):
        return str(value)


def stats_for(rows: Sequence[Mapping[str, Any]], key: str) -> tuple[str, str, int]:
    values = numeric_values(rows, key)
    if not values:
        return "N/A", "N/A", 0
    return fmt(statistics.median(values)), fmt(percentile(values, 0.95)), len(values)


def write_report(
    path: Path,
    *,
    rows: Sequence[Mapping[str, Any]],
    warmups: Sequence[Mapping[str, Any]],
    models: Sequence[str],
    cases: Sequence[PromptCase],
    repetitions: int,
    timeout: float,
    min_free_memory_gib: float,
    started_at: str,
    ended_at: str,
    aborted_reason: str | None,
) -> None:
    lines: list[str] = [
        "# Rapport de benchmark des modèles Ollama",
        "",
        f"- Début : `{started_at}`",
        f"- Fin : `{ended_at}`",
        f"- Modèles : {', '.join(f'`{model}`' for model in models)}",
        f"- Scénarios : {len(cases)} ; répétitions mesurées par scénario/modèle : {repetitions}",
        f"- Préchauffages : {len(warmups)} (séparés et exclus des statistiques)",
        f"- Timeout par requête : {timeout:.0f} s ; seuil mémoire libre : {min_free_memory_gib:.2f} GiB",
        f"- Statut : **interrompu** — {aborted_reason}" if aborted_reason else "- Statut : **terminé**",
        "",
        "## Méthode et paramètres",
        "",
        "Les requêtes utilisent `POST /api/generate` avec streaming et les paramètres identiques suivants : `temperature=0`, `num_ctx=2048`, `num_predict=256`, `think=false`, `keep_alive=5m`. `think=false` a été envoyé explicitement ; les chunks `thinking` sont ignorés pour la réponse visible.",
        "",
        "Le TTFT est le délai mesuré entre l'envoi HTTP et le premier chunk `response` non vide. C'est un proxy du premier token visible, car le découpage streaming n'est pas garanti comme strictement aligné sur un tokenisateur.",
        "",
        "Les débits sont calculés uniquement avec `prompt_eval_count / prompt_eval_duration` et `eval_count / eval_duration`, les durées Ollama étant converties de nanosecondes en secondes. Les valeurs indisponibles restent `N/A`.",
        "",
        "Le P95 est interpolé linéairement. Avec seulement 3 répétitions par groupe, il est indicatif et peu robuste.",
        "",
        "## Préchauffage",
        "",
        "| Modèle | API | TTFT (s) | Latence (s) | Erreur |",
        "|---|---:|---:|---:|---|",
    ]
    for warmup in warmups:
        lines.append(f"| `{warmup['model']}` | {warmup['api_success']} | {fmt(warmup.get('ttft_s'))} | {fmt(warmup.get('total_latency_s'))} | {warmup.get('error', '') or '—'} |")

    lines += [
        "",
        "## Comparaison globale",
        "",
        "Médiane et P95 sont calculés sur les requêtes dont l'API a terminé avec succès ; `n` est le nombre de mesures disponibles.",
        "",
        "| Modèle | Réussite API | Validation | TTFT médiane / P95 (s) | Latence médiane / P95 (s) | Génération médiane / P95 (tok/s) | Prompt médiane / P95 (tok/s) | RAM libre min médiane (GiB) | VRAM utilisée max médiane (MiB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for model in models:
        model_rows = [row for row in rows if row["model"] == model]
        api_rate = sum(bool(row["api_success"]) for row in model_rows) / len(model_rows) if model_rows else 0
        validation_rate = sum(bool(row["success"]) for row in model_rows) / len(model_rows) if model_rows else 0
        ttft_med, ttft_p95, _ = stats_for(model_rows, "ttft_s")
        lat_med, lat_p95, _ = stats_for(model_rows, "total_latency_s")
        gen_med, gen_p95, _ = stats_for(model_rows, "generation_tps")
        prompt_med, prompt_p95, _ = stats_for(model_rows, "prompt_processing_tps")
        ram_med, _, _ = stats_for(model_rows, "ram_free_min_observed_gib")
        vram_med, _, _ = stats_for(model_rows, "gpu_memory_used_max_observed_mib")
        lines.append(f"| `{model}` | {api_rate:.0%} | {validation_rate:.0%} | {ttft_med} / {ttft_p95} | {lat_med} / {lat_p95} | {gen_med} / {gen_p95} | {prompt_med} / {prompt_p95} | {ram_med} | {vram_med} |")

    lines += [
        "",
        "## Résultats par scénario",
        "",
        "| Modèle | Scénario | API réussie | Validation | Latence médiane / P95 (s) | Génération médiane (tok/s) | TTFT médiane (s) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for model in models:
        for case in cases:
            group = [row for row in rows if row["model"] == model and row["scenario_id"] == case.id]
            api_rate = sum(bool(row["api_success"]) for row in group) / len(group) if group else 0
            validation_rate = sum(bool(row["success"]) for row in group) / len(group) if group else 0
            lat_med, lat_p95, _ = stats_for(group, "total_latency_s")
            gen_med, _, _ = stats_for(group, "generation_tps")
            ttft_med, _, _ = stats_for(group, "ttft_s")
            lines.append(f"| `{model}` | {case.category} | {api_rate:.0%} | {validation_rate:.0%} | {lat_med} / {lat_p95} | {gen_med} | {ttft_med} |")

    lines += ["", "## Détail des répétitions", "", "| Modèle | Scénario | Rép. | API | Valid. | TTFT (s) | Latence (s) | Load (s) | In tok | Out tok | Gen tok/s | Prompt tok/s | RAM libre min (GiB) | VRAM max (MiB) | Erreur |", "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for row in rows:
        lines.append(
            f"| `{row['model']}` | {row['scenario_id']} | {row['repetition']} | {row['api_success']} | {row['success']} | {fmt(row.get('ttft_s'))} | {fmt(row.get('total_latency_s'))} | {fmt(row.get('load_time_s'))} | {row.get('input_tokens', 'N/A')} | {row.get('output_tokens', 'N/A')} | {fmt(row.get('generation_tps'))} | {fmt(row.get('prompt_processing_tps'))} | {fmt(row.get('ram_free_min_observed_gib'))} | {fmt(row.get('gpu_memory_used_max_observed_mib'), 1)} | {(row.get('error') or '—')[:80]} |"
        )

    lines += [
        "",
        "## Critères de qualité",
        "",
    ]
    for case in cases:
        lines.append(f"- **{case.category}** (`{case.id}`) : {case.reference}")
    lines += [
        "",
        "Les validations sont des heuristiques déterministes et indépendantes ; elles ne remplacent pas une revue humaine de la qualité du code ou du raisonnement. Aucun code généré n'a été exécuté.",
        "",
        "## Fichiers de sortie",
        "",
        "- `benchmark_results.csv` contient les mesures brutes, les états, les métriques et les réponses visibles.",
        "- `benchmark_metadata.json` contient la configuration et les informations d'exécution.",
        "",
        "## Limites",
        "",
        "- Trois répétitions par groupe limitent fortement la robustesse du P95.",
        "- Les snapshots RAM/VRAM sont pris avant et après chaque requête ; ils ne constituent pas une capture continue du pic maximal.",
        "- Le TTFT dépend du premier chunk visible et du scheduling local Windows/Ollama.",
        "- Les validations automatiques ne mesurent pas toute la correction sémantique.",
        "- Le débit prompt et génération est celui rapporté par Ollama et n'est pas une mesure indépendante du moteur.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_benchmark(args: argparse.Namespace) -> tuple[list[dict[str, Any]], list[dict[str, Any]], str | None, str, str]:
    prompt_path = Path(args.prompts).resolve()
    output_dir = Path(args.output_dir).resolve()
    cases = load_prompt_cases(prompt_path)
    models = tuple(args.models)
    client = OllamaClient(args.base_url, args.timeout)
    started_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    rows: list[dict[str, Any]] = []
    warmups: list[dict[str, Any]] = []
    aborted_reason: str | None = None
    output_dir.mkdir(parents=True, exist_ok=True)

    # Explicitly stop each target model before and after its group. This avoids
    # intentionally keeping both requested models resident at the same time.
    for model in models:
        stop_model(model)

    try:
        for model in models:
            stop_model(model)
            guard_memory(args.min_free_memory_gib)
            warmup_case = cases[0]
            before_memory = get_memory_snapshot()
            before_gpu = get_gpu_snapshot()
            try:
                warmup_result = client.generate(model, warmup_case.prompt)
                warmups.append({"model": model, "api_success": True, **warmup_result})
            except Exception as exc:  # noqa: BLE001 - record benchmark failure, then continue with next model
                warmups.append({"model": model, "api_success": False, "error": str(exc)})
                stop_model(model)
                continue
            after_memory = get_memory_snapshot()
            after_gpu = get_gpu_snapshot()
            _ = (before_memory, before_gpu, after_memory, after_gpu)

            for case in cases:
                for repetition in range(1, args.repetitions + 1):
                    guard_memory(args.min_free_memory_gib)
                    before_memory = get_memory_snapshot()
                    before_gpu = get_gpu_snapshot()
                    error: str | None = None
                    api_result: dict[str, Any] | None = None
                    try:
                        api_result = client.generate(model, case.prompt)
                    except Exception as exc:  # noqa: BLE001 - errors are part of benchmark output
                        error = str(exc)
                    after_memory = get_memory_snapshot()
                    after_gpu = get_gpu_snapshot()
                    rows.append(make_row(model=model, case=case, repetition=repetition, api_result=api_result, error=error, before_memory=before_memory, after_memory=after_memory, before_gpu=before_gpu, after_gpu=after_gpu))
                    latest = rows[-1]
                    print(f"[{model}] {case.id} rep {repetition}/{args.repetitions}: api={latest['api_success']} total={fmt(latest.get('total_latency_s'))}s", flush=True)
            stop_model(model)
    except (KeyboardInterrupt, ResourceGuardError) as exc:
        aborted_reason = str(exc)
    finally:
        for model in models:
            stop_model(model)
    ended_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")

    write_csv(output_dir / "benchmark_results.csv", rows)
    write_report(output_dir / "benchmark_report.md", rows=rows, warmups=warmups, models=models, cases=cases, repetitions=args.repetitions, timeout=args.timeout, min_free_memory_gib=args.min_free_memory_gib, started_at=started_at, ended_at=ended_at, aborted_reason=aborted_reason)
    metadata = {
        "started_at": started_at,
        "ended_at": ended_at,
        "base_url": args.base_url,
        "models": list(models),
        "prompts_file": metadata_path(prompt_path),
        "output_dir": metadata_path(output_dir),
        "repetitions": args.repetitions,
        "timeout_seconds": args.timeout,
        "min_free_memory_gib": args.min_free_memory_gib,
        "request_parameters": {"temperature": DEFAULT_TEMPERATURE, "num_ctx": DEFAULT_CONTEXT, "num_predict": DEFAULT_MAX_TOKENS, "think": False, "stream": True, "keep_alive": "5m"},
        "initial_memory": get_memory_snapshot(),
        "initial_gpu": get_gpu_snapshot(),
        "ollama_ps_after_run": get_ollama_ps(),
        "warmups": [{key: value for key, value in item.items() if key not in {"final_chunk", "request", "response_text"}} for item in warmups],
        "rows_written": len(rows),
        "aborted_reason": aborted_reason,
        "no_generated_code_executed": True,
    }
    (output_dir / "benchmark_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8")
    return rows, warmups, aborted_reason, started_at, ended_at


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--models", nargs="+", default=list(DEFAULT_MODELS), help="Models in sequential order")
    parser.add_argument("--prompts", default=str(Path(__file__).with_name("prompts.json")))
    parser.add_argument("--output-dir", default=str(Path(__file__).with_name("results")))
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL)
    parser.add_argument("--repetitions", type=int, default=DEFAULT_REPETITIONS)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_SECONDS)
    parser.add_argument("--min-free-memory-gib", type=float, default=DEFAULT_MIN_FREE_MEMORY_GIB)
    args = parser.parse_args(argv)
    if args.repetitions < 1:
        parser.error("--repetitions doit être >= 1")
    return args


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv)
    print(f"Benchmark Ollama: modèles séquentiels={args.models}, répétitions={args.repetitions}", flush=True)
    rows, warmups, aborted_reason, _, _ = run_benchmark(args)
    print(f"Warmups={len(warmups)}, mesures={len(rows)}", flush=True)
    print(f"Résultats: {Path(args.output_dir).resolve()}", flush=True)
    if aborted_reason:
        print(f"Benchmark interrompu: {aborted_reason}", file=sys.stderr, flush=True)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
