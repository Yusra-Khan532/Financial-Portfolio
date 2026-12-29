"""CMD-10 (h2h run 6, the coordinator's queue for B3, 23 Dec 2026): "How has gold performed against the Nifty over 20 years?" got no card. FinLit
holds gold's MCX daily prices (3 years) and the Nifty 50's daily levels (5 years): the card compares the two over the span FinLit holds both, says
plainly that the span asked is more than it holds, and gives each move with its source, the dates and the yearly compounded rate. Never a view."""
from __future__ import annotations

import pytest

from finlit.ask import cards, versuscards as VC

CMD_10 = "How has gold performed against the Nifty over 20 years?"


@pytest.mark.parametrize("q, want", [
    (CMD_10, ("gold", "NIF50", 20)),
    ("Gold vs Nifty returns over the last 3 years", ("gold", "NIF50", 3)),
    ("How did silver do compared with the Nifty 50?", ("silver", "NIF50", None)),
    ("Has the Nifty beaten gold?", ("gold", "NIF50", None)),
    ("Gold versus Bank Nifty performance", ("gold", "NIFBAN", None)),
])
def test_a_commodity_against_an_index_is_asked(q, want):
    assert VC.versus_ask(q) == want


@pytest.mark.parametrize("q", ["Should I buy gold or the Nifty?", "Will gold beat the Nifty next year?", "What is the gold price today?",
                               "How has the Nifty performed over 5 years?", "Gold ETF vs Nifty ETF expense ratio", "Is gold a better investment than Nifty?",
                               "Why did gold beat the Nifty?", "How has gold performed against the dollar?"])
def test_anything_else_is_not_this_card(q):
    assert VC.versus_ask(q) is None


GOLD = {"code": "gold", "name": "Gold", "unit": "₹ per gram", "source": "MCX futures price (via Dhan)", "from": "2023-12-26", "to": "2026-12-22",
        "candles": [{"day": "2023-12-26", "close": "6,310.50"}, {"day": "2024-06-28", "close": "7,150.00"}, {"day": "2026-12-22", "close": "13,402.10"}]}
NIFTY = {"code": "NIF50", "name": "Nifty 50", "unit": "points", "from": "2021-12-22", "to": "2026-12-22",
         "rows": [{"d": "2021-12-22", "c": 17072.6}, {"d": "2023-12-22", "c": 21349.4}, {"d": "2023-12-26", "c": 21441.35}, {"d": "2026-12-22", "c": 26170.3}]}


def test_cmd_10_the_span_both_are_held_with_each_move_and_its_source():
    lines = VC.versus_lines(GOLD, NIFTY, 20)
    assert lines[0] == ("- 20 years is more than FinLit holds: gold's daily prices go back to 26 Dec 2023 and the Nifty 50's daily levels to 22 Dec 2021, "
                        "so the comparison covers 26 Dec 2023 to 22 Dec 2026, the span FinLit holds both. [FinLit price history]")
    assert lines[1] == ("- Gold: ₹6,310.50 to ₹13,402.10 per gram, +112.4% (+28.7% a year compounded) [MCX futures price (via Dhan), near-month, "
                        "rolled at each expiry; FinLit commodity history]")
    assert lines[2] == ("- Nifty 50: 21,441.35 to 26,170.30 points, +22.1% (+6.9% a year compounded) [FinLit index history; the price index, "
                        "dividends not included]")
    assert lines[3] == "- Over the same 3.0 years, gold moved +112.4% and the Nifty 50 +22.1%. [FinLit price history]"


def test_no_span_note_when_the_years_asked_are_held_and_none_when_a_history_is_missing():
    lines = VC.versus_lines(GOLD, NIFTY, 3)
    assert lines[0].startswith("- Gold: ₹6,310.50 to ₹13,402.10 per gram")
    assert VC.versus_lines({**GOLD, "candles": []}, NIFTY, 3) is None
    assert VC.versus_lines(GOLD, {**NIFTY, "rows": []}, 3) is None


class _Gw:
    def __init__(self, answers):
        self.answers, self.paths = answers, []

    async def json(self, path, params=None, **k):
        self.paths.append((path, dict(params or {})))
        a = self.answers.get(path)
        if a is None:
            raise LookupError(path)
        return a


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis = _Redis()


@pytest.fixture
def cards_on(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")


async def test_card_for_answers_cmd_10_from_the_stored_prices(cards_on):
    gw = _Gw({"/api/stocks/search-index": {"rows": []}, "/api/commodity-prices/history": GOLD, "/api/indices/NIF50/history": NIFTY})
    c = await cards.card_for(_Store(), gw, CMD_10, ["gold"])
    assert c is not None and c["kind"] == "versus" and c["shared"] is False
    assert c["text"].splitlines()[0] == "Gold against the Nifty 50, from FinLit's stored daily prices:"
    assert ("/api/commodity-prices/history", {"code": "gold", "range": "3Y"}) in gw.paths
    assert ("/api/indices/NIF50/history", {"years": 5}) in gw.paths
    assert c["pages"] == [{"to": "/markets", "label": "Markets today"}]


async def test_a_history_not_answering_gives_no_card_never_an_error(cards_on):
    gw = _Gw({"/api/indices/NIF50/history": NIFTY})
    assert await cards.versus_card(gw, CMD_10) is None


def test_cmd_10_is_never_taken_by_the_index_cards_and_never_answers_20_years_with_3():
    # B7's review (23 Dec 2026): live_card's index cards run first and must not take "gold against the Nifty"
    assert cards.index_trend_ask(CMD_10) is None and cards.index_high_ask(CMD_10) is None and cards.economy_ask(CMD_10) == []
    lines = VC.versus_lines(GOLD, NIFTY, 20)
    assert lines[0].startswith("- 20 years is more than FinLit holds") and "the span FinLit holds both" in lines[0]   # said before any figure
    assert all("20 years" not in l for l in lines[1:]) and "Over the same 3.0 years" in lines[-1]
