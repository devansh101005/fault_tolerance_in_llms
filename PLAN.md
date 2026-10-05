# PLAN

Last updated: 2026-10-03 (by Claude, after advisor meeting on 3 Oct).
Keep this file current. When anything changes, update it **and** log the change
in `LOG.md` with type `DECISION`.

---

## 0. Where we are right now

- Direction approved (2 Oct 2026). Advisor wants **initial results on Mon 12 Oct,
  10:30 AM** before full commitment.
- GPU access from lab in-charge (Kalu sir): **granted 5 Oct — 1 GPU (not 2),
  Mon–Fri 3–5 PM.** Lab PC (checked 5 Oct): Dell Precision 3680, **Windows 11
  Enterprise, 1× NVIDIA RTX A4000 16 GB, 32 GB RAM, WSL not installed.** vLLM needs
  Linux → WSL2 must be installed by an admin (Kalu sir). 16 GB rules out a 7B
  model for 2 workers: use Qwen2.5-0.5B/1.5B.
  With 1 GPU, the failure baseline runs **2 vLLM workers on the same GPU** (kill
  one process); GPU- and machine-level failures stay in the simulation. Ask the
  advisor for more GPUs.
- **Progress 5 Oct (evening, lab):** WSL2 + vLLM 0.31.0 working; day-1 checks passed; the
  **Tue 6 Oct item is done** (2 workers on GPU 0, normal latency at 5 / 10 / 16 req/s × 3 seeds,
  `results/lab/2026-10-05_normal_*`). Settings: `docs/DECISIONS.md` D-09 (Qwen2.5-1.5B, not 7B;
  `--max-num-seqs 64`). **Wed 7 + Thu 8 Oct items also done** the same evening: failure baseline
  at 10 req/s × 5 and 16 req/s × 3 (`results/lab/2026-10-05_kill_w1_*`, LOG 19:37). Finding: on 1
  shared GPU the survivor gets faster, so the cost of a crash = stall of the interrupted
  requests (~0.4 s / ~1 s) + ~31 s reload. **Fri 9 Oct item also done** (LOG 20:20): restoring
  a KV cache from CPU is 2–32× faster than recomputing it (grows with prompt length and model
  size; `results/lab/2026-10-05_rvr2_*_summary.csv`). Next: Sat 10 Oct figures + slides.
- 2 GPUs are probably on **one server** → whole-machine crashes can only be
  *emulated* for now. Say this clearly in slides and reports.

---

## 1. Three levels of outcome

| Level | What | Outcome |
|---|---|---|
| **L1** | Simulation of backup placement under failures + real failure baseline on 2 GPUs | Enough for the 12 Oct review and mid-term report. Not publishable alone. |
| **L2** | Real prototype on vLLM: KV backups on another worker, injected crashes, measured recovery, compared against baselines; simulator calibrated with real numbers for scale | Solid final report. Publishable at a workshop if results are clean. |
| **L3** | L2 + split prefill/decode serving with the hand-off used as a backup | Main research contribution. Needs more GPUs, ideally on 2+ servers. |

**Target L3. Make sure L2 is finished. L1 is the safety net.**

---

## 2. Decision points

| ID | Date | Question | If YES | If NO |
|---|---|---|---|---|
| **D0** | Wed 7 Oct | Do we have working GPU access? | Continue lab plan | Go to **F3** for the 12 Oct review; keep pushing for access in person |
| **D1** | Mon 12 Oct | Does the advisor approve continuing after seeing initial results? | Continue to L2 | Adjust as he says; if he prefers a safer project → **F2** |
| **D2** | Fri 23 Oct | Can we back up one request's KV cache on another worker, kill the original, and resume it from the backup? | Continue L2 | Go to **F1** |
| **D3** | Fri 13 Nov | Are L2 results complete (≥5 runs, all baselines)? | Start L3 | Skip L3; spend time on more runs and the report |
| **D4** | Sat 28 Nov | Final report submitted | — | — |

## 3. Fallbacks

- **F1 — Simulation-centred study (if D2 fails).** Keep the real measurements we
  can make (failure baseline, model reload time, restore-vs-recompute cost) and
  use them to calibrate the simulator. Evaluate placement policies in simulation
  at 16–64 workers. Honest framing: characterisation + policy study.
- **F2 — Direction B (if the advisor wants a safer project).** Reproduce a recent
  serving paper on lab GPUs (TaiChi, arXiv 2508.01989 is the best fit — must first
  check whether its code is public `[UNVERIFIED]`) and extend it along one
  untested dimension. Same vLLM setup is reused.
- **F3 — No GPU access.** Simulation only, calibrated with published numbers
  (LUMEN, vLLM documentation). Weaker, but still meets the "preliminary results"
  requirement for 12 Oct.

---

## 4. Day-by-day until the 12 Oct review

Lab slot assumed 3–5 PM, Mon–Fri. **Rule: write and test everything on the laptop
first. Use lab time only to run.**

| Date | Where | Task | Output |
|---|---|---|---|
| **Sat 3 Oct** | Laptop | Create GitHub repo (private), push these files. The simulation was already run once in the Claude chat sandbox (see LOG); re-run it on the laptop so results carry a real git hash. Read `LOG.md` last entry and look at `figures/`. | Repo live; reproduced figures |
| **Sun 4 Oct** | Laptop | Re-read LUMEN Sec. 3, 4.2, 4.5, 6.1 and fill the `Where` column in `docs/LUMEN_NOTES.md`. With Claude Code, write lab scripts: load generator (ShareGPT prompts, Poisson arrivals, streaming to record TTFT), simple round-robin router for 2 vLLM servers, process launcher that records PIDs, kill script that kills only recorded PIDs, logger. Test the logic locally against a mock server. | `lab/` scripts ready |
| **Mon 5 Oct** | Lab | Follow `docs/LAB_SETUP.md`: record hardware (GPU model, memory, topology, RAM, disk, network). Create Python env, install vLLM, **start model download immediately** (Qwen2.5-7B-Instruct; test first with Qwen2.5-0.5B-Instruct). Start one vLLM server and send test requests. | Hardware facts logged; 1 server working |
| **Tue 6 Oct** | Lab | 2 vLLM servers (one per GPU) + router + load generator. Measure normal latency (TTFT, per-token latency, throughput) at 2–3 load levels. | `results/lab/2026-10-06_*.csv` |
| **Wed 7 Oct** | Lab | **Failure test:** under load, kill one worker. Record the latency spike and how long restarted requests wait. Also time how long the killed worker takes to come back (model reload). **D0 check.** | Real failure baseline |
| **Thu 8 Oct** | Lab | Repeat the failure test 3–5 times for reliable numbers. | Mean ± 95% CI |
| **Fri 9 Oct** | Lab | Stretch: enable vLLM KV offloading to CPU (exact flags depend on installed vLLM version — check docs). Measure restore-from-CPU vs recompute time for prompts of different lengths. | "Restore is X× faster than recompute" |
| **Sat 10 Oct** | Laptop | Make figures from `results/` with scripts. Update slides 13–14 with real numbers. | Figures + slides |
| **Sun 11 Oct** | Laptop | Rehearse 20-minute talk. Prepare answers for likely questions. | Ready |
| **Mon 12 Oct** | — | **10:30 AM review. D1.** Log the meeting in `docs/meetings/`. | Advisor decision |
| **Tue 13 Oct** | Laptop | Write mid-term report from slides + results. | Draft |
| **Wed 14 Oct** | — | **Submit mid-term report on Blackboard.** | Submitted |

**What to show on 12 Oct (preliminary results):**
1. Simulation: share of interrupted requests that lose their backup, by placement
   policy, under random worker crashes vs whole-machine crashes. **(must have)**
2. Real 2-GPU failure baseline: latency timeline before/after killing a worker.
   **(must have if GPUs work)**
3. Model reload time after a crash. (good to have)
4. Restore-from-CPU vs recompute cost. (good to have — strongest motivation)

Also on 12 Oct: **ask for more GPUs**, ideally on 2+ separate servers, for L2/L3.

---

## 5. Week-by-week after the review

| Week | Dates | Task | Exit check |
|---|---|---|---|
| W1 | 15–18 Oct | Read vLLM's KV connector / KV offloading code and Sarathi-Serve + DistServe. Design the backup mechanism (copy a request's KV blocks to another worker's CPU memory; restore after failure). | Design note in `docs/` |
| W2 | 19–25 Oct | Implement backup + restore for a single request across 2 workers. **D2 on Fri 23 Oct.** | Kill-and-resume demo works, or switch to F1 |
| W3 | 26 Oct – 1 Nov | Add placement policies (random other worker, fixed neighbour, LUMEN-style least-loaded, machine-aware least-loaded) and a failure-injection harness to the prototype. | Policies selectable by flag |
| W4 | 2–8 Nov | Real-GPU experiments: all baselines, ≥5 runs each. Measure recovered share, recovery time, latency during the failure window, steady-state overhead. Calibrate simulator with measured costs. | Results files + figures |
| W5 | 9–15 Nov | Scale study in the calibrated simulator (16–64 workers, 2/4/8 GPUs per machine). **D3 on Fri 13 Nov.** | Scaling figures |
| W6 | 16–22 Nov | **L3** (if D3 = yes): split prefill/decode in vLLM; keep prefill-side copy after hand-off; recover decode failures from it. Otherwise: more runs + sensitivity analysis. | L3 result or stronger L2 |
| W7 | 23–28 Nov | Final report. Feature freeze on 23 Nov. **Submit 28 Nov.** | Submitted |
| — | 30 Nov | Supervisor end-term evaluation | — |
| — | 1–3 Dec | Panel evaluation (40%). Slides built 25–29 Nov. | — |
| — | Dec–Jan | Paper writing if results are good (venue decided with advisor). | — |

---

## 6. Risks and how we handle them

| Risk | Handling |
|---|---|
| GPU access delayed | Go to Kalu sir in person on Mon 5 Oct if no email reply. F3 if nothing by 7 Oct. |
| Only 2 GPUs on one server | Emulate machine failures by grouping workers; state it. Ask for more GPUs on 12 Oct. |
| 2-hour slots are short | Prepare everything on laptop; run long jobs in `tmux`; log every run. |
| vLLM internals too hard for backup/restore | D2 check on 23 Oct → F1. |
| LUMEN code not public | Re-implement its placement rule as a baseline and say so. |
| Fast-moving area (new papers) | Check arXiv weekly for "LLM serving fault tolerance"; log anything relevant as `NOTE`. |
| Mid-term report squeezed by review on 12 Oct | Report is built from the same slides and results; draft starts 13 Oct. |
