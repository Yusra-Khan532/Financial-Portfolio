"""26 Dec 2026 (task #938, the coordinator): about 670 of 852 build runs in 7 days ended at the per-company cap (150 s), and a cut build threw away
every part it had fetched: ingest_one gathers the bundle in memory, asyncio.wait_for cancels it, and the next try asked FinEdge for all ~25 parts
again. A company that needs about 200 s at a throttled pace (VINATIORGA: 65 calls at 3.1 s) could never finish. Now:
  * every part a build fetches is kept for a while (Redis, gzip, by the exact request: path and parameters, so consolidated and standalone
    answers never mix), with its fetch time, and expires after KEEP_PARTS_S;
  * the next try of a company whose last run was cut (ingest-all's long_for) takes the kept parts and asks only for the missing ones;
  * prices and quotes (quote, daily quotes, daily price ratios) are never taken from a kept copy: always asked live;
  * a finished build clears what it kept; a cut or failed one keeps it for the next try;
  * the run's row says where the time went (fetch, build, save, kept and fetched parts, throttles), also for a cut run."""
import asyncio
import json
import time

import httpx
import pytest

from finlit import finedge, worker
from finlit.finedge import FinEdgeClient, PartKeeper
from test_integration import make_settings


class FakeRedis:
    def __init__(self):
        self.kv, self.sets, self.ttl = {}, {}, {}

    async def get(self, k):
        return self.kv.get(k)

    async def set(self, k, v, ex=None):
        self.kv[k] = v
        self.ttl[k] = ex

    async def sadd(self, k, *m):
        self.sets.setdefault(k, set()).update(m)

    async def smembers(self, k):
        return set(self.sets.get(k, set()))

    async def expire(self, k, s):
        self.ttl[k] = s

    async def delete(self, *ks):
        for k in ks:
            self.kv.pop(k, None)
            self.sets.pop(k, None)
            self.zs.pop(k, None)

    zs: dict = None

    def _z(self, k):
        if self.zs is None:
            self.zs = {}
        return self.zs.setdefault(k, {})

    async def zadd(self, k, mapping, nx=False):
        z = self._z(k)
        for m, sc in mapping.items():
            if not (nx and m in z):
                z[m] = sc

    async def zcard(self, k):
        return len(self._z(k))

    async def zrange(self, k, a, b):
        items = sorted(self._z(k).items(), key=lambda kv: kv[1])
        return [m for m, _ in items[a: (None if b == -1 else b + 1)]]

    async def zrem(self, k, *ms):
        for m in ms:
            self._z(k).pop(m, None)


def _client(asked, slow=()):
    async def handler(request: httpx.Request):
        asked.append((request.url.path.replace("/api/v1", "", 1), dict(request.url.params)))
        if any(s in request.url.path for s in slow):
            await asyncio.sleep(5)
        return httpx.Response(200, json={"financials": [{"year": 2026, "v": 1}], "path": request.url.path})
    return FinEdgeClient(make_settings(), transport=httpx.MockTransport(handler))


REQS = {"pl_annual": ("/financials/ZZK", {"statement_type": "c", "statement_code": "pl", "period": "annual"}, 5),
        "bs_annual": ("/financials/ZZK", {"statement_type": "c", "statement_code": "bs", "period": "annual"}, 5),
        "segments": ("/segment-revenue/ZZK", {"statement_type": "c", "statement_code": "pl", "period": "annual"}, 5),
        "quote": ("/quote", {"symbol": "ZZK"}, 5),
        "daily_quotes": ("/daily-quotes/ZZK", {"from": "2020", "to": "2026"}, 5)}


async def test_a_cut_fetch_keeps_its_answered_parts_and_the_next_try_asks_only_the_rest():
    r, asked = FakeRedis(), []
    async with _client(asked, slow=("/segment-revenue",)) as c:
        tok = finedge.KEEP_PARTS.set(PartKeeper(r, "ZZK", read=False))
        try:
            with pytest.raises(asyncio.TimeoutError):
                await asyncio.wait_for(c._fetch_many(REQS), 1.0)              # cut while segments hangs
        finally:
            finedge.KEEP_PARTS.reset(tok)
    first = {p for p, _ in asked}
    assert "/segment-revenue/ZZK" in first and len(asked) == 5
    asked.clear()
    async with _client(asked) as c:
        keeper = PartKeeper(r, "ZZK", read=True)                              # its last run was cut: the kept parts are taken
        tok = finedge.KEEP_PARTS.set(keeper)
        try:
            got, errors = await c._fetch_many(REQS)
        finally:
            finedge.KEEP_PARTS.reset(tok)
    assert sorted(p for p, _ in asked) == ["/daily-quotes/ZZK", "/quote", "/segment-revenue/ZZK"]   # prices live, segments was never answered
    assert set(got) == set(REQS) and not errors and keeper.reused == 2 and keeper.fetched == 3


async def test_prices_and_quotes_are_never_kept():
    r, asked = FakeRedis(), []
    async with _client(asked) as c:
        tok = finedge.KEEP_PARTS.set(PartKeeper(r, "ZZK", read=False))
        try:
            await c._fetch_many(REQS)
        finally:
            finedge.KEEP_PARTS.reset(tok)
    kept = await r.smembers("ingest:parts:ZZK")
    assert len(kept) == 3 and all(r.ttl[k] == finedge.KEEP_PARTS_S for k in kept)


async def test_consolidated_and_standalone_are_never_mixed_and_an_old_part_is_not_used():
    r, asked = FakeRedis(), []
    async with _client(asked) as c:
        tok = finedge.KEEP_PARTS.set(PartKeeper(r, "ZZK", read=False))
        try:
            await c._fetch_many({"pl_annual": REQS["pl_annual"]})
        finally:
            finedge.KEEP_PARTS.reset(tok)
    standalone = {"pl_annual": ("/financials/ZZK", {"statement_type": "s", "statement_code": "pl", "period": "annual"}, 5)}
    k = PartKeeper(r, "ZZK", read=True)
    assert await k.get("pl_annual", *standalone["pl_annual"][:2]) is None                     # the consolidated answer never serves standalone
    assert await k.get("pl_annual", *REQS["pl_annual"][:2]) is not None
    old = PartKeeper(r, "ZZK", read=True, now=lambda: time.time() + finedge.KEEP_PARTS_S + 1)
    assert await old.get("pl_annual", *REQS["pl_annual"][:2]) is None                         # past its age: asked again
    assert await PartKeeper(r, "OTHER", read=True).get("pl_annual", *REQS["pl_annual"][:2]) is None   # never another company's


async def test_a_company_that_was_not_cut_asks_everything_live_and_a_finished_build_clears_its_parts():
    r, asked = FakeRedis(), []
    async with _client(asked) as c:
        tok = finedge.KEEP_PARTS.set(PartKeeper(r, "ZZK", read=False))
        try:
            await c._fetch_many(REQS)
            asked.clear()
            await c._fetch_many(REQS)                                         # read=False: nothing is taken from the kept copy
        finally:
            finedge.KEEP_PARTS.reset(tok)
    assert len(asked) == 5
    await PartKeeper(r, "ZZK", read=False).clear()
    assert await r.smembers("ingest:parts:ZZK") == set() and not [k for k in r.kv if k.startswith("ingest:part:")]


class _Store:
    def __init__(self):
        self.redis, self.rows = FakeRedis(), []

    async def log_run(self, symbol, statement, status, calls, ms, errors):
        self.rows.append((symbol, status, errors))


class _C:
    calls, throttled = 0, 0


async def test_ingest_many_keeps_a_cut_companys_parts_reads_them_on_the_long_try_and_records_the_phases(monkeypatch):
    seen = []

    async def slow(client, store_, symbol, statement="consolidated", slim=False, low=False):
        keeper = finedge.KEEP_PARTS.get()
        seen.append((symbol, keeper.symbol if keeper else None, keeper.read if keeper else None))
        worker.PHASES.get()["fetchMs"] = 12
        await asyncio.sleep(5)
    monkeypatch.setattr(worker, "ingest_one", slow)

    async def results(store_, symbols):
        return {}
    monkeypatch.setattr(worker, "_results_at", results)
    st = _Store()
    got = await worker.ingest_many(_C(), st, [("ZZA", "consolidated"), ("ZZB", "consolidated")], parallel=2, company_timeout_s=0.2,
                                   long_for={"ZZB"}, long_timeout_s=0.3)
    assert {g["status"] for g in got} == {"failed"}
    assert sorted(seen) == [("ZZA", "ZZA", False), ("ZZB", "ZZB", True)]                   # only the company cut last time reads kept parts
    errors = {s: e for s, _, e in st.rows}
    assert errors["ZZA"]["error"] == "timed out after 0.2 s" and errors["ZZA"]["timing"]["fetchMs"] == 12   # where the time went, kept with the cut


from test_integration import store  # noqa: E402,F401


@pytest.mark.integration
async def test_a_kept_part_round_trips_through_the_stores_real_redis_and_clears(store):  # noqa: F811
    path, params = REQS["pl_annual"][:2]
    await PartKeeper(store.redis, "ZZKREAL", read=False).put("pl_annual", path, params, {"financials": [{"year": 2026, "v": 7}]})
    assert await PartKeeper(store.redis, "ZZKREAL", read=True).get("pl_annual", path, params) == {"financials": [{"year": 2026, "v": 7}]}
    assert 0 < await store.redis.ttl(PartKeeper(store.redis, "ZZKREAL", read=True)._key(path, params)) <= finedge.KEEP_PARTS_S
    await PartKeeper(store.redis, "ZZKREAL", read=False).clear()
    assert await PartKeeper(store.redis, "ZZKREAL", read=True).get("pl_annual", path, params) is None
    assert not await store.redis.exists("ingest:parts:ZZKREAL")


async def test_parts_kept_before_a_results_filing_are_not_used():
    """The coordinator: a company that files results while its parts are kept would be rebuilt from the old statements. Parts fetched before
    the latest results filing FinLit holds (feed_items, kind 'result', created_at) are not used; the next try asks for them again."""
    r = FakeRedis()
    path, params = REQS["pl_annual"][:2]
    await PartKeeper(r, "ZZK", read=False, now=lambda: 1000.0).put("pl_annual", path, params, {"v": "old"})
    assert await PartKeeper(r, "ZZK", read=True, now=lambda: 1500.0, results_at=900.0).get("pl_annual", path, params) == {"v": "old"}
    assert await PartKeeper(r, "ZZK", read=True, now=lambda: 1500.0, results_at=1200.0).get("pl_annual", path, params) is None


async def test_the_kept_companies_are_capped_and_the_oldest_are_dropped(monkeypatch):
    """Redis is shared with members' sessions and caches (256 MB in all): at most KEEP_PARTS_MAX companies keep parts at once (about 23 KB of
    gzip each on a real-size bundle, 46 KB with both bases); a new one past the cap drops the oldest company's parts."""
    monkeypatch.setattr(finedge, "KEEP_PARTS_MAX", 2)
    r = FakeRedis()
    path, params = REQS["pl_annual"][:2]
    for i, sym in enumerate(("ZZ1", "ZZ2", "ZZ3")):
        await PartKeeper(r, sym, read=False, now=lambda i=i: 1000.0 + i).put("pl_annual", path.replace("ZZK", sym), params, {"v": sym})
    assert await PartKeeper(r, "ZZ1", read=True, now=lambda: 1010.0).get("pl_annual", path.replace("ZZK", "ZZ1"), params) is None
    assert await PartKeeper(r, "ZZ3", read=True, now=lambda: 1010.0).get("pl_annual", path.replace("ZZK", "ZZ3"), params) == {"v": "ZZ3"}
    assert await r.zcard("ingest:parts:companies") == 2 and not await r.smembers("ingest:parts:ZZ1")


async def test_ingest_many_reads_no_kept_part_when_the_results_filings_cannot_be_read_and_passes_the_filing_time(monkeypatch):
    seen = []

    async def quick(client, store_, symbol, statement="consolidated", slim=False, low=False):
        k = finedge.KEEP_PARTS.get()
        seen.append((symbol, k.read, k.results_at))
        return {"symbol": symbol, "status": "ok", "errors": {}}
    monkeypatch.setattr(worker, "ingest_one", quick)
    for answer, want in ((None, ("ZZB", False, None)), ({"ZZB": 1234.0}, ("ZZB", True, 1234.0))):
        async def results(store_, symbols, answer=answer):
            return answer
        monkeypatch.setattr(worker, "_results_at", results)
        seen.clear()
        await worker.ingest_many(_C(), _Store(), [("ZZB", "consolidated")], parallel=1, company_timeout_s=1.0, long_for={"ZZB"}, long_timeout_s=1.0)
        assert seen == [want]


@pytest.mark.integration
async def test_results_at_reads_the_latest_results_filing_of_each_company(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZKRES'")
        await conn.execute("INSERT INTO feed_items (kind, title, symbol, item_date, dedupe, created_at) VALUES "
                           "('result', 'Q2', 'ZZKRES', '2026-11-01', 'zzkres-1', '2026-11-01T10:00:00+00:00'), "
                           "('result', 'Q3', 'ZZKRES', '2026-12-20', 'zzkres-2', '2026-12-20T10:00:00+00:00'), "
                           "('document', 'AGM', 'ZZKRES', '2026-12-25', 'zzkres-3', '2026-12-25T10:00:00+00:00')")
    try:
        got = await worker._results_at(store, {"ZZKRES", "ZZNONE"})
        assert set(got) == {"ZZKRES"} and got["ZZKRES"] == 1797760800.0          # 20 Dec 2026 10:00 UTC, the newest result, not the AGM document
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZKRES'")
