"""PFT-17 (h2h run 6, the coordinator's queue for B3, 23 Dec 2026): "Old or new tax regime: which is better for my salary and deductions?" needs
the formula and the steps. FinLit holds no income-tax slab table, so the card never works out a tax or names a regime as better: it gives the
Glossary's formula (taxable income = gross income − deductions), the steps that compare the two regimes for the member's own figures, what the
Glossary says the new regime does not allow (Section 80C, ELSS), and plainly that the slab rates are not held (the written answer or the Income
Tax Department's calculator works the figures). Describes; never advises."""
from __future__ import annotations

import pytest

from finlit.ask import cards, taxcards as TC

PFT_17 = "Old or new tax regime: which is better for my salary and deductions?"


@pytest.mark.parametrize("q", [PFT_17, "New vs old tax regime, which one should I choose?", "Should I pick the old regime or the new regime?",
                               "How do I compare the old and new tax regimes for my salary?", "Old regime versus new regime"])
def test_old_against_new_regime_is_asked(q):
    assert TC.asks_regime(q)


@pytest.mark.parametrize("q", ["What is the new tax regime?", "What are the new regime slab rates for FY27?", "Is ELSS allowed in the new regime?",
                               "Old or new fund: which is better?", "What is a tax deduction?", "Which regime did the RBI change?"])
def test_anything_else_is_not_this_card(q):
    assert not TC.asks_regime(q)


def test_pft_17_the_formula_and_the_steps_and_what_is_not_held():
    c = TC.regime_card(PFT_17)
    lines = c["text"].splitlines()
    assert lines[0] == "Old or new income-tax regime: how to compare the two for your own salary and deductions (FinLit Glossary and calculator steps):"
    assert lines[1] == "- Formula: Taxable income = Gross income − Deductions [FinLit Glossary: Tax deduction]"
    assert lines[2].startswith("- Step 1, old regime: your gross salary less the old regime's standard deduction and the deductions you claim")
    assert lines[3].startswith("- Step 2, new regime: your gross salary less the new regime's standard deduction; most deductions are not allowed")
    assert lines[4].startswith("- Step 3: apply each regime's own slab rates to its taxable income, take off the Section 87A rebate where the income is "
                               "within its limit, and add the health and education cess.")
    assert lines[5].startswith("- Step 4: the regime with the lower tax is the cheaper one for those figures; ")
    assert lines[2].endswith("[FinLit calculator steps]") and lines[3].endswith("[FinLit Glossary: Tax deduction]")   # each line cites what holds it
    assert lines[4].endswith("[FinLit calculator steps]") and lines[5].endswith("[FinLit calculator steps]")
    assert any("Section 80C" in l and l.endswith("[FinLit Glossary: ELSS (equity-linked savings scheme)]") for l in lines)
    # the coordinator's ruling (28 Dec 2026): the old last line ("FinLit does not hold the income-tax slab rates ...") was false; Learn B82 holds
    # the 2026-27 slabs, standard deductions and rebates, so the last line now says where they are
    assert lines[-1] == ("- The 2026-27 income-tax slab rates, standard deductions and rebate limits, with worked break-even figures by salary, are on "
                         "FinLit Learn's page \"Old or new tax regime\" (finlitventures.com/learn/economy/old-vs-new-tax-regime); this card works out "
                         "neither regime's tax for your own figures. [FinLit Learn: Old or new tax regime]")
    assert all(l.endswith("]") for l in lines[1:]) and "better" not in c["text"].lower() and "should" not in c["text"].lower()
    assert c["kind"] == "calc" and c["shared"] is True and c["pages"] == [{"to": "/glossary#tax-deduction", "label": "Glossary: Tax deduction"}]


class _Redis:
    async def get(self, k):
        return None

    async def set(self, *a, **k):
        return True


class _Store:
    redis = _Redis()


async def test_card_for_answers_pft_17_first(monkeypatch):
    monkeypatch.setenv("ASK_CARDS", "on")
    c = await cards.card_for(_Store(), object(), PFT_17, ["gold"])
    assert c is not None and c["kind"] == "calc" and c["text"].startswith("Old or new income-tax regime")
