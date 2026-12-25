"""Task #889 (UPGRADE-PLAN.md section 3 point 5; the 20 Dec run's gap M6 Q11, "no TCS/HCLTech geography"): a company whose quarterly results print
its segments by business gives its revenue by geography in its annual report (Ind AS 108's entity-wide disclosure, "information about
geographical areas"), read by rules here (finlit/kpireg/geo_annual.py), a full year at a time. The pages below are made up for the tests; no
figure is any company's."""
from __future__ import annotations

import json
import socket
import time
from datetime import date

import pytest

from finlit.kpireg import geo_annual as GA
from finlit.kpireg import mix as MX
from finlit.kpireg import segments as SG
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

FILED = date(2026, 6, 20)
NOTE = """Notes to the Consolidated Financial Statements for the year ended March 31, 2026
(All amounts in Rs crore, unless otherwise stated)
34. Segment information
(c) Information about geographical areas
The Group's revenue from external customers by location of customers and its non-current assets by location of assets are:
Particulars Year ended March 31, 2026 Year ended March 31, 2025
Revenue from external customers
India 12,400.50 11,020.00
North America 30,150.25 27,890.10
Europe 18,300.00 17,100.40
Rest of the world 6,149.25 5,989.50
Total 67,000.00 62,000.00
Non-current assets
India 9,800.00 9,100.00
Outside India 2,200.00 2,000.00
Total 12,000.00 11,100.00
"""


def _by(rows):
    return {(r["segment"], r["period"]): r for r in rows}


def test_the_annual_reports_geography_note_gives_both_years_with_shares_and_the_source():
    rows, checks = GA.read(["cover page", NOTE], FILED)
    assert checks == {}
    g = _by(rows)
    assert {r["period"] for r in rows} == {"FY26", "FY25"} and len(rows) == 8                           # revenue only, never the assets
    na = g[("North America", "FY26")]
    assert na["kind"] == "geography" and na["annual"] is True and na["period_end"] == date(2026, 3, 31)
    assert na["revenue"] == 30150.25 and na["revenue_cr"] == 30150.25 and na["unit"] == "crore" and na["share"] == 45.0
    assert na["page"] == 2 and na["quote"].startswith("North America") and na["basis"] == "consolidated"
    assert na["total_basis"] == "regions add to the printed total"
    assert round(sum(r["share"] for r in rows if r["period"] == "FY25"), 1) == 100.0
    assert "Outside India" not in {r["segment"] for r in rows}                                           # the assets block's row


def test_regions_that_do_not_add_up_or_have_no_total_are_never_kept():
    bad = NOTE.replace("Total 67,000.00 62,000.00", "Total 69,000.00 62,000.00")
    rows, checks = GA.read([bad], FILED)
    assert "FY26" not in {r["period"] for r in rows} and checks.get("regions do not add to the total") == 1
    none = NOTE.replace("Total 67,000.00 62,000.00\n", "")
    rows, checks = GA.read([none], FILED)
    assert rows == [] and checks.get("no total line") == 1


def test_a_page_with_one_region_no_dates_or_a_name_that_is_no_place_is_counted_not_guessed():
    one = NOTE.replace("North America 30,150.25 27,890.10\nEurope 18,300.00 17,100.40\nRest of the world 6,149.25 5,989.50\n", "") \
              .replace("Total 67,000.00 62,000.00", "Total 12,400.50 11,020.00")
    assert GA.read([one], FILED)[1].get("one region") == 1
    nodates = NOTE.replace("Particulars Year ended March 31, 2026 Year ended March 31, 2025\n", "").replace("for the year ended March 31, 2026", "")
    assert GA.read([nodates], FILED) == ([], {"no year columns": 1})
    business = NOTE.replace("North America", "Digital services").replace("Europe", "Consulting").replace("Rest of the world", "Products")
    rows, checks = GA.read([business], FILED)
    assert rows == [] and checks.get("not a geography") == 1


def test_the_consolidated_note_is_kept_over_the_standalone_one_and_a_lakh_page_converts():
    standalone = NOTE.replace("Consolidated", "Standalone").replace("Rs crore", "Rs lakh").replace("12,400.50", "10,400.50") \
                     .replace("Total 67,000.00", "Total 65,000.00")
    rows, _ = GA.read([standalone, NOTE], FILED)
    assert {r["basis"] for r in rows} == {"consolidated"} and _by(rows)[("India", "FY26")]["revenue"] == 12400.5
    rows, _ = GA.read([standalone], FILED)
    assert _by(rows)[("India", "FY26")]["revenue_cr"] == 104.005 and _by(rows)[("India", "FY26")]["basis"] == "standalone"


def test_a_year_after_the_filing_is_dropped_and_a_hostile_page_is_read_in_linear_time():
    rows, checks = GA.read([NOTE], date(2025, 3, 1))
    assert rows == [] and checks.get("a year after the filing") == 2
    page = NOTE + ("India " + "1 " * 3000 + "\n") * 50
    t = time.perf_counter()
    GA.read([page], FILED)
    assert time.perf_counter() - t < 5


def test_the_page_filter_finds_the_note_and_skips_other_pages():
    import re
    pat = re.compile(GA.PAGES, re.I)
    assert pat.search(NOTE) and pat.search("Geographic information") and not pat.search("Revenue by business segment")


# ---------------------------------------------------------------------------------------------------- the company's table
def _q_rows(link, filed):
    from test_company_mix_889 import VERTICALS
    rows, _ = SG.read([VERTICALS], filed)
    return [dict(r, link=link, filed=filed, kind_doc="Results filing") for r in rows]


def test_a_business_company_gets_its_geography_from_the_annual_report_a_full_year_at_a_time():
    ar, _ = GA.read(["cover", NOTE], FILED)
    vals = _q_rows("https://x/q2.pdf", date(2026, 10, 9)) + [dict(r, link="https://x/ar26.pdf", filed=FILED, kind_doc="Annual report") for r in ar]
    t = MX.mix_table("XYZ", vals, [], {}, date(2026, 12, 21))
    geo = t["mix"]["geography"]
    assert geo["years"] == ["FY26", "FY25"] and geo["source"] == "annual report"
    first = geo["segments"][0]
    assert first["segment"] == "North America" and first["years"][0]["share"] == 45.0
    assert first["years"][0]["document"] == {"kind": "Annual report", "filed": "2026-06-20", "page": 2, "link": "https://x/ar26.pdf"}
    assert first["years"][0]["src"]["page"] == 2
    assert all(c["reason"] == "annual_only" for c in first["quarters"]) and "annual report" in first["quarters"][0]["why"]
    assert "geography" not in t["missing"] and "business" in t["mix"]


def test_a_company_whose_results_print_geography_keeps_its_quarterly_names_not_the_annual_reports():
    from test_company_mix_889 import GEO
    q, _ = SG.read([GEO], date(2026, 10, 15))
    ar, _ = GA.read([NOTE], FILED)
    vals = [dict(r, link="https://x/q.pdf", filed=date(2026, 10, 15), kind_doc="Results filing") for r in q] + \
           [dict(r, link="https://x/ar.pdf", filed=FILED, kind_doc="Annual report") for r in ar]
    t = MX.mix_table("XYZ", vals, [], {}, date(2026, 12, 21))
    names = {s["segment"] for s in t["mix"]["geography"]["segments"]}
    assert "North America" not in names and t["mix"]["geography"].get("source") != "annual report"


# ---------------------------------------------------------------------------------------------------- the job (database)
ZZ = ("ZZGEOA",)


@pytest.fixture
async def unseedgeo(store):  # noqa: F811
    yield
    async with store.pool.acquire() as c:
        for t in ("company_segment_values", "company_segment_reads", "document_pages", "companies"):
            await c.execute(f"DELETE FROM {t} WHERE symbol = ANY($1::text[])", list(ZZ))   # nosec B608 - test constants


@pytest.mark.integration
@pytest.mark.usefixtures("unseedgeo")
async def test_the_job_reads_the_annual_reports_geography_note_once_and_the_route_shows_it(app, monkeypatch):  # noqa: F811
    def no_net(*a, **k):
        raise AssertionError("no outside host is called")
    st = app.state.store
    async with st.pool.acquire() as c:
        await c.execute("INSERT INTO companies (symbol, name) VALUES ('ZZGEOA', 'ZZ Geo A') ON CONFLICT (symbol) DO NOTHING")
        await c.execute("INSERT INTO document_pages (link, symbol, kind, title, filed, pages) VALUES ($1, 'ZZGEOA', 'Annual report', 'AR FY26', $2, $3::jsonb) "
                        "ON CONFLICT (link) DO NOTHING", "https://x/zzgeoa-ar26.pdf", FILED,
                        json.dumps(["cover", "chairman's letter " * 50, NOTE, "the end"]))
    monkeypatch.setattr(socket, "getaddrinfo", no_net)
    assert await MX.has_work(st) is True
    res = await MX.run(st, limit=5000)
    assert res["annual"]["read"] >= 1 and res["annual"]["rows"] >= 8
    async with st.pool.acquire() as c:
        n, page, kd = await c.fetchrow("SELECT count(*), min(page), min(kind_doc) FROM company_segment_values WHERE symbol = 'ZZGEOA'")
        rd = await c.fetchrow("SELECT reader, status FROM company_segment_reads WHERE link = 'https://x/zzgeoa-ar26.pdf'")
    assert (n, page, kd) == (8, 3, "Annual report") and tuple(rd) == (GA.READER, "ok")
    assert await MX.has_work(st) is False and (await MX.run(st))["annual"]["read"] == 0              # nothing read twice
    monkeypatch.undo()
    async with new_client(app) as out:
        b = (await out.get("/api/company-mix/ZZGEOA")).json()
        geo = b["mix"]["geography"]
        assert geo["source"] == "annual report" and geo["segments"][0]["years"][0]["document"]["kind"] == "Annual report"
        rd = (await out.get("/api/company-mix/reader")).json()
        assert rd["annualReports"]["reader"] == GA.READER and rd["annualReports"]["files"].get("ok", 0) >= 1
