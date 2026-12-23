"""Task #887 (the coordinator, 23 Dec 2026; the run 6 gap S10): a lender's Stage 1, 2 and 3 loans and its expected credit loss, read by rules
from its investor presentation.

An NBFC under Ind AS prints its loans by stage (Stage 1 performing, Stage 2 with a significant rise in credit risk, Stage 3 credit-impaired)
and the ECL it holds against them in its quarterly presentation. The results filing (nbfc_results.py) holds gross and net Stage 3 and the
coverage; the Stage 1 and Stage 2 shares and the total ECL are presentation-only. nbfc_deck.py gives A14's presentation reader the labels.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.kpireg import nbfc_deck as ND
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

FILED = date(2026, 10, 22)
Q2, Q1, Q2LY = date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30)

# made-up pages in the shapes lenders' presentations use (no company's own figures)
STAGES = """Asset quality: ECL staging
Particulars Q2FY26 Q1FY27 Q2FY27
Gross Stage 1 assets (₹ crore) 3,10,450 3,32,100 3,41,800
Gross Stage 2 assets (₹ crore) 4,820 5,010 5,240
Gross Stage 3 assets (₹ crore) 3,640 3,950 4,120
Stage 1 (%) 97.35 97.38 97.32
Stage 2 (%) 1.51 1.47 1.49
Gross Stage 3 (%) 1.14 1.15 1.19
Net Stage 3 (%) 0.48 0.50 0.52
ECL provision (₹ crore) 5,900 6,200 6,480
Total ECL as % of gross loans 1.85 1.82 1.84
Stage 3 provision coverage ratio (%) 57.9 56.7 56.4
Stage 2 provision coverage (%) 21.0 20.5 20.1
"""


def _by(vals):
    return {(v["kpi"], v["period_end"]): v["value"] for v in vals}


def test_the_stage_kpis_are_in_the_lenders_registry():
    for kid, lo_name in (("stage1_pct", "stage 1"), ("stage2_pct", "stage 2"), ("ecl_pct", "expected credit loss")):
        k = R.FINANCE.kpis[R.FINANCE.kpi_ids.index(kid)]
        assert k.unit == "%" and k.filed[0] == R.DECK and R.RESULTS not in k.filed and k.applies == R.LENDERS, kid
        assert lo_name in (k.name + " " + k.definition).lower(), kid
        assert k.sources == (kid,)
    assert R.FINANCE.kpis[R.FINANCE.kpi_ids.index("ecl_pct")].comparable is False       # loans or AUM as the base, each lender its own


def test_the_reader_takes_each_stage_share_the_ecl_and_the_stage_3_figures_for_three_quarters():
    vals, _ = ND.read([STAGES], FILED)
    got = _by(vals)
    assert got[("stage1_pct", Q2)] == 97.32 and got[("stage1_pct", Q2LY)] == 97.35
    assert got[("stage2_pct", Q2)] == 1.49 and got[("stage2_pct", Q1)] == 1.47
    assert got[("gnpa", Q2)] == 1.19 and got[("nnpa", Q2)] == 0.52
    assert got[("ecl_pct", Q2)] == 1.84 and got[("pcr", Q2)] == 56.4
    assert len(vals) == 18
    q = next(v for v in vals if v["kpi"] == "pcr" and v["period_end"] == Q2)["quote"]
    assert q.startswith("Stage 3 provision coverage ratio")                     # never the Stage 2 coverage
    assert "0.00" not in json.dumps(vals, default=str)


def test_amounts_in_rupees_and_the_stage_2_coverage_are_never_taken():
    vals, _ = ND.read([STAGES], FILED)
    quotes = " | ".join(v["quote"] for v in vals)
    assert "₹ crore" not in quotes and "Stage 2 provision coverage" not in quotes


@pytest.mark.parametrize("line, kpi, value", [
    ("Stage 2 assets as % of AUM 1.49%", "stage2_pct", 1.49),
    ("GS3 1.19%", "gnpa", 1.19),
    ("NS3 0.52%", "nnpa", 0.52),
    ("ECL / AUM 1.84%", "ecl_pct", 1.84),
])
def test_a_single_figure_in_the_ways_lenders_print_it(line, kpi, value):
    vals, _ = ND.read([line], FILED)
    assert _by(vals) == {(kpi, Q2): value}, line


def test_figures_outside_the_plausible_range_are_dropped():
    assert ND.read(["Stage 2 (%) 45.0"], FILED)[0] == []
    assert ND.read(["Stage 1 (%) 30.0"], FILED)[0] == []


def test_the_job_reads_lenders_presentations_with_this_reader():
    fin = [(rid, kinds) for ind, rid, _, kinds in S.READERS if ind == "Finance"]
    assert fin == [(S.NR.READER, (R.RESULTS,)), (ND.READER, (R.DECK, "Investor day"))]
    assert ND.READER == "nbfc-deck-1" and S.SAMPLE_LABELS[ND.READER] == ND.LABELS


def test_a_results_figure_comes_before_the_presentations_for_stage_3():
    res = {"id": 1, "symbol": "ZZNBFC", "kpi": "gnpa", "period": "Q2 FY27", "period_end": Q2, "value": 1.20, "unit": "%", "basis": "consolidated",
           "link": "r", "kind": R.RESULTS, "filed": FILED, "page": 4, "quote": "Gross Stage 3 1.20%", "made_at": None, "source": "rules"}
    deck = dict(res, id=2, value=1.19, link="d", kind=R.DECK, quote="Gross Stage 3 (%) 1.19")
    assert S.pick([deck, res])[("ZZNBFC", "gnpa", Q2)]["link"] == "r"
