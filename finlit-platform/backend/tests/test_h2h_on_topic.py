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
