"""Task #923, B5 (22 Dec 2026): FinEdge's feed has an end (finlit/finedge_end.py). The Gold market and fundamentals pages keep a day-long copy of each answer;
once that has expired and the provider no longer answers, a member gets the last copy FinLit kept, labelled with its date, never an error
(finlit/premium.py keep / serve_kept). Only a view never fetched before gets the friendly error, which says no earlier copy is held."""
import gzip
import json
import time

import httpx

from finlit import premium
from test_premium import FakeRedis
from test_premium import make as _make


class Redis(FakeRedis):
    """test_premium's stand-in plus the hash, sorted-set and counter calls the kept copies use."""

    async def delete(self, *ks):
        for k in ks:
            self.d.pop(k, None)

    async def hget(self, k, f):
        return self.d.get(k, {}).get(f)

    async def hset(self, k, f, v):
        self.d.setdefault(k, {})[f] = v

    async def hdel(self, k, f):
        self.d.get(k, {}).pop(f, None)

    async def hexists(self, k, f):
        return f in self.d.get(k, {})

    async def hstrlen(self, k, f):
        return len(self.d.get(k, {}).get(f, b""))

    async def zadd(self, k, mapping):
        self.d.setdefault(k, {}).update(mapping)

    async def zcard(self, k):
        return len(self.d.get(k, {}))

    async def zpopmin(self, k, n=1):
        z = self.d.get(k, {})
        out = sorted(z.items(), key=lambda kv: kv[1])[:n]
        for m, _ in out:
            z.pop(m)
        return out

    async def incrby(self, k, n):
        self.d[k] = int(self.d.get(k, 0)) + n
        return self.d[k]

    async def hgetall(self, k):
        return dict(self.d.get(k, {}))

    async def expire(self, k, s):
        return k in self.d


def make(handler):
    app, c = _make(handler)
    app.state.store.redis = Redis()
    return app, c


def _expire_day_copy(app):
    d = app.state.store.redis.d
    for k in [k for k in d if k.startswith("prem:") and not k.startswith(premium.KEPT_HASH)]:
        del d[k]


async def test_after_the_day_copy_expires_a_failing_provider_serves_the_kept_copy_with_its_date():
    state = {"ok": True}

    def up(request):
        if state["ok"]:
            return httpx.Response(200, json={"items": [{"symbol": "TCS"}], "total": 1, "fetchedAt": "2026-12-26T10:00:00Z", "provider": "FinEdge"})
        return httpx.Response(503, json={"detail": "gone"})
    app, c = make(up)
    assert (await c.get("/api/premium/markets/ipo")).headers["x-cache"] == "miss"
    _expire_day_copy(app)
    state["ok"] = False
    r = await c.get("/api/premium/markets/ipo")
    assert r.status_code == 200 and r.headers["x-cache"] == "kept" and int(r.headers["x-data-age"]) >= 0 and r.headers["x-data-as-of"]
    body = r.json()
    assert body["items"] == [{"symbol": "TCS"}] and body["fetchedAt"] == "2026-12-26T10:00:00Z"        # the page's own "Updated" date stays
    assert body["keptCopy"]["note"].startswith("provider figures as of ") and "did not answer" in body["keptCopy"]["why"]


async def test_timeouts_and_a_refused_key_also_serve_the_kept_copy():
    for failure in ("timeout", 401):
        state = {"ok": True}

        def up(request, failure=failure):
            if state["ok"]:
                return httpx.Response(200, json={"rows": [1, 2]})
            if failure == "timeout":
                raise httpx.ReadTimeout("slow", request=request)
            return httpx.Response(failure, json={"detail": "FinEdge key rejected"})
        app, c = make(up)
        await c.get("/api/premium/fundamentals?query=RELIANCE")
        _expire_day_copy(app)
        state["ok"] = False
        r = await c.get("/api/premium/fundamentals?query=RELIANCE")
        assert r.status_code == 200 and r.json()["rows"] == [1, 2] and r.json()["keptCopy"]["asOf"]


async def test_a_list_answer_is_served_as_it_is_with_its_date_in_the_headers():
    state = {"ok": True}
    app, c = make(lambda r: httpx.Response(200, json=[1, 2, 3]) if state["ok"] else httpx.Response(500))
    await c.get("/api/premium/commodities/12")
    _expire_day_copy(app)
    state["ok"] = False
    r = await c.get("/api/premium/commodities/12")
    assert r.status_code == 200 and r.json() == [1, 2, 3] and r.headers["x-cache"] == "kept"


async def test_a_view_never_fetched_says_no_earlier_copy_is_held():
    app, c = make(lambda r: httpx.Response(503, json={"detail": "gone"}))
    r = await c.get("/api/premium/markets/transcripts")
    assert r.status_code == 502 and "holds no earlier copy" in r.text


async def test_the_kept_copy_is_compressed_and_kept_by_the_background_refresh_too():
    r = Redis()
    big = json.dumps({"x": "y" * 10_000}).encode()
    assert await premium.keep(r, "prem:a", big)
    body, at = premium.kept_body(r.d[premium.KEPT_HASH]["prem:a"])
    assert body == big and abs(at - time.time()) < 5 and len(r.d[premium.KEPT_HASH]["prem:a"]) < len(big) / 10
    import inspect
    assert "await keep(redis, key, body)" in inspect.getsource(premium._refresh)                   # the stale-while-revalidate refresh keeps it too


def _blob(n):          # an answer that compresses to about n bytes (random digits do not compress much)
    import random
    rnd = random.Random(n)
    return json.dumps({"v": "".join(rnd.choice("0123456789abcdef") for _ in range(n * 2))}).encode()


async def test_the_total_never_passes_the_budget_and_the_oldest_copies_go_first(monkeypatch):
    monkeypatch.setattr(premium, "KEPT_BUDGET_BYTES", 50_000)
    monkeypatch.setattr(premium, "KEPT_MAX_KEYS", 1000)
    r = Redis()
    for i in range(40):
        assert await premium.keep(r, f"prem:{i:02d}", _blob(5_000), at=1_000_000 + i)
        total = sum(len(v) for v in r.d[premium.KEPT_HASH].values())
        assert total <= premium.KEPT_BUDGET_BYTES and r.d[premium.KEPT_BYTES] == total          # the counter is exact
    kept = sorted(r.d[premium.KEPT_HASH])
    assert kept[-1] == "prem:39" and "prem:00" not in kept and kept == sorted(r.d[premium.KEPT_INDEX])   # newest kept, oldest dropped


async def test_the_key_cap_and_the_size_cap_hold(monkeypatch):
    monkeypatch.setattr(premium, "KEPT_MAX_KEYS", 5)
    r = Redis()
    for i in range(12):
        await premium.keep(r, f"prem:{i:02d}", b'{"a": 1}', at=1_000 + i)
    assert sorted(r.d[premium.KEPT_HASH]) == [f"prem:{i:02d}" for i in range(7, 12)]
    assert not await premium.keep(r, "prem:huge", _blob(premium.KEPT_MAX_BYTES + 10))             # bigger than one copy may be: not kept
    assert "prem:huge" not in r.d[premium.KEPT_HASH] and len(r.d[premium.KEPT_HASH]) == 5


async def test_a_copy_kept_again_is_counted_once_and_an_evicted_hash_resets_the_count():
    r = Redis()
    await premium.keep(r, "prem:a", b'{"a": 1}', at=1.0)
    await premium.keep(r, "prem:a", b'{"a": 22}', at=2.0)
    assert r.d[premium.KEPT_BYTES] == len(r.d[premium.KEPT_HASH]["prem:a"]) and len(r.d[premium.KEPT_INDEX]) == 1
    del r.d[premium.KEPT_HASH]                                                                       # Redis evicted the hash under pressure
    await premium.keep(r, "prem:b", b'{"b": 1}', at=3.0)
    assert list(r.d[premium.KEPT_INDEX]) == ["prem:b"] and r.d[premium.KEPT_BYTES] == len(r.d[premium.KEPT_HASH]["prem:b"])


async def test_a_copy_older_than_the_limit_is_not_served():
    r = Redis()
    await premium.keep(r, "prem:old", b'{"a": 1}', at=time.time() - premium.KEPT_SECONDS - 10)
    assert await premium.serve_kept(r, "prem:old") is None


def test_the_worst_case_stays_under_9_mb():
    worst = premium.KEPT_BUDGET_BYTES + premium.KEPT_MAX_BYTES + premium.KEPT_MAX_KEYS * 100     # the budget, one copy over it, the index
    assert worst < 9 * 1024 * 1024


def test_the_label_names_the_date_in_india():
    at = 1_798_310_000.0          # 2026-12-26 20:33 UTC: 27 Dec in India
    out = json.loads(premium.labelled(json.dumps({"a": 1}).encode(), at))
    assert out["a"] == 1 and out["keptCopy"]["note"] == "provider figures as of 27 Dec 2026"
    assert premium.labelled(b"[1]", at) == b"[1]" and premium.labelled(b"not json", at) == b"not json"
    assert gzip.decompress(gzip.compress(b"x")) == b"x"


async def test_an_evicted_counter_or_index_is_rebuilt_from_the_copies(monkeypatch):
    monkeypatch.setattr(premium, "KEPT_MAX_KEYS", 3)
    r = Redis()
    for i in range(3):
        await premium.keep(r, f"prem:{i}", b'{"a": 1}', at=10.0 + i)
    del r.d[premium.KEPT_BYTES]                                                                      # LRU took the counter
    del r.d[premium.KEPT_INDEX]                                                                      # and the index
    await premium.keep(r, "prem:new", b'{"b": 2}', at=99.0)
    assert sorted(r.d[premium.KEPT_HASH]) == ["prem:1", "prem:2", "prem:new"]                        # rebuilt, then the oldest dropped
    assert r.d[premium.KEPT_BYTES] == sum(len(v) for v in r.d[premium.KEPT_HASH].values())
