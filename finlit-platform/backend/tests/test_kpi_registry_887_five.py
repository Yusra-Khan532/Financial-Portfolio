"""Task #887 (A13; the coordinator, 23 Dec 2026, UPGRADE-PLAN layer 1): five more NSE industries in the Industry KPI registry, the ones that
print an operating figure and had no registry entry: Consumer Durables, Shipping, Paper & Paper Products, Financial Technology (Fintech) and IT
Enabled Services, each read by rules from the company's presentation with A14's reader. The documents below are made up for the tests; no
figure is any company's, nothing is copied from anywhere."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

F = date(2026, 10, 25)
H = "Operational highlights (consolidated)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27 YoY\n"
FIVE = (R.DURABLES, R.SHIPPING, R.PAPER, R.FINTECH, R.ITES)


def _got(key, text, filed=F):
    vals, checks = D.read_deck([text], filed, M.SPECS[key])
    out = {}
    for v in vals:
        out.setdefault(v["kpi"], {})[v["period"]] = v["value"]
    return out, checks


# ---------------------------------------------------------------------------------------------------- the registry
def test_the_five_are_in_the_registry_at_their_nse_level_with_one_vocabulary():
    assert len(R.INDUSTRIES) == 36 and len({i.key for i in R.INDUSTRIES}) == 36
    want = {"durables": ("industry", "Consumer Durables"), "shipping": ("basic_industry", "Shipping"),
            "paper": ("basic_industry", "Paper & Paper Products"), "fintech": ("industry", "Financial Technology (Fintech)"),
            "ites": ("basic_industry", "IT Enabled Services")}
    for ind in FIVE:
        assert ind.levels[0] == want[ind.key], ind.key
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        for k in ind.kpis:
            assert k.unit == K.ALL_KEYS[k.id].unit and k.unit in K.UNITS and k.read and k.not_filed and not k.required, k.id
    assert R.for_classification("Consumer Durables", "Paints") is R.DURABLES
    assert R.for_classification("Transport Services", "Shipping") is R.SHIPPING
    assert R.for_classification("Transport Services", "Airline") is R.AIRLINES                     # the airline stays the airline reader's
    assert R.for_classification("Transport Services", "Logistics Solution Provider") is R.LOGISTICS
    assert R.for_classification("Paper, Forest & Jute Products", "Paper & Paper Products") is R.PAPER
    assert R.for_classification("Paper, Forest & Jute Products", "Jute & Jute Products") is None
    assert R.for_classification("Financial Technology (Fintech)", "Financial Technology (Fintech)") is R.FINTECH
    assert R.for_classification("IT - Services", "IT Enabled Services") is R.ITES
    assert R.for_classification("IT - Software", "Computers - Software & Consulting") is R.IT                 # IT stays IT's
    assert K.key_of("Transport Services", "Shipping") == "shipping" and K.key_of("Consumer Durables", "Paints") == "durables"
    assert K.key_of("IT - Services", "IT Enabled Services") == "ites" and K.key_of("Financial Technology (Fintech)") == "fintech"
    assert K.key_of("Paper, Forest & Jute Products", "Paper & Paper Products") == "paper"


def test_each_kpi_applies_to_the_basic_industries_that_print_it():
    ap = {(i.key, k.id): k.applies for i in FIVE for k in i.kpis}
    assert ap[("durables", "stores")] == ("Gems, Jewellery And Watches", "Footwear")
    assert ap[("durables", "volume_growth")] == ("Paints",)
    sanitary = S.table(R.DURABLES, [{"symbol": "ZZSAN", "name": "ZZ Sanitary", "basic_industry": "Sanitary Ware"}], [], [], {}, date(2026, 12, 20))
    assert all(c["reason"] == "not_applicable" for lst in sanitary["companies"][0]["kpis"].values() for c in lst)
    assert {k.id for i in FIVE for k in i.kpis if not k.comparable} == {"volume_growth", "gmv", "mtu"}


# ---------------------------------------------------------------------------------------------------- the readers
ROWS = {
    "durables": ("Total stores 2,950 3,020 3,100\nDecorative volume growth (%) 8.5 10.2 11.0\n", {"stores": 3100, "volume_growth": 11.0}),
    "shipping": ("Owned fleet (vessels) 40 41 42\n", {"vessels": 42}),
    "paper": ("Paper sales volume ('000 tonnes) 150 158 165 10%\nPaper production ('000 tonnes) 152 160 168\n",
              {"paper_sales_mt": 0.165, "paper_production_mt": 0.168}),
    "fintech": ("GMV (Rs lakh crore) 4.2 4.6 5.1 21%\nMonthly transacting users (crore) 7.1 7.4 7.8 10%\n",
                {"gmv": 510000, "mtu": 78_000_000}),
    "ites": ("Total headcount 28,500 29,100 30,200 6%\n", {"headcount": 30200}),
}


@pytest.mark.parametrize("key", sorted(ROWS))
def test_each_industry_reads_its_rows_with_the_unit_converted_and_three_quarters(key):
    text, want = ROWS[key]
    got, checks = _got(key, H + text)
    assert checks == {}, checks
    assert {k: v["Q2 FY27"] for k, v in got.items()} == pytest.approx(want)
    assert all(set(v) == {"Q2 FY26", "Q1 FY27", "Q2 FY27"} for v in got.values())


def test_every_spec_is_a_registry_kpi_and_every_reader_is_wired():
    for ind in FIVE:
        specs = M.SPECS[ind.key]
        assert {s.kpi for s in specs} == set(ind.kpi_ids), ind.key
        for s in specs:
            assert s.unit == ind.kpis[ind.kpi_ids.index(s.kpi)].unit, s.kpi
        v = 2 if ind.key in ("capgoods", "airlines", "cinemas", "autos", "coal", "minerals", "shipping", "telecom", "retail", "restaurants", "hotels", "transport_infra") else 1      # 2 (26-27 Dec): their v1 held a withdrawn figure
        assert M.READER[ind.key] == f"{ind.key}-deck-{v}" and M.READER[ind.key] in S.SAMPLE_LABELS
    assert {M.READER[i.key] for i in FIVE} <= {rid for _, rid, _, _ in S.READERS}
    lvl = {rid: ind for ind, rid, _, _ in S.READERS}
    assert lvl["shipping-deck-2"] == "basic_industry:Shipping" and lvl["durables-deck-1"] == "Consumer Durables"
    assert lvl["fintech-deck-1"] == "Financial Technology (Fintech)" and lvl["ites-deck-1"] == "basic_industry:IT Enabled Services"


def test_growth_additions_shares_and_guidance_are_never_read_as_the_kpi():
    text = H + ("New stores opened 40 45 50\nStores added 20 25 30\nVessels on order 3 4 5\nVessel additions 1 2 2\n"
                "Paper sales growth (%) 5 6 7\nPaper sales (Rs crore) 1,500 1,580 1,650\nGMV growth (%) 20 22 21\n"
                "GMV guidance (Rs lakh crore) 5.0 5.5 6.0\nMTU market share (%) 30 31 32\nHeadcount additions 500 600 1,100\n"
                "Volume growth guidance (%) 10 12 12\n")
    for key in ("durables", "shipping", "paper", "fintech", "ites"):
        got, _ = _got(key, text)
        assert got == {}, (key, got)


def test_rupee_lakh_crore_is_read_as_one_unit():
    assert K.unit_factor("cr", "Rs lakh crore") == K.unit_factor("cr", "₹ lakh cr") == K.unit_factor("cr", "lakh crore") == 100_000
    assert K.unit_factor("cr", "Rs crore") == 1 and K.unit_factor("count", "Rs lakh crore") is None


def test_a_count_takes_no_unit_from_the_page_and_tonnes_are_never_millions():
    # a fleet of "42" under a page saying "Rs crore" is 42 vessels; paper printed in tonnes (not '000) is outside the plausible range
    got, _ = _got("shipping", "(Rs crore)\n" + H + "Owned fleet (vessels) 40 41 42\n")
    assert got == {"vessels": {"Q2 FY26": 40, "Q1 FY27": 41, "Q2 FY27": 42}}
    got, checks = _got("paper", H + "Paper sales volume (MT) 1,50,000 1,58,000 1,65,000\n")
    assert got == {} and checks.get("paper_sales_mt: outside the plausible range") == 3
