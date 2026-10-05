"""
restore_vs_recompute.py -- how much faster is restoring a lost KV cache from CPU memory than
recomputing it? (PLAN Fri 9 Oct; motivation for KV backups)

SETUP (one vLLM worker, started by workers.py):
    VLLM_SERVER_DEV_MODE=1 python lab/workers.py launch --launch <L> --gpus 0 --gpu-mem 0.8 \
        --model Qwen/Qwen2.5-1.5B-Instruct --extra "--kv-offloading-size 4 --max-num-seqs 64"
    --kv-offloading-size: vLLM keeps copies of KV blocks in CPU RAM and loads them back instead
    of recomputing. VLLM_SERVER_DEV_MODE=1 enables POST /reset_prefix_cache, which empties the
    GPU cache only (the CPU copies stay).

FOR EACH PROMPT (random token ids of exact length L, fixed seed; content does not change the
compute cost), one request at a time, max_tokens = 1, so TTFT ~ prefill or restore time:
    recompute    first time the prompt is seen: full prefill      (= crash without backup)
    gpu_hit      sent again at once: KV still in GPU memory        (best case, reference)
    -- reset the GPU prefix cache (simulates: the GPU copy is lost) --
    cpu_restore  sent again: KV loaded from CPU RAM                (= what a backup gives)
Where the KV came from is CHECKED for every request with vLLM's /metrics counters
(prefix_cache_hits = from GPU, external_prefix_cache_hits = from CPU); column `as_expected`.
Before each length, --warmup unrecorded prompts are sent (first requests are slower).
NO IDLE PAUSES between requests: after ~1 s idle the GPU drops to a low clock (240 MHz, P8) and
the next short request is slower (512 tokens: median 55 ms back-to-back vs ~100 ms after a 0.7 s
pause; LOG 2026-10-05). A busy server never idles, so we poll instead of sleeping.

USAGE
    python lab/restore_vs_recompute.py run --launch 2026-10-05_restore --run-id 2026-10-05_rvr_s1 --seed 1
    python lab/restore_vs_recompute.py summary results/lab/2026-10-05_rvr_s*.csv --tag 2026-10-05_rvr
OUTPUT
    run:     results/lab/<run-id>.csv (one row per request) + <run-id>.meta.json
    summary: <dir>/<tag>_summary.csv: per length and condition, the median TTFT of each run, then
             mean and 95% CI over runs (t-distribution); speedup = recompute / cpu_restore
"""

import argparse
import csv
import json
import os
import random
import re
import statistics
import sys
import time

import httpx

import workers
from analyze_lab import mean_ci
from loadgen import environment

COLUMNS = ["length", "prompt", "condition", "ttft_s", "gpu_hit_tokens", "cpu_hit_tokens", "as_expected"]
CONDITIONS = ["recompute", "gpu_hit", "cpu_restore"]
COUNTERS = {"gpu": "vllm:prefix_cache_hits", "cpu": "vllm:external_prefix_cache_hits",
            "queries": "vllm:prefix_cache_queries"}


def counters(base):
    """Current totals of the two cache-hit counters from vLLM's /metrics page."""
    text = httpx.get(base + "/metrics", timeout=10).text
    out = {}
    for key, name in COUNTERS.items():
        values = re.findall(rf"^{name}_total{{[^}}]*}} ([0-9.e+]+)$", text, re.M)
        if not values:
            sys.exit(f"metric {name}_total not found -- is KV offloading enabled?")
        out[key] = sum(float(v) for v in values)
    return out


def ttft(base, model, ids):
    """Send the prompt (a list of token ids), ask for 1 token, return seconds to the first token."""
    body = {"model": model, "prompt": ids, "max_tokens": 1, "stream": True, "temperature": 0.0}
    t0 = time.perf_counter()
    with httpx.stream("POST", base + "/v1/completions", json=body, timeout=300) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line.startswith("data: {"):
                return time.perf_counter() - t0
    raise RuntimeError("no token received")


def measure(base, model, ids):
    """TTFT plus how many prompt tokens came from the GPU cache and from the CPU copy."""
    before = counters(base)
    t = ttft(base, model, ids)
    for _ in range(300):  # poll (no idle pause) until the counters include this request
        after = counters(base)
        if after["queries"] - before["queries"] >= len(ids):
            break
        time.sleep(0.01)
    else:
        sys.exit("vLLM counters did not update")
    return t, int(after["gpu"] - before["gpu"]), int(after["cpu"] - before["cpu"])


def reset_gpu_cache(base, tries=500):
    """Empty the GPU prefix cache (CPU copies stay). Fails while copies to CPU are still
    running, so retry until it succeeds -- this also waits for the backup to finish."""
    for _ in range(tries):
        if httpx.post(base + "/reset_prefix_cache", timeout=30).json().get("success"):
            return
        time.sleep(0.02)
    sys.exit("could not reset the GPU prefix cache")


def expected(condition, length, gpu, cpu):
    """Did the KV come from where the condition says? (vLLM always computes the last block.)"""
    full = length - 16  # all but the last block of 16 tokens
    if condition == "recompute":
        return gpu == 0 and cpu == 0
    if condition == "gpu_hit":
        return gpu >= full
    return gpu == 0 and cpu >= full


def cmd_run(a):
    state = workers.load(a.launch)
    base, model = f"http://127.0.0.1:{state['workers'][0]['port']}", state["model"]
    rng = random.Random(a.seed)
    new_prompt = lambda n: [rng.randrange(1000, 150000) for _ in range(n)]  # ordinary token ids
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.run_id}.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists -- results are never overwritten; pick a new --run-id")

    rows, started = [], time.strftime("%Y-%m-%d %H:%M:%S")
    for length in a.lengths:
        for _ in range(a.warmup):
            ttft(base, model, new_prompt(length))
        for p in range(a.prompts):
            ids = new_prompt(length)
            for condition in CONDITIONS:
                if condition == "cpu_restore":
                    reset_gpu_cache(base)
                t, gpu, cpu = measure(base, model, ids)
                rows.append({"length": length, "prompt": p, "condition": condition, "ttft_s": round(t, 5),
                             "gpu_hit_tokens": gpu, "cpu_hit_tokens": cpu,
                             "as_expected": int(expected(condition, length, gpu, cpu))})
        med = {c: statistics.median(r["ttft_s"] for r in rows if r["length"] == length and r["condition"] == c)
               for c in CONDITIONS}
        print(f"L={length:6d}  median TTFT  recompute {med['recompute']*1000:8.1f} ms   "
              f"gpu_hit {med['gpu_hit']*1000:7.1f} ms   cpu_restore {med['cpu_restore']*1000:7.1f} ms", flush=True)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    meta = {"run_id": a.run_id, "started_at": started, "command": " ".join(sys.argv), "settings": vars(a),
            "model": model, "launch": state, "environment": environment()}
    with open(os.path.join(a.out, f"{a.run_id}.meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    bad = sum(1 for r in rows if not r["as_expected"])
    print(f"wrote {path}: {len(rows)} requests, {bad} not served from the expected place")


def cmd_summary(a):
    runs = []
    for p in a.csvs:
        with open(p, encoding="utf-8") as fh:
            runs.append([r for r in csv.DictReader(fh) if r["as_expected"] == "1"])
    lengths = sorted({int(r["length"]) for run in runs for r in run})
    out = []
    for length in lengths:
        med = {c: [statistics.median(float(r["ttft_s"]) for r in run
                                     if int(r["length"]) == length and r["condition"] == c) for run in runs]
               for c in CONDITIONS}
        speed = [rc / cr for rc, cr in zip(med["recompute"], med["cpu_restore"])]
        row = {"length": length, "runs": len(runs)}
        for c in CONDITIONS:
            row[f"{c}_ms"], row[f"{c}_ci95_ms"] = [None if x is None else round(x * 1000, 2)
                                                  for x in mean_ci(med[c])]
        row["speedup"], row["speedup_ci95"] = [None if x is None else round(x, 2) for x in mean_ci(speed)]
        out.append(row)
        print(f"L={length:6d}  recompute {row['recompute_ms']:8.1f} ± {row['recompute_ci95_ms']} ms   "
              f"cpu_restore {row['cpu_restore_ms']:7.1f} ± {row['cpu_restore_ci95_ms']} ms   "
              f"gpu_hit {row['gpu_hit_ms']:6.1f} ms   speedup {row['speedup']} ± {row['speedup_ci95']}")
    path = os.path.join(os.path.dirname(a.csvs[0]) or ".", f"{a.tag}_summary.csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(out)
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--launch", required=True, help="the worker started by workers.py launch")
    r.add_argument("--run-id", required=True)
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--lengths", type=lambda s: [int(x) for x in s.split(",")],
                   default=[512, 1024, 2048, 4096, 8192, 16384])
    r.add_argument("--prompts", type=int, default=10, help="prompts per length")
    r.add_argument("--warmup", type=int, default=2, help="unrecorded prompts before each length")
    r.add_argument("--out", default=os.path.join("results", "lab"))
    s = sub.add_parser("summary")
    s.add_argument("csvs", nargs="+")
    s.add_argument("--tag", required=True)
    a = ap.parse_args()
    {"run": cmd_run, "summary": cmd_summary}[a.cmd](a)


if __name__ == "__main__":
    main()
