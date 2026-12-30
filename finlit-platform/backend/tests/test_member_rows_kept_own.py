"""WRITER (the coordinator's ask c, 27 Dec 2026): every row of a member's own list or of a ranking is kept, for each kind, and one member's rows
never reach another's answer. The rule that once took the member's own holding and watchlist lines for "a line about a company" (ladder.
company_line_lead, B7's fix 5b7ab526c) is driven here with a company finder that names a company in every row: only a FinLit Learn line may go.
Member alerts have no ask path (no rung reads them), so there is no alerts row to keep; screener and fund-holding rows are written in the
same "- Name (SYMBOL): ..." form the rungs write."""
from __future__ import annotations

import time

import pytest

from finlit.ask import asksubject, companies, ladder

NAMES = {"RELIANCE": "Reliance Industries", "TCS": "Tata Consultancy Services", "HDFCBANK": "HDFC Bank", "INFY": "Infosys",
         "ITC": "ITC", "LT": "Larsen & Toubro", "SBIN": "State Bank of India", "WIPRO": "Wipro"}


@pytest.fixture
def finder(monkeypatch):
    async def named_in(gw, text):
        return {s for s, n in NAMES.items() if n.lower() in (text or "").lower() or f"({s})" in (text or "")}

    async def load(gw):
        return [(n.lower(), s, n) for s, n in NAMES.items()], {}
    monkeypatch.setattr(companies, "named_in", named_in)
    monkeypatch.setattr(companies, "load", load)
    monkeypatch.setattr(asksubject, "subject", lambda q: "the subject asked")
    monkeypatch.setattr(asksubject, "speaks_of_question", lambda said, q, subj: False)


def held(sym, qty, price, chg):
    return {"symbol": sym, "quantity": qty, "figures": {"status": "ready", "name": NAMES[sym], "price": price, "changePct": chg, "priceAsOf": "2026-12-22"}}


MEMBERS = {
    "a": {"portfolio": {"holdings": [held("RELIANCE", 10, 1250.5, 1.2), held("TCS", 4, 3900.0, -0.4), held("ITC", 50, 410.2, 0.3)]},
          "watchlist": {"lists": [{"name": "Energy", "symbols": ["RELIANCE", "LT"],
                                   "companies": [{"code": c, "symbol": c, "name": NAMES[c]} for c in ("RELIANCE", "LT")]}]}},
    "b": {"portfolio": {"holdings": [held("HDFCBANK", 7, 1720.0, 0.8), held("INFY", 12, 1880.0, -1.1)]},
          "watchlist": {"lists": [{"name": "Banks", "symbols": ["HDFCBANK", "SBIN", "WIPRO"],
                                   "companies": [{"code": c, "symbol": c, "name": NAMES[c]} for c in ("HDFCBANK", "SBIN", "WIPRO")]}]}},
}

SCREENER = ["- Companies with ROE above 20%, from FinLit's screener (finlitventures.com/screener), as of 22 Dec 2026:",
            "- Tata Consultancy Services (TCS): ROE 45.2%.", "- Infosys (INFY): ROE 29.8%.", "- ITC (ITC): ROE 27.1%."]
FUND_HOLDINGS = ["- What the scheme holds, largest first, from its own monthly portfolio (Nov 2026):",
                 "- HDFC Bank (HDFCBANK): 9.1% of the scheme.", "- Reliance Industries (RELIANCE): 7.4% of the scheme.",
                 "- Larsen & Toubro (LT): 4.0% of the scheme."]
RANKING = ladder.fund_lines({"sub": "flexi", "label": "Flexi cap", "sort": "r5y", "dir": "desc", "years": 5},
                            {"items": [{"name": f"Fund {i} Flexi Cap Fund", "amc": f"AMC {i}", "r5y": 20.0 - i} for i in range(6)]})
LEARN = "- Reliance Industries makes polymers (FinLit Learn: Chemicals)."


async def _kept(lines, question="How is it doing?"):
    return await ladder.company_line_lead(object(), lines, question, time.monotonic() + 5)


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["portfolio", "watchlist"])
async def test_every_row_of_each_members_own_list_is_kept_and_never_the_others(finder, kind):
    got = {}
    for m, data in MEMBERS.items():
        lines = ladder.my_lines(kind, data[kind], plan="equity")
        rows = [x for x in lines if not x.rstrip().endswith(":")]
        want = len(data[kind]["holdings"]) if kind == "portfolio" else len(data[kind]["lists"])
        assert len(rows) >= want, lines
        out, gone = await _kept(lines)
        assert out == lines and gone == [], (m, gone)
        got[m] = "\n".join(out)
    for m, other in (("a", "b"), ("b", "a")):
        data = MEMBERS[m][kind]
        syms = [h["symbol"] for h in data["holdings"]] if kind == "portfolio" else [c for x in data["lists"] for c in x["symbols"]]
        for s in syms:                                               # every row of the member's own, none in the other member's answer
            assert f"({s})" in got[m] and f"({s})" not in got[other], (kind, m, s)


@pytest.mark.asyncio
@pytest.mark.parametrize("lines", [SCREENER, FUND_HOLDINGS, RANKING], ids=["screener", "fund-holdings", "fund-ranking"])
async def test_every_row_of_a_ranking_a_screen_and_a_funds_holdings_is_kept(finder, lines):
    assert len(lines) >= 4
    for _ in MEMBERS:                                                # the same rows for two members: nothing of one member changes them
        out, gone = await _kept(lines)
        assert out == lines and gone == []


@pytest.mark.asyncio
async def test_the_finder_does_take_a_learn_line_about_a_company_not_asked(finder):
    # the control: with the same finder, a FinLit Learn line naming a company the question does not ask about goes
    out, gone = await _kept([LEARN, "- Another line (FinLit Learn: Chemicals)."])
    assert gone == [LEARN]
