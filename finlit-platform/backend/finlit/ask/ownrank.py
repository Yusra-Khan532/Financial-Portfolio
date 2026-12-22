"""Task #800 (FinLit AI plan F4 = B5, docs/finlit-ai/NO-API.md row 3): FinLit's own re-ranker for the document search.

A small open cross-encoder (cross-encoder/ms-marco-MiniLM-L6-v2, 22M parameters, Apache-2.0), int8 ONNX made at image build
(scripts/export_rerank_model.py, the Dockerfile's model stage; no download at run time), reads the question and each candidate page's excerpt
together and scores how well the excerpt answers it. The pages are then ordered by that score: every page kept, as the reader's order is.

Used in place of the outside reader (ask/rerank.py, Claude Haiku) when the re-ranker's AI mode is local (finlit/ai_modes.py, Console > Data health
> FinLit AI modes), and measured every week beside it by the retrieval test (passages.evaluate modes "local-reranked" and "own-local-reranked").
The outside reader stays the default until ours is at least equal on that test (the plan's rule).

Measured 18 Dec 2026 on the development machine (see docs/ASK-AI.md): the model file 23 MB; loading it raises the process by about 60 MB; 30
excerpts of about 200 tokens scored in about 1 s on one thread. Never in the way: no model file, a fault or more than TIMEOUT seconds keeps the
fused order, and the search says why.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

log = logging.getLogger("finlit.ask.ownrank")

MODEL_DIR = Path(os.environ.get("RERANK_MODEL_DIR", "/app/models/rerank"))
MAX_TOKENS = 256           # question and excerpt together (an excerpt is about 900 characters, about 200 tokens)
BATCH = 8
TIMEOUT = 10.0             # seconds for the whole pool; later, the fused order is kept


class CrossEncoder:
    def __init__(self, folder: Path):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((folder / "meta.json").read_text())
        self.version: str = meta["version"]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("RERANK_THREADS", "1"))
        opts.inter_op_num_threads = 1
        opts.enable_cpu_mem_arena = os.environ.get("ORT_CPU_ARENA", "on").strip().lower() != "off"   # off in the shared model process (finlit/models_svc.py)
        self._s = ort.InferenceSession(str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"])
        self._inputs = {i.name for i in self._s.get_inputs()}
        self._t = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._t.enable_truncation(max_length=MAX_TOKENS, strategy="only_second")
        self._t.no_padding()
        self.pad = self._t.token_to_id("[PAD]") or 0

    def scores(self, question: str, texts: Sequence[str]) -> np.ndarray:
        """One relevance score per text (higher answers the question better)."""
        out: List[np.ndarray] = []
        q = " ".join((question or "").split())[:500]
        for i in range(0, len(texts), BATCH):
            encs = [self._t.encode(q, " ".join(str(t or "").split())) for t in texts[i:i + BATCH]]
            width = max(len(e.ids) for e in encs)
            ids = np.full((len(encs), width), self.pad, dtype=np.int64)
            mask = np.zeros((len(encs), width), dtype=np.int64)
            types = np.zeros((len(encs), width), dtype=np.int64)
            for j, e in enumerate(encs):
                ids[j, :len(e.ids)] = e.ids
                mask[j, :len(e.ids)] = 1
                types[j, :len(e.type_ids)] = e.type_ids
            feed = {"input_ids": ids, "attention_mask": mask}
            if "token_type_ids" in self._inputs:
                feed["token_type_ids"] = types
            out.append(np.asarray(self._s.run(None, feed)[0]).reshape(len(encs), -1)[:, 0])
        return np.concatenate(out) if out else np.zeros((0,), dtype=np.float32)


@lru_cache(maxsize=1)
def model() -> Optional[CrossEncoder]:
    """The image's re-ranker, loaded once per process; None when the image has no model file (a failed export) or it cannot load."""
    if not (MODEL_DIR / "model.onnx").exists():
        return None
    try:
        return CrossEncoder(MODEL_DIR)
    except Exception:
        log.warning("ownrank: the re-ranker could not be loaded", exc_info=True)
        return None


def mode_is_local() -> bool:
    """The re-ranker's AI mode (task #794, finlit/ai_modes.py, Console > Data health > FinLit AI modes) is local or off, or outside AI is off.
    Before that switch is deployed, never (today's reader stays)."""
    try:
        from .. import ai_modes
    except ImportError:
        return False
    return not ai_modes.outside("rerank")


def available() -> bool:
    return (MODEL_DIR / "model.onnx").exists()


def order_of(scores: Sequence[float]) -> List[int]:
    """Positions by score, best first; equal scores keep the fused order. Pure: tested."""
    return sorted(range(len(scores)), key=lambda i: (-float(scores[i]), i))


async def rank(question: str, items: Sequence[Dict[str, Any]]) -> Tuple[Optional[List[int]], Dict[str, Any]]:
    """The new order of `items` (positions; every item kept) by our own cross-encoder, and what happened; None keeps the fused order."""
    if len(items) < 2:
        return None, {"used": False, "why": "fewer than two pages", "model": "own"}
    m = model()
    if m is None:
        return None, {"used": False, "why": "the image has no re-ranker model; fused order kept", "model": "own"}
    started = time.monotonic()
    try:
        sc = await asyncio.wait_for(asyncio.to_thread(m.scores, question, [str(it.get("excerpt") or "") for it in items]), TIMEOUT)
    except Exception as exc:
        log.warning("ownrank: the fused order is kept (%s)", type(exc).__name__)
        return None, {"used": False, "why": f"our re-ranker failed ({type(exc).__name__}); fused order kept", "model": m.version,
                      "seconds": round(time.monotonic() - started, 2)}
    return order_of(list(sc)), {"used": True, "model": m.version, "read": len(items), "costUsd": 0.0, "seconds": round(time.monotonic() - started, 2),
                                "local": True}
