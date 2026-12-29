"""Task #916 (owner, 22 Dec 2026): "Many reports are being prepared right now" on TALBROAUTO and other companies, at the first request.

The causes, each pinned here:
1. the busy cap counted every queued row, and most were background refreshes of reports already stored (a day old, behind a filing, a chart from a
   screener), so a visitor's first build was refused: refreshes now have their own lane and the cap counts only the companies visitors wait for;
2. the worker takes the newest row first, so refreshes queued after a visitor's company went ahead of it: refresh rows sort behind every visitor row;
3. the waiting page's own retries each spent the visitor's 30 new companies an hour, so one busy company locked the visitor out of every unstored
   company: the per-visitor hourly limit is removed (the owner, 22 Dec 2026: no hourly limit of any kind);
4. every refresh raised the flag that makes the bulk jobs step aside although nobody waited: only a waiting visitor raises it now;
5. nobody could see the queue fill: /api/jobs/status shows it (reportQueue).
"""
import httpx
from finlit import jsonx, worker
from finlit.api import create_app
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)


async def _app(store, **overrides):
    app = create_app(make_settings(**overrides), store=store)
    return app, httpx.ASGITransport(app=app)


async def _clear(store):
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ingest_queue")


async def test_refreshes_wait_behind_every_visitor_and_keep_their_own_order(store):  # noqa: F811
    assert await store.enqueue_refresh("ITC", "consolidated")
    await store.enqueue("TALBROAUTO", "consolidated")                  # a visitor waits for this one
    assert await store.enqueue_refresh("SBIN", "consolidated")         # queued after the visitor's company ...
    assert await store.claim(1) == [("TALBROAUTO", "consolidated")]    # ... and still served after it
    assert await store.claim(1) == [("SBIN", "consolidated")]          # refreshes newest first among themselves
    assert await store.claim(1) == [("ITC", "consolidated")]
    assert await store.claim(5) == []


async def test_the_busy_cap_counts_only_companies_visitors_wait_for(store):  # noqa: F811
    for sym in ("ITC", "SBIN", "LT", "WIPRO"):
        await store.enqueue_refresh(sym, "consolidated")
    await store.enqueue("TALBROAUTO", "consolidated")
    assert await store.queue_length() == 5 and await store.visitor_queue_length() == 1
    counts = await store.queue_counts()
    assert counts["visitors"] == 1 and counts["refreshes"] == 4 and 0 <= counts["oldestVisitorSeconds"] < 60 and counts["refreshMax"] == store.REFRESH_MAX


async def test_a_visitor_asking_for_a_queued_refresh_moves_it_to_the_front(store):  # noqa: F811
    await store.enqueue_refresh("ITC", "consolidated")
    await store.enqueue("SUPRAJIT", "consolidated")
    await store.enqueue("ITC", "consolidated")                        # a visitor now waits for ITC too
    assert await store.visitor_queue_length() == 2
    assert await store.claim(1) == [("ITC", "consolidated")]


async def test_a_refresh_never_moves_a_visitors_company_back(store):  # noqa: F811
    await store.enqueue("JAMNAAUTO", "consolidated")
    assert not await store.enqueue_refresh("JAMNAAUTO", "consolidated")   # already queued: left where the visitor put it
    assert await store.visitor_queue_length() == 1


async def test_refreshes_are_capped_on_their_own_and_never_raise_the_visitor_flag(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(type(store), "REFRESH_MAX", 2)
    assert await store.enqueue_refresh("ITC", "consolidated") and await store.enqueue_refresh("SBIN", "consolidated")
    assert not await store.enqueue_refresh("LT", "consolidated")         # the refresh lane is full: skipped (asked again at the next open after an hour)
    assert await store.queue_length() == 2
    assert not await store.redis.exists(store.READER_FLAG)                # nobody waits: the bulk jobs are not asked to step aside
    assert await store.redis.exists(store.QUEUE_FLAG)                     # the worker is still woken


async def test_refreshes_filling_the_queue_no_longer_refuse_a_visitors_first_build(ingested):  # noqa: F811
    """The live fault: the cap (QUEUE_MAX_PENDING) reached by refreshes, every unstored company answered 429 busy."""
    app, tr = await _app(ingested, queue_max_pending=2, ondemand_wait_seconds=0.0)
    for sym in ("ITC", "SBIN", "LT", "WIPRO"):
        await ingested.enqueue_refresh(sym, "consolidated")
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=tr, base_url="http://test") as http:
        r = await http.get("/api/stocks/TCS")
        assert r.status_code == 202 and r.json()["status"] == "queued"     # before: 429 busy
    assert await ingested.claim(1) == [("TCS", "consolidated")]           # and it is built first
    await _clear(ingested)


async def test_a_busy_queue_answers_busy_and_opens_once_there_is_room(ingested):  # noqa: F811
    """The waiting page asks again by itself; while the queue is full each ask is told busy (not queued, nothing marked), and the first ask after
    there is room starts the build."""
    app, tr = await _app(ingested, queue_max_pending=1, ondemand_wait_seconds=0.0)
    await ingested.enqueue("WIPRO", "consolidated")                       # another visitor's company fills the (tiny) cap
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=tr, base_url="http://test") as http:
        for _ in range(6):                                                # the page's retries while the queue is full
            r = await http.get("/api/stocks/TCS")
            assert r.status_code == 429 and r.json()["status"] == "busy" and r.json()["retryAfter"] == 15
            assert "asks again by itself" in r.json()["detail"]
        assert not await ingested.redis.exists("pending:TCS:consolidated")   # not queued, and not marked as being prepared
        await _clear(ingested)                                            # room again
        assert (await http.get("/api/stocks/TCS")).status_code == 202
    await _clear(ingested)


async def test_there_is_no_hourly_limit_on_new_reports(ingested):  # noqa: F811
    """The owner, 22 Dec 2026: "There is not that any kind of limit of hourly". One visitor opening 40 companies with no report yet gets every one
    queued (the old per-visitor allowance was 30 an hour, and the waiting page's retries used it up)."""
    async with ingested.pool.acquire() as conn:
        syms = [r["symbol"] for r in await conn.fetch(
            "SELECT symbol FROM companies c WHERE NOT EXISTS (SELECT 1 FROM snapshots s WHERE s.symbol = c.symbol) ORDER BY symbol LIMIT 40")]
    assert len(syms) == 40
    app, tr = await _app(ingested, ondemand_wait_seconds=0.0)
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=tr, base_url="http://test") as http:
        for sym in syms:
            r = await http.get(f"/api/stocks/{sym}")
            assert r.status_code == 202 and r.json()["status"] == "queued", (sym, r.text)
    assert await ingested.visitor_queue_length() == 40
    await _clear(ingested)


async def test_opening_a_day_old_report_queues_a_background_refresh_not_a_visitor_build(ingested):  # noqa: F811
    app, tr = await _app(ingested)
    hit = await ingested.get_section("RELIANCE", "consolidated", "summary")
    summary = jsonx.loads(hit[0]); summary["meta"]["generatedAt"] = "2026-01-01T00:00:00+00:00"
    await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": summary})
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=tr, base_url="http://test") as http:
        assert (await http.get("/api/stocks/RELIANCE")).status_code == 200     # served at once as stored
    assert await ingested.queue_length() == 1 and await ingested.visitor_queue_length() == 0   # queued in the refresh lane
    assert not await ingested.redis.exists(ingested.READER_FLAG)
    await _clear(ingested)


async def test_the_worker_raises_the_visitor_flag_only_for_a_company_a_visitor_waits_for(store):  # noqa: F811
    await store.redis.set("pending:TALBROAUTO:consolidated", 1, ex=60)
    items = [("TALBROAUTO", "consolidated"), ("ITC", "consolidated")]
    assert await worker._visitor_waits(store, items) == [("TALBROAUTO", "consolidated")]


async def test_jobs_status_shows_the_report_queue(store):  # noqa: F811
    from finlit.jobs import status
    await store.enqueue("TALBROAUTO", "consolidated")
    await store.enqueue_refresh("ITC", "consolidated")
    out = await status.build(store, store.redis, env={"QUEUE_MAX_PENDING": "500"})
    rq = out["reportQueue"]
    assert rq["visitors"] == 1 and rq["refreshes"] == 1 and rq["cap"] == 500 and "busy" in rq["note"]
