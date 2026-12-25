"""Task #887 (the coordinator, 23 Dec 2026; the run 6 gap S3): a life insurer's APE, VNB and VNB margin, read by rules from its presentation.
IRDAI's results format (insurance_results.py) has the solvency ratio but not the new business figures; life_deck.py gives A14's presentation
reader the labels."""
from __future__ import annotations

import json
from datetime import date

from finlit.kpireg import life_deck as LD
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

FILED = date(2026, 10, 20)
Q2, Q1, Q2LY = date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30)

# a made-up page in the shape life insurers' presentations use (no company's own figures)
NEW_BUSINESS = """Embedded value and new business
Particulars (₹ crore) Q2FY26 Q1FY27 Q2FY27
APE 3,620 3,050 3,980
Value of New Business (VNB) 920 790 1,010
VNB Margin (%) 25.4 25.9 25.4
APE growth (YoY) 12.4%
VNB margin sensitivity to a 100 bps fall in rates (%) 1.2
Private market share in APE 14.2%
"""


def _by(vals):
    return {(v["kpi"], v["period_end"]): (v["value"], v["unit"]) for v in vals}


def test_the_new_business_kpis_are_for_life_insurers_only():
    for kid, unit, comparable in (("ape", "cr", True), ("vnb", "cr", False), ("vnb_margin", "%", False)):
        k = R.INSURANCE.kpis[R.INSURANCE.kpi_ids.index(kid)]
        assert k.unit == unit and k.applies == R.LIFE and k.filed[0] == R.DECK and k.comparable is comparable and not k.required, kid
    t = S.table(R.INSURANCE, [{"symbol": "ZZGEN", "name": "ZZ General", "basic_industry": "General Insurance"}], [], [], {}, date(2026, 12, 20))
    assert all(c["reason"] == "not_applicable" for c in t["companies"][0]["kpis"]["vnb_margin"])


def test_a_presentation_gives_ape_vnb_and_the_margin_for_three_quarters():
    vals, _ = LD.read([NEW_BUSINESS], FILED)
    got = _by(vals)
    assert got[("ape", Q2)] == (3980.0, "cr") and got[("vnb", Q2)] == (1010.0, "cr") and got[("vnb_margin", Q2)] == (25.4, "%")
    assert got[("vnb_margin", Q1)] == (25.9, "%") and got[("ape", Q2LY)] == (3620.0, "cr")
    assert len(vals) == 9
    quotes = " | ".join(v["quote"] for v in vals)
    for never in ("growth", "sensitivity", "market share"):
        assert never not in quotes, never
    assert "0.00" not in json.dumps(vals, default=str)


def test_a_vnb_amount_with_no_rupee_unit_printed_is_dropped_never_guessed():
    vals, checks = LD.read(["Q2FY26 Q1FY27 Q2FY27\nValue of New Business 920 790 1,010"], FILED)
    assert [v for v in vals if v["kpi"] == "vnb"] == [] and any(k.startswith("vnb:") for k in checks)


def test_a_margin_outside_the_plausible_range_is_dropped():
    assert LD.read(["VNB margin 72.0%"], FILED)[0] == []


def test_the_job_reads_insurers_presentations_with_this_reader():
    ins = [(rid, kinds) for ind, rid, _, kinds in S.READERS if ind == "Insurance"]
    assert ins == [(S.IR.READER, (R.RESULTS,)), (LD.READER, (R.DECK, "Investor day"))]
    assert LD.READER == "life-deck-1" and S.SAMPLE_LABELS[LD.READER] == LD.LABELS
