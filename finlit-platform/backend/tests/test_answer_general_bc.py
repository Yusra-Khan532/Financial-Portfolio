"""The coordinator's B and C (27 Dec 2026, after the 623 bank run): a closest pair about something else gets an honest first line naming
what isn't held, or the asked part; line one is never a page heading nor "Here is what FinLit holds on ..."; a second part left
unanswered is named. The pieces are the ones the bank run retrieved for each question (FinLit's own Learn text)."""
import json
import pathlib
import re

import pytest

from finlit.ask import answerdoc as D
from finlit.ask import answergeneral as G

BANK = json.loads((pathlib.Path(__file__).parent / "fixtures" / "answer_general" / "bank623_bc_pieces.json").read_text(encoding="utf-8"))


def _doc(qid):
    x = BANK[qid]
    return G.general(x["question"], x["pieces"], [])


def _line(doc):
    return D.said(doc["blocks"][0]["text"], doc["cells"])


def _nothold(doc):
    return [b["text"] for b in doc["blocks"] if b["kind"] == "nothold"]


# ---- B: a closest pair about something else

def test_a_ranking_not_held_says_so_first_never_the_meaning_of_a_pair_about_another_question():
    doc = _doc("MFD-07")                    # the pair asks point-to-point against rolling returns; the member asks a ranking
    assert _line(doc) == "FinLit doesn't hold a ranking of flexi-cap funds by rolling returns."
    assert any(b["kind"] == "definition" for b in doc["blocks"])     # the meaning held still follows


def test_compare_the_x_of_names_the_x_as_not_held_never_what_a_payout_is_made_of():
    doc = _doc("ALT-02")
    assert _line(doc) == "FinLit doesn't hold the distribution yields of India's listed REITs."


def test_a_difference_asked_with_no_text_on_it_says_so_and_never_shows_one_sides_meaning_alone():
    doc = _doc("REG-06")
    assert _line(doc).startswith("FinLit doesn't hold a text on the difference between a SEBI-registered investment adviser and a research")
    assert "Securities and Exchange Board" not in D.to_text(doc)     # the SEBI definition is no side compared


def test_the_parts_of_a_list_not_held_join_line_one_when_it_fits():
    line = _line(_doc("REG-12"))
    assert line.startswith("Foreign ownership of insurers of up to 100% is allowed")
    assert re.search(r"; FinLit doesn't hold an answer for defence and banking\.$", line)
    assert len(line.split()) <= G.LINE_ONE


def test_a_size_shown_on_a_live_page_gives_the_page_never_a_false_not_held():
    line = _line(_doc("MFD-27"))
    assert line == "FinLit's Mutual fund insights page shows this, kept up to date: finlitventures.com/funds/insights."
    assert "doesn't hold" not in line


def test_figures_for_a_group_together_say_they_are_not_held_one_by_one():
    assert _line(_doc("M6-6")).endswith("these are for the public sector banks together, and FinLit doesn't hold them bank by bank here.")


@pytest.mark.parametrize("question", ["Which flexi-cap funds have beaten their benchmark?", "What are the largest ETFs in the world by assets?"])
def test_a_ranking_with_nothing_on_it_is_refused_but_never_where_a_ranking_is_said(question):
    assert G.refused(question)["blocks"][0]["text"].startswith("FinLit doesn't hold")
    led = [{"kind": "fact", "text": "Bank credit grew 19.3%, led by services at 24.3%.", "source": "FinLit Learn: Banks > Demand", "date": "1 Dec 2026"}]
    assert G.refused("Which sectors are getting the most new bank credit?", led) is None


# ---- C: line one's form

def test_a_page_heading_with_a_count_is_never_line_one():
    line = _line(_doc("BNK-01"))
    assert not line.startswith("Bank loans: 8 answers")
    assert line.startswith("Loans grew 19.3% against deposits at 16.4%")


@pytest.mark.parametrize("qid,start", [
    ("FIS-12", "Income tax slabs are unchanged for 2026-27"),            # the page's own first claim
    ("ALT-03", "A return of capital is what the Income-tax Act, 2025 calls"),
    ("FIS-14", "FinLit doesn't hold what changed at the last GST council meeting."),   # two parts: what isn't held leads
])
def test_here_is_what_finlit_holds_is_never_line_one(qid, start):
    line = _line(_doc(qid))
    assert not line.startswith("Here is what FinLit holds")
    assert line.startswith(start)


@pytest.mark.parametrize("qid,named", [
    ("CUR-17", "FinLit doesn't hold an answer to the other part asked."),          # "does it predict exchange rates": no one sentence holds it
    ("MKT-10", "FinLit doesn't hold an answer to the other part asked."),
    ("CTY-US-03", "FinLit doesn't hold an answer on how much of the index's return came from the Magnificent Seven."),
    ("CTY-EU-01", "FinLit doesn't hold an answer on which countries are weakest."),
    ("CTY-JP-01", "FinLit doesn't hold an answer on why Japanese stocks rallied."),  # the first part asks why; no reason is given
])
def test_a_part_left_unanswered_is_named(qid, named):
    assert named in _nothold(_doc(qid))


def test_a_judged_part_needs_one_sentence_that_holds_it_never_its_words_scattered():
    q = "Is the euro area growing, and which countries are weakest?"
    scattered = "The euro area grew 0.4%. Countries report on their own dates. Spain was strong; the weakest data came late."
    held = "Germany and Italy are the weakest countries, with growth of 0.1%."
    assert not G._covered("which countries are weakest", q, scattered.replace("weakest data", "late data"))
    assert G._covered("which countries are weakest", q, held)


def test_a_reason_is_answered_by_a_reason_never_by_a_date():
    q = "Why did Japanese stocks rally, and what are the Tokyo Stock Exchange reforms?"
    later = G.later_part(q)
    assert G._why_unanswered(q, later, "The reforms apply since 31 Mar 2023.") == "FinLit doesn't hold an answer on why Japanese stocks rallied."
    assert G._why_unanswered(q, later, "Stocks rose on the back of the reforms.") == ""


# ---- A2 after the bank run: the part not held is named when the first part asks a figure

@pytest.mark.parametrize("question,named", [
    ("What is the Nifty's P/E now, and how does it compare with its 10-year average?", "FinLit doesn't hold an answer on what the Nifty's P/E is now."),
    ("How far is the Nifty from its all-time high?", "FinLit doesn't hold an answer on how far the Nifty is from its all-time high."),
    ("How large are India's foreign exchange reserves now?", "FinLit doesn't hold an answer on how large India's foreign exchange reserves are now."),
    ("What is the put-call ratio telling us about the Nifty?", ""),          # a reading asked: never turned into a broken sentence
    ("What is inflation?", ""),                                             # the meaning asked
    ("What is the real effective exchange rate (REER)?", ""),               # no figure word: the meaning shown is the answer
])
def test_a_figure_asked_of_a_held_term_is_named_as_not_held(question, named):
    assert G._figure_asked(question, "x", G.later_part(question)) == named


def test_the_honest_document_names_the_figure_after_the_meaning():
    doc = G.honest("What is the RBI repo rate now, and when did it last change?", [])
    assert doc is not None and D.validate(doc) == []
    assert D.said(doc["blocks"][0]["text"], doc["cells"]).startswith("Repo rate: ")
    assert [b["text"] for b in doc["blocks"] if b["kind"] == "nothold"] == ["FinLit doesn't hold an answer on what the RBI repo rate is now."]


@pytest.mark.parametrize("question", ["Explain that to me like I am a beginner.", "Can you break this down?", "Tell me more about it."])
def test_a_back_reference_with_nothing_before_it_gets_no_honest_document(question):
    assert G.honest(question, []) is None


def test_explain_a_subject_still_gets_its_honest_document():
    assert G.honest("Explain the put-call ratio telling us about the Nifty.", []) is not None
