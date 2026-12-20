"""FinLit AI plan F3 (docs/finlit-ai/NO-API.md rows 13 and 14): the Answer check grades and the correctness judge by code, used only when no grader
model can be asked (finlit/ask/graders_local.py). Every grade made by code says so (grader "code"); the judge reads the right answer's figures with
the test's own tolerances and leaves a figure-less right answer unjudged."""
from __future__ import annotations


# ------------------------------------------------------------------------------------------------ NO-API.md rows 13-14: the graders by code
def test_the_answer_checks_grade_by_code_rewards_a_direct_sourced_dated_answer():
    from finlit.ask import check, graders_local as G
    good = ("TCS's ROE was 43.37% (TTM).\n- P/E 17.99× as of 16 Dec 2026 [FinLit company report, ratios · 17 Dec 2026]\n"
            "- Net margin 17.92% (TTM) [FinLit company report, ratios · 17 Dec 2026]")
    bad = "Well, there are many things to think about here and it depends on a lot of factors. " * 12
    g, b = G.answer_grade("What is TCS's ROE?", good), G.answer_grade("What is TCS's ROE?", bad)
    assert g["grader"] == "code" and g["direct"] >= 4 and g["specific"] >= 4 and g["clear"] >= 4
    assert b["direct"] <= 2 and b["clear"] <= 3
    assert check.total(80.0, g) > check.total(80.0, b)
    assert G.answer_grade("q", "") is None


def test_the_bank_grade_by_code_keeps_the_code_checks_as_its_rules():
    from finlit.ask import bankcheck, graders_local as G
    g = G.bank_grade({"question": "What is the repo rate?"}, "The RBI repo rate is 6.00% (in force from 5 Dec 2026) [RBI · 18 Dec 2026]", 100.0)
    assert g["rules"] == 5 and g["grader"] == "code" and g["model"] is None and bankcheck.total(100.0, g) >= 90
    assert G.bank_grade({"question": "q"}, "text", 0.0)["rules"] == 1
