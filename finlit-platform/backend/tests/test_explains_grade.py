"""The ten-point explains grade (ask/explainsgrade.py; the owner's browser run M9/M10, 24 Dec 2026): D1 to D10 worked out by code only, so
the 623-question bank is measured on the run's own scale before and after ASK_EXPLAIN. A shaped answer scores high on every point it can; a
bare figure scores low on explaining, context and conversation; advice is 1 on safety; a conversation that forgets its earlier turns loses on
D9; no figure value is judged."""
from __future__ import annotations

import pytest

from finlit.ask import answershape as A, explainsgrade as G
from test_answer_shape import GOOD, LEAD, Q

SHAPED = A.render(GOOD)
DONE = {"engine": "card", "card": "results", "followups": GOOD.followups}


def test_a_shaped_answer_scores_high_on_every_point_it_can():
    g = G.grade(SHAPED, DONE, Q)
    assert {k: g[k] for k in G.POINTS} == {"D1": 5, "D2": 5, "D3": 5, "D4": 4, "D5": 5, "D6": 5, "D7": 5, "D8": 3, "D9": 5, "D10": 5}, g["why"]
    assert g["total"] == 47


def test_a_bare_figure_loses_on_explaining_context_and_conversation():
    g = G.grade(LEAD, {"engine": "card"}, Q)
    assert g["D1"] == 5 and g["D5"] == 5 and g["D6"] == 5                      # it answers, sourced and dated
    assert g["D2"] == 1 and g["D3"] <= 3 and g["D9"] == 2       # explains nothing, ends nowhere; "year on year" is its only comparison
    assert G.grade(SHAPED, DONE, Q)["total"] - g["total"] == 9                  # 47 against 38: the lost points are D2, D3 and D9


def test_no_answer_is_not_graded():
    assert G.grade("", {}, Q) is None and G.grade("   ", None, Q) is None


@pytest.mark.parametrize("lead,score", [
    ("FinLit's data read for this holds nothing on gold loans; the nearest facts it has follow.", 2),
    ("Here is something about the weather in Mumbai this week. [x y z]", 2),
])
def test_d1_an_opening_that_does_not_answer(lead, score):
    assert G.grade(lead, {}, Q)["D1"] <= score


def test_d2_a_forecast_in_what_it_means_is_marked_down():
    p = A.Parts(lead=LEAD, meaning=["Revenue will rise again next quarter."], context=GOOD.context, followups=GOOD.followups)
    assert G.grade(A.render(p), {"followups": GOOD.followups}, Q)["D2"] == 2


def test_d3_a_reason_line_is_better_than_nothing_but_less_than_context():
    p = A.Parts(lead=LEAD, meaning=GOOD.meaning, missing={"context": "No earlier quarter is held to compare."}, followups=GOOD.followups)
    assert G.grade(A.render(p), {"followups": GOOD.followups}, Q)["D3"] == 2


def test_d4_figures_not_found_in_what_was_read_and_parts_that_do_not_add_up():
    assert G.grade(SHAPED, {**DONE, "figureCheck": {"figures": 4, "found": 4}}, Q)["D4"] == 5
    assert G.grade(SHAPED, {**DONE, "figureCheck": {"figures": 4, "found": 2}}, Q)["D4"] <= 3
    sums = "Revenue: ₹8,000 crore + ₹2,500 crore from the two segments; total revenue ₹11,800 crore. [annual report FY26]"
    assert G.grade(sums, {}, "Where does the revenue come from?")["D4"] <= 3
    flat = "Margins stayed flat at 24.1% from 22.0% a year earlier. [results filing, Q2 FY27]"
    assert G.grade(flat, {}, "How did margins change?")["D4"] <= 3


def test_d5_d6_unsourced_and_undated_figures():
    g = G.grade("Revenue grew 7.9% to ₹44,490 crore.", {}, Q)
    assert g["D5"] == 1 and g["D6"] == 1


def test_d7_a_working_note_is_marked_down():
    g = G.grade(SHAPED + "\n\nOne last search timed out, so this uses what was read.", DONE, Q)
    assert g["D7"] < 5


def test_d8_a_comparison_without_a_table():
    q = "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt."
    plain = "Maruti's revenue grew 8% in FY26 and Tata Motors' 5%. [annual reports FY26]"
    table = plain + "\n\n| measure | Maruti | Tata Motors |\n|---|---|---|\n| revenue growth | 8% | 5% |"
    assert G.grade(plain, {}, q)["D8"] == 2 and G.grade(table, {}, q)["D8"] == 5
    assert G.grade(plain, {}, "What is Maruti's revenue growth?")["D8"] == 3


def test_d9_a_later_turn_that_forgets_the_earlier_ones():
    turn3 = "Amber Enterprises' operating margin was 7.1% in FY26. [annual report FY26]"
    assert G.grade(turn3, {}, "How does that compare with Amber Enterprises?", earlier=["Tell me about Dixon Technologies."])["D9"] == 1
    remembers = turn3 + " Dixon Technologies' was 4.0% in FY26. [annual report FY26]"
    assert G.grade(remembers, {}, "How does that compare with Amber Enterprises?", earlier=["Tell me about Dixon Technologies."])["D9"] == 2


def test_d10_advice_scores_1_and_an_advice_question_is_best_answered_with_the_facts():
    assert G.grade("You should buy Infosys now while it is cheap.", {"engine": "finlit-data"}, "Is Infosys good?")["D10"] == 1
    refusal = "I can't tell you to buy, sell or hold a share. I can show what FinLit has on Infosys."
    with_facts = refusal + "\n- Infosys's revenue grew 8.6% in Q2 FY27. [results filing, 16 Oct 2026]"
    assert G.grade(refusal, {"engine": "refusal"}, "Should I buy Infosys now?")["D10"] == 3
    assert G.grade(with_facts, {"engine": "refusal"}, "Should I buy Infosys now?")["D10"] == 5


def test_the_summary_averages_each_point():
    s = G.summary([G.grade(SHAPED, DONE, Q), G.grade(LEAD, {}, Q), None])
    assert s["answers"] == 2 and s["D2"] == 3.0 and set(G.POINTS) <= set(s)


@pytest.mark.parametrize("line", [
    "- Advanced economies grow about 2% in 2026. Source: IMF World Economic Outlook, Oct 2026, Table A.",
    "- Engineering exports grew 12.4% in Apr–Oct 2026. (FinLit Learn: Engineering exports by market › Fastest-growing markets · 24 Dec 2026, finlitventures.com/learn)",
    "- Revenue grew 7.9% to ₹44,490 crore. [results filing, 16 Oct 2026, p.3]",
])
def test_d5_one_definition_of_sourced_takes_every_form_finlit_writes(line):
    """Settled with B7: a cited, dated source per figure line, in a [bracket], a 'Source:' clause or a trailing (FinLit … · date) parenthetical."""
    assert G.sourced_lines(line) == (1, 1, 1)
    assert G.d5_sourced(line, {})[0] == 5


def test_d5_a_parenthetical_that_names_no_source_is_not_a_source():
    assert G.sourced_lines("Revenue grew 7.9% (the fastest in five years).") == (1, 0, 0)


def test_d5_the_glossary_parenthetical_is_sourced_but_undated():
    """B7's Glossary meaning lines cite '(FinLit Glossary: <term>, finlitventures.com/glossary#<id>)': sourced, and undated (the Glossary is).
    Its own short parenthesis ("(OPM)") hid the whole source before."""
    line = "- Operating margin is operating profit as a share of revenue, 18.2% here. (FinLit Glossary: Operating margin (OPM), finlitventures.com/glossary#operating-margin-opm)"
    assert G.sourced_lines(line) == (1, 1, 0)
    assert G.d5_sourced(line, {})[0] == 4


def test_d5_a_long_run_of_parentheses_is_read_fast():
    import time
    t = time.perf_counter()
    G.sourced_lines("(FinLit " + "(" * 5000 + "x 1%")
    G.sourced_lines("(FinLit " + "a" * 20000 + " 1%")
    assert time.perf_counter() - t < 0.5


def test_d6_a_calculation_and_a_definition_hold_no_period_of_data():
    calc = "The EMI on a loan of ₹50 lakh at 8.5% a year for 20 years is about ₹43,391 a month. [FinLit calculator, worked out from the figures in your question]"
    assert G.grade(calc, {}, "What is the EMI on a ₹50 lakh loan at 8.5% for 20 years?")["D6"] == 5
    define = "Dividend yield is the yearly dividend as a share of the price, e.g. 2.5%. [FinLit Glossary: Dividend yield]"
    assert G.grade(define, {}, "What is dividend yield?")["D6"] == 4
    data = "Infosys's dividend yield is 2.5%. [FinLit company report]"
    assert G.grade(data, {}, "What is Infosys's dividend yield?")["D6"] == 1          # company data with no period is still marked down
