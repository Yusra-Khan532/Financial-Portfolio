"""A hand-read of the local finlit-own run (22 Dec 2026, 20 sampled answers) agreed with the grader on 3 of 20: off-topic Learn excerpts were
graded partial or pass (their sources, dates and short points score well), and "holds nothing on X" / "does not keep" replies were graded as
answers. Now an answer none of whose lines is on the question's subject and topic is a fail, and those honest not-held replies are gaps."""
from finlit.ask import irischeck, ladder
from finlit.ask import graders_local as G

INTRO = ladder.DATA_INTRO_NO_MODEL
OFF = (INTRO + "\n\nFrom FinLit Learn:\n- No. Amul's products come from cooperative milk unions and their federation, which are not listed. (FinLit Learn: "
       "Dairy Products › Questions people ask · 22 Dec 2026)\n- 11 listed companies worth ₹ 4,87,415 Cr make up the sub-industry on 18 Dec 2026 ; "
       "ICICI Prudential AMC is 29.2 % of the value. (FinLit Learn: Asset Management Company · 22 Dec 2026)")
ON = (INTRO + "\n\nFrom FinLit Learn:\n- Power demand rose 21.9% in October and 11% in November 2026, and the listed power companies grew net profit "
      "35.8% in Jul–Sep 2026. (FinLit Learn: Power › Market size and demand · 22 Dec 2026)")
UNHELD = INTRO + "\n\n" + ladder.UNHELD.format(what="beta") + "\n\n**Reliance Industries Ltd** (RELIANCE)\n- Price: ₹1,184 (2026-09-29)"
NODATA = ("FinLit does not keep analysts' estimates: no count of the analysts or brokers who cover a company. [FinLit: what FinLit keeps]\n"
          "What FinLit has instead:\n- The company's own guidance from its earnings calls.")
OK = {"own": {"ok": True}}


def test_an_answer_with_no_line_on_the_question_is_a_fail_whatever_its_score():
    q = "How do listed managers like Blackstone and KKR make money, and how are they valued?"
    assert G.on_topic(q, OFF) < G.ON_TOPIC
    assert irischeck.verdict(80, OK, True, OFF, q) == "fail"


def test_an_answer_with_a_line_on_the_question_keeps_its_verdict():
    q = "How does the power demand trend in India look this year, and which listed power companies benefit?"
    assert G.on_topic(q, ON) >= G.ON_TOPIC
    assert irischeck.verdict(67.5, OK, True, ON, q) == "partial" and irischeck.verdict(90, OK, True, ON, q) == "pass"


def test_holds_nothing_and_does_not_keep_are_honest_gaps():
    assert G.honest_gap(UNHELD) and G.honest_gap(NODATA)
    assert irischeck.verdict(80, OK, True, UNHELD, "What is the beta of a portfolio against the Nifty 50?") == irischeck.GAP
    assert irischeck.verdict(70, OK, True, NODATA, "How has the consensus estimate changed over the last 90 days?") == irischeck.GAP
    assert not G.honest_gap(ON) and not G.honest_gap(OFF)


def test_without_the_question_the_verdict_is_as_before():
    assert irischeck.verdict(80, OK, True, OFF) == "pass"


def test_a_label_sentence_is_read_with_the_sentence_it_heads():
    # M6-07, under-called before (hand-read partial): "Income." alone named nothing; with its sentence it is on the question
    q = "How did the banking industry's combined net interest income and profit grow in the latest quarter, year on year?"
    a = (INTRO + "\n- Profit. The 24 largest banks with results earned ₹1,22,534 Cr of net profit attributable to shareholders in Jul–Sep 2026, "
         "up 22.0% on Jul–Sep 2025.")          # the real M6-07 line; "Profit." alone names one asked word, with its sentence two (profit, net)
    assert G.on_topic(q, a) >= G.ON_TOPIC


def test_a_short_name_matches_its_long_form():
    # CBK-17, under-called before: the question says "Fed", the answer "Federal Reserve"
    q = "How does a Fed rate cut affect the rupee and Indian stocks?"
    a = INTRO + "\n- The US Federal Reserve rate cut lowers the pull on money leaving India, so the rupee and stocks can firm, 2026."
    assert G.on_topic(q, a) >= G.ON_TOPIC


def test_the_page_company_counts_as_the_subject_of_the_company():
    q = "Is the company's growth coming from volume, price or acquisitions?"
    a = "Hindustan Unilever's growth came from volume and price: volumes rose 7% and price and mix added 8% in Jul–Sep 2026."
    from finlit.ask import ontopic
    assert ontopic.on_topic(q, a, named="Hindustan Unilever") >= G.ON_TOPIC
    assert ontopic.on_topic("What is TCS's revenue growth?", a, named="Hindustan Unilever") < G.ON_TOPIC     # another company asked: off topic


def test_a_learn_piece_names_its_subject_in_its_citation():
    # CBK-03 (hand-read partial, under-called): the RBI's next meeting date, with "RBI" only in the piece's citation
    q = "When is the next RBI MPC, FOMC and ECB meeting?"
    a = (INTRO + "\n- Next: the minutes on 18 Dec 2026 and the next meeting on 3–5 Feb 2027, two days after the Union Budget. (FinLit Learn: "
         "RBI monetary policy › What comes next · 22 Dec 2026)")
    assert G.on_topic(q, a) >= G.ON_TOPIC
    other = INTRO + "\n- The next meeting is on 3–5 Feb 2027. (FinLit Learn: Dairy Products › Questions people ask · 22 Dec 2026)"
    assert G.on_topic(q, other) < G.ON_TOPIC                        # another doc's piece: the subject is not named


def test_a_line_ending_in_its_source_is_read_and_a_regulator_need_not_be_named():
    # OWN-AI's measure (22 Dec 2026): MFD-03 answered by lines that end "Source: SEBI circular" and name the categories, not the regulator
    q = "What are SEBI's fund categories: large cap, flexi cap, mid cap and so on?"
    a = (INTRO + "\n- Large Cap funds keep at least 80% in the 100 largest companies; Mid Cap and Flexi Cap funds have their own bands. "
         "Source: SEBI circular, 26 Feb 2026.")
    assert G.on_topic(q, a) >= G.ON_TOPIC
    q2 = "How much has the Nifty returned this year, and over 3, 5 and 10 years?"           # MKT-02: a figure line ending in its sources
    a2 = INTRO + "\n- The Nifty 50 returned 13.48% in November and 10.36% a year over three years. Sources: NSE index factsheet, 30 Nov 2026."
    assert G.on_topic(q2, a2) >= G.ON_TOPIC


def test_a_regulator_is_still_needed_when_little_of_the_topic_is_there():
    q = "What did SEBI change at its latest board meeting?"
    a = INTRO + "\n- No general change at the October 2026 meeting of the GST Council. (FinLit Learn: GST rates and the GST Council · 22 Dec 2026)"
    assert G.on_topic(q, a) < G.ON_TOPIC                       # h2h NEW-10's off-topic piece


def test_one_shared_word_is_not_enough_when_the_question_names_no_subject():
    # OWN-AI's launch proof (22 Dec 2026): "Who won the football world cup in 1966?" scored exactly ON_TOPIC on Learn lines sharing only "world"
    q = "Who won the football world cup in 1966?"
    a = (INTRO + "\n- Healthcare, Growth drivers: 3. Contract manufacturing for the world grew 12% in 2026.\n"
         "- Sugar, Growth drivers: The world sugar trade fell in 2026.")
    assert G.on_topic(q, a) < G.ON_TOPIC


def test_two_shared_words_still_count_for_a_partial_answer():
    # h2h M6-20 (hand-read partial) must stay shown: two of the asked words on a line, no named subject
    q = "Which industries had the largest foreign institutional selling and domestic institutional buying in the last quarter?"
    a = (INTRO + "\n- Weighted by value, foreign institutions owned 14.3% at 30 Sep 2026, 1.68 points less than a year earlier, and domestic "
         "institutions 20.3%, 1.85 points more. (FinLit Learn: Fast Moving Consumer Goods · 22 Dec 2026)")
    assert G.on_topic(q, a) >= G.ON_TOPIC
