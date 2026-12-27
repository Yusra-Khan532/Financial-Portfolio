"""Task #888 (ESG): a company's BRSR figures read by rules from its annual report (finlit/kpireg/brsr.py), the industry block and the fact
file. The report below is made up for the tests (its rows follow SEBI's BRSR format; no figure is any company's)."""
from __future__ import annotations

import time
from datetime import date

from finlit.kpireg import brsr as B

FILED = date(2026, 8, 10)

BRSR = """SECTION C: PRINCIPLE WISE PERFORMANCE DISCLOSURE
PRINCIPLE 6 Businesses should respect and make efforts to protect and restore the environment
1. Details of total energy consumption (in Giga Joules) and energy intensity, in the following format:
Parameter FY 2025-26 (Current Financial Year) FY 2024-25 (Previous Financial Year)
From renewable sources
Total electricity consumption (A) 1,20,000 1,00,000
Total energy consumed from renewable sources (A+B+C) 1,50,000 1,20,000
From non-renewable sources
Total energy consumed from non-renewable sources (D+E+F) 8,50,000 8,80,000
Total energy consumption (A+B+C+D+E+F) 10,00,000 10,00,000
Energy intensity per rupee of turnover (Total energy consumed / Revenue from operations) 0.0000250 0.0000270
3. Provide details of the following disclosures related to water, in the following format:
Parameter FY 2025-26 FY 2024-25
Water withdrawal by source (in kilolitres)
Total volume of water withdrawal (in kilolitres) (i + ii + iii + iv + v) 5,40,000 5,10,000
Total volume of water consumption (in kilolitres) 3,20,000 3,05,000
7. Please provide details of greenhouse gas emissions (Scope 1 and Scope 2 emissions) & its intensity, in the following format:
Parameter Unit FY 2025-26 FY 2024-25
Total Scope 1 emissions (Break-up of the GHG into CO2, CH4, N2O, HFCs, PFCs, SF6, NF3, if available) Metric tonnes of CO2 equivalent 45,000 43,500
Total Scope 2 emissions (Break-up of the GHG into CO2, CH4, N2O, HFCs, PFCs, SF6, NF3, if available) Metric tonnes of CO2 equivalent 30,200 31,000
"""

EMPLOYEES = """SECTION A: GENERAL DISCLOSURES
IV. Employees
20. Details as at the end of Financial Year (FY 2025-26):
a. Employees and workers (including differently abled):
S. No. Particulars Total (A) Male No. (B) % (B / A) Female No. (C) % (C / A)
1. Permanent (D) 4,000 3,200 80% 800 20%
2. Other than Permanent (E) 1,000 900 90% 100 10%
3. Total employees (D + E) 5,000 4,100 82% 900 18%
"""


def _by(rows):
    return {(r["kpi"], r["period"]): r for r in rows}


def test_the_brsr_core_figures_are_read_for_both_years_with_their_units_converted_and_their_page():
    rows, checks = B.read(["cover", BRSR], FILED)
    assert checks == {}
    g = _by(rows)
    assert g[("energy_gj", "FY26")]["value"] == 1_000_000 and g[("energy_re_gj", "FY25")]["value"] == 120_000
    assert g[("energy_intensity", "FY26")]["value"] == 0.000025 and g[("energy_intensity", "FY26")]["unit"] == "as printed"
    assert g[("scope1_t", "FY26")]["value"] == 45_000 and g[("scope2_t", "FY25")]["value"] == 31_000 and g[("scope1_t", "FY26")]["unit"] == "tCO2e"
    assert g[("water_withdrawal_kl", "FY26")]["value"] == 540_000 and g[("water_consumption_kl", "FY25")]["value"] == 305_000
    assert g[("scope1_t", "FY26")]["page"] == 2 and g[("scope1_t", "FY26")]["quote"].startswith("Total Scope 1 emissions")
    assert g[("energy_gj", "FY26")]["basis"] == "unit printed: Giga Joules" and g[("energy_gj", "FY26")]["period_end"] == date(2026, 3, 31)
    assert ("energy_gj", "FY26") in g and not any(r["kpi"] == "energy_gj" and r["value"] == 850_000 for r in rows)   # never the non-renewable line


def test_units_are_converted_and_a_figure_whose_unit_is_not_clear_is_dropped():
    tj = BRSR.replace("(in Giga Joules)", "(in TJ)")
    g = _by(B.read([tj], FILED)[0])
    assert g[("energy_gj", "FY26")]["value"] == 1_000_000_000                          # 10,00,000 TJ = 1,000,000,000 GJ
    kt = BRSR.replace("Metric tonnes of CO2 equivalent 45,000", "'000 tonnes of CO2 equivalent 45")
    assert _by(B.read([kt], FILED)[0])[("scope1_t", "FY26")]["value"] == 45_000
    none = BRSR.replace("(in Giga Joules)", "(in Joules or multiples)")
    rows, checks = B.read([none], FILED)
    assert not any(r["kpi"] == "energy_gj" for r in rows) and checks["energy_gj: unit not clear"] == 1
    assert checks["energy_re_gj: unit not clear"] == 1 and any(r["kpi"] == "energy_intensity" for r in rows)   # intensity kept as printed


def test_a_row_with_the_wrong_number_of_figures_a_repeat_that_disagrees_and_renewable_above_total_are_dropped():
    short = BRSR.replace("Total Scope 2 emissions (Break-up of the GHG into CO2, CH4, N2O, HFCs, PFCs, SF6, NF3, if available) Metric tonnes of CO2 "
                         "equivalent 30,200 31,000", "Total Scope 2 emissions Metric tonnes of CO2 equivalent 30,200")
    rows, checks = B.read([short], FILED)
    assert not any(r["kpi"] == "scope2_t" for r in rows) and checks == {"scope2_t: 1 figures for 2 years": 1}
    again = BRSR + "\nParameter FY 2025-26 FY 2024-25\nTotal Scope 1 emissions Metric tonnes of CO2 equivalent 46,000 43,500\n"
    rows, checks = B.read([again], FILED)
    g = _by(rows)
    assert ("scope1_t", "FY26") not in g and g[("scope1_t", "FY25")]["value"] == 43_500 and checks == {"scope1_t: two different figures for the year": 1}
    over = BRSR.replace("renewable sources (A+B+C) 1,50,000", "renewable sources (A+B+C) 11,50,000")
    rows, checks = B.read([over], FILED)
    assert ("energy_re_gj", "FY26") not in _by(rows) and checks == {"energy_re_gj: above the total": 1}


def test_the_employees_row_gives_the_total_and_the_womens_share_only_when_it_adds_up():
    g = _by(B.read([EMPLOYEES], FILED)[0])
    assert g[("employees", "FY26")]["value"] == 5000 and g[("employees_women_pct", "FY26")]["value"] == 18.0
    bad = EMPLOYEES.replace("5,000 4,100 82% 900 18%", "5,000 4,300 82% 900 18%")
    rows, checks = B.read([bad], FILED)
    assert rows == [] and checks == {"employees: the row does not add up or is not total, men, %, women, %": 1}


def test_year_heads_and_no_year_and_a_year_after_the_report():
    assert B.years("FY 2025-26 (Current Financial Year) FY 2024-25 (Previous Financial Year)") == [date(2026, 3, 31), date(2025, 3, 31)]
    assert B.years("2024-25 2025-26") == [date(2026, 3, 31), date(2025, 3, 31)] and B.years("FY26 only") is None
    rows, checks = B.read(["Total Scope 1 emissions Metric tonnes 1 2\n"], FILED)
    assert rows == [] and checks == {"scope1_t: no year columns": 1}
    rows, checks = B.read([BRSR], date(2026, 2, 1))                                  # filed before FY26 ended: its FY26 column is not kept
    assert all(r["period"] == "FY25" for r in rows) and checks["scope1_t: a year after the report"] == 1


def test_renewable_share_needs_both_figures_from_the_same_report():
    rows = [dict(r, link="https://x/ar.pdf") for r in B.read([BRSR], FILED)[0]]
    assert B.renewable_share(rows, date(2026, 3, 31)) == 15.0
    assert B.renewable_share([r for r in rows if r["kpi"] != "energy_re_gj"], date(2026, 3, 31)) is None


def test_a_hostile_line_is_read_in_linear_time():
    t = time.perf_counter()
    B.read(["Parameter FY 2025-26 FY 2024-25\nTotal Scope 1 emissions " + "(" * 100_000, "Total energy consumption " + "1 " * 200_000,
            "Total volume of water withdrawal " + "kilo litres " * 50_000], FILED)
    assert time.perf_counter() - t < 2.0


# ---------------------------------------------------------------------------------------------------- the industry block (pure)
from finlit.kpireg import esg as E  # noqa: E402


def _vals(sym, link, page_text=BRSR, filed=FILED):
    return [dict(r, symbol=sym, link=link, filed=filed) for r in B.read([page_text, EMPLOYEES], filed)[0]]


def test_the_industry_block_sums_and_medians_the_newest_common_year_and_names_every_company_without_a_figure():
    vals = _vals("AAA", "https://x/aaa.pdf") + _vals("BBB", "https://x/bbb.pdf", BRSR.replace("45,000 43,500", "15,000 14,000"))
    s = E.summary(["AAA", "BBB", "CCC", "DDD"], {"AAA": "A Ltd"}, vals, {"AAA": FILED, "BBB": FILED, "CCC": FILED})
    assert s["year"] == "FY26" and s["reporting"] == 2 and s["companies"] == 4
    sc1 = s["measures"]["scope1_t"]
    assert sc1["sum"] == 60_000 and sc1["companies"] == 2 and sc1["by"][0] == {
        "symbol": "AAA", "name": "A Ltd", "value": 45_000.0, "document": {"kind": "Annual report", "link": "https://x/aaa.pdf", "filed": "2026-08-10",
                                                                          "page": 1}, "quote": sc1["by"][0]["quote"]}
    assert s["measures"]["renewable_pct"]["median"] == 15.0 and s["measures"]["employees_women_pct"]["median"] == 18.0
    assert s["measures"]["energy_intensity"]["median"] == 0.000025                   # intensities are never summed
    why = {m["symbol"]: m["why"] for m in s["notReported"]}
    assert "could not read" in why["CCC"] and why["DDD"] == "FinLit keeps no annual report of the company" and s["notReportedCount"] == 2
    assert "never counted as 0" in s["note"]


def test_no_figure_at_all_gives_no_year_and_every_company_its_reason():
    s = E.summary(["AAA"], {}, [], {})
    assert s["year"] is None and s["measures"] == {} and s["notReported"][0]["why"] == "FinLit keeps no annual report of the company"


# ---------------------------------------------------------------------------------------------------- the job, the route and the fact file
import importlib.util  # noqa: E402
import json  # noqa: E402
import socket  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from test_auth import app, new_client  # noqa: E402,F401
from test_integration import ingested, make_settings, store  # noqa: E402,F401

ZZ = ("ZZESGA", "ZZESGB")


@pytest.fixture
async def unseed_esg(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "kpi_rule_reads", "document_pages", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - test constants


async def _seed(st):
    async with st.pool.acquire() as c:
        await c.executemany("INSERT INTO companies (symbol, name) VALUES ($1, $1) ON CONFLICT (symbol) DO NOTHING", [(s,) for s in ZZ])
        await c.executemany("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'x', 'ZZ Sector', 'ZZ ESG Industry', 'ZZ Basic', 'test', 1) ON CONFLICT (symbol) DO UPDATE SET "
                            "industry = 'ZZ ESG Industry'", [(s,) for s in ZZ])
        filler = ["Chairman's message " * 50] * 40
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'ZZESGA', 'Annual report', 'AR', $2, "
                        "$3::jsonb) ON CONFLICT (link) DO NOTHING", "https://x/zzesga-ar.pdf", FILED, json.dumps(filler + [BRSR, EMPLOYEES] + filler))


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_esg")
async def test_the_job_reads_the_brsr_pages_only_once_and_the_route_gives_the_block(app, monkeypatch):  # noqa: F811
    st = app.state.store
    await _seed(st)
    real = socket.getaddrinfo

    def no_net(host, *a, **k):
        if host not in ("localhost", "127.0.0.1", "::1"):
            raise AssertionError("no outside host is called")
        return real(host, *a, **k)
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    assert await E.has_work(st) is True
    res = await E.run(st, limit=5000)
    assert res["withValues"] >= 1 and res["values"] >= 16
    async with st.pool.acquire() as c:
        pages = {r["kpi"]: r["page"] for r in await c.fetch("SELECT kpi, page FROM kpi_rule_values WHERE symbol = 'ZZESGA' AND period = 'FY26'")}
    assert pages["scope1_t"] == 41 and pages["employees"] == 42                          # the page numbers of the whole report, not the pages read
    assert await E.has_work(st) is False
    async with new_client(app) as out:
        r = await out.get("/api/industry-facts/esg", params={"level": "industry", "name": "ZZ ESG Industry"})
        assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
        b = r.json()
        assert b["year"] == "FY26" and b["measures"]["scope1_t"]["sum"] == 45_000 and b["measures"]["scope1_t"]["by"][0]["document"]["page"] == 41
        assert b["notReported"] == [{"symbol": "ZZESGB", "name": "ZZESGB", "why": "FinLit keeps no annual report of the company"}]
        assert (await out.get("/api/industry-facts/esg", params={"level": "nope", "name": "x y"})).status_code == 400
        assert (await out.get("/api/industry-facts/esg", params={"level": "industry", "name": "No Such Industry"})).status_code == 404


def _facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_esg", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_refresh_esg_adds_the_block_alone_and_esg_of_records_why_when_the_route_fails(tmp_path, monkeypatch):
    facts = _facts()
    old = {"industry": "Cement & Cement Products", "group": {"level": "industry", "value": "Cement & Cement Products"}, "companies": [], "aggregate": {}}
    p = tmp_path / "f.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    calls = []
    monkeypatch.setattr(facts, "get", lambda base, path, tries=3: calls.append(path) or {"year": "FY26", "measures": {"scope1_t": {"sum": 1}}})
    new = facts.refresh(p, "https://x", ["esg"])
    assert new["esg"]["status"] == "ok" and new["esg"]["year"] == "FY26" and calls == ["/api/industry-facts/esg?level=industry&name=Cement%20%26%20Cement%20Products"]
    assert {k: v for k, v in new.items() if k not in ("esg", "refreshed")} == old

    def boom(base, path, tries=3):
        raise OSError("down")
    monkeypatch.setattr(facts, "get", boom)
    assert facts.esg_of("https://x", "industry", "Cement") == {"status": "not available: OSError"}


# ---------------------------------------------------------------------------------------------------- waste, safety and the value chain
MORE = """PRINCIPLE 6
9. Provide details related to waste management by the entity, in the following format:
Parameter FY 2025-26 FY 2024-25
Total Waste generated (in metric tonnes)
Plastic waste (A) 120 110
E-waste (B) 15 12
Total (A+B+C+D+E+F+G+H) 2,450 2,300
PRINCIPLE 3
11. Details of safety related incidents, in the following format:
Safety Incident/Number Category FY 2025-26 FY 2024-25
Lost Time Injury Frequency Rate (LTIFR) (per one million-person hours worked) Employees 0.12 0.15
Workers 0.31 0.36
Total recordable work-related injuries Employees 4 6
No. of fatalities Employees 0 0
Workers 1 2
PRINCIPLE 8
4. Percentage of input material (inputs to total inputs by value) sourced from suppliers:
FY 2025-26 FY 2024-25
Directly sourced from MSMEs/ small producers 24.5% 22.0%
Directly from within India 81% 79%
"""


def test_waste_safety_and_value_chain_rows_are_read_for_both_years():
    rows, checks = B.read([MORE], FILED)
    assert checks == {}
    g = _by(rows)
    assert g[("waste_t", "FY26")]["value"] == 2450 and g[("waste_t", "FY25")]["value"] == 2300 and g[("waste_t", "FY26")]["unit"] == "t"
    assert g[("ltifr_employees", "FY26")]["value"] == 0.12 and g[("ltifr_workers", "FY25")]["value"] == 0.36
    assert g[("fatalities_employees", "FY26")]["value"] == 0 and g[("fatalities_workers", "FY26")]["value"] == 1
    assert g[("fatalities_workers", "FY26")]["quote"] == "No. of fatalities Employees 0 0 / Workers 1 2"   # its label line kept (27 Dec)
    assert g[("ltifr_employees", "FY26")]["basis"] == "per one million person-hours"
    assert g[("msme_sourcing_pct", "FY26")]["value"] == 24.5 and g[("india_sourcing_pct", "FY25")]["value"] == 79
    assert not any(r["kpi"] == "waste_t" and r["value"] in (120, 15) for r in rows)          # the parts are never the total


def test_a_fraction_of_a_fatality_a_waste_total_without_a_unit_and_a_share_above_100_are_dropped():
    bad = (MORE.replace("Workers 1 2", "Workers 1.5 2").replace("(in metric tonnes)", "(in units)")
               .replace("Directly from within India 81% 79%", "Directly from within India 181% 79%"))
    rows, checks = B.read([bad], FILED)
    g = _by(rows)
    assert ("fatalities_workers", "FY26") not in g and ("fatalities_workers", "FY25") in g
    assert not any(r["kpi"] == "waste_t" for r in rows) and checks["waste_t: unit not clear"] == 1
    assert ("india_sourcing_pct", "FY26") not in g and checks["india_sourcing_pct: outside the plausible range"] == 1


def test_the_industry_block_medians_the_rates_and_sums_the_counts():
    vals = [dict(r, symbol=s, link=f"https://x/{s}.pdf", filed=FILED) for s, page in (("AAA", MORE), ("BBB", MORE.replace("Workers 1 2", "Workers 3 2")))
            for r in B.read([page], FILED)[0]]
    s = E.summary(["AAA", "BBB"], {}, vals, {"AAA": FILED, "BBB": FILED})
    assert s["measures"]["fatalities_workers"]["sum"] == 4 and s["measures"]["ltifr_workers"]["median"] == 0.31
    assert s["measures"]["waste_t"]["sum"] == 4900 and s["measures"]["msme_sourcing_pct"]["median"] == 24.5
