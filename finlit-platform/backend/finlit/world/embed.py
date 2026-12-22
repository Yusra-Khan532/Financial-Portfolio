"""Headline embeddings for the Global Desk's story clustering (Part 4, task #587, D55): the third step after the near-duplicate check and entity
agreement. A small sentence-embedding model (BAAI/bge-small-en-v1.5) in an int8 ONNX file made at image build time
(backend/scripts/export_embed_model.py, the model stage of finlit-platform/Dockerfile), read with onnxruntime alone on the server: one thread,
batches of 32 English headlines of at most 64 tokens, about 120 MB while it runs. It is light enough for the server, so no model call leaves it
and nothing goes to Part 24's offload; the AI router (Part 23) is for text generation and is not used here.

When the model's files are not in the image (a local run, a failed export at build time) `model()` is None: the clusterer then works from its
first two steps alone and the job's result says the third was not available. Nothing is ever stored about an item but its vector.
"""
from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import List, Optional, Sequence

MODEL_DIR = Path(os.environ.get("EMBED_MODEL_DIR", "/app/models/embed"))
MAX_TOKENS = 64
BATCH = 32
DIMS = 384


class Model:
    def __init__(self, folder: Path):
        import numpy as np
        import onnxruntime as ort
        from tokenizers import Tokenizer

        meta = json.loads((folder / "meta.json").read_text())
        self.version: str = meta["version"]
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("EMBED_THREADS", "1"))
        opts.inter_op_num_threads = 1
        from ..ortopts import apply as _ort_apply
        _ort_apply(opts)                    # the memory arena off (finlit/ortopts.py, 22 Dec 2026)
        self._s = ort.InferenceSession(str(folder / "model.onnx"), opts, providers=["CPUExecutionProvider"])
        self._inputs = {i.name for i in self._s.get_inputs()}
        self._t = Tokenizer.from_file(str(folder / "tokenizer.json"))
        self._t.enable_truncation(MAX_TOKENS)
        self._t.enable_padding(pad_id=self._t.token_to_id("[PAD]") or 0, pad_token="[PAD]")
        self._np = np

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        """One unit-length vector per text (the [CLS] state, as the model's authors pool it); an empty text gives an empty list."""
        np = self._np
        out: List[List[float]] = []
        for i in range(0, len(texts), BATCH):
            chunk = [(t or "").strip() for t in texts[i:i + BATCH]]
            keep = [j for j, t in enumerate(chunk) if t]
            res: List[List[float]] = [[] for _ in chunk]
            if keep:
                enc = self._t.encode_batch([chunk[j] for j in keep])
                feed = {"input_ids": np.array([e.ids for e in enc], dtype=np.int64),
                        "attention_mask": np.array([e.attention_mask for e in enc], dtype=np.int64)}
                if "token_type_ids" in self._inputs:
                    feed["token_type_ids"] = np.array([e.type_ids for e in enc], dtype=np.int64)
                hidden = self._s.run(None, feed)[0]
                cls = hidden[:, 0, :]
                cls = cls / np.maximum(np.linalg.norm(cls, axis=1, keepdims=True), 1e-9)
                for k, j in enumerate(keep):
                    res[j] = [round(float(x), 5) for x in cls[k]]
            out.extend(res)
        return out


@lru_cache(maxsize=1)
def model() -> Optional[Model]:
    """The loaded model, or None when its files are not in the image (then the third clustering step is skipped and nothing breaks)."""
    if not (MODEL_DIR / "model.onnx").exists():
        return None
    try:
        return Model(MODEL_DIR)
    except Exception:       # a damaged file: the same as no model
        return None


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Cosine of two unit-length vectors (their dot product); 0 when either is missing."""
    if not a or not b or len(a) != len(b):
        return 0.0
    return float(sum(x * y for x, y in zip(a, b)))
