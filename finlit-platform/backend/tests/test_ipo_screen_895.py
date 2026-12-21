"""Task #895 (the owner's head-to-head of 20 Dec 2026, M6 Q25 and Q10): two gaps FinLit AI hit.

(a) get_ipo_calendar: filters by NSE sector or industry (as FinLit's classification table places each company) and by listing year or dates; every match
    is returned a page at a time with the total (never cut at 20); a listed issue carries its change since listing, from the listing price (the base used)
    and the issue price against the latest close, each with its date and source, and a base that is not stored is said to be missing.
(b) screen_stocks: a filter by NSE industry (FinLit's classification table) and the latest quarter's figures the screener holds (Silver tier: every paid
    plan); a plan without them is refused whole with a plain reason, never screened with the field dropped.
"""

import json
from datetime import date, timedelta

import pytest

from finlit import ipoapi, taxonomy
from finlit.ask import tools as T
from finlit.ask.gateway import MemberGateway
from finlit.auth.service import cookie_name
from finlit.mcp import tools as M
from finlit.mcp.gateway import ToolError
from finlit.screener import data
from finlit.screener.data import Table
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401
from test_mcp import err, ok

pg = pytest.mark.integration


# ------------------------------------------------------------------------------------------------ the classification names (no database)
def test_a_name_resolves_at_any_nse_level_and_an_unknown_one_gets_the_nearest_names():
    cg = taxonomy.resolve("capital goods")
    assert cg["name"] == "Capital Goods" and cg["levels"] == ["sector"]
    assert taxonomy.resolve("ELECTRICAL EQUIPMENT")["levels"][0] == "industry"
    assert taxonomy.resolve("Power")["levels"] == ["sector", "industry"]          # a name at two levels means the broader one
    assert taxonomy.resolve("Capitl Goods") is None and "Capital Goods" in taxonomy.close_names("Capitl Goods")
    row = {"macro_sector": "Industrials", "sector": "Capital Goods", "industry": "Electrical Equipment", "basic_industry": None}
    assert taxonomy.in_class(row, cg["key"]) and not taxonomy.in_class(row, taxonomy.key("Banks")) and not taxonomy.in_class(None, cg["key"])
    # placed only at its macro sector: it can be neither put in Capital Goods nor out of it; a different macro sector puts it out
    assert taxonomy.undecided({"macro_sector": "Industrials"}, cg) and taxonomy.undecided(None, cg)
    assert not taxonomy.undecided({"macro_sector": "Financial Services"}, cg) and not taxonomy.undecided(row, cg)


def test_the_two_tools_offer_the_new_parameters_in_one_list_for_every_plan():
    ipo = M.BY_NAME["get_ipo_calendar"].listing()["inputSchema"]["properties"]
    assert {"status", "sector", "listed_year", "listed_from", "listed_to", "page", "page_size"} == set(ipo) and "limit" not in ipo
    assert ipo["page_size"]["maximum"] == M.IPO_PAGE_MAX and "not_listed" in ipo["status"]["enum"]
    scr = M.BY_NAME["screen_stocks"].listing()["inputSchema"]["properties"]
    enum = scr["filters"]["propertyNames"]["enum"]
    assert {"q_sales_yoy", "q_profit_yoy", "q_sales_qoq", "q_profit_qoq", "q_opm", "ttm_net_profit"} <= set(enum)
    assert "revenue" not in enum and "overall" not in enum and "q_sales_yoy" in scr["sort_by"]["enum"]   # only the quarterly group joins the free fields
    assert scr["industry"]["type"] == "array" and scr["industry"]["maxItems"] == 10
    from finlit.screener.catalog import BY_KEY
    assert all(BY_KEY[k].tier == "silver" for k in M._quarter_filter_keys())     # every quarterly field is a Silver one: gated by the route
    d = {x["name"]: x for x in T.definitions(False)}
    assert d["get_ipo_calendar"]["input_schema"] == M.BY_NAME["get_ipo_calendar"].listing()["inputSchema"]
    assert "every paid plan" in d["screen_stocks"]["description"] and "refused" in d["screen_stocks"]["description"]


def test_a_listing_window_is_checked():
    assert M._listing_window({"listed_year": 2025}) == ("2025-01-01", "2025-12-31")
    assert M._listing_window({"listed_year": 2025, "listed_from": "2025-04-01"}) == ("2025-04-01", "2025-12-31")
    assert M._listing_window({"listed_from": "2026-01-01"}) == ("2026-01-01", None) and M._listing_window({}) is None
    with pytest.raises(ToolError, match="empty"):
        M._listing_window({"listed_from": "2025-06-01", "listed_to": "2025-01-01"})
    with pytest.raises(ToolError, match="not a date"):
        M._listing_window({"listed_from": "2025-02-30"})


# ------------------------------------------------------------------------------------------------ the change since listing (no database)
def _gmp(**kw):
    """One ipo_gmp row as ROWS_SQL reads it."""
    r = {"ig_id": 1, "url": "u", "name": "X", "nse": "XCO", "bse": None, "isin": None, "board": "mainboard", "sector": "Engineering", "issue_price": 100,
         "listing_price": 110, "listing_date": date(2025, 3, 10), "subscription": None, "issue_size_cr": 500, "gmp": None, "gmp_pct": None, "listing_pct": 10,
         "listed": True, "open_date": date(2025, 3, 3), "close_date": date(2025, 3, 5), "fetched_at": None, "issue": None, "day1_open": None, "day1_high": None,
         "day1_low": None, "day1_close": None, "day1_src": None, "last_px": None, "last_px_date": None, "last_px_src": None, "ca_factor": None, "tt": None,
         "cats": None, "listing_open": None, "listing_close": None, "last_close": None, "last_day": None, "has_page": True, "quote_price": None, "quote_at": None}
    r.update(kw)
    return r


def test_the_record_row_names_where_the_listing_price_and_the_latest_close_come_from():
    today = date(2026, 12, 21)
    # listed more than a year ago: the exchange file's close is used when NSE's corporate actions say no split or bonus since (factor 1.0)
    r = ipoapi.row(_gmp(day1_open=120, day1_close=125, day1_src="NSE", last_px=150, last_px_date=date(2026, 12, 19), last_px_src="NSE", ca_factor=1.0), today)
    assert r["listingPrice"] == 120 and r["listingSrc"] == "NSE" and r["lastClose"] == 150 and r["lastSrc"] == "NSE" and r["lastDay"] == "2026-12-19"
    assert r["sinceListingPct"] == 25.0 and r["sinceIpoPct"] == 50.0 and r["sinceAdjustedBy"] is None
    # a 1:1 bonus since listing (NSE's corporate actions: factor 0.5): both bases are halved to compare with the latest close
    r = ipoapi.row(_gmp(listing_date=date(2024, 1, 10), last_px=60, last_px_date=date(2026, 12, 19), last_px_src="BSE", ca_factor=0.5), today)
    assert r["listingSrc"] == "InvestorGain" and r["sinceAdjustedBy"] == 0.5 and r["sinceListingPct"] == pct(60, 55) and r["sinceIpoPct"] == 20.0
    # no latest close stored: no change, never a guess
    r = ipoapi.row(_gmp(listing_date=date(2023, 1, 10)), today)
    assert r["lastClose"] is None and r["lastSrc"] is None and r["sinceListingPct"] is None and r["sinceIpoPct"] is None
    nl = ipoapi.row(_gmp(listed=False, listing_price=None, listing_date=None, open_date=today + timedelta(days=3), close_date=today + timedelta(days=5)), today)
    assert nl["status"] == "upcoming" and nl["listingSrc"] is None and nl["sinceListingPct"] is None


def pct(a, b):
    return round((a - b) / b * 100, 2)


def test_since_listing_says_its_base_its_dates_and_sources_and_what_is_missing():
    r = ipoapi.row(_gmp(day1_open=120, day1_src="NSE", last_px=150, last_px_date=date(2026, 12, 19), last_px_src="NSE", ca_factor=1.0), date(2026, 12, 21))
    s = M.since_listing(r)
    assert s["base"] == "listing price" and s["changeFromListingPct"] == 25.0 and s["changeFromIssuePct"] == 50.0 and "blank" not in s
    assert s["latestClose"] == {"price": 150.0, "date": "2026-12-19", "source": "NSE's daily price file"}
    assert s["listingPrice"]["date"] == "2025-03-10" and s["listingPrice"]["source"] == "NSE's daily price file"
    assert s["issuePrice"]["price"] == 100.0 and s["issuePrice"]["date"] == "2025-03-05" and "offer document" in s["issuePrice"]["source"]
    # the listing price not stored: the issue price is the base, and the missing one is named
    s = M.since_listing({**r, "listingPrice": None, "sinceListingPct": None})
    assert s["base"] == "issue price" and s["listingPrice"] is None and "listing price is not stored" in s["blank"]
    s = M.since_listing({**r, "lastClose": None, "sinceListingPct": None, "sinceIpoPct": None})
    assert s["base"] is None and s["latestClose"] is None and "no latest close is stored" in s["blank"]
    assert "multiplied by 0.5" in M.since_listing({**r, "sinceAdjustedBy": 0.5})["adjusted"]


# ------------------------------------------------------------------------------------------------ the screener's NSE-level filter (no database)
def _srow(sym, industry, **m):
    return {"symbol": sym, "name": sym.title(), "sector": "X", "macro_sector": "X", "industry": industry, "band": None,
            "metrics": json.dumps({"market_cap": 1000, "price": 100, "q_period_end": 20260930, **m})}


SROWS = [_srow("ABB", "Electrical Equipment", q_sales_yoy=18.0, q_profit_yoy=30.0), _srow("SIEMENS", "Electrical Equipment", q_sales_yoy=5.0, q_profit_yoy=-2.0),
         _srow("BEL", "Aerospace & Defense", q_sales_yoy=25.0, q_profit_yoy=40.0), _srow("HDFCBANK", "Banks", q_sales_yoy=12.0, q_profit_yoy=15.0),
         _srow("NOPLACE", "Electrical Equipment", q_sales_yoy=50.0)]
# the classification table can differ from the provider's label: NOPLACE is not placed; BEL is placed in Capital Goods too
SCLS = {"ABB": ["Industrials", "Capital Goods", "Electrical Equipment", "Heavy Electrical Equipment"],
        "SIEMENS": ["Industrials", "Capital Goods", "Electrical Equipment", None], "BEL": ["Industrials", "Capital Goods", "Aerospace & Defense", None],
        "HDFCBANK": ["Financial Services", "Financial Services", "Banks", "Private Sector Bank"]}


def test_the_screener_table_matches_the_classification_at_any_level_and_counts_it_as_a_funnel_step():
    t = Table(SROWS, {}, {}, cls=SCLS)
    names = lambda idx: sorted(t.symbols[i] for i in idx)  # noqa: E731
    assert names(t.match({}, {"nse": ["Capital Goods"]})) == ["ABB", "BEL", "SIEMENS"]
    assert names(t.match({}, {"nse": ["electrical equipment"]})) == ["ABB", "SIEMENS"]             # the table's, not the provider's label (NOPLACE)
    assert names(t.match({}, {"nse": ["Banks", "Aerospace & Defense"]})) == ["BEL", "HDFCBANK"]     # OR inside the list
    assert names(t.match({"q_sales_yoy": {"min": 10, "max": None}}, {"nse": ["Capital Goods"]})) == ["ABB", "BEL"]
    assert [(s["key"], s["after"]) for s in t.funnel({}, {"nse": ["Capital Goods"]})] == [("nse", 3)]
    assert Table(SROWS, {}, {}).match({}, {"nse": ["Capital Goods"]}) == []                         # no classification read: nothing, never everything


# ------------------------------------------------------------------------------------------------ with Postgres and Redis
@pytest.fixture
def table():
    data._table = Table(SROWS, {}, {}, cls=SCLS)
    yield data._table
    data.reset()


async def gateway_for(app, c) -> MemberGateway:  # noqa: F811
    me = (await c.get("/api/auth/me")).json()
    return MemberGateway(app, "test", "127.0.0.1", cookie_name=cookie_name(app.state.settings), cookie=c.cookies.get(cookie_name(app.state.settings)),
                         csrf=me["csrf"], origin="http://test")


@pg
async def test_screen_by_nse_industry_and_the_quarterly_fields_are_refused_whole_for_a_visitor(app, table):  # noqa: F811
    async with new_client(app) as c:
        got = await ok(c, "screen_stocks", {"industry": ["Capital Goods"], "limit": 25})
        assert got["data"]["matched"] == 3 and {r["symbol"] for r in got["data"]["rows"]} == {"ABB", "BEL", "SIEMENS"} and got["data"]["industry"] == ["Capital Goods"]
        assert any("Capital Goods (an NSE sector)" in n and "classification table" in n for n in got["notes"]) and "quarterEnd" not in got["data"]["rows"][0]
        route = (await c.post("/api/screener/query", json={"cats": {"nse": ["Capital Goods"]}, "columns": ["market_cap"], "limit": 25})).json()
        assert route["total"] == 3 and "qEnd" not in route["rows"][0]                    # the route itself; the website's own filters are untouched
        # a quarterly field on the free server: refused whole, in plain words, never screened without it
        msg = await err(c, "screen_stocks", {"industry": ["Capital Goods"], "filters": {"q_sales_yoy": {"min": 10}}})
        assert msg.startswith("Refused, so nothing was screened: q_sales_yoy (Sales growth vs same quarter last year) is a screener field of the Silver tier, "
                              "part of every paid plan. It is not available through this free server.")
        msg = await err(c, "screen_stocks", {"filters": {"q_profit_yoy": {"min": 1}, "pe": {"max": 40}}, "sort_by": "q_sales_qoq"})
        assert "q_profit_yoy (Profit growth vs same quarter last year); q_sales_qoq (Sales growth vs previous quarter) are screener fields" in msg and "Ask again without them" in msg
        assert "Nearest names" in await err(c, "screen_stocks", {"industry": ["Capitl Goods"]}) and "not a filter" in await err(c, "screen_stocks", {"filters": {"revenue": {"min": 1}}})


@pg
async def test_a_paid_member_screens_on_the_quarterly_fields_and_a_free_member_is_told_why_not(app, table):  # noqa: F811
    args = {"industry": ["Capital Goods"], "filters": {"q_sales_yoy": {"min": 10}}, "sort_by": "q_profit_yoy", "limit": 25}
    free = await signed_in(app, "free895@example.com")
    paid = await signed_in(app, "equity895@example.com", plan="equity")      # a one-area plan opens the Silver tier
    try:
        res = await T.run(await gateway_for(app, free), "screen_stocks", args)
        assert res["error"] and res["text"].startswith("Refused, so nothing was screened: q_sales_yoy") and "It is not included in this member's plan." in res["text"]
        assert "free server" not in res["text"]
        res = await T.run(await gateway_for(app, paid), "screen_stocks", args)
        assert not res["error"], res
        d = json.loads(res["text"])["data"]
        assert [r["symbol"] for r in d["rows"]] == ["BEL", "ABB"] and d["matched"] == 2                  # sorted on quarterly profit growth, highest first
        assert d["rows"][0]["values"]["q_sales_yoy"] == 25.0 and d["rows"][0]["quarterEnd"] == "2026-09-30"   # each quarterly figure with its quarter
    finally:
        await free.aclose()
        await paid.aclose()


async def _plant_ipos(app):
    """28 issues: 23 Capital Goods listed in 2025 (one is placed only at its macro sector, one is not placed at all), 2 Capital Goods listed in 2024,
    2 banks listed in 2025 and 1 upcoming Capital Goods issue."""
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipo_gmp WHERE ig_id >= 895000 AND ig_id < 896000")
        await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'IPQ%'")
        ins = ("INSERT INTO ipo_gmp (ig_id, url, name, nse, board, sector, issue_price, listing_price, listing_date, listed, open_date, close_date, "
               "day1_open, day1_src, last_px, last_px_date, last_px_src, ca_factor) VALUES ($1, 'u', $2, $3, $4, 'Engineering', $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, 1)")
        cls = "INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) VALUES ($1, $2, $3, $4, NULL, 'test', 1)"
        for n in range(23):
            sym, day = f"IPQ{n:02d}", date(2025, 1, 6) + timedelta(days=14 * n)
            last = None if n == 3 else 100 + n * 5                       # IPQ03: no latest close stored
            await conn.execute(ins, 895000 + n, f"Ipq Capital {n:02d} Ltd", sym, "sme" if n % 5 == 0 else "mainboard", 90, None if n == 4 else 100,
                               day, True, day - timedelta(days=7), day - timedelta(days=5), None if n == 4 else 100, None if n == 4 else "NSE",
                               last, date(2026, 12, 19) if last else None, "NSE" if last else None)
            if n == 21:
                await conn.execute(cls, sym, "Industrials", None, None)            # placed only at its macro sector: undecided
            elif n != 22:                                                          # IPQ22: not in the classification table at all
                await conn.execute(cls, sym, "Industrials", "Capital Goods", "Electrical Equipment" if n % 2 else "Industrial Products")
        for n, (sym, day, macro, sector, ind) in enumerate([("IPQB1", date(2024, 5, 2), "Industrials", "Capital Goods", "Electrical Equipment"),
                                                            ("IPQB2", date(2024, 9, 2), "Industrials", "Capital Goods", "Industrial Products"),
                                                            ("IPQF1", date(2025, 6, 2), "Financial Services", "Financial Services", "Banks"),
                                                            ("IPQF2", date(2025, 8, 2), "Financial Services", "Financial Services", "Banks")]):
            await conn.execute(ins, 895100 + n, f"Ipq Other {sym}", sym, "mainboard", 50, 55, day, True, day - timedelta(days=7), day - timedelta(days=5),
                               55, "NSE", 60, date(2026, 12, 19), "NSE")
            await conn.execute(cls, sym, macro, sector, ind)
        t = date.today()
        await conn.execute(ins, 895200, "Ipq Soon Ltd", "IPQS", "mainboard", 200, None, None, False, t + timedelta(days=5), t + timedelta(days=8), None, None,
                           None, None, None)
        await conn.execute(cls, "IPQS", "Industrials", "Capital Goods", "Electrical Equipment")
    ipoapi._history.update(t=0.0, body=None, task=None)


@pg
async def test_ipos_by_sector_and_listing_year_every_match_paged_with_the_total_and_the_change_since_listing(app):  # noqa: F811
    await _plant_ipos(app)
    try:
        async with new_client(app) as c:
            args = {"sector": "capital goods", "listed_year": 2025, "status": "listed", "page_size": 8}
            first = await ok(c, "get_ipo_calendar", args)
            d = first["data"]
            mine = lambda rows: [r for r in rows if str(r.get("symbol") or "").startswith("IPQ")]  # noqa: E731 - other tests' issues may be stored too
            assert d["sector"] == "Capital Goods" and (d["listedFrom"], d["listedTo"]) == ("2025-01-01", "2025-12-31") and d["pageSize"] == 8
            total, pages = d["total"], d["pages"]
            assert total >= 21 and pages == -(-total // 8) and d["nextPage"] == 2 and d["returned"] == 8          # 21 of ours, not cut at 20
            seen = []
            for p in range(1, pages + 1):
                got = (await ok(c, "get_ipo_calendar", {**args, "page": p}))["data"]
                seen += got["ipos"]
                assert got["total"] == total and (got["nextPage"] == (p + 1 if p < pages else None))
            ours = mine(seen)
            assert len(seen) == total and len({r["id"] for r in seen}) == total
            assert sorted(r["symbol"] for r in ours) == sorted(f"IPQ{n:02d}" for n in range(21))       # IPQ21 undecided, IPQ22 not placed, 2024 and banks out
            dates = [r["listingDate"] for r in seen]
            assert dates == sorted(dates, reverse=True) and all("2025-01-01" <= x <= "2025-12-31" for x in dates)      # newest listing first, all in 2025
            assert all(r["nseClassification"]["sector"] == "Capital Goods" and r["issueDocumentSector"] == "Engineering" for r in ours)
            by = {r["symbol"]: r for r in ours}
            s = by["IPQ10"]["sinceListing"]
            assert s["base"] == "listing price" and s["changeFromListingPct"] == 50.0 and s["changeFromIssuePct"] == pct(150, 90)
            assert s["latestClose"] == {"price": 150.0, "date": "2026-12-19", "source": "NSE's daily price file"} and s["listingPrice"]["source"] == "NSE's daily price file"
            assert "no latest close is stored" in by["IPQ03"]["sinceListing"]["blank"] and by["IPQ03"]["sinceListing"]["base"] is None
            s4 = by["IPQ04"]["sinceListing"]                                  # IPQ04: no listing price stored, so the issue price is the base
            assert s4["base"] == "issue price" and s4["listingPrice"] is None and "listing price is not stored" in s4["blank"]
            nc = {x["symbol"]: x for x in d["notClassified"]["issues"]}
            assert {"IPQ21", "IPQ22"} <= set(nc) and "not in FinLit's classification table" in nc["IPQ22"]["why"] and nc["IPQ21"]["issueDocumentSector"] == "Engineering"
            assert nc["IPQ21"]["why"] == "FinLit's classification places it only as far as Industrials (macro sector)"
            assert d["listedSummary"]["listed"] == total and d["listedSummary"]["noChangeWorkedOut"] >= 1
            assert any("quote the total" in n for n in first["notes"]) and first["routes"] == ["/api/ipos/history", "/api/taxonomy/companies"]
            # a full page fits FinLit AI's result size for this tool, so no page is ever cut (which would leave issues between two pages unseen)
            full = await ok(c, "get_ipo_calendar", {**args, "page_size": 25})
            assert full["data"]["returned"] == min(25, total) and full["truncated"] is False
            assert len(json.dumps(full, separators=(",", ":"), ensure_ascii=False)) < T.RESULT_CAPS["get_ipo_calendar"]
            assert "notClassified" in full["data"] and (await ok(c, "get_ipo_calendar", {**args, "page": 2}))["data"]["notClassified"]["issues"] == []
            # an industry, a date window, and the other status words
            ee = (await ok(c, "get_ipo_calendar", {"sector": "Electrical Equipment", "listed_from": "2025-01-01", "listed_to": "2025-12-31", "page_size": 50}))["data"]
            assert sorted(r["symbol"] for r in mine(ee["ipos"])) == sorted(f"IPQ{n:02d}" for n in range(21) if n % 2)
            banks = (await ok(c, "get_ipo_calendar", {"sector": "Banks", "listed_year": 2025}))["data"]
            assert sorted(r["symbol"] for r in mine(banks["ipos"])) == ["IPQF1", "IPQF2"]
            soon = (await ok(c, "get_ipo_calendar", {"sector": "Capital Goods", "status": "upcoming"}))["data"]
            assert [r["symbol"] for r in mine(soon["ipos"])] == ["IPQS"] and "sinceListing" not in mine(soon["ipos"])[0]
            assert "Nearest names" in await err(c, "get_ipo_calendar", {"sector": "Capitl Goods"})
            assert "empty" in await err(c, "get_ipo_calendar", {"listed_from": "2025-06-01", "listed_to": "2025-01-01"})
            past = (await ok(c, "get_ipo_calendar", {"sector": "Banks", "listed_year": 2025, "page": 9}))["data"]
            assert past["ipos"] == [] and past["total"] >= 2
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ipo_gmp WHERE ig_id >= 895000 AND ig_id < 896000")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'IPQ%'")
        ipoapi._history.update(t=0.0, body=None, task=None)


@pg
async def test_the_calendar_without_filters_answers_as_before_and_its_listed_issues_carry_the_change_since_listing(app):  # noqa: F811
    await _plant_ipos(app)
    from finlit.hotcache import CACHE
    t = date.today()
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM ipos WHERE name LIKE 'Ipq%'")
        await conn.execute("UPDATE ipo_gmp SET open_date = $1, close_date = $2, listing_date = $3 WHERE ig_id = 895010", t - timedelta(days=20), t - timedelta(days=18), t - timedelta(days=15))
        await conn.execute("INSERT INTO ipos (name, symbol, open_date, close_date, listing_date, price_low, price_high) VALUES ('Ipq Capital 10 Ltd', 'IPQ10', $1, $2, $3, 85, 90)",
                           t - timedelta(days=20), t - timedelta(days=18), t - timedelta(days=15))
        await conn.execute("INSERT INTO ipos (name, open_date, close_date) VALUES ('Ipq Calendar Soon', $1, $2)", t + timedelta(days=10), t + timedelta(days=12))
    CACHE.drop("ipos")
    ipoapi._history.update(t=0.0, body=None, task=None)
    try:
        async with new_client(app) as c:
            cal = {i["name"]: i for i in (await c.get("/api/ipos")).json()["ipos"]}
            got = await ok(c, "get_ipo_calendar", {"page_size": 25})
            assert got["routes"][0] == "/api/ipos" and got["data"]["total"] == len(cal) and got["data"]["page"] == 1
            rows = {}
            for p in range(1, got["data"]["pages"] + 1):                 # every calendar row, a page at a time
                rows.update({i["name"]: i for i in (await ok(c, "get_ipo_calendar", {"page_size": 25, "page": p}))["data"]["ipos"]})
            assert len(rows) == len(cal)
            assert rows["Ipq Calendar Soon"] == cal["Ipq Calendar Soon"]                                 # an issue not listed: the calendar's row as it is
            listed = rows["Ipq Capital 10 Ltd"]
            assert listed["status"] == "listed" and {k: v for k, v in listed.items() if k != "sinceListing"} == cal["Ipq Capital 10 Ltd"]
            assert listed["sinceListing"]["base"] == "listing price" and listed["sinceListing"]["changeFromListingPct"] == 50.0
    finally:
        async with app.state.store.pool.acquire() as conn:
            await conn.execute("DELETE FROM ipos WHERE name LIKE 'Ipq%'")
            await conn.execute("DELETE FROM ipo_gmp WHERE ig_id >= 895000 AND ig_id < 896000")
            await conn.execute("DELETE FROM company_classification WHERE symbol LIKE 'IPQ%'")
        CACHE.drop("ipos")
        ipoapi._history.update(t=0.0, body=None, task=None)
