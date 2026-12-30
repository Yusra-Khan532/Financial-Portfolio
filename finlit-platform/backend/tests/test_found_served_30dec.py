"""The coordinator's 40 new questions (30 Dec 2026, 12:09 IST): what the asked-as layer or the meaning search finds is what is served.

1. a Glossary row taken is served as that term's own question (its card and its document), never "doesn't hold" or another row;
2. harmless words left over (an amount where the row asks of a small amount; the other items of the row's own list) change nothing;
3. "why is X different from Y" and "is X better than Y" take the row that compares them, "better" never answered;
4. "what is a good <term>" with no row: the term's meaning, then that no good level is held;
5. a direction on every pair ("selling" is not the "buyer"'s row, past an agreeing "lose"); "why was it rejected" needs a row on that; a "why"
   answered by a page's section label is honest.
"""
import asyncio

import pytest

from finlit.ask import answerconcept, answerdoc, askedas, cards, ladder

from test_ask import ask
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


@pytest.fixture(autouse=True)
def _rules(monkeypatch):
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)


def _page(row):
    return next((p for (p, r) in askedas._answer_of() if r == askedas._norm(row)), "?")


def _rows(pairs, kind="asked_as"):
    return [(kind if not r.startswith("What is Profit reality") else "glossary", _page(r), r, s) for r, s in pairs]


# ---- 1. the Glossary row taken is the one served

def test_every_glossary_name_asked_as_what_is_is_served_by_the_row_it_takes():
    """Over every Glossary term and alias: "what is <name>" is either asked as it stands (the card on its own words) or taken as a row that is
    served, a Glossary term's own question or a Learn row; never a row that nothing then answers."""
    names = {}
    for e in cards.glossary_index().values():
        names[e["term"]] = e
    bad = []
    for e in names.values():
        for name in [e["term"], *(e.get("aliases") or [])]:
            q = f"what is {name}"
            r = askedas.asked_as(q)
            if r != q and not (ladder.glossary_row(r) or ladder.row_answer(r)):
                bad.append((q, r))
    assert bad == []


@pytest.mark.parametrize("q, row", [("what is an auditor's qualified opinion", "What is Qualified opinion?"),
                                     ("what is casa ratio in banks", "What is CASA ratio?"),
                                     ("what is open interest in futures", "What is Open interest (OI)?")])
def test_the_glossary_row_the_meaning_search_takes_is_the_question_served(monkeypatch, q, row):
    async def taken(plain, question):
        return row, row
    monkeypatch.setattr(ladder, "_meaning_row", taken)
    assert asyncio.run(ladder.glossary_taken(q)) == row
    assert ladder.glossary_row(row) == row


def test_a_learn_row_taken_is_no_glossary_row():
    assert ladder.glossary_row("What is a sovereign gold bond?") == ""
    assert ladder.glossary_row("") == ""


@pg
async def test_casa_ratio_in_banks_is_the_glossary_meaning_not_a_banks_npa_row(app, monkeypatch):  # noqa: F811
    async def taken(plain, question):
        return "What is CASA ratio?", "What is CASA ratio?"
    monkeypatch.setattr(ladder, "_meaning_row", taken)
    m = await signed_in(app, "casa@example.com", plan="gold")
    _, ev = await ask(m, "what is casa ratio in banks")
    text = "".join(d.get("text", "") for e, d in ev if e == "text")
    for e, d in ev:
        if e == "replace":
            text = d.get("text", text)
    assert text.startswith("CASA ratio:") and "NPA" not in text.split("\n")[0] and "doesn't hold" not in text


# ---- 2. harmless words left over

@pytest.mark.parametrize("q", ["do i have to pay tax on dividends", "do i need to pay tax on interest"])
def test_one_item_of_the_rows_own_list_is_its_question(q):
    rows = _rows([("How are dividends, interest and F&O profits taxed?", 0.888), ("Can a company refuse to pay a dividend?", 0.845)])
    assert askedas.meaning_why(q, rows)[0] == (rows[0][1], rows[0][2])


@pytest.mark.parametrize("q, taken", [("how do i start investing with 500 rupees a month", True), ("how do i start investing with rs 1000", True),
                                      ("how do i start investing with \u20b92,000", True), ("how do i start investing in 2027", False)])
def test_an_amount_where_the_row_asks_of_a_small_amount_changes_nothing(q, taken):
    rows = _rows([("How do I start investing with a small amount?", 0.894),
                  ("How much do I need to save each month to have \u20b92 crore in 20 years?", 0.80)])
    assert (askedas.meaning_why(q, rows)[0] is not None) is taken


# ---- 3. a difference or "better" takes the row that compares

def test_why_is_x_different_from_y_takes_the_difference_row():
    rows = _rows([("What is the difference between profit and cash flow?", 0.953), ("What is Profit reality check?", 0.946),
                  ("What is a cash flow statement, and why is cash different from profit?", 0.925)])
    got, why = askedas.meaning_why("why is cash flow different from profit", rows)
    assert why == "compare" and got[1] == "What is the difference between profit and cash flow?"


@pytest.mark.parametrize("q, why", [("is gold etf better than physical gold", "compare"), ("is a gold fund better than gold etf", "compare"),
                                    ("is gold etf better than sip", "gap")])
def test_is_x_better_than_y_takes_the_comparison_row_of_their_subject(q, why, monkeypatch):
    monkeypatch.setattr(askedas, "_pack_serves", lambda row: True)      # once the pack serves B58's comparison (AI-CONTENT's batch 33)
    rows = _rows([("Compare gold ETFs, gold funds and sovereign gold bonds.", 0.893), ("What is digital gold?", 0.866)])
    assert askedas.meaning_why(q, rows)[1] == why


def test_a_comparison_the_pack_does_not_serve_is_never_the_one_taken(monkeypatch):
    unserved = "Compare gold ETFs, gold funds and sovereign gold bonds."
    monkeypatch.setattr(askedas, "_pack_serves", lambda row: row != unserved)
    rows = _rows([(unserved, 0.917), ("What is digital gold?", 0.866)])
    assert askedas.meaning_why("is gold etf better than physical gold", rows)[1] != "compare"
    fd = _rows([("Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", 0.917),
                ("How is a mutual fund different from an FD?", 0.905),
                ("What is a fixed deposit, and how is it different from a debt fund?", 0.804)])
    monkeypatch.setattr(askedas, "_pack_serves", lambda row: not row.startswith("Compare a bank"))
    got, why = askedas.meaning_why("is an fd better than a debt fund", fd)
    assert why == "compare" and got[1] == "What is a fixed deposit, and how is it different from a debt fund?"   # both sides named first


def test_better_is_never_answered_and_what_is_not_compared_is_named():
    row = "Compare gold ETFs, gold funds and sovereign gold bonds."
    assert ladder.better_line("is gold etf better than physical gold", row) == \
        "FinLit doesn't say which is better; its comparison does not cover physical gold."
    assert ladder.better_line("is a gold fund better than gold etf", row) == "FinLit doesn't say which is better."
    assert ladder.better_line("why is cash flow different from profit", "What is the difference between profit and cash flow?") == ""


# ---- 4. a good level of a term

def test_a_good_level_of_a_term_is_its_meaning_then_no_good_level_held(monkeypatch):
    async def none(plain, question):
        return question, ""
    monkeypatch.setattr(ladder, "_meaning_row", none)
    monkeypatch.setattr(ladder, "_meaning_on", lambda: True)
    q = asyncio.run(ladder.glossary_taken("what is a good expense ratio for an index fund"))
    assert q == "What is Expense ratio and what level of it counts as good?"      # the concept document's plan takes it
    doc = answerconcept.about(q)
    assert doc and not answerdoc.validate(doc)
    texts = [b.get("text", "") for b in doc["blocks"]]
    assert texts[0].startswith("Expense ratio: the yearly fee")
    assert "FinLit doesn't hold what level of expense ratio counts as good." in texts
    assert ladder._good_level("what is a good capital adequacy ratio for a bank").startswith("What is Capital adequacy ratio and what level")
    assert ladder._good_level("what is a good dog") == ""
    assert asyncio.run(ladder.glossary_taken("what is a good roe")) == ""        # the Learn row asks it word for word


# ---- 5. wrong leads

@pytest.mark.parametrize("q, row", [("how much can i lose in selling a call option", "What is the risk for an option seller?"),
                                     ("how much can i lose buying a call option", "Can an option buyer lose the whole premium?")])
def test_a_direction_past_an_agreeing_pair_still_chooses_the_row(q, row):
    rows = _rows([("Can an option buyer lose the whole premium?", 0.952), ("What is the risk for an option seller?", 0.907),
                  ("Why are some loss-making companies valued so highly?", 0.816)])
    assert askedas.meaning_why(q, rows)[0][1] == row


def test_the_side_of_a_trade_is_read_past_an_agreeing_pair():
    assert ladder.side_opposite("how much can i lose in selling a call option", "Can an option buyer lose the whole premium?")
    assert not ladder.side_opposite("how much can i lose in selling a call option", "What is the risk for an option seller?")
    assert not ladder.side_opposite("is too much cash bad for a company", "Is a big cash reserve good for a company?")


def test_why_was_it_rejected_needs_a_row_on_its_rejection():
    rows = _rows([("How do I apply for an IPO through UPI, and how is allotment decided?", 0.871), ("Why didn't my order get executed?", 0.814)])
    assert askedas.meaning_why("why was my ipo application rejected", rows) == (None, "form")


def test_a_why_answered_by_a_section_label_is_honest():
    got = {"rung": "data", "text": "Banks, growth drivers: Credit growth of 19.3% drive bank earnings."}
    assert ladder.why_by_label("why do bank stocks fall when npa rises", got)
    assert not ladder.why_by_label("Why is deposit growth lagging loan growth, and what does it do to bank margins?", got)   # BNK-03
    assert not ladder.why_by_label("what drives bank earnings", got)
    assert not ladder.why_by_label("why do bank stocks fall when npa rises", {"rung": "data", "text": "Bad loans cut a bank's profit."})


# ---- 6. an attribute asked of the row's subject leads

_SGB = {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "sgb", "name": "What is a sovereign gold bond?"}, "private": False,
        "cells": {"held.1": {"value": "2.50%", "unit": "text", "period": "as of 23 Dec 2026", "basis": None, "source": "s1", "display": "2.50%"}},
        "blocks": [{"kind": "verdict", "text": "A sovereign gold bond (SGB) is a government security counted in grams of gold, issued by the RBI.",
                    "sources": ["s1"]},
                   {"kind": "scope", "text": "From FinLit's Learn pages, as of 23 Dec 2026."},
                   {"kind": "points", "title": "What it means", "sources": ["s1"], "items": [
                       {"claim": "Under the 2022-23 scheme, a bond ran eight years, with an option to redeem it early after the fifth year,",
                        "meaning": "and paid {held.1} a year on its nominal value.", "plain": True},
                       {"claim": "The terms of any later tranche are held nowhere on FinLit.", "plain": True}]},
                   {"kind": "sources", "items": [{"id": "s1", "name": "FinLit Learn: Gold", "link": "/learn/economy/gold#faq"}]}]}


def test_the_rows_sentence_on_the_attribute_asked_is_line_one():
    assert not answerdoc.validate(_SGB)
    out = ladder.attribute_doc(_SGB, "what is sovereign gold bond maturity period", "What is a sovereign gold bond?")
    assert not answerdoc.validate(out)
    assert out["blocks"][0]["text"].startswith("Under the 2022-23 scheme, a bond ran eight years")
    claims = [x["claim"] for x in out["blocks"][2]["items"]]
    assert claims[0].startswith("A sovereign gold bond (SGB) is") and claims[1].startswith("And paid {held.1}")
    assert ladder.attribute_doc(_SGB, "what is a sovereign gold bond", "What is a sovereign gold bond?") is _SGB
    assert ladder.attribute_doc(_SGB, "what is the sgb maturity period", "What is the maturity of an SGB?") is _SGB   # the row asks it


def test_a_difference_row_must_compare_both_sides_in_its_own_text():
    rows = _rows([("Compare a bank fixed deposit, a corporate bond and a debt fund after tax.", 0.898)])
    assert askedas.compare_row("what is the difference between a corporate bond and a debt fund", rows) is not None
    assert askedas.compare_row("what is the difference between a corporate bond and gold", rows) is None
