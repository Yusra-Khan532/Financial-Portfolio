"""22 Dec 2026 (the owner's check, B3 as grader owner): an UltraTech answer gave 210.1 + 46.1 mtpa and did not reconcile them with
management's 240 mt. Parts that an answer adds ("A + B") which do not match another total it states in the same unit, with no word on why, are
caught by the answer check's code checks now (ask/reconcile.py), for every set, with or without a grader model."""
from __future__ import annotations

import pytest

from finlit.ask import bankcheck, reconcile

ULTRATECH = ("UltraTech's grey cement capacity is 210.1 + 46.1 mtpa (India and overseas) [Investor presentation · Oct 2026].\n"
             "- Management states a capacity of 240 mt [Call transcript · Oct 2026].")


@pytest.mark.parametrize("text", [ULTRATECH,
                                  "Capacity: 210.1 mtpa + 46.1 mtpa = 256.2 mtpa. Management states 240 mtpa.",
                                  "Revenue: ₹8,000 crore + ₹2,500 crore from the two segments; total revenue ₹11,800 crore."])
def test_parts_that_do_not_match_a_stated_total_are_caught(text):
    got = reconcile.unreconciled(text)
    assert got and "do not match" in got[0]


@pytest.mark.parametrize("text", [
    "Capacity: 210.1 + 46.1 = 256.2 mtpa.",                                                     # no other total
    "Capacity is 210.1 + 46.1 mtpa; that is 16.2 mtpa more than the 240 mt management states, because it includes the plants under acquisition.",
    "Revenue: ₹8,000 crore + ₹2,500 crore = ₹10,500 crore total.",                              # parts match the total
    "Capacity is 210.1 + 46.1 mtpa. Net profit was ₹2,400 crore.",                              # a different unit
    "Margins rose 2.1% + 0.4% points.", ""])
def test_matching_explained_or_unrelated_figures_are_not_caught(text):
    assert reconcile.unreconciled(text) == []


def test_the_bank_checks_mark_it_down_and_say_why():
    row = {"intent": "FACT", "freshness": "S", "refusal": None, "question": "What is UltraTech's capacity?"}
    good_text = ULTRATECH.replace("Management states a capacity of 240 mt", "Management states a capacity of 256.2 mt")
    bad, good = bankcheck.fixed(ULTRATECH, None, row), bankcheck.fixed(good_text, None, row)
    assert bad["score"] == good["score"] - 15
    assert any(n.startswith("figures that do not add up") and "240" in n for n in bad["notes"])


def test_the_fixed_set_checks_mark_it_down_too():
    from finlit.ask.check import fixed_score
    good_text = ULTRATECH.replace("240 mt", "256.2 mt")
    bad = fixed_score(ULTRATECH, None, "q", None, None, [], [])
    good = fixed_score(good_text, None, "q", None, None, [], [])
    assert bad["score"] == good["score"] - 15 and any("do not add up" in n for n in bad["notes"])
