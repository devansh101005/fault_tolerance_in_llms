"""
quality.py -- experiment E3: does restoring from an 8-bit backup change what the model writes?

Greedy decoding (temperature 0) is deterministic for a fixed input, so a restored request should
continue with the same tokens as a request that never crashed. We measure how often it does.

FOR EACH PROMPT (consecutive windows of n tokens of a real text file, tokenized by vLLM):
  1. prefill on P, normal hand-off, generate M tokens: the REFERENCE (no crash)
  2. for each crash point g: continue from prompt + first g reference tokens and generate the
     remaining M - g tokens under
        recompute     ft_load=false (control: shows how much even a full recompute differs,
                      since a one-pass prefill and step-by-step decode round slightly differently)
        backup_fp16   restore from the full-precision backup
        backup_int8   restore from the 8-bit backup (full copy deleted first)
     and compare with the reference: match_frac (share of equal positions), first_div (first
     position that differs, -1 = none), exact (1 if all equal).
  3. for the first --kv-error-prompts prompts: numeric error of the 8-bit copy, per layer
     (relative L2 error and max absolute error), from the real backup files    -> <run_id>_kverr.csv

USAGE (text file: any UTF-8 text in data/, which is git-ignored)
    python -m ftserve.quality run --launch 2026-11-30_b --run-id 2026-12-01_e3_s1 \
        --text-file data/pg1342.txt --length 2048 --prompts 30 --max-tokens 128 --gs 16,64
"""

import argparse
import csv
import json
import os
import sys
import time

import httpx

from ftserve import kvstore, pd_launch
from ftserve.bench_recovery import stream_ttft

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
from loadgen import environment  # noqa: E402

COLUMNS = ["prompt", "length", "g", "condition", "match_frac", "first_div", "exact", "loaded_tokens",
           "as_expected"]


def compare(ref, got):
    n = min(len(ref), len(got))
    same = [r == x for r, x in zip(ref, got)]
    first = next((i for i, s in enumerate(same) if not s), -1)
    return round(sum(same) / max(len(ref), 1), 4), first, int(n == len(ref) and all(same))


def kv_error(store, key):
    """Per-layer error of the 8-bit copy against the full-precision copy of one backup."""
    import safetensors.torch
    import torch

    from ftserve import kvquant
    d, rows = os.path.join(store, key), []
    for name in sorted(os.listdir(d)):
        if not name.endswith(".int8.safetensors"):
            continue
        layer = name[:-len(".int8.safetensors")]
        x = safetensors.torch.load_file(os.path.join(d, layer + ".safetensors"))["kv_cache"].float()
        y = kvquant.unpack(safetensors.torch.load_file(os.path.join(d, name)))
        rows.append({"layer": layer, "rel_l2": float(torch.linalg.norm(x - y) / torch.linalg.norm(x)),
                     "max_abs": float((x - y).abs().max()), "max_abs_x": float(x.abs().max())})
    return rows


def cmd_run(a):
    prefill, decodes, model, store, block, state = pd_launch.load_cluster(a.launch)
    decode = decodes[a.decode]
    out_dir = os.path.join("lab", "runs", "mock") if state["mock"] else a.out
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{a.run_id}.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists -- pick a new --run-id")
    client = httpx.Client(timeout=httpx.Timeout(600.0, connect=5.0))
    with open(a.text_file, encoding="utf-8") as fh:
        text = fh.read()
    # tokenize in pieces of ~8000 characters (a whole book is longer than --max-model-len)
    tokens, need = [], (a.prompts + 1) * a.length
    for i in range(0, len(text), 8000):
        r = client.post(prefill + "/tokenize", json={"model": model, "prompt": text[i:i + 8000],
                                                     "add_special_tokens": False})
        r.raise_for_status()
        tokens += r.json()["tokens"]
        if len(tokens) >= need:
            break
    windows = [tokens[i:i + a.length] for i in range(0, len(tokens) - a.length, a.length)][:a.prompts]
    if len(windows) < a.prompts:
        print(f"note: text gives only {len(windows)} prompts of {a.length} tokens")
    n_stored = kvstore.stored_length(a.length, block)
    rows, kverr, k = [], [], 0
    started = time.strftime("%Y-%m-%d %H:%M:%S")

    def gen(ids, m, params, expected):
        nonlocal k
        k += 1
        tag = f"{a.run_id}-{k}"
        toks = stream_ttft(client, decode, model, ids, m, dict(params, ft_tag=tag))[1]
        rec = kvstore.find_load(store, tag)
        loaded = rec["tokens"] if rec else 0
        return toks, loaded, int(loaded == expected)

    for p, ids in enumerate(windows):
        t1 = stream_ttft(client, prefill, model, ids, 1, None)[1]
        ref, loaded, ok = gen(ids + t1, a.max_tokens, {}, n_stored)
        if not ok:
            print(f"prompt {p}: hand-off did not load the backup ({loaded} tokens) -- skipped")
            continue
        key = kvstore.key_for(ids[:n_stored], block)
        if p < a.kv_error_prompts and not state["mock"] and state["pd"]["quant"] == "int8":
            kverr += [dict(r, prompt=p) for r in kv_error(store, key)]
        groups = [("recompute", {"ft_load": False}, 0), ("backup_fp16", {}, n_stored)]
        if state["pd"]["quant"] == "int8":
            groups.append(("backup_int8", {}, n_stored))
        for name, params, expected in groups:
            if name == "backup_int8":
                kvstore.drop_full_copy(store, key)
            for g in a.gs:
                toks, loaded, ok = gen(ids + t1 + ref[:g], a.max_tokens - g, params, expected)
                m, first, exact = compare(ref[g:], toks)
                rows.append({"prompt": p, "length": a.length, "g": g, "condition": name, "match_frac": m,
                             "first_div": first, "exact": exact, "loaded_tokens": loaded, "as_expected": ok})
        kvstore.delete_backups(store, ids + t1 + ref, block)
        print(f"prompt {p}: " + "  ".join(f"{r['condition']}/g{r['g']}={r['match_frac']:.2f}"
                                          for r in rows if r["prompt"] == p), flush=True)

    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    if kverr:
        with open(os.path.join(out_dir, f"{a.run_id}_kverr.csv"), "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=["prompt", "layer", "rel_l2", "max_abs", "max_abs_x"],
                               lineterminator="\n")
            w.writeheader()
            w.writerows(kverr)
    meta = {"run_id": a.run_id, "started_at": started, "command": " ".join(sys.argv), "settings": vars(a),
            "model": model, "launch": state, "environment": environment()}
    with open(os.path.join(out_dir, f"{a.run_id}.meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print(f"wrote {path}: {len(rows)} rows, {sum(1 for r in rows if not r['as_expected'])} NOT as expected")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--launch", required=True)
    r.add_argument("--run-id", required=True)
    r.add_argument("--text-file", required=True)
    r.add_argument("--decode", type=int, default=0)
    r.add_argument("--length", type=int, default=2048)
    r.add_argument("--prompts", type=int, default=30)
    r.add_argument("--max-tokens", type=int, default=128)
    r.add_argument("--gs", type=lambda s: [int(x) for x in s.split(",")], default=[16, 64])
    r.add_argument("--kv-error-prompts", type=int, default=5)
    r.add_argument("--out", default=os.path.join("results", "lab"))
    a = ap.parse_args()
    {"run": cmd_run}[a.cmd](a)


if __name__ == "__main__":
    main()
