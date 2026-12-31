"""The coordinator (30 Dec 2026), after #2933, with the explained answers on (ladder.branch_rules):
(1) a meaning leads only when the meaning is asked: "is interest from a savings account taxed" opens with the honest line and the meaning
follows, saying whose it is; (2) a row that doesn't carry the asked thing ("monsoon") never leads over one that does: a word of the question
that the words layer's row leaves unsaid, held by few rows' questions and carried by another ranked row, refuses the row."""
import pytest

from finlit.ask import answergeneral, askedas, ladder


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)


SAVINGS = [{"term": "Savings account", "text": "A bank deposit account for individuals that pays interest."}]


@pytest.mark.parametrize("q, unasked", [("is interest from a savings account taxed", True), ("What is a savings account?", False),
                                        ("How does a savings account work?", False), ("what does a savings account tell you", False)])
def test_1_a_meaning_not_asked_never_leads(on, q, unasked):
    assert answergeneral._meaning_unasked(q, SAVINGS) is unasked


def test_1_off_and_two_meanings_as_before(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    assert not answergeneral._meaning_unasked("is interest from a savings account taxed", SAVINGS)
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    assert not answergeneral._meaning_unasked("is interest from a savings account taxed", SAVINGS * 2)


def test_2_a_row_without_the_asked_thing_never_leads_over_one_with_it(monkeypatch):
    top = (0.72, "B64", "What does a sector's business depend on?", "What does a sector's business depend on most?")
    other = (0.48, "B64", "How does the monsoon affect the market?", "Which sectors benefit from a good monsoon?")
    monkeypatch.setattr(askedas, "_row_said", lambda page, row: askedas.stems("sector business depend most"))
    monkeypatch.setattr(askedas, "_rows_naming", lambda: {"monsoon": 3, "good": 15})
    assert askedas._carried_elsewhere("which sector depends most on the monsoon", top, [top, other])
    assert not askedas._carried_elsewhere("which sector depends most on the monsoon", top, [top])          # no other row carries it
    assert not askedas._carried_elsewhere("which sector depends most on good days", top, [top, other])      # "good": many rows say it


def test_2_the_real_index():
    assert askedas.find("which sector depends most on the monsoon") is None
    assert askedas._rows_naming().get("monsoon", 0) <= askedas.RARE_ROWS < askedas._rows_naming().get("fund", 0)
