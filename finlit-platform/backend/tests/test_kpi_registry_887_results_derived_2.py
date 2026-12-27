"""Task #887 (the coordinator, 24 Dec 2026: L1a, the Banks pattern, second batch): the EBITDA margin worked out from the results filing's own
lines for capital goods (and construction, which shares their measures), cement and metals (ferrous and non-ferrous); and, for every derived
KPI, a figure the company prints itself is shown alone, never beside the worked-out one. The rows below are made up for the tests; no figure is
any company's."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RD
from finlit.kpireg import service as S

CR = 10_000_000
SECOND = ("capgoods", "construction", "cement", "steel", "nonferrous")


def _row(symbol="ZZCG", end=date(2026, 9, 30), basis="consolidated", role="current", **f):
    fields = {"revenueFromOperations": 10_000 * CR, "expenses": 8_900 * CR, "financeCosts": 150 * CR, "depreciationAndAmortisation": 350 * CR}
    fields.update(f)
    return {"symbol": symbol, "basis": basis, "statement": "pl_quarterly", "period_end": end, "row": {k: v for k, v in fields.items() if v is not None},
            "role": role, "source_link": f"https://x/{symbol}.pdf", "filed": date(2026, 10, 30), "page": 4, "reader": "pl-6"}


def _one(key, **f):
    vals, gaps = RD.derive(key, [_row(f"ZZ{key.upper()}", **f)])
    return ({v["kpi"]: v for v in vals}.get("ebitda_margin"), gaps)


@pytest.mark.parametrize("key", SECOND)
def test_the_ebitda_margin_is_revenue_less_expenses_with_finance_costs_and_depreciation_added_back(key):
    v, gaps = _one(key)
    assert v["value"] == round(100 * (10_000 - 8_900 + 150 + 350) / 10_000, 2) == 16.0 and gaps == {}
    assert v["unit"] == "%" and v["source"] == "derived" and v["kind"] == R.RESULTS and v["page"] == 4
    assert "total expenses" in v["basis"] and "finance costs" in v["basis"] and "depreciation" in v["basis"]
    assert round(RD.FORMULAS[(key, "ebitda_margin")].compute(RD.parts_of(v["quote"])), 2) == v["value"]          # recomputed from its quote


def test_a_line_printed_as_zero_gives_a_value_and_a_line_not_printed_gives_a_gap_never_a_nil():
    # the coordinator, 24 Dec 2026: counting an absent line as nil would understate EBITDA for exactly the capital-heavy industries here
    v, gaps = _one("cement", expenses=None)
    assert v is None and gaps == {"ebitda_margin: total expenses not in the row read": 1}
    v, _ = _one("cement", financeCosts=0)                                                       # printed as zero (a debt-free company)
    assert v["value"] == round(100 * (10_000 - 8_900 + 350) / 10_000, 2) and "finance costs: printed as zero" in v["basis"]
    v, gaps = _one("cement", financeCosts=None)                                                 # not in the column: a gap with its reason
    assert v is None and gaps == {"ebitda_margin: finance costs not in the row read": 1}
    v, _ = _one("steel", depreciationAndAmortisation=0)
    assert v["value"] == round(100 * (10_000 - 8_900 + 150) / 10_000, 2) and "depreciation and amortisation: printed as zero" in v["basis"]
    v, gaps = _one("steel", depreciationAndAmortisation=None)
    assert v is None and gaps == {"ebitda_margin: depreciation and amortisation not in the row read": 1}


def test_a_loss_making_quarter_keeps_its_negative_margin_within_range_and_an_absurd_one_is_dropped():
    v, _ = _one("steel", expenses=10_800 * CR)
    assert v["value"] == round(100 * (10_000 - 10_800 + 150 + 350) / 10_000, 2) == -3.0
    v, gaps = _one("steel", expenses=19_000 * CR)
    assert v is None and gaps == {"ebitda_margin: outside the plausible range": 1}


def test_the_new_kpi_is_in_each_industry_with_its_formula_and_one_vocabulary():
    for key in SECOND:
        ind = next(i for i in R.INDUSTRIES if i.key == key)
        k = ind.kpis[ind.kpi_ids.index("ebitda_margin")]
        assert R.RESULTS in k.filed and k.unit == "%" == K.ALL_KEYS["ebitda_margin"].unit
        assert RD.FORMULAS[(key, "ebitda_margin")].text in k.definition and set(ind.kpi_ids) == {m.key for m in K.MEASURES[key]}
    assert R.CONSTRUCTION.kpi_ids == R.CAPGOODS.kpi_ids


# ---------------------------------------------------------------------------------------------------- printed before worked out, never beside it
def test_when_the_company_prints_the_kpi_the_table_shows_that_figure_alone_never_the_derived_one_beside_it():
    derived, _ = RD.derive("cement", [_row("ZZCEM"), _row("ZZCEM", end=date(2026, 6, 30))])
    printed = {"id": 5, "symbol": "ZZCEM", "kpi": "ebitda_margin", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 17.2, "unit": "%",
               "basis": None, "link": "https://x/zzcem-deck.pdf", "kind": R.DECK, "filed": date(2026, 10, 31), "page": 9,
               "quote": "EBITDA margin 17.2%", "made_at": None, "source": "rules"}
    t = S.table(R.CEMENT, [{"symbol": "ZZCEM", "name": "ZZ Cement", "basic_industry": "Cement & Cement Products"}], derived + [printed], [], {},
                date(2026, 12, 24))
    cells = t["companies"][0]["kpis"]["ebitda_margin"]
    q2 = [c for c in cells if c["quarter"] == "Q2 FY27"]
    assert len(q2) == 1 and q2[0]["value"] == 17.2 and q2[0]["source"] == "rules"                       # one cell, the printed figure
    assert not any(c.get("value") == 16.0 and c["quarter"] == "Q2 FY27" for c in cells)              # the derived 16.0 is nowhere beside it
    q1 = [c for c in cells if c["quarter"] == "Q1 FY27"]
    assert len(q1) == 1 and q1[0]["value"] == 16.0 and q1[0]["source"] == "derived"                     # a quarter it does not print: derived
    assert len({c["quarter"] for c in cells}) == len(cells)                                              # never two cells for one quarter
