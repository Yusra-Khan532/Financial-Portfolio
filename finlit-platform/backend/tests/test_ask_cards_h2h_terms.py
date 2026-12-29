"""AI-CONTENT's hand-classification of the head-to-head (22 Dec 2026): Glossary entries that hold the answer, but no card fired, because of
how the term was written: "the DuPont breakdown of ROE" (a "breakdown of" tail on DuPont analysis) and "smart-beta or factor ETFs (momentum,
low volatility, quality)" (two names for one entry, and examples in brackets). A card answers only a question it answers whole: three things asked
with one not in the Glossary ("2 and 20" fees) get no card, nor does a question about one scheme's terms."""
import pytest

from finlit.ask import cards


@pytest.mark.parametrize("q, term", [
    ("What is the DuPont breakdown of ROE?", "DuPont analysis"),                               # h2h EDU-10
    ("What are smart-beta or factor ETFs (momentum, low volatility, quality)?", "Factor ETF"),  # h2h ETF-03
    ("What is the DuPont analysis?", "DuPont analysis"), ("What are factor ETFs?", "Factor ETF"),
])
def test_a_term_written_another_way_finds_its_entry(q, term):
    c = cards.glossary_card(q)
    assert c is not None and c["kind"] == "define" and c["text"].startswith(term)


@pytest.mark.parametrize("q", [
    'What are the "2 and 20" fees, hurdle rate and carried interest?',     # h2h PEQ-03: "2 and 20" is not in the Glossary: no half answer
    "Is there an exit load, and when does it end?",                         # h2h MFD-17: one scheme's terms
    "What is the breakdown of Reliance's revenue?",                         # "breakdown of" a company's figure: not a term
    "What are large cap or small cap funds better for?",                    # an "or" that is a choice, not two names for one thing
])
def test_no_card_for_a_question_a_definition_does_not_answer_whole(q):
    assert cards.glossary_card(q) is None


def test_bracket_removal_is_linear_on_hostile_text():
    import time
    hostile = "What is " + "(" * 20000 + "\t" * 20000
    t0 = time.monotonic()
    cards.define_term(hostile)
    cards.term_written_otherwise("(" * 20000 + " x")
    assert time.monotonic() - t0 < 1.0
    assert cards._no_brackets("factor ETFs (momentum, low volatility)  and (x) more") == "factor ETFs and more"
