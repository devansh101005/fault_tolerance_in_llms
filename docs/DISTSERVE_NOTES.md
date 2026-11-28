# DistServe — notes, setup choices, limits (proposed new base paper)

**Paper:** *DistServe: Disaggregating Prefill and Decoding for Goodput-optimized Large Language Model Serving.*
Yinmin Zhong, Shengyu Liu, Junda Chen, Jianbo Hu, Yibo Zhu, Xuanzhe Liu, Xin Jin, Hao Zhang.
Peking University, StepFun, UC San Diego.
**Venue:** OSDI 2024. Sources: arXiv 2401.09670 comment field "OSDI 2024"; USENIX page
`usenix.org/conference/osdi24/presentation/zhong-yinmin` exists (HTTP 200, checked 12 Oct 2026).
**Code:** https://github.com/LLMServe/DistServe. Apache-2.0, 841 stars, last push 2025-04-06, not
archived (GitHub API, 12 Oct 2026).
Re-checked 28 Nov 2026 (GitHub API + README on `main`): 848 stars, last push still 2025-04-06, not archived.

**Why we do not run DistServe's own code (README checked 28 Nov 2026; paper sections as below):**
- **Needs ≥ 2 GPUs:** README: "DistServe requires at least two GPUs to play with." Our lab allots 1 × RTX A4000
  16 GB. §7 also says that with "only a few or even a single GPU" it "struggles or even fails" to adjust parallelism.
- **Models:** README lists GPT-2, OPT and LLaMA2 only. Our experiments use Qwen2.5 (not supported). Smallest
  LLaMA2 is 7B (≈13.5 GB in fp16 `[UNVERIFIED: our estimate, 2 bytes × ~6.7B params]`), too big for two instances on
  16 GB; OPT is limited to 2,048 tokens (§6.1 footnote), so 16K-token tests are impossible.
- **Engine:** execution backend is SwiftTransformer (C++/CUDA; 8.1K lines C++/CUDA + 6.5K Python, §5), built with
  conda + cmake, workers on Ray. Adding a KV backup means changing that C++ engine; on vLLM it is one Python
  connector file (`ftserve/backup_connector.py`, D-12).
- **Build risk:** unmaintained since Apr 2025; building it on our WSL2 / driver 596.71 (CUDA 13.2) was **not tried**
  `[UNVERIFIED whether it builds]`.
- **What we say:** we implement the DistServe *architecture* (separate prefill and decode instances, KV hand-off) on
  vLLM 0.31.0's prefill/decode disaggregation, and add fault tolerance as a KV connector. Claims are about the
  architecture, not DistServe's code.

> **Checked 12 Oct 2026** by Claude against the arXiv v3 text (6 Jun 2024) by searching the text directly.
> Section numbers follow arXiv v3. `[CHECK]` means the OSDI camera-ready may number sections
> differently; confirm against the USENIX PDF before the final report.

---

## 1. The problem DistServe solves (§1, §2.3)

- **What existing systems do:** they colocate prefill and decode on the same GPUs and batch them together.
- **Problem 1, prefill–decoding interference (§2.3, Fig. 2).** Adding one prefill job to a batch of decoding requests
  slows down both. Decode steps wait for the long prefill, which raises **TPOT**, and the slowdown grows with prefill
  length. Prefill also slows when batched with decodes.
- **The usual fix is not enough (§2.3).** Chunked prefill with piggybacking (Sarathi-Serve, DeepSpeed-MII) "alleviates
  … but does not eliminate" the interference. It also adds overhead to prefill, because the KV of earlier chunks is
  re-read from HBM for every chunk.
- **Problem 2, coupled resources and parallelism (§1, §2.3).** One configuration must serve both phases, even though
  they want different parallelism and different amounts of GPU.
- **The goal (§4):** maximise **per-GPU goodput**, the request rate served while meeting both the TTFT and the
  TPOT SLO for a target share of requests (e.g. 90%).

## 2. Architecture (§4.3, Fig. 6)

```
Requests → Controller (central, FCFS) → Prefill instance (shortest queue) ──KV cache transfer──► Decoding instance (least loaded)
                                         GPU GPU GPU GPU (parallel runtime)    "pull"           GPU GPU GPU GPU
```
- **Central controller (§4.3):** all requests arrive here. Each one goes first to the **prefill instance with the
  shortest queue**, then to the **least-loaded decoding instance**.
- **"Pull", not "push" (§4.3, "Combat burstiness"):** **decoding instances fetch** the KV cache from prefill instances
  when ready, "using the GPU memory of prefill instances as a queuing buffer". The prefill instance keeps the KV in
  its GPU memory after the prompt until decode pulls it. → **This is the "free copy" our idea relies on.**
- **Reducing pipeline bubbles (§4.3):** batches are sized by total new tokens, close to L_m, the shortest prompt
  length that saturates the GPU.
- **Replanning (§4.3):** a workload profiler watches input/output lengths and arrival rate. On a significant shift it
  re-runs placement ("runs in seconds", §6.5) and reloads weights ("within minutes").
- **Implementation (§5):**
  - Algorithm, frontend and orchestration: **6.5K lines of Python**; execution engine: **8.1K lines of C++/CUDA**.
  - GPU workers are Ray actors.
  - KV transfer: **NCCL across nodes**, **asynchronous cudaMemcpy inside a node**.
  - Uses continuous batching, FlashAttention and PagedAttention.
  - OpenAI-compatible API.

## 3. Placement: deciding parallelism, counts and location (§4.1, §4.2)

A *placement* = (a) the parallelism for prefill and decode instances, (b) how many of each, (c) where they go on the
cluster (§4).
- **Algorithm 1, high node-affinity (InfiniBand) (§4.1):**
  - KV transfer across nodes is "negligible", so prefill and decode can go on **any two nodes**.
  - Optimise the prefill and decode configurations **separately** (simulator + binary search for maximum goodput),
    then **replicate** each to match the traffic rate.
  - Complexity O(N·M²); runs in **< 1.3 minutes** in their largest setting (§6.5).
  - The simulator fits a distribution to historical traces (it assumes workload patterns are predictable over hours
    or days).
- **Algorithm 2, low node-affinity (§4.2):**
  - Cross-node bandwidth is limited, so KV must move over **NVLink inside a node**.
  - Key insight: KV transfer happens only **between corresponding layers**. So each instance is split into pipeline
    stages ("instance segments"), and the **prefill and decode segments of the same stage are placed on the same
    node**.
  - Motivation: a 175B model (350 GB) cannot fit one prefill + one decode instance on an 8×80 GB node
    (640 < 700 GB).
- **Why transfer matters (§3.3):**
  - The KV of one 512-token OPT-66B request ≈ **1.13 GB**.
  - At 10 req/s → **11.3 GB/s ≈ 90 Gbps** needed to hide the transfer.
  - InfiniBand (e.g. 800 Gbps) or NVLink (A100: 600 GB/s) makes it negligible.

## 4. Evaluation setup — every choice and whether the paper justifies it (rule 4 of the handoff)

| Choice | Value | Justified in the paper? |
|---|---|---|
| Testbed | 4 nodes × 8 NVIDIA A100-80GB SXM (NVLink) = 32 GPUs; 25 Gbps cross-node (§6.1) | **Partly.** It's simply their cluster. They do justify the *consequence*: low bandwidth → they use Algorithm 2 (low node-affinity) in most experiments. |
| Models | OPT-13B, OPT-66B, OPT-175B, FP16 (§6.1) | **Yes:** "similar to prior work [vLLM]", "representative … widely used". OPT uses classic multi-head attention (MHA) "to put enough pressure on the transmission overhead"; models with GQA/MQA would make DistServe look *better*. |
| Which model per workload | Chatbot on all 3 models; code completion and summarization only on OPT-66B (§6.1) | **Weak:** "due to the space limit". |
| Workloads | Chatbot = ShareGPT; code completion = HumanEval (164 problems); summarization = LongBench (§6.1, Table 1) | **Yes:** three typical applications with different length profiles (Fig. 7: input avg 755 / 171 / 1,738 tokens). |
| Input length cap | LongBench inputs capped at **2,048 tokens** (footnote, §6.1) | **Yes, but it's a limit:** OPT's positional embedding only supports 2,048. So **long contexts (e.g. 16K) are not tested.** |
| Arrivals | Poisson at varied rates (§6.1) | **Yes:** the datasets have no timestamps. |
| SLOs | Chatbot 13B: TTFT 0.25 s / TPOT 0.1 s; 66B: 2.5 / 0.15; 175B: 4.0 / 0.2; code: 0.125 / 0.2; summarization: 15 / 0.15 (Table 1) | **Partly:** "set … empirically based on their service target because there exists no available SLO settings". A TPOT of 0.1 s is "higher than the normal human read speed". Honest, but not derived. |
| Metric | SLO attainment; per-GPU goodput at a 90% target (99% in the appendix) (§6.1) | **Yes.** |
| Baselines | vLLM (default parallelism from its paper) and DeepSpeed-MII (chunked prefill) (§6.1) | **Yes:** vLLM is "representative … widely used"; MII represents chunked prefill. MII can't run OPT-175B (vocab_size/intra-op must be a multiple of 8). |
| Ablation | "vLLM++" (best parallelism) and DistServe-Low vs -High, **in simulation** (§6.4) | **Partly:** simulated because vLLM lacks inter-op parallelism and the testbed lacks high cross-node bandwidth. |

## 5. Headline results (exact)

- **Abstract:** DistServe "can serve **7.4× more requests** or **12.6× tighter SLO**, compared to state-of-the-art
  systems, while staying within latency constraints for **> 90%** of requests."
- **§6.2, chatbot on ShareGPT:** **2.0×–4.6×** higher request rate than vLLM.
- **§6.2 vs DeepSpeed-MII:** **1.6×–7.4×** higher request rate.
- **§6.3:** KV-cache transmission is **< 0.1%** of total latency, even for OPT-175B. **> 95%** of requests have
  transfer delay **< 30 ms** despite the 25 Gbps network.
- **§6.5:** the placement algorithm runs in **< 1.3 minutes** in the largest setting.

## 6. Limitations — in the paper's own words, with sections

| Limitation | Where | Text |
|---|---|---|
| **No fault tolerance** (our gap) | §4.3, "Preemption and fault tolerance" | "DistServe does not implement advanced runtime policies like preemption and fault tolerance … While not a primary focus in the current DistServe, fault tolerance is a critical aspect for consideration. In traditional colocation- and replication-based systems, a fault in one instance typically does not disrupt other replica instances. However, in DistServe, the dependency between prefill and decoding instances introduces the risk of fault propagation. For example, a fault in a single decoding instance mapped to multiple prefill instances could potentially cripple the entire service and cluster. **We leave both as future work.**" |
| No preemption; FCFS "convoy effect" | §4.3 | Long requests block short ones in prefill. |
| Throughput-oriented (offline) use | §7 | DistServe's benefit "may be compromised"; chunked prefill may be preferable. |
| **Few GPUs** | §7, "Resource-constrained scenarios" | "environments with only a few or even a single GPU … It struggles or even fails to adjust the parallel strategies … simpler architectural choices like non-disaggregated systems may reduce deployment complexity." **Directly relevant: our lab has 1 GPU.** |
| Long context | §7 | KV transfer grows linearly with prompt length but prefill grows quadratically, so they argue disaggregation "remains promising". Not tested beyond 2,048 tokens. |
| Workload predictability | §4.1 | Placement relies on fitting a distribution to past traces. |

**Our observations (not stated in the paper, label them as ours):**
1. **Fault-tolerance citation.** The fault-tolerance reference [58] is FT-CNN (algorithm-based fault tolerance for
   CNNs, IEEE TPDS 2021), not a serving system. The paper offers no design for it.
2. **Algorithm 2 puts the prefill copy on the same node.** In the low node-affinity placement (the one used in most
   experiments), prefill and decode segments of the same stage sit **on the same node**. So the prefill-side KV copy is
   on the **same machine** as the decode instance, and **a node crash loses both**. Only with Algorithm 1 (InfiniBand,
   any two nodes) can the prefill copy survive a decode-machine crash. → **This links our two ideas:** keeping the
   prefill copy helps only when prefill and decode are on different machines; otherwise a machine-aware backup is
   needed.
3. **The central controller** dispatches every request; its failure is not discussed.

## 7. How this becomes our base paper (draft, pending advisor approval)

- **Gap:** DistServe (OSDI '24) creates the prefill→decode dependency, identifies fault propagation as a risk, and
  leaves fault tolerance as future work (§4.3).
- **Still open after it:** GhostServe (MLSys '26) says fault tolerance for prefill and decode workers "remains an open
  question" (§8). Peer-reviewed fault-tolerance systems found so far protect within one server (GhostServe; RaidServe
  per the handoff, `[not re-checked by Claude]`).
- **Our idea, mapped onto DistServe:**
  - Its "pull" design already keeps the KV in prefill GPU memory until decode fetches it (§4.3).
  - We keep that copy longer (e.g. in prefill-side host memory) as a backup.
  - On a decode-instance failure, we restore the prompt KV instead of recomputing, and recompute only the generated
    tokens.
  - Machine-aware placement covers the cases where the copy shares the decode instance's machine (Algorithm 2).

## 8. Not yet verified

- Citation count (Google Scholar / Semantic Scholar).
- Section numbering in the OSDI camera-ready vs arXiv v3.
- Whether the public code differs from the paper (e.g. whether any fault handling exists in the repo).
- Exact contents of Fig. 2 values (we quote only the qualitative claim).
