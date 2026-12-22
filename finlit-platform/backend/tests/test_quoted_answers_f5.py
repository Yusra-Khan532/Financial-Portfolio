"""OWN-AI (docs/finlit-ai/NO-API.md F5; NO-KEY-READINESS.md W1, W2): answers from FinLit's own quoted sentences, with no model.

  1. Only pieces and sentences on the question's subject: three in five of its own words (two at least), every acronym it names (SEC, UK,
     GDP) and one of its proper names; nothing on the subject gives None (the ladder goes on to the piece list or "what FinLit has").
  2. Every sentence is quoted word for word with its source and date, so every figure in the answer is the source's own (traced).
  3. A sentence that reads like advice, a site or method section, a glossary entry for a question that is not a definition, boilerplate, a
     table fragment and a question about "this company" or the member's own holdings are never used.
  4. In the ladder: with no model, the quoted answer comes before the piece list, with the company card's figure lines after it.
"""
from __future__ import annotations

import json
import re

from finlit.ask import ladder, quoted

BOND = {"doc": "Banks", "section": "Risks and who is most exposed", "heading": "5. Rising bond yields", "as_of": "2026-12-22",
        "cite": "FinLit Learn: Banks › Risks and who is most exposed › 5. Rising bond yields · 22 Dec 2026", "link": "/learn/sectors/banks?view=full#risk",
        "text": "Banks, Risks and who is most exposed: 5. Rising bond yields. When yields rise, bond prices fall, and banks book losses on bonds "
                "they mark to market. Public sector banks hold the most government bonds, 28.4% of their deposits at 30 Sep 2026."}
CEMENT = {"doc": "Cement", "section": "The industry today", "heading": "Capacity", "as_of": "2026-12-22", "cite": "FinLit Learn: Cement › Capacity",
          "link": "/learn/sectors/cement", "text": "India's cement capacity reached 690 million tonnes in FY26, the ministry reports, up 6.2% in a year."}
FAQ = {"doc": "Microfinance Institutions", "section": "Questions people ask", "heading": "Collections", "as_of": "2026-12-22",
       "cite": "FinLit Learn: Microfinance Institutions › Questions people ask", "link": "/learn/sectors/mfi#faq",
       "text": "How do microfinance lenders' collection problems show up in their results? First in collection efficiency and overdue loans, then "
               "in credit costs, which cut profit."}
RERA = {"doc": "Residential, Commercial Projects", "section": "Policy and regulation", "heading": "RERA", "as_of": "2026-12-22", "cite": "FinLit Learn: RERA",
        "link": "/learn/sectors/realty", "text": "The Real Estate Act requires every project to be registered, and 70% of buyers' money is kept in a "
                                                 "separate account, due before the project is sold."}
GLOSS = {"doc": "Life Insurance", "section": "The terms used here", "heading": "ULIP", "as_of": "2026-12-22", "cite": "FinLit Learn: Life Insurance › Terms",
         "link": "/learn/sectors/life#gloss", "text": "Unit-linked insurance plan (ULIP) A policy whose value follows the funds the premium is invested in."}


def test_the_questions_own_words_and_named_subjects():
    assert quoted.words_of("Why do bond prices fall when yields rise?") == ["bond", "prices", "fall", "yields", "rise"]
    assert quoted.need_of(["a"]) == 1 and quoted.need_of(["a", "b"]) == 2 and quoted.need_of(["a", "b", "c", "d", "e"]) == 3
    assert quoted.anchors_of("What does the SEC require in a 10-K, and when is it due?") == (["SEC"], [])
    assert quoted.anchors_of("Can NRIs invest in Indian mutual funds from the US or Canada?") == (["NRI", "US"], ["Canada"])


def test_a_sentence_on_the_subject_is_quoted_word_for_word_with_its_source():
    got = quoted.compose("Why do bond prices fall when yields rise?", [CEMENT, BOND])
    assert got is not None and got["pieces"] == [BOND]
    assert got["text"].startswith(quoted.INTRO)
    assert ("- \u201cWhen yields rise, bond prices fall, and banks book losses on bonds they mark to market.\u201d (FinLit Learn: Banks › Risks and "
            "who is most exposed › 5. Rising bond yields · 22 Dec 2026, finlitventures.com/learn/sectors/banks?view=full#risk)") in got["text"]
    assert "cement" not in got["text"].lower()


def test_every_figure_in_a_quoted_answer_is_the_sources_own():
    got = quoted.compose("How much government bonds do public sector banks hold?", [BOND, CEMENT])
    assert got is not None
    body = got["text"][len(quoted.INTRO):]
    quotes = re.findall(r"\u201c(.+?)\u201d", body)
    assert quotes and all(any(q in p["text"] for p in got["pieces"]) for q in quotes)
    for n in re.findall(r"\d[\d,.]*%?", " ".join(quotes)):
        assert any(n in p["text"] for p in got["pieces"]), n


def test_nothing_on_the_subject_gives_none():
    assert quoted.compose("Is the world heading into a recession?", [CEMENT, BOND]) is None
    assert quoted.compose("What does the SEC require in a 10-K, and when is it due?", [RERA]) is None, "the acronym must be carried"
    assert quoted.compose("", [BOND]) is None and quoted.compose("Why do bond yields rise?", []) is None


def test_a_matching_faq_question_gives_its_answer():
    got = quoted.compose("How do microfinance lenders' collection problems show up in their results?", [FAQ])
    assert got is not None and "First in collection efficiency and overdue loans" in got["text"]


def test_never_advice_a_glossary_for_another_question_or_this_company():
    advice = {**BOND, "text": "When yields rise, bond prices fall, so investors should buy bank shares after the fall in bond prices."}
    assert quoted.compose("Why do bond prices fall when yields rise?", [advice]) is None
    assert quoted.compose("Why do advisers prefer term insurance to ULIP plans?", [GLOSS]) is None
    assert quoted.compose("What is a ULIP?", [GLOSS]) is not None, "a definition question may quote the glossary"
    assert quoted.compose("Why do bond prices of this company fall when yields rise?", [BOND]) is None
    site = {**BOND, "section": "Which plan has it"}
    assert quoted.compose("Why do bond prices fall when yields rise?", [site]) is None


def test_the_pieces_inside_an_answers_reads():
    env = json.dumps({"tool": "search_documents", "data": {"learn": [BOND, CEMENT]}})
    assert quoted.pieces_of([("search_documents", {"query": "x"}, env), ("get_company_card", {}, "{}")]) == [BOND, CEMENT]


async def test_the_ladder_answers_from_quoted_sentences_before_the_piece_list(monkeypatch):
    monkeypatch.setenv(ladder.QUOTED_ENV, "on")       # served only once switched on (the shadow test below covers the default)
    env = json.dumps({"tool": "search_documents", "data": {"learn": [CEMENT, BOND]}})
    got = await ladder.no_model(None, "Why do bond prices fall when yields rise?", reads=[("search_documents", {"query": "q"}, env)], read_more=False)
    assert got["rung"] == "data" and got["text"].startswith(quoted.INTRO) and got["quoted"] == 1
    off = await ladder.no_model(None, "Is the world heading into a recession?", reads=[("search_documents", {"query": "q"}, env)], read_more=False)
    assert "quoted" not in off and not off["text"].startswith(quoted.INTRO), "nothing on the subject: the ladder goes on as before"


async def test_the_quick_reads_ask_for_a_pool_of_pieces(monkeypatch):
    monkeypatch.setenv(ladder.QUOTED_ENV, "on")
    asked = {}

    class Gw:
        async def json(self, path, params=None, **k):
            asked.update(params or {})
            return {"pieces": [CEMENT, BOND]}
    got = await ladder.no_model(Gw(), "Why do bond prices fall when yields rise?", seconds=2.0)
    assert asked["limit"] == ladder.QUOTE_POOL and got["text"].startswith(quoted.INTRO)


async def test_by_default_quoted_answers_are_shadow_only_and_members_get_todays_answer(monkeypatch):
    """The coordinator's bar (22 Dec 2026): served only after a hand-read of at least 60 is at least 95% on-subject and correct; until then the
    quoted answer is computed beside the answer served, and only an administrator's done event carries it."""
    monkeypatch.delenv(ladder.QUOTED_ENV, raising=False)
    assert ladder.quoted_serves() is False
    env = json.dumps({"tool": "search_documents", "data": {"learn": [CEMENT, BOND]}})
    q = "Why do bond prices fall when yields rise?"
    got = await ladder.no_model(None, q, reads=[("search_documents", {"query": "q"}, env)], read_more=False)
    monkeypatch.setenv(ladder.QUOTED_ENV, "on")
    served = await ladder.no_model(None, q, reads=[("search_documents", {"query": "q"}, env)], read_more=False)
    assert not got["text"].startswith(quoted.INTRO) and "quoted" not in got, "a member gets today's answer"
    assert got["shadow"] == {"text": served["text"], "quoted": served["quoted"]}, "the same quoted answer, kept beside it"
    assert ladder.shadow_field(got, admin=False) == {} and ladder.shadow_field(got, admin=True) == {"shadow": got["shadow"]}
    assert "shadow" not in served


async def test_the_shadow_counts_keep_no_question_text(monkeypatch):
    monkeypatch.delenv(ladder.QUOTED_ENV, raising=False)
    calls = []

    class P:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *a):
            return False

        def hincrby(self, k, f, n):
            calls.append((k, f, n))

        def expire(self, k, s):
            calls.append((k, "expire", s))

        async def execute(self):
            return []

    class R:
        def pipeline(self, transaction=False):
            return P()
    await ladder.count_shadow(R(), {"rung": "data", "shadow": {"text": "secret question words", "quoted": 2}})
    fields = [f for _, f, _ in calls]
    assert fields[:4] == ["asked", "made", "pieces", "served:data"] and all(k.startswith("ask:quoted:") for k, _, _ in calls)
    assert not any("secret" in str(c) for c in calls)
    calls.clear()
    await ladder.count_shadow(R(), {"rung": "have"}, checking=True)
    assert calls == [], "test questions and the drill are not counted"
