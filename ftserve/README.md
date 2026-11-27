# ftserve/ — fault-tolerant prefill/decode serving on vLLM (Phase 1 prototype)

**Idea (DistServe §4.3 gap, D-10/D-11):** in P/D-disaggregated serving the prefill instance already
produces each prompt's KV cache and hands it to a decode instance. We **keep that copy as a backup**
after the hand-off. If the decode instance crashes, another decode instance **loads the backup and
recomputes only the g tokens generated so far**, instead of recomputing the whole prompt. Extras
(D-11): 8-bit backups, load-part/recompute-rest (split) restore with layer-by-layer overlap, and a
measurement of whether a decode crash spreads to the prefill side.

Written on the laptop on 27 Nov 2026. **Everything except `backup_connector.py` is tested on the laptop
against fake servers** (`python -m unittest discover -s tests -t . -v`, 15 tests). The connector runs
inside vLLM and can only be tested on the lab PC (step E0 below).

## Files

| File | Job |
|---|---|
| `backup_connector.py` | Our vLLM KV connector (subclass of vLLM 0.31.0's `ExampleConnector`). Prefill saves KV per layer to the store (+ 8-bit copy), decode loads the **longest stored prefix**, per-request options via `kv_transfer_params` (`ft_load`, `ft_max_load_tokens`, `ft_layerwise`, `ft_emu_gbps`, `ft_tag`). Logs every load to `<store>/_loads.jsonl`. |
| `kvstore.py` | Store layout and naming (chain hash per 16-token block), lookup, clean-up. No vLLM/torch. |
| `kvquant.py` | INT8 with one fp16 scale per 32 numbers (1.88× smaller). |
| `pd_client.py` | **Recovery manager**: request flow prefill → hand-off → decode; on a decode crash applies the policy `fail` / `restart` / `recompute` / `retry_prefill` / `backup` (ours); deletes backups when the request ends. |
| `pd_launch.py` | Starts P + 1–2 decode instances on one GPU (through `lab/workers.py`: own PIDs only, GPU pinned). |
| `bench_recovery.py` | **E1**: recovery time vs prompt length, crash point, link speed, 8-bit, split, layer-by-layer. Every row checked against the load log (`as_expected`). |
| `pd_loadgen.py` | **E2/E4**: Poisson load through P/D, kill a decode instance, every policy; per-request CSV, output tokens, 0.5 s timeline (backup memory, prefill queue/KV use). |
| `quality.py` | **E3**: do 8-bit restores change the greedy output? (+ per-layer numeric error) |
| `analyze.py` | Mean ± 95% CI over runs; `compare` checks identical tokens vs a no-crash run. |
| `plots.py` | Figures from the summaries only. |
| `mock_pd.py` | Fake P/D servers for laptop tests. **Never a source of results** (writes to `lab/runs/mock/`). |
| `run_lab.sh` | The lab experiments as fixed command sequences: `e0` … `e4`. |
| `../sim/recovery_sim.py` | Timing model calibrated on our measurements + cluster simulation (laptop). |

## Experiments (what each one proves)

| ID | Question | Setup | Output |
|---|---|---|---|
| **E0** | Does the connector work at all? (saves, loads, restores, same tokens) | 0.5B, P + 2 D, tiny sizes | all `as_expected = 1`; `backup_fp16` match ≈ 1.0 |
| **E1** | How fast is restore vs recompute, per n, g, link speed, 8-bit, split, layer-by-layer? | 1.5B, P + 1 D, n = 512…16K, g = 32/512, 0/25/10/1 Gbit/s emulated, 3 seeds | `<D>_e1_summary.csv` → figures vs length / vs Gbit/s / split |
| **E2** | Under load, with a real crash: stall of hit requests, SLO share, correctness, backup memory — for every policy | 1.5B, P + 2 D, 1 req/s, n = 1K–8K, kill D1 at 60 s, 11 configs × 3 seeds | `<D>_e2_summary.csv`, `compare` lines |
| **E3** | Does the 8-bit backup change outputs? | 1.5B, real text (`data/pg1342.txt`), n = 1K/4K, 30 prompts, crash at g = 16/64 | `<D>_e3_n*_summary.csv`, `_kverr.csv` |
| **E4** | Does a decode crash spread to the prefill side? | 1.5B, P + **1** D, kill + cold restart (~30 s), backup vs recompute | timeline: backup memory, prefill queue; P's KV capacity from its log |
| **S1** | What if links/prompts/clusters were bigger? | `sim/recovery_sim.py model` + `cluster`, calibrated on E1 | labelled **model** results |

**Emulated link (`ft_emu_gbps`)**: the lab has one GPU, so the "other machine" is emulated: a load
takes at least bytes × 8 / B seconds. Say this plainly in the report: it models bandwidth only (no
latency jitter, no shared link).

**Known limits (put in the report):** one machine; synchronous saving on the prefill side (its cost is
measured as the `prefill` rows of E1, quant none vs int8 can be compared across launches);
`--max-num-batched-tokens` must cover the longest prompt (no chunked prefill); P crash not handled
(out of scope); single-GPU instances.

## Quick start (lab, inside WSL)

```bash
cd ~/fault_tolerance_in_llms && source ~/venvs/csd493/bin/activate
python -m unittest discover -s tests -t . -v                 # 15 tests, no GPU
nvidia-smi                                                   # GPU free?
mkdir -p data && wget -O data/pg1342.txt https://www.gutenberg.org/cache/epub/1342/pg1342.txt  # public-domain text for E3 (git-ignored)
tmux new -s ft
bash ftserve/run_lab.sh e0 2>&1 | tee lab/runs/$(date +%F)_e0.log
```
