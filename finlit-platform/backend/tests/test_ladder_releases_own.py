"""OWN-AI (train 25, 23 Dec 2026): with no model, one named economic release is read from the Global Desk's economic calendar (rows as the
route's own view() shapes them): the latest US jobs report (ECO-12), India's PMIs (ECO-16), the next US CPI in IST (NEW-15) and US crude
inventories' recent readings (CMD-06, rig counts not held); causes, concepts, revisions and forecasts are not given."""
from __future__ import annotations

import datetime as dt
from datetime import datetime

import pytest

from finlit.ask import ladder
from finlit.ask.world import CLOSED
from finlit.world import calendar_api as CA
from test_world_calendar import NAMES, UTC, _ev

ECO12 = "What did the latest US jobs report show (payrolls, unemployment, wages)?"
ECO16 = "What were India's manufacturing and services PMIs this month?"
NEW15 = "When is the next US CPI release, and at what time in India?"
CMD06 = "How are US crude inventories and rig counts trending?"


@pytest.mark.parametrize("q, codes, mode, rigs", [
    (ECO12, ["us-payrolls", "us-unemployment", "us-earnings"], "last", False), (ECO16, ["in-pmi-mfg", "in-pmi-svc"], "last", False),
    (NEW15, ["us-cpi"], "next", False), (CMD06, ["us-crude-stocks"], "trend", True),
    ("When is the next US jobs report due?", ["us-payrolls", "us-unemployment", "us-earnings"], "next", False),
])
def test_one_named_release_reads_the_calendar(q, codes, mode, rigs):
    a = ladder.release_ask(q)
    assert (a["codes"], a["mode"], a["rigs"]) == (codes, mode, rigs)


@pytest.mark.parametrize("q", ["Why are US payroll numbers revised so often?",                         # ECO-14: revisions, a reason
                               "What is US core PCE inflation, and why does the Fed prefer it to CPI?",  # ECO-08: a concept
                               "What is the difference between CPI and WPI inflation?",                 # ECO-09
                               "Will the US jobs report be strong this month?", "How does US CPI affect Indian stocks?",
                               "What was India's CPI inflation last month, and what drove food inflation?"])   # ECO-07: the economy card's
def test_a_reason_a_concept_a_revision_a_forecast_an_effect_or_indian_cpi_does_not(q):
    assert ladder.release_ask(q) is None


NOW = datetime(2026, 12, 23, 6, 0, tzinfo=UTC)


def rows():
    at = lambda d, h=13, m=30: datetime(2026, 12, d, h, m, tzinfo=UTC)          # noqa: E731
    evs = [_ev(id=1, key="p1", code="us-payrolls", title="Nonfarm payrolls", category="jobs", importance=3, actual="-12K", prior="119K",
               consensus="50K", values_source="nasdaq-econ-calendar", values_at=NOW, scheduled_at=at(5)),
           _ev(id=2, key="u1", code="us-unemployment", title="Unemployment rate", category="jobs", importance=3, actual="4.3%", prior="4.4%",
               scheduled_at=at(5)),
           _ev(id=3, key="e1", code="us-earnings", title="Average hourly earnings (m/m)", category="jobs", importance=2, actual="0.3%",
               prior="0.2%", scheduled_at=at(5)),
           _ev(id=4, key="c1", code="us-cpi", title="CPI (y/y)", category="inflation", importance=3, prior="2.7%", scheduled_at=datetime(2027, 1, 13, 13, 30, tzinfo=UTC)),
           _ev(id=5, key="m1", country="IN", country_name="India", code="in-pmi-mfg", title="HSBC manufacturing PMI (flash)", category="pmi",
               importance=3, actual="57.2", prior="56.6", scheduled_at=at(16, 5, 0)),
           _ev(id=6, key="s1", country="IN", country_name="India", code="in-pmi-svc", title="HSBC services PMI (flash)", category="pmi",
               importance=3, actual="59.1", prior="59.8", scheduled_at=at(16, 5, 0))]
    evs += [_ev(id=10 + i, key=f"k{i}", code="us-crude-stocks", title="Crude oil inventories", category="energy", importance=2,
                actual=f"{v}M", scheduled_at=at(d, 15, 30)) for i, (d, v) in enumerate(((2, -1.2), (9, 0.8), (16, -3.4), (23, None)))]
    return {"events": [CA.view(e, NOW, {}, NAMES) for e in evs]}


def lines(q):
    return ladder.release_lines(ladder.release_ask(q), rows(), now_iso=NOW.isoformat())


def test_the_latest_jobs_report_gives_each_figure_with_its_published_forecast_and_prior():
    got = lines(ECO12)
    assert got[0].startswith("- US jobs report, from the Global Desk's economic calendar (finlitventures.com/world/calendar), times in IST")
    assert "not FinLit's view" in got[0]
    assert got[1] == "- Nonfarm payrolls (Sat 5 Dec, 19:00 IST): actual -12K; Consensus (Nasdaq) 50K; prior 119K."
    assert got[2] == "- Unemployment rate (Sat 5 Dec, 19:00 IST): actual 4.3%; prior 4.4%."
    assert got[3] == "- Average hourly earnings (m/m) (Sat 5 Dec, 19:00 IST): actual 0.3%; prior 0.2%."


def test_indias_pmis_the_next_us_cpi_and_the_crude_trend_with_rig_counts_not_held():
    assert lines(ECO16)[1:] == ["- HSBC manufacturing PMI (flash) (Wed 16 Dec, 10:30 IST): actual 57.2; prior 56.6.",
                                "- HSBC services PMI (flash) (Wed 16 Dec, 10:30 IST): actual 59.1; prior 59.8."]
    assert lines(NEW15)[1] == "- Next CPI (y/y) (United States): Wed 13 Jan, 19:00 IST; prior 2.7%."
    crude = lines(CMD06)
    assert crude[1] == "- Crude oil inventories, the last 3 releases: Wed 2 Dec -1.2M; Wed 9 Dec 0.8M; Wed 16 Dec -3.4M."   # the 23rd is not out yet
    assert crude[2] == "- Rig counts: FinLit's calendar does not hold the weekly rig count; nothing is guessed."


def test_nothing_held_the_desk_closed_or_a_failed_read_is_the_uncounted_reply():
    a = ladder.release_ask(NEW15)
    out = (ladder.release_lines(a, {"events": []}, now_iso=NOW.isoformat())[1:] + ladder.release_lines(a, None, CLOSED)
           + ladder.release_lines(a, None))
    assert all(ladder._NOT_HELD_LINE.match(x) for x in out), out
    assert ladder.release_span("next", dt.date(2026, 12, 23)) == ("2026-12-23", "2027-02-23")
    assert ladder.release_span("trend", dt.date(2026, 12, 23)) == ("2026-10-22", "2026-12-23")


class _Gw:
    def __init__(self):
        self.asked = []

    async def json(self, path, params=None, **kw):
        self.asked.append((path, dict(params or {})))
        if path == "/api/world/calendar":
            return rows()
        raise RuntimeError("not this route")


async def test_the_ladder_reads_the_calendar_and_answers(monkeypatch):
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, ECO16)
    assert got["rung"] == "data" and "HSBC services PMI (flash)" in got["text"] and "actual 59.1" in got["text"], got["text"][:1500]
    assert [p for p, _ in gw.asked].count("/api/world/calendar") == 1
