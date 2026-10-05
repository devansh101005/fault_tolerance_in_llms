"""
loadgen.py -- send requests to the workers and record what every request experienced.

WHAT IT DOES
    - Prompts: from a ShareGPT JSON file (--sharegpt), else synthetic. Fixed seed either way.
    - Arrivals: Poisson at --rate requests/s for --duration s. Open loop: a request is sent on
      schedule even if earlier ones are slow, like real users arriving.
    - Every request is streamed, so we see when its first token arrives (TTFT) and every gap.
    - Routing: round-robin over live workers (router.py).
    - If a worker dies mid-request, the request is re-sent to a live worker as
      prompt + text generated so far, asking only for the remaining tokens. The lost KV cache
      has to be recomputed there. This is the RESTART-FROM-SCRATCH BASELINE that KV backups
      are meant to beat.
    - Optional failure injection: --kill-worker W --kill-at T kills worker W at T seconds (via
      workers.py, so only our own PIDs). --restart-after S restarts it S seconds later and
      records the reload time.
    - Every request asks for exactly --max-tokens tokens (ignore_eos), so runs are comparable.
    - A read timeout (no data for 60 s) is NOT treated as a crash: status "timeout", no resend.

OUTPUT (all times are seconds since the run started, t = 0)
    <out>/<run_id>.csv        one row per request
    <out>/<run_id>.meta.json  command, git hash, machine, versions, settings, events (kill time ...)
    <out> is results/lab for real workers, lab/runs/mock for mock workers (never results/).

CSV COLUMNS
    sched_t / send_t       planned and actual send time (they should match; a gap = client overloaded)
    ttft_s                 first token time - send time
    tpot_s                 mean time per output token after the first
    max_gap_s              longest wait between two tokens (shows the stall of interrupted requests)
    fail_t                 when this request first hit a dead worker (empty if never)
    interrupted            1 if a worker died while serving it (stream had started)
    stall_s                time from fail_t to the next token
    out_tokens             output tokens received, counted from the token ids vLLM sends with each
                           chunk (return_token_ids); mock server: one per chunk
    out_chunks             streamed chunks received. Under load vLLM can pack several tokens into one
                           chunk, so this can be < out_tokens (seen on the lab PC, LOG 2026-10-05)

USAGE
    python lab/loadgen.py --launch test --run-id mock_smoke --rate 4 --duration 20 \
        --kill-worker 1 --kill-at 8 --restart-after 3
"""

import argparse
import asyncio
import csv
import importlib.metadata
import json
import os
import platform
import random
import socket
import subprocess
import sys
import time

import httpx

import workers
from router import Router

COLUMNS = ["req_id", "prompt_chars", "sched_t", "send_t", "first_token_t", "finish_t",
           "ttft_s", "e2e_s", "tpot_s", "max_gap_s", "out_tokens", "out_chunks", "attempts",
           "interrupted",
           "fail_t", "resume_t", "stall_s", "first_worker", "last_worker", "status"]


# ---------- workload ----------

def load_prompts(path, n, max_chars, rng):
    if path:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        pool = []
        for conv in data:
            turns = conv.get("conversations") or []
            if turns and turns[0].get("from") == "human" and turns[0].get("value", "").strip():
                pool.append(turns[0]["value"][:max_chars])
    else:
        words = "the a of to and in is it that for on with as was by at from this be or".split()
        pool = [" ".join(rng.choice(words) for _ in range(rng.randint(20, 600))) for _ in range(500)]
    rng.shuffle(pool)
    return [pool[i % len(pool)] for i in range(n)]


def arrival_times(rate, duration, rng):
    """Poisson process: gaps between arrivals are exponential with mean 1/rate."""
    t, out = 0.0, []
    while True:
        t += rng.expovariate(rate)
        if t >= duration:
            return out
        out.append(t)


# ---------- one request ----------

async def run_request(i, prompt, sched_t, ctx):
    await asyncio.sleep(max(0.0, sched_t - ctx.clock()))
    send_t = ctx.clock()
    text, tokens, chunks, attempts, interrupted, status = "", 0, 0, 0, 0, "ok"
    first_t = fail_t = resume_t = last_t = None
    max_gap = 0.0
    used = []

    while True:
        url = ctx.router.pick()
        if url is None:  # every worker is down: wait for one to come back
            if ctx.clock() - send_t > ctx.give_up:
                status = "gave_up"
                break
            await asyncio.sleep(0.2)
            continue
        attempts += 1
        used.append(url.rsplit(":", 1)[1])
        body = {"model": ctx.model, "prompt": prompt + text, "max_tokens": ctx.max_tokens - tokens,
                "stream": True, "temperature": 0.0,
                "ignore_eos": True,         # vLLM extras, both checked on vLLM 0.31.0 (LOG 2026-10-05)
                "return_token_ids": True}
        opened = False
        try:
            async with ctx.client.stream("POST", url + "/v1/completions", json=body) as r:
                opened = True
                if r.status_code != 200:
                    status = f"http_{r.status_code}"
                    break
                done = False
                async for line in r.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    if line == "data: [DONE]":
                        done = True
                        break
                    for c in json.loads(line[6:]).get("choices", []):
                        n = len(c.get("token_ids") or []) or (1 if c.get("text") else 0)
                        if n == 0:
                            continue
                        t = ctx.clock()
                        if first_t is None:
                            first_t = t
                        if last_t is not None:
                            max_gap = max(max_gap, t - last_t)
                        if fail_t is not None and resume_t is None:
                            resume_t = t
                        last_t = t
                        text += c.get("text") or ""
                        tokens += n
                        chunks += 1
                if done:
                    break
                raise httpx.RemoteProtocolError("stream ended without [DONE]")
        except httpx.ReadTimeout:
            # The worker is alive but too slow (overloaded). A crash shows up as a connection
            # reset/refused, not a timeout. Resending would only add load, so record and stop.
            status = "timeout"
            break
        except (httpx.TransportError, json.JSONDecodeError):
            ctx.router.mark_dead(url)
            interrupted = interrupted or int(opened)
            if fail_t is None:
                fail_t = ctx.clock()
            if tokens >= ctx.max_tokens:  # all tokens arrived, only the end marker was lost
                break

    finish_t = ctx.clock()
    r3 = lambda x: None if x is None else round(x, 4)
    return {
        "req_id": i, "prompt_chars": len(prompt), "sched_t": r3(sched_t), "send_t": r3(send_t),
        "first_token_t": r3(first_t), "finish_t": r3(finish_t),
        "ttft_s": r3(first_t - send_t) if first_t is not None else None,
        "e2e_s": r3(finish_t - send_t),
        "tpot_s": r3((last_t - first_t) / (tokens - 1)) if tokens > 1 else None,
        "max_gap_s": r3(max_gap), "out_tokens": tokens, "out_chunks": chunks, "attempts": attempts,
        "interrupted": interrupted, "fail_t": r3(fail_t), "resume_t": r3(resume_t),
        "stall_s": r3(resume_t - fail_t) if resume_t is not None else None,
        "first_worker": used[0] if used else None, "last_worker": used[-1] if used else None,
        "status": status,
    }


# ---------- failure injection ----------

async def inject_failure(ctx, a):
    await asyncio.sleep(max(0.0, a.kill_at - ctx.clock()))
    w = ctx.state["workers"][a.kill_worker]
    pid, asked = w["pid"], ctx.clock()
    await asyncio.to_thread(workers.kill, ctx.state, w)
    # the crash time is when the kill was SENT. SIGKILL on Linux takes effect at once;
    # taskkill on the Windows laptop takes ~1 s, so mock timings near the kill are blurred.
    ctx.events.append((asked, "kill", f"worker {a.kill_worker} pid {pid} "
                                      f"(kill call took {ctx.clock() - asked:.3f} s)"))
    if a.restart_after is None:
        return
    await asyncio.sleep(a.restart_after)
    ctx.events.append((ctx.clock(), "restart_begin", f"worker {a.kill_worker}"))
    reload_s = await asyncio.to_thread(workers.restart, ctx.state, w, a.reload_timeout)
    ctx.events.append((ctx.clock(), "restart_ready", f"worker {a.kill_worker} reload_s={reload_s}"))


# ---------- bookkeeping ----------

def git_hash():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"],
                                       stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "nogit"


def environment():
    info = {"host": socket.gethostname(), "platform": platform.platform(),
            "python": platform.python_version(), "git": git_hash(), "httpx": httpx.__version__}
    for pkg in ("vllm", "torch"):
        try:
            info[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            info[pkg] = None
    try:
        info["gpus"] = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,name,memory.total,driver_version", "--format=csv,noheader"],
            capture_output=True, text=True, check=True).stdout.strip().splitlines()
    except (OSError, subprocess.CalledProcessError):
        info["gpus"] = None
    return info


class Ctx:
    pass


async def main_async(a, out_dir):
    ctx = Ctx()
    ctx.state = workers.load(a.launch)
    ctx.model = a.model or ctx.state["model"]
    ctx.max_tokens, ctx.give_up = a.max_tokens, a.give_up
    ctx.events = []
    t0 = time.perf_counter()
    ctx.clock = lambda: time.perf_counter() - t0

    times = arrival_times(a.rate, a.duration, random.Random(a.seed))
    prompts = load_prompts(a.sharegpt, len(times), a.max_prompt_chars, random.Random(a.seed + 1))
    urls = [f"http://127.0.0.1:{w['port']}" for w in ctx.state["workers"]]
    timeout = httpx.Timeout(connect=2.0, read=60.0, write=10.0, pool=None)
    limits = httpx.Limits(max_connections=None, max_keepalive_connections=100)
    started_at = time.strftime("%Y-%m-%d %H:%M:%S")

    async with httpx.AsyncClient(timeout=timeout, limits=limits) as client:
        ctx.client = client
        ctx.router = Router(urls, client, ctx.clock, ctx.events)
        stop = asyncio.Event()
        watcher = asyncio.create_task(ctx.router.watch(stop))
        failure = asyncio.create_task(inject_failure(ctx, a)) if a.kill_worker is not None else None
        rows = await asyncio.gather(*(run_request(i, p, t, ctx)
                                      for i, (p, t) in enumerate(zip(prompts, times))))
        if failure:
            await failure  # wait for the restart to finish so the reload time is recorded
        stop.set()
        await watcher

    csv_path = os.path.join(out_dir, f"{a.run_id}.csv")
    with open(csv_path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    meta = {"run_id": a.run_id, "started_at": started_at, "command": " ".join(sys.argv),
            "settings": vars(a), "model": ctx.model, "mock": ctx.state["mock"],
            "workers": [{k: w[k] for k in ("worker", "gpu", "port")} for w in ctx.state["workers"]],
            "environment": environment(),
            "events": [{"t": round(t, 4), "event": e, "detail": d} for t, e, d in ctx.events]}
    with open(os.path.join(out_dir, f"{a.run_id}.meta.json"), "w") as fh:
        json.dump(meta, fh, indent=2)

    ok = [r for r in rows if r["status"] == "ok"]
    ttfts = [r["ttft_s"] for r in ok if r["ttft_s"] is not None]
    print(f"wrote {csv_path}: {len(rows)} requests, {len(ok)} ok, "
          f"{sum(r['interrupted'] for r in rows)} interrupted, "
          f"{sum(r['fail_t'] is not None for r in rows)} hit a dead worker, "
          f"mean TTFT {sum(ttfts) / max(len(ttfts), 1):.3f} s")
    for e in meta["events"]:
        print(f"  t={e['t']:8.3f}  {e['event']:14} {e['detail']}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch", required=True, help="workers started by workers.py launch")
    ap.add_argument("--run-id", required=True, help="e.g. 2026-10-07_kill_w1_r1")
    ap.add_argument("--model", default=None, help="default: the model the workers were launched with")
    ap.add_argument("--rate", type=float, required=True, help="requests per second")
    ap.add_argument("--duration", type=float, required=True, help="seconds of arrivals")
    ap.add_argument("--max-tokens", type=int, default=128)
    ap.add_argument("--sharegpt", default=None, help="ShareGPT JSON file (default: synthetic prompts)")
    ap.add_argument("--max-prompt-chars", type=int, default=4000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--kill-worker", type=int, default=None)
    ap.add_argument("--kill-at", type=float, default=60.0)
    ap.add_argument("--restart-after", type=float, default=None, help="seconds after the kill")
    ap.add_argument("--reload-timeout", type=float, default=900)
    ap.add_argument("--give-up", type=float, default=300, help="drop a request after this many seconds")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    mock = workers.load(a.launch)["mock"]
    out_dir = a.out or (os.path.join("lab", "runs", "mock") if mock else os.path.join("results", "lab"))
    if mock and os.path.abspath(out_dir).startswith(os.path.abspath("results")):
        sys.exit("mock runs must not write into results/ (they are not real measurements)")
    os.makedirs(out_dir, exist_ok=True)
    if os.path.exists(os.path.join(out_dir, f"{a.run_id}.csv")):
        sys.exit(f"{a.run_id}.csv already exists in {out_dir} -- results are never overwritten; pick a new --run-id")
    asyncio.run(main_async(a, out_dir))


if __name__ == "__main__":
    main()
