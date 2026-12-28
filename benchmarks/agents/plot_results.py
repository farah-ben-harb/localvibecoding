"""Graphiques descriptifs à partir des seuls compteurs exportés."""
import argparse
import json
from pathlib import Path
from statistics import median

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator

LABELS = {"opencode": "OpenCode", "claude-code": "Claude Code"}
COLORS = ("#146c84", "#b04c27")
TASKS = {"mcp": "MCP", "generate": "Génération", "read": "Lecture", "fix": "Correction",
         "tests": "Tests", "refactor": "Refactoring", "repair": "Autocorrection", "permissions": "Permissions"}


def groups(rows):
    return [[r for r in rows if r["agent"] == agent] for agent in LABELS]


def measures(rows, key):
    return [r[key] for r in rows if r.get(key) is not None]


def panel(ax, data, title, labels, values, fmt):
    ax.set_title(title, loc="left", fontsize=12, weight="bold", pad=12)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    ax.xaxis.set_major_locator(MaxNLocator(4))
    ax.grid(axis="x", color="#dde6ed")
    maximum = max((x or 0 for group in values for x in group), default=0)
    ax.set_xlim(0, max(1, maximum * 1.36))
    for i, group in enumerate(data):
        for j, value in enumerate(values[i]):
            y = j + (i - 0.5) * 0.36
            ax.barh(y, value or 0, height=0.31, color=COLORS[i])
            ax.text((value or 0) + max(1, maximum)*0.025, y, fmt(value, group, j) if value is not None else "—",
                    va="center", fontsize=9, color="#183449")


def chart(rows, target):
    data = groups(rows)
    if not rows or any(r["thermal"] != "warm" for r in rows):
        raise ValueError("Utiliser les essais à chaud de la campagne")
    fig, axes = plt.subplots(3, 2, figsize=(13, 12))
    fig.subplots_adjust(left=0.135, right=0.97, top=0.875, bottom=0.05, hspace=0.38, wspace=0.46)
    fig.suptitle("Qwen3 1.7B · LiteLLM | Essais à chaud sur Windows", fontsize=18, weight="bold", y=0.98)
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=color) for color in COLORS],
               [f"{label} (n = {len(group)})" for label, group in zip(LABELS.values(), data)],
               loc="upper center", bbox_to_anchor=(0.5, 0.944), ncol=2, frameon=False, fontsize=11)
    cases = [k for k in TASKS if any(r["case"] == k for r in rows)]
    totals = [[sum(r["success"] for r in group if r["case"] == k) for k in cases] for group in data]
    panel(axes[0, 0], data, "Qualité · réussites par tâche", [TASKS[k] for k in cases], totals,
          lambda x, group, j: f"{x}/{sum(r['case'] == cases[j] for r in group)}")
    axes[0, 0].xaxis.set_major_locator(MaxNLocator(4, integer=True))
    axes[0, 0].set_xlim(0, max(1, max(max(g) for g in totals)) + 0.6)
    for ax, title, keys, names in [
            (axes[0, 1], "Latence médiane · secondes", ["seconds", "ttft"], ["Durée totale", "Premier fragment"]),
            (axes[1, 0], "Tokens médians par essai", ["input", "output"], ["Entrée", "Sortie"]),
            (axes[2, 0], "Mémoire · médiane des pics (Mio)", ["ram_peak", "vram_peak"], ["RAM PC", "VRAM"]),
            (axes[2, 1], "CPU du PC · médiane (%)", ["cpu_mean", "cpu_peak"], ["Moyenne", "Pic"])]:
        values = [[median(measures(group, key)) if measures(group, key) else None for key in keys] for group in data]
        panel(ax, data, title, names, values, lambda x, group, j: f"{x:g}".replace(".", ","))
    totals = [[sum(measures(group, key)) for key in ("tool_ok", "tool_errors", "tool_denied")] for group in data]
    panel(axes[1, 1], data, "Appels d’outils · totaux", ["Réussis", "En erreur", "Refus légitimes"], totals,
          lambda x, group, j: str(x))
    fig.savefig(target, dpi=160, bbox_inches="tight", pad_inches=0.2)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    source = parser.parse_args().source
    chart(json.loads(source.read_text(encoding="utf-8")), source.with_name("comparison.png"))
