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

- [ ] 2 GPUs, 3–5 PM — confirmed? Which GPU indices?
- [ ] Login / access method for the lab machine.
- [ ] Is internet access allowed (for pip, Hugging Face, Claude Code login)?
- [ ] Permission to start and kill my own processes for failure experiments.

## Facts to verify

- [ ] Lab GPU model and memory (A100 40 GB or 80 GB? earlier described as "32 GB",
      which would suggest V100) — check with `nvidia-smi`.
- [ ] Are the lab GPUs in one server or several?
- [ ] Survey paper — fully or partly read? (`PROJECT_CONTEXT.md` §4)
- [ ] GhostServe — full title, authors, link.
- [ ] DéjàVu, DistServe, KevlarFlow — links in `RELATED_WORK.md`.
- [ ] Sept 2026 autoscaling paper — exact arXiv ID.
- [ ] EuroMLSys 2027 deadline.
- [ ] TaiChi code availability (needed only for fallback F2).
- [ ] vLLM pull request on P/D failure handling — number and status.

## Resolved

- 2026-10-02 — Direction approved by advisor ("Yes, go ahead and proceed with this").
- 2026-10-03 — Review moved to Mon 12 Oct, 10:30 AM. GPU request: 2 GPUs, 3–5 PM, via Kalu sir.
- 2026-10-05 — LUMEN `Where` column filled from the arXiv v1 PDF (Claude). Two corrections: §3 numbers are simulated; 4-worker prototype = Qwen3-32B on 2 GPUs/worker. Devansh to spot-check.
