"""End-to-end: fixtures -> worker -> Postgres/Redis -> API. Needs DATABASE_URL and REDIS_URL;
skipped when they are not reachable (CI provides both as service containers)."""

import asyncio
import os
import statistics
import time
from types import SimpleNamespace

import asyncpg
import httpx
from finlit import jsonx
import pytest
from finlit.screener.data import get_table

from finlit import security, worker
from finlit.api import create_app
from finlit.config import Settings
from finlit.finedge import FinEdgeClient
from finlit.store import Store

pytestmark = pytest.mark.integration

TEST_DB = os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test")
TEST_REDIS = os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15")


def make_settings(**overrides):
    return Settings(**{"finedge_api_key": "test", "finedge_mode": "fixtures", "database_url": TEST_DB,
                       "redis_url": TEST_REDIS, "rate_limit_per_minute": 100_000, "ondemand_wait_seconds": 0.0, **overrides})


# The test database for each test (CI speed, 22 Dec 2026): about 2,030 tests use `store`, and each used to drop 21 tables (schema_migrations among
# them) and re-run every migration, about 1.3 s a test. Now the first `store` of a process migrates a fresh database once and keeps a copy of it as a
# template that nothing may connect to; every test then gets a new database copied from that template (CREATE DATABASE ... TEMPLATE, about 0.5 s).
# Each test starts with EVERY table as migrate() leaves it, not only the 21: stricter isolation (all 6,428 tests of the 415 files that use it passed
# this way at one commit before it was switched on). TEST_DB_TEMPLATE=0 keeps the old way (drop the 21 tables and migrate), e.g. for a database
# user that may not create databases; a template that cannot be made fails the test with that hint rather than skipping it.
_TEMPLATE = {"ready": False}


def _template_mode() -> bool:
    return os.getenv("TEST_DB_TEMPLATE", "1") != "0"


async def _clone_test_database():
    from urllib.parse import urlsplit, urlunsplit
    parts = urlsplit(TEST_DB)
    db = parts.path.lstrip("/")
    tmpl = f"{db}_tmpl"
    try:
        admin = await asyncpg.connect(urlunsplit(parts._replace(path="/postgres")))
    except Exception as exc:  # pragma: no cover - no database server here: the tests skip, as they always did
        pytest.skip(f"postgres/redis not available: {exc}")
    try:
        if not _TEMPLATE["ready"]:
            await admin.execute(f'ALTER DATABASE "{tmpl}" WITH IS_TEMPLATE false') if await admin.fetchval(
                "SELECT 1 FROM pg_database WHERE datname = $1", tmpl) else None
            await admin.execute(f'DROP DATABASE IF EXISTS "{tmpl}" WITH (FORCE)')
            await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
            await admin.execute(f'CREATE DATABASE "{db}"')
            s = await Store.connect(make_settings())
            await s.migrate()
            await s.close()
            await admin.execute(f'CREATE DATABASE "{tmpl}" TEMPLATE "{db}"')
            # nothing may connect to the template (TimescaleDB's background scheduler would, and a template in use cannot be copied)
            await admin.execute(f'ALTER DATABASE "{tmpl}" WITH ALLOW_CONNECTIONS false IS_TEMPLATE true')
            _TEMPLATE["ready"] = True
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{db}" TEMPLATE "{tmpl}"')
    finally:
        await admin.close()


@pytest.fixture
async def store(request):
    from_ingested = _wants_ingested_template(request)
    if _template_mode():
        try:
            await (_clone_ingested_template() if from_ingested else _clone_test_database())
        except (OSError, asyncpg.exceptions.PostgresError) as exc:     # the server answered but the copy failed: fail, never skip
            pytest.fail(f"the test database could not be copied from its template ({type(exc).__name__}: {exc}); "
                        "set TEST_DB_TEMPLATE=0 to use the old drop-and-migrate way")
    settings = make_settings()
    try:
        s = await Store.connect(settings)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")
    try:
        await s.redis.ping()
    except Exception as exc:  # pragma: no cover
        await s.close()
        pytest.skip(f"redis not available: {exc}")
    for attempt in range(0 if _template_mode() else 5):   # TimescaleDB's compression job (price_daily, docs/PRICE-STORAGE.md) can hold a chunk: a deadlock is tried again
        try:
            async with s.pool.acquire() as conn:
                # Timescale refuses to drop a hypertable in the same statement as other tables.
                await conn.execute("DROP TABLE IF EXISTS price_daily CASCADE")
                await conn.execute("DROP TABLE IF EXISTS snapshots, scores, companies, ingest_runs, "
                                   "ingest_queue, schema_migrations, users, sessions, email_tokens, audit_events, user_state, "
                                   "plan_requests, outbox, score_history, alert_state, ipos, feed_items, screen_state, digest_log, "
                                   "offload_runs, world_betas CASCADE")
            break
        except asyncpg.exceptions.DeadlockDetectedError:
            if attempt == 4:
                raise
            await asyncio.sleep(0.5 * (attempt + 1))
    await s.redis.flushdb()
    await s.migrate()
    if from_ingested:
        await _restore_redis(_INGEST_TEMPLATE["redis"])   # the keys the template's ingest left, each with its time to live
        s.from_ingested_template = True                   # the `ingested` fixture below then has nothing left to do
    else:
        await _test_rows(s)
    yield s
    await s.close()


async def _test_rows(s):
    async with s.pool.acquire() as conn:   # tables the drop list above does not cover but tests here write to
        await conn.execute("DELETE FROM index_members")
        await conn.execute("DELETE FROM feedback")        # test_feedback counts every row: a second run on the same database saw the first run's too
        # Outside AI is off by default since 22 Dec 2026 (the owner; migration 334). The tests script the outside engines (FakeClient) and were
        # written with it on, so the shared test database runs with it on, marked as set by the tests (migration 334 never switches such a row
        # back). The default itself is tested in test_privacy_ai_713; tests of local mode switch it off themselves (test_ai_modes_794).
        await conn.execute("INSERT INTO feature_flags (name, enabled, updated_by) VALUES ('ai_outside', true, 'tests') "
                           "ON CONFLICT (name) DO UPDATE SET enabled = true, updated_by = 'tests', updated_at = now()")
        # The same for migration 345 (25 Dec 2026: every feature but "ask" set to local before the switch goes on): the tests were written with
        # each feature at migration 286's default, so its rows are removed here. The migration itself is tested in test_writer_w1 on its own rows.
        await conn.execute("DELETE FROM ai_feature_modes WHERE updated_by IN ('migration 345', 'migration 355')")   # 355: "mf_swot", added later, the same way


# The ingested template (CI speed, 23 Dec 2026): 1,264 tests use `ingested`, and each loaded the FinEdge universe (5,000+ companies) and RELIANCE
# again, about 0.9 s a test (copy 0.4 s, connect 0.25 s, universe 0.25 s, RELIANCE 0.65 s, measured locally). Now a second template holds the base
# template's copy AFTER exactly the steps `store` and `ingested` take (the rows of _test_rows, then refresh_universe and ingest_one("RELIANCE")),
# and a test that asks for `ingested` gets a copy of it, with Redis holding every key that ingest left (DUMP and RESTORE, each with its time to live).
# The template is made again when it is more than INGEST_TEMPLATE_MAX_AGE_S old, so the ingest's own times are never more than five minutes old.
# A test that needs an ingest made at its own start carries @pytest.mark.fresh_ingest and gets one, as before.
# TEST_INGEST_TEMPLATE=0 keeps the old way everywhere. Verify mode: CI's backend shard 0 sets LEARN_MEMO_VERIFY=all (tests/learn_memo.py) and,
# with it, runs every test the old way too, so each run proves both: shards 1 to 3 with the template, shard 0 without it.
# Guards: tests/test_ingested_template.py (the same RELIANCE report, the same Redis keys and types, the age limit, the switches).
INGEST_TEMPLATE_MAX_AGE_S = 300
_INGEST_TEMPLATE = {"built": None, "redis": []}


def _ingest_template_mode() -> bool:
    return (_template_mode() and os.getenv("TEST_INGEST_TEMPLATE", "1") != "0"
            and os.getenv("LEARN_MEMO_VERIFY") != "all")


def _wants_ingested_template(request) -> bool:
    return (_ingest_template_mode() and "ingested" in request.fixturenames
            and request.node.get_closest_marker("fresh_ingest") is None)


def _raw_redis():
    import redis.asyncio as aioredis
    return aioredis.from_url(TEST_REDIS, decode_responses=False)


async def _dump_redis():
    r = _raw_redis()
    try:
        out = []
        async for key in r.scan_iter(count=1000):
            data, ttl, kind = await r.dump(key), await r.pttl(key), await r.type(key)
            if data is not None:
                out.append((key, max(int(ttl), 0), data, kind))
        return sorted(out)
    finally:
        await r.aclose()


async def _restore_redis(keys):
    if not keys:
        return
    r = _raw_redis()
    try:
        for key, ttl, data, _kind in keys:
            await r.restore(key, ttl, data, replace=True)
    finally:
        await r.aclose()


async def _ingest(s):
    async with FinEdgeClient(make_settings()) as client:
        assert await worker.refresh_universe(client, s) > 5000
        result = await worker.ingest_one(client, s, "RELIANCE")
    assert result["status"] in ("ok", "warnings"), result  # fixtures age, so freshness may warn


def _db_names():
    from urllib.parse import urlsplit
    db = urlsplit(TEST_DB).path.lstrip("/")
    return db, f"{db}_tmpl", f"{db}_tmpl_ing", f"{db}_ingwork"


def _db_url(name):
    from urllib.parse import urlsplit, urlunsplit
    return urlunsplit(urlsplit(TEST_DB)._replace(path="/" + name))


async def _clone_ingested_template():
    db, _, ing, _ = _db_names()
    built = _INGEST_TEMPLATE["built"]
    if built is None or time.monotonic() - built > INGEST_TEMPLATE_MAX_AGE_S:
        await _build_ingested_template()
    admin = await asyncpg.connect(_db_url("postgres"))
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{db}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{db}" TEMPLATE "{ing}"')
    finally:
        await admin.close()


async def _build_ingested_template():
    """The base template's copy after _test_rows and _ingest, kept as the template `{db}_tmpl_ing`, and the Redis keys that ingest left."""
    _, base, ing, work = _db_names()
    await _clone_test_database()                         # makes the base template when this process has none yet
    admin = await asyncpg.connect(_db_url("postgres"))
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{work}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{work}" TEMPLATE "{base}"')
    finally:
        await admin.close()
    s = await Store.connect(make_settings(database_url=_db_url(work)))
    try:
        await s.redis.flushdb()
        await s.migrate()
        await _test_rows(s)
        await _ingest(s)
        keys = await _dump_redis()
    finally:
        await s.close()
    admin = await asyncpg.connect(_db_url("postgres"))
    try:
        if await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", ing):
            await admin.execute(f'ALTER DATABASE "{ing}" WITH IS_TEMPLATE false')
        await admin.execute(f'DROP DATABASE IF EXISTS "{ing}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{ing}" TEMPLATE "{work}"')
        await admin.execute(f'ALTER DATABASE "{ing}" WITH ALLOW_CONNECTIONS false IS_TEMPLATE true')
        await admin.execute(f'DROP DATABASE IF EXISTS "{work}" WITH (FORCE)')
    finally:
        await admin.close()
    _INGEST_TEMPLATE.update(built=time.monotonic(), redis=keys)

@pytest.fixture
async def ingested(store):
    if getattr(store, "from_ingested_template", False):    # copied from the ingested template (see _clone_ingested_template)
        return store
    await _ingest(store)
    return store


@pytest.fixture
async def api(ingested):
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            yield client


async def test_summary_served_with_etag_and_304(api):
    r = await api.get("/api/stocks/reliance")
    assert r.status_code == 200
    assert r.headers["cache-control"].startswith("private") and "Cookie" in r.headers["vary"]  # plan-dependent section
    body = r.json()
    assert body["meta"]["symbol"] == "RELIANCE" and body["profile"]["name"] and "score" not in body     # task #283 PR C: the retired FinLit IQ is not served
    again = await api.get("/api/stocks/RELIANCE", headers={"If-None-Match": r.headers["etag"]})
    assert again.status_code == 304 and again.content == b""


async def test_screener_universe(api, store):
    r = await api.get("/api/screener/universe")
    assert r.status_code == 200 and r.headers["cache-control"].startswith("private") and "Cookie" in r.headers["vary"]
    rows = {x["symbol"]: x for x in r.json()["rows"]}
    rel = rows["RELIANCE"]
    assert rel["name"] == "Reliance Industries Ltd" and rel["sector"]
    # every field the screener and comparison pages read is present and numeric (or null)
    for k in ("pe", "pb", "roe", "roce", "debt_to_equity", "sales_cagr", "profit_cagr", "operating_margin",
              "change_pct", "return_1m", "return_1y", "market_cap", "price", "dividend_yield"):
        assert k in rel and (rel[k] is None or isinstance(rel[k], (int, float))), k
    for k in ("overall", "band", "pillar_quality", "pillar_balance", "score_change"):       # task #283 PR C: the retired FinLit IQ goes to no plan
        assert k not in rel, k
    assert rel["scored"] is True
    assert "statement" not in rel and "updated_at" not in rel
    # task #64, 14 Nov N-28 / N-34: NSE's sector and industry come with every row (null when the company is in neither list), for the Sector and industry filter
    assert all("nse_sector" in x and "nse_industry" in x for x in rows.values())
    # every sector sent is the catalog's sector for that company's NSE industry (never the company's own label), so the filter shows NSE's sectors only
    cat = (await api.get("/api/screener/catalog")).json()
    sector_of = {i["name"]: i["sector"] for i in cat["industries"] if i.get("sector")}
    for x in rows.values():
        assert (x["nse_sector"] is None) == (x["nse_industry"] is None), x["symbol"]
        if x["nse_industry"]:
            assert sector_of.get(x["nse_industry"]) == x["nse_sector"], x["symbol"]
    # task #258 (SHARED §1): the three NSE levels come from the stored classification (task #192), exactly as stored; null for a company it does not hold.
    # (Compared with the table, not with NSE's tree: other test files store made-up classifications in the same test database.)
    assert all({"cls_macro", "cls_sector", "cls_industry"} <= set(x) for x in rows.values())
    async with store.pool.acquire() as conn:
        held = {x["symbol"]: (x["macro_sector"] or None, x["sector"] or None, x["industry"] or None) for x in await conn.fetch("SELECT symbol, macro_sector, sector, industry FROM company_classification")}
    for x in rows.values():
        assert (x["cls_macro"], x["cls_sector"], x["cls_industry"]) == held.get(x["symbol"], (None, None, None)), x["symbol"]


async def test_every_section_and_range(api):
    for name in ("financials", "ratios", "ownership", "events", "segments", "peers"):
        r = await api.get(f"/api/stocks/RELIANCE/{name}")
        assert r.status_code == 200, name
    for rng in ("1M", "6M", "1Y", "3Y", "5Y", "MAX"):
        r = await api.get(f"/api/stocks/RELIANCE/price?range={rng}")
        assert r.status_code == 200 and r.json()["series"]["t"], rng
    assert (await api.get("/api/stocks/RELIANCE/price?range=7Y")).status_code == 404
    peers = (await api.get("/api/stocks/RELIANCE/peers")).json()
    assert peers["items"] and peers["items"][0]["name"]  # names come from the stock universe
    assert (await api.get("/api/stocks/RELIANCE/secrets")).status_code == 404
    assert (await api.get("/api/stocks/DROP%20TABLE")).status_code == 400


async def test_unknown_and_queued(api, ingested):
    assert (await api.get("/api/stocks/NOTASTOCK")).status_code == 404
    r = await api.get("/api/stocks/TCS")  # in the universe, not yet ingested
    assert r.status_code == 202 and r.json()["status"] == "queued"
    assert ("TCS", "consolidated") in await ingested.claim()


async def test_search_index(api):
    r = await api.get("/api/stocks/search-index")
    data = r.json()
    assert data["fields"][0] == "symbol" and len(data["rows"]) > 5000
    ready = [row for row in data["rows"] if row[3]]
    assert r.headers.get("content-encoding") == "gzip"
    assert (await api.get("/api/stocks/search-index", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
    assert [row[0] for row in ready] == ["RELIANCE"]


async def test_search_index_carries_sector_and_market_value(api, ingested):
    """Sector and market value ride beside the rows as parallel lists: a sector table, one sector code per row, one whole-crore value per row."""
    async with ingested.pool.acquire() as conn:
        syms = [r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies ORDER BY symbol LIMIT 6")]
        await conn.execute("UPDATE companies SET sector = NULL")
        await conn.execute("DELETE FROM company_classification WHERE symbol = ANY($1::text[])", syms)   # task #750: test the older field's path
        for s, sec in zip(syms[:4], ["Banks", "Banks", "Information Technology", ""]):
            await conn.execute("UPDATE companies SET sector = $2 WHERE symbol = $1", s, sec)
        for s, cap in zip(syms[:4], [250000.4, 500.0, 500.2, -3]):
            await conn.execute("INSERT INTO listing_quotes (symbol, price, change_pct, market_cap, updated_at) VALUES ($1, 10, 0, $2, now()) "
                               "ON CONFLICT (symbol) DO UPDATE SET market_cap = EXCLUDED.market_cap", s, cap)
    await ingested.invalidate_search()
    data = (await api.get("/api/stocks/search-index")).json()
    rows, sec, mc, names = data["rows"], data["sec"], data["mc"], data["sectors"]
    assert len(sec) == len(mc) == len(rows)
    # task #750: the older field is mapped to NSE's 12 macro sectors ("Banks" is an NSE industry of Financial Services)
    assert names[0] == "Financial Services" and "Information Technology" in names and len(set(names)) == len(names)   # most companies first, each once
    counts = [sec.count(i) for i in range(len(names))]
    assert counts == sorted(counts, reverse=True)
    at = {r[0]: i for i, r in enumerate(rows)}
    assert [names[sec[at[s]]] for s in syms[:3]] == ["Financial Services", "Financial Services", "Information Technology"]
    assert sec[at[syms[3]]] == -1 and sec[at[syms[4]]] == -1            # empty and missing sector are unknown, never a made-up one
    assert mc[at[syms[0]]] == 250001 and mc[at[syms[1]]] == 500 and mc[at[syms[2]]] == 501   # rounded up: 500.2 stays above the 500 edge, 500.0 stays on it
    assert mc[at[syms[3]]] == 0                                         # negative value is not a market value
    known = [v for v in mc if v]
    assert known == sorted(known, reverse=True) and mc.index(0) >= len(known)   # biggest company first, unknown values last
    # nothing leaks into the row shape older readers use
    assert all(len(r) in (4, 5) for r in rows)


async def test_cold_redis_falls_back_to_postgres(api, ingested):
    await ingested.redis.flushdb()
    r = await api.get("/api/stocks/RELIANCE/ratios")
    assert r.status_code == 200
    assert await ingested.redis.hexists("stock:RELIANCE:consolidated", "ratios")  # refilled


async def test_prices_and_scores_persisted(ingested):
    async with ingested.pool.acquire() as conn:
        days = await conn.fetchval("SELECT count(*) FROM price_daily WHERE symbol = 'RELIANCE'")
        score = await conn.fetchrow("SELECT * FROM scores WHERE symbol = 'RELIANCE'")
        run = await conn.fetchrow("SELECT * FROM ingest_runs ORDER BY id DESC LIMIT 1")
    # price_daily keeps the last PRICE_DAYS days (docs/PRICE-STORAGE.md): exactly the recorded days inside that window are stored
    import datetime as dt
    import json
    import pathlib
    from finlit.store import PRICE_DAYS
    since = dt.date.today() - dt.timedelta(days=PRICE_DAYS)
    recorded = json.loads((pathlib.Path(__file__).parent / "fixtures" / "finedge" / "daily_quotes_reliance.json").read_text())["price"]
    inside = {str(r["quote_date"])[:10] for r in recorded if str(r["quote_date"])[:10] >= since.isoformat()}
    assert score["overall"] is not None and run["status"] in ("ok", "warnings") and run["calls"] >= 21
    async with ingested.pool.acquire() as conn:
        oldest = await conn.fetchval("SELECT min(day) FROM price_daily WHERE symbol = 'RELIANCE'")
    assert abs(days - len(inside)) <= 5 and (oldest is None or oldest >= since)   # a few recorded days are dropped as bad ticks


async def test_refresh_quotes_patches_summary(ingested):
    async with FinEdgeClient(make_settings()) as client:
        cached = await ingested.get_section("RELIANCE", "consolidated", "summary")
        summary = jsonx.loads(cached[0])
        summary["quote"]["price"] = 1.0
        await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": summary})
        assert await worker.refresh_quotes(client, ingested) == 1
    body, _ = await ingested.get_section("RELIANCE", "consolidated", "summary")
    assert jsonx.loads(body)["quote"]["price"] == 1184.0
    async with ingested.pool.acquire() as conn:  # the screener's price-based numbers follow the live quote
        metrics = jsonx.loads(await conn.fetchval("SELECT metrics::text FROM scores WHERE symbol = 'RELIANCE' AND statement = 'consolidated'"))
    assert metrics["price"] == 1184.0


async def test_latency_budget(api, ingested):
    """Server-side time for a warm summary must stay far below the 1 s target."""
    await api.get("/api/stocks/RELIANCE")
    await get_table(ingested)   # the start-up screener build runs in a thread; measure after it, as a visitor does
    samples = []
    for _ in range(200):
        t = time.perf_counter()
        r = await api.get("/api/stocks/RELIANCE")
        samples.append((time.perf_counter() - t) * 1000)
        assert r.status_code == 200
    p95 = statistics.quantiles(samples, n=20)[18]
    print(f"summary p50={statistics.median(samples):.2f} ms p95={p95:.2f} ms")
    assert p95 < 50


async def _client(store, **overrides):
    app = create_app(make_settings(**overrides), store=store)
    return app, httpx.ASGITransport(app=app)


async def test_security_headers(api):
    r = await api.get("/api/stocks/RELIANCE")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'none'" in r.headers["content-security-policy"]
    assert r.headers["strict-transport-security"].startswith("max-age=")
    assert r.headers["x-frame-options"] == "DENY"
    assert "server" not in r.headers
    assert (await api.post("/api/stocks/RELIANCE")).status_code == 405  # read-only API


async def test_rate_limit_returns_429(ingested, monkeypatch):
    # The limiter counts in clock-minute windows (security.RateLimiter). Its clock is held at the middle of the current minute, so the 7 requests
    # never straddle two windows on a slow runner (task #711: main's CI got seven 200s at 08:24 UTC 13 Dec 2026).
    held = (time.time() // 60) * 60 + 30
    monkeypatch.setattr(security, "time", SimpleNamespace(time=lambda: held))
    app, transport = await _client(ingested, rate_limit_per_minute=5)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        codes = [(await c.get("/api/stocks/RELIANCE")).status_code for _ in range(7)]
        assert codes[:5] == [200] * 5 and codes[5:] == [429, 429]
        assert (await c.get("/api/health")).status_code == 200  # health is never limited
        assert (await c.get("/assets/index.js")).status_code != 429  # website files are not counted (one page load fetches dozens)


async def test_health_shows_no_internals_outside_development(ingested):
    app, transport = await _client(ingested, environment="staging", secret_key="x" * 40)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        assert (await c.get("/api/health")).json() == {"ok": True, "version": "unknown"}


async def test_no_hourly_limit_per_client(ingested):
    """Task #916 (the owner, 22 Dec 2026): no hourly limit of any kind on new reports; one visitor's new companies are all queued."""
    app, transport = await _client(ingested)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        for sym in ("TCS", "INFY", "WIPRO", "HDFCBANK"):
            assert (await c.get(f"/api/stocks/{sym}")).status_code == 202


async def test_untrusted_host_rejected(ingested):
    app, transport = await _client(ingested, allowed_hosts=["api.finlitventures.com"])
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=transport, base_url="http://evil.example") as c:
            r = await c.get("/api/stocks/RELIANCE")
            assert r.status_code == 400 and r.headers["x-content-type-options"] == "nosniff"
        async with httpx.AsyncClient(transport=transport, base_url="http://api.finlitventures.com") as c:
            assert (await c.get("/api/stocks/RELIANCE")).status_code == 200


async def test_rejected_data_is_never_published(ingested, monkeypatch):
    from finlit import snapshot as snap
    real_build = snap.build

    def broken_build(bundle, now=None):
        sections = real_build(bundle, now)
        sections["summary"]["dataQuality"]["checks"] = {"status": "rejected", "passed": 0, "total": 1,
                                                        "issues": [{"key": "x", "severity": "critical", "message": "bad"}]}
        sections["summary"]["quote"]["price"] = -1
        return sections

    before, _ = await ingested.get_section("RELIANCE", "consolidated", "summary")
    monkeypatch.setattr(snap, "build", broken_build)
    async with FinEdgeClient(make_settings()) as client:
        result = await worker.ingest_one(client, ingested, "RELIANCE")
    assert result["status"] == "rejected"
    after, _ = await ingested.get_section("RELIANCE", "consolidated", "summary")
    assert after == before  # last good snapshot still served


async def test_ingest_all_works_through_the_universe_in_chunks_and_skips_fresh(store, monkeypatch):
    # The recorded fixtures only cover RELIANCE, so the other companies fail upstream; the run must carry on past them.
    # 22 Dec 2026 (for #899): the unbuilt companies up to prune's kept rank are added after the top set (tests/test_ingest_unbuilt_day_899.py);
    # 24 Dec 2026: one cited company and one Learn gap company are added here too, through the real store, and their places are checked
    monkeypatch.setenv("PRUNE_KEEP", "5")
    monkeypatch.delenv("INGEST_LIMIT", raising=False)

    from finlit.learn import gapset
    picked: dict = {}

    async def one_cited(_store):   # one company a live deep report cites, outside the top set (learn/cited.py)
        return [picked["cited"]]
    monkeypatch.setattr(worker, "_cited", one_cited)
    monkeypatch.setattr(gapset, "named", lambda: [picked["gap"]])   # the Learn gap set: one named company, outside the top set
    order: list = []
    real_many = worker.ingest_many

    async def recording_many(client, store, items, **kw):
        order.extend(sym for sym, _ in items)
        return await real_many(client, store, items, **kw)
    monkeypatch.setattr(worker, "ingest_many", recording_many)
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
        assert "RELIANCE" not in await store.pending_symbols(limit=50)  # fresh snapshots are skipped
        everyone = await store.pending_symbols()
        top = await store.pending_symbols(limit=5)
        picked["cited"], picked["gap"] = [s for s in everyone if s not in top][10:12]
        result = await worker.ingest_all(client, store, limit=5, chunk=2)
        # limit is the size of the whole set kept loaded: RELIANCE (biggest, already fresh) is one of the five, so four of it are attempted; the cited
        # company goes before everything else and the gap company right after it (24 Dec 2026, the coordinator), then the top set
        assert order == [picked["cited"], picked["gap"], *top]
        assert sum(result[k] for k in ("ok", "warnings", "rejected", "failed")) == 6 and result["failed"] == 6  # none aborted the batch
        assert result["tried"] == 6 and result["waiting"] == 0                                 # no time budget given: every pending company is tried
        assert result["learnGap"] == {"queued": 1, "ok": 0, "notHeld": 0, "failed": 1, "notHeldSymbols": []}
        assert len(await store.pending_symbols()) > 5000
        assert await store.pending_symbols(limit=5) == (await store.pending_symbols(limit=5))[:4]   # never more than the cap


async def test_probe_reports_every_endpoint(store):
    async with FinEdgeClient(make_settings()) as client:
        results = await worker.probe(client, "RELIANCE")
    assert len(results) >= 20 and all(state in ("ok", "empty") for _, state, _ in results)


async def test_score_history_and_health(api, ingested):
    h = await api.get("/api/stocks/RELIANCE/score-history")  # task #283 PR C: the retired FinLit IQ's history is not served, even for the showcase company
    assert h.status_code == 410 and h.json()["status"] == "retired"
    assert len(await ingested.score_history("RELIANCE")) == 1   # ... but the IQ job keeps writing it (hidden, for a rollback)
    await worker.ingest_one(FinEdgeClient(make_settings()), ingested, "RELIANCE")  # same day: still one point
    assert len(await ingested.score_history("RELIANCE")) == 1
    health = await ingested.health()
    assert health["universe"] > 5000 and health["loaded"] == 1 and health["scored"] >= 1 and "runs24h" in health
    assert health["prismGap"]["retiredScored"] >= 1 and health["prismGap"]["retiredNoPrism"] <= health["prismGap"]["retiredScored"]     # task #283 PR C


async def test_exchange_announcements_become_feed_items(api, ingested):
    r = await api.get("/api/feed?kind=news&symbol=RELIANCE")
    items = r.json()["items"]
    assert r.status_code == 200 and items and all(i["symbol"] == "RELIANCE" and i["auto"] for i in items)
    await worker.ingest_one(FinEdgeClient(make_settings()), ingested, "RELIANCE")  # loading again must not duplicate anything
    again = (await api.get("/api/feed?kind=news&symbol=RELIANCE")).json()["items"]
    assert len(again) == len(items)
    kinds = {i["kind"] for k in ("news", "result", "document") for i in (await api.get(f"/api/feed?kind={k}&symbol=RELIANCE")).json()["items"]}
    assert kinds <= {"news", "result", "document"}
    assert (await api.get("/api/feed?symbol=DROP%20TABLE")).status_code == 400
    assert (await api.get("/api/feed?kind=other")).status_code == 422


async def test_index_members_load_first_and_prune_keeps_the_top_and_recent(store):
    async with FinEdgeClient(make_settings()) as client:
        await worker.refresh_universe(client, store)
        await worker.ingest_one(client, store, "RELIANCE")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO index_members (index_code, symbol) VALUES ('NIFTY50', 'TCS'), ('NIFTY50', 'INFY') ON CONFLICT DO NOTHING")
    first = await store.pending_symbols(limit=3)
    assert set(first[:2]) == {"INFY", "TCS"}   # NIFTY members first, whatever their alphabetical place
    # RELIANCE is outside a top-1 set (TCS/INFY rank above it) and nobody opened it: pruned. Opening it keeps it.
    await store.note_view("RELIANCE")
    assert (await store.prune(keep_top=1, guard=False))["companies"] == 0
    await store.redis.delete("viewed")
    # (for #899 prune's guard keeps large companies, recent results and deep reports' companies: off here, this test is about rank and views;
    # the guard has its own tests in test_prune_guard_899.py)
    out = await store.prune(keep_top=1, guard=False)
    assert out["companies"] == 1 and await store.get_section("RELIANCE", "consolidated", "summary") is None


def test_live_price_moves_price_based_ratios():
    from finlit.screener.compute import compute
    base = {"summary": {"profile": {}, "quote": {"price": 100.0, "refPrice": 100.0, "marketCapCr": 1000.0}, "returns": []},
            "ratios": {"latest": {"pe": {"value": 20.0}, "pb": {"value": 4.0}, "dividend_yield": {"value": 2.0}}}}
    a = compute(base)
    base["summary"]["quote"].update(price=110.0, marketCapCr=1100.0)
    b = compute(base)
    assert abs(b["pe"] - a["pe"] * 1.1) < 1e-3 and abs(b["pb"] - a["pb"] * 1.1) < 1e-3   # values are stored to 4 decimals
    assert abs(b["dividend_yield"] - a["dividend_yield"] / 1.1) < 1e-3


async def test_failed_core_parts_are_retried_and_a_half_loaded_report_is_never_saved(store):
    """The provider dropping calls under load must not produce a report with a 0 price or switch it to standalone."""
    import httpx
    from finlit.finedge import fixture_transport
    inner, calls = fixture_transport(), {"n": 0}
    def flaky(request):
        if "/quote" in request.url.path or "/company-profile" in request.url.path:
            calls["n"] += 1
            return httpx.Response(503, json={"message": "busy"})
        return inner.handle_request(request)
    client = FinEdgeClient(make_settings(), transport=httpx.MockTransport(flaky))
    client_retries = client.get
    async def quick(path, params=None, timeout=10, retries=3):
        return await client_retries(path, params, timeout, retries=0)
    client.get = quick
    await worker.refresh_universe(FinEdgeClient(make_settings()), store)
    out = await worker.ingest_one(client, store, "RELIANCE")
    assert out["status"] == "failed" and calls["n"] >= 4   # asked again once before giving up
    assert await store.get_section("RELIANCE", "consolidated", "summary") is None
    assert await store.get_section("RELIANCE", "standalone", "summary") is None


async def test_half_loaded_report_is_never_shown_and_is_rebuilt(api, ingested):
    """A report saved while the provider was overloaded (no price) must not reach a visitor: the page is told to wait, the report is queued, and it
    opens normally once rebuilt. A second ask inside the repair window does not queue it again."""
    from finlit import jsonx
    cached = await ingested.get_section("RELIANCE", "consolidated", "summary")
    summary = jsonx.loads(cached[0]); summary["quote"] = {"price": None, "asOf": None}
    await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": summary})
    r = await api.get("/api/stocks/RELIANCE")
    assert r.status_code == 202 and r.json()["status"] == "queued"
    assert await ingested.queue_length() == 1
    async with FinEdgeClient(make_settings()) as client:
        await worker.drain_queue(client, ingested)
    ok = await api.get("/api/stocks/RELIANCE")
    assert ok.status_code == 200 and ok.json()["quote"]["price"] and ok.json()["meta"]["version"] >= 2


def test_retired_symbol_maps_to_its_successor():
    """TATAMOTORS (demerged Oct 2025) resolves to TMPV so old links and saved lists keep working."""
    from finlit.aliases import canonical
    assert canonical("tatamotors") == "TMPV" and canonical("RELIANCE") == "RELIANCE"


async def test_search_quotes_and_logos(ingested):
    """Prices, scores and logos for the search box: scores are locked for Basic visitors (the showcase stays open) and logos are served
    from our own origin, immutable, by hash."""
    import hashlib
    from tests.test_logos import png
    from finlit import logos
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM logos")
        data = png(64, 64)
        sha = hashlib.sha256(data).hexdigest()[:16]
        await conn.execute("INSERT INTO logos (owner_kind, owner_key, domain, status, mime, width, height, sha8, bytes) VALUES "
                           "('stock', 'RELIANCE', 'www.ril.com', 'ok', 'image/png', 64, 64, $1, $2), ('amc', 'sbi', 'www.sbimf.com', 'ok', 'image/png', 64, 64, $1, $2)", sha, data)
        assert await conn.fetchval("SELECT website FROM companies WHERE symbol = 'RELIANCE'") == "www.ril.com"   # kept from the company profile on ingest
    logos._lru.clear()
    for showcase, want in ((["RELIANCE"], "open"), ([], "locked")):
        await ingested.redis.delete("search-quotes:basic", "search-quotes:silver")
        app = create_app(make_settings(showcase_symbols=showcase), store=ingested)
        async with app.router.lifespan_context(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
                r = await api.get("/api/search/quotes")
                assert r.status_code == 200 and r.headers["cache-control"].startswith("private") and "Cookie" in r.headers["vary"]
                body = r.json()
                rows = {x[0]: x for x in body["rows"]}
                rel = rows["RELIANCE"]
                assert body["fields"] == ["symbol", "price", "changePct", "priceDate", "score", "band", "logo", "logoBackup"] and body["level"] == "basic"
                assert rel[1] > 0 and len(rel[3]) == 10 and rel[6] == f"/api/logos/{sha}.png"
                assert rel[4] is None and rel[5] is None and want in ("open", "locked")   # task #283 PR C: the score and band held the retired FinLit IQ; never sent
                assert body["amcLogos"] == {"sbi": f"/api/logos/{sha}.png"}
                assert (await api.get("/api/search/quotes", headers={"If-None-Match": r.headers["etag"]})).status_code == 304
                img = await api.get(rel[6])
                assert img.status_code == 200 and img.content == data and img.headers["content-type"] == "image/png"
                assert "immutable" in img.headers["cache-control"] and img.headers["x-content-type-options"] == "nosniff"
                assert (await api.get(rel[6], headers={"If-None-Match": img.headers["etag"]})).status_code == 304
                assert (await api.get("/api/logos/0000000000000000.png")).status_code == 404
                assert (await api.get("/api/logos/..%2F..%2Fetc%2Fpasswd")).status_code == 404


async def test_refresh_logos_job(ingested, monkeypatch):
    """The nightly job: websites from stored reports, every due site asked once, results kept, a manual logo never overwritten."""
    from tests.test_logos import png
    from finlit import logos
    monkeypatch.setattr(logos, "PAUSE", 0)
    asked = []

    def handler(req):
        asked.append(req.url.host)
        if req.url.path == "/":
            return httpx.Response(200, content=b'<link rel="apple-touch-icon" href="/t.png">')
        if req.url.path == "/t.png":
            return httpx.Response(403 if req.url.host == "www.hdfcfund.com" else 200, content=png(120, 120))
        return httpx.Response(404)

    async def public(host):
        return ["93.184.216.34"]
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM logos")
        await conn.execute("UPDATE companies SET website = NULL")
        await conn.execute("INSERT INTO logos (owner_kind, owner_key, status, note) VALUES ('amc', 'sbi', 'manual', 'set by an admin')")
    res = await logos.refresh(ingested, None, limit=200, transport=httpx.MockTransport(handler), resolver=public)
    assert res["websites"] == 1 and res["ok"] >= 40 and res["blocked"] == 1
    async with ingested.pool.acquire() as conn:
        rows = {(r["owner_kind"], r["owner_key"]): r for r in await conn.fetch("SELECT * FROM logos")}
    assert rows[("stock", "RELIANCE")]["status"] == "ok" and rows[("stock", "RELIANCE")]["width"] == 120
    assert rows[("amc", "hdfc")]["status"] == "blocked" and rows[("amc", "sbi")]["status"] == "manual"
    assert "www.sbimf.com" not in asked                                     # an admin's choice is final
    again = await logos.refresh(ingested, None, limit=200, transport=httpx.MockTransport(handler), resolver=public)
    assert again["tried"] == 0                                              # nothing is due again the next night


async def test_markets_members(ingested):
    """Which companies are in which index: from the stored exchange lists, public, one saved copy."""
    async with ingested.pool.acquire() as conn:
        await conn.execute("DELETE FROM index_members")
        await conn.executemany("INSERT INTO index_members (index_code, symbol) VALUES ($1, $2)", [("NIFTYBANK", "HDFCBANK"), ("NIFTYBANK", "SBIN"), ("NIFTY50", "RELIANCE")])
    await ingested.redis.delete("markets:members")
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            r = await api.get("/api/markets/members")
            assert r.status_code == 200 and "max-age" in r.headers["cache-control"]
            assert r.json()["indices"] == {"NIFTY50": ["RELIANCE"], "NIFTYBANK": ["HDFCBANK", "SBIN"]}
            assert (await api.get("/api/markets/members")).json()["indices"]["NIFTYBANK"] == ["HDFCBANK", "SBIN"]


async def test_client_errors_are_logged_short_and_validated(ingested, caplog):
    """The website reports the errors its visitors hit; the server keeps one short log line each and refuses oversized or malformed reports."""
    import logging
    app = create_app(make_settings(), store=ingested)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as api:
            with caplog.at_level(logging.WARNING, logger="finlit.client"):
                r = await api.post("/api/client-errors", json={"message": "Failed to fetch dynamically imported module", "stack": "a\nb\nc", "path": "/graphs?token=secret", "kind": "chunk", "build": "index-abc.js"})
                assert r.status_code == 204
            line = " ".join(rec.getMessage() for rec in caplog.records if rec.name == "finlit.client")
            assert "chunk" in line and "/graphs" in line and "dynamically imported module" in line and "token=secret" not in line and "\n" not in line
            assert (await api.post("/api/client-errors", json={"message": "x" * 301})).status_code == 422
            assert (await api.post("/api/client-errors", json={"nope": 1})).status_code == 422
