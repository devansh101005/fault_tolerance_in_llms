"""
kvstore.py -- where KV backups live and how they are named.

Plain Python (no vLLM, no torch), so the vLLM connector, the client, the mock servers and the
tests all share exactly the same naming rules.

LAYOUT OF THE STORE (a folder; on the lab PC /dev/shm/csd493_kv = RAM, standing in for the
prefill machine's host memory)
    <store>/<key>/<layer>.safetensors        full-precision copy (used for the normal hand-off)
    <store>/<key>/<layer>.int8.safetensors   8-bit backup copy (only if backup_quant = int8)
    <store>/<key>/COMPLETE                   written last; a folder without it is never used
    <store>/_loads.jsonl                     one line per load by a decode instance

KEY of a backup of the first L tokens = a chain hash, block by block (like vLLM's prefix cache):
    h_1 = sha256(block_1),  h_k = sha256(h_{k-1} + block_k),  key(L) = h_{L / block_size}
Because each hash includes the previous one, one pass over a NEW prompt gives the key of every
prefix of it. After a crash the new prompt is "old prompt + the g tokens generated so far", so
this finds the old prompt's backup without knowing its length.
"""

import hashlib
import json
import os
import shutil
import time

COMPLETE = "COMPLETE"
LOADS = "_loads.jsonl"


def block_keys(token_ids, block_size):
    """keys[k-1] is the key of the first k*block_size tokens (whole blocks only)."""
    keys, h = [], ""
    for k in range(len(token_ids) // block_size):
        block = token_ids[k * block_size:(k + 1) * block_size]
        h = hashlib.sha256((h + ":" + ",".join(str(int(t)) for t in block)).encode()).hexdigest()
        keys.append(h)
    return keys


def key_for(token_ids, block_size):
    """Key of a backup of exactly these tokens (length must be a whole number of blocks)."""
    if not token_ids or len(token_ids) % block_size:
        raise ValueError(f"need a positive multiple of {block_size} tokens, got {len(token_ids)}")
    return block_keys(token_ids, block_size)[-1]


def stored_length(n_tokens, block_size):
    """How many tokens of an n-token prompt can come from a backup: whole blocks only, and at
    least one token must be left for vLLM to compute (it needs one to produce the next token)."""
    return max(0, (n_tokens - 1) // block_size * block_size)


def is_complete(store, key):
    return os.path.exists(os.path.join(store, key, COMPLETE))


def find_backup(store, token_ids, block_size):
    """The longest COMPLETE backup whose tokens are the start of token_ids.
    Returns (key, stored tokens), or (None, 0). At most stored_length(len) tokens are considered,
    so at least one token is always left to compute. To load only part of it (split restore),
    the caller loads the first L tokens of this backup (load_tokens)."""
    keys = block_keys(token_ids[:stored_length(len(token_ids), block_size)], block_size)
    for k in range(len(keys), 0, -1):
        if is_complete(store, keys[k - 1]):
            return keys[k - 1], k * block_size
    return None, 0


def load_tokens(stored, max_load, block_size):
    """How many tokens to load from a backup of `stored` tokens when at most max_load are wanted
    (None = all). Whole blocks only, because vLLM's KV memory is allocated in blocks."""
    if max_load is None:
        return stored
    return min(stored, int(max_load) // block_size * block_size)


def mark_complete(store, key, info):
    """Write the COMPLETE marker atomically (write to a temp file, then rename)."""
    path = os.path.join(store, key, COMPLETE)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(info, fh)
    os.replace(tmp, path)


def folder_bytes(path):
    total = 0
    for name in os.listdir(path):
        try:
            total += os.path.getsize(os.path.join(path, name))
        except OSError:
            pass  # deleted while we were looking
    return total


def store_bytes(store):
    """Total bytes of all backups in the store (backup memory cost, sampled over time)."""
    total = 0
    try:
        names = os.listdir(store)
    except FileNotFoundError:
        return 0
    for name in names:
        p = os.path.join(store, name)
        if os.path.isdir(p):
            total += folder_bytes(p)
    return total


def drop_full_copy(store, key):
    """After the decode instance has loaded the hand-off: if an 8-bit backup exists, delete the
    full-precision files and keep only the smaller backup. Returns bytes freed."""
    d = os.path.join(store, key)
    if not os.path.isdir(d):
        return 0
    names = os.listdir(d)
    if not any(n.endswith(".int8.safetensors") for n in names):
        return 0
    freed = 0
    for n in names:
        if n.endswith(".safetensors") and not n.endswith(".int8.safetensors"):
            p = os.path.join(d, n)
            freed += os.path.getsize(p)
            os.remove(p)
    return freed


def delete_backups(store, token_ids, block_size):
    """End of a request: delete every backup whose tokens are a prefix of token_ids (the
    original prompt's backup and any made during a retry). Returns bytes freed.
    This is the 'keep until the request is done' guarantee: an LRU cache gives no such promise."""
    freed = 0
    for key in block_keys(token_ids, block_size):
        d = os.path.join(store, key)
        if os.path.isdir(d):
            freed += folder_bytes(d)
            shutil.rmtree(d, ignore_errors=True)
    return freed


def log_load(store, record):
    """Append one load record (written by the decode side, read by the benchmarks)."""
    record = dict(record, t=time.time())
    with open(os.path.join(store, LOADS), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def find_load(store, tag):
    """The last load record with this ft_tag, or None."""
    try:
        with open(os.path.join(store, LOADS), encoding="utf-8") as fh:
            lines = fh.readlines()
    except FileNotFoundError:
        return None
    for line in reversed(lines):
        rec = json.loads(line)
        if rec.get("tag") == tag:
            return rec
    return None
