"""One part of a company, from FinLit's own reports (ask/answerreport.py): its order book, its US business, its market share."""
import pytest
from test_answer_fill import block

from finlit.ask import answerdoc as D
from finlit.ask import answerplan as P
from finlit.ask import answerreport as R
from finlit.ask import companywords as W

SUN = "How did Sun Pharma's US business do in the latest year, and why does it matter?"
LT = "Summarise Larsen & Toubro's order book and what it says about the next two years."


def of(sym, name, q, levels=("free", "paid"), **more):
    return R.company({"symbol": sym, "name": name, "words": W.company_words(sym, levels), **more}, q)


def first(doc):
    return D.said(block(doc, "verdict")["text"], doc["cells"])


@pytest.mark.parametrize("sym, name, q, start", [
    ("SUNPHARMA", "Sun Pharmaceutical Industries", SUN,          # the coordinator, 28 Dec 2026, point 10: the year asked is not held, said first, then the quarter
     "FinLit doesn't hold Sun Pharma's US sales for the full year. In Jul\u2013Sep 2026 they fell 8.2% in dollars, to $455 million; its sales of medicines in India rose 17.3%. FinLit holds no reason for the fall."),
    ("LT", "Larsen & Toubro", LT, "Larsen & Toubro's order book of \u20b98,53,514 crore is 3.0 times its FY26 sales"),
    ("INFY", "Infosys", "What is Infosys' guidance?", "On 23 Oct 2026 Infosys cut its FY27 growth guidance to 1\u20132% from 1.5\u20133%."),
    ("MARUTI", "Maruti Suzuki India", "What is Maruti's market share?", "Maruti Suzuki India is India's largest carmaker, with 40.2%")])
def test_line_one_answers_in_the_report_s_own_words_and_every_figure_keeps_its_source(sym, name, q, start):
    doc = of(sym, name, q)
    assert D.validate(doc) == [] and first(doc).startswith(start)
    names = {s["id"]: s for s in block(doc, "sources")["items"]}
    assert all(c["source"] in names and c["period"] for c in doc["cells"].values()) and all(s["name"].startswith("FinLit Learn: ") and s["date"] for s in names.values())
    assert not any(p["claim"].startswith(("They ", "Their ", "Among them")) or ".." in p["claim"] for p in block(doc, "points")["items"])


def test_the_order_book_is_set_beside_a_year_s_sales_when_both_are_held():
    from test_answer_about import HELD
    doc = of("LT", "Larsen & Toubro", LT, fin=HELD["RELIANCE"]["fin"])                       # any company's quarters: the arithmetic is what is tested
    years = doc["cells"]["years"]
    assert D.validate(doc) == [] and doc["cells"]["book"]["value"] == 853514.0 and years["value"] == round(853514.0 / doc["cells"][years["derived"]["inputs"][1]]["value"], 1)


def test_two_counts_of_the_orders_from_abroad_and_neither_is_told():
    said = D.to_text(of("LT", "Larsen & Toubro", LT))
    assert "60%" not in said and "63%" not in said and "54%" in said


def test_nothing_held_or_not_opened_by_the_plan_gives_no_document():
    assert of("BAJFINANCE", "Bajaj Finance", "Explain Bajaj Finance's asset quality") is None                 # no figure in the reports, and no statements read here
    assert of("SUNPHARMA", "Sun Pharma", SUN, levels=()) is None and of("SUNPHARMA", "Sun Pharma", "Tell me about Sun Pharma") is None


def test_the_plan_sends_only_such_a_question_here():
    def typ(q):
        return (P.plan(q, ["company"], named=1) or {}).get("type")
    assert typ(SUN) == typ(LT) == "report"
    assert typ("Tell me about Larsen & Toubro") == "overview" and typ("Why has Dixon's margin been so low?") == "measure" and typ("How were L&T's latest results?") == "results"


BAJ = "Explain Bajaj Finance's asset quality over the last five quarters in plain language."


def test_a_lender_s_missing_bad_loans_are_said_first_and_what_is_held_stands_under_it():
    from test_answer_fill import FIVE
    doc = of("BAJFINANCE", "Bajaj Finance", BAJ, lender="nbfc", fin=FIVE["BAJFINANCE"])
    assert D.validate(doc) == [] and first(doc).startswith("FinLit hasn't read Bajaj Finance's bad-loan figures for the last five quarters yet")
    assert "\u20b96,266 crore in Sep 2026, against \u20b94,875 crore a year earlier" in first(doc)
    assert len(block(doc, "table")["rows"]) == 5 and "3.42%" not in D.to_text(doc)
    assert of("BAJFINANCE", "Bajaj Finance", BAJ, lender=False, fin=FIVE["BAJFINANCE"]) is None


def test_not_held_is_never_said_of_a_figure_that_is_held():
    from test_answer_fill import FIVE
    from test_writer_company_block import BANK_REG
    held = {**BANK_REG, "symbol": "BAJFINANCE", "company": {**BANK_REG["company"], "symbol": "BAJFINANCE", "kpis": {"gnpa": [
        {"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": 1.2, "valueText": "1.20%", "status": "filed", "document": {"kind": "Investor presentation", "filed": "2026-10-22", "page": 8}}]}}}
    assert of("BAJFINANCE", "Bajaj Finance", BAJ, lender="nbfc", fin=FIVE["BAJFINANCE"], registry=held) is None
