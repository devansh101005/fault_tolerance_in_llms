"""
pd_client.py -- sends one request through prefill -> decode and handles a decode crash.
This is the RECOVERY MANAGER of our design. Like lab/router.py (D-08) it runs inside the client:
one process, one clock, no extra network hop.

NORMAL PATH (as in DistServe)
  1. prefill: prompt -> P with max_tokens = 1. P computes it, our connector writes the backup, and
     P returns the first token (TTFT is measured here).
  2. hand-off: prompt + first token -> a live decode instance (round-robin). It loads the prompt's
     KV from the store and streams the remaining tokens.
  3. end: the request's backups are deleted (kvstore.delete_backups). A backup is kept exactly as
     long as its request runs -- a guarantee an LRU cache (e.g. LMCache) does not give.
  Baseline policies model today's systems, where P frees its copy once decode has it: their
  backup is deleted right after the hand-off.

WHEN THE DECODE INSTANCE DIES (stream cut off) after g tokens. POLICIES (--policy):
  fail           give up: what the user gets from plain vLLM P/D (an error)
  restart        start again at the prefill with the original prompt; the g tokens are generated
                 again (a client retry)
  recompute      prompt + g tokens -> a live decode with ft_load=false: it recomputes all n+g
                 tokens in one pass (= vLLM's kv_load_failure_policy=recompute)
  retry_prefill  prompt + g tokens -> the PREFILL instance, whose prefix cache may still hold the
                 prompt (what LMCache would give), then a normal hand-off to a live decode.
                 Strong baseline, but it loads the prefill instance and needs the prompt to still
                 be cached
  backup         OURS: prompt + g tokens -> a live decode; it loads the n prompt tokens from the
                 kept backup and recomputes only the g tokens
Options (Settings): layerwise (load layer i+1 while computing layer i), max_load_frac (load only
part of the backup, compute the rest), emu_gbps (backup on another machine behind a B Gbit/s link;
also applied to retry_prefill's new hand-off, so the comparison is fair), int8 (after the normal
hand-off keep only the 8-bit backup, so a restore loads 8-bit data).
"""

import asyncio
import json
import os
import sys
from dataclasses import dataclass

import httpx

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "lab"))
from router import Router  # noqa: E402

from ftserve import kvstore  # noqa: E402

POLICIES = ["fail", "restart", "recompute", "retry_prefill", "backup"]
COLUMNS = ["req_id", "prompt_tokens", "max_tokens", "out_tokens", "policy", "send_t", "first_token_t",
           "finish_t", "ttft_s", "e2e_s", "tpot_s", "max_gap_s", "prefill_calls", "interrupted",
           "fail_t", "g_at_fail", "resume_t", "stall_s", "attempts", "first_decode", "last_decode",
           "status", "error"]


@dataclass
class Settings:
    policy: str = "backup"
    layerwise: bool = False
    emu_gbps: float = 0.0           # 0 = no emulated link (backup read from local RAM)
    max_load_frac: float | None = None
    int8: bool = False
    give_up_s: float = 300.0
    tag: str = "run"


class PD:
    def __init__(self, prefill, decodes, model, store, block, client, clock, events, settings):
        if settings.policy not in POLICIES:
            raise ValueError(f"unknown policy {settings.policy}")
        self.prefill, self.model, self.store, self.block = prefill, model, store, block
        self.client, self.clock, self.events, self.s = client, clock, events, settings
        self.router = Router(decodes, client, clock, events)

    # ---------- HTTP ----------

    async def stream(self, url, ids, max_tokens, params, on_tokens):
        """Stream a completion, calling on_tokens(list_of_ids) per chunk. True if [DONE] arrived."""
        body = {"model": self.model, "prompt": ids, "max_tokens": max_tokens, "stream": True,
                "temperature": 0.0, "ignore_eos": True, "return_token_ids": True}
        if params:
            body["kv_transfer_params"] = params
        async with self.client.stream("POST", url + "/v1/completions", json=body) as r:
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code} from {url}: {(await r.aread())[:200]!r}")
            async for line in r.aiter_lines():
                if not line.startswith("data: "):
                    continue
                if line == "data: [DONE]":
                    return True
                for c in json.loads(line[6:]).get("choices", []):
                    if c.get("token_ids"):
                        on_tokens(c["token_ids"])
        return False

    def decode_params(self, n_prompt, recovering, tag):
        p = {"ft_tag": tag}
        if not recovering or self.s.policy == "restart":
            return p                                   # a normal hand-off
        if self.s.policy == "recompute":
            return dict(p, ft_load=False)
        p.update(ft_emu_gbps=self.s.emu_gbps, ft_layerwise=self.s.layerwise)
        if self.s.policy == "backup" and self.s.max_load_frac is not None:
            p["ft_max_load_tokens"] = int(self.s.max_load_frac * kvstore.stored_length(n_prompt, self.block))
        return p

    def prompt_key(self, ids):
        n = kvstore.stored_length(len(ids), self.block)
        return kvstore.key_for(ids[:n], self.block) if n else None

    # ---------- one request ----------

    async def serve(self, req_id, ids, max_tokens):
        """Run one request to the end. Returns (csv row, list of output token ids)."""
        s, clock = self.s, self.clock
        out, arrivals = [], []           # tokens; arrival time of each token the user receives
        st: dict = dict(fail_t=None, g=None, resume_t=None, delivered=0)
        send_t = clock()
        status, error, attempts, prefill_calls = "ok", "", 0, 0
        used, need_prefill, recovering = [], True, False
        handoff_task: list = [None]      # after_handoff() runs once, at the first decode token

        def received(toks):
            out.extend(toks[:max_tokens - len(out)])
            now = clock()
            if len(out) > st["delivered"]:            # only tokens the user has not seen yet
                arrivals.extend([now] * (len(out) - st["delivered"]))
                st["delivered"] = len(out)
            if st["fail_t"] is not None and st["resume_t"] is None and len(out) > st["g"]:
                st["resume_t"] = now

        try:
            while len(out) < max_tokens:
                if need_prefill:
                    prefill_calls += 1
                    got = []
                    await self.stream(self.prefill, ids + out, 1, None, got.extend)
                    if not got:
                        raise RuntimeError("prefill returned no token")
                    received(got[:1])
                    need_prefill = False
                    continue
                url = self.router.pick()
                if url is None:                        # no live decode instance: wait
                    if clock() - send_t > s.give_up_s:
                        status = "gave_up"
                        break
                    await asyncio.sleep(0.1)
                    continue
                attempts += 1
                used.append(url.rsplit(":", 1)[1])
                params = self.decode_params(len(ids), recovering, f"{s.tag}-{req_id}-{attempts}")

                def on_tokens(toks):
                    received(toks)
                    if handoff_task[0] is None:      # first decode token: the hand-off is done
                        handoff_task[0] = asyncio.get_running_loop().create_task(self.after_handoff(ids))

                try:
                    done = await self.stream(url, ids + out, max_tokens - len(out), params, on_tokens)
                    if done or len(out) >= max_tokens:
                        break
                    raise httpx.RemoteProtocolError("stream ended without [DONE]")
                except (httpx.TransportError, json.JSONDecodeError):
                    self.router.mark_dead(url)
                    if len(out) >= max_tokens:          # only the end marker was lost
                        break
                    if st["fail_t"] is None:
                        st["fail_t"], st["g"] = clock(), len(out)
                    recovering = True
                    if s.policy == "fail":
                        status = "failed"
                        break
                    if s.policy == "restart":
                        out.clear()
                        need_prefill = True
                    elif s.policy == "retry_prefill":
                        need_prefill = True
        except httpx.ReadTimeout:
            status = "timeout"                          # alive but too slow: not a crash
        except (RuntimeError, httpx.HTTPError) as e:
            status, error = "error", str(e)[:200]
        finally:
            if handoff_task[0] is not None:
                await handoff_task[0]
            await asyncio.to_thread(kvstore.delete_backups, self.store, ids + out, self.block)

        finish_t = clock()
        r4 = lambda x: None if x is None else round(x, 4)  # noqa: E731
        gaps = [b - a for a, b in zip(arrivals, arrivals[1:])]
        row = {
            "req_id": req_id, "prompt_tokens": len(ids), "max_tokens": max_tokens, "out_tokens": len(out),
            "policy": s.policy, "send_t": r4(send_t), "first_token_t": r4(arrivals[0]) if arrivals else None,
            "finish_t": r4(finish_t), "ttft_s": r4(arrivals[0] - send_t) if arrivals else None,
            "e2e_s": r4(finish_t - send_t),
            "tpot_s": r4((arrivals[-1] - arrivals[0]) / (len(arrivals) - 1)) if len(arrivals) > 1 else None,
            "max_gap_s": r4(max(gaps)) if gaps else None, "prefill_calls": prefill_calls,
            "interrupted": int(st["fail_t"] is not None), "fail_t": r4(st["fail_t"]), "g_at_fail": st["g"],
            "resume_t": r4(st["resume_t"]),
            "stall_s": r4(st["resume_t"] - st["fail_t"]) if st["resume_t"] is not None else None,
            "attempts": attempts, "first_decode": used[0] if used else None,
            "last_decode": used[-1] if used else None, "status": status, "error": error}
        return row, out

    async def after_handoff(self, ids):
        """The decode instance has loaded the hand-off. Ours keeps the backup (only the 8-bit copy
        if int8); the baselines free it, as P/D systems do today."""
        key = self.prompt_key(ids)
        if key is None:
            return
        if self.s.policy != "backup":
            await asyncio.to_thread(kvstore.delete_backups, self.store, ids, self.block)
        elif self.s.int8:
            await asyncio.to_thread(kvstore.drop_full_copy, self.store, key)
