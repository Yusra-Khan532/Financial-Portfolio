"""Data-freshness invariants and the value self-checks (canary), with synthetic data and a fake clock."""
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit.jobs import canary, freshness as fr
from finlit.jobs.signals import RedisSignals, clear_credential, mark_credential_refused, report_refused
from jobs_fakes import ist
from test_integration import ingested, make_settings, store  # noqa: F401

FRI = date(2026, 10, 30)
MON = date(2026, 11, 2)


def test_expected_session_follows_the_weekday_rule_and_a_found_holiday_lowers_it():
    assert fr.effective_expected(ist(2026, 10, 30, 17, 0), None) == FRI
    assert fr.effective_expected(ist(2026, 10, 30, 12, 0), None) == date(2026, 10, 29)          # before 16:00 the session is not complete
    assert fr.effective_expected(ist(2026, 10, 31, 10, 0), None) == FRI                          # Saturday: Friday's
    assert fr.effective_expected(ist(2026, 11, 2, 17, 0), date(2026, 10, 30)) == FRI             # Monday was a holiday: the technicals job found Friday as the newest
    assert fr.effective_expected(ist(2026, 11, 2, 17, 0), date(2026, 11, 5)) == MON              # a target can never raise the expectation


def test_a_session_dataset_is_fresh_late_then_stale_and_never_blames_the_job_before_the_data_is_due():
    j = lambda actual, now, **k: fr.judge_session("x", "X", ["job"], actual, FRI, now, 1.0, 10.0).status   # noqa: E731
    assert j(FRI, ist(2026, 10, 30, 20, 0)) == "fresh"
    assert j(date(2026, 10, 29), ist(2026, 10, 30, 17, 0)) == "fresh"                              # today's bar is not due until 19:30: yesterday's is what must be there
    assert j(date(2026, 10, 29), ist(2026, 10, 30, 19, 29)) == "fresh"
    assert j(date(2026, 10, 29), ist(2026, 10, 30, 19, 31)) == "late"
    assert j(date(2026, 10, 29), ist(2026, 10, 31, 5, 29)) == "late"
    assert j(date(2026, 10, 29), ist(2026, 10, 31, 5, 31)) == "stale"
    assert j(None, ist(2026, 10, 31, 8, 0)) == "unknown"
    ds = fr.judge_session("x", "X", ["job"], date(2026, 10, 12), FRI, ist(2026, 10, 31, 8, 0), 1.0, 10.0)
    assert ds.status == "stale" and ds.lag == 18 and ds.lagUnit == "days" and ds.expected == "2026-10-30" and ds.actual == "2026-10-12" and ds.jobs == ["job"]
    # a previous-session check on Monday morning looks back over the weekend to Friday
    assert fr.judge_session("x", "X", ["j"], FRI, MON, ist(2026, 11, 2, 9, 0), 1.0, 10.0).status == "fresh"


def test_quotes_during_market_hours_are_judged_in_minutes_and_after_it_by_the_close():
    t = lambda *a: ist(2026, 10, 30, *a)    # noqa: E731
    assert fr.judge_quotes(t(11, 40), t(12, 0), None, FRI).status == "fresh"
    q = fr.judge_quotes(t(10, 0), t(12, 0), None, date(2026, 10, 29))
    assert q.status == "late" and q.lag == 120 and q.lagUnit == "minutes"
    assert fr.judge_quotes(t(8, 0), t(12, 0), None, date(2026, 10, 29)).status == "stale"
    assert fr.judge_quotes(t(15, 45), t(17, 0), None, FRI).status == "fresh"                       # after the close, a post-close quote
    assert fr.judge_quotes(t(14, 0), t(19, 0), None, FRI).status == "late"                          # taken before the close; the close should have come by now
    assert fr.judge_quotes(t(14, 0), ist(2026, 10, 31, 9, 0), None, FRI).status == "stale"
    assert fr.judge_quotes(t(16, 0), ist(2026, 10, 31, 9, 0), None, FRI).status == "fresh"          # Saturday morning: Friday's close is the newest there is
    assert fr.judge_quotes(None, t(12, 0), None, FRI).status == "unknown"


def test_in_market_hours_a_stalled_quotes_job_makes_quotes_stale_whatever_the_listing_table_says():
    """For #881 (21 Dec 2026, Monday 11:22 IST): the listing table was 26 minutes old (fresh), but the quotes job had not run since Sunday and the
    company pages showed Friday's close. Fails on the old rule, which read the listing table only."""
    mon = lambda *a: ist(2026, 11, 2, *a)    # noqa: E731
    friday_close = ist(2026, 10, 30, 15, 59)
    q = fr.judge_quotes(mon(10, 56), mon(11, 22), None, FRI, summaries=friday_close)
    assert q.status == "stale" and "before today's open" in q.detail and q.actual == fr.fmt_ist(friday_close)
    assert fr.judge_quotes(mon(10, 56), mon(11, 22), None, FRI, summaries=mon(11, 15)).status == "fresh"        # the job ran 7 minutes ago
    assert fr.judge_quotes(mon(10, 56), mon(11, 22), None, FRI, summaries=mon(11, 0)).status == "late"          # older than its 15-minute rhythm
    assert fr.judge_quotes(mon(10, 56), mon(12, 30), None, FRI, summaries=mon(11, 15)).status == "stale"        # more than an hour
    assert fr.judge_quotes(mon(10, 56), mon(11, 22), None, FRI).status == "fresh"                               # not read: the listing table alone, as before
    assert fr.judge_quotes(mon(8, 0), mon(11, 22), None, FRI, summaries=mon(11, 15)).status == "stale"          # the worse of the two counts
    # outside market hours nothing changes: Saturday morning, Friday's close is what must be there
    assert fr.judge_quotes(ist(2026, 10, 30, 16, 0), ist(2026, 10, 31, 9, 0), None, FRI, summaries=friday_close).status == "fresh"
    facts = {"listing_newest": mon(10, 56), "quotes_job_ok": friday_close}
    ds = {d["key"]: d for d in fr.evaluate_facts(facts, mon(11, 22))["datasets"]}
    assert ds["quotes"]["status"] == "stale"


def test_technical_views_are_judged_by_the_share_of_reports_behind_the_expected_session():
    now = ist(2026, 10, 30, 21, 0)
    assert fr.judge_technicals(500, 5, "2026-10-30", FRI, now).status == "fresh"                    # 1%: a few companies Dhan has no candles for
    assert fr.judge_technicals(510, 506, "2026-10-12", FRI, now).status == "late"                    # the incident: 99% behind, but only 2.5 h after the data was due
    assert fr.judge_technicals(510, 506, "2026-10-12", FRI, ist(2026, 10, 31, 6, 0)).status == "stale"
    ds = fr.judge_technicals(510, 506, "2026-10-12", FRI, ist(2026, 10, 31, 6, 0))
    assert "506 of 510" in ds.detail and ds.jobs == ["technicals"]
    assert fr.judge_technicals(500, 400, "2026-10-29", FRI, ist(2026, 10, 30, 17, 0)).status == "fresh"       # the session's data is not final yet
    assert fr.judge_technicals(0, 0, None, FRI, now).status == "unknown"


def test_results_waiting_for_figures_are_flagged_late_the_next_day_and_stale_after_that():
    today = FRI
    assert fr.judge_results([], today, 12).status == "fresh"
    assert fr.judge_results([today, today], today, 12).status == "fresh"
    assert fr.judge_results([today - timedelta(days=1)], today, 12).status == "late"
    r = fr.judge_results([today - timedelta(days=3), today], today, 12)
    assert r.status == "stale" and "1 waiting since 2+ days" in r.detail and r.lag == 3 and set(r.jobs) == {"results", "results-light"}


def test_calendar_nav_and_weekly_judges():
    now = ist(2026, 10, 30, 12, 0)
    assert fr.judge_calendar(14, now - timedelta(hours=1), now).status == "fresh"
    assert fr.judge_calendar(0, now - timedelta(hours=1), now).status == "late"
    assert fr.judge_calendar(14, now - timedelta(hours=26), now).status == "stale"      # 26 h ago is 14 h of the job's day plus 4 h today: 18 active hours
    # NAV: expected is the last business day that has passed 23:30
    assert fr.judge_nav(date(2026, 10, 29), ist(2026, 10, 30, 22, 0)).status == "fresh"            # tonight's file is not out yet
    assert fr.judge_nav(date(2026, 10, 29), ist(2026, 10, 30, 23, 45)).status == "late"            # Friday's is due, one business day behind (could be a holiday)
    assert fr.judge_nav(date(2026, 10, 27), ist(2026, 10, 30, 23, 45)).status == "stale"
    assert fr.judge_nav(FRI, ist(2026, 11, 1, 10, 0)).status == "fresh"                             # Sunday: Friday's NAV is the latest
    assert fr.judge_weekly("leadership", "L", ["leadership"], date(2026, 10, 23), FRI, 9, 14).status == "fresh"
    assert fr.judge_weekly("leadership", "L", ["leadership"], date(2026, 10, 10), FRI, 9, 14).status == "stale"
    ix = fr.judge_index(ist(2026, 10, 30, 11, 55).timestamp(), ist(2026, 10, 30, 12, 0), True)
    assert ix.status == "fresh"
    assert fr.judge_index(ist(2026, 10, 30, 10, 0).timestamp(), ist(2026, 10, 30, 12, 0), True).status == "stale"
    assert fr.judge_index(ist(2026, 10, 30, 10, 0).timestamp(), ist(2026, 10, 30, 12, 0), False).status == "fresh"        # nobody is looking: fetched on demand


def facts(**kw):
    now = ist(2026, 10, 30, 21, 0)
    f = dict(listing_newest=ist(2026, 10, 30, 15, 45), price_ref=FRI, scores_newest=now - timedelta(hours=5), prism_newest=now - timedelta(hours=5), calendars_ran=now - timedelta(hours=1),
             results_upcoming=20, ipo_updated=now - timedelta(hours=3), flows_newest=FRI, mf_nav=date(2026, 10, 29), mf_score_run=FRI, etf_price=FRI, news_newest=FRI, leadership=date(2026, 10, 30),
             db_mb=500.0, tech_total=500, tech_behind=2, tech_newest_bar="2026-10-30", found_target=None, index_t=None, visitors=False, results_declared=10, results_waiting=[])
    f.update(kw)
    return f, now


def test_the_overall_verdict_lists_stale_datasets_with_their_owner_jobs():
    f, now = facts()
    rep = fr.evaluate_facts(f, now, [], disk=40.0)
    assert rep["dataFresh"] is True and rep["stale"] == [] and len(rep["datasets"]) >= 15
    assert {d["key"] for d in rep["datasets"]} >= {"quotes", "daily_prices", "index_levels", "technicals", "prism", "scores", "results", "results_calendar", "ipo_calendar", "flows", "mf_nav",
                                                    "fund_scores", "etf_prices", "news", "leadership", "ticker"}
    f, now = facts(tech_behind=506, tech_newest_bar="2026-10-12")
    rep = fr.evaluate_facts(f, ist(2026, 10, 31, 8, 0), [], disk=40.0)
    assert rep["dataFresh"] is False and "technicals" in rep["stale"]
    owner = [d for d in rep["datasets"] if d["key"] == "technicals"][0]
    assert owner["jobs"] == ["technicals"] and owner["status"] == "stale"
    f, now = facts(results_waiting=[FRI - timedelta(days=4)])
    assert "results" in fr.evaluate_facts(f, now, [], disk=40.0)["stale"]
    rep = fr.evaluate_facts(facts()[0], now, [{"provider": "dhan", "detail": "HTTP 401"}], disk=88.0)
    assert rep["system"]["diskOk"] is False and rep["system"]["diskPercent"] == 88.0 and rep["credentials"][0]["provider"] == "dhan"


def test_every_dataset_has_an_owner_job_that_exists_in_the_registry():
    from finlit.jobs.registry import by_name
    names = set(by_name({"FUND_LOADS_ENABLED": "1"}))
    f, now = facts(fund_houses=[{"title": "Axis Mutual Fund", "blocked": False, "latest": date(2026, 8, 31)}])
    for d in fr.evaluate_facts(f, now, [], disk=1.0)["datasets"]:
        assert set(d["jobs"]) <= names, d


def test_task_493_every_fund_house_must_have_the_latest_month_loaded():
    """C5 (seen live, 3 Dec 2026): HDFC and Kotak had no October holdings and nothing said so. A month is due by the 10th of the next month; a house
    behind makes the dataset late, then stale ten days later, each house named; a house only an upload can fill says so and does not force the job."""
    def H(title, latest, blocked=False):
        return {"title": title, "blocked": blocked, "latest": latest}
    today = date(2026, 12, 3)                                            # October is due (by 10 Nov); November is not due until 10 Dec
    ok = fr.judge_fund_houses([H("SBI Mutual Fund", date(2026, 10, 31)), H("HDFC Mutual Fund", date(2026, 10, 31), True)], today)
    assert ok.status == "fresh" and ok.actual == "2 of 2 fund houses" and ok.expected == "October 2026 for every fund house (due by 10 November 2026)"
    d = fr.judge_fund_houses([H("SBI Mutual Fund", date(2026, 10, 31)), H("HDFC Mutual Fund", None, True), H("Kotak Mahindra Mutual Fund", date(2026, 9, 30), True)], today)
    assert d.status == "stale" and d.jobs == [] and d.lag == 2 and d.actual == "1 of 3 fund houses"
    assert d.detail.startswith("October 2026 not loaded for: HDFC Mutual Fund (none loaded; its site refuses the server, so its file is uploaded on Console")
    assert "Kotak Mahindra Mutual Fund (latest September 2026; its site refuses" in d.detail and "SBI" not in d.detail
    late = fr.judge_fund_houses([H("Axis Mutual Fund", date(2026, 10, 31))], date(2026, 12, 14))     # November, due by 10 Dec, four days over
    assert late.status == "late" and late.jobs == ["portfolios"] and late.detail == "November 2026 not loaded for: Axis Mutual Fund (latest October 2026)."
    assert fr.judge_fund_houses([H("Axis Mutual Fund", date(2026, 10, 31))], date(2026, 12, 21)).status == "stale"
    # a file dated the month's last working day is that month (seen live 3 Dec 2026: Franklin and quant at 30 Oct were named as behind)
    wd = fr.judge_fund_houses([H("Franklin Templeton Mutual Fund", date(2026, 10, 30)), H("quant Mutual Fund", date(2026, 10, 30)), H("360 ONE Mutual Fund", date(2026, 9, 30))], today)
    assert wd.lag == 1 and wd.actual == "2 of 3 fund houses" and wd.detail == "October 2026 not loaded for: 360 ONE Mutual Fund (latest September 2026)."
    f, now = facts(fund_houses=[H("Axis Mutual Fund", date(2026, 8, 31))])
    rep = fr.evaluate_facts(f, now, [], disk=1.0)
    assert "fund_portfolios" in rep["stale"]                             # 30 Oct 2026: September was due by 10 Oct
    assert "fund_portfolios" not in {x["key"] for x in fr.evaluate_facts(facts()[0], now, [], disk=1.0)["datasets"]}   # no fact read: no line


# ------------------------------------------------------------------------------------------------ value checks (canary)
def test_the_canary_compares_values_with_stated_tolerances():
    assert canary.compare("TCS", "price", 4000, 4010, 0.005) is None
    m = canary.compare("TCS", "price", 4000, 4100, 0.005)
    assert {k: m[k] for k in ("symbol", "field", "ours", "provider", "diffPercent", "tolerancePercent")} == {"symbol": "TCS", "field": "price", "ours": 4000.0, "provider": 4100.0, "diffPercent": 2.44, "tolerancePercent": 0.5}
    assert "ours 4000 vs the provider's 4100" in m["message"]
    assert canary.compare("TCS", "price", None, 4100, 0.005) is None and canary.compare("TCS", "price", 4000, None, 0.005) is None     # absence is a freshness matter
    closed, open_ = ist(2026, 10, 30, 17, 0), ist(2026, 10, 30, 11, 0)
    assert canary.tolerances(closed)["price"] == 0.005 and canary.tolerances(open_)["price"] == 0.03


def test_compare_company_checks_price_market_cap_close_and_quarter_figures():
    tol = canary.TOL_CLOSED
    stored = {"price": 1000.0, "marketCap": 100000.0, "close": 1000.0, "closeIsLatest": True, "closeDay": date(2026, 10, 30), "closeAt": None, "quarter": {"revenue": 500.0, "netProfit": 50.0}}
    fresh = {"price": 1002.0, "marketCapCr": 101000.0, "asOf": "2026-10-30T15:59:00+05:30", "quarter": {"revenue": 500.0, "netProfit": 50.1}}
    assert canary.compare_company("X", stored, fresh, tol) == []
    bad = {"price": 1100.0, "marketCapCr": 130000.0, "asOf": "2026-10-30T15:59:00+05:30", "quarter": {"revenue": 450.0, "netProfit": 50.0}}
    fields = {m["field"] for m in canary.compare_company("X", stored, bad, tol)}
    assert fields == {"price", "marketCap", "lastClose", "quarterRevenue"}
    stored["closeDay"] = date(2026, 10, 29)                              # our newest bar is older than the latest session: not the same session, so not compared
    assert "lastClose" not in {m["field"] for m in canary.compare_company("X", stored, bad, tol)}


def test_the_canary_summary_is_ok_false_only_with_mismatches_and_none_when_nothing_could_be_checked():
    now = ist(2026, 10, 30, 17, 0)
    assert canary.summarise(["RELIANCE"], [], [], now)["ok"] is True
    assert canary.summarise(["RELIANCE"], [{"symbol": "X"}], [], now)["ok"] is False
    assert canary.summarise([], [], ["RELIANCE: ConnectError"], now)["ok"] is None
    assert canary.summarise(["A"], [], ["B: ConnectError"], now)["ok"] is True
    assert canary.summarise(["A"], [], [], now)["tolerancesPercent"]["price"] == 0.5


async def _canary_rows(store, closes, stored, quoted_at):
    """Made-up rows for the four reference companies (the real names are only keys here): the exchange's close, FinLit's stored close and quote, and
    the annual accounts' share count (10 crore shares each)."""
    import json
    day = date(2026, 10, 30)
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM listing_quotes")
        for s in ("RELIANCE", "TCS", "HDFCBANK", "INFY"):
            await conn.execute("DELETE FROM daily_candles WHERE symbol = $1", s)
            await conn.execute("DELETE FROM price_daily WHERE symbol = $1", s)
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1 AND section = 'financials'", s)
            p = stored[s]
            await conn.execute("INSERT INTO listing_quotes (symbol, price, market_cap, traded_at) VALUES ($1, $2, $3, $4)", s, p, p * 10, quoted_at)
            await conn.execute("INSERT INTO price_daily (symbol, day, close) VALUES ($1, $2, $3)", s, day, p)
            await conn.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'financials', $2, 'x', $3)",
                               s, json.dumps({"yearly": {"pl": {"rows": {"diluted_shares_cr": [10.0, 10.0]}}}}), ist(2026, 10, 30, 18, 0))
            if s in closes:
                await conn.execute("INSERT INTO daily_candles (symbol, day, close, exch) VALUES ($1, $2, $3, 'NSE')", s, day, closes[s])


async def test_the_canary_compares_with_the_exchange_close_and_needs_no_provider(store):
    """Task #837: the reference is the exchange's own close (daily_candles), not FinEdge; a mismatch alerts on its second run; no candles: ok None."""
    now = ist(2026, 10, 30, 19, 30)
    stored = {"RELIANCE": 1000.0, "TCS": 4400.0, "HDFCBANK": 1500.0, "INFY": 1400.0}          # TCS: FinLit holds 4400, the exchange closed at 4000
    await _canary_rows(store, {"RELIANCE": 1001.0, "TCS": 4000.0, "HDFCBANK": 1500.0, "INFY": 1400.0}, stored, ist(2026, 10, 30, 15, 30))
    first = await canary.run(store, now)
    assert first["ok"] is True and first["mismatches"] == [] and {m["symbol"] for m in first["watching"]} == {"TCS"}      # seen once: watching
    assert {m["field"] for m in first["watching"]} == {"price", "lastClose", "marketCap"}   # 44,000 Cr against the exchange's 4,000 x 10 crore shares
    assert "vs the exchange's 4000" in first["watching"][0]["message"] and "reference" in first
    got = await canary.run(store, now + timedelta(hours=12), first)                 # the same mismatch on the next run: confirmed
    assert got["ok"] is False and {m["symbol"] for m in got["mismatches"]} == {"TCS"}
    assert sorted(got["checked"]) == ["HDFCBANK", "INFY", "RELIANCE", "TCS"]
    await _canary_rows(store, {}, stored, ist(2026, 10, 30, 15, 30))               # the exchange's candles hold nothing: nothing can be checked
    down = await canary.run(store, now)
    assert down["ok"] is None and len(down["errors"]) == 4 and "the exchange's candles hold no close" in down["errors"][0]
    await _canary_rows(store, {"RELIANCE": 1000.0, "TCS": 4400.0, "HDFCBANK": 1500.0, "INFY": 1400.0}, stored, ist(2026, 10, 30, 11, 0))
    mid = await canary.run(store, now)                                               # our quote from 11:00: not the close, so price and value are not compared
    assert mid["ok"] is True and not mid.get("watching") and any("price not compared" in x for x in mid["skipped"])
    async with store.pool.acquire() as conn:
        for s in stored:
            await conn.execute("DELETE FROM daily_candles WHERE symbol = $1", s)
            await conn.execute("DELETE FROM snapshots WHERE symbol = $1 AND section = 'financials'", s)


async def test_the_finedge_probe_is_apart_and_only_with_a_key(store):
    from finlit.jobs import cli
    assert await cli.finedge_probe(make_settings(finedge_api_key=""), store) == "not asked: no FinEdge key"


async def test_the_freshness_facts_read_a_real_database_without_error(ingested):
    now = datetime.now(timezone.utc)
    f = await fr.gather(ingested, now)
    rep = fr.evaluate_facts(f, now, [], disk=None)
    assert rep["datasets"] and {"checkedAt", "dataFresh", "stale", "late", "system"} <= set(rep)
    assert f["tech_total"] >= 0 and "expected" in f
    assert f["fund_houses"] is not None and len(f["fund_houses"]) >= 6     # task #493: every fund house, the six blocked ones first


async def test_a_refused_provider_key_is_remembered_for_the_alert_and_cleared_when_a_call_works(store):
    await store.redis.flushdb()
    sig = RedisSignals(store.redis)
    await mark_credential_refused(store.redis, "dhan", "HTTP 401")
    assert await sig.credential_refused() == {"dhan": "HTTP 401"}
    await clear_credential(store.redis, "dhan")
    assert await sig.credential_refused() == {}

    class S:
        redis_url = make_settings().redis_url
    from finlit.jobs import signals
    signals._reported.clear()
    await report_refused(S(), "finedge", 403)
    assert "finedge" in await sig.credential_refused()
    await report_refused(S(), "finedge", 403)                           # throttled in-process: one write per 10 minutes


# ------------------------------------------------------------------------------------------------ sector pulse (docs/SECTORS.md)
def test_sector_pulse_is_judged_by_the_session_only_when_the_job_is_on():
    # 5 Dec 2026: built every morning on the previous session's close; due by 09:30 IST the next morning, late from then, stale a day later
    f, now = facts()
    assert "sectors" not in {d["key"] for d in fr.evaluate_facts(f, now, [], disk=1.0)["datasets"]}                 # job switched off: nothing to be late
    f["sector_enabled"], f["sector_board_date"] = True, date(2026, 10, 29)
    sec = [d for d in fr.evaluate_facts(f, now, [], disk=1.0)["datasets"] if d["key"] == "sectors"][0]
    # Friday evening with Thursday's board: Friday's is built on Saturday morning, so Thursday's is what must be there now
    assert sec["status"] == "fresh" and sec["jobs"] == ["sectors"] and sec["label"] == "Sector pulse" and "board date" in sec["detail"] and "every morning" in sec["expected"]
    status = lambda t: [d for d in fr.evaluate_facts(f, t, [], disk=1.0)["datasets"] if d["key"] == "sectors"][0]["status"]   # noqa: E731
    assert status(ist(2026, 10, 31, 9, 0)) == "fresh"                       # Saturday 09:00: Friday's board is not due before 09:30
    assert status(ist(2026, 10, 31, 10, 0)) == "late"                       # Saturday's morning build did not happen
    rep = fr.evaluate_facts(f, ist(2026, 11, 1, 10, 0), [], disk=1.0)       # a day later
    assert [d for d in rep["datasets"] if d["key"] == "sectors"][0]["status"] == "stale" and "sectors" in rep["stale"]
    f["sector_board_date"] = FRI
    assert status(ist(2026, 11, 2, 12, 0)) == "fresh"                       # Monday: Friday's board is the latest there can be
    assert status(ist(2026, 11, 3, 10, 0)) == "late" and status(ist(2026, 11, 4, 10, 0)) == "stale"     # Monday's session missed on Tuesday, then Wednesday
    f["sector_board_date"] = None
    assert [d for d in fr.evaluate_facts(f, now, [], disk=1.0)["datasets"] if d["key"] == "sectors"][0]["status"] == "unknown"      # enabled but no data yet: unknown, not stale


def test_sector_pulse_is_not_called_stale_while_the_founder_has_switched_the_sector_job_off():
    from datetime import date as _date, datetime as _dt, timezone as _tz
    from finlit.jobs.freshness import evaluate_facts as _ev
    now = _dt(2026, 11, 12, 17, 0, tzinfo=_tz.utc)
    off = _ev({"sector_enabled": True, "sector_job_off": "The sector job is switched off for now (founder, 7 Nov 2026)", "sector_board_date": _date(2026, 11, 6)}, now)
    assert "sectors" not in [d["key"] for d in off["datasets"]]                 # the console shows "switched off by configuration" instead
    on = _ev({"sector_enabled": True, "sector_job_off": None, "sector_board_date": _date(2026, 11, 12)}, now)
    assert [d for d in on["datasets"] if d["key"] == "sectors"][0]["status"] == "fresh"           # switched on: the latest session's board is fresh
    on = _ev({"sector_enabled": True, "sector_job_off": None, "sector_board_date": _date(2026, 11, 6)}, now)
    assert [d for d in on["datasets"] if d["key"] == "sectors"][0]["status"] == "stale"           # several mornings missed


def test_technical_views_count_a_company_with_no_newer_trading_day_apart():
    from datetime import date as _date, datetime as _dt, timezone as _tz
    from finlit.jobs.freshness import judge_technicals
    now = _dt(2026, 11, 12, 18, 0, tzinfo=_tz.utc)
    ds = judge_technicals(2217, 10, "2026-11-12", _date(2026, 11, 11), now, no_newer=854)
    assert ds.status == "fresh" and "854 more have no newer trading day from the price provider" in ds.detail     # 10 of 2217 behind: under the limit
    bad = judge_technicals(2217, 864, "2026-11-12", _date(2026, 11, 11), now)
    assert bad.status in ("late", "stale")


def test_the_calendar_is_not_late_for_the_night_its_job_is_off():
    # the calendars job runs 08:00 to 23:59 IST: last ran at 23:17, it is 04:33 the next morning. Five clock hours, 0.7 active hours: fresh
    ran = ist(2026, 11, 12, 23, 17)
    assert fr.judge_calendar(1341, ran, ist(2026, 11, 13, 4, 33)).status == "fresh"
    # the morning after, at 09:00 it has been due for 1.7 hours: still fresh; at 13:30 (5.7 active hours) it is late; it really is late when the day shift misses it
    assert fr.judge_calendar(1341, ran, ist(2026, 11, 13, 9, 0)).status == "fresh"
    assert fr.judge_calendar(1341, ran, ist(2026, 11, 13, 13, 30)).status == "late"
    assert fr.judge_calendar(1341, ran, ist(2026, 11, 14, 8, 0)).status in ("late", "stale")      # two active days gone by


def test_active_elapsed_counts_only_the_hours_a_day_job_is_due_to_run():
    from finlit.jobs.schedule import active_elapsed
    assert round(active_elapsed(ist(2026, 11, 12, 23, 17), ist(2026, 11, 13, 4, 33)), 1) == 0.7          # the night does not count
    assert round(active_elapsed(ist(2026, 11, 12, 10, 0), ist(2026, 11, 12, 12, 30)), 1) == 2.5          # a daytime gap is the plain clock
    assert active_elapsed(ist(2026, 11, 12, 12, 0), ist(2026, 11, 12, 10, 0)) == 0.0
    assert round(active_elapsed(ist(2026, 11, 12, 20, 0), ist(2026, 11, 13, 10, 0), None), 1) == 14.0   # span None: every hour counts
