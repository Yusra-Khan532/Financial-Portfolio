"""OWN-AI (the coordinator, 24 Dec 2026, from the owner's live test and B7's ten-point score of the 623 bank): 328 of 623 no-key answers were
have-replies opening "FinLit does not hold a figure…", which score 1-2 on directness. Behind ASK_EXPLAIN, a have-reply now opens with the
nearest fact FinLit holds on what was asked (the Glossary's own meaning of the term the question names, cited), then one short line naming
the gap; never a figure FinLit does not hold. With the switch off, the reply is unchanged."""
from __future__ import annotations

import re

import pytest

from finlit.ask import explain, ladder, nearest
from test_ladder_sections_own import GW

IV = "What is the implied volatility of Infosys options before results?"


@pytest.mark.parametrize("q, term", [
    (IV, "Implied volatility"),
    ("What are the \"2 and 20\" fees, hurdle rate and carried interest?", "Carried interest"),
    ("What is the Sharpe, Sortino and maximum drawdown of my portfolio?", "drawdown"),
    ("What growth is built into the current share price (a reverse DCF)?", "Reverse DCF"),
    ("What is the FPI framework, and what are the investment limits per investor?", "FPI"),
])
def test_the_term_a_question_names_is_found_most_specific_first(q, term):
    got = nearest.glossary_term(q)
    assert got and term.lower() in (got["term"] + " " + " ".join(got.get("aliases") or [])).lower(), got and got["term"]


@pytest.mark.parametrize("q", ["What is the gold price in rupees per 10 grams today?", "How does the power demand trend in India look this year?",
                               "Which emerging economies are most at risk from a strong dollar?", "Tell me something", ""])
def test_a_common_word_is_not_a_term(q):
    assert nearest.glossary_term(q) is None


def test_the_opener_is_the_glossarys_own_meaning_cited_and_adds_no_figure():
    line = nearest.have_opener(IV)
    t = nearest.glossary_term(IV)
    head = f"- {t['term']}: "
    assert t["term"].startswith("Implied volatility") and line.startswith(head)
    assert f"(FinLit Glossary: {t['term']}, finlitventures.com/glossary/{t['id']})" in line
    body = line[len(head):line.index(" (FinLit Glossary")]
    assert body.rstrip("…") in " ".join(t["meaning"].split())                  # its words, verbatim
    assert nearest.have_opener("Tell me something") is None


def test_an_opener_that_would_read_as_advice_is_not_given(monkeypatch):
    monkeypatch.setattr(nearest, "reads_like_advice", lambda text, *a, **k: True)
    assert nearest.have_opener(IV) is None


async def test_switch_off_the_have_reply_is_unchanged(monkeypatch):
    monkeypatch.delenv(explain.ENV, raising=False)
    got = await ladder.no_model(GW({}, []), IV, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and got["text"].startswith(ladder.HAVE_INTRO)


@pytest.mark.parametrize("q", ["TCS P/E against its peers", "What is the P/E of TCS?", "What is P/E?"])
def test_p_e_is_the_price_to_earnings_ratio_never_a_term_that_only_contains_it(q):
    assert nearest.glossary_term(q)["term"] == "Price-to-earnings ratio (P/E)"          # not "Cyclically adjusted P/E (CAPE)"
    assert nearest.glossary_term("What is the Shiller P/E of the Nifty?")["term"] == "Cyclically adjusted P/E (CAPE)"


@pytest.mark.parametrize("q,leads", [
    ("What is a reverse DCF?", True), ("How does carried interest work?", True), ("Explain drawdown in plain words", True),
    ("What is T+1 settlement, and how does it affect when I get my money?", False),
    ("What is the implied volatility of Infosys options before results?", False),        # a figure of a named company
    ("What is the market cap to GDP ratio for India and the US?", False),
    ("What is Bajaj Finance's ROE, and what drives it?", False),                          # the term is not what is asked about
    ("Is Nestle India expensive compared with its own 10-year average P/E?", False), ("Tell me something", False),
    ("How does a discounted cash flow model work, step by step?", False),
    ("How does an ETF keep its price close to its NAV (creation and redemption)?", False),     # a mechanism the meaning does not give
    ("How are REIT distributions taxed (interest, dividend, repayment of capital)?", False),
    ("What is an ESOP pool, and how big should it be?", False), ("What is opportunity cost, with an investing example?", False),   # more asked
    ("What is the time value of money?", True), ("What are the Basel III capital rules in plain words?", True)])
def test_the_meaning_leads_only_when_the_question_asks_what_the_term_means(q, leads):
    assert nearest.opener_leads(q) is leads


async def test_switch_on_a_figure_question_keeps_the_gap_first_and_the_meaning_follows(monkeypatch):
    from finlit.ask.ontopic import honest_gap
    monkeypatch.setenv(explain.ENV, "on")
    got = await ladder.no_model(GW({}, []), IV, intro=ladder.DATA_INTRO_NO_MODEL)
    lines = [x for x in got["text"].split("\n") if x.strip()]
    assert got["rung"] == "have", got["text"][:500]
    assert lines[0].startswith(ladder.HAVE_INTRO + ' on "') and lines[0].endswith("nothing is guessed."), lines[:3]   # the gap names the question
    assert lines[1] == explain.HEADINGS[0] and lines[2].startswith("- Implied volatility"), lines[:4]           # then what the term means
    assert honest_gap(got["text"])                                              # still an honest gap: the meaning is not passed off as the answer
    assert sum(1 for x in lines if ladder.HAVE_INTRO in x) <= 1                 # the gap is said once
    assert any(re.search(r"\bfinlitventures\.com/[a-z]", x) for x in lines[2:])     # the nearest pages still follow


async def test_switch_on_a_meaning_question_opens_with_the_held_meaning_then_one_gap_line(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    q = "What is implied volatility?"
    got = await ladder.no_model(GW({}, []), q, intro=ladder.DATA_INTRO_NO_MODEL)
    lines = [x for x in got["text"].split("\n") if x.strip()]
    assert got["rung"] == "have", got["text"][:500]
    assert lines[0].startswith("- Implied volatility"), lines[:3]
    assert lines[1].startswith(ladder.HAVE_INTRO) and lines[1].count(".") <= 2      # one gap line
    assert sum(1 for x in lines if ladder.HAVE_INTRO in x) <= 1


async def test_switch_on_with_no_term_the_have_reply_is_as_before(monkeypatch):
    monkeypatch.setenv(explain.ENV, "on")
    q = "How big should my emergency fund be, and where should I keep it?"
    monkeypatch.setattr(nearest, "glossary_term", lambda q: None)
    got = await ladder.no_model(GW({}, []), q, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["text"].startswith(ladder.HAVE_INTRO)

