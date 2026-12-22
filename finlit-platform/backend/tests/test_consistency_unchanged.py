"""22 Dec 2026 (the owner's check, B3 as grader owner): a TCS answer said "The FY27 interim of ₹12 is unchanged from FY26's ₹11 interims".
"Unchanged" (flat, the same, steady) with two different figures of the same kind in the same clause is a contradiction the answer check's code
checks catch now (ask/consistency.py), for every set, with or without a grader model."""
from __future__ import annotations

import pytest

from finlit.ask import bankcheck, consistency


@pytest.mark.parametrize("text", ["The FY27 interim of ₹12 is unchanged from FY26's ₹11 interims.",
                                  "Margins stayed flat at 24.1% from 22.0% a year earlier.",
                                  "The dividend was the same as last year: ₹28 per share, after ₹24 in FY25."])
def test_unchanged_with_two_different_figures_is_caught(text):
    assert consistency.unchanged_mismatch(text)


@pytest.mark.parametrize("text", ["The interim dividend was unchanged at ₹11 in FY26 and FY27 (₹11 each).",
                                  "Margins were flat at 24.1% (24.0% a year ago).",                     # a rounding, not a change
                                  "The repo rate was unchanged at 6.5%, while CPI inflation rose to 5.2%.",  # two subjects
                                  "Revenue rose 8.9% to ₹12,075 crore.", "",
                                  "Volumes flat " + " ".join(f"{10 + i}.5%" for i in range(60))])           # a table run, not one statement
def test_a_true_unchanged_or_no_unchanged_word_is_not_caught(text):
    assert consistency.unchanged_mismatch(text) == []


def test_the_bank_checks_mark_it_down_and_say_why():
    row = {"intent": "FACT", "freshness": "S", "refusal": None, "question": "What is TCS's interim dividend?"}
    bad = bankcheck.fixed("The FY27 interim of ₹12 is unchanged from FY26's ₹11 interims [FinLit company report · FY27].", None, row)
    good = bankcheck.fixed("The FY27 interim of ₹12 is up from FY26's ₹11 interims [FinLit company report · FY27].", None, row)
    assert bad["score"] == good["score"] - 20
    assert any(n.startswith("says unchanged with different figures") and "₹12" in n and "₹11" in n for n in bad["notes"])


def test_the_fixed_set_checks_mark_it_down_too():
    from finlit.ask.check import fixed_score
    bad = fixed_score("- The FY27 interim of ₹12 is unchanged from FY26's ₹11 [FinLit company report · FY27].", None, "q", None, None, [], [])
    good = fixed_score("- The FY27 interim of ₹12 is up from FY26's ₹11 [FinLit company report · FY27].", None, "q", None, None, [], [])
    assert bad["score"] == good["score"] - 20 and any("unchanged" in n for n in bad["notes"])
