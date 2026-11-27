# Related work

Last updated: 2026-10-20. Base paper changed from LUMEN to **DistServe** on 12 Oct (D-10);
novelty add-on chosen on 20 Oct (D-11).

Status column: **Read** = Devansh has read it; **Skimmed** = key sections only;
**Cited** = known from search/abstract only, must be read before citing in detail;
**Claude-read** = Claude read the relevant sections (see the linked notes), Devansh still to read.
Update this table as papers get read.

**Paper rule** (`docs/HANDOFF_2026-10-20.md` §4): base paper peer-reviewed at OSDI/SOSP/NSDI/EuroSys/
ATC/FAST/ASPLOS; MLSys/ICML/SIGCOMM fine as supporting; arXiv preprints only as related work,
**labelled "preprint"**.

## Base paper

| Paper | Venue | Link | What it does | Relevance | Status |
|---|---|---|---|---|---|
| **DistServe** (Zhong et al.; PKU, StepFun, UCSD) | **OSDI 2024** | https://www.usenix.org/conference/osdi24/presentation/zhong-yinmin · arXiv 2401.09670 · code github.com/LLMServe/DistServe | Splits prefill and decode onto different instances; pull-based KV transfer; placement for goodput | §4.3 leaves fault tolerance as future work ("fault propagation"). Notes: `docs/DISTSERVE_NOTES.md` | Claude-read |

## Core related work — fault tolerance for LLM serving

| Paper | Venue | Link | What it does | Relevance | Status |
|---|---|---|---|---|---|
| GhostServe (UCF) | MLSys 2026 (oral) | arXiv 2605.00831 · code github.com/project-ghostserve/26mlsys-AE-GhostServe | Erasure-coded KV parity in host DRAM; single node, tensor parallelism | §8: FT for prefill/decode workers "remains an open question" | Claude-read |
| RaidServe (arXiv name *FailSafe*; Stanford) | MLSys 2026 (oral) — per handoff, `[venue not re-checked by Claude]` | arXiv 2511.14116 | Proactive KV backup + cyclic placement across GPUs of one node | Single node; no P/D. **Cite as RaidServe, not FailSafe.** | Cited |
| DéjàVu (Strati et al.; ETH + MSR) | ICML 2024 | arXiv 2403.01876 | Prompt-token disaggregation + KV replication to worker (x+1)%N (§4.2.3) | FT evaluated only without disaggregation (§5.2.3); no prompt-side backup; uncompressed | Claude-read (§3, §4.2, §5.2.3) |
| Mooncake (Moonshot AI + Tsinghua) | FAST 2025 (Best Paper) — per handoff | arXiv 2407.00079 | Production P/D disaggregation + KV pool | P/D is real in production; no node-level FT | Cited |

## Supporting work for the add-on (D-11)

| Paper | Venue | Link | What it does | How we use it | Status |
|---|---|---|---|---|---|
| CacheGen (UChicago-led) | SIGCOMM 2024 | arXiv 2310.07240 | KV compression + streaming for network loading; 3.5–4.3× smaller | Basis for compressed backups (we use simple 8-bit first) | Cited |
| Cake, "Compute Or Load KV Cache? Why Not Both?" (U. Michigan) | ICML 2025 | arXiv 2410.03065 | Compute from the front, load from the back, meet in the middle; 2.6× lower TTFT | Basis for load-and-recompute restore | Cited |
| HCache (Tsinghua) | EuroSys 2025 | arXiv 2410.05004 | Restore from hidden states | **Rejected:** MHA only (its §7); our GQA models make it worse | Claude-read (§6, §7) |

## Other serving systems (background and alternatives)

| Paper | Venue | What it does | Status |
|---|---|---|---|
| vLLM / PagedAttention (Kwon et al.) | SOSP 2023 | Paged KV cache, continuous batching | Read |
| Orca (Yu et al.) | OSDI 2022 | Iteration-level scheduling | Read |
| Sarathi-Serve (Agrawal et al.) | OSDI 2024 | Chunked prefill (the colocated alternative to P/D) | To read |
| Splitwise | ISCA 2024 | P/D split on different hardware | Cited |
| Llumnix (Alibaba) | OSDI 2024 | Live migration of requests + KV | Cited (alternative direction) |
| SpotServe (CMU + PKU) | ASPLOS 2024 | Serving on preemptible instances; github.com/hsword/spotserve | Cited (follow-ups not checked) |
| ServerlessLLM | OSDI 2024 | Fast model loading / cold start | Cited (old fallback idea) |
| BlitzScale | OSDI 2025 | Fast scaling / model loading | Cited (old fallback idea) |
| PhoenixOS | SOSP 2025 | OS-level GPU checkpoint/restore | Cited — abstract still to read |
| FastServe | arXiv 2023 | Preemptive MLFQ scheduling | Skimmed |
| Vidur | MLSys 2024 | LLM inference simulator | To read if we simulate at scale |

## Preprints (related work only — always label "preprint")

| Paper | Link | One line |
|---|---|---|
| LUMEN (CUHK) | arXiv 2606.17787 | Load-aware KV checkpointing; **former base paper, rejected 12 Oct** (`docs/LUMEN_NOTES.md`) |
| KevlarFlow | arXiv 2601.22438 | Background KV replication to other nodes, pipeline-parallel |
| AnchorTP | arXiv 2511.11617 — **accepted at DATE '26** (arXiv comment, checked 20 Oct; not a top systems venue) | Single-node elastic TP; KV kept by a daemon |
| EEP (Tsinghua + ByteDance, Alibaba, …) | arXiv 2605.10670 | Survives rank failures in expert-parallel MoE serving in a P/D deployment — **closest competitor** |
| TARRAGON (UC Riverside, Cisco, …) | arXiv 2601.01310 | MoE inference: async KV checkpoints over RDMA; "decode failures dominate" |
| ReviveMoE (Huawei) | arXiv 2602.21140 | Production MoE recovery by recomputing KV |
| Concordia | arXiv 2606.23521 | Delta checkpointing of GPU state, single machine |
| Bounded-State Restoration | arXiv 2608.17826 | Bounded memory for restoring external KV state |
| SplitZip | arXiv 2605.01708 | Lossless KV compression for P→D transfer (≤1.32×) |
| SpectrumKV | arXiv 2606.08635 | Mixed-precision KV transfer; Qwen2.5-7B fails at INT4 |

## Distributed systems / training background

| Paper | Venue | Status |
|---|---|---|
| Ray (Moritz et al.) | OSDI 2018 | Read |
| PyTorch Distributed (Li et al.) | VLDB 2020 | Read |
| Alpa (Zheng et al.) | OSDI 2022 | Read |
| Communication-Efficient Large-Scale Distributed DL: A Comprehensive Survey | arXiv 2024 | `[CONFIRM read status]` |
| The Hadoop Distributed File System (Shvachko et al.) | MSST 2010 | Cited — rack-aware replica placement |

## Checked and ruled out as our topic (see PROJECT_CONTEXT.md §6)

TaiChi (arXiv 2508.01989), BanaServe, KVFlow (NeurIPS 2025), Helix (ASPLOS 2025),
HexGen, HexGen-2, ThunderServe, Mélange, WarmServe, SageServe, TokenScale,
KV-Lingo (arXiv 2609.32610). Verifiable inference (VeriLLM preprint, DeepProve CCS 2026) — see `GAP_CHECK.md`.

## Reading order before the final report

1. DistServe (full; with `docs/DISTSERVE_NOTES.md`)
2. vLLM / PagedAttention (re-read)
3. Sarathi-Serve
4. GhostServe
5. DéjàVu
6. CacheGen, Cake (the parts on compression and the compute/load split)
7. RaidServe, Mooncake
