"""#2606 (the coordinator, 26 Dec 2026): the Target price definition card's own source label, "[FinLit Glossary: Target price]", tripped the
explains check's advice test ("a context point reads like advice") once the card was shaped. answershape.problems now judges a text whose
lead opens that entry's own definition card with the term's name taken out, as service.reads_like_advice does for the card itself, and
nothing else: a price figure or a listed company beside the name is still advice, and so is any other card naming a target price."""
import pytest

from finlit.ask import answershape as A
from finlit.ask import companies

ROWS = [["INFY", "Infosys Ltd"], ["RELIANCE", "Reliance Industries Ltd"], ["TCS", "Tata Consultancy Services Ltd"]]
TAG = "[FinLit Glossary: Target price]"
LEAD = f"Target price: An analyst's opinion of where a share's price may be at a future date. It is an opinion, not a fact, and FinLit gives none. {TAG}"
MEANING = "It rests on one analyst's own forecasts and assumptions; another analyst reaches a different figure."
FOLLOW = ["What is a P/E ratio?", "What is earnings per share?"]


def card(*context: str, lead: str = LEAD) -> str:
    return "\n".join([lead, "", "1. What it means", f"- {MEANING}", "", "2. Context", *[f"- {c}" for c in context]])


@pytest.fixture(autouse=True)
def names(monkeypatch):
    n, s = companies.index_from(ROWS)
    monkeypatch.setitem(companies._cache, "names", n)
    monkeypatch.setitem(companies._cache, "symbols", s)


def test_the_entrys_own_definition_card_explains_without_passing_the_term():
    text = card(f"Formula: Typical method: Estimate = Projected earnings per share × Assumed P/E multiple {TAG}")
    assert A.define_only_term(LEAD) == "Target price"
    assert A.problems(text, FOLLOW, "") == []


@pytest.mark.parametrize("ctx", [
    f"Target price: ₹2,000 {TAG}",                                               # a figure beside the name
    f"The target price of Infosys is ₹2,000. {TAG}",                              # a listed company's target
    f"Target price: 2,000 (Reliance) {TAG}",
])
def test_a_figure_or_a_company_beside_the_name_is_still_advice(ctx):
    assert "a context point reads like advice" in A.problems(card(ctx), FOLLOW, "")


@pytest.mark.parametrize("lead", [
    "P/E ratio: The share price divided by earnings per share. [FinLit Glossary: P/E ratio]",           # another entry's card
    "Target price: An analyst's opinion of a future price. [NSE, 11 Dec 2026]",                         # not the Glossary's card
    "Target price: An analyst's opinion of a future price. [FinLit Glossary: Price target band]",       # a different label
])
def test_only_the_entrys_own_card_is_judged_with_the_name_taken_out(lead):
    text = card(f"Formula: Estimate = Projected earnings per share × Assumed P/E multiple {TAG}", lead=lead)
    assert A.define_only_term(lead) is None
    assert "a context point reads like advice" in A.problems(text, FOLLOW, "")


def test_a_long_lead_with_no_tag_is_read_at_once():
    import time
    start = time.perf_counter()
    for lead in (" " * 5000, "Target price:" + " " * 5000, "Target price: " + "x " * 5000, "a" * 5000 + ": b"):
        assert A.define_only_term(lead) is None
    assert time.perf_counter() - start < 0.05


def test_spaces_around_the_lead_are_collapsed_before_it_is_read():
    assert A.define_only_term("  Target   price: An analyst's opinion.  [FinLit Glossary: Target price]  ") == "Target price"
