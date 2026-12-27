"""The short answers a Learn doc stores for FinLit AI ("ai_answers"), the coordinator's rules of 27 Dec 2026: an answer is whole sentences of the
page's own answer, never ends in an abbreviation and has at least eight words; a bare "Yes." or "No." brings its reason; a two-part question is
answered in both parts. The builder is finlit/learn/answers.py. Pure over the data files."""
from __future__ import annotations

import pytest

from finlit.learn import answers, pack


@pytest.mark.parametrize("doc_id", sorted(pack.concept_files()))
def test_every_concept_answer_is_whole_and_built_from_its_page(doc_id):
    doc = pack.doc(doc_id, "quick")
    faq = answers.faq_answers(doc)
    for a in doc["ai_answers"]:
        assert a["q"] in faq, (doc_id, a["q"])                          # every answer comes from a question the page answers
        assert not answers.faults(a["a"], a["q"]), (doc_id, a["q"], a["a"], answers.faults(a["a"], a["q"]))
    assert answers.build(doc) == doc["ai_answers"], f"{doc_id}: run python scripts/learn_answers.py"   # nothing left to rebuild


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


def test_a_how_or_what_answer_that_only_names_the_law_is_a_fault_and_the_builder_adds_what_happens():
    # the coordinator (27 Dec 2026): "each part keeps its nature in the unit holder's hands (section 223)" tells a beginner nothing
    law = ("Under the Income-tax Act, 2025 (21 Aug 2025), as amended by Act No. 21 of 2026, for a resident individual: each part keeps its nature "
           "in the unit holder's hands (section 223).")
    assert answers.law_share(law) >= answers.LAW_SHARE
    assert "only names a law or a section" in answers.faults(law, "How is a REIT payout taxed?")
    assert "only names a law or a section" not in answers.faults(law, "Which law taxes a REIT payout?")     # the rule is for how and what
    page = "<p>" + law + " Interest and rent passed on are taxed as the holder's income. A dividend part is exempt.</p>"
    got = answers.short_answer("How is a REIT payout taxed?", page)
    assert got.startswith(law) and "taxed as the holder's income" in got
    assert answers.law_share("A deposit's rate is fixed when it is opened and the bank owes it.") == 0


def test_a_question_that_asks_for_a_figure_or_an_example_is_answered_with_the_worked_result():
    # the coordinator (27 Dec 2026): "How much do I need to save each month ...?" answered with the formula alone; the page's own example
    # has the sum, so the answer takes sentences until it holds the worked figure
    q = "How much do I need to save each month to have ₹2 crore in 20 years?"
    formula = "Monthly saving = goal × i ÷ ((1 + i)^n − 1), where i is the monthly return and n = 240 months."
    assert "gives no worked figure" in answers.faults(formula, q)                   # "n = 240" is a given, not a result
    assert "gives no worked figure" in answers.faults("The goal of ₹2 crore is reached by saving each month at a steady rate.", q)
    page = "<p>" + formula + " As an illustration on assumed returns: at 12% a year it is about ₹20,217 a month. FinLit recommends no amount.</p>"
    got = answers.short_answer(q, page)
    assert got.endswith("about ₹20,217 a month.") and answers.faults(got, q) == []
    for q in ("What is compounding, explained with a simple example?", "Calculate the payoff of a bull call spread at expiry.",
              "What is the true interest rate on a no-cost EMI?", "What is the CAGR if ₹1 lakh grew to ₹3 lakh in 8 years?"):
        assert answers.WORKED.search(q), q
    for q in ("What are target maturity funds, and how do they reduce interest-rate risk?", "What is a bond?",
              "What are state development loans, and why do they yield more than G-secs?"):
        assert not answers.WORKED.search(q), q
    assert answers.faults("At least one-third of the board when the chair is a non-executive director.", "How many independent directors must a listed company have?") == []
    # a page with no worked figure is not padded: the page needs one, and the builder keeps to its usual length
    assert answers.short_answer("What is compounding, explained with a simple example?",
                                "<p>Compounding is earning a return on past returns as well as on the money first put in. It grows over time.</p>") \
        == "Compounding is earning a return on past returns as well as on the money first put in."


def test_every_concept_question_that_asks_for_a_figure_has_one_in_its_stored_answer():
    import json
    from pathlib import Path
    missing = []
    for f in sorted((Path(answers.__file__).parent / "data" / "concepts").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        missing += [(d["doc_id"], x["q"]) for x in d.get("ai_answers") or [] if answers.WORKED.search(x["q"]) and not answers.has_result(x["a"], x["q"])]
    assert missing == []
