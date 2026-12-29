"""Task #888 step e (UPGRADE-PLAN.md L1, "guidance given in filings and calls vs the results that followed (from D3's promise tracker)"): an
industry's guidance against what its companies reported next, from the promise tracker's claims (promise_claims, ask/promises.py), never read
afresh. The claims below are made up for the tests; no figure or quote is any company's."""
from __future__ import annotations

import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from finlit import industry_facts as F
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

NAMES = {"AAA": "Aaa Ltd", "BBB": "Bbb Ltd", "CCC": "Ccc Ltd"}


def _claim(sym, filed, verdict, metric="revenue_growth", low=12.0, high=15.0, period="FY27", actual=None, page=4):
    return {"symbol": sym, "link": f"https://x/{sym}-{filed}.pdf", "filed": filed, "page": page, "point": f"{sym} expects growth of 12-15% in FY27",
            "quote": "we expect 12 to 15% growth", "section": "guidance", "metric": metric, "low": low, "high": high, "period": period,
            "verdict": verdict, "actual": actual, "actual_period": "Q1-Q4 FY27" if actual is not None else None, "detail": f"{verdict} detail"}


CLAIMS = [_claim("AAA", date(2026, 11, 5), "not reported yet"),
          _claim("AAA", date(2026, 2, 5), "in line", period="FY26", actual=13.4),
          _claim("BBB", date(2026, 2, 9), "below", metric="opm", low=20.0, high=None, period="FY26", actual=18.2, page=7),
          _claim("BBB", date(2026, 2, 9), "not measured", metric=None, low=None, high=None, period=None)]


def test_an_industrys_guidance_is_counted_by_verdict_and_measure_with_each_claim_quoted():
    s = F.guidance_summary(CLAIMS, NAMES, ["AAA", "BBB", "CCC"])
    assert s["companies"] == 3 and s["companiesWithGuidance"] == 2 and s["claims"] == 4
    assert s["byVerdict"] == {"in line": 1, "above": 0, "below": 1, "not reported yet": 1, "not measured": 1}
    assert s["checked"] == 2                                                         # in line, above or below: a reported figure to set against
    assert s["byMeasure"]["revenue_growth"] == {"in line": 1, "above": 0, "below": 0, "not reported yet": 1, "label": "revenue growth, year on year"}
    assert s["byMeasure"]["opm"]["below"] == 1 and None not in s["byMeasure"]
    first = s["rows"][0]
    assert (first["symbol"], first["filed"], first["verdict"]) == ("AAA", "2026-11-05", "not reported yet")    # newest call first
    b = next(r for r in s["rows"] if r["symbol"] == "BBB" and r["verdict"] == "below")
    assert b["range"] == "20% or more" and b["actual"] == 18.2 and b["page"] == 7 and b["link"].endswith(".pdf") and b["quote"]
    assert next(r for r in s["rows"] if r["verdict"] == "in line")["range"] == "12% to 15%"
    assert s["without"] == [{"symbol": "CCC", "name": "Ccc Ltd", "why": F.NO_GUIDANCE}]


def test_the_words_describe_and_never_judge():
    s = F.guidance_summary(CLAIMS, NAMES, ["AAA", "BBB", "CCC"])
    text = json.dumps(s).lower() + F.GUIDANCE_NOTE.lower()
    for word in ("kept its promise", "broke", "missed", "failed", "credib", "trust", "reliab", "beat"):
        assert word not in text, word
    assert "what management said" in F.GUIDANCE_NOTE.lower() and "not a recommendation" not in F.GUIDANCE_NOTE   # the disclaimer is its own field


def test_no_claim_at_all_gives_zero_counts_and_every_company_with_its_reason():
    s = F.guidance_summary([], NAMES, ["AAA", "BBB"])
    assert s["claims"] == 0 and s["companiesWithGuidance"] == 0 and s["rows"] == [] and len(s["without"]) == 2
    assert s["byVerdict"] == {"in line": 0, "above": 0, "below": 0, "not reported yet": 0, "not measured": 0}


def test_rows_are_capped_and_the_counts_still_cover_every_claim():
    many = [_claim("AAA", date(2026, 1, 1) + timedelta(days=i), "in line", actual=13.0) for i in range(F.GUIDANCE_ROWS + 15)]
    s = F.guidance_summary(many, NAMES, ["AAA"])
    assert len(s["rows"]) == F.GUIDANCE_ROWS and s["claims"] == F.GUIDANCE_ROWS + 15 and s["byVerdict"]["in line"] == F.GUIDANCE_ROWS + 15
    assert s["rowsShown"] == F.GUIDANCE_ROWS


@pytest.mark.integration
async def test_the_guidance_route_gives_an_industrys_claims_public(app):  # noqa: F811
    old = date.today() - timedelta(days=900)
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ('ZZ8GDA', 'Zz', 'Zz', 'Zz Industry 888g', 'Zz', 'test', 1), ('ZZ8GDB', 'Zz', 'Zz', 'Zz Industry 888g', 'Zz', 'test', 1) "
                        "ON CONFLICT (symbol) DO UPDATE SET industry = 'Zz Industry 888g'")
        for sym, filed, verdict in (("ZZ8GDA", date.today() - timedelta(days=40), "in line"), ("ZZ8GDA", old, "below")):
            await c.execute("INSERT INTO promise_claims (symbol, link, filed, page, point, quote, section, metric, low, high, period, verdict, actual, "
                            "actual_period, detail, rules) VALUES ($1, 'https://x/zz.pdf', $2, 3, 'growth of 12-15%', 'q', 'guidance', 'revenue_growth', "
                            "12, 15, 'FY26', $3, 13.1, 'Q1-Q4 FY26', 'd', 'promises-1')", sym, filed, verdict)
    try:
        async with new_client(app) as out:
            r = await out.get("/api/industry-facts/guidance", params={"name": "Zz Industry 888g"})
            b = r.json()
            assert r.status_code == 200 and b["claims"] == 1 and b["byVerdict"]["in line"] == 1           # the 900-day-old call is outside
            assert b["companies"] == 2 and b["without"][0]["symbol"] == "ZZ8GDB" and b["rows"][0]["filed"] == (date.today() - timedelta(days=40)).isoformat()
            assert r.headers["cache-control"].startswith("public") and b["source"].startswith("FinLit's management promise tracker")
            assert "not a recommendation" in b["disclaimer"].lower()
            r = await out.get("/api/industry-facts/guidance", params={"name": "Nothing Here 888g"})
            assert r.status_code == 404
            r = await out.get("/api/industry-facts/guidance", params={"name": "Zz Industry 888g", "level": "planet"})
            assert r.status_code == 400
    finally:
        async with app.state.store.pool.acquire() as c:
            await c.execute("DELETE FROM promise_claims WHERE symbol LIKE 'ZZ8GD%'")
            await c.execute("DELETE FROM company_classification WHERE symbol LIKE 'ZZ8GD%'")


# ---------------------------------------------------------------------------------------------------- the fact builder
def _facts():
    path = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_888g", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["deep_report_facts_888g"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_the_fact_builder_gets_the_guidance_block_or_its_reason(monkeypatch):
    facts = _facts()
    seen = []
    monkeypatch.setattr(facts, "get", lambda base, path, tries=1: seen.append(path) or {"claims": 2, "rows": [{}], "byVerdict": {}})
    got = facts.guidance_of("https://x", "basic", "Zz Sub")
    assert got["status"] == "ok" and got["claims"] == 2 and seen == ["/api/industry-facts/guidance?level=basic_industry&name=Zz%20Sub"]
    monkeypatch.setattr(facts, "get", lambda base, path, tries=1: {"claims": 0, "rows": []})
    assert facts.guidance_of("https://x", "industry", "Zz")["status"].startswith("no guidance with a figure")

    def boom(base, path, tries=1):
        raise OSError("down")
    monkeypatch.setattr(facts, "get", boom)
    assert facts.guidance_of("https://x", "industry", "Zz") == {"status": "not available: OSError"}


def test_refresh_adds_the_guidance_block_alone(tmp_path, monkeypatch):
    facts = _facts()
    old = {"industry": "Banks", "as_of": "18 Dec 2026", "group": {"level": "industry", "value": "Banks"}, "companies": [{"symbol": "AAA"}]}
    p = tmp_path / "f.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(facts, "guidance_of", lambda base, level, name: {"status": "ok", "level": level, "name": name})
    new = facts.refresh(p, "https://x", ["guidance"])
    assert new["guidance"] == {"status": "ok", "level": "industry", "name": "Banks"} and "guidance" in facts.REFRESHABLE
    assert {k: v for k, v in new.items() if k not in ("guidance", "refreshed")} == old
