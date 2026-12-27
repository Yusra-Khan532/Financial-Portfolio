"""Task #887 (A13; the coordinator, 23 Dec 2026, UPGRADE-PLAN layer 1): six more NSE industries in the Industry KPI registry, read by rules
from the company's presentation with A14's reader: Construction, Capital Markets, Fertilizers & Agrochemicals, and three basic industries
read on their own (logistics, cinemas, restaurants) because their NSE industries also hold an airline and the hotels, which the registry
already reads. The documents below are made up for the tests; no figure is any company's, nothing is copied from anywhere."""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RDV
from finlit.kpireg import service as S

F = date(2026, 10, 25)
H = "Operational highlights (consolidated)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27 YoY\n"
SIX = (R.CONSTRUCTION, R.CAPMARKETS, R.FERTILIZERS, R.LOGISTICS, R.CINEMAS, R.RESTAURANTS)


def _got(key, text, filed=F):
    vals, checks = D.read_deck([text], filed, M.SPECS[key])
    out = {}
    for v in vals:
        out.setdefault(v["kpi"], {})[v["period"]] = v["value"]
    return out, checks


# ---------------------------------------------------------------------------------------------------- the registry
def test_the_six_are_in_the_registry_at_their_nse_level_with_one_vocabulary():
    assert len(R.INDUSTRIES) == 36 and len({i.key for i in R.INDUSTRIES}) == 36          # and minerals and five more (_minerals, _five)
    want = {"construction": ("industry", "Construction"), "capmarkets": ("industry", "Capital Markets"),
            "fertilizers": ("industry", "Fertilizers & Agrochemicals"), "logistics": ("basic_industry", "Logistics Solution Provider"),
            "cinemas": ("basic_industry", "Film Production, Distribution & Exhibition"), "restaurants": ("basic_industry", "Restaurants")}
    for ind in SIX:
        assert ind.levels[0] == want[ind.key], ind.key
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        for k in ind.kpis:
            assert k.unit == K.ALL_KEYS[k.id].unit and k.unit in K.UNITS and k.read and k.not_filed and not k.required, k.id
    assert R.for_classification("Transport Services", "Logistics Solution Provider") is R.LOGISTICS
    assert R.for_classification("Transport Services", "Airline") is R.AIRLINES                     # the airline stays the airline reader's
    assert R.for_classification("Leisure Services", "Hotels & Resorts") is R.HOTELS
    assert R.for_classification("Leisure Services", "Restaurants") is R.RESTAURANTS
    assert R.for_classification("Transport Services", "Shipping") is R.SHIPPING and R.for_classification("Leisure Services", "Wellness") is None   # shipping: _five
    assert R.for_classification("Construction", "Civil Construction") is R.CONSTRUCTION
    assert K.key_of("Transport Services", "Logistics Solution Provider") == "logistics" and K.key_of("Construction", None) == "construction"


def test_no_two_readers_select_the_same_companies():
    # kpi_rule_reads is keyed by the document: a company read by two readers would be read again and again. A reader matched at a basic
    # industry must not sit inside another registry industry matched at its industry or sector.
    by_level = {}
    for i in R.INDUSTRIES:
        by_level.setdefault(i.levels[0][0], []).append(i)
    for b in by_level.get("basic_industry", []):
        for other in R.INDUSTRIES:
            if other is not b and other.levels[0][0] != "basic_industry":
                assert ("basic_industry", b.levels[0][1]) not in other.levels, (b.key, other.key)
    assert len({rid for _, rid, _, _ in S.READERS}) == len(S.READERS)


def test_each_kpi_applies_to_the_basic_industries_that_print_it():
    ap = {(i.key, k.id): k.applies for i in SIX for k in i.kpis}
    assert ap[("capmarkets", "amc_aum")] == ("Asset Management Company",)
    assert ap[("capmarkets", "active_clients")] == ("Stockbroking & Allied",)
    assert ap[("capmarkets", "demat_accounts")] == ("Depositories, Clearing Houses and Other Intermediaries",)
    assert ap[("fertilizers", "fert_sales_mt")] == ap[("fertilizers", "fert_production_mt")] == ("Fertilizers",)
    pest = S.table(R.FERTILIZERS, [{"symbol": "ZZAGRO", "name": "ZZ Agro", "basic_industry": "Pesticides & Agrochemicals"}], [], [], {},
                   date(2026, 12, 20))
    assert all(c["reason"] == "not_applicable" for lst in pest["companies"][0]["kpis"].values() for c in lst)


def test_construction_and_restaurants_share_the_capital_goods_and_retail_measures():
    assert R.CONSTRUCTION.kpi_ids == R.CAPGOODS.kpi_ids and M.SPECS["construction"] is M.SPECS["capgoods"]
    assert set(R.RESTAURANTS.kpi_ids) == {"stores", "ssg"}
    assert {k.id for i in SIX for k in i.kpis if not k.comparable} == {"book_to_bill", "ssg"}


# ---------------------------------------------------------------------------------------------------- the readers
ROWS = {
    "construction": ("Order book (Rs crore) 4,50,000 4,80,000 5,10,000 13%\nOrder inflow (Rs crore) 60,000 70,000 80,000 33%\n",
                     {"order_book": 510000, "order_inflow": 80000}),
    "capmarkets": ("QAAUM (Rs crore) 6,40,000 7,10,000 7,50,000 17%\nNSE active clients (mn) 7.2 7.5 7.8 8%\n"
                   "Demat accounts (crore) 13.5 14.8 15.6 16%\n", {"amc_aum": 750000, "active_clients": 7_800_000, "demat_accounts": 156_000_000}),
    "fertilizers": ("Fertiliser sales (LMT) 12.5 14.0 15.2 22%\nFertiliser production (LMT) 10.1 11.0 11.8\n",
                    {"fert_sales_mt": 1.52, "fert_production_mt": 1.18}),
    "logistics": ("Container throughput (TEUs) 1,250,000 1,290,000 1,340,000 7%\nShipments handled (mn) 190 205 215 13%\n",
                  {"teu": 1340000, "shipments": 215_000_000}),
    "cinemas": ("Screens 1,720 1,750 1,770\nFootfalls (mn) 38.2 31.5 41.0 7%\nATP (Rs) 250 265 270 8%\nSPH (Rs) 130 138 141 8%\n",
                {"screens": 1770, "footfalls": 41_000_000, "atp": 270, "sph": 141}),
    "restaurants": ("Total stores 2,050 2,100 2,150\nLike-for-like growth (%) 1.5 2.8 3.4\n", {"stores": 2150, "ssg": 3.4}),
}


@pytest.mark.parametrize("key", sorted(ROWS))
def test_each_industry_reads_its_rows_with_the_unit_converted_and_three_quarters(key):
    text, want = ROWS[key]
    got, checks = _got(key, H + text)
    assert checks == {}, checks
    assert {k: v["Q2 FY27"] for k, v in got.items()} == pytest.approx(want)
    assert all(set(v) == {"Q2 FY26", "Q1 FY27", "Q2 FY27"} for v in got.values())


def test_every_spec_is_a_registry_kpi_and_every_reader_is_wired():
    for ind in SIX:
        specs = M.SPECS[ind.key]
        # every KPI has a presentation spec, or a formula over the results filing's lines (results_derived, 24 Dec 2026)
        assert {s.kpi for s in specs} | {k for k in ind.kpi_ids if (ind.key, k) in RDV.FORMULAS} == set(ind.kpi_ids), ind.key
        for s in specs:
            assert s.unit == ind.kpis[ind.kpi_ids.index(s.kpi)].unit, s.kpi
        v = 2 if ind.key in ("airlines", "cinemas", "autos", "coal", "minerals", "shipping", "telecom", "retail", "restaurants", "hotels", "transport_infra") else 1      # 2 (26 Dec): their v1 held a withdrawn figure
        v = {"capgoods": 3, "construction": 2}.get(ind.key, v)    # 27 Dec (task #938): order book and inflow from mid-row tables
        assert M.READER[ind.key] == f"{ind.key}-deck-{v}" and M.READER[ind.key] in S.SAMPLE_LABELS
    assert {M.READER[i.key] for i in SIX} <= {rid for _, rid, _, _ in S.READERS}
    lvl = {rid: ind for ind, rid, _, _ in S.READERS}
    assert lvl["logistics-deck-1"] == "basic_industry:Logistics Solution Provider" and lvl["construction-deck-2"] == "Construction"


def test_growth_additions_pipelines_and_guidance_are_never_read_as_the_kpi():
    text = H + ("Screens added 20 25 30\nScreen pipeline 150 160 170\nFootfall growth (%) 5 6 7\nNew stores opened 40 45 50\n"
                "Shipment growth (%) 10 12 13\nQAAUM market share (%) 13.1 13.2 13.4\nRevenue per TEU (Rs) 14,000 14,200 14,500\n"
                "Order inflow guidance (Rs crore) 3,00,000 3,20,000 3,50,000\nOrder book (% of revenue) 310 320 330\n"
                "Active clients (% of NSE) 15.2 15.6 16.0\n")
    for key in ("cinemas", "restaurants", "logistics", "capmarkets", "construction"):
        got, _ = _got(key, text)
        assert got == {}, (key, got)


def test_figures_outside_the_plausible_range_are_dropped_and_a_single_figure_is_for_the_reported_quarter():
    got, checks = _got("cinemas", H + "ATP (Rs) 250 265 2,700\n")
    assert "Q2 FY27" not in got.get("atp", {}) and checks.get("atp: outside the plausible range") == 1
    got, _ = _got("cinemas", "Average ticket price for the quarter was Rs 270.")
    assert got == {"atp": {"Q2 FY27": 270}}
    assert "0.00" not in json.dumps(got)
