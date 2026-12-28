"""Comparaison des paliers terminés, à partir des agrégats JSON."""
import argparse
import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[2] / ".gateway/matplotlib"))
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def panel(ax, stages, title, labels, values, units):
    colors = ("#126782", "#BC581C", "#705589")
    ax.set_title(title, loc="left", fontsize=13, weight="bold", pad=15)
    ax.set_yticks(range(len(labels)), labels)
    ax.invert_yaxis()
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#e2e8ee")
    maximum = max((x for group in values for x in group if x is not None), default=1)
    ax.set_xlim(0, max(1, maximum * 1.3))
    width = 0.75 / len(stages)
    for i, stage in enumerate(stages):
        for j, value in enumerate(values[i]):
            y = j + (i - (len(stages) - 1) / 2) * width
            if value is not None:
                ax.barh(y, value, height=width * 0.86, color=colors[i % len(colors)])
            precision = 0 if units == "Mio" else 2
            text = f"{value:.{precision}f}".replace(".", ",") if value is not None else "—"
            ax.text((value or 0) + maximum * 0.02, y, text, va="center", color="#183449", fontsize=10)
    ax.set_xlabel(units, loc="right", fontsize=9, color="#516170")


def chart(report, dest):
    stages = [s for s in report["stages"] if not s["warmup"] and s["attempts"]]
    if not stages:
        raise ValueError("Aucun palier mesuré")
    fig, grid = plt.subplots(2, 2, figsize=(13, 8))
    fig.subplots_adjust(left=0.16, right=0.965, top=0.79, bottom=0.12, wspace=0.49, hspace=0.54)
    fig.suptitle(report["model"] + "  |  Concurrence et latence à chaud", x=0.06, ha="left",
                 fontsize=19, weight="bold", color="#183449")
    labels = [f"{s['users']} utilisateur{'s' if s['users'] > 1 else ''} · {s['success']}/{s['attempts']} succès"
              for s in stages]
    fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#126782", "#BC581C", "#705589")],
               labels, loc="upper left", bbox_to_anchor=(0.05, 0.93), frameon=False, ncol=len(stages))
    panel(grid[0, 0], stages, "Débit de sortie", ["Global", "Moyen par utilisateur"],
          [[s["tokens_s"], s["tokens_s"] / s["users"] if s["tokens_s"] is not None else None] for s in stages],
          "tokens / seconde")
    panel(grid[0, 1], stages, "Latence totale", ["Médiane", "P95"],
          [[s["latency_s"]["median"], s["latency_s"]["p95"]] for s in stages], "secondes")
    panel(grid[1, 0], stages, "Premier fragment visible", ["TTFT médian", "TTFT P95"],
          [[s["ttft_s"]["median"], s["ttft_s"]["p95"]] for s in stages], "secondes")
    panel(grid[1, 1], stages, "Mémoire", ["RAM libre minimale", "VRAM maximale"],
          [[s["free_min_mib"], s["vram_peak_mib"]] for s in stages], "Mio")
    fig.text(0.06, 0.025, "Préchauffage exclu. Le P95 décrit les échantillons observés. "
             "La durée inclut l’attente et la transmission.", color="#516170", fontsize=10)
    fig.savefig(dest, dpi=160, facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    path = parser.parse_args().source
    chart(json.loads(path.read_text(encoding="utf-8")), path.with_name("comparison.png"))
