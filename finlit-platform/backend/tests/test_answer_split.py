"""A company that split, and figures from before the split (ask/answersplit.py; the coordinator, 27 Dec 2026). The figures are made up."""
import copy

import pytest

from finlit.ask import answerabout as A
from finlit.ask import answercompare as C
from finlit.ask import answerdoc as D
from finlit.ask import answerfill as F
from finlit.ask import answerplan as P
from finlit.ask import answersplit as X

ENDS = ["2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]
NAMES = ["Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def fin(sym, rev, op, net, gone, pbt=None):
    rows = {"revenue": rev, "operating_profit": op, "net_profit": net, "net_profit_continuing": [n - g for n, g in zip(net, gone)], "discontinued_profit": gone, "profit_before_tax": pbt or [n - g for n, g in zip(net, gone)],
            "total_income": rev, "total_expenses": [r - o for r, o in zip(rev, op)]}
    return {"meta": {"symbol": sym, "statement": "consolidated"}, "quarterly": {"pl": {"periods": NAMES, "periodEnds": ENDS, "rows": rows}}}


SPLIT = fin("VEDL", [400.0, 410.0, 230.0, 240.0, 250.0, 270.0], [100.0, 110.0, 80.0, 85.0, 90.0, 100.0], [30.0, 20.0, 60.0, 65.0, 55.0, 40.0], [0.0, 0.0, 40.0, 45.0, 25.0, 0.0])


def part(doc, kind):
    return next(b for b in doc["blocks"] if b["kind"] == kind)


def test_a_quarter_that_still_holds_what_left_is_never_the_base():
    doc = F.results("VEDL", "Vedanta", SPLIT)
    text = D.to_text(doc)
    assert D.validate(doc) == [] and "Sep 2025" not in text and "34" not in part(doc, "verdict")["text"]
    assert "separate companies on 1 May 2026; quarters before Dec 2025 still hold them" in part(doc, "scope")["text"] and "quarter before" in text
    line = D.said(part(doc, "verdict")["text"], doc["cells"])
    assert "which held \u20b925 crore from discontinued operations; without them it rose 33.3%" in line          # 30 to 40, and never "fell" alone
    old = F.results("VEDL", "Vedanta", SPLIT, question="Q1 FY26 results")          # a quarter from before the split is answered as it was filed
    assert "Jun 2025" in D.to_text(old) and "still hold" not in D.to_text(old)


def test_another_company_with_a_business_gone_in_between_says_so():
    other = copy.deepcopy(SPLIT)
    other["meta"]["symbol"] = "XYZ"
    scope = part(F.results("XYZ", "Xyz", other), "scope")["text"]
    assert "A business was sold or separated in the Dec 2025 quarter, so the two may not be fully like for like." in scope
    same = fin("XYZ", [100.0] * 6, [20.0] * 6, [10.0, 10.0, 10.0, 10.0, 10.0, 12.0], [0.0] * 6)
    assert "like for like" not in part(F.results("XYZ", "Xyz", same), "scope")["text"]


def test_a_percent_from_next_to_nothing_is_told_in_words():
    f = fin("XYZ", [100.0, 100.0, 100.0, 100.0, 100.0, 130.0], [10.0, 0.2, 10.0, 10.0, 10.0, 12.0], [5.0, 4.0, 5.0, 5.0, 5.0, 6.0], [0.0] * 6)
    doc = F.results("XYZ", "Xyz", f)
    assert D.validate(doc) == [] and "5,900" not in D.to_text(doc) and "up from a very small figure" in D.to_text(doc)
    assert D.change(10.9, 1.0, "p", "s1")["unit"] == "pct" and D.change(11.0, 1.0, "p", "s1")["unit"] == "text"


def test_the_line_names_the_other_company_and_leads_to_its_page():
    doc = F.results("TMCV", "Tata Motors Commercial Vehicles", fin("TMCV", [100.0] * 6, [20.0] * 6, [10.0] * 5 + [12.0], [0.0] * 6))
    out = X.told(doc, "TMCV")
    assert "Cars and Jaguar Land Rover are a separate listed company, Tata Motors Passenger Vehicles." in part(out, "scope")["text"]
    assert out["links"] == {"Tata Motors Passenger Vehicles": "/stocks/TMPV"} and D.validate(D.with_sources(out)) == []
    assert part(out, "followups")["items"][0]["text"] == "How were Tata Motors Passenger Vehicles' latest results?" and len(part(out, "followups")["items"]) <= 3
    assert X.told(doc, "ITC") is doc and X.told(None, "TMCV") is None


def test_years_across_a_split_are_not_compared():
    year = {"periods": ["FY25", "FY26"], "periodEnds": ["2025-03-31", "2026-03-31"], "rows": {"revenue": [500.0, 900.0], "operating_profit": [50.0, 90.0], "net_profit": [30.0, 40.0]}}
    f = {**fin("TMCV", [100.0] * 6, [20.0] * 6, [10.0] * 5 + [12.0], [0.0] * 6), "yearly": {"pl": year}}
    who = {"symbol": "TMCV", "name": "Tata Motors Commercial Vehicles", "lender": False, "fin": f}
    for make in (A.change, A.overview):
        text = D.to_text(make(who))
        assert "80.0%" not in text and "not like for like" in text
    lately = A.change({**who, "symbol": "NEWCO", "name": "Newco"})          # any other company listed lately: its two years, as they are
    assert D.validate(lately) == [] and "rose 80.0% from FY25 to FY26" in D.to_text(lately)


def test_one_company_s_name_is_never_found_inside_another_s():
    class Side:
        def __init__(self, short, name, told):
            self.short, self.name, self.told = short, name, {"does": {"name": told}}
    sides = [Side("Tata Motors CV", "Tata Motors Commercial Vehicles", "Tata Motors"), Side("Tata Motors PV", "Tata Motors Passenger Vehicles", "Tata Motors Passenger Vehicles")]
    b = {"items": [{"claim": "Tata Motors Passenger Vehicles made a loss; Tata Motors made a profit.", "meaning": "Tata Motors PV: Tata Motors Passenger Vehicles fell."}]}
    C._one_name(b, sides)
    assert b["items"][0] == {"claim": "Tata Motors PV made a loss; Tata Motors CV made a profit.", "meaning": "Tata Motors PV fell."}


@pytest.mark.parametrize("q,want", [("results from Q2 FY26 to Q2 FY27", (9, 2026)), ("Q2 FY27 against Q2 FY26", (9, 2026)), ("Q4 FY26 against Q3 FY26", (3, 2026)), ("Q2 results", (9, None))])
def test_of_two_quarters_named_the_later_one_is_answered(q, want):
    assert F.asked_quarter(q) == want


def test_what_no_document_sets_out_keeps_its_plain_answer():
    for q in ("Give HDFC Bank's net interest margin bridge from Q2 FY26 to Q2 FY27", "What is HDFC Bank's yield on advances and cost of funds?"):
        assert P.not_held(q), q
    assert P.not_held("Compare realisation and cost per tonne for UltraTech, Ambuja and Shree Cement", 3) and not P.not_held("What is UltraTech's EBITDA per tonne?")
    assert not P.not_held("How were HDFC Bank's results?")
