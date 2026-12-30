"""Line one of a comparison answers each measure the question names (ask/answercompare.py): the company run of 28 Dec 2026, COM-34 and BNK-07."""
import copy

import pytest
from test_answer_compare import compare, table, verdict, who
from test_writer_company_block import BANK_REG

from finlit.ask import answercompare as C
from finlit.ask import answerdoc as D

BANKS = "Compare them on margin, ROA and asset quality."
ALL = "Compare them on growth, margins and valuation."


def reg(gnpa, nim=None):
    paper = {"kind": "Results filing", "filed": "2026-10-24", "page": 2, "link": "https://example.com/r.pdf"}
    r = copy.deepcopy(BANK_REG)
    held = {"gnpa": ("Gross NPA", gnpa), **({"nim": ("Net interest margin", nim)} if nim else {})}
    r["kpis"] = [{"id": k, "name": n, "unit": "%"} for k, (n, _) in held.items()]
    r["company"]["kpis"] = {k: [{"quarter": "Q2 FY27", "periodEnd": "2026-09-30", "value": v, "valueText": f"{v}%", "status": "filed", "document": paper}] for k, (_, v) in held.items()}
    return r


def lenders(q, a=None, b=None, **more):
    return C.compare([who("HDFCBANK", registry=a, **more), who("BAJFINANCE", registry=b, **more)], q)


def test_each_measure_asked_has_its_clause_in_the_question_s_order():
    other = copy.deepcopy(who("MARUTI"))
    other.update(symbol="OTHER", name="Other Cars", short="Other Cars")
    other["ratios"]["latest"]["pe"]["value"], other["ratios"]["latest"]["revenue_cagr_5y"]["value"] = 12.0, 3.0
    rows = other["fin"]["quarterly"]["pl"]["rows"]
    rows["operating_profit"] = [v and v / 2 for v in rows["operating_profit"]]
    ones = [who("MARUTI"), other]
    doc = C.compare(ones, "Compare them on valuation, growth and margins.")
    v = verdict(doc)
    assert D.validate(doc) == [] and v.index("costs more against a year's profit (") < v.index("sales grew faster over five years (") < v.index("keeps more of each rupee of sales (")
    assert "larger" not in v and D.words_in(v, {}) <= 45
    shown = [r["cells"]["name"]["text"].split(",")[0] for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"] if not r.get("detail")]
    assert {"P/E", "Sales growth", "Operating margin"} <= set(shown)          # what line one names stands in the short view


@pytest.mark.parametrize("q", ["", "Compare them.", "Compare them on valuation.", "Which of the two is bigger?"])
def test_one_measure_or_none_keeps_the_whole_comparison(q):
    assert verdict(compare("MARUTI", "TMPV", question=q)) == verdict(compare("MARUTI", "TMPV"))


def test_a_measure_that_cannot_be_ranked_keeps_the_whole_comparison():
    """One of the two made a loss, so there is no P/E to rank; and different businesses are never ranked."""
    assert "costs more" not in verdict(compare("MARUTI", "TMPV", question=ALL)) and "larger by sales" in verdict(compare("MARUTI", "TMPV", question=ALL))
    assert "keeps more" not in verdict(compare("MARUTI", "HDFCBANK", question=ALL))


def test_bad_loans_stand_in_line_one_when_filed():
    doc = lenders(BANKS, reg(1.24), reg(1.31))
    assert D.validate(doc) == [] and "HDFC Bank has the smaller share of bad loans (1.24%)" in verdict(doc) and "on its assets (" in verdict(doc)
    assert "Return on assets" in table(doc) and "net interest margins for this quarter" in verdict(doc)
    doc = lenders(BANKS, reg(1.24, 3.4), reg(1.31, 9.7))          # each bank's margin is on its own base: told, not ranked
    assert D.validate(doc) == [] and verdict(doc).startswith("Their net interest margins are 3.40% (HDFC Bank) and 9.70% (Bajaj Finance); ") and "FinLit doesn't hold" not in verdict(doc)


def test_what_is_missing_is_named_and_an_unread_registry_is_not_called_empty():
    doc = lenders(BANKS)
    assert D.validate(doc) == [] and "FinLit doesn't hold both companies' net interest margins and bad loans for this quarter." in verdict(doc) and "on its assets (" in verdict(doc)
    doc = lenders(BANKS, registry_broke=True)
    assert D.validate(doc) == [] and "FinLit couldn't read their net interest margins and bad loans just now." in verdict(doc)
    assert "Margins" not in {r.get("group", "").split(",")[0] for b in doc["blocks"] if b["kind"] == "table" for r in b["rows"]}


FOUR = "Compare Maruti Suzuki and Tata Motors: business, growth, profitability and debt."


def test_debt_and_the_business_have_their_part_too():
    """OWN-6: each part asked is answered, one company named once for two of them; five years that are not like for like give way to the quarter."""
    doc = C.compare([who("MARUTI"), who("TMPV")], FOUR)
    v = verdict(doc)
    assert D.validate(doc) == [] and D.words_in(v, {}) <= 45 and v.startswith("Both are listed under Automobiles; ")
    assert "sales grew faster" in v and "Maruti Suzuki keeps more of each rupee of sales (10.0%) and owes less for each rupee of its owners' money." in v


def test_nobody_is_said_to_grow_faster_where_none_grew():
    ones = [who("MARUTI"), who("TMPV")]
    ones = copy.deepcopy(ones)
    for w, v in zip(ones, (-1.0, -4.0)):
        w["ratios"]["latest"]["revenue_cagr_5y"]["value"] = v
        w["fin"]["quarterly"]["pl"]["rows"]["revenue"][-1] /= 10
    assert "grew faster" not in verdict(C.compare(ones, "Compare them on growth and debt."))
