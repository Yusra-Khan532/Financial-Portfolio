"""OWN-AI (docs/finlit-ai/NO-KEY-READINESS.md W1): with no model, the data rung never lists FinLit Learn pieces off the question's subject.

Measured 22 Dec 2026 on the question bank with every key off: 330 of the 549 piece lists a Gold member got held no piece carrying half of the
question's own words ("Is the world heading into a recession?" got Carbon Black method notes). Now:
  1. Only pieces carrying at least half of the question's own words are listed (the rule the drill measures, drill.on_topic).
  2. When none is on the subject and nothing else was read, the answer is "what FinLit has on this" (rung "have"), never unrelated pieces.
  3. A question with no words of its own, and the facts kept under a withdrawn or timed-out written answer (no question given), keep every
     piece read, as before.
"""
from __future__ import annotations

import json

from finlit.ask import ladder

GROWTH = {"doc": "Global growth and China", "heading": "At a glance", "cite": "FinLit Learn: Global growth and China › At a glance · 22 Dec 2026",
          "link": "/learn/economy/global-growth-and-china#glance", "text": "The IMF expects world growth of 3.1% in 2026 and 3.4% in 2027."}
CARBON = {"doc": "Carbon Black", "heading": "Method and sources", "cite": "FinLit Learn: Carbon Black › Method and sources · 22 Dec 2026",
          "link": "/learn/sectors/carbon-black", "text": "India's carbon black capacity and trade are from DCPC's statistics."}


def env(*pieces):
    return json.dumps({"tool": "search_documents", "data": {"learn": list(pieces)}})


def test_only_pieces_on_the_questions_subject_are_kept():
    assert ladder.relevant([CARBON, GROWTH], "What is the global growth outlook for 2027?") == [GROWTH]
    assert ladder.relevant([CARBON], "Is the world heading into a recession?") == []
    assert ladder.relevant([CARBON, GROWTH], "Why?") == [CARBON, GROWTH], "no words of its own: every piece kept"
    assert ladder.relevant([CARBON, GROWTH], "") == [CARBON, GROWTH]


def test_the_facts_list_only_the_pieces_on_the_subject():
    lines, used = ladder.facts_of([("search_documents", {"query": "q"}, env(CARBON, GROWTH))], "What is the global growth outlook for 2027?")
    joined = "\n".join(lines)
    assert "IMF expects world growth" in joined and "carbon black" not in joined.lower() and used
    lines, used = ladder.facts_of([("search_documents", {"query": "q"}, env(CARBON, GROWTH))])
    assert "carbon black" in "\n".join(lines).lower(), "no question given (a withdrawn answer's facts): every piece read, as before"


async def test_nothing_on_the_subject_says_what_finlit_has():
    got = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env(CARBON))],
                                read_more=False)
    assert got["rung"] == "have" and got["text"].startswith(ladder.HAVE_INTRO) and "carbon" not in got["text"].lower()
    got = await ladder.no_model(None, "What is the global growth outlook for 2027?", reads=[("search_documents", {"query": "q"}, env(CARBON, GROWTH))],
                                read_more=False)
    assert got["rung"] == "data" and "IMF expects world growth" in got["text"]


def test_what_finlit_has_names_what_was_asked_about():
    assert ladder.asked_about("Which Nifty 500 companies saw promoter pledging rise?") == ' on "Which Nifty 500 companies saw promoter pledging rise?"'
    assert ladder.asked_about("x" * 200).endswith('…"') and len(ladder.asked_about("x" * 200)) == len(' on "') + 158 + len('"')
    assert ladder.asked_about("What share of pharma revenue comes from US generics?") == ' on "What share of pharma revenue comes from US generics?"'
    assert ladder.asked_about("") == ""
    text, _ = ladder.have_text("What share of pharma revenue comes from US generics?", [])
    assert text.startswith(ladder.HAVE_INTRO + ' on "What share of pharma revenue') and "Nothing is guessed" in text


async def test_with_no_model_what_finlit_has_never_promises_a_written_answer():
    got = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env(CARBON))],
                                read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and ladder.HAVE_NARROW in got["text"] and "written answer" not in got["text"]
    got = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env(CARBON))],
                                read_more=False)
    assert ladder.HAVE_AGAIN in got["text"], "an engine that failed for now: a written answer can come"
