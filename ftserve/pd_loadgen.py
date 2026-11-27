"""
pd_loadgen.py -- many requests through prefill -> decode, with a decode crash in the middle.
Used for experiment E2 (end-to-end crash, every policy) and E4 (does a decode crash spread to
the prefill side?).

WHAT IT DOES
    - Prompts: random token ids (fixed seed) with lengths drawn from --lengths. Content does not
      change compute cost; the same seed gives the same prompts for every policy.
    - Arrivals: Poisson at --rate for --duration seconds (open loop, like real users).
    - Each request: pd_client.PD.serve() with the chosen --policy.
    - --kill-worker W --kill-at T: SIGKILL decode instance W at T s (lab/workers.py, own PIDs only).
      --restart-after S: start it again S s later (cold restart, ~30 s model load on the lab PC).
    - A sampler records every 0.5 s: store size (backup memory), requests in flight, and the
      prefill instance's queue and KV-memory use from its /metrics (for E4).

OUTPUT (<out> = results/lab for real runs, lab/runs/mock for mock runs)
    <run_id>.csv           one row per request (columns: pd_client.COLUMNS)
    <run_id>.tokens.jsonl  output token ids per request (to check that restored requests produce
                           the same tokens as a run without a crash: analyze.py compare)
    <run_id>.timeline.csv  the 0.5 s samples
    <run_id>.meta.json     command, git hash, versions, settings, events (kill time, ...)

USAGE
    python -m ftserve.pd_loadgen --launch 2026-11-30_pd --run-id 2026-11-30_crash_backup_s1 \
        --policy backup --rate 1 --duration 120 --kill-worker 1 --kill-at 60 --seed 1
"""

import argparse
import asyncio
import csv
import json
import os
import random
import re
import sys
import time

import httpx

from ftserve import kvstore, pd_launch
from ftserve.pd_client import COLUMNS, PD, POLICIES, Settings

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
import workers  # noqa: E402
from loadgen import arrival_times, environment  # noqa: E402

METRICS = {"p_running": r"^vllm:num_requests_running(?:\{[^}]*\})? ([0-9.e+]+)$",
           "p_waiting": r"^vllm:num_requests_waiting(?:\{[^}]*\})? ([0-9.e+]+)$",
           "p_kv_usage": r"^vllm:(?:kv_cache_usage_perc|gpu_cache_usage_perc)(?:\{[^}]*\})? ([0-9.e+]+)$"}


def make_prompts(n, lengths, seed):
    rng = random.Random(seed)
    return [[rng.randrange(1000, 150000) for _ in range(rng.choice(lengths))] for _ in range(n)]


async def sampler(ctx, stop):
    while not stop.is_set():
        row = {"t": round(ctx.clock(), 3), "store_mb": round(kvstore.store_bytes(ctx.store) / 1e6, 2),
               "in_flight": ctx.in_flight}
        try:
            text = (await ctx.client.get(ctx.prefill + "/metrics", timeout=2)).text
            for k, pat in METRICS.items():
                vals = re.findall(pat, text, re.M)
                row[k] = sum(float(v) for v in vals) if vals else None
        except httpx.HTTPError:
            row.update({k: None for k in METRICS})
        ctx.timeline.append(row)
        await asyncio.sleep(0.5)


async def inject(ctx, a):
    await asyncio.sleep(max(0.0, a.kill_at - ctx.clock()))
    w = ctx.state["workers"][a.kill_worker]
    if w.get("role") != "decode":
        sys.exit("--kill-worker must be a decode instance")
    t = ctx.clock()
    await asyncio.to_thread(workers.kill, ctx.state, w)
    ctx.events.append((t, "kill", f"worker {a.kill_worker} pid {w['pid']}"))
    if a.restart_after is not None:
        await asyncio.sleep(a.restart_after)
        ctx.events.append((ctx.clock(), "restart_begin", f"worker {a.kill_worker}"))
        s = await asyncio.to_thread(workers.restart, ctx.state, w, 900)
        ctx.events.append((ctx.clock(), "restart_ready", f"worker {a.kill_worker} reload_s={s}"))


class Ctx:
    pass


async def run(a, out_dir):
    ctx = Ctx()
    ctx.prefill, decodes, model, ctx.store, block, ctx.state = pd_launch.load_cluster(a.launch)
    ctx.events, ctx.timeline, ctx.in_flight = [], [], 0
    t0 = time.perf_counter()
    ctx.clock = lambda: time.perf_counter() - t0
    times = arrival_times(a.rate, a.duration, random.Random(a.seed))
    prompts = make_prompts(len(times), a.lengths, a.seed + 1)
    s = Settings(policy=a.policy, layerwise=a.layerwise, emu_gbps=a.emu_gbps,
                 max_load_frac=a.max_load_frac, int8=a.int8, tag=a.run_id)
    started = time.strftime("%Y-%m-%d %H:%M:%S")
    timeout = httpx.Timeout(connect=2.0, read=120.0, write=10.0, pool=None)
    async with httpx.AsyncClient(timeout=timeout, limits=httpx.Limits(max_connections=None)) as client:
        ctx.client = client
        pd = PD(ctx.prefill, decodes, model, ctx.store, block, client, ctx.clock, ctx.events, s)
        stop = asyncio.Event()
        bg = [asyncio.create_task(pd.router.watch(stop)), asyncio.create_task(sampler(ctx, stop))]
        failure = asyncio.create_task(inject(ctx, a)) if a.kill_worker is not None else None

        async def one(i, ids, t):
            await asyncio.sleep(max(0.0, t - ctx.clock()))
            ctx.in_flight += 1
            try:
                row, toks = await pd.serve(i, ids, a.max_tokens)
            finally:
                ctx.in_flight -= 1
            row["sched_t"] = round(t, 4)
            return row, toks

        results = await asyncio.gather(*(one(i, p, t) for i, (p, t) in enumerate(zip(prompts, times))))
        if failure:
            await failure
        stop.set()
        await asyncio.gather(*bg)

    base = os.path.join(out_dir, a.run_id)
    with open(base + ".csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS + ["sched_t"], lineterminator="\n")
        w.writeheader()
        w.writerows(r for r, _ in results)
    with open(base + ".tokens.jsonl", "w", encoding="utf-8") as fh:
        for r, toks in results:
            fh.write(json.dumps({"req_id": r["req_id"], "tokens": toks}) + "\n")
    with open(base + ".timeline.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["t", "store_mb", "in_flight"] + list(METRICS), lineterminator="\n")
        w.writeheader()
        w.writerows(ctx.timeline)
    meta = {"run_id": a.run_id, "started_at": started, "command": " ".join(sys.argv), "settings": vars(a),
            "model": model, "mock": ctx.state["mock"], "launch": ctx.state, "environment": environment(),
            "events": [{"t": round(t, 4), "event": e, "detail": d} for t, e, d in ctx.events]}
    with open(base + ".meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    rows = [r for r, _ in results]
    print(f"wrote {base}.csv: {len(rows)} requests, {sum(r['status'] == 'ok' for r in rows)} ok, "
          f"{sum(r['interrupted'] for r in rows)} interrupted")
    for e in meta["events"]:
        print(f"  t={e['t']:8.3f}  {e['event']:14} {e['detail']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--policy", choices=POLICIES, default="backup")
    ap.add_argument("--rate", type=float, required=True)
    ap.add_argument("--duration", type=float, required=True)
    ap.add_argument("--lengths", type=lambda x: [int(v) for v in x.split(",")], default=[1024, 4096, 8192])
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--layerwise", action="store_true")
    ap.add_argument("--emu-gbps", type=float, default=0.0)
    ap.add_argument("--max-load-frac", type=float, default=None)
    ap.add_argument("--int8", action="store_true", help="keep only the 8-bit backup after the hand-off")
    ap.add_argument("--kill-worker", type=int, default=None)
    ap.add_argument("--kill-at", type=float, default=60.0)
    ap.add_argument("--restart-after", type=float, default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    mock = workers.load(a.launch)["mock"]
    out_dir = a.out or (os.path.join("lab", "runs", "mock") if mock else os.path.join("results", "lab"))
    if mock and os.path.abspath(out_dir).startswith(os.path.abspath("results")):
        sys.exit("mock runs must not write into results/")
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(os.path.join(out_dir, a.run_id + ".csv")):
        sys.exit(f"{a.run_id}.csv exists -- results are never overwritten; pick a new --run-id")
    asyncio.run(run(a, out_dir))


if __name__ == "__main__":
    main()
