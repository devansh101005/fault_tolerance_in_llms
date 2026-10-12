"""
hw_probe.py -- collect the hardware/software facts of one lab PC that matter for our project
(run it through lab/hw_probe.sh). READ-ONLY: no installs, no sudo, no network scans.

WHAT IT COLLECTS
    1 identity    Linux + Windows hostname, IPv4, OS/kernel, WSL version
    2 GPUs        nvidia-smi: model, memory, driver/CUDA, PCIe gen/width, bus id, topo, NVLink, processes
    3 CPU/memory  lscpu, free, disk free in ~ and on C:, Windows RAM
    4 network     Windows adapters (link speed), RDMA, /dev/infiniband
    5 benchmark   1 GiB CPU<->GPU copies (pageable + pinned), GPU0->GPU1 if 2+ GPUs;
                  --bench-repeats runs (default 5), each in a fresh process -> mean +- 95% CI.
                  SKIPPED if any GPU has a process or >500 MiB in use (shared machine), or --no-gpu-bench.
    6 software    vLLM version, KV connectors it registers, importable transfer libraries
OUTPUT
    results/lab/hw_<hostname>_<date>.json (all raw outputs + key facts) and .txt (readable).
    Never overwrites: adds _HHMM if the file exists.
"""

import argparse
import datetime
import importlib.metadata
import importlib.util
import json
import os
import re
import shutil
import socket
import statistics
import subprocess
import sys
import time

PS = "/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe"
WSL_EXE = "/mnt/c/Windows/System32/wsl.exe"
raw = {}  # section -> list of {"command", "output"}


def run(section, cmd, timeout=60, cwd=None):
    """Run a shell command, keep its output under `section`, return the output text."""
    try:
        p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout,
                           cwd=cwd, errors="replace")
        out = (p.stdout + p.stderr).replace("\r", "").replace("\x00", "").strip()
    except subprocess.TimeoutExpired:
        out = f"[timed out after {timeout} s]"
    raw.setdefault(section, []).append({"command": cmd, "output": out})
    return out


def ps(section, script, timeout=90):
    """Run a PowerShell command on the Windows side (only inside WSL)."""
    if not os.path.exists(PS):
        raw.setdefault(section, []).append({"command": "powershell: " + script, "output": "[no powershell.exe]"})
        return ""
    return run(section, f"{PS} -NoProfile -Command '{script}'", timeout, cwd="/mnt/c")


def ps_json(section, script):
    out = ps(section, script + " | ConvertTo-Json -Depth 3")
    try:
        data = json.loads(out)
        return data if isinstance(data, list) else [data]
    except (ValueError, TypeError):
        return []


# ---------- 1-4: facts ----------

def identity():
    f = {"hostname_linux": socket.gethostname(), "kernel": run("identity", "uname -r"),
         "os": run("identity", "grep PRETTY_NAME /etc/os-release | cut -d= -f2 | tr -d '\"'"),
         "wsl_ipv4": run("identity", "ip -4 -o addr show eth0 | awk '{print $4}'")}
    f["hostname_windows"] = ps("identity", "$env:COMPUTERNAME")
    f["windows"] = ps("identity", '(Get-CimInstance Win32_OperatingSystem).Caption + " " + '
                                  '(Get-CimInstance Win32_OperatingSystem).Version')
    f["pc_model"] = ps("identity", '(Get-CimInstance Win32_ComputerSystem).Manufacturer + " " + '
                                   '(Get-CimInstance Win32_ComputerSystem).Model')
    f["windows_ipv4"] = [a.get("IPAddress") for a in ps_json(
        "identity", "Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.InterfaceAlias -notlike \"*WSL*\" "
                    "-and $_.IPAddress -notlike \"127.*\"} | Select InterfaceAlias,IPAddress")]
    f["wsl_version"] = run("identity", f"{WSL_EXE} --version", cwd="/mnt/c") if os.path.exists(WSL_EXE) else ""
    wslconfig = f"/mnt/c/Users/{ps('identity', '$env:USERNAME').strip()}/.wslconfig"
    f["wslconfig"] = open(wslconfig).read() if os.path.exists(wslconfig) else "none (WSL default: NAT networking)"
    return f


def gpus():
    q = ("index,name,uuid,pci.bus_id,memory.total,memory.used,driver_version,pcie.link.gen.current,"
         "pcie.link.gen.max,pcie.link.width.current,pcie.link.width.max")
    out = run("gpus", f"nvidia-smi --query-gpu={q} --format=csv,noheader,nounits")
    keys = q.split(",")
    rows = [dict(zip(keys, [x.strip() for x in line.split(",")])) for line in out.splitlines() if "," in line]
    apps = run("gpus", "nvidia-smi --query-compute-apps=gpu_uuid,pid,process_name,used_memory --format=csv,noheader")
    run("gpus", "nvidia-smi")
    run("gpus", "nvidia-smi topo -m")
    nvlink = run("gpus", "nvidia-smi nvlink --status")
    return {"count": len(rows), "gpus": rows, "processes": [l for l in apps.splitlines() if l.strip()],
            "cuda_version": (re.findall(r"CUDA Version: ([0-9.]+)", run("gpus", "nvidia-smi | head -4")) or [""])[0],
            "nvlink": "none" if ("not" in nvlink.lower() or not nvlink.strip()) else nvlink,
            "windows_video_adapters": [a.get("Name") for a in ps_json(
                "gpus", "Get-CimInstance Win32_VideoController | Select Name")]}


def cpu_memory():
    lscpu = run("cpu_memory", "lscpu")
    pick = lambda k: (re.findall(rf"^{k}:\s*(.+)$", lscpu, re.M) or [""])[0].strip()
    mem_kb = int((re.findall(r"MemTotal:\s+(\d+)", open("/proc/meminfo").read()) or [0])[0])
    run("cpu_memory", "free -h")
    win_ram = ps("cpu_memory", "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB,1)")
    return {"cpu": pick("Model name"), "logical_cpus": pick(r"CPU\(s\)"),
            "windows_cores": ps("cpu_memory", "(Get-CimInstance Win32_Processor).NumberOfCores"),
            "ram_wsl_gb": round(mem_kb / 1024 / 1024, 1), "ram_windows_gb": win_ram,
            "disk_home_free_gb": round(shutil.disk_usage(os.path.expanduser("~")).free / 1e9, 1),
            "disk_c_free_gb": round(shutil.disk_usage("/mnt/c").free / 1e9, 1) if os.path.exists("/mnt/c") else None}


def network():
    nics = ps_json("network", "Get-NetAdapter | Select Name,InterfaceDescription,Status,LinkSpeed,MacAddress")
    rdma = ps("network", "try { Get-NetAdapterRdma -ErrorAction Stop | Select Name,Enabled,Operational | "
                         "Format-Table -AutoSize | Out-String } catch { $_.Exception.Message }")
    run("network", "ip -4 addr show eth0")
    return {"adapters": [{k: n.get(k) for k in ("Name", "InterfaceDescription", "Status", "LinkSpeed")} for n in nics],
            "physical_up": [f"{n.get('Name')}: {n.get('LinkSpeed')}" for n in nics
                            if n.get("Status") == "Up" and "Hyper-V" not in str(n.get("InterfaceDescription"))],
            "rdma": rdma.strip(), "dev_infiniband": os.path.exists("/dev/infiniband"),
            "ibv_devices": shutil.which("ibv_devices") is not None}


# ---------- 5: GPU micro-benchmark ----------

def bench_once():
    """One copy benchmark in THIS process; prints a JSON dict. Run as a subprocess by gpu_bench()."""
    import torch
    gib = 1 << 30

    def bench(src, dst, reps=5):
        dst.copy_(src); torch.cuda.synchronize()
        s, e = torch.cuda.Event(enable_timing=True), torch.cuda.Event(enable_timing=True)
        ts = []
        for _ in range(reps):
            s.record(); dst.copy_(src); e.record(); torch.cuda.synchronize()
            ts.append(s.elapsed_time(e) / 1000)
        return round(src.numel() / sorted(ts)[len(ts) // 2] / 1e9, 2)  # GB/s (10^9), median of reps

    r = {"torch": torch.__version__}
    dev = torch.empty(gib, dtype=torch.uint8, device="cuda:0")
    host = torch.ones(gib, dtype=torch.uint8)
    r["pageable_h2d"], r["pageable_d2h"] = bench(host, dev), bench(dev, host)
    try:
        t0 = time.time()
        pinned = host.pin_memory()
        r["pin_1gib_s"] = round(time.time() - t0, 2)
        r["pinned_h2d"], r["pinned_d2h"] = bench(pinned, dev), bench(dev, pinned)
    except Exception as ex:  # pinned memory may be unavailable (e.g. some WSL setups)
        r["pinned_error"] = f"{type(ex).__name__}: {ex}"
    if torch.cuda.device_count() > 1:
        r["peer_0_1"] = torch.cuda.can_device_access_peer(0, 1)
        r["gpu0_to_gpu1"] = bench(dev, torch.empty(gib, dtype=torch.uint8, device="cuda:1"))
    print(json.dumps(r))


def gpu_bench(g, skip, repeats):
    """Copy speeds, measured `repeats` times, each in a FRESH process: on the lab PC the speed
    is stable inside one process but varies between processes (LOG 2026-10-12)."""
    if skip:
        return {"skipped": "--no-gpu-bench"}
    busy = [x for x in g["gpus"] if int(x.get("memory.used", "0") or 0) > 500]
    if g["processes"] or busy:
        return {"skipped": f"GPU in use (processes={g['processes']}, busy={[x['index'] for x in busy]})"}
    if importlib.util.find_spec("torch") is None:
        return {"skipped": "torch not importable with this Python"}
    runs = []
    for _ in range(repeats):
        p = subprocess.run([sys.executable, os.path.abspath(__file__), "--bench-once"],
                           capture_output=True, text=True, timeout=300)
        try:
            runs.append(json.loads(p.stdout.strip().splitlines()[-1]))
        except (ValueError, IndexError):
            return {"error": (p.stdout + p.stderr)[-2000:], "runs": runs}
    r = {"bytes": 1 << 30, "unit": "GB/s (1e9 bytes/s); each run = median of 5 copies",
         "repeats": repeats, "runs": runs}
    t95 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262]
    for k in ("pageable_h2d", "pageable_d2h", "pinned_h2d", "pinned_d2h", "gpu0_to_gpu1"):
        v = [x[k] for x in runs if k in x]
        if len(v) >= 2:
            ci = t95[min(len(v), 10) - 2] * statistics.stdev(v) / len(v) ** 0.5
            r[k] = {"mean": round(statistics.fmean(v), 2), "ci95": round(ci, 2), "min": min(v), "max": max(v)}
    return r


# ---------- 6: software for prefill/decode split serving ----------

def software():
    s = {"python": sys.version.split()[0]}
    for pkg in ("vllm", "torch", "nvidia-nccl-cu13", "nvidia-nccl-cu12", "transformers"):
        try:
            s[pkg] = importlib.metadata.version(pkg)
        except importlib.metadata.PackageNotFoundError:
            s[pkg] = None
    s["importable"] = {m: importlib.util.find_spec(m) is not None
                       for m in ("nixl", "ucp", "ucxx", "lmcache", "mooncake", "ray")}
    spec = importlib.util.find_spec("vllm")
    if spec and spec.origin:
        root = os.path.dirname(spec.origin)
        factory = os.path.join(root, "distributed", "kv_transfer", "kv_connector", "factory.py")
        if os.path.exists(factory):
            s["kv_connectors"] = sorted(set(re.findall(r'register_connector\(\s*"([^"]+)"', open(factory).read())))
        cfg = os.path.join(root, "config", "kv_transfer.py")
        if os.path.exists(cfg):
            body = open(cfg).read().split("class KVTransferConfig", 1)[-1].split("\nclass ", 1)[0]
            s["kv_transfer_config_fields"] = re.findall(r"^    ([a-z_]+): ", body, re.M)
            s["kv_load_failure_policy"] = (re.findall(r"kv_load_failure_policy: (.+)", body) or [""])[0]
    return s


# ---------- output ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--no-gpu-bench", action="store_true")
    ap.add_argument("--bench-repeats", type=int, default=5, help="copy benchmark runs (fresh process each)")
    ap.add_argument("--bench-once", action="store_true", help=argparse.SUPPRESS)  # internal
    ap.add_argument("--out", default=os.path.join("results", "lab"))
    a = ap.parse_args()
    if a.bench_once:
        return bench_once()

    t0 = time.time()
    facts = {"collected_at": datetime.datetime.now().isoformat(timespec="seconds")}
    for name, fn in (("identity", identity), ("gpus", gpus), ("cpu_memory", cpu_memory), ("network", network)):
        print(f"collecting {name} ...", flush=True)
        facts[name] = fn()
    print("GPU benchmark ...", flush=True)
    facts["gpu_bench"] = gpu_bench(facts["gpus"], a.no_gpu_bench, a.bench_repeats)
    print("software ...", flush=True)
    facts["software"] = software()
    facts["seconds"] = round(time.time() - t0, 1)

    os.makedirs(a.out, exist_ok=True)
    base = os.path.join(a.out, f"hw_{socket.gethostname()}_{datetime.date.today()}")
    if os.path.exists(base + ".json"):
        base += time.strftime("_%H%M")
    with open(base + ".json", "w", encoding="utf-8") as fh:
        json.dump({"facts": facts, "raw": raw}, fh, indent=2)
    with open(base + ".txt", "w", encoding="utf-8") as fh:
        fh.write(f"# hw_probe {facts['collected_at']} on {socket.gethostname()}\n\n## KEY FACTS\n")
        fh.write(json.dumps(facts, indent=2) + "\n\n## RAW COMMAND OUTPUTS\n")
        for section, items in raw.items():
            for it in items:
                fh.write(f"\n### [{section}] $ {it['command']}\n{it['output']}\n")
    print(json.dumps({k: v for k, v in facts["gpu_bench"].items() if k != "runs"}, indent=1))
    print(f"wrote {base}.json and {base}.txt ({facts['seconds']} s)")


if __name__ == "__main__":
    main()
