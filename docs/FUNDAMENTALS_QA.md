# Fundamentals Q&A — CSD493 fault-tolerant P/D serving (study sheet for the viva and panel)

Written 27 Nov 2026 by Claude on the lab PC (Abhinav's task in PLAN §8, done for the team).
Format per question: **what it is → why → what it costs → example**. Every number has a source
(a file in `results/`, a doc in this repo, or a paper section). If a number is missing a source,
do not say it out loud. `[UNVERIFIED]` = not checked; say "I have not verified this".

Sources used: `docs/HANDOFF_2026-10-20.md` §8 (model answers to the advisor's 12 Oct questions),
`docs/DISTSERVE_NOTES.md`, `docs/LAB_HARDWARE.md`, `docs/DECISIONS.md` (D-09…D-12), `LOG.md`,
`results/lab/2026-10-05_rvr2_*_summary.csv`, `results/lab/2026-10-05_kill_w1_*_summary.csv`,
`results/sim/2026-10-05_placement_sweep.csv`, `results/lab/2026-11-27_e0diag.csv`.

---

## A. LLM basics

**1. What are a token, a query, a key and a value?**
- *What:* text is split into tokens ("The cat sat" = 3 tokens); each becomes a vector. In every attention
  layer each token makes Q ("what am I looking for"), K ("how can I be found") and V ("what I pass on").
- *Why:* a new token's Q is compared with the K of all earlier tokens; the scores weight their V. That is how
  a token "reads" the context.
- *Cost:* the comparison is with every earlier token, so work and memory grow with context length.
- *Example:* to predict the word after "The cat sat on the", the Q of "the" scores high against K of "sat"/"on".

**2. What is the KV cache and why is it stored?**
- *What:* the K and V vectors of all earlier tokens, per layer. They never change once computed, so they are kept.
- *Why:* without it, every new token would recompute K/V for the whole context.
- *Cost:* memory. Size per token = 2 (K and V) × layers × KV heads × head dim × bytes per number.
- *Example:* Qwen2.5-1.5B: 2 × 28 × 2 × 128 × 2 B = **28,672 B/token** → 16,384 tokens = **469.8 MB**
  (config.json; `docs/LAB_HARDWARE.md` §7). Llama-3-70B ≈ 0.33 MB/token (HANDOFF §8).

**3. What are prefill and decode, and how are they different?**
- *What:* prefill = processing the whole prompt in one pass and producing its KV cache; decode = generating
  output tokens one at a time, each reading the whole KV cache.
- *Why it matters:* prefill is **compute-bound** (many tokens at once, big matrix multiplications); decode is
  **memory-bandwidth-bound** (one token per step, but it must read all weights and the KV cache).
- *Cost:* mixing them on one GPU makes them interfere (DistServe §2.3).
- *Example:* our 1.5B model needed 2,179 ms to prefill 16,384 tokens on the A4000
  (`results/lab/2026-10-05_rvr2_1.5b_summary.csv`), while one decode step takes tens of ms.

**4. What do TTFT and TPOT measure, and why both?**
- *What:* TTFT = time to first token (the user waits for the answer to start; dominated by prefill).
  TPOT = time per output token (how fast the answer flows; decode).
- *Why both:* a chat user notices both; DistServe sets an SLO on each (Table 1, e.g. chatbot OPT-13B:
  TTFT 0.25 s, TPOT 0.1 s) and counts a request as good only if both are met ("goodput", §4).
- *Example:* our lab baseline, 1.5B, 2 workers, 10 req/s: TTFT median 0.110 s, TPOT median 38.8 ms
  (`results/lab/2026-10-05_normal_r10_summary.csv`).

**5. Why do we care about long prompts like 16K tokens?**
- *What:* real workloads use long contexts (documents, chat history, code).
- *Why:* a long prompt's KV cache is large and slow to recompute, so losing it in a crash costs the most —
  exactly where fault tolerance matters. Short prompts are cheap to recompute anyway.
- *Cost:* bigger backups (469.8 MB per 16K-token request for 1.5B).
- *Honest note:* DistServe itself caps inputs at 2,048 tokens (OPT's position limit, §6.1 footnote), so long
  context is untested there. We sweep 512 → 16K instead of picking one number.

**6. What is GQA and why is Qwen's KV cache small?**
- *What:* grouped-query attention: many query heads share a few K/V heads. Qwen2.5-1.5B has 2 KV heads.
- *Why:* smaller KV cache → more requests fit in GPU memory, cheaper to move.
- *Cost:* for our project it makes backups smaller, but recomputing is relatively cheap too.
- *Example:* DistServe uses OPT (classic multi-head attention) "to put enough pressure on the transmission
  overhead" (§6.1): one 512-token OPT-66B request has ≈ 1.13 GB of KV (§3.3).

**7. What is paged attention / a KV block, and why does block size matter for us?**
- *What:* vLLM stores KV in fixed blocks (we use 16 tokens per block), like pages in an OS.
- *Why:* no wasted memory from reserving the maximum length per request.
- *Cost for us:* backups are keyed per 16-token block, so a backup covers whole blocks only and at least one
  token must be computed (`ftserve/kvstore.py`, `stored_length`). Example: a 1024-token prompt → 1,008 tokens loaded.

**8. What is prefix caching, and why is it off on our decode instances?**
- *What:* vLLM reuses the KV of an identical prompt prefix it has already computed.
- *Why off on decode:* the decode instance must get its KV from our store, otherwise its own cache would hide
  what we measure. *Why on for prefill:* the `retry_prefill` baseline relies on it (LMCache-like).

## B. Distributed LLM serving

**9. What are "replicas"?** Two meanings: (a) a model replica = a full copy of the model serving requests
independently; (b) a backup replica = a copy of a request's KV cache stored somewhere else (primary–backup,
like HDFS block replicas). Our project is about (b). (HANDOFF §8)

**10. Why use several servers when one could do it?**
- The model may not fit (70B in fp16 ≈ 140 GB > one 80 GB GPU), one server's throughput is limited, and
  separate servers isolate faults. *Cost:* the network between servers is much slower than NVLink inside a
  server, so tensor parallelism stays inside a server; pipeline stages / replicas go across. (HANDOFF §8)

**11. Why put prefill and decode on different servers (DistServe)?**
- *Why:* prefill is compute-bound, decode memory-bound; mixed in one batch, a long prefill stalls the decodes
  (TPOT spikes), and one configuration must serve both. Separated, there is no interference and each phase
  gets its own parallelism and GPU count (DistServe §1, §2.3). **Not** "because the data is large".
- *Cost:* the KV cache must be transferred from prefill to decode for every request.
- *Example:* DistServe serves 2.0×–4.6× more requests than vLLM on ShareGPT chatbot (§6.2); 7.4× more requests
  or 12.6× tighter SLO overall (abstract).

**12. What are the advantages of keeping prefill and decode on the same server?** No KV transfer, simpler,
better utilisation, and **fault isolation** (DistServe's own point: in colocated systems a fault in one instance
does not disrupt others, §4.3). Interference can be reduced with chunked prefill (Sarathi-Serve, OSDI '24).

**13. Why mix different GPUs?** Match hardware to the phase (compute-heavy GPUs for prefill, memory-heavy or
cheaper ones for decode — Splitwise, ISCA '24), lower cost, reuse old GPUs. *Cost:* harder scheduling; in
synchronous tensor parallelism the slowest GPU sets the pace. (HANDOFF §8)

**14. What if one server slows down instead of crashing?** A straggler / gray failure. In TP/PP the whole group
waits for the slowest member every layer or step. Independent replicas only slow themselves; the router should
detect it (queue length, latency, heartbeats/timeouts) and reroute or migrate (Llumnix, OSDI '24). (HANDOFF §8)

**15. What is the difference between tensor parallelism, pipeline parallelism and replicas?**
TP splits each layer's matrices across GPUs (needs fast links, every layer synchronises); PP puts different
layers on different GPUs (passes activations stage to stage); replicas are independent full copies.
DistServe's low-bandwidth placement splits instances into pipeline stages and keeps the prefill and decode
segments of the same stage on the same node (§4.2).

**16. How does DistServe work, in one minute?** A central controller sends each request to the prefill instance
with the shortest queue, then to the least-loaded decode instance. Decode instances **pull** the KV cache when
ready, so prefill GPU memory acts as a queue buffer (§4.3). Placement (parallelism, counts, location) is chosen
by a simulator-based search: Algorithm 1 for fast networks (any two nodes), Algorithm 2 for slow networks
(same-stage segments on the same node) (§4.1–4.2). KV transfer: NCCL across nodes, cudaMemcpy inside a node (§5).

**17. Why is DistServe our base paper?** Peer-reviewed at OSDI 2024, ~1,075 citations (Semantic Scholar,
12 Oct 2026, `docs/GAP_CHECK.md`), public code (github.com/LLMServe/DistServe), and its own text leaves our
problem as future work: "a fault in a single decoding instance mapped to multiple prefill instances could
potentially cripple the entire service and cluster. We leave both as future work." (§4.3). LUMEN was rejected
by the advisor on 12 Oct (arXiv preprint, unjustified setup) — related work only.

**18. What does DistServe not do or not test?** No fault tolerance and no preemption (§4.3); inputs ≤ 2,048
tokens (§6.1); it "struggles or even fails" with only a few or a single GPU (§7); placement assumes predictable
workloads (§4.1). Our observation (label it ours): with Algorithm 2 the prefill copy sits on the same node as the
decode instance, so a node crash loses both.

## C. Our project

**19. What exactly is lost when a decode instance crashes?** The KV cache of every request it was serving (prompt
KV + the KV of tokens generated so far). Without a backup the request must recompute the whole prompt elsewhere.
Measured on our lab (5 Oct, 2 workers, 1 GPU): about 30 requests hit per crash at 10 req/s, frozen 0.38 ± 0.15 s;
the crashed worker took 31.5 ± 0.4 s to reload (`results/lab/2026-10-05_kill_w1_r10_summary.csv`).

**20. What is "fault propagation" in P/D serving?** One decode crash can hurt prefill instances too, because they
depend on it (DistServe §4.3). E.g. in vLLM's NIXL design prefill holds the KV until decode pulls it, for up to a
30 s lease (`kv_lease_duration`, read in the installed vLLM 0.31.0 source, `docs/LAB_HARDWARE.md` §6). E4 measures
what is left in our design (backup memory growth, prefill queueing).

**21. What is our idea, and why is the backup "almost free"?** The prefill instance already produces the prompt's KV
and hands it to decode. Instead of deleting it after the hand-off, we **keep it** (in host memory) until the
request ends. If decode crashes, another decode instance loads it and recomputes only the g tokens generated so
far (D-12, `ftserve/README.md`). *Cost:* host memory for the copies until requests finish (E2/E4 measure it).

**22. Why not just recompute?** Because restoring is much faster for long prompts. Measured on the A4000, one
request at a time, 16,384 tokens: recompute 2,179 ms vs restore from CPU 95 ms (22.9 ± 0.3×) for 1.5B; 31.8 ±
1.5× for 3B; 18.8 ± 4.1× for 0.5B (`results/lab/2026-10-05_rvr2_*_summary.csv`). The gap grows with prompt length
and model size. *Limit:* same machine, idle server.

**23. Why does network speed matter so much?** The backup lives on another machine. On the lab's 1 Gbit/s link a
16K-token 1.5B backup (469.8 MB) needs ~3.76 s at line rate — **slower than recomputing (2.18 s)**. Break-even is
≈ 1.7 Gbit/s for 1.5B (`docs/LAB_HARDWARE.md` §7, calculation). At 10 Gbit/s (LUMEN's testbed) ≈ 0.38 s,
25 Gbit/s (DistServe's) ≈ 0.15 s (estimates). That is why we emulate several link speeds and add 8-bit backups.

**24. Why 8-bit backups, and what do they cost?** Half-size copies move faster: INT8 with one fp16 scale per 32
numbers is 34/64 of the size (1.88× smaller, `ftserve/kvquant.py`). *Cost:* rounding error — measured relative L2
error 0.0058–0.0108 per layer on 0.5B (`results/lab/2026-11-27_e0_quality_kverr.csv`), and outputs may change; E3
measures how often, compared with the recompute control (Q30). Idea from CacheGen (SIGCOMM '24, KV compression for
transfer) — D-11.

**25. What is the "load part, recompute the rest" (split) restore, and why load the *first* part?** Load the first L
tokens' KV over the network while the GPU recomputes the rest, so time ≈ max(load, compute). vLLM's connector API
can only load a *prefix* (external tokens come right after the locally computed ones), so we load the start — the
reverse of Cake (ICML '25), which computes the front and loads the back. Computing the end costs more (longer
context), so our split gains less than Cake's would (D-12 point 4).

**26. Why layer-by-layer loading?** vLLM calls our connector before each attention layer
(`@maybe_transfer_kv_layer` in vLLM 0.31.0). A background thread reads layer i+1 while the GPU computes layer i, so
loading overlaps computing instead of adding to it. Verified on 0.5B (E0: 20 layer-by-layer rows, 0 not as expected) and 1.5B (E0b: 0 failed loads in the load log).

**27. Why machine-aware backup placement?** If the backup sits on the same machine as the request, a machine crash
loses both. Simulation (64 GPUs, 8 per machine, one machine crashes): least-loaded placement (LUMEN-style) loses
the backup for 11.2 % of interrupted requests, machine-aware 0 %, fixed neighbour 87.5 %
(`results/sim/2026-10-05_placement_sweep.csv`). For random single-GPU crashes all policies are ≈ equal (~24 %).
It is a supporting piece (on its own it is an HDFS-like rule).

**28. Why emulate the "other machine" instead of using a real one?** We have one GPU on one PC. A load is paced to at
least bytes × 8 / B seconds (`ft_emu_gbps`). *Limit (say it):* it models bandwidth only — no latency jitter, no
link shared between loads. A real 2-PC test is optional (Phase C, needs a second PC; `lab/net_bench.py` is ready).

**29. What are the baselines and what does each stand for?** `fail` (request lost), `restart` (start the request
again from the prompt), `recompute` (prompt + generated tokens recomputed on a survivor — what P/D systems do
today), `retry_prefill` (send it back to the prefill instance, whose prefix cache may still hold the prompt —
LMCache-like, without installing LMCache), and ours, `backup` (+ int8, layer-by-layer, split). Baselines free the
copy after the hand-off, as P/D systems do (D-12).

**30. Why can a restored request write different tokens even when nothing is wrong?** Greedy decoding picks the top
token; when the top two are almost tied, tiny rounding differences decide. Continuing from "prompt + g tokens"
computes those g tokens in one pass instead of step by step, which rounds slightly differently. Measured (0.5B, 10
prompts): the identical path repeated → 10/10 identical; recompute *without any backup* diverged on 5/10,
fp16 backup on 6/10, and **every** divergence was at a near-tie (top-1 − top-2 log-prob gap 0–0.125 vs typical
0.44–1.42) where the new token was the reference's 2nd choice (`results/lab/2026-11-27_e0diag.csv`). So we judge a
backup against the recompute control, not against 100 % identical output.

**31. Why the odd vLLM settings (64-request cap, fixed KV size)?** (a) `--max-num-seqs 64`: without it, at 32 req/s each
worker took ~190 requests, GPU memory grew to the full 16 GB and generation collapsed with no error (WSL spills to
system RAM) (D-09). (b) `--kv-cache-memory-bytes` for three instances: vLLM's start-up memory profiling counted the
other instances' memory as its own on the WSL GPU ("-6.91 GiB available"), so the third instance would not start;
a fixed 0.91 GiB (33,952 tokens) each fixed it (LOG 27 Nov, E0b).

**32. Why Qwen2.5-1.5B and not a bigger model?** One 16 GB GPU must hold a prefill and one or two decode instances
(three 1.5B instances used 13,155 MiB of 16,376 MiB, E0b). 7B in fp16 alone is ~15 GB `[sizes approximate]`. We also run 0.5B and 3B
to show the trend with model size (Q22).

**33. What does our system NOT handle? (say it before they ask)** A crash of the prefill instance; a crash of the
controller/client; tensor-parallel instances (one GPU per instance); a second crash hitting the same request;
saving is synchronous (adds to prefill time — measured as the `prefill` rows of E1); real multi-machine network
(emulated); one PC only.

**34. How do we know our numbers are correct?** Every restore is checked against the connector's own load log
(`as_expected` column; rows that loaded the wrong amount are dropped and counted); fixed seeds; repeated runs with
mean ± 95 % CI; every number in the report is read from a `results/` file produced by repo code, with the command
and git hash in `LOG.md`. The connector was checked against the installed vLLM source (LOG 27 Nov).

## D. Method and statistics

**35. Why mean ± 95 % CI with the t-distribution?** With only 3–5 runs the normal 1.96 factor makes the interval too
narrow; the t factor (4.303 for n = 3) accounts for the small sample (`lab/analyze_lab.py`).

**36. Why Poisson arrivals?** Requests from many independent users arrive at random; a Poisson process (exponential
gaps) is the standard model and what DistServe uses too (§6.1: datasets have no timestamps). It is open-loop: a
request is sent on schedule even if earlier ones are slow, like real users.

---

## Likely follow-ups (short answers)

- *"Isn't keeping a copy just replication, like HDFS?"* — The idea is classic; what is new is *where* the copy comes
  from (the prefill hand-off, so no extra compute), *when* it is freed (end of request, not LRU), and restore
  options for a slow network (8-bit, split, layer-by-layer), in P/D serving where DistServe leaves FT open.
- *"Has anyone done it?"* — Not found in our search of OSDI/NSDI/EuroSys/ATC/SOSP/ASPLOS/FAST 2025–26
  (`docs/GAP_CHECK.md`); GhostServe (MLSys '26) calls FT for prefill/decode workers "an open question" (§8).
  Say "not found in our search", never "nobody did it".
- *"Why should we trust results from one GPU?"* — The mechanism (save, load, restore, correctness) is real; the
  other machine is emulated and labelled; the simulator (`sim/recovery_sim.py`) is calibrated on our measurements
  and labelled "model output".
