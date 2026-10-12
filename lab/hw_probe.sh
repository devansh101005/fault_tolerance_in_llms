#!/bin/bash
# hw_probe.sh -- one command to record the hardware/software facts of THIS lab PC (read-only).
# usage (from anywhere):  bash lab/hw_probe.sh [--no-gpu-bench]
# output: results/lab/hw_<hostname>_<date>.json and .txt   (details: lab/hw_probe.py)
# Uses the project venv if it exists (for torch/vLLM checks), else the system python3.
cd "$(dirname "$0")/.." || exit 1
PY=~/venvs/csd493/bin/python
[ -x "$PY" ] || PY=python3
echo "hw_probe on $(hostname) with $($PY --version 2>&1)"
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader 2>/dev/null \
    | grep -q . && echo "NOTE: GPU processes found -- the GPU benchmark will be skipped"
exec "$PY" lab/hw_probe.py "$@"
