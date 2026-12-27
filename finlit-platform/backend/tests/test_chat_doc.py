"""The document a chat answer cites (finlit/ask/chatdoc.py): figures as cells with ids, sentences to rest on, and the check by id on top."""
from finlit.ask import answerdoc as D
from finlit.ask import answerwords as W
from finlit.ask import chatdoc as CD
from finlit.ask import citecheck as C

BLOCK = {
    "symbol": "SAHYBANK", "name": "Sahyadri Bank Ltd",
    "about": {"text": "Sahyadri Bank lends mostly to small businesses in western Maharashtra.", "source": "Annual report 2025-26, 15 Jun 2026, p.3"},
    "results": {"basis": "standalone", "latest": "Sep 2026", "latestEnd": "2026-09-30", "prior": "Sep 2025", "sameQuarter": True, "priorKind": "year",
                "rows": [{"key": "revenue", "label": "Revenue", "latest": 4210.0, "prior": 3880.0},
                         {"key": "operating_profit", "label": "Operating profit", "latest": 1102.0, "prior": 1150.0},
                         {"key": "net_profit", "label": "Net profit", "latest": 612.0, "prior": 655.0}], "unit": "Cr"},
    "measures": [{"id": "nim", "name": "Net interest margin", "definition": "Net interest income as a share of average interest-earning assets.",
                  "unit": "pct", "latest": {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "valueText": "3.10%", "source": "Investor presentation"},
                  "prior": {"quarter": "Q2 FY26", "periodEnd": "2025-09-30", "valueText": "3.42%", "source": "Investor presentation"}}],
    "dividend": {"text": "Final dividend of Rs 4 a share for FY26, ex-date 14 Jul 2026", "date": "2026-07-14", "next": None, "source": "FinLit company page"},
    "terms": [{"term": "CASA ratio", "meaning": "Current and savings account deposits as a share of total deposits.", "source": "FinLit Glossary"}],
}


def doc():
    return CD.build([BLOCK])


def test_figures_are_cells_with_ids_of_symbol_measure_and_period():
    cells = doc()["cells"]
    assert cells["sahybank.np.q2fy27"]["display"] == "\u20b9612 crore" and cells["sahybank.np.q2fy26"]["period"] == "Q2 FY26"
    assert cells["sahybank.np.q2fy27"]["basis"] == "standalone"
    assert cells["sahybank.np.growth"]["display"] == "\u22126.6%" and cells["sahybank.np.growth.size"]["display"] == "6.6%"
    assert cells["sahybank.opm.q2fy27"]["display"] == "26.2%" and cells["sahybank.opm.q2fy27"]["derived"]["op"] == "share"
    assert cells["sahybank.nim.q2fy27"]["display"] == "3.10%" and cells["sahybank.nim.q2fy26"]["display"] == "3.42%"   # as the filing printed it
    assert all(D.CELL_ID.match(c) for c in cells)


def test_a_symbol_starting_with_a_digit_gets_a_letter_first():
    assert CD.sym_id("3MINDIA") == "s3mindia" and CD.sym_id("M&M") == "mm"


def test_each_figure_s_company_is_its_own_and_the_sentences_are_listed():
    facts = W.facts(doc())
    assert facts["sahybank.np.q2fy27"]["company"] == "SAHYBANK"
    texts = [e["text"] for e in W.evidence(doc())]
    assert texts[0].startswith("Sahyadri Bank lends") and any("Final dividend of Rs 4" in t for t in texts)


def test_a_private_read_leaves_nothing_to_cite():
    d = CD.build([BLOCK], private=True)
    assert d["private"] is True and W.facts(d) == {} and W.evidence(d) == []


def test_the_writer_is_given_every_figure_and_sentence_by_its_id():
    figs, sents = CD.listing(doc())
    assert "{sahybank.np.q2fy27}  \u20b9612 crore, Q2 FY27, standalone" in figs
    assert any(s.startswith("[e1] Sahyadri Bank lends") for s in sents)


def test_lines_on_the_chat_document_are_checked_by_id():
    names = {"SAHYBANK": ["Sahyadri Bank Ltd", "Sahyadri Bank"]}
    right = ["Standalone net profit fell {sahybank.np.growth.size} to {sahybank.np.q2fy27} in Q2 FY27.",
             "Net interest margin was {sahybank.nim.q2fy27}, down from {sahybank.nim.q2fy26} a year earlier.",
             "Sahyadri Bank lends mostly to small businesses in western Maharashtra [e1]."]
    wrong = ["Consolidated net profit was {sahybank.np.q2fy27}.", "Net profit rose {sahybank.np.growth.size}.",
             "Revenue was {sahybank.np.q2fy27} in Q2 FY27."]
    got = C.check_lines(doc(), right + wrong, names)
    assert [bool(x.faults) for x in got] == [False] * 3 + [True] * 3, [x.faults for x in got]
