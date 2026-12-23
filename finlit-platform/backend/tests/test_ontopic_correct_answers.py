"""Correct answers the on-topic rule failed (A12b's fixtures for the coordinator, 23 Dec 2026; #873): each line below answers its question, as
written by A12b (the figures are illustrative wording, not FinLit data). Four causes: (i) the line names members of the asked group (a company of
the asked industry, a stock of the named index, a sector of "sectors") instead of the group's word; (ii) an abbreviation of the subject ("SDLs"
for state development loans); (iii) a formula that does not repeat the concept's name (DuPont); (iv) the lead was cut at the first sentence or
";" clause, so the subject and the topic in two clauses never met. The off-topic probe and OWN-AI's real answers (test_ontopic_probe.py,
test_ontopic_real.py) hold the other side: none of these fixes lets an off-topic line through."""
import pytest

from finlit.ask import irischeck, ladder
from finlit.ask.ontopic import ON_TOPIC, on_topic


def L(text, doc, section):
    """A Learn line as ladder.piece_lines serves it."""
    return "\n".join([ladder.DATA_INTRO_NO_MODEL, "", "From FinLit Learn:",
                      f"- {text} (FinLit Learn: {doc} &gt; {section} · 22 Dec 2026, finlitventures.com/learn/x)"])


P = {r["id"]: r["question"] for r in irischeck.rows()}         # the head-to-head prompts, as asked

Q_M6_10 = "Which IT services companies grew revenue fastest in the latest quarter, and which shrank?"
Q_M6_12 = "How exposed are Indian IT companies to the rupee-dollar rate, and how did the rupee move this year?"
Q_M6_18 = "Which auto component makers depend most on exports, and to which countries?"
Q_T4 = "How did FII ownership change in each Nifty IT stock between June and September 2026?"
Q_N3 = "Which sectors moved into confirmed strength on Sector Pulse in the last week, and on what date did each change?"
Q_BND_10 = "What are state development loans, and why do they yield more than G-secs?"
Q_EDU_10 = "What is the DuPont breakdown of ROE?"

MUST_PASS = [
    ("M6-10 learn", Q_M6_10, L("Persistent Systems' revenue rose 23.4% year on year in Jul–Sep 2026; Mphasis's fell 2.1%.", "IT - Software", "Latest quarter")),
    ("M6-12 plain", Q_M6_12, "Indian IT companies bill most of their revenue in dollars. The rupee fell from ₹85.6 to ₹92.35 per dollar in 2026."),
    ("M6-12 learn", Q_M6_12, L("A weaker rupee lifts IT exporters' rupee revenue: the rupee fell from ₹85.6 to ₹92.35 per dollar in 2026.", "IT - Software", "Drivers")),
    ("M6-12 plain 2", Q_M6_12, "The rupee weakened from ₹85.6 to ₹92.35 per dollar in 2026; IT companies, which bill mostly in dollars, gain when it falls."),
    ("M6-18 plain", Q_M6_18, "Sona BLW earns 72% of its revenue from exports, mostly from North America and Europe."),
    ("M6-18 learn", Q_M6_18, L("Exports are 72% of Sona BLW's revenue; its largest markets are the US and Europe.", "Auto Components", "Demand")),
    ("M6-18 learn 2", Q_M6_18, L("Sona BLW earns 72% of its revenue from exports, mostly to North America and Europe.", "Auto Components", "Demand")),
    ("T4 Infosys", Q_T4, "Infosys: FII holding fell from 33.2% to 31.9% between Jun and Sep 2026."),
    ("T4 TCS", Q_T4, "TCS's FII holding fell from 12.4% in Jun 2026 to 11.9% in Sep 2026."),
    ("N3", Q_N3, "Capital Goods moved into confirmed strength on 18 Dec 2026, and Realty on 19 Dec 2026."),
    ("BND-10", Q_BND_10, "SDLs are bonds that state governments issue; they yield 20–40 bps more than central G-secs of the same maturity because they trade less."),
    ("EDU-10 formula", Q_EDU_10, "ROE = net profit margin × asset turnover × equity multiplier, so a high ROE can come from margins, efficiency or borrowing."),
]

ALREADY_PASS = [
    ("M6-10 plain", Q_M6_10, "Persistent Systems' revenue rose 23.4% in Jul–Sep 2026, the fastest; Mphasis's fell 2.1%."),
    ("M6-13", P["M6-13"], "Sun Pharma earned 31% of FY26 revenue from US generics, against 35% in FY24."),
    ("M6-27", P["M6-27"], "Cement's GST rate is 18% from 22 Sep 2025, against 28% before."),
    ("M6-30", P["M6-30"], "Grasim makes viscose fibre, Vardhman Textiles spins yarn, Arvind weaves fabric and Page Industries makes garments."),
    ("EDU-10 named", Q_EDU_10, "The DuPont breakdown splits ROE into three parts: net profit margin, asset turnover and equity multiplier."),
    ("TRD-03", P["TRD-03"], "Tata Motors and Hindalco crossed above their 200-day moving average on 22 Dec 2026."),
    ("COM-31", P["COM-31"], "FIIs cut their holding in Infosys from 33.2% to 31.9% in Jul–Sep 2026, while mutual funds raised theirs from 20.1% to 21.4%."),
]


@pytest.mark.parametrize("label,question,answer", MUST_PASS, ids=[m[0] for m in MUST_PASS])
def test_a_correct_answer_is_on_topic(label, question, answer):
    assert on_topic(question, answer) >= ON_TOPIC, label


@pytest.mark.parametrize("label,question,answer", ALREADY_PASS, ids=[m[0] for m in ALREADY_PASS])
def test_answers_that_passed_still_pass(label, question, answer):
    assert on_topic(question, answer) >= ON_TOPIC, label


def test_a_company_counts_as_the_group_only_when_it_belongs_to_it():
    # Sona BLW is an auto component maker, not an IT company; Persistent is an IT company, not a cement maker
    assert on_topic(Q_M6_10, "Sona BLW's revenue rose 23.4% year on year in Jul–Sep 2026; Mphasis's fell 2.1%.") >= ON_TOPIC   # Mphasis belongs
    assert on_topic(Q_M6_10, "Sona BLW's revenue rose 23.4% year on year in Jul–Sep 2026.") < ON_TOPIC
    assert on_topic("Which cement makers grew volumes fastest?", "Persistent Systems' revenue rose 23.4% year on year in Jul–Sep 2026.") < ON_TOPIC
    assert on_topic(Q_T4, "Sun Pharma's FII holding fell from 12.4% in Jun 2026 to 11.9% in Sep 2026.") < ON_TOPIC


def test_the_prompts_are_the_head_to_head_set_as_written():
    assert (Q_M6_10, Q_M6_12, Q_M6_18, Q_T4, Q_N3, Q_BND_10, Q_EDU_10) == tuple(P[i] for i in ("M6-10", "M6-12", "M6-18", "T4", "N3", "BND-10", "EDU-10"))


def test_an_industry_word_in_a_company_name_never_stands_for_the_group():
    # a steel company's name begins "Steel ...": "steel" in a line about steel use is not that company
    assert on_topic("What are the key risks for India's steel industry, and which companies are most exposed to each?",
                    "Indian users took 99.4 Mt of finished steel in Apr–Oct 2026, 7.5% more than a year earlier.") < ON_TOPIC
    # and a company's name in lower case is a word ("persistent"), never the company
    from finlit.ask import ontopic_groups as G
    (_, names, syms), = [g for g in G.asked_groups(Q_M6_10) if "service" in g[0]]
    assert G.names_member("Persistent Systems' revenue rose 23.4%.", names, syms)
    assert not G.names_member("Demand stayed persistent through the quarter.", names, syms)


def test_the_next_clause_is_read_only_when_the_two_name_the_whole_subject_and_never_a_table():
    q = "How can I buy government bonds through RBI Retail Direct?"
    assert on_topic(q, "The cost of borrowing in India runs from overnight money at 5.69% to 10-year government bonds at 7.34%. "
                       "The RBI's weekly statistical supplement gives policy rates.") < ON_TOPIC        # "RBI" alone is not RBI Retail Direct
    assert on_topic(Q_BND_10, "The 10-year government bond yielded 7.34% on 4 Dec 2026. "
                              "10-year G-sec 7.34% 4 Dec · FBIL Repo rate 6.00% From 4 Dec") < ON_TOPIC     # a flattened table is never read


def test_an_abbreviation_or_a_formula_alone_lets_no_off_topic_question_through():
    assert on_topic("How do I renew my passport?", "SDLs are bonds that state governments issue; they yield more than G-secs.") < ON_TOPIC
    assert on_topic("What is the history of chess?", "ROE = net profit margin × asset turnover × equity multiplier.") < ON_TOPIC


def test_an_all_capitals_industry_name_is_no_pronoun():
    # "IT - Software, the latest quarter in numbers: ..." names the IT industry; "It rose 12%" points at something never named (dry run 2, M6-10)
    line = "IT - Software, the latest quarter in numbers: Revenue of the 23 largest reporters rose 12.8% to ₹2,45,403 Cr in Jul–Sep 2026."
    assert on_topic(Q_M6_10, L(line, "IT - Software", "The latest quarter in numbers")) >= ON_TOPIC
    assert on_topic(Q_M6_10, "It rose 12.8% to ₹2,45,403 Cr in Jul–Sep 2026.") < ON_TOPIC


def test_a_period_and_an_exchange_are_no_subject_a_line_must_name():
    from finlit.ask.ontopic import subject_of
    q5 = P["Q5"]                                        # "... adjusted for the October 2024 1:1 bonus issue?"
    assert "october" not in subject_of(q5) and "reliance" in subject_of(q5)
    assert subject_of("How did HDFC Bank do in FY26 and Q2?") == {"hdfc", "bank"}
    assert "nse" not in subject_of(P["T1"]) and "dii" not in subject_of(P["T1"])
    line = ("- RELIANCE EPS: FY21 ₹23.62, FY26 ₹32.40; compound annual growth (CAGR) of 6.5% a year over 5 years, worked as "
            "(32.4 ÷ 23.62)^(1/5) − 1 (in all 37.2%) (FinLit's financials, finlitventures.com/stocks/RELIANCE).")
    assert on_topic(q5, line) >= ON_TOPIC
    assert on_topic(q5, "- RELIANCE's October 2024 AGM was held online.") < ON_TOPIC          # a period alone never carries the answer
