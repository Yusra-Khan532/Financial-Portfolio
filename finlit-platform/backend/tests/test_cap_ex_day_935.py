"""Task #935, step C3: the market value over a bonus or a split. Figures are made up: 100 crore
shares at Rs 1,000. The days follow Utssav CZ Gold's bonus of December 2026: notice on the 9th, record date the 16th, new shares allotted on the 17th."""
import copy
import json
from datetime import date

import pytest

from finlit import capmove as CM
from finlit import livequote, scorelive, worker
from finlit.normalize import market
from finlit.screener import compute as screener_compute
from finlit.screener import jobs
from finlit.snapshot import build

NOTICE = {"date": "2026-12-09", "description": "Made Up Limited has informed the Exchange that Record date for the purpose of Bonus  is 16-Dec-2026."}
NONE = {"t": [], "c": []}


def q(price, shares, day, hh="15:59", **more):
    return {"price": price, "previousClose": price, "marketCapCr": round(price * shares, 2), "asOf": f"{day}T{hh}:00+05:30", "sharesDay": day, **more}


HELD = q(1000.0, 100, "2026-12-15")


# ------------------------------------------------------------------ the rule

def test_the_record_date_is_read_only_from_a_notice_of_a_bonus_or_split():
    day = date(2026, 12, 10)
    assert CM.action_days([NOTICE, NOTICE], day) == ["2026-12-16"]
    assert CM.action_days([{"description": "Record Date for Sub-Division of equity shares is fixed as 2nd January, 2027"}], day) == ["2027-01-02"]
    for text in ("Record date for the purpose of Dividend  is 20-Dec-2026.", "Bonus at the ratio of 1 : 1 approved on October 23, 2026", "Record date for Bonus is 31-Feb-2027", ""):
        assert CM.action_days([{"description": text}], day) == [], text
    assert CM.action_days([NOTICE], date(2027, 2, 10)) == [] and CM.action_days(None, day) == [] and CM.action_days(["odd"], day) == []


@pytest.mark.parametrize("price,held_back", [(500.0, True), (200.0, True), (700.0, True), (5000.0, True), (710.0, False), (800.0, False), (1200.0, False), (1420.0, False)])
def test_a_jump_holds_the_value_and_an_ordinary_day_moves_it(price, held_back):
    got = CM.moved(HELD, price, "2026-12-16T09:16:00+05:30")
    assert ("capHold" in got, got.get("marketCapCr")) == (held_back, None if held_back else round(price * 100, 2))


def test_two_prices_weeks_apart_are_not_a_jump():
    assert CM.moved(HELD, 600.0, "2027-01-20T10:00:00+05:30")["marketCapCr"] == 60000.0


def test_a_small_bonus_is_held_from_its_announced_day_only():
    held = {**HELD, "actionDays": ["2026-12-16"]}
    assert CM.moved(held, 990.0, "2026-12-15T15:59:30+05:30")["marketCapCr"] == 99000.0
    got = CM.moved(held, 909.0, "2026-12-16T09:16:00+05:30")
    assert "marketCapCr" not in got and got["capHold"] == {"since": "2026-12-16", "cap": 100000.0, "shares": 100.0, "why": "action"}
    assert CM.note(got["capHold"]) == "Not available, being checked since 16 Dec 2026."          # never a hint at a reason


@pytest.mark.parametrize("count,day,price,ended", [
    (100, "2026-12-16", 500.0, False),        # the ex-day's own file: the new price, the old count
    (200, "2026-12-15", 500.0, False),        # a count of before the day
    (200, "2026-12-18", 505.0, True),         # the new shares are in
    (110, "2026-12-18", 505.0, False),        # changed, but the value would still be half: a small allotment in between
    (100, "2026-12-25", 505.0, False),
    (100, "2026-12-26", 505.0, True),         # ten days on and still unchanged: a real fall
])
def test_when_the_hold_ends(count, day, price, ended):
    assert CM.ends({"since": "2026-12-16", "cap": 100000.0, "shares": 100.0, "why": "jump"}, count, day, price) is ended


HOLD = {"since": "2026-12-16", "cap": 100000.0, "shares": 100.0, "why": "jump"}


@pytest.mark.parametrize("notice,count,day,ended", [
    (False, 100, "2026-12-18", False),        # Wednesday the 16th: two sessions
    (False, 100, "2026-12-20", False),        # a Sunday adds none
    (False, 100, "2026-12-21", True),         # the third session, Monday: a real fall
    (False, 110, "2026-12-21", False),        # the count did change: something is going on after all
    (True, 100, "2026-12-21", False), (True, 100, "2026-12-26", True),
    (None, 100, "2026-12-21", False),         # the notices were not read yet: the longer wait
])
def test_without_a_notice_three_sessions_are_enough(notice, count, day, ended):
    assert CM.ends({**HOLD, "notice": notice}, count, day, 505.0) is ended


def test_a_listed_exchange_holiday_is_not_a_session():
    assert CM.sessions_after(date(2026, 12, 23), date(2026, 12, 28)) == 2                 # the 24th and the 28th; Christmas and the weekend are none


def test_which_notices_count():
    def got(text, day="2026-12-09"):
        return CM.noticed([{"date": day, "description": text}], "2026-12-16")
    for text in (NOTICE["description"], "Board approved bonus at the ratio of 1 : 1", "Sub-division of equity shares", "Scheme of Arrangement approved by NCLT", "Demerger of the retail business"):
        assert got(text) is True, text
    for text in ("Investors call", "Allotment of shares under ESOP", "Record date for the purpose of Dividend"):
        assert got(text) is False, text
    assert got(NOTICE["description"], "2026-09-01") is False and CM.noticed([], "2026-12-16") is None and CM.noticed(None, "2026-12-16") is None
    q1 = {"price": 500.0, "capHold": HOLD}
    assert CM.with_notice(q1, [{"date": "2026-12-15", "description": "Investors call"}])["capHold"]["notice"] is False
    assert CM.with_notice(q1, None) is q1 and "notice" not in HOLD
    seen = CM.with_notice(q1, [NOTICE])
    assert seen["capHold"]["notice"] is True and CM.with_notice(seen, [{"date": "2026-12-20", "description": "Investors call"}]) is seen


# ------------------------------------------------------------------ the places that move a value with a price

def test_the_build_over_a_bonus():
    held, why = market.newest_quote(q(500.0, 100, "2026-12-16", "15:30"), HELD, NONE)                  # the ex-day: old count
    assert why is None and held["price"] == 500.0 and held["marketCapCr"] is None and held["capHold"]["why"] == "jump"
    again, _ = market.newest_quote(q(500.0, 100, "2026-12-16", "15:30"), {**held, "price": 504.0, "asOf": "2026-12-17T15:59:00+05:30"}, NONE)
    assert again["price"] == 504.0 and again["marketCapCr"] is None                                      # a stored copy changes nothing
    done, _ = market.newest_quote(q(510.0, 200, "2026-12-18"), again, NONE)
    assert done["marketCapCr"] == 102000.0 and done["sharesDay"] == "2026-12-18" and "capHold" not in done
    later, _ = market.newest_quote({"price": 510.0, "marketCapCr": None, "asOf": "2026-12-18T15:59:00+05:30"}, again, NONE)
    assert later["price"] == 510.0 and later.get("marketCapCr") is None and later["capHold"]           # a company no provider gives a count for
    candle, why = market.newest_quote({}, HELD, {"t": ["2026-12-15", "2026-12-16"], "c": [1000.0, 200.0]})
    assert why == "candle" and candle["price"] == 200.0 and candle["marketCapCr"] is None                # a 5:1 split seen first in the candles


def test_when_the_provider_has_both_on_the_day_itself_there_is_no_pause():
    out, _ = market.newest_quote(q(500.0, 200, "2026-12-16"), HELD, NONE)
    assert out["marketCapCr"] == 100000.0 and "capHold" not in out


def test_the_live_price_in_the_header_and_the_portfolio():
    day = {"price": 500.0, "previousClose": 1000.0, "asOf": "2026-12-16T09:16:00+05:30"}
    first = livequote.overlay(HELD, day)
    assert first["price"] == 500.0 and first["marketCapCr"] is None
    second = livequote.overlay(first, {"price": 505.0, "previousClose": 500.0, "asOf": "2026-12-17T09:16:00+05:30"})
    assert second["price"] == 505.0 and second["marketCapCr"] is None                          # the next day's price is taken, not refused
    assert livequote.overlay(HELD, {"price": 20.0, "previousClose": 19.9, "asOf": "2026-12-16T09:16:00+05:30"}) is None      # a wrong company still is


class Store:
    def __init__(self, summary):
        self.s, self.redis = summary, self

    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True

    async def hmget(self, k, x):
        return [None] * len(x)

    async def hset(self, *a, **k):
        pass

    async def expire(self, *a):
        pass

    async def get_section(self, *a):
        return json.dumps(self.s).encode(), "e"

    async def save_snapshot(self, _s, _b, sections):
        self.s = json.loads(json.dumps(sections["summary"]))


@pytest.mark.asyncio
async def test_the_quote_job_through_the_days_of_a_bonus(monkeypatch):
    from finlit import dhan

    async def nothing(*a, **k):
        return None

    async def ids(_s, syms):
        return {s: ("NSE_EQ", "1") for s in syms}
    monkeypatch.setattr(scorelive, "apply_live_price", nothing)
    monkeypatch.setattr(jobs, "refresh_metrics_for", nothing)
    monkeypatch.setattr(dhan, "security_map", ids)

    class Dhan:
        configured = True

        async def quotes(self, _ids):
            return {("NSE_EQ", "1"): {"last_price": self.p, "net_change": self.p - self.prev, "ohlc": {"close": self.prev}, "last_trade_time": f"{self.d} 15:29:00"}}

    class Provider:                      # a daily file that has the new shares from the 18th
        async def get(self, *a, **k):
            return {"ZZB": {"current_price": 515.0, "change": 1.0, "market_cap": 515.0 * 200, "tradetime": "2026-12-18T15:30:00Z"}}
    st = Store({"quote": dict(HELD), "profile": {"symbol": "ZZB", "marketCapCr": 100000.0}, "keyMetrics": [{"key": "market_cap", "value": 100000.0, "period": "Today"}]})
    dc = Dhan()
    for dc.d, dc.p, dc.prev in (("16/12/2026", 500.0, 1000.0), ("17/12/2026", 505.0, 500.0)):
        await worker.refresh_quotes(Provider(), st, [("ZZB", "consolidated")], dhan_client=dc)
        assert st.s["quote"]["price"] == dc.p and st.s["quote"].get("marketCapCr") is None and st.s["quote"]["capHold"]["since"] == "2026-12-16"
        assert st.s["profile"]["marketCapCr"] is None and st.s["profile"]["marketCapSource"] == "checking" and "being checked" in st.s["profile"]["marketCapNote"]
        assert st.s["keyMetrics"][0]["value"] is None
    await worker.refresh_quotes(Provider(), st, [("ZZB", "consolidated")])                                   # no Dhan: the provider's own quote
    assert st.s["quote"]["marketCapCr"] == st.s["profile"]["marketCapCr"] == st.s["keyMetrics"][0]["value"] == 103000.0
    assert "capHold" not in st.s["quote"] and "marketCapNote" not in st.s["profile"] and st.s["profile"]["marketCapSource"] == "quote"


# ------------------------------------------------------------------ the page

def _bundle(base, factor, count=1.0, trade_day="2026-09-30"):
    b = copy.deepcopy(base)
    raw = b["quote"]["RELIANCE"]
    raw["current_price"] = round(raw["current_price"] * factor, 2)
    raw["market_cap"] = raw["market_cap"] * factor * count
    return b


def test_the_page_while_the_value_is_held_back(reliance_bundle):
    before = build(copy.deepcopy(reliance_bundle))["summary"]["quote"]
    b = _bundle(reliance_bundle, 0.5)
    b["heldQuote"] = {**before, "asOf": before["asOf"][:10] + "T09:00:00+05:30"}
    s = build(b)
    prof, view = s["summary"]["profile"], s["ratios"]
    assert s["summary"]["quote"].get("marketCapCr") is None and prof["marketCapCr"] is None and prof["marketCapSource"] == "checking"
    for k in ("market_cap", "pe", "pb", "ps", "ev_ebitda"):
        assert k not in view["latest"] and view["blanks"][k] == prof["marketCapNote"], k
    m = screener_compute.compute(s)
    assert m.get("market_cap") is None and m.get("pe") is None and m.get("enterprise_value") is None
    b = _bundle(reliance_bundle, 0.5, 2.0)                                   # price and count together: nothing is held back
    b["heldQuote"] = {**before, "asOf": before["asOf"][:10] + "T09:00:00+05:30"}
    assert build(b)["summary"]["quote"]["marketCapCr"] == pytest.approx(before["marketCapCr"], rel=1e-3)


def test_the_build_keeps_the_record_dates_ahead(reliance_bundle):
    ahead = date.today().replace(year=date.today().year + 1, day=15)
    b = copy.deepcopy(reliance_bundle)
    b["announcements"] = [{"symbol": "RELIANCE", "date": "2026-12-09", "announcement_date": "2026-12-09", "category": "Record Date",
                           "description": f"Record date for the purpose of Bonus is {ahead.strftime('%d-%b-%Y')}."}]
    got = build(b)
    if got["events"]["announcements"]:
        assert got["summary"]["quote"]["actionDays"] == [ahead.isoformat()]
    else:
        pytest.fail("the announcement was not read: the made-up row has another shape than the provider's")


@pytest.mark.asyncio
async def test_the_text_search_engines_read_follows_a_settled_count_before_the_rebuild(monkeypatch, reliance_bundle):
    """Seen live on 27 Dec 2026, half an hour after the deploy: Evonile's page showed the settled figure, its description still Rs 6,425 crore. That text is
    made from the stored sections by its own query, past the guard in store.get_section."""
    from finlit import seofacts
    from finlit import settled_shares as SS
    s = build(copy.deepcopy(reliance_bundle))
    s["summary"]["profile"]["symbol"] = "ZZSET"
    s["summary"]["quote"].update(price=200.0, marketCapCr=6425.0)
    monkeypatch.setattr(SS, "ROWS", {"ZZSET": SS.Settled(full=10_00_00_000, day=date(2026, 12, 4), until=date(2999, 1, 1), link="x")})

    class Conn:
        async def fetch(self, _sql, _sym, sections):
            return [{"statement": "standalone", "section": k, "body": json.dumps(s[k], default=str)} for k in sections if k in s]
    facts, _ = await seofacts.company_facts(Conn(), "ZZSET", False)
    assert facts["metrics"]["market_cap"]["v"] == 2000.0 and "pb" not in facts["metrics"] and facts["capNote"].startswith("10,00,00,000 fully paid shares")
    plain, _ = await seofacts.company_facts(Conn(), "ZZOTHER", False)
    assert plain["metrics"]["market_cap"]["v"] != 2000.0


def test_a_provider_that_had_the_new_count_before_the_day_costs_a_pause_never_a_wrong_value(monkeypatch):
    """The provider carried the shares of a 1:1 bonus before its record date (200 crore instead of 100). On the day the price halves and the count stays:
    from here that looks like an old count, so the value is left out, with its words, until ACTION_DAYS have passed or a person settles the count."""
    held = {**q(1000.0, 200, "2026-12-15"), "actionDays": ["2026-12-16"]}
    day = market.newest_count({"price": 500.0, "asOf": "2026-12-16T15:59:00+05:30"}, q(500.0, 200, "2026-12-16"), held)
    assert day.get("marketCapCr") is None and day["capHold"]["why"] == "action" and CM.note(day["capHold"]) == "Not available, being checked since 16 Dec 2026."
    later = market.newest_count({"price": 505.0, "asOf": "2027-01-20T15:59:00+05:30"}, q(505.0, 200, "2027-01-20"), day)
    assert later.get("marketCapCr") is None                                                    # five weeks on: still said to be checked
    done = market.newest_count({"price": 505.0, "asOf": "2027-02-01T15:59:00+05:30"}, q(505.0, 200, "2027-02-01"), later)
    assert done["marketCapCr"] == 101000.0 and "capHold" not in done
    from finlit import settled_shares as S
    monkeypatch.setitem(S.ROWS, "MADEUP", S.Settled(full=2_000_000_000, day=date(2026, 12, 17), until=date(2099, 1, 1), price=500.0, link="https://example.com/x.pdf"))
    assert S.on_quote(day, "MADEUP")["marketCapCr"] == 100000.0                                 # a settled row ends it at once
