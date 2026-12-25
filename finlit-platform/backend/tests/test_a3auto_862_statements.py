"""Task #862 (A3-auto), for the coordinator, 21 Dec 2026 (the owner's depth rule): the fact builder carries each company's stored balance sheet and
cash flow (five years, dated, FinLit's own batch route) and the KPI registry's rows, and the deep report audit accepts a figure from them exactly
as it accepts a results figure, while a figure in no field still fails (scripts/deep_report_facts.py statements_of, scripts/deep_report_audit.py)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
BATCH = json.loads((Path(__file__).parent / "fixtures" / "facts_statements" / "batch3.json").read_text(encoding="utf-8"))["items"]
BANKS = "A-I-financial-services--banks"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "backend" / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DRF, AUDIT = _load("deep_report_facts"), _load("deep_report_audit")


def _doc(text):
    return {"doc_id": BANKS, "sections": [{"key": "bs", "title": "t", "lead": "", "body_html": f"<p>{text}</p>"}]}


def test_a_company_s_balance_sheet_and_cash_flow_come_five_years_dated_with_the_figures_worked_out_from_them():
    st = DRF.statements_of(BATCH["ULTRACEMCO"], lender=False)
    assert st["cash_flow"]["years"] == ["FY22", "FY23", "FY24", "FY25", "FY26"] and len(st["cash_flow"]["year_ends"]) == 5
    assert st["cash_flow"]["rows"]["operating"][-1] == 15315.9 and st["cash_flow"]["rows"]["capex"][-1] == -9677.8
    assert set(st["balance_sheet"]["rows"]) >= {"borrowings", "cash", "receivables", "inventories", "total_equity", "fixed_assets"}
    w = st["worked_out"]
    assert w["cash_conversion_pct"][-1] == 187.6 and w["capex_to_revenue_pct"][-1] == 10.9 and w["net_debt_cash_only"][-1] == 22426.2
    assert w["receivable_days"][-1] == 25 and w["inventory_days"][-1] == 40 and "never estimated" in w["rule"]
    assert "batch" in st["source"] and "crore" in st["source"]


def test_a_lender_gets_its_statements_but_no_cash_conversion_net_debt_or_working_capital_days():
    st = DRF.statements_of(BATCH["HDFCBANK"], lender=True)
    assert st["cash_flow"]["rows"]["operating"] and st["balance_sheet"]["rows"]["total_assets"]
    assert set(st["worked_out"]) == {"years", "rule", "capex_to_revenue_pct", "finance_costs", "effective_tax_rate_pct"}
    assert DRF.statements_of({}, lender=False) is None                                  # nothing stored: no block, never zeros


@pytest.mark.parametrize("text", ["Cash from operations was ₹15,315.9 Cr in FY26.", "Cash conversion was 187.6% in FY26.",
                                  "Net debt was ₹22,426.2 Cr.", "Receivables were 25 days of revenue."])
def test_the_audit_accepts_a_figure_from_the_statements_as_it_accepts_a_results_figure(text):
    facts = {"results_top": [{"symbol": "ULTRACEMCO", "statements": DRF.statements_of(BATCH["ULTRACEMCO"], lender=False)}]}
    assert AUDIT.audit_numbers(_doc(text), facts) == []


def test_a_figure_in_no_field_of_the_fact_file_still_fails():
    facts = {"results_top": [{"symbol": "ULTRACEMCO", "statements": DRF.statements_of(BATCH["ULTRACEMCO"], lender=False)}]}
    bad = AUDIT.audit_numbers(_doc("Cash from operations was ₹15,999.4 Cr in FY26."), facts)
    assert len(bad) == 1 and "15,999.4" in bad[0]


def test_the_audit_accepts_a_kpi_registry_figure_with_its_document_and_rejects_one_not_filed():
    facts = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{BANKS}.json").read_text(encoding="utf-8"))
    cell = next(x for c in facts["kpis"]["table"] for v in c["kpis"].values() for x in v if x.get("value") is not None)
    assert cell["document"] and cell["quarter"]                                         # every registry figure names its filing
    assert AUDIT.audit_numbers(_doc(f"Its CASA ratio was {cell['asPrinted']} in the quarter."), facts) == []
    assert AUDIT.audit_numbers(_doc("Its CASA ratio was 97.31% in the quarter."), facts)


def test_refresh_statements_adds_the_block_and_keeps_every_other_figure_of_the_file(tmp_path, monkeypatch):
    src = json.loads((ROOT / "docs" / "learn-deep" / "facts" / "A-I-construction-materials--cement-cement-products.json").read_text("utf-8"))
    p = tmp_path / "f.json"
    p.write_text(json.dumps(src), encoding="utf-8")
    monkeypatch.setattr(DRF, "fetch_financials_all", lambda base, syms, prepare, **k: ({s: BATCH[s] for s in syms if s in BATCH}, {}, {}))
    out = DRF.refresh(p, "https://finlitventures.com", ["statements"])
    got = {r["symbol"]: r for r in out["results_top"]}
    assert got["ULTRACEMCO"]["statements"]["cash_flow"]["rows"]["operating"][-1] == 15315.9
    assert all("statements" not in r for s, r in got.items() if s not in BATCH)           # nothing stored for them in this stand-in: no block
    for k in set(src) - {"results_top", "refreshed"}:
        assert out[k] == src[k]                                                            # every other figure, price and date as it was
    for r, r0 in zip(out["results_top"], src["results_top"]):
        assert {k: v for k, v in r.items() if k != "statements"} == {k: v for k, v in r0.items() if k != "statements"}
    assert "statements" in out["refreshed"]
    monkeypatch.setattr(DRF, "fetch_financials_all", lambda base, syms, prepare, **k: ({}, {"ULTRACEMCO": "HTTP 503"}, {}))
    with pytest.raises(DRF.FactBuildFailed):
        DRF.refresh(p, "https://finlitventures.com", ["statements"])                       # never a half-refreshed file


def _report(doc_id, lender_syms=()):
    from finlit.learn.autowrite import handles, sections
    f = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{doc_id}.json").read_text(encoding="utf-8"))
    for r in f["results_top"]:
        if r["symbol"] in BATCH:
            r["statements"] = DRF.statements_of(BATCH[r["symbol"]], lender=r["symbol"] in lender_syms)
    reg = handles.Registry(f)
    doc, _ = sections.assemble(sections.skeleton(f, reg, doc_id=doc_id), reg, {})
    return f, doc, next(s["body_html"] for s in doc["sections"] if s["key"] == "bs")


def test_the_pipeline_report_shows_the_companies_cash_flow_capex_and_working_capital_every_figure_traced():
    f, doc, bs = _report("A-I-construction-materials--cement-cement-products")
    assert "Cash flow and capital spending of the largest companies" in bs and "Working capital and debt of the largest companies" in bs
    assert "15,316" in bs and "−9,678" in bs and "187.6%" in bs and "25 days" in bs
    assert doc["aspects"]["capex"]["status"] == "covered" and doc["aspects"]["working_capital"]["status"] == "covered"
    assert [e for e in AUDIT.audit_numbers(doc, f) if e.startswith("bs")] == []                    # every figure is the fact file's
    from finlit.learn import aspects
    assert not [e for e in aspects.of_doc(doc)[0] if "capex" in e or "working_capital" in e]


def test_a_bank_report_shows_cash_flow_but_no_cash_conversion_or_working_capital_table_and_no_statements_shows_nothing():
    f, doc, bs = _report(BANKS, lender_syms=("HDFCBANK",))
    assert "Cash flow and capital spending" in bs and "Cash conversion" not in bs and "Working capital and debt" not in bs
    f2 = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{BANKS}.json").read_text(encoding="utf-8"))
    # a fact file with no statements (the Banks file carries them since its statements refresh, #2297, 22 Dec 2026): the same file without them
    f2 = dict(f2, results_top=[{k: v for k, v in r.items() if k != "statements"} for r in f2.get("results_top") or []])
    from finlit.learn.autowrite import handles, sections
    blocks, ev = sections._statement_blocks(f2, lender=True)
    assert blocks == [] and ev == {}                                                               # no statements in the file: no table


def _ultra():
    return json.loads(json.dumps(BATCH["ULTRACEMCO"]))


CASES = json.loads((Path(__file__).parent / "fixtures" / "facts_statements" / "capex_cases.json").read_text(encoding="utf-8"))["items"]
FAULTY = {("HEROMOTOCO", "FY26"), ("MPHASIS", "FY26"), ("BERGEPAINT", "FY26"), ("ZFCVINDIA", "FY22"), ("ZFCVINDIA", "FY24"), ("OIL", "FY26"),
          ("SONACOMS", "FY22")} | {("SUMICHEM", y) for y in ("FY22", "FY23", "FY24", "FY25", "FY26")}
# renewable builders spend more than a year's revenue: kept (capex above revenue is only the fallback where fixed assets or CWIP is missing)
GOOD_RENEWABLES = ("ADANIGREEN", "NTPCGREEN", "ACMESOLAR", "SJVN", "KPIGREEN", "GIPCL")
GOOD = {"RELIANCE": None, "IOC": None, "CUMMINSIND": None, "ULTRACEMCO": "FY22", **{s_: None for s_ in GOOD_RENEWABLES}}   # None: every year


def _withheld_capex(sym):
    st = DRF.statements_of(CASES[sym], lender=False)
    return {w["year"]: w["reason"] for w in st.get("withheld", []) if w["row"] == "capex"}, st


def test_the_capex_plausibility_rule_withholds_every_known_fault_with_its_reason():
    # A3-odd's rule, adopted 22 Dec 2026: capex above year-end fixed assets + CWIP, or above revenue, or 0 beside a real investing outflow
    for sym, year in sorted(FAULTY):
        why, st = _withheld_capex(sym)
        assert year in why, (sym, year)
        i = st["cash_flow"]["years"].index(year)
        assert st["cash_flow"]["rows"]["capex"][i] is None and st["cash_flow"]["rows"]["free_cash_flow"][i] is None
        assert st["worked_out"]["capex_to_revenue_pct"][i] is None
    assert "fixed assets plus capital work in progress" in _withheld_capex("BERGEPAINT")[0]["FY26"]
    assert "not stated, never zero" in _withheld_capex("SONACOMS")[0]["FY22"] and "not stated, never zero" in _withheld_capex("OIL")[0]["FY26"]
    star = _withheld_capex("STARHEALTH")[0]                                                     # an insurer: no fixed assets row, the revenue fallback
    assert star and all("revenue test applies" in w or "never zero" in w for w in star.values())


def test_the_capex_plausibility_rule_keeps_the_known_good_companies():
    for sym, year in GOOD.items():
        why, _ = _withheld_capex(sym)
        assert (year not in why) if year else why == {}, (sym, why)


def test_without_fixed_assets_only_the_revenue_and_zero_tests_apply_and_the_reason_says_so():
    f = json.loads(json.dumps(CASES["BERGEPAINT"]))
    del f["yearly"]["bs"]["rows"]["fixed_assets"]
    st = DRF.statements_of(f, lender=False)
    caps = {w["year"]: w["reason"] for w in st.get("withheld", []) if w["row"] == "capex"}
    assert "FY26" not in caps                     # without fixed assets the asset test cannot run: FY26 (47% of revenue, below it) passes
    f["yearly"]["cf"]["rows"]["capex"][-1] = -(f["yearly"]["pl"]["rows"]["revenue"][-1] + 1)
    st = DRF.statements_of(f, lender=False)
    caps = {w["year"]: w["reason"] for w in st.get("withheld", []) if w["row"] == "capex"}
    assert "larger than the year's revenue" in caps["FY26"] and "not stored, so the revenue test applies" in caps["FY26"]


def test_capex_stored_as_zero_beside_a_large_investing_outflow_is_not_stated_never_zero():
    f = _ultra()
    f["yearly"]["cf"]["rows"]["capex"][-1], f["yearly"]["cf"]["rows"]["investing"][-1] = 0.0, -10381.4      # OIL FY26
    st = DRF.statements_of(f, lender=False)
    assert st["cash_flow"]["rows"]["capex"][-1] is None and st["worked_out"]["capex_to_revenue_pct"][-1] is None
    assert any(w["row"] == "capex" and "not stated, never zero" in w["reason"] for w in st["withheld"])


def test_a_year_ending_in_another_month_is_a_changed_period_and_its_revenue_ratios_are_withheld():
    # SIEMENS: a year to 30 Sep 2025 then one to 31 Mar 2026
    f = _ultra()
    for t in ("bs", "cf"):
        ends = f["yearly"][t]["periodEnds"]
        ends[-2] = ends[-2][:5] + "09-30"
    st = DRF.statements_of(f, lender=False)
    changed = [p for p in st["periods"] if p["changed"]]
    assert [p["year"] for p in changed] == ["FY25"] and len(st["periods"]) == 5
    w = st["worked_out"]
    assert w["capex_to_revenue_pct"][-2] is None and w["receivable_days"][-2] is None and w["inventory_days"][-2] is None
    assert w["receivable_days"][-1] == 25                                                            # the full years keep theirs
    assert any(x["year"] == "FY25" and "changed or partial period" in x["reason"] for x in st["withheld"])


def test_net_debt_is_against_cash_only_and_a_missing_borrowings_row_is_not_stated_never_zero():
    f = _ultra()
    del f["yearly"]["bs"]["rows"]["borrowings"]                                                     # Infosys: no borrowings row
    st = DRF.statements_of(f, lender=False)
    assert "net_debt" not in st["worked_out"] and st["worked_out"]["net_debt_cash_only"] == [None] * 5
    assert sum(1 for w in st["withheld"] if w["row"] == "net_debt_cash_only" and "not stated" in w["reason"]) == 5


def test_a_changed_period_is_labelled_in_the_table_and_withheld_figures_show_a_dash_with_why():
    from finlit.learn.autowrite import sections
    st = DRF.statements_of(_ultra(), lender=False)
    st["periods"][-1]["changed"], st["periods"][-1]["end"] = True, "2026-09-30"
    f = {"results_top": [{"symbol": "ULTRACEMCO", "name": "UltraTech Cement Ltd", "statements": st}]}
    blocks, ev = sections._statement_blocks(f, lender=False)
    h = "".join(b.html for b in blocks)
    assert "FY26 (period to 2026-09-30, not a full year)" in h and "Net debt (cash only)" in h and set(ev) == {"capex", "working_capital"}


def test_working_capital_days_are_withheld_under_one_crore_of_revenue_or_above_ten_years_of_it():
    # C2, 22 Dec 2026: GLOBUSCON (526025) FY24 revenue 0.04 against receivables 9.53 (86,688 days); NKIND receivables 1,620 against revenue 12-20
    st = DRF.statements_of(CASES["526025"], lender=False)
    i = st["balance_sheet"]["years"].index("FY24")
    assert st["worked_out"]["receivable_days"][i] is None
    assert {"table": "worked_out", "row": "receivable_days", "year": "FY24", "reason": "revenue under ₹1 Cr: days not meaningful"} in st["withheld"]
    nk = DRF.statements_of(CASES["NKIND"], lender=False)
    assert nk["worked_out"]["receivable_days"] and all(d is None for d in nk["worked_out"]["receivable_days"])
    assert all("more than ten years" in w["reason"] for w in nk["withheld"] if w["row"] == "receivable_days")
    assert all(d is not None for d in nk["worked_out"]["inventory_days"])                   # its inventory days are ordinary: kept
    assert DRF.statements_of(CASES["ULTRACEMCO"], lender=False)["worked_out"]["receivable_days"][-1] == 25


def test_the_statement_note_types_no_figure_of_its_own():
    """Found by the audit on the hand-written report 237 (23 Dec 2026): the note under the working-capital table said "times 365", a number
    in no fact file, so every report with statements failed the audit ('365' not in the fact file). Main's wording since A12b's split, "as days of the year's
    revenue", types no figure either; this test keeps it so."""
    import re
    from finlit.learn.autowrite import sections
    st = DRF.statements_of(_ultra(), lender=False)
    f = {"results_top": [{"symbol": "ULTRACEMCO", "name": "UltraTech Cement Ltd", "statements": st}]}
    blocks, _ev = sections._statement_blocks(f, lender=False)
    notes = [b.html for b in blocks if b.html.startswith("<p>")]
    text = re.sub(r"<[^>]+>", " ", " ".join(notes))
    assert notes and "days of the year's revenue" in text
    assert not re.search(r"\d", text)
