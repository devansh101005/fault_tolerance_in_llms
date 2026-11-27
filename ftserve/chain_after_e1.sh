#!/usr/bin/env bash
# chain_after_e1.sh -- wait until the running E1 has finished, then run E3 -> E4 -> E2 (reduced,
# fallback F4) one after another, so no lab time is lost between steps (Devansh, 27 Nov 2026).
# Stops at the first failure; every run_lab.sh step stops its own instances on exit (trap down).
# usage (repo root, inside WSL):  nohup bash ftserve/chain_after_e1.sh > lab/runs/<date>_chain.log 2>&1 &
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
source ~/venvs/csd493/bin/activate

echo "$(date +%T) waiting for E1 (run_lab.sh e1) to finish"
while pgrep -f "run_lab.sh e1" > /dev/null; do sleep 60; done
if ! ls results/lab/*_e1_summary.csv > /dev/null 2>&1; then
  echo "$(date +%T) E1 summary not found -- E1 failed? Not starting the chain."; exit 1
fi

for step in e3 e4 e2; do
  sleep 10   # let the GPU memory of the previous step be released
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i 0)
  apps=$(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i 0)
  if [ "$used" -gt 1000 ] || [ -n "$apps" ]; then
    echo "$(date +%T) GPU 0 not free before $step ($used MiB, apps: $apps) -- stopping the chain"; exit 1
  fi
  echo "$(date +%T) start $step"
  if [ "$step" = e2 ]; then
    E2_TAGS="ref recompute retry_prefill backup backup_int8_lw" bash ftserve/run_lab.sh e2 \
        > "lab/runs/$(date +%F)_e2.log" 2>&1
  else
    bash ftserve/run_lab.sh "$step" > "lab/runs/$(date +%F)_$step.log" 2>&1
  fi
  rc=$?
  echo "$(date +%T) $step finished (exit $rc)"
  [ $rc -eq 0 ] || { echo "stopping the chain after a failure in $step"; exit $rc; }
done
echo "$(date +%T) CHAIN DONE"
nvidia-smi --query-gpu=index,memory.used --format=csv
