"""Task #887 (A14; the coordinator's depth-rule item of 21 Dec 2026): the generic operating-figures reader (kpireg/ops_results.py) for companies
in any industry the KPI registry's readers do not cover: installed capacity, production, sales volume and capacity utilisation, from annual
reports, presentations and results releases, by rules. Every filing here is made up (no real company's figures)."""
from __future__ import annotations

import json
import socket
import time
from datetime import date

import pytest

from finlit.kpireg import ops_results as O
from finlit.kpireg import service as S
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

AR_FILED = date(2026, 8, 28)
ANNUAL = """Delta Wagons Ltd  Annual Report 2025-26  (Standalone)
Operational highlights FY 2024-25 FY 2025-26
Installed capacity (units per annum) 9,600 12,000
Production (units) 7,850 9,420
Capacity utilisation 82% 79%
"""
SENTENCES = """Our plant at Pune has an installed capacity of 1.2 MTPA.
Revenue from operations ₹ 2,340 crore; production up 12%.
"""


def by(vals):
    return {(v["kpi"], v["period"], v["unit"]): v for v in vals}


def test_an_annual_reports_year_heads_give_each_figure_its_year_unit_and_line():
    vals, checks = O.read_ops([ANNUAL, SENTENCES], AR_FILED, "Annual report")
    got = by(vals)
    assert got[("ops_capacity", "FY26", "units")]["value"] == 12000 and got[("ops_capacity", "FY25", "units")]["value"] == 9600
    assert got[("ops_production", "FY26", "units")]["period_end"] == date(2026, 3, 31) and got[("ops_production", "FY26", "units")]["period_kind"] == "year"
    assert got[("ops_utilisation", "FY25", "%")]["value"] == 82.0
    assert got[("ops_capacity", "FY26", "mtpa")]["value"] == 1.2                 # a sentence, the report's own year; another product: its own row
    assert got[("ops_production", "FY26", "units")]["quote"] == "Production (units) 7,850 9,420" and got[("ops_production", "FY26", "units")]["page"] == 1
    assert checks == {"ops_production: an amount in rupees on the line": 1}      # a rupee amount on a line is never read


def test_quarter_heads_megawatts_and_power_units():
    page = ("Sigma Power Ltd Q2 FY27 investor presentation (Consolidated)\nQ2 FY26 Q1 FY27 Q2 FY27\nGeneration (MU) 1,210 1,330 1,295\n"
            "Plant load factor (%) 71.2% 76.5% 73.0%\nInstalled capacity 2.4 GW\n")
    vals, checks = O.read_ops([page], date(2026, 11, 5))
    got = by(vals)
    assert [got[("ops_production", q, "MU")]["value"] for q in ("Q2 FY26", "Q1 FY27", "Q2 FY27")] == [1210, 1330, 1295]
    assert got[("ops_utilisation", "Q2 FY27", "%")]["basis"] == "consolidated"
    assert checks == {"ops_capacity: 1 figures for 3 columns": 1}                # one figure under three heads: which one is never guessed
    assert O.read_ops(["Q2 FY27\nInstalled capacity (MW) 2,400\n"], date(2026, 11, 5))[0][0]["value"] == 2400
    assert O.read_ops(["FY26\nInstalled capacity (GW) 2.4\n"], AR_FILED, "Annual report")[0][0]["value"] == 2400.0     # GW -> MW


def test_each_unit_family_converts_and_an_unclear_or_mixed_unit_is_dropped():
    one = lambda txt: O.read_ops([txt], AR_FILED, "Annual report")
    assert one("FY26\nProduction (lakh tonnes) 12.5\n")[0][0]["value"] == 1.25 and one("FY26\nProduction (lakh tonnes) 12.5\n")[0][0]["unit"] == "mt"
    assert one("FY26\nSales volume ('000 tonnes) 3,200\n")[0][0]["value"] == 3.2
    assert one("FY26\nInstalled capacity (tpa) 4,50,000\n")[0][0]["value"] == 0.45 and one("FY26\nInstalled capacity (tpa) 4,50,000\n")[0][0]["unit"] == "mtpa"
    assert one("FY26\nProduction (lakh sq ft) 42\n")[0][0]["value"] == 4.2
    assert one("FY26\nProduction (lakh litres) 15\n")[0][0]["value"] == 1500.0
    assert one("FY26\nProduction (MT) 1,23,456\n") == ([], {"ops_production: unit not clear": 1})          # MT: million or metric tonnes
    assert one("FY26\nProduction 9,420\n") == ([], {"ops_production: unit not clear": 1})
    assert one("FY26\nProduction (tonnes and units) 9,420\n") == ([], {"ops_production: unit not clear": 1})
    assert one("FY26\nCapacity utilisation (units) 82\n") == ([], {"ops_utilisation: a unit (units) capacity utilisation does not take": 1})


def test_plans_growth_and_ambiguous_lines_are_not_read_and_ranges_hold():
    page = ("FY26\nCapacity expansion of 2 MTPA planned by FY29.\nProduction grew 12% on the year.\nProduction was 9,420 units against 8,100 units.\n"
            "Capacity utilisation 182%\nSales volume of 7,500 units in H1 FY27.\n")
    vals, checks = O.read_ops([page], AR_FILED, "Annual report")
    assert vals == []
    assert checks == {"ops_production: 2 figures in the line": 1, "ops_utilisation: outside the plausible range": 1,
                      "ops_sales_volume: not a quarter or a year": 1}


def test_two_different_figures_for_one_period_drop_both_and_consolidated_is_preferred():
    std = "Standalone\nFY26\nProduction (units) 9,000\n"
    con = "Consolidated\nFY26\nProduction (units) 9,420\n"
    assert by(O.read_ops([std, con], AR_FILED, "Annual report")[0])[("ops_production", "FY26", "units")]["value"] == 9420
    vals, checks = O.read_ops(["FY26\nProduction (units) 9,000\n", "FY26\nProduction (units) 9,420\n"], AR_FILED, "Annual report")
    assert vals == [] and checks == {"ops_production: two different figures for one period": 1}


def test_heads_of_years_and_quarters():
    assert O.period_heads("Particulars FY 2024-25 FY 2025-26 YoY") == [(date(2025, 3, 31), "year"), (date(2026, 3, 31), "year"), None]
    assert O.period_heads("2024-25 2025-26") == [(date(2025, 3, 31), "year"), (date(2026, 3, 31), "year")]
    assert O.period_heads("Q2 FY26 Q1 FY27 Q2 FY27") == [(date(2025, 9, 30), "quarter"), (date(2026, 6, 30), "quarter"), (date(2026, 9, 30), "quarter")]
    assert O.period_heads("2024-27 total") is None and O.period_heads("Production (units) 7,850 9,420") is None
    assert O.doc_year(date(2026, 8, 28)) == date(2026, 3, 31) and O.doc_year(date(2026, 3, 10)) == date(2025, 3, 31)


def test_a_year_figure_is_sourced_as_the_annual_report_for_that_year():
    v = {"period": "FY26", "period_end": date(2026, 3, 31), "link": "https://nsearchives.nseindia.com/annual/zz.pdf", "filed": AR_FILED,
         "kind": "Annual report", "page": 4}
    src = O.src_of(v, "Delta Wagons")
    assert src["doc"] == "Delta Wagons, annual report for FY26" and src["page"] == 4 and src["kind"] == "annual_report"
    assert O.src_of(dict(v, link="http://insecure.example/x.pdf"), "Delta Wagons") is None


def test_a_hostile_long_line_is_read_in_linear_time():
    started = time.monotonic()
    O.read_ops(["Production (units) " + "1 " * 200_000, "FY 2025-26 " * 300 + "x", ("installed capacity " + "a" * 4000 + " ") * 60], AR_FILED, "Annual report")
    O.period_heads("FY 2025-26 " * 130)
    assert time.monotonic() - started < 3.0


# ---------------------------------------------------------------------------------------------------- the job, the route, the fact file (Postgres)
COS = [("ZZOPSW", "Railway Wagons", "Railway Wagons", "ZZ Wagons"), ("ZZOPSB", "Banks", "Private Sector Bank", "ZZ Ops Bank")]


@pytest.fixture
async def unseed_ops(store):  # noqa: F811
    yield
    syms = [c[0] for c in COS]
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "ops_reads", "kpi_rule_reads", "document_pages", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", syms)   # nosec B608 - constant table names


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_ops")
async def test_the_job_reads_only_companies_no_registry_reader_covers_once_and_never_calls_out(app, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    st = app.state.store
    async with st.pool.acquire() as c:
        for sym, ind, basic, name in COS:
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING", sym, name)
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'X', 'X', $2, $3, 'test', 1) ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, "
                            "basic_industry = EXCLUDED.basic_industry", sym, ind, basic)
            await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, 'Annual report', 'AR', $3, $4::jsonb) "
                            "ON CONFLICT (link) DO NOTHING", f"https://nsearchives.nseindia.com/zz/{sym}-ar.pdf", sym, AR_FILED, json.dumps([ANNUAL]))
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    assert await O.has_work(st) is True
    res = await O.run(st)
    async with st.pool.acquire() as c:
        vals = await c.fetch("SELECT symbol, kpi, reader, kind FROM kpi_rule_values WHERE symbol = ANY($1::text[])", [x[0] for x in COS])
        reads = await c.fetch("SELECT link, reader, status FROM ops_reads WHERE symbol = ANY($1::text[])", [x[0] for x in COS])
        first = await c.fetchval("SELECT made_at FROM ops_reads WHERE symbol = 'ZZOPSW'")
    assert {v["symbol"] for v in vals} == {"ZZOPSW"} and {v["reader"] for v in vals} == {O.READER} and len(vals) == 6   # the bank: the registry's
    assert {v["kind"] for v in vals} == {"Annual report"} and [(r["reader"], r["status"]) for r in reads] == [(O.READER, "ok")]
    assert res["values"] >= 6
    await O.run(st)
    async with st.pool.acquire() as c:
        assert await c.fetchval("SELECT made_at FROM ops_reads WHERE symbol = 'ZZOPSW'") == first                    # read once per reader version
        assert await c.fetchval("SELECT count(*) FROM kpi_rule_reads WHERE symbol = 'ZZOPSW'") == 0                  # the registry's log untouched
    monkeypatch.undo()
    from finlit.kpireg import service as KS
    async with new_client(app) as out:
        # 27 Dec 2026: the reader is withheld (8 of its 10 live values wrong): its rows stay stored, the route shows none of them
        held = (await out.get("/api/kpi-registry/ops/industry/railway-wagons")).json()
        assert held["nseName"] == "Railway Wagons" and held["status"] == "no values read yet" and not held["companies"]
        # the shape, once the reader is rebuilt and released (the hold lifted here only)
        monkeypatch.setattr(KS, "WITHHELD_READERS", {})
        b = (await out.get("/api/kpi-registry/ops/industry/railway-wagons")).json()
        assert b["nseName"] == "Railway Wagons" and b["status"] == "ok" and b["reader"] == O.READER
        row = next(c for c in b["companies"] if c["symbol"] == "ZZOPSW")["values"]
        cap = row["ops_capacity"]
        assert cap["value"] == 12000 and cap["unit"] == "units" and cap["period"] == "FY26" and cap["asPrinted"] == "12,000 units"
        assert cap["source"] == "filing" and cap["document"]["kind"] == "Annual report" and cap["document"]["page"] == 1
        assert cap["src"]["doc"] == "ZZ Wagons, annual report for FY26"
        banks = (await out.get("/api/kpi-registry/ops/industry/banks")).json()
        assert all(c["symbol"] != "ZZOPSB" for c in banks["companies"]) and banks["coveredByRegistry"] >= 1
        assert (await out.get("/api/kpi-registry/ops/industry/no-such-group")).status_code == 404
        smp = (await out.get(f"/api/kpi-registry/readers/sample?reader={O.READER}&reason=x")).json()
        assert smp["reader"] == O.READER and smp["samples"] == []


def test_the_fact_builder_takes_the_operating_figures_for_an_industry_the_registry_does_not_cover(monkeypatch):
    import importlib.util
    from pathlib import Path
    spec = importlib.util.spec_from_file_location("drf", Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py")
    drf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(drf)
    asked = []

    def get(base, path, tries=1):
        asked.append(path)
        return {"reader": O.READER, "measures": [], "rule": "r", "companies": [{"symbol": "AAA", "values": {"ops_capacity": {"value": 1}}},
                                                                             {"symbol": "BBB", "values": {}}]}
    monkeypatch.setattr(drf, "get", get)
    k = drf.kpis_of("https://x", "Railway Wagons", "sub", ["AAA"], "Railway Wagons")
    assert asked == ["/api/kpi-registry/ops/industry/railway-wagons"] and k["status"] == "ok" and [c["symbol"] for c in k["companies"]] == ["AAA"]
    assert drf.kpis_of("https://x", "Railway Wagons", "sector")["status"].startswith("not at the sector level")


def test_the_generic_reader_never_writes_a_registry_kpi_id():
    from finlit.kpireg import registry as R
    ids = {k.id for ind in R.INDUSTRIES for k in ind.kpis}
    assert not ids & {s.kpi for s in O.SPECS} and all(s.kpi.startswith("ops_") for s in O.SPECS)
    assert O.READER not in {e[1] for e in S.READERS}
