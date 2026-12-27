"""Task #887 (the coordinator, 24 Dec 2026: L1a, the Banks pattern, third batch): pharma's gross margin and the EBITDA margin for pharma, power
and telecom, worked out from the results filing's own lines with the same rule as the first two batches (a line printed as zero counts as
zero, a line not in the column is a gap, never a nil); and the registry's industry lookup by a key with an underscore (transport_infra). The
rows below are made up for the tests; no figure is any company's."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import results_derived as RD

CR = 10_000_000
THIRD = {"pharma": ("gross_margin", "ebitda_margin"), "power": ("ebitda_margin",), "telecom": ("ebitda_margin",)}


def _row(symbol, **f):
    fields = {"revenueFromOperations": 8_000 * CR, "costOfMaterialsConsumed": 2_000 * CR, "purchasesOfStockInTrade": 600 * CR,
              "changesInInventories": 200 * CR, "expenses": 6_400 * CR, "financeCosts": 300 * CR, "depreciationAndAmortisation": 500 * CR}
    fields.update(f)
    return {"symbol": symbol, "basis": "consolidated", "statement": "pl_quarterly", "period_end": date(2026, 9, 30),
            "row": {k: v for k, v in fields.items() if v is not None}, "role": "current", "source_link": f"https://x/{symbol}.pdf",
            "filed": date(2026, 11, 5), "page": 6, "reader": "results-pl-3"}


def _vals(key, **f):
    vals, gaps = RD.derive(key, [_row(f"ZZ{key.upper()}", **f)])
    return {v["kpi"]: v for v in vals}, gaps


def test_pharmas_gross_margin_and_ebitda_margin_recompute_from_their_quotes():
    v, gaps = _vals("pharma")
    assert gaps == {}
    assert v["gross_margin"]["value"] == round(100 * (8000 - 2000 - 600 - 200) / 8000, 2) == 65.0
    assert v["ebitda_margin"]["value"] == round(100 * (8000 - 6400 + 300 + 500) / 8000, 2) == 30.0
    for kpi, x in v.items():
        assert round(RD.FORMULAS[("pharma", kpi)].compute(RD.parts_of(x["quote"])), 2) == x["value"] and x["page"] == 6


@pytest.mark.parametrize("key", ["power", "telecom"])
def test_power_and_telecom_ebitda_margin(key):
    v, gaps = _vals(key)
    assert gaps == {} and set(v) == {"ebitda_margin"} and v["ebitda_margin"]["value"] == 30.0


def test_the_same_rule_printed_zero_is_a_value_absent_is_a_gap():
    v, _ = _vals("power", financeCosts=0)
    assert v["ebitda_margin"]["value"] == round(100 * (8000 - 6400 + 500) / 8000, 2) and "finance costs: printed as zero" in v["ebitda_margin"]["basis"]
    v, gaps = _vals("telecom", depreciationAndAmortisation=None)
    assert v == {} and gaps == {"ebitda_margin: depreciation and amortisation not in the row read": 1}
    v, gaps = _vals("pharma", purchasesOfStockInTrade=None)
    assert set(v) == {"ebitda_margin"} and gaps == {"gross_margin: purchases of stock-in-trade not in the row read": 1}


def test_the_kpis_are_in_the_registry_with_their_formula_and_one_vocabulary():
    for key, kpis in THIRD.items():
        ind = next(i for i in R.INDUSTRIES if i.key == key)
        for kpi in kpis:
            k = ind.kpis[ind.kpi_ids.index(kpi)]
            assert R.RESULTS in k.filed and k.unit == "%" == K.ALL_KEYS[kpi].unit
            assert RD.FORMULAS[(key, kpi)].text in k.definition, (key, kpi)
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[key]}, key


def test_an_industry_is_found_by_a_key_with_an_underscore_by_its_slug_and_by_its_nse_name():
    for want in ("transport_infra", "transport-infra", "Transport Infrastructure", "transport-infrastructure"):
        got = R.find(want)
        assert got is not None and got[0] is R.TRANSPORT_INFRA, want
    assert R.find("banks")[0] is R.BANKS and R.find("no-such-industry") is None
