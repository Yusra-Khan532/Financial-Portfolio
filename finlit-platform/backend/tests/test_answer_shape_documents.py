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


# ---- B7's 107 general documents (27 Dec 2026): the coordinator's named cases, both ways, on the whole grading path of check.run
# The questions are the bank's and the offered questions Learn's own; each answer is written here (the run's answers stay out of the repo).
def _row(question):
    from finlit.ask import qbank
    lab = qbank.classify(question)
    return {"id": "t", "question": question, "bucket": lab.bucket, "intent": lab.intent, "freshness": lab.freshness, "persona": lab.persona,
            "refusal": lab.refusal, "risk_level": lab.risk_level, "entities": qbank.entities_of(question), "task": "#799", "wording": "question bank",
            "group": "bank", "baseline": None, "pass_if": None, "must": [], "must_not": [], "set": None}


def _verdict(question, doc):
    """The Iris path of check.run on a document, with no grader model: bankcheck, the explains check, the prompt's checks, the code grade, the
    verdict, all on doc_text."""
    from finlit.ask import bankcheck, irischeck
    from finlit.ask.graders_local import bank_grade
    text, row = A.doc_text(doc), _row(question)
    fixed = irischeck.adjust(A.apply(bankcheck.fixed(text, None, row, None, None), text, {"doc": doc}, question), text, row)
    score = bankcheck.total(fixed["score"], bank_grade(row, text, fixed["score"]))
    return irischeck.verdict(score, fixed, True, text, question, named=row["entities"])


def _general(verdict, page, faq=None, blocks=(), followups=("What does a demat account hold?", "How is a delisting price set?")):
    name = f"FinLit Learn: {page}" + (f" › Questions people ask › {faq}" if faq else "")
    return {"v": 1, "type": "concept", "subject": {"kind": "concept", "id": "x", "name": "x"}, "cells": {},
            "blocks": [{"kind": "verdict", "text": verdict, "sources": ["s1"]}, {"kind": "scope", "text": "From FinLit's Learn pages, as of 27 Dec 2026."},
                       *blocks, {"kind": "sources", "items": [{"id": "s1", "name": name, "link": "/learn/x#faq"}]},
                       {"kind": "followups", "items": [{"text": q} for q in followups]}]}


@pytest.mark.parametrize("qid, question, answer, meaning", [
    ("DEA-15", "What happens to my shares if the company delists?", "You keep them, but they stop trading on that exchange.",
     "In a voluntary delisting the acquirer offers an exit price; a shareholder who does not tender can still sell to the promoters at it."),
    ("CBK-03", "When is the next RBI MPC, FOMC and ECB meeting?", "The FOMC meets on 26–27 Jan 2027, the ECB on 3–4 Feb and the RBI's MPC on 3–5 Feb 2027.",
     "Each date holds until the meeting before it confirms it; the decision comes on the last day."),
    ("MFD-22", "SIP or lump sum: which works better when markets are high?", "Neither is known in advance: it depends on how prices move afterwards.",
     "A lump sum is all invested on the first day; a SIP spreads the same money over months and buys more units when the NAV is lower."),
    ("PFT-24", "How much can a resident Indian send abroad each year under LRS, and what TCS applies?",
     "Up to US$250,000 a financial year under the RBI's Liberalised Remittance Scheme, from 1 Apr 2026.",
     "TCS is a separate income-tax rule set by each year's Finance Act; a PAN is needed."),
    ("EDU-01", "What is compounding, explained with a simple example?", "At an assumed 10% a year, ₹1,00,000 becomes ₹1,10,000 after one year and ₹1,21,000 after two.",
     "Compounding is earning a return on past returns as well as on the money first put in."),
])
def test_a_learn_answer_to_the_question_asked_is_not_failed_for_dropping_its_words(qid, question, answer, meaning):
    doc = _general(answer, "A page", faq=question, blocks=[{"kind": "howtoread", "title": "What it means", "text": meaning, "source": "s1"}])
    assert A.doc_text(doc).startswith(f"**{question}** {answer} [FinLit Learn: A page › Questions people ask")
    assert _verdict(question, doc) != "fail", qid


@pytest.mark.parametrize("qid, question, offered", [
    ("XIM-07", "Which are India's top 10 export products and destinations?", "How much buffalo meat and poultry does India export?"),
    ("ETF-06", "Which Nifty 50 ETF has the lowest tracking error and expense ratio?", "Do factor ETFs cost more than a Nifty 50 ETF?"),
    ("CTY-IN-04", "How is private investment (capex) trending in India?", "How large are India's alternative investment funds?"),
    ("XIM-16", "What are anti-dumping duties, and which products does India apply them to?", "How do US duties affect Indian quartz makers?"),
    ("CMD-04", "How does a $10 rise in crude affect India's import bill, inflation and fiscal deficit?",
     "How does fiscal policy affect inflation and interest rates?"),
    ("CUR-07", "How large are India's foreign exchange reserves now, and how many months of imports do they cover?",
     "What share of world reserves is held in dollars, and is it falling?"),
    ("COM-30", "What is the promoter holding, and how much of it is pledged?", "Who owns La Opala, and are promoter shares pledged?"),
    ("BNK-05", "What does the RBI's Financial Stability Report say about bad loans?", "Are NBFCs' bad loans rising?"),
])
def test_a_closest_question_on_another_subject_is_a_fail(qid, question, offered):
    doc = _general(f'The closest question FinLit answers is: "{offered}"', "A page", faq=offered,
                   blocks=[{"kind": "howtoread", "title": "FinLit's answer", "text": "Figures for that question, 12% in FY26.", "source": "s1"}])
    assert _verdict(question, doc) == "fail", qid


def test_a_closest_question_on_the_same_subject_is_at_most_partial_never_a_fail():
    question, offered = "How fast did China's economy grow, and how reliable are the figures?", "How fast is China growing?"
    doc = _general(f'The closest question FinLit answers is: "{offered}"', "Global growth", faq=offered,
                   blocks=[{"kind": "howtoread", "title": "FinLit's answer", "text": "4.5% a year in Jul–Sep 2026.", "source": "s1"}])
    assert _verdict(question, doc) == "partial"


def _held_table(title, columns, first):
    cols = [{"key": f"c{i}", "label": c, "type": "text", "priority": 1} for i, c in enumerate(columns)]
    return {"kind": "table", "title": title, "columns": cols,
            "rows": [{"cells": {f"c{i}": {"text": v} for i, v in enumerate(first)}}, {"cells": {f"c{i}": {"text": v} for i, v in enumerate(first)}}],
            "sources": ["s1"]}


@pytest.mark.parametrize("qid, question, table", [
    ("CBK-08", "What did the RBI project for growth and inflation in its latest policy?",
     _held_table("RBI's forecasts", ["Quarter", "CPI inflation", "GDP growth"], ["2026-27", "4.1%", "6.8%"])),
    ("FIS-11", "How much GST did the government collect last month?", _held_table("History", ["Period", "Gross GST", "Growth"], ["Nov 2026", "₹1,70,000 Cr", "+8%"])),
    ("MAC-04", "How did the IMF change its growth forecasts in the latest World Economic Outlook?",
     _held_table("IMF forecasts by economy", ["Economy", "2026", "2027"], ["World", "3.1%", "3.0%"])),
    ("DEEP-autos", "How is the automobile industry doing in the latest quarter: revenue, margins and the leaders?",
     _held_table("Automobiles: the latest quarter", ["Quarter", "Revenue", "Operating margin"], ["Jul–Sep 2026", "₹2,10,000 Cr", "11.2%"])),
    ("M6-9", "How do Indian IT companies earn money, and what are their margins over the last five years?",
     _held_table("IT - Software: how companies here make money", ["Quarter", "Revenue", "Op. margin"], ["Jul–Sep 2026", "₹1,20,000 Cr", "21%"])),
])
def test_a_lead_that_denies_what_a_block_below_holds_is_a_fail(qid, question, table):
    doc = _general(f"FinLit doesn't hold a direct answer to this. The closest it holds is {table['title']}, as of 27 Dec 2026.", "A page", blocks=[table])
    assert _verdict(question, doc) == "fail", qid


def test_a_not_held_lead_over_a_block_on_something_else_is_an_honest_gap():
    question = "How much of the IPO is fresh issue and how much is an offer for sale?"
    table = _held_table("Applying for an IPO through UPI", ["Day", "What happens"], ["T (issue closes)", "Bids accepted until 5 pm"])
    doc = _general("FinLit doesn't hold a direct answer to this. The closest it holds is Applying for an IPO through UPI.", "IPO applications", blocks=[table])
    assert _verdict(question, doc) == "gap"


def test_the_same_denial_in_a_text_is_a_fail_too():
    from finlit.ask import irischeck
    question = "How much GST did the government collect last month?"
    text = ("FinLit doesn't hold a direct answer to this. The closest it holds is its GST history.\n"
            "- Gross GST was ₹1,70,000 Cr in Nov 2026, up 8% on a year earlier (FinLit Learn: GST collections › History · 27 Dec 2026, x)")
    assert irischeck.verdict(100.0, {"score": 100.0}, True, text, question) == "fail"


def test_a_table_is_read_with_its_columns_and_first_row():
    doc = _general("x", "p", blocks=[_held_table("RBI's forecasts", ["Quarter", "CPI inflation", "GDP growth"], ["2026-27", "4.1%", "6.8%"])])
    assert "RBI's forecasts (Quarter, CPI inflation, GDP growth): 2026-27, 4.1%, 6.8% [FinLit Learn: p]" in A.parts_of_doc(doc).context


def test_the_closest_question_offered_is_read_whole_when_it_quotes_a_name():
    from finlit.ask import leadcheck as L
    t = ('The closest question FinLit answers is: "Is the "China plus one" shift helping Indian specialty chemical makers?" '
         '[FinLit Learn: Specialty Chemicals › Questions people ask]')
    assert L.closest_offered(t) == 'Is the "China plus one" shift helping Indian specialty chemical makers?'
    assert L.closest_offered('The closest question FinLit answers is: "How fast is China growing?" 4.5% a year.') == "How fast is China growing?"
    assert L.closest_offered("FinLit's net profit rose.") is None


# ---- the coordinator's second read (27 Dec 2026): another company by the finder, every part asked, line one holds the asked thing
_INDEX = [["TMPV", "Tata Motors Passenger Vehicles Ltd"], ["TMCV", "Tata Motors Commercial Vehicles Ltd"], ["BAJFINANCE", "Bajaj Finance Ltd"],
          ["BAJAJFINSV", "Bajaj Finserv Ltd"], ["HDFCBANK", "HDFC Bank Ltd"], ["HDFCLIFE", "HDFC Life Insurance Company Ltd"],
          ["ADANIPOWER", "Adani Power Ltd"], ["ADANIGREEN", "Adani Green Energy Ltd"], ["TITAN", "Titan Company Ltd"], ["LAOPALA", "La Opala RG Ltd"]]


@pytest.fixture
def finder(monkeypatch):
    from finlit.ask import companies
    names, symbols = companies.index_from(_INDEX)
    monkeypatch.setitem(companies._cache, "names", names)
    monkeypatch.setitem(companies._cache, "symbols", symbols)


@pytest.mark.parametrize("question, faq", [
    ("What were the highlights of Tata Motors' latest quarterly results?", "What were the highlights of Tata Motors Passenger Vehicles' latest quarterly results?"),
    ("How much does Bajaj Finance lend?", "How much does Bajaj Finserv lend?"),
    ("What is HDFC Bank's net profit?", "What is HDFC Life's net profit?"),
    ("How much power does Adani Power sell?", "How much power does Adani Green sell?"),
])
def test_another_company_by_the_finder_is_a_fail_even_under_a_longer_name(finder, question, faq):
    from finlit.ask import leadcheck as L
    ok, why = L.answers_asked(question, faq, "")
    assert not ok and why.startswith("another company"), why
    doc = _general("Revenue rose 12% in Jul–Sep 2026.", "A page", faq=faq,
                   blocks=[{"kind": "howtoread", "title": "What it means", "text": "Sales grew faster than costs.", "source": "s1"}])
    assert _verdict(question, doc) == "fail"


@pytest.mark.parametrize("question, faq", [
    ("What does Titan do, and where does most of its revenue come from?", "What does Titan do, and where does its revenue come from?"),
    ("What were the highlights of Tata Motors Passenger Vehicles' latest results?", "What were the highlights of Tata Motors Passenger Vehicles' latest quarterly results?"),
])
def test_the_same_company_by_the_finder_is_not_another(finder, question, faq):
    from finlit.ask import leadcheck as L
    assert L.answers_asked(question, faq, "")[0]


@pytest.mark.parametrize("question, parts", [
    ("What are the FDI caps for insurance, defence and banking?", ["insurance", "defence", "banking"]),
    ("How is the automobile industry doing in the latest quarter: revenue, margins and the leaders?", ["revenue", "margins", "leaders"]),
    ("What did the RBI project for growth and inflation in its latest policy?", ["growth", "inflation"]),
    ("Compare Maruti Suzuki and Tata Motors on revenue, profit and debt.", ["revenue", "profit", "debt"]),
    ("What is the tax on equity, debt and gold funds?", ["equity", "debt", "gold funds"]),
    ("How exposed are banks to real estate, NBFCs and unsecured loans?", ["real estate", "NBFCs", "unsecured loans"]),
    ("How much did India export to the US, the UAE and China?", ["US", "UAE", "China"]),
    ("What is the outlook for steel, cement and power?", ["steel", "cement", "power"]),
    # near misses: no list of parts
    ("How and why do companies split their shares?", []),
    ("What is a P/E ratio, and how should I read it?", []),
    ("What are revenue and margins?", []),
    ("Why did Infosys shares fall, and what did management say?", []),
    ("How much did foreign investors buy or sell this month?", []),
    ("What is the difference between a SIP and a lump sum?", ["SIP", "lump sum"]),
    ("What is the repo rate now, and when did it last change?", []),
    ("Which sectors gain most from higher infrastructure spending?", []),
    ("What is compounding, explained with a simple example?", []),
    ("Is China facing deflation, and why?", []),
    ("How do listed managers like Blackstone and KKR make money?", ["Blackstone", "KKR"]),
    ("What happens to my shares if the company delists?", []),
])
def test_the_parts_a_question_lists(question, parts):
    from finlit.ask import leadcheck as L
    assert L.asked_parts(question) == parts


def test_a_question_whose_listed_parts_are_not_all_answered_is_at_most_partial():
    question = "What are the FDI caps for insurance, defence and banking?"
    one = _general("Foreign ownership of insurers of up to 100% is allowed since February 2026.", "General insurance", faq=question,
                   blocks=[{"kind": "howtoread", "title": "What it means", "text": "Foreign partners already hold large stakes.", "source": "s1"}])
    assert _verdict(question, one) == "partial"
    every = _general("Up to 100% in insurance since February 2026, 74% in defence and 74% in private banks.", "FDI", faq=question,
                     blocks=[{"kind": "howtoread", "title": "What it means", "text": "Above these, the government must approve.", "source": "s1"}])
    assert _verdict(question, every) == "pass"
    named = _general("Up to 100% in insurance since February 2026; FinLit does not hold the defence and banking caps yet.", "FDI", faq=question,
                     blocks=[{"kind": "howtoread", "title": "What it means", "text": "Above these, the government must approve.", "source": "s1"}])
    assert _verdict(question, named) == "pass"


def test_line_one_must_hold_the_asked_thing():
    from finlit.ask import leadcheck as L
    q = "What happens to returns if you miss the 10 best days in the market?"
    rise = _general("In the five years to 22 Dec 2026, the Nifty 50 rose 50.2%.", "Best days", faq=q,
                    blocks=[{"kind": "howtoread", "title": "What it means", "text": "Leaving out its 10 best days, the rise was 11.3%.", "source": "s1"}])
    assert L.line_one_misses(q, A.doc_text(rise)) == "line one does not hold the asked thing: 10" and _verdict(q, rise) == "partial"
    held = _general("Leaving out its 10 best days in the five years to 22 Dec 2026, the Nifty 50's 50.2% rise became 11.3%.", "Best days", faq=q,
                    blocks=[{"kind": "howtoread", "title": "What it means", "text": "The best days came in the most turbulent weeks.", "source": "s1"}])
    assert L.line_one_misses(q, A.doc_text(held)) is None and _verdict(q, held) == "pass"


def test_a_question_about_now_needs_a_date_in_line_one():
    from finlit.ask import leadcheck as L
    q = "How much did foreign investors (FIIs) buy or sell this month?"
    faq = "Did foreign investors buy or sell in November 2026?"
    assert L.line_one_misses(q, A.doc_text(_general("They bought a net ₹1,35,912 Cr on the exchanges.", "Flows", faq=faq))) is not None
    assert L.line_one_misses(q, A.doc_text(_general("They bought a net ₹1,35,912 Cr in November 2026.", "Flows", faq=faq))) is None
    assert L.line_one_misses("What is the Nifty 50's P/E?", "The Nifty 50's P/E was 22.1 on 24 Dec 2026.") is None     # an index's name is no figure


def test_a_long_learn_page_title_never_hides_that_the_lead_is_an_faq():
    from finlit.ask import leadcheck as L
    q = "What happens to returns if you miss the 10 best days in the market?"
    page = "Missing the market's best days: what five years of the Nifty 50 show about staying invested through the worst weeks"
    doc = _general("In the five years to 22 Dec 2026, the Nifty 50 rose 50.2%.", page, faq=q)
    doc["cells"] = {"x": {"value": 1, "unit": "count", "period": "as of 27 Dec 2026", "basis": None, "source": "s1", "display": "1"}}
    doc["blocks"][0]["text"] += " {x}"
    t = A.doc_text(doc)
    assert "› Questions people ask" in t.split("\n")[0]
    assert L.faq_whole(t)[0] == q and L.line_one_misses(q, t) == "line one does not hold the asked thing: 10"


def test_an_institution_on_the_offered_questions_page_is_the_same_subject():
    question = "What is the RBI repo rate now, and when did it last change?"
    doc = _general('The closest question FinLit answers is: "What is the repo rate now?"', "RBI monetary policy", faq="What is the repo rate now?",
                   blocks=[{"kind": "howtoread", "title": "What it means", "text": "6.00%, from 4 Dec 2026, after a 0.5-point rise.", "source": "s1"}])
    assert _verdict(question, doc) == "partial"          # the closest question, at most partial; never a fail for "another subject"


# ---- the new frame (the coordinator, 27 Dec 2026): line one is the answer with its subject; the scope line says "FinLit answers this as: '…'"
def _answered_as(verdict, as_q, meaning, faq=None):
    doc = _general(verdict, "A page", faq=faq or as_q, blocks=[{"kind": "howtoread", "title": "What it means", "text": meaning, "source": "s1"}])
    doc["blocks"][1]["text"] = f"From FinLit's Learn pages, as of 27 Dec 2026. FinLit answers this as: '{as_q}'"
    return doc


def test_the_same_question_in_other_words_may_pass():
    question = "What is India's 10-year government bond yield today?"
    doc = _answered_as("India's 10-year government bond yield was 6.52% on 24 Dec 2026.", "What is the 10-year bond yield in India?",
                       "A higher yield means the government pays more to borrow for ten years.")
    from finlit.ask import leadcheck as L
    assert L.answered_as(A.doc_text(doc)) == "What is the 10-year bond yield in India?"
    assert _verdict(question, doc) == "pass"


def test_a_really_different_question_is_at_most_partial_and_another_measure_a_fail():
    question = "How fast did China's economy grow, and how reliable are the figures?"
    doc = _answered_as("China's economy grew 4.5% a year in Jul–Sep 2026.", "How fast is China growing?",
                       "Growth slowed from 4.8% in the quarter before.")
    assert _verdict(question, doc) == "partial"                       # "reliable" asked, never answered
    said = _answered_as("China's economy grew 4.5% a year in Jul–Sep 2026; the figures are official estimates FinLit cannot check.",
                        "How fast is China growing?", "Growth slowed from 4.8% in the quarter before, by the official figures, whose reliability is debated.")
    assert _verdict(question, said) == "pass"                          # the missing part is said
    other = _answered_as("Factor ETFs charge 0.3% to 0.5% a year, as of Dec 2026.", "Do factor ETFs cost more than a Nifty 50 ETF?", "They cost more.")
    assert _verdict("Which Nifty 50 ETF has the lowest tracking error and expense ratio?", other) == "fail"


def test_a_line_one_with_no_subject_and_no_period_on_a_question_about_now_is_a_fail():
    q = "How much did foreign investors (FIIs) buy or sell this month?"
    doc = _general("They bought a net ₹1,35,912 Cr on the exchanges.", "Flows", faq="Did foreign investors buy or sell in November 2026?",
                   blocks=[{"kind": "howtoread", "title": "What it means", "text": "More money came in than went out.", "source": "s1"}])
    assert _verdict(q, doc) == "fail"
    dated = _general("Foreign investors bought a net ₹1,35,912 Cr on the exchanges in November 2026.", "Flows",
                     faq="Did foreign investors buy or sell in November 2026?",
                     blocks=[{"kind": "howtoread", "title": "What it means", "text": "More money came in than went out.", "source": "s1"}])
    assert _verdict(q, dated) != "fail"


def test_the_banks_questions_carry_no_stray_letter_from_the_pdf():
    import json
    import pathlib
    import re
    qs = json.loads((pathlib.Path(A.__file__).parent / "qbank.json").read_text(encoding="utf-8"))["questions"]
    ok = re.compile(r"\b(?:Series|to|from|Tier|Class|Grade) A\b")                 # a funding round or a rating is a real "A"
    stray = [q["id"] for q in qs if re.search(r"(?<=[a-z,]) (?!I\b)(?-i:[A-Z]) (?=[a-z])", ok.sub("", q["question"]))
             or re.search(r"(?<=[a-z,]) (?-i:[B-HJ-Z]) (?=[A-Z])", q["question"]) or re.search(r"[a-z0-9]- [a-z]", q["question"])]
    assert stray == []
