"""The coordinator (27 Dec 2026): WRITER's general answer document had no caller, so a general question kept its plain text whatever was
counted. It is now last in with_document's order: ANSWER-FORMAT's documents first, then answergeneral from the pieces of the FinLit-data reply
just composed (no second search, the same line one); a refused or missing document leaves the text as it is; behind the same switch. A
written answer's stream is never held for it."""
import pytest

from finlit.ask import api, answergeneral

PIECE = {"role": "lead", "kind": "faq", "text": "**What is the Vega rate?** The rate at which Vega Central Bank lends to banks overnight.",
         "source": "FinLit Learn: Vega rates › Questions people ask › What is the Vega rate?", "link": "finlitventures.com/learn/economy/vega#faq",
         "date": "18 Dec 2026", "doc": "vega", "qa": [{"q": "What is the Vega rate?", "a": "The rate at which Vega Central Bank lends to banks overnight."}],
         "shown": True}


def test_the_general_document_is_built_from_the_reply_s_own_pieces():
    doc = api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE], "followups": []})
    assert doc is not None and doc["blocks"][0]["kind"] == "verdict"
    assert "Vega Central Bank lends to banks overnight" in doc["blocks"][0]["text"]


@pytest.mark.parametrize("reply", [None, {}, {"question": "What is the Vega rate?", "pieces": []}])
def test_no_reply_or_no_pieces_makes_no_document(reply):
    assert api.general_document(reply) is None


def test_a_refused_or_failing_document_leaves_the_text(monkeypatch):
    monkeypatch.setattr(answergeneral, "general", lambda q, p, f=(): None)
    assert api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE]}) is None

    def broken(q, p, f=()):
        raise RuntimeError("no")
    monkeypatch.setattr(answergeneral, "general", broken)
    assert api.general_document({"question": "What is the Vega rate?", "pieces": [PIECE]}) is None


def test_the_closest_question_line_is_carried_as_its_pair_so_the_document_frames_it_once():
    from finlit.ask import explain
    line = ('- The closest question FinLit answers is: "Why did Vega Central Bank raise it?" Prices rose 5.2% in November 2026. (FinLit Learn: '
            "Vega rates › Questions people ask › What is the Vega rate? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq)")
    p = explain.piece_of(line, "lead")
    assert p["kind"] == "faq" and p["text"].startswith("**Why did Vega Central Bank raise it?** Prices rose 5.2%") and p["framed"] == "closest_question"
    assert p["qa"] == [{"q": "Why did Vega Central Bank raise it?", "a": "Prices rose 5.2% in November 2026."}]
    first = ('- Prices rose 5.2% in November 2026. FinLit answers this as: "Why did Vega Central Bank raise it?" (FinLit Learn: '
             "Vega rates › Questions people ask › What is the Vega rate? · 18 Dec 2026, finlitventures.com/learn/economy/vega#faq)")
    q = explain.piece_of(first, "lead")                                   # the answer-first form (the coordinator, 27 Dec 2026): the same pair
    assert q["framed"] == "closest_question" and q["qa"] == p["qa"]


# ------------------------------------------------------------------------------------------------ the coordinator's read of the 107 (E, G)
from finlit.ask import asksubject, explain  # noqa: E402


def _p(role, kind, text, source, **k):
    return {"role": role, "kind": kind, "text": text, "source": source, "link": "finlitventures.com/learn/x#y", "date": "18 Dec 2026",
            "doc": "x", "shown": role == "lead", **k}


def test_only_blocks_on_the_question_s_subject_reach_the_document(monkeypatch):
    monkeypatch.setattr(asksubject, "subject", lambda q: asksubject.Subject(("qip",)))
    lead = _p("lead", "faq", "**What is a QIP?** A QIP sells new shares only to institutions.", "FinLit Learn: Deals › Questions people ask › What is a QIP?")
    drivers = _p("context", "fact", "Vega Paints grew 9% on rural demand.", "FinLit Learn: Paints › Growth drivers")
    table = _p("context", "table", "What SEBI's rules say", "FinLit Learn: Deals › What SEBI's rules say",
               rows=[["Event", "Rule"], ["Open offer", "At 25%"], ["QIP", "Special resolution"], ["Delisting", "90%"]])
    tiles = _p("context", "fact", "Open offer trigger 25% Of voting rights QIP floor 2 weeks", "FinLit Learn: Deals › At a glance")
    got = explain.pieces_for_document("What is a QIP?", [lead, drivers, table, tiles])
    assert [x["kind"] for x in got] == ["faq", "table"]                                      # no off-subject drivers, no tile run-on
    assert got[1]["rows"] == [["Event", "Rule"], ["QIP", "Special resolution"]]               # only the rows naming the subject


def test_a_document_is_set_one_way_and_a_title_said_once():
    lead = _p("lead", "fact", "The gap was -2.54 points at 59.2 × earnings on ₹612 Cr of profit.",
              "FinLit Learn: SEBI's board meeting: what it changed › What it changed")
    got = explain.pieces_for_document("What did SEBI's board change?", [lead])[0]
    assert got["text"] == "The gap was −2.54 points at 59.2 times earnings on ₹612 crore of profit."   # #2873 review, point 5
    assert got["source"] == "FinLit Learn: SEBI's board meeting: what it changed"


# ------------------------------------------------------------------------------------------------ end to end, through the real /api/ask
from test_answer_send import RESULTS_Q  # noqa: E402
from test_ask import ask, pg  # noqa: E402
from test_auth import app, signed_in  # noqa: E402,F401
from test_integration import ingested, store  # noqa: E402,F401

GENERAL_Q = "What is the equity risk premium, and what does it say about valuations now?"


@pytest.fixture
def built(monkeypatch):
    """Every general document made, with the question it was made for."""
    made = []
    real = answergeneral.general

    def spy(q, pieces, followups=()):
        doc = real(q, pieces, followups)
        made.append((q, doc))
        return doc
    monkeypatch.setattr(answergeneral, "general", spy)
    return made


@pg
async def test_a_general_question_gets_the_general_document_on_the_finlit_data_reply(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "general@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    names = [e for e, _ in ev]
    assert r.status_code == 200 and ev[-1][1]["engine"] == "finlit-data"
    assert built and built[0][0] == GENERAL_Q                                            # made once, from this reply's pieces
    if built[0][1] is not None:                                                          # the check passed: it is sent, before done
        assert names[-2:] == ["doc", "done"] and dict(ev)["doc"]["type"] == "concept"
    else:                                                                                # refused: the text stands, no doc
        assert "doc" not in names


@pg
async def test_a_company_question_gets_answer_format_s_document_never_the_general_one(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    m = await signed_in(app, "company@example.com", plan="gold")
    r, ev = await ask(m, RESULTS_Q)
    assert r.status_code == 200 and dict(ev).get("doc", {}).get("type") == "results"
    assert built == []                                                                   # never built when the company side answered


@pg
async def test_a_refused_general_document_leaves_the_text_as_it_was(app, ingested, monkeypatch):  # noqa: F811
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setattr(answergeneral, "general", lambda q, p, f=(): None)
    m = await signed_in(app, "refused@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    names = [e for e, _ in ev]
    assert r.status_code == 200 and "doc" not in names and "".join(d["text"] for e, d in ev if e == "text").strip()


@pg
async def test_with_the_switch_off_nothing_changes(app, ingested, monkeypatch, built):  # noqa: F811
    monkeypatch.delenv("ASK_EXPLAIN", raising=False)
    m = await signed_in(app, "off@example.com", plan="gold")
    r, ev = await ask(m, GENERAL_Q)
    assert r.status_code == 200 and "doc" not in [e for e, _ in ev] and built == []


def test_figures_are_written_as_people_say_them_in_text_pairs_and_rows():
    from finlit.ask import explain
    t = explain._typeset
    assert t("2,54,666.92 lakh payments worth ₹31,52,929 Cr") == "2,547 crore payments worth ₹31.53 lakh crore"
    assert t("Vega Paints gained +0.81 pts") == "Vega Paints gained +0.81 points"
    assert t("a P/E of 59.2× and 3.1 × book") == "a P/E of 59.2 times and 3.1 times book"     # #2873 review, point 5: "times"
    assert t("fell -2.54 (-16.5%)") == "fell −2.54 (−16.5%)" and t("₹612 Cr") == "₹612 crore" and t("12 lakh people") == "12 lakh people"
    piece = {"role": "context", "kind": "faq", "text": "**How big is Vega Funds?** ₹88.89 lakh Cr.", "source": "FinLit Learn: Vega › Questions",
             "qa": [{"q": "How big is Vega Funds?", "a": "₹88.89 lakh Cr."}], "rows": [["Quarter", "Revenue"], ["Jul–Sep 2026", "₹2,31,366 Cr"]]}
    lead = {"role": "lead", "shown": True, "kind": "fact", "text": "Vega Funds held ₹88.89 lakh Cr.", "source": "FinLit Learn: Vega › Size"}
    got = explain.pieces_for_document("How big is Vega Funds?", [lead, piece])
    assert got[0]["text"] == "Vega Funds held ₹88.89 lakh crore."
    assert got[1]["qa"][0]["a"] == "₹88.89 lakh crore."


def test_an_honest_reply_is_handed_to_writer_s_honest_document(monkeypatch):
    from finlit.ask import answergeneral
    seen = {}

    def honest(q, links):
        seen.update(q=q, links=links)
        return {"v": 1, "type": "concept"}
    monkeypatch.setattr(answergeneral, "honest", honest, raising=False)
    got = api.general_document({"question": "Is the Vega market open on this holiday?", "honest": True, "links": [{"to": "/learn/x", "label": "X"}]})
    assert got == {"v": 1, "type": "concept"} and seen == {"q": "Is the Vega market open on this holiday?", "links": [{"to": "/learn/x", "label": "X"}]}
    monkeypatch.delattr(answergeneral, "honest")
    assert api.general_document({"question": "q", "honest": True, "links": []}) is None      # before WRITER's head is merged: the text stands


@pg
async def test_when_a_builder_answers_named_funds_the_honest_document_is_never_made(app, ingested, monkeypatch):  # noqa: F811
    # the coordinator's A3 (27 Dec 2026, 12:33): a named fund or company never gets "FinLit doesn't hold"; when the names resolve, the
    # builders run first and their document is sent (MFD-06's two funds, COM-05's company)
    from finlit.ask import answersend
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    made = []
    monkeypatch.setattr(answergeneral, "honest", lambda q, links=(): made.append(q) or None, raising=False)

    async def build(gw, asked, symbol, pool, levels, **kw):            # main (#2732) passes tier= and showcase= too
        return {"v": 1, "type": "fund", "subject": {"kind": "fund", "id": "ppfas-flexi", "name": "Parag Parikh Flexi Cap"}, "private": False,
                "cells": {}, "blocks": [{"kind": "verdict", "text": "Parag Parikh Flexi Cap returned 14.2% a year over five years."}]}
    monkeypatch.setattr(answersend, "build", build)
    m = await signed_in(app, "funds@example.com", plan="gold")
    # "HDFC Flexi Cap" now asks which HDFC company first (main's group word, #2732): two funds no group word reads keep this test's point
    r, ev = await ask(m, "Compare Parag Parikh Flexi Cap and Quant Flexi Cap on returns, risk and cost.")
    assert r.status_code == 200 and dict(ev).get("doc", {}).get("type") == "fund"
    assert made == []                                                                    # never the honest document over the builder's


@pg
async def test_a_held_figure_always_wins_over_a_glossary_meaning(app, ingested, monkeypatch):  # noqa: F811
    # the coordinator (27 Dec 2026, 15:28, point 1): MKT-03 had its figure (the Nifty's distance from its highest held close) and, where the
    # index history was not read, opened with the Glossary's "All-time high". Where the card reads the history, its figure is line one and
    # the honest document (a meaning first) is never made. Asked of the 52-week high here: "all-time" as a company's name is kept out by
    # #2732's companies fix, which this branch does not hold; the measuring tree runs MKT-03 as asked.
    from finlit.ask import cards
    monkeypatch.setenv("ASK_EXPLAIN", "on")
    monkeypatch.setenv("ASK_CARDS", "on")                  # off for the rest of the suite (conftest); the cards are what answers here
    made = []
    real_honest = answergeneral.honest
    monkeypatch.setattr(answergeneral, "honest", lambda q, links=(), what="": made.append(q) or real_honest(q, links), raising=False)
    rows = [{"d": "2024-09-26", "c": 26216.05}, {"d": "2026-06-30", "c": 25890.5}, {"d": "2026-12-21", "c": 25123.45}]

    async def history(gw, code, kind):
        lines = cards.index_high_lines({"code": code, "name": "Nifty 50", "rows": rows, "from": "2021-12-20", "to": "2026-12-21"}, kind)
        return {"kind": "index_high", "text": "\n".join(lines), "pages": [{"to": "/premium/markets", "label": "Index valuations"}],
                "sources": ["get_market_overview"], "shared": False, "subject": {"kind": "market", "id": code}}
    monkeypatch.setattr(cards, "index_high_card", history)
    m = await signed_in(app, "high@example.com", plan="gold")
    r, ev = await ask(m, "How far is the Nifty from its 52-week high?")
    text = "".join(d.get("text", "") for e, d in ev if e == "text")
    first = next(x for x in text.split("\n") if x.strip())
    assert r.status_code == 200 and first.startswith("The Nifty 50 closed at 25,123.45 on 21 Dec 2026, 2.96% below its 52-week high"), first
    assert "high:" not in text.split("\n")[0] and made == []


@pg
async def test_a_page_question_with_no_answer_here_still_asks_which_company(app, ingested, monkeypatch):  # noqa: F811
    # run 8 (ESG-02): "the company's BRSR report" with a Learn page asking it word for word (run 7's COM-39 rule) let the reply go on, and
    # with no lines held it read "FinLit doesn't hold an answer to this question"; asking which company, as before, is the honest reply
    from finlit.ask import clarify, ladder
    monkeypatch.setenv("ASK_EXPLAIN", "on")

    async def page(pool, question):
        return True
    monkeypatch.setattr(clarify, "a_page_asks_it", page)

    async def nothing(gw, q, **kw):
        return {"rung": "have", "text": "FinLit doesn't hold an answer to this question.", "pages": [], "tools": []}
    monkeypatch.setattr(ladder, "no_model", nothing)
    m = await signed_in(app, "brsr@example.com", plan="gold")
    r, ev = await ask(m, "What does the company's BRSR report disclose on water, waste and employees?")
    text = "".join(d.get("text", "") for e, d in ev if e == "text")
    assert r.status_code == 200 and text.startswith("Which company do you mean?"), text
    assert dict(ev).get("done", {}).get("fallback") == "clarify"


@pg
async def test_a_page_question_answered_here_is_never_asked_back(app, ingested, monkeypatch):  # noqa: F811
    # the near miss: the page's FAQ answers it (COM-39), so the reply is that answer, never the question back
    from finlit.ask import clarify, ladder

    async def page(pool, question):
        return True
    monkeypatch.setattr(clarify, "a_page_asks_it", page)

    async def held(gw, q, **kw):
        return {"rung": "data", "text": "Listed companies report water, waste and staff figures in their BRSR.", "pages": [], "tools": []}
    monkeypatch.setattr(ladder, "no_model", held)
    m = await signed_in(app, "brsr2@example.com", plan="gold")
    r, ev = await ask(m, "What does the company's BRSR report disclose on water, waste and employees?")
    text = "".join(d.get("text", "") for e, d in ev if e == "text")
    assert r.status_code == 200 and "Which company" not in text, text
