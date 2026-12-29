"""Task #935 (27 Dec 2026): the day's change over a bonus or split, the record dates the lists know, and how long an announced action waits for its new
count. Real companies and prices of December 2026: Shivalik Bimetal (SBCL) showed a fall of 66.35% on the day of its 2:1 bonus."""
import copy
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import capmove as CM
from finlit import livequote, search, worker
from finlit.screener import jobs, listing
from finlit.snapshot import build
from test_cap_ex_day_935 import Store
from test_integration import store  # noqa: F401  (fixture)

IST = timezone(timedelta(hours=5, minutes=30))
TODAY = date(2026, 12, 27)


def said(text, day="2026-12-01"):
    return {"date": day, "description": text}


# what each company filed, and the quote FinLit showed on 27 Dec
BOSCH = dict(notice=said("Bosch Limited has informed the Exchange that Record date for the purpose of Bonus & Split/Subdivision  is 23-Dec-2026."), day="2026-12-23",
             quote={"price": 2910.0, "changePct": -10.87, "change": -355.0, "previousClose": 3265.0, "marketCapCr": 8583.37, "asOf": "2026-12-24T15:57:17+05:30"})
CHOICE = dict(notice=said("Intimation regarding fixation of Friday, December 18, 2026, as the Record Date for determining the entitlement of eligible equity shareholders to receive Bonus Equity Shares of the Company."),
              day="2026-12-18",
              quote={"price": 365.55, "changePct": -0.35, "change": -1.3, "previousClose": 366.85, "marketCapCr": 8143.59, "asOf": "2026-12-24T15:30:00+05:30"})
SBCL = dict(notice=said("Shivalik Bimetal Controls Limited has informed the Exchange that Record date for the purpose of Bonus  is 24-Dec-2026."), day="2026-12-24",
            quote={"price": 392.1, "changePct": -66.35, "change": -773.3, "previousClose": 1165.4, "marketCapCr": 2258.66, "asOf": "2026-12-24T14:02:39+05:30"})
UTSSAV = dict(notice=said("Utssav CZ Gold Jewels Limited has informed the Exchange that Record date for the purpose of Bonus  is 16-Dec-2026."), day="2026-12-16",
              quote={"price": 338.4, "changePct": -5.0, "change": -17.8, "previousClose": 356.2, "marketCapCr": 1691.87, "asOf": "2026-12-24T10:15:56+05:30"})


@pytest.mark.parametrize("c", [BOSCH, CHOICE, SBCL, UTSSAV])
def test_the_record_date_is_read_from_the_companys_own_words(c):
    assert CM.action_days([c["notice"]], TODAY) == [c["day"]]


def test_a_consolidation_counts_and_consolidated_results_do_not():
    mittal = said("Mittal Life Style Limited has informed the Exchange that Record date for the purpose of Consolidation  is 15-Dec-2026.")
    assert CM.action_days([mittal], TODAY) == ["2026-12-15"]
    assert CM.action_days([said("Consolidated results approved; Record date for the purpose of Dividend is 20-Dec-2026.")], TODAY) == []
    assert CM.noticed([said("Consolidation of accounts of the subsidiaries", "2026-12-14")], "2026-12-15") is False
    q = CM.day_change({"price": 8.9, "changePct": 900.0, "change": 8.01, "previousClose": 0.89, "asOf": "2026-12-14T15:29:58+05:30"})      # the page showed +900%
    assert q["changePct"] is None and q["changeNote"] == "Day change not shown: being checked."


def test_a_settled_count_wins_over_a_hold(reliance_bundle, monkeypatch):
    """A person has read the filing: the value stands at once, on the page and in the lists, also on the day itself and with a hold from before."""
    from finlit import settled_shares as SS
    day = build(copy.deepcopy(reliance_bundle))["summary"]["quote"]["asOf"][:10]
    monkeypatch.setattr(CM, "ACTION_DAYS", max(CM.ACTION_DAYS, (date.today() - date.fromisoformat(day)).days + 1))
    monkeypatch.setattr(SS, "ROWS", {"RELIANCE": SS.Settled(full=100_00_00_000, day=date(2026, 12, 24), until=date(2999, 1, 1), link="x")})
    hold = {"since": day, "cap": 1.0, "shares": 1.0, "why": "action"}
    b = copy.deepcopy(reliance_bundle)
    b["announcements"] = [{"symbol": "RELIANCE", "date": day, "announcement_date": day, "category": "Record Date",
                           "description": f"Record date for the purpose of Bonus is {date.fromisoformat(day).strftime('%d-%b-%Y')}."}]
    b["heldQuote"] = {"price": 1100.0, "marketCapCr": None, "asOf": f"{day}T09:16:00+05:30", "capHold": hold}
    s = build(b)["summary"]
    assert s["quote"]["marketCapCr"] == s["profile"]["marketCapCr"] == round(s["quote"]["price"] * 100, 2) and s["profile"]["marketCapSource"] == "filing"
    assert "capHold" not in s["quote"] and "being checked" not in json.dumps([s["profile"], s["keyMetrics"], s["quote"]])
    stored = {"quote": {"price": 1200.0, "marketCapCr": None, "capHold": hold}, "profile": {"symbol": "RELIANCE", "marketCapSource": "checking", "marketCapNote": CM.note(hold)},
              "keyMetrics": [{"key": "market_cap", "value": None, "period": "Today"}]}
    worker.one_market_cap(stored)                                                                             # the quote job, on a report stored while it was held
    assert stored["quote"] == {"price": 1200.0, "marketCapCr": 120000.0} and stored["profile"]["marketCapSource"] == "filing" and stored["keyMetrics"][0]["value"] == 120000.0
    assert s["quote"]["changePct"] is None and s["quote"]["changeNote"]                                      # the day's change is left out all the same
    at = datetime(2026, 12, 24, 15, 30, tzinfo=IST)
    r = {"symbol": "RELIANCE", "price": 1200.0, "change_pct": -50.0, "market_cap": 9.0, "traded_at": at}
    listing.settle_counts([r], {"RELIANCE": dict(r)}, {"RELIANCE": {**r, "price": 2400.0, "traded_at": at - timedelta(days=1), "cap_hold": json.dumps(hold), "shares_day": None}}, {},
                          {"RELIANCE": ["2026-12-24"]})
    assert (r["market_cap"], r["cap_hold"], r["change_pct"]) == (120000.0, None, None)


def test_a_revised_date_takes_the_place_of_the_first():
    first = said("Stylam Industries Limited has informed the Exchange that Record date for the purpose of Split/Subdivision  is 28-Dec-2026.", "2026-12-19")
    then = said("Stylam Industries Limited has informed the Exchange that Revised Record date for the purpose of Split/Subdivision  is 08-Jan-2027.", "2026-12-21")
    assert CM.action_days([then, first], TODAY) == CM.action_days([first, then], TODAY) == ["2027-01-08"]
    later = said("Record date for the purpose of Bonus is 20-Jan-2027.", "2026-12-24")
    assert CM.action_days([later, then, first], TODAY) == ["2027-01-08", "2027-01-20"]


@pytest.mark.asyncio
async def test_the_lists_follow_a_revised_date_before_the_report_does():
    rows = [("STYLAMIND", "2026-12-19", "Record date for the purpose of Split/Subdivision is 28-Dec-2026."), ("STYLAMIND", "2026-12-21", "Revised Record date for the purpose of Split/Subdivision is 08-Jan-2027."),
            ("CHOICEIN", "2026-12-14", "Bonus: Intimation regarding fixation of the date")]

    class Conn:
        async def fetch(self, sql, *a):
            if sql == listing.ACTIONS_SQL:
                return [{"symbol": s, "item_date": date.fromisoformat(d), "text": t} for s, d, t in rows]
            return [{"symbol": "STYLAMIND", "days": '["2026-12-28"]'}, {"symbol": "CHOICEIN", "days": '["2026-12-18", "2026-09-01"]'}]
    assert await listing._actions(Conn(), TODAY) == {"STYLAMIND": ["2027-01-08"], "CHOICEIN": ["2026-12-18"]}


def test_a_date_that_is_not_the_record_date_is_not_taken():
    assert CM.action_days([said("Bonus approved at the meeting of December 2, 2026. Record date will be intimated later.")], TODAY) == []
    assert CM.action_days([said("Friday, December 18, 2026, as the Record Date for the interim dividend")], TODAY) == []


def test_an_announced_action_waits_for_the_new_count_not_for_ten_days():
    hold = {"since": "2026-12-18", "cap": 17228.01, "shares": 22.28, "why": "action"}                       # Choice: allotted on the 21st, the provider still old on the 26th
    assert not CM.ends(hold, 22.28, "2026-12-29", 365.0) and not CM.ends(hold, 22.28, "2027-01-25", 365.0)
    assert CM.ends(hold, 44.6, "2026-12-29", 365.0) and CM.ends(hold, 22.28, "2027-02-01", 365.0)      # the new shares; or 45 days on, for a person
    small = {"since": "2026-12-23", "cap": 100000.0, "shares": 100, "why": "action"}
    assert CM.ends(small, 110, "2026-12-29", 909.0) and not CM.ends(small, 101, "2026-12-29", 909.0)


# ------------------------------------------------------------------ the day's change

def test_the_change_over_the_day_is_left_out_with_its_words():
    q = CM.day_change({**SBCL["quote"], "actionDays": ["2026-12-24"]})
    assert q["price"] == 392.1 and q["change"] is q["changePct"] is q["previousClose"] is None
    assert q["changeNote"] == "Day change not shown: a bonus, split or consolidation of shares took effect on 24 Dec 2026."
    assert CM.day_change(dict(SBCL["quote"]))["changeNote"] == "Day change not shown: being checked."       # the notice was not read yet
    small = {"price": 909.0, "changePct": -9.1, "change": -91.0, "previousClose": 1000.0, "asOf": "2026-12-24T10:00:00+05:30", "actionDays": ["2026-12-24"]}
    assert CM.day_change(small)["changePct"] is None


@pytest.mark.parametrize("quote", [
    BOSCH["quote"] | {"actionDays": ["2026-12-23"]},                                                    # the day after: a real change
    {"price": 80.0, "changePct": -20.0, "change": -20.0, "previousClose": 100.0, "asOf": "2026-12-24T10:00:00+05:30"},
    {"price": 60.0, "changePct": -40.0, "change": -40.0, "previousClose": 100.0, "asOf": "2026-12-24T10:00:00+05:30", "capHold": {"since": "2026-12-24", "notice": False}},   # a real fall: nothing was announced
    {"price": 100.0, "changePct": None, "change": None, "previousClose": None, "asOf": None}, {"price": None}, {}])
def test_every_other_change_stays(quote):
    before = copy.deepcopy(quote)
    assert CM.day_change(quote) == before


def test_the_header_and_the_portfolio_the_day_and_the_day_after():
    held = {"price": 1165.4, "previousClose": 1150.0, "changePct": 1.34, "change": 15.4, "marketCapCr": 6712.7, "asOf": "2026-12-23T15:30:00+05:30", "actionDays": ["2026-12-24"]}
    day = livequote.overlay(held, {"price": 388.5, "previousClose": 1165.4, "changePct": -66.66, "change": -776.9, "asOf": "2026-12-24T09:16:00+05:30"})
    assert day["price"] == 388.5 and day["changePct"] is None and "24 Dec 2026" in day["changeNote"] and day["marketCapCr"] is None
    hour = livequote.overlay(day, {"price": 392.1, "previousClose": 1165.4, "changePct": -66.35, "change": -773.3, "asOf": "2026-12-24T10:16:00+05:30"})
    assert hour["price"] == 392.1 and hour["changePct"] is None                                          # the price goes on moving through the day
    assert livequote.overlay(day, {"price": 60.0, "previousClose": 170.0, "asOf": "2026-12-24T10:16:00+05:30"}) is None      # another company is still refused
    after = livequote.overlay(hour, {"price": 390.0, "previousClose": 385.4, "changePct": 1.19, "change": 4.6, "asOf": "2026-12-28T09:16:00+05:30"})
    assert after["changePct"] == 1.19 and after["previousClose"] == 385.4 and "changeNote" not in after


class Redis:
    def __init__(self, quotes, actions=None):
        self.q, self.a = {k: json.dumps(v).encode() for k, v in quotes.items()}, actions

    async def hmget(self, _k, syms):
        return [self.q.get(s) for s in syms]

    async def hgetall(self, _k):
        return {k.encode(): v for k, v in self.q.items()}

    async def get(self, k):
        assert k == livequote.ACTIONS_KEY
        if isinstance(self.a, Exception):
            raise self.a
        return json.dumps(self.a).encode() if self.a is not None else None


@pytest.mark.asyncio
async def test_the_latest_prices_every_list_reads():
    live = {"SBCL": SBCL["quote"], "SMALL": {"price": 909.0, "changePct": -9.1, "previousClose": 1000.0, "asOf": "2026-12-24T10:00:00+05:30"},
            "TCS": {"price": 4000.0, "changePct": 1.0, "previousClose": 3960.4, "asOf": "2026-12-24T10:00:00+05:30"}}
    got = await livequote.read(Redis(live, {"SBCL": ["2026-12-24"], "SMALL": ["2026-12-24"]}), list(live))
    assert (got["SBCL"]["changePct"], got["SMALL"]["changePct"], got["TCS"]["changePct"]) == (None, None, 1.0)
    held = {"price": 1165.4, "previousClose": 1150.0, "changePct": 1.34, "change": 15.4, "marketCapCr": 6712.7, "asOf": "2026-12-23T15:30:00+05:30"}
    page = livequote.overlay(held, got["SBCL"])                                                       # the new price is taken, its change is not
    assert (page["price"], page["changePct"], page["previousClose"], page["marketCapCr"]) == (392.1, None, None, None) and page["changeNote"]
    same = livequote.overlay({"price": 950.0, "previousClose": 1000.0, "changePct": -5.0, "asOf": "2026-12-24T09:30:00+05:30"}, got["SMALL"])
    assert same["price"] == 909.0 and same["changePct"] is None and same["changeNote"]                # a report that does not know the day: never worked out again
    fall = {"price": 60.0, "previousClose": 100.0, "changePct": -40.0, "asOf": "2026-12-24T09:30:00+05:30", "capHold": {"since": "2026-12-24", "cap": 1.0, "shares": 1.0, "notice": False}}
    real = livequote.overlay(fall, {"price": 59.0, "previousClose": 100.0, "changeNote": "x", "asOf": "2026-12-24T09:31:00+05:30"})
    assert real["changePct"] == -41.0 and "changeNote" not in real                                    # the filings were read and name nothing: a real fall is shown
    assert search.with_latest([["SBCL", 1165.4, 1.34, "2026-12-23"]], got)[0][1:4] == [392.1, None, "2026-12-24"]
    rows = search.with_latest([["SBCL", 383.0, -67.14, "2026-12-24"], ["TCS", 3990.0, 0.7, "2026-12-24"]], got)
    assert [r[1:3] for r in rows] == [[392.1, None], [4000.0, 1.0]]                                 # never worked out again from the row's own old change
    for broken in (None, ConnectionError()):                                                          # no record dates: the size of the break is enough for SBCL
        got = await livequote.read(Redis(live, broken))
        assert got["SBCL"]["changePct"] is None and got["TCS"]["changePct"] == 1.0


# ------------------------------------------------------------------ the report, the quote job, the screener

def test_the_page_on_the_day_itself(reliance_bundle, monkeypatch):
    before = build(copy.deepcopy(reliance_bundle))["summary"]["quote"]
    day = before["asOf"][:10]
    monkeypatch.setattr(CM, "ACTION_DAYS", max(CM.ACTION_DAYS, (date.today() - date.fromisoformat(day)).days + 1))      # the stored bundle is of an older day
    b = copy.deepcopy(reliance_bundle)
    b["announcements"] = [{"symbol": "RELIANCE", "date": day, "announcement_date": day, "category": "Record Date",
                           "description": f"Record date for the purpose of Bonus is {date.fromisoformat(day).strftime('%d-%b-%Y')}."}]
    q = build(b)["summary"]["quote"]
    assert before["changePct"] is not None and q["price"] == before["price"]
    assert q["changePct"] is q["change"] is q["previousClose"] is None and "a bonus, split or consolidation of shares took effect on" in q["changeNote"]


@pytest.mark.asyncio
async def test_the_quote_job_leaves_the_change_out_and_brings_the_next_days(monkeypatch):
    async def nothing(*a, **k):
        return None
    monkeypatch.setattr("finlit.scorelive.apply_live_price", nothing)
    monkeypatch.setattr(jobs, "refresh_metrics_for", nothing)

    class Provider:
        async def get(self, *a, **k):
            return {"ZZSBCL": self.row}
    st = Store({"quote": {"price": 1165.4, "changePct": 1.0, "previousClose": 1153.9, "marketCapCr": 6712.7, "asOf": "2026-12-23T15:30:00+05:30", "actionDays": ["2026-12-24"]},
                "profile": {"symbol": "ZZSBCL"}, "keyMetrics": []})
    p = Provider()
    p.row = {"current_price": 392.1, "change": -66.35, "market_cap": 2258.5, "tradetime": "2026-12-24T14:02:39Z"}
    await worker.refresh_quotes(p, st, [("ZZSBCL", "consolidated")])
    assert st.s["quote"]["price"] == 392.1 and st.s["quote"]["changePct"] is None and "24 Dec 2026" in st.s["quote"]["changeNote"]
    p.row = {"current_price": 390.0, "change": 1.19, "market_cap": 390.0 * 17.28, "tradetime": "2026-12-28T10:02:39Z"}
    await worker.refresh_quotes(p, st, [("ZZSBCL", "consolidated")])
    assert st.s["quote"]["changePct"] == 1.19 and "changeNote" not in st.s["quote"] and st.s["quote"]["marketCapCr"] == 6739.2


@pytest.mark.integration
async def test_the_screeners_row_and_the_lists(store, monkeypatch):  # noqa: F811
    """Through the job and the database: the filings and yesterday's rows in, today's rows out."""
    now = datetime.now(IST).replace(microsecond=0)
    ex, yesterday = now.date(), now - timedelta(days=1)
    came = {"ZZBIG": (392.1, -66.35, 2258.5), "ZZSMALL": (909.0, -9.1, 90900.0), "ZZCUT": (365.55, -9.0, 8143.59), "ZZNONE": (100.0, 0.5, 1000.0)}

    class Provider:
        async def get(self, *a, **k):
            return {s: {"current_price": p, "change": g, "market_cap": c, "tradetime": (now - timedelta(seconds=30)).isoformat()} for s, (p, g, c) in came.items()}

    async def no_universe(*a, **k):
        return None
    monkeypatch.setattr(worker, "refresh_universe", no_universe)
    monkeypatch.setattr(listing, "MIN_QUOTES", 1)
    monkeypatch.setattr(listing, "MIN_SHARE", 0.0)
    async with store.pool.acquire() as conn:
        before = [tuple(r) for r in await conn.fetch("SELECT * FROM listing_quotes")]
        await conn.executemany("INSERT INTO companies(symbol, name) VALUES ($1, $1) ON CONFLICT DO NOTHING", [(s,) for s in came])
        await conn.executemany("INSERT INTO listing_quotes(symbol, price, market_cap, traded_at, shares_day) VALUES ($1, $2, $3, $4, $5)",
                               [(s, p, c, yesterday, yesterday.date()) for s, p, c in (("ZZBIG", 1165.4, 6712.7), ("ZZSMALL", 1000.0, 100000.0), ("ZZCUT", 401.7, 8949.88), ("ZZNONE", 99.5, 995.0))])
        said_today = f"Record date for the purpose of Bonus  is {ex.strftime('%d-%b-%Y')}."
        await conn.executemany("INSERT INTO feed_items(kind, title, symbol, item_date, dedupe) VALUES ('document', $1, $2, $3, $4)", [
            (t, s, ex - timedelta(days=9), "zz935" + s) for s, t in (("ZZBIG", said_today), ("ZZSMALL", said_today),
                                                                    # a stored title is cut at 140 characters: the day fell away here, the report has read the whole notice
                                                                    ("ZZCUT", "Bonus: Intimation regarding fixation of the date for determining the entitlement of eligible equity"))])
        await conn.execute("INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at) VALUES ('ZZCUT', 'consolidated', 'summary', $1, 'e', now())",
                           json.dumps({"quote": {"actionDays": [ex.isoformat()]}}))
    try:
        for _ in range(2):                                                                                         # and the next run keeps them so
            assert (await listing.refresh_listing(Provider(), store, force=True))["heldBack"] == 3
            async with store.pool.acquire() as conn:
                got = {r["symbol"]: r for r in await conn.fetch("SELECT symbol, change_pct::float8 AS c, market_cap::float8 AS m, cap_hold FROM listing_quotes")}
            for s in ("ZZBIG", "ZZSMALL", "ZZCUT"):
                assert got[s]["m"] is None and got[s]["c"] is None and json.loads(got[s]["cap_hold"])["why"] == "action", s
            assert (got["ZZNONE"]["m"], got["ZZNONE"]["c"]) == (1000.0, 0.5)
        assert await livequote.action_days(store.redis) == {s: [ex.isoformat()] for s in ("ZZBIG", "ZZSMALL", "ZZCUT")}
    finally:
        await store.redis.delete(livequote.ACTIONS_KEY)
        async with store.pool.acquire() as conn:
            await conn.execute("DELETE FROM listing_quotes")
            if before:
                await conn.copy_records_to_table("listing_quotes", records=before)
            for t in ("feed_items", "snapshots", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol LIKE 'ZZ%'")


@pytest.mark.asyncio
async def test_a_change_left_out_is_cleared_in_the_company_list(monkeypatch):
    """scores.change_pct kept its old figure when the new one was empty."""
    ran = []

    class Conn:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        async def executemany(self, sql, rows):
            ran.append((sql, rows))

    class S:
        pool = type("P", (), {"acquire": lambda self: Conn()})()

        async def metric_inputs(self, _c):
            return {}

        async def get_section(self, *a):
            return json.dumps({"quote": {"price": 392.1, "changePct": None, "changeNote": "x"}, "profile": {}}).encode(), "e"
    monkeypatch.setattr(jobs, "compute", lambda s: {"price": 392.1})
    await jobs.refresh_metrics_for(S(), [("SBCL", "consolidated")])
    assert "CASE WHEN $11 THEN NULL" in ran[0][0] and ran[0][1][0][-1] is True and len(ran[0][1][0]) == 11
