"""
Laptop tests for the paired comparison (ftserve/analyze.py `paired`) and the measured load floor
of the simulator (sim/recovery_sim.py `LoadCost`). Synthetic files only; no GPU, no servers.

    python -m unittest tests.test_paired_and_sim -v
"""

import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "sim"))

from ftserve import analyze  # noqa: E402
import recovery_sim  # noqa: E402

RUN_COLS = ["req_id", "prompt_tokens", "interrupted", "stall_s", "g_at_fail", "status"]


def write_run(folder, run_id, policy, seed, hit, kill_t=60.0):
    """A minimal crash run: `hit` = {req_id: (prompt_tokens, stall_s)}; plus 2 requests not hit."""
    path = os.path.join(folder, run_id + ".csv")
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=RUN_COLS, lineterminator="\n")
        w.writeheader()
        for rid, (n, stall) in hit.items():
            w.writerow({"req_id": rid, "prompt_tokens": n, "interrupted": 1, "stall_s": stall,
                        "g_at_fail": 10, "status": "ok"})
        for rid in (100, 101):
            w.writerow({"req_id": rid, "prompt_tokens": 1024, "interrupted": 0, "stall_s": "",
                        "g_at_fail": "", "status": "ok"})
    meta = {"settings": {"policy": policy, "seed": seed, "kill_worker": 1, "int8": False,
                         "layerwise": False, "emu_gbps": 0.0, "max_load_frac": None, "restart_after": None},
            "events": [{"t": kill_t, "event": "kill"}]}
    with open(path[:-4] + ".meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh)
    return path


class TestPaired(unittest.TestCase):
    def test_sign_test(self):
        self.assertEqual(analyze.sign_test(3, 3), 0.25)          # 2 * (1/2)^3
        self.assertAlmostEqual(analyze.sign_test(10, 10), 2 / 1024)
        self.assertEqual(analyze.sign_test(1, 2), 1.0)
        self.assertIsNone(analyze.sign_test(0, 0))

    def run_paired(self, files, folder):
        out = subprocess.run([sys.executable, "-m", "ftserve.analyze", "paired", *files, "--ours", "backup",
                              "--tag", "t"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(out.returncode, 0, out.stderr)
        with open(os.path.join(folder, "t_paired_summary.csv"), encoding="utf-8") as fh:
            return {r["baseline"]: r for r in csv.DictReader(fh)}

    def test_pairs_same_requests_per_seed(self):
        with tempfile.TemporaryDirectory() as d:
            files = [write_run(d, "b_s1", "backup", 1, {"5": (2048, 0.1), "7": (1024, 0.1)}),
                     write_run(d, "r_s1", "recompute", 1, {"5": (2048, 0.5), "7": (1024, 0.3)}),
                     write_run(d, "b_s2", "backup", 2, {"9": (4096, 0.2)}),
                     write_run(d, "r_s2", "recompute", 2, {"9": (4096, 0.1)})]   # baseline wins here
            s = self.run_paired(files, d)["recompute"]
            self.assertEqual(s["crashes"], "2")
            self.assertEqual(s["hit_requests"], "3")
            self.assertEqual(s["ours_faster_crashes"], "1/2")
            self.assertEqual(s["ours_faster_requests"], "2/3")
            self.assertEqual(s["pairing_problems"], "0")
            # saved per crash: seed 1: 0.4 - 0.1 = 0.3; seed 2: 0.1 - 0.2 = -0.1 -> mean 0.1
            self.assertAlmostEqual(float(s["stall_saved_per_crash_s"]), 0.1, places=4)

    def test_mismatched_requests_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            files = [write_run(d, "b_s1", "backup", 1, {"5": (2048, 0.1), "6": (1024, 0.1)}),
                     write_run(d, "r_s1", "recompute", 1, {"5": (999, 0.5)}, kill_t=75.0)]
            s = self.run_paired(files, d)["recompute"]
            # req 6 only in ours (1), req 5 prompt length differs (1), kill times differ (1)
            self.assertEqual(s["pairing_problems"], "3")


class TestLoadFloor(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.calib = os.path.join(self.d.name, "calib.csv")
        with open(self.calib, "w", newline="", encoding="utf-8") as fh:
            fh.write("length,recompute_ms,gpu_hit_ms\n1056,100,20\n16416,1500,20\n")
        self.e1 = os.path.join(self.d.name, "e1.csv")
        cols = ["length", "g", "condition", "gbps", "layerwise", "load_frac", "ms"]
        rows = [(n, 32, f"backup_{f}", 0.0, lw, "", ms) for n, f, lw, ms in
                [(1024, "fp16", True, 30), (16384, "fp16", True, 100),
                 (1024, "int8", True, 40), (16384, "int8", True, 300),
                 (1024, "fp16", False, 35), (16384, "fp16", False, 110),
                 (1024, "int8", False, 50), (16384, "int8", False, 500)]]
        with open(self.e1, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(cols)
            w.writerows(rows)
        self.c = recovery_sim.Calib(self.calib)
        self.lc = recovery_sim.LoadCost(self.e1, self.c)

    def test_floor_is_measured_minus_overhead(self):
        self.assertAlmostEqual(self.lc.cost("int8", True, 16384), 300 - 20)

    def test_int8_no_longer_faster_than_fp16_on_a_fast_link(self):
        S = recovery_sim.bytes_per_token("1.5b")
        old = recovery_sim.times(self.c, 16384, 32, 100.0, S, 20)
        new = recovery_sim.times(self.c, 16384, 32, 100.0, S, 20, self.lc)
        self.assertLess(old["backup_lw_int8"][0], old["backup_lw"][0])     # the 27 Nov model's flaw
        self.assertGreater(new["backup_lw_int8"][0], new["backup_lw"][0])  # as measured in E1
        self.assertAlmostEqual(new["backup_lw_int8"][0], 300.0, places=3)  # O + C at the measured point

    def test_slow_link_still_dominated_by_the_link(self):
        S = recovery_sim.bytes_per_token("1.5b")
        new = recovery_sim.times(self.c, 16384, 32, 1.0, S, 20, self.lc)
        link_ms = 16384 * S * 8 / 1e9 * 1000
        self.assertAlmostEqual(new["backup_lw"][0], 20 + link_ms, places=3)


if __name__ == "__main__":
    unittest.main()
