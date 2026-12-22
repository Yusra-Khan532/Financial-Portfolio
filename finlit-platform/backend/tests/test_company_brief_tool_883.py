"""Task #883 (FinLit AI A8 gap): the company brief (the About section) as a FinLit AI tool, get_company_brief (ask/briefs.py).

  1. The published brief comes back small: each line with its sources ("AR p.4"), the documents (title, kind, date, address), the status as the
     page shows it, its as-of date and the citation check counts.
  2. Through the real route as a member: a draft is never returned (the route's reason is), a brief held back says so, a published brief is read.
  3. The A8 coverage check now finds a tool for the family "Company briefs".
"""
from __future__ import annotations

import json
from datetime import date

import pytest

from finlit.ask import briefs, coverage, tools
from finlit.company_brief import api as brief_api
from test_ask import member_gateway
from test_auth import app, signed_in  # noqa: F401
from test_company_brief_api import RELIANCE, checks_ok, put
from test_integration import ingested, store  # noqa: F401

pytestmark = pytest.mark.integration


def _published():
    row = {"status": "published", "published": json.dumps(RELIANCE), "published_checks": json.dumps(checks_ok(RELIANCE)), "publish_mode": "person",
           "reviewed_at": None, "written_at": None, "published_at": None}
    return brief_api.public_view(row, None, "RELIANCE", "Reliance Industries Ltd", today=date(2026, 11, 10))


def test_the_published_brief_comes_back_with_each_lines_sources():
    out = briefs.compact(_published())
    assert out["symbol"] == "RELIANCE" and out["status"] == "reviewed" and out["asOf"] == RELIANCE["as_of"]
    first = out["about"][0]
    assert first["text"].startswith("Founded by Dhirubhai H. Ambani") and first["sources"] == ["AR p.2", "AR p.4"]
    assert out["keyFigures"][0] == {"text": "Revenue, Q2 FY27: ₹3.62 lakh cr (up 27.8%)", "sources": ["MR p.2"]}
    assert out["documents"]["AR"]["title"] == "Integrated Annual Report 2025-26" and out["documents"]["AR"]["url"].startswith("https://")
    assert out["segments"][0]["name"] == "Oil to Chemicals (O2C)" and out["segments"][0]["points"][0]["sources"]
    assert out["recent"][0]["date"] == "2026-10-30" and out["recent"][0]["title"] == "Q2 FY27 results"
    assert out["mix"]["ebitda"]["rows"][0] == {"name": "O2C", "value_cr": 25203, "share_pct": 40.4}
    n = len(brief_api.B.citations(RELIANCE))
    assert out["citationCheck"] == {"citations": n, "passed": n, "date": "2026-11-04"}
    every = [x for x in out["about"] + out["keyFigures"] + out["recent"]]
    assert all(x["sources"] for x in every), "every line carries its source"


def test_no_published_brief_gives_the_pages_own_reason():
    for code in ("not_written", "in_review", "held_back", "failed_checks"):
        out = briefs.compact(brief_api.empty("TCS", code, "Tata Consultancy Services Ltd"))
        assert out == {"symbol": "TCS", "name": "Tata Consultancy Services Ltd", "unavailable": brief_api.REASONS[code]}
    assert briefs.compact({})["unavailable"]


def test_the_tool_is_listed_once_and_the_section_is_gone():
    names = [d["name"] for d in tools.definitions()]
    assert names.count("get_company_brief") == 1 and names.index("get_company_brief") == names.index("get_company_section") + 1
    assert "company_brief" not in tools.SECTIONS
    assert tools.label("get_company_brief", {"symbol": "TCS"}) == "Reading the company brief (TCS)"


def test_the_coverage_check_finds_the_tool_for_company_briefs():
    fam = next(f for f in coverage.FAMILIES if f.key == "brief")
    assert fam.tools == ("get_company_brief",) and set(fam.tools) <= coverage.tool_names()


@pytest.mark.asyncio
async def test_through_the_route_a_draft_is_never_read_and_a_published_brief_is(app):  # noqa: F811
    st = app.state.store
    gw = await member_gateway(app, await signed_in(app, "brief883@example.com", plan="gold"))
    await put(st, status="draft")
    got = await tools.run(gw, "get_company_brief", {"symbol": "RELIANCE"})
    assert not got["error"] and brief_api.REASONS["in_review"] in got["text"] and "Dhirubhai" not in got["text"]
    await put(st, status="rejected")
    got = await tools.run(gw, "get_company_brief", {"symbol": "RELIANCE"})
    assert brief_api.REASONS["held_back"] in got["text"]
    await put(st, status="published", publish=True)
    got = await tools.run(gw, "get_company_brief", {"symbol": "RELIANCE"})
    assert not got["error"] and "Founded by Dhirubhai H. Ambani" in got["text"] and "AR p.2" in got["text"]
    async with st.pool.acquire() as conn:
        await conn.execute("DELETE FROM company_briefs WHERE symbol = 'RELIANCE'")
