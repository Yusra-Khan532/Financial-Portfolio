"""22 Dec 2026 (B3; Iris COM-31, "Have FIIs or mutual funds been buying or selling this stock?"): a no-model card from FinLit's own shareholding
pattern (finlit/ask/holdcards.py): the foreign and domestic institutions' share of the company over the last quarters and its change, each with
its quarter. It describes, never advises, and says what the shares cannot tell (a change in a share of holdings is not net buying, and FinLit's
pattern counts mutual funds within domestic institutions)."""
from __future__ import annotations

import pytest

from finlit.ask import holdcards as HC
from finlit.ask import companies as C


@pytest.mark.parametrize("q", ["Have FIIs or mutual funds been buying or selling this stock?", "Are FIIs selling Reliance?",
                               "FII holding in HDFC Bank", "Is DII stake in TCS going up?", "How much do foreign investors own in Infosys?"])
def test_an_institutional_holding_question_is_asked(q):
    assert HC.asks_holding(q)


@pytest.mark.parametrize("q", ["How much did FIIs buy or sell this month?",                            # the market's flows, not one company's
                               "Should I buy Reliance because FIIs are buying?", "What is Reliance's P/E?", "Why are FIIs selling Indian stocks?", ""])
def test_market_flows_advice_or_other_questions_are_not(q):
    assert not HC.asks_holding(q)


OWN = {"symbol": "RELIANCE", "unit": "% of shares", "periods": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
       "series": {"promoters": [50.1, 50.1, 50.0, 50.0, 50.0], "fii": [21.2, 20.9, 20.5, 19.8, 19.6], "dii": [17.0, 17.4, 17.9, 18.6, 18.9],
                  "public": [11.7, 11.6, 11.6, 11.6, 11.5]},
       "latest": [], "comparedWith": "Sep 2025"}


def test_the_card_gives_each_institution_s_share_its_change_and_what_it_cannot_tell():
    c = HC.card("Reliance Industries Ltd", "RELIANCE", OWN, "21 Oct 2026")
    lines = c["text"].splitlines()
    assert lines[0] == "Reliance Industries Ltd (RELIANCE), institutions' share of the company, from its shareholding pattern:"
    assert lines[1] == "- Foreign institutions (FII): 19.6% at Sep 2026, down 0.2 points from Jun 2026 and 1.6 points from Sep 2025 [FinLit shareholding · 21 Oct 2026]"
    assert lines[2] == "- Domestic institutions (DII, mutual funds included): 18.9% at Sep 2026, up 0.3 points from Jun 2026 and 1.9 points from Sep 2025 [FinLit shareholding · 21 Oct 2026]"
    assert any("not the same as net buying or selling" in x for x in lines) and all(x.endswith("]") or x.endswith(":") for x in lines)
    assert c["kind"] == "holding" and c["shared"] is False and c["pages"] == [{"to": "/stocks/RELIANCE", "label": "RELIANCE company report"}]
    assert not any(w in c["text"].lower() for w in ("should", "buy now", "sell now", "good time"))


def test_no_quarters_or_no_institution_series_gives_no_card():
    assert HC.card("X", "X", {"periods": [], "series": {}}, None) is None
    assert HC.card("X", "X", {"periods": ["Sep 2026"], "series": {"promoters": [60.0]}}, None) is None


def test_an_unchanged_share_says_unchanged():
    own = {"periods": ["Jun 2026", "Sep 2026"], "series": {"fii": [10.0, 10.0], "dii": [5.0, 5.2]}}
    t = HC.card("Y Ltd", "Y", own, None)["text"]
    assert "10.0% at Sep 2026, unchanged from Jun 2026" in t and "5.2% at Sep 2026, up 0.2 points from Jun 2026" in t


def test_the_company_is_the_one_named_else_the_page_s():
    names, symbols = C.index_from([["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"]])
    assert HC.subject("Are FIIs selling Reliance?", names, symbols, None) == "RELIANCE"
    assert HC.subject("Have FIIs been buying or selling this stock?", names, symbols, "TCS") == "TCS"
    assert HC.subject("Have FIIs been buying or selling this stock?", names, symbols, None) is None
    assert HC.subject("FII holding in Reliance and TCS", names, symbols, None) is None          # two companies: the model compares


class _Gw:
    def __init__(self, answers):
        self.answers, self.paths = answers, []

    async def json(self, path, params=None, *, method="GET", body=None, subject="That"):
        self.paths.append(path)
        from finlit.mcp.tools import ToolError
        if path not in self.answers:
            raise ToolError(f"{subject} was not found in FinLit's data.")
        return self.answers[path]


async def test_card_for_s_holding_step_reads_the_pattern_and_the_name_and_nothing_else():
    from finlit.ask import cards
    C._cache.update(at=float("-inf"), names=[], symbols=set())
    gw = _Gw({"/api/stocks/search-index": {"rows": [["RELIANCE", "Reliance Industries Ltd"]]},
              "/api/stocks/RELIANCE/ownership": {**OWN, "asOf": "Sep 2026"},
              "/api/stocks/RELIANCE": {"profile": {"name": "Reliance Industries Ltd"}, "quote": {"price": 1500.0, "asOf": "2026-12-21T10:00:00Z"}}})
    c = await cards.holding_card(gw, "Have FIIs or mutual funds been buying or selling this stock?", "RELIANCE")
    assert c["kind"] == "holding" and c["text"].startswith("Reliance Industries Ltd (RELIANCE), institutions' share")
    assert "19.6% at Sep 2026" in c["text"]
    assert set(gw.paths) <= {"/api/stocks/search-index", "/api/stocks/RELIANCE/ownership", "/api/stocks/RELIANCE"}
    assert await cards.holding_card(gw, "What is Reliance's P/E?", None) is None
    C._cache.update(at=float("-inf"), names=[], symbols=set())
