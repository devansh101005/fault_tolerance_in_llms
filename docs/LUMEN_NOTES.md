# LUMEN — notes, numbers, gaps, and our idea

> **Outdated as a base paper (since 12 Oct 2026, D-10).** The advisor rejected LUMEN at the 12 Oct
> review (arXiv preprint, not peer-reviewed; setup choices such as 8 GPUs not justified). The base
> paper is now **DistServe (OSDI '24)** — see `docs/DISTSERVE_NOTES.md`. Keep this file only for
> citing LUMEN as related work, **labelled "preprint"**.

**Paper:** *LUMEN: Coordinated Failure Recovery for Distributed LLM Serving.*
Zhang Cao, Patrick P. C. Lee, et al. The Chinese University of Hong Kong.
arXiv:2606.17787, June 2026. https://arxiv.org/abs/2606.17787

**Status:** arXiv preprint. No conference venue named in the PDF. Not peer-reviewed
yet. Code: authors say it will be released with the final paper (not public as of
1 Oct 2026).

> **Verification rule.** The numbers below were taken from a full read of arXiv v1
> on 1 Oct 2026. Before any number goes into the mid-term or final report, open the
> PDF and fill in the `Where` column (section / figure / table). Until then, treat
> each one as `[CHECK SECTION]`.
>
> **Status 2026-10-05:** every `Where` cell is now filled from the arXiv v1 PDF
> (Claude, by searching the PDF text). Two corrections were found — the §3 numbers
> are from the simulator, and the 4-worker prototype is Qwen3-32B on 2 GPUs per
> worker. Devansh should spot-check a few rows in the PDF before the mid-term report.

---

## 1. Plain-language background

- A **worker** = one GPU (or group) holding a full copy of the model.
- The **KV cache** = the worker's working notes for each request (everything read
  and written so far). Losing it means the request must be recomputed from the
  start.
- **Prefill** reads the whole prompt (heavy, short). **Decode** writes the answer
  token by token (light, long).
- **Split (disaggregated) serving** runs prefill and decode on different GPUs and
  sends the KV cache from the prefill GPU to the decode GPU.

## 2. The problem LUMEN attacks

When a worker fails, two things are lost at once: its KV caches (its requests
restart) and its capacity (survivors get overloaded, so *everyone* slows down).

> **Checked 2026-10-05** by Claude against the arXiv v1 PDF (submitted 16 Jun 2026),
> text searched directly in the PDF. Devansh: spot-check 2–3 rows yourself before the report.
>
> **Correction:** everything in this table comes from LUMEN's **simulator**
> (Llama-3-70B, Splitwise-Conv trace), **not** the hardware prototype. Say
> "LUMEN's simulation shows…", not "LUMEN measured…" (slide 6 needs this fix).

| Claim | Value | Where |
|---|---|---|
| Effect of 1 failure in a 4-worker cluster on TTFT across the cluster | 4.0× (1.16 s → 4.69 s) | §3.1, Observation 1, Fig. 1 (simulated) |
| Effect on per-token latency (TPOT) | 1.6× (138.9 → 224.6 ms) | §3.1, Observation 1, Fig. 1 (simulated) |
| Share of requests actually on the failed worker | 2.7% | §3.1, Observation 1 (simulated) |
| TTFT of replayed (restarted) requests | 24.0–29.4 s across 4–64 workers (25% failed); **25.6 ± 7.1 s at 4 workers** | §3.2, Table 1 (simulated) |
| Same ~4× / ~1.6× degradation from 4 to 64 workers (25% failed) | TTFT 4.1–4.7 s vs ~1 s | §3.1, Observation 2, Fig. 2 (simulated) |

## 3. What LUMEN does (three mechanisms)

1. **Load-aware checkpoint placement.** Each request's KV cache is streamed in the
   background to the CPU memory of another worker, chosen by load (not a fixed
   neighbour as in DéjàVu). Copying is asynchronous so normal serving is not slowed.
2. **Recovery routing.** On failure, each interrupted request goes to the worker
   holding its checkpoint — unless that worker would be overloaded; then requests
   with the smallest checkpoints are moved elsewhere and recomputed (they are the
   cheapest to recompute).
3. **Speculative recovery.** The restarting worker first loads a small draft model
   and helps busy workers through speculative decoding while the full model loads.

## 4. Setup and results

| Item | Value | Where |
|---|---|---|
| Prototype size | ~13K LoC Python on SGLang v0.5.6 + ~5K LoC extending the Vidur simulator | §5 |
| Hardware | 4 nodes; each 2× NVIDIA A800-SXM4-80GB (NVLink), 200 GB DRAM; nodes linked by 10 Gbps Ethernet | §6.1 |
| Model / deployments | **Corrected:** two deployments — (i) **4 workers, each = 2 GPUs (tensor parallel), Qwen3-32B**; (ii) **8 workers, 1 GPU each, 2 workers per node, Qwen3-14B**. (Old note said only "Qwen3-14B, one GPU per worker".) | §6.1 |
| Runs | 5 runs, 95% CI with Student's t | §6.1 (also §3.2 Table 1) |
| 4 workers (Qwen3-32B) vs restart-from-scratch | 44.4% lower mean TTFT, 50.0% faster recovery | §1; §6.2 Exp. A.1 |
| 4 workers vs fixed-neighbour checkpointing | 34.9% faster recovery (and 7.1% lower TTFT) | §1; §6.2 Exp. A.1 |
| 8 workers (Qwen3-14B) | 64.1% / 63.9% faster recovery vs restart / fixed-neighbour; 29.6% lower TTFT vs restart | §1; §6.2 Exp. A.1 |
| 4 of 8 workers failed | 82.7% lower mean TTFT vs restart (29.6% / 50.8% / 82.7% for 1 / 2 / 4 failed) | §6.2 Exp. A.4, Fig. 9 |
| Steady state (no failures) | "no measurable steady-state overhead": mean TTFT 0.76 s (4-worker) / 0.79 s (8-worker), identical to No-Failure | §6.2 Exp. A.1; repeated in §6.4 |
| Simulation, 16 of 64 workers failed | 23.8% of interrupted requests fell back to full recompute "due to checkpoint-holder co-failure" | §6.3 Exp. B.4 |
| Code | "We will open-source LUMEN's prototype and simulator in the final paper" — not public yet | §1 |

## 5. What LUMEN leaves open (our gaps)

| Gap | Evidence in the paper | Where |
|---|---|---|
| **G1. Same-machine backups.** Candidate set for a checkpoint is every worker with enough memory, excluding only the serving worker — not the serving worker's machine. Its failure model includes node-level failures that take down all co-located workers. | "The candidate set F(r) comprises all workers with sufficient storage …, excluding the worker currently serving r." Failure model: node-level failures "disable all GPUs … taking down all co-located workers at once." Note: their own 8-worker prototype has **2 workers per node**. | §4.2 (candidate set); §2.2 (failure model); §6.1 (2 workers/node) |
| **G2. One checkpoint per request.** Falls back to full recompute if the holder also fails; multiple checkpoints left to future work. | "LUMEN currently maintains a single KV checkpoint per request, falling back to full recomputation if the checkpoint holder itself fails; we defer multi-checkpoint replication to future work." + 23.8% result | §4.5 Discussion; §6.3 Exp. B.4 |
| **G3. No split prefill/decode.** Each worker is a full model copy that serves requests end to end (chunked prefill interleaved with decode). | Workers run a "recovery-aware Sarathi-Serve scheduler" (chunked prefill + decode on the same worker); a failed worker loses "that worker's prefill and decode capacity". The words *disaggregated* / *DistServe* do not appear anywhere in the paper (text search). | §5; §2.2; whole-paper search |
| **G4. Controller and gateway assumed not to fail** ("standard replication"). | "LUMEN assumes the gateway and controller remain operational during recovery … can achieve high availability … via standard replication." | §4.5 — probably too standard to be our contribution |

### Important: what the 23.8% does and does not show

If 16 of 64 workers fail at random, then for an interrupted request the chance
that its single backup holder is among the *other* 15 failed workers (out of 63
remaining) is **15/63 = 23.8%**. That matches LUMEN's number exactly, so it is
explained by **random co-failure**, not by same-machine placement.

- It **supports G2** (one backup is not enough under many failures).
- It does **not** support G1. G1 needs its own evidence — our simulation
  (`sim/placement_sim.py`) measures it under *machine* failures.

## 6. Our idea

**Main contribution (aim): fault tolerance for split prefill/decode serving.**
At the hand-off the KV cache exists on both the prefill GPU and the decode GPU.
If the prefill side keeps its copy a little longer, that is a backup on a
different machine with no extra copying. If the decode GPU fails, restore from
the prefill side instead of recomputing. Failure cases to handle:
- prefill GPU dies before sending the KV cache
- decode GPU dies mid-generation
- KV cache lost in transit

**Supporting piece: machine-aware, load-balanced placement.**
Machine-aware placement alone = HDFS rack-awareness (old idea; reviewers will say
so). What is specific to LLM serving: limited CPU memory for backups, recovery
load must stay balanced, requests are latency-sensitive.

**Baselines to compare against:** restart from scratch; fixed-neighbour
(DéjàVu-style); LUMEN-style load-aware placement (re-implemented, since LUMEN's
code is not public — must be stated in the report).

## 7. Related signals (engineering, not research)

- vLLM has an open pull request on preserving KV-transfer progress when a worker
  fails in prefill/decode deployments `[UNVERIFIED: PR number]`.
- llm-d docs: decode instances can recompute when a KV load fails; a timeout
  (~480 s) stops prefill-side KV from being stranded `[CHECK DOCS]`.
- Huawei's production system describes moving from restart-everything to separate
  prefill/decode failover `[CHECK SOURCE]`.

These show the plumbing exists; a principled recovery design for split serving
does not appear to.
