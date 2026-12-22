"""The client of FinLit's shared model process (finlit/models_svc.py, 22 Dec 2026, memory headroom).

When MODELS_URL is set (the compose file gives the website and the jobs http://models:8090), callers ask the shared process for vectors and
re-rank scores instead of loading bge-small and the MiniLM re-ranker themselves. When it is not set, enabled() is False and callers keep loading
the models in their own process exactly as before. Every call returns None on any failure (the process restarting, a timeout, a bad answer), so a
caller falls back exactly as it does today when the model file is missing: keyword search, the fused order. It never raises.

The answers are the shared process's arrays, decoded from base64 float32: bit for bit what ownvec.Encoder / ownrank.CrossEncoder give in-process.
Timeouts: a question vector 2 s, a re-rank 10 s (ownrank.TIMEOUT), a batch of passage windows 120 s (a night job). MODELS_*_TIMEOUT override them.
"""
from __future__ import annotations

import logging
import os
import time
from typing import Any, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.models_client")

QUERY_TIMEOUT = float(os.environ.get("MODELS_QUERY_TIMEOUT", "2"))
RERANK_TIMEOUT = float(os.environ.get("MODELS_RERANK_TIMEOUT", "10"))
WINDOWS_TIMEOUT = float(os.environ.get("MODELS_WINDOWS_TIMEOUT", "120"))
_last_warning = [0.0]


def url() -> str:
    return os.environ.get("MODELS_URL", "").strip().rstrip("/")


def enabled() -> bool:
    return bool(url())


def _warn(what: str, e: BaseException) -> None:
    now = time.monotonic()
    if now - _last_warning[0] > 60:              # at most one line a minute, however many requests fail
        _last_warning[0] = now
        log.warning("models: %s failed (%s: %s); callers fall back", what, type(e).__name__, str(e)[:200])


def _decode(d: Any) -> Any:
    from .models_wire import decode_array
    return decode_array(d)


async def _post(path: str, body: dict, timeout: float, client: Any = None) -> Optional[dict]:
    import httpx
    try:
        if client is not None:
            r = await client.post(url() + path, json=body, timeout=timeout)
        else:
            async with httpx.AsyncClient(timeout=timeout) as c:
                r = await c.post(url() + path, json=body)
        r.raise_for_status()
        return r.json()
    except Exception as e:   # noqa: BLE001
        _warn(path, e)
        return None


def _post_sync(path: str, body: dict, timeout: float) -> Optional[dict]:
    import httpx
    try:
        r = httpx.post(url() + path, json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()
    except Exception as e:   # noqa: BLE001
        _warn(path, e)
        return None


def _query_result(res: Optional[dict], n: int) -> Optional[Tuple[Any, str]]:
    if not res:
        return None
    try:
        vecs = _decode(res["vectors"])
        if vecs.shape[0] != n:
            raise ValueError(f"{vecs.shape[0]} vectors for {n} texts")
        return vecs, str(res["model"])
    except Exception as e:   # noqa: BLE001
        _warn("/query answer", e)
        return None


async def query_vectors(texts: Sequence[str], priority: str = "member", client: Any = None) -> Optional[Tuple[Any, str]]:
    """(float32 array (n, 384), model version) for questions, as ownvec.Encoder.query gives each; None on any failure."""
    if not enabled() or not texts:
        return None
    return _query_result(await _post("/query", {"texts": list(texts), "priority": priority}, QUERY_TIMEOUT, client), len(texts))


def query_vector_sync(text: str, priority: str = "member") -> Optional[Tuple[Any, str]]:
    """One question's vector and the model version, for synchronous callers (run it in a worker thread from async code)."""
    if not enabled():
        return None
    got = _query_result(_post_sync("/query", {"texts": [text], "priority": priority}, QUERY_TIMEOUT), 1)
    return (got[0][0], got[1]) if got else None


async def window_vectors(items: Sequence[Tuple[str, str]], priority: str = "batch", client: Any = None) -> Optional[Tuple[List[Any], str]]:
    """For each (context, text): its window vectors (float32 (windows, 384)), as ownvec.Encoder.embed_windows(windows_of(...)); None on failure."""
    if not enabled() or not items:
        return None
    res = await _post("/windows", {"items": [list(x) for x in items], "priority": priority}, WINDOWS_TIMEOUT, client)
    if not res:
        return None
    try:
        mats = [_decode(m) for m in res["vectors"]]
        if len(mats) != len(items):
            raise ValueError(f"{len(mats)} results for {len(items)} passages")
        return mats, str(res["model"])
    except Exception as e:   # noqa: BLE001
        _warn("/windows answer", e)
        return None


async def rerank_scores(question: str, texts: Sequence[str], priority: str = "member", client: Any = None) -> Optional[Tuple[Any, str]]:
    """(float32 scores (n,), model version), as ownrank.CrossEncoder.scores gives; None on any failure."""
    if not enabled() or not texts:
        return None
    res = await _post("/rerank", {"question": question, "texts": list(texts), "priority": priority}, RERANK_TIMEOUT, client)
    if not res:
        return None
    try:
        scores = _decode(res["scores"]).reshape(-1)
        if scores.shape[0] != len(texts):
            raise ValueError(f"{scores.shape[0]} scores for {len(texts)} texts")
        return scores, str(res["model"])
    except Exception as e:   # noqa: BLE001
        _warn("/rerank answer", e)
        return None
