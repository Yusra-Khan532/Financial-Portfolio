"""Task #887 (A13; the coordinator, 23 Dec 2026, UPGRADE-PLAN layer 1): six more NSE industries in the Industry KPI registry, each read by
rules from the company's presentation with A14's reader (kpireg/deck_results.read_deck): Oil (exploration and production), Petroleum
Products (refiners), Gas, Consumable Fuels (coal), Healthcare Services (hospitals) and Transport Infrastructure (ports and airports).
The documents below are made up for the tests; no figure is any company's, nothing is copied from anywhere."""
from __future__ import annotations

import json
import re
from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

F = date(2026, 10, 25)
H = "Operational highlights (consolidated)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27 YoY\n"
SIX = (R.OIL, R.PETROLEUM, R.GAS, R.COAL, R.HOSPITALS, R.TRANSPORT_INFRA)


def _got(key, text, filed=F):
    vals, checks = D.read_deck([text], filed, M.SPECS[key])
    out = {}
    for v in vals:
        out.setdefault(v["kpi"], {})[v["period"]] = v["value"]
    return out, checks


# ---------------------------------------------------------------------------------------------------- the registry
def test_the_six_industries_are_in_the_registry_at_their_nse_level_with_one_vocabulary():
    assert len(R.INDUSTRIES) == 36 and len({i.key for i in R.INDUSTRIES}) == 36          # and six, one and five more (_services, _minerals, _five)
    want = {"oil": "Oil", "petroleum": "Petroleum Products", "gas": "Gas", "coal": "Consumable Fuels", "hospitals": "Healthcare Services",
            "transport_infra": "Transport Infrastructure"}
    for ind in SIX:
        assert ind.levels[0] == ("industry", want[ind.key]), ind.key
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        for k in ind.kpis:
            assert k.unit == K.ALL_KEYS[k.id].unit and k.unit in K.UNITS and k.read and k.not_filed and not k.required, k.id
            assert k.sources == (k.id,) and R.RESULTS not in k.filed
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for i in SIX for k in i.kpis) + " ".join(i.note for i in SIX)
    assert not re.findall(r"\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)\b", words, re.I)
    assert R.find("healthcare-services")[0] is R.HOSPITALS and R.find("refineries-marketing")[0] is R.PETROLEUM


def test_each_kpi_applies_only_to_the_basic_industries_that_print_it():
    ap = {k.id: k.applies for i in SIX for k in i.kpis}
    assert ap["arpob"] == ap["occupancy_beds"] == ap["beds"] == ("Hospital",)             # never a diagnostics lab
    assert ap["grm"] == ap["throughput_mt"] == ("Refineries & Marketing",)                 # never a lubricant maker
    assert ap["crude_mt"] == ap["gas_bcm"] == ("Oil Exploration & Production",)
    assert ap["cargo_mt"] == ("Port & Port services",) and ap["airport_pax"] == ("Airport & Airport services",)
    assert ap["coal_mt"] == ap["coal_offtake_mt"] == ("Coal",)
    lab = S.table(R.HOSPITALS, [{"symbol": "ZZLAB", "name": "ZZ Labs", "basic_industry": "Healthcare Service Provider"}], [], [], {},
                  date(2026, 12, 20))
    assert all(c["reason"] == "not_applicable" for lst in lab["companies"][0]["kpis"].values() for c in lst)


def test_own_basis_kpis_are_not_compared_across_companies():
    off = {k.id for i in SIX for k in i.kpis if not k.comparable}
    assert off == {"oil_realisation", "grm", "arpob", "occupancy_beds"}


def test_the_new_units_as_printed_and_in_the_house_format():
    assert K.unit_factor("usd_bbl", "US$/bbl") == 1 and K.unit_factor("usd_bbl", "$/bbl") == 1 and K.unit_factor("usd_bbl", "USD per barrel") == 1
    assert K.unit_factor("mmscmd", "mmscmd") == 1 and K.unit_factor("bcm", "mmscm") == 0.001 and K.unit_factor("bcm", "BCM") == 1
    assert K.unit_factor("usd_bbl", "Rs crore") is None
    assert S.value_text(8.42, "usd_bbl") == "US$ 8.42/bbl" and S.value_text(62.3, "mmscmd") == "62.3 mmscmd" and S.value_text(5.1, "bcm") == "5.1 bcm"


# ---------------------------------------------------------------------------------------------------- the readers
ROWS = {
    "oil": ("Crude oil production (MMT) 4.60 4.55 4.62 0.4%\nNatural gas production (BCM) 4.90 4.85 4.95 1.0%\n"
            "Crude oil price realised (US$/bbl) 78.2 70.1 68.4\n", {"crude_mt": 4.62, "gas_bcm": 4.95, "oil_realisation": 68.4}),
    "petroleum": ("Crude throughput (MMT) 17.1 17.8 18.2 6%\nGross refining margin (US$/bbl) 4.1 6.5 8.4\n"
                  "Domestic sales volume (MMT) 20.5 21.9 21.2 3%\n", {"throughput_mt": 18.2, "grm": 8.4, "sales_mt": 21.2}),
    "gas": ("Gas transmission volume (MMSCMD) 120.5 121.8 124.0 3%\nGas sales volume (MMSCMD) 96.2 98.0 99.4\n",
            {"transmission_mmscmd": 124.0, "gas_sales_mmscmd": 99.4}),
    "coal": ("Coal production (MT) 175.3 183.2 178.9 2%\nCoal offtake (MT) 178.1 189.5 183.0 3%\n", {"coal_mt": 178.9, "coal_offtake_mt": 183.0}),
    "hospitals": ("ARPOB (Rs) 58,200 61,500 63,100 8%\nOccupancy (%) 68 70 72\nOperational beds 8,700 8,950 9,100\n",
                  {"arpob": 63100, "occupancy_beds": 72, "beds": 9100}),
    "transport_infra": ("Cargo handled (MMT) 108.2 120.5 116.4 8%\nAirport passengers (mn) 24.1 26.3 27.0 12%\n",
                        {"cargo_mt": 116.4, "airport_pax": 27_000_000}),
}


@pytest.mark.parametrize("key", sorted(ROWS))
def test_each_industry_reads_its_rows_with_the_unit_converted_and_three_quarters(key):
    text, want = ROWS[key]
    got, checks = _got(key, H + text)
    assert checks == {}, checks
    assert {k: v["Q2 FY27"] for k, v in got.items()} == pytest.approx(want)
    assert all(set(v) == {"Q2 FY26", "Q1 FY27", "Q2 FY27"} for v in got.values())


def test_every_spec_is_a_registry_kpi_with_its_unit_and_every_kpi_has_a_spec():
    for ind in SIX:
        specs = M.SPECS[ind.key]
        assert {s.kpi for s in specs} == set(ind.kpi_ids), ind.key
        for s in specs:
            assert s.unit == ind.kpis[ind.kpi_ids.index(s.kpi)].unit, s.kpi
        v = 2 if ind.key in ("capgoods", "airlines", "cinemas", "autos", "coal", "minerals", "shipping", "telecom", "retail", "restaurants", "hotels", "transport_infra") else 1      # 2 (26-27 Dec): their v1 held a withdrawn figure
        assert M.READER[ind.key] == f"{ind.key.replace('_', '-')}-deck-{v}"
        assert M.READER[ind.key] in S.SAMPLE_LABELS
    readers = {rid for _, rid, _, _ in S.READERS}
    assert {M.READER[i.key] for i in SIX} <= readers


def test_growth_guidance_capacity_and_a_rupee_line_are_never_read_as_the_kpi():
    text = H + ("Crude throughput growth (%) 3 4 6\nRefining capacity (MMTPA) 70 70 70\nGRM guidance for FY27 (US$/bbl) 6 7 8\n"
                "Gross refining margin (Rs crore) 1,200 1,900 2,400\nCoal production target (MT) 190 200 210\nBed additions 200 250 300\n"
                "Cargo handled growth (%) 7 9 8\n")
    for key in ("petroleum", "coal", "hospitals", "transport_infra"):
        got, _ = _got(key, text)
        assert got == {}, (key, got)


def test_a_figure_outside_the_plausible_range_is_dropped():
    got, checks = _got("petroleum", H + "Gross refining margin (US$/bbl) 4.1 6.5 48.0\n")
    assert got["grm"] == {"Q2 FY26": 4.1, "Q1 FY27": 6.5} and checks.get("grm: outside the plausible range") == 1
    got, _ = _got("hospitals", H + "Occupancy (%) 68 70 140\n")
    assert "Q2 FY27" not in got.get("occupancy_beds", {})


def test_a_single_figure_is_for_the_quarter_the_document_reports_on():
    got, _ = _got("hospitals", "ARPOB for the quarter at Rs 63,100.")
    assert got == {"arpob": {"Q2 FY27": 63100}}
    got, _ = _got("petroleum", "The GRM for the quarter was US$ 8.4/bbl.")
    assert got == {"grm": {"Q2 FY27": 8.4}}                                      # "US$ ... /bbl" is a unit the reader knows
    assert "0.00" not in json.dumps(got)


def test_a_rows_own_unit_wins_over_a_rupee_line_on_the_same_page():
    # a real page holds amounts too: the row's own "(MMT)", "(BCM)", "(MMSCMD)" or "(US$/bbl)" is read, never the page's "Rs crore"
    page = H + "Revenue from operations (Rs crore) 7,100 7,600 8,200 15%\n"
    got, checks = _got("transport_infra", page + "Cargo handled (MMT) 108.2 120.5 116.4 8%\n")
    assert got == {"cargo_mt": {"Q2 FY26": 108.2, "Q1 FY27": 120.5, "Q2 FY27": 116.4}} and checks == {}
    got, _ = _got("oil", page + "Natural gas production (BCM) 4.90 4.85 4.95 1.0%\nCrude oil price realised (US$/bbl) 78.2 70.1 68.4\n")
    assert got == {"gas_bcm": {"Q2 FY26": 4.9, "Q1 FY27": 4.85, "Q2 FY27": 4.95}, "oil_realisation": {"Q2 FY26": 78.2, "Q1 FY27": 70.1, "Q2 FY27": 68.4}}
    got, _ = _got("gas", page + "Gas sales volume (MMSCMD) 96.2 98.0 99.4\n")
    assert got == {"gas_sales_mmscmd": {"Q2 FY26": 96.2, "Q1 FY27": 98.0, "Q2 FY27": 99.4}}
    got, checks = _got("petroleum", H + "Gross refining margin (Rs/bbl) 340 540 700\n")
    assert got == {}                                                             # a rupee margin is not US$: dropped, never converted
