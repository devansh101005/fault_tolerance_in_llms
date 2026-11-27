"""End-to-end tests of pd_client.py on the FAKE servers (ftserve/mock_pd.py): prefill + 2 decode
instances, a decode instance is killed while requests stream, and for every policy we check
  - every request still finishes (except policy 'fail') with EXACTLY the tokens a no-crash run
    gives (the mock's tokens depend only on what came before, like greedy decoding)
  - the recovery did what the policy says (what was loaded, how often the prefill was used)
  - no backup is left in the store at the end
Then a smoke run of the experiment scripts (loadgen, benchmark, analysis, plots) on the mock.
Run from the repo root:  python -m unittest tests.test_pd_mock -v     (takes ~1-2 minutes)"""

import asyncio
import glob
import os
import subprocess
import sys
import time
import unittest

import httpx

from ftserve import kvstore, mock_pd, pd_launch
from ftserve.pd_client import PD, Settings

sys.path.insert(0, os.path.join(pd_launch.ROOT, "lab"))
import workers  # noqa: E402

PY = sys.executable
MOCK = os.path.join("lab", "runs", "mock")
MAX_TOKENS = 300


def expected(ids, m):
    seq, out = list(ids), []
    for _ in range(m):
        seq.append(mock_pd.next_token(seq))
        out.append(seq[-1])
    return out


def up(launch, port, quant="int8"):
    store = os.path.join(MOCK, f"store_{launch}")
    subprocess.run([PY, "-m", "ftserve.pd_launch", "up", "--launch", launch, "--mock", "--decodes", "2",
                    "--base-port", str(port), "--quant", quant, "--store", store],
                   check=True, capture_output=True, timeout=120)


def down(launch):
    subprocess.run([PY, "-m", "ftserve.pd_launch", "down", "--launch", launch], capture_output=True, timeout=120)


async def crash_run(launch, settings, n_req=6, max_tokens=MAX_TOKENS):
    prefill, decodes, model, store, block, state = pd_launch.load_cluster(launch)
    t0 = time.perf_counter()
    clock = lambda: time.perf_counter() - t0  # noqa: E731
    prompts = [[1000 + 37 * i + j for j in range(100 + 13 * i)] for i in range(n_req)]
    async with httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=2.0)) as client:
        pd = PD(prefill, decodes, model, store, block, client, clock, [], settings)
        stop = asyncio.Event()
        watcher = asyncio.create_task(pd.router.watch(stop))

        async def killer():
            await asyncio.sleep(0.5)   # requests are mid-stream (300 tokens x 10 ms = 3 s;
            #                            taskkill on Windows itself takes ~1 s)
            await asyncio.to_thread(workers.kill, state, state["workers"][1])

        k = asyncio.create_task(killer())
        results = await asyncio.gather(*(pd.serve(i, p, max_tokens) for i, p in enumerate(prompts)))
        await k
        stop.set()
        await watcher
    return prompts, results, store, block


class TestPolicies(unittest.TestCase):
    """One launch per policy (the killed instance stays dead)."""

    def run_policy(self, policy, port, **opts):
        launch = f"ut_{policy}"
        up(launch, port)
        self.addCleanup(down, launch)   # runs AFTER the checks: `down` empties the store and its load log
        prompts, results, store, block = asyncio.run(crash_run(launch, Settings(policy=policy, tag=launch, **opts)))
        hit = [(p, row, out) for p, (row, out) in zip(prompts, results) if row["interrupted"]]
        self.assertGreater(len(hit), 0, "the kill hit no request -- timing of the test is off")
        return prompts, results, hit, store

    def check_tokens(self, prompts, results):
        for p, (row, out) in zip(prompts, results):
            self.assertEqual(row["status"], "ok", row)
            self.assertEqual(out, expected(p, MAX_TOKENS), f"request {row['req_id']} has wrong tokens")

    def test_backup(self):
        prompts, results, hit, store = self.run_policy("backup", 18110, int8=True)
        self.check_tokens(prompts, results)
        for p, row, _ in hit:
            self.assertEqual(row["prefill_calls"], 1)       # recovery never went back to prefill
            rec = kvstore.find_load(store, f"ut_backup-{row['req_id']}-{row['attempts']}")
            self.assertIsNotNone(rec, "recovery did not load the backup")
            self.assertEqual(rec["tokens"], kvstore.stored_length(len(p), 16))
            self.assertEqual(rec["quant"], "int8")            # only the 8-bit copy was kept
            self.assertIsNotNone(row["stall_s"])
        self.assertEqual(kvstore.store_bytes(store), 0)       # all backups deleted at the end

    def test_recompute(self):
        prompts, results, hit, store = self.run_policy("recompute", 18120)
        self.check_tokens(prompts, results)
        for _, row, _ in hit:
            self.assertIsNone(kvstore.find_load(store, f"ut_recompute-{row['req_id']}-{row['attempts']}"))

    def test_restart(self):
        prompts, results, hit, _ = self.run_policy("restart", 18130)
        self.check_tokens(prompts, results)
        for _, row, _ in hit:
            self.assertEqual(row["prefill_calls"], 2)

    def test_retry_prefill(self):
        prompts, results, hit, store = self.run_policy("retry_prefill", 18140)
        self.check_tokens(prompts, results)
        for p, row, _ in hit:
            self.assertEqual(row["prefill_calls"], 2)
            rec = kvstore.find_load(store, f"ut_retry_prefill-{row['req_id']}-{row['attempts']}")
            self.assertIsNotNone(rec)
            self.assertGreater(rec["tokens"], kvstore.stored_length(len(p), 16) - 16)  # the NEW backup

    def test_fail(self):
        _, _, hit, _ = self.run_policy("fail", 18150)
        for _, row, _ in hit:
            self.assertEqual(row["status"], "failed")


class TestScriptsSmoke(unittest.TestCase):
    """The experiment scripts run end to end on the mock and write their outputs."""

    def test_pipeline(self):
        launch, tag = "ut_smoke", "ut_smoke"
        for f in glob.glob(os.path.join(MOCK, f"{tag}*")):
            os.remove(f)
        up(launch, 18160)
        try:
            run = lambda *args: subprocess.run([PY, "-m", *args], check=True, capture_output=True,  # noqa: E731
                                               text=True, timeout=300).stdout
            run("ftserve.pd_loadgen", "--launch", launch, "--run-id", f"{tag}_crash", "--policy", "backup",
                "--rate", "4", "--duration", "3", "--lengths", "64,128", "--max-tokens", "40",
                "--kill-worker", "1", "--kill-at", "1.5", "--int8")
            # decode instance 1 is dead now; the benchmark uses decode instance 2 (index 1)
            run("ftserve.bench_recovery", "run", "--launch", launch, "--run-id", f"{tag}_e1", "--decode", "1",
                "--lengths", "64,128", "--gs", "8", "--prompts", "1", "--warmup", "0", "--gbps", "0,10",
                "--split-gbps", "1", "--split-fracs", "0.5")
        finally:
            down(launch)
        out = run("ftserve.analyze", "crash", os.path.join(MOCK, f"{tag}_crash.csv"), "--tag", f"{tag}_e2")
        self.assertIn("wrote", out)
        out = run("ftserve.analyze", "bench", os.path.join(MOCK, f"{tag}_e1.csv"), "--tag", f"{tag}_e1")
        self.assertIn("0 rows dropped", out)                  # every condition loaded what it should
        figs = os.path.join(MOCK, "fig", tag)
        run("ftserve.plots", "bench", os.path.join(MOCK, f"{tag}_e1_summary.csv"), "--g", "8", "--out", figs)
        run("ftserve.plots", "crash", os.path.join(MOCK, f"{tag}_e2_summary.csv"), "--out", figs)
        run("ftserve.plots", "timeline", os.path.join(MOCK, f"{tag}_crash.csv"), "--out", figs)
        self.assertTrue(glob.glob(figs + "_*.png"))


if __name__ == "__main__":
    unittest.main()
