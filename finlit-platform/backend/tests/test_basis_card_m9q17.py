"""Q17 of the owner's 25 Dec member run (M10; the coordinator's M9 task 2): "Explain the difference between standalone and consolidated results,
using Tata Steel as the example." The run's FIX: one line on the difference, a side-by-side table for the latest quarter, what explains the gap.
The card (ask/basiscard.py): the Glossary's meaning in one line, then the company's latest quarter on both bases side by side (revenue, net
profit) with the gap, from FinLit's company report on each basis, and what the gap is (the subsidiaries', joint ventures' and associates' share)
without naming units FinLit does not hold. Describes the filings; never advises. Made-up figures."""
from __future__ import annotations

import re

import pytest

from finlit.ask import basiscard as B, companies as C
from test_ask import FakeGateway

Q17 = "Explain the difference between standalone and consolidated results, using Tata Steel as the example."
ROWS = [["TATASTEEL", "Tata Steel Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]


def _fin(statement, rev, np_):
    return {"meta": {"symbol": "TATASTEEL", "statement": statement, "generatedAt": "2026-12-24T09:25:19+00:00"}, "unit": "Cr",
            "quarterly": {"pl": {"unit": "Cr", "period": "quarterly", "periods": ["Jun 2026", "Sep 2026"], "periodEnds": ["2026-06-30", "2026-09-30"],
                                 "rows": {"revenue": rev, "net_profit": np_}}}}


def _gw(std=True, con=True):
    routes = {"/api/stocks/search-index": {"rows": ROWS}}
    gw = FakeGateway(routes)
    seen = []

    async def json(path, params=None, *, method="GET", body=None, subject="That"):
        seen.append((path, (params or {}).get("statement")))
        if path == "/api/stocks/TATASTEEL/financials":
            st = (params or {}).get("statement", "consolidated")
            if st == "standalone" and std:
                return _fin("standalone", [33500.0, 32800.0], [3200.0, 3100.0])
            if st == "consolidated" and con:
                return _fin("consolidated", [55700.0, 54000.0], [1900.0, 2100.0])
            from finlit.ask.tools import ToolError
            raise ToolError("not held")
        if path == "/api/stocks/TATASTEEL":
            return {"profile": {"name": "Tata Steel Ltd"}}
        return await FakeGateway.json(gw, path, params, method=method, body=body, subject=subject)
    gw.json = json
    gw.seen = seen
    return gw


OTHER_WORDINGS = ["Tata Steel standalone vs consolidated results",
                  "What is the difference between Tata Steel's consolidated and standalone profit?",
                  "How do Tata Steel's standalone numbers compare with its consolidated numbers?",
                  "Tata Steel: consolidated versus standalone revenue in the latest quarter",
                  "Why is Tata Steel's consolidated profit different from its standalone profit?"]


@pytest.mark.parametrize("q", [Q17] + OTHER_WORDINGS)
def test_the_ask(q):
    assert B.asks_basis(q)


@pytest.mark.parametrize("q", ["What were Tata Steel's latest consolidated results?", "Should I look at standalone or consolidated results before buying?",
                               "What does standalone mean?"])
def test_not_the_ask(q):
    assert not B.asks_basis(q)


async def test_q17_the_meaning_then_the_latest_quarter_side_by_side_with_the_gap():
    C._cache.update(at=0.0, names=[], symbols=set())
    gw = _gw()
    c = await B.basis_card(gw, Q17)
    C._cache.update(at=0.0, names=[], symbols=set())
    lines = c["text"].splitlines()
    assert lines[0].startswith("Standalone results cover only the listed company itself. Consolidated results add up the parent and all its "
                               "subsidiaries, as if they were one business. [FinLit Glossary: Consolidated and standalone results]")
    assert lines[1] == ("Tata Steel Ltd (TATASTEEL), quarter ended 30 Sep 2026, from its FinLit company report on each basis:")
    assert lines[2] == "| Sep 2026 | Standalone | Consolidated | Gap |"
    assert lines[4] == "| Revenue | ₹32,800 Cr | ₹54,000 Cr | ₹21,200 Cr more consolidated |"
    assert lines[5] == "| Net profit | ₹3,100 Cr | ₹2,100 Cr | ₹1,000 Cr less consolidated |"
    assert lines[6] == ("Source: FinLit company report, quarterly results · standalone and consolidated, quarter ended 30 Sep 2026.")
    gap = next(l for l in lines if l.startswith("- What the gap is"))
    assert "subsidiaries" in gap and "less consolidated" not in gap
    assert "take out sales and charges between group companies" in gap and "[FinLit Glossary: Consolidated financial statements]" in gap
    assert "together the subsidiaries and associates took ₹1,000 Cr off the parent's ₹3,100 Cr of net profit" in c["text"]
    assert any(l.startswith("- Here the group earned less than the parent alone") for l in lines)    # the surprise, said as a fact
    assert ("/api/stocks/TATASTEEL/financials", "standalone") in gw.seen and ("/api/stocks/TATASTEEL/financials", "consolidated") in gw.seen
    assert c["kind"] == "basis" and c["subject"] == {"kind": "company", "id": "TATASTEEL"}
    assert re.search(r"^\|.*\|\s*$", c["text"], re.M) and re.search("standalone", c["text"], re.I) and re.search("consolidated", c["text"], re.I)  # M9 Q17's checks
    assert not re.search(r"\b(?:buy|sell|should|better to)\b", c["text"], re.I)


@pytest.mark.parametrize("q", OTHER_WORDINGS)
async def test_the_other_wordings_get_the_same_table(q):
    C._cache.update(at=0.0, names=[], symbols=set())
    c = await B.basis_card(_gw(), q)
    C._cache.update(at=0.0, names=[], symbols=set())
    assert c is not None and "| Revenue | ₹32,800 Cr | ₹54,000 Cr | ₹21,200 Cr more consolidated |" in c["text"]


async def test_one_basis_not_held_gives_the_glossarys_card_never_half_a_table():
    # the coordinator, 27 Dec 2026 (row 17 of the owner's 35): no card let the chain fall through to an unrelated answer; the Glossary's own
    # entry for the two bases answers instead, and never half a table
    C._cache.update(at=0.0, names=[], symbols=set())
    card = await B.basis_card(_gw(std=False), Q17)
    assert card["kind"] == "define" and "|" not in card["text"] and "Tata Steel" not in card["text"]
    C._cache.update(at=0.0, names=[], symbols=set())


async def test_the_card_chain_answers_q17_with_this_card(monkeypatch):
    from finlit.ask import cards

    class Redis:
        async def get(self, k):
            return None

        async def set(self, *a, **k):
            return True

    class Store:
        redis = Redis()
        pool = None
    monkeypatch.setenv("ASK_CARDS", "on")
    C._cache.update(at=0.0, names=[], symbols=set())
    got = await cards.card_for(Store(), _gw(), Q17, ["free"])
    C._cache.update(at=0.0, names=[], symbols=set())
    assert got is not None and got["kind"] == "basis"           # not the Glossary's definition alone, not one basis's results card


async def test_with_the_switch_on_the_explainer_never_takes_q17(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    await test_the_card_chain_answers_q17_with_this_card(monkeypatch)


# The whole-phrase probe (26 Dec 2026): the card shows revenue and net profit, so another measure named is not this card; nor are the member's
# own, a fund or another country.
@pytest.mark.parametrize("q", ["Why does ITC's consolidated debt differ from its standalone debt?", "ITC standalone vs consolidated dividend",
                               "What is the difference between my standalone and consolidated portfolio?",
                               "What is standalone vs consolidated for a mutual fund?", "Standalone vs consolidated: which does a US company report?",
                               "ITC standalone vs consolidated EPS"])
def test_the_probes_near_misses_are_declined(q):
    assert not B.asks_basis(q)


# The coordinator's second read (26 Dec 2026): "standalone" naming a kind of company is not the basis of one company's results.
@pytest.mark.parametrize("q", ["Are standalone health insurers growing faster than consolidated ones?",
                               "Do standalone NBFCs earn more than consolidated groups?", "Which standalone hospitals beat consolidated chains?"])
def test_a_kind_of_company_is_not_the_basis(q):
    assert not B.asks_basis(q)


# The coordinator's probe (26 Dec 2026): "Which should I look at, standalone or consolidated?" is what a beginner types; it asks how to read
# accounts, not what to buy. With no company named it gets the Glossary's own card for the two bases (described, no verdict), and so does
# "how is it calculated" with a company named: the Glossary's answer, never one quarter's table
READING = ["Which should I look at, standalone or consolidated?", "Should I read standalone or consolidated results?",
           "Which is better to read, standalone or consolidated?", "Which one should I follow: consolidated or standalone numbers?"]


@pytest.mark.parametrize("q", READING)
def test_a_reading_question_is_the_ask(q):
    assert B.asks_basis(q)


@pytest.mark.parametrize("q", ["Should I buy Tata Steel on its standalone or consolidated numbers?", "Which is better, standalone or consolidated?",
                               "Should I look at standalone or consolidated results before investing?",
                               "Which should I sell, the standalone or consolidated story?"])
def test_a_buy_or_a_verdict_is_still_not_the_ask(q):
    assert not B.asks_basis(q)


@pytest.mark.parametrize("q", READING + ["How are standalone and consolidated numbers calculated?",
                                         "How is Tata Steel's consolidated profit calculated against its standalone profit?"])
async def test_no_company_or_a_calculation_gets_the_glossarys_card_and_no_table(q):
    gw = _gw()
    card = await B.basis_card(gw, q)
    assert card and card["kind"] == "define"
    assert card["text"].startswith("Consolidated and standalone results: Standalone results cover only the listed company itself.")
    assert "|" not in card["text"] and not [p for p in gw.seen if p[0].endswith("/financials")]


async def test_two_companies_named_still_give_no_card():
    assert await B.basis_card(_gw(), "Which should I look at for Tata Steel and TCS, standalone or consolidated?") is None
