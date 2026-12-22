"""Task #862 (A3-auto), routed by the coordinator, 21 Dec 2026: the fact builder carries the rupee, rates and the group's own commodity series
(macro_of, from /api/macro), the central schemes that touch the group (schemes_of, from /api/schemes), each company's finance costs and its
effective tax rate (statements_of); every figure dated and sourced, and the audit accepts them like any fact-file figure."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = Path(__file__).parent / "fixtures" / "facts_statements"
MACRO = json.loads((FIX / "macro.json").read_text(encoding="utf-8"))
BATCH = json.loads((FIX / "batch3.json").read_text(encoding="utf-8"))["items"]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "backend" / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DRF, AUDIT = _load("deep_report_facts"), _load("deep_report_audit")


def _routes(monkeypatch, schemes=None):
    sc = schemes if schemes is not None else {"schemes": [], "status": {"schemes": 0}}
    monkeypatch.setattr(DRF, "get", lambda base, path, tries=3: MACRO if path == "/api/macro" else sc)


def test_the_rupee_and_rates_come_dated_with_the_year_s_change_in_points_for_a_rate_and_percent_for_a_level(monkeypatch):
    _routes(monkeypatch)
    m = DRF.macro_of("https://finlitventures.com", "industry", "Cement & Cement Products")
    s = m["series"]
    assert m["status"] == "ok" and set(s) >= {"usdinr", "repo", "real_rate", "fx_reserves"} and m["inputs"] == []      # cement: no stored input series
    assert s["repo"]["latest"]["value"] == 6.0 and s["repo"]["change_pp"] == 0.75 and "change_pct" not in s["repo"]
    assert "change_pp" in s["real_rate"] and "change_pct" not in s["real_rate"]                                      # a spread in points
    assert s["usdinr"]["change_pct"] == 2.5 and s["usdinr"]["latest"]["date"] and s["usdinr"]["year_ago"]["date"]
    assert all(e["source"] for e in s.values())


def test_an_industry_gets_only_the_commodity_series_its_code_table_names_with_why(monkeypatch):
    _routes(monkeypatch)
    paints = DRF.macro_of("https://finlitventures.com", "sub", "Paints", "Consumer Durables")
    assert paints["inputs"] == ["brent_d"] and "crude" in paints["series"]["brent_d"]["why"]
    metals = DRF.macro_of("https://finlitventures.com", "industry", "Non - Ferrous Metals")
    assert metals["inputs"] == ["aluminium_m", "copper_m"]
    for unmapped in ("Automobiles", "Power", "Cement & Cement Products", "IT - Software"):
        assert DRF.macro_of("https://finlitventures.com", "industry", unmapped)["inputs"] == []                     # never a guessed input
    assert all(why for pairs in DRF.COMMODITIES.values() for _k, why in pairs)


def test_schemes_say_why_when_the_table_is_empty_and_quote_an_outlay_only_with_its_release(monkeypatch):
    _routes(monkeypatch)
    got = DRF.schemes_of("https://finlitventures.com", "industry", "Automobiles")
    assert "empty" in got["status"] and "schemes" not in got
    row = {"key": "pli-auto", "name": "PLI scheme for automobiles and auto components", "ministry": "Ministry of Heavy Industries",
           "what": "Incentives on the sale of advanced automotive products.", "industries": ["Automobiles", "Auto Components"],
           "outlayCrore": 25938.0, "outlaySource": {"url": "https://www.pib.gov.in/x", "date": "2021-09-15"}, "period": "FY23-FY27",
           "periodSource": None, "releases": [{"date": "2021-09-15", "title": "Cabinet approves PLI", "url": "https://www.pib.gov.in/x"}]}
    _routes(monkeypatch, {"schemes": [row], "status": {"schemes": 1}})
    got = DRF.schemes_of("https://finlitventures.com", "industry", "Automobiles")
    s = got["schemes"][0]
    assert got["status"] == "ok" and s["outlay_cr"] == 25938.0 and s["outlay_source"]["date"]
    assert "period" not in s                                                                    # no release states it: left out
    assert DRF.schemes_of("https://finlitventures.com", "industry", "Banks")["status"].startswith("no central scheme")


def test_each_company_s_finance_costs_and_effective_tax_rate_with_the_reason_where_there_is_no_rate():
    w = DRF.statements_of(BATCH["ULTRACEMCO"], lender=False)["worked_out"]
    assert w["effective_tax_rate_pct"][-1] == 25.0 and w["finance_costs"][-1] == 1871.7
    f = json.loads(json.dumps(BATCH["ULTRACEMCO"]))
    pl = f["yearly"]["pl"]["rows"]
    pl["profit_before_tax"][-1], pl["tax"][-2] = -5.0, -3.0
    w = DRF.statements_of(f, lender=False)["worked_out"]
    assert w["effective_tax_rate_pct"][-1] is None and w["effective_tax_rate_pct"][-2] is None
    assert any("loss" in x for x in w["effective_tax_rate_blank"]) and any("credit" in x for x in w["effective_tax_rate_blank"])


def test_the_audit_accepts_a_macro_figure_and_a_tax_rate_and_rejects_one_in_no_field(monkeypatch):
    _routes(monkeypatch)
    facts = {"macro": DRF.macro_of("https://finlitventures.com", "sub", "Paints", "Consumer Durables"),
             "results_top": [{"symbol": "ULTRACEMCO", "statements": DRF.statements_of(BATCH["ULTRACEMCO"], lender=False)}]}

    def doc(t):
        return {"doc_id": "x", "sections": [{"key": "drivers", "title": "t", "lead": "", "body_html": f"<p>{t}</p>"}]}
    assert AUDIT.audit_numbers(doc("The repo rate was 6.0% on 21 Dec 2026, up 0.75 points on a year earlier."), facts) == []
    assert AUDIT.audit_numbers(doc("Brent was US$83.33 a barrel, up 35.8% on a year earlier."), facts) == []
    assert AUDIT.audit_numbers(doc("Its effective tax rate was 25.0% in FY26."), facts) == []
    assert AUDIT.audit_numbers(doc("The repo rate was 6.4% on 21 Dec 2026."), facts)


def test_refresh_macro_and_schemes_rewrite_only_their_blocks(tmp_path, monkeypatch):
    _routes(monkeypatch)
    src = json.loads((ROOT / "docs" / "learn-deep" / "facts" / "A-B-consumer-durables--consumer-durables--paints.json").read_text("utf-8"))
    p = tmp_path / "f.json"
    p.write_text(json.dumps(src), encoding="utf-8")
    out = DRF.refresh(p, "https://finlitventures.com", ["macro", "schemes"])
    assert out["macro"]["inputs"] == ["brent_d"] and "empty" in out["schemes"]["status"]
    for k in set(src) - {"macro", "schemes", "refreshed"}:
        assert out[k] == src[k]
    assert {"macro", "schemes"} <= set(out["refreshed"])
