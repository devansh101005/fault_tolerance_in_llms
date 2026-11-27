"""
make_report_figures.py -- the two new figures of the mid-term report (20 Oct 2026).

  figures/2026-10-20_design_pd_backup.png      design diagram: P/D serving + prefill-side backup
  figures/2026-10-20_network_breakeven.png     restore-over-network time vs link speed (CALCULATED)

The break-even figure is arithmetic on two MEASURED numbers, nothing else:
  - KV size of a 16,384-token prompt on Qwen2.5-1.5B = 16,384 x 28,672 B = 469.8 MB
    (28,672 B/token = 2 x 28 layers x 2 KV heads x 128 head dim x 2 bytes, from the model config)
  - recompute time of that prompt on the lab RTX A4000 = 2,179 ms
    (results/lab/2026-10-05_rvr2_1.5b_summary.csv, row 16384)
Transfer time = bytes / link speed at LINE RATE (best case: no protocol overhead, no
compression/decompression time). The 8-bit curve assumes exactly 2x fewer bytes. Both are
estimates and the figure says so.

usage:  python reports/make_report_figures.py
"""

import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures")

BYTES_PER_TOKEN_1_5B = 2 * 28 * 2 * 128 * 2  # 28,672 B
TOKENS = 16384


def recompute_ms_16k():
    """Read the measured recompute time for 16,384 tokens (Qwen2.5-1.5B) from the results file."""
    path = os.path.join(ROOT, "results", "lab", "2026-10-05_rvr2_1.5b_summary.csv")
    with open(path, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row["length"] == str(TOKENS):
                return float(row["recompute_ms"]), float(row["cpu_restore_ms"])
    raise SystemExit("16384 row not found in " + path)


def breakeven_figure():
    rec_ms, local_ms = recompute_ms_16k()
    kv_mb = BYTES_PER_TOKEN_1_5B * TOKENS / 1e6  # 469.8 MB
    gbps = [0.5, 1, 2, 5, 10, 25, 50]
    fp16_s = [kv_mb * 8 / (g * 1000) for g in gbps]  # MB*8 = Mbit; Gbps*1000 = Mbit/s
    int8_s = [t / 2 for t in fp16_s]

    fig, ax = plt.subplots(figsize=(7.2, 4.2))
    ax.plot(gbps, fp16_s, "o-", color="#2b6cb0", lw=2, label="Copy full FP16 KV from another PC (calculated)")
    ax.plot(gbps, int8_s, "s--", color="#2f855a", lw=2, label="Copy 8-bit KV, 2x smaller (calculated, planned)")
    ax.axhline(rec_ms / 1000, color="#c05621", lw=2, label=f"Recompute on the GPU (measured: {rec_ms / 1000:.2f} s)")
    ax.axhline(local_ms / 1000, color="#718096", lw=1.5, ls=":",
               label=f"Restore from CPU of the same PC (measured: {local_ms / 1000:.3f} s)")
    ax.axvline(1, color="black", lw=1, ls="--")
    ax.text(0.97, 0.045, "lab network: 1 Gbps", fontsize=8.5, rotation=90, ha="right", va="bottom")
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xticks(gbps)
    ax.set_xticklabels([f"{g:g}" for g in gbps])
    yt = [0.05, 0.1, 0.2, 0.5, 1, 2, 5]
    ax.set_yticks(yt)
    ax.set_yticklabels([f"{y:g}" for y in yt])
    ax.minorticks_off()
    ax.set_ylim(0.03, 12)
    ax.set_xlabel("Network link speed between PCs (Gbps)")
    ax.set_ylabel("Time to get the KV cache back (s)")
    ax.set_title(f"Qwen2.5-1.5B, {TOKENS:,}-token prompt ({kv_mb:.1f} MB of KV)", fontsize=11)
    ax.grid(True, which="major", alpha=0.3)
    ax.legend(fontsize=8, loc="upper right")
    fig.tight_layout()
    out = os.path.join(FIG, "2026-10-20_network_breakeven.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("wrote", out, f"(KV {kv_mb:.1f} MB, recompute {rec_ms} ms, break-even "
          f"{kv_mb * 8 / rec_ms:.2f} Gbps)")


def box(ax, x, y, w, h, text, fc, ec="#2d3748", fs=9, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal")


def arrow(ax, x1, y1, x2, y2, text="", color="#2d3748", ls="-", fs=8, dy=0.12):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=12,
                                 color=color, lw=1.4, linestyle=ls))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + dy, text, ha="center", va="bottom", fontsize=fs, color=color)


def design_figure():
    fig, ax = plt.subplots(figsize=(9.0, 4.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.0)
    ax.axis("off")

    # machines (dashed outlines)
    for x0, name in [(0.15, "Machine A"), (5.85, "Machine B")]:
        ax.add_patch(FancyBboxPatch((x0, 0.9), 4.0, 3.95, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc="#f7fafc", ec="#a0aec0", lw=1, ls="--"))
        ax.text(x0 + 0.15, 4.6, name, fontsize=9, color="#4a5568")

    box(ax, 0.45, 3.1, 3.4, 1.2, "Prefill instance (GPU)\nprocesses the prompt,\nbuilds its KV cache", "#e2e8f0")
    box(ax, 0.45, 1.2, 3.4, 1.2, "Prefill-side host memory:\nKEPT copy of the prompt KV\n(8-bit planned)", "#c6f6d5")
    box(ax, 6.15, 3.1, 3.4, 1.2, "Decode instance (GPU)\ngenerates tokens\none by one", "#e2e8f0")
    box(ax, 6.15, 1.2, 3.4, 1.2, "Replacement decode\ninstance (surviving GPU)", "#fefcbf")

    arrow(ax, 3.85, 3.7, 6.15, 3.7, "1. hand-off:\ndecode pulls the KV")
    arrow(ax, 2.15, 3.1, 2.15, 2.4)
    ax.text(2.3, 2.75, "2. keep a copy\n(today it is freed)", fontsize=8, va="center")
    # crash mark on the decode box
    ax.plot([8.95, 9.45], [4.2, 3.75], color="#c53030", lw=2.5)
    ax.plot([8.95, 9.45], [3.75, 4.2], color="#c53030", lw=2.5)
    ax.text(7.85, 2.75, "3. decode crashes: KV on its GPU is lost", fontsize=8, va="center", ha="center",
            color="#c53030")
    arrow(ax, 3.85, 1.8, 6.15, 1.8, "4. restore prompt KV,\nrecompute the rest", color="#2f855a")
    ax.text(5.0, 0.45, "Baseline (vLLM today): the request fails, or decode recomputes the whole prompt.\n"
            "Ours: restore the prompt KV from the kept copy; recompute only tokens generated after the hand-off.",
            ha="center", va="center", fontsize=8.5, color="#2d3748")
    fig.tight_layout()
    out = os.path.join(FIG, "2026-10-20_design_pd_backup.png")
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("wrote", out)


if __name__ == "__main__":
    breakeven_figure()
    design_figure()
