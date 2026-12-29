"""The status page's public API checks (Console > Monitoring, Gatus, 11 Dec 2026): "News and filings" passed 44% of its checks, "Stock screener data"
61% and "Mutual fund page data" 69%. Each had its own cause; each fix is held here.

- News and filings (/api/feed?limit=1): a cold read scanned all of feed_items, joined all of feed_sentiment and sorted, even for one row. The list
  now reads each kind's newest rows from feed_kind_newest_idx (migration 237) and stops after `limit`; the answer is the same row for row.
- Stock screener data (/api/screener/universe): every answer (about 5 MB) was compressed again by the GZip middleware. It is compressed once per
  build and served as stored to a client that takes gzip.
- Mutual fund page data (/api/mf/{code}): a rendered page expired after 15 minutes and the check asks every 5, so one ask in three waited for a
  full build. A stored page of the same data version is now served at once past its ttl and rebuilt after the answer.
"""
import asyncio
import gzip
import json
import random
import time
from datetime import date, timedelta
from types import SimpleNamespace

import httpx
import pytest

from finlit import mf
from finlit.api import accepts_gzip, create_app
from finlit.auth.routes import FEED_LIST_COLS, _feed_filters, feed_list_sql
from tests.test_integration import make_settings, store  # noqa: F401  (the fixture)

TODAY = date(2026, 12, 11)


# ---------------------------------------------------------------------------------------------------------------------- the feed list's SQL

def test_each_kind_is_its_own_ordered_branch_and_only_the_listed_columns_are_read():
    where, args = _feed_filters("news,result", "", "", True, "", "")
    args.append(20)
    sql = feed_list_sql(["news", "result"], where, len(args), upcoming=False)
    assert sql.count("UNION ALL") == 1 and "kind = 'news'" in sql and "kind = 'result'" in sql
    assert sql.count("ORDER BY item_date DESC, id DESC LIMIT $3") == 3          # each branch and the merge stop at the limit
    assert "feed_items.*" not in sql and "lead" not in FEED_LIST_COLS            # the filing text is never read for the list
    assert "LIMIT 1) s ON true" in sql                                           # sentiment looked up per kept row, never joined whole
    up = feed_list_sql(["result"], where, len(args), upcoming=True)
    assert "ORDER BY item_date ASC, id ASC" in up and up.endswith("ORDER BY f.item_date ASC, f.id ASC")


def test_a_kind_outside_the_three_names_is_refused_before_any_sql():
    with pytest.raises(Exception) as e:
        feed_list_sql(["news", "x'; DROP TABLE feed_items; --"], ["TRUE"], 1, upcoming=False)
    assert getattr(e.value, "status_code", None) == 400


# ---------------------------------------------------------------------------------------------------------------------------- the gzip check

@pytest.mark.parametrize("header,ok", [("gzip, deflate, br", True), ("deflate, gzip;q=1.0", True), ("gzip;q=0.5", True), ("*", True),
                                       ("br", False), ("identity", False), ("", False), (None, False), ("gzip;q=0", False), ("gzip; q=0.0", False)])
def test_accepts_gzip_reads_the_header_and_its_q_value(header, ok):
    assert accepts_gzip(header) is ok


# ------------------------------------------------------------------------------------------------------------------------- against Postgres

OLD_SQL = ("SELECT feed_items.*, fs.score AS s_score, fs.state AS s_state FROM feed_items LEFT JOIN feed_sentiment fs ON fs.feed_id = feed_items.id "
           "WHERE {where} ORDER BY {order} LIMIT ${n}")


async def _seed(conn, n=3000):
    # the test fixture drops feed_items (ids start again at 1) but keeps feed_sentiment: rows left by an earlier test would claim the new ids
    await conn.execute("DELETE FROM feed_sentiment s WHERE NOT EXISTS (SELECT 1 FROM feed_items f WHERE f.id = s.feed_id)")
    rnd = random.Random(11)
    rows = []
    for i in range(n):
        kind = rnd.choice(["news", "news", "news", "result", "document"])
        calendar = kind == "result" and rnd.random() < 0.4
        d = TODAY + timedelta(days=rnd.randint(1, 60)) if calendar else TODAY - timedelta(days=int(rnd.random() ** 2 * 120))
        rows.append((kind, f"item {i} {rnd.choice(['order', 'allotment', 'results', 'rating'])}", f"S{rnd.randint(1, 40)}", f"Company {i % 40}",
                     "FinEdge results calendar" if calendar else "Exchange filing", d, rnd.choice(["General Updates", "Outcome of Board Meeting"]),
                     True, f"ut:{i}", rnd.choice(["orders", "results", "other", None]), "x" * 3000 if i % 3 == 0 else None))
    await conn.executemany("INSERT INTO feed_items (kind, title, symbol, company, source, item_date, category, auto, dedupe, topic, lead) "
                           "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11)", rows)
    await conn.execute("INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state) "
                       "SELECT id, 0.25, 0.5, 0.25, 0.25, 'test', 'read' FROM feed_items WHERE dedupe LIKE 'ut:%' AND id % 3 <> 0")
    await conn.execute("ANALYZE feed_items")
    await conn.execute("ANALYZE feed_sentiment")


CASES = [
    dict(kind="news", limit=1),                                                           # the status check
    dict(kind="news,result,document", filed=True, limit=60),                              # News & filings
    dict(kind="news,result,document", limit=200),
    dict(kind="news,result", symbol="S3,S7,S11", filed=True, limit=30),                   # a watchlist
    dict(kind="news,result,document", symbol="S5", limit=60),                             # a company page
    dict(kind="news,document", topic="orders", limit=25),
    dict(kind="news", q="allot", limit=15),
    dict(kind="news,result", category="General Updates", limit=40),
    dict(kind="result", upcoming=True, limit=50),                                         # the results calendar, soonest first
    dict(kind="news,result,document", before=TODAY - timedelta(days=3), before_id=1500, limit=60),   # page 2 by date and id
    dict(kind="news,result", before=TODAY - timedelta(days=10), limit=60),
    dict(kind="news,result,document", from_date=TODAY - timedelta(days=30), to_date=TODAY, limit=2000),
]


def _query(c, new):
    where, args = _feed_filters(c["kind"], c.get("symbol", ""), c.get("q", ""), c.get("filed", False), c.get("topic", ""), c.get("category", ""))
    if c.get("from_date"):
        args += [c["from_date"], c["to_date"]]
        where.append(f"item_date BETWEEN ${len(args) - 1} AND ${len(args)}")
    if c.get("upcoming"):
        args.append(TODAY)
        where.append(f"item_date >= ${len(args)}")
    elif c.get("before") and c.get("before_id"):
        args += [c["before"], c["before_id"]]
        where.append(f"(item_date, id) < (${len(args) - 1}, ${len(args)})")
    elif c.get("before"):
        args.append(c["before"])
        where.append(f"item_date < ${len(args)}")
    args.append(c["limit"])
    if new:
        return feed_list_sql(list(dict.fromkeys(c["kind"].split(","))), where, len(args), bool(c.get("upcoming"))), args
    return OLD_SQL.format(where=" AND ".join(where), order="item_date ASC, id" if c.get("upcoming") else "item_date DESC, id DESC", n=len(args)), args


@pytest.mark.integration
async def test_the_new_list_returns_exactly_what_the_old_query_did(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        for c in CASES:
            old_sql, old_args = _query(c, new=False)
            new_sql, new_args = _query(c, new=True)
            old = await conn.fetch(old_sql, *old_args)
            new = await conn.fetch(new_sql, *new_args)
            cols = FEED_LIST_COLS.split(", ") + ["s_score", "s_state"]
            assert [[r[k] for k in cols] for r in new] == [[r[k] for k in cols] for r in old], c
            assert old, c                                                           # every case has rows to compare


@pytest.mark.integration
async def test_the_status_checks_read_walks_the_new_index_and_never_scans_the_table(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn)
        names = {r["indexname"] for r in await conn.fetch("SELECT indexname FROM pg_indexes WHERE tablename = 'feed_items'")}
        assert "feed_kind_newest_idx" in names and "feed_kind_date_idx" not in names
        for generic in (False, True):   # asyncpg prepares each statement; after five runs Postgres may switch to one generic plan
            await conn.execute(f"SET plan_cache_mode = {'force_generic_plan' if generic else 'force_custom_plan'}")
            for c in (CASES[0], CASES[1]):
                sql, args = _query(c, new=True)
                plan = json.loads(await conn.fetchval("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, *args))[0]
                text = json.dumps(plan)
                assert "feed_kind_newest_idx" in text, (generic, c)
                assert '"Seq Scan"' not in text, (generic, c)                       # neither feed_items nor feed_sentiment is read whole
                if c is CASES[0]:
                    assert plan["Plan"]["Shared Hit Blocks"] + plan["Plan"].get("Shared Read Blocks", 0) < 40, plan["Plan"]
        await conn.execute("RESET plan_cache_mode")


@pytest.mark.integration
async def test_the_feed_api_answers_the_same_items_with_sentiment(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await _seed(conn, 400)
        newest = await conn.fetchrow("SELECT id, title FROM feed_items WHERE kind = 'news' ORDER BY item_date DESC, id DESC LIMIT 1")
        scored = await conn.fetchval("SELECT count(*) FROM feed_sentiment WHERE feed_id = $1", newest["id"])
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            one = (await api.get("/api/feed?limit=1")).json()["items"]
            page = (await api.get("/api/feed?kind=news,result,document&filed=true&limit=60")).json()["items"]
    assert [i["id"] for i in one] == [newest["id"]] and one[0]["title"] == newest["title"]
    assert (one[0]["sentiment"] is not None) == bool(scored)
    assert len(page) == 60 and all(i["source"] == "Exchange filing" for i in page)                # filings only: no calendar dates
    assert [(i["date"], i["id"]) for i in page] == sorted(((i["date"], i["id"]) for i in page), reverse=True)
    assert "lead" not in page[0]


# ----------------------------------------------------------------------------------------------------------------- the screener list, gzip

@pytest.mark.integration
async def test_the_screener_list_is_served_compressed_as_stored_and_plain_to_a_client_without_gzip(store):  # noqa: F811
    redis = store.redis
    body = json.dumps({"rows": [{"symbol": f"S{i}", "name": "x" * 40} for i in range(2000)], "as_of": "stored"}).encode()
    await redis.hset("universe:basic", mapping={"body": body, "gz": gzip.compress(body, 6), "etag": '"u1"', "built": f"{time.time():.0f}"})
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            z = await api.get("/api/screener/universe", headers={"Accept-Encoding": "gzip"})
            plain = await api.get("/api/screener/universe", headers={"Accept-Encoding": "identity"})
            again = await api.get("/api/screener/universe", headers={"Accept-Encoding": "gzip", "If-None-Match": '"u1"'})
            await redis.hdel("universe:basic", "gz")                                     # a copy stored before this change
            old = await api.get("/api/screener/universe", headers={"Accept-Encoding": "gzip"})
    assert z.status_code == 200 and z.headers["content-encoding"] == "gzip" and z.json()["as_of"] == "stored"   # httpx un-gzips it
    assert int(z.headers["content-length"]) < len(body) / 4 and "Accept-Encoding" in z.headers["vary"] and "Cookie" in z.headers["vary"]
    assert "content-encoding" not in plain.headers and plain.content == body
    assert again.status_code == 304 and "content-encoding" not in again.headers
    assert old.status_code == 200 and old.json()["as_of"] == "stored"                  # compressed by the middleware, as before


@pytest.mark.integration
async def test_a_build_stores_the_compressed_copy_next_to_the_plain_one(store):  # noqa: F811
    from finlit.screener import data as screener_data
    app = create_app(make_settings(), store=store)
    try:
        async with app.router.lifespan_context(app):
            await store.redis.delete("universe:basic")
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
                r = await api.get("/api/screener/universe", headers={"Accept-Encoding": "gzip"})
            body, gz = await store.redis.hmget("universe:basic", ["body", "gz"])
    finally:
        screener_data.reset()
    assert r.status_code == 200 and gzip.decompress(gz) == body and r.content == body


# -------------------------------------------------------------------------------------------------------------- fund pages: stale while revalidate

def _request(store, etag=None):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store)), headers={"if-none-match": etag} if etag else {})


@pytest.mark.integration
async def test_a_fund_page_past_its_ttl_is_served_at_once_and_rebuilt_after_the_answer(store):  # noqa: F811
    builds, rebuild_may_end = [], asyncio.Event()

    async def build():
        builds.append(1)
        if len(builds) > 1:
            await rebuild_may_end.wait()        # the rebuild is held open: an answer that waited for it would never come
        return {"n": len(builds)}

    first = await mf.cached_json(_request(store), "detail", "118955", build)
    assert json.loads(first.body) == {"n": 1} and builds == [1]                          # nothing stored: built while waiting
    assert json.loads((await mf.cached_json(_request(store), "detail", "118955", build)).body) == {"n": 1} and builds == [1]   # fresh: no build
    rk = f"mf:{await mf._version(store.redis)}:detail:" + __import__("hashlib").blake2b(b"118955", digest_size=12).hexdigest()
    assert mf.CACHE_KEEP_S - 5 < await store.redis.ttl(rk) <= mf.CACHE_KEEP_S              # kept well past the 15-minute ttl
    await store.redis.hset(rk, "built", f"{time.time() - 901:.0f}")                       # past its ttl
    # served at once, the old copy: it comes back while the rebuild it started is still held open (before: under 0.05 s of wall clock)
    stale = await asyncio.wait_for(mf.cached_json(_request(store), "detail", "118955", build), 120)
    assert json.loads(stale.body) == {"n": 1} and mf._rebuilds                    # the old copy, and a rebuild in flight behind it
    again = await mf.cached_json(_request(store), "detail", "118955", build)              # a second ask while it rebuilds: not built twice
    assert json.loads(again.body) == {"n": 1}
    rebuild_may_end.set()
    await asyncio.gather(*list(mf._rebuilds))
    assert builds == [1, 1] and not await store.redis.exists(rk + ":building")
    assert json.loads((await mf.cached_json(_request(store), "detail", "118955", build)).body) == {"n": 2}


@pytest.mark.integration
async def test_a_failed_rebuild_keeps_the_stored_page_and_a_new_data_version_is_built_fresh(store):  # noqa: F811
    async def good():
        return {"v": "old"}

    async def bad():
        raise RuntimeError("database busy")

    await mf.cached_json(_request(store), "detail", "7", good)
    rk = f"mf:{await mf._version(store.redis)}:detail:" + __import__("hashlib").blake2b(b"7", digest_size=12).hexdigest()
    await store.redis.hset(rk, "built", "0")
    r = await mf.cached_json(_request(store), "detail", "7", bad)
    await asyncio.gather(*list(mf._rebuilds))
    assert json.loads(r.body) == {"v": "old"} and await store.redis.hget(rk, "body") is not None
    etag = r.headers["etag"]
    assert (await mf.cached_json(_request(store, etag), "detail", "7", bad)).status_code == 304
    await store.redis.set("mf:ver", "2026-12-11-1")                                        # a data refresh: older copies are not served

    async def new():
        return {"v": "new"}
    assert json.loads((await mf.cached_json(_request(store), "detail", "7", new)).body) == {"v": "new"}
