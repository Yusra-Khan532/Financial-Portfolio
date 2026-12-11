"""Phase 2, pack 03 (8 Dec 2026): Stocks with similar traits on Superinvestor portfolios (flag p2_traits).

Checks the pack's rules: the range of the holdings is the 25th to 75th percentile (lowest to highest under 4 values); the five filters follow the README
table; a figure no holding has is "—" and no filter; the companies never include the investor's own named holdings, largest first; "a sector they
hold" only on matching sectors; the Stock screener opened from the link shows the same count; a plan that sees only the three largest holdings gets
traits from those three; the part follows its flag (off: administrators only)."""
import json
from pathlib import Path

import pytest

from finlit import p2_traits as P
from finlit.screener.data import Table
from test_auth import app, new_client, signed_in  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, make_settings, store  # noqa: F401


def _row(sym, nsector_industry=None, **m):
    return {"symbol": sym, "name": sym.title() + " Ltd", "sector": None, "industry": nsector_industry, "band": None, "metrics": json.dumps(m)}


def co(sym, mcap, pe, roce, de, sales, industry=None):
    m = {"market_cap": mcap}
    for k, v in (("pe", pe), ("roce", roce), ("debt_to_equity", de), ("sales_cagr_3y", sales)):
        if v is not None:
            m[k] = v
    return _row(sym, industry, **m)


# ---------------------------------------------------------------- the arithmetic
def test_range_is_the_middle_half_or_lowest_to_highest_under_four():
    assert P.spread([10, 30, 20]) == (10, 30)                                  # 3 values: lowest to highest
    assert P.spread([None, 5.0, float("nan")]) == (5.0, 5.0)                    # missing figures are not values
    assert P.spread([None, None]) is None
    lo, hi = P.spread([1, 2, 3, 4, 100])                                        # one unusual holding does not stretch it
    assert (lo, hi) == (2, 4)
    assert P.spread([1, 2, 3, 4]) == (1.75, 3.25)                               # 25th and 75th percentile, linear between ranks


def test_the_five_filters_follow_the_readme_table():
    assert P.widen("market_cap", 9161, 15840) == {"min": 4580.5, "max": 31680}
    f = P.widen("pe", 63.8, 105.3)
    assert round(f["min"], 2) == 54.23 and round(f["max"], 3) == 121.095
    assert round(P.widen("roce", 15.8, 29.6)["min"], 2) == 13.43 and "max" not in P.widen("roce", 15.8, 29.6)
    assert round(P.widen("debt_to_equity", 0.21, 0.34)["max"], 3) == 0.442 and "min" not in P.widen("debt_to_equity", 0.21, 0.34)
    assert round(P.widen("sales_cagr_3y", 14.9, 50.4)["min"], 3) == 12.665
    assert P.widen("sales_cagr_3y", -10, 5)["min"] == -11.5                      # a shrinking low is widened downwards, never narrowed


def test_the_link_is_the_api_md_example():
    filters = {"market_cap": {"min": 4580, "max": 31680}, "pe": {"min": 54.2, "max": 121.0}, "roce": {"min": 13.4, "max": None},
               "debt_to_equity": {"min": None, "max": 0.44}, "sales_cagr_3y": {"min": 12.7, "max": None}}
    assert P.link_of(filters) == "/screener?mcap_min=4580&mcap_max=31680&pe_min=54.2&pe_max=121&roce_min=13.4&de_max=0.44&sales_cagr3_min=12.7"
    assert P.link_of({k: v for k, v in filters.items() if k not in ("roce", "debt_to_equity")}, "rekha-jhunjhunwala") == \
        "/screener?mcap_min=4580&mcap_max=31680&pe_min=54.2&pe_max=121&sales_cagr3_min=12.7&not_held_by=rekha-jhunjhunwala"


# ---------------------------------------------------------------- the table
ROWS = [co("H1", 10000, 60, 16, 0.2, 15, "IT Enabled Services"), co("H2", 12000, 70, 20, 0.3, 20, "IT Enabled Services"),
        co("H3", 15000, 100, 30, 0.34, 50, "Consumer Durables"), co("H4", 16000, 105, 25, 0.3, 40, "Consumer Durables"),
        co("BIG", 30000, 80, 25, 0.1, 30, "Consumer Durables"), co("MID", 20000, 90, 20, 0.0, 25, "Pharmaceuticals"),
        co("SMALL", 6000, 60, 18, 0.2, 18), co("CHEAP", 20000, 20, 25, 0.1, 30), co("NOPE", 20000, 80, None, 0.1, 30),
        co("DEBT", 20000, 80, 25, 5.0, 30), co("TINY", 1000, 80, 25, 0.1, 30)]


def table(rows=ROWS):
    return Table(rows, {}, {})


def test_companies_never_include_the_holdings_largest_first_with_sector_marks():
    t = table()
    used = ["H1", "H2", "H3", "H4"]
    out = P.build(t, used, set(used), "x")
    tr = out["traits"]
    assert tr["mcap_cr"]["low"] == 11500 and tr["mcap_cr"]["high"] == 15250                   # 25th / 75th percentile of the four
    assert tr["mcap_cr"]["filter"] == {"min": 5750, "max": 30500}
    syms = [r["symbol"] for r in out["rows"]]
    assert not set(syms) & set(used)                                                          # never their own named holdings
    assert syms == ["BIG", "MID", "SMALL"]                                                    # largest market cap first
    mcaps = [r["mcap_cr"] for r in out["rows"]]
    assert mcaps == sorted(mcaps, reverse=True) and out["count"] == len(out["rows"])
    assert "CHEAP" not in syms and "NOPE" not in syms and "DEBT" not in syms and "TINY" not in syms   # each fails one filter (or has no ROCE)
    assert out["sectors_held"] == sorted(out["sectors_held"])
    for r in out["rows"]:
        assert r["sector_held"] == (r["sector"] in out["sectors_held"])
    # every company that meets the filters is listed: the same match the Stock screener runs
    _t, filters = P.traits_of(t, used)
    assert out["count"] == len([i for i in t.match(filters, {}) if t.symbols[i] not in used])


def test_a_figure_no_holding_has_is_null_and_no_filter():
    rows = [co("B1", 50000, 10, None, None, 12), co("B2", 60000, 12, None, None, 14), co("B3", 70000, 11, None, None, 9), co("OTHER", 55000, 11, 40, 3.0, 12)]
    t = table(rows)
    out = P.build(t, ["B1", "B2", "B3"], {"B1", "B2", "B3"}, "banks")
    assert out["traits"]["roce_pct"] is None and out["traits"]["de"] is None
    assert "roce_min" not in out["screener_link"] and "de_max" not in out["screener_link"]
    assert [r["symbol"] for r in out["rows"]] == ["OTHER"]                                    # three filters only: OTHER's ROCE and debt do not matter


def test_three_largest_holdings_only():
    held = [{"symbol": s, "stakeNow": 2.0, "valueCr": v} for s, v in (("A", 50), ("B", 40), ("C", 30), ("D", 20))]
    held = P._held(held)

    class Ctx:
        role, plan, extra = "member", "basic", {}
    assert P.visible("name", held, Ctx()) == ["A", "B", "C"]                                 # a filed name: the list shows its three largest
    assert P.visible("tracked", held, Ctx()) is None                                          # a tracked investor's holdings: Gold only
    Ctx.plan = "gold"
    assert P.visible("tracked", held, Ctx()) == ["A", "B", "C", "D"]


# ---------------------------------------------------------------- end to end
D = {"asOf": "Sep 2026", "pricesAt": "2026-12-07T10:00:00+00:00", "builtAt": "t", "quarterCover": 0,
     "investors": {"filed-one": {"key": "filed-one", "name": "Filed One", "holdings": [
         {"symbol": s, "stakeNow": 2.0, "valueCr": v, "status": "unchanged"} for s, v in (("H1", 90), ("H2", 80), ("H3", 70), ("H4", 60))]}},
     "tracked": {"investors": {"tracked-one": {"key": "tracked-one", "name": "Tracked One", "holdings": [
         {"symbol": s, "stakeNow": 2.0, "valueCr": v, "move": "unchanged"} for s, v in (("H1", 90), ("H2", 80), ("H3", 70), ("H4", 60))]
         + [{"symbol": "MID", "stakeNow": None, "stakeThen": 2.0, "valueCr": None, "move": "exited"}]}}}}


@pytest.fixture
def wired(app, monkeypatch):  # noqa: F811
    from finlit import superinvestors
    from finlit.screener import api as sapi
    t = table()

    async def fake_table(store, force=False):
        return t

    async def fake_data(_app):
        return D
    monkeypatch.setattr(sapi, "get_table", fake_table)
    monkeypatch.setattr("finlit.screener.data.get_table", fake_table)
    monkeypatch.setattr(superinvestors, "data", fake_data)
    P._flag.update(at=0.0)
    P._cache.clear()
    yield app
    P._flag.update(at=0.0)


async def test_the_flag_is_seeded_on_and_the_status_says_so(wired):
    async with wired.state.store.pool.acquire() as conn:
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'p2_traits'") is True
    async with new_client(wired) as anon:
        r = await anon.get("/api/superinvestors/traits/status")
        assert r.status_code == 200 and r.json() == {"on": True, "adminOnly": False} and "no-store" in r.headers["cache-control"]


async def test_gold_gets_every_holding_and_the_screener_link_shows_the_same_count(wired):
    gold = await signed_in(wired, "traits-gold@example.com", plan="gold")
    r = await gold.get("/api/superinvestors/tracked-one/traits")
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["investor"] == {"key": "tracked-one", "name": "Tracked One", "kind": "tracked"}
    assert b["as_of_filings"] == "2026-09" and b["holdings_used"] == 4 and b["plan_view"] == "all" and b["named_holdings"] == 4
    assert list(b["traits"]) == ["mcap_cr", "pe", "roce_pct", "de", "sales_cagr3_pct"]
    syms = [x["symbol"] for x in b["rows"]]
    assert syms and not set(syms) & {"H1", "H2", "H3", "H4"} and b["count"] == len(syms)
    assert "MID" in syms                                     # a holding no longer named (exited) is not a named holding: it may be listed
    # open the link in the Stock screener: the five filters from its query, and the same holdings left out
    from urllib.parse import parse_qs, urlsplit
    q = {k: float(v[0]) if k != "not_held_by" else v[0] for k, v in parse_qs(urlsplit(b["screener_link"]).query).items()}
    keys = {"mcap": "market_cap", "pe": "pe", "roce": "roce", "de": "debt_to_equity", "sales_cagr3": "sales_cagr_3y"}
    filters = {}
    for k, v in q.items():
        if k == "not_held_by":
            continue
        base, side = k.rsplit("_", 1)
        filters.setdefault(keys[base], {})[side] = v
    body = {"filters": filters, "columns": ["market_cap"], "limit": 100, "funnel": True, "not_held_by": q["not_held_by"]}
    s = await gold.post("/api/screener/query", json=body)
    assert s.status_code == 200, s.text
    sb = s.json()
    assert sb["total"] == b["count"] and [x["symbol"] for x in sb["rows"]] == syms
    # without not_held_by the screener is unchanged: their holdings that meet the filters are back
    plain = (await gold.post("/api/screener/query", json={k: v for k, v in body.items() if k != "not_held_by"})).json()
    assert plain["total"] > b["count"] and all(st["key"] != "held" for st in plain["funnel"])
    assert sb["funnel"][-1] == {"key": "held", "before": plain["total"], "after": b["count"], "missing": 0}
    assert (await gold.post("/api/screener/query", json={**body, "not_held_by": "Bad Slug!"})).status_code == 422


async def test_other_plans_follow_the_page_gate(wired):
    async with new_client(wired) as anon:
        r = await anon.get("/api/superinvestors/tracked-one/traits")
        assert r.status_code == 403 and r.json()["plan"] == "gold"                 # a tracked investor's holdings are Gold only
        r = await anon.get("/api/superinvestors/filed-one/traits")                 # a filed name: its three largest, as the open list shows
        assert r.status_code == 200 and r.json()["holdings_used"] == 3 and r.json()["plan_view"] == "largest_three"
        assert "H4" in [x["symbol"] for x in r.json()["rows"]]                   # a holding that plan does not show is not singled out
        assert (await anon.get("/api/superinvestors/nobody/traits")).status_code == 404


async def test_flag_off_hides_the_part_from_everyone_but_administrators(wired, monkeypatch):
    async with wired.state.store.pool.acquire() as conn:
        await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = 'p2_traits'")
    try:
        P._flag.update(at=0.0)
        gold = await signed_in(wired, "traits-off@example.com", plan="gold")
        assert (await gold.get("/api/superinvestors/traits/status")).json() == {"on": False, "adminOnly": False}
        assert (await gold.get("/api/superinvestors/tracked-one/traits")).status_code == 404
        # the screener ignores not_held_by while the part is off: today's answer
        body = {"filters": {"pe": {"min": 50}}, "columns": ["market_cap"], "limit": 100}
        a = (await gold.post("/api/screener/query", json=body)).json()
        b = (await gold.post("/api/screener/query", json={**body, "not_held_by": "tracked-one"})).json()
        assert a["total"] == b["total"]

        class Admin:
            role = "admin"

        async def as_admin(request):
            return Admin()
        monkeypatch.setattr(P, "current", as_admin)
        assert (await gold.get("/api/superinvestors/traits/status")).json() == {"on": True, "adminOnly": True}
    finally:
        async with wired.state.store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = 'p2_traits'")
        P._flag.update(at=0.0)


def test_no_advice_words_in_the_module():
    src = (Path(P.__file__)).read_text().lower()
    for w in ("buy now", "strong buy", "setup", "breakout", "entry point", "multibagger", "clone", "copy their portfolio"):
        assert w not in src, w
