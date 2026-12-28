"""Task #675 (launch pipeline L9): the three nightly data checks (finlit/datachecks.py).

Every company and fund here is made up (ZZ... symbols, codes from 9900001, round figures) and exists only in the test database. The second source for
quarterly results is a fake Upstox client; no network call is made. The checks only read: the test also proves no stored figure changes.
"""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import datachecks as DC
from finlit.jobs.registry import LIMIT_POLICY
from test_integration import store  # noqa: F401  (fixture)
from test_jobs_registry import FRI, JOBS, runs_near

DAY = date(2026, 12, 18)
LAST = date(2026, 12, 17)          # the newest trading day both stores hold
IST = timezone(timedelta(hours=5, minutes=30))
BUILT = datetime(2026, 12, 17, 20, 0, tzinfo=IST)
ACT = date(2026, 10, 19)           # the made-up split and bonus day (within the year)


# ------------------------------------------------------------------ pure

def test_action_factors_read_bonus_and_split_ratios():
    assert DC.action_factor("bonus", "1:1") == 2.0 and DC.action_factor("bonus", "3:2") == 2.5 and DC.action_factor("bonus", "1:10") == 1.1
    assert DC.action_factor("split", "10:2") == 5.0 and DC.action_factor("split", "1:5") == 5.0 and DC.action_factor("split", "2-for-1") == 2.0
    assert DC.action_factor("split", None) is None and DC.action_factor("bonus", "nil") is None


def test_sources_close_market_cap_and_quarter():
    v = {"exchange": {"day": LAST, "close": 505.0, "exch": "NSE"}, "stored_close_on": 505.0, "market_cap": 5050.0, "shares_cr": 10.0,
         "quarter": {"periodEnd": "2026-09-30", "revenue": 80.0, "totalIncome": 110.0, "netProfit": 12.0}}
    assert DC.check_sources("ZZA", v, {"periodEnd": "2026-09-30", "totalIncome": 110.5, "netProfit": 12.2}) == ([], [])   # never against our revenue of 80
    f, _ = DC.check_sources("ZZB", {**v, "stored_close_on": 520.0}, {"periodEnd": "2026-09-30", "totalIncome": 130.0, "netProfit": 12.0})
    assert [(x["field"], x["level"]) for x in f] == [("close", "red"), ("totalIncome", "red")]
    assert f[1]["message"].startswith("ZZB total income, quarter to 2026-09-30: FinLit ₹110.00 Cr, Upstox ₹130.00 Cr")   # which figure is compared
    assert "FinLit ₹520.00, the exchange (NSE) ₹505.00, 2.97% apart" in f[0]["message"]
    f, _ = DC.check_sources("ZZC", {**v, "market_cap": 8000.0}, None)
    assert [(x["field"], x["level"]) for x in f] == [("marketCap", "amber")]
    _, skipped = DC.check_sources("ZZC", v, None)
    assert skipped == ["ZZC quarter: no Upstox token on the server, so no second source for quarterly results"]
    _, skipped = DC.check_sources("ZZE", {**v, "exchange": None}, {"why": "the second source sent no quarterly results"})
    assert skipped[0].startswith("ZZE close: the exchange's candles hold no close") and skipped[-1] == "ZZE quarter: the second source sent no quarterly results"
    _, skipped = DC.check_sources("ZZF", v, {"periodEnd": "2026-06-30", "totalIncome": 1.0, "netProfit": 1.0})   # different quarters: never compared
    assert skipped == ["ZZF quarter: FinLit's latest is 2026-09-30, the second source's 2026-06-30"]


async def test_a_close_that_is_the_last_trade_says_so_and_names_its_day():
    # Moldtek Technologies on 24 Dec 2026: NSE close 73.31, BSE close 73.26, BSE last trade 74.66 (the exchanges' own files); FinLit's stored close was 74.66
    from finlit import eod_bhav
    head = "TradDt,FinInstrmTp,FinInstrmId,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,LastPric,TtlTradgVol"
    files = {"NSE": f"{head}\n2026-12-24,STK,1,ZZM,EQ,74,75,73,73.31,73.40,28242\n", "BSE": f"{head}\n2026-12-24,STK,590000,ZZM,B,74,75,73,73.26,74.66,1955\n"}

    async def get(url, referer):
        return (200, files["BSE"].encode()) if "/BSE_CM" in url or "BhavCopy_BSE" in url else (200, files["NSE"].encode())
    lasts = await eod_bhav.last_trades(date(2026, 12, 24), get)
    assert lasts == {"NSE": {"ZZM": 73.4}, "BSE": {"590000": 74.66}}
    v = {"exchange": {"day": date(2026, 12, 24), "close": 73.31, "exch": "NSE"}, "stored_close_on": 74.66}
    codes = {"ZZM": {"NSE": "ZZM", "BSE": "590000"}}
    f, _ = DC.check_sources("ZZM", v, None)
    DC.explain_closes(f, lasts, codes)
    assert f[0]["kind"] == "last trade, not the close" and f[0]["day"] == "2026-12-24" and "2026-12-24" in f[0]["message"]
    assert f[0]["message"].endswith("Ours is BSE's last trade of that day, not the close")
    f, _ = DC.check_sources("ZZM", {**v, "stored_close_on": 74.0}, None)
    DC.explain_closes(f, lasts, codes)
    assert "kind" not in f[0], "neither exchange's last trade: nothing is claimed"

    async def refused(url, referer):
        return 403, b""
    assert await eod_bhav.last_trades(date(2026, 12, 24), refused) == {}


def test_every_name_is_kept_up_to_a_hundred():
    from finlit import integrity
    names = [f"ZZ{i}: shows 1, the provider has 2" for i in range(130)]
    c = integrity.make_check("price", 5000, names)
    assert c["examples"] == names[:5] and c["all"] == names[:100] and c["bad"] == 130
    fs = [DC.finding("sources", f"ZZ{i}", "close", "red", "x") for i in range(130)]
    s = DC.summarise("sources", 200, fs, [f"part {i}" for i in range(130)])
    assert len(s["findings"]) == len(s["notChecked"]) == 100 and s["bad"] == 130 and "130 parts not checked" in s["message"]


def test_split_or_bonus_adjusted_correctly_passes_and_unadjusted_is_red():
    good = {"raw_before": 1000.0, "raw_after": 200.0, "stored_before": 200.0, "stored_after": 201.0, "eps_per_profit_before": 0.1, "eps_per_profit_after": 0.1,
            "page_high52": 210.0, "history_high52": 205.0, "within_year": True}
    assert DC.check_action("ZZS", {"date": "2026-10-19", "type": "split", "ratio": "10:2"}, good) == ([], None, "5x from the stored ratio")
    bad = {"raw_before": 800.0, "raw_after": 400.0, "stored_before": 800.0, "stored_after": 400.0, "eps_per_profit_before": 2.0, "eps_per_profit_after": 1.0,
           "page_high52": 820.0, "history_high52": 410.0, "within_year": True}
    f, why, _ = DC.check_action("ZZU", {"date": "2026-10-19", "type": "bonus", "ratio": "1:1"}, bad)
    assert why is None and [x["field"] for x in f] == ["priceHistory", "perShare", "page52wHigh"] and {x["level"] for x in f} == {"red"}
    # the exchange's own closes jump by another size: reported as not checkable, never as a FinLit fault
    f, why, how = DC.check_action("ZZX", {"date": "2026-10-19", "type": "split", "ratio": "1:5"}, {**good, "raw_before": 400.0})
    assert f == [] and how is None and "the exchange's own closes moved 2.00x, neither 5x nor 1x" in why
    # they do not jump at all: the exchange's history was loaded again, already adjusted, and FinLit's must be too
    split = {"date": "2026-10-19", "type": "split", "ratio": "1:5"}
    assert DC.check_action("ZZX", split, {**good, "raw_before": 200.0})[:2] == ([], None)
    f, _, _ = DC.check_action("ZZX", split, {**good, "raw_before": 200.0, "stored_before": 1000.0})
    assert [x["field"] for x in f] == ["priceHistory"]
    # a fall of its size on another day near the recorded one is not hidden by the quiet recorded day
    f, _, _ = DC.check_action("ZZX", split, {**good, "steepest_fall": {"day": "2026-10-22", "jump": 4.9}})
    assert [x["field"] for x in f] == ["priceHistory"] and "4.90x on 2026-10-22" in f[0]["message"]
    assert "too small" in DC.check_action("ZZY", {"date": "2026-10-19", "type": "bonus", "ratio": "1:10"}, good)[1]


BONUS = {"date": "2026-10-19", "type": "bonus", "ratio": None}      # as the provider sends it: without a ratio
QUIET = {"raw_before": 201.0, "raw_after": 200.0, "stored_before": 201.0, "stored_after": 200.0, "eps_per_profit_before": 0.1, "eps_per_profit_after": 0.1}


def test_an_action_without_a_ratio_says_how_its_size_is_known_or_is_not_checked():
    # from the exchange's price jump; the unadjusted history is caught
    f, why, how = DC.check_action("ZZU", BONUS, {**QUIET, "raw_before": 410.0, "stored_before": 410.0})
    assert why is None and how == "2x from the exchange's price jump" and [x["field"] for x in f] == ["priceHistory"] and "(2x, from the exchange's price jump)" in f[0]["message"]
    assert DC.check_action("ZZU", BONUS, {**QUIET, "raw_before": 410.0}) == ([], None, "2x from the exchange's price jump")
    # from the share count, with the EPS still on the old count
    f, _, how = DC.check_action("ZZU", BONUS, {**QUIET, "shares_jump": 2.01, "eps_per_profit_before": 0.2})
    assert how == "2x from the share count" and [x["field"] for x in f] == ["perShare"]
    # from the dividend the provider adjusted
    assert DC.check_action("ZZU", BONUS, {**QUIET, "shares_jump": 1.0, "dividend_factor": 2.0}) == ([], None, "2x from the adjusted dividend before it")
    # nothing shows it, or only an odd size (1.75 is near no usual split or bonus): not checked, with the reason, never "fine"
    for v in ({}, {"shares_jump": 1.0, "dividend_factor": 1.0}, {"raw_before": 350.0}, {"shares_jump": 1.75}):
        f, why, how = DC.check_action("ZZU", BONUS, {**QUIET, **v})
        assert f == [] and how is None and "no ratio is stored, and neither" in why


def test_the_size_from_dividends_and_shares():
    div = lambda day, amount, adjusted: {"date": day, "type": "final_dividend", "amount": amount, "adjustedAmount": adjusted}
    bonus = {"date": "2026-10-19", "type": "bonus", "ratio": None}
    when = date(2026, 10, 19)
    assert DC.dividend_factor({"actions": [bonus, div("2026-08-01", 10.0, 5.0)]}, when) == 2.0
    assert DC.dividend_factor({"actions": [bonus, div("2026-11-01", 3.0, 3.0), div("2026-08-01", 10.0, 5.0)]}, when) == 2.0
    later = {"date": "2026-12-01", "type": "split", "ratio": None}
    assert DC.dividend_factor({"actions": [later, bonus, div("2026-08-01", 10.0, 1.0)]}, when) is None                      # both in one figure
    assert DC.dividend_factor({"actions": [later, div("2026-11-01", 5.0, 1.0), bonus, div("2026-08-01", 10.0, 1.0)]}, when) == 2.0
    earlier = {"date": "2026-09-01", "type": "split", "ratio": None}
    assert DC.dividend_factor({"actions": [bonus, earlier, div("2026-08-01", 10.0, 1.0)]}, when) is None
    assert DC.dividend_factor({"actions": [bonus]}, when) is None and DC.dividend_factor(None, when) is None
    q = {"quarterly": {"pl": {"periodEnds": ["2026-09-30", "2026-12-31"], "rows": {"diluted_shares_cr": [10.0, 20.0]}}}}
    assert DC.share_jump(q, when) == 2.0 and DC.share_jump({}, when) is None


def test_a_bonus_and_a_split_on_one_day_are_one_action():
    ev = lambda a, b: {"actions": [{"date": "2026-10-19", "type": "bonus", "ratio": a}, {"date": "2026-10-19", "type": "split", "ratio": b}]}
    assert DC.recent_actions(ev("4:1", "2:1"), DAY) == [{"date": "2026-10-19", "type": "bonus and split", "ratio": None, "factor": 10.0}]
    assert DC.recent_actions(ev(None, "2:1"), DAY)[0]["factor"] is None


def test_dates_company_and_fund():
    summ = {"dataQuality": {"priceAsOf": LAST.isoformat(), "fundamentalsAsOf": "Mar 2026"}, "meta": {"generatedAt": BUILT.isoformat()}}
    v = {"summary": summ, "summary_at": BUILT, "newest_close_day": LAST, "close_day_at_build": LAST, "financials_fy": "Mar 2026", "lastmod": datetime(2026, 12, 15, tzinfo=IST)}
    assert DC.check_dates_company("ZZA", v, DAY) == []
    ahead = {**v, "summary": {**summ, "dataQuality": {**summ["dataQuality"], "priceAsOf": DAY.isoformat()}}}
    assert [(x["field"], x["level"]) for x in DC.check_dates_company("ZZD", ahead, DAY)] == [("priceAsOf", "red")]
    old = {**v, "lastmod": datetime(2026, 11, 1, tzinfo=IST), "financials_fy": "Mar 2025"}
    assert [(x["field"], x["level"]) for x in DC.check_dates_company("ZZG", old, DAY)] == [("fundamentalsAsOf", "red"), ("sitemapLastmod", "amber")]
    assert DC.check_dates_company("ZZH", {**v, "lastmod": datetime(2026, 12, 25, tzinfo=IST)}, DAY)[0]["message"] == "ZZH: the sitemap's lastmod 2026-12-25 is in the future"
    ok = {"nav_date": LAST, "d1": LAST, "prev_date": LAST - timedelta(days=1), "metrics_date": LAST}
    assert DC.check_dates_fund(9900001, ok) == []
    assert [x["level"] for x in DC.check_dates_fund(9900002, {**ok, "d1": LAST - timedelta(days=9)})] == ["amber"]
    assert [x["field"] for x in DC.check_dates_fund(9900003, {**ok, "d1": DAY, "prev_date": LAST, "metrics_date": DAY})] == ["navDate", "prevDate", "returnsDate"]


def test_levels_and_the_empty_run():
    assert DC.summarise("dates", 0, [], [])["level"] == "amber"              # nothing could be checked: worth a look
    s = DC.summarise("sources", 3, [DC.finding("sources", "ZZB", "close", "red", "m")], ["x"])
    assert (s["level"], s["bad"], s["message"]) == ("red", 1, "3 checked, 1 with a difference; 1 parts not checked")
    assert DC.overall([s, DC.summarise("dates", 2, [], [])]) == "red"


def test_the_job_runs_once_a_night_in_the_audit_lane_with_a_time_limit():
    j = JOBS["data-checks"]
    assert list(j.argv[-3:]) == ["audit-data-checks", "--max-minutes", "6"] and j.max_runtime_min == 12 and j.cls == "audit" and "data-checks" in LIMIT_POLICY
    assert [w.window for w in j.windows] == ["NIGHT"] and j.daily_at is None and j.interval_min is None
    assert runs_near("data-checks", FRI, (23, 30), 24)


# ------------------------------------------------------------------ the database: a full run on made-up data

class FakeUpstox:
    """A second source that answers from made-up quarters (Rs crore, Upstox's payload shape). It never reaches the network."""
    enabled = True

    def __init__(self, quarters):
        self.quarters, self.calls = quarters, 0

    async def resolve(self, symbol, names, isin=None):
        self.calls += 1
        return {"isin": isin or f"INE{symbol}", "key": f"NSE_EQ|{symbol}", "symbol": symbol} if symbol in self.quarters else None

    async def statement(self, isin, kind, statement, period):
        self.calls += 1
        sym = isin.replace("INE", "")
        rev, np_ = self.quarters.get(sym, (None, None))
        return {"income_statement": [{"category": "revenue", "history": [{"period": "Sep 2026", "value": rev}]},
                                     {"category": "net_profit", "history": [{"period": "Sep 2026", "value": np_}]}]} if rev is not None else {}


def summary(price_as_of, high=None):
    return {"dataQuality": {"priceAsOf": price_as_of, "fundamentalsAsOf": "Mar 2026", "statement": "consolidated"},
            "meta": {"generatedAt": BUILT.isoformat()}, "range52": {"high": high}}


def financials(eps=(1.0, 1.2)):
    return {"unit": "Cr", "yearly": {"pl": {"periods": ["Mar 2025", "Mar 2026"], "rows": {"diluted_shares_cr": [10.0, 10.0]}}},
            "quarterly": {"pl": {"periodEnds": ["2026-06-30", "2026-09-30"], "rows": {"revenue": [70.0, 80.0], "total_income": [100.0, 110.0], "net_profit": [10.0, 12.0], "eps": list(eps)}}}}


COMPANIES = {   # symbol -> (stored close on LAST, exchange close on LAST, listing market cap, page price date)
    "ZZA": (505.0, 505.0, 5050.0, LAST.isoformat()),
    "ZZB": (520.0, 505.0, 5200.0, LAST.isoformat()),   # FinLit's close differs from the exchange's: red
    "ZZC": (505.0, 505.0, 8000.0, LAST.isoformat()),   # market cap far from close x shares: amber
    "ZZD": (505.0, 505.0, 5050.0, DAY.isoformat()),    # the page claims a price date FinLit holds no close for: red
}


async def _load(st):
    async with st.pool.acquire() as conn:
        await _wipe_conn(conn)
        for sym, (stored, exch, mcap, as_of) in COMPANIES.items():
            await conn.execute("INSERT INTO companies(symbol, name, updated_at) VALUES ($1, $2, $3)", sym, f"Made Up {sym} Ltd", datetime(2026, 12, 15, tzinfo=IST))
            await conn.execute("INSERT INTO scores(symbol, statement, model) VALUES ($1, 'consolidated', 'v1')", sym)
            for sec, body in (("summary", summary(as_of)), ("financials", financials())):
                await conn.execute("INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, 'x', $4)",
                                   sym, sec, json.dumps(body), BUILT)
            await conn.execute("INSERT INTO price_daily(symbol, day, close) VALUES ($1, $2, $3), ($1, $4, $5)", sym, LAST - timedelta(days=1), stored, LAST, stored)
            await conn.execute("INSERT INTO daily_candles(symbol, day, close, exch) VALUES ($1, $2, $3, 'NSE')", sym, LAST, exch)
            await conn.execute("INSERT INTO listing_quotes(symbol, price, market_cap) VALUES ($1, $2, $3)", sym, stored, mcap)
            await conn.execute("INSERT INTO company_classification(symbol, isin, rule_version) VALUES ($1, $2, 1)", sym, f"INE{sym}")
        # a 1:5 split adjusted in the history and EPS but not in the page's 52-week high, and a 1:1 bonus adjusted nowhere (history, EPS; its page high
        # matches its own unadjusted history, so the page check stays quiet there)
        for sym, kind, ratio, raw, stored, eps, high in (("ZZS", "split", "10:2", (1000.0, 200.0), (200.0, 200.0), (0.1, 0.1), 1010.0),
                                                         ("ZZU", "bonus", "1:1", (800.0, 400.0), (800.0, 400.0), (2.0, 1.0), 820.0)):
            await conn.execute("INSERT INTO companies(symbol, name, updated_at) VALUES ($1, $2, $3)", sym, f"Made Up {sym} Ltd", datetime(2026, 12, 15, tzinfo=IST))
            events = {"actions": [{"date": ACT.isoformat(), "type": kind, "ratio": ratio}, {"date": "2020-01-01", "type": "split", "ratio": "2:1"}]}
            fin = financials()
            fin["quarterly"]["pl"] = {"periodEnds": ["2026-09-30", "2026-12-31"], "rows": {"eps": [eps[0] * 10, eps[1] * 10], "net_profit": [10.0, 10.0]}}
            for sec, body in (("events", events), ("financials", fin), ("summary", summary(LAST.isoformat(), high))):
                await conn.execute("INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', $2, $3, 'x', $4)",
                                   sym, sec, json.dumps(body), BUILT)
            await conn.execute("INSERT INTO daily_candles(symbol, day, close, exch) VALUES ($1, $2, $3, 'NSE'), ($1, $4, $5, 'NSE')",
                               sym, ACT - timedelta(days=3), raw[0], ACT, raw[1])
            await conn.execute("INSERT INTO price_daily(symbol, day, close) VALUES ($1, $2, $3), ($1, $4, $5)", sym, ACT - timedelta(days=3), stored[0], ACT, stored[1])
        for code, nav, d1, prev, ret in ((9900001, LAST, LAST, LAST - timedelta(days=1), LAST), (9900002, LAST, LAST - timedelta(days=1), LAST, LAST)):
            await conn.execute("INSERT INTO mf_schemes(code, name, amc, scheme_type, category, plan, option_class, family, nav, nav_date, prev_date, metrics_date) "
                               "VALUES ($1, 'Made Up Fund', 'Made Up AMC', 'Open Ended', 'Equity Scheme - Flexi Cap Fund', 'Direct', 'Growth', 'zz', 10, $2, $3, $4)",
                               code, nav, prev, ret)
            await conn.execute("INSERT INTO mf_history(code, n, d0, d1, blob) VALUES ($1, 1, $2, $2, ''::bytea)", code, d1)


async def _wipe_conn(conn):
    await conn.execute("DELETE FROM mf_meta WHERE key = $1", DC.META_LAST)
    for t in ("snapshots", "price_daily", "daily_candles", "listing_quotes", "company_classification", "scores", "companies"):
        await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZ%'")  # nosec B608 - fixed table names
    await conn.execute("DELETE FROM mf_schemes WHERE code >= 9900000")


@pytest.mark.integration
async def test_a_full_run_on_made_up_data_reports_and_changes_nothing(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(DC, "FUND_SQL", DC.FUND_SQL.replace("WHERE s.active", "WHERE s.active AND s.code >= 9900000"))   # only the made-up funds
    from finlit import eod_bhav
    asked = []

    async def lasts(day, get=None):
        asked.append(day)
        return {"NSE": {"ZZB": COMPANIES["ZZB"][0]}}
    monkeypatch.setattr(eod_bhav, "last_trades", lasts)          # never the exchanges themselves
    await _load(store)
    async with store.pool.acquire() as conn:
        await conn.execute("UPDATE companies SET nse_code = 'ZZB' WHERE symbol = 'ZZB'")
    try:
        async with store.pool.acquire() as conn:
            before = [tuple(r) for r in await conn.fetch("SELECT symbol, day, close FROM price_daily WHERE symbol LIKE 'ZZ%' ORDER BY 1, 2")]
        up = FakeUpstox({"ZZA": (110.0, 12.0), "ZZB": (130.0, 12.0), "ZZC": (110.0, 12.0)})
        res = await DC.run(store, up, DAY)
        by = {c["key"]: c for c in res["checks"]}
        assert res["level"] == "red" and res["date"] == "2026-12-18" and res["readOnly"] and res["secondSource"] == "Upstox quarterly results"

        src = {(f["symbol"], f["field"]): f["level"] for f in by["sources"]["findings"]}
        assert src == {("ZZB", "close"): "red", ("ZZB", "totalIncome"): "red", ("ZZC", "marketCap"): "amber"}
        (late,) = [f for f in by["sources"]["findings"] if f["field"] == "close"]
        assert late["kind"] == "last trade, not the close" and asked == [LAST]
        assert by["sources"]["checked"] == 4                                     # every made-up company with a score row (a full report)
        assert any(s.startswith("ZZD quarter: the second source does not list") for s in by["sources"]["notChecked"])

        act = {(f["symbol"], f["field"]) for f in by["actions"]["findings"]}
        assert act == {("ZZU", "priceHistory"), ("ZZU", "perShare"), ("ZZS", "page52wHigh")} and by["actions"]["checked"] == 2
        assert by["actions"]["level"] == "red"
        assert by["actions"]["message"] == "2 checked, 2 with a difference; sizes known from the stored ratio (2)" and len(by["actions"]["howKnown"]) == 2

        dates = {(f["symbol"], f["field"]): f["level"] for f in by["dates"]["findings"]}
        assert dates == {("ZZD", "priceAsOf"): "red", ("fund 9900002", "prevDate"): "red"}

        # stored for Console > Data health, the same draw repeats on the same date, and nothing stored changed
        assert (await DC.last_result(store.pool))["checks"] == json.loads(json.dumps(res["checks"], default=str))
        again = await DC.run(store, up, DAY)
        assert [c["findings"] for c in again["checks"]] == [c["findings"] for c in res["checks"]]
        async with store.pool.acquire() as conn:
            assert [tuple(r) for r in await conn.fetch("SELECT symbol, day, close FROM price_daily WHERE symbol LIKE 'ZZ%' ORDER BY 1, 2")] == before
        assert "ZZB close on 2026-12-17" in DC.alert_text(res)

        # without an Upstox token the quarter lines say so; the other checks still run
        none = await DC.run(store, None, DAY)
        nby = {c["key"]: c for c in none["checks"]}
        assert ("ZZB", "totalIncome") not in {(f["symbol"], f["field"]) for f in nby["sources"]["findings"]} and none["secondSource"] is None
        assert sum("no Upstox token" in s for s in nby["sources"]["notChecked"]) == 4
    finally:
        async with store.pool.acquire() as conn:
            await _wipe_conn(conn)
