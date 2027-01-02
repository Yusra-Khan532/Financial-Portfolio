"""The coordinator (30 Dec 2026), general rules from the 40 questions after the spent ones, with the explained answers on (ladder.branch_rules):
(1) a question on one kind of investment is never a row on another; (2) a row the meaning search is sure of, with nothing asked left over,
is served even where an economy page also speaks of it; (3) a page's working note never leads; (4) the direction asked (hurt / help, gain /
lose, rise / fall) and the lead's must agree; (5) "What is X and <more>?": X's meaning leads and the rest is named not held; (6) "what does
X tell you" asks X's meaning; (7) "its" of a thing the question names points at nothing, and a close pair of one subject is as sure as its
nearer row; (8) a word held only inside a term's name stands for that term in a difference; (9) "FinLit doesn't hold X." only for a noun
phrase X. With the switch off every rule stands aside."""
import pytest

from finlit.ask import answergeneral, askedas, cards, ladder


@pytest.fixture
def on(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: True)
    monkeypatch.setattr(answergeneral, "_branch_on", lambda: True)


@pytest.fixture
def off(monkeypatch):
    monkeypatch.setattr(ladder, "branch_rules", lambda: False)
    monkeypatch.setattr(answergeneral, "_branch_on", lambda: False)


def test_1_another_kind_of_investment_is_another_row():
    assert askedas.other_kind("can i lose more than i invest in options", "Can I lose all my money in shares?")
    assert not askedas.other_kind("can i lose all my money in stocks", "Can I lose all my money in shares?")
    assert not askedas.other_kind("can i lose more than i invest", "Can I lose all my money in shares?")
    assert askedas._left_over("can i lose more than i invest in options", "B99", "Can I lose all my money in shares?", "Can I lose all my money in shares?")
    rows = [("asked_as", "B99", "Can I lose all my money in shares?", 0.917), ("asked_as", "B92", "Can I lose money in a debt fund?", 0.818)]
    assert askedas.meaning_pick("can i lose more than i invest in options", rows, lambda a, b: False) is None


@pytest.mark.parametrize("text, note", [
    ("Statements. Constant-currency growth and deal wins are as reported by each company in its results. FinLit reports them.", True),
    ("Order inflows are as reported by each company in its results filed on NSE. FinLit reports them and makes no forecast.", True),
    ("TCS reported revenue of ₹60,000 Cr, up 5%; FinLit reports them and makes no forecast.", False),
    ("Share prices rise over the long run as company profits grow.", False),
])
def test_3_a_working_note_is_known(text, note):
    assert ladder.working_note(text) is note


def test_3_a_working_note_never_leads(on):
    lines = ["From FinLit Learn:", "- Statements. Deal wins are as reported by each company in its results. FinLit reports them. (FinLit Learn: IT "
             "› Statements · 1 Dec 2026, finlitventures.com/learn/a)", "- Prices follow profits. (FinLit Learn: B › C · 1 Dec 2026, finlitventures.com/learn/b)"]
    got = ladder.no_note_lead(lines, "what makes stocks go up")
    assert got[1].startswith("- Prices follow profits") and len(got) == 3
    assert ladder.no_note_lead(lines[:2], "what makes stocks go up") == []


def test_3_off_the_note_stays(off):
    lines = ["From FinLit Learn:", "- Statements. Deal wins are as reported by each company in its results. FinLit reports them. (FinLit Learn: IT "
             "› Statements · 1 Dec 2026, finlitventures.com/learn/a)"]
    assert ladder.no_note_lead(lines, "what makes stocks go up") == lines


HURT = "why does a weak rupee hurt some companies"
HELPS = "- **What does a weak rupee do to IT companies?** A weak rupee usually helps IT companies. (FinLit Learn: x › y · 1 Dec 2026, finlitventures.com/learn/a)"
HURTS = "- A weak rupee hurts importers such as oil companies. (FinLit Learn: z · 1 Dec 2026, finlitventures.com/learn/c)"


def test_4_the_opposite_direction_never_leads(on):
    assert ladder.direction_agrees(["From FinLit Learn:", HELPS, HURTS], HURT) == ["From FinLit Learn:", HURTS]
    assert ladder.direction_agrees(["From FinLit Learn:", HELPS], HURT) == []
    assert ladder.direction_agrees(["From FinLit Learn:", HELPS], "what does a weak rupee do to it companies") == ["From FinLit Learn:", HELPS]
    assert ladder.direction_agrees(["From FinLit Learn:", HURTS, HELPS], HURT) == ["From FinLit Learn:", HURTS, HELPS]
    assert ladder._asked_direction("why do share prices fall", "Prices rose last year.") is False
    assert ladder._asked_direction("why do share prices fall", "Prices rose, then fell.") is None


def test_4_off_nothing_changes(off):
    assert ladder.direction_agrees(["From FinLit Learn:", HELPS], HURT) == ["From FinLit Learn:", HELPS]


def test_4_a_row_whose_answer_says_the_other_direction_is_not_taken(on):
    assert askedas.asked_as(HURT) == HURT
    helps = "how does a weak rupee help it companies"
    assert askedas.asked_as(helps) != helps                       # the direction it says, asked: a row is taken


def test_5_the_first_part_is_the_meaning_and_the_rest_is_named(on):
    assert ladder.meaning_first("what is a t bill and who can buy it") == ("What is a t bill?", "who can buy it")
    assert ladder.meaning_first("what is a recession and how does it affect stocks") == ("What is a recession?", "how does it affect stocks")
    assert ladder.meaning_first("What is the CRR and why does the RBI use it?") is None          # second_part answers a why
    assert ladder.meaning_first("what is the difference between futures and options") is None
    assert ladder.meaning_first("What is inflation targeting, and what is the RBI's target band?") is None   # another thing asked
    assert ladder.meaning_first("What is an ESOP pool, and how big should it be?") is None                    # a judgement
    from finlit.ask import answerconcept
    doc = answerconcept.about("what is a t bill and who can buy it")
    kinds = [b.get("kind") for b in doc["blocks"]]
    assert kinds[0] == "verdict" and "Treasury bill" in doc["blocks"][0]["text"]
    assert kinds[1] == "scope" and doc["blocks"][1]["text"].startswith("FinLit doesn't hold an answer")


def test_5_off_no_split(off):
    assert ladder.meaning_first("what is a t bill and who can buy it") is None


@pytest.mark.parametrize("q, asked", [("what does ebitda tell you", True), ("what does the p/e ratio tell me", True),
                                      ("what does it mean when a company pledges its shares", True), ("what is its debt", False),
                                      ("what does this company show", False)])
def test_6_and_7_meaning_asked(q, asked):
    assert askedas._meaning_asked(q) is asked


def test_7_a_close_pair_of_one_subject_is_as_sure_as_its_nearer_row():
    rows = [("glossary", "promoter-holding-and-promoter-pledge", "What is Promoter holding and promoter pledge?", 0.885),
            ("asked_as", "B93", "What is a promoter pledge, and is there a limit?", 0.8556)]
    got = askedas.meaning_why("what does it mean when a company pledges its shares", rows, lambda a, b: False)
    assert got[0] == ("B93", "What is a promoter pledge, and is there a limit?") and got[1].endswith("one subject")


def test_8_a_word_held_inside_a_term_s_name_stands_for_it(on):
    assert cards.inside_term("futures")["term"] == "Futures contract"      # not Futures price, defined through the contract
    pair = cards.two_terms("what is the difference between futures and options")
    assert (pair[0]["term"], pair[1]["term"]) == ("Futures contract", "Option (call and put)")
    assert cards.inside_term("zzzz") is None


def test_8_off_as_before(off):
    assert cards.inside_term("futures") is None
    assert cards.two_terms("what is the difference between futures and options") is None


@pytest.mark.parametrize("phrase", ["which is better for tax ELSS or PPF", "better for tax ELSS or PPF", "is it safe"])
def test_9_no_noun_phrase_reads_the_plain_line(on, phrase):
    assert answergeneral._tidy_not_held(f"FinLit doesn't hold {phrase}.") == "FinLit doesn't hold an answer to this question."


def test_9_a_noun_phrase_keeps_its_capitals(on):
    assert answergeneral._tidy_not_held("FinLit doesn't hold the P/E of ELSS funds.") == "FinLit doesn't hold the P/E of ELSS funds."


def test_9_off_as_before(off):
    assert answergeneral._tidy_not_held("FinLit doesn't hold better for tax ELSS or PPF.") == "FinLit doesn't hold better for tax ELSS or PPF."


def test_rows_told_apart_by_what_is_asked_of_the_same_thing():
    """The coordinator (30 Dec 2026): two rows whose wordings say the same words (skip / never pay / refuse a dividend) are told apart by
    the word each asks by (why / can)."""
    assert askedas._asks_by("why do companies skip dividends") == "why"
    assert askedas._asks_by("Can a company skip a dividend?") == "can"
    assert askedas._asks_by("Does a company pay?") == askedas._asks_by("do companies pay") == "do"
    assert askedas._asks_by("dividends skipped") == ""


def test_a_listed_wording_stands_over_the_economy_page_its_and_the_advice_guard(on, monkeypatch):
    """The asked-as file's own wording under a row is served (BHB-028, BHB-031, BCO-042); "Should I buy X?" is listed under none."""
    monkeypatch.setattr(askedas, "find", lambda q: ("B1", "Is it better to repay a loan or invest the money?"))
    monkeypatch.setattr(askedas, "_listed", lambda q, got: q == "Should I pay off my loan or invest?")
    monkeypatch.setattr(ladder, "_faq_rows", lambda pred: [("t", "p", "d", "Is it better to repay a loan or invest the money?", "It depends.")])
    assert askedas.asked_as("Should I pay off my loan or invest?") == "Is it better to repay a loan or invest the money?"
    assert askedas.asked_as("Should I buy Reliance?") == "Should I buy Reliance?"


def test_the_new_patterns_are_linear_on_long_runs_of_tabs_and_spaces(on):
    """CodeQL (30 Dec 2026): each new pattern reads words joined by single spaces or is bounded, so a long run of tabs costs no time."""
    import time
    runs = ["\t" * 20000, " \t" * 10000, "\t" * 20000 + "x", "a." + "\t" * 20000 + "B", "how" + "\t" * 20000 + "many"]
    calls = [lambda u: askedas._why_it_matters(u), lambda u: askedas._HOW_COUNT.match(" ".join(u.split())),
             lambda u: ladder.working_note(u), lambda u: askedas._meaning_asked("what does " + u + " tell you"),
             lambda u: cards.inside_term("the" + u + "futures"), lambda u: askedas._same_subject(
                 ("glossary", "x", "What is" + u + "(x)?", 0.9), ("asked_as", "B1", "What is" + u + "?", 0.9)),
             lambda u: askedas.asked_as("Should I" + u + "buy?"), lambda u: askedas._asks_by(u + "why")]
    for call in calls:
        for u in runs:
            t = time.perf_counter()
            call(u)
            assert time.perf_counter() - t < 0.5, (call, len(u))
