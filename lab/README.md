# lab/ — scripts that need GPUs

Written and tested on the laptop against a fake server on 2026-10-05 (see `LOG.md`).
**Run every command from the repo root.** Needs only the standard library, `httpx`
(installed with vLLM) and `matplotlib` (for the figure).

## Scripts

| Script | Job |
|---|---|
| `workers.py` | `launch` N vLLM servers, one per GPU given in `--gpus` (refuses GPUs already in use); writes PIDs to `lab/runs/<launch>.pids`; waits for `/health`. Also `status`, `kill` (simulated crash: SIGKILL to the worker's own process group), `restart` (prints reload time), `stop` (end of slot). Only ever touches PIDs from the `.pids` file, after checking they are still ours. |
| `router.py` | Round-robin over live workers; marks a worker dead on a network error and alive again when `/health` answers. Imported by `loadgen.py`, not a separate proxy (see `docs/DECISIONS.md` D-08). |
| `loadgen.py` | Poisson arrivals, streamed requests, one CSV row per request (TTFT, gaps, stall after a failure, which worker). Can kill a worker at a set time and restart it. Interrupted requests are re-sent as prompt + text so far (restart-from-scratch baseline). Writes `<run_id>.csv` + `<run_id>.meta.json` (command, git hash, versions, events). |
| `analyze_lab.py` | Per-run summary (TTFT before/after the kill, requests hit, stall, detection delay, reload time) and mean ± 95% CI over runs (t-distribution); timeline figure. |
| `mock_vllm.py` | Fake vLLM server for laptop testing. **Never a source of results.** Mock runs write to `lab/runs/mock/` (git-ignored), never to `results/`. |

## Quick start

```bash
# laptop test (no GPU)
python lab/workers.py launch --launch test --mock --n 2
python lab/loadgen.py --launch test --run-id smoke1 --rate 4 --duration 20 \
    --kill-worker 1 --kill-at 8 --restart-after 3
python lab/analyze_lab.py lab/runs/mock/smoke1.csv --tag smoke
python lab/workers.py stop --launch test

# lab (example uses GPUs 0,1 -- use the indices actually allotted)
python lab/workers.py launch --launch 2026-10-06_w2 --gpus 0,1 --model Qwen/Qwen2.5-7B-Instruct
python lab/loadgen.py --launch 2026-10-06_w2 --run-id 2026-10-07_kill_w1_r1 --rate 2 --duration 180 \
    --kill-worker 1 --kill-at 60 --restart-after 5 --sharegpt <path to ShareGPT json>
python lab/workers.py stop --launch 2026-10-06_w2
```

## Check on day 1 in the lab `[UNVERIFIED until then]`
- The installed vLLM accepts `ignore_eos` on `/v1/completions`.
- After `workers.py kill`, `nvidia-smi` shows that GPU's memory freed, i.e. the whole
  vLLM process tree died. Look at the tree first: `ps -o pid,pgid,cmd --forest -u $USER`.
- vLLM streams about one token per chunk (`out_chunks` close to `--max-tokens`).
- Detection delay (`detect_s`) is small on Linux. On the Windows laptop it is ~1 s
  only because `taskkill` is slow.

## Experiment 1 — failure baseline (target: Wed 7 Oct)
1. Launch 2 workers (Qwen2.5-7B-Instruct), router, load generator at a steady rate.
2. Run 60 s normally, kill worker 1 at t = 60 s, keep running to t = 180 s.
3. Record every request. Repeat 3–5 times.
4. Output: TTFT timeline, restarted requests' extra delay, reload time.

## Experiment 2 — restore vs recompute (stretch, Fri 9 Oct)
Enable vLLM KV offloading to CPU (flags depend on the installed version — see
`docs/LAB_SETUP.md` §7). For prompt lengths like 512 / 1k / 2k / 4k tokens,
compare TTFT when the KV cache is restored from CPU vs computed from scratch.

## Rules
- Pin GPUs explicitly. Check `nvidia-smi` first.
- Every run gets a `run_id` (date + tag) used in all file names.
- Log every run in `LOG.md` with the exact command, git hash, vLLM version.
