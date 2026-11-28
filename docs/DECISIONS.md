# Decisions

Numbered decision records. Never delete one — if a decision is reversed, add a
new record that supersedes it.

Format: **D-NN — Title** · date · status (Active / Superseded by D-xx)
— Decision · Why · Alternatives considered

---

### D-01 — Advisor and topic
2026-07 · Active
- **Decision:** Work under Dr. Archit Somani on "Design a Distributed computing
  framework for efficient AI/ML models".
- **Why:** Best overlap of distributed systems with Devansh's backend + ML
  deployment background.
- **Alternatives:** Distributed RL for multi-agent coordination (same advisor);
  topics under other faculty.

### D-02 — Proposal form title: Byzantine-resilient training
2026-07-29 · Superseded by D-05
- **Decision:** Proposal form titled "Byzantine-Resilient Distributed Computing
  Framework for Efficient AI/ML Model Training", based on the 24 Jul meeting.
- **Why:** Advisor mentioned malicious nodes / Byzantine issues in that meeting.

### D-03 — Inference (serving) side, not training
2026-09 · Active
- **Decision:** Focus on distributed LLM serving.
- **Why:** Matches past work (queues, workers, deployment, latency); experiments
  feasible on a few GPUs; advisor said both sides acceptable.
- **Alternatives:** Distributed training efficiency (needs large clusters).

### D-04 — Drop the six candidate serving topics
2026-09-30 · Active
- **Decision:** Do not pursue PD-split crossover, cache placement, cache-aware
  routing, predictive KV movement for agents, autoscaling, or mixed-GPU routing.
- **Why:** Each was already done, settled, crowded, or untestable — see
  `PROJECT_CONTEXT.md` §6.

### D-05 — Fault tolerance in distributed LLM serving, building on LUMEN
2026-10-02 · Superseded by D-10 (the topic stays; LUMEN is no longer the base paper)
- **Decision:** Main contribution = fault tolerance for split prefill/decode
  serving using the hand-off as a backup; supporting contribution =
  machine-aware, load-balanced backup placement.
- **Why:** LUMEN (June 2026) leaves gaps G1–G3 (`LUMEN_NOTES.md` §5); fault
  tolerance stays close to the original proposal theme; squarely distributed
  systems (advisor's field).
- **Alternatives:** Direction B — reproduce and extend a recent serving paper
  (kept as fallback F2).

### D-06 — Correct attribution of LUMEN's 23.8% figure
2026-10-02 · Active
- **Decision:** Cite the 23.8% figure only as evidence for gap G2 (one backup is
  not enough), not G1 (same-machine placement).
- **Why:** 15/63 = 23.8% — the figure is explained by random co-failure of the
  backup holder.

### D-07 — Initial-results plan for 12 Oct review
2026-10-03 · Active
- **Decision:** Show (1) placement simulation under worker vs machine failures,
  (2) real 2-GPU failure baseline, plus if possible (3) reload time and
  (4) restore-vs-recompute cost.
- **Why:** Advisor asked for initial results before full commitment; only 2 GPUs
  (3–5 PM) requested.

### D-08 — Lab harness design: client-side router; resend prompt + generated text
2026-10-05 · Active
- **Decision:** (1) Routing (round-robin over live workers) runs inside the load
  generator (`lab/router.py` imported by `lab/loadgen.py`), not as a separate HTTP
  proxy. (2) The restart-from-scratch baseline re-sends an interrupted request to a
  live worker as *prompt + text generated so far*, asking only for the remaining
  tokens, so the lost KV cache is recomputed for everything the request had.
- **Why:** (1) One process and one clock records every timestamp; no extra hop
  adds latency; fewer parts to explain. (2) This is what a real system without KV
  backups must do, and it is the cost KV backups are meant to remove.
- **Alternatives:** A separate proxy (`router.py` as a server) — revisit in L2 if
  the backup coordinator must outlive the clients. Re-sending only the original
  prompt — rejected: it would throw away tokens the user already saw.

### D-09 — Lab worker settings on the 1-GPU lab PC: Qwen2.5-1.5B, 2 workers × 0.4 GPU, max 64 running requests
2026-10-05 · Active
- **Decision:** For the lab runs of 6–8 Oct (and until changed): model
  **Qwen/Qwen2.5-1.5B-Instruct**; 2 vLLM workers on GPU 0, `--gpu-mem 0.4` each, started with
  `--stagger`; vLLM flag **`--max-num-seqs 64`** (at most 64 requests running at once per
  worker; more wait in vLLM's queue); prompts from ShareGPT (first human turn, cut to 4000
  characters); 128 output tokens per request (`ignore_eos`); load levels **5, 10, 16 req/s**.
- **Why:** 1.5B instead of 0.5B: with 0.5B, recomputing a lost KV cache costs almost nothing,
  which would hide the effect backups are meant to remove; 1.5B still fits twice on 16 GB.
  `--max-num-seqs 64`: without a cap, at 32 req/s each worker took ~190 requests at once, GPU
  memory grew past the vLLM reservation to the full 16 GB and generation collapsed to ~0–20
  tokens/s with no error (on WSL the driver spills to system RAM instead of failing). With the
  cap, the same load stays at ≤13.3 GB, ~1,000–1,400 tok/s per worker, all requests finish
  (LOG 2026-10-05 18:31). This matters for the failure test: the surviving worker gets all the
  load. Load levels: capacity with the cap is ~20–24 req/s (TTFT p50 0.13 s at 20, ~1 s at
  24); 5/10/16 ≈ 25/50/75 %.
- **Alternatives:** lower `--gpu-mem` to leave headroom (does not bound the growth); no cap
  and stay at low load (rejected: the survivor after a kill would hit the collapse).

### D-10 — Replace LUMEN as base paper with DistServe (OSDI 2024)
2026-10-12 (recorded 2026-10-20) · Active — **our decision; not yet approved by the advisor** (not asked; see LOG 2026-10-19)
- **Context:** At the 12 Oct review the advisor rejected LUMEN (arXiv preprint, not
  peer-reviewed; setup choices such as 8 GPUs not justified). A PhD student (Srajal Tiwari)
  agreed. The advisor is unhappy with progress; Devansh will show the new direction through work.
- **Decision:** Base paper = **DistServe** (OSDI 2024), whose §4.3 leaves fault tolerance for
  prefill/decode-disaggregated serving as future work. Supporting: GhostServe and RaidServe
  (MLSys 2026), Mooncake (FAST 2025). LUMEN, KevlarFlow, AnchorTP and other arXiv papers → related
  work only, labelled "preprint". Topic (fault tolerance in distributed LLM serving, prefill-side
  KV copy as a backup, machine-aware placement as a supporting piece) is unchanged from D-05.
- **Rule adopted** (`docs/HANDOFF_2026-10-20.md` §4): base papers must be peer-reviewed at a top
  systems venue (OSDI/SOSP/NSDI/EuroSys/ATC/FAST/ASPLOS); every setup choice we rely on must be
  explainable, or its lack of justification noted by us; the gap is re-checked against later work
  (`docs/GAP_CHECK.md`).
- **Why:** Peer-reviewed, ~1,075 citations (Semantic Scholar, 12 Oct), public code, and it names
  our problem as future work in its own text (`docs/DISTSERVE_NOTES.md`).
- **Alternatives:** ServerlessLLM (OSDI '24) / BlitzScale (OSDI '25) fast model reload (fallback);
  Llumnix (OSDI '24) live migration.

### D-11 — Novelty add-on: compressed KV backups + load-and-recompute restore; measure fault propagation
2026-10-20 · Active (our decision; to be shown to the advisor / PhD researcher)
- **Context:** A PhD researcher asked for more novelty. The lab probe (12 Oct) showed that on the
  lab's 1 Gbps network a full FP16 KV copy from another PC (469.8 MB → ~3.76 s at line rate) is
  slower than recomputing it (2.18 s, measured 5 Oct) for Qwen2.5-1.5B at 16K tokens.
- **Decision:**
  1. Store the prefill-side backup **compressed to 8 bits** (INT8 first; FP8 if the cast works on
     the A4000). INT4 only after a quality test passes.
  2. Restore by **loading the KV of the last part of the prompt over the network while the GPU
     recomputes the first part** (KV of a token depends only on earlier tokens; idea from Cake,
     ICML '25), with the split point chosen from network speed and recompute speed.
  3. In the W2 crash test, also **measure fault propagation**: latency of *other* requests when a
     decode instance dies (vLLM's prefill side holds KV for up to the 30 s lease). If it appears,
     add containment: move held KV to CPU (compressed) on failure — the held KV becomes the backup.
- **Why:** Turns our negative 1 Gbps result into the research question; needs no big GPU; works in
  every fallback (PLAN §4). Built on peer-reviewed pieces (CacheGen SIGCOMM '24: KV compression for
  network transfer, 3.5–4.3× smaller; Cake ICML '25: compute + load in parallel, 2.6× lower TTFT;
  DéjàVu ICML '24: KV replication for fault tolerance, uncompressed). In our 20 Oct search, no paper
  compresses fault-tolerance KV backups or uses load+recompute for failure recovery in P/D serving
  (`docs/GAP_CHECK.md`, check of 20 Oct) — claim it as "not found in our search", never "nobody did it".
- **Rough effect (estimates from measured 469.8 MB and 2.18 s, not measurements):** 8-bit over
  1 Gbps ~1.88 s (~1.16× faster than recompute); 8-bit + load/recompute ~1.0 s (assumes recompute
  time linear in tokens); INT4 ~0.94 s. Compression/decompression time not yet measured.
- **Alternatives rejected:** HCache (EuroSys '25, restore from hidden states) — MHA models only (its
  §7); for our GQA Qwen models the hidden state is 3× larger than the KV (1536 vs 512 values per
  token per layer). Lossless compression (SplitZip, preprint): only up to 1.32×.

### D-12 — Phase-1 prototype design: our own file-store connector on vLLM's ExampleConnector; recovery manager in the client
2026-11-27 · Active (our decision; written on the laptop, not yet run in the lab)
- **Context:** Phase 1 must run on the one lab GPU (A4000 16 GB, WSL2, vLLM 0.31.0). NIXL, UCX,
  LMCache and Mooncake are not installed (docs/LAB_HARDWARE.md §6) and their behaviour on WSL is
  unknown. The 23 Nov check (docs/GAP_CHECK.md) asked for a "retry through prefill, LMCache-like" baseline.
- **Decision:**
  1. **Connector:** `ftserve/backup_connector.py`, a subclass of vLLM 0.31.0's `ExampleConnector`
     (code read from the v0.31.0 tag, 27 Nov), loaded with `kv_connector_module_path`. The prefill
     instance writes each prompt's KV to a folder store in RAM (`/dev/shm`), standing in for the
     prefill machine's host memory; the decode instance loads it. The same copy is the hand-off AND
     the backup (this is the idea: keep it after the hand-off). No extra library to install.
  2. **Recovery manager in the client** (`ftserve/pd_client.py`), like D-08's router: policies
     fail / restart / recompute / retry_prefill / backup. `retry_prefill` = send prompt + generated
     tokens back to the prefill instance, whose prefix cache may still hold the prompt — the
     LMCache-like baseline without installing LMCache. Baselines free the copy after the hand-off
     (as P/D systems do today); ours keeps it until the request ends.
  3. **"Other machine" emulated** by pacing loads to B Gbit/s (`ft_emu_gbps`), since we have one PC.
  4. **Split restore (change from D-11 point 2):** vLLM's connector API can only load a *prefix* of
     the prompt (the external tokens come right after the locally computed ones). So we load the
     FIRST L tokens layer by layer while the GPU computes the rest, time ≈ max(load, compute) —
     the reverse of Cake's "compute the front, load the back". Computing the end of a prompt costs
     more than computing its start (longer context), so our split gains less than Cake's would; the
     simulator (sim/recovery_sim.py) reports both the sequential and the overlapped model.
  5. **Fault propagation (D-11 point 3):** with this store the prefill side copies KV to host
     memory immediately, so a decode crash cannot hold prefill GPU memory (the NIXL 30 s lease
     problem does not arise by design). E4 measures what is left: backup memory growth and prefill
     queueing while no decode instance is alive. A NIXL pull measurement is optional (needs install).
- **Why:** Works on the hardware we have, nothing to install, every line explainable; tested on the
  laptop against fake servers (15 tests) except the connector itself, which needs vLLM (lab step E0).
- **Alternatives:** NIXL P/D (real GPU-to-GPU hand-off; install + WSL risk → optional extra);
  LMCache with a remote store (LRU, no guarantee, per-instance servers in P/D mode — 23 Nov check).

### D-13 — How Phase-1 results are judged and what the lab day changed in the setup
2026-11-28 · Active (written on the laptop from the 27 Nov lab LOG entries; Devansh asked for it)
- **Context:** On the 27 Nov lab day (LOG entries 15:10–18:43, summary `docs/LAB_DAY_2026-11-27.md`)
  several setup choices had to change, and two ways of judging results turned out to be wrong.
- **Decision:**
  1. **Quality is judged against the recompute control, not against 1.0** (changes G1 in PLAN §3).
     Greedy output after a crash differs from the no-crash output even with NO backup: the g generated
     tokens are recomputed in one pass instead of one by one, and greedy decoding flips at near-ties
     (diagnosis `results/lab/2026-11-27_e0diag.csv`: same path twice 10/10 identical; every divergence at
     a top-1/top-2 gap of 0–0.125). So "match ≈ 1.0" is impossible for any method; the question is
     "does the backup change the output MORE than recomputing?" (`analyze.py quality`, `vs_recompute`).
  2. **E2 ran in reduced form:** fallback **F2** sizes (`--max-len 4352`, prompts 1K–4K; 8K prompts
     overloaded the GPU with 3 instances) and **F4** configs (5 of 11). Link speed and split restore
     are covered without load by E1. The report's setup section must say this.
  3. **Serving setup fixes kept for all later runs:** fixed KV size per instance for 3 instances
     (`--kv-cache-memory-bytes`, WSL memory profiling counted other instances); chunked prefill off
     (`--no-enable-chunked-prefill`, otherwise prompts were split and not backed up); a failed backup
     write never stops serving and a half-written backup is never marked complete; restarted
     instances keep the repo on PYTHONPATH.
  4. **E2 is analysed pair by pair** (`analyze.py paired`): with the same seed, every policy is hit by
     the same crash on the same requests, so ours vs a baseline is compared on the same requests.
     The unit of the test is the **crash** (one per seed), not the request — requests hit by one crash
     are not independent. 27 Nov: backup faster than recompute and than retry_prefill on 3/3 crashes
     (sign test p = 0.25) and 10/10 hit requests (`results/lab/2026-11-27_e2_paired_summary.csv`).
     → More seeds are needed for a significant result (lab prompt of 28 Nov: seeds 4–9).
  5. **E2/E4 figures show every run as a point** (mean as a line, same-seed points joined) instead of
     mean ± t-CI bars, which go below 0 with 3 runs.
  6. **Simulator: measured load floor.** The 27 Nov model scaled 8-bit load time by 34/64 and ignored
     converting 8-bit back to fp16, so it was optimistic for 8-bit at fast links (16K, 25 Gbit/s:
     model 103.9 vs measured 298.15 ms). `sim/recovery_sim.py --loadcost` now adds the measured local
     cost C(n) from E1 (rows with no emulated link) as a floor; `validate` compares the model with every
     E1 row not used for calibration (`results/sim/2026-11-28_validate_e1_1.5b.csv`).
- **Why:** each change follows a measured cause in LOG.md; none of them changes a measured number.
  Result over the 246 E1 rows not used for calibration: median |error| 9.5 % → **5.3 %**; 8-bit rows with
  n ≥ 4K (g = 32): 31.6 % → **3.7 %** (max 80.6 → 12.9 %).
- **Still open:** the fixed overhead O (24 ms, from the 5 Oct data) is too large for E1's short prompts,
  so the model is up to 60 % high at n ≤ 2K (10–20 ms in absolute terms); g = 512 rows up to 40 % low
  (the cost of 512 extra tokens is extrapolated from g = 32); fp16 "all at once" rows at fast links up to
  30 % low; 32K rows are extrapolated beyond the measured 16K. S1 numbers stay labelled **model**.
