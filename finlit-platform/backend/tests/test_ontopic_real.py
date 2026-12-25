"""The second half of the launch bar for the on-topic guard (coordinator, 22 Dec 2026): no real answer newly hidden. The fixture
(tests/fixtures/ontopic_real_answers.json, OWN-AI's of 22 Dec): 125 no-key Gold answers drilled with the guard off, FinLit's own Learn lines
only, each read by hand: 60 real answers to their question ("show") and 65 off its subject ("hide"); the texts as served, Learn pieces still HTML-escaped ("F&amp;amp;O"). Real site questions are short and
deictic ("How far has it fallen from a high?", "Who owns these companies?"), the opposite of the off-topic probe's, so the two fixtures hold
the guard between them."""
import json
from pathlib import Path

from finlit.ask import ontopic as O

ROWS = json.loads((Path(__file__).parent / "fixtures" / "ontopic_real_answers.json").read_text(encoding="utf-8"))["rows"]


def test_the_fixture_is_the_hand_read_set():
    assert len(ROWS) == 125
    assert sum(r["label"] == "show" for r in ROWS) == 60 and sum(r["label"] == "hide" for r in ROWS) == 65


def test_no_real_answer_is_hidden():
    hidden = [r["id"] for r in ROWS if r["label"] == "show" and O.on_topic(r["question"], r["answer"]) < O.ON_TOPIC]
    assert not hidden, hidden


def test_fis_03_the_coordinator_named_is_shown():
    row = next(r for r in ROWS if r["id"] == "FIS-03")
    assert O.on_topic(row["question"], row["answer"]) >= O.ON_TOPIC


def test_off_subject_answers_shown_stay_at_most_32_of_65():
    # main before #2270 showed 58 of the first 64; this rule shows 31 of them, and S0078 of the 5 added. A word test cannot hide them all
    # (an off-subject line can share the question's finance words); a change that shows more is seen here
    shown = [r["id"] for r in ROWS if r["label"] == "hide" and O.on_topic(r["question"], r["answer"]) >= O.ON_TOPIC]
    assert len(shown) <= 32, shown


def test_an_amount_and_its_unit_are_not_table_cells():
    # "DIIs sold ₹61,084.83 Cr" was read as two table cells, so the FII/DII flows line was skipped and S0213 hidden
    lead = "FIIs bought a net ₹1,35,911.86 Cr in November 2026 while DIIs sold ₹61,084.83 Cr"
    assert len(O._TABLE_RUN.findall(lead)) < 2
    assert len(O._TABLE_RUN.findall("Revenue 4,210 Profit 312 Margin 7.4% Debt")) >= 2


def test_a_one_word_question_with_no_word_of_finance_is_never_answered_by_a_line():
    assert O.on_topic("How many states are there in India?", "x\n- Public bodies set up by states to plan cities and regions.") < O.ON_TOPIC
    assert O.on_topic("What is inflation?", "x\n- Inflation was 4.2% in November 2026 [MoSPI].") >= O.ON_TOPIC


def test_a_measure_asked_must_be_in_the_line():
    q = "What is the P/E of the industry?"
    assert O.on_topic(q, "x\n- The current ratio of the industry's median company is 1.4 [FinLit file].") < O.ON_TOPIC
    assert O.on_topic(q, "x\n- The industry's median P/E is 31.2 on 19 Dec 2026 [FinLit file].") >= O.ON_TOPIC


def test_an_escaped_answer_is_read_as_the_member_reads_it():
    # the Learn pieces are stored escaped: "F&amp;amp;O" never matched the question's F&O, so TRD-20 and REG-01 were hidden
    q = "What share of individual F&amp;O traders lose money, according to SEBI?"
    a = "x\n- Yes. SEBI found that 87.7% of individual F&amp;amp;O traders lost money in FY26 [SEBI study]."
    assert O.on_topic(q, a) >= O.ON_TOPIC
    assert O.direct_of(q, "SEBI found that 87.7% of individual F&amp;amp;O traders lost money in FY26.") >= O.ON_TOPIC


def test_a_page_question_is_answered_by_a_line_with_its_own_word():
    assert O.on_topic("What does this label mean?", "x\n- The label covers businesses that work differently.") >= O.ON_TOPIC
    assert O.on_topic("What does a record label do?", "x\n- The label covers businesses that work differently.") < O.ON_TOPIC
