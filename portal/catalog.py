"""Catalogue local et mesures historiques. Les CSV restent hors de l’API."""
import csv
import json
from pathlib import Path
from statistics import median
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from .auth import current
from .store import MODELS

router = APIRouter(prefix="/api")
RESULTS = Path(__file__).resolve().parents[1] / "benchmarks/models/results"
DESCRIPTIONS = {
    MODELS[0]: ("Modèle compact pour les questions courtes et les tâches de code ciblées.",
                "Appel et retour d’outil observés avec OpenCode."),
    MODELS[1]: ("Modèle plus volumineux pour les tâches de raisonnement et de code.",
                "Définition acceptée. Cycle complet non validé avec Claude Code."),
}


def benchmark(model, folder=RESULTS):
    try:
        date = json.loads((folder / "benchmark_metadata.json").read_text(encoding="utf-8"))["created_at"][:10]
        with (folder / "benchmark_results.csv").open(encoding="utf-8-sig", newline="") as stream:
            rows = [r for r in csv.DictReader(stream) if r["model"] == model]
        if not rows:
            return None
        successful = [r for r in rows if r["api_success"] == "True"]

        def measure(field):
            values = [float(r[field]) for r in successful if r.get(field)]
            return round(median(values), 3) if values else None

        return {"date": date, "samples": len(rows), "tokens": measure("generation_tps"),
                "ttft": measure("ttft_s"), "latency": measure("total_latency_s"),
                "quality": 100 * sum(r["validation_pass"] == "True" for r in rows) / len(rows),
                "success": 100 * len(successful) / len(rows)}
    except (OSError, KeyError, ValueError, TypeError, csv.Error):
        return None


@router.get("/models")
def catalog(request: Request, user: Annotated[dict, Depends(current)]):
    state = request.app.state
    allowed = state.models if user["role"] == "admin" else user["models"]
    available = state.gateway.available() if state.mode == "simulation" else None
    result = []
    for alias in allowed:
        if alias not in state.models:
            continue
        model = alias.replace("local-qwen-", "qwen3:")
        description, tools = DESCRIPTIONS[alias]
        result.append({"alias": alias, "name": model, "description": description, "tools": tools,
                       "context": state.engine["context"] if state.engine else 4096,
                       "engine": "vLLM" if state.engine else "Ollama", "available": alias in available if available is not None else None,
                       "benchmark": None if state.engine else benchmark(model)})
    return result
