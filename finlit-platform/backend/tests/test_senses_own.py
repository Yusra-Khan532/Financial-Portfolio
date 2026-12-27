"""ask/senses: an acronym with two meanings is decided by the words beside it; both or neither cued gives none (the coordinator, 27 Dec
2026: "What is LTV in a gold loan?" was given Lifetime value)."""
from __future__ import annotations

import pytest

from finlit.ask import nearest, senses


@pytest.mark.parametrize("q, want", [
    ("What is LTV in a gold loan?", "Loan-to-value"),
    ("What LTV does the RBI allow for home loans?", "Loan-to-value"),
    ("What is LTV and CAC for a D2C brand?", "Lifetime value"),
    ("What is the PCR of Nifty options today?", "Put-call ratio"),
    ("What is HDFC Bank's PCR and GNPA?", "Provision coverage ratio"),
    ("What is NII in an IPO subscription?", "NII (non-institutional investor)"),
    ("What is NII for a bank?", "Net interest income"),
    ("What is CFO to EBITDA conversion?", "Operating cash flow"),
])
def test_the_words_beside_the_acronym_decide(q, want):
    assert nearest.glossary_term(q)["term"].startswith(want)


@pytest.mark.parametrize("q", [
    "What is LTV?",                                      # neither meaning cued
    "What is the company's EV?",
    "What is LTV for customers of a gold loan NBFC?",    # both cued
    "What is EV adoption in two-wheelers?",              # the cued meaning (electric vehicle) is not in the Glossary yet
    "How does a CFO resignation affect a stock?",        # the cued meaning (chief financial officer) is not in the Glossary yet
])
def test_both_or_neither_cued_or_an_unheld_meaning_gives_none_never_the_first_in_the_index(q):
    assert nearest.glossary_term(q) is None


def test_pick_and_its_table():
    assert senses.pick("ROE", "What is ROE?") is None                    # not in the table: carry on as before
    assert senses.pick("LTV", "What is LTV?") == ("none",)
    assert senses.pick("LTV", "LTV of a gold loan") == ("term", "Loan-to-value")
    for acronym, rows in senses.SENSES.items():
        assert len(rows) == 2 and len({name for name, _ in rows}) == 2, acronym
        for name, rx in rows:
            assert not rx.search(acronym), (acronym, name)               # the acronym is never a cue for itself
    assert nearest.glossary_term("What is EV/EBITDA?")["term"].startswith("Enterprise value to EBITDA")   # a longer name is untouched


@pytest.mark.parametrize("q, want", [
    # the coordinator's review of #2779: more cues, and an alias only the table may decide
    ("What is LTV for a flat?", "Loan-to-value"),
    ("What is PCR for traders?", "Put-call ratio"),
    ("What is NII quota in a public issue?", "NII (non-institutional investor)"),
    ("What is PV of a bond?", "Discount rate and present value"),
    ("What is an ATM option?", "In the money, at the money"),
])
def test_the_second_set_of_cues_and_an_alias_only_the_table_decides(q, want):
    assert nearest.glossary_term(q)["term"].startswith(want)


def test_an_alias_the_table_holds_is_still_none_without_a_cue():
    assert nearest.glossary_term("What is an ATM?") is None
    assert nearest.glossary_term("What is the EV of ITC?") is None      # a company alone cues neither meaning
