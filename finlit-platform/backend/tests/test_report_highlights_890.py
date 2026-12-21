"""Task #890 (FinLit AI A14, step b): the Key highlights box, built by code from the night's figures and facts (finlit/learn/highlights.py).
Five to seven figures, each with its period and source; a figure the stores do not hold is left out; fewer than five, no box."""
import asyncio
import json
from pathlib import Path

from finlit.learn import figures, highlights, nightfacts

FACTS = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts"


def stores(doc_id: str):
    f = json.loads((FACTS / f"{doc_id}.json").read_text())
    res = [{"symbol": r["symbol"], "quarters": r["quarters"], "revenue": r["revenue"], "net_profit": r["net_profit"],
            "net_profit_continuing": r["net_profit"], "operating_profit": r.get("operating_profit"), "discontinued": None, "exceptional": None}
           for r in f["results_top"] if len(r.get("quarters") or []) == 5]
    figs = {"as_of": f["as_of"], "group": figures.group_of(f["companies"]), "companies": figures.companies_of(f["companies"])}
    facts = {"measures": f["measures"], "quarter_sums": nightfacts.quarter_sums(res, [])}
    return figs, facts


def test_quarter_and_day_words():
    assert highlights.quarter_words("Sep 2026") == "Jul–Sep 2026"
    assert highlights.quarter_words("Mar 2026") == "Jan–Mar 2026"
    assert highlights.quarter_words("Dec 2025") == "Oct–Dec 2025"
    assert highlights.quarter_words("Feb 2026") == "Dec 2025–Feb 2026"
    assert highlights.quarter_words("FY26") == "FY26"
    assert highlights.day_words("2026-12-17") == "17 Dec 2026"


def test_banks_box_has_seven_figures_each_with_period_and_source():
    figs, facts = stores("A-I-financial-services--banks")
    items = highlights.build(figs, facts, "all")
    assert 5 <= len(items) <= 7
    assert [i["key"] for i in items] == ["size", "top5", "revenue", "profit", "pe", "rose", "book"]
    for i in items:
        assert i["label"] and i["value"] and i["period"] and i["source"]
    by = {i["key"]: i for i in items}
    assert by["revenue"]["label"] == "Interest earned in the latest quarter"
    # the report's own written figures: ₹6,27,938 Cr of interest at the 24 largest, +12.1%; profit ₹1,22,534 Cr, +22.0% (Jul–Sep 2026)
    assert by["revenue"]["value"] == "₹6,27,938 Cr, +12.1% on a year earlier"
    assert by["profit"]["value"] == "₹1,22,534 Cr, +22.0% on a year earlier"
    assert by["revenue"]["period"] == "Jul–Sep 2026, the 24 largest with five quarters of results"
    assert by["size"]["value"].startswith("41 companies, ₹")
    assert by["size"]["period"] == "Prices of 17 Dec 2026"


def test_a_non_lender_gets_revenue_and_no_below_book_line():
    figs, facts = stores("A-I-construction-materials--cement-cement-products")
    items = highlights.build(figs, facts, "")
    keys = [i["key"] for i in items]
    assert "book" not in keys and keys[2] == "revenue"
    assert items[2]["label"] == "Revenue in the latest quarter"


def test_a_figure_not_held_is_left_out_and_fewer_than_five_means_no_box():
    figs, facts = stores("A-I-construction-materials--cement-cement-products")
    # without the night's facts a non-lender has four figures; the median 1-year return fills the fifth place (launch check, 21 Dec 2026)
    items = highlights.build(figs, None, "")
    assert [i["key"] for i in items] == ["size", "top5", "pe", "rose", "median_ret"]
    m = figs["group"]["median_return_1y"]
    assert items[-1]["value"] == (f"+{m:.1f}%" if m >= 0 else f"−{abs(m):.1f}%") and "₹100 Cr or more" in items[-1]["period"]
    no_med = dict(figs, group=dict(figs["group"], median_return_1y=None))
    assert highlights.build(no_med, None, "") == []                     # still four: not enough for a box
    assert highlights.build(None, None, "") == []
    items = highlights.build(figs, {"quarter_sums": None}, "all")       # a lender without facts: size, top5, pe, rose, book (five: no fill-in)
    assert [i["key"] for i in items] == ["size", "top5", "pe", "rose", "book"]
    full = highlights.build(*stores("A-I-construction-materials--cement-cement-products"), "")
    assert "median_ret" not in [i["key"] for i in full]                 # with the facts the quarter lines are there and no fill-in is needed


class FakeConn:
    def __init__(self, figs, facts):
        self.figs, self.facts = figs, facts

    async def fetchval(self, sql, *a):
        return json.dumps(self.facts if "doc_facts" in sql else self.figs)


def test_for_doc_only_for_deep_reports():
    figs, facts = stores("A-I-financial-services--banks")
    got = asyncio.run(highlights.for_doc(FakeConn(figs, facts), {"doc_id": "A-I-financial-services--banks", "industry": "Banks"}))
    assert got["as_of"] == "2026-12-17" and len(got["items"]) == 7
    assert asyncio.run(highlights.for_doc(FakeConn(figs, facts), {"doc_id": "A-I-not-a-deep-report"})) is None
