# Related work

Status column: **Read** = Devansh has read it; **Skimmed** = key sections only;
**Cited** = known from search/abstract only, must be read before citing in detail.
Update this table as papers get read.

## Core (directly relevant to our idea)

| Paper | Venue | Link | What it does | Relevance | Status |
|---|---|---|---|---|---|
| LUMEN (Cao, Lee et al.) | arXiv 2606.17787, 2026 | https://arxiv.org/abs/2606.17787 | Load-aware KV checkpointing, recovery routing, speculative recovery | Our direct baseline; gaps G1–G3 | Skimmed `[UPDATE]` |
| DéjàVu (Strati et al.) | ICML 2024 | `[ADD LINK]` | KV-cache streaming to a fixed neighbour for fault tolerance (pipeline-parallel serving) | Fixed-neighbour baseline | Cited |
| GhostServe | MLSys 2026 | `[ADD LINK]` | Fault tolerance for LLM serving | States FT for split prefill/decode is an open question | Cited; `[ADD AUTHORS + TITLE]` |
| KevlarFlow | 2026 | `[ADD LINK]` | Recovery for pipeline-parallel serving | Related recovery work | Cited |
| DistServe (Zhong et al.) | OSDI 2024 | `[ADD LINK]` | Splits prefill and decode onto different GPUs | Defines split serving | Cited |

## Serving background

| Paper | Venue | What it does | Status |
|---|---|---|---|
| vLLM / PagedAttention (Kwon et al.) | SOSP 2023 | Paged KV cache, continuous batching | Read |
| Orca (Yu et al.) | OSDI 2022 | Iteration-level scheduling | Read |
| FastServe | arXiv 2023 | Preemptive MLFQ scheduling | Skimmed |
| Sarathi-Serve (Agrawal et al.) | OSDI 2024 | Chunked prefill; LUMEN builds on this style of scheduling | To read |
| Mooncake | FAST 2025 | KV-cache-centric disaggregated serving with global cache pool | Cited |
| Vidur | MLSys 2024 | LLM inference simulator (LUMEN extended it) | To read if we simulate at scale |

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
BlitzScale, KV-Lingo (arXiv 2609.32610).

## Reading order before the final report

1. vLLM / PagedAttention (re-read)
2. Sarathi-Serve
3. DistServe
4. DéjàVu
5. LUMEN (full, filling in the `Where` column in LUMEN_NOTES.md)
6. GhostServe
