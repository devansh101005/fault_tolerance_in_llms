"""
workers.py -- start, crash, restart and stop the worker servers of one launch, safely.

SAFETY RULE (CLAUDE.md): the lab machine is shared, so we may only kill processes WE started.
    - Every worker we start is written to lab/runs/<launch>.pids (JSON).
    - kill / stop only touch PIDs from that file, and only after checking the PID still
      belongs to our worker (Linux: its command line contains "vllm" / "mock_vllm.py" and it
      leads its own process group -- guards against the PID being reused by someone else).
    - Each worker runs in its own process group, and a kill hits the whole group, because
      `vllm serve` starts helper processes (e.g. the engine process). If only the parent
      died, a helper could keep holding GPU memory and the "crash" would not be real.
      [UNVERIFIED: the exact process tree of the installed vLLM -- check with
      `ps -o pid,pgid,cmd --forest -u $USER` on day 1.]

GPU RULE: real workers need --gpus (the indices allotted to Devansh). Before starting,
we read nvidia-smi and refuse if a chosen GPU already has >1000 MiB in use.

USAGE
    python lab/workers.py launch  --launch 2026-10-06_w2 --gpus 0,1 --model Qwen/Qwen2.5-0.5B-Instruct
    python lab/workers.py launch  --launch 2026-10-06_w2 --gpus 0,0 --gpu-mem 0.4 --stagger  # 2 workers, 1 GPU
    python lab/workers.py launch  --launch test --mock --n 2     # laptop: fake servers
    python lab/workers.py status  --launch test
    python lab/workers.py kill    --launch test --worker 1        # simulated crash (SIGKILL)
    python lab/workers.py restart --launch test --worker 1        # relaunch, print reload time
    python lab/workers.py stop    --launch test                   # end of slot: stop all of ours
"""

import argparse
import json
import os
import shlex
import signal
import subprocess
import sys
import time
import urllib.request

IS_WIN = os.name == "nt"
RUNS = os.path.join("lab", "runs")


# ---------- the .pids file ----------

def pids_path(launch):
    return os.path.join(RUNS, f"{launch}.pids")


def load(launch):
    with open(pids_path(launch)) as fh:
        return json.load(fh)


def save(state):
    with open(pids_path(state["launch"]), "w") as fh:
        json.dump(state, fh, indent=2)


# ---------- starting and checking ----------

def mock_script(state):
    return state.get("mock_script") or os.path.join("lab", "mock_vllm.py")


def command(state, w):
    # Per-worker settings (w["gpu_mem"], w["extra"]) are used by ftserve/pd_launch.py, where the
    # prefill and decode instances need different flags. Plain launches leave them unset.
    if state["mock"]:
        return [sys.executable, mock_script(state), "--port", str(w["port"])] + w.get("mock_extra", [])
    return (["vllm", "serve", state["model"], "--port", str(w["port"]),
             "--gpu-memory-utilization", str(w.get("gpu_mem", state["gpu_mem"]))]
            + state["extra"] + w.get("extra", []))


def start(state, w):
    """Start worker w in its own process group; record its PID and start time in w."""
    env = os.environ.copy()
    if not IS_WIN:
        # WSL2 appends the Windows PATH (/mnt/c/...). On the lab PC one of those folders belongs to
        # another user and is unreadable, so looking up a missing program (torch.compile runs
        # `nvcc --version`) fails with PermissionError instead of "not found" and vLLM crashes at
        # startup (LOG 2026-10-05). The workers need nothing from Windows, so drop those entries.
        env["PATH"] = os.pathsep.join(d for d in env.get("PATH", "").split(os.pathsep)
                                      if not d.startswith("/mnt/"))
        # FlashInfer's top-k/top-p sampler compiles a CUDA kernel on first use, which needs the
        # full CUDA toolkit (nvcc); the lab PC has only the driver. Use vLLM's PyTorch sampler.
        env.setdefault("VLLM_USE_FLASHINFER_SAMPLER", "0")
    if state.get("pythonpath"):
        # set by ftserve/pd_launch.py so vLLM can import our connector. Stored in the launch state,
        # not only in pd_launch's own environment, so a RESTART from another process (pd_loadgen,
        # `workers.py restart`) gets it too; without it the restarted instance died with
        # "No module named 'ftserve'" (LOG 2026-11-27, E4).
        env["PYTHONPATH"] = state["pythonpath"] + os.pathsep + env.get("PYTHONPATH", "")
    if w["gpu"] is not None:
        env["CUDA_DEVICE_ORDER"] = "PCI_BUS_ID"  # so GPU numbers mean the same as in nvidia-smi
        env["CUDA_VISIBLE_DEVICES"] = w["gpu"]
    log = open(w["log"], "a")
    log.write(f"\n=== start {time.strftime('%Y-%m-%d %H:%M:%S')} ===\n")
    log.flush()
    group = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if IS_WIN
             else {"start_new_session": True})
    w["cmd"] = command(state, w)
    p = subprocess.Popen(w["cmd"], env=env, stdout=log, stderr=subprocess.STDOUT, **group)
    w["pid"] = p.pid
    w["started"] = time.time()


def healthy(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as r:
            return r.status == 200
    except OSError:
        return False


def wait_healthy(port, since, timeout, alive=lambda: True):
    """Wait until /health answers. Return seconds since `since`, or None on timeout or if
    alive() says the worker process has died (so a crash at startup is seen at once)."""
    while time.time() - since < timeout:
        if healthy(port):
            return time.time() - since
        if not alive():
            return None
        time.sleep(0.5)
    return None


def is_ours(state, w):
    """True only if w's PID is alive AND still looks like the worker we started."""
    pid = w.get("pid")
    if not pid:
        return False
    if IS_WIN:  # laptop testing only
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"],
                             capture_output=True, text=True).stdout
        return f'"{pid}"' in out and "python" in out.lower()
    marker = os.path.basename(mock_script(state)) if state["mock"] else "vllm"
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            cmdline = fh.read().decode(errors="replace")
        return marker in cmdline and os.getpgid(pid) == pid
    except (OSError, ProcessLookupError):
        return False


def still_running(state, w):
    """Used only while waiting for a worker we just started: False once it has exited.
    Not a safety check: right after start, /proc/<pid>/cmdline is empty for a few ms
    (seen on the lab PC, LOG 2026-10-05), so is_ours() would wrongly say "not ours"."""
    if IS_WIN:
        return is_ours(state, w)
    try:
        with open(f"/proc/{w['pid']}/stat") as fh:
            return fh.read().rsplit(")", 1)[1].split()[0] != "Z"  # Z = exited, not yet reaped
    except OSError:
        return False


def gpus_free(gpus, limit_mib=1000):
    """Print memory used on the chosen GPUs; False if any is busy or nvidia-smi is missing."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=index,memory.used",
                              "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        print("nvidia-smi not available -- cannot check the GPUs")
        return False
    used = dict(tuple(x.strip() for x in line.split(",")) for line in out.strip().splitlines())
    ok = True
    for g in gpus:
        mib = int(used.get(g, 10**9))
        print(f"GPU {g}: {used.get(g, 'not found')} MiB in use")
        ok = ok and mib <= limit_mib
    return ok


# ---------- crash, restart, stop ----------

def kill(state, w):
    """Simulated crash: SIGKILL the worker and its whole process group. Returns kill time."""
    if not is_ours(state, w):
        raise RuntimeError(f"refusing to kill pid {w.get('pid')}: not a live worker of this launch")
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(w["pid"]), "/T", "/F"], capture_output=True)
    else:
        os.killpg(w["pid"], signal.SIGKILL)
    return time.time()


def restart(state, w, timeout):
    """Start a killed worker again. Returns reload time in seconds (None on timeout)."""
    if is_ours(state, w):
        raise RuntimeError(f"worker {w['worker']} is still running")
    start(state, w)
    save(state)
    w["ready_s"] = wait_healthy(w["port"], w["started"], timeout, lambda: still_running(state, w))
    save(state)
    return w["ready_s"]


def stop(state, w, grace=30):
    """Polite stop (SIGTERM), then SIGKILL after `grace` seconds."""
    if not is_ours(state, w):
        return
    if IS_WIN:
        subprocess.run(["taskkill", "/PID", str(w["pid"]), "/T", "/F"], capture_output=True)
        return
    os.killpg(w["pid"], signal.SIGTERM)
    t = time.time()
    while is_ours(state, w) and time.time() - t < grace:
        time.sleep(0.5)
    if is_ours(state, w):
        os.killpg(w["pid"], signal.SIGKILL)


# ---------- command line ----------

def cmd_launch(a):
    os.makedirs(RUNS, exist_ok=True)
    if os.path.exists(pids_path(a.launch)):
        old = load(a.launch)
        if any(is_ours(old, w) for w in old["workers"]):
            sys.exit(f"workers of '{a.launch}' are still running -- stop them first")
    if a.mock:
        gpus = [None] * a.n
    else:
        if not a.gpus:
            sys.exit("--gpus is required (e.g. --gpus 0,1). Use only the GPUs allotted to you.")
        gpus = a.gpus.split(",")
        if not gpus_free(gpus) and not a.force:
            sys.exit("a chosen GPU looks busy (or nvidia-smi failed). Check nvidia-smi; --force to override.")
    state = dict(launch=a.launch, mock=a.mock, model=a.model, gpu_mem=a.gpu_mem,
                 extra=shlex.split(a.extra), workers=[])
    def wait(w):
        w["ready_s"] = wait_healthy(w["port"], w["started"], a.timeout, lambda: still_running(state, w))
        save(state)
        print(f"worker {w['worker']}: " + (f"ready after {w['ready_s']:.1f} s" if w["ready_s"]
                                           else f"NOT ready (exited, or timeout {a.timeout} s) -- see {w['log']}"))
        return w["ready_s"]

    for i, g in enumerate(gpus):
        w = dict(worker=i, gpu=g, port=a.base_port + i,
                 log=os.path.join(RUNS, f"{a.launch}_w{i}.out"))
        state["workers"].append(w)
        start(state, w)
        save(state)
        print(f"worker {i}: gpu={g} port={w['port']} pid={w['pid']} log={w['log']}")
        # --stagger: start the next worker only once this one is ready. Needed when several
        # workers share one GPU: vLLM checks free GPU memory while starting, and two workers
        # loading at the same moment can make that check fail.
        if a.stagger and not wait(w):
            sys.exit("stopping the launch: this worker did not come up (others already started "
                     "keep running -- use `stop`)")
    if not a.stagger:
        for w in state["workers"]:
            wait(w)


def cmd_status(a):
    state = load(a.launch)
    for w in state["workers"]:
        print(f"worker {w['worker']}: gpu={w['gpu']} port={w['port']} pid={w.get('pid')} "
              f"running={is_ours(state, w)} healthy={healthy(w['port'])}")


def cmd_kill(a):
    state = load(a.launch)
    kill(state, state["workers"][a.worker])
    print(f"killed worker {a.worker} (pid {state['workers'][a.worker]['pid']})")


def cmd_restart(a):
    state = load(a.launch)
    s = restart(state, state["workers"][a.worker], a.timeout)
    print(f"worker {a.worker}: " + (f"ready after {s:.1f} s" if s else "NOT ready (timeout)"))


def cmd_stop(a):
    state = load(a.launch)
    for w in state["workers"]:
        stop(state, w)
        print(f"worker {w['worker']}: stopped")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("launch", "status", "kill", "restart", "stop"):
        p = sub.add_parser(name)
        p.add_argument("--launch", required=True, help="name of this set of workers, e.g. 2026-10-06_w2")
        if name in ("kill", "restart"):
            p.add_argument("--worker", type=int, required=True)
        if name in ("launch", "restart"):
            p.add_argument("--timeout", type=float, default=900, help="seconds to wait for /health")
        if name == "launch":
            p.add_argument("--gpus", help="comma-separated GPU indices, e.g. 0,1")
            p.add_argument("--mock", action="store_true", help="start fake servers (laptop testing)")
            p.add_argument("--n", type=int, default=2, help="number of mock workers")
            p.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
            p.add_argument("--gpu-mem", type=float, default=0.85)
            p.add_argument("--base-port", type=int, default=8001)
            p.add_argument("--extra", default="", help='extra args for vllm serve, e.g. "--max-model-len 8192"')
            p.add_argument("--force", action="store_true")
            p.add_argument("--stagger", action="store_true",
                           help="start workers one after another (use when they share a GPU)")
    a = ap.parse_args()
    {"launch": cmd_launch, "status": cmd_status, "kill": cmd_kill,
     "restart": cmd_restart, "stop": cmd_stop}[a.cmd](a)


if __name__ == "__main__":
    main()
