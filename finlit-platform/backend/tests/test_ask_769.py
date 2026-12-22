"""Task #769 (FinLit AI plan D1): your portfolio inside the knowledge (finlit/ask/myexposure.py, tool get_my_exposure).

What must hold: the holdings are the Equity portfolio page's own (owned rows, sales first in first out, names with no quantity never counted as
money); each group gives its rupees and its share of the valued portfolio, worked out from the closes it names; each holding's figure says its
quarter (or report, page and year, or that it is an industry default) and its source; a holding FinLit has no figure for is said plainly; the words
describe and never advise; the plan's gate is the website's own (/api/portfolio/overview); member A never sees member B's holdings; nothing is
put in Redis and the answer is personal (never kept in the answer cache)."""

import datetime as dt
import json
from typing import Any, Dict, List

import pytest

from finlit.ask import myexposure as MX, service, tools as T
from finlit.ask.gateway import MemberGateway
from finlit.auth.service import cookie_name
from test_ask_memory import memtable, uid_of  # noqa: F401
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

ON = dt.date(2026, 12, 17)


def pg(f):
    return pytest.mark.integration(pytest.mark.usefixtures("memtable", "tidy")(f))


SYMS = ["TCS", "INFY", "SUNPHARMA", "ZEEL"]


@pytest.fixture
async def tidy(app):
    """The rows these tests add to tables the store fixture does not drop are taken away again, so no later test file reads them."""
    yield
    async with app.state.store.pool.acquire() as c:
        await c.execute("DELETE FROM company_exposure WHERE extracted_by = 'test-769'")
        for t in ("company_classification", "quarter_light", "document_pages", "company_kpis"):    # doc_passages go with their document (ON DELETE CASCADE)
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", SYMS)   # nosec B608 - fixed table names


# ------------------------------------------------------------------------------------------------------------------ pure parts

def test_quarter_words_name_the_months_and_the_indian_fiscal_quarter():
    assert MX.quarter_words(dt.date(2026, 9, 30)) == "Jul–Sep 2026 (Q2 FY27)"
    assert MX.quarter_words(dt.date(2026, 3, 31)) == "Jan–Mar 2026 (Q4 FY26)"
    assert MX.quarter_words(dt.date(2025, 12, 31)) == "Oct–Dec 2025 (Q3 FY26)"
    assert MX.quarter_words(None) == ""


@pytest.mark.parametrize("now,ago,yoy,word,change", [
    (90, 100, None, "fell", "down 10.0%"), (112.4, 100, None, "rose", "up 12.4%"), (100, 100, None, "unchanged", "unchanged"),
    (-5, 10, None, "fell", "turned to a loss"), (5, -10, None, "rose", "turned to a profit"), (-5, -10, None, "rose", "loss narrowed"),
    (-15, -10, None, "fell", "loss widened"), (50, None, -8.0, "fell", "down 8.0%"), (50, None, None, "no_data", "")])
def test_the_direction_and_change_are_worked_out_from_the_two_stored_figures_only(now, ago, yoy, word, change):
    assert MX.direction(now, ago, yoy) == word and MX.change_text(now, ago, yoy) == change


def test_from_quarterly_compares_the_newest_quarter_with_the_one_a_year_earlier_and_never_a_wrong_column():
    ends = ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
    qpl = {"periods": ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"], "periodEnds": ends, "rows": {"net_profit": [1, 100, 3, 4, 5, 90]}}
    got = MX.from_quarterly(qpl, "net_profit")
    assert got["end"] == dt.date(2026, 9, 30) and got["now"] == 90 and got["ago"] == 100 and got["agoEnd"] == dt.date(2025, 9, 30)
    gap = {**qpl, "periodEnds": ["2024-09-30"] + ends[1:]}                      # four columns back is not a year back: no comparison
    qpl2 = {**gap, "periodEnds": ["2025-06-30", "2024-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]}
    assert "ago" not in MX.from_quarterly(qpl2, "net_profit")
    assert MX.from_quarterly({"periodEnds": ends, "rows": {}}, "net_profit") is None
    blank = {**qpl, "rows": {"net_profit": [1, 100, 3, 4, 5, None]}}            # the newest column empty: the newest with a figure
    assert MX.from_quarterly(blank, "net_profit")["end"] == dt.date(2026, 6, 30)


def h(symbol: str, qty: float, **kw) -> Dict[str, Any]:
    return {"symbol": symbol, "qty": qty, "owned": True, "price": 100, "date": "2026-01-05", **kw}


def test_the_book_counts_open_quantities_first_in_first_out_and_never_a_name_without_a_quantity():
    rows = [h("TCS", 10), h("TCS", 4, side="sell", date="2026-03-01"), h("INFY", 5), {"symbol": "HDFCBANK", "qty": 1},     # list only (not owned)
            h("ITC", 3), h("ITC", 3, side="sell", date="2026-02-01"), h("WIPRO", 2)]                                       # ITC all sold; WIPRO no close
    closes = {"TCS": (3000.0, ON), "INFY": (1600.0, ON), "ITC": (400.0, ON)}
    bk = MX.book(rows, closes)
    held = {x["symbol"]: x for x in bk["held"]}
    assert set(held) == {"TCS", "INFY", "WIPRO"} and held["TCS"]["qty"] == 6 and held["TCS"]["value"] == 18000
    assert bk["listOnly"] == ["HDFCBANK"] and bk["sold"] == ["ITC"] and bk["unvalued"] == ["WIPRO"]
    assert bk["total"] == 18000 + 8000 and round(held["TCS"]["pct"], 2) == round(18000 / 26000 * 100, 2) and "value" not in held["WIPRO"]
    assert [x["symbol"] for x in bk["held"]][:2] == ["TCS", "INFY"] and bk["closeDays"] == [ON.isoformat()]


def test_groups_add_up_to_the_valued_portfolio_and_the_headline_only_describes():
    bk = MX.book([h("TCS", 6), h("INFY", 5), h("WIPRO", 2)], {"TCS": (3000.0, ON), "INFY": (1600.0, ON)})
    facts = {"TCS": {"status": "fell", "quarter": "Jul–Sep 2026 (Q2 FY27)"}, "INFY": {"status": "rose"}}
    gs = MX.group(bk, facts, MX.ORDERS["profit_change"])
    assert [g["status"] for g in gs] == ["fell", "rose", "no_data"]
    assert sum(g["value"] for g in gs) == bk["total"] and gs[0]["pctOfValued"] == round(18000 / 26000 * 100, 1)
    assert gs[2]["notValued"] == 1 and gs[2]["holdings"][0]["symbol"] == "WIPRO"
    line = MX.headline(gs[0], bk, "latest quarter net profit")
    assert line == "₹18,000 (69.2% of your valued Equity portfolio) is in 1 of your 3 holdings: latest quarter net profit, lower than a year earlier."
    assert MX.headline(gs[2], bk, "latest quarter net profit").startswith("1 of your 3 holdings: latest quarter net profit, FinLit has no figure")
    for g in gs:
        assert not service.reads_like_advice(MX.headline(g, bk, "latest quarter net profit"))


def test_a_us_question_searches_the_spelled_out_forms_since_us_is_a_stop_word():
    assert MX.mention_query("US sales") == MX.US_WORDS
    assert MX.mention_query("tariff OR anti-dumping") == ["tariff", "anti-dumping"]
    assert "United States tariff" in MX.mention_query("U.S. tariff")
    assert MX.mention_query("crude oil") == ["crude oil"]


def test_the_tool_is_offered_with_its_lenses_is_personal_and_read_as_the_member():
    t = T.BY_NAME["get_my_exposure"]
    schema = t.listing()["inputSchema"]
    assert set(schema["properties"]["lens"]["enum"]) >= {"profit_change", "abroad", "mentions"} and schema["required"] == ["lens"]
    assert t.name.startswith("get_my_")                    # ask/api.py: an answer that read a get_my_* tool is never kept in the answer cache
    assert T.DOING["get_my_exposure"] and "my money" in t.description          # the description says when to use it (the system prompt is unchanged)
    assert "get_my_exposure" in [d["name"] for d in T.definitions(False)]


# ------------------------------------------------------------------------------------------------------------------ with Postgres and Redis

async def gateway_for(app, c) -> MemberGateway:
    me = (await c.get("/api/auth/me")).json()
    return MemberGateway(app, "test", "127.0.0.1", cookie_name=cookie_name(app.state.settings), cookie=c.cookies.get(cookie_name(app.state.settings)),
                         csrf=me["csrf"], origin="http://test")


async def put_holdings(app, uid: str, holdings: List[Dict[str, Any]]) -> None:
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO user_state (user_id, portfolio, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (user_id) DO UPDATE "
                        "SET portfolio = EXCLUDED.portfolio, updated_at = now()", uid, json.dumps({"holdings": holdings}))


QENDS = ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


async def seed(app) -> None:
    async with app.state.store.pool.acquire() as c:
        await c.execute("DELETE FROM company_classification")
        await c.execute("DELETE FROM company_exposure WHERE status <> 'default'")
        for s in SYMS:
            await c.execute("DELETE FROM price_daily WHERE symbol = $1", s)
            await c.execute("DELETE FROM snapshots WHERE symbol = $1", s)
            await c.execute("DELETE FROM quarter_light WHERE symbol = $1", s)
            await c.execute("DELETE FROM document_pages WHERE symbol = $1", s)
        for s, p in (("TCS", 3000), ("INFY", 1600), ("SUNPHARMA", 1700), ("ZEEL", 120)):
            await c.execute("INSERT INTO price_daily (symbol, day, close) VALUES ($1, $2, $3)", s, ON, p)
        for s, np_ in (("TCS", [10, 12000, 11, 12, 13, 11500]), ("INFY", [10, 6000, 11, 12, 13, 6600])):
            body = {"unit": "Cr", "quarterly": {"pl": {"periods": ["a", "b", "c", "d", "e", "f"], "periodEnds": QENDS,
                                                       "rows": {"net_profit": np_, "revenue": [1, 2, 3, 4, 5, 6]}}}}
            await c.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'financials', $2, 'e', now())",
                            s, json.dumps(body))
        await c.execute("INSERT INTO quarter_light (symbol, quarter, statement, filled, period_end, net_profit, profit_yoy, revenue, sales_yoy) "
                        "VALUES ('SUNPHARMA', '2026-09', 'consolidated', true, '2026-09-30', 3100, -4.2, 14000, 6.1)")
        await c.execute("INSERT INTO company_classification (symbol, sector, industry, basic_industry, rule_version) VALUES "
                        "('TCS', 'Information Technology', 'IT - Software', 'Computers - Software & Consulting', 1), "
                        "('ZEEL', 'Media Entertainment & Publication', 'Entertainment', 'TV Broadcasting & Software Production', 1)")
        await c.execute(
            "INSERT INTO company_exposure (symbol, level, fy, type, metric, value, unit, basis, source_doc_url, source_title, page, cited_text, quote_check, "
            "extracted_by, status, verified_by, verified_at) VALUES ('TCS', 'company', 2026, 'revenue_geo', 'north_america', 49.6, 'pct', 'disclosed', "
            "'https://example.org/tcs-ar.pdf', 'Integrated Annual Report 2025-26', 212, 'North America 49.6%', 'found', 'test-769', 'verified', 'test-769', now())")
        await c.execute("DELETE FROM company_kpis WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES "
                        "('https://example.org/inf-q2.pdf', 'INFY', 'Call transcript', 'Infosys Q2 FY27 earnings call', '2026-10-17', '[]'), "
                        "('https://example.org/zee-q2.pdf', 'ZEEL', 'Results', 'ZEEL Q2 FY27 results', '2026-11-10', '[]')")
        await c.execute("INSERT INTO doc_passages (link, symbol, kind, filed, page, text) VALUES "
                        "('https://example.org/inf-q2.pdf', 'INFY', 'Call transcript', '2026-10-17', 4, 'Clients in the United States held back discretionary spend this quarter.'), "
                        "('https://example.org/zee-q2.pdf', 'ZEEL', 'Results', '2026-11-10', 2, 'Advertising revenue in India fell on weak consumer demand.')")
        await c.execute("INSERT INTO company_kpis (symbol, industry, measure, period, period_end, value, unit, value_std, unit_std, source, link, kind, filed, page, quote) "
                        "VALUES ('INFY', 'it', 'geo_north_america', 'Q2 FY27', '2026-09-30', 57.9, '%', 57.9, '%', 'filing', 'https://example.org/inf-q2.pdf', "
                        "'Call transcript', '2026-10-17', 4, 'North America 57.9%')")


HOLD = [h("TCS", 10), h("INFY", 10), h("SUNPHARMA", 10), h("ZEEL", 100), {"symbol": "HDFCBANK", "qty": 1}]


async def call(gw, **a) -> Dict[str, Any]:
    out = await T.run(gw, "get_my_exposure", a)
    assert not out["error"], out["text"]
    return json.loads(out["text"])


@pg
async def test_how_much_of_my_money_is_in_companies_whose_profit_fell(app):
    await seed(app)
    c = await signed_in(app, "d1a@example.com", plan="silver")
    await put_holdings(app, await uid_of(c), HOLD)
    gw = await gateway_for(app, c)
    env = await call(gw, lens="profit_change")
    data = env["data"]
    by = {g["status"]: g for g in data["groups"]}
    # TCS 11,500 vs 12,000 (fell), SUNPHARMA's results row -4.2% (fell); INFY 6,600 vs 6,000 (rose); ZEEL: nothing stored
    assert {x["symbol"] for x in by["fell"]["holdings"]} == {"TCS", "SUNPHARMA"} and by["fell"]["value"] == 30000 + 17000
    assert by["rose"]["holdings"][0]["symbol"] == "INFY" and by["no_data"]["holdings"][0]["symbol"] == "ZEEL"
    total = 30000 + 16000 + 17000 + 12000
    assert by["fell"]["pctOfValued"] == round(47000 / total * 100, 1)
    assert data["lines"][0] == f"₹47,000 ({47000 / total * 100:.1f}% of your valued Equity portfolio) is in 2 of your 4 holdings: latest quarter net profit, lower than a year earlier."
    tcs = next(x for x in by["fell"]["holdings"] if x["symbol"] == "TCS")
    assert tcs["quarter"] == "Jul–Sep 2026 (Q2 FY27)" and tcs["latest"] == "₹11,500 crore" and tcs["yearEarlier"] == "₹12,000 crore"
    assert tcs["change"] == "down 4.2%" and "stored quarterly results" in tcs["source"] and tcs["yearEarlierQuarter"] == "Jul–Sep 2025 (Q2 FY26)"
    sun = next(x for x in by["fell"]["holdings"] if x["symbol"] == "SUNPHARMA")
    assert sun["change"] == "down 4.2%" and "results page" in sun["source"] and "yearEarlier" not in sun
    assert "no quarterly net profit" in by["no_data"]["holdings"][0]["why"]
    p = data["portfolio"]
    assert p["listOnlyNoQuantity"] == ["HDFCBANK"] and p["holdings"] == 4 and "17 Dec 2026" in p["valuedAt"] and p["value"] == "₹75,000"
    assert any("not looked through" in n for n in env["notes"]) and any("Describe only" in n for n in env["notes"])
    assert not service.reads_like_advice(" ".join(data["lines"]))
    await gw.aclose()


@pg
async def test_which_of_my_holdings_depend_on_us_sales_says_the_report_page_and_the_region_printed(app):
    await seed(app)
    c = await signed_in(app, "d1b@example.com", plan="gold")
    await put_holdings(app, await uid_of(c), HOLD)
    gw = await gateway_for(app, c)
    env = await call(gw, lens="abroad", region="us")
    by = {g["status"]: g for g in env["data"]["groups"]}
    tcs = by["disclosed"]["holdings"][0]
    assert tcs["symbol"] == "TCS" and tcs["figures"][0]["what"] == "Revenue from North America" and tcs["figures"][0]["value"] == "49.6%"
    assert tcs["figures"][0]["year"] == "FY26" and tcs["figures"][0]["source"]["page"] == 212 and "reviewer accepted" in tcs["basis"]
    assert any("North America or the Americas is not the US alone" in n for n in env["notes"])
    # INFY has no reviewed disclosure but a KPI read from its filing and checked on its page (task #763): said as such, with the period and page
    inf = by["kpi"]["holdings"][0]
    assert inf["symbol"] == "INFY" and inf["figures"][0]["what"] == "Revenue share: North America" and inf["figures"][0]["value"] == "57.9%"
    assert inf["figures"][0]["period"] == "Q2 FY27" and inf["figures"][0]["source"]["page"] == 4 and "industry KPI reader" in inf["basis"]
    # ZEEL has no company figure: the seeded industry default (Stress Lab), labelled as such, never as the company's figure
    others = [x for g in env["data"]["groups"] if g["status"] in ("default", "no_data") for x in g["holdings"]]
    assert {x["symbol"] for x in others} == {"SUNPHARMA", "ZEEL"}
    for x in others:
        assert ("FinLit team's judgement" in x.get("basis", "")) or x.get("why")
    await gw.aclose()


@pg
async def test_mentions_find_the_holdings_whose_own_filings_name_the_us_with_the_page(app):
    await seed(app)
    c = await signed_in(app, "d1c@example.com", plan="silver")
    await put_holdings(app, await uid_of(c), HOLD)
    gw = await gateway_for(app, c)
    env = await call(gw, lens="mentions", query="US")
    by = {g["status"]: g for g in env["data"]["groups"]}
    inf = by["mentioned"]["holdings"][0]
    assert inf["symbol"] == "INFY" and inf["newest"]["page"] == 4 and inf["newest"]["document"] == "Infosys Q2 FY27 earnings call"
    assert "United States" in inf["newest"]["excerpt"] and inf["newest"]["filed"] == "2026-10-17"
    assert {x["symbol"] for x in by["not_mentioned"]["holdings"]} == {"ZEEL"}
    assert {x["symbol"] for x in by["no_data"]["holdings"]} == {"TCS", "SUNPHARMA"}       # no kept filing: said, never "not mentioned"
    assert any("A mention in a filing is not a figure" in n for n in env["notes"])
    assert (await T.run(gw, "get_my_exposure", {"lens": "mentions"}))["text"].count("Say what to look for") == 1
    await gw.aclose()


@pg
async def test_a_member_sees_only_their_own_holdings_and_nothing_is_put_in_redis(app):
    await seed(app)
    a = await signed_in(app, "d1d@example.com", plan="silver")
    b = await signed_in(app, "d1e@example.com", plan="silver")
    await put_holdings(app, await uid_of(a), HOLD)
    await put_holdings(app, await uid_of(b), [h("ZEEL", 5)])
    redis = app.state.store.redis
    before = set(await redis.keys("*"))
    gb = await gateway_for(app, b)
    data = (await call(gb, lens="profit_change"))["data"]
    assert [x["symbol"] for g in data["groups"] for x in g["holdings"]] == ["ZEEL"] and data["portfolio"]["value"] == "₹600"
    new = {k for k in set(await redis.keys("*")) - before}
    assert not [k for k in new if "exposure" in str(k) or "d1" in str(k)]
    await gb.aclose()


@pg
async def test_a_plan_without_the_equity_portfolio_gets_the_plans_message_and_an_empty_list_is_said(app):
    await seed(app)
    free = await signed_in(app, "d1f@example.com")
    await put_holdings(app, await uid_of(free), HOLD)
    gw = await gateway_for(app, free)
    out = await T.run(gw, "get_my_exposure", {"lens": "profit_change"})
    assert out["error"] and "plan" in out["text"]
    empty = await signed_in(app, "d1g@example.com", plan="silver")
    ge = await gateway_for(app, empty)
    out = await T.run(ge, "get_my_exposure", {"lens": "profit_change"})
    assert not out["error"] and "no shares in their Equity portfolio" in out["text"]
    only = await signed_in(app, "d1h@example.com", plan="silver")
    await put_holdings(app, await uid_of(only), [{"symbol": "TCS", "qty": 1}])
    go = await gateway_for(app, only)
    out = await T.run(go, "get_my_exposure", {"lens": "profit_change"})
    assert "no quantity is saved" in out["text"]
    for g in (gw, ge, go):
        await g.aclose()
