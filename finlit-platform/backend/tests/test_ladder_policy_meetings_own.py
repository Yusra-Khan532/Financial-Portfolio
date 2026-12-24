"""OWN-AI (train 25, 23 Dec 2026): with no model, the next policy meetings (CBK-03) and a central bank's last decision (CBK-02) are read from
the Global Desk calendar's policy tile (RBI, Fed, ECB, BoJ: next date in IST, last decision against the one before); a vote split, wording,
projections and forecasts are said as not held; the desk closed is said in its words; the repo rate alone stays with the economy card."""
from __future__ import annotations

import pytest

from finlit.ask import ladder
from finlit.ask.world import CLOSED

CBK03 = "When is the next RBI MPC, FOMC and ECB meeting?"
CBK02 = "What did the Fed decide at its last meeting, and how did members vote?"


@pytest.mark.parametrize("q, want", [
    (CBK03, {"codes": ["in-rbi-policy", "us-fomc", "ea-ecb"], "next": True, "last": False, "votes": False}),
    (CBK02, {"codes": ["us-fomc"], "next": False, "last": True, "votes": True}),
    ("When is the Bank of Japan's next meeting?", {"codes": ["jp-boj"], "next": True, "last": False, "votes": False}),
    ("What did the RBI decide at its latest policy meeting?", {"codes": ["in-rbi-policy"], "next": False, "last": True, "votes": False}),
])
def test_next_meetings_and_last_decisions_read_the_policy_tile(q, want):
    assert ladder.policy_ask(q) == want


@pytest.mark.parametrize("q", ["What is the RBI repo rate now, and when did it last change?",          # CBK-01: the economy card's
                               "Will the RBI cut rates at the next meeting?",                          # CBK-04: a forecast
                               "How many cuts do markets price for the Fed over the next 12 months?",  # CBK-05
                               "What does the Fed's dot plot show for rates next year?",               # CBK-07
                               "What did the RBI project for growth and inflation in its latest policy?",   # CBK-08
                               "What changed in the wording of the latest policy statement?",          # CBK-09
                               "What did the Fed minutes reveal about members' views?",                # CBK-11
                               "How does a Fed rate cut affect the rupee and Indian stocks?"])         # CBK-17
def test_the_repo_rate_alone_a_forecast_odds_the_dot_plot_projections_wording_minutes_or_effects_do_not(q):
    assert ladder.policy_ask(q) is None


TILE = {"tiles": {"policy": {"items": [
    {"code": "in-rbi-policy", "country": "IN", "title": "RBI policy decision", "source": "RBI", "next": None,
     "nextWhy": "No date entered yet: FinLit's editors enter the RBI's schedule from its press release", "last": None, "lastWhy": "No decision figure read yet"},
    {"code": "us-fomc", "country": "US", "title": "FOMC rate decision", "source": "Federal Reserve",
     "next": {"at": "2027-01-27T19:00:00+00:00", "ist": "Thu 28 Jan 2027, 00:30 IST", "note": None}, "nextWhy": None,
     "last": {"value": "3.75%", "prior": "4.00%", "ist": "Thu 10 Dec 2026, 00:30 IST", "source": "Nasdaq"}, "lastWhy": None},
    {"code": "ea-ecb", "country": "EA", "title": "ECB rate decision", "source": "ECB",
     "next": {"at": "2027-02-04T13:15:00+00:00", "ist": "Thu 4 Feb 2027, 18:45 IST", "note": "date from the ECB's calendar"}, "nextWhy": None,
     "last": None, "lastWhy": "No decision figure read yet"},
]}}}


def test_lines_give_each_banks_next_meeting_or_why_not_held():
    got = ladder.policy_lines(ladder.policy_ask(CBK03), TILE)
    assert got[0].startswith("- From the Global Desk's economic calendar, policy meetings (finlitventures.com/world/calendar), times in IST")
    assert got[1] == ("- RBI Monetary Policy Committee: next meeting not held (No date entered yet: FinLit's editors enter the RBI's schedule "
                      "from its press release) [source: RBI].")
    assert got[2] == "- US Federal Reserve (FOMC): next meeting Thu 28 Jan 2027, 00:30 IST [source: Federal Reserve]."
    assert got[3] == "- European Central Bank: next meeting Thu 4 Feb 2027, 18:45 IST (date from the ECB's calendar) [source: ECB]."


def test_the_last_decision_against_the_one_before_and_the_vote_split_is_not_held():
    got = ladder.policy_lines(ladder.policy_ask(CBK02), TILE)
    assert got[1] == ("- US Federal Reserve (FOMC): last decision Thu 10 Dec 2026, 00:30 IST: rate 3.75%, against 4.00% before (Nasdaq) "
                      "[source: Federal Reserve].")
    assert got[2].startswith("- How members voted: FinLit's calendar holds the decision's figure, not the vote split; nothing is guessed.")


def test_the_desk_closed_or_a_failed_read_is_the_uncounted_reply():
    a = ladder.policy_ask(CBK03)
    out = ladder.policy_lines(a, None, CLOSED) + ladder.policy_lines(a, None)
    assert out[0] == f"- {CLOSED} (finlitventures.com/world/calendar)"
    assert all(ladder._NOT_HELD_LINE.match(x) for x in out)


class _Gw:
    def __init__(self, closed=False):
        self.asked, self.closed = [], closed

    async def json(self, path, params=None, **kw):
        self.asked.append(path)
        if path == "/api/world/calendar":
            if self.closed:
                raise RuntimeError(CLOSED)
            return TILE
        raise RuntimeError("not this route")


async def test_the_ladder_reads_the_policy_tile_and_answers(monkeypatch):
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, CBK03)
    assert got["rung"] == "data" and "- US Federal Reserve (FOMC): next meeting Thu 28 Jan 2027, 00:30 IST" in got["text"], got["text"][:1500]
    assert gw.asked.count("/api/world/calendar") == 1
    shut = await ladder.no_model(_Gw(closed=True), CBK02)
    assert CLOSED in shut["text"] and "3.75%" not in shut["text"]
