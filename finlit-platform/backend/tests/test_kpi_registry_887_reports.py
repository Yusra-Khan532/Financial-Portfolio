"""Task #887 (UPGRADE-PLAN.md L1a, Banks part 2): the registry's table in a deep report's fact file and as the reports' per-company tables.

1. The fact file keeps the shape the report templates read (newest figure per KPI, `source` filing) and adds the five-quarter table with every
   blank's reason, the registry and the coverage. 2. The fact builder takes the registry for a bank report (the basic industry's for a
   sub-industry report) and the older source when the registry is not live. 3. The wide and trend tables: each figure with its document, page and
   date, linked to the exchange; each blank a dash that says why; never 0.00.
"""
from __future__ import annotations

import importlib.util
import sys
from datetime import date
from pathlib import Path

from finlit.kpireg import bank_results as BR
from finlit.kpireg import registry as R
from finlit.kpireg import report as REP
from finlit.kpireg import service as S
from test_kpi_registry_887 import HEAD_Q2, RATIOS_Q2


def _load_facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_887", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _body():
    """The industry table as /api/kpi-registry/industry/banks gives it (built by the same code)."""
    vals, _ = BR.read([HEAD_Q2 + RATIOS_Q2], date(2026, 10, 18))
    link = "https://nsearchives.nseindia.com/corporate/ABC_Q2.pdf"
    rows = [dict(v, symbol="ABCBANK", source="rules", link=link, kind=R.RESULTS, filed=date(2026, 10, 18)) for v in vals]
    docs = [{"link": link, "symbol": "ABCBANK", "kind": R.RESULTS, "filed": date(2026, 10, 18), "title": "Q2"}]
    companies = [{"symbol": "ABCBANK", "name": "ABC Bank", "basic_industry": "Private Sector Bank"},
                 {"symbol": "XYZBANK", "name": "XYZ Bank", "basic_industry": "Public Sector Bank"}]
    t = S.table(R.BANKS, companies, rows, docs, {link: "rules"}, date(2026, 12, 20))
    import json
    from finlit import jsonx
    return json.loads(jsonx.dumps({"kpis": R.public(R.BANKS)["kpis"], "note": R.BANKS.note, "asOf": "2026-12-20", **t}, default=str))


def test_the_fact_file_keeps_the_templates_shape_and_adds_the_whole_table():
    k = REP.fact_block(_body(), "https://finlitventures.com/api/kpi-registry/industry/banks")
    assert k["status"] == "ok" and [c["symbol"] for c in k["companies"]] == ["ABCBANK"]       # the templates' rows: companies with a figure
    g = k["companies"][0]["values"]["gnpa"]
    assert g["source"] == "filing" and g["reader"] == "rules" and g["asPrinted"] == "1.24%" and g["period"] == "Q2 FY27"
    assert g["document"]["page"] == 1 and g["label"] == "Gross NPA"
    assert [t["symbol"] for t in k["table"]] == ["ABCBANK", "XYZBANK"]                          # every listed bank, filed or not
    x = k["table"][1]["kpis"]["gnpa"]
    assert len(x) == 5 and x[0]["value"] is None and x[0]["reason"] == "no_document" and x[0]["why"] and "why" not in x[1]
    assert k["coverage"] == {"companies": 2, "cells": 100, "filled": 15, "notFilled": 85, "companiesWithAValue": 1, "asOf": "2026-12-20"}
    assert len(k["registry"]) == 10 and "0.00" not in str(k["table"][1])
    only = REP.fact_block(_body(), "s", symbols=["XYZBANK"])
    assert only["status"] == "no values read yet" and len(only["table"]) == 1


def test_the_fact_builder_takes_the_registry_and_falls_back_when_it_is_not_live(monkeypatch):
    facts = _load_facts()
    asked = []

    def fake_get(base, path, tries=3):
        asked.append(path)
        if path.startswith("/api/kpi-registry/"):
            return _body()
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", fake_get)
    k = facts.kpis_of("https://x", "Banks", "industry", ["ABCBANK", "XYZBANK"])
    assert asked == ["/api/kpi-registry/industry/banks"] and k["status"] == "ok" and len(k["table"]) == 2
    asked.clear()
    k = facts.kpis_of("https://x", "Banks", "sub", ["XYZBANK"], "Public Sector Bank")
    assert asked == ["/api/kpi-registry/industry/public-sector-bank"] and [t["symbol"] for t in k["table"]] == ["XYZBANK"]
    assert facts.kpis_of("https://x", "Banks", "sector")["status"].startswith("not at the sector level")

    def refused(*a, **k):
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", refused)
    assert facts.kpis_of("https://x", "Banks")["status"].startswith("not available")              # the older source, its reason kept
    assert "no KPI list" in facts.kpis_of("https://x", "Textiles")["status"]


def test_the_wide_table_has_a_row_a_bank_a_column_a_kpi_and_each_blank_says_why():
    k = REP.fact_block(_body(), "s")
    cap, head, rows = REP.wide_table(k, {"ABCBANK": "ABC"}, order=["XYZBANK", "ABCBANK"])
    assert "Q2 FY27" in cap and head[0] == "Company" and head[1:] == [x.name for x in R.BANKS.kpis]
    assert 'href="/stocks/XYZBANK"' in rows[0][0] and ">ABC<" in rows[1][0]                     # the order asked, the names given
    gn = rows[1][1 + R.BANKS.kpi_ids.index("gnpa")]
    assert gn.startswith('<a href="https://nsearchives.nseindia.com/') and ">1.24%<" in gn and "Results filing, 2026-10-18, page 1" in gn
    casa = rows[1][1 + R.BANKS.kpi_ids.index("casa")]
    assert casa.startswith("<span title=") and "–" in casa and "investor presentation" in casa
    assert all("0.00" not in c for r in rows for c in r)


def test_the_trend_table_has_five_quarters_of_one_kpi():
    k = REP.fact_block(_body(), "s")
    cap, head, rows = REP.trend_table(k, "car")
    assert cap.startswith("Capital adequacy ratio (CRAR) by company") and head == ["Company", "Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26", "Q2 FY26"]
    abc = rows[0]
    assert ">19.68%<" in abc[1] and ">19.33%<" in abc[2] and "–" in abc[3] and ">19.83%<" in abc[5]
    assert REP.trend_table(k, "nope") is None and REP.wide_table({"table": []}) is None


def test_a_cells_source_passes_into_the_fact_file():
    body = _body()
    src = {"doc": "ABC Bank, results for Jul–Sep 2026", "url": "https://nsearchives.nseindia.com/corporate/ABC_Q2.pdf", "page": 1,
           "date": "2026-10-18", "kind": "results"}
    body["companies"][0]["kpis"]["gnpa"][0]["src"] = src                     # as the registry cells carry it (A14's contract, #1913)
    k = REP.fact_block(body, "s")
    assert k["companies"][0]["values"]["gnpa"]["src"] == src and k["table"][0]["kpis"]["gnpa"][0]["src"] == src
    car = k["table"][0]["kpis"]["car"][0]["src"]                              # every filed cell has its own source (task #887 sources)
    assert car["kind"] == "results" and car["doc"] == "ABC Bank, results for Jul–Sep 2026" and car["page"] == 1
