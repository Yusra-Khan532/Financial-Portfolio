"""Task #887 (27 Dec 2026): the model-read figures from documents filed more than 20 days after the results, read by eye from their pages.
Tech Mahindra's deal wins and Central Bank of India's credit cost and RoE are another period's (the last twelve months, the half year):
withdrawn. Eicher's Q2 FY26 motorcycle volume, said only in a later call, is withheld until that quarter's results filing confirms it. The
figures read right on the same pages still show. Nothing deleted; hidden at read time on both paths."""
from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finlit.kpireg import service as S

WRONG = [("TECHM", "deal_wins", "2026-09-30", 4270.0), ("CENTRALBK", "credit_cost", "2026-09-30", 0.47), ("CENTRALBK", "roe", "2026-09-30", 15.5),
         ("CENTRALBK", "nim", "2026-09-30", 3.07)]       # a rule reader's value from the FY26 snapshot (p.8), withdrawn on the same evidence
UNPROVEN = [("EICHERMOT", "vol_2w", "2025-09-30", 327067.0)]
RIGHT = [("CENTRALBK", "car", "2026-09-30", 17.68), ("CENTRALBK", "nnpa", "2026-09-30", 0.31), ("CENTRALBK", "roa", "2026-09-30", 1.03), ("EICHERMOT", "vol_2w", "2026-09-30", 376722.0), ("SUNPHARMA", "rnd_spend", "2026-09-30", 778.4),
         ("BAJAJ-AUTO", "vol_cv", "2026-09-30", 264923.0)]


def _row(sym, kpi, end, value):
    return {"symbol": sym, "kpi": kpi, "period_end": date.fromisoformat(end), "value": value, "reader": "x", "link": f"https://x/{sym}.pdf"}


def test_each_is_listed_with_its_reason():
    for k in WRONG:
        assert "not Q2 FY27's" in S.WITHDRAWN_FIGURES[k] or "not the quarter's" in S.WITHDRAWN_FIGURES[k], k
    for k in UNPROVEN:
        assert S.WITHHELD_FIGURES[k]


@pytest.mark.parametrize("sym,kpi,end,value", WRONG + UNPROVEN)
def test_each_is_hidden_on_the_registry_path(sym, kpi, end, value):
    keep, gone = S.withdraw([_row(sym, kpi, end, value)])
    assert keep == [] and gone == [(kpi, f"https://x/{sym}.pdf")]


def test_the_right_figures_on_the_same_pages_still_show():
    right = [_row(*k) for k in RIGHT]
    keep, gone = S.withdraw(right)
    assert keep == right and gone == []


def test_a_model_row_is_hidden_on_the_ask_path_too():
    from finlit.ask import kpis as K

    base = {"industry": "banks", "unit": "%", "unit_std": "%", "source": "filing", "link": "https://x/cbi.pdf", "kind": "Investor presentation",
            "filed": date(2026, 12, 7), "page": 15, "quote": "q", "symbol": "CENTRALBK", "measure": "credit_cost"}
    rows = [dict(base, period="Q2 FY27", period_end=date(2026, 9, 30), value=0.47, value_std=0.47),
            dict(base, period="Q1 FY27", period_end=date(2026, 6, 30), value=0.45, value_std=0.45)]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    co = asyncio.run(K.for_company(Conn(), "CENTRALBK"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "credit_cost"] == [0.45]
