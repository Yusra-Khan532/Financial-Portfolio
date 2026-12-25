"""OWN-AI (train 25, 23 Dec 2026): with no model, the week's scheduled releases (ECO-20) and big market events (NEW-12: data, central banks,
results, expiries) are read from the Global Desk's economic calendar (each row as the route's own view() shapes it) and FinLit's results
calendar; an expected figure is the calendar's published forecast cell with its source, never FinLit's view; F&O expiries are said as not
held; the desk closed is said in its words."""
from __future__ import annotations

import datetime as dt
from datetime import datetime

import pytest

from finlit.ask import ladder
from finlit.ask.world import CLOSED
from finlit.world import calendar_api as CA
from test_world_calendar import NAMES, UTC, _ev

WED = dt.date(2026, 12, 23)
ECO20 = "Which data releases are due this week, and what is expected?"
NEW12 = "What are the big market events this week (data, central banks, results, expiries)?"


@pytest.mark.parametrize("q, want", [
    (ECO20, ("2026-12-23", "2026-12-27", "this week", False, False, True)),
    (NEW12, ("2026-12-23", "2026-12-27", "this week", True, True, False)),
    ("What economic data is due tomorrow?", ("2026-12-24", "2026-12-24", "tomorrow", False, False, False)),
    ("Which central bank meetings are next week?", ("2026-12-28", "2027-01-03", "next week", False, False, False)),
])
def test_the_weeks_releases_and_events_read_the_calendars(q, want):
    a = ladder.events_ask(q, WED)
    assert (a["from"], a["to"], a["when"], a["results"], a["expiry"], a["expected"]) == want


@pytest.mark.parametrize("q", ["How will this week's data releases affect the Nifty?", "Why did the market fall on last week's data releases?",
                               "How have markets reacted to big events historically?", "Should I buy before the key events this week?",
                               "What are the big market events?"])                                                  # no window
def test_an_impact_a_reason_a_past_week_history_advice_or_no_window_does_not(q):
    assert ladder.events_ask(q, WED) is None


NOW = datetime(2026, 12, 23, 3, 0, tzinfo=UTC)


def rows():
    evs = [_ev(id=1, key="a", title="Initial jobless claims", importance=3, consensus="225K", prior="230K", values_source="nasdaq-econ-calendar",
               values_at=NOW, scheduled_at=datetime(2026, 12, 24, 13, 30, tzinfo=UTC)),
           _ev(id=2, key="b", country="IN", country_name="India", title="Bank loan growth (fortnightly)", importance=3, prior="11.4%",
               scheduled_at=datetime(2026, 12, 26, 11, 30, tzinfo=UTC)),
           _ev(id=3, key="c", title="Pending home sales", importance=1, scheduled_at=datetime(2026, 12, 24, 15, 0, tzinfo=UTC)),   # low: left out
           _ev(id=4, key="d", title="GDP (final)", importance=3, scheduled_at=datetime(2027, 1, 7, 13, 30, tzinfo=UTC))]           # outside
    return {"events": [CA.view(e, NOW, {}, NAMES) for e in evs]}


def test_lines_list_the_high_importance_releases_by_time_with_the_published_forecast_and_prior():
    got = ladder.events_lines(ladder.events_ask(ECO20, WED), rows())
    assert got[0].startswith("- Releases and meetings of high importance for India this week (2026-12-23 to 2026-12-27), from the Global Desk's "
                             "economic calendar, times in IST") and "not FinLit's view" in got[0]
    assert got[1] == "- Thu 24 Dec, 19:00: United States, Initial jobless claims; Consensus (Nasdaq) 225K; prior 230K."
    assert got[2] == "- Sat 26 Dec, 17:00: India, Bank loan growth (fortnightly); prior 11.4%."
    assert len(got) == 3
    plain = ladder.events_lines(ladder.events_ask(NEW12, WED), rows())
    assert plain[1] == "- Thu 24 Dec, 19:00: United States, Initial jobless claims; prior 230K."          # no forecast unless asked


def test_the_desk_closed_nothing_due_or_a_failed_read_is_said():
    a = ladder.events_ask(ECO20, WED)
    closed = ladder.events_lines(a, None, CLOSED)
    none = ladder.events_lines(a, {"events": []})
    assert closed == [f"- {CLOSED} (finlitventures.com/world/calendar)"]
    assert all(ladder._NOT_HELD_LINE.match(x) for x in closed + none + ladder.events_lines(a, None))


class _Gw:
    def __init__(self, closed=False):
        self.asked, self.closed = [], closed

    async def json(self, path, params=None, **kw):
        self.asked.append((path, dict(params or {})))
        if path == "/api/world/calendar":
            if self.closed:
                raise RuntimeError(CLOSED)
            return rows()
        if path == "/api/results/quarter":
            return {"quarter": {"label": "Q3 FY27"}, "rows": [{"symbol": "TCS", "name": "Tata Consultancy Services", "date": "2026-12-24"}]}
        raise RuntimeError("not this route")


async def test_the_ladder_gives_the_weeks_events_with_the_nifty_results_and_says_expiries_are_not_held(monkeypatch):
    real = ladder.events_ask
    monkeypatch.setattr(ladder, "events_ask", lambda q, today=None: real(q, WED))
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, NEW12)
    t = got["text"]
    assert got["rung"] == "data" and "- Thu 24 Dec, 19:00: United States, Initial jobless claims; prior 230K." in t, t[:1500]
    assert "- Thu 24 Dec: Tata Consultancy Services (TCS)." in t and "- F&O expiries: FinLit's calendars do not hold" in t, t[:2000]
    assert ("/api/world/calendar", {"from": "2026-12-23", "to": "2026-12-27"}) in gw.asked
    assert [p for p, _ in gw.asked].count("/api/results/quarter") == 1                               # once: not also by the calendar rung
    shut = await ladder.no_model(_Gw(closed=True), ECO20)
    assert CLOSED in shut["text"] and "Initial jobless claims" not in shut["text"]
