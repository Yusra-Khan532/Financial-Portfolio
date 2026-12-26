"""OWN-AI (B7's sealed set 4, items Q9 and Q10, 26 Dec 2026): the ladder's gap line and the Glossary.

Q9: "What is a net interest margin, X's report keeps using it?" was told "FinLit's data read for this holds nothing on net interest margin",
though FinLit's Glossary explains the term. A question about what one measure means asks no figure: the Glossary's meaning leads instead.
A company's figure that is not shown ("What is HDFC Bank's net interest margin?") keeps the honest "holds nothing" line, as before.
Q10: "X face value" got the bare price card with no word on face value. FinLit holds no face value; the line says so, where it is printed,
and the Glossary's meaning."""
from __future__ import annotations

import pytest

from finlit.ask import ladder as L

CARD = ["**HDFC Bank Ltd** (HDFCBANK), Private Sector Bank · Banks", "- Price: ₹861.2 (-0.32% on the day), as of 2026-12-24"]


@pytest.mark.parametrize("q", ["What is a net interest margin, HDFC Bank's report keeps using it?", "what is NIM?",
                               "What does net interest margin mean?", "Explain net interest margin", "What is face value?"])
def test_a_question_about_what_a_measure_means_leads_with_the_glossary_never_holds_nothing(q):
    got = L.unheld(q, CARD)
    assert got and "as FinLit's Glossary defines it:" in got and "holds nothing" not in got and "[FinLit Glossary: " in got


@pytest.mark.parametrize("q", ["What is HDFC Bank's net interest margin?", "How has HDFC Bank's NIM moved?"])
def test_a_company_s_figure_not_shown_keeps_the_honest_line(q):
    assert L.unheld(q, CARD) == "FinLit's data read for this holds nothing on net interest margin; the nearest facts it has follow."


@pytest.mark.parametrize("q", ["HDFC Bank face value", "What is the face value of TCS?", "TCS face value?"])
def test_face_value_says_it_is_not_held_where_it_is_printed_and_what_it_means(q):
    got = L.unheld(q, CARD)
    assert got.startswith("FinLit's data read for this holds nothing on face value (it is printed in the company's annual report and on the "
                          "stock exchange's company page)")
    assert "Face value, as FinLit's Glossary defines it: The nominal value of a share" in got


def test_a_line_shown_that_carries_the_measure_still_says_nothing():
    assert L.unheld("What is face value?", CARD + ["- Face value: ₹1 per share"]) is None
    assert L.unheld("What is a net interest margin?", ["- HDFC Bank's NIM was 3.4% in Jul-Sep 2026"]) is None


def test_two_measures_missing_keep_the_plain_line():
    assert L.unheld("What is NIM and the CASA ratio?", CARD) == \
        "FinLit's data read for this holds nothing on net interest margin or CASA ratio; the nearest facts it has follow."


def test_the_glossary_not_read_gives_the_plain_line(monkeypatch):
    from finlit.ask import cards
    monkeypatch.setattr(cards, "term_of", lambda t: (_ for _ in ()).throw(RuntimeError("no file")))
    assert L.unheld("What is a net interest margin?", CARD) == \
        "FinLit's data read for this holds nothing on net interest margin; the nearest facts it has follow."
