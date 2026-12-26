"""Task #887 (the coordinator, 23 Dec 2026; #873 M6-05): a bank's deck-only KPIs read by rules from its investor presentation.

SEBI's analytical ratios (the results filing, bank_results.py) hold capital adequacy, CET1, NPAs and return on assets, but not the CASA ratio,
the net interest margin, the provision coverage ratio, the credit cost or the return on equity: banks print those in the quarterly investor
presentation. Before this reader no rule reader read a bank's presentation, so the private banks' CASA cells were 0 of 95 live (55 of them
"kept but not read"). bank_deck.py gives A14's presentation reader (deck_results.read_deck, unchanged) the bank labels; the job reads the
results filings before the presentations, so a bank's required ratios never wait behind its decks.
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.kpireg import bank_deck as BD
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

FILED = date(2026, 10, 18)
Q2, Q1, Q2LY = date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30)

# made-up pages in the shapes bank presentations use (no bank's own figures)
DEPOSITS = """Key highlights for the quarter
Deposits and CASA
Particulars Q2FY26 Q1FY27 Q2FY27 YoY
Total Deposits (₹ crore) 4,10,200 4,35,100 4,52,300 10.3%
CASA Deposits (₹ crore) 1,60,100 1,66,000 1,70,400 6.4%
CASA Ratio (%) 39.0 38.2 37.7
Average CASA ratio (%) 38.1 37.6 37.0
CASA deposits grew 6.4% YoY
"""
PROFITABILITY = """Profitability and asset quality
Particulars Q2FY26 Q1FY27 Q2FY27
Net Interest Margin (%) 3.62 3.48 3.41
Return on Equity (annualised) 15.8% 14.9% 14.6%
Credit Cost (annualised, %) 0.52 0.61 0.58
Provision Coverage Ratio (incl. TWO) 91.2% 90.8% 90.5%
PCR (excl. TWO) 74.0% 73.1% 72.6%
NIM guidance for FY27 3.4% - 3.6%
"""


def _by(vals):
    return {(v["kpi"], v["period_end"]): v["value"] for v in vals}


def test_the_bank_labels_are_the_registrys_deck_only_kpis():
    deck_only = {k.id for k in R.BANKS.kpis if R.RESULTS not in k.filed}
    fallback = {"gnpa", "nnpa", "car", "cet1", "roa"}   # 4 (26 Dec): also read from the presentation, the results filing always first
    assert {"casa", "nim", "pcr", "credit_cost", "roe"} == deck_only
    assert {s.kpi for s in BD.SPECS} == deck_only | fallback
    assert all(R.BANKS.kpis[R.BANKS.kpi_ids.index(k)].filed[0] == R.RESULTS for k in fallback)
    for s in BD.SPECS:
        k = R.BANKS.kpis[R.BANKS.kpi_ids.index(s.kpi)]
        assert s.unit == k.unit == "%" and R.DECK in k.filed, s.kpi
    assert BD.READER == "bank-deck-4" and [x[0] for x in BD.LABELS] == [s.kpi for s in BD.SPECS]      # 3: RoE never from "ROA"; 4: fallback


def test_a_presentations_table_gives_casa_nim_roe_credit_cost_and_pcr_for_three_quarters():
    vals, checks = BD.read([DEPOSITS, PROFITABILITY], FILED)
    got = _by(vals)
    assert got[("casa", Q2)] == 37.7 and got[("casa", Q1)] == 38.2 and got[("casa", Q2LY)] == 39.0
    assert got[("nim", Q2)] == 3.41 and got[("roe", Q2)] == 14.6 and got[("credit_cost", Q2)] == 0.58 and got[("pcr", Q2)] == 90.5
    assert len(vals) == 15
    casa = next(v for v in vals if v["kpi"] == "casa" and v["period_end"] == Q2)
    assert casa["page"] == 1 and casa["quote"].startswith("CASA Ratio (%) 39.0 38.2 37.7") and casa["unit"] == "%" and casa["period"] == "Q2 FY27"
    pcr = next(v for v in vals if v["kpi"] == "pcr" and v["period_end"] == Q2)
    assert "incl. TWO" in pcr["quote"]                                           # the one with write-offs, as the bank labels it
    assert "0.00" not in json.dumps(vals, default=str) and isinstance(checks, dict)


def test_amounts_averages_growth_guidance_and_the_other_pcr_are_never_taken():
    vals, _ = BD.read([DEPOSITS, PROFITABILITY], FILED)
    quotes = " | ".join(v["quote"] for v in vals)
    for never in ("Average CASA", "CASA Deposits (₹ crore)", "grew", "guidance", "excl. TWO", "Total Deposits"):
        assert never not in quotes, never
    assert all(v["value"] != 6.4 for v in vals)


def test_a_single_figure_is_for_the_quarter_the_presentation_reports_on():
    vals, _ = BD.read(["Our CASA ratio was 41.3% at the end of the quarter."], FILED)
    assert _by(vals) == {("casa", Q2): 41.3}


def test_a_figure_outside_the_plausible_range_is_dropped_never_kept():
    vals, checks = BD.read(["CASA ratio 85.0%"], FILED)
    assert vals == [] and checks.get("casa: outside the plausible range") == 1
    vals, _ = BD.read(["Net interest margin 12.5%"], FILED)
    assert vals == []


def test_the_job_reads_banks_presentations_with_this_reader_and_results_first():
    banks = [(rid, kinds) for ind, rid, _, kinds in S.READERS if ind == "Banks"]
    assert banks == [(S.BR.READER, (R.RESULTS,)), (BD.READER, (R.DECK, "Investor day"))]
    todo = [({"link": "deck-new", "kind": R.DECK, "filed": date(2026, 11, 2)}, "x", None),
            ({"link": "res-old", "kind": R.RESULTS, "filed": date(2026, 7, 20)}, "x", None),
            ({"link": "nofile", "kind": R.DECK, "filed": None}, "x", None),
            ({"link": "res-new", "kind": R.RESULTS, "filed": date(2026, 10, 30)}, "x", None),
            ({"link": "deck-old", "kind": R.DECK, "filed": date(2026, 7, 21)}, "x", None)]
    # the latest season first (26 Dec, train 36), results first within it and within the older filings; no filing date last
    assert [t[0]["link"] for t in S.order(todo, date(2026, 12, 26))] == ["res-new", "deck-new", "res-old", "deck-old", "nofile"]


def test_the_sample_route_knows_the_bank_deck_reader():
    assert BD.READER in S.SAMPLE_LABELS and S.SAMPLE_LABELS[BD.READER] == BD.LABELS


@pytest.mark.parametrize("line", ["CASA Ratio (%) 39.0 38.2 37.7", "CASA ratio (% of total deposits) 39.0 38.2 37.7", "CASA % 39.0 38.2 37.7",
                                  "CASA Share 39.0% 38.2% 37.7%"])
def test_the_casa_line_in_the_ways_banks_print_it(line):
    vals, _ = BD.read(["Particulars Q2FY26 Q1FY27 Q2FY27\n" + line], FILED)
    assert _by(vals).get(("casa", Q2)) == 37.7, line


def test_a_unit_first_head_and_a_bracketed_share_are_read_once_a14s_head_reader_has_them():
    # bank-deck-2 (23 Dec): the decks read by bank-deck-1 are read again, so these rows count once A14's head reader reads them. Until that
    # change is on main the first row is dropped ("3 figures for 4 columns"), never misread; so this checks "never misread" now and the
    # value once it reads.
    vals, checks = BD.read(["Particulars (%) Q2FY26 Q1FY27 Q2FY27\nNet Interest Margin 3.62 3.48 3.41\n"], FILED)
    got = _by(vals)
    assert got.get(("nim", Q2)) in (None, 3.41) and all(v in (3.62, 3.48, 3.41) for v in got.values())
    assert got or checks.get("nim: 3 figures for 4 columns") == 1
