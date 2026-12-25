"""Task #887 (UPGRADE-PLAN.md L1a), IT - Software (A14): the operating KPIs of an IT company's presentation, press release or call, read by
rules (kpireg/deck_results.py), and the kpi-registry job reading them from the kept documents. Every filing here is made up (no real company's
figures)."""
from __future__ import annotations

import json
import socket
import time
from datetime import date

import pytest

from finlit.kpireg import deck_results as D
from finlit.kpireg import registry as R
from finlit.kpireg import service as S
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from own_cpu import own_cpu

FILED = date(2026, 10, 15)
DECK = """Zeta Infotech Ltd  Investor presentation  Q2 FY27  (Consolidated)
Operating metrics
Particulars Q2 FY26 Q1 FY27 Q2 FY27
Total employees 41,250 42,010 42,880
Attrition (LTM) 14.2% 13.1% 12.6%
Utilisation (excluding trainees) 84.0% 85.1% 85.6%
Utilisation (including trainees) 80.0% 81.1% 81.6%
"""
GEO = """Revenue by geography (% of revenue)
Q2 FY26 Q1 FY27 Q2 FY27
North America 52.1% 51.4% 50.9%
Europe 27.0% 27.9% 28.3%
India 6.2% 6.4% 6.6%
"""
RELEASE = """Highlights of the quarter
Revenue grew 2.1% QoQ in constant currency.
Total contract value of deals won was US$ 1.4 bn in the quarter.
"""


def by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_each_it_kpi_is_read_from_its_row_with_its_period_basis_and_line():
    vals, checks = D.read_it([DECK, GEO, RELEASE], FILED)
    got = by(vals)
    assert checks == {}
    assert got[("headcount", "Q2 FY27")]["value"] == 42880 and got[("headcount", "Q2 FY26")]["value"] == 41250
    assert got[("attrition", "Q1 FY27")]["value"] == 13.1 and "last twelve months" in got[("attrition", "Q1 FY27")]["basis"]
    u = got[("utilisation", "Q2 FY27")]
    assert u["value"] == 85.6 and "excluding trainees" in u["basis"] and u["basis"].startswith("consolidated")   # the line with trainees is not taken
    assert u["quote"] == "Utilisation (excluding trainees) 84.0% 85.1% 85.6%" and u["page"] == 1 and u["period_end"] == date(2026, 9, 30)
    assert (got[("geo_north_america", "Q2 FY27")]["value"], got[("geo_europe", "Q2 FY27")]["value"], got[("geo_india", "Q2 FY27")]["value"]) == \
        (50.9, 28.3, 6.6)
    assert got[("cc_growth", "Q2 FY27")]["value"] == 2.1 and got[("cc_growth", "Q2 FY27")]["basis"] == "qoq"     # the quarter the release reports on
    assert got[("deal_wins", "Q2 FY27")]["value"] == 1400.0 and got[("deal_wins", "Q2 FY27")]["unit"] == "usd_mn"   # US$ 1.4 bn -> 1,400 mn
    assert all(v["unit"] == R.IT.kpis[R.IT.kpi_ids.index(v["kpi"])].unit for v in vals)                          # the registry's own unit


def test_a_month_head_and_heads_read_past_give_the_right_quarters():
    page = "Key metrics (Consolidated)\nSep-25 Jun-26 Sep-26 YoY\nAttrition 15.0% 13.5% 12.0% -300 bps\n"
    got = by(D.read_it([page], FILED)[0])
    assert [got[("attrition", q)]["value"] for q in ("Q2 FY26", "Q1 FY27", "Q2 FY27")] == [15.0, 13.5, 12.0]
    assert D.head_columns("Particulars (₹ crore) Q2FY27 Q1FY27 QoQ Q2FY26 YoY") == [date(2026, 9, 30), date(2026, 6, 30), None, date(2025, 9, 30), None]
    assert D.head_columns("Attrition 13.2% 12.9% 12.1%") is None                    # figures: a row, not a head


def test_an_ambiguous_line_a_wrong_unit_and_an_implausible_figure_are_dropped_and_counted():
    page = ("Highlights (Consolidated)\nAttrition was 13.3% against 14.1% a year ago.\nUtilisation 135% in the quarter.\n"
            "Total contract value was ₹ 1,200 crore.\nGeography split\nNorth America is our largest market\n")
    vals, checks = D.read_it([page], FILED)
    assert vals == []
    assert checks == {"attrition: 2 figures in the line": 1, "utilisation: outside the plausible range": 1, "deal_wins: unit not clear": 1,
                      "geo_north_america: not a row": 1}


def test_a_half_year_figure_is_not_a_quarter_and_a_row_must_fit_its_head():
    page = "Metrics\nQ2 FY26 Q1 FY27 Q2 FY27\nAttrition (LTM) 14.2% 13.1%\nRevenue grew 3.4% YoY in constant currency in H1 FY27.\n"
    vals, checks = D.read_it([page], FILED)
    assert vals == [] and checks == {"attrition: 2 figures for 3 columns": 1, "cc_growth: not a quarter": 1}


def test_consolidated_is_preferred_and_two_different_figures_on_one_basis_drop_both():
    std = "Standalone metrics\nQ2 FY27\nTotal employees 30,000\n"
    con = "Consolidated metrics\nQ2 FY27\nTotal employees 42,880\n"
    assert by(D.read_it([std, con], FILED)[0])[("headcount", "Q2 FY27")]["value"] == 42880
    vals, checks = D.read_it(["Q2 FY27\nAttrition 12.6%\n", "Q2 FY27\nAttrition 12.9%\n"], FILED)
    assert vals == [] and checks == {"attrition: two different figures for one quarter": 1}


def test_a_period_after_the_document_is_dropped():
    vals, checks = D.read_it(["Q3 FY27\nAttrition 12.6%\n"], FILED)
    assert vals == [] and checks == {"attrition: a period after the document": 1}


def test_a_hostile_long_line_is_read_in_linear_time():
    with own_cpu() as took:             # this thread's own user CPU time, collector paused (tests/own_cpu.py): neither a busy runner nor other tests' garbage can fail it
        D.read_it(["Attrition " + "1 " * 200_000, "Q2 FY27 " * 400 + "x", ("utilisation " + "a" * 5000 + " ") * 50], FILED)
        D.head_columns("Q2 FY27 " * 180)
    assert took() < 2.0


# ---------------------------------------------------------------------------------------------------- the job and the table (Postgres)
CO = ("ZZITCO", "Computers - Software & Consulting", "ZZ Infotech")


@pytest.fixture
async def unseed_it(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("kpi_rule_values", "kpi_rule_reads", "document_pages", "company_classification", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = $1", CO[0])   # nosec B608 - constant table names


@pytest.mark.integration
@pytest.mark.usefixtures("unseed_it")
async def test_the_job_reads_a_kept_presentation_once_by_rules_and_never_calls_out(app, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    st = app.state.store
    async with st.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING", CO[0], CO[2])
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ($1, 'Information Technology', 'Information Technology', 'IT - Software', $2, 'test', 1) ON CONFLICT (symbol) "
                        "DO UPDATE SET industry = 'IT - Software', basic_industry = EXCLUDED.basic_industry", CO[0], CO[1])
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, $2, $3, $4, $5, $6::jsonb) "
                        "ON CONFLICT (link) DO NOTHING", "https://x/zzit-deck.pdf", CO[0], R.DECK, "Q2 FY27 presentation", FILED,
                        json.dumps([DECK, GEO]))
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    assert await S.has_work(st) is True
    res = await S.run(st)
    assert D.IT_READER in res["readers"] and res["values"] >= 18
    async with st.pool.acquire() as c:
        rows = await c.fetch("SELECT kpi, kind, reader, page FROM kpi_rule_values WHERE symbol = $1", CO[0])
        status, first = await c.fetchrow("SELECT status, made_at FROM kpi_rule_reads WHERE link = 'https://x/zzit-deck.pdf'")
    assert len(rows) == 18 and {r["kind"] for r in rows} == {R.DECK} and {r["reader"] for r in rows} == {D.IT_READER} and status == "ok"
    await S.run(st)                                                                              # read once per reader version
    async with st.pool.acquire() as c:
        assert await c.fetchval("SELECT made_at FROM kpi_rule_reads WHERE link = 'https://x/zzit-deck.pdf'") == first
    monkeypatch.undo()
    async with new_client(app) as out:
        b = (await out.get(f"/api/kpi-registry/company/{CO[0]}")).json()
        a = b["company"]["kpis"]["attrition"][0]
        assert b["industry"] == "IT - Software" and a["quarter"] == "Q2 FY27" and a["value"] == 12.6 and a["source"] == "rules"
        assert a["document"]["kind"] == R.DECK and a["document"]["page"] == 1 and a["quoteHasLabel"] is True
        assert b["company"]["kpis"]["deal_wins"][0]["reason"] == "not_printed"         # read, and the presentation does not print it
        rd = (await out.get("/api/kpi-registry/readers")).json()["readers"]
        assert rd[D.IT_READER]["values"]["rows"] >= 18
        smp = (await out.get(f"/api/kpi-registry/readers/sample?reader={D.IT_READER}&reason=x")).json()
        assert smp["reader"] == D.IT_READER and smp["samples"] == []

