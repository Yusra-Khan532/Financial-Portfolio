"""Task #656 (F): the nightly fund check ("Data freshness and validation rules"): each rule on its own, then one run against a small database with AMFI's
NAV file served by the test, the report an administrator reads, and the returns the list holds back."""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from finlit import fundcheck as F

D = date(2098, 12, 31)          # a day no other test uses (the clock is fixed at 1 Jan 2099 in conftest)
LIM = dict(F.DEFAULT_LIMITS)


def row(code, nav, day, **kw):
    return {"code": code, "name": f"Fund {code}", "amc": "ZZ House", "nav": nav, "nav_date": day, **kw}


# ====================================================================================== the rules, one at a time

def test_nav_stale_late_and_mismatch_against_amfis_file():
    amfi = {1: (10.2, D), 2: (20.5, D), 3: (30.0, D - timedelta(days=2)), 4: (40.0, D)}
    got = {(f.key, f.rule): f for f in F.check_nav([row(1, 10.0, D - timedelta(days=1)), row(2, 20.0, D), row(3, 30.0, D - timedelta(days=2)), row(4, 40.0, D)], amfi, D, LIM)}
    assert set(got) == {("1", "stale"), ("2", "mismatch"), ("3", "late")}
    s = got[("1", "stale")]
    assert (s.source_value, s.site_value, s.source_date, s.site_date, s.days_stale) == ("10.2", "10", D, D - timedelta(days=1), 1)
    assert got[("2", "mismatch")].source_value == "20.5" and got[("2", "mismatch")].site_value == "20"
    late = got[("3", "late")]   # AMFI itself has the older date: the fund house has not published
    assert late.days_stale == 2 and "not published" in late.note
    assert F.check_nav([row(1, 10.0, D - timedelta(days=1))], {1: (10.2, D)}, D, {**LIM, "nav_days": 1}) == []   # the limit is read from the table


def test_aum_month_value_and_missing():
    q = {"fa": {date(2098, 9, 30): 1000.0}, "fb": {date(2098, 9, 30): 500.0}}
    m = {"fb": {date(2098, 11, 30): 520.0}, "fc": {date(2098, 11, 30): 300.0}}
    a = {"fc": {date(2098, 11, 1): (date(2098, 11, 30), 3.10)}}   # AMFI's month-end, crore: 310 lakh, 3.3% above the fund house's 300
    funds = [{"code": 1, "name": "A", "amc": "H", "family": "fa", "aum_lakh": 1000.0, "aum_asof": date(2098, 9, 30), "aum_kind": "q"},
             {"code": 2, "name": "B", "amc": "H", "family": "fb", "aum_lakh": 500.0, "aum_asof": date(2098, 9, 30), "aum_kind": "q"},
             {"code": 3, "name": "C", "amc": "H", "family": "fc", "aum_lakh": 300.0, "aum_asof": date(2098, 11, 30), "aum_kind": "m"},
             {"code": 4, "name": "D", "amc": "H", "family": "fd", "aum_lakh": None, "aum_asof": None, "aum_kind": None}]
    got = {(f.key, f.rule): f for f in F.check_aum(funds, q, m, a, LIM)}
    assert set(got) == {("2", "stale"), ("3", "mismatch"), ("4", "missing")}
    st = got[("2", "stale")]   # the quarter's average is shown while the fund house's November month-end is published
    assert st.source_date == date(2098, 11, 30) and st.site_date == date(2098, 9, 30) and st.days_stale == 61 and "Nov 2098" in st.note
    mm = got[("3", "mismatch")]
    assert mm.source == F.SRC_AUM_A and mm.source_value == "₹3.10 Cr" and mm.site_value == "₹3.00 Cr" and "3.23%" in mm.note
    assert F.check_aum(funds[2:3], q, m, a, {**LIM, "aum_pct": 5}) == []


def test_ter_missing_and_off_by_more_than_the_limit():
    rows = [row(1, 1, D, ter=None, ter_date=None), row(2, 1, D, ter=0.5, ter_date=D), row(3, 1, D, ter=0.705, ter_date=D), row(4, 1, D, ter=0.9, ter_date=D)]
    own = {2: (0.7, D), 3: (0.7, D)}
    got = {(f.key, f.rule): f for f in F.check_ter(rows, own, LIM)}
    assert set(got) == {("1", "missing"), ("2", "mismatch")}          # 0.005 apart is inside 0.01; no AMFI row for 4: nothing to compare
    assert "Not published yet" in got[("1", "missing")].note
    assert (got[("2", "mismatch")].source_value, got[("2", "mismatch")].site_value) == ("0.7%", "0.5%")


def test_returns_recalculated_and_the_failing_cells_held_back():
    f, hold = F.compare_returns("mf", "7", "X", "H", {"r1y": 12.0, "r3y": 9.0, "r5y": None}, {"r1y": 12.004, "r3y": 9.5, "r5y": 8.0}, D, F.SRC_RET_MF, LIM)
    assert hold == ["r3y"] and [(x.figure, x.source_value, x.site_value) for x in f] == [("r3y", "9.5", "9")]
    f, hold = F.compare_returns("mf", "7", "X", "H", {"r1y": 12.0}, {"r1y": None}, D, F.SRC_RET_MF, LIM)
    assert hold == ["r1y"] and f[0].source_value == "not computable"


def test_etf_price_premium_and_index():
    etfs = [{"symbol": "ZZNIFTY", "isin": "I1", "display_name": "ZZ Nifty 50 ETF", "fund_house": "H", "asset_class": "equity", "scheme_name": "ZZ Nifty 50 ETF",
             "short_name": None, "exchange_name": "ZZ NIFTY 50 ETF", "price": 250.0, "price_date": D, "nav_premium": 0.2, "nav_date": D},
            {"symbol": "MAFANG", "isin": "I2", "display_name": "Mirae Asset NYSE FANG+ ETF", "fund_house": "Mirae Asset", "asset_class": "international",
             "scheme_name": "Mirae Asset NYSE FANG+ ETF", "short_name": None, "exchange_name": "MIRAE ASSET NYSE FANG+ ETF", "price": 130.0,
             "price_date": D - timedelta(days=3), "nav_premium": 68.40, "nav_date": D - timedelta(days=3)}]
    price = F.check_etf_price(etfs, D, LIM)
    assert [(f.key, f.days_stale) for f in price] == [("MAFANG", 3)]
    prem = F.check_premium(etfs, LIM)
    assert [(f.key, f.rule, f.site_value) for f in prem] == [("MAFANG", "review", "+68.40%")]
    idx = F.check_index(etfs, {})
    assert [(f.key, f.site_value) for f in idx] == [("MAFANG", "index not told")] and "international" in idx[0].note


def test_held_only_while_the_figures_are_of_the_day_checked():
    r = {"ret_hold": json.dumps({"date": D.isoformat(), "keys": ["r1y", "r5y"]})}
    assert F.held(r, D, ("r1y", "r3y", "r5y")) == ["r1y", "r5y"]
    assert F.held(r, D.isoformat(), ("r1y",)) == ["r1y"]                       # a row read back from the Redis copy has its date as text
    assert F.held(r, D + timedelta(days=1), ("r1y", "r3y", "r5y")) == []      # worked out again since: shown again
    assert F.held({"ret_hold": None}, D, ("r1y",)) == []


# ====================================================================================== one run against a database

CODES = [965601, 965602, 965603, 965604, 965605, 965606]
SYMS = ["ZZ656N", "ZZ656G"]


@pytest.fixture
async def store():
    from finlit.config import Settings
    from finlit.store import Store
    s = Settings(finedge_api_key="t", finedge_mode="fixtures", database_url=os.getenv("TEST_DATABASE_URL", "postgresql://finlit:finlit@localhost:5432/finlit_test"),
                 redis_url=os.getenv("TEST_REDIS_URL", "redis://localhost:6379/15"))
    try:
        st = await Store.connect(s, migrate=True)
    except Exception as exc:  # pragma: no cover
        pytest.skip(f"postgres/redis not available: {exc}")

    async def clean(c):
        await c.execute("DELETE FROM mf_history WHERE code = ANY($1::int[])", CODES)
        await c.execute("DELETE FROM mf_schemes WHERE code = ANY($1::int[])", CODES)
        await c.execute("DELETE FROM etf_funds WHERE symbol = ANY($1::text[])", SYMS)
        await c.execute("DELETE FROM fund_check_findings WHERE key = ANY($1::text[])", [str(c_) for c_ in CODES] + SYMS)
    async with st.pool.acquire() as c:
        await clean(c)
    yield st
    async with st.pool.acquire() as c:
        await clean(c)
    await st.close()


def navall(rows):
    head = "Scheme Code;ISIN Div Payout/ ISIN Growth;ISIN Div Reinvestment;Scheme Name;Plan;Option;Net Asset Value;Date\n\nOpen Ended Schemes(Equity Scheme - Large Cap Fund)\n\nZZ Mutual Fund\n\n"
    return head + "\n".join(f"{c};{i};-;ZZ Fund {c};Direct;Growth;{n};{d:%d-%b-%Y}" for c, i, n, d in rows) + "\n"


async def seed(store):
    from finlit import mf
    days = [(D - timedelta(days=i)).toordinal() for i in range(800, -1, -1)]
    navs = [10 * (1.0004 ** k) for k in range(len(days))]
    again = F.recalc_mf(days, navs, True)
    async with store.pool.acquire() as c:
        q = ("INSERT INTO mf_schemes (code, name, isin, amc, scheme_type, category, plan, option_class, option_label, family, nav, nav_date, active, has_hist, "
             "r1y, r3y, r5y, metrics_date, ter, ter_date) VALUES ($1,$2,$3,'ZZ House','Open Ended','Equity Scheme - Large Cap Fund','Direct','Growth','Growth',$4,$5,$6,true,$7,$8,$9,NULL,$10,$11,$12)")
        await c.execute(q, 965601, "ZZ Behind Fund", "INFZZ6560101", "zz1", 10.0, D - timedelta(days=1), False, None, None, None, None, None)
        await c.execute(q, 965602, "ZZ Wrong Nav Fund", "INFZZ6560201", "zz2", 20.0, D, False, None, None, None, 0.5, D)
        await c.execute(q, 965603, "ZZ Held Fund", "INFZZ6560301", "zz3", navs[-1], D, True, again["1y"] + 5, again["3y"], D, 0.6, D)
        for code in (965604, 965605, 965606):
            await c.execute(q, code, f"ZZ Fine Fund {code}", f"INFZZ{code}1", f"zz{code}", 30.0, D, False, None, None, None, 0.4, D)
        await c.execute("INSERT INTO mf_history (code, n, d0, d1, blob, complete, source) VALUES ($1, $2, $3, $4, $5, true, 'amfi')",
                        965603, len(days), date.fromordinal(days[0]), D, mf.pack_series(days, navs))
        e = ("INSERT INTO etf_funds (symbol, isin, instrument_key, exchange_name, display_name, scheme_name, fund_house, category, asset_class, price, price_date, "
             "nav, nav_date, nav_premium, ret_1y, ret_3y, ret_5y) VALUES ($1,$2,$3,$4,$5,$5,'ZZ House',$6,$7,$8,$9,$10,$11,$12,$13,NULL,NULL)")
        edays = [D - timedelta(days=i) for i in range(400, -1, -1)]
        closes = [100 * (1.0003 ** k) for k in range(len(edays))]
        from finlit.etf import build_metrics
        r1 = build_metrics(edays, closes)["ret_1y"]
        await c.execute(e, "ZZ656N", "INFZZ656N001", "NSE_EQ|INFZZ656N001", "ZZ NIFTY 50 ETF", "ZZ Nifty 50 ETF", "equity_index", "equity", closes[-1], D,
                        closes[-1], D, 0.1, r1 + 2)
        await c.execute(e, "ZZ656G", "INFZZ656G001", "NSE_EQ|INFZZ656G001", "ZZ GOLD ETF", "ZZ Gold ETF", "gold", "gold", 130.0, D - timedelta(days=3),
                        77.2, D - timedelta(days=3), 68.40, None)
        await c.execute("INSERT INTO etf_history (symbol, dates, closes) VALUES ($1, $2::date[], $3::float8[])", "ZZ656N", edays, closes)
    return navall([(965601, "INFZZ6560101", 10.2, D), (965602, "INFZZ6560201", 20.5, D), (965603, "INFZZ6560301", navs[-1], D),
                   (965604, "INFZZ9656041", 30.0, D), (965605, "INFZZ9656051", 30.0, D), (965606, "INFZZ9656061", 30.0, D)])


async def test_one_run_writes_the_report_and_holds_back_the_returns_that_fail(store):
    from finlit import mf
    from finlit.etf import row_view
    from finlit.fundcheck_api import report
    text = await seed(store)
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=text)))
    out = await F.run(store, client=client)
    await client.aclose()
    assert out["status"] == "ok" and out["held"]["schemes"] >= 1 and out["held"]["etfs"] >= 1
    async with store.pool.acquire() as c:
        got = {(r["key"], r["figure"], r["rule"]): dict(r) for r in await c.fetch("SELECT * FROM fund_check_findings WHERE key = ANY($1::text[])",
                                                                                   [str(x) for x in CODES] + SYMS)}
        hold = await c.fetchval("SELECT ret_hold FROM mf_schemes WHERE code = 965603")
        row3 = await c.fetchrow(f"SELECT {mf.LIST_COLS} FROM mf_schemes WHERE code = 965603")  # nosec B608 - test
        etf_row = dict(await c.fetchrow("SELECT * FROM etf_funds WHERE symbol = 'ZZ656N'"))
        runs = await c.fetchval("SELECT count(*) FROM fund_check_runs")
    assert got[("965601", "nav", "stale")]["days_stale"] == 1 and got[("965601", "nav", "stale")]["source_value"] == "10.2"
    assert got[("965602", "nav", "mismatch")]["site_value"] == "20"
    assert ("965601", "ter", "missing") in got and ("965604", "ter", "missing") not in got
    assert ("965603", "r1y", "mismatch") in got and ("965603", "r3y", "mismatch") not in got
    assert json.loads(hold) == {"date": D.isoformat(), "keys": ["r1y"]}
    item = mf.list_item(row3)   # the list leaves the held return out, with the reason
    assert item["r1y"] is None and item["retHeld"] == ["r1y"] and item["nav"] is not None and "Held back" in item["retHeldWhy"]
    v = row_view(etf_row)
    assert v["ret1y"] is None and "Held back" in v["why"]["ret_1y"]
    assert got[("ZZ656G", "premium", "review")]["site_value"] == "+68.40%"
    assert ("ZZ656G", "index", "missing") in got and ("ZZ656N", "index", "missing") not in got
    assert got[("ZZ656G", "price", "stale")]["days_stale"] == 3
    assert runs >= 1
    rep = await report(store.pool, figure="nav", q="ZZ")
    assert rep["latest"]["findings"] == out["findings"] and {r["key"] for r in rep["rows"]} >= {"965601", "965602"}
    assert all(r["figure"] == "nav" for r in rep["rows"]) and rep["limits"] and rep["runs"][0]["counts"]
    assert next(r for r in rep["rows"] if r["key"] == "965601")["link"] == "/funds/965601"
    # a second run keeps the date a failure was first seen, and the hold goes once the figures are right
    async with store.pool.acquire() as c:
        await c.execute("UPDATE fund_check_findings SET first_seen = $1 WHERE key = '965601' AND figure = 'nav'", D - timedelta(days=5))
        right = await c.fetchval("SELECT r1y FROM mf_schemes WHERE code = 965603") - 5
        await c.execute("UPDATE mf_schemes SET r1y = $1 WHERE code = 965603", right)
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(200, text=text)))
    await F.run(store, client=client)
    await client.aclose()
    async with store.pool.acquire() as c:
        assert await c.fetchval("SELECT first_seen FROM fund_check_findings WHERE key = '965601' AND figure = 'nav'") == D - timedelta(days=5)
        assert await c.fetchval("SELECT ret_hold FROM mf_schemes WHERE code = 965603") is None


async def test_amfi_not_reachable_still_checks_the_rest(store):
    await seed(store)
    client = httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(404, text="not here")))   # a 4xx is not retried
    try:
        out = await F.run(store, client=client)
    finally:
        await client.aclose()
    assert out["status"] == "partial"
    async with store.pool.acquire() as c:
        run = json.loads(await c.fetchval("SELECT checked FROM fund_check_runs ORDER BY run_at DESC LIMIT 1"))
        keys = {(r["key"], r["figure"]) for r in await c.fetch("SELECT key, figure FROM fund_check_findings")}
    assert "not read" in run["nav"]["why"] and ("ZZ656G", "premium") in keys and ("965601", "nav") not in keys


def test_the_job_route_and_command_are_registered():
    from finlit.jobs.registry import by_name
    j = by_name()["fund-checks"]
    assert j.args == ("check-funds",) and j.group == "funds" and set(j.prerequisites) == {"mf", "facts", "portfolios"} and j.nightly_inputs
    root = Path(__file__).resolve().parents[1]
    assert 'add_parser("check-funds"' in (root / "finlit/worker.py").read_text()
    assert "finlit.fundcheck_api" in (root / "finlit/api.py").read_text()
    assert "242_fund_checks.sql" in os.listdir(root / "finlit/migrations")


def test_an_etf_without_an_expense_ratio_says_not_published_yet():
    from finlit.etf import _with_ter
    out = _with_ter({"isin": "INFZZ0000001", "why": {}}, {})
    assert out["ter"] is None and out["why"]["ter"].startswith("Not published yet. ") and "AMFI" in out["why"]["ter"]
