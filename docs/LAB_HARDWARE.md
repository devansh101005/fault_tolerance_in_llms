# Lab hardware — what we have, measured, and what it means

Collected on **Mon 12 Oct 2026, 20:00–20:15 IST** on the lab PC allotted to Devansh, by Claude
(read-only discovery + small micro-benchmarks; nothing installed, no sudo, no network scans).
Raw data: `results/lab/hw_CSELAB11-36_2026-10-12.json` / `.txt`, produced by `bash lab/hw_probe.sh`
(every command and its full output is in the `.txt`). LOG entry: 2026-10-12 20:15 (lab).

---

## 1. Machine identity

| Fact | Value | Command |
|---|---|---|
| Hostname (Linux and Windows) | `CSELAB11-36` (same on both) | `hostname`; PowerShell `$env:COMPUTERNAME` |
| PC model | **Dell Precision 3660** (tower workstation). *Corrects LOG 2026-10-05 15:10, which said 3680 from a photo.* | `Get-CimInstance Win32_ComputerSystem` |
| Windows | Windows 11 Enterprise 10.0.26200 (university-managed) | `Get-CimInstance Win32_OperatingSystem` |
| Linux | Ubuntu 26.04.1 LTS in WSL2, kernel 6.18.40.1-microsoft-standard-WSL2 | `uname -a`, `/etc/os-release` |
| WSL | WSL 3.0.1.0, kernel 6.18.40.1-1; **networking mode: NAT** (no `.wslconfig`) | `wsl.exe --version`, `wslinfo --networking-mode` |
| IPv4 (Windows, physical) | **10.58.0.53/22** on "Ethernet 3", gateway 10.58.0.1, DNS 10.3.0.43/44 | `Get-NetIPAddress`, `Get-NetIPConfiguration` |
| IPv4 (inside WSL) | 172.29.217.0/20 (private NAT address; **not reachable from other PCs**) | `ip -4 addr show eth0` |

## 2. GPUs

| Fact | Value | Command |
|---|---|---|
| CUDA GPUs | **1 × NVIDIA RTX A4000**, 16,376 MiB, UUID GPU-b19dfc9b-…, bus 00000000:01:00.0 | `nvidia-smi --query-gpu=...` |
| Driver / CUDA | 596.71 (Windows) / NVIDIA-SMI 595.83.02 (WSL); CUDA 13.2 | `nvidia-smi` |
| PCIe link | **Gen 4 × 16** (current = max) | `pcie.link.gen.*`, `pcie.link.width.*` |
| NVLink | none ("Device does not have or support Nvlink") | `nvidia-smi nvlink --status` |
| Topology | single GPU; `nvidia-smi topo -m` shows only GPU0 | `nvidia-smi topo -m` |
| Other users' processes | **none** at 20:05 and before every test (0 MiB used) | `nvidia-smi --query-compute-apps` |
| Other graphics | Intel UHD Graphics 770 (integrated; no CUDA, not usable) | `Win32_VideoController` |

**Are all GPUs I can see inside this one machine? Yes.** WSL2 only exposes the GPUs physically in this
PC (through the Windows driver), and Windows itself lists just the A4000 + the integrated Intel GPU.
There is no second CUDA GPU and no remote GPU anywhere in this setup.

## 3. CPU, memory, disk

| Fact | Value | Command |
|---|---|---|
| CPU | Intel Core i9-12900K, 16 cores (8P + 8E) / 24 threads, 1 socket, 1 NUMA node, 30 MiB L3 | `lscpu`; `Win32_Processor` |
| RAM (Windows) | **31.7 GB** total (8.6 GB free at 20:03 with WSL running) | `Win32_ComputerSystem` / `Win32_OperatingSystem` |
| RAM visible to WSL | **15.5 GB** (WSL default = half) + 4 GB swap | `free -h`, `/proc/meminfo` |
| Disk, WSL home (`~`) | 1,007 GB, ~1,000 GB free | `df -h ~` |
| Disk, C: | 930 GB, **133–137 GB free (86 % used)** | `df -h /mnt/c`; `Get-PSDrive C` |

## 4. Network

| Fact | Value | Command |
|---|---|---|
| Physical NIC | **Intel I219-LM "Ethernet 3": Up, 1 Gbps** (auto-negotiated), MTU 1514 (no jumbo frames), flow control on | `Get-NetAdapter`, `Get-NetAdapterAdvancedProperty` |
| Virtual NIC | "vEthernet (WSL (Hyper-V firewall))", 10 Gbps — **virtual** Windows↔WSL switch only, not a real link | `Get-NetAdapter` |
| WSL `eth0` speed | reports 10000 Mb/s — also virtual | `/sys/class/net/eth0/speed` |
| RDMA | none on the physical NIC; only the virtual NIC is listed (Enabled = False) | `Get-NetAdapterRdma` |
| InfiniBand | `/dev/infiniband` does not exist; `ibv_devices` not installed | `ls /dev/infiniband` |

**Real link speed: 1 Gbps** = 125 MB/s line rate. Real TCP throughput between two lab PCs is
**[UNVERIFIED]** until `lab/net_bench.py` is run between two PCs (expected a little below 1 Gbps).

## 5. Micro-benchmarks (torch 2.13.0+cu130 in `~/venvs/csd493`)

1 GiB copies, CUDA-event timed; each run = median of 5 copies; **5 runs, each in a fresh process**;
mean ± 95 % CI (t, n = 5). Peak GPU memory ~1.1 GB, a few seconds per run.

| Copy | CPU → GPU | GPU → CPU |
|---|---|---|
| pageable (normal) host memory | **12.9 ± 0.3 GB/s** (12.7–13.1) | **12.2 ± 0.7 GB/s** (11.2–12.6) |
| pinned host memory | **22.3 ± 0.8 GB/s** (21.5–23.1) | **22.2 ± 1.4 GB/s** (21.0–23.8) |

- **Pinned memory works in PyTorch on this WSL** (`pin_memory()` of 1 GiB took 0.37–0.50 s in the 5 runs).
  vLLM nevertheless disables pinned memory on WSL ("Pinned memory is not available on this
  platform"), so our 5 Oct restore-vs-recompute runs used the slower pageable path.
- Speed is stable inside one process but varied more between processes in exploratory runs
  before the probe (pinned 17.5–26 GB/s; not saved, see LOG). Treat the table as typical, not exact.
- PCIe Gen4 ×16 is ~31.5 GB/s theoretical per direction `[spec value, not measured]`.
- **Only one GPU**: `can_device_access_peer` and GPU0→GPU1 copies are not applicable.

## 6. Software for prefill/decode split serving (installed vLLM 0.31.0)

| Item | Status | Source |
|---|---|---|
| KV connectors registered in vLLM | NixlConnector (+ NixlPull/NixlPush), MooncakeConnector, MooncakeStoreConnector, LMCacheConnectorV1, LMCacheMPConnector, OffloadingConnector, SimpleCPUOffloadConnector, FlexKVConnectorV1, HF3FSKVConnector, MoRIIOConnector, HiSparseConnector, MultiConnector, Example/DecodeBench | `vllm/distributed/kv_transfer/kv_connector/factory.py` |
| Transfer libraries | **NIXL, UCX (ucp/ucxx), LMCache, Mooncake: NOT installed**; Ray not installed | `importlib.util.find_spec` |
| NCCL | 2.29.7 (`nvidia-nccl-cu13`, via torch) | `torch.cuda.nccl.version()` |
| `--kv-transfer-config` | JSON; fields: `kv_connector, engine_id, kv_buffer_device, kv_buffer_size, kv_role, kv_rank, kv_parallel_size, kv_ip, kv_port, kv_connector_extra_config, kv_connector_module_path, enable_permute_local_kv, kv_load_failure_policy` | `vllm serve --help=all`; `vllm/config/kv_transfer.py` |
| Roles | `kv_producer` (prefill), `kv_consumer` (decode), `kv_both` | `config/kv_transfer.py` |
| Failure handling | `kv_load_failure_policy`: **`fail` (default) or `recompute`** — no backup/restore option | `config/kv_transfer.py` |
| Prefill-side hold time (NIXL) | `kv_lease_duration` default **30 s** (extra config), heartbeat every lease/6 | `kv_connector/v1/nixl/base_scheduler.py`, `base_worker.py` |

**Readiness:** the vLLM *code* for split serving is present, but **no connector that moves KV between
two vLLM instances can run without installing a transfer library**. Earliest path (Devansh decides,
not done): `uv pip install --python ~/venvs/csd493/bin/python nixl` (the NIXL package bundles UCX
`[UNVERIFIED for WSL]`). Whether NIXL/UCX works over TCP inside WSL2 is **[UNVERIFIED]**.
Our existing single-PC tool — `OffloadingConnector` (CPU offload) — already works (LOG 2026-10-05).

---

## 7. What this means for the project

**Moving one request's KV cache** (example: 16,384 tokens of Qwen2.5-1.5B = 28,672 B/token =
**469.8 MB**; recompute measured on this GPU = **2,179 ms**, `results/lab/2026-10-05_rvr2_1.5b_summary.csv`):

| Path | Bandwidth | Time for 469.8 MB | vs recompute (2.18 s) |
|---|---|---|---|
| CPU → GPU inside this PC, pinned | 22.3 GB/s (measured) | **~21 ms** | ~100× faster |
| CPU → GPU inside this PC, pageable | 12.9 GB/s (measured) | **~36 ms** | ~60× faster |
| vLLM restore from CPU (whole request, incl. overheads) | — | **95 ms** (measured 5 Oct) | 23× faster |
| **Across two lab PCs, 1 Gbps** | 0.125 GB/s (line rate, best case) | **~3.76 s** | **1.7× SLOWER** |
| 10 Gbps (LUMEN's testbed, §6.1) | 1.25 GB/s | ~0.38 s `[estimate]` | ~5.8× faster |
| 25 Gbps (DistServe's testbed, §6.1) | 3.125 GB/s | ~0.15 s `[estimate]` | ~14× faster |

1. **On this lab's 1 Gbps network, sending a KV cache to another PC is slower than recomputing it**
   for our models. Break-even bandwidth = KV bytes ÷ recompute time ≈ **1.7 Gbps (1.5B), 1.3 Gbps (3B),
   1.4 Gbps (0.5B)** at 16K tokens. *Nuance:* recompute occupies the GPU (slowing every other request),
   while a network copy does not, so a slower copy can still win under load — must be measured.
2. **Prefill → decode hand-off across PCs would dominate TTFT.** A typical 1K-token prompt (1.5B) has
   29.4 MB of KV → ~235 ms at 1 Gbps, about 2× our whole measured TTFT at 10 req/s (0.11 s median).
   This is DistServe's **low node-affinity** case (§4.2), where it keeps prefill and decode of a stage on
   the **same node**.
3. **"Keep the prefill-side copy" is testable now on one PC only as a *process* failure:** run prefill and
   decode as two vLLM instances on the one GPU (needs a KV connector → install, see §6); kill the decode
   instance; restore from the prefill-side copy (CPU or GPU) vs recompute. A **machine** failure cannot be
   tested on one PC (the copy dies with the machine) — exactly the gap noted in `docs/DISTSERVE_NOTES.md`
   §6 observation 2.
4. **Across PCs** (if 2–3 PCs are allotted): the backup copy can live on another PC, but at 1 Gbps it
   must be sent **in the background** (not on the critical path), and restore over the network only pays
   for long prompts / larger KV per compute, or with a faster link. This makes the network speed between
   lab PCs a first-class parameter of our evaluation.
5. **One GPU is also the setting DistServe §7 says it "struggles or even fails" in** — another reason to
   ask for more GPUs on separate PCs.
6. **Inside WSL (NAT), other PCs cannot reach a server** without port forwarding or "mirrored" networking
   (§8) — needed for any cross-PC vLLM experiment.

**What to ask the lab in-charge (Kalu sir):** see §8.4.

---

## 8. When more PCs are allotted

### 8.1 On each PC (≈30 s, read-only)
```bash
cd ~/fault_tolerance_in_llms && git pull          # Devansh runs git
source ~/venvs/csd493/bin/activate                # if this PC has the venv; otherwise system python3 is used
bash lab/hw_probe.sh                              # -> results/lab/hw_<hostname>_<date>.json/.txt
```
It skips the GPU benchmark automatically if anyone's process is on a GPU. Commit the results.

### 8.2 Network between each pair of PCs (`lab/net_bench.py`, no install)
Measure the **raw PC-to-PC link** with Windows Python first (avoids WSL's NAT). On this PC Windows
has Python 3.13 via the `py` launcher (`py -0p`).

1. On PC A (receiver), **admin PowerShell, once** (Devansh runs this; Claude does not change firewalls):
   ```powershell
   New-NetFirewallRule -DisplayName "CSD493 net_bench 5201" -Direction Inbound -Protocol TCP -LocalPort 5201 -Action Allow -Profile Domain,Private
   ```
   Remove it afterwards: `Remove-NetFirewallRule -DisplayName "CSD493 net_bench 5201"`.
   University-managed PCs may block this by policy → ask Kalu sir first.
2. On PC A, normal PowerShell:
   `py \\wsl$\Ubuntu-26.04\home\dp312\fault_tolerance_in_llms\lab\net_bench.py serve --port 5201`
3. On PC B: `py <path>\lab\net_bench.py send --to <IP of A> --port 5201 --gb 1`
   (or inside WSL on B: `python lab/net_bench.py send --to <IP of A> --gb 1 --save` — outgoing
   connections from WSL work under NAT).
4. Repeat in the other direction and for every pair; run 3 times each; save with `--save`.

**For vLLM itself (servers inside WSL), other PCs must reach WSL.** Two options, both Devansh's
decision and both `[UNVERIFIED on these PCs]`:
- **Mirrored networking (preferred, WSL shares 10.58.x.x):** create `C:\Users\dp312\.wslconfig` with
  `[wsl2]` / `networkingMode=mirrored`, then `wsl --shutdown` (stops all WSL processes) and reopen.
  May also need a Hyper-V firewall rule for WSL; check Microsoft's "WSL networking" docs.
- **NAT + port forwarding:** admin PowerShell
  `netsh interface portproxy add v4tov4 listenaddress=0.0.0.0 listenport=<port> connectaddress=<WSL IP> connectport=<port>`
  plus a firewall rule as above. The WSL IP changes after every WSL restart; vLLM/NIXL use several
  ports, so this gets messy.

### 8.3 Deciding which PC runs prefill and which runs decode
1. **Same GPU model on all PCs (likely in one lab)?** Then hardware does not decide; the network does.
2. **Different GPUs:** prefill is compute-bound → the GPU with more compute; decode is memory-bandwidth-
   and memory-capacity-bound → the GPU with more memory / bandwidth (DistServe §2; Splitwise, ISCA '24).
3. **Pick pairs by `net_bench`:** the prefill→decode pair should have the highest throughput / lowest RTT
   (same switch). At ~1 Gbps, follow DistServe's low-affinity rule: keep the main prefill→decode hand-off
   **inside one PC**, and use the *other* PCs for **backup copies** (machine-aware placement) — which is
   exactly the case our project targets.
4. Record the choice and the measured numbers in `docs/DECISIONS.md`.

### 8.4 Questions for Kalu sir
1. How many lab PCs have NVIDIA GPUs, and which models (and memory)?
2. What is the switch / network speed between the lab PCs (1 Gbps? any 10 Gbps ports?) and are they on
   the same switch / subnet (this PC: 10.58.0.53/22)?
3. Can **2–3 PCs be allotted to me officially**, at the same time slot, for multi-machine experiments?
4. Am I allowed to (a) add an inbound firewall rule for a test port, (b) switch WSL to mirrored
   networking, (c) open ports between lab PCs? (University-managed Windows.)
5. Confirm I may start and kill **my own** processes for failure experiments (still not explicitly confirmed).

---

## 9. Still unknown

- Real TCP throughput and RTT between two lab PCs `[UNVERIFIED — needs a second PC]`.
- Whether NIXL/UCX (or Mooncake over TCP) runs inside WSL2 `[UNVERIFIED — needs install]`.
- Whether firewall rules / mirrored networking are permitted by university policy `[UNVERIFIED]`.
- Why host↔GPU copy speed varies between processes `[UNVERIFIED; possibly where the WSL VM's memory is placed]`.
- Other lab PCs' GPUs and network ports `[UNVERIFIED]`.
