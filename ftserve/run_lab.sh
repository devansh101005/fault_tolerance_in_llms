#!/usr/bin/env bash
# run_lab.sh -- the Phase-1 lab experiments, one function per experiment.
# Run from the repo root inside WSL, in tmux (long runs):
#     source ~/venvs/csd493/bin/activate
#     bash ftserve/run_lab.sh e0            # smoke test: MUST pass before anything else
#     bash ftserve/run_lab.sh e1 | e2 | e3 | e4
#     bash ftserve/run_lab.sh e2_final      # analysis only: all E2 runs of every day, paired by seed
# Each function: launch our instances -> run -> stop them (only our own PIDs) -> print nvidia-smi.
# Results go to results/lab/<date>_<tag>*; nothing is overwritten (scripts refuse).
# GPU memory shares are for the RTX A4000 16 GB; if a launch fails with "not enough memory",
# lower --max-len or use the 0.5B model, and write the change in LOG.md.
set -euo pipefail

D=$(date +%F)
GPU=${GPU:-0}                                  # the GPU allotted to Devansh
MODEL=${MODEL:-Qwen/Qwen2.5-1.5B-Instruct}
SEEDS=${SEEDS:-"1 2 3"}
export CUDA_VISIBLE_DEVICES=$GPU               # belt and braces: pd_launch also pins the GPU

down() { python -m ftserve.pd_launch down --launch "$1" || true; nvidia-smi --query-gpu=index,memory.used --format=csv; }

e0() {  # smoke test on the 0.5B model: the connector saves, loads, restores; outputs agree
  L=${D}_e0
  python -m ftserve.pd_launch up --launch $L --gpu $GPU --model Qwen/Qwen2.5-0.5B-Instruct \
      --decodes 2 --mem-p 0.25 --mem-d 0.25 --max-len 4352 --quant int8
  trap "down $L" EXIT
  python -m ftserve.bench_recovery run --launch $L --run-id ${D}_e0_bench --lengths 512,2048 \
      --gs 8 --prompts 2 --warmup 1 --gbps 0,10 --split-gbps 1 --split-fracs 0.5
  python -m ftserve.quality run --launch $L --run-id ${D}_e0_quality --text-file data/pg1342.txt \
      --length 1024 --prompts 3 --max-tokens 64 --gs 16
  python -m ftserve.pd_loadgen --launch $L --run-id ${D}_e0_crash --policy backup --int8 \
      --rate 1 --duration 30 --lengths 512,2048 --max-tokens 128 --kill-worker 1 --kill-at 15 --seed 1
  python -m ftserve.analyze bench results/lab/${D}_e0_bench.csv --tag ${D}_e0_bench
  python -m ftserve.analyze crash results/lab/${D}_e0_crash.csv --tag ${D}_e0_crash
}

e1() {  # recovery microbenchmark: P + 1 decode, one fresh launch per seed
  for s in $SEEDS; do
    L=${D}_e1_s$s
    python -m ftserve.pd_launch up --launch $L --gpu $GPU --model "$MODEL" --decodes 1 \
        --mem-p 0.42 --mem-d 0.42 --max-len 17408 --quant int8
    python -m ftserve.bench_recovery run --launch $L --run-id ${D}_e1_s$s --seed $s || { down $L; exit 1; }
    down $L
  done
  python -m ftserve.analyze bench results/lab/${D}_e1_s*.csv --tag ${D}_e1
}

e2() {  # end-to-end crash under load: P + 2 decode; kill decode 1 at 60 s; every policy, 3 seeds
  L=${D}_e2
  # E2_MAXLEN / E2_LENGTHS: fallback F2 ("--max-len 4352") when 3 x 1.5B with 8K prompts overloads the
  # 16 GB GPU (first E2 attempt, LOG 2026-11-27). Unset = the original 8448 / 1K-8K.
  ML=${E2_MAXLEN:-8448}; LENGTHS=${E2_LENGTHS:-1024,2048,4096,8192}
  python -m ftserve.pd_launch up --launch $L --gpu $GPU --model "$MODEL" --decodes 2 \
      --mem-p 0.30 --mem-d 0.30 --max-len $ML --quant int8 \
      --extra "--kv-cache-memory-bytes 973758055"
  # fixed KV size (0.91 GiB = 33,952 tokens each, vLLM's own suggestion for a 0.30 share): with 3
  # instances on the WSL GPU the 3rd one's memory profiling counted the others' memory as its own
  # ("Available KV cache memory: -6.91 GiB") and it would not start (LOG 2026-11-27, E0b)
  trap "down $L" EXIT
  COMMON="--rate 1 --duration 120 --lengths $LENGTHS --max-tokens 256"
  configs=(
    "ref|--policy backup"                                         # no crash: reference tokens
    "restart|--policy restart"
    "recompute|--policy recompute"
    "retry_prefill|--policy retry_prefill"
    "backup|--policy backup"
    "backup_int8_lw|--policy backup --int8 --layerwise"
    "retry_prefill_10g|--policy retry_prefill --emu-gbps 10"
    "backup_10g|--policy backup --emu-gbps 10"
    "backup_int8_lw_10g|--policy backup --int8 --layerwise --emu-gbps 10"
    "backup_int8_lw_1g|--policy backup --int8 --layerwise --emu-gbps 1"
    "split_1g|--policy backup --int8 --layerwise --emu-gbps 1 --max-load-frac 0.5"
  )
  for s in $SEEDS; do
    for c in "${configs[@]}"; do
      tag=${c%%|*}; args=${c#*|}
      # E2_TAGS="ref recompute ..." runs only those configs (fallback F4 in PLAN.md); unset = all 11
      if [ -n "${E2_TAGS:-}" ] && [[ " $E2_TAGS " != *" $tag "* ]]; then continue; fi
      # E2_WARMUP=<seconds>: before each ref run, a short run at the same load so the ref run does not
      # start on cold (freshly started / just restarted) instances -- 27 Nov the ref SLO share was the
      # lowest (0.841). Other seed (1000+s), so its prompts cannot hit the prefill prefix cache in the
      # ref run; output to lab/runs/, not results/. Unset/0 = no warm-up (as on 27 Nov).
      if [ "$tag" = ref ] && [ "${E2_WARMUP:-0}" != 0 ]; then
        python -m ftserve.pd_loadgen --launch $L --run-id ${D}_e2_warmup_s$s --policy backup \
            --rate 1 --duration $E2_WARMUP --lengths $LENGTHS --max-tokens 256 --seed $((1000 + s)) \
            --out lab/runs/e2_warmup
      fi
      kill=""
      if [ "$tag" != ref ]; then kill="--kill-worker 1 --kill-at 60"; fi
      python -m ftserve.pd_loadgen --launch $L --run-id ${D}_e2_${tag}_s$s $args $COMMON $kill --seed $s
      if [ "$tag" != ref ]; then python lab/workers.py restart --launch $L --worker 1; fi
    done
  done
  # E2_SKIP_ANALYSIS=1: runs only (e.g. extra configs on a day that already has an E2 summary, which
  # `analyze crash` would overwrite; no ref run that day for `compare`) -- analyse by hand, see LOG.md
  if [ -n "${E2_SKIP_ANALYSIS:-}" ]; then return 0; fi
  python -m ftserve.analyze crash results/lab/${D}_e2_*_s?.csv --tag ${D}_e2
  for s in $SEEDS; do   # do restored requests produce the same tokens as the no-crash run?
    for c in backup backup_int8_lw recompute retry_prefill; do
      python -m ftserve.analyze compare results/lab/${D}_e2_ref_s$s.tokens.jsonl \
          results/lab/${D}_e2_${c}_s$s.tokens.jsonl --csv results/lab/${D}_e2_${c}_s$s.csv
    done
  done
}

e2_final() {  # ONE analysis over all E2 crash runs of every day (no GPU needed): the report's source
  # Same seed = same prompts, same arrival times, same kill time (pd_loadgen --seed), so runs from
  # different days / launches are paired by seed (analyze.py paired, D-13). Uses only files directly in
  # results/lab/ (the failed first attempt sits in a subfolder and is never used). Refuses if two runs
  # exist for the same config and seed -- then decide in LOG.md which one counts.
  T=${E2_FINAL_TAG:-${D}_e2_final}
  CONFIGS=${E2_FINAL_CONFIGS:-"ref recompute retry_prefill backup backup_int8_lw retry_prefill_10g backup_10g"}
  files=()
  for c in $CONFIGS; do
    n=0
    for s in 1 2 3 4 5 6 7 8 9; do
      m=( results/lab/20??-??-??_e2_${c}_s$s.csv )
      if [ ! -e "${m[0]}" ]; then continue; fi
      if [ ${#m[@]} -gt 1 ]; then echo "two runs for $c seed $s: ${m[*]} -- keep one (LOG.md)"; exit 1; fi
      files+=( "${m[0]}" ); n=$((n + 1))
    done
    echo "$c: $n seeds"
  done
  python -m ftserve.analyze crash "${files[@]}" --tag $T
  python -m ftserve.analyze paired "${files[@]}" --ours backup --tag ${T}_local
  if [[ " $CONFIGS " == *" backup_10g "* ]]; then
    python -m ftserve.analyze paired "${files[@]}" --ours backup_10gbps --tag ${T}_10g
  fi
  # same tokens as the no-crash run of the same seed? (one line per config and seed)
  for s in 1 2 3 4 5 6 7 8 9; do
    ref=( results/lab/20??-??-??_e2_ref_s$s.tokens.jsonl )
    if [ ! -e "${ref[0]}" ]; then continue; fi
    for c in $CONFIGS; do
      if [ "$c" = ref ]; then continue; fi
      run=( results/lab/20??-??-??_e2_${c}_s$s.csv )
      if [ ! -e "${run[0]}" ]; then continue; fi
      echo "== $c seed $s (vs ${ref[0]##*/})"
      python -m ftserve.analyze compare "${ref[0]}" "${run[0]%.csv}.tokens.jsonl" --csv "${run[0]}"
    done
  done | tee results/lab/${T}_compare.txt
  python -m ftserve.plots crash results/lab/${T}_summary.csv --out figures/$T
}

e3() {  # does an 8-bit backup change the output? real text, greedy decoding
  L=${D}_e3
  python -m ftserve.pd_launch up --launch $L --gpu $GPU --model "$MODEL" --decodes 1 \
      --mem-p 0.42 --mem-d 0.42 --max-len 8448 --quant int8
  trap "down $L" EXIT
  for n in 1024 4096; do
    python -m ftserve.quality run --launch $L --run-id ${D}_e3_n$n --text-file data/pg1342.txt \
        --length $n --prompts 30 --max-tokens 128 --gs 16,64
    python -m ftserve.analyze quality results/lab/${D}_e3_n$n.csv --tag ${D}_e3_n$n
  done
}

e4() {  # fault propagation: ONE decode instance, killed and cold-restarted; watch the prefill side
  L=${D}_e4
  python -m ftserve.pd_launch up --launch $L --gpu $GPU --model "$MODEL" --decodes 1 \
      --mem-p 0.42 --mem-d 0.42 --max-len 8448 --quant int8
  trap "down $L" EXIT
  grep -h "KV cache size\|Maximum concurrency" lab/runs/${L}_prefill0.out || true  # P's KV capacity
  for s in $SEEDS; do
    for p in backup recompute; do
      python -m ftserve.pd_loadgen --launch $L --run-id ${D}_e4_${p}_s$s --policy $p --rate 1 \
          --duration 180 --lengths 1024,2048,4096 --max-tokens 256 --kill-worker 1 --kill-at 60 \
          --restart-after 5 --seed $s
    done
  done
  python -m ftserve.analyze crash results/lab/${D}_e4_*_s?.csv --tag ${D}_e4
}

"$@"
