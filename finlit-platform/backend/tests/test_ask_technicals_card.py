"""Technicals cards (the coordinator, 22 Dec 2026, from OWN-AI's no-key gap list: 19 of 23 technical questions had no answer). From FinLit's own
price stores: an index's last close against its 50- and 200-day averages, the two averages against each other, its 14-day RSI and its 52-week
range (the index history), and the market's breadth (how many stocks closed above their 200-day average, by session). Described, never called:
no buy or sell word, no "uptrend means"; dated; with the basis. What FinLit does not hold (a list of which stocks crossed) is said, not guessed."""
import asyncio
import re

import pytest

from finlit.ask import cards


def _rows(n=260, start=100.0, step=0.5):
    from datetime import date, timedelta
    d0 = date(2025, 12, 1)
    return [{"d": (d0 + timedelta(days=i)).isoformat(), "c": round(start + step * i, 2)} for i in range(n)]


@pytest.mark.parametrize("q, code", [
    ("Is Bank Nifty in an uptrend on the daily chart?", "NIFBAN"),        # OWN-AI's gap list
    ("Is the Nifty above its 200-day moving average?", "NIF50"), ("Nifty 50 RSI", "NIF50"), ("Nifty technical view", "NIF50"),
    ("Where is Bank Nifty against its 50 DMA?", "NIFBAN"),
])
def test_an_index_trend_question_is_found(q, code):
    assert cards.index_trend_ask(q) == code


@pytest.mark.parametrize("q", ["Should I buy the Nifty now?", "Will Bank Nifty keep rising?", "Is TCS in an uptrend?", "Nifty target for next week",
                               "How far is the Nifty from its all-time high?", "Why is Bank Nifty falling?"])
def test_anything_else_is_not_an_index_trend_question(q):
    assert cards.index_trend_ask(q) is None


def test_the_trend_lines_describe_positions_with_their_basis_and_no_verdict():
    rows = _rows()
    lines = cards.index_trend_lines({"code": "NIFBAN", "name": "Nifty Bank", "rows": rows})
    last = rows[-1]["c"]
    sma50 = sum(r["c"] for r in rows[-50:]) / 50
    sma200 = sum(r["c"] for r in rows[-200:]) / 200
    assert lines[0] == (f"The Nifty Bank closed at {last:,.2f} on 17 Aug 2026: above its 50-day average ({sma50:,.2f}) and above its 200-day average "
                        f"({sma200:,.2f}). [FinLit index history, daily closes]")
    assert "- Its 50-day average is above its 200-day average." in lines
    assert any(l.startswith("- 14-day RSI: 100.0 (on a scale of 0 to 100)") for l in lines)          # a straight climb: every day up
    assert any(l.startswith("- 52-week range of closes:") for l in lines)
    assert lines[-1] == "- Worked out from daily closes; it describes past prices, not where they go next."
    text = "\n".join(lines).lower()
    assert not re.search(r"\b(buy|sell|uptrend|downtrend|bullish|bearish|overbought|oversold|signal)\b", text)
    assert cards.index_trend_lines({"name": "Nifty Bank", "rows": rows[:150]}) is None             # fewer than 200 closes: no card


def test_a_falling_index_reads_below():
    rows = _rows(step=-0.3, start=300.0)
    lines = cards.index_trend_lines({"name": "Nifty 50", "rows": rows})
    assert "below its 50-day average" in lines[0] and "below its 200-day average" in lines[0]
    assert "- Its 50-day average is below its 200-day average." in lines


BREADTH = {"available": True, "as_of": "2026-12-21", "days": [
    {"d": "2026-12-18", "n": 1206, "a20": 500, "a50": 520, "a200": 610, "n200": 1150, "rose": 600, "fell": 560, "hi52": 20, "lo52": 15},
    {"d": "2026-12-21", "n": 1208, "a20": 540, "a50": 530, "a200": 640, "n200": 1152, "rose": 700, "fell": 450, "hi52": 31, "lo52": 9}]}


@pytest.mark.parametrize("q, crossed", [
    ("Which stocks crossed above their 200-day moving average today?", True),      # h2h TRD-03
    ("How many stocks are above their 200-day average?", False), ("market breadth today", False), ("What is the market breadth?", False),
])
def test_a_breadth_question_is_found(q, crossed):
    assert cards.breadth_ask(q) == {"crossed": crossed}


@pytest.mark.parametrize("q", ["Is TCS above its 200-day average?", "Is the Nifty above its 200-day moving average?", "Why is breadth weak?"])
def test_not_a_breadth_question(q):
    assert cards.breadth_ask(q) is None


def test_breadth_lines_give_the_counts_and_say_what_is_not_held():
    lines = cards.breadth_lines(BREADTH, crossed=True)
    assert lines[0] == ("On 21 Dec 2026, 640 of the 1,152 stocks with 200 sessions of prices (55.6%) closed above their 200-day average, against 610 "
                        "of 1,150 (53.0%) on 18 Dec 2026. [FinLit market breadth, Sector Pulse's stocks]")
    assert "- Above their 50-day average: 530 of 1,208 (43.9%); above their 20-day average: 540 (44.7%)." in lines
    assert "- Rose: 700, fell: 450; new 52-week highs: 31, new 52-week lows: 9." in lines
    assert ("- FinLit's breadth counts do not name the stocks, so which ones crossed above the 200-day average is not held: the count rose by a net "
            "30.") in lines
    assert not any("not held" in l for l in cards.breadth_lines(BREADTH, crossed=False))
    assert cards.breadth_lines({"available": False, "status": "hidden"}, crossed=False) is None


class _Gw:
    def __init__(self, body):
        self.body, self.paths = body, []

    async def json(self, path, params=None, subject=""):
        self.paths.append(path)
        return self.body


def test_the_cards_read_one_route_each():
    gw = _Gw({"code": "NIFBAN", "name": "Nifty Bank", "rows": _rows()})
    c = asyncio.run(cards.live_card(gw, "Is Bank Nifty in an uptrend on the daily chart?"))
    assert gw.paths == ["/api/indices/NIFBAN/history"] and c["kind"] == "index_trend" and c["text"].startswith("The Nifty Bank closed at")
    gw = _Gw(BREADTH)
    c = asyncio.run(cards.live_card(gw, "Which stocks crossed above their 200-day moving average today?"))
    assert gw.paths == ["/api/sectors/breadth"] and c["kind"] == "breadth" and c["pages"] == [{"to": "/sectors", "label": "Sector Pulse"}]
    assert asyncio.run(cards.live_card(_Gw({"available": False, "status": "hidden"}), "market breadth today")) is None
