"""Task #887 (UPGRADE-PLAN.md L1a), Pharmaceuticals & Biotechnology (A14): a drug maker's market split, R&D and ANDA counts from its
presentation, press release or call, read by rules (kpireg/deck_results.py). Every filing here is made up (no real company's figures)."""
from __future__ import annotations

import time
from datetime import date

from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from own_cpu import own_cpu

FILED = date(2026, 11, 2)
DECK = """Kappa Pharma Ltd  Q2 FY27 investor presentation  (Consolidated)
Revenue by market (₹ crore) Q2 FY26 Q1 FY27 Q2 FY27 YoY
US formulations 1,210 1,305 1,350 11.6%
India formulations 2,040 2,150 2,220 8.8%
R&D expenses (₹ crore) 410 432 445 8.5%
R&D as % of sales 7.9% 8.1% 8.0%
Cumulative ANDAs filed: 512
ANDAs pending approval: 118
"""


def by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_each_pharma_kpi_is_read_with_its_unit_period_and_line():
    vals, checks = D.read_pharma([DECK], FILED)
    got = by(vals)
    assert checks == {}
    assert [got[("us_revenue", q)]["value"] for q in ("Q2 FY26", "Q1 FY27", "Q2 FY27")] == [1210, 1305, 1350]   # the YoY column read past
    assert got[("india_revenue", "Q2 FY27")]["value"] == 2220 and got[("rnd_spend", "Q1 FY27")]["value"] == 432
    assert got[("rnd_pct", "Q2 FY27")]["value"] == 8.0                       # three figures for three quarters; the empty YoY column after them
    # counts at a point in time with no date on their line: as given in the document, never a quarter's (#938, the coordinator, 27 Dec 2026)
    given = "as given in the document of 2 Nov 2026"
    assert got[("anda_filed", given)]["value"] == 512 and "cumulative" in got[("anda_filed", given)]["basis"]
    assert got[("anda_pending", given)]["value"] == 118 and got[("anda_pending", given)]["unit"] == "count"
    assert not [k for k in got if k[0].startswith("anda_") and k[1].startswith("Q")]
    assert got[("us_revenue", "Q2 FY27")]["quote"].startswith("US formulations") and got[("us_revenue", "Q2 FY27")]["basis"] == "consolidated; us formulations"   # the label's words (#938)
    assert all(v["unit"] == R.PHARMA.kpis[R.PHARMA.kpi_ids.index(v["kpi"])].unit for v in vals)


def test_amounts_are_converted_to_crore_and_a_dollar_amount_is_never_taken_as_rupees():
    mn = "Revenue by market (₹ mn)\nQ2 FY27\nIndia formulations 22,200\n"
    assert by(D.read_pharma([mn], FILED)[0])[("india_revenue", "Q2 FY27")]["value"] == 2220.0       # ₹ 22,200 mn = ₹ 2,220 crore
    usd = "Revenue by market (US$ mn)\nQ2 FY27\nUS formulations 162\n"
    vals, checks = D.read_pharma([usd], FILED)
    assert vals == [] and checks == {"us_revenue: unit not clear": 1}


def test_a_lone_market_word_in_a_sentence_and_a_growth_line_are_not_revenue():
    page = "Business review (Consolidated)\nIndia business grew 9% on the year to ₹ 2,220 crore.\nUS FDA inspection closed with 2 observations.\n"
    vals, checks = D.read_pharma([page], FILED)
    assert vals == [] and checks == {}                                       # skipped: a growth line; the US FDA is not the US market


def test_ambiguous_and_implausible_research_figures_are_dropped():
    page = "Q2 FY27\nR&D expenses (₹ crore) 445 and 432\nR&D as % of sales 48%\n"
    vals, checks = D.read_pharma([page], FILED)
    assert vals == [] and checks == {"rnd_spend: 2 figures in the line": 1, "rnd_pct: outside the plausible range": 1}


def test_a_hostile_long_line_is_read_in_linear_time():
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        D.read_pharma(["US formulations " + "9 " * 200_000, ("anda " + "x" * 3000 + " ") * 60], FILED)
    assert took() < 2.0
