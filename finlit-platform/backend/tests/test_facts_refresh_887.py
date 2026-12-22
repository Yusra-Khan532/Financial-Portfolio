"""Task #887: `deep_report_facts.py <doc_id> --refresh kpis` rewrites only the KPI block of an existing fact file, over its own companies, so a
report written from it keeps every other figure, price and date as it was."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest


def _facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_refresh", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_refresh_rewrites_only_the_kpi_block(tmp_path, monkeypatch):
    facts = _facts()
    old = {"doc_id": "A-B-x", "industry": "Banks", "as_of": "18 Dec 2026", "group": {"level": "sub", "value": "Private Sector Bank"},
           "companies": [{"symbol": "AAA", "market_cap": 100}, {"symbol": "BBB", "market_cap": 50}], "aggregate": {"pe": 12.3},
           "kpis": {"status": "not available: /api/kpis/industry/banks answered 401"}}
    p = tmp_path / "A-B-x.json"
    p.write_text(json.dumps(old), encoding="utf-8")
    seen = {}

    def fake_kpis(base, industry, level, symbols, group=None):
        seen.update(base=base, industry=industry, level=level, symbols=symbols, group=group)
        return {"status": "ok", "table": [{"symbol": "AAA"}]}
    monkeypatch.setattr(facts, "kpis_of", fake_kpis)
    new = facts.refresh(p, "https://x", ["kpis"])
    assert seen == {"base": "https://x", "industry": "Banks", "level": "sub", "symbols": ["AAA", "BBB"], "group": "Private Sector Bank"}
    assert new["kpis"] == {"status": "ok", "table": [{"symbol": "AAA"}]} and "kpis" in new["refreshed"]
    assert {k: v for k, v in new.items() if k not in ("kpis", "refreshed")} == {k: v for k, v in old.items() if k != "kpis"}
    with pytest.raises(SystemExit):
        facts.refresh(p, "https://x", ["prices"])
