"""
recovery_sim.py -- timing model of crash recovery + a cluster-level simulation (runs on the laptop).

WHY: the lab has one GPU and a 1 Gbit/s network. The model answers "what would happen with a faster
link, longer prompts, more decode instances, more crashes?", CALIBRATED on what we measured.
Every number it prints is a MODEL OUTPUT and must be labelled so in the report.

CALIBRATION (from results/, never typed in)
    T_rec(n)   time to compute n prompt tokens: measured recompute TTFT per length
               (default results/lab/2026-10-05_rvr2_<model>_summary.csv, or E1's summary later),
               interpolated on a log-log scale between measured lengths.
    O          fixed cost of any request (scheduling, first decode step): measured gpu_hit_ms at
               the shortest length (KV already in GPU memory, nothing to compute or load).
    S          KV bytes per token: 2 x layers x KV heads x head dim x 2 bytes (Qwen2.5 configs).
    B_local    12.9 GB/s, measured CPU->GPU copy on the lab PC (docs/LAB_HARDWARE.md section 5).

RECOVERY TIME OF A REQUEST WITH n PROMPT TOKENS, CRASHED AFTER g TOKENS (link speed B)
    recompute      T_rec(n + g)
    restart        T_rec(n) + g x TPOT                 (the g tokens are generated again)
    backup         O + n*S/B + T_inc(g)                load, then compute the g tokens
    backup_lw      O + max(n*S/B, T_inc(g))            layer-by-layer: load overlaps compute
    split          O + min over L of max(L*S/B, T_rec(n+g) - T_rec(L))
                                                       load the first L tokens, compute the rest
    with T_inc(g) = T_rec(n + g) - T_rec(n) (cost of g extra tokens after n of context),
    "int8" variants use S x 34/64 (kvquant.py). B_min = break-even speed where backup = recompute.

CLUSTER SIMULATION (cluster): Poisson arrivals, round-robin over D decode instances, each instance
crashes as a Poisson process (mean time between failures MTBF). Every request in flight on a
crashed instance stalls for detect + recovery time, then continues elsewhere. With probability
--backup-loss its backup died too (same machine; see placement_sim.py), and "backup" falls back
to recompute. Not modelled (say so): queueing and slowdown of the survivors, a second crash
hitting the same request, prefill-side contention from retries.

USAGE
    python sim/recovery_sim.py model   --model 1.5b --out results/sim/2026-12-05_recovery_model_1.5b.csv
    python sim/recovery_sim.py cluster --model 1.5b --gbps 10 --out results/sim/2026-12-05_cluster_1.5b.csv
    python sim/recovery_sim.py check     # sanity checks of the formulas
"""

import argparse
import csv
import math
import os
import random
import statistics
import sys

# Qwen2.5 configs (config.json on Hugging Face): layers, KV heads, head dim
MODELS = {"0.5b": (24, 2, 64), "1.5b": (28, 2, 128), "3b": (36, 2, 128)}
B_LOCAL_GBPS = 12.9 * 8          # measured pageable CPU->GPU copy, GB/s -> Gbit/s
INT8_RATIO = 34 / 64
T95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160,
       2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086]


def bytes_per_token(model):
    layers, heads, dim = MODELS[model]
    return 2 * layers * heads * dim * 2


class Calib:
    """Measured recompute curve T_rec(n) in ms and fixed overhead O in ms."""

    def __init__(self, path):
        with open(path, encoding="utf-8") as fh:
            rows = list(csv.DictReader(fh))
        self.pts = sorted((int(r["length"]), float(r["recompute_ms"])) for r in rows)
        self.overhead = float(rows[0].get("gpu_hit_ms") or 0)
        self.path = path

    def t_rec(self, n):
        """log-log interpolation; outside the measured range, extend the end segment."""
        if n <= 0:
            return 0.0
        pts = self.pts
        i = 1
        while i < len(pts) - 1 and pts[i][0] < n:
            i += 1
        (x0, y0), (x1, y1) = pts[i - 1], pts[i]
        slope = math.log(y1 / y0) / math.log(x1 / x0)
        return y0 * (n / x0) ** slope


def times(c, n, g, gbps, S, tpot_ms):
    """Per method: (recovery time in ms, GPU compute in ms spent on the recovery)."""
    load = lambda tokens, s=S: tokens * s * 8 / (gbps * 1e9) * 1000  # noqa: E731
    inc = c.t_rec(n + g) - c.t_rec(n)
    L = min(range(0, n + 1, max(16, n // 64)),
            key=lambda x: max(load(x), c.t_rec(n + g) - c.t_rec(x)))
    out = {"recompute": (c.t_rec(n + g), c.t_rec(n + g)),
           "restart": (c.t_rec(n) + g * tpot_ms, c.t_rec(n) + g * tpot_ms)}
    for tag, s in (("", S), ("_int8", S * INT8_RATIO)):
        out["backup" + tag] = (c.overhead + load(n, s) + inc, inc)
        out["backup_lw" + tag] = (c.overhead + max(load(n, s), inc), inc)
    rest = c.t_rec(n + g) - c.t_rec(L)
    out["split"] = (c.overhead + max(load(L), rest), rest)
    return out


def break_even(c, n, g, S):
    """Link speed (Gbit/s) at which 'backup' (sequential) takes as long as recompute; None if never."""
    spare = c.t_rec(n + g) - c.overhead - (c.t_rec(n + g) - c.t_rec(n))  # time left for loading
    return None if spare <= 0 else n * S * 8 / (spare / 1000) / 1e9


def calib_path(a):
    return a.calib or os.path.join("results", "lab", f"2026-10-05_rvr2_{a.model}_summary.csv")


def cmd_model(a):
    c, S = Calib(calib_path(a)), bytes_per_token(a.model)
    rows = []
    for n in a.lengths:
        for g in a.gs:
            for gbps in a.gbps + [B_LOCAL_GBPS]:
                t = {k: v[0] for k, v in times(c, n, g, gbps, S, a.tpot_ms).items()}
                best = min(t, key=t.get)
                rows.append({"model": a.model, "n": n, "g": g, "gbps": round(gbps, 1),
                             **{k: round(v, 1) for k, v in t.items()}, "best": best,
                             "break_even_gbps": round(break_even(c, n, g, S) or float("nan"), 2),
                             "break_even_int8_gbps": round(break_even(c, n, g, S * INT8_RATIO) or float("nan"), 2)})
    write(a.out, rows)
    print(f"MODEL output, calibrated on {c.path}")
    for r in rows:
        if r["g"] == a.gs[0] and r["n"] == max(a.lengths):
            print(f"  n={r['n']} g={r['g']} {r['gbps']:6.1f} Gbit/s: recompute {r['recompute']:7.1f} ms  "
                  f"backup {r['backup']:7.1f}  backup_lw {r['backup_lw']:7.1f}  int8_lw {r['backup_lw_int8']:7.1f}"
                  f"  split {r['split']:7.1f}  best={r['best']}")


def simulate(a, c, S, mtbf_s, policy, seed):
    rng = random.Random(seed)
    horizon = a.hours * 3600
    t, reqs = 0.0, []
    while True:
        t += rng.expovariate(a.rate)
        if t >= horizon:
            break
        n = rng.choice(a.lengths)
        start = t + c.t_rec(n) / 1000                    # decode starts after the prefill
        reqs.append({"inst": len(reqs) % a.decodes, "n": n, "start": start,
                     "end": start + a.out_tokens * a.tpot_ms / 1000, "stall": 0.0, "work": 0.0})
    crashes = []
    for inst in range(a.decodes):
        t = rng.expovariate(1 / mtbf_s)
        while t < horizon:
            crashes.append((t, inst))
            t += rng.expovariate(1 / mtbf_s)
    by_inst = [[r for r in reqs if r["inst"] == i] for i in range(a.decodes)]
    for t, inst in crashes:
        for r in by_inst[inst]:
            if r["start"] <= t < r["end"] and r["stall"] == 0:
                g = int((t - r["start"]) / (a.tpot_ms / 1000))
                tt = times(c, r["n"], g, a.gbps, S, a.tpot_ms)
                key = policy
                if policy.startswith(("backup", "split")) and rng.random() < a.backup_loss:
                    key = "recompute"                    # the backup died with the machine
                r["stall"] = a.detect_s + tt[key][0] / 1000
                r["work"] = tt[key][1] / 1000
    hit = [r for r in reqs if r["stall"] > 0]
    return {"requests": len(reqs), "hit": len(hit),
            "slo_share": sum(r["stall"] <= a.slo_gap for r in reqs) / max(len(reqs), 1),
            "stall_mean_s": statistics.fmean(r["stall"] for r in hit) if hit else 0.0,
            "recovery_gpu_s": sum(r["work"] for r in hit)}


def mean_ci(xs):
    m = statistics.fmean(xs)
    if len(xs) < 2:
        return m, None
    t = T95[len(xs) - 2] if len(xs) - 1 <= len(T95) else 1.96
    return m, t * statistics.stdev(xs) / math.sqrt(len(xs))


def cmd_cluster(a):
    c, S = Calib(calib_path(a)), bytes_per_token(a.model)
    rows = []
    for mtbf_min in a.mtbf_min:
        for policy in a.policies:
            res = [simulate(a, c, S, mtbf_min * 60, policy, a.seed + k) for k in range(a.trials)]
            row = {"model": a.model, "gbps": a.gbps, "decodes": a.decodes, "rate": a.rate,
                   "mtbf_min": mtbf_min, "policy": policy, "backup_loss": a.backup_loss, "trials": a.trials}
            for m in ("hit", "slo_share", "stall_mean_s", "recovery_gpu_s"):
                mean, ci = mean_ci([x[m] for x in res])
                row[m], row[m + "_ci95"] = round(mean, 4), None if ci is None else round(ci, 4)
            rows.append(row)
            print(f"MTBF {mtbf_min:6.0f} min  {policy:14s} SLO share {row['slo_share']:.4f}  "
                  f"mean stall {row['stall_mean_s']:.3f} s  recovery GPU {row['recovery_gpu_s']:.1f} s")
    write(a.out, rows)
    print(f"MODEL output, calibrated on {c.path}")


def cmd_check(a):
    c = Calib(calib_path(a))
    S = bytes_per_token("1.5b")
    assert S == 28672, S                              # 28 KB/token, docs/LAB_HARDWARE.md
    assert abs(16384 * S / 1e6 - 469.8) < 0.1         # 469.8 MB at 16K tokens
    for n, ms in c.pts:                               # interpolation hits the measured points
        assert abs(c.t_rec(n) - ms) < 1e-6 * ms
    t = {k: v[0] for k, v in times(c, 16384, 0, 1e9, S, 20).items()}  # infinite link, g=0
    assert abs(t["backup"] - c.overhead) < 1e-3 and t["backup_lw"] <= t["backup"]
    t = {k: v[0] for k, v in times(c, 16384, 32, 1.0, S, 20).items()}
    assert t["backup_lw"] <= t["backup"] and t["split"] <= min(t["recompute"], t["backup_lw"]) + c.overhead
    print("all checks passed")


def write(path, rows):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if os.path.exists(path):
        sys.exit(f"{path} exists -- results are never overwritten; choose a new --out")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("wrote", path)


def main():
    ints = lambda s: [int(x) for x in s.split(",")]      # noqa: E731
    floats = lambda s: [float(x) for x in s.split(",")]  # noqa: E731
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("model", "cluster", "check"):
        p = sub.add_parser(name)
        p.add_argument("--model", choices=list(MODELS), default="1.5b")
        p.add_argument("--calib", default=None, help="CSV with length, recompute_ms, gpu_hit_ms")
        p.add_argument("--tpot-ms", type=float, default=20.0, help="time per output token")
        if name == "model":
            p.add_argument("--lengths", type=ints, default=[1024, 2048, 4096, 8192, 16384, 32768])
            p.add_argument("--gs", type=ints, default=[32, 512])
            p.add_argument("--gbps", type=floats, default=[1, 10, 25, 100, 200])
            p.add_argument("--out", required=True)
        if name == "cluster":
            p.add_argument("--decodes", type=int, default=4)
            p.add_argument("--rate", type=float, default=2.0, help="requests per second")
            p.add_argument("--hours", type=float, default=2.0)
            p.add_argument("--lengths", type=ints, default=[1024, 4096, 8192, 16384])
            p.add_argument("--out-tokens", type=int, default=256)
            p.add_argument("--mtbf-min", type=floats, default=[10, 30, 60, 240])
            p.add_argument("--gbps", type=float, default=10.0)
            p.add_argument("--detect-s", type=float, default=0.03, help="measured: 0.028-0.037 s (lab/README.md)")
            p.add_argument("--backup-loss", type=float, default=0.0)
            p.add_argument("--slo-gap", type=float, default=1.0)
            p.add_argument("--policies", type=lambda s: s.split(","),
                           default=["restart", "recompute", "backup", "backup_lw", "backup_lw_int8", "split"])
            p.add_argument("--trials", type=int, default=10)
            p.add_argument("--seed", type=int, default=1)
            p.add_argument("--out", required=True)
    a = ap.parse_args()
    {"model": cmd_model, "cluster": cmd_cluster, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    main()
