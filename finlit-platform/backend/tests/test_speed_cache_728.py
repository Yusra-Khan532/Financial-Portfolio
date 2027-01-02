"""Task #728 (14 Dec 2026, "Speed on the same server: keep the slow data answers ready, fewer CPU credits").

The answers that are the same for every visitor are kept ready on the server instead of being built again for each one:
- GET /api/discovery/board (and /feed's whole board): in the website process, 10 minutes, then served while ONE rebuild runs; the discovery job bumps
  the data version when it finishes, so its new filings show on the next visit;
- GET /api/learn/hub: its public part only (the member's "New" marks, For you, followed docs and Moving now are read per request as before);
- GET /api/jobs/status: one build at a time, the others wait for it; a slightly old answer is served while one rebuild runs;
- GET /api/stocks/search-index: the website keeps the copy it last read and asks Redis only for its ETag;
- GET /api/results/calendar: the day index is worked out once per quarter build (the answer is byte for byte the same), the whole-market answer is
  marked public.
What must hold, and is checked here: a hit and a miss, the ttl, one build for a burst of visitors, invalidation by the job, NO mixing of people or plans
(a signed-out visitor and two members on different plans get exactly what they got before), and byte-identical answers."""
from __future__ import annotations

import asyncio
import json
import random
import time
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI, Request

from finlit import hotcache
from finlit import results as R
from finlit.hotcache import CACHE, HotCache, bump_version
from finlit.discovery import board as B
from finlit.discovery import service as D
from finlit.jobs import status as jobs_status
from finlit.learn import api as learn_api
from test_auth import app, new_client, signed_in  # noqa: F401  (fixtures + helpers)
from test_discovery import exchange, seed
from test_integration import ingested, make_settings, store  # noqa: F401
from test_results import seeded  # noqa: F401
from waits import settled
from own_cpu import own_cpu

pg = pytest.mark.integration
HUB_BEFORE = Path(__file__).parent / "fixtures" / "learn_hub_before_728.txt"


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


class FakeRedis:
    def __init__(self):
        self.kv = {}
        self.down = False

    async def get(self, k):
        if self.down:
            raise ConnectionError("redis down")
        return self.kv.get(k)

    async def incr(self, k):
        if self.down:
            raise ConnectionError("redis down")
        self.kv[k] = str(int(self.kv.get(k) or 0) + 1).encode()
        return int(self.kv[k])


# ------------------------------------------------------------------------------------------------ the shared helper: data versions
async def test_a_job_bumping_the_version_makes_the_next_visit_build_again_and_drops_the_old_answer():
    c, r = HotCache(), FakeRedis()
    st = type("St", (), {"redis": r})()
    calls = []

    async def build():
        calls.append(1)
        return b"v%d" % len(calls)
    v = await c.version(r, "ds")
    assert v == "0" and await c.get(f"ds:{v}:x", 600, build) == b"v1"
    assert await c.get(f"ds:{await c.version(r, 'ds')}:x", 600, build) == b"v1" and len(calls) == 1     # a hit
    await bump_version(st, "ds")                                                                       # the job finished
    v2 = await c.version(r, "ds")
    assert v2 == "1" and c.peek("ds:0:x") is None                                                     # the old answer went at once
    assert await c.get(f"ds:{v2}:x", 600, build) == b"v2" and len(calls) == 2
    r.down = True                                                                                      # Redis unreachable: still answers
    assert await c.version(r, "ds") == "?"
    await bump_version(st, "ds")                                                                       # and a job's bump never raises


# ------------------------------------------------------------------------------------------------ Discover: the board
async def _client_get(app, path, client=None):
    if client is not None:
        return await client.get(path)
    async with new_client(app) as c:
        return await c.get(path)


@pg
async def test_the_board_is_built_once_for_every_visitor_and_plan_and_answers_byte_for_byte_as_before(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await seed(store)
    await D.run(store, fetcher=exchange())
    from fastapi.responses import JSONResponse
    before = JSONResponse(await B.board(store)).body                  # what the route sent before task #728: the board built for this request
    real, calls = B.board, []

    async def counted(st, per_event=B.FILINGS_PER_EVENT, per_theme=B.FILINGS_PER_THEME):
        calls.append((per_event, per_theme))
        await asyncio.sleep(0.05)                                     # a slow build: the others must wait for it, not start their own
        return await real(st, per_event, per_theme)
    monkeypatch.setattr(B, "board", counted)
    CACHE.clear()
    async with new_client(app) as anon:
        got = await asyncio.gather(*[anon.get("/api/discovery/board") for _ in range(20)])
    assert len(calls) == 1                                            # single-flight: 20 visitors at once, one build
    assert all(r.status_code == 200 and r.content == before for r in got)
    assert all(r.headers["cache-control"] == "public, max-age=600" and r.headers["content-type"] == "application/json" for r in got)
    free = await signed_in(app, "board728free@example.com", plan="free")
    plat = await signed_in(app, "board728plat@example.com", plan="platinum")
    try:
        for c in (free, plat):                                        # a member of each plan: the very same bytes, from the same copy
            r = await c.get("/api/discovery/board")
            assert r.status_code == 200 and r.content == before and r.headers["cache-control"] == "public, max-age=600"
    finally:
        await free.aclose()
        await plat.aclose()
    assert len(calls) == 1 and CACHE.hits >= 2


@pg
async def test_the_kept_board_follows_the_ttl_the_day_and_the_discovery_job(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await seed(store)
    await D.run(store, fetcher=exchange())
    clock = Clock()
    monkeypatch.setattr(CACHE, "_clock", clock)
    real, calls = B.board, []

    async def counted(st, per_event=B.FILINGS_PER_EVENT, per_theme=B.FILINGS_PER_THEME):
        calls.append(1)
        return await real(st, per_event, per_theme)
    monkeypatch.setattr(B, "board", counted)
    CACHE.clear()
    first = (await _client_get(app, "/api/discovery/board")).json()
    clock.t += 599
    await _client_get(app, "/api/discovery/board")
    assert len(calls) == 1                                            # inside the ttl: a hit
    clock.t += 2                                                      # past it, inside the stale window: served at once, ONE rebuild behind
    stale_before = CACHE.stale_hits
    await _client_get(app, "/api/discovery/board")
    assert CACHE.stale_hits == stale_before + 1                        # served from the kept answer, not built while the visitor waited
    # wait for that background rebuild itself (task #864: 20 event-loop turns were not always enough for its database read under load)
    pending = list(CACHE._refreshing.values())
    if pending:
        await settled(asyncio.gather(*pending))
    assert len(calls) == 2
    clock.t += 600 + 1800 + 1                                         # past both: built while the visitor waits
    await _client_get(app, "/api/discovery/board")
    assert len(calls) == 3
    # the job: a company placed under a new theme shows on the next visit, without waiting for the ttl
    sym = first["rows"][0]["s"]
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE discovery_companies SET company = 'Renamed By The Job Ltd' WHERE symbol = $1", sym)
    stale = (await _client_get(app, "/api/discovery/board")).json()
    assert next(r for r in stale["rows"] if r["s"] == sym)["n"] != "Renamed By The Job Ltd"      # kept: the data changed behind the cache's back
    await bump_version(store, B.VERSION)                              # what service.run() does when it finishes
    fresh = (await _client_get(app, "/api/discovery/board")).json()
    assert next(r for r in fresh["rows"] if r["s"] == sym)["n"] == "Renamed By The Job Ltd" and len(calls) == 4


def test_the_discovery_job_bumps_the_boards_data_version():
    src = (Path(D.__file__)).read_text()
    run = src.split("async def run(", 1)[1].split("\nasync def ", 1)[0]
    assert "bump_version(store, VERSION)" in run and "from .board import VERSION" in run
    assert B.VERSION == "discovery"


@pg
async def test_the_feed_is_cut_from_one_kept_board_and_answers_as_before(app, monkeypatch):  # noqa: F811
    store = app.state.store
    await seed(store)
    await D.run(store, fetcher=exchange())
    want = {(e, None): await B.feed(store, event=e) for e in B.EVENTS}
    whole = await B.board(store, per_event=None, per_theme=None)
    for th in list(whole["thfil"])[:3] + ["No Such Theme"]:
        want[(None, th)] = await B.feed(store, theme=th)
    real, calls = B.board, []

    async def counted(st, per_event=B.FILINGS_PER_EVENT, per_theme=B.FILINGS_PER_THEME):
        calls.append((per_event, per_theme))
        return await real(st, per_event, per_theme)
    monkeypatch.setattr(B, "board", counted)
    CACHE.clear()
    async with new_client(app) as c:
        for (e, th), w in want.items():
            r = await c.get("/api/discovery/feed", params={"event": e} if e else {"theme": th})
            assert r.status_code == 200 and r.json() == json.loads(json.dumps(w, default=str)) and r.headers["cache-control"] == "public, max-age=600"
    assert calls == [(None, None)]                                    # one whole board for every event and theme page


@pg
async def test_the_members_own_board_cut_is_never_kept_for_anyone_else(app):  # noqa: F811
    store = app.state.store
    await seed(store)
    await D.run(store, fetcher=exchange())
    whole = (await _client_get(app, "/api/discovery/board")).json()
    a, b = whole["rows"][0]["s"], whole["rows"][-1]["s"]
    async with new_client(app) as c:
        ra = await c.post("/api/discovery/board/mine", json={"symbols": [a]})
        rb = await c.post("/api/discovery/board/mine", json={"symbols": [b]})
    assert ra.headers["cache-control"] == rb.headers["cache-control"] == "no-store"
    assert a in [r["s"] for r in ra.json()["rows"]] and (a == b or ra.json()["rows"] != rb.json()["rows"] or whole["rows"][0]["th"] == whole["rows"][-1]["th"])
    assert not [k for k in CACHE._items if "mine" in k]               # nothing of a member's list is kept in the shared copy


# ------------------------------------------------------------------------------------------------ Learn hub
def _old_hub():
    ns = dict(vars(learn_api))
    exec(compile(HUB_BEFORE.read_text(), str(HUB_BEFORE), "exec"), ns)   # nosec B102 - our own route's earlier text, from this repository
    return ns["hub"]


async def _hub_members(app):
    from test_learn_640 import _seed
    await _seed(app.state.store)
    old = _old_hub()

    async def before(request: Request):
        return await old(request)
    app.add_api_route("/test/hub-before-728", before)
    out = {}
    for plan in ("free", "gold", "platinum"):
        out[plan] = await signed_in(app, f"hub728{plan}@example.com", plan=plan)
    # the gold member holds HDFC Bank and watches BEL and visited a doc before 1 Dec: For you and the "New" marks are theirs alone
    await out["gold"].put("/api/me/watchlist", json={"lists": [{"id": "a1", "name": "Mine", "symbols": ["BEL"]}], "meta": {}})
    async with app.state.store.pool.acquire() as conn:
        uid = await conn.fetchval("SELECT id FROM users WHERE lower(email) = 'hub728gold@example.com'")
        await conn.execute("UPDATE user_state SET portfolio = '{\"holdings\": [{\"symbol\": \"HDFCBANK\"}]}'::jsonb WHERE user_id = $1", uid)
        await conn.execute("INSERT INTO doc_visit (member_id, doc_id, last_seen) VALUES ($1, 'B15', '2026-12-01T00:00:00Z') ON CONFLICT DO NOTHING", uid)
        await conn.execute("INSERT INTO doc_follow (member_id, doc_id, source) VALUES ($1, 'B15', 'manual') ON CONFLICT DO NOTHING", uid)
    return out


@pg
async def test_the_hub_answers_every_visitor_and_plan_byte_for_byte_as_before(app, monkeypatch):  # noqa: F811
    members = await _hub_members(app)
    real, calls = learn_api._hub_public, []

    async def counted(st):
        calls.append(1)
        return await real(st)
    monkeypatch.setattr(learn_api, "_hub_public", counted)
    CACHE.clear()
    try:
        async with new_client(app) as anon:
            clients = [("signed out", anon)] + list(members.items())
            for _ in range(2):                                        # twice: the second round is served from the kept part
                for who, c in clients:
                    new = await c.get("/api/learn/hub")
                    old = await c.get("/test/hub-before-728")
                    assert new.status_code == old.status_code == 200, who
                    assert new.content == old.content, who                       # exactly what this visitor got before
                    assert new.headers["cache-control"] == "private, no-store" and "Cookie" in new.headers["vary"]
            gold = (await members["gold"].get("/api/learn/hub")).json()
            free = (await members["free"].get("/api/learn/hub")).json()
            out = (await anon.get("/api/learn/hub")).json()
    finally:
        for c in members.values():
            await c.aclose()
    assert len(calls) == 1                                            # one public build for every visitor and plan
    assert gold["for_you"]["docs"] and gold["for_you"]["followed"] == ["B15"] and any(r["new"] for r in gold["changes"])
    assert free["for_you"]["docs"] == [] and free["for_you"]["followed"] == [] and not any(r["new"] for r in free["changes"])   # never the gold member's
    assert out["for_you"]["signed_in"] is False and not any(r["new"] for r in out["changes"])
    assert out["moving_now"]["locked"] and free["moving_now"]["locked"] and gold["moving_now"]["locked"]


@pg
async def test_the_hubs_public_part_is_kept_for_its_ttl_and_rebuilt_once_after(app, monkeypatch):  # noqa: F811
    from test_learn_640 import _seed
    await _seed(app.state.store)
    clock = Clock()
    monkeypatch.setattr(CACHE, "_clock", clock)
    real, calls = learn_api._hub_public, []

    async def counted(st):
        calls.append(1)
        await asyncio.sleep(0.05)
        return await real(st)
    monkeypatch.setattr(learn_api, "_hub_public", counted)
    CACHE.clear()
    async with new_client(app) as c:
        got = await asyncio.gather(*[c.get("/api/learn/hub") for _ in range(20)])
        assert len(calls) == 1 and len({r.content for r in got}) == 1
        clock.t += learn_api.HUB_TTL - 1
        await c.get("/api/learn/hub")
        assert len(calls) == 1
        clock.t += 2
        await c.get("/api/learn/hub")                                 # past the ttl: served at once, one rebuild behind
        await asyncio.sleep(0.1)
        assert len(calls) == 2
        await bump_version(app.state.store, learn_api.HUB_VERSION)    # the nightly docs job (loader.nightly)
        await c.get("/api/learn/hub")
        assert len(calls) == 3
    src = Path(learn_api.__file__).with_name("loader.py").read_text()
    assert 'bump_version(store, "learn")' in src.split("async def nightly(", 1)[1]


# ------------------------------------------------------------------------------------------------ jobs status
def _status_app(monkeypatch, delay=0.05):
    calls, gate = [], {"event": None}

    async def fake_build(store, redis, now=None, env=None, admin=False):
        calls.append(admin)
        await asyncio.sleep(delay)
        if gate["event"] is not None:
            await gate["event"].wait()          # a build held open by the test
        return {"n": len(calls)}
    monkeypatch.setattr(jobs_status, "build", fake_build)
    jobs_status._cache.update(t=0.0, body=None)
    a = FastAPI()
    a.include_router(jobs_status.router)
    a.state.store = type("St", (), {"redis": None, "pool": None})()
    a.state.gate = gate
    return a, calls


async def test_jobs_status_one_build_for_a_burst_then_stale_while_one_rebuild_runs(monkeypatch):
    a, calls = _status_app(monkeypatch)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=a), base_url="http://t") as c:
        got = await asyncio.gather(*[c.get("/api/jobs/status") for _ in range(20)])
        assert calls == [False] and {r.json()["n"] for r in got} == {1}                # 20 at once: one build, for everyone (never as an admin)
        assert all(r.headers["cache-control"] == "no-store" for r in got)
        assert (await c.get("/api/jobs/status")).json()["n"] == 1 and len(calls) == 1     # a hit
        jobs_status._cache["t"] -= jobs_status.STATUS_TTL + 1                              # past the ttl, inside the stale window
        # served at once: all ten answers come back while the one rebuild they started is held open (before: under 0.09 s of wall clock,
        # then a fixed 0.1 s for the rebuild to end)
        a.state.gate["event"] = held = asyncio.Event()
        quick = await asyncio.wait_for(asyncio.gather(*[c.get("/api/jobs/status") for _ in range(10)]), 120)
        assert {r.json()["n"] for r in quick} == {1} and not jobs_status._lock["task"].done()
        held.set()
        await asyncio.wait_for(jobs_status._lock["task"], 120)
        a.state.gate["event"] = None
        assert len(calls) == 2 and (await c.get("/api/jobs/status")).json()["n"] == 2       # one rebuild for the ten
        jobs_status._cache.update(t=0.0, body=None)                                        # emptied (what the older tests do): built while waiting
        assert (await c.get("/api/jobs/status")).json()["n"] == 3


# ------------------------------------------------------------------------------------------------ search index
@pg
async def test_the_search_list_is_served_from_memory_while_its_etag_is_the_same(ingested, monkeypatch):  # noqa: F811
    st = ingested
    await st.invalidate_search()
    st.__dict__.pop("_search_mem", None)
    builds = []
    real = st._build_search_index

    async def counted():
        builds.append(1)
        return await real()
    monkeypatch.setattr(st, "_build_search_index", counted)
    first = await st.search_index()
    reads = []
    real_hmget = st.redis.hmget

    async def hmget(*a, **k):
        reads.append(a)
        return await real_hmget(*a, **k)
    monkeypatch.setattr(st.redis, "hmget", hmget)
    again = await st.search_index()
    assert again == first and len(builds) == 1 and reads == []         # the same ETag in Redis: the kept copy, the 600 KB not read again
    await st.invalidate_search()                                       # a load changed the names: built again
    third = await st.search_index()
    assert len(builds) == 2 and third[0] == first[0]
    from finlit.store import SEARCH_KEY
    await st.redis.hset(SEARCH_KEY, mapping={"etag": b"another"})            # another process rebuilt it: read from Redis, not from memory
    reads.clear()
    await st.search_index()
    assert reads


# ------------------------------------------------------------------------------------------------ results calendar
def _calendar_days_before(decls, entries, lo, hi, today, symbols=None):
    """calendar_days() exactly as it was before task #728 (each day scanned every row of its quarter)."""
    by_day = R.day_quarters(decls, lo, hi)
    out = []
    for day in sorted(by_day):
        qk = by_day[day]
        entry = entries.get(qk or "")
        if entry is None:
            continue
        iso = day.isoformat()
        rows = [r for r in entry.rows if r["date"] == iso and (symbols is None or r["symbol"] in symbols)]
        if not rows:
            continue
        big = sorted(rows, key=lambda r: (-(r["marketCap"] if r["marketCap"] is not None else -1.0), r["symbol"]))[:3]
        fut = day > today
        declared = 0 if fut else sum(1 for r in rows if r["status"] == "declared")
        out.append({"date": iso, "n": len(rows), "names": [R.day_label(r) for r in big], "companies": [r.get("name") or R.day_label(r) for r in big], "due": fut, "quarter": qk,
                    "declared": declared, "awaiting": 0 if fut else len(rows) - declared, "dueN": len(rows) if fut else 0})
    return out


def _synthetic_quarter(n=3000, seed_=11):
    rnd = random.Random(seed_)
    e, today = date(2026, 9, 30), date(2026, 11, 20)
    decls, rows = {}, []
    for i in range(n):
        sym = f"S{i:04d}" if i % 7 else str(500000 + i)
        when = date(2026, 10, 1) + timedelta(days=rnd.randrange(0, 75))
        decls[sym] = R.Decl(when, True, f"Company {i}")
        m = {"q_revenue": 100.0, "q_net_profit": 10.0} if rnd.random() < 0.6 else {}
        mcap = None if rnd.random() < 0.1 else float(rnd.choice([50, 100, 100, 2500, 90000]))   # ties on market value: the symbol decides
        rows.append(R.build_row(sym, decls[sym], {"name": f"Company {i}", "sector": "IT", "market_cap": mcap}, m, e, today, "Small", []))
    return {"2026-09": decls}, {"2026-09": R.Entry(quarter=R.quarter_info(e), rows=rows, sectors=[])}, today


def test_the_calendar_days_are_byte_for_byte_what_they_were():
    decls, entries, today = _synthetic_quarter()
    for lo, hi, syms in ((date(2026, 9, 14), date(2026, 12, 14), None), (date(2026, 10, 1), date(2026, 10, 31), None),
                         (date(2026, 11, 20), date(2026, 11, 20), None), (date(2026, 9, 1), date(2026, 12, 1), {"S0001", "500007", "S2999", "NONE"})):
        old = json.dumps(_calendar_days_before(decls, entries, lo, hi, today, syms), separators=(",", ":"))
        new = json.dumps(R.calendar_days(decls, entries, lo, hi, today, syms), separators=(",", ":"))
        assert new == old and json.loads(new)
    entry = entries["2026-09"]
    idx = R.rows_by_date(entry)
    assert R.rows_by_date(entry) is idx                                # worked out once per quarter build
    entry.rows = entry.rows[:10]                                       # a replaced list is indexed again, never a stale index
    assert sum(len(v) for v in R.rows_by_date(entry).values()) == 10


def test_the_three_month_calendar_is_lighter():
    decls, entries, today = _synthetic_quarter(n=5000)
    lo, hi = date(2026, 9, 14), date(2026, 12, 14)
    with own_cpu() as cpu:          # user CPU time, collector paused (tests/own_cpu.py): neither load nor other tests' garbage lands on one side only
        for _ in range(5):
            _calendar_days_before(decls, entries, lo, hi, today)
    before = cpu() / 5
    R.rows_by_date(entries["2026-09"])
    with own_cpu() as cpu:
        for _ in range(5):
            R.calendar_days(decls, entries, lo, hi, today)
    after = cpu() / 5
    assert after < before                                              # (measured: about 10x less work for 5,000 companies)


@pg
async def test_the_whole_market_calendar_is_public_and_a_members_own_calendar_never_is(app, seeded):  # noqa: F811
    when = seeded["when"]
    q = f"from={(when - timedelta(days=10)).isoformat()}&to={(when + timedelta(days=10)).isoformat()}"
    silver = await signed_in(app, "cal728silver@example.com", plan="silver")
    free = await signed_in(app, "cal728free@example.com", plan="free")
    try:
        await silver.put("/api/me/watchlist", json={"lists": [{"id": "a1", "name": "Mine", "symbols": ["NOSCORE"]}], "meta": {}})
        async with new_client(app) as anon:
            pub = await anon.get(f"/api/results/calendar?{q}")
        assert pub.status_code == 200 and pub.headers["cache-control"] == "public, max-age=60" and "cookie" not in pub.headers.get("vary", "").lower()
        for c in (silver, free):                                       # the same answer for every plan and for a signed-out visitor
            r = await c.get(f"/api/results/calendar?{q}")
            assert r.content == pub.content and r.headers["cache-control"] == "public, max-age=60"
        own = await silver.get(f"/api/results/calendar?{q}&scope=watchlist")
        assert own.status_code == 200 and "no-store" in own.headers["cache-control"] and "Cookie" in own.headers["vary"]
        assert sum(x["n"] for x in own.json()["days"]) == 1
        other = await free.get(f"/api/results/calendar?{q}&scope=watchlist")
        assert "no-store" in other.headers["cache-control"] and sum(x["n"] for x in other.json()["days"]) == 0     # never the silver member's list
        mine = await free.get(f"/api/results/calendar?{q}&scope=mine")
        assert "no-store" in mine.headers["cache-control"] and "Cookie" in mine.headers["vary"]
        lst = await free.get(f"/api/results/calendar?{q}&symbols=NOSCORE")
        assert "no-store" in lst.headers["cache-control"]
        post = await free.post("/api/results/calendar", json={"from": (when - timedelta(days=10)).isoformat(), "to": (when + timedelta(days=10)).isoformat(),
                                                             "scope": "all", "symbols": ["NOSCORE"]})
        assert post.status_code == 200 and "no-store" in post.headers["cache-control"] and sum(x["n"] for x in post.json()["days"]) == 1
    finally:
        await silver.aclose()
        await free.aclose()


# ------------------------------------------------------------------------------------------------ memory and warm-up
def test_the_slow_answers_are_warmed_before_the_website_says_ready():
    from finlit import ready
    paths = ready.warm_list(date(2026, 12, 14))
    assert "/api/discovery/board" in paths and "/api/learn/hub" in paths
    # the two whole-market ranges the pages asked for in the speed test of 14 Dec 2026
    assert "/api/results/calendar?from=2026-09-14&to=2026-12-14" in paths and "/api/results/calendar?from=2026-12-15&to=2027-02-12" in paths


def test_the_kept_answers_are_few_and_bounded():
    assert hotcache.MAX_ITEMS <= 512
    from finlit.discovery import api as dapi
    assert dapi.BOARD_TTL <= 600 and learn_api.HUB_TTL <= 300 and jobs_status.STATUS_TTL + jobs_status.STATUS_STALE <= 30


def test_a_figure_without_a_unit_reads_as_a_plain_number():
    from finlit.learn import live
    assert live._num(5.54, None) == "5.54" and live._num(5.54, "%") == "5.54%"
