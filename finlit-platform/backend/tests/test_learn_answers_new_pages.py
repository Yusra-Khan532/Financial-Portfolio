"""The short answers a Learn doc stores for FinLit AI ("ai_answers"), the coordinator's rules of 27 Dec 2026: an answer is whole sentences of the
page's own answer, never ends in an abbreviation and has at least eight words; a bare "Yes." or "No." brings its reason; a two-part question is
answered in both parts. The builder is finlit/learn/answers.py. This file holds the two pages of batch 3 (B101, B102); the rebuild of the older
concept pages, and the same check over every page, are in their own pull request on main (tests/test_learn_answers.py). Pure over the data files."""
from __future__ import annotations

import pytest

from finlit.learn import answers, pack


@pytest.mark.parametrize("doc_id", ["B101", "B102"])
def test_the_new_pages_answers_are_whole_and_built_from_their_page(doc_id):
    doc = pack.doc(doc_id, "quick")
    faq = answers.faq_answers(doc)
    for a in doc["ai_answers"]:
        assert a["q"] in faq, (doc_id, a["q"])                          # every answer comes from a question the page answers
        assert not answers.faults(a["a"]), (doc_id, a["q"], a["a"], answers.faults(a["a"]))
    assert answers.build(doc) == doc["ai_answers"], doc_id             # nothing left for the builder to rebuild


@pytest.mark.parametrize("text,want", [
    ("Under the Income-tax Act, 2025, as amended by Act No. 21 of 2026, each part keeps its nature. Then more.",
     ["Under the Income-tax Act, 2025, as amended by Act No. 21 of 2026, each part keeps its nature.", "Then more."]),
    ("Paid by Rs. 5 a share. It fell.", ["Paid by Rs. 5 a share.", "It fell."]),
    ("A rate of 7.49% a year. The NAV was ₹96.2368 on 22 Dec 2026.", ["A rate of 7.49% a year.", "The NAV was ₹96.2368 on 22 Dec 2026."]),
    ("Yes. One share has no replacement.", ["Yes.", "One share has no replacement."]),
])
def test_sentences_never_end_at_an_abbreviation_or_a_decimal(text, want):
    assert answers.sentences(text) == want


def test_short_answers():
    yes = "<p>Yes.</p><p>The index replaces a share that shrinks. One share you hold has no such replacement: it can fall further.</p>"
    assert answers.short_answer("Can a share do worse than the index?", yes) == \
        "Yes. The index replaces a share that shrinks. One share you hold has no such replacement: it can fall further."
    two = ("<p>A target maturity fund holds bonds that mature close to one fixed date and returns the money on that date. Its interest-rate risk "
           "falls as that date nears. A third sentence.</p>")
    assert answers.short_answer("What are target maturity funds, and how do they reduce interest-rate risk?", two).endswith("as that date nears.")
    one = "<p>Fewer shares change hands each day, so a large order to sell can move the price further and take longer to fill. More here.</p>"
    assert answers.short_answer("What does thin trading mean?", one) == \
        "Fewer shares change hands each day, so a large order to sell can move the price further and take longer to fill."


@pytest.mark.parametrize("text,fault", [
    ("Under the Income-tax Act, 2025 (21 Aug 2025), as amended by Act No.", "ends in an abbreviation"),
    ("Yes.", "fewer than eight words"),
    ("It is set up as a trust, with trustees holding its property for the unith", "does not end in a whole sentence"),
])
def test_the_faults_found_on_27_dec(text, fault):
    assert fault in answers.faults(text)
