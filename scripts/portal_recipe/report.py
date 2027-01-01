"""Publication exclusive des mesures expurgées de la recette CI."""

import json
import os
from pathlib import Path

from .cluster import Abort


def publish(result, secrets):
    output = Path(os.environ["RUNNER_TEMP"]) / "portal-report"
    output.mkdir(mode=0o700, exist_ok=False)
    result["revision"] = os.environ["GITHUB_SHA"]
    result["run_id"] = int(os.environ["GITHUB_RUN_ID"])
    trace = json.dumps(result, indent=2, ensure_ascii=False)
    lines = [
        "# Recette HTTPS Nginx"
        if result.get("mode") == "edge"
        else "# Restauration isolée PostgreSQL, Redis et portail"
        if result.get("mode") == "recovery"
        else "# Recette E2E CPU du portail"
        if result.get("mode") == "e2e"
        else "# Qualification des quotas LiteLLM",
        "",
        f"Révision `{result['revision']}` · Exécution {result['run_id']}",
        "",
        f"Résultat **{result['status']}** · Phase {result['phase']}",
        "",
        f"Mémoire disponible au départ {result['initial_mib']} Mio, minimum {result['minimum_mib']} Mio.",
        "",
        "| Contrôle | Résultat |",
        "|---|---|",
    ]
    for label, value in result["steps"]:
        if isinstance(value, list) and value and isinstance(value[0], dict):
            continue
        lines.append(f"| {label} | {value} |")
    if result.get("mode") == "e2e":
        lines.extend(
            [
                "",
                "Mesures du runner CPU Ubuntu. Les durées incluent le démarrage des clients.",
            ]
        )
    else:
        lines.extend(
            [
                "",
                "Les paires indiquent le code HTTP et le nombre d’appels au fournisseur pour les requêtes des agents. Les lignes de jetons indiquent les entrées et les sorties.",
            ]
        )
    limits = [
        event
        for event in result.get("events", [])
        if len(event) == 5 and event[2] == 429
    ]
    if limits:
        lines.extend(
            [
                "",
                "## Refus de débit",
                "",
                "| Route | Limite | Portée |",
                "|---|---|---|",
            ]
        )
        for event in limits:
            lines.append(f"| {event[1]} | {event[3]} | {event[4] or 'indisponible'} |")
    for name in ("alpha", "beta"):
        rows = [
            value
            for label, value in result["steps"]
            if label == "Portail " + name
            or (name == "alpha" and label == "Agrégats concordants")
        ]
        if rows and rows[-1]:
            lines.extend(
                [
                    "",
                    f"## Tableau {name}",
                    "",
                    "| Modèle | Requêtes | Entrée | Sortie | Erreurs |",
                    "|---|---:|---:|---:|---:|",
                ]
            )
            for row in rows[-1]:
                lines.append(
                    f"| {row['model']} | {row['requests']} | {row['input']} | {row['output']} | {row['errors']} |"
                )
    summary = "\n".join(lines) + "\n"
    if any(secret in trace or secret in summary for secret in secrets):
        raise Abort("rapport non expurgé")
    (output / "trace.json").write_text(trace, encoding="utf-8")
    (output / "report.md").write_text(summary, encoding="utf-8")
