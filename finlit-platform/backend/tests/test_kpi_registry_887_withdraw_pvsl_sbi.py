"""Task #887 (27 Dec 2026, the live read of 19:51Z): PVSL's "1997" is the year its Tata Motors CV dealership began, read from a timeline slide
as Q2 FY27's vehicle count: withdrawn. SBI's three RoE figures sit under five heads with only three figures on the row: withheld until a
person reads the page. Hidden at read time on both paths; nothing deleted; the same companies' other figures still show."""
from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finlit.kpireg import service as S

WRONG = [("PVSL", "vol_cv", "2026-09-30", 1997.0)]
UNPROVEN = [("SBIN", "roe", "2025-09-30", 17.87), ("SBIN", "roe", "2026-06-30", 20.21), ("SBIN", "roe", "2026-09-30", 18.68)]
RIGHT = [("PVSL", "vol_cv", "2026-09-30", 3549.0), ("SBIN", "roa", "2026-09-30", 1.19), ("SBIN", "roe", "2026-09-30", 18.7)]


def _row(sym, kpi, end, value):
    return {"symbol": sym, "kpi": kpi, "period_end": date.fromisoformat(end), "value": value, "reader": "x", "link": f"https://x/{sym}.pdf"}


def test_each_is_listed_with_its_reason():
    assert "not a number of vehicles" in S.WITHDRAWN_FIGURES[WRONG[0]]
    for k in UNPROVEN:
        assert "fewer figures than its columns" in S.WITHHELD_FIGURES[k]


@pytest.mark.parametrize("sym,kpi,end,value", WRONG + UNPROVEN)
def test_each_is_hidden_on_the_registry_path(sym, kpi, end, value):
    keep, gone = S.withdraw([_row(sym, kpi, end, value)])
    assert keep == [] and gone == [(kpi, f"https://x/{sym}.pdf")]


def test_another_figure_of_the_same_cell_or_company_still_shows():
    right = [_row(*k) for k in RIGHT]
    keep, gone = S.withdraw(right)
    assert keep == right and gone == []


def test_a_model_row_is_hidden_on_the_ask_path_too():
    from finlit.ask import kpis as K

    base = {"industry": "banks", "unit": "%", "unit_std": "%", "source": "filing", "link": "https://x/sbi.pdf", "kind": "Investor presentation",
            "filed": date(2026, 11, 3), "page": 25, "quote": "q", "symbol": "SBIN", "measure": "roe"}
    rows = [dict(base, period="Q2 FY27", period_end=date(2026, 9, 30), value=18.68, value_std=18.68),
            dict(base, period="Q2 FY26", period_end=date(2025, 9, 30), value=16.5, value_std=16.5)]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    co = asyncio.run(K.for_company(Conn(), "SBIN"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "roe"] == [16.5]
