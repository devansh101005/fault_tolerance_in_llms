"""
mock_vllm.py -- a FAKE vLLM server, for testing the lab scripts on the laptop (no GPU).

It speaks just enough of vLLM's OpenAI-compatible API:
    GET  /health           -> 200 OK
    POST /v1/completions   -> streams fake tokens as server-sent events (SSE),
                              in the same "data: {...}" format vLLM uses, ending in "data: [DONE]".

Timing is fake but shaped like the real thing:
    first token after  prefill = --prefill-ms-per-kchar * (prompt characters / 1000)
    then one token every --decode-ms milliseconds.
It does NOT model batching or GPU contention.
NEVER report numbers from this server as results. It exists only to check that launching,
routing, killing and logging work before we spend lab time.

USAGE
    python lab/mock_vllm.py --port 8001
"""

import argparse
import json
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ARGS = None


class Handler(BaseHTTPRequestHandler):
    # HTTP/1.0: the response body ends when we close the connection. That keeps streaming
    # simple, and it means a killed server just "ends" the stream early -- the client must
    # notice that "[DONE]" never arrived (loadgen.py does).
    protocol_version = "HTTP/1.0"

    def log_message(self, *args):
        pass  # keep the log file quiet

    def reply(self, code, body=b"", ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.reply(200)
        else:
            self.reply(404)

    def do_POST(self):
        if self.path != "/v1/completions":
            return self.reply(404)
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if not req.get("stream"):
            return self.reply(400, b'{"error": "mock only supports stream=true"}')
        prompt = req.get("prompt", "")
        n = int(req.get("max_tokens", 16))
        rid = "cmpl-" + uuid.uuid4().hex[:12]

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        try:
            time.sleep(ARGS.prefill_ms_per_kchar * len(prompt) / 1000 / 1000)
            for i in range(n):
                chunk = {"id": rid, "object": "text_completion", "model": req.get("model"),
                         "choices": [{"index": 0, "text": f" t{i}",
                                      "finish_reason": "length" if i == n - 1 else None}]}
                self.wfile.write(f"data: {json.dumps(chunk)}\n\n".encode())
                self.wfile.flush()
                if i < n - 1:
                    time.sleep(ARGS.decode_ms / 1000)
            if req.get("stream_options", {}).get("include_usage"):
                usage = {"id": rid, "choices": [],
                         "usage": {"prompt_tokens": len(prompt) // 4, "completion_tokens": n}}
                self.wfile.write(f"data: {json.dumps(usage)}\n\n".encode())
            self.wfile.write(b"data: [DONE]\n\n")
            self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # client went away


def main():
    global ARGS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--prefill-ms-per-kchar", type=float, default=20.0)
    ap.add_argument("--decode-ms", type=float, default=20.0)
    ARGS = ap.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", ARGS.port), Handler)
    server.daemon_threads = True
    print(f"mock vLLM listening on {ARGS.port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
