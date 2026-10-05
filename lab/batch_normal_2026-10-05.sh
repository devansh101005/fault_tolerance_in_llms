#!/bin/bash
# Normal-latency runs (PLAN 6 Oct): 3 load levels x 3 seeds x 60 s, workers 2026-10-05_w2cap
source ~/venvs/csd493/bin/activate
cd ~/fault_tolerance_in_llms
for rate in 5 10 16; do
  for seed in 1 2 3; do
    echo "$(date +%T) start rate=$rate seed=$seed"
    timeout 400 python lab/loadgen.py --launch 2026-10-05_w2cap --run-id 2026-10-05_normal_r${rate}_s${seed} \
      --rate $rate --duration 60 --seed $seed --sharegpt data/ShareGPT_V3_unfiltered_cleaned_split.json 2>&1 | head -1
  done
done
echo "$(date +%T) ALL DONE"
