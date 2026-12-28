"""OWN-AI (train 25, 23 Dec 2026): with no model, Indian index levels and returns (MKT-01 where the Nifty 50 and Sensex closed, MKT-21 India
VIX now and what a reading means, MKT-02 the Nifty's return this year and over 3, 5 and 10 years) are read from FinLit's public index prices
and daily closes, with the source and time of each level; returns are price only, and a span longer than the closes held is said as not held."""
from __future__ import annotations

import pytest

from finlit.ask import cards, ladder

MKT01 = "Where did the Nifty 50 and Sensex close today?"
MKT02 = "How much has the Nifty returned this year, and over 3, 5 and 10 years?"
MKT21 = "What is India VIX now, and what does a high reading mean?"


@pytest.mark.parametrize("q, want", [
    (MKT01, {"kind": "level", "codes": ["NIF50", "SNSXSENSEX"], "meaning": False}),
    (MKT21, {"kind": "level", "codes": ["INDVIX"], "meaning": True}),
    ("Where is Bank Nifty trading at now?", {"kind": "level", "codes": ["NIFBAN"], "meaning": False}),
    (MKT02, {"kind": "returns", "code": "NIF50", "years": [3, 5, 10], "ytd": True}),
    ("What has the Sensex returned over 1 year?", {"kind": "returns", "code": "SNSXSENSEX", "years": [1], "ytd": False}),
])
def test_index_levels_and_returns_read_the_index_prices_and_closes(q, want):
    assert ladder.index_ask(q) == want


@pytest.mark.parametrize("q", ["How far is the Nifty from its all-time high?",                          # MKT-03: the index card's
                               "Is Bank Nifty in an uptrend on the daily chart?",                       # TRD-02: the index card's
                               "Where is the highest call and put open interest for this week's Nifty expiry?",   # TRD-08: options
                               "How has gold performed against the Nifty over 20 years?",              # CMD-10: two assets
                               "What are the support and resistance levels for the Nifty this week?",  # TRD-01: levels to trade
                               "Will the Nifty close higher tomorrow?", "Why is the Nifty down today?",
                               "Which Nifty stocks gained most today?", "What is the Nifty's P/E now?",
                               "How has the Nifty performed?"])                                          # no span
def test_a_high_a_trend_options_two_assets_trading_levels_a_forecast_a_reason_stocks_valuation_or_no_span_does_not(q):
    assert ladder.index_ask(q) is None
    assert cards.index_high_ask("How far is the Nifty from its all-time high?") == ("NIF50", "all")      # still the card's


FEED = {"items": [{"code": "NIF50", "name": "Nifty 50", "close": 25881.5, "changePct": -0.42, "points": -108.3, "date": "2026-12-23",
                   "time": "15:31", "source": "dhan"},
                  {"code": "SNSXSENSEX", "name": "BSE SENSEX", "close": 84702.11, "changePct": -0.38, "points": -322.9, "date": "2026-12-23",
                   "time": None, "source": "finedge"},
                  {"code": "INDVIX", "name": "India VIX", "close": 13.45, "changePct": 4.1, "points": 0.53, "date": "2026-12-23",
                   "time": None, "source": "finedge"}], "marketOpen": False}


def test_levels_give_each_index_with_its_day_move_date_and_source_and_what_vix_means():
    got = ladder.index_level_lines(ladder.index_ask(MKT01), FEED)
    assert got[0].startswith("- From FinLit's index prices (finlitventures.com/indices)") and "not where they go next" in got[0]
    assert got[1:] == ["- Nifty 50: 25,881.50 on 23 Dec 2026 (-0.42%, -108.30 points on the day) (the day's close, Dhan).",
                       "- BSE SENSEX: 84,702.11 on 23 Dec 2026 (-0.38%, -322.90 points on the day) (close, FinEdge)."]
    vix = ladder.index_level_lines(ladder.index_ask(MKT21), FEED)
    assert vix[1] == "- India VIX: 13.45 on 23 Dec 2026 (+4.10%, +0.53 points on the day) (close, FinEdge)."
    assert vix[2] == ladder.VIX_MEANS and "not a direction" in vix[2]
    live = ladder.index_level_lines({"kind": "level", "codes": ["NIF50"], "meaning": False}, {**FEED, "marketOpen": True})
    assert live[1].endswith("(live in the session, Dhan, at 15:31 IST).")


def closes(start_year=2021, last="2026-12-23"):
    rows = [{"d": f"{y}-12-23", "c": 10000.0 * (1.1 ** (y - start_year))} for y in range(start_year, 2026)]
    return {"code": "NIF50", "name": "Nifty 50", "rows": rows + [{"d": "2025-12-31", "c": 23000.0}, {"d": last, "c": 25881.5}]}


def test_returns_are_worked_from_the_closes_price_only_and_a_span_longer_than_held_is_not_held():
    got = ladder.index_return_lines(ladder.index_ask(MKT02), closes())
    assert got[0].startswith("- Nifty 50's price return to its close of 25,881.50 on 23 Dec 2026, worked from FinLit's daily index closes")
    assert "price only, as an index's level leaves out dividends" in got[0]
    assert got[1] == "- This year (from the 23,000.00 close of 2025-12-31): +12.53%."
    assert got[2] == "- 3 years (from the 12,100.00 close of 2023-12-23): +113.90% in all, +28.85% a year."
    assert got[3] == "- 5 years (from the 10,000.00 close of 2021-12-23): +158.82% in all, +20.95% a year."
    assert got[4] == "- 10 years: FinLit's index history starts on 23 Dec 2021, so it holds no close 10 years back; nothing is guessed."


def test_nothing_held_or_a_failed_read_is_the_uncounted_reply():
    a = ladder.index_ask(MKT01)
    gone = ladder.index_level_lines(a, {"items": [], "marketOpen": False})
    assert all(ladder._NOT_HELD_LINE.match(x) for x in gone[1:] + ladder.index_level_lines(a, None))
    assert all(ladder._NOT_HELD_LINE.match(x) for x in ladder.index_return_lines(ladder.index_ask(MKT02), {"rows": []}))


class _Gw:
    def __init__(self):
        self.paths = []

    async def json(self, path, params=None, **kw):
        self.paths.append((path, params))
        if path == "/api/indices":
            return FEED
        if path == "/api/indices/NIF50/history":
            return closes()
        raise RuntimeError("not this route")


@pytest.mark.parametrize("q, want, route", [(MKT01, "- BSE SENSEX: 84,702.11 on 23 Dec 2026", ("/api/indices", None)),
                                            (MKT02, "- 5 years (from the 10,000.00 close of 2021-12-23)", ("/api/indices/NIF50/history", {"years": 5}))])
async def test_the_ladder_reads_the_index_route_and_answers_from_it(monkeypatch, q, want, route):
    monkeypatch.setattr(ladder, "card_hook", None)
    gw = _Gw()
    got = await ladder.no_model(gw, q)
    assert got["rung"] == "data" and want in got["text"], got["text"][:1500]
    assert route in gw.paths



async def test_ten_years_asked_reads_eleven_with_the_explained_answers_on(monkeypatch):
    # ten years asked: eleven read, the reach the route and the series document have (MKT-02); with the switch off, main's five (the ruling, 28 Dec 2026)
    monkeypatch.setattr(ladder, "card_hook", None)
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    gw = _Gw()
    got = await ladder.no_model(gw, MKT02)
    assert got["rung"] == "data" and "- 5 years (from the 10,000.00 close of " in got["text"], got["text"][:1500]
    assert ("/api/indices/NIF50/history", {"years": 11}) in gw.paths


def test_the_years_read_follow_the_longest_span_asked():
    # the coordinator, 27 Dec 2026: the reply asks for what the route can give, and says a span is not held only when the closes stop short
    from finlit.indices import MAX_YEARS
    assert ladder.history_years({"years": [3, 5, 10]}) == 11
    assert ladder.history_years({"years": [1], "ytd": True}) == 5 and ladder.history_years({"years": [], "ytd": True}) == 5
    assert ladder.history_years({"years": [40]}) == MAX_YEARS


def test_a_span_the_closes_do_not_reach_names_the_first_close_held():
    rows = [{"d": "2017-12-12", "c": 10000.0}, {"d": "2026-12-23", "c": 26000.0}]
    got = ladder.index_return_lines({"code": "NIF50", "years": [5, 10], "ytd": False}, {"rows": rows})
    assert got[-1] == "- 10 years: FinLit's index history starts on 12 Dec 2017, so it holds no close 10 years back; nothing is guessed."
