# Project context — how we got here

This document explains the full story so far: the course, what was read, what was
understood, which topics were considered and why they were dropped, and why the
LUMEN-based direction was chosen. It is written so that both Devansh and Claude
can read it cold and understand every decision.

Legend: `[UNVERIFIED]` = not yet checked against the original source.

> **Update 20 Oct 2026:** sections 1–8 describe the project up to 12 Oct, when LUMEN was the base
> paper. Since 12 Oct the base paper is **DistServe (OSDI '24)** — see §9 below,
> `docs/HANDOFF_2026-10-20.md` and `docs/DECISIONS.md` D-10, D-11.

---

## 1. The course

- **Course:** CSD493 Project-1, Monsoon 2026, B.Tech CSE, Shiv Nadar University.
  6 credits.
- **Coordinator emails:** project list and instructions sent 22 May 2026;
  reminder on 22 Jul 2026 (from the course coordinator).
- **Rules (from course email):** groups of up to 3; each faculty supervises
  up to 8–10 students; proposal form signed by student and supervisor due
  1 Aug 2026.
- **Evaluation (from course email):**

| Component | Weight | Deadline |
|---|---|---|
| Supervisor mid-term evaluation + regularity | 20 | Presentation + mid-term report |
| Supervisor end-term evaluation + regularity | 20 | 30 Nov 2026 |
| Mid-term report (Blackboard) | 10 | 14 Oct 2026 |
| Panel evaluation (presentation + report) | 40 | 1–3 Dec 2026 |
| Final report (Blackboard) | 10 | 28 Nov 2026 |

- Devansh is working **alone** (no group members).

## 2. Advisor and topic selection

- **Advisor:** Dr. Archit Somani, Assistant Professor, CSE.
  Research: parallel and concurrent data structures, distributed systems,
  blockchain, persistent memory. PhD IIT Hyderabad; postdoc at Technion (with
  Hagit Attiya); then research roles in industry before joining SNU.
- **Faculty topic picked from the list:** *"Design a Distributed computing
  framework for efficient AI/ML models."* The advisor also listed
  *"Distributed reinforcement learning (RL) for multi-agent coordination."*
- **Why this advisor/topic:** Devansh's past work is in distributed backend
  systems (Redis/BullMQ job queues, rate limiting, production APIs) and ML
  deployment (model compression and on-device deployment, published at
  IEEE ANTS 2026; co-author at IEEE TENCON 2026). Distributed systems + AI was
  the best overlap.

## 3. Timeline of what happened

| Date | Event |
|---|---|
| Jul 2026 | Read the **Ray** paper (OSDI 2018) shared by the advisor |
| 24 Jul 2026 | First (online) meeting. Advisor mentioned: handling malicious nodes / Byzantine faults, connecting distributed frameworks to AI/ML, training in parallel instead of one by one, efficient large-scale data processing; "50% research, 50% application". |
| 29–30 Jul 2026 | Proposal form submitted. Title written then: **"Byzantine-Resilient Distributed Computing Framework for Efficient AI/ML Model Training"** (based on the 24 Jul meeting). Signed by advisor 30 Jul. |
| Early Sep 2026 | Detailed in-person meeting (transcript exists — see `meetings/`). Advisor did **not** mention Byzantine faults. He framed the project as distributed computing for efficient AI/ML (training or inference, both acceptable), asked for 5–6 relevant papers, and said the research should be **incremental** or an **integration** of 2–3 papers' ideas, not "out of the box". Weekly meetings agreed. |
| 7 Sep 2026 | Six papers emailed to advisor (see section 4). |
| 8 Sep 2026 | Advisor: all relevant; read the survey first. |
| Mid–late Sep 2026 | Missed some weekly meetings (off campus / placement processes). Explored inference-side topics (section 5). |
| 1 Oct 2026 | Advisor emailed mid-sem presentation schedule (originally 7 Oct, 3:30–4 PM, C219B; 20 min + 10 min Q&A; must cover problem statement, motivation, ≥3 related papers, proposed idea with preliminary results). Devansh emailed apology + LUMEN direction. |
| 2 Oct 2026 | Advisor: **"Yes, go ahead and proceed with this."** |
| 3 Oct 2026 | Online meeting. Presentation/review **postponed to Mon 12 Oct, 10:30 AM**. Advisor: request 2 GPUs from lab in-charge (Kalu sir), 3–5 PM slot; show initial results, and if good, proceed. GPU request email sent (advisor cc'd). |

## 4. What was read, and what was understood

| Paper | Venue | Main understanding |
|---|---|---|
| Ray (Moritz et al.) | OSDI 2018 | A framework unifying tasks (stateless) and actors (stateful); bottom-up distributed scheduler; global control store on Redis. Showed how distributed systems ideas serve AI workloads. |
| PyTorch Distributed (Li et al.) | VLDB 2020 | How data-parallel training syncs gradients across workers (bucketing, overlapping compute and communication). |
| Alpa (Zheng et al.) | OSDI 2022 | Automatically splits a large model across devices (inter- and intra-operator parallelism). |
| Orca (Yu et al.) | OSDI 2022 | Iteration-level scheduling for serving: schedule one decoding step at a time instead of a whole batch. |
| Communication-Efficient Large-Scale Distributed DL survey | arXiv 2024 | Map of the area. Assigned by advisor to read first. Read status: `[CONFIRM — fully or partly read?]` |
| vLLM / PagedAttention (Kwon et al.) | SOSP 2023 | KV cache managed in fixed-size pages like OS virtual memory; continuous batching. |
| FastServe | arXiv 2023 | Preemptive scheduling (skip-join MLFQ) for LLM serving. |

Also: Martin Kleppmann's distributed systems lecture series, for fundamentals
(failure models, replication, consensus).

**Overall understanding:** training-side work is mostly about splitting a model
and synchronising gradients; serving-side work is mostly about scheduling
requests and managing the KV cache across GPUs. Almost every serving problem
reduces to: *which node does which work, and where does the KV cache live?*

## 5. Why the inference (serving) side

- Devansh's past work (queues, workers, retries, rate limiting, deployment,
  latency measurement) maps directly to serving problems.
- Serving experiments can be done on a few GPUs; large-scale training
  experiments cannot.
- The advisor said both training and inference were acceptable.

## 6. Topics considered and why each was dropped

All six were checked against 2025–26 papers in late September 2026.

| # | Topic | Verdict | Evidence |
|---|---|---|---|
| 1 | When does prefill/decode splitting pay off (crossover)? | Already done | TaiChi (arXiv 2508.01989) unifies aggregated and disaggregated serving; DistServe (OSDI 2024) noted intra-node NVLink makes KV transfer cheap; a 2026 analysis found disaggregation loses mainly for extremely input-heavy workloads. |
| 2 | Where should the reusable cache live in a split cluster? | Settled | Mooncake (FAST '25) compared global vs local cache — global pool wins on hit rate; BanaServe uses a global KV store across prefill and decode nodes. |
| 3 | Cache-aware routing vs load balancing across replicas | Crowded / dissolving | vLLM's KV-aware router and SGLang's gateway already route by prefix/session; shared KV pools let any replica get a cache hit. |
| 4 | Predictive KV movement for agents (prefetch before tool returns) | Taken | KVFlow (NeurIPS 2025) prefetches KV from CPU to GPU proactively; a 2026 paper lists three more systems doing the same. Also only weakly distributed. |
| 5 | Autoscaling with slow replica startup | Done | A Sept 2026 arXiv paper on predictive Kubernetes autoscaling for LLM serving under long startup delays, validated on A100 + vLLM `[UNVERIFIED: exact arXiv ID]`; also WarmServe, SageServe, TokenScale, BlitzScale. |
| 6 | Routing across mixed GPU types | Crowded, and untestable | Helix (ASPLOS '25), HexGen, HexGen-2, ThunderServe, Mélange. Lab GPUs are identical. |

**Also considered:**
- **Byzantine-robust aggregation (Krum, coordinate-wise median, etc.)** — the
  original proposal-form title. Dropped: the "new aggregation rule" space is
  crowded, many defences are broken by later attacks, and the advisor did not
  bring it up again in September. Fault tolerance stays as the theme (crash
  faults instead of Byzantine faults), which keeps the project close to the form.
- **Single-GPU KV cache retention (TTL)** — dropped because it is a memory
  management problem on one node, not a distributed systems problem.
- **KV-Lingo (arXiv 2609.32610)** — checked when it appeared; it translates KV
  caches between *different models*. Orthogonal to our work; cite as related.

## 7. Why LUMEN, and the gap we found

LUMEN (arXiv 2606.17787, June 2026, CUHK) is the newest recovery system for
distributed LLM serving. Details, numbers and their verification status are in
`docs/LUMEN_NOTES.md`. In short, LUMEN leaves three gaps:

1. **Backups can sit on the same machine** as the request they protect — its
   placement only excludes the serving worker. A whole-machine crash can destroy
   both. (Real servers have 2–8 GPUs, so this matters.)
2. **One backup per request.** In LUMEN's own test with 16 of 64 workers failing,
   23.8% of interrupted requests lost their backup too. This is close to
   15/63 ≈ 23.8%, i.e. the chance that the backup holder is one of the other
   failed workers — so it shows one copy is not enough under many failures.
   (It is **not** evidence for gap 1.)
3. **No split prefill/decode serving.** Every LUMEN worker does both phases.
   GhostServe (MLSys 2026) states that fault tolerance for both prefill and
   decode workers in disaggregated serving is still an open question.

**Our idea:**
- **Main:** fault tolerance for split prefill/decode serving. At the hand-off the
  KV cache briefly exists on both the prefill GPU and the decode GPU; if the
  prefill side keeps its copy a little longer, that is a free backup on a
  different machine. If the decode GPU dies, restore instead of recompute.
- **Supporting:** backup placement that is machine-aware *and* load-balanced.
  Machine-aware placement alone is the old HDFS rack-awareness idea; what is new
  in LLM serving is that backups compete for limited CPU memory, forcing them onto
  other machines can overload a few workers during recovery, and requests are
  latency-sensitive.

## 8. Publication thinking (not decided)

- Simulation alone is a class result. A real prototype on vLLM with real
  failures is what could make it publishable.
- Candidate venues: the advisor's own venues (SSS — scope is fault tolerance and
  safety of distributed systems; IEEE MCSoC — where his recent student papers
  went), or one level up (EuroMLSys workshop at EuroSys; CCGrid).
- CCGrid 2027 deadline: 8 Dec 2026 (from the CFP checked in Sep 2026).
  EuroMLSys 2027 deadline: `[UNVERIFIED — likely Jan–Feb 2027]`.
- **Ask the advisor** which venue he prefers (see `OPEN_QUESTIONS.md`).

## 9. What changed 12–20 Oct 2026

- **12 Oct review went badly.** The advisor said the basics were weak and rejected LUMEN as base
  paper: an arXiv preprint, not peer-reviewed, and its setup (e.g. 8 GPUs) is not justified in the
  paper. A PhD student agreed. He asked eight fundamentals questions (list and model answers in
  `docs/HANDOFF_2026-10-20.md` §2, §8).
- **Root cause (owned):** LUMEN was picked without checking venue, peer review, citations, group or
  setup justification. New paper rule: `docs/HANDOFF_2026-10-20.md` §4.
- **New base: DistServe (OSDI '24)** — peer-reviewed, ~1,075 citations, public code, and its §4.3
  leaves fault tolerance for P/D serving as future work (D-10). Gap re-checked against later venues:
  `docs/GAP_CHECK.md`.
- **Lab facts (12 Oct):** 1 GPU, 1 Gbps network, no RDMA → a full KV copy from another PC is slower
  than recomputing it for our models (`docs/LAB_HARDWARE.md`).
- **19 Oct:** the advisor withdrew the CSD438 course-project exemption; the mid-term report (not
  submitted on 14 Oct) is due before ~21 Oct. DistServe was not discussed; the advisor is unhappy
  with progress, so the direction is to be proven by work.
- **20 Oct:** a PhD researcher asked for more novelty → add-on D-11: compressed (8-bit) backups +
  load-and-recompute restore + a fault-propagation measurement. New week-by-week plan and fallbacks:
  `PLAN.md`.
