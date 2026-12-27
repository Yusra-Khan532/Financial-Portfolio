"""The "explains" check reads an answer document (the coordinator, 27 Dec 2026): a document and a text are graded on the same points. A source
counts when the block carries one (its badge), wherever it stands; "What it means" and "Context" count by what the blocks hold, never by a
heading; the follow-ups are the document's own list. What a document really lacks still costs the same marks."""
import copy

import pytest

from finlit.ask import answershape as A

FOLLOWUPS = ["What went well and what did not in HDFC Bank's latest results?", "How has HDFC Bank changed over the last five years?",
             "How is HDFC Bank valued against its own history?"]


def _doc():
    """A company overview in the document's own form (blocks, cells, a sources list), as the page draws it."""
    return {
        "v": 1, "type": "overview", "subject": {"kind": "company", "id": "HDFCBANK", "name": "HDFC Bank"}, "private": False,
        "cells": {
            "q.np.by": {"value": 10.8, "unit": "pct", "period": "quarter ended 30 Sep 2026", "basis": "consolidated", "source": "s3", "display": "10.8%"},
            "q.roe.now": {"value": 14.1, "unit": "pct", "period": "last 12 months to Sep 2026", "basis": "consolidated", "source": "s4", "display": "14.1%"},
            "q.pe.now": {"value": 19.4, "unit": "x", "period": "24 Dec 2026", "basis": "consolidated", "source": "s4", "display": "19.4×"},
        },
        "blocks": [
            {"kind": "verdict", "text": "HDFC Bank is India's largest private bank. In the Sep 2026 quarter its net profit rose {q.np.by} on a year earlier.",
             "sources": ["s3"]},
            {"kind": "scope", "text": "HDFC Bank: latest quarter ended 30 Sep 2026; consolidated."},
            {"kind": "keyfigures", "items": [{"name": "Return on equity (ROE), last 12 months", "cell": "q.roe.now"},
                                             {"name": "P/E, as of 24 Dec 2026", "cell": "q.pe.now"}], "sources": ["s4"]},
            {"kind": "points", "title": "What to know first", "items": [
                {"claim": "Net profit rose {q.np.by} on a year earlier.",
                 "meaning": "The bank earned more on the same kind of lending than a year before."},
                {"claim": "HDFC Ltd merged into the bank in July 2023.", "meaning": "Years before FY25 are not like for like."}], "sources": ["s3"]},
            {"kind": "table", "title": "Sep 2026 quarter against a year earlier", "columns": [], "rows": [], "sources": ["s3"]},
            {"kind": "watch", "items": [{"measure": "Whether expenses keep growing faster than income.", "date": "16 Jan 2027"}], "sources": ["s3"]},
            {"kind": "sources", "items": [
                {"id": "s3", "name": "FinLit company report, quarterly results, HDFC Bank", "date": "2026-10-18", "link": "/stocks/HDFCBANK#quarters"},
                {"id": "s4", "name": "FinLit company report, ratios, HDFC Bank", "link": "/stocks/HDFCBANK#ratios"}]},
            {"kind": "followups", "items": [{"text": q} for q in FOLLOWUPS]},
        ],
    }


def _without(doc, *kinds):
    d = copy.deepcopy(doc)
    d["blocks"] = [b for b in d["blocks"] if b["kind"] not in kinds]
    return d


def _block(doc, kind):
    return next(b for b in doc["blocks"] if b["kind"] == kind)


def test_a_whole_document_explains():
    assert A.problems("", doc=_doc()) == []


def test_the_same_document_read_as_plain_words_fails_for_form_alone():
    # what the grader did before: the document's words read as the old text (no "[source]", no headings, no follow-ups)
    words = ("HDFC Bank is India's largest private bank. In the Sep 2026 quarter its net profit rose 10.8% on a year earlier.\n"
             "- Net profit rose 10.8% on a year earlier. The bank earned more on the same kind of lending than a year before.")
    got = A.problems(words)
    assert "the lead line names no source" in got and "no 'What it means'" in got and "no 'Context' (or its reason line)" in got
    assert A.problems(words, doc=_doc()) == []


def test_the_parts_of_a_document():
    p = A.parts_of_doc(_doc())
    assert p.lead.startswith("HDFC Bank is India's largest private bank. In the Sep 2026 quarter its net profit rose 10.8% on a year earlier. [")
    assert "FinLit company report, quarterly results, HDFC Bank" in p.lead and "quarter ended 30 Sep 2026" in p.lead
    assert p.lead_points[0].startswith("Return on equity (ROE), last 12 months: 14.1% [FinLit company report, ratios, HDFC Bank")
    assert p.meaning == ["The bank earned more on the same kind of lending than a year before.", "Years before FY25 are not like for like."]
    assert len(p.context) == 3 and all("[FinLit company report" in c for c in p.context)
    assert p.watch == ["Whether expenses keep growing faster than income. Next: 16 Jan 2027."]
    assert p.followups == FOLLOWUPS


# ---- a source counts when the block carries one, wherever it stands
def test_a_verdict_with_its_badge_names_its_source_and_one_without_does_not():
    assert "the lead line names no source" not in A.problems("", doc=_doc())
    d = copy.deepcopy(_doc())
    del _block(d, "verdict")["sources"]
    assert "the lead line names no source" in A.problems("", doc=d)         # a true miss: the page shows no source for the opening


def test_a_badge_naming_a_source_the_document_does_not_list_is_no_source():
    d = copy.deepcopy(_doc())
    _block(d, "verdict")["sources"] = ["s9"]
    assert "the lead line names no source" in A.problems("", doc=d)


def test_a_quoted_verdict_takes_its_quote_source():
    d = copy.deepcopy(_doc())
    v = _block(d, "verdict")
    del v["sources"]
    v["quoted"] = {"source": "s3", "text": "Net profit rose."}
    assert "the lead line names no source" not in A.problems("", doc=d)


def test_a_context_block_without_a_badge_names_no_source():
    d = copy.deepcopy(_doc())
    del _block(d, "table")["sources"]
    assert any(x.startswith("a context point names no source: Sep 2026 quarter against") for x in A.problems("", doc=d))


def test_a_timeline_item_carries_its_own_source():
    d = _without(_doc(), "points", "table")
    d["blocks"].insert(3, {"kind": "timeline", "items": [{"date": "Jul 2023", "what": "HDFC Ltd merged into the bank.", "source": "s3"},
                                                          {"date": "Oct 2026", "what": "Results for the Sep 2026 quarter.", "source": "s3"}]})
    d["blocks"].insert(3, {"kind": "howtoread", "text": "A merger makes years before it unlike the years after.", "sources": ["s3"]})
    assert A.problems("", doc=d) == []


# ---- "What it means" and "Context" by what the blocks hold
@pytest.mark.parametrize("block", [
    {"kind": "howtoread", "text": "Compare the bank's ROE with its own history and with other private banks.", "sources": ["s4"]},
    {"kind": "definition", "term": "Return on equity", "text": "Profit for the year divided by the shareholders' money in the business.",
     "source": "s4"},
])
def test_a_block_that_says_what_it_means_is_what_it_means(block):
    d = _without(_doc(), "points")
    d["blocks"].insert(2, block)
    assert "no 'What it means'" not in A.problems("", doc=d)


def test_a_key_figure_that_says_what_it_means_is_what_it_means():
    d = _without(_doc(), "points")
    _block(d, "keyfigures")["items"][0]["says"] = "the profit made on each rupee of shareholders' money"
    assert "no 'What it means'" not in A.problems("", doc=d)


def test_a_document_that_never_says_what_it_means_still_loses_the_mark():
    d = copy.deepcopy(_doc())
    for x in _block(d, "points")["items"]:
        del x["meaning"]
    assert "no 'What it means'" in A.problems("", doc=d)


def test_advice_in_a_documents_meaning_is_caught():
    d = copy.deepcopy(_doc())
    _block(d, "points")["items"][0]["meaning"] = "You should buy HDFC Bank now."
    assert "'What it means' reads like advice" in A.problems("", doc=d)


def test_a_document_with_no_fact_beyond_its_lead_has_no_context():
    d = _without(_doc(), "points", "table")
    d["blocks"].insert(2, {"kind": "howtoread", "text": "Compare the bank's ROE with its own history.", "sources": ["s4"]})
    assert "no 'Context' (or its reason line)" in A.problems("", doc=d)


def test_a_reason_line_stands_for_a_missing_context_and_the_limit_line_does_not():
    d = _without(_doc(), "points", "table")
    d["blocks"].insert(2, {"kind": "howtoread", "text": "Compare the bank's ROE with its own history.", "sources": ["s4"]})
    d["blocks"].insert(3, {"kind": "nothold", "text": "This is not advice. FinLit doesn't know your goals.", "sources": ["s3"]})
    assert "no 'Context' (or its reason line)" in A.problems("", doc=d)
    d["blocks"].insert(3, {"kind": "nothold", "text": "No earlier quarter is held to compare.", "sources": ["s3"]})
    assert "no 'Context' (or its reason line)" not in A.problems("", doc=d)


# ---- the follow-ups are the document's own list
def test_a_document_with_no_follow_ups_loses_the_mark():
    assert "0 follow-up questions (2 to 3)" in A.problems("", doc=_without(_doc(), "followups"))


def test_one_follow_up_is_too_few():
    d = copy.deepcopy(_doc())
    _block(d, "followups")["items"] = [{"text": FOLLOWUPS[0]}]
    assert "1 follow-up questions (2 to 3)" in A.problems("", doc=d)


def test_the_documents_own_list_comes_before_the_chips_sent_apart():
    d = copy.deepcopy(_doc())
    _block(d, "followups")["items"] = [{"text": FOLLOWUPS[0]}]
    assert "1 follow-up questions (2 to 3)" in A.problems("", FOLLOWUPS, doc=d)
    assert A.problems("", FOLLOWUPS, doc=_without(_doc(), "followups")) == []      # none in the document: the chips sent apart


def test_a_follow_up_that_invites_a_judgement_is_caught_in_a_document_too():
    d = copy.deepcopy(_doc())
    _block(d, "followups")["items"][2] = {"text": "Is HDFC Bank expensive?"}
    assert "invites a judgement: Is HDFC Bank expensive?" in A.problems("", doc=d)


# ---- dates and the watch items
def test_a_figure_typed_into_the_verdict_without_a_date_is_caught_and_a_cells_figure_is_dated_by_its_cell():
    assert "the lead line's figure has no date" not in A.problems("", doc=_doc())
    d = copy.deepcopy(_doc())
    _block(d, "verdict")["text"] = "HDFC Bank's net profit rose 10.8% on a year earlier."
    assert "the lead line's figure has no date" in A.problems("", doc=d)


def test_a_watch_item_without_a_date_has_no_dated_event():
    d = copy.deepcopy(_doc())
    del _block(d, "watch")["items"][0]["date"]
    assert any(x.startswith("'What to watch' no dated event") for x in A.problems("", doc=d))


# ---- the same points for a document and a text
def test_a_text_and_a_document_holding_the_same_things_get_the_same_problems():
    text = A.render(A.Parts(lead="HDFC Bank's net profit rose 10.8% in the Sep 2026 quarter [FinLit company report, quarterly results].",
                            meaning=[], context=["Net profit rose 10.8% on a year earlier [FinLit company report, quarterly results]."]))
    d = copy.deepcopy(_doc())
    for x in _block(d, "points")["items"]:
        del x["meaning"]
    d = _without(d, "watch", "keyfigures")
    assert set(A.problems(text, FOLLOWUPS)) == set(A.problems("", doc=d)) == {"no 'What it means'"}


def test_report_reads_the_document_the_answer_carries():
    done = {"engine": "doc", "followups": [], "doc": _doc()}
    assert A.report("HDFC Bank is India's largest private bank.", done) == {"ok": True, "missing": []}
    done["check"] = {"doc": _without(_doc(), "followups")}
    del done["doc"]
    assert A.report("HDFC Bank is India's largest private bank.", done)["missing"] == ["0 follow-up questions (2 to 3)"]


def test_a_text_answer_is_read_as_before():
    assert A.doc_of({"engine": "card"}) is None and A.doc_of({"doc": "not a document"}) is None
    text = "HDFC Bank's net profit rose 10.8% in the Sep 2026 quarter."
    assert A.report(text, {"engine": "card"})["missing"][0] == "the lead line names no source"


# ---- the graders' text of a document, and the run that keeps the document
def test_the_graders_text_of_a_document_is_the_house_shape_with_its_badges():
    t = A.doc_text(_doc())
    lines = t.split("\n")
    assert lines[0] == A.parts_of_doc(_doc()).lead
    assert "1. What it means" in lines and "2. Context" in lines and "3. What to watch" in lines
    assert lines[-1] == "Sources: FinLit company report, quarterly results, HDFC Bank; FinLit company report, ratios, HDFC Bank"
    assert A.problems(t, FOLLOWUPS) == A.problems("", doc=_doc()) == []          # the same points, read either way


def test_the_banks_code_checks_find_the_documents_sources_and_dates():
    from finlit.ask import bankcheck
    plain = ("HDFC Bank is India's largest private bank. In the Sep 2026 quarter its net profit rose 10.8% on a year earlier.\n\n"
             "- Return on equity (ROE), last 12 months: 14.1%\n\nSources\n1. FinLit company report, quarterly results, HDFC Bank, 18 Oct 2026")
    before, after = bankcheck.measures(plain), bankcheck.measures(A.doc_text(_doc()))
    assert before["cited"] is False and before["datedShare"] < 1                  # the document's words read as the old text
    assert after["cited"] is True and after["datedShare"] == 1.0


def test_a_document_that_lists_no_source_still_names_none():
    from finlit.ask import bankcheck
    d = _without(_doc(), "sources")
    assert bankcheck.measures(A.doc_text(d))["cited"] is False
    assert "the lead line names no source" in A.problems("", doc=d)


class _Resp:
    def __init__(self, lines):
        self._lines = lines

    async def aiter_lines(self):
        for x in self._lines:
            yield x


def test_the_run_keeps_the_document_its_answer_sends():
    import asyncio
    import json
    from finlit.ask import check
    lines = ["event: text", 'data: {"text": "HDFC Bank is India\'s largest private bank."}', "",
             "event: doc", "data: " + json.dumps(_doc()), "", "event: done", 'data: {"check": {"engine": "doc"}}', ""]
    got = asyncio.run(check.read_stream(_Resp(lines)))
    assert got["doc"] == _doc() and got["text"] == "HDFC Bank is India's largest private bank." and got["done"] == {"check": {"engine": "doc"}}
    no_doc = asyncio.run(check.read_stream(_Resp(lines[:3] + lines[6:])))
    assert no_doc["doc"] is None
    odd = asyncio.run(check.read_stream(_Resp(["event: doc", 'data: {"text": "no blocks"}', ""])))
    assert odd["doc"] is None
