"""
net_bench.py -- measure the real network between two lab PCs: throughput (Gbps) in both
directions and round-trip latency. Pure Python standard library (no installs); works in WSL
and in Windows Python.

USAGE
    on PC A (receiver):  python lab/net_bench.py serve --port 5201
    on PC B (sender):    python lab/net_bench.py send --to <IP of A> --port 5201 --gb 1 [--save]
    local self-test:     run both on one PC with --to 127.0.0.1

HOW IT MEASURES (one TCP connection, Nagle off)
    rtt      --pings tiny 1-byte messages, each waits for the 1-byte answer -> min / median ms
    upload   B sends --gb GB in 4 MiB chunks; A answers once it has received ALL bytes;
             throughput = bytes x 8 / (time from first byte sent to A's answer)
    download A sends --gb GB to B; timed on B from the request to the last byte received
--save writes results/lab/net_<this host>_to_<target>_<date>.json (never overwrites).
NOTE: WSL2 by default sits behind NAT (its own 172.x address). Another PC cannot reach a
server inside WSL until Windows forwards the port -- see docs/LAB_HARDWARE.md.
"""

import argparse
import datetime
import json
import os
import socket
import statistics
import struct
import sys
import time

CHUNK = 4 << 20  # 4 MiB


def recv_exact(conn, n):
    buf = bytearray()
    while len(buf) < n:
        part = conn.recv(min(n - len(buf), CHUNK))
        if not part:
            raise ConnectionError("connection closed early")
        buf += part
    return bytes(buf)


def drain(conn, n):
    """Receive and discard n bytes."""
    left = n
    while left:
        part = conn.recv(min(left, CHUNK))
        if not part:
            raise ConnectionError("connection closed early")
        left -= len(part)


def pour(conn, n):
    """Send n bytes of zeros."""
    block = bytes(CHUNK)
    left = n
    while left:
        k = min(left, CHUNK)
        conn.sendall(block[:k] if k < CHUNK else block)
        left -= k


def serve(a):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("0.0.0.0", a.port))
    srv.listen(1)
    print(f"net_bench server on {socket.gethostname()}, port {a.port} (Ctrl+C to stop)", flush=True)
    while True:
        conn, peer = srv.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        print(f"client {peer[0]}", flush=True)
        try:
            while True:
                cmd = conn.recv(1)
                if not cmd or cmd == b"Q":
                    break
                if cmd == b"P":                                   # ping
                    conn.sendall(b"p")
                elif cmd == b"U":                                 # client uploads n bytes
                    (n,) = struct.unpack("!Q", recv_exact(conn, 8))
                    drain(conn, n)
                    conn.sendall(b"u")
                elif cmd == b"D":                                 # client downloads n bytes
                    (n,) = struct.unpack("!Q", recv_exact(conn, 8))
                    pour(conn, n)
        except ConnectionError as ex:
            print("client error:", ex, flush=True)
        finally:
            conn.close()
        if a.once:
            break


def send(a):
    n = int(a.gb * 1e9)
    conn = socket.create_connection((a.to, a.port), timeout=a.timeout)
    conn.settimeout(None)  # the timeout is for connecting only; 1 GB at 1 Gbps takes ~8 s
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)

    rtts = []
    for _ in range(a.pings):
        t = time.perf_counter()
        conn.sendall(b"P")
        recv_exact(conn, 1)
        rtts.append((time.perf_counter() - t) * 1000)

    t = time.perf_counter()
    conn.sendall(b"U" + struct.pack("!Q", n))
    pour(conn, n)
    recv_exact(conn, 1)
    up_s = time.perf_counter() - t

    t = time.perf_counter()
    conn.sendall(b"D" + struct.pack("!Q", n))
    drain(conn, n)
    down_s = time.perf_counter() - t
    conn.sendall(b"Q")
    conn.close()

    r = {"from": socket.gethostname(), "to": a.to, "port": a.port, "bytes": n,
         "rtt_ms_min": round(min(rtts), 3), "rtt_ms_median": round(statistics.median(rtts), 3),
         "upload_gbps": round(n * 8 / up_s / 1e9, 3), "download_gbps": round(n * 8 / down_s / 1e9, 3),
         "upload_s": round(up_s, 3), "download_s": round(down_s, 3),
         "at": datetime.datetime.now().isoformat(timespec="seconds"), "command": " ".join(sys.argv)}
    kv = 470e6  # 16K tokens of Qwen2.5-1.5B KV cache (28,672 B/token)
    print(f"RTT       min {r['rtt_ms_min']} ms, median {r['rtt_ms_median']} ms ({a.pings} pings)")
    print(f"upload    {r['upload_gbps']} Gbps ({n / 1e9:g} GB in {r['upload_s']} s)")
    print(f"download  {r['download_gbps']} Gbps ({n / 1e9:g} GB in {r['download_s']} s)")
    print(f"=> a 470 MB KV cache (16K tokens, Qwen2.5-1.5B) would take "
          f"~{kv * 8 / (min(r['upload_gbps'], r['download_gbps']) * 1e9):.2f} s on this path")
    if a.save:
        os.makedirs(os.path.join("results", "lab"), exist_ok=True)
        path = os.path.join("results", "lab", f"net_{r['from']}_to_{a.to}_{datetime.date.today()}.json")
        if os.path.exists(path):
            path = path[:-5] + time.strftime("_%H%M%S") + ".json"
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(r, fh, indent=2)
        print("wrote", path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=5201)
    s.add_argument("--once", action="store_true", help="exit after one client (for tests)")
    c = sub.add_parser("send")
    c.add_argument("--to", required=True, help="IP address of the PC running 'serve'")
    c.add_argument("--port", type=int, default=5201)
    c.add_argument("--gb", type=float, default=1.0, help="GB to send each way")
    c.add_argument("--pings", type=int, default=50)
    c.add_argument("--timeout", type=float, default=10.0, help="seconds to wait for the connection")
    c.add_argument("--save", action="store_true", help="write a JSON result to results/lab/")
    a = ap.parse_args()
    serve(a) if a.cmd == "serve" else send(a)


if __name__ == "__main__":
    main()
