"""OWN-AI single (the coordinator's queue, 23 Dec 2026): with no model, "Which Nifty companies report results this week?" (NEW-13) is read from
FinLit's results calendar (/api/results/quarter: status due, the index, the week), listed by day with the calendar's caveat that a date can move
until the company files; never a preview of the figures."""
from __future__ import annotations

import datetime as dt

import pytest

from finlit.ask import ladder

WED = dt.date(2026, 12, 23)     # a Wednesday
NEW13 = "Which Nifty companies report results this week?"


@pytest.mark.parametrize("q, want", [
    (NEW13, ("2026-12-23", "2026-12-27", "this week", "NIFTY50")),
    ("Which companies announce results next week?", ("2026-12-28", "2027-01-03", "next week", "")),
    ("Which Nifty 500 companies declare results tomorrow?", ("2026-12-24", "2026-12-24", "tomorrow", "NIFTY500")),
    ("Who reports results today?", ("2026-12-23", "2026-12-23", "today", "")),
    ("Show the results calendar for the coming days", ("2026-12-23", "2026-12-30", "in the next seven days", "")),
])
def test_which_companies_report_in_a_window_reads_the_results_calendar(q, want):
    a = ladder.calendar_ask(q, WED)
    assert (a["from"], a["to"], a["when"], a["index"]) == want


@pytest.mark.parametrize("q", ["When does TCS report results?",                                   # one company: the page card's
                               "Which companies declared results last week?",                     # past: the declared list
                               "Which Nifty companies will beat estimates this week?", "What results do you expect this week?",
                               "How were Nifty results this quarter?", "Which companies report results?"])     # no window
def test_one_company_a_past_window_a_forecast_or_no_window_does_not(q):
    assert ladder.calendar_ask(q, WED) is None


ASK = {"from": "2026-12-23", "to": "2026-12-27", "when": "this week", "index": "NIFTY50", "label": "Nifty 50"}
ROWS = {"quarter": {"key": "2026-12", "label": "Q3 FY27"},
        "rows": [{"symbol": "TCS", "name": "Tata Consultancy Services", "date": "2026-12-24", "status": "due"},
                 {"symbol": "INFY", "name": "Infosys", "date": "2026-12-24", "status": "due"},
                 {"symbol": "HDFCBANK", "name": "HDFC Bank", "date": "2026-12-26", "status": "due"},
                 {"symbol": "WIPRO", "name": "Wipro", "date": "2027-01-08", "status": "due"}]}        # outside the week: left out


def test_lines_list_the_week_by_day_with_the_calendars_caveat():
    got = ladder.calendar_lines(ASK, ROWS)
    assert got[0] == ("- Nifty 50 companies due to report Q3 FY27 results this week (2026-12-23 to 2026-12-27), from FinLit's results calendar "
                      "(board meetings for results as announced to the exchanges; a date can move until the company files) (finlitventures.com/results):")
    assert got[1:] == ["- Thu 24 Dec: Tata Consultancy Services (TCS), Infosys (INFY).", "- Sat 26 Dec: HDFC Bank (HDFCBANK)."]


def test_none_due_or_a_failed_read_is_the_uncounted_reply():
    none = ladder.calendar_lines(ASK, {"rows": []})
    assert none == ["- FinLit's results calendar holds no Nifty 50 companies due to report results this week (2026-12-23 to 2026-12-27); "
                    "nothing is guessed (finlitventures.com/results)."]
    assert all(ladder._NOT_HELD_LINE.match(x) for x in none + ladder.calendar_lines(ASK, None))


class _Gw:
    """The gateway's json read, answering the results calendar and recording what was asked."""
    def __init__(self):
        self.asked = []

    async def json(self, path, params=None, **kw):
        self.asked.append((path, dict(params or {})))
        if path == "/api/results/quarter":
            return ROWS
        raise RuntimeError("not this route")


async def test_the_ladder_reads_the_calendar_for_the_index_and_week_and_answers_from_it(monkeypatch):
    real = ladder.calendar_ask
    monkeypatch.setattr(ladder, "calendar_ask", lambda q, today=None: real(q, WED))
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, NEW13)
    assert got["rung"] == "data" and "- Thu 24 Dec: Tata Consultancy Services (TCS), Infosys (INFY)." in got["text"], got["text"][:1500]
    path, params = next(x for x in gw.asked if x[0] == "/api/results/quarter")
    assert params == {"status": "due", "sort": "date", "dir": "asc", "limit": 100, "from": "2026-12-23", "to": "2026-12-27", "index": "NIFTY50"}
