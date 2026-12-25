"""OWN-AI (train 25, 23 Dec 2026): with no model, "Which sectors led and lagged this week?" (MKT-14) is read from FinLit's index board (each
index's 1-week, 1-month and 3-month return from its daily closes) and index prices (name, group, exchange, the day's move): the NSE sector
indices that rose most and least, as past price moves; Sector Pulse's states stay with turns_ask."""
from __future__ import annotations

import pytest

from finlit import indices
from finlit.ask import ladder

MKT14 = "Which sectors led and lagged this week?"


@pytest.mark.parametrize("q, want", [(MKT14, "week"), ("Which sectors gained most today?", "today"),
                                     ("What sectors did best this month?", "month"), ("Sector performance over the last 3 months", "quarter")])
def test_which_sectors_led_or_lagged_over_a_span_reads_the_index_data(q, want):
    assert ladder.sector_move_ask(q) == want


@pytest.mark.parametrize("q", ["Which sectors are gaining relative strength against the Nifty?",        # MKT-16: Sector Pulse
                               "Which sectors gain most from higher infrastructure spending?",          # FIS-16: no span, a concept
                               "Which sectors turned up this week?",                                     # turns_ask's
                               "Which sectors will lead next week?", "Why did the IT sector fall this week?",
                               "Which stocks led the bank sector this week?", "Which sectors did FIIs buy this week?",
                               "Which sectors led?"])                                                     # no span
def test_sector_pulse_states_a_concept_a_forecast_a_reason_stocks_flows_or_no_span_does_not(q):
    assert ladder.sector_move_ask(q) is None


def _ix(code, name, chg, exchange="NSE"):
    return {"code": code, "name": name, "group": indices.group_of(name, code), "exchange": exchange, "changePct": chg, "date": "2026-12-23"}


FEED = {"items": [_ix("NIF50", "Nifty 50", -0.4), _ix("NIFBAN", "Nifty Bank", -0.9), _ix("NIFIT", "Nifty IT", 1.2),
                  _ix("NIFPHA", "Nifty Pharma", 0.8), _ix("NIFAUT", "Nifty Auto", -0.2), _ix("NIFMET", "Nifty Metal", -1.6),
                  _ix("NIFFMC", "Nifty FMCG", 0.1), _ix("NIFREA", "Nifty Realty", -2.1), _ix("BSEIT", "BSE IT", 1.0, "BSE")]}
BOARD = {"ready": True, "items": [{"code": c, "ret": {"w1": w, "m1": w * 2}, "asOf": "2026-12-23"} for c, w in
                                  (("NIF50", 0.5), ("NIFBAN", 1.9), ("NIFIT", -2.4), ("NIFPHA", 3.1), ("NIFAUT", 0.7), ("NIFMET", -0.6),
                                   ("NIFFMC", 0.0), ("NIFREA", 4.2), ("BSEIT", 9.9))]}


def test_the_week_gives_the_nse_sector_indices_that_rose_most_and_least_and_the_count():
    assert indices.group_of("Nifty 50", "NIF50") == "Broad market" and indices.group_of("Nifty IT", "NIFIT") == "Sector"
    got = ladder.sector_move_lines("week", FEED, BOARD)
    assert got[0].startswith("- The NSE sector indices over the last week (5 sessions), to 2026-12-23, from FinLit's index data")
    assert "not what comes next" in got[0]
    assert got[1] == "- Led: Nifty Realty +4.20%; Nifty Pharma +3.10%; Nifty Bank +1.90%."
    assert got[2] == "- Lagged: Nifty IT -2.40%; Nifty Metal -0.60%; Nifty FMCG +0.00%."
    assert got[3] == "- 4 of the 7 sector indices rose, 3 fell or were flat."                    # BSE and the broad market left out


def test_today_uses_the_days_move():
    got = ladder.sector_move_lines("today", FEED)
    assert got[1] == "- Led: Nifty IT +1.20%; Nifty Pharma +0.80%; Nifty FMCG +0.10%."
    assert got[2] == "- Lagged: Nifty Realty -2.10%; Nifty Metal -1.60%; Nifty Bank -0.90%."


def test_a_board_not_ready_too_few_moves_or_a_failed_read_is_the_uncounted_reply():
    out = (ladder.sector_move_lines("week", FEED, {"ready": False, "items": []}) + ladder.sector_move_lines("week", FEED, {"items": []})
           + ladder.sector_move_lines("week", None))
    assert all(ladder._NOT_HELD_LINE.match(x) for x in out), out


class _Gw:
    def __init__(self):
        self.paths = []

    async def json(self, path, params=None, **kw):
        self.paths.append(path)
        return {"/api/indices": FEED, "/api/indices/board": BOARD}[path]


async def test_the_ladder_reads_the_index_prices_and_board_and_answers(monkeypatch):
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, MKT14)
    assert got["rung"] == "data" and "- Led: Nifty Realty +4.20%; Nifty Pharma +3.10%; Nifty Bank +1.90%." in got["text"], got["text"][:1500]
    assert gw.paths.count("/api/indices") == 1 and "/api/indices/board" in gw.paths
