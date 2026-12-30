"""The whole held answer (the coordinator, 30 Dec 2026, and the rulings on the first pictures): with the explained answers on, a reply led by
a Learn FAQ row shows the rest of the row's own answer after line one, as a designed document; off, today's one-sentence reply."""
import pytest

from finlit.ask import answerdoc, answergeneral, ladder, wholeanswer

ANSWER = ("Inflation is the rise in prices over time, so savings lose buying power when they earn less than it. "
          "In India it is measured by the Consumer Price Index. "
          "This index tracks a fixed basket of goods. "
          "The effect is worked out with the real return: real return = (1 + return) / (1 + inflation) - 1. "
          "As a worked example on assumed figures, money earning 3% while prices rise 6% keeps about 97.2% of its buying power, losing 2.8% a year. "
          "After ten years at 2.8% the loss compounds to about a quarter. "
          "Gold is taxed differently from deposits. "
          "What to watch: the CPI release on the 12th of each month. "
          "How a fixed deposit's interest is taxed is in the answer on how interest from a fixed deposit is taxed. "
          "The table above shows the latest reading.")


def test_the_parts_in_their_order():
    got = wholeanswer.parts(ANSWER, "Inflation is the rise in prices over time, so savings lose buying power when they earn less than it.")
    assert got["meaning"] == ["In India it is measured by the Consumer Price Index. This index tracks a fixed basket of goods.",   # joined: "This"
                              "The effect is worked out with the real return: real return = (1 + return) / (1 + inflation) - 1.",
                              "Gold is taxed differently from deposits."]                  # after the example's last figure: back to its place
    assert got["example"] == ["Money earning 3% while prices rise 6% keeps about 97.2% of its buying power, losing 2.8% a year. "   # no opener
                              "After ten years at 2.8% the loss compounds to about a quarter."]
    assert got["watch"] == ["The CPI release on the 12th of each month."]                   # its own block, the label not repeated
    assert not any("above" in x or "answer on" in x for k in ("meaning", "example", "watch") for x in got[k])


def test_another_line_one_or_one_sentence_adds_nothing():
    assert wholeanswer.parts(ANSWER, "A different first sentence altogether, from another row.") is None
    assert wholeanswer.parts("Only one sentence here.", "Only one sentence here.") is None


def test_an_advice_or_pack_sentence_is_left_out(monkeypatch):
    import finlit.ask.service as service
    monkeypatch.setattr(service, "reads_like_advice", lambda t, *a: "you should buy" in t)
    got = wholeanswer.parts("A first sentence that explains. So you should buy it now. It costs $100 a pack. A second thought stands.",
                            "A first sentence that explains.")
    assert got["meaning"] == ["A second thought stands."]


@pytest.mark.parametrize("sentence, kept, named", [
    ("The RBI also manages cash in the banks, through the CRR and its operations, explained in the answer on the tools the RBI uses.",
     "The RBI also manages cash in the banks, through the CRR and its operations.", ["the tools the RBI uses."]),
    ("A $10 rise adds roughly $18 billion a year to the bill, as FinLit's answer on a $10 rise in crude works out from PPAC's figures.",
     "A $10 rise adds roughly $18 billion a year to the bill, from PPAC's figures.", ["a $10 rise in crude"]),
    ("Some measure it before interest; FinLit's answer on why free cash flow matters works a second example.", "Some measure it before interest.",
     ["why free cash flow matters"]),
    ("Its return on equity is broken down in the answer on the DuPont breakdown of ROE, and bad loans' effect in the answer on bad loans.", "",
     ["the DuPont breakdown of ROE", "bad loans."]),
    ("A sentence with no pointer stands as it is.", "A sentence with no pointer stands as it is.", []),
])
def test_every_pointer_goes_and_names_its_row(sentence, kept, named):
    out, rows = wholeanswer.unpointed(sentence)
    assert out == kept
    assert [r.rstrip(".") for r in rows] == [n.rstrip(".") for n in named]


@pytest.mark.parametrize("text, bold", [
    ("Opening them needs KYC: PAN, proof of address and a bank account.", "Opening them needs KYC:"),
    ("Most brokers open both together.", "Most brokers open both together."),
    ("At India's 2026 import pace a $10 rise in crude adds roughly $18 billion a year to the crude import bill.", ""),   # 19 words: none
    ("Under SEBI's rules a bonus issue can be made only out of free reserves, never out of revaluation.", ""),          # not a clause alone
    ("Other forces, such as the dollar's strength, can move the rupee.", ""),                                           # "Other forces," says nothing
])
def test_bold_only_a_whole_clause_of_3_to_14_words(text, bold):
    assert wholeanswer.bold_clause(text)[0] == bold


def test_a_minus_never_parts_from_its_number():
    assert wholeanswer._nobreak("60 \u2212 70 = \u2212{held.3} crore") == "60 \u2212 70 = \u2212\u2060{held.3} crore"


def test_a_long_source_name_is_page_and_question():
    long = ("FinLit Learn: Shares and the stock market: what a share is, how prices move, NSE and BSE, the Nifty 50 and the Sensex \u203a Questions "
            "people ask \u203a How do I buy my first share: demat, trading account and broker?")
    short = wholeanswer._short_source(long)
    assert len(short) <= wholeanswer.SOURCE_NAME and short.endswith("How do I buy my first share: demat, trading account and broker?")
    assert wholeanswer._short_source("FinLit Learn: Money \u203a Questions people ask \u203a Why?") == "FinLit Learn: Money \u203a Questions people ask \u203a Why?"


def test_a_follow_up_is_a_question_on_the_subject():
    assert wholeanswer._on_subject("How does free cash flow differ from profit?", "What is free cash flow?", "What is free cash flow?")
    assert not wholeanswer._on_subject("How much have DIIs bought this year?", "What is free cash flow?", "What is free cash flow?")
    assert not wholeanswer._on_subject("Monetary and fiscal policy?", "How does the RBI control inflation?", "How does monetary policy work?")


def test_a_plain_point_draws_nothing_bold_and_passes_the_check():
    doc = {"v": 1, "type": "concept", "subject": {"kind": "concept"}, "cells": {}, "blocks": [
        {"kind": "verdict", "text": "A line one that says what the thing is, in plain words.", "sources": ["s1"]},
        {"kind": "points", "title": "What it means", "sources": ["s1"], "items": [
            {"claim": "A point long enough that no clause of it could be drawn bold, so it stands as one plain sentence for the reader.", "plain": True},
            {"claim": "Another plain point with no bold part.", "plain": True}]},
        {"kind": "sources", "items": [{"id": "s1", "name": "FinLit Learn: A page \u203a Questions people ask \u203a What?", "link": "/learn/a#faq"}]}]}
    assert not answerdoc.validate(doc)


LEAD = {"role": "lead", "kind": "faq", "date": "26 Dec 2026",
        "text": "**What is an earnings call, and why does management's commentary move shares?** An earnings call is a meeting, by phone or video, "
                "where a company's managers explain its results to analysts and investors and answer their questions; what they say about demand, "
                "margins, orders and plans can move the share as much as the figures.",
        "source": "FinLit Learn: Company statements for beginners: ROE and ROCE, book value and P/B, profit and cash, equity and debt \u203a Questions "
                  "people ask \u203a What is an earnings call, and why does management's commentary move shares?",
        "link": "finlitventures.com/learn/economy/company-statements-for-beginners#faq"}


def test_on_the_row_grows_off_it_stays(monkeypatch):
    q = "What is an earnings call, and why does management's commentary move shares?"
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    off = answergeneral.general(q, [LEAD])
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    on = answergeneral.general(q, [LEAD])
    assert off is not None and on is not None
    assert not any(b["kind"] == "points" for b in off["blocks"])
    pts = [b for b in on["blocks"] if b["kind"] == "points"]
    assert len(pts) == 1 and pts[0]["title"] == "What it means" and len(pts[0]["items"]) == 2
    assert answerdoc.to_text(on).split("\n")[0] == answerdoc.to_text(off).split("\n")[0]      # line one unchanged
    assert not answerdoc.validate(on)
    follow = next((b for b in on["blocks"] if b["kind"] == "followups"), {"items": []})
    assert all("answer on" not in answerdoc.to_text(on) for _ in [0]) and isinstance(follow["items"], list)
