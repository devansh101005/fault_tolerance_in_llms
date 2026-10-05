#!/bin/bash
# Failure runs (PLAN 7-8 Oct): for each seed, start FRESH workers (settings: docs/DECISIONS.md
# D-09), run one load with a kill of worker 1, then stop the workers. Fresh workers per run
# keep the runs independent (vLLM's prefix cache would otherwise carry over between runs).
#
# usage:  lab/batch_kill.sh <rate> <duration_s> <kill_at_s> <seed> [<seed> ...]
#   e.g.  lab/batch_kill.sh 10 180 60 1 2 3 4 5
# env TAG sets the file-name prefix (default: today's date), e.g. TAG=2026-10-05_smoke
# results: results/lab/<TAG>_kill_w1_r<rate>_s<seed>.{csv,meta.json}

RATE=$1; DUR=$2; KILL_AT=$3; shift 3
TAG=${TAG:-$(date +%F)}
source ~/venvs/csd493/bin/activate
cd ~/fault_tolerance_in_llms

for SEED in "$@"; do
  L=${TAG}_kill_r${RATE}_s${SEED}
  echo "$(date +%T) launch $L"
  python lab/workers.py launch --launch "$L" --gpus 0,0 --gpu-mem 0.4 --stagger \
      --model Qwen/Qwen2.5-1.5B-Instruct --extra "--max-num-seqs 64" --timeout 600 > "lab/runs/${L}_launch.out" 2>&1
  grep -E "ready|NOT|stopping|busy" "lab/runs/${L}_launch.out"
  if ! grep -q "worker 1: ready" "lab/runs/${L}_launch.out"; then
    echo "launch failed -- stopping our workers and giving up"
    python lab/workers.py stop --launch "$L"
    exit 1
  fi

  echo "$(date +%T) run seed=$SEED"
  timeout 900 python lab/loadgen.py --launch "$L" --run-id "${TAG}_kill_w1_r${RATE}_s${SEED}" \
      --rate "$RATE" --duration "$DUR" --seed "$SEED" \
      --kill-worker 1 --kill-at "$KILL_AT" --restart-after 5 \
      --sharegpt data/ShareGPT_V3_unfiltered_cleaned_split.json 2>&1 | grep -vE "^\s*$"

  python lab/workers.py stop --launch "$L"
  sleep 3
  echo "$(date +%T) GPU after stop: $(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"
done
echo "$(date +%T) ALL DONE"
