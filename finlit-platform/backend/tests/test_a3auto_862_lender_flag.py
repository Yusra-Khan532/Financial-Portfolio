"""For #862 (the coordinator's launch fix of 22 Dec 2026, found by A3-odd-2: 243 lender operating margins of 67-97% in 7 live reports): the fact
builder marks a lender other than a bank (NBFC, housing finance, financial institution, microfinance) as a lender, says why, and puts its operating
margin over total income, as the site does for a lender (snapshot._opm). The site's own lender test wins when the stored financials carry it."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

FIX = Path(__file__).resolve().parent / "fixtures" / "lender_flag" / "housing.json"


def _facts():
    p = Path(__file__).resolve().parents[1] / "scripts" / "deep_report_facts.py"
    spec = importlib.util.spec_from_file_location("deep_report_facts_862_lender", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    mod.PACE_S = 0.0
    return mod


def test_lenders_by_industry_and_basic_industry_and_the_mixed_ones_are_not_marked_by_name():
    f = _facts()
    assert f.lender_by({"cls_industry": "Banks", "basic_industry": "Private Sector Bank"}) == "NSE industry: Banks"
    for b in ("Non Banking Financial Company (NBFC)", "Housing Finance Company", "Financial Institution", "Microfinance Institutions"):
        assert f.lender_by({"cls_industry": "Finance", "basic_industry": b}) == "NSE basic industry: " + b
    for b in ("Investment Company", "Holding Company", "Other Financial Services", "Stockbroking & Allied", "Life Insurance", None):
        assert f.lender_by({"cls_industry": "Finance", "basic_industry": b}) is None
    assert f.lender_by({"cls_industry": "Cement & Cement Products", "basic_industry": "Cement & Cement Products"}) is None


def test_the_sites_own_lender_test_wins_when_the_stored_financials_carry_it():
    f = _facts()
    own = "FinLit's own lender test (interest earned at least half of revenue)"
    assert f.lender_by({"cls_industry": "Finance", "basic_industry": "Investment Company"}, {"lender": True}) == own
    assert f.lender_by({"cls_industry": "Finance", "basic_industry": "Investment Company"}, {"meta": {"lender": True}}) == own
    assert f.lender_by({"cls_industry": "Finance", "basic_industry": "Housing Finance Company"}, {"lender": False}) is None
    assert f.lender_by({"cls_industry": "Finance", "basic_industry": "Housing Finance Company"}, {"meta": {"symbol": "X"}}) == \
        "NSE basic industry: Housing Finance Company"


def test_a_housing_finance_build_marks_its_lenders_and_takes_the_margin_over_total_income(monkeypatch):
    facts = _facts()
    fin = json.loads(FIX.read_text(encoding="utf-8"))["items"]
    rows = [{"symbol": s, "name": n, "market_cap": mc, "cls_macro": "Financial Services", "cls_sector": "Financial Services",
             "cls_industry": "Finance", "nse_industry": "Finance"} for s, n, mc in (("LICHSGFIN", "LIC Housing Finance", 30000.0),
                                                                                     ("PNBHOUSING", "PNB Housing Finance", 22000.0))]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {r["symbol"]: {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Finance",
                                                "basic_industry": "Housing Finance Company"} for r in rows}}
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all", lambda base, syms, prep, sleep=None: (fin, {}, {}))
    out = facts.build("A-B-financial-services--finance--housing-finance-company", "https://x", 25)
    top = {r["symbol"]: r for r in out["results_top"]}
    assert set(top) == {"LICHSGFIN", "PNBHOUSING"}
    for sym, r in top.items():
        q, y = fin[sym]["quarterly"]["pl"]["rows"], fin[sym]["yearly"]["pl"]["rows"]
        assert r["lender"] is True and r["lender_by"] == "NSE basic industry: Housing Finance Company"
        assert r["op_margin_pct"] == [round(100 * o / t, 1) for o, t in zip(q["operating_profit"][-5:], q["total_income"][-5:])]
        assert r["op_margin_yearly_pct"] == [round(100 * o / t, 1) if (o is not None and t) else None
                                             for o, t in zip(y["operating_profit"][-5:], y["total_income"][-5:])]
        assert r["total_income_text"] and r["other_income_text"]
    qs = out["aggregate"]["quarter_sums"]          # every company a lender: the group's total income is summed beside its revenue
    assert qs["total_income"] == [round(sum(round(fin[s]["quarterly"]["pl"]["rows"]["total_income"][-5:][i], 1) for s in fin), 1)
                                 for i in range(5)]
    assert "lender_by says why" in out["rules"] and "operating profit is after interest" in out["rules"]


def test_a_bank_keeps_its_flag_and_a_factory_stays_unmarked(monkeypatch):
    facts = _facts()
    fin = json.loads(FIX.read_text(encoding="utf-8"))["items"]
    item = fin["LICHSGFIN"]
    rows = [{"symbol": "AAA", "name": "Aaa Bank", "market_cap": 50000.0, "cls_macro": "Financial Services", "cls_sector": "Financial Services",
             "cls_industry": "Banks", "nse_industry": "Banks"}]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {"AAA": {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Banks",
                                          "basic_industry": "Private Sector Bank"}}}
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all", lambda base, syms, prep, sleep=None: ({"AAA": item}, {}, {}))
    r = facts.build("A-I-financial-services--banks", "https://x", 25)["results_top"][0]
    assert r["lender"] is True and r["lender_by"] == "NSE industry: Banks"
    assert facts.lender_by({"cls_industry": "Cement & Cement Products"}, item) is None


def _restated(pl):
    """#2179's rule (normalize/lender_basis.restate_table, on its branch until it merges): a period whose stored operating profit is exactly the
    old formula (revenue - (expenses - finance costs - depreciation), within 0.02) gets operating profit - finance costs."""
    rows = pl["rows"]
    op = list(rows["operating_profit"])
    for i, o in enumerate(op):
        r, e, f = rows["revenue"][i], rows["expenses"][i], (rows.get("finance_costs") or [None] * len(op))[i]
        d = (rows.get("depreciation") or [None] * len(op))[i] or 0.0
        if None not in (o, r, e) and f and abs(o - (r - (e - f - d))) <= 0.02:
            op[i] = round(o - f, 2)
    return {**pl, "rows": {**rows, "operating_profit": op}}


def test_a_lenders_margin_is_the_sites_own_after_interest_over_total_income(monkeypatch):
    """The coordinator's check: one lender's op_margin_pct from the builder against the site's figure for the same period, worked out by the
    site's own code (analytics/derived._latest_ratio, the lender base of derived.compute) on the financials as #2179 serves them."""
    from finlit.analytics import derived
    facts = _facts()
    raw = json.loads(FIX.read_text(encoding="utf-8"))["items"]["LICHSGFIN"]
    served = {**raw, "quarterly": {"pl": _restated(raw["quarterly"]["pl"])}, "yearly": {"pl": _restated(raw["yearly"]["pl"])}}
    q_old = raw["quarterly"]["pl"]["rows"]
    assert q_old["operating_profit"][-1] / q_old["total_income"][-1] > 0.9        # stored before #1845: 94% with interest added back
    rows = [{"symbol": "LICHSGFIN", "name": "LIC Housing Finance", "market_cap": 30000.0, "cls_macro": "Financial Services",
             "cls_sector": "Financial Services", "cls_industry": "Finance", "nse_industry": "Finance"}]

    def fake_get(base, path, tries=3):
        if path.startswith("/api/screener/universe"):
            return {"rows": rows, "as_of": "2026-12-19"}
        if path.startswith("/api/taxonomy/companies"):
            return {"companies": {"LICHSGFIN": {"macro_sector": "Financial Services", "sector": "Financial Services", "industry": "Finance",
                                                "basic_industry": "Housing Finance Company"}}}
        raise OSError("offline")
    monkeypatch.setattr(facts, "get", fake_get)
    monkeypatch.setattr(facts, "fetch_financials_all", lambda base, syms, prep, sleep=None: ({"LICHSGFIN": served}, {}, {}))
    r = facts.build("A-B-financial-services--finance--housing-finance-company", "https://x", 25)["results_top"][0]
    for part, key in (("quarterly", "op_margin_pct"), ("yearly", "op_margin_yearly_pct")):
        pl = served[part]["pl"]
        n = len(r[key])
        for i in range(n):        # each period as the site works out its latest one: the table cut at that period
            cut = {**pl, "rows": {k: v[:len(v) - n + i + 1] for k, v in pl["rows"].items()}}
            site = derived._latest_ratio(cut, "operating_profit", "total_income")
            assert r[key][i] == round(site, 1), (part, i, r[key][i], site)
            assert r[key][i] < 50                                            # after interest: no 90% margin
    assert facts.margin(5.0, -10.0) is None and facts.margin(5.0, 0) is None and facts.margin(None, 10.0) is None
    assert facts.margin(1.0, 3.0) == 33.3


def test_the_batch_lender_map_is_read_onto_each_company_and_wins(monkeypatch):
    """C2's addition (on #2179): /api/batch/stocks/financials answers {"items": ..., "lenders": {SYMBOL: {"lender": iqInputs.lender, ...}}}."""
    facts = _facts()
    answer = {"items": {"AIIL": {"meta": {"symbol": "AIIL"}}, "LICHSGFIN": {"meta": {"symbol": "LICHSGFIN"}}, "ACC": {"meta": {"symbol": "ACC"}}},
              "lenders": {"AIIL": {"lender": True, "restated": ["Sep 2026"]}, "LICHSGFIN": {"lender": False}, "ACC": {"restated": []}}}
    monkeypatch.setattr(facts, "fetch_json", lambda base, path, tries=3, sleep=None: answer)
    fin = facts.fetch_financials("https://x", ["AIIL", "LICHSGFIN", "ACC"], [])
    assert fin["AIIL"]["lender"] is True and fin["LICHSGFIN"]["lender"] is False and "lender" not in fin["ACC"]
    own = "FinLit's own lender test (interest earned at least half of revenue)"
    assert facts.lender_by({"cls_industry": "Finance", "basic_industry": "Investment Company"}, fin["AIIL"]) == own
    assert facts.lender_by({"cls_industry": "Finance", "basic_industry": "Housing Finance Company"}, fin["LICHSGFIN"]) is None
    assert facts.lender_by({"cls_industry": "Cement & Cement Products"}, fin["ACC"]) is None
