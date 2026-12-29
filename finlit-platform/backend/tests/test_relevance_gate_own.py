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


RBI_TOOLS = {"doc": "RBI monetary policy", "heading": "Liquidity and other tools", "cite": "FinLit Learn: RBI monetary policy › Liquidity and other tools",
             "link": "/learn/economy/rbi-monetary-policy", "text": "The corridor moved up with the repo rate: the SDF floor is 5.75% and the MSF ceiling 6.25%."}
TOKYO_NO = {"doc": "Exchange and Data Platform", "heading": "1. National Stock Exchange of India", "cite": "FinLit Learn: Exchange and Data Platform",
            "link": "/learn/sectors/exchange", "text": "India's largest exchange for shares and equity derivatives."}


def test_the_recall_check_a_piece_titled_with_the_questions_name_and_one_more_of_its_words_is_kept():
    """The recall check (22 Dec 2026, 20 random questions the gate had turned into "what FinLit has"): the RBI's own "Liquidity and other tools"
    section was dropped for "What tools does the RBI use to manage liquidity (VRR, VRRR, OMOs, FX swaps)?" because the question's list of acronyms
    raised the bar to half of ten words. A piece whose title carries a name or acronym the question names and at least two of its words is kept;
    shared words alone are not enough (a title naming another exchange is not the Tokyo Stock Exchange)."""
    q = "What tools does the RBI use to manage liquidity (VRR, VRRR, OMOs, FX swaps)?"
    assert ladder.relevant([RBI_TOOLS, CARBON], q) == [RBI_TOOLS]
    assert ladder.anchors_of(q) >= {"rbi", "vrr", "vrrr", "fx"}
    assert ladder.relevant([TOKYO_NO], "Why did Japanese stocks rally after the Tokyo reforms?") == []
    assert ladder.relevant([CARBON], "Is the world heading into a recession?") == [], "no anchor in the title: the half-of-the-words rule"
    assert "what" not in ladder.anchors_of("Is the US yield curve inverted now? What is the 2-year vs 10-year spread?"), "a later sentence's opening word"


NBFC_FUNDING = {"doc": "Non Banking Financial Company (NBFC)", "heading": "Funding costs and interest rates",
                "cite": "FinLit Learn: Non Banking Financial Company (NBFC) › Funding costs and interest rates",
                "text": "Lenders that take no deposits borrow from banks and the bond market, so their costs follow market rates."}


def test_a_plural_acronym_anchors_its_singular_and_a_common_word_never_does():
    # the coordinator, 22 Dec 2026, after the recall check's BNK-12 miss ("NBFCs" in the question, "NBFC" in the title)
    assert {"nbfc", "nbfcs"} <= ladder.anchors_of("How are NBFCs funded?")
    assert {"reit", "fii", "psu", "etf"} <= ladder.anchors_of("Do REITs, FIIs, PSUs and ETFs pay out more?")
    assert ladder.anchors_of("How do Banks and Funds compare?") == {"banks", "funds"}      # capitalised words: never cut to a singular
    assert ladder.anchors_of("Why are BANKS falling?") == {"banks"}                         # all capitals: an "S" is part of the word
    assert ladder.anchors_of("Is GDP up?") == {"gdp"} and ladder.anchors_of("What is the US GDP?") == {"us", "gdp"}
    q = "How are NBFCs funded, and what happens when funding markets tighten?"
    assert ladder.relevant([NBFC_FUNDING], q) == [NBFC_FUNDING]
    assert ladder.relevant([NBFC_FUNDING], "How are banks funded, and what happens when funding markets tighten?") == []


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
    assert text.startswith(ladder.HAVE_INTRO + ".") and "Nothing is guessed" in text  # wording changed on the coordinator's ruling (27 Dec 2026): no subject reads, no question quoted


async def test_with_no_model_what_finlit_has_never_promises_a_written_answer():
    got = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env(CARBON))],
                                read_more=False, intro=ladder.DATA_INTRO_NO_MODEL)
    assert got["rung"] == "have" and ladder.HAVE_NARROW in got["text"] and "written answer" not in got["text"]
    got = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env(CARBON))],
                                read_more=False)
    assert ladder.HAVE_AGAIN in got["text"], "an engine that failed for now: a written answer can come"
