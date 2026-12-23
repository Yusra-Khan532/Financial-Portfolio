"""h2h MKT-03 ("How far is the Nifty from its all-time high?"): FinLit holds five years of Nifty 50 closes (the index history), not its whole
life. The card gives what that answers outright: the latest close against the highest close in the years held, both dated, and says plainly
that an earlier, higher close cannot be ruled out. A 52-week high is answered whole. Anything else is left to the written answer."""
import asyncio

import pytest

from finlit.ask import cards

ROWS = [{"d": "2021-12-20", "c": 16614.2}, {"d": "2024-09-26", "c": 26216.05}, {"d": "2025-12-19", "c": 24100.0}, {"d": "2026-06-30", "c": 25890.5},
        {"d": "2026-12-21", "c": 25123.45}]


@pytest.mark.parametrize("q, want", [
    ("How far is the Nifty from its all-time high?", ("NIF50", "all")),          # h2h MKT-03 as asked
    ("How far is Nifty 50 from its record high?", ("NIF50", "all")), ("Nifty distance from all time high", ("NIF50", "all")),
    ("How far is the Nifty from its 52-week high?", ("NIF50", "52w")), ("How far is Bank Nifty from its all-time high?", ("NIFBAN", "all")),
])
def test_an_index_high_question_is_found(q, want):
    assert cards.index_high_ask(q) == want


@pytest.mark.parametrize("q", ["How far is Reliance from its all-time high?", "Will the Nifty hit a new all-time high?", "Why is the Nifty below its high?",
                               "Nifty all-time high in 2008", "How far is the Sensex from its all-time high?"])
def test_anything_else_goes_to_the_written_answer(q):
    assert cards.index_high_ask(q) is None


def test_the_lines_give_the_held_high_with_its_date_and_name_what_is_not_held():
    lines = cards.index_high_lines({"code": "NIF50", "name": "Nifty 50", "rows": ROWS, "from": "2021-12-20", "to": "2026-12-21"}, "all")
    assert lines[0] == ("The Nifty 50 closed at 25,123.45 on 21 Dec 2026, 4.17% below its highest close in the years FinLit holds: 26,216.05 on "
                        "26 Sep 2024. [FinLit index history, daily closes]")
    assert lines[1] == ("- Whether 26,216.05 is the all-time high FinLit cannot say: its Nifty 50 history starts on 20 Dec 2021, and it holds no "
                        "earlier closes.")
    w = cards.index_high_lines({"code": "NIF50", "name": "Nifty 50", "rows": ROWS, "from": "2021-12-20", "to": "2026-12-21"}, "52w")
    assert w == ["The Nifty 50 closed at 25,123.45 on 21 Dec 2026, 2.96% below its 52-week high close: 25,890.50 on 30 Jun 2026. "
                 "[FinLit index history, daily closes]"]
    at_high = cards.index_high_lines({"name": "Nifty 50", "rows": ROWS[:2], "from": "2021-12-20", "to": "2024-09-26"}, "all")
    assert at_high[0].startswith("The Nifty 50 closed at 26,216.05 on 26 Sep 2024, its highest close in the years FinLit holds.")
    assert cards.index_high_lines({"rows": []}, "all") is None


class _Gw:
    def __init__(self):
        self.paths = []

    async def json(self, path, subject=""):
        self.paths.append(path)
        return {"code": "NIF50", "name": "Nifty 50", "rows": ROWS, "from": "2021-12-20", "to": "2026-12-21"}


def test_the_card_reads_the_index_history_once():
    gw = _Gw()
    c = asyncio.run(cards.live_card(gw, "How far is the Nifty from its all-time high?"))
    assert gw.paths == ["/api/indices/NIF50/history"] and c["kind"] == "index_high" and c["shared"] is False
    assert c["text"].splitlines()[0].startswith("The Nifty 50 closed at 25,123.45 on 21 Dec 2026")
    assert c["pages"] == [{"to": "/premium/markets", "label": "Index valuations"}]
