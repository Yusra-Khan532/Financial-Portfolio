"""The 52-week range of a share whose quote carries none on purpose (task #936: the provider calls GATECH, GATECHDVR and JISLDVREQS by another share's
code): the report's range52, the year of the share's own closes, and said to be that. Every other company keeps its quote's own range."""
import json

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answerfacts as AF
from finlit.ask import cards
from finlit.ask import pagecards as P
from finlit.ask import tools

DAY = "2026-12-24T15:30:00+05:30"


def report(name, price, own=None, closes=None):
    """A company report as snapshot.py writes it; range52 repeats the quote's own range where the quote has one."""
    high, low = own or (None, None)
    r = own or closes or (None, None)
    return {"profile": {"name": name}, "quote": {"price": price, "high52": high, "low52": low, "asOf": DAY}, "range52": {"high": r[0], "low": r[1]}}


GATECH = report("GACM Technologies Ltd", 0.62, closes=(1.1, 0.55))
DVR = report("GACM Technologies Ltd DVR", 0.71, closes=(0.98, 0.6))
TCS = report("Tata Consultancy Services Ltd", 3100.0, own=(4500.0, 3000.5))
BARE = report("No Range Ltd", 10.0)
HELD = {"GATECH": GATECH, "GATECHDVR": DVR, "TCS": TCS, "BARE": BARE}


@pytest.mark.parametrize("stock,want", [(GATECH, (1.1, 0.55, True)), (DVR, (0.98, 0.6, True)), (TCS, (4500.0, 3000.5, False)), (BARE, (None, None, False)), ({}, (None, None, False)), (None, (None, None, False)),
                                        ({"quote": None, "range52": None}, (None, None, False)),
                                        ({**TCS, "range52": {"high": 9.0, "low": 1.0}}, (4500.0, 3000.5, False)),                  # the quote's own always come first
                                        ({"quote": {"high52": 50.0, "low52": None}, "range52": {"high": 50.0, "low": 40.0}}, (50.0, None, False))])          # trades and closes are not mixed
def test_the_quote_s_own_range_first_then_the_share_s_own_closes(stock, want):
    assert P.range_of(stock) == want


def test_the_page_card_says_a_range_is_from_closes():
    line = P.range52_lines(GATECH, "What is its 52-week range?")[0]
    assert "52-week range (daily closing prices): " in line and "0.55" in line and "1.1" in line and "price history" in line
    own = P.range52_lines(TCS, "What is its 52-week range?")[0]
    assert own.startswith("- 52-week range: ") and "3,000.5" in own and "closing" not in own and "[FinLit quote" in own
    assert P.range52_lines(BARE, "What is its 52-week range?") == []


@pytest.fixture
def quotes(monkeypatch):
    async def run(gw, name, args, *a, **k):
        s = HELD[args["symbol"]]
        return {"text": json.dumps({"data": {"symbol": args["symbol"], "name": s["profile"]["name"], "quote": s["quote"], "range52": s["range52"]}, "asOf": DAY}), "error": False}
    monkeypatch.setattr(tools, "run", run)


async def test_the_quote_card_gives_each_share_its_own_range(quotes):
    got = {s: await cards.company_figures(None, s, ["high52", "low52"]) for s in HELD}
    figs = {s: g["figures"] for s, g in got.items()}
    assert figs["GATECH"]["high52"][0] == "52-week high (daily closing prices)" and figs["GATECH"]["high52"][3] == "FinLit company report, price history"
    assert figs["TCS"]["high52"][0] == "52-week high" and figs["TCS"]["high52"][3].startswith("FinLit quote") and "4,500" in figs["TCS"]["high52"][1]
    assert figs["BARE"] == {} and set(got["BARE"]["missing"]) == {"high52", "low52"}
    # one share class never gets the other's
    shown = {s: (figs[s]["high52"][1], figs[s]["low52"][1]) for s in ("GATECH", "GATECHDVR")}
    assert "1.1" in shown["GATECH"][0] and "0.55" in shown["GATECH"][1] and "0.98" in shown["GATECHDVR"][0] and "0.6" in shown["GATECHDVR"][1]


@pytest.mark.parametrize("tier", ["basic", "silver", "gold", "all"])
@pytest.mark.parametrize("q", ["What is its 52-week high?", "What is its 52-week low?", "How volatile is the stock (beta, 52-week range) compared with the market?"])
def test_the_answer_s_document_says_so_too_on_every_plan(tier, q):
    doc = AF.volatility({"symbol": "GATECH", "name": "GACM Technologies", "stock": GATECH}, q, tier)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "by closing price" in text and "own daily closing prices to 24 Dec 2026" in text and "FinLit company report, price history" in text and "0.98" not in text
    assert doc["cells"]["hi"]["value"] == 1.1 and doc["cells"]["lo"]["value"] == 0.55
    own = AF.volatility({"symbol": "TCS", "name": "TCS", "stock": TCS}, q, tier)
    assert D.validate(own) == [] and "clos" not in D.to_text(own) and "From FinLit's quote of 24 Dec 2026" in D.to_text(own)
    assert AF.volatility({"symbol": "BARE", "name": "No Range", "stock": BARE}, q, tier) is None
