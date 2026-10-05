# Lab setup guide

Run these in the first lab slot and paste the outputs into a `LOG.md` entry
(type `SETUP`). Some commands may not exist on the lab machine — that is fine,
just note "not available".

> vLLM changes often. Commands below are the standard ones, but always confirm
> flags with `vllm serve --help` on the installed version and record the version
> in the log.

---

## 1. Record the hardware (first thing on day 1)

```bash
hostname
cat /etc/os-release | head -3
nvidia-smi                 # GPU model, memory, driver, CUDA version, current users
nvidia-smi -L              # list of GPUs
nvidia-smi topo -m         # how GPUs connect (NVLink / PCIe)
free -h                    # CPU RAM (backups will live here)
nproc && lscpu | head -15  # CPU cores
df -h ~                    # free disk in home
ip -br link                # network interfaces
python3 --version
```

Answer these in the log:
- GPU model and memory (A100 comes in 40 GB or 80 GB — confirm which).
- Which GPU indices are allotted to Devansh?
- Are other people's jobs on the same GPUs?
- Are all GPUs in one server, or several?
- Free CPU RAM and disk.

## 2. Python environment (once)

```bash
python3 -m venv ~/venvs/csd493
source ~/venvs/csd493/bin/activate
pip install --upgrade pip
pip install vllm            # pulls a matching PyTorch; takes a while
pip show vllm torch | grep -E "Name|Version"   # record these versions
```

If `pip install vllm` fails because of CUDA/driver mismatch, log the exact error
and ask the lab in-charge which CUDA version the driver supports.

## 3. Download models (start early — big downloads eat the slot)

Keep weights **outside** the repo (default cache: `~/.cache/huggingface`).

```bash
# small model for quick tests
huggingface-cli download Qwen/Qwen2.5-0.5B-Instruct
# main model (~15 GB in fp16)
huggingface-cli download Qwen/Qwen2.5-7B-Instruct
```
(Newer versions of the Hugging Face tools also accept `hf download ...`.)

## 4. Start one vLLM server

Always pin the GPU explicitly.

```bash
tmux new -s w0
source ~/venvs/csd493/bin/activate
CUDA_VISIBLE_DEVICES=<allotted_gpu_0> vllm serve Qwen/Qwen2.5-0.5B-Instruct \
    --port 8001 --gpu-memory-utilization 0.85
# detach with Ctrl-b then d
```

Test it:
```bash
curl http://localhost:8001/health
curl http://localhost:8001/v1/completions \
  -H "Content-Type: application/json" \
  -d '{"model": "Qwen/Qwen2.5-0.5B-Instruct", "prompt": "Hello", "max_tokens": 20}'
```

## 5. Two workers (one per GPU)

```bash
CUDA_VISIBLE_DEVICES=<gpu_0> vllm serve Qwen/Qwen2.5-7B-Instruct --port 8001 --gpu-memory-utilization 0.85
CUDA_VISIBLE_DEVICES=<gpu_1> vllm serve Qwen/Qwen2.5-7B-Instruct --port 8002 --gpu-memory-utilization 0.85
```
Run each in its own `tmux` window. The lab scripts in `lab/` should launch these
themselves and **record their PIDs to a file**, so the failure-injection script
only ever kills those PIDs.

## 6. Workload

ShareGPT is the usual source of realistic prompt/answer lengths. A commonly used
file is `ShareGPT_V3_unfiltered_cleaned_split.json` from the Hugging Face dataset
`anon8231489123/ShareGPT_Vicuna_unfiltered` `[VERIFY name/availability]`.
vLLM also ships a serving benchmark — check `vllm bench serve --help` on the
installed version.

## 7. KV offloading to CPU (for the restore-vs-recompute test)

vLLM supports moving KV cache to CPU memory and between instances through KV
connectors (LMCache is one common option). The exact flags differ between vLLM
versions, so: read the docs for the installed version, try it on the 0.5B model
first, and record the exact flags that worked in the log.

## 8. End of slot

```bash
nvidia-smi                   # confirm your processes
tmux ls                      # list sessions
# stop servers you started (only yours), then:
git add -A && git commit -m "lab: <what you did>" && git push
```
Log out of any personal accounts on the shared machine.
