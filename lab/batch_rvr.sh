#!/bin/bash
# Restore-vs-recompute runs (PLAN Fri 9 Oct): for each seed, start a FRESH single worker with
# KV offloading to CPU, run lab/restore_vs_recompute.py, stop the worker.
# usage: lab/batch_rvr.sh <model> <tag> <seed> [<seed> ...]
#   e.g. lab/batch_rvr.sh Qwen/Qwen2.5-1.5B-Instruct 2026-10-05_rvr_1.5b 1 2 3
# results: results/lab/<tag>_s<seed>.{csv,meta.json}
MODEL=$1; TAG=$2; shift 2
source ~/venvs/csd493/bin/activate
cd ~/fault_tolerance_in_llms
for SEED in "$@"; do
  L=${TAG}_s${SEED}
  echo "$(date +%T) launch $L ($MODEL)"
  VLLM_SERVER_DEV_MODE=1 python lab/workers.py launch --launch "$L" --gpus 0 --gpu-mem 0.8 --model "$MODEL" \
      --extra "--kv-offloading-size 4 --max-num-seqs 64" --timeout 900 > "lab/runs/${L}_launch.out" 2>&1
  grep -E "ready|NOT|busy" "lab/runs/${L}_launch.out"
  if ! grep -q "worker 0: ready" "lab/runs/${L}_launch.out"; then
    echo "launch failed -- stopping and giving up"; python lab/workers.py stop --launch "$L"; exit 1
  fi
  python lab/restore_vs_recompute.py run --launch "$L" --run-id "$L" --seed "$SEED"
  python lab/workers.py stop --launch "$L"
  sleep 3
  echo "$(date +%T) GPU after stop: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"
done
echo "$(date +%T) ALL DONE"
