"""Task #887 / #873 (M6-11, M6-04; A13's ask of 23 Dec 2026, A14's deck reader): an IT company's BFSI share of revenue from its presentation's
revenue-by-vertical block, and a cement maker's printed total cost per tonne, read by rules (kpireg/deck_results.py). Every filing here is
made up (no real company's figures)."""
from __future__ import annotations

from datetime import date

from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R

FILED_IT = date(2026, 10, 15)
FILED_CEM = date(2026, 10, 20)

VERTICALS = """Zeta Infotech Ltd  Investor presentation  Q2 FY27  (Consolidated)
Revenue by vertical (% of revenue)
Q2 FY26 Q1 FY27 Q2 FY27
BFSI 31.2% 30.8% 31.5%
Retail & CPG 15.0% 15.4% 15.1%
Manufacturing 12.4% 12.6% 12.9%
"""
VERTICALS_FS = """Revenue by industry
Q1 FY27 Q2 FY27
Financial Services and Insurance 28.4% 28.9%
Healthcare 11.0% 11.2%
"""
SOFTWARE = """Revenue by segment (% of revenue)
Q1 FY27 Q2 FY27
Financial Services Software 9.1% 9.4%
Services 90.9% 90.6%
"""
NO_CONTEXT = """Highlights
BFSI 31.2% 30.8% 31.5%
"""
SENTENCE = """Revenue by vertical: BFSI was 31.5% of revenue in the quarter."""

COST = """Omega Cements Ltd  Q2 FY27 results  (Consolidated)
Key operating figures Q2 FY27 Q2 FY26 YoY %
Total cost per tonne (₹) 4,365 4,320 1.0%
Power and fuel cost per tonne (₹) 1,210 1,350 -10.4%
Freight cost/t (₹) 1,180 1,150 2.6%
EBITDA/t (₹) 1,045 980 6.6%
"""


def by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_the_bfsi_share_is_read_from_a_revenue_by_vertical_block_with_its_quarters():
    vals, checks = D.read_it([VERTICALS], FILED_IT)
    got = by(vals)
    assert (got[("vertical_bfsi", "Q2 FY27")]["value"], got[("vertical_bfsi", "Q1 FY27")]["value"], got[("vertical_bfsi", "Q2 FY26")]["value"]) == \
        (31.5, 30.8, 31.2)
    v = got[("vertical_bfsi", "Q2 FY27")]
    assert v["unit"] == "%" and v["quote"] == "BFSI 31.2% 30.8% 31.5%" and v["period_end"] == date(2026, 9, 30)
    assert v["unit"] == R.IT.kpis[R.IT.kpi_ids.index("vertical_bfsi")].unit
    vals, _ = D.read_it([VERTICALS_FS], FILED_IT)
    assert by(vals)[("vertical_bfsi", "Q2 FY27")]["value"] == 28.9            # "Financial Services and Insurance" names it too


def test_the_bfsi_share_is_never_a_software_segment_a_line_without_a_vertical_split_or_a_sentence():
    for text in (SOFTWARE, NO_CONTEXT, SENTENCE):
        vals, _ = D.read_it([text], FILED_IT)
        assert not [v for v in vals if v["kpi"] == "vertical_bfsi"], text


def test_the_printed_total_cost_per_tonne_is_read_never_a_component_cost():
    vals, checks = D.read_cement([COST], FILED_CEM)
    got = by(vals)
    assert got[("cost_per_tonne", "Q2 FY27")]["value"] == 4365 and got[("cost_per_tonne", "Q2 FY26")]["value"] == 4320
    assert got[("cost_per_tonne", "Q2 FY27")]["unit"] == "rs_t" == R.CEMENT.kpis[R.CEMENT.kpi_ids.index("cost_per_tonne")].unit
    assert got[("cost_per_tonne", "Q2 FY27")]["quote"].startswith("Total cost per tonne")      # power and fuel, freight: not the total
    assert got[("ebitda_per_tonne", "Q2 FY27")]["value"] == 1045                               # the other KPIs still read
    implausible = COST.replace("4,365 4,320", "14,365 14,320")
    vals, checks = D.read_cement([implausible], FILED_CEM)
    assert not [v for v in vals if v["kpi"] == "cost_per_tonne"]                               # outside 2,000-9,000: dropped, counted


def test_the_registry_says_both_are_read_from_the_presentation():
    bfsi = R.IT.kpis[R.IT.kpi_ids.index("vertical_bfsi")]
    cost = R.CEMENT.kpis[R.CEMENT.kpi_ids.index("cost_per_tonne")]
    assert R.DECK in bfsi.filed and R.RESULTS in bfsi.filed and bfsi.filed[0] == R.RESULTS     # the segment table first, the deck after
    assert R.DECK in cost.filed
    assert "vertical_bfsi" in {s.kpi for s in D.IT_SPECS} and "cost_per_tonne" in {s.kpi for s in D.CEMENT_SPECS}


# ---------------------------------------------------------------------------------------------------- A13's two gaps (23 Dec, bank-deck-1)
def test_a_unit_before_the_periods_is_not_a_column_and_a_trailing_change_column_still_is():
    q2_26, q1_27, q2_27 = date(2025, 9, 30), date(2026, 6, 30), date(2026, 9, 30)
    for head in ("Particulars (%) Q2FY26 Q1FY27 Q2FY27", "Ratios (%) Q2 FY26 Q1 FY27 Q2 FY27", "In % Q2FY26 Q1FY27 Q2FY27", "% Q2FY26 Q1FY27 Q2FY27"):
        assert D.head_columns(head) == [q2_26, q1_27, q2_27], head
    assert D.head_columns("In % Q2FY26 Q2FY27 YoY") == [q2_26, q2_27, None]          # YoY after the periods: still a column read past
    assert D.head_columns("Particulars Q2FY27 Q2FY26 %") == [q2_27, q2_26, None]      # a % column after the periods: still a column
    vals, checks = D.read_it(["Operating metrics (Consolidated)\nParticulars (%) Q2FY26 Q1FY27 Q2FY27\nAttrition (LTM) 14.2 13.1 12.6\n"], FILED_IT)
    got = by(vals)
    assert got[("attrition", "Q2 FY27")]["value"] == 12.6 and got[("attrition", "Q2 FY26")]["value"] == 14.2      # no longer "3 figures for 4 columns"


def test_a_bracketed_qualifier_opening_with_a_percent_sign_stays_part_of_the_label():
    assert not D._PERIODS.search("(% of total deposits)")
    assert D._PERIODS.search("YoY (%)") and D._PERIODS.search("Q2FY27 %")
    vals, _ = D.read_it(["Revenue by vertical (% of revenue)\nQ1 FY27 Q2 FY27\nBFSI (% of revenue) 30.8 31.5\n"], FILED_IT)
    assert by(vals)[("vertical_bfsi", "Q2 FY27")]["value"] == 31.5
