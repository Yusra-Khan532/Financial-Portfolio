"""Task #887 (the coordinator, 26 Dec 2026, from made-up lines tried on #2686): the words BEFORE a label were ignored, so a segment's or a
subsidiary's figure was kept as the bank's own. A bank label must now open its line, after only a bullet, a number or the whole bank's own
words (Bank, Our, Overall, Total, Reported, Global, Whole bank, Consolidated, Standalone); any other word makes it another measure, dropped
and counted. "Domestic" is its own measure (domestic NIM), never the bank's. CAR is the ratio only in capitals ("car" is a car loan). A change
column ("-17 bps") is a difference, never a level, and never shifts a figure onto the wrong quarter. Made-up lines; no bank's figures."""
from __future__ import annotations

import re
from datetime import date

import pytest

from finlit.kpireg import bank_deck as BD

F = date(2026, 11, 3)
H = "Particulars Q2 FY26 Q1 FY27 Q2 FY27\n"


def _kpis(text):
    vals, checks = BD.read([text], F)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}, checks


@pytest.mark.parametrize("line,kpi", [
    ("Agriculture GNPA (%) 8.1 8.2 8.3", "gnpa"), ("Retail gross NPA (%) 1.1 1.2 1.3", "gnpa"), ("Industry GNPA (%) 3.1 3.2 3.3", "gnpa"),
    ("Provision on Gross NPA (%) 11.1 12.2 13.3", "gnpa"), ("AMC subsidiary RoA (%) 2.1 2.2 2.3", "roa"), ("Yield on car (%) 9.1 9.2 9.3", "car"),
    ("Domestic NIM (%) 3.3 3.2 3.1", "nim"), ("Domestic CASA (%) 40.1 40.2 40.3", "casa"), ("Corporate PCR (%) 80.1 80.2 80.3", "pcr"),
    ("SME credit cost (%) 1.1 1.2 1.3", "credit_cost"), ("Subsidiary RoE (%) 20.1 20.2 20.3", "roe"), ("Retail NNPA (%) 0.4 0.5 0.6", "nnpa"),
    ("Foreign offices CET1 (%) 14.1 14.2 14.3", "cet1"),
])
def test_a_segments_or_a_subsidiarys_line_is_never_the_banks_own(line, kpi):
    got, checks = _kpis(H + line + "\n")
    assert not any(k == kpi for k, _ in got), (line, got)
    # "car" in lower case is not the label at all (CAR only in capitals); a part of the bank ("Domestic", "Foreign offices") is skipped
    # wherever it stands on the line (27 Dec), before the words-before-the-label count
    if kpi != "car" and not re.search(r"domestic|foreign\s+offices", line, re.I):
        assert checks.get(f"{kpi}: other words before the label") == 1, checks


@pytest.mark.parametrize("line,kpi,value", [
    ("Gross NPA (%) 2.4 2.2 2.1", "gnpa", 2.1), ("• Gross NPA (%) 2.4 2.2 2.1", "gnpa", 2.1), ("1. Net NPA (%) 0.6 0.55 0.5", "nnpa", 0.5),
    ("Bank CASA (%) 39.0 38.2 37.7", "casa", 37.7), ("Overall NIM (%) 3.5 3.4 3.3", "nim", 3.3), ("Whole Bank NIM (%) 3.5 3.4 3.3", "nim", 3.3),
    ("Reported RoA (%) 1.0 1.1 1.2", "roa", 1.2), ("Total CRAR (%) 15.8 16.0 16.2", "car", 16.2), ("CAR (%) 15.8 16.0 16.2", "car", 16.2),
    ("Global NIM (%) 3.2 3.1 3.0", "nim", 3.0), ("Consolidated RoE (%) 15.0 15.5 16.2", "roe", 16.2),
])
def test_the_banks_own_line_is_still_read(line, kpi, value):
    got, _ = _kpis(H + line + "\n")
    assert got.get((kpi, "Q2 FY27")) == value, (line, got)


def test_the_banks_own_line_survives_a_segment_line_on_the_same_page():
    # before: the segment's figure clashed with the bank's and both were dropped; now the segment's is never read, so the bank's stays
    got, _ = _kpis(H + "Gross NPA (%) 2.4 2.2 2.1\nAgriculture GNPA (%) 8.1 8.2 8.3\nDomestic NIM (%) 3.3 3.2 3.1\nNIM (%) 3.2 3.1 3.0\n")
    assert got[("gnpa", "Q2 FY27")] == 2.1 and got[("nim", "Q2 FY27")] == 3.0


def test_car_is_the_ratio_only_in_capitals():
    assert _kpis(H + "car (%) 15.8 16.0 16.2\n")[0] == {}
    assert _kpis(H + "Car loans (%) 9.1 9.2 9.3\n")[0] == {}
    assert _kpis(H + "CAR (%) 15.8 16.0 16.2\n")[0][("car", "Q2 FY27")] == 16.2


def test_a_change_column_in_bps_is_taken_out_and_never_moves_a_figure_onto_another_quarter():
    # two quarters and a change column: the later figure is the later quarter's
    got, _ = _kpis("Particulars Q2FY26 Q2FY27 YoY\nCredit Cost (%) 0.39 0.22 -17 bps\n")
    assert got == {("credit_cost", "Q2 FY26"): 0.39, ("credit_cost", "Q2 FY27"): 0.22}
    # a head whose first column is not a quarter: the figures cannot be placed, so both are dropped, never shifted
    got, checks = _kpis("Particulars FY26 Q2FY26 Q2FY27\nCredit Cost (%) 0.39 0.22 -17 bps\n")
    assert got == {} and checks.get("credit_cost: 2 figures for 3 columns") == 1
    # one figure with a change in a sentence is never a level
    got, checks = _kpis("Credit cost improved by 17 bps in the quarter.\n")
    assert got == {} and checks.get("credit_cost: a change in bps, not a level") == 1


def test_our_ratio_in_a_sentence_is_the_banks_own():
    assert _kpis("Our CASA ratio was 41.3% at the end of the quarter.")[0] == {("casa", "Q2 FY27"): 41.3}


# ---------------------------------------------------------------------------------------------------- every reader: a sentence's vague figure
from finlit.kpireg import deck_more as DM          # noqa: E402
from finlit.kpireg import deck_results as DR       # noqa: E402
from finlit.kpireg import nbfc_deck as ND          # noqa: E402


@pytest.mark.parametrize("fn,sentence,kpi", [
    (DR.read_pharma, "Cumulative R&D spend of Rs 4,000 crore to date across our programmes.", "rnd_spend"),
    (DR.read_it, "Deal wins were above $1 billion for the fourth quarter in a row.", "deal_wins"),
    (DM.reader_for("autos"), "Average monthly offtake was 50,000 units in the quarter.", "vol_pv"),
    (DM.reader_for("capgoods"), "Analyst: You had guided for Rs 10,000 crore of order inflow this year, is that on track?", "order_inflow"),
    (DM.reader_for("airlines"), "We carried over 5 million passengers in the quarter.", "passengers"),
    (DM.reader_for("airlines"), "We now have a 2.5x larger fleet than at listing.", "fleet"),
    (BD.read, "3yr CAGR: CASA Domestic – 7.5%.", "casa"),
    (DM.reader_for("airlines"), "200+ fleet", "fleet"), (BD.read, "PCR as at Sep-26 – above 85% across segments", "pcr"),
    (DR.read_pharma, "R&D Investment (Rs Cr) – More than doubled during the last 4 years", "rnd_spend"),
])
def test_a_sentences_cumulative_average_bounded_or_guided_figure_is_never_the_quarters(fn, sentence, kpi):
    vals, checks = fn([sentence], F)
    assert not any(v["kpi"] == kpi for v in vals), (sentence, vals)


def test_a_quarters_own_figure_in_a_sentence_is_still_read():
    vals, _ = DM.reader_for("airlines")(["We carried 2,10,00,000 passengers in the quarter."], F)
    assert any(v["kpi"] == "passengers" and v["value"] == 21_000_000 for v in vals), vals


def test_the_lenders_presentation_has_the_same_rule():
    head = "Particulars Q2 FY26 Q1 FY27 Q2 FY27\n"
    vals, checks = ND.read([head + "Retail GNPA (%) 1.1 1.2 1.3\nMSME GS3 (%) 3.1 3.2 3.3\nGross NPA (%) 2.4 2.2 2.1\n"], F)
    got = {(v["kpi"], v["period"]): v["value"] for v in vals}
    assert got == {("gnpa", "Q2 FY26"): 2.4, ("gnpa", "Q1 FY27"): 2.2, ("gnpa", "Q2 FY27"): 2.1}, got        # the segments' lines never read
    assert checks.get("gnpa: other words before the label", 0) >= 1, checks
