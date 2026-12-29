"""One company in the feed's filters is `symbol = $n`, not `symbol = ANY($n::text[])` (26 Dec 2026, OWN-AI's finding, measured by MEM).

asyncpg prepares each SQL text, and after five runs on a connection Postgres may keep a generic plan. With `= ANY` over an array it cannot see, that
plan walked feed_kind_newest_idx newest first for every company and filtered: on 300,000 seeded rows a small company's list took about 150 ms against
about 1 ms with its own plan. With a single value the generic plan keeps feed_symbol_idx (symbol, item_date DESC). The rows and their order are the
same; a watchlist (several companies) keeps ANY."""
import json
from datetime import date, timedelta
from types import SimpleNamespace

import pytest

from finlit.auth.routes import _feed_body, _feed_filters, feed_list_sql


def test_one_company_is_a_single_value():
    where, args = _feed_filters("news", "abc", "", False, "", "")
    assert where == ["kind = ANY($1::text[])", "symbol = $2"] and args == [["news"], "ABC"]


def test_one_company_named_twice_is_still_one():
    where, args = _feed_filters("news,result", " ABC, abc ,ABC", "", False, "", "")
    assert "symbol = $2" in where and args[1] == "ABC"


def test_several_companies_keep_the_array_in_the_order_given():
    where, args = _feed_filters("news", "abc,XYZ,abc", "", False, "", "")
    assert "symbol = ANY($2::text[])" in where and args[1] == ["ABC", "XYZ"]


def test_the_single_value_keeps_its_place_among_the_other_filters():
    where, args = _feed_filters("news,result", "ABC", "order", True, "orders", "Updates")
    assert where[2] == "symbol = $3" and args[2] == "ABC"              # after kinds ($1) and filings-only ($2)
    assert where[3].startswith("(lower(title) LIKE $4") and where[4] == "topic = ANY($5::text[])" and where[5] == "category = $6"
    assert len(args) == 6
    sql = feed_list_sql(["news", "result"], where, len(args) + 1, upcoming=False)
    assert "symbol = $3" in sql and "ANY($3" not in sql


def test_no_company_adds_no_symbol_filter():
    where, args = _feed_filters("news", "", "", False, "", "")
    assert where == ["kind = ANY($1::text[])"] and args == [["news"]]


# ------------------------------------------------------------------------------------------------------------------------- against Postgres
from tests.test_integration import make_settings, store  # noqa: E402,F401  (the fixture)

NONE_SUCH = "ZZNOSUCHCO"   # a valid name no row has: "X,ZZNOSUCHCO" takes the ANY form and must give exactly X's rows


async def _body(store, **kw):  # noqa: F811
    req = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(store=store)))
    p = dict(kind="news", symbol="", q="", upcoming=False, manual=False, limit=60, before=None, before_id=None, filed=False, topic="",
             category="", from_date=None, to_date=None)
    p.update(kw)
    return [i["id"] for i in json.loads(await _feed_body(req, **p))["items"]]


@pytest.mark.integration
async def test_one_company_gives_the_same_rows_in_the_same_order_as_the_array_form(store):  # noqa: F811
    today = date.today()
    async with store.pool.acquire() as conn:
        rows = []
        for n in range(240):
            sym = ("OCP1", "OCP2", "OCP3")[n % 3]
            kind = ("news", "result", "document")[n % 3 if n % 7 else 0]
            topic = ("orders", "deals", None, "results")[n % 4]
            cat = ("Updates", "General Updates")[n % 2]
            title = ("Order win" if n % 5 == 0 else "Board meeting") + f" {n}"
            rows.append((kind, title, sym, "OCP Co", "Exchange filing", f"https://t/{n}", today - timedelta(days=n % 40 - 5), cat, True,
                         f"ocp:{n}", topic))
        await conn.executemany("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe, topic) "
                               "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11)", rows)
        anchor = await conn.fetchrow("SELECT item_date, id FROM feed_items WHERE symbol = 'OCP2' ORDER BY item_date DESC, id DESC OFFSET 10 LIMIT 1")
    cases = [dict(), dict(kind="news,result,document"), dict(kind="news,result", filed=True), dict(topic="orders"), dict(topic="orders,deals"),
             dict(category="Updates"), dict(q="order"), dict(limit=7), dict(before=anchor["item_date"]),
             dict(before=anchor["item_date"], before_id=anchor["id"]), dict(from_date=today - timedelta(days=20), to_date=today, limit=500),
             dict(upcoming=True), dict(kind="news,result,document", topic="orders", q="order", limit=5)]
    for case in cases:
        one = await _body(store, symbol="OCP2", **case)
        arr = await _body(store, symbol=f"OCP2,{NONE_SUCH}", **case)
        assert one == arr, case
    assert await _body(store, symbol="OCP2", kind="news,result,document")       # the comparison is not of two empty lists


@pytest.mark.integration
async def test_the_generic_plan_for_one_company_reads_that_companys_index(store):  # noqa: F811
    """The plan, not a timing: under force_generic_plan (what Postgres keeps after five runs) the one-company list reads feed_symbol_idx."""
    today = date.today()
    async with store.pool.acquire() as conn:
        await conn.executemany("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                               "VALUES ('news', 't', $1, 'c', 'Exchange filing', 'l', $2, 'Updates', true, $3)",
                               [(f"GP{n % 400}", today - timedelta(days=n % 700), f"gp:{n}") for n in range(20000)])
        await conn.execute("ANALYZE feed_items")
        where, args = _feed_filters("news", "GP7", "", False, "", "")
        args.append(60)
        sql = feed_list_sql(["news"], where, len(args), upcoming=False)
        async with conn.transaction():
            await conn.execute("SET LOCAL plan_cache_mode = force_generic_plan")
            await conn.execute(f"PREPARE gp_one AS {sql}")
            plan = "\n".join(r[0] for r in await conn.fetch("EXPLAIN EXECUTE gp_one('{news}', 'GP7', 60)"))
            await conn.execute("DEALLOCATE gp_one")
    assert "feed_symbol_idx" in plan, plan
    assert "feed_kind_newest_idx" not in plan, plan
