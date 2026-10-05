"""
plot_placement.py -- make figures from the newest results/sim/*_placement_sweep.csv

USAGE
    python sim/plot_placement.py                    # uses newest sweep file
    python sim/plot_placement.py --csv <path>       # or a specific file

FIGURES (written to figures/)
    fig1_machine_failures_k8.png   lost-backup share vs # failed machines, 8 GPUs/machine
    fig2_single_machine_vs_k.png   lost-backup share for ONE machine crash vs GPUs per machine
    fig3_worker_failures_k2.png    lost-backup share vs # failed workers (random), 2 GPUs/machine
    fig4_imbalance_single_machine.png  recovery imbalance for ONE machine crash vs GPUs per machine
"""

import argparse
import csv
import glob
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter, LogLocator, NullFormatter

LABEL = {
    "any_other": "Any other worker",
    "least_loaded": "Least-loaded (LUMEN-style, simplified)",
    "fixed_neighbor": "Fixed neighbour (DejaVu-style)",
    "machine_aware": "Machine-aware least-loaded (ours)",
}
MARK = {"any_other": "o", "least_loaded": "s", "fixed_neighbor": "^", "machine_aware": "D"}
ORDER = ["fixed_neighbor", "any_other", "least_loaded", "machine_aware"]


def load(path):
    with open(path) as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for key in ("n_workers", "workers_per_machine", "n_machines", "failures"):
            r[key] = int(r[key])
        for key in ("lost_backup_mean", "lost_backup_ci95", "imbalance_mean", "imbalance_ci95"):
            r[key] = float(r[key])
    return rows


def pick(rows, **kw):
    return [r for r in rows if all(r[k] == v for k, v in kw.items())]


def line_plot(rows, xkey, ykey, ckey, title, xlabel, ylabel, out, percent=True, logy=False):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for pol in ORDER:
        pts = sorted([r for r in rows if r["policy"] == pol], key=lambda r: r[xkey])
        if not pts:
            continue
        xs = [p[xkey] for p in pts]
        scale = 100 if percent else 1
        ys = [p[ykey] * scale for p in pts]
        es = [p[ckey] * scale for p in pts]
        ax.errorbar(xs, ys, yerr=es, marker=MARK[pol], capsize=3, label=LABEL[pol])
        ax.set_xticks(xs)
    ax.set_title(title, fontsize=11)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    if logy:
        ax.set_yscale("log")
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
        ax.yaxis.set_major_formatter(FormatStrFormatter("%g"))  # 50, not 5x10^1
        ax.yaxis.set_minor_formatter(NullFormatter())
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("wrote", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=None)
    ap.add_argument("--out", default="figures")
    a = ap.parse_args()
    path = a.csv or sorted(glob.glob("results/sim/*_placement_sweep.csv"))[-1]
    print("using", path)
    rows = load(path)
    os.makedirs(a.out, exist_ok=True)

    line_plot(pick(rows, failure_mode="machine", workers_per_machine=8),
              "failures", "lost_backup_mean", "lost_backup_ci95",
              "Whole-machine crashes (64 GPUs, 8 per machine)",
              "Number of failed machines", "Interrupted requests that lost their backup (%)",
              os.path.join(a.out, "fig1_machine_failures_k8.png"))

    line_plot(pick(rows, failure_mode="machine", failures=1),
              "workers_per_machine", "lost_backup_mean", "lost_backup_ci95",
              "One machine crashes (64 GPUs total)",
              "GPUs per machine", "Interrupted requests that lost their backup (%)",
              os.path.join(a.out, "fig2_single_machine_vs_k.png"))

    line_plot(pick(rows, failure_mode="worker", workers_per_machine=2),
              "failures", "lost_backup_mean", "lost_backup_ci95",
              "Random single-GPU crashes (64 GPUs, 2 per machine)",
              "Number of failed workers", "Interrupted requests that lost their backup (%)",
              os.path.join(a.out, "fig3_worker_failures_k2.png"))

    line_plot(pick(rows, failure_mode="machine", failures=1),
              "workers_per_machine", "imbalance_mean", "imbalance_ci95",
              "Recovery load spread after one machine crash",
              "GPUs per machine", "Max rescued on one worker / even share (1 = even)",
              os.path.join(a.out, "fig4_imbalance_single_machine.png"),
              percent=False, logy=True)


if __name__ == "__main__":
    main()
