"""
plots.py -- figures for the final report, made only from the summary CSVs of analyze.py
(never by hand). Each condition keeps the same colour AND marker in every figure, so the
figures also read in black and white.

    python -m ftserve.plots bench    results/lab/<tag>_summary.csv --g 32 --out figures/<tag>
    python -m ftserve.plots crash    results/lab/<tag>_summary.csv --out figures/<tag>
    python -m ftserve.plots timeline results/lab/<run_id>.csv --out figures/<run_id>
    python -m ftserve.plots quality  results/lab/<tag>_summary.csv --out figures/<tag>
"""

import argparse
import csv
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

# fixed colour + marker per condition (validated categorical palette, in slot order)
STYLE = {
    "recompute":     ("#257de0", "o", "recompute (no backup)"),
    "backup_fp16":   ("#f47230", "s", "restore from backup (fp16)"),
    "backup_int8":   ("#00b894", "^", "restore from backup (8-bit)"),
    "split":         ("#f2a600", "D", "load part + recompute rest"),
    "restart":       ("#ee7fac", "v", "restart from scratch"),
    "retry_prefill": ("#008a17", "P", "retry via prefill (LMCache-like)"),
    "fail":          ("#6a4ce2", "X", "fail (no recovery)"),
    "backup":        ("#f47230", "s", "ours: restore from backup"),
}
TEXT, GRID = "#333333", "#e3e3e3"


def read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(x):
    return None if x in (None, "", "None") else float(x)


def axes(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, color=TEXT)
    ax.set_ylabel(ylabel, color=TEXT)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=TEXT)


def save(fig, out, name):
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    path = f"{out}_{name}.png"
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)
    print("wrote", path)


def plain_ticks(axis, values=None):
    """Log axes labelled with plain numbers (512, 1024 / 1, 10, 25) instead of 2^9 or 10^0;
    with `values`, ticks only at the measured points (slide readability, as in lab/analyze_lab.py)."""
    if values:
        axis.set_ticks(sorted(set(values)))
    axis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    axis.set_minor_formatter(NullFormatter())


def line(ax, xs, ys, cis, cond, label=None):
    color, marker, name = STYLE[cond]
    ax.errorbar(xs, ys, yerr=[c or 0 for c in cis], color=color, marker=marker, markersize=6,
                linewidth=2, capsize=3, label=label or name)


def cmd_bench(a):
    rows = [x for x in read(a.summary) if int(x["g"]) == a.g]
    # 1. recovery time vs prompt length, backup read from local RAM
    fig, ax = plt.subplots(figsize=(6.4, 4))
    for cond in ("recompute", "backup_fp16", "backup_int8"):
        xs = [x for x in rows if x["condition"] == cond and float(x["gbps"]) == 0
              and x["layerwise"] == "False"]
        xs.sort(key=lambda x: int(x["length"]))
        if xs:
            line(ax, [int(x["length"]) for x in xs], [num(x["ms"]) for x in xs],
                 [num(x["ci95_ms"]) for x in xs], cond)
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    plain_ticks(ax.xaxis, [int(x["length"]) for x in rows])
    plain_ticks(ax.yaxis)
    axes(ax, "prompt length n (tokens)", f"time to resume after crash (ms), g = {a.g}")
    ax.legend(frameon=False, title="backup in local RAM, loaded at once", title_fontsize=8)
    save(fig, a.out, f"g{a.g}_vs_length")

    # 2. recovery time vs emulated link speed, longest prompt
    n = max(int(x["length"]) for x in rows)
    fig, ax = plt.subplots(figsize=(6.4, 4))
    rec = [x for x in rows if int(x["length"]) == n and x["condition"] == "recompute"]
    for cond in ("backup_fp16", "backup_int8"):
        for lw in ("False", "True"):
            xs = [x for x in rows if int(x["length"]) == n and x["condition"] == cond
                  and x["layerwise"] == lw and float(x["gbps"]) > 0]
            xs.sort(key=lambda x: float(x["gbps"]))
            if xs:
                color, marker, name = STYLE[cond]
                ax.errorbar([float(x["gbps"]) for x in xs], [num(x["ms"]) for x in xs],
                            yerr=[num(x["ci95_ms"]) or 0 for x in xs], color=color, marker=marker,
                            markersize=6, linewidth=2, capsize=3, linestyle="--" if lw == "True" else "-",
                            label=name + (", layer by layer" if lw == "True" else ""))
    if rec:
        ax.axhline(num(rec[0]["ms"]), color=STYLE["recompute"][0], linewidth=2,
                   label=STYLE["recompute"][2])
    ax.set_xscale("log")
    plain_ticks(ax.xaxis, [float(x["gbps"]) for x in rows if float(x["gbps"]) > 0
                           and x["condition"] in ("backup_fp16", "backup_int8")])
    axes(ax, "link speed to the backup (Gbit/s, emulated)", f"time to resume (ms), n = {n}, g = {a.g}")
    ax.legend(frameon=False, fontsize=8)
    save(fig, a.out, f"g{a.g}_vs_gbps")

    # 3. split restore: share of the backup loaded
    xs = [x for x in rows if x["condition"] == "split" and int(x["length"]) == n]
    if xs:
        fig, ax = plt.subplots(figsize=(6.4, 4))
        for gbps, style in zip(sorted({float(x["gbps"]) for x in xs}), ("-", "--", ":")):
            ys = sorted((x for x in xs if float(x["gbps"]) == gbps), key=lambda x: float(x["load_frac"]))
            ax.errorbar([float(x["load_frac"]) for x in ys], [num(x["ms"]) for x in ys],
                        yerr=[num(x["ci95_ms"]) or 0 for x in ys], color=STYLE["split"][0], marker="D",
                        markersize=6, linewidth=2, capsize=3, linestyle=style, label=f"{gbps:g} Gbit/s")
        if rec:  # the line to beat: at 1 Gbit/s only a small loaded share is faster than recomputing
            ax.axhline(num(rec[0]["ms"]), color=STYLE["recompute"][0], linewidth=2,
                       label=STYLE["recompute"][2])
        axes(ax, "share of the backup loaded (rest recomputed)", f"time to resume (ms), n = {n}, g = {a.g}")
        ax.legend(frameon=False, title="link speed")
        save(fig, a.out, f"g{a.g}_split")


def cmd_crash(a):
    rows = read(a.summary)
    for metric, ylabel in (("stall_mean_s", "mean stall of requests hit by the crash (s)"),
                           ("slo_share", "share of requests meeting the SLO")):
        fig, ax = plt.subplots(figsize=(7, 4))
        for i, x in enumerate(rows):
            cond = x["label"].split("_")[0] if x["label"].split("_")[0] in STYLE else "backup"
            if x["label"].startswith("retry_prefill"):
                cond = "retry_prefill"
            ax.bar(i, num(x[metric]) or 0, yerr=num(x[metric + "_ci95"]) or 0, color=STYLE[cond][0],
                   width=0.6, capsize=3, edgecolor="white", linewidth=2)
        ax.set_xticks(range(len(rows)), [x["label"].replace("_", "\n", 1) for x in rows], fontsize=8)
        axes(ax, "", ylabel)
        save(fig, a.out, metric)


def cmd_timeline(a):
    base = a.run_csv[:-4]
    tl = read(base + ".timeline.csv")
    meta = json.load(open(base + ".meta.json", encoding="utf-8"))
    kill = [e["t"] for e in meta["events"] if e["event"] == "kill"]
    t = [float(x["t"]) for x in tl]
    for col, ylabel in (("store_mb", "backup memory in use (MB)"),
                        ("p_waiting", "requests waiting at the prefill instance")):
        ys = [num(x[col]) for x in tl]
        if all(y is None for y in ys):
            continue
        fig, ax = plt.subplots(figsize=(7, 3.2))
        ax.plot(t, [y or 0 for y in ys], color="#257de0", linewidth=2)
        for k in kill:
            ax.axvline(k, color=TEXT, linewidth=1, linestyle="--")
            ax.annotate("decode killed", (k, ax.get_ylim()[1]), xytext=(4, -12),
                        textcoords="offset points", color=TEXT, fontsize=8)
        axes(ax, "time (s)", ylabel)
        save(fig, a.out, col)


def cmd_quality(a):
    rows = read(a.summary)
    gs = sorted({int(x["g"]) for x in rows})
    conds = [c for c in ("recompute", "backup_fp16", "backup_int8") if any(x["condition"] == c for x in rows)]
    fig, ax = plt.subplots(figsize=(6.4, 4))
    width = 0.8 / max(len(conds), 1)
    for j, cond in enumerate(conds):
        xs = [next((x for x in rows if x["condition"] == cond and int(x["g"]) == g), None) for g in gs]
        ax.bar([i + j * width for i in range(len(gs))], [num(x["match_mean"]) if x else 0 for x in xs],
               yerr=[num(x["match_ci95"]) or 0 if x else 0 for x in xs], width=width, capsize=3,
               color=STYLE[cond][0], label=STYLE[cond][2], edgecolor="white", linewidth=2)
    ax.set_xticks([i + width * (len(conds) - 1) / 2 for i in range(len(gs))], [f"crash after {g} tokens" for g in gs])
    ax.set_ylim(0, 1.05)
    axes(ax, "", "share of tokens equal to the no-crash output")
    ax.legend(frameon=False, loc="lower right")
    save(fig, a.out, "quality")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bench", "crash", "quality"):
        p = sub.add_parser(name)
        p.add_argument("summary")
        p.add_argument("--out", required=True)
        if name == "bench":
            p.add_argument("--g", type=int, default=32)
    t = sub.add_parser("timeline")
    t.add_argument("run_csv")
    t.add_argument("--out", required=True)
    a = ap.parse_args()
    {"bench": cmd_bench, "crash": cmd_crash, "timeline": cmd_timeline, "quality": cmd_quality}[a.cmd](a)


if __name__ == "__main__":
    main()
