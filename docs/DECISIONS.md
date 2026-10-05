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
2026-10-02 · Active (approved by advisor by email)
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
