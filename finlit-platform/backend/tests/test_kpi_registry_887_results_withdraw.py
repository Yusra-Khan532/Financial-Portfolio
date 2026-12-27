"""Task #887 (27 Dec 2026, the results-filing audit of the live values of 26 Dec 16:07Z): 28 figures read from results filings are wrong and
1 is not proven; the table-row audit adds 11 wrong (39 in all). Each is named here and is hidden at read time on both paths (kpireg/service and ask/kpis), nothing deleted; a right figure
on the same line, and the same company's other quarters, still show."""
from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finlit.kpireg import service as S

WRONG = [
    ("BAJAJ-AUTO", "vol_cv", "2026-09-30", 100.0),
    ("LICI", "persistency_13m", "2026-09-30", 61.0),
    ("LICI", "persistency_13m", "2026-06-30", 67.58),
    ("LICI", "persistency_13m", "2025-09-30", 48.33),
    ("CHOLAFIN", "car", "2026-09-30", 30.0),
    ("CHOLAFIN", "car", "2025-09-30", 20.62),
    ("SAMMAANCAP", "lcr", "2026-09-30", 30.0),
    ("SAMMAANCAP", "lcr", "2025-09-30", 30.0),
    ("SHRIRAMFIN", "lcr", "2026-06-30", 30.0),
    ("SARTELE", "towers", "2026-09-30", 1800.0),
    ("ISFT", "stores", "2026-09-30", 123.0),
    ("BHARATCOAL", "coal_mt", "2026-09-30", 3.0),
    ("BHARATCOAL", "coal_mt", "2026-06-30", 3.0),
    ("BHARATCOAL", "coal_mt", "2026-03-31", 3.0),
    ("COALINDIA", "coal_offtake_mt", "2025-12-31", 546.0),
    ("ADANIPORTS", "cargo_mt", "2026-09-30", 47.0),
    ("JUBLFOOD", "stores", "2026-06-30", 400.0),
    ("RBA", "stores", "2026-09-30", 137.0),
    ("SAPPHIRE", "stores", "2026-09-30", 5.0),
    ("SPECIALITY", "stores", "2026-09-30", 2.0),
    ("TRAVELFOOD", "ssg", "2026-09-30", 4.0),
    ("WESTLIFE", "stores", "2026-09-30", 2.0),
    ("NMDC", "ore_production_mt", "2026-09-30", 9.0),
    ("NMDC", "ore_production_mt", "2026-06-30", 9.0),
    ("GESHIP", "vessels", "2026-09-30", 2.0),
    ("GESHIP", "vessels", "2026-06-30", 2.0),
    ("GESHIP", "vessels", "2025-12-31", 69.2),
    ("SHREEJISPG", "vessels", "2026-06-30", 5.0),
]
TABLE_ROWS = [
    ("HDFCLIFE", "conservation", "2026-09-30", 81.4),
    ("HDFCLIFE", "conservation", "2026-06-30", 85.5),
    ("HDFCLIFE", "conservation", "2026-03-31", 83.3),
    ("HDFCLIFE", "conservation", "2025-12-31", 85.0),
    ("HDFCLIFE", "conservation", "2025-09-30", 85.9),
    ("BANDHANBNK", "gnpa", "2026-06-30", 5.0),
    ("BANDHANBNK", "nnpa", "2026-06-30", 1.4),
    ("UTKARSHBNK", "car", "2026-09-30", 17.0),
    ("UTKARSHBNK", "car", "2026-06-30", 17.4411),
    ("NIVABUPA", "ronw", "2025-12-31", 3.05),
    ("NIVABUPA", "ronw", "2025-09-30", 1.19),
]
UNPROVEN = [("ROHLTD", "rooms", "2026-09-30", 11000.0)]


def _row(sym, kpi, end, value):
    return {"symbol": sym, "kpi": kpi, "period_end": date.fromisoformat(end), "value": value, "reader": "x", "link": f"https://x/{sym}.pdf"}


def test_the_lists_hold_the_28_and_the_1_each_with_its_reason():
    assert len(WRONG) == 28 and len(set(WRONG)) == 28 and len(TABLE_ROWS) == 11
    for k in WRONG + TABLE_ROWS:
        assert S.WITHDRAWN_FIGURES.get(k), k
    for k in UNPROVEN:
        assert "does not show which measure or quarter" in S.WITHHELD_FIGURES[k]


@pytest.mark.parametrize("sym,kpi,end,value", WRONG + TABLE_ROWS + UNPROVEN)
def test_each_is_hidden_on_the_registry_path(sym, kpi, end, value):
    keep, gone = S.withdraw([_row(sym, kpi, end, value)])
    assert keep == [] and gone == [(kpi, f"https://x/{sym}.pdf")]


def test_the_right_figure_on_the_same_line_and_other_values_still_show():
    right = [_row("SHRIRAMFIN", "lcr", "2026-09-30", 303.84), _row("CHOLAFIN", "car", "2026-09-30", 20.62),
             _row("LICI", "persistency_13m", "2026-09-30", 67.58), _row("BHARATCOAL", "coal_mt", "2026-09-30", 3.5),
             _row("JUBLFOOD", "stores", "2026-09-30", 400.0), _row("BANDHANBNK", "gnpa", "2026-09-30", 3.1),
             _row("BANDHANBNK", "nnpa", "2026-09-30", 0.9), _row("BANDHANBNK", "gnpa", "2025-09-30", 5.0), _row("UTKARSHBNK", "car", "2025-09-30", 17.21),
             _row("NIVABUPA", "ronw", "2025-12-31", -3.05), _row("SBILIFE", "conservation", "2026-09-30", 81.71)]
    keep, gone = S.withdraw(right)
    assert keep == right and gone == []


def test_a_model_row_of_one_of_them_is_hidden_on_the_ask_path_too():
    from finlit.ask import kpis as K

    base = {"industry": "banks", "unit": "%", "unit_std": "%", "source": "filing", "link": "https://x/chola.pdf", "kind": "Results filing",
            "filed": date(2026, 10, 28), "page": 37, "quote": "q", "symbol": "CHOLAFIN", "measure": "car"}
    rows = [dict(base, period="Q2 FY27", period_end=date(2026, 9, 30), value=30.0, value_std=30.0),
            dict(base, period="Q1 FY27", period_end=date(2026, 6, 30), value=19.9, value_std=19.9)]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    co = asyncio.run(K.for_company(Conn(), "CHOLAFIN"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "car"] == [19.9]
