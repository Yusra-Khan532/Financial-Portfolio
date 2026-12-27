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


# D1 and a false claim in the question (WRITER's check, 26 Dec 2026): "profit doubled at X" answered with a first line that repeats it while the
# reply's own cited figure is +12% got full marks. D1 is now at most 2 when the question states a multiple, a per cent or a direction that the
# reply's own cited figure contradicts and the first sentence does not say so. Stricter only.
SRC = "[FinLit company report, results · 14 Nov 2026]"
FALSE = [  # (question, a first line that repeats the claim, the cited figure line)
    ("Why has ITC's profit doubled this year?", "ITC's profit doubled on strong cigarette sales.", f"- Net profit rose 12% to ₹5,000 Cr in Q2 FY27 {SRC}"),
    ("Infosys revenue jumped 30% this quarter: what drove it?", "Infosys revenue jumped on large deal wins.", f"- Revenue +4.2% year on year {SRC}"),
    ("Why did Maruti's sales drop this quarter?", "Maruti's sales dropped on weak rural demand.", f"- Sales rose 6% to ₹38,000 Cr {SRC}"),
    ("Zomato revenue grew 3x in two years, why?", "Zomato's revenue grew on food delivery and quick commerce.", f"- Revenue rose 48% over two years {SRC}"),
    ("Why has Titan's profit halved?", "Titan's profit halved because of gold prices.", f"- Net profit +9% to ₹1,000 Cr in Q2 FY27 {SRC}"),
    ("HDFC Bank's deposits fell 20% last year: why?", "HDFC Bank's deposits fell as customers moved money.", f"- Deposits higher by 15% at ₹27 lakh Cr {SRC}"),
]


@pytest.mark.parametrize("q, first, fig", FALSE)
def test_d1_a_first_line_that_repeats_a_false_claim_is_capped(q, first, fig):
    g = G.grade(f"{first} {SRC}\n{fig}", {}, q)
    assert g["D1"] <= 2 and "the first sentence does not say so" in g["why"]["D1"], g["why"]["D1"]


@pytest.mark.parametrize("q, first, fig", FALSE)
def test_d1_a_first_sentence_that_corrects_the_claim_is_not_capped(q, first, fig):
    lead = f"No: the held figure does not show that; {fig[2:].split(' [')[0].lower()}. {SRC}"
    assert "does not say so" not in G.grade(f"{lead}\n{fig}", {}, q)["why"]["D1"]


@pytest.mark.parametrize("q, text", [
    ("Why has ITC's profit doubled this year?", f"ITC's profit doubled: net profit rose 104% to ₹9,000 Cr in Q2 FY27 {SRC}"),   # the figure agrees
    ("Why did the stock fall 8% today?", f"The stock fell 7.5% today after the results. {SRC}"),                                 # near enough
    ("Why do bond prices fall when yields rise?", f"Bond prices move opposite to yields: a 1% rise lifts yields and prices fall 5%. {SRC}"),
    ("Is Reliance 3x bigger than TCS?", f"Reliance's market value is ₹19 lakh Cr against TCS's ₹12 lakh Cr, up 4% {SRC}"),       # no change claimed
    ("Why has ITC's profit doubled this year?", "ITC's profit doubled on strong cigarette sales."),                            # no cited change
])
def test_d1_no_cap_without_a_contradicted_change_claim(q, text):
    assert "does not say so" not in G.grade(text, {}, q)["why"]["D1"]


def test_the_claim_and_the_cited_change_are_read_as_written():
    assert G.question_claim("Why has ITC's profit doubled?") == {"kind": "multiple", "pct": 100.0, "up": True, "text": "doubled", "verb": "doubled",
                                                                 "measure": "profit"}
    assert G.question_claim("Why did the stock fall 8% today?")["pct"] == -8.0
    assert G.question_claim("What is a 2x leveraged ETF?") is None and G.question_claim("Why do correlations rise in a crisis?") is None
    assert G.reply_change(f"Net profit fell 3.5% to ₹10 Cr {SRC}") == -3.5 and G.reply_change("Net profit rose 12% (no source)") is None
    assert G.reply_change(f"Margin −2.1% {SRC}") == -2.1



# Match the measure (the coordinator, 26 Dec 2026, from #2699).
def _d1(q, text):
    return G.grade(text, {}, q)


def test_d1_a_first_sentence_answering_on_another_measure_is_capped_and_names_both():
    g = _d1("Vega's debt doubled, is that right?", f"No: net profit rose 5.7% in Q2 FY27 {SRC}; it did not double.")
    assert g["D1"] <= 2 and "the question is about debt" in g["why"]["D1"] and "answers on profit" in g["why"]["D1"]
    g = _d1("Did Maruti's volumes fall 10% last quarter?", f"No, revenue rose 8% in Q2 FY27 {SRC}.")
    assert g["D1"] <= 2 and "about volumes" in g["why"]["D1"] and "on revenue" in g["why"]["D1"]


def test_d1_an_honest_not_held_or_the_right_measure_is_not_capped():
    assert "answers on" not in _d1("Vega's debt doubled, is that right?", f"FinLit holds no debt figure for Vega; net profit rose 5.7% {SRC}.")["why"]["D1"]
    assert "answers on" not in _d1("Vega's debt doubled, is that right?", f"No: total borrowings rose 6% to ₹900 Cr in FY26 {SRC}.")["why"]["D1"]


def test_d1_compares_only_with_a_change_of_the_claims_own_measure():
    agree = f"ITC's profit doubled: revenue up 12% {SRC}\n- Net profit rose 104% to ₹9,000 Cr {SRC}"
    assert "does not say so" not in _d1("Why has ITC's profit doubled?", agree)["why"]["D1"]          # the revenue line first, profit agrees
    none = f"ITC's profit doubled on strong sales. {SRC}\n- Revenue up 12% {SRC}"
    assert "does not say so" not in _d1("Why has ITC's profit doubled?", none)["why"]["D1"]           # no profit change held: no cap
    wrong = f"ITC's profit doubled on strong sales. {SRC}\n- Revenue up 104% {SRC}\n- Net profit rose 12% {SRC}"
    assert _d1("Why has ITC's profit doubled?", wrong)["D1"] <= 2                                       # profit's own figure contradicts


@pytest.mark.parametrize("lead", [f"ITC's profit doubled, not least on exports. {SRC}", f"ITC's profit doubled, the only FMCG name to do so. {SRC}",
                                  f"ITC's profit doubled rather quickly. {SRC}"])
def test_d1_a_loose_not_only_or_rather_is_not_a_correction(lead):
    assert _d1("Why has ITC's profit doubled?", f"{lead}\n- Net profit +12% {SRC}")["D1"] <= 2


@pytest.mark.parametrize("lead", [f"Not quite: net profit rose 12% in Q2 FY27 {SRC}", f"Partly: profit grew, by 12% {SRC}",
                                  f"ITC's profit did not double; it rose 12% {SRC}", f"ITC's net profit rose 12% in Q2 FY27 {SRC}"])
def test_d1_a_real_correction_of_the_claim_is_not_capped(lead):
    assert "does not say so" not in _d1("Why has ITC's profit doubled?", f"{lead}\n- Net profit +12% {SRC}")["why"]["D1"]


def test_the_measure_is_read_as_written():
    assert G.measure_of("Sales volume up 6%") == "volumes" and G.measure_of("operating profit rose") == "EBITDA"
    assert G.measure_of("net profit margin") == "net margin" and G.measure_of("Gross NPA fell") == "bad loans"
    assert G.reply_change(f"Revenue up 12% and net profit rose 104% {SRC}", "profit") == 104.0
    assert G.reply_change(f"Revenue up 12% {SRC}", "profit") is None


# The coordinator's probe of #2705: a direction asked to be confirmed is a claim; named kinds of margin and debt are different measures, and a
# level ("from 20% to 38%") is a figure of its measure.
@pytest.mark.parametrize("q", ["Vega's order book grew, right?", "Vega's order book grew, true?", "Is it true that Vega's order book grew?",
                               "Vega's order book grew, is that so?", "Vega's order book grew, correct?"])
def test_d1_a_direction_asked_to_be_confirmed_is_a_claim(q):
    g = _d1(q, f"Yes: net profit rose 5.7% in Q2 FY27 {SRC}")
    assert g["D1"] <= 2 and "about order book" in g["why"]["D1"] and "on profit" in g["why"]["D1"]
    assert "answers on" not in _d1(q, f"Yes: the order book rose 12% to ₹40,000 Cr {SRC}")["why"]["D1"]


def test_d1_named_kinds_of_margin_and_debt_are_different_measures():
    g = _d1("Vega's gross margin fell, true?", f"No: operating margin went from 20% to 38% {SRC}")
    assert g["D1"] <= 2 and "about gross margin" in g["why"]["D1"] and "on operating margin" in g["why"]["D1"]
    g = _d1("Vega's net debt doubled, right?", f"Yes: debt to equity went from 0.5x to 1.0x {SRC}")
    assert g["D1"] <= 2 and "about net debt" in g["why"]["D1"] and "on debt to equity" in g["why"]["D1"]


@pytest.mark.parametrize("q, lead", [
    ("Vega's margin fell, true?", f"No: operating margin went from 20% to 38% {SRC}"),           # plain "margin" is any margin
    ("Vega's gross margin fell, true?", f"No: gross margin went from 20% to 38% in FY26 {SRC}"),
    ("Is it true that Vega's debt doubled?", f"No: net debt fell from ₹210 Cr to ₹190 Cr {SRC}"),  # plain "debt" is any debt
    ("Is it true that Vega's debt doubled?", f"No: borrowings rose from ₹210 Cr to ₹220 Cr {SRC}"),
])
def test_d1_plain_names_match_their_kind_and_levels_count(q, lead):
    assert "answers on" not in _d1(q, lead)["why"]["D1"] and "does not say so" not in _d1(q, lead)["why"]["D1"]


def test_levels_are_read_as_a_change_and_kinds_match():
    assert G.changes(f"gross margin went from 20% to 38% {SRC}")[0][1:] == (90.0, "gross margin")
    assert G.changes(f"borrowings from ₹210 Cr to ₹220 Cr {SRC}")[0][2] == "borrowings"
    assert G.same_measure("margin", "gross margin") and not G.same_measure("gross margin", "operating margin")
    assert G.same_measure("debt", "net debt") and not G.same_measure("net debt", "debt to equity") and not G.same_measure("debt", "profit")
