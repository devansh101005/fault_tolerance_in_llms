# LOG — append-only

Newest entries at the **bottom**. Never edit or delete old entries; correct them
with a new `CORRECTION` entry. Format is defined in `CLAUDE.md` §5.

Entries before 2026-10-03 are **backfilled** from emails, meeting notes and
planning chats, so their times are approximate.

---

### 2026-07-24 12:00 | machine: — | by: Devansh | type: MEETING
- **What:** First online meeting with Dr. Archit Somani. Advisor mentioned
  Byzantine / malicious nodes, connecting distributed frameworks to AI/ML,
  "50% research, 50% application". Notes: `docs/meetings/2026-07-24_first-meeting.md`.
- **Next:** Fill proposal form.

### 2026-07-29 22:00 | machine: — | by: Devansh | type: DECISION
- **What:** Proposal form submitted: "Byzantine-Resilient Distributed Computing
  Framework for Efficient AI/ML Model Training". Advisor signed 2026-07-30.
- **Decision/Change:** `docs/DECISIONS.md` D-02 (later superseded by D-05).

### 2026-09-01 16:00 | machine: — | by: Devansh | type: MEETING
- **What:** First detailed meeting (in person, transcript recorded). Advisor:
  distributed computing for efficient AI/ML; find 5–6 papers; incremental or
  integration research; training or inference both fine. Byzantine not mentioned.
  Notes: `docs/meetings/2026-09-01_first-detailed-meeting.md`.
- **Next:** Find and share papers.

### 2026-09-07 20:00 | machine: — | by: Devansh | type: NOTE
- **What:** Emailed six papers to advisor: PyTorch Distributed, Alpa, the 2024
  survey, Orca, vLLM/PagedAttention, FastServe. Advisor replied 2026-09-08: all
  relevant, read the survey first.

### 2026-09-30 22:00 | machine: — | by: Devansh + Claude (chat) | type: DECISION
- **What:** Checked six candidate serving topics against 2025–26 papers; all were
  done, settled, crowded, or untestable. Read LUMEN (arXiv 2606.17787) and found
  gaps G1–G3.
- **Decision/Change:** D-03, D-04 in `docs/DECISIONS.md`. Details in
  `docs/PROJECT_CONTEXT.md` §6–7.

### 2026-10-01 20:00 | machine: — | by: Devansh | type: NOTE
- **What:** Advisor emailed mid-sem presentation schedule (7 Oct, 3:30–4 PM, C219B;
  20 min + 10 min Q&A; problem, motivation, ≥3 papers, idea + preliminary results).
  Devansh emailed apology for missed meetings + LUMEN direction + slides.

### 2026-10-02 12:08 | machine: — | by: Devansh | type: DECISION
- **What:** Advisor replied: "Yes, go ahead and proceed with this."
- **Decision/Change:** D-05 (fault tolerance in distributed LLM serving, building
  on LUMEN). Also D-06: the 23.8% LUMEN figure supports gap G2 only.

### 2026-10-03 13:00 | machine: — | by: Devansh | type: MEETING
- **What:** Online meeting. Review postponed to Mon 12 Oct, 10:30 AM. Request
  2 GPUs (3–5 PM) from lab in-charge Kalu sir, advisor cc'd. Show initial results;
  if good, proceed. GPU request email sent.
- **Decision/Change:** D-07; `PLAN.md` rewritten around 12 Oct.
- Notes: `docs/meetings/2026-10-03_direction-and-gpus.md`.

### 2026-10-03 16:00 | machine: Claude chat sandbox | by: Claude | type: SETUP
- **What:** Created repo skeleton and documentation: `CLAUDE.md`, `PLAN.md`,
  `LOG.md`, `README.md`, `docs/*`, `sim/`, `lab/README.md`.
- **Next:** Devansh creates the GitHub repo and pushes (see `README.md` §Setup).

### 2026-10-03 16:30 | machine: Claude chat sandbox | by: Claude | type: CODE
- **What:** Wrote `sim/placement_sim.py` (Monte Carlo study of backup placement
  under worker and machine failures; 4 policies) and `sim/plot_placement.py`.
- **Command(s):** `python sim/placement_sim.py --check --trials 400`
- **Result:** CHECK PASSED. Simulated means match closed forms, e.g. random
  16/64 worker failures, any-other placement: 0.2417 vs expected 15/63 = 0.2381
  (matches LUMEN's reported 23.8%); one 8-GPU machine crash: any-other 0.1117 vs
  expected 7/63 = 0.1111; machine-aware 0.0000 vs 0.0000; fixed neighbour 0.8750
  vs 0.8750.

### 2026-10-03 16:45 | machine: Claude chat sandbox | by: Claude | type: RESULT
- **What:** First simulation sweep (64 workers; 2/4/8 GPUs per machine; 400 trials;
  seed 42; 8 requests per worker).
- **Command(s):** `python sim/placement_sim.py --trials 400` then
  `python sim/plot_placement.py`
- **Result:** `results/sim/2026-10-03_placement_sweep.csv`; figures
  `figures/fig1..fig4_*.png`. Key numbers (share of interrupted requests whose
  backup was also lost, mean ± 95% CI):
  - **One machine crash**, least-loaded (LUMEN-style, simplified) vs machine-aware:
    2 GPUs/machine 1.4% vs 0%; 4 GPUs 4.8% vs 0%; **8 GPUs 11.2% ± 0.4% vs 0%**.
    Fixed neighbour: 50% / 75% / 87.5%.
  - **Several machine crashes** (8 GPUs/machine): 2 machines 23.9% vs 14.1%;
    4 machines 49.3% vs 42.9% — machine-awareness helps but the gap narrows,
    which motivates more than one backup (gap G2).
  - **Random single-GPU crashes**: all policies about equal (e.g. 16/64 failed →
    ~24% for all). Machine-awareness does **not** help here — expected and honest.
  - **Recovery imbalance** after one machine crash: fixed neighbour ~56–62× the
    even share; other policies 3–8×. Machine-aware is not worse than least-loaded
    in this simplified model.
- **Caveats:** LUMEN's real placement uses a richer load signal; "least-loaded"
  here counts backups only. 8 requests per worker; recovery imbalance is noisy at
  small counts. Generated in the chat sandbox — git hash recorded as `nogit`.
- **Next:** Devansh re-runs both commands on the laptop after the first commit, so
  the CSV records a real git hash. Then add these figures to slides 13–14.

### 2026-10-05 12:49 | machine: laptop (DESKTOP-JCTT8NK, GTX 1650) | by: Claude | type: CODE
- **What:** Wrote the lab harness (planned for Sun 4 Oct) and tested it end to end
  against a fake vLLM server. Repo/GitHub setup deferred by Devansh ("create repo
  later"), so the folder is still not a git repo and the sim CSV still says `nogit`.
- **Command(s):**
  `python lab/workers.py launch --launch mocktest --mock --n 2 --timeout 20`;
  `python lab/loadgen.py --launch mocktest --run-id smoke{1..5} --rate 4 --duration 20 --max-tokens 64 --kill-worker 1 --kill-at 8 --restart-after 3 --reload-timeout 20` (seeds 42–45);
  `python lab/analyze_lab.py lab/runs/mock/smoke4.csv lab/runs/mock/smoke5.csv --tag smoke45`;
  `python lab/workers.py stop --launch mocktest`. Python 3.13.14, httpx 0.28.1, matplotlib 3.11.2.
- **Result:** Harness works: launch → load → kill worker 1 → interrupted requests
  re-sent to worker 0 and finished → worker 1 restarted and rejoined → analysis +
  timeline figure. Safety checks pass: refuses to overwrite an existing run, refuses
  to kill a PID that is no longer our live worker, refuses to launch real workers
  without `--gpus`, mock runs cannot write into `results/`.
  **Mock numbers are NOT results** (outputs in git-ignored `lab/runs/mock/`).
  Two bugs found and fixed during testing: (1) kill-event timing — kill time is now
  the moment the kill is sent (Windows `taskkill` takes ~1 s, so mock timings near
  the kill are blurred; Linux SIGKILL is immediate); (2) client-lag metric now
  ignores the warm-up period (first ~0.3 s always lag while the client starts).
- **Files changed:** new `lab/mock_vllm.py`, `lab/workers.py`, `lab/router.py`,
  `lab/loadgen.py`, `lab/analyze_lab.py`; rewrote `lab/README.md` (scripts table,
  quick start, day-1 checks; experiment sections kept); `.gitignore` (+`lab/runs/mock/`);
  `docs/DECISIONS.md` (+D-08).
- **Decision/Change:** D-08 — router runs inside the load generator (not a proxy);
  baseline re-sends prompt + text generated so far.
- **Issue:** a one-off Python edit used Windows' default cp1252 encoding, crashed on
  "≈" and left `lab/README.md` empty; rebuilt in full from the copy read earlier
  this session (nothing lost). Lesson: on this laptop always open files with
  `encoding="utf-8"`.
- **Next:** In the lab: hardware facts (`docs/LAB_SETUP.md` §1), env + vLLM install,
  model download, then `workers.py launch` with the 0.5B model and the day-1 checks in
  `lab/README.md`. Still pending: git repo, LUMEN section checks.

### 2026-10-05 13:20 | machine: laptop | by: Claude | type: CORRECTION
- **What:** Plan task for Sun 4 Oct: checked every LUMEN number and gap against the
  arXiv v1 PDF (https://arxiv.org/pdf/2606.17787, submitted 16 Jun 2026) and filled
  the `Where` column in `docs/LUMEN_NOTES.md`. PDF text extracted with `pdftotext`
  in a temporary folder (PDF not stored in the repo).
- **Result:** All numbers in the notes are in the paper, with the section now given.
  **Corrections (they correct the notes written 1 Oct, not a LOG entry):**
  (1) The 4.0× TTFT / 1.6× TPOT / 2.7% / 24–29 s numbers (§3.1–3.2) come from
  LUMEN's **simulator** (Llama-3-70B), not the hardware prototype. Slide 6 says
  "Measured in LUMEN" and must say "simulated". Replay TTFT at 4 workers is
  25.6 ± 7.1 s (Table 1).
  (2) The 4-worker prototype results (44.4% TTFT, 50.0% / 34.9% recovery) use
  **Qwen3-32B with 2 GPUs per worker**. Qwen3-14B with 1 GPU per worker is the
  8-worker deployment (2 workers per node).
  Gap evidence confirmed: G1 §4.2 + §2.2; G2 §4.5 (quote: "we defer multi-checkpoint
  replication to future work"); G3 §5 (Sarathi-Serve scheduler on each worker;
  the paper never mentions disaggregated serving); G4 §4.5.
- **Files changed:** `docs/LUMEN_NOTES.md`, `docs/OPEN_QUESTIONS.md`.
- **Next:** Devansh spot-checks 2–3 rows in the PDF; slide 6 wording fixed when
  slides are updated (plan: Sat 10 Oct).

### 2026-10-05 13:25 | machine: laptop | by: Claude | type: NOTE
- **What:** Before Devansh clarified that he does all git work himself, Claude ran
  `git init -b main`, added `.gitattributes` (keeps LF line endings for
  .py/.sh/.md/.csv/.json so scripts work on the Linux lab machine) and made one local
  commit `7abe02f` ("Initial project docs, placement simulation and lab harness").
  Nothing was pushed (no remote). A simulation re-run was started and cancelled
  by Devansh before it ran, so the sim CSV still says `nogit`.
- **Decision/Change:** From now on Claude runs no git write commands; Devansh makes
  all commits and pushes.
- **Next:** Devansh decides whether to keep this local commit or delete `.git` and
  start fresh, then creates the GitHub repo.

### 2026-10-05 13:35 | machine: laptop | by: Claude | type: NOTE
- **What:** At Devansh's request, deleted the local `.git` folder that held commit
  `7abe02f` (no remote was set, nothing pushed). Folder is no longer a git repo;
  Devansh will create a fresh repo himself. `.gitattributes` was kept.
- **Command(s):** `rm -rf .git`
- **Next:** Devansh: `git init`, first commit, create the private GitHub repo, push.

### 2026-10-05 13:45 | machine: laptop | by: Claude | type: SETUP
- **What:** Reviewed `.gitignore` before Devansh's first commit. Current files were
  all correctly covered; added patterns for things that will appear soon: datasets
  (`data/`, `ShareGPT*.json`), downloaded papers (`papers/`, `*.arxiv.pdf`),
  `nohup.out` / `*.log`, Office lock files (`~$*`), `.claude/settings.local.json`,
  `desktop.ini`.
- **Files changed:** `.gitignore`
- **Next:** Keep datasets in `data/` (or outside the repo) and papers in `papers/`.

### 2026-10-05 14:05 | machine: laptop (DESKTOP-JCTT8NK) | by: Claude | type: RESULT
- **What:** Reproduced the placement simulation on the laptop at commit `f184e3e`
  (the 2026-10-03 run was in the chat sandbox with `git = nogit`). Plan task Sat 3 Oct.
- **Command(s):** `python sim/placement_sim.py --check --trials 400`;
  `python sim/placement_sim.py --trials 400`; `python sim/plot_placement.py`.
  Python 3.13.14, matplotlib 3.11.2. Sweep took ~65 s.
- **Result:** CHECK PASSED (same values as the 2026-10-03 check). New file
  `results/sim/2026-10-05_placement_sweep.csv` (108 rows, `git = f184e3e`):
  **all 108 rows numerically identical** to `results/sim/2026-10-03_placement_sweep.csv`
  (fixed seed 42), so the 3 Oct numbers stand and are now reproducible. Key result:
  one 8-GPU machine crash → least-loaded (LUMEN-style) 11.2% ± 0.4% of interrupted
  requests lose their backup vs machine-aware 0.0%. Figures `figures/fig1..fig4`
  regenerated from the new file. The 2026-10-03 file is kept (superseded only in
  that it has no git hash).
- **Files changed:** `results/sim/2026-10-05_placement_sweep.csv` (new), `figures/fig1..fig4_*.png`.
- **Next:** Devansh commits these; all plan items through Sun 4 Oct are then done.
  Next plan item: Mon 5 Oct lab setup (`docs/LAB_SETUP.md`).

### 2026-10-05 14:20 | machine: laptop | by: Devansh (reported) + Claude | type: DECISION
- **What:** Kalu sir granted GPU access: **1 GPU** (2 were requested), Mon–Fri
  3–5 PM. Today: meeting with Dr. Somani at 3 PM, then first lab session.
- **Decision/Change:** D0 (GPU access by 7 Oct) is met, but with 1 GPU. Experiment 1
  (failure baseline) will run 2 vLLM workers on the same GPU (e.g. `--gpus 0,0
  --gpu-mem 0.4`) and kill one worker process. Model size is chosen after
  `nvidia-smi` shows the GPU memory (7B ×2 needs ~80 GB; else use a 1.5B–3B model).
  Caveat to state: when one worker dies, the survivor gets the whole GPU, so the
  measured slowdown is smaller than with separate GPUs. Experiment 2
  (restore vs recompute) needs only 1 GPU. `PLAN.md` §0 updated.
- **Files changed:** `PLAN.md`, `docs/OPEN_QUESTIONS.md`
- **Next:** Ask the advisor today for more GPUs (ideally on 2+ servers).

### 2026-10-05 13:40 | machine: laptop | by: Claude | type: NOTE
- **What:** Made a 15-slide progress deck for today's 3 PM meeting with Dr. Somani:
  simulation setup, formula check, the four result figures with their numbers,
  benefits and limits, LUMEN re-check (gaps with sections + two corrections), lab
  scripts, the 1-GPU plan, plan to 12 Oct, questions. Same visual style as the
  mid-sem deck. Every number is from `results/sim/2026-10-05_placement_sweep.csv`
  (commit f184e3e), the `--check` output, or the LUMEN PDF (section cited).
- **Command(s):** `chrome --headless=new --no-pdf-header-footer --print-to-pdf=slides/2026-10-05_progress_meeting.pdf file:///.../slides/2026-10-05_progress_meeting.html`
- **Files changed:** `slides/2026-10-05_progress_meeting.html` (source), `slides/2026-10-05_progress_meeting.pdf`
- **Next:** Meeting at 3 PM; write notes in `docs/meetings/2026-10-05_*.md`.

### 2026-10-05 14:45 | machine: laptop | by: Devansh + Claude | type: MEETING
- **What:** Dr. Somani emailed (2:00 PM) that he is outside for office work and
  cannot meet today; asked for availability tomorrow. Reply drafted: free all day
  6 Oct except 11 AM–12 PM, at his convenience.
- **Decision/Change:** Today's meeting moved to 6 Oct (time TBD). The progress deck
  `slides/2026-10-05_progress_meeting.pdf` will be used then. Full lab slot today.
- **Next:** Lab 3–5 PM today: `docs/LAB_SETUP.md` §1–4.

### 2026-10-05 14:55 | machine: laptop | by: Claude | type: DECISION
- **What:** Before moving to the lab machine (where Claude's laptop memory is not
  available), wrote Devansh's standing rules into `CLAUDE.md` so they travel with
  the repo: Claude never runs git write commands (Devansh commits/pushes; replaces
  the old "commit and push" end-of-session step and the `git pull --rebase` start
  step); stay inside the scope Devansh names; open files as UTF-8. Also fixed the
  laptop/lab detection rule (laptop has a GTX 1650) and the lab slot (1 GPU,
  Mon–Fri 3–5 PM).
- **Files changed:** `CLAUDE.md`
- **Next:** Devansh commits + pushes, then on the lab machine: clone, start Claude
  Code in the repo folder, say "Read CLAUDE.md and start the session checklist".

### 2026-10-05 15:10 | machine: lab (first look) | by: Devansh (photo) + Claude | type: ISSUE
- **What:** The lab machine is a **Dell Precision 3680 tower workstation** (from a
  photo), not a rack GPU server. Devansh reports no bash and no VS Code on it, so it
  is probably **Windows** `[UNVERIFIED]`. vLLM does not run on native Windows; it
  needs Linux (WSL2 or Docker), which needs admin rights. GPU model still unknown
  (a Precision 3680 usually has a workstation card, not an A100) `[UNVERIFIED]`.
- **Decision/Change:** Proposed setup: Kalu sir enables WSL2 (Ubuntu) + OpenSSH
  Server; Devansh works from his laptop via VS Code Remote-SSH, with Claude Code
  running on the lab PC. `docs/LAB_SETUP.md` assumes a Linux server and will need a
  Windows/WSL2 section once the facts are confirmed.
- **Files changed:** `docs/OPEN_QUESTIONS.md`
- **Next:** In the lab today run `nvidia-smi`, `systeminfo`, `wsl --status`,
  `ipconfig`; ask Kalu sir for WSL2 + SSH + internet access.

### 2026-10-05 16:11 | machine: lab | by: Devansh | type: SETUP
- **What:** First hardware check on the lab PC (user `dp312`), PowerShell.
- **Command(s):** `nvidia-smi`; `systeminfo | findstr /B /C:"OS Name" /C:"Total Physical Memory"`;
  `wsl --status`; `ipconfig`
- **Result:** Windows 11 Enterprise; **1× NVIDIA RTX A4000, 16376 MiB**, driver 596.71,
  CUDA 13.2, WDDM, idle (0 MiB used, no processes); RAM 32,457 MB; **WSL not
  installed**; wired Ethernet, IPv4 10.58.0.53/22, DNS suffix SNU.IN.
  This corrects earlier assumptions (A100s / Linux server; corrects `PLAN.md` and
  `docs/LAB_SETUP.md`, not a LOG entry).
- **Decision/Change:** (1) vLLM needs Linux → ask Kalu sir (admin) to install WSL2
  Ubuntu; optionally OpenSSH Server so Devansh can work from his laptop via VS Code
  Remote-SSH. (2) 16 GB GPU: 7B fp16 weights alone are ~15 GB, so 2 workers on the
  GPU must use a small model (Qwen2.5-0.5B or 1.5B) `[sizes approximate]`.
  (3) KV-offload test limited by 32 GB host RAM (WSL2 gets half by default).
  `PLAN.md` §0, `CLAUDE.md` machine rule, `docs/OPEN_QUESTIONS.md` updated.
- **Next:** Admin installs WSL2 (needs reboot); then vLLM inside WSL2.

### 2026-10-05 16:20 | machine: lab | by: Devansh + Claude | type: DECISION
- **What:** SSH to lab PCs is not allowed for UG students, so remote work from the
  laptop is off. Devansh has an admin PowerShell on the lab PC and installs WSL2
  Ubuntu 24.04 himself; vLLM will run inside WSL2 using the Windows NVIDIA driver.
- **Decision/Change:** Work directly at the lab PC in the Ubuntu (WSL2) terminal.
  Repo lives in the Linux home (`~/fault_tolerance_in_llms`), not under `/mnt/c`.
- **Files changed:** `docs/OPEN_QUESTIONS.md`
- **Next:** `wsl --install -d Ubuntu-24.04`, reboot, Python venv + vLLM, test with
  Qwen2.5-0.5B.

### 2026-10-05 16:30 | machine: lab | by: Devansh | type: ISSUE
- **What:** `wsl --install -d Ubuntu-24.04` (admin PowerShell) failed while
  downloading the WSL package.
- **Result:** `Downloading: Windows Subsystem for Linux 3.0.1` → `Internal server error (500).`
  Server-side/network error during the download, not a problem with the PC.
- **Next:** Retry with `--web-download`; if that fails, enable the WSL features with
  DISM, reboot, and install the WSL MSI downloaded in the browser from GitHub.

### 2026-10-05 16:35 | machine: lab | by: Devansh | type: SETUP
- **What:** Retried the WSL install with `--web-download` (downloads from GitHub
  instead of the Store); it worked.
- **Command(s):** `wsl --install --web-download -d Ubuntu-24.04` (admin PowerShell)
- **Result:** WSL 3.0.1 installed; Windows optional component VirtualMachinePlatform
  enabled (DISM 10.0.26100.8972, image 10.0.26200.9457). Reboot required.
  Ubuntu 24.04 itself is installed after the reboot.
- **Next:** Reboot → re-run the same command if Ubuntu does not open → create the
  Linux user → `nvidia-smi` inside Ubuntu.

### 2026-10-05 16:45 | machine: lab (CSELAB11-36) | by: Devansh | type: SETUP
- **What:** Installed Ubuntu 26.04.1 in WSL2 from the downloaded image
  `ubuntu-26.04.1-wsl-amd64.wsl` (instead of the 24.04 Store package).
- **Result:** "Distribution successfully installed" as `Ubuntu-26.04`; Linux user
  `dp312` created; platform metrics opt-out. Lab PC hostname: **CSELAB11-36**.
- **Next:** In Ubuntu: `cd ~`, `nvidia-smi`, `python3 --version`; in PowerShell
  `wsl -l -v`. Then vLLM install (with `uv` + Python 3.12 if system Python ≥ 3.13).

### 2026-10-05 16:47 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Devansh | type: SETUP
- **What:** Verified the GPU inside WSL2 and checked Python.
- **Command(s):** `nvidia-smi` and `python3 --version` (Ubuntu); `wsl -l -v` (PowerShell)
- **Result:** GPU visible in WSL2: NVIDIA RTX A4000, 16376 MiB, 0 MiB used, driver
  596.71 (Windows) / NVIDIA-SMI 595.83.02 (WSL), CUDA 13.2. `Ubuntu-26.04` running,
  WSL VERSION 2. System Python **3.14.4** (too new for vLLM wheels `[UNVERIFIED]`) →
  install vLLM in a Python 3.12 venv made with `uv`. Note: the WSL clock shows UTC
  (11:14 while IST was ~16:44); timestamps written inside WSL are UTC until the
  timezone is set.
- **Next:** apt tools → `uv venv ~/venvs/csd493 --python 3.12` → `uv pip install vllm`.

### 2026-10-05 16:56 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Devansh | type: SETUP
- **What:** Installed base tools and vLLM in a Python 3.12 venv made with `uv`
  (system Python 3.14.4 is too new).
- **Command(s):** `sudo apt update && sudo apt install -y git tmux curl`;
  `curl -LsSf https://astral.sh/uv/install.sh | sh`; `uv venv ~/venvs/csd493 --python 3.12`;
  `source ~/venvs/csd493/bin/activate`; `uv pip install vllm` (inside tmux session `setup`)
- **Result:** Internet works inside WSL (archive.ubuntu.com reachable). git 2.53.0,
  tmux 3.6a, curl 8.18.0. Installed **vllm 0.31.0, torch 2.13.0, transformers 5.17.0,
  triton 3.7.1** (read from the install output screenshot). Disk: 1024 GB available in WSL.
- **Next:** clone repo into `~`, set timezone, first vLLM server with
  Qwen2.5-0.5B-Instruct via `lab/workers.py`.
