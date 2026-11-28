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

### 2026-10-05 17:25 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: SETUP
- **What:** First Claude Code session on the lab PC (VS Code connected to WSL). Start-of-session
  checklist; read the laptop chat export for background (kept outside the repo).
- **Command(s):** `hostname`; `nvidia-smi -L`; venv check `python -c "import vllm, torch ..."`
- **Result:** `CSELAB11-36`, GPU 0 = NVIDIA RTX A4000 (0 MiB used). Venv `~/venvs/csd493`:
  Python 3.12.15, vLLM 0.31.0, torch 2.13.0+cu130 (CUDA 13.0). Repo at `225e925`, clean.
  Timezone still UTC: `sudo` needs Devansh's password, so Claude cannot set it; Claude's own
  commands use `TZ=Asia/Kolkata` until then.
- **Next:** first vLLM worker.

### 2026-10-05 17:44 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** First vLLM launch (Qwen2.5-0.5B-Instruct, GPU 0, `--gpu-mem 0.5`) failed twice,
  both times during torch.compile at engine start-up (after the model loaded: 0.93 GiB,
  downloaded in ~12 s).
- **Command(s):** `python lab/workers.py launch --launch 2026-10-05_w1test --gpus 0 --model Qwen/Qwen2.5-0.5B-Instruct --gpu-mem 0.5 --timeout 540`
  (at `225e925`, then again with the PATH fix below). Log: `lab/runs/2026-10-05_w1test_w0.out`.
- **Result:**
  1. `InductorError: PermissionError: [Errno 13] Permission denied: 'nvcc'`. Cause: WSL appends
     the Windows PATH, which contains another user's folder
     `/mnt/c/Users/ia813/AppData/Local/Programs/Python/Python311` that `dp312` cannot read, so a
     PATH lookup for a missing program gives PermissionError instead of FileNotFoundError, and
     torch (`_dynamo/debug_utils.py`) only catches FileNotFoundError. Verified: with `/mnt/c`
     entries removed from PATH the lookup gives FileNotFoundError. Fixed in `workers.py`.
  2. `InductorError: RuntimeError: Failed to find C compiler` (Triton). Fresh Ubuntu has no
     `gcc`. Needs `sudo apt install -y build-essential` (Devansh, needs his password).
  Also: both times the engine died within ~1 min but `workers.py` waited the full 540 s,
  because `wait_healthy` did not notice the worker had exited (~13 min lost). Fixed.
  The first hung launcher (pid 4132, started by Claude) was stopped with `kill`; GPU back to 0 MiB.
- **Files changed:** `lab/workers.py`
- **Next:** Devansh installs `build-essential`, then relaunch.

### 2026-10-05 17:46 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CODE
- **What:** Two fixes in `lab/workers.py`:
  (1) `start()`: on Linux, workers get a PATH without `/mnt/...` (Windows) entries.
  (2) `wait_healthy()` takes an `alive()` check; `launch` and `restart` pass
  `is_ours(state, w)`, so a worker that crashes at start-up is reported at once instead of
  after `--timeout`.
- **Command(s):** mock test: `python lab/workers.py launch --launch t_mock --mock --n 1 --base-port 8101`,
  `kill`, then `wait_healthy` on the dead worker.
- **Result:** mock launch ready after 0.5 s; dead worker detected after 0.0 s (before: full timeout).
  Test files `lab/runs/t_mock*` deleted.
- **Files changed:** `lab/workers.py`
- **Next:** relaunch on the GPU once gcc is installed. Day-1 check to add: vLLM may rename its
  processes (e.g. "VLLM::APIServer"); `is_ours` looks for "vllm" in the cmdline, so check
  `cat /proc/<pid>/cmdline` of a running worker before relying on `kill`. `[UNVERIFIED]`

### 2026-10-05 17:48 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Devansh + Claude | type: SETUP
- **What:** Devansh installed gcc and set the timezone. Next launch got past torch.compile but
  failed in warm-up: `RuntimeError: Could not find nvcc and default cuda_home='/usr/local/cuda'
  doesn't exist`, raised by FlashInfer's top-k/top-p sampler, which JIT-compiles a CUDA kernel
  (needs the CUDA toolkit; WSL has only the driver).
- **Command(s):** `sudo apt install -y build-essential`; `sudo timedatectl set-timezone Asia/Kolkata` (Devansh).
- **Result:** gcc 15.2.0; clock now IST.
- **Decision/Change:** `workers.py` sets `VLLM_USE_FLASHINFER_SAMPLER=0` (vLLM's PyTorch sampler)
  as a default, instead of installing the multi-GB CUDA toolkit. Sampling is a small part of
  each step; to note as a setup detail in the report.
- **Files changed:** `lab/workers.py`

### 2026-10-05 17:52 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** First working vLLM worker on the lab GPU, then the day-1 checks from `lab/README.md`.
  Not an experiment result (single test requests, n = 1); setup verification only.
- **Command(s):** (repo at `225e925` + uncommitted `workers.py` fixes from this session)
  `python -u lab/workers.py launch --launch 2026-10-05_w1test --gpus 0 --model Qwen/Qwen2.5-0.5B-Instruct --gpu-mem 0.5 --timeout 600`;
  curl to `/health`, `/v1/completions` (plain, `ignore_eos` with max_tokens 200, streamed with max_tokens 100);
  `python lab/workers.py kill --launch 2026-10-05_w1test --worker 0` then `nvidia-smi` polled every 0.25 s.
  Versions: Python 3.12.15, vLLM 0.31.0, torch 2.13.0+cu130, flashinfer 0.7.0.post1, triton 3.7.1,
  driver 596.71 (Windows) / CUDA 13.2, GPU RTX A4000 16 GB.
- **Result:**
  - Ready after 54.1 s (cold start incl. torch.compile 7.9 s and CUDA graph capture; model
    weights already in the HF cache). vLLM: KV cache 6.21 GiB = 542,960 tokens; max model len 32,768.
  - `/health` → 200. Completion OK (20 tokens). `ignore_eos` accepted: 200/200 tokens.
    Streaming: 100 data chunks for 100 tokens (one token per chunk).
  - GPU in use while running: 8219 MiB (matches `--gpu-mem 0.5` of 16376 MiB).
  - Process tree: `vllm serve` (pid 10725, group leader, cmdline contains "vllm") →
    `VLLM::EngineCore` (10823) + multiprocessing resource tracker (10822), all in pgid 10725.
    The engine child is renamed, but `is_ours` checks only the leader, so `kill` works.
  - **Kill check passed:** after `workers.py kill`, GPU memory 8219 → 0 MiB within 0.47 s (first
    poll that changed; polling resolution ~0.25 s + nvidia-smi call time), no process of the
    group left, status `running=False`, `/health` refused.
  - Note: in WSL, `nvidia-smi --query-compute-apps` did list the engine pid (10823), memory `[N/A]`.
  - Still open: `detect_s` check (needs `loadgen.py` with 2 workers).
- **Files changed:** `lab/README.md` (day-1 checks marked done + WSL notes), `LOG.md`.
  Worker logs in `lab/runs/` (git-ignored).
- **Next:** Tue 6 Oct (PLAN §4): 2 workers on GPU 0 (`--gpus 0,0 --gpu-mem 0.4`), `loadgen.py`
  smoke run for `detect_s`, then normal latency at 2–3 load levels. End of session: no process
  of ours on the GPU (0 MiB).

### 2026-10-05 18:03 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CODE
- **What:** Start of the 6 Oct plan items (Devansh: work past the slot is fine). Step 0 code:
  (1) `workers.py --stagger`: start the next worker only once the previous is ready (workers
  sharing a GPU). (2) `analyze_lab.py`: TPOT mean/p50/p99 and output tokens/s for the
  'before' (or whole, if no kill) period. Installed `matplotlib` 3.11.2 into the venv
  (`uv pip install matplotlib`; it was missing). Downloaded ShareGPT to `data/` (git-ignored):
  `hf_hub_download('anon8231489123/ShareGPT_Vicuna_unfiltered', 'ShareGPT_V3_unfiltered_cleaned_split.json')`,
  642 MB, sha256 `35f0e213ce091ed9b9af2a1f0755e9d39f9ccec34ab281cd4ca60d70f6479ba4`.
- **Result:** mock test (2 workers, kill + restart): all fine; mock files deleted.
- **Decision/Change:** model Qwen2.5-1.5B-Instruct and ShareGPT prompts (Claude's
  recommendation, accepted by Devansh). See `docs/DECISIONS.md` D-09.
- **Files changed:** `lab/workers.py`, `lab/analyze_lab.py`

### 2026-10-05 18:20 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** 2 workers on GPU 0 + kill smoke test exposed two harness bugs; both fixed.
- **Command(s):** `python lab/workers.py launch --launch 2026-10-05_w2 --gpus 0,0 --gpu-mem 0.4 --stagger --model Qwen/Qwen2.5-1.5B-Instruct`;
  `python lab/loadgen.py --launch 2026-10-05_w2 --run-id 2026-10-05_smoke_kill_w1 --rate 4 --duration 40 --kill-worker 1 --kill-at 15 --restart-after 5 --sharegpt data/ShareGPT_V3_unfiltered_cleaned_split.json`
  (then again as `..._b` after the fixes).
- **Result:** workers ready after 94.6 s (incl. model download) and 45.5 s; 13,068 MiB in use;
  KV cache 87,120 / 99,040 tokens. Smoke run: 164/164 requests ok, 7 interrupted and resent,
  router saw the dead worker 0.028 s after the kill (day-1 check `detect_s` done; 0.037 s in run b).
  Bugs: (1) restart reported `reload_s=None` after 0.012 s: right after start,
  `/proc/<pid>/cmdline` is empty for a few ms (reproduced with `vllm --version`), so the
  "still alive?" check (`is_ours`) said dead. Fix: new `still_running()` reads the process
  state (gone or zombie = exited); `is_ours` unchanged for kill/stop. (2) Under load vLLM can
  pack several tokens into one stream chunk (12/164 requests had 116–127 chunks for 128
  tokens; a single request alone gives 128), so counting chunks undercounts tokens. Fix:
  `loadgen.py` sends `return_token_ids: true` and counts tokens from the ids (new column
  `out_tokens`); TPOT and tokens/s use it. Run b after fixes: 164/164 with exactly 128 tokens,
  reload of worker 1 after the kill: 36.5 s (single smoke run, not a result).
- **Files changed:** `lab/workers.py`, `lab/loadgen.py`, `lab/analyze_lab.py`
  Results: `results/lab/2026-10-05_smoke_kill_w1{,_b}.{csv,meta.json}` (smoke, not results).

### 2026-10-05 18:33 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: DECISION
- **What:** Capacity probe (30 s runs, ShareGPT, 128 tokens) found that at 32 req/s both
  workers collapse; fixed with `--max-num-seqs 64`.
- **Command(s):** `python lab/loadgen.py --launch 2026-10-05_w2 --run-id 2026-10-05_probe_r<R> --rate <R> --duration 30 --sharegpt ...`
  for R = 1, 2, 4, 8, 16, 32; repeat at 32 with `nvidia-smi ... -l 1` logging memory
  (`lab/runs/2026-10-05_memwatch_default.csv`); relaunch as `2026-10-05_w2cap` with
  `--extra "--max-num-seqs 64"`, repeat at 32 (`lab/runs/2026-10-05_memwatch_cap64.csv`), then
  probe R = 4, 8, 12, 16, 20, 24 (`results/lab/2026-10-05_probe_cap64_r<R>.csv`).
- **Result:** no cap: up to 16 req/s fine (TTFT p50 0.12 s, TPOT p50 42.8 ms); at 32 req/s each
  engine took ~130–220 requests at once, GPU memory 13.4 → 16.1 GB (full) within ~15 s and
  generation fell to 0–20 tok/s per worker, no error logged; first time it ran ~10 min before
  Claude stopped it (`workers.py stop`), second time 919/919 requests timed out. Also a
  `loadgen.py` bug: a 60 s read timeout was treated as a crash and resent, adding load; now
  status `timeout`, no resend. With cap 64 at 32 req/s: memory ≤ 13,288 MiB, 1,000–1,400
  tok/s per worker, 919/919 ok, mean TTFT 9.8 s (queueing). Probe with cap (TTFT p50 / p99, TPOT p50, out tok/s):
  4: 0.096/0.397 s, 31.5 ms, 421 · 8: 0.096/0.312, 34.0, 807 · 12: 0.104/0.503, 35.4, 1188 ·
  16: 0.117/0.265, 40.9, 1620 · 20: 0.132/1.360, 45.1, 1993 · 24: 0.995/4.456, 45.2, 2289.
  Capacity ≈ 20–24 req/s. Single 30 s runs, for choosing load levels only.
  Cause of the memory growth not identified `[UNVERIFIED]`: hypothesis = per-step buffers that
  grow with the number of running requests (e.g. the PyTorch sampler) beyond vLLM's reservation.
- **Decision/Change:** `--max-num-seqs 64` for all lab runs; load levels 5 / 10 / 16 req/s.
  `docs/DECISIONS.md` D-09.
- **Files changed:** `lab/loadgen.py`, `docs/DECISIONS.md`

### 2026-10-05 18:46 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** PLAN item Tue 6 Oct, done on 5 Oct evening: normal latency (no failures) of 2 vLLM
  workers sharing GPU 0, at 3 load levels × 3 seeds × 60 s of Poisson arrivals.
- **Command(s):** workers: `python lab/workers.py launch --launch 2026-10-05_w2cap --gpus 0,0 --gpu-mem 0.4 --stagger --model Qwen/Qwen2.5-1.5B-Instruct --extra "--max-num-seqs 64" --timeout 600`
  runs: `lab/batch_normal_2026-10-05.sh` = for rate in 5 10 16, seed in 1 2 3:
  `python lab/loadgen.py --launch 2026-10-05_w2cap --run-id 2026-10-05_normal_r<rate>_s<seed> --rate <rate> --duration 60 --seed <seed> --sharegpt data/ShareGPT_V3_unfiltered_cleaned_split.json`
  analysis: `python lab/analyze_lab.py results/lab/2026-10-05_normal_r<rate>_s{1,2,3}.csv --tag 2026-10-05_normal_r<rate> --fig-dir lab/runs`
  **Code:** commit `225e925` + uncommitted changes (the `git` field in the meta.json files says
  225e925, which is not the exact code). Exact diff of `lab/` saved as
  `results/lab/2026-10-05_code_vs_225e925.diff`. Versions: Python 3.12.15, vLLM 0.31.0,
  torch 2.13.0+cu130, httpx (in meta.json), driver 596.71 / CUDA 13.2, RTX A4000 16 GB.
  Fixed settings: 128 output tokens (`ignore_eos`), temperature 0, prompts = ShareGPT first
  human turn cut to 4000 chars, warm-up 5 s excluded.
- **Result:** 5,559 / 5,559 requests ok, 0 timeouts; load generator lag ≤ 0.009 s (it kept up).
  Mean over 3 seeds ± 95 % CI (t-distribution, n = 3):

  | load | TTFT p50 | TTFT p99 | TPOT p50 | output tok/s |
  |---|---|---|---|---|
  | 5 req/s | 0.095 ± 0.002 s | 0.285 ± 0.097 s | 32.6 ± 1.0 ms | 594 ± 12 |
  | 10 req/s | 0.110 ± 0.002 s | 0.324 ± 0.029 s | 38.8 ± 1.1 ms | 1212 ± 109 |
  | 16 req/s | 0.210 ± 0.134 s | 1.579 ± 0.966 s | 55.8 ± 1.4 ms | 1899 ± 159 |

  Files: `results/lab/2026-10-05_normal_r{5,10,16}_s{1,2,3}.{csv,meta.json}` and
  `..._normal_r{5,10,16}_summary.csv`.
  Notes, as found: (1) 16 req/s is closer to saturation than the 30 s probe suggested (probe at
  16: TTFT p50 0.117 s, TPOT 40.9 ms; here 0.21 s, 55.8 ms; seed 3 worst) → treat 16 as "heavy".
  (2) `out_tok_per_s` counts until the last request finishes, so it reads ~7 % below the
  offered rate × 128 even when not saturated (5 req/s: 594 vs 640 offered).
  (3) Both workers share one GPU: these numbers are for 2 workers competing for it.
  Also moved the GPU-memory logs of the overload test to
  `results/lab/2026-10-05_memwatch_{default,cap64}_r32.csv` (evidence for D-09).
- **Files changed:** `LOG.md`, `PLAN.md` (§0 progress note), `lab/README.md` (quick start for
  the lab PC, day-1 notes), `.gitignore` (`lab/runs/*.png`), new `lab/batch_normal_2026-10-05.sh`.
- **Next:** Wed 7 Oct: failure test at 10 req/s (and maybe 5), kill worker 1 at 60 s, restart
  after 5 s, 180 s runs, 3–5 repeats (`lab/README.md` quick start). GPU at end: 0 MiB, no process of ours.

### 2026-10-05 19:02 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** PLAN 7 Oct (failure test), step 1–2: new `lab/batch_kill.sh` (per seed: fresh
  workers with D-09 settings → one loadgen run killing worker 1 → stop) and one smoke run.
  Devansh committed `d8d29ed` before; Python code unchanged since.
- **Command(s):** `TAG=2026-10-05_smoke lab/batch_kill.sh 10 60 20 99`;
  `python lab/analyze_lab.py results/lab/2026-10-05_smoke_kill_w1_r10_s99.csv --tag 2026-10-05_smoke_kill_w1_r10 --fig-dir lab/runs`
- **Result (single smoke run, not a result for slides):** 618/618 ok; 22 requests interrupted
  and resent, stall mean 0.25 s, max 0.34 s; detect 0.027 s; reload 34.0 s. **Surprise:** TTFT
  of requests sent in the 30 s after the kill was LOWER than before (mean 0.058 s vs 0.127 s),
  and token gaps shrank too (timeline `lab/runs/2026-10-05_smoke_kill_w1_r10_timeline.png`).
  Reason: the two workers share one GPU; after the kill the survivor has the whole GPU and
  can serve 10 req/s alone faster than two workers sharing it. So at 10 req/s on 1 GPU the
  crash hurts only the interrupted requests, not everyone (unlike LUMEN §3.1's simulated
  4-worker cluster). This is the shared-GPU caveat, stronger than expected.
- **Decision/Change:** (Devansh) failure baseline at **10 req/s × 5 seeds and 16 req/s × 3
  seeds** (16 replaces the optional 5 req/s level), to show both a mild case and a case where
  the survivor is overloaded. Fresh workers per run; prefix caching left on (vLLM default).
- **Files changed:** new `lab/batch_kill.sh`, `LOG.md`
- **Next:** main batch running: `TAG=2026-10-05 lab/batch_kill.sh 10 180 60 1 2 3 4 5 && TAG=2026-10-05 lab/batch_kill.sh 16 180 60 1 2 3`.
  Cosmetic, for Sat 10 Oct figures: minor tick labels on the log y-axis overlap (0.08/0.09).

### 2026-10-05 19:37 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** PLAN 7 Oct + 8 Oct (failure baseline, repeated): restart-from-scratch baseline with
  2 workers sharing GPU 0. Per run: fresh workers (D-09 settings), 180 s Poisson load, SIGKILL
  worker 1 at 60 s, its requests resent to worker 0 as prompt + text so far, restart worker 1
  5 s later. 10 req/s × seeds 1–5 and 16 req/s × seeds 1–3.
- **Command(s):** `TAG=2026-10-05 lab/batch_kill.sh 10 180 60 1 2 3 4 5 && TAG=2026-10-05 lab/batch_kill.sh 16 180 60 1 2 3`
  (19:02–19:36); `python lab/analyze_lab.py results/lab/2026-10-05_kill_w1_r10_s{1..5}.csv --tag 2026-10-05_kill_w1_r10`
  and the same for r16 with s{1,2,3}. Runs at commit `d8d29ed` (meta.json `git` is correct);
  `analyze_lab.py` has one uncommitted addition (the "recovered" window, below). Versions as in
  the 18:46 entry.
- **Result:** all 17,598 requests ok (0 timeouts); load-generator lag ≤ 0.021 s. Mean ± 95 % CI
  (t-distribution; n = 5 at 10 req/s, n = 3 at 16 req/s):

  | | 10 req/s | 16 req/s |
  |---|---|---|
  | requests interrupted by the kill | 29.6 ± 10.0 | 53.7 ± 29.9 |
  | stall of an interrupted request, mean | 0.38 ± 0.15 s | 0.96 ± 0.78 s |
  | stall, worst request in the run | 0.69 ± 0.44 s | 1.85 ± 0.89 s |
  | crash detected after (`detect_s`) | 0.029 ± 0.003 s | 0.031 ± 0.006 s |
  | reload of the killed worker | 31.5 ± 0.4 s | 30.9 ± 0.7 s |
  | TTFT mean: before kill / 30 s after kill / after worker back | 0.129 / 0.068 / 0.132 s | 0.304 / 0.216 / 0.516 s |
  | TTFT p99: before / after / recovered | 0.343 / 0.466 / 0.343 s | 1.50 / 1.84 / 2.11 s |

  Files: `results/lab/2026-10-05_kill_w1_r{10,16}_s*.{csv,meta.json}`,
  `results/lab/2026-10-05_kill_w1_r{10,16}_summary.csv`; figures (run s1 of each):
  `figures/2026-10-05_kill_w1_r{10,16}_timeline.png`.
  **What it shows, as found:**
  (1) The visible cost of a crash is the stall of the interrupted requests (they recompute
  their KV cache on the survivor): ~0.4 s at 10 req/s, ~1 s at 16 req/s, worst ~0.7 / ~1.9 s.
  (2) The other requests do NOT slow down while one worker is down: mean TTFT drops (0.129 →
  0.068 s at 10 req/s), because the survivor gets the whole shared GPU. vLLM stats: one worker
  alone produced 2,000–2,500 tok/s, two sharing the GPU ~2,100 tok/s in total. Only the tail
  rises right after the kill (p99 0.34 → 0.47 s at 10 req/s). This is the 1-GPU caveat; on
  separate GPUs the survivor would not gain capacity, so LUMEN's cluster-wide slowdown (§3.1,
  simulated) cannot be reproduced on this setup.
  (3) At 10 req/s the system recovers fully once the worker is back (TTFT 0.132 vs 0.129 s).
  At 16 req/s TTFT after recovery was higher than before in 2 of 3 runs (s1 0.72 vs 0.22 s,
  s2 0.50 vs 0.28 s, s3 0.33 vs 0.42 s): **not established** with n = 3 (CIs overlap). In s1 both
  workers sat at the 64-request cap with 5–17 waiting after recovery; possible cause: the
  restarted worker's prefix cache is empty `[UNVERIFIED]`.
  (4) Reload (~31 s) is long compared with the stalls: without the restart, the cluster runs
  on one worker for half a minute.
- **Files changed:** `lab/analyze_lab.py` (new metrics `ttft_recovered_mean/p99`: requests sent
  after the router's `worker_back` event), new `lab/batch_kill.sh`, `LOG.md`.
- **Next:** for 12 Oct: these numbers + figures on slides 13–14 (Sat 10 Oct), with the shared-GPU
  caveat. Possible extra runs: more seeds at 16 req/s to settle (3); restore-vs-recompute
  (PLAN Fri 9 Oct). GPU at end: 0 MiB, no process of ours.

### 2026-10-05 20:02 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** PLAN Fri 9 Oct (restore vs recompute), done on 5 Oct evening. New
  `lab/restore_vs_recompute.py` and `lab/batch_rvr.sh`. vLLM 0.31.0 native KV offloading
  (`--kv-offloading-size 4`, OffloadingConnector, 4.29 GB CPU buffer in /dev/shm) +
  `VLLM_SERVER_DEV_MODE=1` for `POST /reset_prefix_cache` (empties the GPU cache only). Manual
  check (2048 random tokens, Qwen2.5-1.5B): /metrics confirmed 2048/2048 tokens served from the
  CPU copy after the GPU reset.
- **Result / issue:** first 3-seed run (`results/lab/2026-10-05_rvr_1.5b_s{1,2,3}.*`) had noisy,
  two-level TTFTs for short prompts (512 tokens: ~30 or ~105 ms even for GPU hits). Diagnosed
  on a fresh worker: not a start-up effect, not caused by /metrics reads; caused by **idle
  pauses**: 512-token TTFT median 55–56 ms back-to-back vs 97–101 ms with 0.7 s pauses (30
  requests each, twice); the GPU drops to 240 MHz / P8 after 3 s idle (`nvidia-smi`). The
  script slept 0.3 s before each measurement. Fix: poll the counters every 10 ms instead of
  sleeping; retry the cache reset every 20 ms. **The `rvr_1.5b` files are superseded by
  `rvr2_1.5b` (kept, not deleted).** Also: during seed 1 of that first run, the 3B model was
  downloading in the background (Claude's mistake; it did not explain the noise, seen also in s2).
- **Files changed:** new `lab/restore_vs_recompute.py`, new `lab/batch_rvr.sh`

### 2026-10-05 20:20 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** Restore-from-CPU vs recompute of a lost KV cache, 3 models × 6 prompt lengths ×
  10 random-token prompts × 3 seeds (fresh worker per seed), one request at a time on an idle
  worker (1 worker, `--gpu-mem 0.8`), TTFT with max_tokens = 1. Per prompt: recompute (first
  time) → gpu_hit (again) → reset GPU cache → cpu_restore. Every request checked with
  /metrics: 1,620/1,620 served from the expected place.
- **Command(s):** `lab/batch_rvr.sh Qwen/Qwen2.5-1.5B-Instruct 2026-10-05_rvr2_1.5b 1 2 3 && lab/batch_rvr.sh Qwen/Qwen2.5-0.5B-Instruct 2026-10-05_rvr2_0.5b 1 2 3 && lab/batch_rvr.sh Qwen/Qwen2.5-3B-Instruct 2026-10-05_rvr2_3b 1 2 3`
  (20:03–20:18); `python lab/restore_vs_recompute.py summary results/lab/2026-10-05_rvr2_<m>_s{1,2,3}.csv --tag 2026-10-05_rvr2_<m>`.
  Code: commit `dab1151` + the two new, uncommitted files above (`restore_vs_recompute.py`
  sha256 prefix `5c030dd01f4e2caa`). Versions as in the 18:46 entry.
- **Result:** per run the median over 10 prompts; table = mean ± 95 % CI over 3 runs (t, n = 3);
  speedup = recompute / cpu_restore. Files `results/lab/2026-10-05_rvr2_{0.5b,1.5b,3b}_summary.csv`.

  | prompt tokens | 0.5B recompute → restore (speedup) | 1.5B | 3B |
  |---|---|---|---|
  | 512 | 38 → 19 ms (2.0 ± 0.7×) | 59 → 26 ms (2.2 ± 0.4×) | 100 → 34 ms (2.9 ± 0.4×) |
  | 1,024 | 69 → 22 ms (3.2 ± 0.9×) | 109 → 28 ms (3.9 ± 0.7×) | 197 → 36 ms (5.4 ± 0.2×) |
  | 2,048 | 124 → 24 ms (5.1 ± 1.1×) | 209 → 31 ms (6.7 ± 1.2×) | 367 → 42 ms (8.8 ± 0.6×) |
  | 4,096 | 222 → 27 ms (8.1 ± 1.6×) | 413 → 39 ms (10.5 ± 1.3×) | 769 → 52 ms (14.9 ± 1.1×) |
  | 8,192 | 473 → 37 ms (12.7 ± 1.8×) | 893 → 57 ms (15.8 ± 1.2×) | 1605 → 75 ms (21.4 ± 0.5×) |
  | 16,384 | 1111 → 59 ms (18.8 ± 4.1×) | 2179 → 95 ms (22.9 ± 0.3×) | 3619 → 114 ms (31.8 ± 1.5×) |

  GPU-hit reference (KV already on GPU): 17–30 ms (0.5B), 24–37 ms (1.5B), 32–46 ms (3B); this
  ~20–30 ms floor is HTTP + scheduling + one decode step, included in every condition.
  **Findings:** restore beats recompute at every length; the gap grows with prompt length
  (recompute ∝ length, restore close to the floor) and with model size (recompute grows with
  model compute, restore with KV size: 12 / 28 / 36 KB per token for 0.5B / 1.5B / 3B, from the
  model config files: 2 × layers × KV heads × head dim × 2 bytes).
  **Limits:** restore is from the same machine's CPU RAM over PCIe, without pinned memory (WSL),
  so slower than on a native Linux server; idle server, one request at a time; vLLM's prefix-
  cache offloading stands in for "restore from backup" (same CPU → GPU block copy, not our system).
  **Estimate, not measured:** a backup on another machine adds the network copy; at LUMEN's
  10 Gbps (§6.1) a 16k-token 1.5B KV (470 MB) would take ~0.38 s, so restore ≈ 0.47 s vs
  2.18 s recompute (~4.6×). `[ESTIMATE: bandwidth-only, ignores protocol overhead]`
- **Files changed:** `LOG.md`, `PLAN.md` (§0 progress), `lab/README.md` (new scripts)
- **Next:** Sat 10 Oct: figures (TTFT vs length per model, log axes; crash timelines) and
  slides 13–14. End of session: GPU 0 MiB, no process of ours.

### 2026-10-05 21:30 | machine: laptop | by: Claude | type: CORRECTION
- **What:** Before building slides, recomputed the headline lab numbers from the raw
  CSVs on the laptop (after Devansh's pull, repo at `ac76831`). Kill runs, reload times,
  stalls and all restore-vs-recompute speedups match the lab entries exactly; 0 of 1,620
  restore requests not served from the expected place.
- **Correction (to the 19:37 entry):** the failure-baseline runs contain **17,631**
  requests (9,016 at 10 req/s + 8,615 at 16 req/s), not 17,598 as written there. All ok.

### 2026-10-05 21:45 | machine: laptop | by: Claude | type: CODE
- **What:** Figures and a 20-slide deck for the meeting with Dr. Somani (6 Oct) and the
  12 Oct review.
  (1) New `lab/plot_rvr.py` → `figures/2026-10-05_rvr2_restore_vs_recompute.png` (left: 1.5B
  TTFT of recompute / restore / GPU hit vs prompt length; right: speedup per model).
  (2) Axis labels: `lab/analyze_lab.py` and `sim/plot_placement.py` now label log axes only at
  1-2-5 steps as plain numbers (minor labels overlapped on slides). Regenerated
  `figures/2026-10-05_kill_w1_r{10,16}_timeline.png` and `figures/fig4_*` from the same data;
  the kill summary CSVs were rewritten byte-identical (checked with `cmp`).
  (3) Deck `slides/2026-10-06_progress_meeting.{html,pdf}` (Chrome headless print), every
  number taken from `results/` summaries, the LOG, or the LUMEN PDF; the network figure is
  labelled as an estimate.
- **Command(s):** `python lab/analyze_lab.py results/lab/2026-10-05_kill_w1_r10_s{1..5}.csv --tag 2026-10-05_kill_w1_r10 --fig-dir figures`
  (same for r16 s1–3); `python sim/plot_placement.py --csv results/sim/2026-10-05_placement_sweep.csv`;
  `python lab/plot_rvr.py`
- **Files changed:** `lab/plot_rvr.py` (new), `lab/analyze_lab.py`, `sim/plot_placement.py`,
  `figures/` (3 regenerated, 1 new), `slides/2026-10-06_progress_meeting.{html,pdf}` (new), `LOG.md`
- **Next:** meeting 6 Oct; note his feedback in `docs/meetings/`.

### 2026-10-12 09:30 | machine: laptop | by: Claude | type: CODE
- **What:** Built the 30-slide mid-semester review deck (12 Oct) as an editable PowerPoint
  + PDF, after the 10 Oct meeting where Dr. Somani asked for 2–3 papers explained in
  depth (architecture, idea, results), a related-work table, where the KV cache is
  stored, and whether cross-machine placement was done before. Team is now three:
  Devansh Pandey (2310110461), Anamika Pal (231011007 as given; 9 digits, to be
  checked), Abhinav Bachchas (2310110383). `docs/PROJECT_CONTEXT.md` still says
  "working alone" and is now out of date.
- **Command(s):** `python -m pip install --user python-pptx` (1.0.2, approved by Devansh);
  `python slides/build_midsem_deck.py`; PDF + slide PNGs exported with PowerPoint (COM).
- **Result:** `slides/CSD493_MidSem_12Oct.pptx` / `.pdf`. Style chosen by Devansh from 5
  samples (`slides/_style_samples/`, temporary): sentence headlines (assertion–evidence)
  + paper "cards". Paper facts verified against the arXiv PDFs (text search) on 12 Oct:
  DéjàVu (2403.01876: 1.4–106×, 1.89×, 1.91×→1.24× with OPT-66B/4 stages/step 1200,
  ≤2%, 95×, 1.88×/2×, ring (x−1)%N, (x,j,t), heartbeats), GhostServe (2605.00831, MLSys
  2026: 2.7×/2.1×/1.2× from the abstract, Fig. 2 75%/73%, <5 s vs ~2 min, "open
  question" quote in §8), KevlarFlow (2601.22438: KV replicated to other nodes' GPU
  memory, 10 min → 30 s MTTR), survey (2607.02574: "no surveyed system provides a
  documented, recoverable KV-state contract across node or store failure"), vLLM
  (block table, default block 16, 20.4–38.2%), DistServe; vLLM docs "NIXL KV cache
  lease" (prefill holds KV until decode reads it; default lease 30 s, earlier 480 s
  timeout). **Dropped as unverified** (from another chat): GhostServe "8 data + 2
  parity = 25%" and KevlarFlow "one GPU per node". Corrections to that chat:
  GhostServe's "single-failure" remark is about XOR coding in general, not GhostServe.
- **Files changed:** `slides/build_midsem_deck.py` (new), `slides/CSD493_MidSem_12Oct.{pptx,pdf}` (new),
  `slides/_style_samples/` (temporary, do not commit), `LOG.md`
- **Next:** Devansh edits slide 29 (questions); team rehearses; delete `_style_samples`.

### 2026-10-12 09:50 | machine: laptop | by: Claude | type: CORRECTION
- **What:** Deck edits requested by Devansh. Corrects the 09:30 entry: Anamika Pal's roll
  number is **2310110037**. Removed presenter names/slide ranges under the flow on slide 2
  and "Presenter: …" from every footer; slide 29 keeps only the GPU and focus questions
  (title and venue will be asked in person).
- **Command(s):** `python slides/build_midsem_deck.py`; PDF re-exported with PowerPoint.
- **Files changed:** `slides/build_midsem_deck.py`, `slides/CSD493_MidSem_12Oct.{pptx,pdf}`, `LOG.md`

### 2026-10-12 10:05 | machine: laptop | by: Claude | type: NOTE
- **What:** Presentation prep for the team (git-ignored, not part of the project record):
  `prep/MIDSEM_SCRIPT.md` (slide-by-slide script for Devansh / Anamika / Abhinav, split
  D 1–2, 17–27, 29–30; A 3–6, 13–16; B 7–12, 28) and `prep/MIDSEM_STUDY_QA.md` (concepts,
  the three papers in depth, our work, 70 cross-questions with answers). Facts only from
  the verified paper texts, vLLM docs and `results/`. `.gitignore`: added `prep/` and
  `slides/_style_samples/`.
- **Files changed:** `.gitignore`, `LOG.md` (prep files are ignored)

### 2026-10-12 10:25 | machine: laptop | by: Claude | type: CODE
- **What:** Aligned the deck with sir's written guidelines (problem statement, motivation,
  related work with ≥3 papers, proposed idea with preliminary results). Added slide 3
  "Problem statement" (statement, three questions, same-machine diagram, scope); section
  labels from sir's wording above the headlines (MOTIVATION, BACKGROUND, RELATED WORK,
  PROPOSED IDEA, PRELIMINARY RESULTS, PLAN); motivation slide now says why we chose the
  project. Deck is 31 slides; numbering is automatic. Updated the git-ignored
  `prep/MIDSEM_SCRIPT.md` (new slide 3, renumbered, timings) and
  `prep/MIDSEM_STUDY_QA.md` (new section 0: problem statement and motivation questions).
- **Command(s):** `python slides/build_midsem_deck.py`; PDF re-exported with PowerPoint.
- **Files changed:** `slides/build_midsem_deck.py`, `slides/CSD493_MidSem_12Oct.{pptx,pdf}`, `LOG.md`

### 2026-10-12 19:00 | machine: laptop | by: Claude | type: NOTE
- **What:** Handoff `docs/HANDOFF_2026-10-12.md` step 1: DistServe (proposed new base
  paper, replacing LUMEN after the 12 Oct review) studied in depth from the arXiv v3 text;
  new `docs/DISTSERVE_NOTES.md` (architecture, placement algorithms, every setup choice
  with whether the paper justifies it, exact headline numbers, limitations with sections).
- **Result:** Verified: venue OSDI 2024 (arXiv comment + USENIX page); code public
  (github.com/LLMServe/DistServe, Apache-2.0, 841 stars, last push 2025-04-06). Abstract:
  7.4× more requests or 12.6× tighter SLO, >90% within SLO; 2.0–4.6× vs vLLM, 1.6–7.4×
  vs DeepSpeed-MII; KV transfer <0.1% of latency. Fault tolerance: §4.3 "Preemption and
  fault tolerance" quote verified word for word ("We leave both as future work"). §7 says
  DistServe "struggles or even fails" with a single or few GPUs (relevant to our 1-GPU lab).
  Our observation: Algorithm 2 (used in most experiments) puts prefill and decode segments
  of a stage on the same node, so the prefill-side copy would not survive a node crash.
- **Conflicts noticed in the handoff (repo is correct):** lab WSL2 + vLLM already work
  (since 5 Oct); team is three people (Abhinav too); D-08/D-09 already exist in
  DECISIONS.md, so the base-paper decision must be **D-10**.
- **Files changed:** `docs/DISTSERVE_NOTES.md` (new), `LOG.md`
- **Next:** handoff step 2 (ATC '26, ASPLOS '26, SOSP '25 abstracts, citation counts).

### 2026-10-12 20:00 | machine: laptop | by: Claude | type: NOTE
- **What:** Handoff step 2: venue and citation checks for the gap "fault tolerance for
  P/D-disaggregated serving across machines". Recorded in new `docs/GAP_CHECK.md`.
- **Command(s):** curl of official pages (OSDI '26 usenix.org; ATC '26, SOSP '25, SOSP '26
  sigops.org; ASPLOS '26 asplos-conference.org), keyword filter on titles, abstracts for
  borderline OSDI '26 papers; Semantic Scholar batch API for citations.
- **Result:** No peer-reviewed work found that solves it. OSDI '26 checked to abstract level
  for 3 borderline papers (EcoServe, pipeline-parallel serving, OpenTela = control-plane FT
  only); ATC '26 (hosted on sigops.org; usenix.org/atc26 is 404), SOSP '25, ASPLOS '26 at
  title level. SOSP '26 page lists SOSP '24 papers → treated as a placeholder, not counted.
  Citations: DistServe 1,075; DéjàVu 85; LUMEN 1, GhostServe 2, FailSafe 3, KevlarFlow 5.
  New lead: PhoenixOS (SOSP '25, GPU checkpoint/restore) to read.
- **Files changed:** `docs/GAP_CHECK.md` (new), `LOG.md`
- **Next:** handoff step 3, draft the email to Dr. Somani proposing DistServe as base paper.

### 2026-10-12 21:00 | machine: laptop | by: Claude | type: NOTE
- **What:** Read and judged (handoff rule §4) the adjacent-area papers: MoE EP serving
  fault tolerance (EEP 2605.10670, TARRAGON 2601.01310, ReviveMoE 2602.21140) and verifiable
  decentralized inference (VeriLLM 2509.24257, DeepProve ePrint 2026/1112). Added to
  `docs/GAP_CHECK.md`.
- **Result:** All three MoE papers are arXiv preprints (strong groups; ReviveMoE in Huawei
  production), none keeps a prefill-side KV copy for decode failures → our gap holds, but
  the area is very active; EEP (P/D deployment, Tsinghua/ByteDance/Alibaba) is the closest
  competitor. TARRAGON §2.2: decode failures dominate recovery cost (motivation). DeepProve
  = CCS 2026 (crypto, not DS); VeriLLM = preprint, one model. Neither suits a new base.
- **Files changed:** `docs/GAP_CHECK.md`, `LOG.md`

### 2026-10-12 21:30 | machine: laptop | by: Claude | type: SETUP
- **What:** Reviewed `.gitignore` (nothing in the repo was wrongly tracked; no files >2 MB).
  Added rules for files that will appear: all of `lab/runs/*` (except `.gitkeep`), WSL
  `*Zone.Identifier` side files, Claude chat exports at repo root (`/*.txt`, with an exception
  for `requirements*.txt`) and `CLAUDE.local.md`, credentials (`*.key`, `.git-credentials`,
  `.netrc`, `.huggingface/`), Python tool caches, temp/lock files. Verified with
  `git ls-files -ci --exclude-standard` (empty) and `git check-ignore` tests.
- **Files changed:** `.gitignore`, `LOG.md`

### 2026-10-12 20:15 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: SETUP
- **What:** Read-only discovery of the hardware allotted to Devansh, for P/D-disaggregated fault
  tolerance (base paper DistServe, OSDI '24), plus tiny GPU micro-benchmarks. Read CLAUDE.md,
  PLAN.md, last LOG entries, `docs/HANDOFF_2026-10-12.md`, `docs/DISTSERVE_NOTES.md` first (after
  Devansh's `git pull` to `3b78e0f`). New reusable tools for when more PCs are allotted.
  Nothing installed, no sudo, no network scans, firewall untouched; GPU empty (0 MiB, no processes)
  before every test.
- **Command(s):** `hostname`, `uname -a`, `/etc/os-release`, `ip -4 addr`, `wsl.exe --version`,
  `wslinfo --networking-mode`; `nvidia-smi` (+ `--query-gpu=...pcie.link.*`, `--query-compute-apps`,
  `topo -m`, `nvlink --status`); `lscpu`, `free -h`, `df -h ~ /mnt/c`; PowerShell (`powershell.exe`):
  `Get-CimInstance Win32_{ComputerSystem,OperatingSystem,Processor,VideoController}`, `Get-NetIPAddress`,
  `Get-NetAdapter`, `Get-NetAdapterRdma`, `Get-NetAdapterAdvancedProperty`, `py -0p`;
  vLLM source read (`kv_connector/factory.py`, `config/kv_transfer.py`, `nixl/base_scheduler.py`);
  final record: `bash lab/hw_probe.sh` (5 copy-benchmark runs, each in a fresh process).
- **Result:** (all in `docs/LAB_HARDWARE.md`; raw: `results/lab/hw_CSELAB11-36_2026-10-12.{json,txt}`)
  - Dell **Precision 3660** (corrects "3680" in the 2026-10-05 15:10 entry, which came from a photo),
    Windows 11 Enterprise 10.0.26200, Ubuntu 26.04.1 in WSL 3.0.1.0 (kernel 6.18.40.1), WSL networking
    **NAT** (WSL IP 172.29.217.0/20; Windows 10.58.0.53/22).
  - **1 × RTX A4000 16,376 MiB, PCIe Gen4 ×16, no NVLink, no other users' processes**; only other
    graphics = Intel UHD 770. All visible GPUs are in this one PC.
  - i9-12900K 16 cores / 24 threads; RAM 31.7 GB (WSL sees 15.5 GB + 4 GB swap); disk ~1 TB free in
    WSL, C: 133–137 GB free (86 % used).
  - **Network: Intel I219-LM, 1 Gbps**, MTU 1514; no RDMA; no `/dev/infiniband` (the 10 Gbps adapter
    is the virtual WSL switch).
  - Copies, 1 GiB, mean ± 95 % CI over 5 fresh processes: pageable H2D 12.9 ± 0.3, D2H 12.2 ± 0.7;
    **pinned H2D 22.3 ± 0.8, D2H 22.2 ± 1.4 GB/s**. Pinned memory works in torch on WSL (vLLM still
    disables it on WSL). Exploratory runs before the probe (scratchpad script, not saved) varied more
    between processes: pageable 8.7–12.4, pinned 15.4–26.1 GB/s → reported only as a caveat.
  - vLLM 0.31.0: connectors Nixl(+Pull/Push), Mooncake(+Store), LMCache(+MP), Offloading,
    SimpleCPUOffload, FlexKV, HF3FS, MoRIIO, HiSparse, Multi, Example, DecodeBench. **NIXL, UCX, LMCache,
    Mooncake, Ray not installed.** NCCL 2.29.7. `kv_load_failure_policy` fail (default) | recompute;
    NIXL `kv_lease_duration` default 30 s.
  - Implication (calculation from the numbers above): 16K-token Qwen2.5-1.5B KV = 469.8 MB → ~21 ms
    CPU→GPU pinned in this PC vs **~3.76 s over 1 Gbps** (line rate) vs 2.18 s recompute (5 Oct) →
    on this lab network a cross-PC KV copy is slower than recompute (break-even ≈ 1.3–1.7 Gbps for
    0.5B–3B). Cross-PC tests also need WSL port forwarding or mirrored networking.
  - Windows has Python 3.13 / 3.11 via `py` (Microsoft Store builds) → `net_bench.py` can run there.
- **Files changed:** new `docs/LAB_HARDWARE.md`, `lab/hw_probe.sh`, `lab/hw_probe.py`, `lab/net_bench.py`,
  `results/lab/hw_CSELAB11-36_2026-10-12.{json,txt}`; `docs/OPEN_QUESTIONS.md`; `LOG.md`.
  Two earlier probe outputs written by Claude during this task (first had a field-parsing bug, second
  had a single benchmark run) were deleted and replaced by the final run. `net_bench.py` tested only on
  loopback (127.0.0.1; RTT 0.026 ms; loopback speeds are not a network result, not saved).
- **Next:** Devansh asks Kalu sir the questions in `docs/LAB_HARDWARE.md` §8.4; decide whether to
  install NIXL for a same-PC prefill/decode test; when a 2nd PC is allotted: `hw_probe.sh` on it and
  `net_bench.py` between the PCs.

### 2026-10-12 13:00 | machine: laptop | by: Devansh | type: MEETING
*(Back-filled on 2026-10-20 from `docs/HANDOFF_2026-10-20.md`.)*
- **What:** Mid-review with the advisor. Criticised: weak basics; LUMEN (unreviewed arXiv preprint,
  unjustified 8-GPU setup). A PhD student (Srajal Tiwari) agreed LUMEN should be replaced. Asked
  fundamentals: K/V/token, replicas, why 16K tokens, why multiple servers, P/D split vs colocated,
  heterogeneous GPUs, slow server (list in the handoff §2).
- **Decision/Change:** change the base paper (recorded as D-10, not D-08, since D-08/D-09 exist).
- **Next:** DistServe deep prep; verify remaining venue lists.

### 2026-10-12 14:30 | machine: claude.ai chat | by: Claude | type: CORRECTION
*(Back-filled on 2026-10-20 from `docs/HANDOFF_2026-10-20.md`; overlaps the 20:00 and 21:00 entries.)*
- **What:** Venue/gap verification in a claude.ai chat: DistServe OSDI '24 §4.3 leaves FT as future
  work; GhostServe & RaidServe (MLSys '26 orals) single-node only; Mooncake FAST '25 no node-level
  FT; vLLM/llm-d: `fail` or `recompute` only.
- **Correction:** FailSafe (arXiv 2511.14116) = **RaidServe (MLSys 2026)**. Corrects slide 6 of the
  10 Oct deck, which cited "FailSafe, MLSys 2026".

### 2026-10-19 16:45 | machine: — | by: Devansh | type: MEETING
*(Recorded on 2026-10-20 from what Devansh told Claude.)*
- **What:** Advisor called Devansh to his office after Devansh's 19 Oct email asking whether the
  CSD438 (Distributed Systems) course-project exemption still stands.
- **Result:** (a) CSD438: exemption withdrawn — Devansh must do the CSD438 course project too.
  (b) Mid-term report (was due 14 Oct, not submitted): submit **before ~21 Oct** (exact date
  [UNVERIFIED]). (c) The new base paper (DistServe) was **not** discussed or approved; the advisor
  is unhappy with performance so far, so the direction has to be proven through work.
- **Decision/Change:** deadline for the mid-term report moved to ~21 Oct (CLAUDE.md §7 updated).
  D-10 marked "not yet approved by the advisor".
- **Next:** mid-term report on DistServe; fundamentals sheet.

### 2026-10-20 00:15 | machine: laptop | by: Claude | type: DECISION
- **What:** Applied the claude.ai handoff to the repo. Saved it as `docs/HANDOFF_2026-10-20.md` with
  the §11 outcomes filled in and a note on where the repo is ahead of it (WSL2 done, 3-member team,
  D-10 not D-08, DistServe code checked, 1 Gbps lab network). Added D-10 (DistServe as base; LUMEN
  → related work) and marked D-05 superseded. Rewrote CLAUDE.md §1 around DistServe and updated
  §7 dates. Back-filled the 12 Oct MEETING and CORRECTION entries above and the 19 Oct MEETING.
- **Files changed:** `docs/HANDOFF_2026-10-20.md` (new), `docs/DECISIONS.md`, `CLAUDE.md`, `LOG.md`
- **Decision/Change:** D-10 (see `docs/DECISIONS.md`). PLAN.md, `docs/RELATED_WORK.md`,
  `docs/LUMEN_NOTES.md` still describe LUMEN as base → to update.
- **Next:** mid-term report (due ~21 Oct) on DistServe — Devansh to confirm.

### 2026-10-20 00:30 | machine: laptop | by: Claude | type: DECISION
- **What:** (1) Web search for a novelty add-on that fits small GPUs (asked by a PhD researcher) and
  for fallbacks. (2) Updated all planning docs for the DistServe direction.
- **Command(s):** web searches + reading abstracts/sections: CacheGen (SIGCOMM '24), Cake (ICML '25),
  HCache (EuroSys '25, §6–7), Concordia, Bounded-State Restoration, SpectrumKV, SplitZip (preprints);
  vLLM disaggregated-serving guide, `example_connector.py` source, PR #12723, issue #60425;
  arXiv abs pages of Mooncake (2407.00079) and FailSafe (2511.14116, no venue in comments).
- **Result:**
  - No work found that compresses fault-tolerance KV backups or uses load + recompute to recover
    from failures in P/D serving (claim as "not found in our search"). Details: `docs/GAP_CHECK.md`
    (check of 20 Oct).
  - HCache rejected: MHA models only (its §7); Qwen's GQA makes hidden states 3× larger than KV.
  - SpectrumKV (preprint) reports Qwen2.5-7B fails with INT4 KV → start with 8-bit.
  - vLLM `ExampleConnector` (safetensors files in `shared_storage_path`, no NIXL) = fallback F1.
  - Estimates only (from measured 469.8 MB, 2.18 s; not measured): 8-bit over 1 Gbps ~1.88 s,
    8-bit + load/recompute ~1.0 s vs 2.18 s recompute.
- **Files changed:** `PLAN.md` (rewritten: state on 20 Oct, levels, decision points P1–P5, fallbacks
  F1–F3, week-by-week to 3 Dec, hardware, team split, risks), `docs/DECISIONS.md` (D-11),
  `docs/GAP_CHECK.md`, `docs/RELATED_WORK.md` (rewritten around DistServe, links added, preprints
  labelled), `docs/OPEN_QUESTIONS.md`, `docs/LUMEN_NOTES.md` (outdated banner), `docs/PROJECT_CONTEXT.md`
  (banner + §9), `README.md`, `CLAUDE.md` §1, `LOG.md`.
- **Decision/Change:** D-11 (compressed backups + load/recompute restore + fault-propagation
  measurement). Old plan levels L1–L3 and decision points D0–D4 replaced by PLAN.md §2–§3.
- **Next:** write the mid-term report (due ~21 Oct) on DistServe.

### 2026-10-20 00:50 | machine: laptop | by: Claude | type: CODE
- **What:** Mid-term report (due ~21 Oct) built in the Blackboard format (`Instructions/Report
  Format_midterm.docx` + sample PDF): front page, declaration for all 3 members, abstract, chapters
  1–8 (Introduction, Related Work, Proposed Approach incl. D-11, Setup, Initial Results, Plan,
  Limitations, Conclusion), 24 IEEE references in order of first citation, page numbers bottom
  centre, equations/figures/tables numbered chapter-wise. File name per Blackboard convention.
  Every results number is read from `results/` by the build script.
- **Command(s):** `python reports/make_report_figures.py`; `PYTHONIOENCODING=utf-8 python
  reports/build_midterm_report.py`; PDF via Word COM (`Documents.Open` → `SaveAs2(...,17)`).
  Laptop, Python 3.13.14, python-docx 1.2.0, matplotlib; repo at `c745d49` + uncommitted changes.
- **Result:** `reports/FTLLMServing_Archit.docx` and `.pdf` (19 pages). New figures (scripted):
  `figures/2026-10-20_design_pd_backup.png` (design diagram) and
  `figures/2026-10-20_network_breakeven.png` (CALCULATED network times from measured 469.8 MB and
  2,179 ms; break-even 1.72 Gbps for 1.5B; 1.45 / 1.34 Gbps for 0.5B / 3B, Table 5.3).
  Venue/author checks done for the references: RaidServe = MLSys 2026 (mlsys.org oral page);
  Mooncake = FAST '25 with title "Mooncake: Trading More Storage for Less Computation …" (usenix.org);
  GhostServe authors + "MLSys 2026" (arXiv comment); KevlarFlow, EEP, TARRAGON, SpectrumKV authors
  (arXiv pages).
- **Corrections (same night, also fixed in docs):** (1) DéjàVu **does** have prompt-token
  disaggregation; its fault tolerance is evaluated only without it (§5.2.3), it keeps no
  prompt-side backup and does not compress replicas — corrects my 00:30 GAP_CHECK row ("no P/D").
  (2) AnchorTP is accepted at **DATE '26** (arXiv comment), not arXiv-only as the handoff said.
- **Files changed:** new `reports/build_midterm_report.py`, `reports/make_report_figures.py`,
  `reports/assets/snu_logo.jpeg` (from the template), `reports/FTLLMServing_Archit.{docx,pdf}`,
  `figures/2026-10-20_*.png`; edited `docs/GAP_CHECK.md`, `docs/RELATED_WORK.md`,
  `docs/HANDOFF_2026-10-20.md`, `LOG.md`.
- **Next:** Devansh + team read the report, sign, and one member submits on Blackboard.

### 2026-10-20 01:46 | machine: laptop | by: Claude | type: CODE
- **What:** (1) Signed submission copy of the mid-term report: the three students' signatures (from
  Devansh's `D:\Documents`, only the 3 signature files were opened) cleaned to transparent PNGs and
  embedded with date 20-10-2026; advisor's signature/date left blank. (2) New 18-slide deck on the
  DistServe base, following the 12 Oct feedback: "what changed" slide, three fundamentals slides
  (K/V/token with example and why 16K; why split P/D and why not; replicas, several servers,
  different GPUs, slow server), DistServe card + setup-justification table, gap in its own words,
  related-work table, idea + D-11 additions, setup-with-reasons table, 3 result slides, plan, refs.
- **Command(s):** `python reports/prepare_signatures.py devansh=... anamika=... abhinav=...`;
  `python reports/build_midterm_report.py --sign --date 20-10-2026`; `python slides/build_midterm_deck.py`;
  PDF export via Word / PowerPoint COM.
- **Result:** `reports/submit/FTLLMServing_Archit.{docx,pdf}` (signed, 19 pages),
  `reports/submit/FTLLMServing_Archit_slides.{pptx,pdf}` (18 slides; same files as
  `slides/CSD493_MidTerm_FTLLMServing.{pptx,pdf}`). All deck numbers read from `results/`.
- **Files changed:** new `reports/prepare_signatures.py`, `slides/build_midterm_deck.py`,
  `slides/CSD493_MidTerm_FTLLMServing.{pptx,pdf}`; `reports/build_midterm_report.py` (`--sign`);
  `.gitignore` (+ `reports/private/`, `reports/submit/`, `Instructions/` — signatures and signed
  copies are personal data, kept out of git); `LOG.md`.
- **Next:** Devansh checks both files and submits (one submission per group).

### 2026-10-20 02:01 | machine: laptop | by: Claude | type: CORRECTION
- **What:** Final proofread of the mid-term report and deck before submission (facts against sources +
  plain academic language like the Blackboard sample report).
- **Corrections (report and/or deck):** (1) DistServe described as "one of the first" P/D systems, not
  "introduced" it (Splitwise is concurrent). (2) The ~190-requests overload happened in the 32 req/s
  load test (D-09), not "after a crash". (3) Restore time does not stay at a fixed 20–30 ms overhead;
  it grows from 26 to 95 ms (1.5B, results file). (4) KevlarFlow no longer described as
  pipeline-parallel (not checked by us). (5) "Neither" → "None" for five systems. (6) Claim that no
  disaggregated system recovers in-flight KV narrowed to "not their goal; DistServe leaves it as future
  work" (Mooncake not read in full). (7) Table 5.1 TTFT row now says "before kill / 30 s after kill /
  after restart". (8) Qwen2.5 reference author added (A. Yang et al.); Llumnix and Qwen IDs verified.
  Language: removed phrases such as "In other words", "Two points matter", "worth having", em-dashes in
  the deck; numbered lists as in the sample. Layout: table rows can no longer split across pages;
  figures 5.1/5.4 placed before their tables.
- **Result:** `reports/submit/FTLLMServing_Archit.{docx,pdf}` (signed, 19 pages),
  `reports/submit/FTLLMServing_Archit_slides.{pptx,pdf}` (18 slides) rebuilt; unsigned copies in
  `reports/` and `slides/`.
- **Files changed:** `reports/build_midterm_report.py`, `slides/build_midterm_deck.py`, generated
  report/deck files, `LOG.md`.

### 2026-11-23 18:30 | machine: laptop | by: Claude | type: NOTE
- **What:** Status check after a gap (no work 28 Oct – 23 Nov; the chat export in Downloads is this
  same laptop conversation, not a lab session). Devansh: report + PPT were sent to the advisor, no
  reply; final-report deadline changed (new date not yet given); lab can be used late. Decided
  approach: Phase 1 = real single-machine prototype on vLLM now, Phase 2 = multi-machine later if the
  advisor arranges hardware. Checked the objection "why not LMCache with a remote store?".
- **Result:** LMCache docs: P/D hand-off is NIXL peer-to-peer; one co-located LMCache server per
  instance (no shared remote store in P/D mode); no decode-crash recovery documented; decode tokens
  not stored; LRU cache without guarantees. Details: `docs/GAP_CHECK.md` (check of 23 Nov). Docs
  only, not run by us.
- **Files changed:** `docs/GAP_CHECK.md`, `LOG.md`
- **Decision/Change:** add "retry through prefill with LMCache" as a baseline; consider LMCache as
  the backup store. PLAN.md not yet updated (needs the new deadline).
- **Next:** advisor conversation on DistServe; start the Phase-1 prototype (NIXL/LMCache install in the lab).

### 2026-11-27 12:36 | machine: laptop | by: Claude | type: CODE
- **What:** Wrote the Phase-1 prototype and all experiment code so the lab only has to run it (D-12):
  `ftserve/` = our vLLM KV connector (`backup_connector.py`, subclass of vLLM 0.31.0's ExampleConnector,
  source read from the GitHub v0.31.0 tag), store naming + lookup (`kvstore.py`), 8-bit backups
  (`kvquant.py`), recovery manager with policies fail/restart/recompute/retry_prefill/backup
  (`pd_client.py`), P/D launcher on one GPU (`pd_launch.py`, uses `lab/workers.py`), experiments E1
  `bench_recovery.py`, E2/E4 `pd_loadgen.py`, E3 `quality.py`, `analyze.py`, `plots.py`, fake P/D
  servers `mock_pd.py`, lab batch script `run_lab.sh` (e0–e4). `sim/recovery_sim.py`: timing model +
  cluster simulation calibrated on `results/lab/2026-10-05_rvr2_*_summary.csv`. Rewrote `PLAN.md`
  (day plan, gates G0–G4, fallbacks F1–F4). New `docs/LAB_PROMPT_PHASE1.md` for the lab Claude.
- **Command(s):** `python -m unittest discover -s tests -t . -v`; `python sim/recovery_sim.py check`;
  smoke runs of `sim/recovery_sim.py model/cluster` (scratchpad output only, not saved to results/).
- **Result:** 15/15 tests pass (laptop, Python 3.13.14, torch 2.13.0+cpu, httpx 0.28.1): store naming
  and lookup, INT8 error bound (relative L2 error 0.5% on Gaussian data, 1.2% with a 40× outlier
  channel), and end-to-end crash runs on the fake servers for all 5 policies (every restored request
  gives exactly the no-crash tokens; backup policy loads the kept 8-bit copy; no backups left). The
  vLLM connector itself is **untested** (needs the lab GPU: step E0). No real numbers produced today.
- **Bugs found by the tests and fixed:** (1) INT8 quantised with the fp32 scale but stored an fp16
  scale → extra error; now quantises with the stored fp16 scale. (2) Split restore looked for a backup
  of exactly L tokens and found none; now finds the longest backup and loads its first L tokens.
- **Files changed:** new `ftserve/*` (13 files), `sim/recovery_sim.py`, `tests/__init__.py`,
  `tests/test_kvstore_kvquant.py`, `tests/test_pd_mock.py`, `docs/LAB_PROMPT_PHASE1.md`; edited
  `lab/workers.py` (per-worker flags + mock script, backward compatible), `PLAN.md`,
  `docs/DECISIONS.md` (D-12), `docs/OPEN_QUESTIONS.md`, `CLAUDE.md` (repo layout), `LOG.md`.
- **Decision/Change:** D-12 (prototype design). Change from D-11: split restore loads the FIRST L
  tokens while computing the rest (vLLM's connector can only load a prefix), not Cake's order.
  PLAN.md rewritten.
- **Next:** Devansh commits + pushes; asks the advisor for the new dates (G0); lab Day 1 = E0.

### 2026-11-27 15:20 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** `docs/LAB_PROMPT_PHASE1.md` "Before anything" checks, connector vs INSTALLED vLLM
  0.31.0, and step **E0** only (smoke test, 0.5B, P + 2 D). Devansh pulled `28553ec` first.
- **Command(s):** `hostname`; `nvidia-smi`; `df -h /dev/shm`; `python -c "import vllm"`;
  `python -m unittest discover -s tests -t . -v`; download of `data/pg1342.txt` (see Issue 1);
  `bash ftserve/run_lab.sh e0` (run with nohup, output `lab/runs/2026-11-27_e0.log`, 15:05–15:08).
  Versions (meta.json): git `28553ec`, Python 3.12.15, vLLM 0.31.0, torch 2.13.0, driver 596.71, RTX A4000.
- **Result:**
  - Checks: CSELAB11-36; GPU free (0 MiB, no processes); `/dev/shm` 7.8 GB free; vLLM 0.31.0;
    **15/15 unit tests OK**.
  - **Connector vs installed vLLM: all assumptions hold** (`example_connector.py` hooks and
    `kv_layer[slot // block_size, :, slot % block_size]` indexing, `_requests_need_load`,
    `scheduled_new_reqs[*].block_ids[0]`, `scheduled_cached_reqs.resumed_req_ids`/`new_block_ids`,
    `NewRequestData.num_computed_tokens`, base `request_finished` / `has_connector_metadata` /
    `requires_piecewise_for_cudagraph`, `is_kv_producer`/`is_kv_consumer` properties,
    `request.kv_transfer_params` ← request body via `sampling_params.extra_args`; serve flags
    `--no-enable-prefix-caching`, `--max-num-batched-tokens`, `--block-size` exist).
    **One difference from the prompt file:** there are no functions `wait_for_kv_layer_from_connector` /
    `maybe_save_kv_layer_to_connector`; the hooks are called by the decorator `@maybe_transfer_kv_layer`
    (`vllm/model_executor/layers/attention/kv_transfer_utils.py`) on `unified_attention_with_output`
    (wait_for_layer_load before, save_kv_layer after each attention layer). Same behaviour → **no code
    change**; only a docstring note added to `ftserve/backup_connector.py` (unit tests re-run: 15/15 OK
    not needed for a comment-only change; not re-run).
  - Launch: P ready 53.1 s, D1 29.0 s, D2 29.0 s; 12,443 MiB in use; vLLM switched to PIECEWISE CUDA
    graphs because of our `requires_piecewise_for_cudagraph`. KV capacity: P 225,872 tokens, D 236,160 each.
  - **Bench (pass):** `results/lab/2026-11-27_e0_bench.csv`, 48 rows, **0 with as_expected = 0**
    (20 layer-by-layer rows included → layer-by-layer loads worked, G3 looks fine on 0.5B).
    Single prompt-pairs, tiny sizes (smoke only, not results): n = 2048, g = 8: recompute 45.98 ms,
    backup_fp16 18.16 ms (2.53×), backup_int8 38.18 ms (1.20×), handoff 25.66 ms, prefill 78.45 ms
    (`..._e0_bench_summary.csv`).
  - **Crash run (pass):** `..._e0_crash.csv`: 38/38 requests ok, **1 interrupted**, stall 0.0728 s,
    detect 0.0306 s, SLO share 1.0, store peak 66.42 MB (`..._e0_crash_summary.csv`).
  - **Quality (FAILS the written pass condition):** `..._e0_quality.csv`, n = 1024, g = 16, 3 prompts,
    0 rows NOT as expected (every restore loaded 1,008 tokens). match_frac (first divergence):
    prompt 0: recompute 0.0208 (0), **backup_fp16 0.4375 (21)**, backup_int8 0.0625 (3);
    prompt 1: all 1.0; prompt 2: recompute 1.0, backup_fp16 1.0, backup_int8 0.0625 (1).
    → backup_fp16 mean 0.81, not ≈ 1.0. **Not yet explained.** Observation: on prompt 0 even the
    recompute control (no backup at all) diverges at the first token, so a numerical near-tie
    (one-pass prefill vs step-by-step decode rounding, greedy argmax flips) is the leading hypothesis
    `[UNVERIFIED]`. Also noted: requests do not override the model's `generation_config.json`
    `repetition_penalty 1.1` (temperature 0 is set). 8-bit error (`..._e0_quality_kverr.csv`, 72 layer
    rows): rel. L2 mean 0.0075, range 0.0058–0.0108.
  - D2's log has an `EngineDeadError` at 15:08:03: it is from our own `down` (SIGTERM → abort), after the
    run finished — not a runtime failure. GPU 0 MiB after `down`; store `/dev/shm/csd493_kv` emptied.
- **Issue 1:** `www.gutenberg.org` returned HTTP 503 "Temporarily Down for Maintenance" (wget exit 8,
  left an empty file). Downloaded the same path from the PGLAF host instead:
  `curl -L --fail -o data/pg1342.txt https://gutenberg.pglaf.org/cache/epub/1342/pg1342.txt`
  (772,386 bytes, UTF-8 "Pride and Prejudice", sha256 `3f6bb9d6…bcaf9d75`; `data/` is git-ignored).
- **Files changed:** `ftserve/backup_connector.py` (docstring only), `LOG.md`;
  new `results/lab/2026-11-27_e0_{bench,quality,crash}*` (csv/json/jsonl, 12 files).
- **Decision/Change:** none. **G1 not passed as written** (quality); bench + crash parts pass.
- **Next:** Devansh decides: diagnose the quality mismatch (e.g. top-2 logprob margin at the first
  divergence, more prompts, `repetition_penalty 1.0`) before E0b/E1.

### 2026-11-27 15:15 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CORRECTION
- **What:** Corrects the entry above headed "2026-11-27 15:20 … type: RESULT": (1) it was written at
  15:10, not 15:20; (2) it said the unit tests were not re-run after the docstring change to
  `ftserve/backup_connector.py`. They have now been re-run: `python -m unittest discover -s tests -t .`
  → **15 tests OK** (43.6 s).
- **Files changed:** `LOG.md`

### 2026-11-27 15:35 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** Diagnosis of the E0 quality mismatch (entry "2026-11-27 15:20 … RESULT"), asked by
  Devansh. (1) Code check: vLLM 0.31.0's V2-runner repetition penalty
  (`vllm/v1/worker/gpu/sample/penalties.py`) applies to tokens in the prompt OR the output, so moving
  the g tokens into the prompt does not change it → not the cause. (2) New `ftserve/diag_quality.py`
  (greedy, top-2 processed logprobs per position) on 0.5B, P + 1 D, conditions ref / ref_again
  (identical path) / recompute / backup_fp16.
- **Command(s):** `python -m ftserve.pd_launch up --launch 2026-11-27_e0diag --gpu 0 --model Qwen/Qwen2.5-0.5B-Instruct --decodes 1 --mem-p 0.30 --mem-d 0.30 --max-len 4352 --quant none --extra "--logprobs-mode processed_logprobs"`;
  `python -m ftserve.diag_quality --launch 2026-11-27_e0diag --run-id 2026-11-27_e0diag --text-file data/pg1342.txt --length 1024 --prompts 10 --max-tokens 64 --g 16`;
  `python -m ftserve.pd_launch down --launch 2026-11-27_e0diag`. Git `28553ec` + uncommitted
  `ftserve/diag_quality.py`; versions as in the E0 entry.
- **Result:** `results/lab/2026-11-27_e0diag.csv` (+ .meta.json). All 40 loads as planned (hand-off and
  backup_fp16: 1,008 tokens, `ok = true`; recompute: 0).
  - ref_again: **0/10 diverged**, max top-1 logprob difference 0.0000 → the path is exactly repeatable.
  - recompute (no backup): 5/10 diverged, mean match 0.640; backup_fp16: 6/10 diverged, mean match
    0.662; mostly at the SAME positions (prompts 3, 4, 5, 7). Max top-1 logprob difference before the
    divergence: 0.1403 (recompute), 0.1237 (backup_fp16).
  - **Every divergence (11/11) is at a near-tie and the new token is the reference's 2nd choice**:
    top-1 − top-2 gap at the divergence 0.0, 0.0, 0.028, 0.040, 0.125 (recompute) and 0.051, 0.0,
    0.028, 0.040, 0.125, 0.114 (backup_fp16), vs a median gap of 0.44–1.42 per reference.
  - **Conclusion:** the mismatch is greedy decoding flipping at near-ties because the g tokens are
    computed in one pass (prefill kernel) instead of step by step (decode kernel); it happens equally
    without any backup. **Not a connector bug.** "backup_fp16 match ≈ 1.0" cannot be met even by
    recompute; the meaningful check is **backup_fp16 ≈ recompute (the control)**, which holds here.
- **Decision/Change:** G1 judged **passed** on this evidence (bench + crash pass; fp16 restore no worse
  than recompute) — Devansh to confirm, and the E3 analysis / report should compare every condition to
  the recompute control, not to 1.0. `PLAN.md` G1 wording not changed by Claude (laptop task).
- **Files changed:** new `ftserve/diag_quality.py`, `LOG.md`, new `results/lab/2026-11-27_e0diag.{csv,meta.json}`.
- **Next:** E0b (1.5B, P + 2 D at 0.30, `--max-len 8448`): do all 3 instances start? (G2)

### 2026-11-27 15:23 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** Step **E0b** (G2: do P + 2 D of Qwen2.5-1.5B fit at 0.30 each, `--max-len 8448`?) and a
  1-minute bench on that setup (G3). Also **corrects** the entry headed "2026-11-27 15:35 … RESULT"
  (diagnosis): it was written at 15:17, not 15:35.
- **Command(s):** (1) `python -m ftserve.pd_launch up --launch 2026-11-27_e0b --gpu 0 --model Qwen/Qwen2.5-1.5B-Instruct --decodes 2 --mem-p 0.30 --mem-d 0.30 --max-len 8448 --quant int8`
  → `down`; (2) same with `--launch 2026-11-27_e0b2 … --extra "--kv-cache-memory-bytes 973758055"`;
  `python -m ftserve.bench_recovery run --launch 2026-11-27_e0b2 --run-id 2026-11-27_e0b2_bench --lengths 512,2048 --gs 8 --prompts 2 --warmup 1 --gbps 0,10 --split-gbps 1 --split-fracs 0.5`;
  `python -m ftserve.pd_launch down --launch 2026-11-27_e0b2`. Git `28553ec` + uncommitted changes.
- **Result:**
  - (1) P (51.6 s) and D1 (29.0 s) started with 1.1 GiB KV = 41,056 tokens each; **D2 failed**:
    "Available KV cache memory: **-6.91 GiB**" → "No available memory for the cache blocks"
    (`lab/runs/2026-11-27_e0b_decode2.out`). Cause (from `vllm/v1/worker/gpu_worker.py`): vLLM takes
    "memory used by me" as the drop in the device's free memory during its own profiling and assumes
    other processes do not change; with 3 instances on the WSL GPU the 3rd counted the others'
    memory as its own. Why WSL reports it this way is `[UNVERIFIED]` (WDDM memory accounting?).
  - (2) **Fix: fixed KV size `--kv-cache-memory-bytes 973758055`** (0.91 GiB; the value vLLM's own log
    suggested to fit a 0.30 share). **All 3 instances started** (P 29.5 s, D1 26.0 s, D2 26.0 s), KV
    cache **33,952 tokens each** (4.02 × 8,448), 13,155 MiB in use → **G2 passes** (no F2 needed).
  - Bench `results/lab/2026-11-27_e0b2_bench.csv`: **48 rows, 0 NOT as expected**, 20 layer-by-layer
    rows; store `_loads.jsonl`: 42 loads `ok: true`, 0 `ok: false`; no "NOT backed up" warnings →
    **G3 passes** on 1.5B. Smoke numbers (1 prompt pair, not results): n = 2048, g = 8: recompute
    133.6 ms, backup_fp16 31.3 ms, backup_int8 74.8 ms (medians printed by the script).
- **Files changed:** `ftserve/run_lab.sh` (e2 launch: `--extra "--kv-cache-memory-bytes 973758055"`
  + comment why), `LOG.md`; new `results/lab/2026-11-27_e0b2_bench.{csv,meta.json}`.
- **Decision/Change:** E2 uses the fixed KV size (33,952 tokens per instance instead of profiled
  ~41,000). E1/E3/E4 (2 instances at 0.42) unchanged.
- **Next:** E1 (`bash ftserve/run_lab.sh e1`, 3 seeds, ~3–4 h), started at once as Devansh asked.

### 2026-11-27 15:46 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CODE
- **What:** While E1 runs (started 15:24, `lab/runs/2026-11-27_e1.log`), work without the GPU, as
  Devansh asked (short on time): (1) the E3 analysis compares every condition with the recompute
  control; (2) E2 can run a subset of configs; (3) E3 → E4 → E2 (reduced) are chained to start
  automatically after E1. Devansh agreed to the reduced E2 ("if option 1 does not harm then do it").
- **Changes:**
  - `ftserve/analyze.py` `quality`: new columns `vs_recompute_mean` / `vs_recompute_ci95` = mean ± 95 % CI
    of (match − match of recompute) for the same prompt and g. Reason: greedy decoding diverges at
    near-ties even without a backup (diagnosis entry, written 15:17), so 1.0 is not reachable; ≈ 0
    means "as good as recomputing". Tested on a copy of `2026-11-27_e0_quality.csv` in the scratchpad.
  - `ftserve/run_lab.sh` `e2`: optional `E2_TAGS="..."` runs only those configs (unset = all 11).
  - New `ftserve/chain_after_e1.sh`: waits for `run_lab.sh e1` to exit, requires
    `results/lab/*_e1_summary.csv`, checks GPU 0 is free (≤ 1000 MiB, no processes) before each step,
    then runs e3, e4, e2 with `E2_TAGS="ref recompute retry_prefill backup backup_int8_lw"` (fallback
    F4: 5 of 11 configs × 3 seeds); stops at the first failure. Logs: `lab/runs/<date>_{e3,e4,e2}.log`.
  - Unit tests re-run (`nice -n 19`, ports 18110–18160, no clash with E1's 8100/8101): 15 OK.
- **Command(s):** `nohup bash ftserve/chain_after_e1.sh > lab/runs/2026-11-27_chain.log 2>&1 &` (15:44, waiting).
- **Decision/Change:** E2 reduced to F4 (5 configs). Dropped under load: retry_prefill/backup at
  emulated 10 Gbit/s, backup_int8_lw at 10/1 Gbit/s, split at 1 Gbit/s — link speed and split are still
  measured without load in E1. PLAN.md not edited by Claude (laptop task).
- **Files changed:** `ftserve/analyze.py`, `ftserve/run_lab.sh`, new `ftserve/chain_after_e1.sh`, `LOG.md`.
- **Next:** E1 finishes (~3–4 h after 15:24 [estimate]) → chain runs E3, E4, E2 (~1.5 h [estimate]).

### 2026-11-27 15:52 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** Teammates' non-GPU tasks done on the lab PC while E1 runs (Anamika is ill, Abhinav off
  campus; Devansh asked Claude to do them): (1) **S1 simulator runs, PRELIMINARY** (calibrated on the
  5 Oct restore-vs-recompute data; to be re-run calibrated on E1); (2) **fundamentals Q&A sheet**.
  Also corrects Claude's chat estimate for E1 ("3–4 h"): seeds 1–2 took ~14 min each.
- **Command(s):** `python sim/recovery_sim.py check` (all checks passed);
  `python sim/recovery_sim.py model --model <m> [--tpot-ms 32.6] --out results/sim/2026-11-27_prelim_recovery_model_<m>.csv`
  for m = 0.5b, 1.5b (`--tpot-ms 32.6`), 3b;
  `python sim/recovery_sim.py cluster --model 1.5b --tpot-ms 32.6 --backup-loss {0,1} --out results/sim/2026-11-27_prelim_cluster_1.5b_loss{0,1}.csv`
  (all with `nice -n 19`, ~4 s each). Git `28553ec` + uncommitted changes. Calibration =
  `results/lab/2026-10-05_rvr2_<m>_summary.csv` (the script's default).
- **Result / notes:**
  - TPOT: the script default 20 ms is an assumption; for 1.5B Claude passed the measured **32.6 ms**
    (mean of TPOT p50 at 5 req/s, `results/lab/2026-10-05_normal_r5_summary.csv`); 0.5B/3B use the
    20 ms default `[ASSUMED]` (only affects the `restart` policy).
  - Rows with n = 32,768 are **extrapolated** beyond the measured 16,384 tokens; the 103.2 Gbit/s rows
    = measured local CPU→GPU copy (12.9 GB/s).
  - Cluster (1.5B, 4 decodes, 2 req/s, 10 Gbit/s, 10 trials): with backup loss 0, mean stall per hit
    request 0.145 s (backup_lw_int8) – 0.242 s (backup) vs 0.945 s (recompute), 5.281 s (restart); with
    backup loss 1 (backup on the crashed machine) all backup variants fall back to recompute (0.945 s),
    as designed. All labelled MODEL output.
  - New `docs/FUNDAMENTALS_QA.md`: 36 questions (basics, distributed serving, our project, method) +
    follow-ups, each what / why / cost / example, every number with its source file or paper section.
- **Files changed:** new `results/sim/2026-11-27_prelim_recovery_model_{0.5b,1.5b,3b}.csv`,
  `results/sim/2026-11-27_prelim_cluster_1.5b_loss{0,1}.csv`, new `docs/FUNDAMENTALS_QA.md`, `LOG.md`.
- **Next:** after E1: recalibrate S1 on `2026-11-27_e1_summary.csv` (`--calib`), then figures.

### 2026-11-27 16:06 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** **E1** (recovery microbenchmark): Qwen2.5-1.5B, P + 1 D at 0.42 each, `--max-len 17408`,
  int8 copies on; n = 512…16,384, g = 32/512, 5 prompts per (n, g), emulated links 0/25/10/1 Gbit/s,
  layer-by-layer off/on, split at 1/10 Gbit/s × 0.25/0.5/0.75; fresh launch per seed, 3 seeds.
- **Command(s):** `bash ftserve/run_lab.sh e1` (nohup, 15:24–16:05, `lab/runs/2026-11-27_e1.log`) =
  per seed `python -m ftserve.pd_launch up --launch 2026-11-27_e1_s<s> --gpu 0 --model Qwen/Qwen2.5-1.5B-Instruct --decodes 1 --mem-p 0.42 --mem-d 0.42 --max-len 17408 --quant int8`
  → `python -m ftserve.bench_recovery run --launch 2026-11-27_e1_s<s> --run-id 2026-11-27_e1_s<s> --seed <s>`
  → `down`; then `python -m ftserve.analyze bench results/lab/2026-11-27_e1_s*.csv --tag 2026-11-27_e1`.
  Git `28553ec` (meta.json; the E1 code path was unchanged by today's edits), vLLM 0.31.0, torch 2.13.0,
  driver 596.71, RTX A4000. KV capacity 93,024 tokens per instance.
- **Result:** `results/lab/2026-11-27_e1_s{1,2,3}.csv` (1,500 rows each, **0 NOT as expected**),
  `results/lab/2026-11-27_e1_summary.csv` (0 rows dropped). Each seed ~14 min. 16K rows, g = 32, mean ±
  95 % CI over 3 seeds (ms; speedup vs recompute), lw = layer-by-layer:
  - recompute **1487.47 ± 8.12**; prefill (with synchronous fp16 + int8 saving) 1702.11 ± 42.43;
    hand-off 119.2 ± 8.06.
  - backup_fp16 lw: local **101.28 ± 3.83 (14.69×)**, 25 Gbit/s 175.15 ± 0.09 (8.49×), 10 Gbit/s
    401.62 ± 3.85 (3.70×), **1 Gbit/s 3799.63 ± 18.08 (0.39× — slower than recompute)**.
  - backup_int8 lw: local 299.65 ± 14.99 (4.97×), 10 Gbit/s 303.30 ± 14.56 (4.91×), 1 Gbit/s
    2029.79 ± 2.28 (0.73×); 249.32 MB loaded vs 469.31 MB fp16.
  - split (lw, load the first 25/50/75 %): 1 Gbit/s best = 25 % → **1280.98 ± 10.58 (1.16×, the only
    variant faster than recompute at 1 Gbit/s)**; 10 Gbit/s best = 75 % → 557.01 ± 83.86 (2.68×).
  - g = 512: recompute 1588.54 ± 42.75; backup_fp16 lw local 168.82 ± 75.17 (9.60×).
  - Surprising, as found: without a slow link int8 is SLOWER than fp16 (299.65 vs 101.28 ms locally) —
    unpacking 8-bit to fp16 costs more than it saves when loading is fast; int8 only pays at ≤ 10 Gbit/s.
    Layer-by-layer helps in every fp16/int8 case at 16K (e.g. int8 local 508.96 → 299.65 ms).
  - GPU memory reached 16,108 MiB during the 16K block (above the ~13.1 GB at shorter lengths); seed 3's
    16K numbers matched seeds 1–2 (recompute 1485.7 vs 1485.5 / 1491.2 ms), so no slowdown was seen.
- **Files changed:** new `results/lab/2026-11-27_e1_*` (7 files), `LOG.md`.
- **Next:** chain started E3 at 16:05:46 (then E4, E2 reduced); S1 recalibration on E1.

### 2026-11-27 16:07 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** S1 simulator **recalibrated on E1** (1.5B) + a check of the model against E1's own
  measurements. New `sim/calib_from_e1.py` builds the table `recovery_sim.py --calib` reads.
- **Command(s):** `python sim/calib_from_e1.py --e1 results/lab/2026-11-27_e1_summary.csv --overhead-from results/lab/2026-10-05_rvr2_1.5b_summary.csv --out results/sim/2026-11-27_calib_e1_1.5b.csv`;
  `python sim/recovery_sim.py model --model 1.5b --tpot-ms 32.6 --calib results/sim/2026-11-27_calib_e1_1.5b.csv --out results/sim/2026-11-27_recovery_model_1.5b_e1calib.csv`;
  `python sim/recovery_sim.py cluster --model 1.5b --tpot-ms 32.6 --calib <same> --backup-loss {0,1} --out results/sim/2026-11-27_cluster_1.5b_e1calib_loss{0,1}.csv` (nice -n 19).
- **Result:** calibration = E1 `recompute` rows with g = 32 (length n + 32: 544 → 39.69 ms … 16,416 →
  1487.47 ms) + overhead O = 24.0 ms = gpu_hit_ms at 512 tokens from the 5 Oct summary (E1 has no GPU-hit
  row). **Model vs E1 measured, n = 16,384, g = 32 (ms):** recompute 1487.5 vs 1487.47; backup_fp16 lw
  3782.1 vs 3799.6 (1 Gbit/s), 399.8 vs 401.6 (10), 174.3 vs 175.2 (25) → **within ~1 %**. backup_int8 lw
  2020.5 vs 2029.8 (1 Gbit/s) but **223.6 vs 303.3 (10) and 103.9 vs 298.1 (25): the model is optimistic
  for int8 at fast links** — it scales bytes by 34/64 and ignores the measured unpack cost (int8 local
  299.65 vs fp16 local 101.28 ms in E1). Split (model's best L vs best of 3 measured fractions): 1174.9 vs
  1281.0 (1 Gbit/s), 341.1 vs 557.0 (10 Gbit/s) → **model optimistic for split**. Cluster (MTBF 60 min,
  loss 0): mean stall recompute 0.668 s, backup 0.239 s, backup_lw_int8 0.147 s, split 0.198 s, restart
  4.650 s; loss 1: all backup variants = recompute (0.668 s). All MODEL output.
- **Decision/Change:** none by Claude. **For Devansh/Anamika:** either label S1's int8/split rows at
  ≥ 10 Gbit/s as optimistic, or add the measured int8 unpack cost to `recovery_sim.py`.
- **Files changed:** new `sim/calib_from_e1.py`, new `results/sim/2026-11-27_calib_e1_1.5b.csv`,
  `results/sim/2026-11-27_recovery_model_1.5b_e1calib.csv`, `results/sim/2026-11-27_cluster_1.5b_e1calib_loss{0,1}.csv`, `LOG.md`.

### 2026-11-27 16:10 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CODE
- **What:** E1 figures + figure check (Abhinav's task, done for the team).
- **Command(s):** `python -m ftserve.plots bench results/lab/2026-11-27_e1_summary.csv --g {32,512} --out figures/2026-11-27_e1`
  (first run with `--out figures/2026-11-27_e1_g<g>` gave doubled names `_g32_g32_*`; those 6 files,
  written by Claude a minute earlier, were deleted and regenerated with the correct `--out`).
- **Figure check found:** (1) split figure had no recompute reference line, so its key point (at 1 Gbit/s
  only "load 25 %" beats recompute: 1280.98 vs 1487.47 ms) was invisible; (2) log axes labelled 10^0 / 2^9
  instead of plain numbers; (3) vs-length figure did not say which restore it shows.
- **Changes:** `ftserve/plots.py` `bench`: new `plain_ticks()` (plain numbers, ticks at the measured
  lengths / link speeds), legend title "backup in local RAM, loaded at once" on the vs-length figure, recompute
  line on the split figure. Data and calculations unchanged. Unit tests re-run: 15 OK.
- **Result:** `figures/2026-11-27_e1_g{32,512}_{vs_length,vs_gbps,split}.png` (6 files), checked by eye
  against `results/lab/2026-11-27_e1_summary.csv`.
- **Files changed:** `ftserve/plots.py`, `LOG.md`, 6 new PNGs in `figures/`.

### 2026-11-27 16:30 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** The chain (`ftserve/chain_after_e1.sh`, `lab/runs/2026-11-27_chain.log`) ran **E3** (16:05–16:14,
  exit 0) and **E4** (16:15–16:26), which **failed**; the chain then stopped as designed (E2 not started).
  GPU 0 MiB after the failure (each step's `trap down` stopped our instances).
- **Cause:** in the first E4 run (`e4_backup_s1`) decode 1 was killed at t = 60.0 s and restarted by
  `pd_loadgen` at 65.0 s; the restart ended at 73.5 s with `reload_s=None` because the new vLLM process
  died at start-up: **`ModuleNotFoundError: No module named 'ftserve'`** (`lab/runs/2026-11-27_e4_decode1.out`,
  2nd start). `pd_launch up` puts the repo root on PYTHONPATH only in its OWN process environment; a
  restart from another process (`pd_loadgen`, `python lab/workers.py restart` in E2) did not have it.
  With no decode instance left only 58/188 requests finished; the next run (`e4_recompute_s1`) then tried
  to kill the dead PID 33061 and `workers.kill` correctly refused ("not a live worker of this launch").
  Not caught by the unit tests (the mock servers are started as scripts, not imported via PYTHONPATH).
- **Fix:** `ftserve/pd_launch.py` stores `pythonpath=ROOT` in the launch state; `lab/workers.py` `start()`
  prepends `state["pythonpath"]` to the worker's PYTHONPATH (comment says why). Test on the GPU (0.5B,
  P + 1 D, launch `2026-11-27_restarttest`): kill decode 1, then `env -u PYTHONPATH python lab/workers.py restart …`
  → ready after 27.0 s, healthy, vLLM log "Creating v1 connector with name: BackupConnector"; `down`, GPU
  0 MiB. Unit tests re-run: 15 OK.
- **Files moved (not deleted):** the invalid first E4 run `results/lab/2026-11-27_e4_backup_s1.{csv,meta.json,timeline.csv,tokens.jsonl}`
  → `lab/runs/2026-11-27_e4_failed/` (git-ignored) with a copy of `2026-11-27_e4.log`, so the re-run can use
  the same run ids. **E3 results are valid** (E3 does not restart instances).
- **Files changed:** `lab/workers.py`, `ftserve/pd_launch.py`, `LOG.md`.
- **Next:** re-run E4, then E2 (reduced, `E2_TAGS`), chained.

### 2026-11-27 16:32 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** **E3** (does an 8-bit backup change the output?), run by the chain 16:05–16:14: Qwen2.5-1.5B,
  P + 1 D at 0.42, `--max-len 8448`, real text (`data/pg1342.txt`), greedy, n = 1,024 and 4,096, 30 prompts
  each, 128 tokens, crash points g = 16 / 64; conditions recompute (control) / backup_fp16 / backup_int8.
- **Command(s):** `bash ftserve/run_lab.sh e3` (from `ftserve/chain_after_e1.sh`, log `lab/runs/2026-11-27_e3.log`) =
  `python -m ftserve.quality run --launch 2026-11-27_e3 --run-id 2026-11-27_e3_n<n> --text-file data/pg1342.txt --length <n> --prompts 30 --max-tokens 128 --gs 16,64`
  + `python -m ftserve.analyze quality …`; figures `python -m ftserve.plots quality results/lab/2026-11-27_e3_n<n>_summary.csv --out figures/2026-11-27_e3_n<n>`.
  Git `28553ec` + uncommitted changes (incl. the new `vs_recompute` columns in `analyze.py`).
- **Result:** `results/lab/2026-11-27_e3_n{1024,4096}.csv` (180 rows each, **0 NOT as expected**), `…_summary.csv`,
  `…_kverr.csv`; figures `figures/2026-11-27_e3_n{1024,4096}_quality.png`. match_mean ± 95 % CI (vs_recompute):
  - n = 1,024: recompute g16 0.4006 ± 0.1200, g64 0.6156 ± 0.1361; backup_fp16 g16 0.4321 (+0.0316 ± 0.1206),
    g64 0.5932 (−0.0224 ± 0.1267); backup_int8 g16 0.3830 (−0.0176 ± 0.0882), g64 0.6604 (+0.0448 ± 0.1646).
  - n = 4,096: recompute g16 0.3908 ± 0.1030, g64 0.5641 ± 0.1262; backup_fp16 g16 0.3958 (+0.0051 ± 0.1251),
    g64 0.5422 (−0.0219 ± 0.1197); backup_int8 g16 0.4045 (+0.0137 ± 0.1084), g64 0.4786 (−0.0854 ± 0.1198).
  - **Every vs_recompute CI includes 0** → with 30 prompts, neither the fp16 nor the 8-bit restore changes the
    output more than a plain recompute does. Even recompute matches the no-crash output only 0.39–0.62 (greedy
    near-ties, see the diagnosis entry written 15:17). Largest negative point estimate: int8, n = 4,096, g = 64
    (−0.085, not significant). 8-bit KV error per layer (140 rows per n): rel. L2 mean 0.0072, range 0.0060–0.0097.
- **Files changed:** new `results/lab/2026-11-27_e3_*` (8 files), 2 PNGs in `figures/`, `LOG.md`.

### 2026-11-27 17:01 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** **Power cut at the lab** during the E4 re-run (started 16:31, `lab/runs/2026-11-27_e4_rerun.log`);
  PC back up at ~16:55 (uptime 5 min at 17:00). All our processes were gone, GPU 0 MiB, `/dev/shm` empty.
  Devansh had committed in between (HEAD `c090e66`; the restart fix in `lab/workers.py` / `ftserve/pd_launch.py`
  and this LOG were still uncommitted).
- **What survived:** 2 of the 6 E4 runs had finished and are **valid**: `results/lab/2026-11-27_e4_backup_s1.*` and
  `…_e4_recompute_s1.*`: 188/188 requests ok, 6 interrupted each, decode 1 killed at t = 60.0 s and restarted
  (reload 26.53 s, worker back at 91.8 / 91.3 s) → **the restart fix works on 1.5B too**. meta.json git
  `c090e66` (+ the uncommitted fix). The run that was in progress when the power went off wrote nothing.
- **Resume (17:00):** `SEEDS="2 3" bash ftserve/run_lab.sh e4` (its final `analyze crash` uses all
  `2026-11-27_e4_*_s?.csv`, so seed 1 is included), then `E2_TAGS="ref recompute retry_prefill backup backup_int8_lw" bash ftserve/run_lab.sh e2`;
  logs `lab/runs/2026-11-27_{resume2,e4_rerun2,e2}.log`.
- **Files changed:** `LOG.md`.

### 2026-11-27 17:17 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Devansh (told Claude) | type: DECISION
- **What:** Devansh had to leave the lab and asked Claude to finish today's remaining work on its own and
  then commit: "I want that u do all and at last commit too yes this time i want rule to break … automate
  all task then commit".
- **Decision/Change:** **one-time exception** to the CLAUDE.md git rule, for this session only: Claude may run
  `git add` + `git commit` ONCE, after E4/E2, their analysis, figures and LOG entries are done and the GPU
  shows none of our processes. **No push** (no credential helper on the lab PC; Devansh pushes himself).
  CLAUDE.md is not changed; the normal rule applies again after this commit.
- **Next:** E4 seeds 2–3 + E2 (reduced) running since 17:00; then analysis, figures, LOG, commit.

### 2026-11-27 17:20 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** **E4** (does a decode crash spread to the prefill side?): Qwen2.5-1.5B, P + **1** D at 0.42,
  `--max-len 8448`, 1 req/s, n ∈ {1024, 2048, 4096}, 256 output tokens, 180 s, kill D at 60 s, cold restart
  5 s later; policies backup vs recompute; 3 seeds. Seed 1 ran 16:31–16:40 (before the power cut), seeds 2–3
  17:00–17:14.
- **Command(s):** `bash ftserve/run_lab.sh e4` (seed 1; log `lab/runs/2026-11-27_e4_rerun.log`) and
  `SEEDS="2 3" bash ftserve/run_lab.sh e4` (`lab/runs/2026-11-27_e4_rerun2.log`); each run =
  `python -m ftserve.pd_loadgen --launch 2026-11-27_e4 --run-id 2026-11-27_e4_<p>_s<s> --policy <p> --rate 1 --duration 180 --lengths 1024,2048,4096 --max-tokens 256 --kill-worker 1 --kill-at 60 --restart-after 5 --seed <s>`;
  analysis `python -m ftserve.analyze crash results/lab/2026-11-27_e4_*_s?.csv --tag 2026-11-27_e4`; figures
  `python -m ftserve.plots timeline results/lab/2026-11-27_e4_{backup,recompute}_s1.csv --out figures/<run>`.
  Git `c090e66` + the uncommitted restart fix (seed 1) / committed state (seeds 2–3 after Devansh's commit).
- **Result:** `results/lab/2026-11-27_e4_{backup,recompute}_s{1,2,3}.*`, `…_e4_runs.csv`, `…_e4_summary.csv`.
  **All 6 runs: every request ok** (188 / 166 / 172 per seed), 2–6 interrupted per run; reload of D 26.5 s (seed 1).
  P's KV capacity (its log): **112,912 tokens** (13.37 × 8,448). Mean ± 95 % CI over 3 seeds:
  - stall of interrupted requests: backup **34.23 ± 7.22 s**, recompute **33.65 ± 3.13 s**; e2e of hit requests
    40.14 ± 7.89 vs 39.83 ± 5.18 s; detect 0.031 s; SLO share 0.7378 ± 0.1809 vs 0.7496 ± 0.1513.
    → With ONE decode instance, hit requests wait for the cold restart (~26.5 s); the backup cannot shorten that
    (no survivor to restore on). This is the propagation scenario, not a recovery-speed test.
  - **Backup memory during the outage:** store peak 3,657.77 MB (backup) vs 2,945.55 MB (recompute) (summary);
    seed 1 timeline: before the kill max 1,563 MB (backup) / 403 MB (recompute), between 60 and 95 s max
    3,487 / 2,733 MB. New prompts are still prefilled and their hand-off copies pile up while no decode instance
    takes them; backup also keeps copies of in-flight requests. Memory drops once D is back (~92 s).
  - **Prefill side: no queueing** — `p_waiting` stayed 0 in all three seed timelines checked (s1 both policies, s2
    backup) while `p_running` reached 3 and `p_kv_usage` 7.3–7.5 % (so the metrics are read). At 1 req/s the
    decode crash did not block the prefill instance: our store copies KV to host memory at once (D-12 point 5),
    so the only spill-over measured is host-memory growth of the backup store (~+2–3 GB in 30 s here).
- **Figures:** `figures/2026-11-27_e4_{backup,recompute}_s1_{store_mb,p_waiting}.png` (checked by eye).
- **Files changed:** new E4 results (recompute/backup × 3 seeds, runs, summary) and 4 PNGs, `LOG.md`.

### 2026-11-27 18:04 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: ISSUE
- **What:** **First E2 attempt (17:14–17:56) failed in seeds 2–3**; diagnosed, three fixes, E2 re-run started
  18:02 with all 3 seeds. Command was `E2_TAGS="ref recompute retry_prefill backup backup_int8_lw" bash ftserve/run_lab.sh e2`
  (P + 2 D of 1.5B at 0.30, `--max-len 8448`, fixed KV 0.91 GiB, n = 1K–8K, 1 req/s, 120 s, 256 tokens).
- **Result of attempt 1:** seed 1, all 5 configs: 121/121 requests ok (11–17 interrupted per crash config).
  `ref_s2` (no planned crash): 43/104 ok, 61 `timeout`; every later run (9): **0 ok**, all `error: prefill returned no token`.
- **Cause (from `lab/runs/2026-11-27_e2_{prefill0,decode1,decode2}.out`):**
  1. During seed 2 both decode instances crawled: generation ~23–33 tok/s with 4–9 requests running and KV use
     65–91 % (vLLM stats lines 17:30–17:35; healthy is ~1,000 tok/s). With `--kv-cache-memory-bytes` vLLM
     **skips memory profiling** ("reserved 0.91 GiB … skipped memory profiling", instance logs), so no room is set
     aside for activations; 3 instances + 8K prompts + backup loads most likely exceeded the 16 GB and WSL spilled
     to system RAM (as in D-09) `[UNVERIFIED: GPU memory was not logged during attempt 1]` → requests timed out.
  2. When a request timed out, the client deleted its backup while the prefill was still writing it; at
     **17:35:48** `save_kv_layer` failed (`SafetensorError … No such file or directory` under `/dev/shm/csd493_kv/…`)
     **inside vLLM's forward pass and killed the prefill engine** (`EngineDeadError`). Its `/health` still answered,
     so the runs went on and every request failed. Design flaws: a backup I/O error must never stop serving; and
     the folder was re-created on every layer, so a half-written backup could have been marked complete.
  3. Separately, **198 prompts were "NOT backed up"** in attempt 1 (prefill split them because another prompt was
     prefilled in the same step: chunked prefill). E4 had 2 such prompts out of 1,052 requests; E1 and E3 had 0.
- **Fixes:** (a) `ftserve/backup_connector.py` `save_kv_layer`: any error stops saving THAT backup and logs a warning
  (never raises); the folder is created once and not re-created; `wait_for_save` marks complete only if every layer
  was saved and the folder exists. (b) `ftserve/pd_launch.py`: `--no-enable-chunked-prefill` for every instance
  (prompts are never split; `--max-num-batched-tokens = --max-len` already). (c) `ftserve/run_lab.sh` `e2`:
  `E2_MAXLEN` / `E2_LENGTHS` overrides; E2 re-run with **fallback F2 (PLAN §4: "--max-len 4352")**: `--max-len 4352`,
  n ∈ {1024, 2048, 4096}. Unit tests after (a)–(c): 15 OK.
- **Files moved (not deleted):** all 63 files of attempt 1 → `results/lab/2026-11-27_e2_attempt1/` (+ `run_lab_e2.log`);
  seed 1 there is valid data for the 8K setup, seeds 2–3 are invalid (prefill dead).
- **Decision/Change:** E2 = F2 sizes (1K–4K prompts) for all 3 seeds; E1 covers 512–16K without load.
- **Re-run:** `E2_MAXLEN=4352 E2_LENGTHS=1024,2048,4096 E2_TAGS="ref recompute retry_prefill backup backup_int8_lw" bash ftserve/run_lab.sh e2`
  (18:02, `lab/runs/2026-11-27_e2b.log`), GPU memory logged every 5 s to `results/lab/2026-11-27_e2_gpumem.csv`.
- **Files changed:** `ftserve/backup_connector.py`, `ftserve/pd_launch.py`, `ftserve/run_lab.sh`, `LOG.md`.

### 2026-11-27 18:41 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** **E2** (crash under load, re-run after the fixes of the 18:04 entry): Qwen2.5-1.5B, P + 2 D at 0.30,
  fixed KV 0.91 GiB = 33,952 tokens each, **F2 sizes** `--max-len 4352`, n ∈ {1024, 2048, 4096}, 1 req/s, 120 s,
  256 tokens, kill decode 1 at 60 s (then `workers.py restart`), configs ref / recompute / retry_prefill / backup /
  backup_int8_lw (F4), 3 seeds, one launch. 18:02–18:40.
- **Command(s):** `E2_MAXLEN=4352 E2_LENGTHS=1024,2048,4096 E2_TAGS="ref recompute retry_prefill backup backup_int8_lw" bash ftserve/run_lab.sh e2`
  (`lab/runs/2026-11-27_e2b.log`); figures `python -m ftserve.plots crash results/lab/2026-11-27_e2_summary.csv --out figures/2026-11-27_e2`
  and `python -m ftserve.plots timeline results/lab/2026-11-27_e2_backup_s1.csv --out figures/2026-11-27_e2_backup_s1`.
  meta.json git `7a41da0` (Devansh's commit) + uncommitted fixes (connector save safety, no chunked prefill,
  run_lab overrides). GPU memory every 5 s: `results/lab/2026-11-27_e2_gpumem.csv` (466 rows, **max 14,103 MiB**).
- **Result:** `results/lab/2026-11-27_e2_{ref,recompute,retry_prefill,backup,backup_int8_lw}_s{1,2,3}.*`,
  `…_e2_runs.csv`, `…_e2_summary.csv`. **All 15 runs: every request ok** (121 / 104 / 99 per seed); prefill log
  since the relaunch: **0 "NOT backed up" / "NOT saved"**. Interrupted per crash run: 6 / 1 / 3 (seeds 1/2/3).
  Mean ± 95 % CI over 3 seeds (stall = time a hit request waits from the crash to its next token):
  - stall mean: **backup 0.1592 ± 0.1349 s**, backup_int8_lw 0.2500 ± 0.3478 s, **recompute 0.5323 ± 0.6286 s**,
    retry_prefill 0.5194 ± 0.3548 s; stall max: 0.1595 / 0.2504 / 0.7400 / 0.5413 s; detect 0.031–0.039 s;
    e2e of hit requests 8.83 / 8.89 / 9.48 / 9.31 s.
  - SLO share (TTFT ≤ 2 s and every gap ≤ 1 s): 0.900 / 0.903 / 0.897 / 0.903; no-crash ref 0.841 ± 0.081.
  - backup-store peak: backup 1,891 MB, backup_int8_lw 804 MB, recompute 366 MB, retry_prefill 537 MB, ref 2,120 MB.
  - Same tokens as the no-crash run (`analyze compare`), interrupted requests: backup 10/10, backup_int8_lw 9/10,
    recompute 9/10, retry_prefill 10/10; all requests: 114–115/121, 103/104, 96–97/99 per seed.
  - **Reading (honest):** the backup cut the mean stall ~3.3× vs recompute (0.159 vs 0.532 s), but only 10
    requests were interrupted in total, so the CIs overlap → a trend, not a significant result. E1 gives the
    controlled per-request comparison.
  - **Surprising, as found:** the no-crash reference has a LOWER SLO share (0.841) than the crash runs (~0.90).
    Each seed's ref is the first run after a fresh launch (s1) or after decode 1 was restarted (s2, s3), so it may
    run on "cold" instances `[UNVERIFIED]`. Figure check: the stall figure's symmetric t-CIs go below 0 (n = 3);
    explain in the report or plot per-run points.
- **Files changed:** new E2 results (15 runs × 4 files + runs/summary + gpumem), 4 PNGs in `figures/`, `LOG.md`.

### 2026-11-27 18:43 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: NOTE
- **What:** End of the lab day. All Phase-1 experiments of `docs/LAB_PROMPT_PHASE1.md` are done (E0, E0b, E1, E3,
  E4, E2 reduced with F2 sizes) + figures + S1 recalibration; summary for Devansh in `docs/LAB_DAY_2026-11-27.md`.
- **Checks:** GPU 0 MiB, no GPU processes, no process of ours running; `/dev/shm/csd493_kv` emptied by `down`;
  `/dev/shm` still holds 28 small `sem.mp-*` semaphore files leaked by our vLLM processes (vLLM's
  resource_tracker warns about them) — harmless, gone at the next reboot; not deleted (would need Devansh's OK).
  Unit tests: 15 OK. Largest file in the commit: `results/lab/2026-11-27_e2_attempt1/` (1.2 MB in total).
- **Commit:** made by Claude **once**, under the one-time exception recorded in the entry headed
  "2026-11-27 17:1x … type: DECISION" (Devansh: "this time i want rule to break"). **Not pushed** — Devansh runs `git push`.
  After this commit the normal CLAUDE.md git rule applies again.
- **Next (Devansh):** `git push`; read `docs/LAB_DAY_2026-11-27.md` §4 (decisions: G1 wording, S1 int8/split label,
  E2 setup sentence in the report, E2 figure CI note).
- **Ref:** the one-time exception entry is the one headed "2026-11-27 17:17 … type: DECISION".


### 2026-11-28 13:10 | machine: laptop | by: Claude | type: CODE
- **What:** Laptop items 4–7 of the 28 Nov plan (Devansh): paired E2 analysis, per-run E2/E4 figures,
  measured 8-bit/load cost in the simulator + S1 re-run, PLAN G1 wording, D-13. No GPU.
  Git `f6a8c9a` + the uncommitted changes below; Python 3.13.14, matplotlib 3.11.2 (laptop).
- **Command(s):**
  `python -m ftserve.analyze paired results/lab/2026-11-27_e2_*_s?.csv --ours backup --tag 2026-11-27_e2`;
  `python -m ftserve.analyze paired results/lab/2026-11-27_e4_*_s?.csv --ours backup_coldrestart --tag 2026-11-27_e4`;
  `python -m ftserve.plots crash results/lab/2026-11-27_e2_summary.csv --out figures/2026-11-28_e2_perrun` (same for e4);
  `python sim/recovery_sim.py check [--calib results/sim/2026-11-27_calib_e1_1.5b.csv --loadcost results/lab/2026-11-27_e1_summary.csv]`;
  `python sim/recovery_sim.py validate --model 1.5b --tpot-ms 32.6 --calib <same> --loadcost <same> --out results/sim/2026-11-28_validate_e1_1.5b.csv`;
  `python sim/recovery_sim.py model --model 1.5b --tpot-ms 32.6 --calib <same> --loadcost <same> --out results/sim/2026-11-28_recovery_model_1.5b_e1calib_floor.csv`;
  `python sim/recovery_sim.py cluster --model 1.5b --tpot-ms 32.6 --calib <same> --loadcost <same> --backup-loss {0,1} --out results/sim/2026-11-28_cluster_1.5b_e1calib_floor_loss{0,1}.csv`;
  `python -m unittest discover -s tests -t .`.
- **Result:**
  - **Paired E2** (`results/lab/2026-11-27_e2_paired_{summary,requests}.csv`): under every policy the same seed
    hit the SAME requests (same req_id and prompt length, kill at the same time; pairing problems 0). backup vs
    recompute: faster on **3/3 crashes** (sign test p = 0.25) and **10/10 hit requests** (p = 0.002, but requests
    of one crash are not independent), stall saved 0.373 ± 0.4974 s per crash, recompute/backup = 3.23×.
    vs retry_prefill: 3/3, 10/10, 0.3602 ± 0.2846 s, 3.36×. vs backup_int8_lw: 3/3, 10/10, 0.0908 ± 0.3175 s, 1.57×.
    → consistent direction, still not significant over crashes (3 crashes); more seeds needed.
  - **Paired E4** (`results/lab/2026-11-27_e4_paired_*`): backup vs recompute with ONE decode instance: 2/3 crashes,
    5/10 requests, −0.5789 ± 4.1847 s → no difference (both wait for the ~26.5 s cold restart), as expected.
  - **Figures** `figures/2026-11-28_{e2,e4}_perrun_{stall_mean_s,slo_share}.png`: one point per run, mean as a line,
    same-seed points joined; checked by eye against `..._runs.csv`. 8-bit runs now get the 8-bit colour (before,
    `backup_int8_lw` was drawn in the fp16 colour). The 27 Nov bar figures are kept unchanged.
  - **Simulator load floor:** validate over 246 E1 rows not used for calibration: median |error| 9.5 % (old model)
    → **5.3 %**; 8-bit, n ≥ 4K, g = 32: 31.6 % → **3.7 %** (max 80.6 → 12.9 %). 16K layer-by-layer rows all within
    ~1.2 %. Remaining errors: n ≤ 2K up to +60.4 % (overhead O = 24 ms from 5 Oct too big; 10–20 ms absolute),
    g = 512 up to −40.0 %, fp16 all-at-once at 25 Gbit/s −30.0 %. `check`: all checks passed (with and without floor).
  - **S1 re-run (MODEL output):** cluster, MTBF 60 min, backup loss 0: mean stall recompute 0.668 s, backup 0.239 s,
    backup_lw 0.229 s, **backup_lw_int8 0.167 s** (27 Nov model: 0.147 s), split 0.198 s, restart 4.650 s; loss 1:
    all backup variants = recompute (0.668 s). Model at 16K/32K: 8-bit layer-by-layer no longer improves above
    ~10 Gbit/s (floor ~300 ms at 16K), as measured.
  - **Tests: 21 OK** (15 old + 6 new in `tests/test_paired_and_sim.py`), 68.3 s.
- **Files changed:** `ftserve/analyze.py` (new `paired`, `sign_test`), `ftserve/plots.py` (`crash`: per-run points,
  `--runs`, `style_of`, `pretty` labels), `sim/recovery_sim.py` (`loglog`, `LoadCost`, `--loadcost`, `split_at`,
  `validate`, checks), new `tests/test_paired_and_sim.py`, `PLAN.md` (G1 wording, gate outcomes, F2/F4 used, §0),
  `docs/DECISIONS.md` (D-13), `LOG.md`; new results `results/lab/2026-11-27_{e2,e4}_paired_{summary,requests}.csv`,
  `results/sim/2026-11-28_{validate_e1_1.5b,recovery_model_1.5b_e1calib_floor,cluster_1.5b_e1calib_floor_loss0,cluster_1.5b_e1calib_floor_loss1}.csv`;
  4 PNGs `figures/2026-11-28_*_perrun_*`.
- **Decision/Change:** **D-13** (quality judged vs recompute; E2 = F2 + F4; setup fixes kept; paired analysis by
  crash; per-run figures; simulator load floor). PLAN.md G1 wording changed accordingly.
- **Next:** lab: E2 seeds 4–9 (prompt given in chat 28 Nov), then `analyze paired` over all 9 seeds; laptop: report.


### 2026-11-28 13:14 | machine: laptop | by: Claude | type: CORRECTION
- **What:** Corrects the entry headed "2026-11-28 13:10 … type: CODE": "16K layer-by-layer rows all within ~1.2 %"
  holds for the **backup_fp16 / backup_int8** layer-by-layer rows (g = 32, link 1/10/25 Gbit/s: −1.2 … +0.5 %).
  The **split** rows at 16K are off by −12.2 % (10 Gbit/s, load 75 %) to −1.1 % (`results/sim/2026-11-28_validate_e1_1.5b.csv`).
- **Files changed:** `LOG.md`

### 2026-11-28 13:45 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: NOTE
- **What:** E2 extra seeds (lab prompt of 28 Nov) NOT started: GPU 0 busy with another user's job. Checked DistServe code availability and why we do not run it; added to docs/DISTSERVE_NOTES.md.
- **Command(s):** `nvidia-smi`; Windows `quser.exe`, PowerShell `Get-Counter "\GPU Process Memory(*)\Dedicated Usage"`, `tasklist.exe /FI "PID eq 18488"` (read-only); `curl https://api.github.com/repos/LLMServe/DistServe` and its README.
- **Result:** GPU 0: 3,363 MiB at 13:00 → 9,695 MiB at 13:45, all from one `python.exe` (PID 18488) in Windows session 2 = user `dc163` (disconnected, logged on 27 Nov 22:09). Not ours, not touched. E2 needs ~14.1 GB (27 Nov max 14,103 MiB) → does not fit. Today is Saturday (outside the Mon–Fri 3–5 PM slot). DistServe repo: Apache-2.0, 848 stars, last push 2025-04-06; README: "requires at least two GPUs", supports GPT-2/OPT/LLaMA2 only, SwiftTransformer C++ backend.
- **Files changed:** docs/DISTSERVE_NOTES.md (code-availability + "why not DistServe's code" block), LOG.md
- **Next:** start E2 seeds 4–9 (with warm-up) once GPU 0 is near 0 MiB and Devansh confirms.

### 2026-11-28 14:22 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: CORRECTION
- **What:** Corrects the entry above headed "2026-11-28 13:45": it was written at 14:22, and its last GPU reading (9,695 MiB) was taken at ~14:20, not 13:45.

### 2026-11-28 15:55 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** E2 extra seeds 4–9 (lab prompt of 28 Nov), same setup as 27 Nov (F2 sizes, F4 configs), plus a 20 s warm-up before each ref run; then all 9 seeds (27 Nov s1–3 + today s4–9) analysed together. GPU 0 became free at ~14:33 (the other user's PID 18488 had ended; see 13:45 entry). Run started 14:35, ended ~15:51.
- **Code change:** `ftserve/run_lab.sh` e2: optional `E2_WARMUP=<s>`: before each ref run, `pd_loadgen --policy backup` for that many seconds at the same load, seed 1000+s (different prompts, so the ref prompts cannot be in the prefill prefix cache), `--out lab/runs/e2_warmup`. Unset = as on 27 Nov. Checked: `bash -n`, 21 unit tests OK, warm-up command on mock servers.
- **Command(s):** (tmux session `e2`; `nvidia-smi` before launch: 0 MiB → `lab/runs/2026-11-28_e2_nvsmi_before.txt`)
  `E2_WARMUP=20 E2_MAXLEN=4352 E2_LENGTHS=1024,2048,4096 E2_TAGS='ref recompute retry_prefill backup backup_int8_lw' SEEDS='4 5 6 7 8 9' bash ftserve/run_lab.sh e2 2>&1 | tee lab/runs/2026-11-28_e2.log`
  GPU log: `nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv -l 5 > results/lab/2026-11-28_e2_gpumem.csv`
  Analysis: `python -m ftserve.analyze crash results/lab/2026-11-2[78]_e2_*_s?.csv --tag 2026-11-28_e2_all`;
  `python -m ftserve.analyze paired --ours backup results/lab/2026-11-2[78]_e2_*_s?.csv --tag 2026-11-28_e2_all`;
  `analyze compare <ref>.tokens.jsonl <policy>.tokens.jsonl --csv <policy>.csv` for every seed 1–9 × 4 policies → `results/lab/2026-11-28_e2_all_compare.txt`;
  `python -m ftserve.plots crash results/lab/2026-11-28_e2_all_summary.csv --out figures/2026-11-28_e2_all`
- **Versions:** git c22e78b + uncommitted run_lab.sh warm-up change; vLLM 0.31.0, torch 2.13.0, Python 3.12.15, driver 596.71, RTX A4000 (from the .meta.json files).
- **Result (today's 30 runs):** exit 0; every request `ok` in every run (109–143 requests per run); 3–8 hit requests per crash; 0 "NOT backed up/NOT saved" warnings in the prefill log; GPU max 14,403 MiB; 6 warm-up runs all ok (`lab/runs/e2_warmup/`).
- **Result (all 9 seeds, `results/lab/2026-11-28_e2_all_{summary,paired_summary}.csv`):**
  - Mean stall of hit requests: backup 0.2929 ± 0.1643 s; backup_int8_lw 0.3771 ± 0.1756 s; recompute 1.0833 ± 0.5713 s; retry_prefill 1.4332 ± 1.0417 s.
  - **Paired (unit = crash):** backup faster than recompute on **9/9 crashes, sign test p = 0.0039**, 38/39 hit requests, saves 0.7146 ± 0.3667 s per crash (baseline/ours mean ratio 3.53); vs retry_prefill 9/9, p = 0.0039, 39/39, saves 1.1224 ± 0.94 s (ratio 5.1); vs backup_int8_lw 9/9, p = 0.0039, 39/39, saves 0.084 ± 0.0533 s (ratio 1.37). → The 27 Nov "trend" (3/3, p = 0.25) is now significant.
  - Backup store peak: backup 2,060.68 MB, backup_int8_lw 1,020.15 MB, recompute 571.70 MB, retry_prefill 710.38 MB.
  - SLO share: backup 0.8249, int8_lw 0.8408, retry_prefill 0.8168, recompute 0.8007, **no-crash ref 0.7332** (lowest again).
  - Tokens vs no-crash ref (`2026-11-28_e2_all_compare.txt`): hit requests identical backup 41/42, int8_lw 40/42, recompute 41/43, retry_prefill 41/42. All requests ~96–97 % identical for every policy (also non-hit ones differ at ~3–4 %: batch composition changes greedy near-ties, as in D-13 point 1).
  - Pairing problems 6–7 per baseline, all in seeds 4–6: kill times identical (60.000–60.001 s), but neighbouring requests swap which decode instance they were routed to (e.g. seed 4: req 57 hit in backup, req 56 in recompute). `paired` compares only requests hit in both runs.
- **Surprise (explained, checked):** the warm-up did NOT fix the low ref SLO share. Prefix cache is not the cause (prefill log "Prefix cache hit rate" 0.0–0.9 % in every run). Cause: **all 3 instances share one GPU.** TTFT before 55 s is the same in all runs (mean over 9 seeds: ref 1.377 s, recompute 1.343 s, backup 1.363 s); after 65 s it drops to 0.918 / 0.927 s in crash runs (decode 1 is dead, prefill gets more GPU) but is 1.624 s in ref. → On this single-GPU setup, SLO share of crash runs vs the no-crash ref is NOT a fair comparison (a crash frees GPU time for prefill); comparisons between crash policies are fair (same crash). Say this in the report's limitations. The 27 Nov `[UNVERIFIED]` "cold start" guess in docs/LAB_DAY_2026-11-27.md §2.5 is wrong; this entry replaces it.
- **Files changed:** ftserve/run_lab.sh, LOG.md; new results `results/lab/2026-11-28_e2_{ref,recompute,retry_prefill,backup,backup_int8_lw}_s{4..9}.{csv,tokens.jsonl,timeline.csv,meta.json}`, `results/lab/2026-11-28_e2_{runs,summary}.csv` (script's own summary of seeds 4–9), `results/lab/2026-11-28_e2_all_{runs,summary,paired_requests,paired_summary}.csv`, `results/lab/2026-11-28_e2_all_compare.txt`, `results/lab/2026-11-28_e2_gpumem.csv`; figures `figures/2026-11-28_e2_all_{stall_mean_s,slo_share}.png`; warm-up outputs in `lab/runs/e2_warmup/` (not results).
- **Next:** step 4 (backup_10g, retry_prefill_10g, seeds 1–3) only if Devansh wants it (~25 min). Laptop: report E2 with the paired result + the single-GPU SLO caveat.

### 2026-11-28 16:20 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** Step 4 of the 28 Nov lab prompt: E2 configs `retry_prefill_10g` and `backup_10g` (emulated 10 Gbit/s link to the backup), seeds 1–3, same setup as 27 Nov (F2 sizes). Analysed together with the 27 Nov seeds 1–3 runs (same seeds = same prompts and crash time, other launch). Devansh committed+pushed 7c7e89c before this.
- **Code change:** `ftserve/run_lab.sh` e2: `E2_SKIP_ANALYSIS=1` = runs only. Reason: the built-in `analyze crash --tag ${D}_e2` would silently overwrite the committed `results/lab/2026-11-28_e2_summary.csv`, and its `compare` needs a same-day ref run (none for seeds 1–3 today). Instance logs of the 14:35 launch copied to `lab/runs/2026-11-28_e2_s4-9_{prefill0,decode1,decode2}.out` first (the new launch has the same name and overwrites them; the 15:55 entry cites the prefill log).
- **Command(s):** (tmux `e2g`, 16:00–16:17; `nvidia-smi` before: 0 MiB → `lab/runs/2026-11-28_e2_10g_nvsmi_before.txt`)
  `E2_SKIP_ANALYSIS=1 E2_MAXLEN=4352 E2_LENGTHS=1024,2048,4096 E2_TAGS='retry_prefill_10g backup_10g' SEEDS='1 2 3' bash ftserve/run_lab.sh e2 2>&1 | tee lab/runs/2026-11-28_e2_10g.log`
  GPU log → `results/lab/2026-11-28_e2_10g_gpumem.csv`.
  `F="results/lab/2026-11-28_e2_*10g_s?.csv results/lab/2026-11-27_e2_*_s?.csv"`;
  `python -m ftserve.analyze crash $F --tag 2026-11-28_e2_10g`; `python -m ftserve.analyze paired --ours backup_10gbps $F --tag 2026-11-28_e2_10g`;
  `analyze compare 2026-11-27_e2_ref_s$s.tokens.jsonl 2026-11-28_e2_{backup_10g,retry_prefill_10g}_s$s.tokens.jsonl --csv …` → `results/lab/2026-11-28_e2_10g_compare.txt`;
  `python -m ftserve.plots crash results/lab/2026-11-28_e2_10g_summary.csv --out figures/2026-11-28_e2_10g`
- **Versions:** git 7c7e89c + uncommitted run_lab.sh switch; vLLM 0.31.0, torch 2.13.0, Python 3.12.15, driver 596.71.
- **Result:** exit 0; all 6 runs every request ok; hit requests 6/1/4 (backup_10g) and 6/1/3 (retry_prefill_10g); 0 "NOT backed up/NOT saved"; GPU max 13,847 MiB; `emu_gbps` = 10.0 in the meta files.
  - Mean stall (3 seeds, `results/lab/2026-11-28_e2_10g_summary.csv`): backup_10gbps 0.3497 ± 0.4936 s; retry_prefill_10gbps 0.5429 ± 0.4357 s; (27 Nov, same seeds: backup local 0.1592, recompute 0.5323, retry_prefill 0.5194).
  - Paired (`…_e2_10g_paired_summary.csv`, ours = backup_10gbps): vs retry_prefill_10gbps faster on 3/3 crashes (p = 0.25), 10/10 hit requests, saves 0.1932 ± 0.3112 s per crash (ratio 1.79); vs recompute 3/3 (p = 0.25), 7/10 requests, saves 0.1825 ± 0.1368 s (ratio 1.6); vs local backup 0/3, i.e. the 10 Gbit/s link costs 0.1905 ± 0.3615 s per crash (ratio 0.52). → Same direction as E1 (at 10 Gbit/s the backup still beats recompute), but 3 crashes only: **trend, not significant** (smallest possible p with 3 crashes is 0.25).
  - Pairing problems 1: seed 3, request 44 was hit only in backup_10g (routing, as in the 15:55 entry); excluded from the pairs.
  - Tokens vs the 27 Nov ref: hit requests identical backup_10g 11/11, retry_prefill_10g 10/10; all requests 96–99 %.
  - Store peak per run identical to the 27 Nov backup runs (2187.62 / 1921.35 / 1564.47 MB): same prompts, and backups are held until the request ends; stalls differ, so the runs are not copies.
- **Files changed:** ftserve/run_lab.sh, LOG.md; new `results/lab/2026-11-28_e2_{backup_10g,retry_prefill_10g}_s{1,2,3}.{csv,tokens.jsonl,timeline.csv,meta.json}`, `results/lab/2026-11-28_e2_10g_{runs,summary,paired_requests,paired_summary}.csv`, `results/lab/2026-11-28_e2_10g_compare.txt`, `results/lab/2026-11-28_e2_10g_gpumem.csv`; figures `figures/2026-11-28_e2_10g_{stall_mean_s,slo_share}.png`.
- **Next:** none on the GPU. For significance at 10 Gbit/s, seeds 4–9 of the two 10g configs (~35 min) — only if Devansh asks.


### 2026-11-28 16:42 | machine: laptop | by: Claude | type: CODE
- **What:** Prepared the optional lab step "E2 at emulated 10 Gbit/s, seeds 4–9" (Devansh asked) and one combined
  E2 analysis for the report; fixed a flaky laptop test found while testing. Git `05682fb` + changes below.
- **Changes:**
  - `ftserve/run_lab.sh`: new `e2_final` (no GPU): collects every E2 crash run of every day directly in
    `results/lab/` (configs ref, recompute, retry_prefill, backup, backup_int8_lw, retry_prefill_10g, backup_10g;
    seeds 1–9), refuses if a config/seed has two runs, then `analyze crash` (tag `<date>_e2_final`), `analyze paired`
    with ours = backup (`…_local`) and ours = backup_10gbps (`…_10g`), `compare` vs the same seed's ref
    (`…_compare.txt`), `plots crash`. Runs from different days pair by seed (same prompts, arrivals, kill time; D-13).
  - `ftserve/plots.py` crash: each policy's run count `(n = k)` under its label (title no longer claims one n for all).
  - `ftserve/kvstore.py` `log_load`: each append holds a file lock (`msvcrt` on Windows, `fcntl.flock` on Linux);
    `find_load` skips a damaged line with a warning. **Why:** the full laptop suite failed twice
    (`test_recompute`: JSONDecodeError; then `test_backup` / `test_retry_prefill`: record not found; the warning showed
    the fragment `'1.4036293}
'`): two fake decode servers appended at the same offset on Windows and one record was
    overwritten. On Linux O_APPEND appends are atomic, and every lab check of 27–28 Nov found its load record
    (0 rows `as_expected = 0` in E1/E3), so **no lab result is affected**. The real connector uses the same function
    (`backup_connector.py` → `kvstore.log_load`), so the lab must re-run the unit tests after pulling.
- **Checks:** `e2_final` tested on a COPY of the 27–28 Nov E2 files in the scratchpad (repo results untouched): it
  reproduces `results/lab/2026-11-28_e2_all_paired_summary.csv` exactly (backup vs recompute 9/9 crashes, p = 0.0039,
  0.7146 ± 0.3667 s saved per crash; vs retry_prefill 1.1224 ± 0.94 s) and the step-4 10 Gbit/s pairs (3/3 crashes);
  42 compare blocks (4 local crash configs × 9 seeds + 2 × 3 seeds at 10 Gbit/s). Stress test: 8 processes × 200
  `log_load` calls → 1,600/1,600 lines parse. Unit tests: **21 OK, three full runs in a row**.
- **Files changed:** `ftserve/run_lab.sh`, `ftserve/plots.py`, `ftserve/kvstore.py`, `LOG.md`.
- **Next:** lab: `E2_SKIP_ANALYSIS=1 … E2_TAGS='retry_prefill_10g backup_10g' SEEDS='4 5 6 7 8 9' bash ftserve/run_lab.sh e2`,
  then `bash ftserve/run_lab.sh e2_final` (prompt given in chat).

### 2026-11-28 16:59 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Devansh (told Claude) | type: DECISION
- **What:** One-time exception to the git rule (CLAUDE.md §4), for 28 Nov only: Claude may commit AND push (a) a test file `lab/push_test_2026-11-28.txt` and (b) the results of the "10 Gbit/s E2 seeds 4–9 + e2_final" task, fixing errors if any. Devansh cached his GitHub login in memory (`git config --global credential.helper 'cache --timeout=21600'` + `git push`, typed by him); no token is stored on disk. The rule applies again after this task.
- **Files changed:** lab/push_test_2026-11-28.txt, LOG.md

### 2026-11-28 17:30 | machine: lab (CSELAB11-36, WSL2 Ubuntu-26.04) | by: Claude | type: RESULT
- **What:** E2 at emulated 10 Gbit/s made significant: configs `retry_prefill_10g` + `backup_10g`, seeds 4–9 (seeds 1–3 ran at 16:00), same setup as all E2 runs (F2 sizes); then `e2_final` (all E2 crash runs of 27–28 Nov, paired by seed). Lab prompt of 28 Nov ~16:50.
- **Checks first:** hostname CSELAB11-36; GPU 0: 0 MiB, 0 %; `python -m unittest discover -s tests -t .` → 21 tests OK (with the new `fcntl.flock` in `kvstore.log_load`). Instance logs of the 16:00 launch copied to `lab/runs/2026-11-28_e2_10g_s1-3_{prefill0,decode1,decode2}.out` (same launch name, would be overwritten).
- **Command(s):** (tmux `e2h`, 16:52–17:23; `nvidia-smi` before → `lab/runs/2026-11-28_e2_10g_s4-9_nvsmi_before.txt`)
  `E2_SKIP_ANALYSIS=1 E2_MAXLEN=4352 E2_LENGTHS=1024,2048,4096 E2_TAGS='retry_prefill_10g backup_10g' SEEDS='4 5 6 7 8 9' bash ftserve/run_lab.sh e2 2>&1 | tee lab/runs/2026-11-28_e2_10g_s4-9.log`
  GPU log every 5 s → `results/lab/2026-11-28_e2_10g_s4-9_gpumem.csv`.
  `bash ftserve/run_lab.sh e2_final 2>&1 | tee lab/runs/2026-11-28_e2_final.log` (no GPU).
- **Versions:** git b7aaa36 (the runs; 125c24d = only the push test + LOG, no code); vLLM 0.31.0, torch 2.13.0, Python 3.12.15, driver 596.71, RTX A4000; `emu_gbps` = 10.0 in the meta files.
- **Result (runs):** exit 0; all 12 runs every request ok (109–143 per run); hit requests per crash 3–8; 0 "NOT backed up/NOT saved"; GPU max 14,149 MiB.
- **Result (`e2_final`):** "9 seeds" for every config (ref, recompute, retry_prefill, backup, backup_int8_lw, retry_prefill_10g, backup_10g).
  - **backup_10gbps vs recompute** (`results/lab/2026-11-28_e2_final_10g_paired_summary.csv`): faster on **9/9 crashes, sign test p = 0.0039**; 34/38 hit requests; saves **0.5491 ± 0.3423 s per crash**; baseline/ours ratio **2.03**; pairing problems 10.
  - **backup_10gbps vs retry_prefill_10gbps:** faster on **9/9 crashes, p = 0.0039**; 38/38 hit requests; saves **0.9533 ± 0.9353 s per crash**; ratio **2.8**; pairing problems 10.
  - Other 10g pairs: vs local backup 0/9 (the 10 Gbit/s link costs 0.1961 ± 0.0785 s per crash, ratio 0.59; p = 0.0039); vs local backup_int8_lw 1/9 (p = 0.0391, −0.1103 ± 0.0755 s, ratio 0.78; not like-for-like: int8_lw is loaded locally); vs retry_prefill (local) 9/9, 0.9466 ± 0.9407 s, ratio 2.81.
  - Local pairs (`…_e2_final_local_paired_summary.csv`) reproduce the 15:55 entry exactly (backup vs recompute 9/9, 0.7146 ± 0.3667 s, ratio 3.53; vs retry_prefill 1.1224 ± 0.94 s, ratio 5.1) plus backup vs retry_prefill_10gbps 9/9, 1.127 ± 0.9355 s, ratio 5.1.
  - Mean stall of hit requests, 9 seeds each (`…_e2_final_summary.csv`): backup 0.2929 ± 0.1643 s; backup_int8_lw 0.3771 ± 0.1756; **backup_10gbps 0.489 ± 0.1988**; recompute 1.0833 ± 0.5713; retry_prefill 1.4332 ± 1.0417; retry_prefill_10gbps 1.4342 ± 1.0107. Store peak backup_10gbps 2,072.43 MB.
  - **Pairing problems** (9–10 for the 10g pairs): checked by request id — all are routing swaps between the two decode instances (e.g. seed 4: 49/53/57 hit in backup_10g, 48/52/56 in recompute), in seeds 3–6 only; kill times within 0.0015 s; 0 prompt-length mismatches among paired requests. Only requests hit in both runs are paired.
  - **compare totals, hit requests identical to the same seed's ref** (`…_e2_final_compare.txt`, 9 seeds each): backup 41/42, backup_int8_lw 40/42, backup_10g 41/43, recompute 41/43, retry_prefill 41/42, retry_prefill_10g 42/43. All requests 1,019–1,027 / 1,060 for every policy (greedy near-ties, D-13 point 1).
  - Figures: `figures/2026-11-28_e2_final_{stall_mean_s,slo_share}.png` (n = 9 under every label).
- **End checks:** tmux session closed; `nvidia-smi` 0 MiB; no vllm / pd_loadgen / nvidia-smi logger process of ours left.
- **Files changed:** LOG.md; new `results/lab/2026-11-28_e2_{backup_10g,retry_prefill_10g}_s{4..9}.{csv,meta.json,timeline.csv,tokens.jsonl}`, `results/lab/2026-11-28_e2_10g_s4-9_gpumem.csv`, `results/lab/2026-11-28_e2_final_{runs,summary,local_paired_requests,local_paired_summary,10g_paired_requests,10g_paired_summary}.csv`, `results/lab/2026-11-28_e2_final_compare.txt`, `figures/2026-11-28_e2_final_{stall_mean_s,slo_share}.png`.
- **Git:** committed and pushed by Claude under the one-time exception of the DECISION entry above (28 Nov); the normal rule applies again after this.
- **Next:** none on the GPU. Laptop: report E2 from the `e2_final` files.
