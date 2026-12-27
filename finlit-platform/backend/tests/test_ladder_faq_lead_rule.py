"""The coordinator (27 Dec 2026): one FAQ-lead rule for the text answer and the answer document, WRITER's faqlead.faq_lead. On the data rung's
line that would lead, when it is a Learn FAQ: "straight" keeps it as it is; "closest_question" opens it with CLOSEST_QUESTION and that pair's
answer, words unchanged, cite kept, no other pair; "off" takes it out, so another line leads or the honest reply follows. Pages, questions and
figures are invented."""
import pytest

from finlit.ask import companies, explain, ladder
from finlit.ask.faqlead import CLOSEST_QUESTION
from test_ladder_learn_asked import GW, piece

CITE = " (FinLit Learn: Vega rates › Questions people ask › What is the Vega rate now? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq)"
FAQ = ("- **What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise. Why did Vega Central Bank raise it? Prices rose 5.2% "
       "in November 2026, above its 2–4% band." + CITE)
OTHER = "- Vega Central Bank meets next on 12 Feb 2027. (FinLit Learn: Vega rates › Meetings · 18 Dec 2026, finlitventures.com/learn/economy/vega#meet)"


def test_the_faq_asked_word_for_word_leads_with_only_its_own_pair():
    got, gone = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "What is the Vega rate now?")
    assert gone == [] and got[1] == "- **What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise." + CITE


def test_a_later_pair_asked_leads_straight_under_its_own_question():
    got, _ = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "Why did Vega Central Bank raise rates in December?")
    assert got[1] == ("- **Why did Vega Central Bank raise it?** Prices rose 5.2% in November 2026, above its 2–4% band." + CITE)


def test_another_question_on_the_subject_opens_with_the_closest_question_and_only_that_pair():
    got, gone = ladder.faq_lead_lines(["From FinLit Learn:", FAQ], "What were Vega prices in November 2026?")
    assert gone == []
    lead = got[1]
    assert lead.startswith("- " + CLOSEST_QUESTION.format(ask="Why did Vega Central Bank raise it?"))
    assert "Prices rose 5.2% in November 2026" in lead and "4.10%" not in lead           # that pair's answer only, words unchanged
    assert lead.endswith(CITE)                                                           # its cite kept


def test_an_faq_sharing_no_word_with_the_question_is_taken_out_and_the_next_line_leads():
    lines = ["From FinLit Learn:", FAQ, OTHER]
    got, gone = ladder.faq_lead_lines(lines, "Is the stock market open on this holiday?")
    assert gone == [FAQ] and got == ["From FinLit Learn:", OTHER]


@pytest.mark.parametrize("lines", [["From FinLit Learn:", OTHER], ["From FinLit Learn:"], []])
def test_a_lead_that_is_no_faq_is_left_as_it_is(lines):
    assert ladder.faq_lead_lines(lines, "Why did Vega Central Bank raise rates?") == (lines, [])


VEGA_FAQ = piece("Vega rates", "Questions people ask › What is the Vega rate now?",
                 "**What is the Vega rate now?** 4.10%, from 3 Dec 2026, after a 0.25-point rise. Why did Vega Central Bank raise it? Prices rose "
                 "5.2% in November 2026, above its 2–4% band.", "finlitventures.com/learn/economy/vega#faq")


@pytest.fixture(params=["off", "on"])
def switch(request, monkeypatch):
    async def none_named(gw, question, limit=2, skip=None):
        return []
    monkeypatch.setattr(companies, "named_in", none_named)
    if request.param == "on":
        monkeypatch.setenv(explain.ENV, "on")
    else:
        monkeypatch.delenv(explain.ENV, raising=False)


async def test_the_data_rung_answers_another_question_with_the_closest_question_form(switch):
    got = await ladder.no_model(GW([VEGA_FAQ]), "What were Vega prices in November 2026?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert CLOSEST_QUESTION.format(ask="Why did Vega Central Bank raise it?") in got["text"]
    assert "5.2%" in got["text"]


async def test_the_data_rung_answers_the_faq_asked_word_for_word_straight(switch):
    got = await ladder.no_model(GW([VEGA_FAQ]), "What is the Vega rate now?", intro=ladder.DATA_INTRO_NO_MODEL)
    assert "The closest question" not in got["text"] and "4.10%" in got["text"]
