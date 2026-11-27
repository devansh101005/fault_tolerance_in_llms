"""
analyze.py -- summaries of the ftserve experiments: mean and 95% CI over runs (seeds), with the
t-distribution helper from lab/analyze_lab.py. Each summary is written next to its inputs.

    bench    E1: per (length, g, condition, link speed, mode): median recovery time of each run,
             then mean +- CI over runs; speedup = recompute / condition (per run, then averaged).
             Rows with as_expected = 0 are dropped (and counted).
    crash    E2/E4: per run: requests hit by the crash, their stall (crash -> next token),
             detection delay, share of requests meeting the SLO, peak backup memory.
             Then mean +- CI over runs with the same settings.
             SLO (stated in the report): TTFT <= --slo-ttft AND no gap between tokens > --slo-gap.
    compare  do two runs with the same prompts produce the same tokens? (crash run vs no-crash run)
    quality  E3: match with the no-crash reference per (condition, g), mean +- CI over prompts.

USAGE
    python -m ftserve.analyze bench results/lab/2026-11-30_e1_s*.csv --tag 2026-11-30_e1
    python -m ftserve.analyze crash results/lab/2026-12-01_crash_*.csv --tag 2026-12-01_e2
    python -m ftserve.analyze compare results/lab/A.tokens.jsonl results/lab/B.tokens.jsonl --csv results/lab/A.csv
    python -m ftserve.analyze quality results/lab/2026-12-02_e3_s1.csv --tag 2026-12-02_e3
"""

import argparse
import csv
import json
import os
import statistics
import sys
from collections import defaultdict

from ftserve import pd_launch

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
from analyze_lab import mean_ci  # noqa: E402


def read(path):
    with open(path, encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def num(x):
    return None if x in (None, "", "None") else float(x)


def r(x, d=2):
    return None if x is None else round(x, d)


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print("wrote", path)


def out_path(first_input, tag, what):
    return os.path.join(os.path.dirname(first_input) or ".", f"{tag}_{what}.csv")


# ---------- E1 ----------

BENCH_KEY = ("length", "g", "condition", "gbps", "layerwise", "load_frac")


def cmd_bench(a):
    per_run, dropped = [], 0
    for p in a.csvs:
        rows = read(p)
        dropped += sum(1 for x in rows if x["as_expected"] != "1")
        groups = defaultdict(list)
        for x in rows:
            if x["as_expected"] == "1":
                groups[tuple(x[k] for k in BENCH_KEY)].append(float(x["ttft_s"]))
        mb = defaultdict(list)
        for x in rows:
            mb[tuple(x[k] for k in BENCH_KEY)].append(float(x["bytes"] or 0) / 1e6)
        per_run.append(({k: statistics.median(v) for k, v in groups.items()},
                        {k: statistics.fmean(v) for k, v in mb.items()}))
    keys = sorted({k for med, _ in per_run for k in med},
                  key=lambda k: (int(k[0]), int(k[1]), k[2], float(k[3]), k[4], k[5]))
    out = []
    for k in keys:
        med = [m.get(k) for m, _ in per_run]
        rec = [m.get(k[:2] + ("recompute", "0.0", "False", "")) for m, _ in per_run]
        speed = [rc / x for rc, x in zip(rec, med) if rc and x]
        mean, ci = mean_ci(med)
        smean, sci = mean_ci(speed)
        out.append(dict(zip(BENCH_KEY, k), runs=sum(m is not None for m in med),
                        ms=r(mean and mean * 1000), ci95_ms=r(ci and ci * 1000),
                        speedup_vs_recompute=r(smean), speedup_ci95=r(sci),
                        loaded_mb=r(statistics.fmean([b[k] for _, b in per_run if k in b]))))
    print(f"{dropped} rows dropped (as_expected = 0)")
    write(out_path(a.csvs[0], a.tag, "summary"), out)


# ---------- E2 / E4 ----------

def label(meta):
    s = meta["settings"]
    parts = [s["policy"]]
    if s.get("int8"):
        parts.append("int8")
    if s.get("layerwise"):
        parts.append("lw")
    if s.get("emu_gbps"):
        parts.append(f"{s['emu_gbps']:g}gbps")
    if s.get("max_load_frac") is not None:
        parts.append(f"frac{s['max_load_frac']:g}")
    if s.get("restart_after") is not None:
        parts.append("coldrestart")
    if s.get("kill_worker") is None:
        parts.append("nocrash")
    return "_".join(parts)


def run_stats(path, a):
    rows = read(path)
    meta = json.load(open(path[:-4] + ".meta.json", encoding="utf-8"))
    kill = next((e["t"] for e in meta["events"] if e["event"] == "kill"), None)
    hit = [x for x in rows if x["interrupted"] == "1"]
    stalls = [num(x["stall_s"]) for x in hit if num(x["stall_s"]) is not None]
    ok = [x for x in rows if x["status"] == "ok"]
    slo = [x for x in ok if num(x["ttft_s"]) is not None and num(x["ttft_s"]) <= a.slo_ttft
           and (num(x["max_gap_s"]) or 0) <= a.slo_gap]
    tl_path = path[:-4] + ".timeline.csv"
    store = [num(t["store_mb"]) for t in read(tl_path)] if os.path.exists(tl_path) else []
    return {"run": os.path.basename(path)[:-4], "label": label(meta), "seed": meta["settings"]["seed"],
            "requests": len(rows), "ok_share": len(ok) / max(len(rows), 1), "interrupted": len(hit),
            "failed": sum(1 for x in rows if x["status"] != "ok"),
            "stall_mean_s": statistics.fmean(stalls) if stalls else None,
            "stall_max_s": max(stalls) if stalls else None,
            "detect_mean_s": statistics.fmean([num(x["fail_t"]) - kill for x in hit]) if hit and kill else None,
            "e2e_hit_mean_s": statistics.fmean([num(x["e2e_s"]) for x in hit]) if hit else None,
            "slo_share": len(slo) / max(len(rows), 1), "store_peak_mb": max(store) if store else None}


def cmd_crash(a):
    runs = [run_stats(p, a) for p in a.csvs]
    write(out_path(a.csvs[0], a.tag, "runs"), [{k: (r(v, 4) if isinstance(v, float) else v)
                                                for k, v in x.items()} for x in runs])
    groups = defaultdict(list)
    for x in runs:
        groups[x["label"]].append(x)
    out = []
    for lab, xs in sorted(groups.items()):
        row = {"label": lab, "runs": len(xs)}
        for m in ("interrupted", "stall_mean_s", "stall_max_s", "detect_mean_s", "e2e_hit_mean_s",
                  "slo_share", "ok_share", "store_peak_mb"):
            mean, ci = mean_ci([x[m] for x in xs])
            row[m], row[m + "_ci95"] = r(mean, 4), r(ci, 4)
        out.append(row)
    print(f"SLO: TTFT <= {a.slo_ttft} s and every gap between tokens <= {a.slo_gap} s")
    write(out_path(a.csvs[0], a.tag, "summary"), out)


def load_tokens(path):
    with open(path, encoding="utf-8") as fh:
        return {d["req_id"]: d["tokens"] for d in map(json.loads, fh)}


def cmd_compare(a):
    x, y = load_tokens(a.a), load_tokens(a.b)
    hit = {int(row["req_id"]) for row in read(a.csv) if row["interrupted"] == "1"} if a.csv else set()
    for name, ids in (("all", set(x) & set(y)), ("interrupted", (set(x) & set(y)) & hit)):
        if ids:
            same = sum(x[i] == y[i] for i in ids)
            print(f"{name:12s}: {same}/{len(ids)} requests produced identical tokens")


# ---------- E3 ----------

def cmd_quality(a):
    rows = [x for p in a.csvs for x in read(p)]
    bad = sum(1 for x in rows if x["as_expected"] != "1")
    rows = [x for x in rows if x["as_expected"] == "1"]
    # Paired with the recompute control of the same prompt and g: greedy decoding flips at near-ties
    # even WITHOUT a backup (one-pass vs step-by-step rounding; LOG 2026-11-27, diag_quality.py),
    # so a match of 1.0 is not reachable. vs_recompute ~ 0 means "as good as recomputing".
    control = {(x["prompt"], x["g"]): float(x["match_frac"]) for x in rows if x["condition"] == "recompute"}
    out = []
    for key in sorted({(x["condition"], int(x["g"])) for x in rows}):
        xs = [x for x in rows if (x["condition"], int(x["g"])) == key]
        m, ci = mean_ci([float(x["match_frac"]) for x in xs])
        d, dci = mean_ci([float(x["match_frac"]) - control[(x["prompt"], x["g"])] for x in xs
                          if (x["prompt"], x["g"]) in control])
        divs = [int(x["first_div"]) for x in xs if int(x["first_div"]) >= 0]
        out.append({"condition": key[0], "g": key[1], "prompts": len(xs), "match_mean": r(m, 4),
                    "match_ci95": r(ci, 4), "vs_recompute_mean": r(d, 4), "vs_recompute_ci95": r(dci, 4),
                    "exact_share": r(statistics.fmean(int(x["exact"]) for x in xs), 4),
                    "first_div_median": statistics.median(divs) if divs else None})
    print(f"{bad} rows dropped (as_expected = 0)")
    write(out_path(a.csvs[0], a.tag, "summary"), out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bench", "crash", "quality"):
        p = sub.add_parser(name)
        p.add_argument("csvs", nargs="+")
        p.add_argument("--tag", required=True)
        if name == "crash":
            p.add_argument("--slo-ttft", type=float, default=2.0)
            p.add_argument("--slo-gap", type=float, default=1.0)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--csv", help="the CSV of run a, to report interrupted requests separately")
    a = ap.parse_args()
    {"bench": cmd_bench, "crash": cmd_crash, "compare": cmd_compare, "quality": cmd_quality}[a.cmd](a)


if __name__ == "__main__":
    main()
