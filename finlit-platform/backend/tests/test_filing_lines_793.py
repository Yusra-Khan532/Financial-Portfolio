"""Task #793 (FinLit AI plan C5): a line for every filing, its kind and a one-line summary made by rules from the filing's own text (no model, plan
track F). Examples are real exchange subjects from FinLit's feed (10 to 14 Nov 2026)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from finlit import filing_lines as FL
from finlit.jobs.registry import build_jobs

IST = timezone(timedelta(hours=5, minutes=30))
MEET = "Analysts/Institutional Investor Meet/Con. Call Updates"


@pytest.mark.parametrize("category,title,line,kind", [
    ("Outcome of Board Meeting", "Kaytex Fabrics Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026.",
     "Financial results for the period ended 30 Sep 2026", "Results"),
    ("Outcome of Board Meeting", "A-One Steels India Limited has submitted to the Exchange, the Unaudited financial results for the quarter and half year ended September 30, 2026.",
     "Unaudited financial results for the quarter and half year ended 30 Sep 2026", "Results"),
    ("Integrated Filing- Financial", "Integrated Financial Results for the Quarter ended 30-09-2026", "Financial results for the quarter ended 30 Sep 2026", "Results"),
    (MEET, "Symbiotec Pharmalab Limited has informed the Exchange about Transcript", "Transcript of the earnings call", "Call transcript"),
    (MEET, "Maharashtra Seamless Limited has informed the Exchange about Link of Recording", "Recording of the earnings call", "Call recording"),
    (MEET, "Jain Resource Recycling Limited has informed the Exchange about Schedule of Investors meet scheduled on November 27, 2026",
     "Schedule of Investors meet scheduled on November 27, 2026", "Investor meet"),
    ("Investor Presentation", "Clay Craft India Limited has informed the Exchange about Investor Presentation", "Investor presentation", "Investor presentation"),
    ("Press Release", 'Press Release: Redington Limited has informed the Exchange regarding a press release dated November 13, 2026, titled "Redington partners with salicru".',
     "Press release: \u201cRedington partners with salicru\u201d", "Press release"),
    ("Allotment of Securities", "Eicher Motors Limited has informed the Exchange regarding allotment of 25910 securities pursuant to ESOP/ESPS at its meeting held on November 13, 2026",
     "Allotment of 25910 securities under ESOP", "Allotment"),
    ("Appointment", "Appointment: Vels Film International Limited has informed the Exchange regarding Appointment of Mr. Saravanan Chandran (DIN: 07124365) as Additional Director",
     "Appointment of Mr. Saravanan Chandran (DIN: 07124365) as Additional Director", "Management change"),
    ("General Updates", "Shriram Properties Limited has informed regarding Announcement under Regulation 31A (LODR)-(8)(a) Receipt of request",
     "Announcement under Regulation 31A (LODR)-(8)(a) Receipt of request", "Update"),
    ("Spurt in Volume", "Spurt in Volume: Significant increase in volume has been observed in Sterling and Wilson Renewable Energy Limited.",
     "The exchange asked about a spurt in trading volume", "Exchange query"),
])
def test_real_subjects_get_their_kind_and_a_clean_line(category, title, line, kind):
    assert FL.line_of(category, title) == (line, kind)


def test_a_generic_subject_takes_the_filings_own_first_sentence_else_its_category():
    lead = "The company has commissioned its new 50 MW solar plant at Bikaner. We request you to take it on record."
    assert FL.line_of("General Updates", "X Limited has informed the Exchange about General Updates", lead) == \
        ("The company has commissioned its new 50 MW solar plant at Bikaner", "Update")
    assert FL.line_of("General Updates", "X Limited has informed the Exchange about General Updates") == ("General Updates", "Update")


def test_details_are_taken_only_where_the_filing_prints_them():
    assert FL.line_of("Dividend", "Dividend: X Limited has informed the Exchange that Board declared Interim Dividend of Rs 2.50 per equity share")[0] == \
        "Dividend of ₹2.50 per share"
    assert FL.line_of("Credit Rating", "X has informed the Exchange about Credit Rating", "CRISIL has reaffirmed its rating CRISIL AA+ on the bank facilities.")[0] \
        .startswith("Credit rating: CRISIL")
    # a figure the filing does not print never stays in its line
    assert FL.figures_ok("Allotment of 25910 securities", "allotment of 25,910 securities")
    assert not FL.figures_ok("Order of ₹500 crore", "an order from NHAI")


def test_a_line_is_never_empty_and_never_longer_than_its_limit():
    for cat, title in (("", ""), (None, None), ("Updates", "Updates"), ("X" * 300, "Y " * 300)):
        line, kind = FL.line_of(cat, title)
        assert line and len(line) <= FL.LINE_MAX and kind


def test_the_job_is_registered_and_is_gentle_in_market_hours():
    j = next(x for x in build_jobs({}) if x.name == "filing-lines")
    assert j.cls == "light" and j.probe == "filing-lines" and j.interval_min == 15 and j.resumable
    assert FL.market_hours(datetime(2026, 12, 16, 11, 0, tzinfo=IST)) and not FL.market_hours(datetime(2026, 12, 16, 16, 0, tzinfo=IST))
    assert not FL.market_hours(datetime(2026, 12, 19, 11, 0, tzinfo=IST))          # Saturday
    from finlit.jobs.probes import build
    assert "filing-lines" in build(None)


# ------------------------------------------------------------------------------------------------ with the real database
from test_ask import pg  # noqa: E402
from test_integration import store  # noqa: E402,F401


@pg
async def test_the_job_writes_every_filings_line_newest_first_and_again_when_its_text_arrives(store):  # noqa: F811
    from finlit.feed import save_announcements
    today = datetime.now(IST).date().isoformat()
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZFL793'")
        await save_announcements(conn, "ZZFL793", "Zz Lines Ltd", [
            {"date": today, "category": MEET, "description": "Zz Lines Limited has informed the Exchange about Transcript", "link": "https://nsearchives.nseindia.com/a.pdf"},
            {"date": today, "category": "General Updates", "description": "Zz Lines Limited has informed the Exchange about General Updates", "link": "https://nsearchives.nseindia.com/b.pdf"}])
        assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZFL793' AND line IS NULL") == 2
    try:
        assert await FL.has_work(store) is True
        rep = await FL.run(store, max_minutes=1)
        assert rep["status"] == "ok" and rep["written"] >= 2
        async with store.pool.acquire() as conn:
            rows = {r["category"]: r for r in await conn.fetch("SELECT category, line, line_kind, line_rules, line_from_lead FROM feed_items WHERE symbol = 'ZZFL793'")}
            assert rows[MEET]["line"] == "Transcript of the earnings call" and rows[MEET]["line_kind"] == "Call transcript"
            assert rows["General Updates"]["line"] == "General Updates" and rows["General Updates"]["line_rules"] == FL.RULES
            # the filing's text arrives later (the filing-text job): the line is made again from it
            await conn.execute("UPDATE feed_items SET lead = 'The company has won an order of Rs 120 crore from NTPC for solar modules. Kindly take on record.' "
                               "WHERE symbol = 'ZZFL793' AND category = 'General Updates'")
        await FL.run(store, max_minutes=1)
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT line, line_from_lead FROM feed_items WHERE symbol = 'ZZFL793' AND category = 'General Updates'")
        assert r["line"] == "The company has won an order of Rs 120 crore from NTPC for solar modules" and r["line_from_lead"] is True
        # /api/feed sends the line and its kind, the same for the timeline and FinLit AI
        from finlit.auth.routes import feed_json, feed_list_sql
        async with store.pool.acquire() as conn:
            got = [feed_json(x) for x in await conn.fetch(feed_list_sql(["news", "result", "document"], ["symbol = $1"], 2, False), "ZZFL793", 10)]
        assert {g["line"] for g in got} == {"Transcript of the earnings call", r["line"]} and all(g["lineKind"] for g in got)
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM feed_items WHERE symbol = 'ZZFL793'")


# ------------------------------------------------------------------------------------------------ part 2: BSE-only companies
def test_bses_own_list_gives_the_days_filings_with_their_pdf():
    from datetime import date
    from finlit import filingfeed as FF
    day = date(2026, 12, 18)
    rows = FF.bse_rows([{"SCRIP_CD": 543210, "SLONGNAME": "Zz Bse Only Ltd", "HEADLINE": "Zz Bse Only Ltd has informed about  Investor Presentation",
                         "CATEGORYNAME": "Company Update", "ATTACHMENTNAME": "abc-123.pdf", "DT_TM": "2026-12-18T17:05:12.63"},
                        {"SCRIP_CD": 500325, "DT_TM": "2026-12-17T23:00:00", "HEADLINE": "yesterday"},
                        {"SCRIP_CD": 500111, "DT_TM": "not a time"},
                        {"SCRIP_CD": 500112, "DT_TM": "2026-12-18T09:00:00", "ATTACHMENTNAME": "../x.pdf", "HEADLINE": "odd file name"}], day)
    assert [r["code"] for r in rows] == ["543210", "500112"]
    assert rows[0]["feed"]["link"] == "https://www.bseindia.com/xml-data/corpfiling/AttachLive/abc-123.pdf"
    assert rows[0]["feed"]["description"] == "Zz Bse Only Ltd has informed about Investor Presentation" and rows[1]["feed"]["link"] is None


class BseList:
    def __init__(self, pages, refuse=None):
        self.pages, self.refuse, self.asked = pages, refuse, []

    async def bse_announcements(self, day, page=1):
        self.asked.append(page)
        if self.refuse:
            from finlit.earnings.transcripts import Blocked
            raise Blocked(self.refuse)
        return (self.pages[page - 1] if page <= len(self.pages) else []), None      # no count: paged until an empty page

    async def aclose(self):
        pass


@pg
async def test_bse_only_filings_are_added_once_and_only_while_the_switch_is_on(store):  # noqa: F811
    from finlit import filingfeed as FF
    now = datetime.now(IST) - timedelta(minutes=20)
    day = now.date()
    stamp = now.strftime("%Y-%m-%dT%H:%M:%S")
    listed_only_bse = {"SCRIP_CD": "590001", "SLONGNAME": "Zz Bse One", "HEADLINE": "Zz Bse One has informed about outcome of board meeting",
                       "CATEGORYNAME": "Board Meeting", "ATTACHMENTNAME": "zzbse1.pdf", "DT_TM": stamp}
    also_on_nse = {"SCRIP_CD": "590002", "SLONGNAME": "Zz Both", "HEADLINE": "Zz Both has informed about results", "ATTACHMENTNAME": "zzb.pdf", "DT_TM": stamp}
    unknown = {"SCRIP_CD": "590003", "SLONGNAME": "Not in FinLit", "HEADLINE": "x", "DT_TM": stamp}
    bse = BseList([[listed_only_bse, also_on_nse], [unknown]])
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZBSE%'")
        await conn.execute("INSERT INTO companies (symbol, name, bse_code, nse_code) VALUES ('ZZBSE1', 'Zz Bse One', '590001', NULL), "
                           "('ZZBSE2', 'Zz Both', '590002', 'ZZBSE2') ON CONFLICT (symbol) DO UPDATE SET bse_code = EXCLUDED.bse_code, nse_code = EXCLUDED.nse_code")
        assert await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FF.BSE_FLAG) is False      # migration 321: off
    try:
        assert (await FF.bse_fill(store, [day], bse))["state"] == "off" and bse.asked == []
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = true WHERE name = $1", FF.BSE_FLAG)
        rep = await FF.bse_fill(store, [day], bse)
        assert rep["days"][day.isoformat()] == {"status": "ok", "listed": 3, "bseOnlyCompanies": 1, "bseOnlyFilings": 1, "added": 1}
        assert bse.asked == [1, 2, 3]
        again = await FF.bse_fill(store, [day], BseList([[listed_only_bse]]))
        assert again["days"][day.isoformat()]["added"] == 0                       # de-duplicated
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT symbol, link, source FROM feed_items WHERE symbol = 'ZZBSE1'")
            assert r["link"].endswith("/zzbse1.pdf") and r["source"] == "Exchange filing"
            assert await conn.fetchval("SELECT count(*) FROM feed_items WHERE symbol = 'ZZBSE2'") == 0     # on NSE too: left to the NSE feed
        refused = await FF.bse_fill(store, [day], BseList([], refuse="api.bseindia.com refused the request (403)"))
        assert refused["days"][day.isoformat()]["status"].startswith("refused: api.bseindia.com")
        # the new filing gets its line like any other
        rep2 = await FL.run(store, max_minutes=1)
        assert rep2["written"] >= 1
    finally:
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE feature_flags SET enabled = false WHERE name = $1", FF.BSE_FLAG)
            await conn.execute("DELETE FROM feed_items WHERE symbol LIKE 'ZZBSE%'")
            await conn.execute("DELETE FROM companies WHERE symbol LIKE 'ZZBSE%'")


def test_a_credit_rating_keeps_its_plus_or_minus():
    """25 Dec 2026: "CRISIL AA+" was stored as "CRISIL AA": one notch lost, on the company report too."""
    say = lambda text: FL.line_of("Credit Rating", "X has informed the Exchange about Credit Rating", text)[0]      # noqa: E731
    assert say("CRISIL has reaffirmed its rating CRISIL AA+ on the bank facilities.").startswith("Credit rating: CRISIL CRISIL AA+")
    assert say("ICRA has upgraded the long term rating to ICRA A- from BBB+.").startswith("Credit rating: ICRA ICRA A\u2212")
    assert "A1+" in say("CARE Ratings has assigned a rating of CARE A1+ to the commercial paper.")
    assert " a," not in say("India Ratings has assigned a rating of IND AA (CE) to the bonds.").lower() and "IND AA (CE)" in say("India Ratings has assigned a rating of IND AA (CE) to the bonds.")
