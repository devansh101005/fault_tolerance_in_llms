"""
bench_recovery.py -- experiment E1: how long does it take to get a crashed request going again?
One request at a time (no load), so the numbers show the recovery path itself.

FOR EACH PROMPT (random token ids, exact length n, fixed seed) and crash point g:
  1. prefill on P (max_tokens 1): our connector writes the backup        -> row "prefill"
  2. normal hand-off: the decode instance loads it and generates g tokens -> row "handoff"
     (this is what happened before the crash)
  3. the "crash": the request must continue on a decode instance from prompt + g tokens.
     We send that continuation with max_tokens 1 under each condition; its time to first token
     IS the recovery time (detection time is measured separately, in E2):
        recompute          ft_load=false: recompute all n+g tokens
        backup_fp16        load the kept full-precision backup, recompute the g tokens
        backup_int8        the same from the 8-bit backup (the full copy is deleted first)
        split              load only a fraction of the backup (layer-by-layer), compute the rest
     each backup condition at every emulated link speed in --gbps (0 = local RAM, no limit) and
     in sync and layer-by-layer mode.
  The decode instance has prefix caching OFF (pd_launch.py), so no condition can be helped by
  what an earlier condition left in GPU memory. Conditions run in a random (seeded) order.
  EVERY row is checked against <store>/_loads.jsonl: did the decode instance load exactly the
  expected number of tokens? Column as_expected. Rows with as_expected = 0 must not be reported.

USAGE (launch with 1 decode instance: python -m ftserve.pd_launch up --decodes 1 ...)
    python -m ftserve.bench_recovery run --launch 2026-11-30_b --run-id 2026-11-30_e1_s1 --seed 1
    python -m ftserve.analyze bench results/lab/2026-11-30_e1_s*.csv --tag 2026-11-30_e1
"""

import argparse
import csv
import json
import os
import random
import sys
import time

import httpx

from ftserve import kvstore, pd_launch

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
from loadgen import environment  # noqa: E402

COLUMNS = ["length", "g", "prompt", "condition", "gbps", "layerwise", "load_frac", "ttft_s",
           "expected_tokens", "loaded_tokens", "bytes", "read_s", "wait_s", "as_expected"]


def stream_ttft(client, url, model, ids, max_tokens, params):
    """Returns (seconds to first token, all token ids)."""
    body = {"model": model, "prompt": ids, "max_tokens": max_tokens, "stream": True,
            "temperature": 0.0, "ignore_eos": True, "return_token_ids": True}
    if params:
        body["kv_transfer_params"] = params
    toks, first = [], None
    t0 = time.perf_counter()
    with client.stream("POST", url + "/v1/completions", json=body) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line.startswith("data: {"):
                for c in json.loads(line[6:]).get("choices", []):
                    if c.get("token_ids"):
                        first = first or time.perf_counter() - t0
                        toks.extend(c["token_ids"])
    if first is None:
        raise RuntimeError("no token received")
    return first, toks


def conditions(a, rng):
    fp16, int8 = [], []
    modes = [False, True] if a.layerwise == "both" else [a.layerwise == "on"]
    for gbps in a.gbps:
        for lw in modes:
            fp16.append(("backup_fp16", gbps, lw, None))
            int8.append(("backup_int8", gbps, lw, None))
    for gbps in a.split_gbps:
        for frac in a.split_fracs:
            fp16.append(("split", gbps, True, frac))
    fp16.append(("recompute", 0.0, False, None))
    rng.shuffle(fp16)
    rng.shuffle(int8)
    return fp16, (int8 if a.int8 else [])


def cmd_run(a):
    prefill, decodes, model, store, block, state = pd_launch.load_cluster(a.launch)
    decode = decodes[a.decode]
    if state["mock"]:
        a.out = os.path.join("lab", "runs", "mock")  # fake numbers never go into results/
    if state["pd"]["quant"] != "int8" and a.int8:
        sys.exit("this launch writes no 8-bit copy (--quant none); run with --no-int8")
    rng = random.Random(a.seed)
    new_prompt = lambda n: [rng.randrange(1000, 150000) for _ in range(n)]  # noqa: E731
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, f"{a.run_id}.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists -- results are never overwritten; pick a new --run-id")
    rows, started, k = [], time.strftime("%Y-%m-%d %H:%M:%S"), 0
    client = httpx.Client(timeout=httpx.Timeout(600.0, connect=5.0))

    def measure(ids, max_tokens, params, expected, **info):
        nonlocal k
        k += 1
        tag = f"{a.run_id}-{k}"
        url = prefill if info["condition"] == "prefill" else decode
        t, toks = stream_ttft(client, url, model, ids, max_tokens, dict(params or {}, ft_tag=tag)
                              if url == decode else None)
        rec = kvstore.find_load(store, tag) if url == decode else None
        loaded = rec["tokens"] if rec else 0
        ok = (expected is None) or (loaded == expected and (rec is None or rec["ok"]))
        rows.append(dict(info, ttft_s=round(t, 5), expected_tokens=expected, loaded_tokens=loaded,
                         bytes=rec["bytes"] if rec else 0, read_s=rec["read_s"] if rec else None,
                         wait_s=rec["wait_s"] if rec else None, as_expected=int(ok)))
        return toks

    for n in a.lengths:
        for _ in range(a.warmup):  # unrecorded: first requests at a new length are slower
            ids = new_prompt(n)
            t1 = stream_ttft(client, prefill, model, ids, 1, None)[1]
            stream_ttft(client, decode, model, ids + t1, 2, None)
            kvstore.delete_backups(store, ids + t1, block)
        n_stored = kvstore.stored_length(n, block)
        for g in a.gs:
            for p in range(a.prompts):
                base = dict(length=n, g=g, prompt=p, gbps=0.0, layerwise=False, load_frac=None)
                ids = new_prompt(n)
                t1 = measure(ids, 1, None, None, **dict(base, condition="prefill"))
                gen = measure(ids + t1, g, {}, n_stored, **dict(base, condition="handoff"))
                cont = ids + t1 + gen
                fp16, int8 = conditions(a, rng)
                for group in (fp16, int8):
                    if group is int8 and group:
                        kvstore.drop_full_copy(store, kvstore.key_for(ids[:n_stored], block))
                    for name, gbps, lw, frac in group:
                        params: dict = {"ft_emu_gbps": gbps, "ft_layerwise": lw}
                        expected = n_stored
                        if name == "recompute":
                            params, expected = {"ft_load": False}, 0
                        if frac is not None:
                            params["ft_max_load_tokens"] = int(frac * n_stored)
                            expected = int(frac * n_stored) // block * block
                        measure(cont, 1, params, expected, **dict(base, condition=name, gbps=gbps,
                                                                    layerwise=lw, load_frac=frac))
                kvstore.delete_backups(store, cont, block)
            done = [r for r in rows if r["length"] == n and r["g"] == g]
            for c in ("recompute", "backup_fp16", "backup_int8"):
                ts = sorted(r["ttft_s"] for r in done if r["condition"] == c and r["gbps"] == 0)
                if ts:
                    print(f"n={n:6d} g={g:5d} {c:12s} median {ts[len(ts) // 2] * 1000:8.1f} ms", flush=True)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    meta = {"run_id": a.run_id, "started_at": started, "command": " ".join(sys.argv), "settings": vars(a),
            "model": model, "launch": state, "environment": environment()}
    with open(os.path.join(a.out, f"{a.run_id}.meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    bad = sum(1 for r in rows if not r["as_expected"])
    print(f"wrote {path}: {len(rows)} rows, {bad} NOT as expected" + (" <-- check before using!" if bad else ""))


def floats(s):
    return [float(x) for x in s.split(",")] if s else []


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--launch", required=True)
    r.add_argument("--run-id", required=True)
    r.add_argument("--seed", type=int, default=1)
    r.add_argument("--decode", type=int, default=0, help="which decode instance (index) to use")
    r.add_argument("--lengths", type=lambda s: [int(x) for x in s.split(",")],
                   default=[512, 1024, 2048, 4096, 8192, 16384])
    r.add_argument("--gs", type=lambda s: [int(x) for x in s.split(",")], default=[32, 512],
                   help="tokens generated before the crash")
    r.add_argument("--prompts", type=int, default=5, help="prompts per (length, g)")
    r.add_argument("--warmup", type=int, default=2)
    r.add_argument("--gbps", type=floats, default=[0.0, 25.0, 10.0, 1.0],
                   help="emulated link speeds for backup loads (0 = local RAM)")
    r.add_argument("--layerwise", choices=["off", "on", "both"], default="both")
    r.add_argument("--split-gbps", type=floats, default=[1.0, 10.0])
    r.add_argument("--split-fracs", type=floats, default=[0.25, 0.5, 0.75])
    r.add_argument("--no-int8", dest="int8", action="store_false")
    r.add_argument("--out", default=os.path.join("results", "lab"))
    a = ap.parse_args()
    {"run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
