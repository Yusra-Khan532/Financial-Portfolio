"""Task #887 (the coordinator, 24 Dec 2026: L1a, the Banks pattern for the other industries): KPIs worked out from the results filing's own
lines, which RESULTS-READER's reader keeps tied to the filing's totals (filing_statement_rows, FinEdge's field names, rupees). Each KPI is a
formula over named lines of ONE filing's ONE column; a line it needs and the filing does not print gives a gap with its reason, never a guess;
a figure the company prints itself always wins over the worked-out one. The rows below are made up for the tests; no figure is any company's."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RD
from finlit.kpireg import service as S

CR = 10_000_000


def _row(symbol="ZZFMCG", end=date(2026, 9, 30), basis="consolidated", role="current", filed=date(2026, 10, 25), page=3, **f):
    fields = {"revenueFromOperations": 4_000 * CR, "costOfMaterialsConsumed": 1_500 * CR, "purchasesOfStockInTrade": 300 * CR,
              "changesInInventories": -100 * CR, "employeeBenefitExpense": 250 * CR}
    fields.update(f)
    return {"symbol": symbol, "basis": basis, "statement": "pl_quarterly", "period_end": end, "row": {k: v for k, v in fields.items() if v is not None},
            "role": role, "source_link": f"https://x/{symbol}-{end}.pdf", "filed": filed, "page": page, "reader": "pl-6"}


def _by(vals):
    return {(v["symbol"], v["kpi"], v["period"]): v for v in vals}


# ---------------------------------------------------------------------------------------------------- the formulas, recomputed
def test_gross_margin_is_revenue_less_the_material_lines_over_revenue_from_one_column():
    vals, gaps = RD.derive("fmcg", [_row()])
    v = _by(vals)[("ZZFMCG", "gross_margin", "Q2 FY27")]
    assert v["value"] == round(100 * (4000 - 1500 - 300 + 100) / 4000, 2) == 57.5
    assert v["unit"] == "%" and v["source"] == "derived" and v["kind"] == R.RESULTS and v["link"] == "https://x/ZZFMCG-2026-09-30.pdf"
    assert v["page"] == 3 and v["filed"] == date(2026, 10, 25) and v["period_end"] == date(2026, 9, 30)
    assert "consolidated" in v["basis"] and "revenue from operations" in v["basis"]
    assert "4,000.00" in v["quote"] and "1,500.00" in v["quote"] and "(100.00)" in v["quote"]       # every line the figure is made of, as read
    assert gaps == {}


def test_employee_cost_share_for_it_and_material_cost_share_for_autos():
    vals, _ = RD.derive("it", [_row("ZZIT", employeeBenefitExpense=2_200 * CR, revenueFromOperations=4_000 * CR)])
    assert _by(vals)[("ZZIT", "employee_cost_pct", "Q2 FY27")]["value"] == 55.0
    vals, _ = RD.derive("autos", [_row("ZZAUTO")])
    assert _by(vals)[("ZZAUTO", "material_cost_pct", "Q2 FY27")]["value"] == round(100 * (1500 + 300 - 100) / 4000, 2) == 42.5


def test_a_line_the_filing_does_not_print_gives_a_gap_never_a_guess():
    vals, gaps = RD.derive("fmcg", [_row(costOfMaterialsConsumed=None)])
    assert vals == [] and gaps == {"gross_margin: cost of materials consumed not in the row read": 1}
    vals, gaps = RD.derive("it", [_row("ZZIT", employeeBenefitExpense=None)])
    assert vals == [] and gaps == {"employee_cost_pct: employee benefits expense not in the row read": 1}
    vals, gaps = RD.derive("fmcg", [_row(revenueFromOperations=None)])
    assert vals == [] and gaps.get("gross_margin: revenue from operations not in the row read") == 1
    # a line printed as zero counts as zero and the basis says so; a line not printed is a gap, never a nil (the coordinator, 24 Dec 2026)
    vals, _ = RD.derive("fmcg", [_row(purchasesOfStockInTrade=0, changesInInventories=0)])
    v = vals[0]
    assert v["value"] == round(100 * (4000 - 1500) / 4000, 2) and "purchases of stock-in-trade, changes in inventories: printed as zero" in v["basis"]
    vals, gaps = RD.derive("fmcg", [_row(purchasesOfStockInTrade=None)])
    assert vals == [] and gaps == {"gross_margin: purchases of stock-in-trade not in the row read": 1}
    vals, gaps = RD.derive("autos", [_row("ZZAUTO", changesInInventories=None)])
    assert vals == [] and gaps == {"material_cost_pct: changes in inventories not in the row read": 1}


def test_a_value_outside_its_plausible_range_or_a_revenue_of_zero_is_dropped_and_counted():
    vals, gaps = RD.derive("it", [_row("ZZIT", employeeBenefitExpense=3_900 * CR)])       # 97.5% of revenue: not a plausible IT share
    assert vals == [] and gaps == {"employee_cost_pct: outside the plausible range": 1}
    vals, gaps = RD.derive("fmcg", [_row(revenueFromOperations=0)])
    assert vals == [] and gaps.get("gross_margin: revenue from operations not above zero") == 1


def test_one_value_a_quarter_consolidated_before_standalone_and_the_current_column_before_a_comparative():
    rows = [_row(basis="standalone", costOfMaterialsConsumed=1_000 * CR), _row(),
            _row(end=date(2026, 6, 30), role="comparative", costOfMaterialsConsumed=1_400 * CR, filed=date(2026, 10, 25)),
            _row(end=date(2026, 6, 30), role="current", costOfMaterialsConsumed=1_600 * CR, filed=date(2026, 7, 28))]
    vals, _ = RD.derive("fmcg", rows)
    g = _by(vals)
    assert len(vals) == 2 and g[("ZZFMCG", "gross_margin", "Q2 FY27")]["value"] == 57.5                  # the consolidated column
    assert g[("ZZFMCG", "gross_margin", "Q1 FY27")]["value"] == round(100 * (4000 - 1600 - 300 + 100) / 4000, 2)   # Q1's own filing
    assert RD.derive("fmcg", [_row(role="restated")]) == ([], {})                                         # a restated column is never used


def test_an_industry_with_no_derived_kpi_gives_nothing():
    assert RD.derive("banks", [_row()]) == ([], {}) and RD.derive("hotels", [_row()]) == ([], {})


# ---------------------------------------------------------------------------------------------------- the registry and the table
def test_the_derived_kpis_are_registry_kpis_with_their_formula_and_one_vocabulary():
    for key, kpi in (("fmcg", "gross_margin"), ("it", "employee_cost_pct"), ("autos", "material_cost_pct")):
        ind = next(i for i in R.INDUSTRIES if i.key == key)
        k = ind.kpis[ind.kpi_ids.index(kpi)]
        assert R.RESULTS in k.filed and k.unit == "%" and k.unit == K.ALL_KEYS[kpi].unit, kpi
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[key]}, key
        assert RD.FORMULAS[(key, kpi)].text in k.definition                                              # the formula is the definition
    assert {("fmcg", "gross_margin"), ("it", "employee_cost_pct"), ("autos", "material_cost_pct")} <= set(RD.FORMULAS)     # and the EBITDA margins (_2)
    assert {k for k, kpi in RD.FORMULAS if kpi == "ebitda_margin"} == {"capgoods", "construction", "cement", "steel", "nonferrous", "pharma", "power", "telecom"}


def test_a_figure_the_company_prints_wins_over_the_worked_out_one_for_the_same_quarter():
    derived, _ = RD.derive("fmcg", [_row()])
    printed = {"id": 9, "symbol": "ZZFMCG", "kpi": "gross_margin", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 52.1, "unit": "%",
               "basis": None, "link": "https://x/deck.pdf", "kind": R.DECK, "filed": date(2026, 10, 26), "page": 7, "quote": "Gross margin 52.1%",
               "made_at": None, "source": "rules"}
    got = S.pick(derived + [printed])[("ZZFMCG", "gross_margin", date(2026, 9, 30))]
    assert got["value"] == 52.1 and got["source"] == "rules"
    assert S.pick(derived)[("ZZFMCG", "gross_margin", date(2026, 9, 30))]["source"] == "derived"


def test_the_table_shows_a_derived_figure_as_worked_out_with_its_document():
    derived, _ = RD.derive("it", [_row("ZZIT", employeeBenefitExpense=2_200 * CR)])
    t = S.table(R.IT, [{"symbol": "ZZIT", "name": "ZZ IT", "basic_industry": "Computers - Software & Consulting"}], derived, [], {},
                date(2026, 12, 24))
    cell = next(c for c in t["companies"][0]["kpis"]["employee_cost_pct"] if c.get("value") is not None)
    assert cell["value"] == 55.0 and cell["source"] == "derived" and cell["document"]["page"] == 3
    assert "worked out" in cell["basis"].lower() or "employee benefits expense" in cell["basis"].lower()


@pytest.mark.parametrize("key", ["fmcg", "it", "autos"])
def test_every_derived_kpi_recomputes_from_its_own_quote(key):
    vals, _ = RD.derive(key, [_row(f"ZZ{key.upper()}", employeeBenefitExpense=1_200 * CR)])
    for v in vals:
        f = RD.FORMULAS[(key, v["kpi"])]
        parts = RD.parts_of(v["quote"])                                                                 # the figures as printed in the quote
        assert round(f.compute(parts), 2) == v["value"]


# ---------------------------------------------------------------------------------------------------- the industry table (database)
from test_integration import ingested, make_settings, store  # noqa: E402,F401


@pytest.mark.integration
async def test_the_industry_table_shows_the_worked_out_kpi_from_the_stored_results_rows(store):  # noqa: F811
    import json
    async with store.pool.acquire() as c:
        try:
            await c.execute("INSERT INTO company_classification (symbol, macro_sector, sector, industry, basic_industry, source, rule_version) "
                            "VALUES ('ZZ887RD', 'x', 'Information Technology', 'IT - Software', 'Computers - Software & Consulting', 'test', 1) "
                            "ON CONFLICT (symbol) DO UPDATE SET industry = EXCLUDED.industry, basic_industry = EXCLUDED.basic_industry")
            r = _row("ZZ887RD", end=date(2026, 9, 30), employeeBenefitExpense=2_200 * CR)
            await c.execute("INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, role, source_link, filed, page, reader) "
                            "VALUES ($1, $2, 'pl_quarterly', $3, $4::jsonb, $5, $6, $7, $8, $9)", r["symbol"], r["basis"], r["period_end"],
                            json.dumps(r["row"]), r["role"], r["source_link"], r["filed"], r["page"], r["reader"])
            body = await S.industry_table(c, R.IT, "industry", "IT - Software", date(2026, 12, 24), symbols=["ZZ887RD"])
            cells = body["companies"][0]["kpis"]["employee_cost_pct"]
            got = next(x for x in cells if x.get("value") is not None)
            assert got["value"] == 55.0 and got["source"] == "derived" and got["document"]["link"] == r["source_link"]
            assert "worked out by FinLit" in body["rule"] and body["derived"] == {"values": 1, "gaps": {}}     # counted per industry table
        finally:
            await c.execute("DELETE FROM filing_statement_rows WHERE symbol = 'ZZ887RD'")
            await c.execute("DELETE FROM company_classification WHERE symbol = 'ZZ887RD'")
