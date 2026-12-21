"""Task #888 (UPGRADE-PLAN.md L1), step a: an industry's ownership and pledges (finlit/industry_facts.py) and the fact builder's ownership.

1. Each company's promoter, FII, DII, retail and pledge at two quarters with the change; a company with no filing is listed with its reason,
   never 0; the summary counts and medians; mutual funds are never shown under DII's name. 2. The route on Postgres, public. 3. The fact
   builder's market-value weighting with its own prices, and its reason when the route is not live.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from finlit import industry_facts as F
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

PERIODS = ["Mar 2026", "Jun 2026", "Sep 2026"]
OWNS = {
    "AAA": {"periods": PERIODS, "series": {"promoters": [50, 50, 50], "fii": [20, 21, 23.5], "dii": [15, 15, 14], "public": [15, 14, 12.5]}},
    "BBB": {"periods": PERIODS, "series": {"promoters": [40, 39, 38], "fii": [30, 29, 28], "dii": [10, 12, 14], "public": [20, 20, 20]}},
    "CCC": {"periods": ["Mar 2026", "Jun 2026"], "series": {"promoters": [60, 60], "fii": [5, 5], "dii": [5, 5], "public": [30, 30]}},
}
STRUCTS = {"AAA": ({"periods": ["Sep 2026", "Jun 2026"], "promoter_pledged_percent": [0, 0]}, None),
           "BBB": ({"periods": ["Sep 2026", "Jun 2026"], "promoter_pledged_percent": [12.5, 10]}, None),
           "CCC": (None, "premium data not fetched yet")}
NAMES = {"AAA": "Aaa Ltd", "BBB": "Bbb Ltd", "CCC": "Ccc Ltd"}


def test_each_company_two_quarters_with_the_change_and_the_reason_when_missing():
    q = F.H.quarter_key
    body = F.summarise(["AAA", "BBB", "CCC"], NAMES, OWNS, STRUCTS, q("Jun 2026"), q("Sep 2026"))
    a, b, c = body["companies"]
    assert a["holders"]["fii"] == {"from": 21.0, "to": 23.5, "change": 2.5} and b["holders"]["dii"]["change"] == 2.0
    assert b["holders"]["pledge"] == {"from": 10.0, "to": 12.5, "change": 2.5}
    assert c["holders"]["fii"]["from"] is None and "no Sep 2026 filing" in c["holders"]["fii"]["why"]        # never 0
    assert c["holders"]["pledge"]["why"] == "premium data not fetched yet"
    s = body["summary"]
    assert s["fii"]["rose"] == 1 and s["fii"]["fell"] == 1 and s["fii"]["noData"] == 1 and s["fii"]["medianChange"] == 0.75
    assert s["promoter"]["held"] == 1 and s["promoter"]["fell"] == 1
    assert s["pledge"]["withPledge"] == 1 and s["pledge"]["ofWithFigures"] == 2 and s["pledge"]["largest"][0]["symbol"] == "BBB"
    assert "Mutual funds" in F.MF_NOTE and "DII" in F.MF_NOTE and "mf" not in F.HOLDERS


@pytest.mark.integration
async def test_the_route_gives_an_industry_public(app):  # noqa: F811
    async with app.state.store.pool.acquire() as c:
        for s in ("AAA", "BBB", "CCC"):
            sym = "ZZ8" + s
            await c.execute("INSERT INTO companies (symbol, name) VALUES ($1, $2) ON CONFLICT (symbol) DO NOTHING", sym, NAMES[s])
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ($1, 'Zz Macro', 'Zz Sector', 'Zz Industry 888', 'Zz Basic', 'test', 1) ON CONFLICT (symbol) DO UPDATE "
                            "SET industry = 'Zz Industry 888'", sym)
            await c.execute("INSERT INTO snapshots (symbol, statement, section, body, etag, generated_at) VALUES ($1, 'consolidated', 'ownership', $2, 'e', now()) "
                            "ON CONFLICT (symbol, statement, section) DO UPDATE SET body = EXCLUDED.body", sym, json.dumps(OWNS[s]))
    try:
        async with new_client(app) as out:
            r = await out.get("/api/industry-facts/ownership", params={"level": "industry", "name": "Zz Industry 888"})
            assert r.status_code == 200 and r.headers["cache-control"].startswith("public")
            body = r.json()
            assert body["from"] == "Jun 2026" and body["to"] == "Sep 2026" and len(body["companies"]) == 3
            assert body["summary"]["fii"]["rose"] == 1 and "DII" in body["mutualFunds"]
            assert (await out.get("/api/industry-facts/ownership", params={"level": "sector", "name": "No Such Sector"})).status_code == 404
            assert (await out.get("/api/industry-facts/ownership", params={"level": "planet", "name": "Banks"})).status_code == 400
            assert (await out.get("/api/industry-facts/ownership", params={"name": "Zz Industry 888", "to": "Aug 2026"})).status_code == 400
    finally:
        async with app.state.store.pool.acquire() as c:
            for tb in ("snapshots", "company_classification", "companies"):
                await c.execute(f"DELETE FROM {tb} WHERE symbol LIKE 'ZZ8%'")   # nosec B608 - constant table names


def _facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_888", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_the_fact_builder_weights_by_its_own_market_values_and_says_why_when_not_live(monkeypatch):
    facts = _facts()
    q = F.H.quarter_key
    got = {"from": "Jun 2026", "to": "Sep 2026", **F.summarise(["AAA", "BBB", "CCC"], NAMES, OWNS, STRUCTS, q("Jun 2026"), q("Sep 2026"))}
    w = facts.weighted_holdings(got, [{"symbol": "AAA", "market_cap": 300}, {"symbol": "BBB", "market_cap": 100}, {"symbol": "CCC", "market_cap": 50}],
                                "19 Dec 2026")
    assert w["fii"] == {"from": 23.0, "to": 24.62, "change": 1.62, "companies": 2}     # (300*21+100*29)/400 -> (300*23.5+100*28)/400
    assert "19 Dec 2026" in w["basis"]

    def fake(base, path, tries=3):
        assert path.startswith("/api/industry-facts/ownership?level=sub&name=Private%20Sector%20Bank")
        return got
    monkeypatch.setattr(facts, "get", fake)
    o = facts.ownership_of("https://x", "sub", "Private Sector Bank", [{"symbol": "AAA", "market_cap": 300}], "19 Dec 2026")
    assert o["status"] == "ok" and o["weighted"]["fii"]["companies"] == 1

    def refused(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", refused)
    assert facts.ownership_of("https://x", "industry", "Banks", [], None)["status"].startswith("not available")


# ---------------------------------------------------------------------------------------------------- step b: NSDL FPI flows by sector
def _fn(start, end, label, rows, status="ok"):
    return {"start": start, "end": end, "label": label, "status": status, "url": f"https://nsdl/{end}.html",
            "sectors": [{"sector": s, "equityNetCr": n, "equityHoldingsCr": h} for s, n, h in rows]}


NSDL = {"source": {"url": "https://www.fpi.nsdl.co.in/web/Reports/FPI_Fortnightly_Selection.aspx"},
        "dii": {"reason": "Domestic institutions (DIIs) are not reported by sector by any official source."},
        "fortnights": [
            {"start": "2026-12-01", "end": "2026-12-15", "label": "1–15 Dec 2026", "status": "missing", "reason": "not posted yet"},
            _fn("2026-11-16", "2026-11-30", "16–30 Nov 2026", [("Financial Services", 2500.0, 1500000.0), ("Healthcare", -100.0, 300000.0)]),
            _fn("2026-11-01", "2026-11-15", "1–15 Nov 2026", [("Financial Services", -1000.0, 1480000.0)]),
            _fn("2026-10-16", "2026-10-31", "16–31 Oct 2026", [("Financial Services", 400.0, 1450000.0)]),
        ]}


def test_the_fpi_block_is_the_sectors_and_never_called_the_industrys_own():
    facts = _facts()
    b = facts.fpi_summary(NSDL, ["Financial Services"], "industry", "Banks", fortnights=3)
    fs = b["sectors"]["Financial Services"]
    assert fs["netCrSum"] == 1900.0 and fs["netCrSumText"] == "1,900" and fs["boughtIn"] == 2 and fs["soldIn"] == 1
    assert fs["period"] == "16–31 Oct 2026 to 16–30 Nov 2026" and fs["holdingsChangeCr"] == 50000.0
    assert "of which Banks is a part" in b["scope"] and "never quote them as Banks's own" in b["scope"]
    assert b["missing"] == [{"label": "1–15 Dec 2026", "reason": "not posted yet"}] and "DIIs" in b["dii"]
    assert "price moves" in b["rule"]
    none = facts.fpi_summary(NSDL, ["Textiles"], "sector", "Textiles", fortnights=3)
    assert "no sector" in none["sectors"]["Textiles"]["why"]


def test_the_fact_builder_reads_the_companies_sector(monkeypatch):
    facts = _facts()
    monkeypatch.setattr(facts, "get", lambda base, path, tries=3: NSDL)
    cos = [{"symbol": "A", "cls_sector": "Financial Services"}, {"symbol": "B", "cls_sector": "Financial Services"}, {"symbol": "C", "cls_sector": "Healthcare"}]
    b = facts.fpi_flows_of("https://x", "sub", "Private Sector Bank", cos)
    assert b["status"] == "ok" and list(b["sectors"]) == ["Financial Services"]
    m = facts.fpi_flows_of("https://x", "macro", "Financial Services", cos)
    assert sorted(m["sectors"]) == ["Financial Services", "Healthcare"]
    assert facts.fpi_flows_of("https://x", "industry", "Banks", [{"symbol": "A"}])["status"].startswith("no NSE sector")


# ---------------------------------------------------------------------------------------------------- step c: insider and SAST trades
TRADES = [{"symbol": "AAA", "form": "pit_form_c", "direction": "acquired", "promoter": True, "value_rs": 1_00_00_000},
          {"symbol": "AAA", "form": "pit_form_c", "direction": "disposed", "promoter": False, "value_rs": 25_00_000},
          {"symbol": "BBB", "form": "sast_29_2", "direction": "acquired", "promoter": False, "value_rs": None}]


def test_insider_counts_by_form_direction_promoter_and_values_as_filed():
    s = F.insider_summary(TRADES, NAMES, ["AAA", "BBB", "CCC"])
    assert s["trades"] == 3 and s["companiesWithTrades"] == 2 and s["companies"] == 3
    assert s["byForm"] == {"pit_form_c": {"acquired": 1, "disposed": 1}, "sast_29_2": {"acquired": 1, "disposed": 0}}
    assert s["promoters"] == {"acquired": 1, "disposed": 0}
    assert s["valueAsFiledRs"] == {"acquired": 10000000, "disposed": 2500000, "tradesWithAValue": 2}       # a trade with no value is not 0
    assert s["most"][0] == {"symbol": "AAA", "name": "Aaa Ltd", "acquired": 1, "disposed": 1}


@pytest.mark.integration
async def test_the_insider_route_counts_an_industrys_trades(app):  # noqa: F811
    from datetime import date, timedelta
    async with app.state.store.pool.acquire() as c:
        await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                        "VALUES ('ZZ8INS', 'Zz', 'Zz', 'Zz Industry 888i', 'Zz', 'test', 1) ON CONFLICT (symbol) DO UPDATE SET industry = 'Zz Industry 888i'")
        for i, (form, d, days) in enumerate((("pit_form_c", "acquired", 5), ("sast_29_1", "acquired", 20), ("pit_form_c", "disposed", 200))):
            await c.execute("INSERT INTO insider_trade (symbol, form, direction, shares, filed, checked, doc_key, row_no) VALUES "
                            "('ZZ8INS', $1, $2, 100, $3, 'shares', 'zz888', $4)", form, d, date.today() - timedelta(days=days), i)
    try:
        async with new_client(app) as out:
            r = await out.get("/api/industry-facts/insider", params={"name": "Zz Industry 888i", "days": 90})
            b = r.json()
            assert r.status_code == 200 and b["trades"] == 2 and b["byForm"]["sast_29_1"]["acquired"] == 1     # the 200-day-old trade is outside
            assert r.headers["cache-control"].startswith("public") and "Form C" in b["note"]
    finally:
        async with app.state.store.pool.acquire() as c:
            await c.execute("DELETE FROM insider_trade WHERE symbol = 'ZZ8INS'")
            await c.execute("DELETE FROM company_classification WHERE symbol = 'ZZ8INS'")


# ---------------------------------------------------------------------------------------------------- step d: the official series of A9
ALT = {"docId": "A-I-x", "note": "Official monthly figures ...", "series": [
    {"key": "veh_2w", "label": "Vehicle registrations, two-wheelers", "unit": "units", "family": "vehicles", "what": "Two-wheelers registered",
     "latest": {"month": "2026-11", "value": 1500000}, "mom": 3.2, "yoy": 8.1, "points": [{"month": f"2025-{m:02d}", "value": m} for m in range(1, 13)]
     + [{"month": "2026-01", "value": 13}, {"month": "2026-02", "value": 14}]},
    {"key": "gst", "label": "GST collections", "unit": "cr", "family": "gst", "what": "GST", "latest": None, "mom": None, "yoy": None, "points": []}]}


def test_the_official_series_keep_13_months_and_a_series_with_no_reading_says_why(monkeypatch):
    facts = _facts()
    a = facts.alt_summary(ALT, "https://x/api/alt-data/industry/A-I-x")
    v, g = a["series"]
    assert a["status"] == "ok" and a["withReadings"] == 1 and len(v["points"]) == 13 and v["points"][-1]["value"] == 14 and v["yoy"] == 8.1
    assert "points" not in g and "no reading stored yet" in g["why"] and "never the companies' own" in a["rule"]
    empty = facts.alt_summary({"series": [dict(ALT["series"][1])]}, "s")
    assert empty["status"] == "linked, no reading stored yet"
    import urllib.error

    def nf(base, path, tries=3):
        raise urllib.error.HTTPError(path, 404, "nf", {}, None)
    monkeypatch.setattr(facts, "get", nf)
    assert facts.alt_data_of("https://x", "A-I-none")["status"] == "no official series is linked to this group"


# ---------------------------------------------------------------------------------------------------- A14's figure sources (#890 step c)
FEED = [
    {"source": "FinEdge results calendar", "link": None, "date": "2026-10-17", "title": "HDFC Bank Ltd: board meeting for results"},
    {"source": "Exchange filing", "link": "https://nsearchives.nseindia.com/corporate/HDFC_Q2.pdf", "date": "2026-10-17",
     "title": "HDFC Bank Limited has submitted to the Exchange, the financial results for the period ended September 30, 2026."},
    {"source": "Exchange filing", "link": "https://nsearchives.nseindia.com/corporate/HDFC_Q1.pdf", "date": "2026-07-19",
     "title": "Financial results", "line": "Financial results for the quarter ended 30.06.2026"},
    {"source": "Exchange filing", "link": "http://insecure/x.pdf", "date": "2026-04-19", "title": "results for the quarter ended March 31, 2026"},
]


def test_each_quarters_results_figure_takes_its_exchange_filing_as_source():
    facts = _facts()
    s = facts.results_srcs(FEED, "HDFC Bank", ["Jun 2026", "Sep 2026", "Mar 2026"])
    assert s["Sep 2026"] == {"doc": "HDFC Bank, results for Jul–Sep 2026", "url": "https://nsearchives.nseindia.com/corporate/HDFC_Q2.pdf",
                             "page": None, "date": "2026-10-17", "kind": "results"}
    assert s["Jun 2026"]["url"].endswith("HDFC_Q1.pdf") and "Mar 2026" not in s                # not an https document: no source
    assert facts.period_of_filing("results for the quarter ended 31st March, 2026") == "Mar 2026"
    assert facts.period_of_filing("board meeting intimation") is None


def test_the_nsdl_rows_carry_their_release_as_source():
    facts = _facts()
    b = facts.fpi_summary({**NSDL, "fortnights": [dict(f, url=(f.get("url") or "").replace("https://nsdl", "https://www.fpi.nsdl.co.in"))
                                                  for f in NSDL["fortnights"]]}, ["Financial Services"], "industry", "Banks", fortnights=3)
    r = b["sectors"]["Financial Services"]["fortnights"][0]
    assert r["src"] == {"doc": "NSDL, FPI investment by sector, 16–30 Nov 2026", "url": "https://www.fpi.nsdl.co.in/2026-11-30.html",
                        "page": None, "date": "2026-11-30", "kind": "official"}


def test_refresh_adds_the_ownership_block_alone(tmp_path, monkeypatch):
    facts = _facts()
    old = {"industry": "Banks", "as_of": "18 Dec 2026", "group": {"level": "industry", "value": "Banks"}, "companies": [{"symbol": "AAA", "market_cap": 1}],
           "aggregate": {"pe": 1}}
    p = tmp_path / "f.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(facts, "ownership_of", lambda base, level, name, cos, as_of: {"status": "ok", "level": level, "name": name, "asOf": as_of})
    new = facts.refresh(p, "https://x", ["ownership"])
    assert new["ownership"] == {"status": "ok", "level": "industry", "name": "Banks", "asOf": "18 Dec 2026"}
    assert {k: v for k, v in new.items() if k not in ("ownership", "refreshed")} == old


def test_results_sources_are_opt_in_paced_and_stop_at_the_first_429(monkeypatch):
    # per-company filing-feed calls on the shared address: only with --sources, one every 15 s, once per company, stop at the first 429
    import urllib.error
    facts = _facts()
    results = [{"symbol": s, "name": s, "quarters": ["Sep 2026"]} for s in ("AAA", "BBB", "CCC")]
    calls = []

    def never(base, path, tries=3):
        calls.append(path)
        return {"items": []}
    monkeypatch.setattr(facts, "get", never)
    assert facts.add_results_srcs("https://x", results)["status"].startswith("off") and calls == []      # off by default
    waits = []

    def feed(base, path, tries=3):
        calls.append(path)
        if "BBB" in path:
            raise urllib.error.HTTPError(path, 429, "too many", {}, None)
        return {"items": FEED}
    monkeypatch.setattr(facts, "get", feed)
    r = facts.add_results_srcs("https://x", results, enabled=True, sleep=waits.append)
    assert r == {"status": "stopped at a 429", "read": 1, "notRead": ["BBB", "CCC"]}
    assert len(calls) == 2 and waits == [15.0, 900.0]                                 # paced, then the 15-minute pause, CCC never asked
