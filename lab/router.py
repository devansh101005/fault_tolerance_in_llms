"""
router.py -- decides which worker gets each request (used inside loadgen.py).

POLICY: round-robin over the workers we currently believe are alive.
    - A worker is marked dead as soon as a request to it fails at the network level
      (connection refused / reset, stream cut off). A killed process resets its TCP
      connections, so this is detected almost instantly.
    - A background task asks dead workers for /health every 0.5 s and marks them alive
      again once they answer (vLLM answers only after the model has loaded).

WHY NOT A SEPARATE PROXY PROCESS: the router runs inside the load generator, so one
process (one clock) records every timestamp, there is no extra network hop adding latency,
and there are fewer moving parts to explain. Later (L2), when backups need a coordinator
that outlives clients, this logic can move into its own process.
"""

import asyncio

import httpx


class Router:
    def __init__(self, urls, client, clock, events):
        self.urls = list(urls)
        self.alive = {u: True for u in self.urls}
        self.client = client
        self.clock = clock      # function returning seconds since the run started
        self.events = events    # shared list of (t, event, detail)
        self.next = 0

    def pick(self):
        """Next alive worker in round-robin order, or None if all are dead."""
        live = [u for u in self.urls if self.alive[u]]
        if not live:
            return None
        url = live[self.next % len(live)]
        self.next += 1
        return url

    def mark_dead(self, url):
        if self.alive[url]:
            self.alive[url] = False
            self.events.append((self.clock(), "worker_dead", url))

    async def watch(self, stop):
        """Bring dead workers back once their /health answers. Runs until `stop` is set."""
        while not stop.is_set():
            for u in self.urls:
                if self.alive[u]:
                    continue
                try:
                    r = await self.client.get(u + "/health", timeout=1.0)
                    if r.status_code == 200:
                        self.alive[u] = True
                        self.events.append((self.clock(), "worker_back", u))
                except httpx.HTTPError:
                    pass
            await asyncio.sleep(0.5)
