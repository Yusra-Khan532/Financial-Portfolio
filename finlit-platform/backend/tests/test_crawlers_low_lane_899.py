"""#899 (22 Dec 2026, the coordinator's second PR): a crawler's request never builds a report on the visitor lane.

The drain log showed a crawler walking obscure companies one after another; each ask queued a build on the visitor lane and raised the reader
flag (ingest:reader:waiting), which every bulk job and the FinEdge capture give way to, so the capture made no call for a day. Now every request
that crawlers.py names as a bot (the named ones and "other bots"), except the MCP connector's (a member's or an administrator's tool call), queues
its build on the low pre-warm queue (taken only when no visitor waits), never raises the reader flag, still gets its answer at once, and the
builds each bot class queued are counted in the same day hash (field "<bot>|build").
"""
import asyncio
import time

import httpx
import pytest

from finlit import botlane, crawlers, jsonx
from finlit.api import create_app
from finlit.crawlers import CrawlerCount
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

GOOGLEBOT = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
SEMRUSH = "Mozilla/5.0 (compatible; SemrushBot/7~bl; +http://www.semrush.com/bot.html)"      # an unnamed one: "other bots"
CLAUDE_USER = "Mozilla/5.0 (compatible; Claude-User/1.0; +https://www.anthropic.com)"
PERSON = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"


async def _app(store, **overrides):
    app = create_app(make_settings(**overrides), store=store)
    return app, httpx.ASGITransport(app=app)


async def _clear(store):
    for pattern in (crawlers.KEY + "*", "pending:*", "bot:*", "refresh:*", "repair:*", "complete:*"):
        async for k in store.redis.scan_iter(pattern):
            await store.redis.delete(k)
    await store.redis.delete(store.READER_FLAG, store.QUEUE_FLAG, store.LOW_QUEUE, store.LOW_FLAG)


@pytest.fixture
async def leaves_no_flags(store):  # noqa: F811
    """Each test here raises the reader flag or fills the queues on purpose; nothing is left for the next test file (the bulk jobs step aside
    while the reader flag is up, test_price_sections_394 among them)."""
    yield
    await _clear(store)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ingest_queue")


async def _counts(store):
    raw = await store.redis.hgetall(crawlers.day_key())
    return {k.decode(): int(v) for k, v in raw.items()}


async def _low(store):
    return [m.decode() for m in await store.redis.zrange(store.LOW_QUEUE, 0, -1)]


@pytest.mark.parametrize("ua,bot", [(GOOGLEBOT, "Googlebot"), (SEMRUSH, "other bots")])
async def test_a_crawler_asking_for_an_unbuilt_report_queues_it_low_and_never_raises_the_reader_flag(ingested, ua, bot, leaves_no_flags):  # noqa: F811
    await _clear(ingested)
    app, tr = await _app(ingested, ondemand_wait_seconds=30.0)          # a visitor would wait up to 30 s for the key numbers; a crawler does not
    async with app.router.lifespan_context(app), httpx.AsyncClient(transport=tr, base_url="http://test", headers={"user-agent": ua}) as http:
        t0 = time.perf_counter()
        r = await http.get("/api/stocks/TCS")
        took = time.perf_counter() - t0
        again = await http.get("/api/stocks/TCS")                        # asked again: still one queued build, counted once
    assert r.status_code == 202 and r.json()["status"] == "queued" and again.status_code == 202
    assert took < 10.0, took                                            # answered at once, not after the visitor's wait
    assert await ingested.queue_length() == 0                           # nothing on the visitor lane ...
    assert await _low(ingested) == ["TCS|consolidated"]                 # ... it waits on the pre-warm queue
    assert not await ingested.redis.exists(ingested.READER_FLAG)        # the bulk jobs and the capture are not told to step aside
    assert not await ingested.redis.exists(ingested.QUEUE_FLAG)
    assert not await ingested.redis.exists("pending:TCS:consolidated")  # a visitor who comes next is not left waiting on the crawler's build
    counts = await _counts(ingested)
    assert counts[f"{bot}|build"] == 1 and counts[bot] == 2 and counts[f"{bot}|api"] == 2


async def test_a_visitor_after_a_crawler_still_gets_the_visitor_lane(ingested, leaves_no_flags):  # noqa: F811
    await _clear(ingested)
    app, tr = await _app(ingested, ondemand_wait_seconds=0.0)
    async with app.router.lifespan_context(app), \
            httpx.AsyncClient(transport=tr, base_url="http://test", headers={"user-agent": GOOGLEBOT}) as bot, \
            httpx.AsyncClient(transport=tr, base_url="http://test", headers={"user-agent": PERSON}) as person:
        assert (await bot.get("/api/stocks/TCS")).status_code == 202
        assert (await person.get("/api/stocks/TCS")).status_code == 202
    assert await ingested.queue_length() == 1                           # the person's ask is on the visitor lane
    assert await ingested.redis.exists(ingested.READER_FLAG)            # and the bulk jobs give way to it, as before
    assert "|build" not in "".join(k for k in await _counts(ingested) if not k.startswith("Googlebot"))


async def test_a_crawler_opening_an_old_report_refreshes_it_low_and_does_not_block_a_visitors_refresh(ingested, leaves_no_flags):  # noqa: F811
    await _clear(ingested)
    cached = await ingested.get_section("RELIANCE", "consolidated", "summary")
    summary = jsonx.loads(cached[0])
    summary["meta"]["generatedAt"] = "2026-01-01T00:00:00+00:00"       # a day and more old: opening it queues a refresh
    summary["meta"].pop("partial", None)
    await ingested.save_snapshot("RELIANCE", "consolidated", {"summary": summary})
    app, tr = await _app(ingested, ondemand_wait_seconds=0.0)
    async with app.router.lifespan_context(app), \
            httpx.AsyncClient(transport=tr, base_url="http://test", headers={"user-agent": GOOGLEBOT}) as bot, \
            httpx.AsyncClient(transport=tr, base_url="http://test", headers={"user-agent": PERSON}) as person:
        assert (await bot.get("/api/stocks/RELIANCE")).status_code == 200          # the crawler reads the stored report
        assert await ingested.queue_length() == 0 and await _low(ingested) == ["RELIANCE|consolidated"]
        assert not await ingested.redis.exists(ingested.READER_FLAG)
        assert (await person.get("/api/stocks/RELIANCE")).status_code == 200       # the person too, and their refresh is not held back
    assert ("RELIANCE", "consolidated") in await ingested.claim(5)
    assert (await _counts(ingested))["Googlebot|build"] == 1


async def test_the_store_puts_a_crawlers_build_on_the_low_queue_and_counts_it_once(store, leaves_no_flags):  # noqa: F811
    await _clear(store)
    token = botlane.BOT.set("PerplexityBot")
    try:
        await store.enqueue("INFY", "consolidated")
        await store.enqueue("INFY", "consolidated")                     # already waiting: not counted again
    finally:
        botlane.BOT.reset(token)
    assert await store.queue_length() == 0 and await _low(store) == ["INFY|consolidated"]
    assert not await store.redis.exists(store.READER_FLAG) and not await store.redis.exists(store.QUEUE_FLAG)
    assert (await _counts(store)) == {"PerplexityBot|build": 1}
    await store.enqueue("INFY", "consolidated")                          # outside a crawler's request: the visitor lane, as before
    assert await store.queue_length() == 1 and await store.redis.exists(store.READER_FLAG)


async def test_a_crawlers_refresh_goes_to_the_low_queue_not_the_refresh_lane(store, leaves_no_flags):  # noqa: F811
    """22 Dec 2026, after #2133 (#916) added the refresh lane (Store.enqueue_refresh): a refresh a crawler's request sets off goes to the low
    pre-warm queue as its first builds do, so a crawler never takes a place members' refreshes use; outside a crawler's request, the refresh lane."""
    await _clear(store)
    token = botlane.BOT.set("GPTBot")
    try:
        assert await store.enqueue_refresh("TCS", "consolidated") is True
        assert await store.enqueue_refresh("TCS", "consolidated") is False                # already waiting: not counted again
    finally:
        botlane.BOT.reset(token)
    assert await store.queue_length() == 0 and await _low(store) == ["TCS|consolidated"]
    assert not await store.redis.exists(store.READER_FLAG) and not await store.redis.exists(store.QUEUE_FLAG)
    assert (await _counts(store)) == {"GPTBot|build": 1}
    assert await store.enqueue_refresh("TCS", "consolidated") is True                     # a visitor's request: the refresh lane, as #916 built it
    assert await store.queue_length() == 1 and not await store.redis.exists(store.READER_FLAG)


async def test_the_lane_is_set_per_request_and_the_mcp_connector_stays_on_the_visitor_lane():
    seen = []

    async def inner(scope, receive, send):
        seen.append((scope["path"], botlane.current()))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b""})

    mw = CrawlerCount(inner)

    async def ask(path, ua):
        sent = []

        async def receive():
            return {"type": "http.request", "body": b""}

        async def send(m):
            sent.append(m)
        await mw({"type": "http", "path": path, "headers": [(b"user-agent", ua.encode())]}, receive, send)
    await ask("/api/stocks/TCS", GOOGLEBOT)
    await ask("/stocks/TCS", SEMRUSH)
    await ask("/mcp", CLAUDE_USER)                                     # Claude-User through the connector: a member's tool call
    await ask("/mcp", SEMRUSH)                                         # any bot on /mcp ("other bots|mcp") likewise
    await ask("/api/stocks/TCS", "finlit-mcp")                         # the connector's own calls to the site's routes (mcp/gateway.py)
    await ask("/api/stocks/TCS", PERSON)
    assert seen == [("/api/stocks/TCS", "Googlebot"), ("/stocks/TCS", "other bots"), ("/mcp", None), ("/mcp", None),
                    ("/api/stocks/TCS", None), ("/api/stocks/TCS", None)]
    assert botlane.current() is None                                   # nothing leaks out of a request


async def test_a_build_count_fault_never_changes_the_answer_or_the_lane(store, monkeypatch, leaves_no_flags):  # noqa: F811
    await _clear(store)

    async def broken(*a, **k):
        raise ConnectionError("redis is down")
    monkeypatch.setattr(botlane, "count_build", broken)
    token = botlane.BOT.set("Googlebot")
    try:
        await store.enqueue("WIPRO", "consolidated")
    finally:
        botlane.BOT.reset(token)
    assert await store.queue_length() == 0 and await _low(store) == ["WIPRO|consolidated"]


def test_the_console_reads_build_counts_apart_from_the_kinds_of_address():
    row = crawlers.shape({b"Googlebot": b"5", b"Googlebot|api": b"5", b"Googlebot|2xx": b"5", b"Googlebot|build": b"3"})["Googlebot"]
    assert row == {"total": 5, "kinds": {"api": 5}, "status": {"2xx": 5}, "builds": 3}
    assert crawlers.day_key is botlane.day_key and crawlers.KEY == botlane.KEY       # one hash a day, the same one


async def test_the_low_queue_is_still_taken_only_when_no_visitor_waits(store, leaves_no_flags):  # noqa: F811
    """Unchanged by this PR, checked here because it is what makes the crawler's lane safe: drain-queue takes the pre-warm queue only when idle."""
    from finlit import worker
    await _clear(store)
    order = []

    async def fake_serve(client, st, sym, statement, extras, background):
        order.append(("visitor", sym))
        return {"symbol": sym, "status": "ok"}

    async def fake_ingest(client, st, sym, statement="consolidated", slim=False, low=False):
        order.append(("low", sym))
        return {"symbol": sym, "status": "ok"}
    token = botlane.BOT.set("Googlebot")
    try:
        await store.enqueue("TCS", "consolidated")
    finally:
        botlane.BOT.reset(token)
    await store.enqueue("INFY", "consolidated")
    orig_serve, orig_ingest = worker.serve_one, worker.ingest_one
    worker.serve_one, worker.ingest_one = fake_serve, fake_ingest
    try:
        await asyncio.wait_for(worker.drain_queue(None, store, loop=False, idle_seconds=0.01, lanes=1), 60)
    finally:
        worker.serve_one, worker.ingest_one = orig_serve, orig_ingest
    assert order == [("visitor", "INFY"), ("low", "TCS")]
