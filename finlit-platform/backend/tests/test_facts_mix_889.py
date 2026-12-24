"""Task #889 (UPGRADE-PLAN.md section 3 point 5): the fact builder's company mix block. For the group's largest companies, each company's newest
revenue mix by segment and by geography from /api/company-mix/<symbol> (its own results filings, else its annual report for geography), each
share with its document and page, or the reason there is none. The answers below are made up for the tests; no figure is any company's."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _facts():
    path = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_889m", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["deep_report_facts_889m"] = mod
    spec.loader.exec_module(mod)
    return mod


def _cell(period, share, kind="Results filing", page=3):
    return {"period": period, "share": share, "shareText": f"{share:.1f}%", "revenueCr": 100.0, "basis": "consolidated",
            "document": {"kind": kind, "filed": "2026-10-09", "page": page, "link": "https://x/doc.pdf"}, "quote": "line"}


def _blank(period, reason="not_read"):
    return {"period": period, "share": None, "reason": reason, "why": f"{reason} why"}


ANSWER = {
    "symbol": "AAA", "name": "Aaa Ltd",
    "mix": {
        "business": {"quarters": ["Q2 FY27", "Q1 FY27"], "years": ["FY26"], "segments": [
            {"segment": "Banking", "quarters": [_cell("Q2 FY27", 60.0), _cell("Q1 FY27", 58.0)], "years": [_cell("FY26", 57.0)]},
            {"segment": "Retail", "quarters": [_cell("Q2 FY27", 40.0), _cell("Q1 FY27", 42.0)], "years": [_cell("FY26", 43.0)]}]},
        "geography": {"quarters": ["Q2 FY27", "Q1 FY27"], "years": ["FY26", "FY25"], "source": "annual report", "segments": [
            {"segment": "North America", "quarters": [_blank("Q2 FY27", "annual_only"), _blank("Q1 FY27", "annual_only")],
             "years": [_cell("FY26", 45.0, "Annual report", 212), _cell("FY25", 44.0, "Annual report", 212)]},
            {"segment": "India", "quarters": [_blank("Q2 FY27", "annual_only"), _blank("Q1 FY27", "annual_only")],
             "years": [_cell("FY26", 55.0, "Annual report", 212), _cell("FY25", 56.0, "Annual report", 212)]}]}},
    "missing": {}, "disclaimer": "Describes ...; not a recommendation."}


def test_a_companys_newest_mix_by_segment_and_geography_with_each_share_sourced():
    f = _facts()
    m = f.mix_summary(ANSWER)
    b, g = m["business"], m["geography"]
    assert b["period"] == "Q2 FY27" and [(s["segment"], s["share"]) for s in b["segments"]] == [("Banking", 60.0), ("Retail", 40.0)]
    assert b["segments"][0]["document"] == {"kind": "Results filing", "filed": "2026-10-09", "page": 3, "link": "https://x/doc.pdf"}
    assert b["yearAgo"] is None                                                        # no same quarter a year ago in the table: never guessed
    assert g["period"] == "FY26" and g["source"] == "annual report" and g["segments"][0] == {
        "segment": "India", "share": 55.0, "document": {"kind": "Annual report", "filed": "2026-10-09", "page": 212, "link": "https://x/doc.pdf"}}
    assert g["previous"] == {"period": "FY25", "shares": {"India": 56.0, "North America": 44.0}}
    assert m["missing"] == {}


def test_a_kind_with_no_table_keeps_its_reason_and_a_column_with_no_share_is_skipped():
    f = _facts()
    ans = json.loads(json.dumps(ANSWER))
    del ans["mix"]["geography"]
    ans["missing"] = {"geography": {"reason": "not_printed", "why": "prints segments by business"}}
    for s in ans["mix"]["business"]["segments"]:
        s["quarters"][0] = _blank("Q2 FY27")                                         # the newest filing not read yet: Q1 is the newest share
    m = f.mix_summary(ans)
    assert m["business"]["period"] == "Q1 FY27" and m["business"]["segments"][0]["share"] == 58.0
    assert m["geography"] is None and m["missing"]["geography"]["reason"] == "not_printed"


def test_the_block_takes_the_largest_companies_and_says_why_when_the_route_is_not_live(monkeypatch):
    f = _facts()
    cos = [{"symbol": f"C{i}", "name": f"C{i}", "market_cap": i} for i in range(1, 15)]
    seen = []
    monkeypatch.setattr(f, "get", lambda base, path, tries=1: seen.append(path) or dict(ANSWER, symbol=path.rsplit("/", 1)[-1]))
    got = f.mix_of("https://x", cos)
    assert got["status"] == "ok" and len(got["companies"]) == f.MIX_TOP == 10
    assert seen[0] == "/api/company-mix/C14" and seen[-1] == "/api/company-mix/C5"                  # largest first
    assert got["companies"][0]["symbol"] == "C14" and got["companies"][0]["business"]["period"] == "Q2 FY27"
    assert "not a recommendation" not in got["rule"] and "document and page" in got["rule"]

    def down(base, path, tries=1):
        raise OSError("down")
    monkeypatch.setattr(f, "get", down)
    got = f.mix_of("https://x", cos[:2])
    assert got["status"].startswith("not available") and got["companies"] == []
    assert f.mix_of("https://x", [])["status"] == "no companies in the fact file"


def test_one_company_failing_keeps_the_others_and_names_it(monkeypatch):
    f = _facts()
    cos = [{"symbol": "AAA", "market_cap": 2}, {"symbol": "BBB", "market_cap": 1}]

    def some(base, path, tries=1):
        if path.endswith("BBB"):
            import urllib.error
            raise urllib.error.HTTPError(path, 404, "nf", None, None)
        return ANSWER
    monkeypatch.setattr(f, "get", some)
    got = f.mix_of("https://x", cos)
    assert got["status"] == "ok" and [c["symbol"] for c in got["companies"]] == ["AAA"]
    assert got["notFetched"] == [{"symbol": "BBB", "why": "/api/company-mix/BBB answered 404"}]


def test_refresh_adds_the_mix_block_alone(tmp_path, monkeypatch):
    f = _facts()
    old = {"industry": "IT - Software", "group": {"level": "industry", "value": "IT - Software"}, "companies": [{"symbol": "AAA", "market_cap": 1}]}
    p = tmp_path / "f.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(f, "mix_of", lambda base, cos: {"status": "ok", "companies": [c["symbol"] for c in cos]})
    new = f.refresh(p, "https://x", ["mix"])
    assert new["mix"] == {"status": "ok", "companies": ["AAA"]} and "mix" in f.REFRESHABLE
    assert {k: v for k, v in new.items() if k not in ("mix", "refreshed")} == old
    with pytest.raises(SystemExit):
        f.refresh(p, "https://x", ["nope"])
