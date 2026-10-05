"""
plot_rvr.py -- figure for the restore-vs-recompute experiment (lab/restore_vs_recompute.py).

Reads the per-model summaries (mean +- 95% CI over 3 runs) and draws two panels:
    left   Qwen2.5-1.5B: time to first token for recompute, restore from CPU, and KV already
           on the GPU, against prompt length (log-log)
    right  speedup (recompute / restore) against prompt length, one line per model

USAGE
    python lab/plot_rvr.py                     # 2026-10-05_rvr2_* summaries -> figures/
    python lab/plot_rvr.py --tag 2026-10-05_rvr2 --out figures
"""

import argparse
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FormatStrFormatter, NullFormatter

MODELS = [("0.5b", "Qwen2.5-0.5B"), ("1.5b", "Qwen2.5-1.5B"), ("3b", "Qwen2.5-3B")]
# dataviz reference palette: slots 1-3 for the models; recompute orange, restore blue
MODEL_COLOR = {"0.5b": "#1baf7a", "1.5b": "#2a78d6", "3b": "#eb6834"}
COND = [("recompute_ms", "Recompute (KV lost)", "#eb6834", "o", "-"),
        ("cpu_restore_ms", "Restore from CPU copy", "#2a78d6", "s", "-"),
        ("gpu_hit_ms", "KV still on GPU (reference)", "#8a8984", "^", "--")]


def load(path):
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k, v in r.items():
            r[k] = float(v) if v not in ("", None) else None
    return sorted(rows, key=lambda r: r["length"])


def style_x(ax, lengths):
    ax.set_xscale("log", base=2)
    ax.xaxis.set_major_locator(FixedLocator(lengths))
    ax.xaxis.set_major_formatter(FormatStrFormatter("%d"))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel("Prompt length (tokens)")
    ax.grid(alpha=0.25)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", default="2026-10-05_rvr2")
    ap.add_argument("--dir", default=os.path.join("results", "lab"))
    ap.add_argument("--out", default="figures")
    a = ap.parse_args()
    data = {m: load(os.path.join(a.dir, f"{a.tag}_{m}_summary.csv")) for m, _ in MODELS}
    lengths = [int(r["length"]) for r in data["1.5b"]]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4))
    for key, label, color, mark, ls in COND:
        rows = data["1.5b"]
        ax1.errorbar([r["length"] for r in rows], [r[key] for r in rows],
                     yerr=[r[key.replace("_ms", "_ci95_ms")] or 0 for r in rows],
                     color=color, marker=mark, linestyle=ls, linewidth=2, markersize=6,
                     capsize=3, label=label)
    ax1.set_yscale("log")
    ax1.yaxis.set_major_formatter(FormatStrFormatter("%g"))
    ax1.yaxis.set_minor_formatter(NullFormatter())
    ax1.set_ylabel("Time to first token (ms)")
    ax1.set_title("Qwen2.5-1.5B: time to get the KV cache back", fontsize=11)
    style_x(ax1, lengths)
    ax1.legend(fontsize=9, loc="upper left")

    for m, name in MODELS:
        rows = data[m]
        ax2.errorbar([r["length"] for r in rows], [r["speedup"] for r in rows],
                     yerr=[r["speedup_ci95"] or 0 for r in rows], color=MODEL_COLOR[m],
                     marker="o", linewidth=2, markersize=6, capsize=3, label=name)
        last = rows[-1]
        ax2.annotate(f"{last['speedup']:.1f}x", (last["length"], last["speedup"]),
                     textcoords="offset points", xytext=(6, -3), fontsize=9, color="#0b0b0b")
    ax2.set_ylabel("Speedup = recompute time / restore time")
    ax2.set_title("Restore is faster for longer prompts and bigger models", fontsize=11)
    ax2.set_ylim(bottom=0)
    style_x(ax2, lengths)
    ax2.set_xlim(right=lengths[-1] * 1.6)
    ax2.legend(fontsize=9, loc="upper left")

    fig.text(0.5, -0.01, "Mean of 3 runs (fresh worker each), error bars = 95% CI. One request at a "
             "time on an idle RTX A4000; restore = vLLM KV offloading, CPU RAM to GPU.",
             ha="center", fontsize=8, color="#52514e")
    fig.tight_layout()
    os.makedirs(a.out, exist_ok=True)
    out = os.path.join(a.out, f"{a.tag}_restore_vs_recompute.png")
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print("wrote", out)


if __name__ == "__main__":
    main()
