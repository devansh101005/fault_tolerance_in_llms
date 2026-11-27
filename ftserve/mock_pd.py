"""
mock_pd.py -- FAKE prefill / decode servers for testing pd_client.py and the experiment scripts on
the laptop (no GPU, no vLLM). NEVER a source of results: mock runs write to lab/runs/mock/.

It speaks the small part of vLLM's API we use, and follows the same store rules (kvstore.py):
    prefill: writes a fake backup folder (2 fake "layer" files + COMPLETE) for every new prompt
             and returns the first token
    decode:  looks for the longest backup (unless ft_load is false), "loads" it, "recomputes" the
             rest, streams tokens; appends a record to <store>/_loads.jsonl like the real connector
Tokens are a fixed function of everything before them, like greedy decoding, so a request that
is restored after a crash must produce exactly the same tokens as one that never crashed.
Fake costs: prefill --us-per-token per computed token, load at --load-gbps (or ft_emu_gbps),
--decode-ms per output token.

USAGE (normally started by pd_launch.py --mock)
    python ftserve/mock_pd.py --port 8100 --role prefill --store lab/runs/mock/store
"""

import argparse
import json
import os
import sys
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ftserve import kvstore  # noqa: E402

A = None
BLOCK = 16
BYTES_PER_TOKEN = 1000          # fake KV size; int8 copy is 34/64 of it
PREFIX_SEEN = set()             # prefill side: fake GPU prefix cache (keys of computed blocks)


def next_token(prefix):
    return (prefix[-1] * 31 + prefix[-2] * 17 + len(prefix)) % 30000 + 100


def write_backup(ids):
    n = kvstore.stored_length(len(ids), BLOCK)
    if n == 0:
        return
    key = kvstore.key_for(ids[:n], BLOCK)
    if kvstore.is_complete(A.store, key):
        return
    d = os.path.join(A.store, key)
    os.makedirs(d, exist_ok=True)
    for layer in ("layer0", "layer1"):
        with open(os.path.join(d, f"{layer}.safetensors"), "wb") as fh:
            fh.write(b"\0" * (n * BYTES_PER_TOKEN // 2))
        if A.quant == "int8":
            with open(os.path.join(d, f"{layer}.int8.safetensors"), "wb") as fh:
                fh.write(b"\0" * (n * BYTES_PER_TOKEN * 34 // 64 // 2))
    kvstore.mark_complete(A.store, key, {"tokens": n, "quant": A.quant, "t": time.time()})


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # body ends when the connection closes; a kill cuts the stream

    def log_message(self, *args):
        pass

    def reply(self, code, obj=None, ctype="application/json"):
        body = b"" if obj is None else (obj if isinstance(obj, bytes) else json.dumps(obj).encode())
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            return self.reply(200)
        if self.path == "/metrics":
            return self.reply(200, b"vllm:num_requests_running 0\nvllm:num_requests_waiting 0\n",
                              "text/plain")
        self.reply(404)

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/tokenize":
            return self.reply(200, {"tokens": [100 + (ord(c) % 2000) for c in req["prompt"]]})
        if self.path != "/v1/completions":
            return self.reply(404)
        ids = [int(t) for t in req["prompt"]]
        params = req.get("kv_transfer_params") or {}
        n_out = int(req.get("max_tokens", 16))

        # ---- work before the first token: load + compute ----
        loaded, nbytes, quant = 0, 0, "none"
        if A.role == "decode" and params.get("ft_load", True):
            key, stored = kvstore.find_backup(A.store, ids, BLOCK)
            loaded = kvstore.load_tokens(stored, params.get("ft_max_load_tokens"), BLOCK)
            if loaded:
                d = os.path.join(A.store, key)
                full = any(f.endswith(".safetensors") and not f.endswith(".int8.safetensors")
                           for f in os.listdir(d))
                quant = "none" if full else "int8"
                nbytes = sum(os.path.getsize(os.path.join(d, f)) for f in os.listdir(d)
                             if f.endswith(".safetensors") and f.endswith(".int8.safetensors") != full)
                nbytes = nbytes * loaded // stored
        computed = len(ids) - loaded
        if A.role == "prefill":
            keys = kvstore.block_keys(ids, BLOCK)
            hit = max([k + 1 for k, key in enumerate(keys) if key in PREFIX_SEEN] or [0]) * BLOCK
            computed = len(ids) - min(hit, kvstore.stored_length(len(ids), BLOCK))
            PREFIX_SEEN.update(keys)
        gbps = float(params.get("ft_emu_gbps") or 0) or A.load_gbps
        work_s = computed * A.us_per_token / 1e6 + (nbytes * 8 / (gbps * 1e9) if nbytes else 0)
        time.sleep(work_s)
        if A.role == "prefill":
            write_backup(ids)
        if A.role == "decode" and loaded:
            kvstore.log_load(A.store, {"tag": str(params.get("ft_tag", "")), "tokens": loaded,
                                       "bytes": nbytes, "quant": quant,
                                       "layerwise": bool(params.get("ft_layerwise")),
                                       "emu_gbps": float(params.get("ft_emu_gbps") or 0),
                                       "read_s": work_s, "wait_s": 0.0, "ok": True})

        out, seq = [], list(ids)
        rid = "cmpl-" + uuid.uuid4().hex[:12]
        if not req.get("stream"):
            for _ in range(n_out):
                seq.append(next_token(seq))
                out.append(seq[-1])
            return self.reply(200, {"id": rid, "choices": [{"index": 0, "text": "", "token_ids": out,
                                                            "finish_reason": "length"}]})
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            for i in range(n_out):
                if i:
                    time.sleep(A.decode_ms / 1000)
                seq.append(next_token(seq))
                chunk = {"id": rid, "choices": [{"index": 0, "text": f" t{seq[-1]}", "token_ids": [seq[-1]],
                                                 "finish_reason": "length" if i == n_out - 1 else None}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass


def main():
    global A
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--role", choices=["prefill", "decode"], required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--quant", choices=["none", "int8"], default="none")
    ap.add_argument("--us-per-token", type=float, default=50.0, help="fake prefill cost per token")
    ap.add_argument("--load-gbps", type=float, default=100.0, help="fake local load speed")
    ap.add_argument("--decode-ms", type=float, default=10.0)
    A = ap.parse_args()
    os.makedirs(A.store, exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", A.port), Handler)
    server.daemon_threads = True
    print(f"mock {A.role} listening on {A.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
