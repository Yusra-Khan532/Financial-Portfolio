"""Task #616 (pack 02): Your week ahead's meets and record dates, from the companies' own exchange filings (finlit/myinvest/week.py)."""

from datetime import date

import pytest

from finlit.myinvest import week as wk
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

URL = "/api/me/week-ahead"
TODAY = date(2026, 12, 11)          # a Friday


def test_dates_in_the_exchange_wordings():
    assert wk.dates_in("Record date for the purpose of Bonus is 14-Dec-2026.") == [date(2026, 12, 14)]
    assert wk.dates_in("Record Date fixed for Friday, December 18, 2026 pertaining to the Scheme") == [date(2026, 12, 18)]
    assert wk.dates_in("33rd Annual General Meeting Scheduled to be held on 31st December, 2026 through VC") == [date(2026, 12, 31)]
    assert wk.dates_in("meeting of the Board is scheduled on 11/12/2026") == [date(2026, 12, 11)]
    assert wk.dates_in("No date here 31-Feb-2026") == []


def test_the_event_is_the_first_date_after_the_filing_day():
    t = "Board of Directors at its meeting held on December 09, 2026 fixed the record date as December 19, 2026"
    assert wk.after(t, date(2026, 12, 9)) == date(2026, 12, 19)
    assert wk.after("held on December 09, 2026", date(2026, 12, 9)) is None


def test_the_week_ahead_is_today_and_the_six_days_after_it():
    # task 748 rework (17 Dec 2026): Monday to Sunday read "14 Dec to 20 Dec" on Thu 17 Dec; the pack shows "15 to 21 Dec" on Tue 15 Dec
    assert wk.week_of(TODAY) == (date(2026, 12, 11), date(2026, 12, 17))
    assert wk.week_of(date(2026, 12, 17)) == (date(2026, 12, 17), date(2026, 12, 23))
    assert wk.week_of(date(2026, 12, 12)) == (date(2026, 12, 12), date(2026, 12, 18))


def test_meet_filings_are_sorted_into_schedules_and_reschedules_and_the_rest_left_out():
    assert wk.meet_kind("Smarten Power Systems Limited has informed the Exchange about Schedule of meet") == "schedule"
    assert wk.meet_kind("Intimation of Schedule of Investor/Analyst meeting") == "schedule"
    assert wk.meet_kind("LICI has informed the Exchange about Re-scheduling of analyst meet") == "resched"
    assert wk.meet_kind("Postponement of the Earnings Call") == "resched"
    assert wk.meet_kind("Tamilnad Mercantile Bank Limited has informed the Exchange about Transcript") is None
    assert wk.meet_kind("Link of Recording") is None
    assert wk.meet_kind("Outcome of Investor Call held on 4th December 2026") is None


def test_record_dates_agms_and_what_is_left_out():
    f = date(2026, 12, 8)
    assert wk.record_event("Record Date", "X Limited has informed the Exchange that Record date for the purpose of Bonus is 14-Dec-2026.", "", f) == \
        {"what": "Record date · bonus", "on": date(2026, 12, 14)}
    assert wk.record_event("Record Date", "Record date for the purpose of Bonus & Split/Subdivision is 23-Dec-2026.", "", f)["what"] == "Record date · bonus"
    assert wk.record_event("Record Date", "Record date for the purpose of Buyback is 10-Dec-2026.", "", f)["what"] == "Record date · buyback"
    assert wk.record_event("AGM/EGM", "33rd Annual General Meeting to be held on 31st December, 2026", "", f) == {"what": "AGM", "on": date(2026, 12, 31)}
    assert wk.record_event("AGM/EGM", "Notice of Postal Ballot", "", f) is None
    assert wk.record_event("Dividend", "Board of Directors at its meeting held on November 27, 2026, declared Interim Dividend", "", f) is None
    # a dividend filing that gives its record date counts
    assert wk.record_event("Dividend", "declared Interim Dividend; the record date is December 18, 2026", "", f) == {"what": "Record date · dividend", "on": date(2026, 12, 18)}


def row(i, sym, d, title, cat=wk.MEET_CATEGORY, lead=""):
    return {"id": i, "symbol": sym, "company": sym.title() + " Ltd", "item_date": d, "title": title, "link": f"https://example.com/{i}.pdf", "lead": lead,
            "category": cat}


def test_one_schedule_per_company_newest_first_with_reschedules_apart():
    lt = row(2, "LT", date(2026, 12, 4), "Schedule of meet", lead="meeting with investors on December 15, 2026")
    out = wk.pick_meets([row(1, "LT", date(2026, 12, 2), "Schedule of meet"), lt,
                         row(3, "TRENT", date(2026, 12, 1), "Transcript"), row(4, "LICI", date(2026, 12, 4), "Re-scheduling of analyst meet")])
    assert [m["symbol"] for m in out["meets"]] == ["LT"]
    assert out["meets"][0]["filed"] == "2026-12-04" and out["meets"][0]["on"] == "2026-12-15"
    assert [m["symbol"] for m in out["resched"]] == ["LICI"]


def test_announced_record_dates_in_the_next_two_weeks_and_the_most_recent_ones():
    rows = [row(1, "BOSCHLTD", date(2026, 11, 27), "Record date for the purpose of Bonus & Split/Subdivision is 23-Dec-2026.", "Record Date"),
            row(2, "STEELCITY", date(2026, 11, 27), "Record date for the purpose of Dividend is 09-Dec-2026.", "Record Date"),
            row(3, "FARAWAY", date(2026, 12, 1), "Record date for the purpose of Dividend is 30-Jan-2027.", "Record Date"),
            row(4, "ASHOKLEY", date(2026, 11, 14), "Record date for the purpose of Dividend is 20-Nov-2026.", "Record Date")]
    out = wk.pick_records(rows, TODAY)
    assert [(r["symbol"], r["on"]) for r in out["records"]] == [("BOSCHLTD", "2026-12-23")]
    assert [(r["symbol"], r["on"]) for r in out["recent"]] == [("STEELCITY", "2026-12-09"), ("ASHOKLEY", "2026-11-20")]


@pytest.fixture
def today(monkeypatch):
    monkeypatch.setattr(wk, "today_ist", lambda: TODAY)


async def put(app, *rows):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        for i, (sym, d, cat, title) in enumerate(rows):
            await conn.execute("INSERT INTO feed_items (kind, title, symbol, company, source, link, item_date, category, auto, dedupe) "
                               "VALUES ('news', $1, $2, $3, 'Exchange filing', $4, $5, $6, true, $7) ON CONFLICT (dedupe) DO NOTHING",
                               title, sym, sym.title() + " Ltd", f"https://example.com/w616-{sym}-{i}.pdf", d, cat, f"w616-{sym}-{i}-{d}")


async def test_visitors_are_refused(app):  # noqa: F811
    assert (await new_client(app).post(URL, json={"symbols": ["LT"]})).status_code in (401, 403)


async def test_a_member_gets_the_week_the_meets_and_the_record_dates_of_their_companies_only(app, today):  # noqa: F811
    await put(app, ("WKLT", date(2026, 12, 9), wk.MEET_CATEGORY, "Schedule of meet"),
              ("WKOTHER", date(2026, 12, 9), wk.MEET_CATEGORY, "Schedule of meet"),
              ("WKLIC", date(2026, 12, 10), wk.MEET_CATEGORY, "Re-scheduling of analyst meet"),
              ("WKBOS", date(2026, 12, 1), "Record Date", "Record date for the purpose of Bonus is 18-Dec-2026."),
              ("WKASH", date(2026, 11, 14), "Record Date", "Record date for the purpose of Dividend is 20-Nov-2026."))
    c = await signed_in(app, "week616@example.com")
    r = await c.post(URL, json={"symbols": ["wklt", "WKLIC", "WKBOS", "WKASH"]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert (b["from"], b["to"], b["companies"]) == ("2026-12-11", "2026-12-17", 4)
    assert b["filedTo"] == "2026-12-10"
    assert [m["symbol"] for m in b["meets"]] == ["WKLT"] and [m["symbol"] for m in b["resched"]] == ["WKLIC"]
    assert [(x["symbol"], x["what"], x["on"]) for x in b["records"]] == [("WKBOS", "Record date · bonus", "2026-12-18")]
    assert [x["symbol"] for x in b["recent"]] == ["WKASH"]
    assert r.headers["cache-control"].startswith("private")


async def test_no_companies_still_says_how_fresh_the_filings_are(app, today):  # noqa: F811
    c = await signed_in(app, "week616b@example.com")
    b = (await c.post(URL, json={"symbols": []})).json()
    assert b["meets"] == [] and b["records"] == [] and b["companies"] == 0 and "filedTo" in b


async def test_bad_symbols_and_unknown_fields_are_refused(app, today):  # noqa: F811
    c = await signed_in(app, "week616c@example.com")
    assert (await c.post(URL, json={"symbols": ["LT; DROP"]})).status_code == 422
    assert (await c.post(URL, json={"symbols": [], "x": 1})).status_code == 422


def test_the_end_of_the_period_a_filing_is_about_is_never_its_day():
    con = ("X Limited has informed the Exchange about Schedule of Analyst or Institutional Investor meeting: earnings conference call to discuss "
           "the financial results for the quarter ended December 31, 2026 on January 22, 2027.")
    assert wk.after(con, date(2026, 12, 24)) == date(2027, 1, 22)
    assert wk.after("Call for the quarter and nine months ending 31.12.2026, to be held on 20/01/2027", date(2026, 12, 24)) == date(2027, 1, 20)
    assert wk.after("Results for the quarter ended December 31, 2026: call details to follow", date(2026, 12, 24)) is None
    assert wk.after("Record date for the interim dividend for the financial year ending March 31, 2027 is 9-Jan-2027.", date(2026, 12, 24)) == date(2027, 1, 9)
    assert wk.after("the record date, as on 9th January, 2027", date(2026, 12, 24)) == date(2027, 1, 9)
    on = date(2027, 1, 22)
    for said in ("results for the quarter ended 31 December on January 22, 2027",            # the period's end with no year
                 "results for the quarter ended December 31 on 22 January 2027",
                 "quarter ended 31.12.26 on 22/01/2027",
                 "Q3 ended December 31, 2026 on January 22, 2027",
                 "results for the quarter ended Dec 31, 2026 on Jan 22, 2027",
                 "results for the quarter and nine months ended Dec 31, 2026 on Jan 22, 2027",
                 "results for the quarter ended December, 31 2026 on January 22, 2027",
                 "results for the quarter ended December 2026 on 22 January 2027",
                 "results for the half year ended 31st December, 2026 on 22-Jan-2027",
                 "H1 ended 31-12-2026, call on 22.01.2027",
                 "results for the period ending on the 31st of December 2026, on 22nd January, 2027",
                 "Q3FY27 ended 31st December 2026 on 22nd January 2027",                # the period named any way at all
                 "Q3 & 9M FY27 ended December 31, 2026 on January 22, 2027",
                 "quarter ended as on December 31, 2026 on January 22, 2027"):
        assert wk.after(said, date(2026, 12, 24)) == on, said
    rows = [{"id": 1, "symbol": "X", "company": "X Ltd", "item_date": date(2026, 12, 24), "link": "l", "title": "Analysts/Institutional Investor Meet/Con. Call Updates",
             "lead": con}]
    assert wk.pick_meets(rows)["meets"][0]["on"] == "2027-01-22"
    window = [{**rows[0], "title": "Intimation of closure of trading window", "lead": "The trading window shall remain closed from January 1, 2027 until 48 hours "
               "after the declaration of the results for the quarter ended December 31, 2026."}]
    assert wk.pick_meets(window)["meets"] == []
