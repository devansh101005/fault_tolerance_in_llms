# CLAUDE.md — read this first, every session

This file is loaded automatically by Claude Code. It tells you (Claude) what this
project is, where things live, and the rules you must follow. Devansh reads it too.

---

## 1. Project in one paragraph

**CSD493 Project-1 (6 credits), B.Tech CSE, Shiv Nadar University, Monsoon 2026.**
Team: Devansh Pandey (2310110461), Anamika Pal (2310110037), Abhinav Bachchas (2310110383).
Advisor: Dr. Archit Somani.
Topic: **fault tolerance in distributed LLM serving.** When a GPU worker that serves
an LLM crashes, the KV cache of every in-progress request on it is lost and those
requests restart from scratch.
**Base paper (since 12 Oct, D-10): DistServe (OSDI 2024)**, which splits prefill and
decode onto different instances and, in its §4.3, leaves fault tolerance as future
work ("a fault in a single decoding instance … could potentially cripple the entire
service"). Our project: **fault tolerance for prefill/decode-disaggregated serving
across machines** — keep the prefill-side KV copy as a backup after the hand-off;
on a decode failure restore it instead of recomputing; machine-aware backup placement
as a supporting piece. **Novelty add-on (D-11, 20 Oct):** backups compressed to 8 bits,
restore by loading part of the KV while recomputing the rest, and a measurement of
whether a decode crash spreads to prefill. Plan, fallbacks, hardware: `PLAN.md`. Related work: GhostServe and RaidServe (MLSys '26, single node),
Mooncake (FAST '25). **LUMEN (arXiv) was rejected by the advisor on 12 Oct** as a
non-peer-reviewed paper with unjustified setup; it is related work only, labelled
"preprint". Any file that still treats LUMEN as the base paper is outdated.
DistServe as base is **our decision, not yet approved by the advisor**; he is unhappy
with progress, so the direction must be proven through work.
**Paper rule:** see `docs/HANDOFF_2026-10-20.md` §4 (top systems venue, explainable setup).

Latest state: `docs/HANDOFF_2026-10-20.md`. DistServe: `docs/DISTSERVE_NOTES.md`.
Gap check: `docs/GAP_CHECK.md`. Lab hardware: `docs/LAB_HARDWARE.md`.
Full history and reasoning: `docs/PROJECT_CONTEXT.md`.
Technical notes on LUMEN and the gaps: `docs/LUMEN_NOTES.md`.
Plan, milestones, fallbacks: `PLAN.md`.
What happened so far, in order: `LOG.md`.

---

## 2. Start-of-session checklist (do this before any work)

1. Ask Devansh whether he has run `git pull` (the repo is edited from two machines,
   laptop and lab). **Claude never runs git commands that change the repo** — see §4 Git.
2. Find out where you are and log it:
   - `hostname`
   - `nvidia-smi -L`: the **laptop** (`DESKTOP-JCTT8NK`, Windows) shows a GeForce
     GTX 1650; the **lab** machine is `CSELAB11-36`, a Windows 11 Enterprise PC (user `dp312`) with one
     NVIDIA RTX A4000 16 GB; vLLM runs there inside WSL2 Ubuntu (once installed)
3. Read `PLAN.md` → find today's date and the current task.
4. Read the **last 10 entries** of `LOG.md` to see what happened last.
5. Read `docs/OPEN_QUESTIONS.md` — some facts are still unconfirmed.
6. Tell Devansh in one or two lines: where you are, what the current task is,
   and anything blocking.

## 3. End-of-session checklist

1. Append a `LOG.md` entry (format in section 5).
2. If a plan or decision changed, update `PLAN.md` / `docs/DECISIONS.md` too,
   and say so in the log entry.
3. **Do not commit or push.** List the changed files for Devansh and suggest a
   one-line commit message; he commits and pushes himself.
4. On the lab machine: make sure no process you started is still holding a GPU
   unless Devansh asked to leave it running (check `nvidia-smi`).

---

## 4. Hard rules

### Honesty and accuracy (most important)
- **Never invent numbers.** Every number that goes into slides or reports must come
  from either (a) a file in `results/` that was produced by code in this repo, or
  (b) a cited paper, with the section where it appears.
- If something is not verified, write `[UNVERIFIED]` next to it. Do not silently
  upgrade a guess into a fact.
- When a result is surprising or contradicts the plan, log it as-is. Negative
  results are still results.
- Paper facts must be checked against the actual PDF before they go into the
  mid-term or final report. `docs/LUMEN_NOTES.md` lists which ones still need a
  page/section check.

### Logging
- After **every prompt that changes code, runs an experiment, produces a result,
  hits an error that cost time, or changes a decision**, append an entry to
  `LOG.md`. Small chat-only answers do not need an entry.
- `LOG.md` is **append-only**. Never delete or rewrite old entries. If an old entry
  was wrong, add a new entry that corrects it and say which entry it corrects.

### Shared lab machine safety
- The lab GPUs are shared. **Only use the GPUs allotted to Devansh** (set
  `CUDA_VISIBLE_DEVICES` explicitly). Check `nvidia-smi` before starting.
- **Never kill a process you did not start.** Failure-injection experiments must
  only kill processes whose PIDs this repo's scripts launched and recorded.
- Work inside the allotted slot: **1 GPU, Mon–Fri 3–5 PM** (granted 5 Oct 2026). Long runs go in `tmux` or
  `nohup` with output written to files.
- Never store model weights, datasets, or secrets in the repo. Hugging Face cache
  lives outside the repo (default `~/.cache/huggingface`).
- Ask Devansh before any command that deletes files, changes system packages,
  or uses `sudo`.

### Git (set by Devansh, 5 Oct 2026)
- **Devansh makes every commit and push himself.** Claude never runs `git init`,
  `add`, `commit`, `push`, `pull`, `remote` or any other command that changes the repo.
  Read-only commands (`git status`, `git log`, `git diff`) are fine.
- Stay strictly inside the scope Devansh names (e.g. "till Sunday" = only plan
  items up to that date).

### Code and results
- Open text files with `encoding="utf-8"` in Python (the Windows laptop defaults
  to cp1252 and once truncated a file mid-write).
- Every experiment script writes results to `results/<sim|lab>/` with a filename
  that includes the date and a short tag, e.g. `results/lab/2026-10-07_kill_w1.csv`.
- Every results file must be reproducible: record the exact command, git commit
  hash, machine, and relevant versions (Python, vLLM, CUDA, driver) in the
  LOG entry that produced it.
- Figures go in `figures/`, generated by a script in the repo (never by hand).
- Use fixed random seeds and report mean and 95% confidence interval over
  multiple runs or trials.
- Keep scripts small and readable. Devansh must be able to explain every line
  in the viva.

---

## 5. LOG.md entry format

```
### YYYY-MM-DD HH:MM | machine: laptop|lab | by: Claude|Devansh | type: TAG
- **What:** one or two lines on what was asked / done
- **Command(s):** exact command(s) run, if any
- **Result:** numbers or outcome; link the results file(s)
- **Files changed:** list
- **Decision/Change:** only if something in the plan changed (also update PLAN.md)
- **Next:** the very next step
```
TAG is one of: `SETUP`, `CODE`, `RESULT`, `ISSUE`, `DECISION`, `MEETING`, `NOTE`,
`CORRECTION`.

---

## 6. Repo layout

```
CLAUDE.md               this file
README.md               short overview + setup
PLAN.md                 milestones, day-by-day plan, decision points, fallbacks
LOG.md                  append-only log of everything that happens
docs/
  PROJECT_CONTEXT.md    full history: course, papers read, topics rejected and why
  LUMEN_NOTES.md        LUMEN explained, its numbers, its gaps, our idea
  RELATED_WORK.md       every paper we rely on, with venue, link, status
  DECISIONS.md          numbered decision records
  OPEN_QUESTIONS.md     things still to confirm or ask
  LAB_SETUP.md          how to check the lab hardware and run vLLM
  meetings/             notes from each advisor meeting
sim/                    simulation code (runs on laptop, no GPU); recovery_sim.py = timing model + cluster sim
lab/                    lab experiment scripts (need GPUs); workers.py = safe launcher (own PIDs only)
ftserve/                Phase-1 prototype (D-12): vLLM backup connector, recovery manager, E0-E4 scripts
tests/                  laptop tests (python -m unittest discover -s tests -t .), fake servers, no GPU
results/sim  results/lab   raw outputs (CSV/JSON)
figures/                generated plots
slides/  reports/       presentation and report drafts
```

---

## 7. Key dates (verify in PLAN.md, which is kept current)

| Date | Event |
|---|---|
| Mon 12 Oct 2026, 10:30 AM | Review with advisor (done; went badly, LUMEN rejected) |
| ~Wed 21 Oct 2026 [UNVERIFIED exact date] | Mid-term report due (Blackboard); extended from 14 Oct by the advisor on 19 Oct |
| (CSD438) | Advisor said on 19 Oct: Devansh must also do the CSD438 course project (exemption withdrawn) |
| Sat 28 Nov 2026 | Final report due (Blackboard) |
| Mon 30 Nov 2026 | Supervisor end-term evaluation |
| 1–3 Dec 2026 | Panel evaluation (40% of grade) |

Grading weights (from course email): supervisor mid-term + regularity 20,
supervisor end-term + regularity 20, mid-term report 10, panel 40, final report 10.

---

## 8. How Devansh likes to work

- Plain, simple language. Short explanations, analogies when a concept is new.
- Direct and honest. Say clearly when something will not work or is too big.
- He has to explain everything to the advisor and panel himself — so explain
  *why*, not just *what*.
