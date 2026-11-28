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
    paired   E2/E4: ours vs each baseline on the SAME crash. Runs with the same seed send the same
             prompts at the same times and kill at the same moment, so the same requests are hit
             under every policy. Compares them pair by pair. The honest unit is the CRASH (one per
             seed): requests hit by one crash share that crash and are not independent.

USAGE
    python -m ftserve.analyze bench results/lab/2026-11-30_e1_s*.csv --tag 2026-11-30_e1
    python -m ftserve.analyze crash results/lab/2026-12-01_crash_*.csv --tag 2026-12-01_e2
    python -m ftserve.analyze compare results/lab/A.tokens.jsonl results/lab/B.tokens.jsonl --csv results/lab/A.csv
    python -m ftserve.analyze quality results/lab/2026-12-02_e3_s1.csv --tag 2026-12-02_e3
    python -m ftserve.analyze paired results/lab/2026-11-27_e2_*_s?.csv --ours backup --tag 2026-11-27_e2
"""

import argparse
import csv
import json
import math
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


# ---------- E2 / E4: paired comparison on the same crash ----------

def sign_test(wins, n):
    """Two-sided exact sign test: chance of a split at least this uneven if both policies were
    equally likely to win each pair (ties dropped before calling). Binomial(n, 0.5)."""
    if n == 0:
        return None
    k = max(wins, n - wins)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n)


def hit_requests(path):
    """{req_id: row} of the requests interrupted by the crash in one run."""
    return {x["req_id"]: x for x in read(path) if x["interrupted"] == "1" and num(x["stall_s"]) is not None}


def cmd_paired(a):
    runs = {}                                    # (label, seed) -> (path, meta)
    for p in a.csvs:
        meta = json.load(open(p[:-4] + ".meta.json", encoding="utf-8"))
        if meta["settings"].get("kill_worker") is None:
            continue                             # no-crash reference: nothing to pair
        key = (label(meta), meta["settings"]["seed"])
        if key in runs:
            sys.exit(f"two runs with label {key[0]} and seed {key[1]}: {runs[key][0]} and {p}")
        runs[key] = (p, meta)
    seeds = sorted({s for lab, s in runs if lab == a.ours})
    if not seeds:
        sys.exit(f"no crash run with label '{a.ours}' among the inputs")
    baselines = sorted({lab for lab, _ in runs if lab != a.ours})
    per_req, summary = [], []
    for base in baselines:
        crash_diffs, crash_ratios, req_wins, req_n, crash_wins, crash_n = [], [], 0, 0, 0, 0
        problems = 0
        for s in seeds:
            if (base, s) not in runs:
                continue
            (po, mo), (pb, mb) = runs[(a.ours, s)], runs[(base, s)]
            ko = next((e["t"] for e in mo["events"] if e["event"] == "kill"), None)
            kb = next((e["t"] for e in mb["events"] if e["event"] == "kill"), None)
            ho, hb = hit_requests(po), hit_requests(pb)
            both = sorted(set(ho) & set(hb), key=int)
            # a pair is only fair if it is the same request: same prompt length, killed at the same time
            problems += len(set(ho) ^ set(hb)) + sum(ho[i]["prompt_tokens"] != hb[i]["prompt_tokens"] for i in both)
            if ko is None or kb is None or abs(ko - kb) > 1.0:
                problems += 1
            for i in both:
                so, sb = float(ho[i]["stall_s"]), float(hb[i]["stall_s"])
                per_req.append({"ours": a.ours, "baseline": base, "seed": s, "req_id": int(i),
                                "prompt_tokens": int(ho[i]["prompt_tokens"]),
                                "g_ours": ho[i]["g_at_fail"], "g_baseline": hb[i]["g_at_fail"],
                                "stall_ours_s": so, "stall_baseline_s": sb, "diff_s": r(sb - so, 4)})
                if so != sb:
                    req_n += 1
                    req_wins += so < sb
            if both:
                mo_ = statistics.fmean(float(ho[i]["stall_s"]) for i in both)
                mb_ = statistics.fmean(float(hb[i]["stall_s"]) for i in both)
                crash_diffs.append(mb_ - mo_)
                crash_ratios.append(mb_ / mo_ if mo_ > 0 else None)
                if mo_ != mb_:
                    crash_n += 1
                    crash_wins += mo_ < mb_
        if not crash_diffs:
            continue
        dm, dci = mean_ci(crash_diffs)
        ratios = [x for x in crash_ratios if x]
        summary.append({"ours": a.ours, "baseline": base, "crashes": len(crash_diffs),
                        "hit_requests": sum(1 for x in per_req if x["baseline"] == base),
                        "ours_faster_crashes": f"{crash_wins}/{crash_n}",
                        "sign_p_crashes": r(sign_test(crash_wins, crash_n), 4),
                        "ours_faster_requests": f"{req_wins}/{req_n}",
                        "sign_p_requests_not_independent": r(sign_test(req_wins, req_n), 4),
                        "stall_saved_per_crash_s": r(dm, 4), "stall_saved_ci95_s": r(dci, 4),
                        "baseline_over_ours_mean": r(statistics.fmean(ratios), 2) if ratios else None,
                        "pairing_problems": problems})
    for x in summary:
        print(f"{x['ours']} vs {x['baseline']:16s}: faster on {x['ours_faster_crashes']} crashes "
              f"(sign test p = {x['sign_p_crashes']}), {x['ours_faster_requests']} hit requests; "
              f"saves {x['stall_saved_per_crash_s']} +- {x['stall_saved_ci95_s']} s per crash; "
              f"pairing problems {x['pairing_problems']}")
    print("p over crashes is the honest test; requests hit by the same crash are not independent")
    write(out_path(a.csvs[0], a.tag, "paired_requests"), per_req)
    write(out_path(a.csvs[0], a.tag, "paired_summary"), summary)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bench", "crash", "quality", "paired"):
        p = sub.add_parser(name)
        p.add_argument("csvs", nargs="+")
        p.add_argument("--tag", required=True)
        if name == "crash":
            p.add_argument("--slo-ttft", type=float, default=2.0)
            p.add_argument("--slo-gap", type=float, default=1.0)
        if name == "paired":
            p.add_argument("--ours", default="backup", help="label of our policy (as in the crash summary)")
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--csv", help="the CSV of run a, to report interrupted requests separately")
    a = ap.parse_args()
    {"bench": cmd_bench, "crash": cmd_crash, "compare": cmd_compare, "quality": cmd_quality,
     "paired": cmd_paired}[a.cmd](a)


if __name__ == "__main__":
    main()
