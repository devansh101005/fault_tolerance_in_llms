"""
backup_connector.py -- our vLLM KV connector (runs INSIDE the vLLM processes).

    prefill instance (kv_producer): writes every prompt's KV cache to the store (kvstore.py)
    decode instance  (kv_consumer): loads it from the store instead of recomputing (the hand-off)
    THE IDEA: the store copy is KEPT after the hand-off. If the decode instance crashes, another
    decode instance loads the same copy and recomputes only the g tokens generated before the
    crash, instead of recomputing the whole prompt. The client (pd_client.py) deletes the copy
    when the request is finished.

BUILT ON vLLM 0.31.0's ExampleConnector (vllm/distributed/kv_transfer/kv_connector/v1/
example_connector.py, which saves/loads KV as safetensors files). The tensor indexing
(kv_layer[slot // block_size, :, slot % block_size]) and the hooks are taken from it unchanged.
What we change, and why:
  1. LONGEST-PREFIX LOOKUP (chain keys, kvstore.py). The example only finds a backup when the new
     prompt is "old prompt + 1 token". After a crash it is "old prompt + g tokens".
  2. ONLY THE PREFILL INSTANCE SAVES (the example saves on every instance).
  3. COMPLETE MARKER: a backup is used only after all layers were written.
  4. 8-BIT BACKUP COPY next to the full-precision hand-off copy (backup_quant = int8, D-11).
  5. LAYER-BY-LAYER LOADING (optional): a background thread reads layer i+1 while the GPU computes
     layer i, so loading overlaps with recomputing the g tokens. Total ~ max(load, compute)
     instead of load + compute. Together with ft_max_load_tokens this is the
     "load part, recompute the rest" restore of D-11.
  6. PER-REQUEST OPTIONS, sent by the client in the request body as kv_transfer_params:
        ft_load: false          do not load anything (the recompute baseline)
        ft_max_load_tokens: L   load at most L tokens, compute the rest
        ft_layerwise: true      layer-by-layer loading (point 5)
        ft_emu_gbps: B          a load takes at least bytes*8/B seconds: emulates fetching the
                                backup from ANOTHER machine over a B Gbit/s link (we have 1 PC)
        ft_tag: "..."           copied into <store>/_loads.jsonl so a benchmark can check what
                                was really loaded
  7. REFUSES TO SAVE A PROMPT THAT IS SPLIT OVER SEVERAL STEPS (chunked prefill): the example would
     write a wrong backup in that case. Launch with --max-num-batched-tokens >= longest prompt.

CHECKED AGAINST THE INSTALLED vLLM 0.31.0 on the lab PC (27 Nov 2026): hooks, indexing,
_requests_need_load, block_ids[0], resumed_req_ids, request.kv_transfer_params all as above. The
per-layer hooks are called by the decorator @maybe_transfer_kv_layer
(vllm/model_executor/layers/attention/kv_transfer_utils.py) on unified_attention_with_output:
wait_for_layer_load(layer) before each attention layer, save_kv_layer(layer, kv_cache, attn_metadata)
after it, only while connector metadata is bound.

LIMITS (state them in the report): one GPU per instance (no tensor parallelism); not for MLA
models; saving is synchronous (adds to prefill time; measured); the emulated link gives each
request its own B (no sharing between concurrent loads).

ENABLED WITH (pd_launch.py writes this):
  --kv-transfer-config '{"kv_connector": "BackupConnector",
      "kv_connector_module_path": "ftserve.backup_connector", "kv_role": "kv_producer",
      "kv_connector_extra_config": {"store_path": "/dev/shm/csd493_kv", "backup_quant": "int8"}}'
  (the repo root must be on PYTHONPATH so vLLM can import ftserve)
"""

import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any

import safetensors.torch
import torch
from vllm.distributed.kv_transfer.kv_connector.v1.base import KVConnectorMetadata
from vllm.distributed.kv_transfer.kv_connector.v1.example_connector import ExampleConnector
from vllm.logger import init_logger
from vllm.utils.gpu_sync_debug import gpu_sync_allowed

from ftserve import kvquant, kvstore

logger = init_logger(__name__)


# ---------- what the scheduler tells the GPU worker each step ----------

@dataclass
class Job:
    key: str                # backup folder (kvstore key of the first n tokens)
    n: int                  # number of tokens saved / loaded
    slots: torch.Tensor     # where those tokens live in vLLM's paged KV memory
    is_store: bool          # True: save (prefill side). False: load (decode side)
    layerwise: bool = False
    emu_gbps: float = 0.0
    tag: str = ""


@dataclass
class BackupMetadata(KVConnectorMetadata):
    jobs: list[Job] = field(default_factory=list)


def slot_mapping(block_ids, block_size, n):
    """Paged-memory slot of each of the first n tokens (same formula as the example's ReqMeta)."""
    blocks = torch.tensor(block_ids)
    slots = torch.arange(block_size).reshape(1, -1) + blocks.reshape(-1, 1) * block_size
    return slots.flatten()[:n]


# ---------- reading one backup, layer by layer ----------

class Loader:
    """Reads the files of one backup in layer order. With pacing it never goes faster than the
    emulated link (bytes so far * 8 / B). Runs in a thread (layer-by-layer mode) or inline."""

    def __init__(self, store, job, layer_names):
        self.job, self.layer_names = job, layer_names
        self.dir = os.path.join(store, job.key)
        self.ready = {name: threading.Event() for name in layer_names}
        self.data, self.error = {}, None
        self.nbytes, self.read_s, self.wait_s, self.injected = 0, None, 0.0, set()
        self.quant = "none"
        self.thread: threading.Thread | None = None

    def path(self, layer):
        full = os.path.join(self.dir, f"{layer}.safetensors")
        if os.path.exists(full):
            return full, "none"
        return os.path.join(self.dir, f"{layer}.int8.safetensors"), "int8"  # 8-bit backup only

    def run(self):
        t0 = time.perf_counter()
        try:
            for name in self.layer_names:
                p, self.quant = self.path(name)
                tensor = kvquant.unpack(safetensors.torch.load_file(p))
                # split restore: only the first n tokens of the backup are used, and only their
                # share of the bytes counts for the emulated link
                self.nbytes += os.path.getsize(p) * self.job.n / tensor.shape[0]
                tensor = tensor[:self.job.n]
                if self.job.emu_gbps > 0:  # pace to the emulated link
                    due = t0 + self.nbytes * 8 / (self.job.emu_gbps * 1e9)
                    time.sleep(max(0.0, due - time.perf_counter()))
                self.data[name] = tensor
                self.ready[name].set()
        except Exception as e:  # noqa: BLE001 -- reported in wait(), never silently ignored
            self.error = e
            for ev in self.ready.values():
                ev.set()
        self.read_s = time.perf_counter() - t0

    def wait(self, name):
        t = time.perf_counter()
        self.ready[name].wait()
        self.wait_s += time.perf_counter() - t
        if self.error is not None:
            raise RuntimeError(f"loading backup {self.job.key} failed: {self.error}")
        return self.data.pop(name)


def inject(kv_layer, tensor, slots, block_size):
    """Copy the loaded KV of some tokens into vLLM's paged memory (same indexing as the example)."""
    with gpu_sync_allowed():
        slots = slots.to(kv_layer.device, non_blocking=True)
        kv = tensor.to(device=kv_layer.device, dtype=kv_layer.dtype, non_blocking=True)
    kv_layer[slots // block_size, :, slots % block_size] = kv


class BackupConnector(ExampleConnector):

    def __init__(self, vllm_config, role, kv_cache_config):
        super().__init__(vllm_config=vllm_config, role=role, kv_cache_config=kv_cache_config)
        cfg = self._kv_transfer_config
        self._store = cfg.get_from_extra_config("store_path", "/dev/shm/csd493_kv")
        self._quant = cfg.get_from_extra_config("backup_quant", "none")  # none | int8
        self._saves = cfg.is_kv_producer
        self._loads = cfg.is_kv_consumer
        self._plan: dict[str, dict] = {}       # scheduler side: request id -> what to load
        self._loaders: list[Loader] = []       # worker side: loads of the current step
        self._kv_layers: dict[str, torch.Tensor] = {}
        self._save_state: dict[str, str] = {}  # this step: backup key -> "ok" | "stop"
        os.makedirs(self._store, exist_ok=True)
        logger.info("BackupConnector: store=%s quant=%s saves=%s loads=%s",
                    self._store, self._quant, self._saves, self._loads)

    @classmethod
    def requires_piecewise_for_cudagraph(cls, extra_config: dict[str, Any]) -> bool:
        # save_kv_layer / wait_for_layer_load run inside attention layers; in a full CUDA graph
        # they would be skipped on replay (vLLM base.py). Piecewise mode keeps them running.
        return True

    # ================= scheduler side =================

    def get_num_new_matched_tokens(self, request, num_computed_tokens):
        params = request.kv_transfer_params or {}
        key, n = None, 0
        if self._loads and params.get("ft_load", True):
            key, stored = kvstore.find_backup(self._store, list(request.prompt_token_ids or []),
                                              self._block_size)
            n = kvstore.load_tokens(stored, params.get("ft_max_load_tokens"), self._block_size)
        self._plan[request.request_id] = {
            "key": key, "n": n, "layerwise": bool(params.get("ft_layerwise", False)),
            "emu": float(params.get("ft_emu_gbps") or 0.0), "tag": str(params.get("ft_tag", ""))}
        if n <= num_computed_tokens:
            return 0, False
        return n - num_computed_tokens, False

    def _load_job(self, req_id, block_ids):
        p = self._plan[req_id]
        return Job(p["key"], p["n"], slot_mapping(block_ids, self._block_size, p["n"]), False,
                   p["layerwise"], p["emu"], p["tag"])

    def build_connector_meta(self, scheduler_output):
        meta, bs = BackupMetadata(), self._block_size
        for new in scheduler_output.scheduled_new_reqs:
            ids = list(new.prompt_token_ids or [])
            blocks = new.block_ids[0]
            if new.req_id in self._requests_need_load:
                meta.jobs.append(self._load_job(new.req_id, blocks))
                continue
            if not self._saves:
                continue
            n = kvstore.stored_length(len(ids), bs)
            if n == 0:
                continue
            key = kvstore.key_for(ids[:n], bs)
            if kvstore.is_complete(self._store, key):
                continue  # already backed up (e.g. the same prompt sent again)
            done_after_step = (getattr(new, "num_computed_tokens", 0) or 0) \
                + scheduler_output.num_scheduled_tokens.get(new.req_id, 0)
            if done_after_step < n or len(blocks) * bs < n:
                logger.warning("BackupConnector: request %s (%d tokens) is split over several "
                               "steps (chunked prefill) -- NOT backed up. Raise "
                               "--max-num-batched-tokens.", new.req_id, len(ids))
                continue
            meta.jobs.append(Job(key, n, slot_mapping(blocks, bs, n), True))

        # requests resumed after preemption that still need their load (as in the example)
        cached = scheduler_output.scheduled_cached_reqs
        for i, req_id in enumerate(cached.req_ids):
            if req_id not in cached.resumed_req_ids or req_id not in self._requests_need_load:
                continue
            meta.jobs.append(self._load_job(req_id, cached.new_block_ids[i][0]))
        self._requests_need_load.clear()
        return meta

    def request_finished(self, request, block_ids):
        self._plan.pop(request.request_id, None)
        return super().request_finished(request, block_ids)

    # ================= worker side (GPU process) =================

    def start_load_kv(self, forward_context, **kwargs):
        if not self.has_connector_metadata() or forward_context.attn_metadata is None:
            return
        meta = self._get_connector_metadata()
        self._kv_layers = {name: layer.kv_cache for name, layer in forward_context.no_compile_layers.items()
                           if getattr(layer, "kv_cache", None) is not None}
        names = list(self._kv_layers)
        for job in meta.jobs:
            if job.is_store:
                continue
            loader = Loader(self._store, job, names)
            self._loaders.append(loader)
            if job.layerwise:
                loader.thread = threading.Thread(target=loader.run, daemon=True)
                loader.thread.start()
            else:  # load everything now, before the forward pass
                loader.run()
                for name in names:
                    inject(self._kv_layers[name], loader.wait(name), job.slots, self._block_size)
                    loader.injected.add(name)

    def wait_for_layer_load(self, layer_name):
        for loader in self._loaders:
            if loader.job.layerwise and layer_name in loader.ready and layer_name not in loader.injected:
                inject(self._kv_layers[layer_name], loader.wait(layer_name), loader.job.slots,
                       self._block_size)
                loader.injected.add(layer_name)

    def save_kv_layer(self, layer_name, kv_layer, attn_metadata, **kwargs):
        if not self.has_connector_metadata():
            return
        # A failed backup must NEVER take the serving engine down: an exception here runs inside
        # vLLM's forward pass and killed the prefill engine in E2 (LOG 2026-11-27: the client had
        # deleted the folder of a timed-out request while it was being written). On any error we
        # stop saving that backup; it is never marked complete, so a crash of its decode instance
        # falls back to recompute. The folder is created once (first layer) and never re-created.
        for job in self._get_connector_metadata().jobs:
            if not job.is_store or self._save_state.get(job.key) == "stop":
                continue
            d = os.path.join(self._store, job.key)
            try:
                if job.key not in self._save_state:
                    os.makedirs(d, exist_ok=True)
                    self._save_state[job.key] = "ok"
                elif not os.path.isdir(d):
                    raise FileNotFoundError(f"backup folder deleted while saving: {d}")
                with gpu_sync_allowed():
                    slots = job.slots.to(kv_layer.device, non_blocking=True)
                    kv = kv_layer[slots // self._block_size, :, slots % self._block_size]
                    safetensors.torch.save_file(kvquant.pack(kv, "none"),
                                                os.path.join(d, f"{layer_name}.safetensors"))
                    if self._quant == "int8":
                        safetensors.torch.save_file(kvquant.pack(kv, "int8"),
                                                    os.path.join(d, f"{layer_name}.int8.safetensors"))
            except Exception as e:  # noqa: BLE001 -- logged; serving must go on
                self._save_state[job.key] = "stop"
                logger.warning("BackupConnector: backup %s NOT saved (%s) -- recompute if needed", job.key, e)

    def wait_for_save(self):
        """Called once per step after the forward pass (metadata still bound)."""
        if self.has_connector_metadata():
            for job in self._get_connector_metadata().jobs:
                # complete only if every layer was saved and the folder still exists
                if job.is_store and self._save_state.get(job.key) == "ok" \
                        and os.path.isdir(os.path.join(self._store, job.key)):
                    kvstore.mark_complete(self._store, job.key,
                                          {"tokens": job.n, "quant": self._quant, "t": time.time()})
        self._save_state = {}
        for loader in self._loaders:
            if loader.thread is not None:
                loader.thread.join(timeout=10)
            ok = len(loader.injected) == len(loader.layer_names) and loader.error is None
            if not ok:
                logger.error("BackupConnector: load of %s incomplete (%d/%d layers): %s",
                             loader.job.key, len(loader.injected), len(loader.layer_names), loader.error)
            kvstore.log_load(self._store, {
                "tag": loader.job.tag, "tokens": loader.job.n, "bytes": loader.nbytes,
                "quant": loader.quant, "layerwise": loader.job.layerwise, "emu_gbps": loader.job.emu_gbps,
                "read_s": loader.read_s, "wait_s": round(loader.wait_s, 6), "ok": ok})
        self._loaders = []
