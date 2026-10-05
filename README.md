# CSD493 — Fault Tolerance in Distributed LLM Serving

B.Tech CSE Project-1 (6 credits), Shiv Nadar University, Monsoon 2026.
Student: Devansh Pandey · Advisor: Dr. Archit Somani

When a GPU worker serving an LLM crashes, every in-progress request on it loses
its KV cache and restarts. This project studies how to keep KV-cache backups safe
from **machine** failures and how to add fault tolerance to **split
prefill/decode serving**, building on the LUMEN paper (arXiv 2606.17787).

**Start here:** `CLAUDE.md` (rules + summary) → `PLAN.md` (what to do now) →
`LOG.md` (what has happened) → `docs/PROJECT_CONTEXT.md` (full story).

---

## Setup

### On the laptop (first time)
```bash
# 1. create an empty PRIVATE repo on GitHub named csd493-ft-llm-serving (no README)
# 2. unzip this folder, then:
cd csd493-ft-llm-serving
git init
git add -A
git commit -m "Initial project docs and placement simulation"
git branch -M main
git remote add origin git@github.com:<your-username>/csd493-ft-llm-serving.git
git push -u origin main

# 3. Python env for the simulation (no GPU needed)
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-sim.txt

# 4. reproduce the simulation with a real git hash
python sim/placement_sim.py --check
python sim/placement_sim.py
python sim/plot_placement.py
git add -A && git commit -m "sim: reproduce placement sweep on laptop" && git push
```

### On the lab machine (first time)
```bash
git clone git@github.com:<your-username>/csd493-ft-llm-serving.git
cd csd493-ft-llm-serving
# then follow docs/LAB_SETUP.md
```
If SSH keys are not set up on the lab machine, clone over HTTPS with a GitHub
personal access token instead.

### Every session, on either machine
```bash
git pull --rebase      # start
# ... work ...
git add -A && git commit -m "<what changed>" && git push   # end
```
If `LOG.md` conflicts after a pull, keep **both** sides' entries in time order.

---

## Layout
See `CLAUDE.md` §6.
