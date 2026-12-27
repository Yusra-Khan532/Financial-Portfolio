"""27 Dec 2026 (the coordinator's ruling, after D16's finding on the fund top-10 change): "holdings" are securities, without cash, everywhere.

The fund page counted every line of the disclosure (cash included) while the screener (mfscreen/job.py portfolio_figures) counted securities only,
so one fund showed two holdings counts. summary.count now leaves the cash lines (TREPS, net receivables) out, as summary.top10Pct already did, and
summary.cashLines counts them beside it; the holdings list and the asset split still hold every line. FinLit AI's fund summary (mf_ai_swot) reads
the same two numbers."""
from __future__ import annotations

import pytest

from finlit import disclosure, portfolios
from finlit import mf_ai_swot as S
from finlit.disclosure_parsers.sebi import parse_rows
from test_portfolios import FAM, sheet, store  # noqa: F401  (fixture)


async def test_summary_count_is_securities_and_the_cash_lines_are_counted_beside_it(store):  # noqa: F811
    p = parse_rows(iter(sheet("sbi_automotive_2026_09.json")), "SBI Mutual Fund, monthly portfolio disclosure", "https://www.sbimf.com/x.xlsx")
    cash = [h for h in p.holdings if h.asset_class == "cash"]
    assert cash, "the sample must have a cash line for this test to mean anything"
    assert await portfolios.store_portfolio(store.pool, FAM, "SBI Mutual Fund", p) == "stored"
    port = await disclosure.get_portfolio(store.pool, "INF200KA1Z00")
    sm = port["summary"]
    assert sm["count"] == len(p.holdings) - len(cash)                                # securities only
    assert sm["cashLines"] == len(cash)                                              # the cash lines, as their own number
    assert sm["count"] + sm["cashLines"] == len(port["holdings"])                    # the list still shows every line
    assert sum(1 for h in port["holdings"] if h["assetClass"] == "cash") == len(cash)  # marked as cash
    assert sm["assetSplit"]["cash"] == pytest.approx(sum(h.pct_nav for h in cash), abs=1e-6)   # the asset split is unchanged


def test_the_fund_summary_input_carries_both_numbers():
    port = {"asOf": "2026-11-30", "summary": {"count": 62, "cashLines": 3, "top10Pct": 28.54, "sectors": []},
            "holdings": [{"name": "Ather Energy Limited", "pct": 3.4, "assetClass": "equity"}, {"name": "TREPS", "pct": 12.1, "assetClass": "cash"}]}
    row = {"code": 125494, "name": "A fund - Direct Plan - Growth", "amc": "A house", "category": "Equity Scheme - Small Cap Fund", "plan": "Direct"}
    d = S.build_input(row, {"code": 125494, "facts": {}}, port, {})
    assert d["holdings"]["count"] == 62 and d["holdings"]["cashLines"] == 3
    assert d["holdings"]["largest"] == ["Ather Energy Limited 3.40%"]               # cash is not a holding
