"""Task #887 (UPGRADE-PLAN.md L1a), Cement & Cement Products (A14): volume, capacity, EBITDA and realisation per tonne from a cement maker's
presentation or press release, read by rules (kpireg/deck_results.py). Every filing here is made up (no real company's figures)."""
from __future__ import annotations

import time
from datetime import date

from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from own_cpu import own_cpu

FILED = date(2026, 10, 20)
RELEASE = """Omega Cements Ltd  Q2 FY27 results  (Consolidated)
Key operating figures Q2 FY27 Q2 FY26 YoY %
Sales volume (million tonnes) 8.4 7.9 6.3%
EBITDA/t (₹) 1,045 980 6.6%
Net realisation per tonne (₹) 5,410 5,300 2.1%
Installed capacity stood at 62.5 MTPA at the end of the quarter.
"""


def by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_each_cement_kpi_is_read_with_its_unit_and_period():
    vals, checks = D.read_cement([RELEASE], FILED)
    got = by(vals)
    assert checks == {}
    assert got[("volume", "Q2 FY27")]["value"] == 8.4 and got[("volume", "Q2 FY26")]["value"] == 7.9          # the head's order kept
    assert got[("ebitda_per_tonne", "Q2 FY27")]["value"] == 1045 and got[("realisation", "Q2 FY26")]["value"] == 5300
    assert got[("capacity", "Q2 FY27")]["value"] == 62.5 and got[("capacity", "Q2 FY27")]["unit"] == "mtpa"   # a sentence, the release's quarter
    assert all(v["unit"] == R.CEMENT.kpis[R.CEMENT.kpi_ids.index(v["kpi"])].unit for v in vals)


def test_lakh_and_thousand_tonnes_are_converted_and_an_unclear_unit_is_dropped():
    lakh = "Operations\nQ2 FY27\nSales volume (lakh tonnes) 84.0\n"
    assert by(D.read_cement([lakh], FILED)[0])[("volume", "Q2 FY27")]["value"] == 8.4
    th = "Operations\nQ2 FY27\nSales volume ('000 tonnes) 8,400\n"
    assert by(D.read_cement([th], FILED)[0])[("volume", "Q2 FY27")]["value"] == 8.4
    bare = "Operations\nQ2 FY27\nSales volume 8.4\n"
    vals, checks = D.read_cement([bare], FILED)
    assert vals == [] and checks == {"volume: unit not clear": 1}


def test_a_capacity_plan_and_a_volume_growth_line_are_not_read_and_an_implausible_figure_is_dropped():
    page = ("Q2 FY27\nCapacity expansion of 5 MTPA planned by FY29.\nSales volume grew 6% on the year.\n"
            "Net realisation per tonne (₹) 540\n")
    vals, checks = D.read_cement([page], FILED)
    assert vals == [] and checks == {"realisation: outside the plausible range": 1}


def test_a_hostile_long_line_is_read_in_linear_time():
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        D.read_cement(["Sales volume " + "8.4 " * 200_000, "EBITDA/t " + "(" * 5000], FILED)
    assert took() < 2.0
