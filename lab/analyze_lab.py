"""
analyze_lab.py -- summarise lab runs (the CSV + meta.json pairs written by loadgen.py)
and draw the latency timeline around the kill.

PER RUN (requests sent before --warmup seconds are ignored: connections are still warming up)
    before        requests sent in [warmup, kill)          -> normal service
                  (no kill in the run: every request sent after warmup)
    tpot          mean time per output token after the first, of the 'before' requests
    out_tok_per_s output tokens of the 'before' requests / (last of them finished - warmup):
                  close to rate x max_tokens while the GPU keeps up, flattens when it saturates
    after         requests sent in [kill, kill + window)   -> service while a worker is gone
    recovered     requests sent after the killed worker is back (router event worker_back)
                  until the end of the run -> service once both workers run again
    hit           requests that met a dead worker (fail_t not empty)
    interrupted   hit while the worker was already streaming to them
    stall         time from hitting the dead worker to the next token
    detect_s      kill -> router marks the worker dead
    reload_s      restart -> /health OK (only if the run restarted the worker)
    client_lag    max(send_t - sched_t) after warmup; if large, the load generator itself was
                  overloaded (the first ~0.3 s always lag while the client starts up)
OVER RUNS
    mean and 95% CI with the t-distribution: with only 3-5 runs, using 1.96 would make the
    interval too narrow.

USAGE
    python lab/analyze_lab.py results/lab/2026-10-07_kill_w1_r*.csv --tag 2026-10-07_kill_w1
OUTPUT
    <dir of first CSV>/<tag>_summary.csv   one row per run, then "mean" and "ci95" rows
    figures/<tag>_timeline.png             timeline of the FIRST run given
                                           (mock runs: lab/runs/mock/ instead of figures/)
"""

import argparse
import csv
import json
import math
import os
import statistics

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FormatStrFormatter, LogLocator, NullFormatter

# t-distribution, two-sided 95%, for 1..30 degrees of freedom (beyond that ~1.96)
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
       2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
       2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042]

NORMAL, HIT, INK = "#2a78d6", "#eb6834", "#0b0b0b"  # dataviz reference palette slots 1, 2, text

METRICS = ["n_requests", "n_ok", "ttft_before_mean", "ttft_before_p50", "ttft_before_p99",
           "tpot_before_mean", "tpot_before_p50", "tpot_before_p99", "out_tok_per_s",
           "ttft_after_mean", "ttft_after_p99", "ttft_recovered_mean", "ttft_recovered_p99",
           "n_hit", "n_interrupted", "stall_mean", "stall_max", "detect_s", "reload_s",
           "client_lag_max"]


def num(x):
    return None if x in ("", None) else float(x)


def pct(xs, q):
    """Nearest-rank percentile (q in 0..100)."""
    if not xs:
        return None
    s = sorted(xs)
    return s[max(0, math.ceil(q / 100 * len(s)) - 1)]


def mean(xs):
    return statistics.fmean(xs) if xs else None


def mean_ci(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None, None
    if len(xs) < 2:
        return statistics.fmean(xs), None
    t = T95[len(xs) - 2] if len(xs) - 1 <= len(T95) else 1.96
    return statistics.fmean(xs), t * statistics.stdev(xs) / math.sqrt(len(xs))


def load_run(csv_path):
    with open(csv_path) as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        for k in ("sched_t", "send_t", "finish_t", "ttft_s", "tpot_s", "max_gap_s", "fail_t",
                  "stall_s", "out_chunks", "out_tokens"):
            r[k] = num(r.get(k))  # .get: older CSVs have no out_tokens column
        r["interrupted"] = int(r["interrupted"])
    with open(csv_path[:-4] + ".meta.json") as fh:
        meta = json.load(fh)
    return rows, meta


def first_event(meta, name, after=0.0):
    return next((e for e in meta["events"] if e["event"] == name and e["t"] >= after), None)


def summarise(rows, meta, warmup, window):
    kill = first_event(meta, "kill")
    kill_t = kill["t"] if kill else math.inf
    ok = [r for r in rows if r["status"] == "ok" and r["ttft_s"] is not None]
    before_rows = [r for r in ok if warmup <= r["send_t"] < kill_t]
    before = [r["ttft_s"] for r in before_rows]
    tpots = [r["tpot_s"] for r in before_rows if r["tpot_s"] is not None]
    span = max((r["finish_t"] for r in before_rows), default=warmup) - warmup
    after = [r["ttft_s"] for r in ok if kill_t <= r["send_t"] < kill_t + window]
    back = first_event(meta, "worker_back", after=kill_t) if kill else None
    recovered = [r["ttft_s"] for r in ok if back and r["send_t"] >= back["t"]]
    hit = [r for r in rows if r["fail_t"] is not None]
    stalls = [r["stall_s"] for r in hit if r["stall_s"] is not None]
    dead = first_event(meta, "worker_dead", after=kill_t) if kill else None
    ready = first_event(meta, "restart_ready")
    reload_s = None
    if ready and "reload_s=" in ready["detail"]:
        val = ready["detail"].split("reload_s=")[1]
        reload_s = None if val == "None" else float(val)
    return {
        "run_id": meta["run_id"], "n_requests": len(rows), "n_ok": len(ok),
        "ttft_before_mean": mean(before), "ttft_before_p50": pct(before, 50),
        "ttft_before_p99": pct(before, 99),
        "tpot_before_mean": mean(tpots), "tpot_before_p50": pct(tpots, 50),
        "tpot_before_p99": pct(tpots, 99),
        # out_tokens is missing in runs made before 2026-10-05 18:30; chunks were the best count then
        "out_tok_per_s": (sum(r["out_tokens"] if r.get("out_tokens") is not None else r["out_chunks"]
                              for r in before_rows) / span) if span > 0 else None,
        "ttft_after_mean": mean(after), "ttft_after_p99": pct(after, 99),
        "ttft_recovered_mean": mean(recovered), "ttft_recovered_p99": pct(recovered, 99),
        "n_hit": len(hit), "n_interrupted": sum(r["interrupted"] for r in rows),
        "stall_mean": mean(stalls), "stall_max": max(stalls) if stalls else None,
        "detect_s": dead["t"] - kill_t if dead else None, "reload_s": reload_s,
        "client_lag_max": max((r["send_t"] - r["sched_t"] for r in rows if r["sched_t"] >= warmup),
                              default=None),
    }


def plot_timeline(rows, meta, out):
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(7.5, 5.2), sharex=True)
    normal = [r for r in rows if r["fail_t"] is None and r["ttft_s"] is not None]
    hit = [r for r in rows if r["fail_t"] is not None and r["ttft_s"] is not None]
    for ax, key, label in ((ax1, "ttft_s", "Time to first token (s)"),
                           (ax2, "max_gap_s", "Longest wait between\ntwo tokens (s)")):
        ax.scatter([r["send_t"] for r in normal], [max(r[key], 1e-3) for r in normal],
                   s=10, color=NORMAL, alpha=0.6, linewidths=0, label="Normal request")
        ax.scatter([r["send_t"] for r in hit], [max(r[key], 1e-3) for r in hit],
                   s=28, color=HIT, edgecolors="white", linewidths=1,
                   label="Hit the killed worker (resent)")
        ax.set_yscale("log")
        # label only 0.01, 0.02, 0.05, 0.1 ... as plain numbers; unlabelled minor ticks
        # (labelling every minor tick made the labels overlap on slides)
        ax.yaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5)))
        ax.yaxis.set_major_formatter(FormatStrFormatter("%g"))
        ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_ylabel(label)
        ax.grid(alpha=0.25)
        for name, style, text in (("kill", "-", "worker killed"), ("worker_back", "--", "worker back")):
            e = first_event(meta, name)
            if e:
                ax.axvline(e["t"], color=INK, linestyle=style, linewidth=1)
                if ax is ax1:
                    ax.text(e["t"], 1.02, " " + text, transform=ax.get_xaxis_transform(),
                            fontsize=8, color=INK, va="bottom")
    ax1.legend(fontsize=8, loc="upper left")
    ax2.set_xlabel("Request send time (s since run start)")
    title = f"Run {meta['run_id']}" + ("  [MOCK SERVER - not a result]" if meta.get("mock") else "")
    fig.suptitle(title, fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)
    print("wrote", out)


def fmt(x):
    return "-" if x is None else (f"{x:.4f}" if isinstance(x, float) else str(x))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csvs", nargs="+", help="per-request CSVs from loadgen.py (one per run)")
    ap.add_argument("--tag", required=True, help="name for the summary and figure files")
    ap.add_argument("--warmup", type=float, default=5.0, help="ignore requests sent before this (s)")
    ap.add_argument("--window", type=float, default=30.0, help="'after kill' window length (s)")
    ap.add_argument("--fig-dir", default=None)
    a = ap.parse_args()

    runs = [load_run(p) for p in a.csvs]
    summary = [summarise(rows, meta, a.warmup, a.window) for rows, meta in runs]
    stats = {k: mean_ci([s[k] for s in summary]) for k in METRICS}
    summary.append({"run_id": "mean", **{k: stats[k][0] for k in METRICS}})
    summary.append({"run_id": "ci95", **{k: stats[k][1] for k in METRICS}})

    out_dir = os.path.dirname(a.csvs[0]) or "."
    path = os.path.join(out_dir, f"{a.tag}_summary.csv")
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["run_id"] + METRICS, lineterminator="\n")
        w.writeheader()
        for s in summary:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()})
    print("wrote", path)
    for k in METRICS:
        print(f"  {k:17} " + "  ".join(f"{fmt(s[k]):>9}" for s in summary))
    print(f"  {'':17} " + "  ".join(f"{s['run_id'][-9:]:>9}" for s in summary))

    rows, meta = runs[0]
    fig_dir = a.fig_dir or (out_dir if meta.get("mock") else "figures")
    os.makedirs(fig_dir, exist_ok=True)
    plot_timeline(rows, meta, os.path.join(fig_dir, f"{a.tag}_timeline.png"))


if __name__ == "__main__":
    main()
