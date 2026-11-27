"""
diag_quality.py -- WHY does a restored request sometimes write different tokens than a request
that never crashed? (diagnosis of the E0 quality result, LOG 2026-11-27)

Hypothesis: greedy decoding picks the top token; when the top two tokens are almost tied, tiny
rounding differences (one-pass prefill of the g tokens vs step-by-step decode) flip the choice.
Then the divergence would happen at positions where the reference's top-1/top-2 gap is tiny, the
new token would be the reference's 2nd choice, and plain recompute (no backup) would diverge too.

FOR EACH PROMPT (windows of --length tokens of a text file), g = --g, all greedy, top-2 logprobs:
    ref          prefill on P, hand-off load on D, generate M tokens            (the reference)
    ref_again    exactly the same path again             (is the reference path itself repeatable?)
    recompute    prompt + ref[:g], nothing loaded, generate M - g               (control)
    backup_fp16  prompt + ref[:g], load the full-precision backup, generate M - g
Per (prompt, condition): first divergence vs the reference, the reference's top-1 minus top-2
logprob there, whether the new token was the reference's 2nd choice, and the largest difference of
the top-1 logprob before the divergence (how big the rounding differences are).

USAGE   python -m ftserve.diag_quality --launch <L> --run-id <id> --text-file data/pg1342.txt
OUTPUT  results/lab/<run-id>.csv + .meta.json
"""

import argparse
import csv
import json
import os
import statistics
import sys
import time

import httpx

from ftserve import kvstore, pd_launch

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
from loadgen import environment  # noqa: E402

COLUMNS = ["prompt", "condition", "loaded_tokens", "load_ok", "first_div", "match_frac", "ref_gap_at_div",
           "new_was_ref_2nd", "max_lp_diff_before_div", "ref_gap_median"]


def generate(client, url, model, ids, m, params):
    """Greedy generation. Returns [(token_id, top1_lp, top2_lp, top1_text, top2_text, chosen_text)]."""
    body = {"model": model, "prompt": ids, "max_tokens": m, "stream": True, "temperature": 0.0,
            "ignore_eos": True, "return_token_ids": True, "logprobs": 2}
    if params:
        body["kv_transfer_params"] = params
    out = []
    with client.stream("POST", url + "/v1/completions", json=body) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if not line.startswith("data: {"):
                continue
            for c in json.loads(line[6:]).get("choices", []):
                lp = c.get("logprobs") or {}
                for i, tok in enumerate(c.get("token_ids") or []):
                    top = sorted((lp.get("top_logprobs") or [{}])[i].items(), key=lambda kv: -kv[1])
                    top += [("", float("-inf"))] * (2 - len(top))
                    chosen = (lp.get("tokens") or [""] * (i + 1))[i]
                    out.append((tok, top[0][1], top[1][1], top[0][0], top[1][0], chosen))
    return out


def compare(ref, alt):
    """First divergence and details. ref/alt: lists from generate(), aligned at the same positions."""
    n = min(len(ref), len(alt))
    div = next((i for i in range(n) if ref[i][0] != alt[i][0]), -1)
    same = sum(1 for i in range(n) if ref[i][0] == alt[i][0])
    upto = n if div < 0 else div
    diff = max((abs(ref[i][1] - alt[i][1]) for i in range(upto)), default=0.0)
    gap = new2 = None
    if div >= 0:
        gap = ref[div][1] - ref[div][2]
        new2 = int(alt[div][5] == ref[div][4])  # the new token's text == reference's 2nd choice
    return div, round(same / max(len(ref), 1), 4), gap, new2, diff


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--launch", required=True)
    ap.add_argument("--run-id", required=True)
    ap.add_argument("--text-file", required=True)
    ap.add_argument("--length", type=int, default=1024)
    ap.add_argument("--prompts", type=int, default=10)
    ap.add_argument("--max-tokens", type=int, default=64)
    ap.add_argument("--g", type=int, default=16)
    ap.add_argument("--out", default=os.path.join("results", "lab"))
    a = ap.parse_args()

    prefill, decodes, model, store, block, state = pd_launch.load_cluster(a.launch)
    decode = decodes[0]
    path = os.path.join(a.out, f"{a.run_id}.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists -- pick a new --run-id")
    client = httpx.Client(timeout=httpx.Timeout(600.0, connect=5.0))
    with open(a.text_file, encoding="utf-8") as fh:
        text = fh.read()
    tokens, need = [], (a.prompts + 1) * a.length
    for i in range(0, len(text), 8000):  # same windows as quality.py
        r = client.post(prefill + "/tokenize", json={"model": model, "prompt": text[i:i + 8000],
                                                     "add_special_tokens": False})
        r.raise_for_status()
        tokens += r.json()["tokens"]
        if len(tokens) >= need:
            break
    windows = [tokens[i:i + a.length] for i in range(0, len(tokens) - a.length, a.length)][:a.prompts]
    n_stored = kvstore.stored_length(a.length, block)
    rows, k, started = [], 0, time.strftime("%Y-%m-%d %H:%M:%S")

    for p, ids in enumerate(windows):
        t1 = [x[0] for x in generate(client, prefill, model, ids, 1, None)]

        def run(prompt, m, params):
            nonlocal k
            k += 1
            tag = f"{a.run_id}-{k}"
            res = generate(client, decode, model, prompt, m, dict(params, ft_tag=tag))
            rec = kvstore.find_load(store, tag)
            return res, (rec["tokens"] if rec else 0), (bool(rec["ok"]) if rec else None)

        ref, ref_loaded, ref_ok = run(ids + t1, a.max_tokens, {})
        gaps = [x[1] - x[2] for x in ref]
        cont = ids + t1 + [x[0] for x in ref[:a.g]]
        tests = [("ref_again", ids + t1, a.max_tokens, {}, ref),
                 ("recompute", cont, a.max_tokens - a.g, {"ft_load": False}, ref[a.g:]),
                 ("backup_fp16", cont, a.max_tokens - a.g, {}, ref[a.g:])]
        rows.append({"prompt": p, "condition": "ref", "loaded_tokens": ref_loaded, "load_ok": ref_ok,
                     "first_div": "", "match_frac": "", "ref_gap_at_div": "", "new_was_ref_2nd": "",
                     "max_lp_diff_before_div": "", "ref_gap_median": round(statistics.median(gaps), 4)})
        for name, prompt, m, params, base in tests:
            alt, loaded, ok = run(prompt, m, params)
            div, match, gap, new2, diff = compare(base, alt)
            rows.append({"prompt": p, "condition": name, "loaded_tokens": loaded, "load_ok": ok,
                         "first_div": div, "match_frac": match,
                         "ref_gap_at_div": "" if gap is None else round(gap, 5),
                         "new_was_ref_2nd": "" if new2 is None else new2,
                         "max_lp_diff_before_div": round(diff, 5), "ref_gap_median": ""})
        kvstore.delete_backups(store, ids + t1 + [x[0] for x in ref], block)
        print(f"prompt {p}: " + "  ".join(
            f"{r['condition']} div={r['first_div']} gap={r['ref_gap_at_div']} 2nd={r['new_was_ref_2nd']}"
            for r in rows if r["prompt"] == p and r["condition"] != "ref"), flush=True)

    os.makedirs(a.out, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    meta = {"run_id": a.run_id, "started_at": started, "command": " ".join(sys.argv), "settings": vars(a),
            "model": model, "launch": state, "environment": environment()}
    with open(os.path.join(a.out, f"{a.run_id}.meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    print(f"wrote {path}: {len(rows)} rows")


if __name__ == "__main__":
    main()
