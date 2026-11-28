"""Task #469 (v1.1 amendments), against Postgres: the nightly job stores every item's status, content source, content length, parser version and
event facts; a bare subject line is Not scored and is read again only when content arrives; the database refuses a score with no content (gate
integrity); the routine list is the team's table (migration 153); the job reports coverage, gate integrity and the 15-company re-measure; and
/api/feed/sentiment gives Section 11 document blocks and an aggregate over Scored items only. Needs TEST_DATABASE_URL and TEST_REDIS_URL."""
import json
from datetime import date, timedelta

import asyncpg
import httpx
import pytest

from finlit import sentiment as S
from finlit.api import create_app
from tests.test_integration import make_settings, store  # noqa: F401  (the fixture)

pytestmark = pytest.mark.integration
TODAY = date.today()
NSE = "https://nsearchives.nseindia.com/corporate/"
LEAD = ("L&T Wins (Significant*) Order for Battery Energy Storage System in Gujarat. Two L&T verticals have jointly won an order worth Rs 1,500 crore "
        "to develop a 300 MW / 900 MWh Battery Energy Storage System at Khavda in Gujarat.")


class FakeModel:
    version = "fake-1"

    def __init__(self):
        self.seen = []

    def score(self, texts):
        self.seen.extend(texts)
        return [None if not t.strip() else S.Score(0.8, 0.85, 0.1, 0.05) if "won an order" in t else S.Score(0.0, 0.01, 0.98, 0.01) for t in texts]


async def clean(conn):
    await conn.execute("DELETE FROM feed_sentiment")
    await conn.execute("DELETE FROM filing_reads")
    await conn.execute("DELETE FROM feed_items")


async def item(conn, kind, category, title, link, days=1, lead=None, lead_src=None, symbol="LT"):
    return await conn.fetchval(
        "INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, lead, lead_src) "
        "VALUES ($1, $2, $3, $3, 'Exchange filing', $4, $5, $6, true, md5(random()::text), $7, $8) RETURNING id",
        kind, title, symbol, link, TODAY - timedelta(days=days), category, lead, lead_src)


async def test_the_job_gates_stores_the_v11_fields_and_measures_itself(store, monkeypatch):  # noqa: F811
    m = FakeModel()
    monkeypatch.setattr(S, "model", lambda: m)
    async with store.pool.acquire() as conn:
        await clean(conn)
        bare = await item(conn, "news", "Bagging/Receiving of orders/contracts",
                          "Larsen & Toubro Limited has informed the Exchange about Bagging/Receiving of orders/contracts", NSE + "a.pdf", 1)
        read = await item(conn, "news", "Bagging/Receiving of orders/contracts",
                          "Larsen & Toubro Limited has informed the Exchange about Bagging/Receiving of orders/contracts", NSE + "b.pdf", 2, LEAD, "pdf")
        desc = await item(conn, "news", "General Updates", "General Updates: Updates on the Business Transfer Agreement with Vyoma.AI Limited (Vyoma), "
                          "Wholly owned Subsidiary of the Company and Share Purchase Agreemen", NSE + "c.pdf", 3)
        esop = await item(conn, "news", "Allotment of Securities", "allotment of 44116 securities pursuant to ESOP/ESPS", NSE + "d.pdf", 4)
    res = await S.score_pending(store, limit=100, max_minutes=1)
    assert res["scored"] == 4 and res["routine"] == 1 and res["empty"] == 1 and res["notScored"] == {"no content": 1} and res["parser"] == S.PARSER_VERSION
    assert res["routineList"]["source"] == "table" and res["routineList"]["categories"] == 7
    assert res["coverage"]["scored"] == {"n": 2, "bySource": {"description": 1, "pdf": 1}}
    assert res["coverage"]["not_scored"] == {"n": 1, "bySource": {"none": 1}} and res["coverage"]["routine"]["n"] == 1
    assert res["gateIntegrity"] == 0
    assert res["remeasure15"]["filings"] == 4 and res["remeasure15"]["scored"] == 2 and res["remeasure15"]["atZero"] == 1
    assert not any("Bagging/Receiving of orders/contracts" == t for t in m.seen)                 # the bare subject never reached the model
    async with store.pool.acquire() as conn:
        rows = {r["feed_id"]: dict(r) for r in await conn.fetch(
            "SELECT feed_id, score, state, content_source, content_chars, parser_version, model, facts FROM feed_sentiment")}
    assert rows[bare]["state"] == "empty" and rows[bare]["score"] is None and rows[bare]["content_source"] == "none" and rows[bare]["content_chars"] == 0
    r = rows[read]
    assert r["state"] == "read" and r["score"] == pytest.approx(0.8) and r["content_source"] == "pdf" and r["content_chars"] == len(LEAD)
    assert r["model"] == f"fake-1+{S.TEXT_RULES}" and r["parser_version"] == S.PARSER_VERSION
    facts = json.loads(r["facts"]) if isinstance(r["facts"], str) else r["facts"]
    assert facts["order_value_cr"] == 1500.0 and facts["order_class"] == "significant"
    assert rows[desc]["content_source"] == "description" and rows[desc]["state"] == "read"
    assert rows[esop]["state"] == "routine" and rows[esop]["score"] is None
    again = await S.score_pending(store, limit=100, max_minutes=1)
    assert again["scored"] == 0                                    # Not scored items are not retried every night ...
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE feed_items SET lead = $2, lead_src = 'pdf' WHERE id = $1", bare, LEAD)
    third = await S.score_pending(store, limit=100, max_minutes=1)
    assert third["scored"] == 1                                    # ... only when new content arrives
    async with store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT state FROM feed_sentiment WHERE feed_id = $1", bare) == "read"


async def test_the_database_refuses_a_score_without_content(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        fid = await item(conn, "news", "Credit Rating", "X has informed the Exchange about Credit Rating", NSE + "r.pdf")
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state, content_source) "
                               "VALUES ($1, 0.0, 0, 1, 0, 'm', 'read', 'none')", fid)
        with pytest.raises(asyncpg.CheckViolationError):
            await conn.execute("INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state, content_source) "
                               "VALUES ($1, 0.0, 0, 1, 0, 'm', 'empty', 'pdf')", fid)


async def test_the_routine_list_is_the_teams_table(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        names = {r["name"]: dict(r) for r in await conn.fetch("SELECT name, active, owner, example FROM sentiment_routine")}
    assert {"esop", "trading window", "meet schedule", "reg 74(5) certificate", "compliance certificate"} <= set(names)
    assert names["esop"]["example"] == "allotment of 44116 securities pursuant to ESOP/ESPS" and all(v["active"] for v in names.values())
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE sentiment_routine SET active = false WHERE name = 'trading window'")   # the team moves a category out of Routine
        res = await S.load_routine(store)
        assert res["source"] == "table" and res["categories"] == len(names) - 1
        assert S.routine_reason("news", "Trading Window", "Closure of trading window") is None
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE sentiment_routine SET reviewed_on = current_date - 40")
        assert (await S.load_routine(store)).get("reviewDue") is True                                   # the monthly review is due
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE sentiment_routine SET active = true, reviewed_on = current_date")
        await S.load_routine(store)
    assert S.routine_reason("news", "Trading Window", "Closure of trading window") == "trading window"


async def test_the_company_api_gives_document_blocks_and_an_aggregate_over_scored_items(store):  # noqa: F811
    async with store.pool.acquire() as conn:
        await clean(conn)
        a = await item(conn, "news", "Bagging/Receiving of orders/contracts", "Order", NSE + "1.pdf", 1)
        b = await item(conn, "news", "Credit Rating", "Rating", NSE + "2.pdf", 2)
        c = await item(conn, "news", "ESOP", "Allotment", NSE + "3.pdf", 3)
        d = await item(conn, "news", "Updates", "Updates", NSE + "4.pdf", 4)
        await conn.execute(
            "INSERT INTO feed_sentiment (feed_id, score, pos, neu, neg, model, state, content_source) VALUES "
            "($1, 0.5, 0.6, 0.3, 0.1, 'm', 'read', 'pdf'), ($2, 0.14, 0.3, 0.54, 0.16, 'm', 'read', 'description'), "
            "($3, NULL, NULL, NULL, NULL, 'm', 'routine', 'description'), ($4, NULL, NULL, NULL, NULL, 'm', 'empty', 'none')", a, b, c, d)
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as cl:
            body = (await cl.get("/api/feed/sentiment?symbol=LT")).json()
            empty = (await cl.get("/api/feed/sentiment?symbol=NOSUCH")).json()
    by = {i["link"]: i for i in body["items"]}
    assert by[NSE + "1.pdf"]["status"] == "scored" and by[NSE + "1.pdf"]["content_source"] == "pdf" and by[NSE + "1.pdf"]["label"] == "positive"
    assert by[NSE + "3.pdf"]["status"] == "routine" and by[NSE + "3.pdf"]["band"] == "routine" and by[NSE + "3.pdf"]["probs"] is None
    assert by[NSE + "4.pdf"]["status"] == "not_scored" and by[NSE + "4.pdf"]["score"] is None and by[NSE + "4.pdf"]["band"] is None
    assert body["aggregate"] == {"score": 0.32, "band": "positive", "n_scored": 2, "n_total": 4, "n_routine": 1, "n_not_scored": 1}
    assert empty["aggregate"]["score"] is None and empty["aggregate"]["n_scored"] == 0                  # blank when none was read
