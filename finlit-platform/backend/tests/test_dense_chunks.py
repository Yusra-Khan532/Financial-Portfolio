"""21 Dec 2026: the meaning search a chunk at a time (ask/passages.cosine), never the whole float32 matrix.

On 20 Dec the kernel killed the website's main process at about 470 to 480 MB (its container's limit is 500 MB), twice. The meaning search made
the whole float32 matrix of up to 60,000 passages and two more of its size: about 469 MB above what the website held (measured). These tests pin
the same figures as before and a small peak, for both searches (Perplexity's stored vectors and FinLit's own)."""
from __future__ import annotations

import asyncio
import tracemalloc

import numpy as np

from finlit.ask import ownvec, passages


def _rows(n: int, dims: int, seed: int = 7) -> list:
    rng = np.random.default_rng(seed)
    m = rng.integers(-127, 128, size=(n, dims), dtype=np.int8)
    if n > 3:
        m[3] = 0                                 # an all-zero vector: cosine 0, never a division by zero
    return [m[i].tobytes() for i in range(n)]


def _unit(dims: int, seed: int = 11) -> np.ndarray:
    v = np.random.default_rng(seed).standard_normal(dims).astype(np.float32)
    return v / np.linalg.norm(v)


def test_same_figures_as_the_whole_matrix():
    rows, q = _rows(5000, passages.DIMS), _unit(passages.DIMS)
    old = passages.as_matrix(rows) @ q
    new = passages.cosine(rows, q, chunk=777)        # an odd chunk, so the last chunk is a short one
    assert new.shape == old.shape and new.dtype == np.float32
    assert np.allclose(new, old, atol=1e-5)
    assert new[3] == 0.0
    assert list(np.argsort(-new)[:30]) == list(np.argsort(-old)[:30])


def test_own_vectors_same_figures():
    rows, q = _rows(3000, ownvec.DIMS), _unit(ownvec.DIMS)
    assert np.allclose(passages.cosine(rows, q, dims=ownvec.DIMS), ownvec.unpack(rows) @ q, atol=1e-5)


def test_empty_and_one_row():
    q = _unit(passages.DIMS)
    assert passages.cosine([], q).shape == (0,)
    one = _rows(1, passages.DIMS)
    assert np.allclose(passages.cosine(one, q), passages.as_matrix(one) @ q, atol=1e-5)


def test_peak_is_one_chunk_not_the_whole_matrix():
    """20,000 passages: the whole matrix needs over 3 x 78 MB; a chunk at a time stays near one chunk (8 MB) plus the result."""
    rows, q = _rows(20000, passages.DIMS), _unit(passages.DIMS)
    tracemalloc.start()
    try:
        tracemalloc.reset_peak()
        passages.as_matrix(rows) @ q
        _, old_peak = tracemalloc.get_traced_memory()
        tracemalloc.reset_peak()
        base, _ = tracemalloc.get_traced_memory()
        passages.cosine(rows, q)
        _, new_peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    mb = 1024 * 1024
    assert old_peak > 150 * mb                       # the problem, measured: the whole float32 matrix and its copies
    assert new_peak - base < 30 * mb, (new_peak - base) / mb


def test_ownvec_search_uses_the_chunks(monkeypatch):
    """The own-vector search ranks by the chunked cosine and never builds the whole matrix (unpack is not called)."""
    rows, q = _rows(50, ownvec.DIMS), _unit(ownvec.DIMS)

    class Conn:
        async def fetch(self, sql, *args):
            return [{"ref": f"r{i % 20}", "emb": rows[i]} for i in range(len(rows))]

    def boom(_rows):
        raise AssertionError("the whole matrix was built")

    monkeypatch.setattr(ownvec, "unpack", boom)
    got = asyncio.run(ownvec.search(Conn(), "passage", q, "m", refs=[f"r{i}" for i in range(20)], top=5))
    sims = passages.cosine(rows, q, dims=ownvec.DIMS)
    best = {}
    for i, s in enumerate(sims.tolist()):
        best[f"r{i % 20}"] = max(best.get(f"r{i % 20}", -2.0), s)
    want = sorted(best.items(), key=lambda x: -x[1])[:5]
    assert [r for r, _ in got] == [r for r, _ in want]


def test_passages_search_uses_the_chunks():
    """The Perplexity-vector line in passages.search calls cosine(), not as_matrix() of every row (source guard)."""
    import inspect
    src = inspect.getsource(passages.search)
    assert "cosine(" in src and "as_matrix([bytes(r[\"emb\"]) for r in rows])" not in src
