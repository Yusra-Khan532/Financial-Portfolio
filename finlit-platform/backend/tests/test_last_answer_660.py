"""Task #660 (S2): the first request of the day for an ETF's "same index" block took 5.7 s. The last complete answer is served at once and refreshed behind it."""
import asyncio
from types import SimpleNamespace

import pytest

from finlit import etf_vs_index, mf_compare as mc


class Redis:
    def __init__(self):
        self.h, self.k = {}, {}

    async def hmget(self, k, f):
        return [self.h.get(k, {}).get(x) for x in f]

    async def hset(self, k, mapping):
        self.h[k] = {a: b if isinstance(b, bytes) else str(b).encode() for a, b in mapping.items()}

    async def expire(self, k, s):
        self.k[k] = s

    async def set(self, k, v, nx=False, ex=None):
        if nx and k in self.k:
            return None
        self.k[k] = ex
        return True

    async def delete(self, k):
        self.k.pop(k, None)


def req(r):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=SimpleNamespace(redis=r))), headers={})


@pytest.fixture
def version(monkeypatch):
    v = {"n": "1"}

    async def get(_):
        return v["n"]
    monkeypatch.setattr(mc.mf, "_version", get)
    return v


def test_the_last_answer_is_served_at_once_and_refreshed_behind(version):
    async def run():
        r, n = Redis(), {"built": 0}

        async def build():
            n["built"] += 1
            await asyncio.sleep(0.01)
            return {"n": n["built"]}
        ask = lambda: mc._cached(req(r), "t", "A", build, 1800, 3600)   # noqa: E731
        assert (await ask()).body == b'{"n":1}'
        version["n"] = "2"                                              # the nightly update: the fresh copy is gone
        first, second = await asyncio.gather(ask(), ask())
        assert first.body == second.body == b'{"n":1}' and first.headers["cache-control"] == mc.NO_CACHE
        await asyncio.sleep(0.05)
        assert n["built"] == 2                                          # one refresh for the two readers
        assert (await ask()).body == b'{"n":2}' and n["built"] == 2
    asyncio.run(run())


def test_an_incomplete_answer_is_never_kept_and_a_failed_refresh_keeps_the_last_one(version):
    async def run():
        r, out = Redis(), {"v": {"n": 1, "pending": True}}

        async def build():
            if isinstance(out["v"], Exception):
                raise out["v"]
            return dict(out["v"])
        ask = lambda: mc._cached(req(r), "t", "A", build, 1800, 3600)   # noqa: E731
        await ask()
        assert not r.h
        out["v"] = {"n": 2}
        await ask()
        version["n"], out["v"] = "2", RuntimeError("provider down")
        assert (await ask()).body == b'{"n":2}'
        await asyncio.sleep(0.02)
        assert (await ask()).body == b'{"n":2}'
    asyncio.run(run())


def test_without_last_s_nothing_older_is_served(version):
    async def run():
        r, n = Redis(), {"b": 0}

        async def build():
            n["b"] += 1
            return {"n": n["b"]}
        await mc._cached(req(r), "t", "A", build, 1800)
        version["n"] = "2"
        assert (await mc._cached(req(r), "t", "A", build, 1800)).body == b'{"n":2}'
        assert not any(k.startswith("mfcmp:last") for k in r.h)
    asyncio.run(run())


def test_the_etf_block_uses_it():
    assert etf_vs_index.FOR_LAST == 36 * 3600
