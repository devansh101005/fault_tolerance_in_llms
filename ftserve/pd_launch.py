"""
pd_launch.py -- start one prefill (P) and one or more decode (D) vLLM instances on ONE GPU, joined
by our BackupConnector. Uses lab/workers.py, so kill/stop only ever touch PIDs we started.

    worker 0 = prefill   port base     kv_role kv_producer: computes prompts, writes backups
    worker 1 = decode    port base+1   kv_role kv_consumer: loads the hand-off, generates tokens
    worker 2 = decode    port base+2   (with --decodes 2) the survivor that takes over after a crash

Settings and why:
    --max-num-batched-tokens = --max-len   a prompt must be prefilled in ONE step, else the
                                           connector cannot back it up (chunked prefill)
    --block-size 16                        fixed, because backup keys are made per 16-token block
    decode: --no-enable-prefix-caching     a decode instance gets its KV from the store; its own
                                           cache would hide what we want to measure
    prefill keeps prefix caching on        needed by the retry_prefill baseline (like LMCache)

USAGE (from the repo root)
    python -m ftserve.pd_launch up --launch 2026-11-30_pd --gpu 0 --model Qwen/Qwen2.5-1.5B-Instruct \
        --decodes 2 --mem-p 0.30 --mem-d 0.28 --max-len 17408 --quant int8
    python lab/workers.py status --launch 2026-11-30_pd
    python lab/workers.py kill   --launch 2026-11-30_pd --worker 1     # crash decode instance 1
    python -m ftserve.pd_launch down --launch 2026-11-30_pd            # stop all, empty the store
    python -m ftserve.pd_launch up --launch t --mock --decodes 2       # laptop: fake servers
"""

import argparse
import json
import os
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lab"))
import workers  # noqa: E402

BLOCK = 16


def default_store(mock):
    return os.path.join("lab", "runs", "mock", "store") if mock or os.name == "nt" else "/dev/shm/csd493_kv"


def safe_to_clear(store):
    """Only ever empty folders that are clearly ours."""
    p = os.path.abspath(store).replace("\\", "/")
    return p.startswith("/dev/shm/csd493") or "/lab/runs/" in p


def kv_config(role, store, quant):
    return json.dumps({
        "kv_connector": "BackupConnector", "kv_connector_module_path": "ftserve.backup_connector",
        "kv_role": role, "kv_connector_extra_config": {"store_path": store, "backup_quant": quant}})


def cmd_up(a):
    os.makedirs(workers.RUNS, exist_ok=True)
    if os.path.exists(workers.pids_path(a.launch)):
        old = workers.load(a.launch)
        if any(workers.is_ours(old, w) for w in old["workers"]):
            sys.exit(f"instances of '{a.launch}' are still running -- run `down` first")
    if not a.mock and not workers.gpus_free([a.gpu]) and not a.force:
        sys.exit("the GPU looks busy (or nvidia-smi failed). Check nvidia-smi; --force to override.")
    store = a.store or default_store(a.mock)
    if os.path.isdir(store) and os.listdir(store):
        if not safe_to_clear(store):
            sys.exit(f"store {store} is not empty and not one of ours -- choose another --store")
        shutil.rmtree(store)
    os.makedirs(store, exist_ok=True)
    # vLLM must be able to `import ftserve.backup_connector`
    os.environ["PYTHONPATH"] = ROOT + os.pathsep + os.environ.get("PYTHONPATH", "")

    roles = ["prefill"] + ["decode"] * a.decodes
    state = dict(launch=a.launch, mock=a.mock, model=a.model, gpu_mem=a.mem_d, extra=[], pythonpath=ROOT,
                 mock_script=os.path.join("ftserve", "mock_pd.py") if a.mock else None,
                 workers=[], pd={"roles": roles, "store": store, "block_size": BLOCK, "quant": a.quant})
    # --no-enable-chunked-prefill: never split a prompt over several steps (a split prompt is NOT
    # backed up). With chunking on, a prompt arriving while another is prefilled in the same step
    # was split: 198 "NOT backed up" warnings in the first E2 attempt (LOG 2026-11-27).
    common = ["--max-model-len", str(a.max_len), "--max-num-batched-tokens", str(a.max_len),
              "--no-enable-chunked-prefill",
              "--block-size", str(BLOCK), "--max-num-seqs", str(a.max_seqs)] + a.extra.split()
    for i, role in enumerate(roles):
        kv_role = "kv_producer" if role == "prefill" else "kv_consumer"
        w = dict(worker=i, role=role, gpu=None if a.mock else a.gpu, port=a.base_port + i,
                 log=os.path.join(workers.RUNS, f"{a.launch}_{role}{i}.out"),
                 gpu_mem=a.mem_p if role == "prefill" else a.mem_d,
                 extra=common + ["--kv-transfer-config", kv_config(kv_role, store, a.quant)]
                 + ([] if role == "prefill" else ["--no-enable-prefix-caching"]),
                 mock_extra=["--role", role, "--store", store, "--quant", a.quant])
        state["workers"].append(w)
        workers.start(state, w)
        workers.save(state)
        print(f"{role} {i}: port={w['port']} pid={w['pid']} log={w['log']}", flush=True)
        # one at a time: vLLM checks free GPU memory while starting
        w["ready_s"] = workers.wait_healthy(w["port"], w["started"], a.timeout,
                                            lambda: workers.still_running(state, w))
        workers.save(state)
        if not w["ready_s"]:
            sys.exit(f"{role} {i} did not come up -- see {w['log']}; run `down` to stop the others")
        print(f"{role} {i}: ready after {w['ready_s']:.1f} s", flush=True)
    print(f"store: {store}")


def cmd_down(a):
    state = workers.load(a.launch)
    for w in state["workers"]:
        workers.stop(state, w)
        print(f"worker {w['worker']} ({w.get('role')}): stopped")
    store = state.get("pd", {}).get("store")
    if store and os.path.isdir(store) and safe_to_clear(store) and not a.keep_store:
        shutil.rmtree(store)
        print(f"emptied {store}")


def load_cluster(launch):
    """(prefill url, [decode urls], model, store, block size, state) of a launch."""
    state = workers.load(launch)
    pd = state["pd"]
    urls = [f"http://127.0.0.1:{w['port']}" for w in state["workers"]]
    prefill = [u for u, r in zip(urls, pd["roles"]) if r == "prefill"][0]
    decodes = [u for u, r in zip(urls, pd["roles"]) if r == "decode"]
    return prefill, decodes, state["model"], pd["store"], pd["block_size"], state


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    up = sub.add_parser("up")
    up.add_argument("--launch", required=True)
    up.add_argument("--gpu", default="0", help="the GPU allotted to Devansh")
    up.add_argument("--model", default="Qwen/Qwen2.5-1.5B-Instruct")
    up.add_argument("--decodes", type=int, default=2)
    up.add_argument("--mem-p", type=float, default=0.30, help="GPU memory share of the prefill instance")
    up.add_argument("--mem-d", type=float, default=0.28, help="GPU memory share of each decode instance")
    up.add_argument("--max-len", type=int, default=17408, help="max prompt + output tokens")
    up.add_argument("--max-seqs", type=int, default=32)
    up.add_argument("--quant", choices=["none", "int8"], default="int8",
                    help="int8: also write an 8-bit backup copy")
    up.add_argument("--store", default=None)
    up.add_argument("--base-port", type=int, default=8100)
    up.add_argument("--extra", default="", help='more vllm serve flags, e.g. "--enforce-eager"')
    up.add_argument("--timeout", type=float, default=900)
    up.add_argument("--mock", action="store_true")
    up.add_argument("--force", action="store_true")
    down = sub.add_parser("down")
    down.add_argument("--launch", required=True)
    down.add_argument("--keep-store", action="store_true")
    a = ap.parse_args()
    {"up": cmd_up, "down": cmd_down}[a.cmd](a)


if __name__ == "__main__":
    main()
