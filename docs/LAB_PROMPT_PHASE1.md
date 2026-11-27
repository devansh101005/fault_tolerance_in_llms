# Instructions for Claude on the lab PC — Phase 1 experiments

Written 2026-11-27 on the laptop. Devansh pastes a short prompt that points here.
Goal: run experiments **E0–E4** of `ftserve/README.md` on the lab GPU, fix the code where the
real vLLM differs from what the laptop version assumed, and leave clean results + LOG entries.
**Report and slides are NOT your job** (done on the laptop).

## Before anything

1. Read `CLAUDE.md` (all rules apply: no git write commands, own PIDs only, ask before installs /
   deletes / sudo, never invent numbers, LOG.md append-only, `encoding="utf-8"`).
2. Read `ftserve/README.md`, `PLAN.md` §3–§5, `docs/DECISIONS.md` D-12.
3. Check: `hostname` (CSELAB11-36), `nvidia-smi` (GPU free? anyone else's process?),
   `df -h /dev/shm` (≥ 4 GB free), `python -c "import vllm; print(vllm.__version__)"` (0.31.0 expected),
   `git log --oneline -1` (the commit Devansh pushed with ftserve/).
4. `python -m unittest discover -s tests -t . -v` → 15 tests must pass (mock servers, no GPU).
5. `mkdir -p data && wget -O data/pg1342.txt https://www.gutenberg.org/cache/epub/1342/pg1342.txt`
   (public-domain text for E3; `data/` is git-ignored).

## Things the laptop could not check — verify against the INSTALLED vLLM first

`ftserve/backup_connector.py` was written from the vLLM **v0.31.0 tag on GitHub**, not the installed
copy. Before E0, compare with `python -c "import vllm, os; print(os.path.dirname(vllm.__file__))"`:
- `distributed/kv_transfer/kv_connector/v1/example_connector.py`: same hooks, same
  `kv_layer[slot // block_size, :, slot % block_size]` indexing, `_requests_need_load`,
  `scheduled_new_reqs[*].block_ids[0]`, `scheduled_cached_reqs.resumed_req_ids`.
- `v1/request.py`: `request.kv_transfer_params` comes from the request body.
- that attention layers call `wait_for_kv_layer_from_connector` / `maybe_save_kv_layer_to_connector`
  (grep in `vllm/`), needed for layer-by-layer loading and for saving.
- `vllm serve --help=all | grep -E "no-enable-prefix-caching|max-num-batched-tokens|block-size"`.
If anything differs, change our connector **minimally**, explain the change in a code comment and in
LOG.md, and re-run the unit tests.

## Run order (each step: run → check → LOG entry → tell Devansh in 2 lines)

| Step | Command | Pass condition |
|---|---|---|
| E0 | `bash ftserve/run_lab.sh e0 2>&1 \| tee lab/runs/$(date +%F)_e0.log` | bench: 0 rows with `as_expected=0`; quality: `backup_fp16` match ≈ 1.0; crash run: all requests `ok`, interrupted > 0 |
| E0b | same with `MODEL` 1.5B, P + 2 D at 0.30 each, `--max-len 8448` (by hand, then `down`) | all 3 instances start (G2). If not: F2 (0.5B for E2) |
| E1 | `bash ftserve/run_lab.sh e1` (tmux; ~3–4 h for 3 seeds) | summary written; `as_expected` drops = 0; print the 16K rows |
| E3 | `bash ftserve/run_lab.sh e3` | summaries for n = 1024 and 4096 |
| E2 | `SEEDS="1" bash ftserve/run_lab.sh e2`, look at the summary, then `SEEDS="2 3"` | every non-`fail` run: all `ok`; `compare` lines printed |
| E4 | `bash ftserve/run_lab.sh e4` | timelines written; P's "KV cache size" line from its log copied into LOG.md |
| Figures | `python -m ftserve.plots bench …_e1_summary.csv --g 32 --out figures/<date>_e1` (also `--g 512`), `crash`, `timeline` (one E2 + one E4 run), `quality` | PNGs in `figures/` |

Do one step per message to Devansh; wait for his OK before the next long run.

## Debugging rules

- First read the instance logs: `lab/runs/<launch>_prefill0.out`, `_decode1.out`, `_decode2.out`.
- `<store>/_loads.jsonl` says what every decode load did (`ok`, tokens, bytes, seconds).
- A warning "split over several steps (chunked prefill) -- NOT backed up" means `--max-len` /
  `--max-num-batched-tokens` is too small for the prompt.
- If layer-by-layer loads log `ok: false`: the hooks are not called → run E1 with `--layerwise off`
  and E2 without `--layerwise` (fallback F3 in PLAN.md); log it.
- Use `superpowers:systematic-debugging`-style: find the cause before changing code. Never "fix" a
  check to make it pass.
- Out-of-memory at launch: lower `--mem-*` shares or `--max-len`; record what worked.

## Safety (shared machine)

- Only `CUDA_VISIBLE_DEVICES=0` (the allotted GPU). Check `nvidia-smi` before every launch.
- Kill/stop only through `lab/workers.py` / `ftserve/pd_launch.py` (they check the PIDs are ours).
- `pd_launch down` empties only `/dev/shm/csd493*` stores. Do not delete anything else without asking.
- At the end of the session: `nvidia-smi` must show none of our processes.

## Logging (every run)

LOG.md entry (format in CLAUDE.md §5) with: exact command, git hash, vLLM/torch/driver versions
(the `.meta.json` files have them), the result file names, the 3–5 key numbers copied from the
summary CSVs (never rounded by memory), anything surprising, and fixes made to the code.
At the end: list changed files and a one-line commit message for Devansh. **Do not commit.**
