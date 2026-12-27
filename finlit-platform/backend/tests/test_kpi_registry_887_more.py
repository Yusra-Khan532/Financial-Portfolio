"""Task #887 (A13): Autos and the ten group-5 industries read by rules with A14's presentation reader (kpireg/deck_more.py on
kpireg/deck_results.read_deck). The documents below are made up for the tests; no figure is any company's, nothing is copied from anywhere."""
from __future__ import annotations

import json
import socket
from datetime import date

import pytest

from finlit.kpireg import deck_more as M
from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RDV
from finlit.kpireg import service as S

F = date(2026, 10, 25)
H = "Operational highlights (consolidated)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27 YoY\n"


def _got(key, text, filed=F):
    vals, checks = D.read_deck([text], filed, M.SPECS[key])
    out = {}
    for v in vals:
        out.setdefault(v["kpi"], {})[v["period"]] = v["value"]
    return out, checks


def test_every_spec_is_a_registry_kpi_with_its_unit_and_every_kpi_of_the_twelve_industries_has_a_spec():
    for key, rid, specs in M.SETS:
        ind = next(i for i in R.INDUSTRIES if i.key == key)
        # every KPI has a presentation spec, or a formula over the results filing's lines (results_derived, 24 Dec 2026), never neither
        units = {k.id: k.unit for k in ind.kpis}
        spec_units = {s.kpi: s.unit for s in specs}
        # 2 (26 Dec): the three readers whose v1 held a withdrawn figure read their documents again under the fixed rules
        # 3 for capgoods and 2 for construction (27 Dec, task #938): order book and inflow from mid-row tables (withheld until audited)
        want = {"capgoods": "-deck-3", "construction": "-deck-2"}.get(key) or ("-deck-2" if key in ("airlines", "cinemas", "autos", "coal", "minerals", "shipping", "telecom", "retail", "restaurants", "hotels", "transport_infra") else "-deck-1")
        assert all(units.get(k) == u for k, u in spec_units.items()) and rid.endswith(want)
        assert set(units) == set(spec_units) | {k for k in units if (key, k) in RDV.FORMULAS}
    assert {r for _, r, _, _ in S.READERS} >= set(M.READER.values())


ROWS = {
    "autos": ("Total sales (units) 5,10,000 4,90,000 5,50,000 7.8%\nPassenger vehicles 3,00,000 2,90,000 3,20,000\nExports 60,000 55,000 70,000\n"
              "EV penetration (%) 3.1 4.0 4.5\nAverage selling price (Rs) 6,80,000 7,00,000 7,10,000\n",
              {"vol_total": 550000, "vol_pv": 320000, "vol_export": 70000, "ev_share": 4.5, "asp": 710000}),
    "power": ("Installed capacity (GW) 15.2 16.1 16.5 8.5%\nGross generation (BU) 18.0 19.5 20.1 11%\nPLF (%) 68.2 70.1 71.5\n"
              "Renewable share of capacity (%) 22.0 24.5 25.1\n", {"capacity_mw": 16500, "generation_mu": 20100, "plf": 71.5, "renewable_share": 25.1}),
    "telecom": ("Customers (mn) 380 385 390\nARPU (Rs) 195 205 211\nMonthly churn (%) 2.6 2.5 2.4\nTotal towers 2,10,000 2,15,000 2,20,000\n",
                {"subscribers": 390_000_000, "arpu": 211, "churn": 2.4, "towers": 220000}),
    "steel": ("Crude steel production (mt) 6.5 6.8 7.0\nSales volumes (mt) 6.2 6.4 6.9\nEBITDA/t (Rs) 12,500 10,800 11,900\n"
              "Installed capacity (mtpa) 35.7 35.7 37.7\n", {"steel_production": 7.0, "steel_sales": 6.9, "steel_ebitda_t": 11900, "steel_capacity": 37.7}),
    "nonferrous": ("Aluminium production (kt) 330 335 340\nMetal sales volumes (kt) 320 330 338\nEBITDA per tonne (Rs) 45,000 48,000 52,000\n",
                   {"metal_production": 340, "metal_sales": 338, "nf_ebitda_t": 52000}),
    "fmcg": ("Underlying volume growth (%) 4.0 3.0 5.0\nGross margin (%) 51.2 50.8 52.0\n", {"volume_growth": 5.0, "gross_margin": 52.0}),
    "chemicals": ("Capacity utilisation (%) 72 75 80\nExport share (%) 40 42 45\n", {"capacity_utilisation": 80, "export_share": 45}),
    "realty": ("Pre-sales (Rs crore) 3,500 4,200 4,800\nCollections (Rs crore) 2,800 3,100 3,300\nArea sold (lakh sq ft) 21 24 28\n",
               {"presales": 4800, "collections": 3300, "area_sold": 2.8}),
    "capgoods": ("Order book (Rs crore) 45,000 48,000 52,000\nOrder inflow (Rs crore) 8,000 9,500 11,000\nBook-to-bill (x) 3.1 3.2 3.4\n",
                 {"order_book": 52000, "order_inflow": 11000, "book_to_bill": 3.4}),
    "airlines": ("Passengers carried (mn) 25.1 27.0 28.2\nPassenger load factor (%) 84.1 86.0 82.5\nFleet 380 400 410\n",
                 {"passengers": 28_200_000, "load_factor": 82.5, "fleet": 410}),
    "hotels": ("Occupancy (%) 70 72 74\nARR (Rs) 11,500 12,000 12,800\nRevPAR (Rs) 8,050 8,640 9,470\nTotal rooms 25,000 26,000 26,500\n",
               {"occupancy": 74, "arr": 12800, "revpar": 9470, "rooms": 26500}),
    "retail": ("Number of stores 350 380 395\nRetail area (mn sq ft) 15.2 16.4 17.0\nSame-store sales growth (%) 6.5 8.0 7.2\n",
               {"stores": 395, "retail_area": 17.0, "ssg": 7.2}),
}


@pytest.mark.parametrize("key", sorted(ROWS))
def test_each_industry_reads_its_rows_with_the_unit_converted_and_three_quarters(key):
    text, want = ROWS[key]
    got, checks = _got(key, H + text)
    assert checks == {}
    assert {k: v["Q2 FY27"] for k, v in got.items()} == pytest.approx(want)
    assert all(set(v) == {"Q2 FY26", "Q1 FY27", "Q2 FY27"} for v in got.values())


def test_growth_guidance_and_plans_are_never_read_as_the_kpi():
    text = ("Installed capacity addition planned: 5,000 MW by FY28\nCapacity under construction (MW) 4,000\nGeneration grew 11% YoY in Q2 FY27\n"
            "Order book target of Rs 60,000 crore by FY28\nPre-sales guidance for FY27: Rs 18,000 crore\nTotal sales grew 7.8% YoY\n"
            "We added 25 new stores in the quarter\nPassenger vehicle market share 12.5%\n")
    for key in ("power", "capgoods", "realty", "autos", "retail"):
        got, _ = _got(key, text)
        assert got == {}, key


def test_a_unit_the_kpi_does_not_take_or_a_share_for_a_count_is_dropped_and_counted():
    got, checks = _got("autos", H + "Exports (Rs crore) 6,000 5,500 7,000\nTotal sales (%) 12 13 14\n")
    assert got == {} and checks == {"vol_total: unit not clear": 3}                 # the export line names money: skipped, never a count
    got, checks = _got("hotels", H + "ARR (US$) 140 145 150\n")
    assert got == {}                                                                 # a dollar rate is never read as a rupee one


def test_a_single_figure_in_a_sentence_is_for_the_quarter_the_document_reports_on():
    got, checks = _got("hotels", "Occupancy for the quarter stood at 74%.\nRevPAR was Rs 9,470 in the quarter.")
    assert got == {"occupancy": {"Q2 FY27": 74.0}, "revpar": {"Q2 FY27": 9470.0}} and checks == {}
    got, checks = _got("hotels", "Occupancy for the quarter stood at 74%, with RevPAR of Rs 9,470.")    # two figures in one sentence: neither
    assert got == {} and checks == {"occupancy: 2 figures in the line": 1}


def test_the_unit_words_added_for_these_industries_keep_a_rupee_crore_line_one_unit():
    assert D._unit_candidates("Pre-sales (Rs crore)") == ["Rs crore"]
    assert D._unit_candidates("Installed capacity (GW)") == ["GW"] and D._unit_candidates("Area (lakh sq ft)") == ["lakh sq ft"]
    assert D._unit_candidates("Book-to-bill (x)") == ["x"] and D._unit_candidates("ARPU (Rs)") == ["Rs"]


def test_a_hostile_line_is_read_in_linear_time():
    import time
    t = time.perf_counter()
    for key in M.SPECS:
        D.read_deck(["Total sales " + "8.4 " * 100_000, "Order book " + "(" * 5000, H + "Occupancy " + "x " * 50_000], F, M.SPECS[key])
    assert time.perf_counter() - t < 5.0


# ---------------------------------------------------------------------------------------------------- the job (database)
from test_integration import ingested, make_settings, store  # noqa: E402,F401

ZZ = {"ZZFMCGA": ("Fast Moving Consumer Goods", "Personal Products", "Personal Care"), "ZZAIRA": ("Services", "Transport Services", "Airline"),
      "ZZAUTOA": ("Automobile and Auto Components", "Automobiles", "Passenger Cars & Utility Vehicles")}


@pytest.fixture
async def unseed_more(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "kpi_rule_reads", "document_pages", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - test constants


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_more")
async def test_the_job_reads_a_sector_level_and_a_basic_industry_company_by_rules_and_never_calls_out(store, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    async with store.pool.acquire() as c:
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", [(s,) for s in ZZ])
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'x', $2, $3, $4, 'test', 1) ON CONFLICT (symbol) DO UPDATE SET sector = EXCLUDED.sector, "
                            "industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry", [(s, *v) for s, v in ZZ.items()])
        await c.executemany("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, 'deck', $4, $5::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", [
                                ("https://x/zzfmcga.pdf", "ZZFMCGA", R.DECK, F, json.dumps([H + ROWS["fmcg"][0]])),
                                ("https://x/zzaira.pdf", "ZZAIRA", R.DECK, F, json.dumps([H + ROWS["airlines"][0]])),
                                ("https://x/zzautoa.pdf", "ZZAUTOA", R.CALL, F, json.dumps([H + ROWS["autos"][0]])),
                            ])
    assert await S.has_work(store) is True
    await S.run(store, limit=5000)
    async with store.pool.acquire() as c:
        rows = await c.fetch("SELECT symbol, kpi, kind, reader FROM kpi_rule_values WHERE symbol = ANY($1::text[])", list(ZZ))
    by = {(r["symbol"], r["kpi"]): (r["kind"], r["reader"]) for r in rows}
    assert by[("ZZFMCGA", "gross_margin")] == (R.DECK, "fmcg-deck-1") and by[("ZZAIRA", "load_factor")] == (R.DECK, "airlines-deck-2")
    assert by[("ZZAUTOA", "vol_total")] == (R.CALL, "autos-deck-2")
    async with store.pool.acquire() as c:
        assert set(await S._symbols(c, "sector:Fast Moving Consumer Goods")) >= {"ZZFMCGA"}
        assert set(await S._symbols(c, "basic_industry:Airline")) >= {"ZZAIRA"}


def test_a_times_word_in_a_sentence_or_a_units_word_on_an_amount_line_never_gives_a_value():
    # A14's cautions: "times" sits in sentences ("three times"); a bare "units" must never give an amount KPI a factor
    got, checks = _got("capgoods", "Our order book is now three times the revenue of FY26, at a book-to-bill of about 3.4 times.")
    assert got.get("book_to_bill", {}) in ({}, {"Q2 FY27": 3.4}) and "order_book" not in got
    got, checks = _got("realty", H + "Collections (units) 1,200 1,350 1,500\n")
    assert got == {} and checks == {"collections: unit not clear": 3}
