# Gap check: fault tolerance for prefill/decode-disaggregated serving across machines

**Claim we want to make:** no peer-reviewed system provides fault tolerance (recoverable KV state) for
prefill/decode-disaggregated LLM serving across machines.

This file records **what was checked, how, and with what result**, so the claim in the email, mid-term report
and slides is backed by a dated record. Re-run before the final report (28 Nov).

---

## Check of 12 Oct 2026 (by Claude, laptop)

**Method:**
- Downloaded each venue's official accepted-papers / program page.
- Kept titles matching: fault, failure, resilien-, recover-, reliab-, checkpoint, disaggregat-, prefill, KV / KV cache,
  serving, LLM inference.
- Read the abstracts of borderline titles where they were available.
- **Limit:** a title filter can miss a paper whose title doesn't mention these words. Abstract-level checks were done
  only where noted.

| Venue | Source | Papers | Result |
|---|---|---|---|
| **OSDI 2026** | usenix.org/conference/osdi26/technical-sessions | 137 titles | No KV fault tolerance for P/D serving. Abstracts read for 3 borderline titles: **EcoServe** ("Efficient LLM Serving on Commodity GPU Clusters…": partial disaggregation, efficiency), **"Revisiting Pipeline Parallelism for LLM Serving"** (efficiency), **OpenTela** (fault-tolerant *service discovery* via CRDT gossip for HPC clusters: control plane, not KV state). Fault-tolerance papers are for training: TrainMover, RobustRL. |
| **USENIX ATC 2026** | sigops.org/s/conferences/atc/2026/accepted.html (ATC 2026 is listed on sigops.org; usenix.org/conference/atc26 returns 404) | ~250 text lines, titles + authors only | Titles only. P/D papers are about efficiency: ATP (P/D scheduling), ELDR (decode routing for MoE), HKVQ (KV quantization), InfiniLoRA. Fault-tolerance titles are other topics: MoECatch (MoE checkpointing), Starfish (far memory), FLASH (confidential-GPU checkpoint), δSandbox (agent sandbox). **Abstracts not public / not found:** "Model-as-a-Service in the Wild: Characterizing Production LLM Inference Clusters at Scale", "IgniteServe" (serving cold starts). Re-check when the proceedings appear. |
| **SOSP 2025** | sigops.org/s/conferences/sosp/2025/accepted.html | accepted list | Titles only. Serving papers (Aegaeon, DiffKV, IC-Cache, Jenga, Pie, PrefillOnly) are efficiency. Fault tolerance: **PhoenixOS** ("Concurrent OS-level GPU Checkpoint and Restore with Validated Speculation"; generic GPU process checkpointing, **relevant related work, read its abstract next**), "Optimistic Recovery … Partial Process State Preservation", Mycroft (training). |
| **ASPLOS 2026** | asplos-conference.org/asplos2026/program/ | full program | Titles only. P/D papers are efficiency: TPLA, SwiftSpec, "Prefill-decode Multiplexing". Session 9C "Reliability & Fault Tolerance" has no LLM-serving KV paper. |
| **SOSP 2026** | sigops.org/s/conferences/sosp/2026/accepted.html | — | **Not counted.** The page is titled "SOSP 2026" but lists papers we recognise as SOSP 2024 (LoongServe, PowerInfer, ReCycle, Apparate); it looks like a placeholder. Re-check later. |

Carried over from the handoff (checked 12 Oct by the other chat, not re-done here): NSDI 2026, EuroSys 2026, FAST
2026, SOSP 2025 titles, vLLM / llm-d docs, NVIDIA Dynamo, 2026 P/D arXiv papers, KV-cache survey (2607.02574).

**Verdict (12 Oct 2026):**
- **No peer-reviewed paper found** that provides fault tolerance for P/D-disaggregated serving across machines.
- Strength of the evidence:
  - OSDI '26: borderline abstracts read.
  - ATC '26, SOSP '25, ASPLOS '26: title level only.
- Also relevant: DistServe (OSDI '24, §4.3) leaves it as future work, and GhostServe (MLSys '26, §8) calls it "an open question".

## Citation counts (Semantic Scholar API, 12 Oct 2026)

| Paper | Venue (per Semantic Scholar) | Citations |
|---|---|---|
| vLLM / PagedAttention | SOSP 2023 | 9,007 |
| DistServe | OSDI 2024 | **1,075** |
| Splitwise | ISCA | 1,015 |
| Sarathi-Serve | OSDI 2024 | 899 |
| Mooncake | listed as ACM Transactions on Storage (FAST '25 paper per handoff) | 298 |
| DéjàVu | ICML 2024 | 85 |
| KevlarFlow | arXiv | 5 |
| FailSafe (= RaidServe per handoff) | arXiv | 3 |
| AnchorTP | arXiv | 3 |
| GhostServe | arXiv entry (MLSys 2026 per its PDF) | 2 |
| LUMEN | arXiv | 1 |

Reading: DistServe is a heavily cited, peer-reviewed base. The fault-tolerance papers are all recent (2025–26) with few
citations, which is consistent with an area that is still open.

## Still to do

- Read the abstract of PhoenixOS (SOSP '25); it's possibly related work on GPU checkpoint/restore.
- Re-check ATC '26 abstracts ("Model-as-a-Service in the Wild", IgniteServe) once the proceedings are online.
- Re-check SOSP 2026 when a real list is published.
- Weekly arXiv check: "fault tolerance" + "disaggregated" + "LLM serving".
- Found while searching (not yet read): "Enhancing reliability in AI inference services: An empirical study on real
  production incidents" (arXiv 2511.07424), a possible motivation source.

---

## Adjacent areas screened, 12 Oct 2026 (papers read: abstract, setup, mechanism, results)

Judged with the handoff rule (§4): peer-reviewed top venue / credible group / code / setup justified / preprints only
as labelled related work.

### MoE expert-parallel serving fault tolerance (nearest neighbour to our topic)

| Paper | Venue | Group | Code | Setup | What it does for failures | Rule verdict |
|---|---|---|---|---|---|---|
| **EEP**, "Surviving Partial Rank Failures in Wide Expert-Parallel MoE Inference" (arXiv 2605.10670, May 2026) | arXiv preprint | Tsinghua (corresp. M. Zhang) + ByteDance, Alibaba Cloud, JD.com, Approaching AI, Georgia Tech | Builds on SGLang + Mooncake; own code not linked | 6 nodes × 8 NVIDIA GPUs (**GPU model not stated**), 400 Gbps RoCE; DeepSeek-V3 671B; **2-prefill / 4-decode P/D deployment** | Treats EP membership as mutable: repairs connectivity and expert coverage after a rank failure, without a full restart. 11 s pause + 8 s reintegration, vs 348 s unavailable with full restart; ≤4.4% overhead vs DeepEP. Assumes failures are detected by timeouts and a majority of ranks stays up. No KV backup of in-flight requests found in the text. | Preprint, strong group, setup partly unstated → **related work, labelled preprint**. **Closest competitor:** fault tolerance inside a P/D deployment, but for EP rank membership, not a KV copy from prefill. |
| **TARRAGON**, "Making MoE-based LLM Inference Resilient with Tarragon" (arXiv 2601.01310, Jan 2026) | arXiv preprint | UC Riverside, Cisco Research, U. Kentucky | "We will open-source" (not yet) | GCP A3 Ultra nodes (16 GPUs for the vLLM baselines; 3 nodes for the KV checkpoint test); Mixtral-8×7B; baseline MegaScale-Infer | Attention workers vs expert workers = separate failure domains. Async incremental **KV checkpointing to an external checkpoint store over RDMA**, per-request restore; shadow experts. Stalls ~64 s → 0.3–0.4 s (160–213×); ≤2.8% overhead. States: **prefill failures are cheap; decode-time failures dominate recovery cost** (§2.2). | Preprint, small model, no code → **related work, labelled preprint**. Useful **motivation quote** for focusing on decode failures. |
| **ReviveMoE** (arXiv 2602.21140, Feb 2026) | arXiv preprint | Huawei Technologies (Canada, China) + Simon Fraser | No | DeepSeek-V3 on Huawei CloudMatrix384 (Ascend NPUs); in production Huawei Cloud MaaS (xDeepServe) | Recovers without restarting the instance; migrates requests and **recomputes their KV** (keeps prompt + decoded tokens). Recovery 83.1 s → 10.2 s (−87.8%). Supports MoE–attention disaggregation (not prefill/decode). | Preprint but **production use** → related work, labelled preprint. No KV backup. |

Not papers (cite only as "documentation / blog"): vLLM "Elastic Expert Parallelism" blog (May 2026), Anyscale "DP group
fault tolerance" blog.

**Effect on our gap:**
- None of these keeps the **prefill-side KV copy** as a backup for **decode failures across machines**. The gap still holds.
- **But:** fault tolerance for disaggregated MoE serving is **very active in 2026** (Tsinghua/ByteDance/Alibaba, Huawei, UCR). Check it weekly, and cite EEP and TARRAGON as the nearest work.

### Verifiable / Byzantine-tolerant decentralized inference

| Work | Venue / type | Group | Code | Setup | Verdict |
|---|---|---|---|---|---|
| **VeriLLM** (arXiv 2509.24257 v4, Jan 2026) | arXiv preprint (venue field is a template placeholder "arxiv '26") | Gradient (company) + UIUC, Emory, OSU, PKU, NUS | Not found | **One model** (Qwen2.5-7B, "additional models are forthcoming") on a Mac M4 and an RTX 5090; global honest-majority assumption | Fails rules 1, 3, 4 → related work only |
| **DeepProve** (IACR ePrint 2026/1112) | **ACM CCS 2026** (ePrint note: "Published elsewhere. Minor revision. CCS 2026") | Gailly, Hishon-Rezaizadeh, …, Papadopoulos, Papamanthou, …, Y. Zhang | Not checked | GPT-2 and Gemma 3 (per abstract). Full PDF blocked (HTTP 403), so the setup is not checked | Peer-reviewed, but a **cryptography (zero-knowledge proof) paper**, not distributed systems. Poor fit for our advisor's ask. |
| LOGIC (inference.net) | Vendor blog | — | — | — | Not a paper |
| ODSI | IETF Internet-Draft (Mar 2026) | — | — | — | Not peer-reviewed; a draft spec |

**Verdict:** this direction matches the original Byzantine proposal theme, but its strongest work is cryptography (CCS),
and the systems side is preprints and blogs. **Not recommended** as a new base; mention only if the advisor asks.

Citation counts for these four arXiv papers: not retrieved (Semantic Scholar rate limit, 12 Oct).
