# Open questions

Move an item to "Resolved" (with date and answer) once it is answered, and log it.

## To ask the advisor (Dr. Archit Somani)

- [ ] **New dates** for the final report, supervisor end-term evaluation and panel (changed; Devansh,
      23 Nov — new dates not known). Plan depends on it (PLAN.md §5 vs §6 short track).
- [ ] Feedback on the mid-term report + deck sent ~20 Oct (no reply as of 23 Nov).
- [ ] OK with the Phase-1 design (D-12): single PC, other machine emulated by a paced link,
      multi-machine as Phase 2?

- [ ] **Is DistServe (OSDI '24) OK as the new base paper?** (D-10; not asked yet — ask with the
      mid-term report.)
- [ ] Exact mid-term report deadline ("before ~21 Oct", said on 19 Oct) — also check Blackboard.
- [ ] Is the add-on (D-11: compressed backups + load/recompute restore) enough novelty? (Also show the
      PhD researcher.)
- [ ] More GPUs — ideally 2–3 PCs at the same time slot? When?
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
- [ ] Sept 2026 autoscaling paper — exact arXiv ID.
- [ ] EuroMLSys 2027 deadline.
- [ ] TaiChi code availability (needed only for fallback F2).
- [ ] vLLM pull request on P/D failure handling — number and status. (Partly answered 12 Oct:
      installed vLLM 0.31.0 has `kv_load_failure_policy` = fail | recompute and a NIXL KV lease of
      30 s, from its source code; the PR itself not checked.)
- [ ] Real TCP throughput / RTT between two lab PCs (run `lab/net_bench.py` once a 2nd PC is available).
- [ ] Does NIXL/UCX (or Mooncake over TCP) work inside WSL2? Needs an install — Devansh decides.
- [ ] (20 Oct) How fast is vLLM's `ExampleConnector` (files in `shared_storage_path`) with a RAM
      folder `/dev/shm`? Fallback F1.
- [ ] (20 Oct) Does `tensor.to(torch.float8_e4m3fn)` work on the A4000 (Ampere) in our torch? INT8
      works in plain torch regardless.
- [ ] (20 Oct) Do 8-bit KV backups change Qwen2.5-1.5B outputs after restore? (quality check, W3)
- [ ] (20 Oct) Hypothesis: a decode crash spreads to prefill in vLLM (held KV for up to the 30 s
      lease fills prefill memory). Measure in W2 before claiming.
- [ ] (20 Oct) Where does the WSL virtual disk live (C: has ~135 GB free)?
- [ ] RaidServe = FailSafe at MLSys 2026 — confirm on the MLSys 2026 proceedings page (arXiv
      2511.14116 has no venue in its comments field).
- [ ] Mooncake at FAST 2025 — confirm on the USENIX page (arXiv 2407.00079 lists no venue).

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
- 2026-10-12 — "Are the 12 Oct initial results enough to proceed?" → **No**: the review went badly and
  the advisor rejected LUMEN as base paper (LOG 2026-10-12 13:00). Base changed to DistServe (D-10).
- 2026-10-12 — GhostServe: "GhostServe: A Lightweight Checkpointing System in the Shadow for
  Fault-Tolerant LLM Serving", MLSys 2026, arXiv 2605.00831. Links for DéjàVu, DistServe, KevlarFlow
  now in `RELATED_WORK.md` (20 Oct).
- 2026-10-19 — CSD438 course-project exemption: withdrawn; Devansh does the CSD438 project too.
- 2026-10-20 — vLLM P/D failure handling: `kv_load_failure_policy` fail | recompute confirmed in the
  vLLM disaggregated-serving guide (29 Sep 2026); related PR #12723 (merged 8 Feb 2025) fixed prefill
  KV-buffer build-up blocking other prefills. See `GAP_CHECK.md` (20 Oct).
