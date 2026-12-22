"""ONNX Runtime settings shared by every model FinLit runs itself (22 Dec 2026, memory headroom).

ONNX Runtime keeps a memory arena: the largest working memory a run ever needed stays reserved for the life of the session. Measured on 22 Dec
with the image's bge-small (int8, onnxruntime 1.20.1): after one batch of five 512-token passage windows a process kept 323 MB with the arena and
200 MB without; a question vector took 3 ms either way, and the vectors are identical bit for bit (tests/test_onnx_arena.py). On the 2 GB server
that retained peak is memory no other process can use, so the arena is off for every session: ask/ownvec.py (bge-small), ask/ownrank.py (the
MiniLM re-ranker), world/embed.py (bge-small for the Global Desk clusters) and sentiment.py (the news-sentiment model).
ORT_CPU_ARENA=on in the environment switches it back on (the old behaviour), without a code change."""
from __future__ import annotations

import os
from typing import Any


def arena_on() -> bool:
    return os.environ.get("ORT_CPU_ARENA", "off").strip().lower() == "on"


def apply(opts: Any) -> Any:
    """The shared settings on an onnxruntime.SessionOptions; returns it."""
    opts.enable_cpu_mem_arena = arena_on()
    return opts
