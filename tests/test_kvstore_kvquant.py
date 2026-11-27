"""Unit tests for kvstore.py (naming, lookup, clean-up) and kvquant.py (8-bit backups).
Run from the repo root:  python -m unittest discover -s tests -v   (no GPU, no vLLM needed)"""

import os
import shutil
import tempfile
import unittest

from ftserve import kvstore

BS = 16


class TestKVStore(unittest.TestCase):
    def setUp(self):
        self.store = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.store, ignore_errors=True)

    def backup(self, ids, files=("layer0.safetensors",)):
        key = kvstore.key_for(ids, BS)
        os.makedirs(os.path.join(self.store, key))
        for f in files:
            with open(os.path.join(self.store, key, f), "wb") as fh:
                fh.write(b"x" * 100)
        kvstore.mark_complete(self.store, key, {"tokens": len(ids)})
        return key

    def test_stored_length_leaves_one_token(self):
        self.assertEqual(kvstore.stored_length(1, BS), 0)
        self.assertEqual(kvstore.stored_length(16, BS), 0)
        self.assertEqual(kvstore.stored_length(17, BS), 16)
        self.assertEqual(kvstore.stored_length(33, BS), 32)
        self.assertEqual(kvstore.stored_length(40, BS), 32)

    def test_chain_keys_are_prefix_keys(self):
        ids = list(range(100, 164))
        keys = kvstore.block_keys(ids, BS)
        self.assertEqual(len(keys), 4)
        self.assertEqual(keys[1], kvstore.key_for(ids[:32], BS))
        self.assertNotEqual(kvstore.key_for(ids[:32], BS), kvstore.key_for(ids[16:48], BS))

    def test_find_backup_after_crash(self):
        prompt = list(range(1000, 1000 + 100))            # n = 100 -> 96 tokens stored
        key = self.backup(prompt[:kvstore.stored_length(len(prompt), BS)])
        after_crash = prompt + [7, 8, 9] * 20              # prompt + g = 60 generated tokens
        self.assertEqual(kvstore.find_backup(self.store, after_crash, BS), (key, 96))
        self.assertEqual(kvstore.find_backup(self.store, [5] + after_crash[1:], BS), (None, 0))
        # split restore: load only part of the 96 stored tokens (whole blocks)
        self.assertEqual(kvstore.load_tokens(96, None, BS), 96)
        self.assertEqual(kvstore.load_tokens(96, 50, BS), 48)
        self.assertEqual(kvstore.load_tokens(96, 500, BS), 96)
        self.assertEqual(kvstore.load_tokens(96, 10, BS), 0)
        # the prompt itself (no generated token yet): its backup leaves >= 1 token to compute
        self.assertEqual(kvstore.find_backup(self.store, prompt, BS), (key, 96))
        self.assertEqual(kvstore.find_backup(self.store, prompt[:96], BS), (None, 0))

    def test_incomplete_backup_is_ignored(self):
        ids = list(range(32))
        os.makedirs(os.path.join(self.store, kvstore.key_for(ids, BS)))   # no COMPLETE marker
        self.assertEqual(kvstore.find_backup(self.store, ids + [1], BS), (None, 0))

    def test_drop_full_copy_keeps_int8(self):
        key = self.backup(list(range(32)), ("a.safetensors", "a.int8.safetensors"))
        freed = kvstore.drop_full_copy(self.store, key)
        self.assertEqual(freed, 100)
        self.assertEqual(sorted(os.listdir(os.path.join(self.store, key))), ["COMPLETE", "a.int8.safetensors"])
        key2 = self.backup(list(range(50, 82)))            # no 8-bit copy -> nothing deleted
        self.assertEqual(kvstore.drop_full_copy(self.store, key2), 0)

    def test_delete_backups_removes_all_prefixes(self):
        ids = list(range(200, 280))
        self.backup(ids[:32])
        self.backup(ids[:64])
        other = self.backup(list(range(900, 932)))
        kvstore.delete_backups(self.store, ids, BS)
        self.assertEqual([n for n in os.listdir(self.store) if not n.startswith("_")], [other])

    def test_load_log(self):
        kvstore.log_load(self.store, {"tag": "a", "tokens": 1})
        kvstore.log_load(self.store, {"tag": "b", "tokens": 2})
        self.assertEqual(kvstore.find_load(self.store, "b")["tokens"], 2)
        self.assertIsNone(kvstore.find_load(self.store, "zzz"))


class TestKVQuant(unittest.TestCase):
    def setUp(self):
        try:
            import torch  # noqa: F401
        except ImportError:
            self.skipTest("torch not installed")

    def test_int8_error_bound_and_size(self):
        import torch

        from ftserve import kvquant
        torch.manual_seed(0)
        x = torch.randn(64, 2, 128) * 3
        x[:, :, 5] *= 40                                   # an outlier channel, as in real K caches
        q, s = kvquant.quantize_int8(x.to(torch.bfloat16))
        self.assertEqual(q.dtype, torch.int8)
        self.assertEqual(s.shape, (64, 2, 4))
        y = kvquant.dequantize_int8(q, s)
        xb = x.to(torch.bfloat16).float()
        err = (xb - y).abs().reshape(-1, 32)
        bound = s.float().reshape(-1, 1) / 2 * 1.01 + 1e-6  # error <= scale/2 (+ fp16 rounding)
        self.assertTrue(bool((err <= bound).all()))
        # relative error: ~0.5% for plain Gaussian data, ~1.2% with a 40x outlier channel (the
        # outlier inflates the scale of its whole group of 32). Real effect on outputs: quality.py.
        rel = float(torch.linalg.norm(xb - y) / torch.linalg.norm(xb))
        self.assertLess(rel, 0.02)
        z = (torch.randn(64, 2, 128) * 3).to(torch.bfloat16)
        qz, sz = kvquant.quantize_int8(z)
        relz = float(torch.linalg.norm(z.float() - kvquant.dequantize_int8(qz, sz)) / torch.linalg.norm(z.float()))
        self.assertLess(relz, 0.007)
        nbytes = q.numel() * 1 + s.numel() * 2
        self.assertAlmostEqual(nbytes / (x.numel() * 2), 34 / 64, places=6)

    def test_pack_unpack_through_safetensors(self):
        import safetensors.torch
        import torch

        from ftserve import kvquant
        x = torch.randn(48, 2, 64).to(torch.bfloat16)
        d = tempfile.mkdtemp()
        try:
            for quant in ("none", "int8"):
                p = os.path.join(d, f"{quant}.safetensors")
                safetensors.torch.save_file(kvquant.pack(x, quant), p)
                y = kvquant.unpack(safetensors.torch.load_file(p))
                tol = 0 if quant == "none" else 0.05
                self.assertLessEqual(float((x.float() - y.float()).abs().max()), tol * float(x.abs().max()) + 1e-6)
        finally:
            shutil.rmtree(d)


if __name__ == "__main__":
    unittest.main()
