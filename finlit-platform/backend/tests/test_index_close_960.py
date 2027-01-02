"""Task #960: an index's level is the day's CLOSE only when it was read after the closing auction (indices.FINAL_FROM). The real figures of 31 Dec 2026: at
15:38 Nifty 50 stood at 25,260.40 (+0.72%), NSE closed it at 25,309.90 (+0.92%); the Sensex, up 702.77 points at 82,249.19, read +4.04 and +0.00%."""
import json
import time
from datetime import date, datetime

import pytest

from finlit import indices
from test_indices_dhan import IST, Clock, FakeDhan, live_app, raw, settle

CODES = ("NIF50", "NIFBAN", "SNSXSENSEX")
PREV = {"NIF50": 25078.65, "NIFBAN": 62650.0, "SNSXSENSEX": 81546.42}
EARLY = {"NIF50": 25260.40, "NIFBAN": 62834.65, "SNSXSENSEX": 82253.23}
CLOSE = {"NIF50": 25309.90, "NIFBAN": 62959.55, "SNSXSENSEX": 82249.19}
at = lambda h, m, d=31: datetime(2026, 12, d, h, m, tzinfo=IST)   # noqa: E731   Thursday 31 Dec 2026


def row(code, close, points, day):
    return {"code": code, "name": indices.DHAN_INDEX[code][2], "group": "Broad market", "exchange": indices.exchange_of(code), "close": close, "points": points,
            "changePct": round(points / (close - points) * 100, 2), "open": None, "high": None, "low": None, "pe": 21.0, "pb": 3.0, "divYield": 1.3, "date": day}


def feed(filed=False, sensex_day="2026-12-23"):
    """FinEdge's feed: 30 Dec's closes, with a Sensex row that is days late (as it was); `filed` = the day's own rows are in."""
    if filed:
        items = [row(c, CLOSE[c], round(CLOSE[c] - PREV[c], 2), "2026-12-31") for c in CODES]
    else:
        items = [row("NIF50", PREV["NIF50"], -196.2, "2026-12-30"), row("NIFBAN", PREV["NIFBAN"], -150.0, "2026-12-30"), row("SNSXSENSEX", 83000.0, 10.0, sensex_day)]
    return {"key": list(CODES), "items": items}


def dhan_says(clock):
    """Dhan as it was that day: before 15:41 the level before the auction's result, then the close; after the bell a BSE index's "previous close" is its own close."""
    def answer(ids):
        by = {indices.DHAN_INDEX[c][0]: c for c in CODES}
        out = {("NSE_EQ", "2885"): {"last_price": 1231.0, "net_change": 10.3, "last_trade_time": clock.at.strftime("%d/%m/%Y %H:%M:%S")}}
        for seg, sid in ids:
            if seg == "IDX_I" and sid in by:
                c, over = by[sid], clock.at.time() >= datetime(2026, 1, 1, 15, 41).time()
                level = CLOSE[c] if over else EARLY[c]
                prev = CLOSE[c] if c.startswith("SNSX") and clock.at.time() >= indices.SESSION[1] else PREV[c]
                out[(seg, sid)] = raw(level, round(level - prev, 2), clock.at)
        return out
    return answer


class Site:
    def __init__(self, monkeypatch, when, filed=False, fail=False):
        self.clock = Clock(monkeypatch, when)
        self.fake = FakeDhan(dhan_says(self.clock), fail=fail)
        self.app, self.c = live_app(self.fake)
        self.file(filed)

    def file(self, filed):
        self.app.state.store.redis.d["idx:feed"] = json.dumps({"t": time.time() + 10 ** 6, "v": feed(filed)})

    async def visit(self, when=None):
        """One visitor at `when`; the saved Dhan copy counts as due, as it is a minute later."""
        if when:
            self.clock.at = when
        d = self.app.state.store.redis.d
        if d.get(indices.DHAN_KEY):
            d[indices.DHAN_KEY] = json.dumps({**indices.read_saved(d[indices.DHAN_KEY]), "t": time.time() - 61})
        body = (await self.c.get("/api/indices")).json()
        await settle()
        return {x["code"]: x for x in body["items"]}, body


def test_one_place_says_when_a_level_is_the_close():
    day = date(2026, 12, 31)
    assert [indices.is_final(at(15, m), day) for m in (29, 39, 45, 49, 50, 52)] == [False, False, False, False, True, True]
    assert indices.is_final("2026-12-31T16:05:00+05:30", day) and indices.is_final("2026-12-31T10:20:00+00:00", day)       # 15:50 in India
    assert not indices.is_final(at(16, 5, 30), day) and not indices.is_final("", day) and not indices.is_final(None, day)
    assert [indices.dhan_window(at(*t)) for t in ((15, 40), (15, 52), (16, 0), (16, 1), (23, 30))] == [True, True, True, False, False]


async def test_the_whole_day(monkeypatch):
    s = Site(monkeypatch, at(11, 0))
    await s.visit()
    for h, m in ((15, 29), (15, 39)):                                  # the level before the auction's result, with its own time; not the close
        await s.visit(at(h, m))
        x, _ = await s.visit()
        assert (x["NIF50"]["close"], x["NIF50"]["changePct"], x["NIF50"]["source"], x["NIF50"]["time"][11:16]) == (25260.40, 0.72, "dhan", f"{h}:{m}")
        assert (x["SNSXSENSEX"]["points"], x["SNSXSENSEX"]["changePct"]) == (706.81, 0.87)                                 # never +4.04, +0.00%
    x, b = await s.visit(at(15, 52))                                   # nothing final is read yet: the last close with its own day, never the 15:39 level
    assert (x["NIF50"]["close"], x["NIF50"]["date"], x["NIF50"]["source"]) == (25078.65, "2026-12-30", "finedge") and b["live"] is False
    x, _ = await s.visit()                                             # a moment later: the closing reading
    for c, pct in (("NIF50", 0.92), ("NIFBAN", 0.49), ("SNSXSENSEX", 0.86)):
        assert (x[c]["close"], x[c]["changePct"], x[c]["date"]) == (CLOSE[c], pct, "2026-12-31"), c
    await s.visit(at(16, 0))
    asked = len(s.fake.asked)
    for h, m in ((16, 5), (20, 0), (23, 30)):                          # it stays all evening, and Dhan is not asked again
        x, b = await s.visit(at(h, m))
        assert x["NIF50"]["close"] == 25309.90 and x["SNSXSENSEX"]["points"] == 702.77 and b["marketOpen"] is False
    assert len(s.fake.asked) == asked
    x, b = await s.visit(datetime(2027, 1, 1, 8, 0, tzinfo=IST))       # next morning: never as a level of today; the kept close, with its own day, as FinEdge's row is older (#660, O1)
    for c in CODES:
        assert (x[c]["close"], x[c]["date"], x[c]["source"]) == (CLOSE[c], "2026-12-31", "close"), c
    assert b["live"] is False and len(s.fake.asked) == asked
    s.file(True)                                                       # FinEdge files the day: its own row answers
    x, _ = await s.visit()
    assert {(x[c]["close"], x[c]["source"]) for c in CODES} == {(CLOSE[c], "finedge") for c in CODES}


def test_at_1550_the_reading_of_a_minute_ago_stays_with_its_time_but_is_not_handed_out_as_the_close():
    dh = {"t": at(15, 49).isoformat(), "q": {"NIF50": row("NIF50", 25309.90, 231.25, "2026-12-31") | {"time": at(15, 49).isoformat()}}}
    now = at(15, 50)
    assert indices.overlay(feed(), dh, now)["items"][0]["close"] == 25309.90 and indices.close_of(feed(), dh, "NIF50", now.date(), now) is None
    assert indices.overlay(feed(), dh, at(15, 53))["items"][0]["date"] == "2026-12-30"


async def test_the_official_row_of_the_day_wins_once_it_is_filed(monkeypatch):
    s = Site(monkeypatch, at(15, 55), filed=True)
    s.app.state.store.redis.d[indices.DHAN_KEY] = json.dumps({"t": time.time(), "v": {"t": at(15, 55).isoformat(), "q": {
        "NIF50": {**row("NIF50", 25305.0, 226.35, "2026-12-31"), "time": at(15, 55).isoformat()}}}})
    x, _ = await s.visit()
    assert {(x[c]["close"], x[c]["source"]) for c in CODES} == {(CLOSE[c], "finedge") for c in CODES} and x["SNSXSENSEX"]["points"] == 702.77
    early = indices.overlay(feed(True), {"t": at(11, 0).isoformat(), "q": {"NIF50": row("NIF50", 25200.0, 121.35, "2026-12-31") | {"time": None}}}, at(11, 1))
    assert early["items"][0]["close"] == 25200.0                       # during the session Dhan's live level stands, whatever is filed


async def test_nobody_was_there_or_dhan_failed_after_the_auction(monkeypatch):
    s = Site(monkeypatch, at(15, 38))
    await s.visit()                                                    # the last visitor of the day
    x, _ = await s.visit(at(17, 40))                                   # the next one waits for the closing reading and gets it
    assert x["NIF50"]["close"] == 25309.90 and len(s.fake.asked) == 2
    assert x["SNSXSENSEX"]["close"] == 82249.19 and x["SNSXSENSEX"]["points"] is None    # no reading of the session tells its previous close: no move, not 0.00%

    s = Site(monkeypatch, at(11, 0))
    await s.visit()
    s.fake.fail = True
    x, _ = await s.visit(at(16, 5))
    assert x["NIF50"]["close"] == 25078.65 and x["NIF50"]["date"] == "2026-12-30"        # never the earlier level
    asked = len(s.fake.asked)
    await s.visit(at(16, 7))
    assert len(s.fake.asked) == asked                                  # not every minute
    s.fake.fail = False
    x, _ = await s.visit(at(16, 11))
    assert x["NIF50"]["close"] == 25309.90 and x["SNSXSENSEX"]["points"] == 702.77       # the previous close of the morning outlived the failure
    s = Site(monkeypatch, at(23, 30))
    await s.visit()
    assert s.fake.asked == []                                          # after 23:00 nothing is asked


async def test_a_holiday_and_a_weekend_ask_once_at_most(monkeypatch):
    s = Site(monkeypatch, datetime(2026, 12, 25, 17, 0, tzinfo=IST))   # Christmas, a Friday: RELIANCE last traded the day before
    s.fake.answer = lambda ids: {("NSE_EQ", "2885"): {"last_price": 1231.0, "net_change": 1.0, "last_trade_time": "24/12/2026 15:39:00"}}
    for m in (0, 10, 20):
        await s.visit(datetime(2026, 12, 25, 17, m, tzinfo=IST))
    assert len(s.fake.asked) == 1 and indices.read_saved(s.app.state.store.redis.d[indices.DHAN_KEY])["v"]["closed"] == "2026-12-25"
    s = Site(monkeypatch, datetime(2027, 1, 2, 17, 0, tzinfo=IST))     # a Saturday
    await s.visit()
    assert s.fake.asked == []


@pytest.mark.parametrize("h,m,want", [(15, 29, None), (15, 39, None), (15, 45, None), (15, 52, 25309.90), (23, 30, 25309.90)])
def test_the_close_other_pages_ask_for(h, m, want):
    dh = {"t": at(h, m).isoformat() if h == 15 else at(15, 55).isoformat(), "q": {"NIF50": row("NIF50", 25309.90, 231.25, "2026-12-31") | {"time": None}}}
    assert indices.close_of(feed(), dh, "NIF50", date(2026, 12, 31), at(h, m)) == want
    assert indices.close_of(feed(), {**dh, "t": at(15, 38).isoformat()}, "NIF50", date(2026, 12, 31), at(16, 5)) is None       # a 15:38 level is never handed out
    assert indices.close_of(feed(True), None, "NIF50", date(2026, 12, 31), at(20, 0)) == 25309.90
