"""The coordinator's decision (22 Dec 2026, 04:10Z): the code grader's "direct" must not be fooled the way the lead-sentence v1 fooled it. A first
line counts as direct only when it names the question's subject (the company, index, scheme or concept written with a capital) and its asked
measure or topic, and is not a source, header, table or FAQ line. A figure alone no longer makes a line direct. The fixtures are v1's real
off-topic leads (hand-read 22 Dec), each of which the old grader scored 4 of 5 for its digit."""
import pytest

from finlit.ask import graders_local as G

V1_OFF_TOPIC = [
    ("What caused past bank failures like Silicon Valley Bank, and could it happen here?",
     "Sales growth at outlets open in both periods. Domino's India reported 4.1% for Jul–Sep 2026. What is happening with KFC and Pizza Hut in India?"),
    ("What is the company's capex plan for the next three years, and how will it be funded?",
     "In 4 of the 6 plans (Gold, Platinum, Mutual Fund + ETF, Combined). From the plan table on finlitventures.com, 13 Dec 2026."),
    ("Compare Jaguar Land Rover's guidance with its actual results for each of the last four quarters.",
     "Sources: company monthly sales releases, 1 Dec 2026; Jul–Sep 2026 results on NSE . Dispatches are factory-to-dealer."),
    ("How did the banking industry's combined net interest income and profit change in the latest quarter?",
     "Its net profit rose 5.6% in Jul–Sep 2026 in FinLit data, the smallest rise among the 22 large banks whose profit grew."),
    ("How has this fund done in market falls compared with its category?",
     "Category rules are SEBI's circular of 26 Feb 2026; scheme counts are FinLit's fund data."),
    ("How often does the market fall 10% or more in a year?", "Short answers about the Alerts. Price every few minutes in market hours."),
    ("Which major economies are growing fastest this year?",
     "Contract manufacturing (Divi's, Laurus) and hospitals; hospital profits rose +14.9%. Why are healthcare stocks expensive?"),
    ("What RBI rules changed in 2026 that affect banks' lending or capital?",
     "Third, rates rose: the RBI lifted the repo rate, the rate at which it lends to banks, by 0.5 points to 6.00% on 4 Dec 2026."),
    ("What is peer-to-peer lending, and what are the RBI's rules for it?",
     "Plain definitions of the lending terms used in this report: AUM, NIM, stage 3, credit cost, capital adequacy and the RBI's rules."),
    ("What share of world reserves is held in dollars, and is it falling?",
     "Most reserves are foreign currency assets ; the RBI sells dollars from them to slow a fall in the rupee, 2026."),
    # v2's two overstatements (hand-read 22 Dec): a flattened table, and "the company" answered as one company the question never named
    ("Old or new tax regime: which is better for my salary and deductions?",
     "Nil tax up to ₹12 lakh New regime, after rebate Top slab 30% Above ₹24 lakh Standard deduction ₹75,000 Old regime ₹50,000"),
    ("Is the company's growth coming from volume, price or acquisitions?",
     "At Hindustan Unilever, from both: it said volumes rose 7% in Jul–Sep 2026 and underlying sales growth, which adds price and mix, was 15%."),
    ("How will the monsoon affect food inflation and rural demand?",
     "India relies on imports for much of its edible oil; duties were cut on 24 Sep 2026 as food inflation stayed high. Sources: CBIC notification 31/2026-Customs"),
]


@pytest.mark.parametrize("q, lead", V1_OFF_TOPIC)
def test_v1_off_topic_leads_are_not_direct(q, lead):
    assert G.answer_grade(q, lead + "\n- more")["direct"] == 1


@pytest.mark.parametrize("q, lead", [
    ("Who are TSMC's largest customers?", "Apple is TSMC's largest customer, about 25% of revenue in 2026 [FinLit Learn]"),
    ("What is the DuPont breakdown of ROE?", "The DuPont breakdown splits ROE into net margin × asset turnover × equity multiplier."),
    ("How much did foreign investors (FIIs) buy or sell this month?", "This month (1 Dec 2026 to 21 Dec 2026, 15 sessions): FIIs net sold ₹12,346 Cr"),
    ("What is the equity risk premium, and what does it say about valuations now?",
     "The equity risk premium, the extra return stocks pay over the risk-free rate, is low now, which says valuations are stretched."),
])
def test_a_lead_that_names_the_subject_and_the_topic_is_direct(q, lead):
    assert G.answer_grade(q, lead + "\n- more")["direct"] >= 4


@pytest.mark.parametrize("lead", ["From FinLit's India economy page:", "## HDFC Bank: net interest margin", "| Plan | Price | Questions |",
                                  "Q: What is HDFC Bank's net interest margin?", "What is HDFC Bank's net interest margin?",
                                  "Source: HDFC Bank results, Q2 FY27", "**HDFC Bank net interest margin**"])
def test_a_header_source_table_or_faq_line_is_never_direct(lead):
    assert G.answer_grade("What is HDFC Bank's net interest margin?", lead + "\n- NIM 3.4% in Q2 FY27")["direct"] == 1


def test_the_lead_is_the_first_sentence_or_clause_only():
    q = "What is the equity risk premium, and what does it say about valuations now?"
    half = "The equity risk premium is the extra return stocks pay over the risk-free rate; a low premium means stretched valuations."
    assert G.answer_grade(q, half + "\n- x")["direct"] == 3          # the first clause answers half the question: not fully direct


def test_a_question_about_the_page_company_is_direct_only_without_assuming_one():
    q = "What is the company's capex plan for the next three years, and how will it be funded?"
    assert G.answer_grade(q, "Larsen & Toubro plans capex of ₹20,000 Cr over three years, funded from cash.\n- x")["direct"] == 1
    assert G.answer_grade(q, "Capex of ₹20,000 Cr is planned over the next three years, funded from internal cash.\n- x")["direct"] >= 4


def test_dates_in_a_sentence_are_not_table_cells():
    q = "What is the repo rate?"
    assert G.answer_grade(q, "The RBI repo rate is 6.00% (in force from 5 Dec 2026) [RBI · 18 Dec 2026]\n- x")["direct"] == 5


def test_a_real_sentence_with_figures_is_not_a_table():
    q = "What is India's current account deficit as a share of GDP?"
    lead = "India's current account deficit was $19.2 bn, 2.0% of GDP, in Jul–Sep 2026; reserves rose $74.9 bn."
    assert G.answer_grade(q, lead + "\n- x")["direct"] >= 4


def test_the_subject_must_be_named_not_only_the_topic():
    q = "What is HDFC Bank's net interest margin?"
    assert G.answer_grade(q, "ICICI Bank's net interest margin was 4.3% in Q2 FY27.\n- x")["direct"] <= 2      # another bank's margin
    assert G.answer_grade(q, "HDFC Bank's net interest margin was 3.4% in Q2 FY27.\n- x")["direct"] == 5
