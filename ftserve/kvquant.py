"""
kvquant.py -- 8-bit compression of KV backups (D-11, part 1).

Method: symmetric INT8 with one scale per group of 32 numbers along the last dimension.
    scale = max(|x| in the group) / 127,   q = round(x / scale) in [-127, 127]
    restore: x' = q * scale.  Error per number <= scale / 2.
Storage per group: 32 bytes (int8) + 2 bytes (fp16 scale) = 34 bytes vs 64 bytes in fp16/bf16,
so a backup is 64/34 = 1.88x smaller.
Why groups of 32 and not one scale per token: K caches have a few large "outlier" channels; a
single scale per token would make the small channels lose most of their precision. Small groups
are the usual fix (KIVI, ICML 2024, and CacheGen, SIGCOMM 2024, use groups too).
Only the BACKUP copy is compressed. The normal prefill -> decode hand-off stays full precision,
so 8-bit can change outputs only for requests that were restored after a crash (measured by
ftserve/quality.py).
"""

import torch

GROUP = 32
FP16_MIN_NORMAL = 6.2e-5  # smaller fp16 scales lose precision; such groups are ~zero anyway


def quantize_int8(x, group=GROUP):
    """x: any float tensor. Returns (q int8 with x's shape, scales fp16 with last dim / group)."""
    if x.shape[-1] % group:
        group = x.shape[-1]  # fall back to one group per row
    g = x.float().reshape(-1, group)
    # The scale is STORED in fp16, so quantise with the fp16 value itself (else restoring adds the
    # fp16 rounding error on top). Rounding it up by 2^-10 keeps |x / scale| <= 127: no clipping.
    scale = (g.abs().amax(dim=1, keepdim=True) / 127.0 * (1 + 2 ** -10)).clamp(min=FP16_MIN_NORMAL)
    scale = scale.to(torch.float16)
    q = torch.round(g / scale.float()).clamp(-127, 127).to(torch.int8)
    return q.reshape(x.shape), scale.reshape(*x.shape[:-1], x.shape[-1] // group)


def dequantize_int8(q, scale):
    group = q.shape[-1] // scale.shape[-1]
    g = q.float().reshape(-1, group) * scale.float().reshape(-1, 1)
    return g.reshape(q.shape)


def pack(kv, quant):
    """Tensors to write in one safetensors file (moved to CPU). Quantising happens BEFORE the copy
    to CPU, so with int8 fewer bytes cross PCIe."""
    if quant == "none":
        return {"kv_cache": kv.detach().contiguous().cpu()}
    if quant == "int8":
        q, s = quantize_int8(kv.detach())
        return {"q": q.contiguous().cpu(), "s": s.contiguous().cpu()}
    raise ValueError(f"unknown backup_quant {quant!r} (use none or int8)")


def unpack(tensors):
    """Inverse of pack (returns float32 for int8; the caller casts to the cache dtype)."""
    if "kv_cache" in tensors:
        return tensors["kv_cache"]
    return dequantize_int8(tensors["q"], tensors["s"])
