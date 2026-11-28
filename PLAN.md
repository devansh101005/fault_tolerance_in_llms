# PLAN

Last updated: 2026-11-28 (by Claude: G1 wording, gate outcomes, F2/F4 marked as used — D-13). Keep this file current. When anything changes, update it
**and** log the change in `LOG.md` with type `DECISION`.
Earlier plans (12 Oct, 20 Oct) are in git history. The 20 Oct week-by-week plan was **not done**
(no work 28 Oct – 23 Nov, LOG 2026-11-23).

---

## 0. Where we are (27 Nov)

- **Base paper:** DistServe (OSDI '24), §4.3 leaves fault tolerance as future work (D-10).
  Our decision; **advisor approval still not asked** (Devansh: "will do").
- **Submitted:** mid-term report + 18-slide deck (sent to the advisor ~20 Oct; no reply yet).
- **Results that exist** (all 5 Oct / 12 Oct, in `results/`): crash baseline on 1 GPU,
  restore-from-CPU vs recompute 2–32×, placement simulation, network break-even 1.3–1.7 Gbit/s.
- **NEW (27 Nov, laptop): Phase-1 code written** (`ftserve/`, `sim/recovery_sim.py`, `tests/`; D-12):
  our vLLM connector, recovery manager with 5 policies, launcher, 4 experiments, analysis, plots,
  simulator. 15 tests pass on the laptop against fake servers.
- **NEW (27 Nov, lab): Phase A experiments done** — E0–E4, 3 seeds each (E2 reduced, D-13);
  summary `docs/LAB_DAY_2026-11-27.md`. 28 Nov (laptop): paired E2 analysis, per-run figures,
  simulator with the measured load floor (D-13). **Next: Phase B (report + slides).**
- **Deadlines:** final report / supervisor / panel dates were changed — **new dates unknown**
  (old: report 28 Nov, supervisor 30 Nov, panel 1–3 Dec). Ask the advisor or check Blackboard.
- **Lab:** CSELAB11-36, 1 × RTX A4000 16 GB, WSL2 + vLLM 0.31.0; official slot Mon–Fri 3–5 PM,
  Devansh can stay until ~12 AM.
- Devansh must also do the **CSD438 course project**.

## 1. The project in one paragraph

DistServe runs prefill and decode on different GPU instances and hands each prompt's KV cache from
prefill to decode. If a decode instance crashes, its requests lose their KV cache and today must be
failed or recomputed (vLLM: `kv_load_failure_policy` = fail | recompute). **We keep the prefill-side
copy as a backup after the hand-off and, on a decode crash, a surviving decode instance loads it and
recomputes only the tokens generated so far.** On top (D-11): 8-bit backups (1.88× smaller), a split
restore that loads part of the backup layer by layer while computing the rest (for slow links), and a
measurement of whether a decode crash spreads to the prefill side. We compare against every realistic
alternative: fail, restart, recompute, and retry through the prefill's prefix cache (LMCache-like).

**What we build:** a fault-tolerance layer for P/D serving on vLLM (a connector + a recovery manager),
plus an evaluation and a calibrated simulator. Not a new model.

## 2. Outcome levels (honest estimates)

| Level | What | Rating |
|---|---|---|
| Floor (done) | 5 Oct/12 Oct results + mid-term | ~7/10 |
| **A (target now)** | E0–E4 on the lab GPU with 3 seeds and CIs, simulator calibrated on E1, final report + talk | **~8/10** |
| A+ | A + one of: real NIXL hand-off baseline, a 2nd PC (real cross-machine restore), bigger GPU (`bullitt`, only with his own official account) | ~8.5/10 |
| Phase 2 (after the course) | multi-machine, real machine failures, paper draft — if the advisor arranges hardware | — |

## 3. Gates (stop and decide; write the outcome in LOG.md)

| Gate | When | Question | If YES | If NO |
|---|---|---|---|---|
| **G0** | Day 0 | Advisor OK with DistServe + this design? New deadlines known? | Continue | Change as he says; keep the code (the FT layer fits any P/D base) |
| **G1** | Day 1 | E0 passes: connector saves + loads in vLLM, `as_expected` all 1, crash run all `ok`, and **`backup_fp16` changes the output no more than recompute does** (match vs the recompute control, not vs 1.0 — D-13) | Continue | Debug max 1 lab day (lab Claude); then **F1** |
| **G2** | Day 2 | 3 instances of 1.5B fit on 16 GB (E2 setup)? | 1.5B everywhere | **F2**: E2 on 0.5B (E1/E3 stay 1.5B) |
| **G3** | Day 2 | Layer-by-layer loading works (`ok: true` in `_loads.jsonl`)? | Split restore measured | **F3**: sync loading only; split restore from the simulator, labelled model |
| **G4** | Day 6 | All of E1–E4 done with 3 seeds? | Freeze results | Report what exists, say what is missing |

**Gate outcomes (27 Nov lab day, LOG.md):** G1 passed under the wording above (D-13); G2 passed with a
fixed KV size; G3 passed (layer-by-layer loads `ok`); G4: E0–E4 done, 3 seeds each, E2 in the reduced
form F2 + F4 (D-13). Results summary: `docs/LAB_DAY_2026-11-27.md`.

## 4. Fallbacks

- **F1 — our connector cannot be made to work in vLLM 0.31.0.** Use vLLM's `ExampleConnector`
  unchanged for the hand-off (prompt must be "old prompt + 1 token") and implement restore as
  "send prompt + g tokens; vLLM loads nothing → recompute" vs "restore via CPU offloading"
  (`--kv-offloading-size`, worked on 5 Oct). Weaker (no P/D backup), still a real measurement. ~7.5/10.
- **F2 — memory too small for P + 2 decode of 1.5B.** Use Qwen2.5-0.5B for E2; or `--max-len 4352`.
  **USED for E2 (27 Nov): `--max-len 4352`, prompts 1K–4K, 1.5B kept (D-13).**
- **F3 — layer-by-layer loading fails.** Keep sync loading; split restore only in the simulator.
- **F4 — no time for E2 in full.** Keep configs `ref, recompute, retry_prefill, backup, backup_int8_lw`
  (5 instead of 11) × 3 seeds. **USED for E2 (27 Nov, D-13).**

## 5. Day-by-day plan

Day numbers count **working days from when Devansh starts in the lab** (Day 1 = first lab day after
pushing the code; earliest Mon 30 Nov). If the new deadline is short, use the **short track** (§6).
**Rule: laptop for writing and code changes; the lab only to run.** Every lab day ends with a LOG.md
entry, `nvidia-smi` showing our memory freed, and Devansh committing + pushing.

### Phase A — experiments (lab PC, with the lab Claude; prompt in `docs/LAB_PROMPT_PHASE1.md`)

| Day | Who | Work | Done when |
|---|---|---|---|
| **0 (laptop, now)** | Devansh | Push the code (commands in chat). Email the advisor: DistServe + design + ask new dates (G0). | Pushed; email sent |
| **1** | Devansh + lab Claude | `git pull`; `python -m unittest …` (15 tests); download `data/pg1342.txt`; **E0** on 0.5B. Fix connector problems (expected: small API differences). | **G1** passes |
| **2** | Devansh + lab Claude | E0 on 1.5B; check memory for E2 (**G2**); check layer-by-layer (**G3**); **E1 seed 1** (≈1–1.5 h). | E1 s1 file, all `as_expected` = 1 |
| **3** | Devansh | **E1 seeds 2–3** (`bash ftserve/run_lab.sh e1` does all 3); **E3** quality (≈1 h). | `…_e1_summary.csv`, `…_e3_n*_summary.csv` |
| **4** | Devansh | **E2** part 1: `e2` with `SEEDS="1"` (11 configs ≈ 45 min) → check numbers make sense; then seeds 2–3 (≈1.5 h, tmux). | `…_e2_summary.csv` |
| **5** | Devansh | **E4** (2 policies × 3 seeds × 3 min). Re-run anything broken. | `…_e4_summary.csv` + timelines |
| **6** | Devansh (lab) + Anamika (laptop) | All figures (`ftserve/plots.py`); simulator recalibrated on E1 (`--calib`); **G4** freeze. | `figures/` complete; LOG complete |

Parallel (laptop, from Day 1): **Anamika** — simulator runs (S1: `model` for 0.5B/1.5B/3B, `cluster`
for MTBF 10–240 min, backup-loss 0 vs 1 for "same machine"), related-work update. **Abhinav** —
fundamentals Q&A sheet (≥25 "why" questions with answers), figure checks, slide skeleton.

### Phase B — report and presentation (laptop, here with Claude)

| Day | Who | Work |
|---|---|---|
| 7 | all | Results meeting: every figure explained in 2 sentences by the person who presents it. Decide the 3 headline numbers. |
| 8–10 | Anamika (lead) + Devansh | **Final report** (reuse mid-term chapters 1–4): new ch. Design & Implementation, Evaluation (E1–E4 + S1), Discussion (limits, honest negatives), Conclusion & Future work (Phase 2). Built by script like the mid-term (`reports/`), numbers read from `results/`. |
| 11 | all | Proofread: facts vs PDFs, every number traced to a file, no AI-sounding text. Signatures. |
| 12–13 | Abhinav (lead) | **Slides** (≤18), speaker notes per person, demo video of a crash + restore (screen recording in the lab, optional). |
| 14 | all | 2 full rehearsals with timer + Q&A drill from the fundamentals sheet. |

**Report outline (final):** 1 Introduction · 2 Background (P/D, KV cache, DistServe) · 3 Related work
· 4 Design (backup lifetime, recovery manager, policies, 8-bit, split restore) · 5 Implementation
(connector on vLLM 0.31, store, emulated link, what was changed from ExampleConnector and why) ·
6 Evaluation (setup with reasons; E1 restore vs recompute; E2 under load; E3 quality; E4 propagation;
S1 simulation) · 7 Discussion & limitations · 8 Conclusion & future work · References.

**Talk outline (≤18 slides):** problem (1) · DistServe + gap in its words (2) · idea (1) · design (2)
· setup + why (1) · E1 (2) · E2 (2) · E3 (1) · E4 (1) · simulation (1) · limitations (1) · future
work / Phase 2 (1) · summary (1) · backup slides: baselines, emulation, memory cost.

### Phase C — only if time is left (any order)

1. NIXL install (`uv pip install nixl`, Devansh approves) → real GPU-to-GPU hand-off baseline.
2. Real LMCache retry baseline (`LMCacheConnectorV1`).
3. 2nd lab PC: cross-machine restore over the real 1 Gbit/s link (net_bench first).
4. `bullitt` 96 GB GPU — **only with Devansh's own official account** and written OK.

## 6. Short track (if the deadline is ≤ 1 week away)

Day 1 E0 → Day 2 E1 (1.5B, lengths 1K/4K/16K, 1 seed) + E2 with F4 configs, 1 seed → Day 3 E3
(10 prompts) → Days 4–5 report + slides with what exists, every gap stated. ~7.5/10.

## 7. Hardware and permissions

| What | Need | Have? |
|---|---|---|
| GPU | 1 × A4000 16 GB (CSELAB11-36) | ✅ |
| RAM for the store | `/dev/shm` in WSL (≈ half of WSL's 15.5 GB); E1 at 16K uses ~0.5 GB per backup | ✅ check `df -h /dev/shm` on Day 1 |
| Software | nothing new for A (vLLM 0.31.0 + torch + safetensors already there) | ✅ |
| Text for E3 | `data/pg1342.txt` (Project Gutenberg, public domain; git-ignored) | download Day 1 |
| Late lab hours | Devansh: OK until ~12 AM | ✅ |
| 2nd PC / bigger GPU | only for A+ / Phase 2 | ❌ |

## 8. Team split

- **Devansh:** lab runs (Phase A), design + implementation chapters, presents design + E1/E2.
- **Anamika:** simulator runs + S1 section, related work, final-report lead, presents background + S1.
- **Abhinav:** fundamentals sheet, figure checks, slides lead, presents E3/E4 + limitations.

## 9. Risks

| Risk | Handling |
|---|---|
| Connector API differs from what we read (untested in vLLM) | E0 on Day 1 catches it; lab Claude fixes against the installed source; F1 after 1 day |
| GPU memory too small for 3 instances | G2 → F2 |
| Emulated link questioned by the panel | Say plainly: bandwidth-only emulation; real 1 Gbit/s numbers from 12 Oct back the break-even |
| retry_prefill baseline as fast as ours | Report it honestly; our differences: no guarantee for retry (LRU), extra load on prefill, second hand-off; E2 shows when each wins |
| 8-bit changes outputs | E3 measures it; recompute is the control; if bad, keep fp16 backups and say so |
| Advisor rejects DistServe late | Ask at G0, before the lab days |
| CSD438 / exams eat days | Use the short track |
