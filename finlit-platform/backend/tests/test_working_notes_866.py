"""Task #866 (FinLit AI plan B7; the owner's Multibagg and FinLit member run of 20 Dec 2026, M6): an answer never ends as a working note or
planning text (ask/notes.py).

Seen that day: Q5 and Q6 ended with only a working note ("SBI's presentation search timed out"); Q3 left planning text in the answer ("One last
web search ..."). A reply that is only a note, a plan or a timeout message is a dead end and falls to the next rung (the stand-in engine, then
FinLit's own data, then "what FinLit has on this"); a plan left in a whole answer is cut; the drill and the Answer check count any that remain
(target 0) and the scorecard shows them.
"""
import json

import pytest

from finlit.ask import check, drill, ladder, notes, scorecard as SC, service
from finlit.ask import api as ask_api
from finlit.ask import engine as engines
from test_ask import FakeClient, ask, enable  # noqa: F401
from test_ask_771 import failed_today, texts
from test_auth import app, signed_in  # noqa: F401
from test_integration import ingested, store  # noqa: F401

pg = pytest.mark.integration


def _reads(monkeypatch, name, data):
    """WRITER #2724 (the coordinator, 27 Dec 2026): the writer check passes no figure the evidence does not hold, so a scripted writer first
    reads what holds its words, as a real answer would; the tool gives back only that."""
    real = ask_api.tools.run

    async def run(gw, tool, args):
        if tool != name:
            return await real(gw, tool, args)
        return {"text": json.dumps({"tool": tool, "data": data}), "error": False}
    monkeypatch.setattr(ask_api.tools, "run", run)

Q6 = "SBI's presentation search timed out."
Q5 = ("I found ICICI Bank's CASA ratio at 38.1% in its Q2 FY27 presentation. Let me search for Kotak's and Axis Bank's presentations next. "
      "Kotak's presentation search timed out.")
# WRITER #2724 (the coordinator, 27 Dec 2026): the writer check holds every figure to what FinLit read; FinLit's own Banks page says the
# 4 Dec 2026 rise was 0.5 percentage points to 6.00%, so the scripted answer states that (it said 25 basis points to 5.75%)
Q3 = ("One last web search for the latest repo rate decision.\n\n"
      "**Repo rate and bank margins**\n\n"
      "- The RBI raised the repo rate by 0.5 percentage points to 6.00% on 4 Dec 2026 (RBI monetary policy statement).\n"
      "- Banks with more floating-rate loans reprice their loans faster than their deposits, so their net interest margins tend to widen first.\n\n"
      "Sources: https://www.rbi.org.in")


# ------------------------------------------------------------------------------------------------------------------ the checks (pure)
def test_the_m6_replies_are_working_notes():
    assert notes.only_note(Q6) and notes.only_note(Q6.rstrip("."))
    assert notes.only_note(Q5)                                   # a figure in narration is no answer: the question asked for 4 banks
    assert notes.found(Q6) and notes.found(Q5) and notes.found(Q3)
    for s in ("Let me search for Kotak's CASA.", "I'll now check SBI's investor presentation.", "One last web search for PNB.",
              "Searching the filings...", "Now I need to look up Union Bank's NPAs.", "The PDF link returned nothing.",
              "I'm going to try the BSE filing instead.", "Okay, let me pull the Q2 results."):
        assert notes.kind(s) == "note", s


def test_a_plan_left_in_a_whole_answer_is_cut_and_the_answer_kept():
    out, n = notes.cut(Q3)
    assert n == 1 and not notes.only_note(Q3)
    assert out.startswith("**Repo rate and bank margins**") and "One last web search" not in out
    assert "6.00% on 4 Dec 2026" in out and out.endswith("Sources: https://www.rbi.org.in")      # Q3's figures as the Banks page holds them (#2724)
    mid, n = notes.cut("- SBI: GNPA 1.8% (Q2 FY27 results). Let me check PNB next.\n- PNB: GNPA 3.2%.")
    assert n == 1 and mid == "- SBI: GNPA 1.8% (Q2 FY27 results).\n- PNB: GNPA 3.2%."


def test_real_answers_are_never_taken_for_notes():
    real = [
        "TCS has a P/E of 29.4 (TTM, 17 Dec 2026).",
        "Long-term gains above ₹1.25 lakh a year are taxed at 12.5%.",
        "Let's look at three ratios that show how a bank earns: CASA, net interest margin and cost to income.",
        "Let me explain how a CASA ratio works: it is the share of a bank's deposits held in current and savings accounts.",
        "NSE's website timed out on 24 Feb 2021 and trading stopped for nearly four hours.",
        "| Bank | CASA |\n|---|---|\n| ICICI | 38.1% |",
        service.ran_out([("get_company_card", {"symbol": "SBIN"})]),
        service.WITHDRAWN,
        "Revenue grew 8% to ₹64,259 Cr.\n\n" + service.CUT_SHORT,
        "Revenue grew 8% to ₹64,259 Cr.\n\n" + service.INCOMPLETE,
    ]
    for t in real:
        assert not notes.only_note(t) and not notes.found(t) and notes.cut(t) == (t.strip(), 0), t
    assert not notes.only_note("") and not notes.found("")


def test_a_note_is_no_answer_for_the_engine_ladder():
    assert engines.no_answer({"text": Q6, "stop": "end_turn"}) == "working_note"
    assert engines.no_answer({"text": Q5, "stop": "end_turn"}) == "working_note"
    assert engines.no_answer({"text": Q3, "stop": "end_turn"}) is None
    assert engines.no_answer({"text": "", "stop": "end_turn"}) == "empty"
    assert "working_note" in ladder.REASONS


def test_the_drill_counts_a_note_as_no_answer_and_the_notes_left():
    assert drill.rung_of({"text": Q6, "done": {"engine": "claude"}}) == "none"
    assert drill.rung_of({"text": Q3, "done": {"engine": "claude"}}) == "computed"
    s = drill.summarise(["data", "none"], 10.0, 100.0, "2026-12-20", noted=1)
    assert s["workingNotes"] == 1 and s["byRung"] == {"data": 1, "none": 1}


def test_the_answer_check_marks_a_note_down():
    plain = check.fixed_score("The repo rate is 5.75% (RBI, 4 Dec 2026).", None, "x", None, None, [], [])
    noted = check.fixed_score("One last web search for the repo rate. The repo rate is 5.75% (RBI, 4 Dec 2026).", None, "x", None, None, [], [])
    assert "holds a working note or planning text" in noted["notes"] and noted["score"] <= plain["score"] - 50


def test_the_scorecard_counts_notes_with_a_target_of_zero():
    failed = {"total": 2, "reason:working_note": 2, "rung:standin": 1, "rung:data": 1, "notes_cut": 3, "notes_cut_answers": 2}
    r = SC.unanswered_row(failed, 1, {"day": "2026-12-20", "asked": 40, "useful": 40, "usefulPct": 100.0, "byRung": {"data": 40}, "workingNotes": 0})
    assert r["numbers"]["workingNotes"] == {"fellToNextRung": 2, "sentencesCut": 3, "answersCut": 2, "drillShown": 0}
    assert r["status"] == "met" and any("2 replies were only a working note" in x and "3 planning sentences were cut from 2 answers" in x
                                        for x in r["lines"])
    assert r["numbers"]["byReason"] == {"working_note": 2}                 # the cut sentences are not failures
    bad = SC.unanswered_row({}, 1, {"day": "2026-12-20", "asked": 40, "useful": 40, "usefulPct": 100.0, "byRung": {"data": 40}, "workingNotes": 1})
    assert bad["status"] == "short" and bad["numbers"]["workingNotes"]["drillShown"] == 1


# ------------------------------------------------------------------------------------------------------------------ through POST /api/ask
@pg
async def test_a_reply_that_is_only_a_working_note_falls_to_finlits_own_data(app):
    enable(app, FakeClient([{"text": [Q6]}]))
    m = await signed_in(app, "wn1-866@example.com", plan="gold")
    _, ev = await ask(m, "What are the gross NPAs of SBI and PNB?")
    done = ev[-1][1]
    assert ev[-1][0] == "done" and done["reason"] == "working_note" and done["fallback"] in ("data", "have") and done["engine"] == "finlit-data"
    shown = texts(ev)
    assert shown.strip() and "timed out" not in shown and not notes.found(shown)
    got = await failed_today(app)
    assert got["reason:working_note"] == 1 and got["total"] == 1 and got.get("rung:none", 0) == 0


@pg
async def test_the_stand_in_engine_answers_after_a_working_note(app):
    from test_ask_engine import OAClient
    from finlit.ask import writercheck
    app.state.settings = __import__("dataclasses").replace(app.state.settings, anthropic_api_key="sk-test", openai_api_key="sk-oa")
    ask_api._clients["sk-test"] = FakeClient([{"text": [Q5]}])
    engines._openai_clients["sk-oa"] = OAClient([{"text": ["P/E is the share price divided by the earnings per share over the last four quarters."]}])
    engines._cfg.update(value={**engines.DEFAULT, "mode": "claude", "fallback": True, "order": ["claude", "openai", "perplexity"]}, at=1e12)
    try:
        m = await signed_in(app, "wn2-866@example.com", plan="gold")
        _, ev = await ask(m, "What is P/E?")
        done = ev[-1][1]
        assert done["engine"] == "openai" and done["fallback"] == "standin" and done["reason"] == "working_note"
        # WRITER #2724 (the coordinator, 27 Dec 2026): nothing FinLit holds was read, so the writer check's general path labels the
        # explanation as general, not FinLit's
        assert texts(ev) == "P/E is the share price divided by the earnings per share over the last four quarters.\n\n" + writercheck.GENERAL_LABEL
        assert (await failed_today(app))["reason:working_note"] == 1
    finally:
        engines._cfg.update(at=0.0)


@pg
async def test_planning_text_in_a_whole_answer_is_cut_and_counted_apart(app, monkeypatch):
    # WRITER #2724: the writer reads the repo rate it states (6.00% on 4 Dec 2026) from FinLit's economy data first
    _reads(monkeypatch, "get_india_economy", {"text": "The RBI raised the repo rate by 0.5 percentage points to 6.00% on 4 Dec 2026 "
                                                      "(monetary policy statement)."})
    enable(app, FakeClient([{"tools": [("get_india_economy", {"topic": "repo rate"})]}, {"text": [Q3]}]))
    m = await signed_in(app, "wn3-866@example.com", plan="gold")
    _, ev = await ask(m, "How does a repo rate rise affect bank margins?")
    shown = texts(ev)
    assert "One last web search" not in shown and "6.00% on 4 Dec 2026" in shown and not notes.found(shown)   # the held figure (#2724)
    assert ev[-1][0] == "done" and not ev[-1][1].get("fallback")
    got = await failed_today(app)
    assert got.get("notes_cut") == 1 and got.get("notes_cut_answers") == 1 and "total" not in got


# ------------------------------------------------------------------------- the owner's signed-in check of 21 Dec 2026: no "earlier answer"
ULTRATECH = ("UltraTech added 12 MTPA of grey cement capacity in FY26, according to its investor presentation (p.6, 24 Oct 2026). "
             "My earlier answer cited this remark as p.5; the correct page is p.6.\n\nSources: UltraTech investor presentation, 24 Oct 2026, p.6")
NIM = ("1. Why the earlier answer changes\nMy earlier answer named RBL without establishing it was the highest; that was incorrect.\n"
       "2. The highest net interest margin\nAU Small Finance Bank reported the highest NIM among the banks FinLit holds: 5.9% in Jul–Sep 2026.")


def test_a_correction_about_an_earlier_answer_is_cut_and_the_answer_kept():
    text, n = notes.cut(ULTRATECH)
    assert n == 1 and "earlier answer" not in text and "correct page" not in text and text.startswith("UltraTech added 12 MTPA") and "p.6" in text
    text, n = notes.cut(NIM)
    assert n == 2 and "earlier" not in text and "incorrect" not in text and "AU Small Finance Bank reported the highest NIM" in text
    assert notes.found(ULTRATECH) and notes.found(NIM) and not notes.found(text)


def test_sentences_that_only_sound_like_a_correction_are_kept():
    for s in ("The first draft of the policy was released in 2024.", "Update: RBI cut the repo rate to 5.25%.",
              "The previous reply from management was cautious.", "Margins were higher than in the earlier quarter.",
              "In its earlier answers to analysts, management guided for 8% growth.", "The company corrected its FY25 figures in the annual report."):
        assert notes.kind(s) == "substance", s


def test_every_rewrite_request_says_the_member_never_saw_the_first_answer():
    assert "never saw the first answer" in notes.CLEAN_REWRITE and "earlier answer" in notes.CLEAN_REWRITE
    src = __import__("inspect").getsource(ask_api)
    assert src.count("+ notes.CLEAN_REWRITE}]") == 3          # the summary stance, growth and "not disclosed" rewrites


@pg
async def test_a_correction_never_reaches_the_member(app, monkeypatch):
    # WRITER #2724: the writer reads the filing page that holds the 12 MTPA (p.6) first (every assertion as it was)
    _reads(monkeypatch, "read_company_document", {"symbol": "ULTRACEMCO", "document": "Investor presentation, 24 Oct 2026", "page": 6,
                                                  "text": "UltraTech added 12 MTPA of grey cement capacity in FY26 (investor presentation, 24 Oct 2026, p.6)."})
    enable(app, FakeClient([{"tools": [("read_company_document", {"symbol": "ULTRACEMCO", "page": 6})]}, {"text": [ULTRATECH]}]))
    m = await signed_in(app, "wn4-866@example.com", plan="gold")
    _, ev = await ask(m, "What did UltraTech say about its capacity additions?")
    shown = texts(ev)
    assert "earlier answer" not in shown and "correct page" not in shown and "12 MTPA" in shown and not notes.found(shown)
    assert ev[-1][0] == "done" and not ev[-1][1].get("fallback")


async def test_the_words_before_a_tool_call_are_not_sent_back_as_an_earlier_answer():
    # the owner's NIM case: a first guess written before the calls was cleared from the screen, but the model saw it as its earlier answer
    from test_ask import FakeGateway, RATIOS, collect
    client = FakeClient([{"text": ["RBL Bank had the highest reported NIM: 4.61%."], "tools": [("get_ratios", {"symbol": "tcs"})]},
                         {"text": ["TCS's ROE was 41.2% in FY2026."]}])
    res, events = await collect(client, FakeGateway({"/api/stocks/TCS/ratios": RATIOS}))
    sent = client.calls[1]["messages"][-2]
    assert sent["role"] == "assistant" and [getattr(b, "type", None) for b in sent["content"]] == ["tool_use"]
    assert "RBL" not in str([getattr(b, "text", "") for b in sent["content"]]) and res["text"] == "TCS's ROE was 41.2% in FY2026."
    assert ("replace", {"text": ""}) in events                                       # the cleared words still leave the screen as before
