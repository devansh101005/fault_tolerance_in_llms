# Open questions

Move an item to "Resolved" (with date and answer) once it is answered, and log it.

## To ask the advisor (Dr. Archit Somani)

- [ ] Are the 12 Oct initial results (simulation + 2-GPU baseline) enough to proceed?
- [ ] More GPUs for L2/L3 — ideally on 2+ separate servers? When?
- [ ] Focus: working prototype, or simulation study with small real validation?
- [ ] Should the final report title change from the Byzantine title on the proposal form?
- [ ] If results are good, which venue: SSS / IEEE MCSoC (his usual venues) or a
      systems/ML workshop like EuroMLSys?

## To ask the lab in-charge (Kalu sir)

- [ ] Permission to start and kill my own processes for failure experiments (used since 5 Oct,
      never explicitly confirmed).
- [ ] How many lab PCs have NVIDIA GPUs, which models / memory? (`docs/LAB_HARDWARE.md` §8.4)
- [ ] Network speed between lab PCs (this PC: 1 Gbps NIC), same switch/subnet (10.58.0.0/22)?
- [ ] Can 2–3 PCs be allotted officially, at the same time, for multi-machine experiments?
- [ ] Allowed to add a Windows firewall rule for a test port / switch WSL to mirrored networking?

## Facts to verify


- [ ] Survey paper — fully or partly read? (`PROJECT_CONTEXT.md` §4)
- [ ] GhostServe — full title, authors, link.
- [ ] DéjàVu, DistServe, KevlarFlow — links in `RELATED_WORK.md`.
- [ ] Sept 2026 autoscaling paper — exact arXiv ID.
- [ ] EuroMLSys 2027 deadline.
- [ ] TaiChi code availability (needed only for fallback F2).
- [ ] vLLM pull request on P/D failure handling — number and status. (Partly answered 12 Oct:
      installed vLLM 0.31.0 has `kv_load_failure_policy` = fail | recompute and a NIXL KV lease of
      30 s, from its source code; the PR itself not checked.)
- [ ] Real TCP throughput / RTT between two lab PCs (run `lab/net_bench.py` once a 2nd PC is available).
- [ ] Does NIXL/UCX (or Mooncake over TCP) work inside WSL2? Needs an install — Devansh decides.

## Resolved

- 2026-10-02 — Direction approved by advisor ("Yes, go ahead and proceed with this").
- 2026-10-03 — Review moved to Mon 12 Oct, 10:30 AM. GPU request: 2 GPUs, 3–5 PM, via Kalu sir.
- 2026-10-05 — LUMEN `Where` column filled from the arXiv v1 PDF (Claude). Two corrections: §3 numbers are simulated; 4-worker prototype = Qwen3-32B on 2 GPUs/worker. Devansh to spot-check.
- 2026-10-05 — Kalu sir granted **1 GPU**, Mon–Fri 3–5 PM (requested 2).
- 2026-10-05 — Lab PC: Dell Precision 3680, Windows 11 Enterprise, **1× NVIDIA RTX A4000 16 GB** (driver 596.71, CUDA 13.2), 32 GB RAM, WSL not installed, wired IP 10.58.0.53 (SNU.IN). One machine, one GPU.
- 2026-10-05 — SSH is not allowed for UG students → work directly on the lab PC. Devansh has an admin PowerShell; installing WSL2 himself.
- 2026-10-12 — Lab GPU index: **0** (the only CUDA GPU in the PC). Access: directly at the lab PC
  (Windows user dp312, WSL2 Ubuntu-26.04). Internet works from WSL (apt, uv, Hugging Face downloads
  since 5 Oct). Full hardware facts: `docs/LAB_HARDWARE.md` (PC is a Dell Precision 3660, 1 Gbps NIC,
  no RDMA, 1 × RTX A4000 PCIe Gen4 ×16).
