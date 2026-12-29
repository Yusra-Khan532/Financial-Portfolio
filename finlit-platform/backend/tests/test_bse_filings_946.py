"""Task #946: the filings of companies listed only on BSE arrive in patches. The filing check counts them once a run and keeps one row; two trading days
in a row without them end the "complete" verdict and make the dataset stale; the company page and FinLit AI say up to which day they are held. The
look-only command asks both sources and writes nothing. No network: the sources are faked."""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace

import pytest

from finlit import bsefilings as BF
from finlit import filingfeed as FF
from finlit.ask import pagecards as PG
from finlit.ask import scorecard as SC
from finlit.ask import tools as T
from finlit.ask import whatsnew as WN
from finlit.jobs import freshness as FR
from finlit.mcp import tools as MT
from finlit.mcp.gateway import ToolError
from finlit.mcp.tools import Out

SUN = date(2026, 12, 27)
# the days as they were counted on the live site on 27 Dec 2026 (task #946): (day, NSE filings, BSE-only filings)
LIVE = [(date(2026, 9, 29), 455, 1098), (date(2026, 9, 30), 638, 740), (date(2026, 10, 1), 587, 0), (date(2026, 10, 15), 661, 0), (date(2026, 11, 13), 1281, 0),
        (date(2026, 12, 1), 1030, 8), (date(2026, 12, 2), 643, 8), (date(2026, 12, 3), 619, 10), (date(2026, 12, 4), 660, 150), (date(2026, 12, 7), 537, 167),
        (date(2026, 12, 10), 570, 144), (date(2026, 12, 11), 696, 0), (date(2026, 12, 24), 788, 0), (date(2026, 12, 26), 230, 0)]


# ------------------------------------------------------------------------------------------------ the measure
def test_the_live_days_give_the_newest_day_held_the_hole_and_the_alarm():
    m = BF.measure(LIVE, SUN)
    assert m["state"] == "missing" and m["heldUntil"] == "2026-12-10" and m["missingDays"] == 2 and m["checkedTo"] == "2026-12-24"   # 26 Dec is a Saturday
    assert m["gaps"] == [{"from": "2026-10-01", "to": "2026-12-03"}]          # 8 to 10 filings a day against 600 is not a day held
    assert BF.text_of(m) == ("This company's filings go to BSE, not NSE. FinLit holds BSE filings up to 10 Dec 2026, and newer ones are not here yet. Most of those from "
                             "1 Oct 2026 to 3 Dec 2026 are missing. A filing missing here does not mean the company filed nothing.")
    a = BF.alarm_text(m)
    assert "2 trading days in a row" in a and "2026-12-24: 0 against 788" in a and "the last day held is 2026-12-10" in a


def _days(*bse, nse=500, start=date(2026, 12, 14)):
    out, d = [], start
    for b in bse:
        while not BF.trading_day(d):
            d += timedelta(days=1)
        out.append((d, nse, b))
        d += timedelta(days=1)
    return out


def test_one_missing_day_is_no_alarm_and_two_in_a_row_are():
    one = BF.measure(_days(200, 210, 0), date(2026, 12, 20))
    assert one["state"] == "arriving" and one["missingDays"] == 1 and BF.alarm_text(one) is None
    assert BF.text_of(one) == "This company's filings go to BSE, not NSE. FinLit holds BSE filings up to 15 Dec 2026."
    two = BF.measure(_days(200, 210, 0, 0), date(2026, 12, 20))
    assert two["state"] == "missing" and two["missingDays"] == 2
    assert BF.measure(_days(200, 0, 0, 190), date(2026, 12, 20))["gaps"] == [{"from": "2026-12-15", "to": "2026-12-16"}]
    assert BF.measure(_days(200, 0, 190), date(2026, 12, 20))["gaps"] == []


def test_today_weekends_holidays_and_days_without_nse_filings_are_not_judged():
    assert BF.measure([(SUN, 900, 0)], SUN) == {"state": "not_measured"} and BF.measure([], SUN) == {"state": "not_measured"}
    assert BF.measure(_days(200, 210) + [(date(2026, 12, 16), BF.MIN_NSE - 1, 0), (date(2026, 12, 17), 0, 0)], date(2026, 12, 20))["missingDays"] == 0
    assert not BF.trading_day(date(2026, 12, 25)) and not BF.trading_day(date(2026, 12, 26)) and BF.trading_day(date(2026, 12, 24))
    assert BF.text_of(None) is None and BF.text_of({"state": "not_measured"}) is None and BF.text_of({"state": "error"}) is None


def test_never_held_says_so_without_a_day():
    m = BF.measure(_days(0, 0, 0), date(2026, 12, 20))
    assert m["state"] == "missing" and m["heldUntil"] is None and m["missingDays"] == 3 and m["gaps"] == []
    assert "does not hold its recent BSE filings" in BF.text_of(m) and "no day held" in BF.alarm_text(m)


# ------------------------------------------------------------------------------------------------ the status
def test_the_verdict_is_never_complete_while_they_do_not_arrive():
    ok = {"state": "complete", "text": "FinLit's feed held 100.0%.", "sharePct": 100.0}
    v = BF.with_bse(ok, BF.measure(LIVE, SUN))
    assert v["state"] == "short" and v["bseOnlyMissing"] and v["sharePct"] == 100.0 and v["text"].endswith("FinLit's feed held 100.0%.")
    assert BF.with_bse(ok, None) is ok and BF.with_bse(ok, BF.measure(_days(200, 210, 0), date(2026, 12, 20))) is ok
    day = {"day": "2026-12-24", "platform": {"status": "ok", "announcements": 813, "companies": 649}}
    row = SC.feed_row({"days": [day], "verdict": v})
    assert row["status"] == "short" and "BSE-only companies have not arrived" in row["lines"][-1]


def test_the_freshness_check_calls_it_stale_and_forces_no_job():
    now = datetime(2026, 12, 27, 10, 0, tzinfo=BF.IST)
    out = FR.evaluate_facts({"bse_filings": json.dumps(BF.measure(LIVE, SUN))}, now)
    d = next(x for x in out["datasets"] if x["key"] == "bse_filings")
    assert d["status"] == "stale" and d["jobs"] == [] and d["expected"] == "2026-12-24" and d["actual"] == "2026-12-10" and "bse_filings" in out["stale"]
    fine = FR.judge_bse_filings(BF.measure(_days(200, 210), date(2026, 12, 20)), SUN)
    assert fine.status == "fresh" and FR.judge_bse_filings(BF.measure(_days(200, 0), date(2026, 12, 20)), SUN).status == "late"
    for f in ({}, {"bse_filings": {"state": "not_measured"}}):
        assert not [x for x in FR.evaluate_facts(f, now)["datasets"] if x["key"] == "bse_filings"]


# ------------------------------------------------------------------------------------------------ FinLit AI
async def test_a_filings_answer_and_a_nothing_found_both_carry_the_day(monkeypatch):
    text = "FinLit holds BSE filings up to 10 Dec 2026."
    asked = []

    async def for_symbols(pool, symbols):
        asked.extend(symbols)
        return {s: {"heldUntil": "2026-12-10", "missing": True, "text": text} for s in symbols if s == "544467"}
    monkeypatch.setattr(BF, "for_symbols", for_symbols)
    monkeypatch.setattr("finlit.ask.docstore.store_of", lambda gw: gw)
    gw = SimpleNamespace(pool=object())

    async def finds(gw, a):
        return Out({"items": []}, notes=["FinLit holds no such filing yet."])

    async def nothing(gw, a):
        raise ToolError(f"No call transcript of {a['symbol']}.")
    out = await BF.noted(finds)(gw, {"symbol": "544467"})
    assert out.notes[0] == "FinLit holds no such filing yet." and "up to 10 Dec 2026" in out.notes[1] and "Never say or imply" in out.notes[1]
    with pytest.raises(ToolError, match="No call transcript of 544467. FinLit holds BSE filings up to 10 Dec 2026."):
        await BF.noted(nothing)(gw, {"symbol": "544467"})
    # a company on NSE, a question with no company, a gateway with no store: as before
    assert len((await BF.noted(finds)(gw, {"symbol": "TCS"})).notes) == 1
    with pytest.raises(ToolError, match=r"No call transcript of TCS\.$"):
        await BF.noted(nothing)(gw, {"symbol": "TCS"})
    asked.clear()
    assert len((await BF.noted(finds)(gw, {})).notes) == 1 and len((await BF.noted(finds)(None, {"symbol": "544467"})).notes) == 1 and asked == []


def test_the_company_filing_tools_are_wrapped_once_and_the_other_servers_list_is_untouched():
    for n in BF.AI_TOOLS:
        assert getattr(T.BY_NAME[n].handler, "__wrapped__", None), n
        assert not getattr(T.BY_NAME[n].handler.__wrapped__, "__wrapped__", None), n
    assert not [t.name for t in MT.TOOLS if getattr(t.handler, "__wrapped__", None)]
    assert [t.name for t in T.TOOLS if t.name in BF.AI_TOOLS and T.BY_NAME[t.name] is not t] == []


def test_a_quiet_bse_only_company_is_not_called_unchanged_without_the_day():
    e = {"facts": [], "items": [], "hasPrice": False, "bse": {"missing": True, "text": "FinLit holds BSE filings up to 10 Dec 2026."}}
    assert WN._lines(e) == ["No stored close to compare (FinLit holds no daily price for it yet)", "FinLit holds BSE filings up to 10 Dec 2026."]
    assert WN._lines({**e, "hasPrice": True})[-1] == e["bse"]["text"]
    assert "no new filing" in WN._lines({**e, "bse": None})[0]


# ------------------------------------------------------------------------------------------------ the look-only command
async def test_the_look_asks_each_source_once_a_company_and_prints_counts_only():
    asked = []

    def source(name, days):
        async def ask(settings, day, params=None):
            asked.append((name, params))
            return ("ok", {"data": [{"announcement_date": f"{d} 10:00:00", "description": "secret words", "category": "x"} for d in days]}) if days else ("refused: HTTP 403", None)
        return ask
    m = BF.measure(LIVE, SUN)
    out = await BF.look(None, m, SUN, ("544467", "544937"), ask={"finedge": source("finedge", []), "platform": source("platform", ["2026-11-02", "2026-12-12", "2026-09-29"])})
    assert len(asked) == 4 and all(p["from_date"] == "2026-07-01" and p["to_date"] == "2026-12-27" for _, p in asked)
    assert out["holesInFinLit"] == [{"from": "2026-10-01", "to": "2026-12-03"}, {"from": "2026-12-11", "to": "2026-12-27"}]
    c = out["companies"]["544467"]
    assert c["finedge"] == {"status": "refused: HTTP 403"}
    assert c["platform"] == {"status": "ok", "count": 3, "newest": "2026-12-12", "perMonth": {"2026-09": 1, "2026-11": 1, "2026-12": 1},
                             "inHoles": {"2026-10-01 to 2026-12-03": 1, "2026-12-11 to 2026-12-27": 1}}
    assert "secret" not in json.dumps(out)
    assert len((await BF.look(None, None, SUN, [str(i) for i in range(9)], ask={"p": source("p", [])}))["companies"]) == 5


# ------------------------------------------------------------------------------------------------ with the real database
from test_ask import pg  # noqa: E402
from test_auth import app  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401


@pg
async def test_the_check_keeps_one_row_that_the_status_the_page_and_the_assistant_read(store):  # noqa: F811
    from finlit.feed import save_announcements
    today = datetime.now(BF.IST).date()
    days = [d for i in range(1, 12) if BF.trading_day(d := today - timedelta(days=i))][:4]          # newest first
    nse = "https://nsearchives.nseindia.com/corporate/ZZB_{}_{}.pdf"
    bse = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/zzb-{}-{}.pdf"
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items; DELETE FROM flows_meta WHERE key = $$bse-filings:held$$; DELETE FROM companies WHERE symbol = ANY('{ZZBN,999901,999902}')")
        await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ('ZZBN', 'Zz Both Ltd', 'ZZBN', '999900'), "
                           "('999901', 'Zz Bse Ltd', NULL, '999901'), ('999902', 'Zz Moved Ltd', 'ZZMOV', '999902')")
        for k, d in enumerate(days):
            item = {"date": d.isoformat(), "category": "Updates"}
            await save_announcements(conn, "ZZBN", "Zz Both Ltd", [{**item, "description": f"n {k} {i}", "link": nse.format(k, i)} for i in range(120)])
            # a company with both listings and a BSE link does not count as BSE-only
            await save_announcements(conn, "999902", "Zz Moved Ltd", [{**item, "description": f"m {k} {i}", "link": bse.format("m%d" % k, i)} for i in range(30)])
            if k >= 2:
                await save_announcements(conn, "999901", "Zz Bse Ltd", [{**item, "description": f"b {k} {i}", "link": bse.format(k, i)} for i in range(30)])
        m = await BF.refresh(conn, today)
        assert m["state"] == "missing" and m["missingDays"] == 2 and m["heldUntil"] == days[2].isoformat()
        assert m["lastDays"][0] == {"day": days[0].isoformat(), "nse": 120, "bseOnly": 0} and m["lastDays"][2]["bseOnly"] == 30
        assert (await FF.summary(conn, today))["bseOnly"]["heldUntil"] == m["heldUntil"]
    got = await BF.for_symbols(store.pool, ["ZZBN", "999901", "999902", "NOPE"])
    assert list(got) == ["999901"] and got["999901"]["missing"] and BF.say(days[2]) in got["999901"]["text"]
    assert await PG.bse_line(store, "999901") == [f"- {got['999901']['text']} [Exchange filings]"] and await PG.bse_line(store, "ZZBN") == []
    lines = await PG.dates_lines(store, "999901", "What is the record date for the dividend?", today)
    assert lines[-1].startswith("- This company's filings go to BSE, not NSE.") and "none still to come" in lines[0]
    # the row is read once and kept: no second read of it, and the pages count nothing
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM flows_meta WHERE key = $1", BF.META)
    assert "999901" in await BF.for_symbols(store.pool, ["999901"])
    BF._kept.clear()
    assert await BF.for_symbols(store.pool, ["999901"]) == {}          # nothing measured: nothing is said


@pg
async def test_the_companys_trading_route_carries_the_day_only_for_a_bse_only_company(app):  # noqa: F811
    import httpx

    store = app.state.store
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM companies WHERE symbol = ANY('{ZZTN,999911}')")
        await conn.execute("INSERT INTO companies (symbol, name, nse_code, bse_code) VALUES ('ZZTN', 'Zz N Ltd', 'ZZTN', '999910'), ('999911', 'Zz B Ltd', '', '999911')")
        await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body",
                           BF.META, json.dumps(BF.measure(LIVE, SUN)))
    BF._kept.clear()
    await store.redis.delete("trading:ZZTN", "trading:999911")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
        b = (await c.get("/api/stocks/999911/trading")).json()
        assert b["bseFilings"]["heldUntil"] == "2026-12-10" and b["bseFilings"]["missing"] is True and "10 Dec 2026" in b["bseFilings"]["text"]
        assert "bseFilings" not in (await c.get("/api/stocks/ZZTN/trading")).json()
    BF._kept.clear()
