"""Task #887 (found live on 26 Dec 2026): bank-deck-2's RoE label was `roae?`, which also matches "ROA", so a presentation's return-on-assets
line was kept as return on equity. RoE is read only from "RoE", "RoAE" or "return on (average) equity", never from "RoA". Made-up lines; no
bank's figures."""
from __future__ import annotations

from datetime import date

import pytest

from finlit.kpireg import bank_deck as BD

F = date(2026, 11, 3)
H = "Key ratios (standalone)\nParticulars Q2 FY26 Q1 FY27 Q2 FY27\n"


def _kpis(text):
    vals, _ = BD.read([text], F)
    return {(v["kpi"], v["period"]): v["value"] for v in vals}


def test_a_return_on_assets_line_is_never_kept_as_return_on_equity():
    got = _kpis(H + "ROA (%) 1.10 1.12 1.15\n")
    assert not any(k == "roe" for k, _ in got)


@pytest.mark.parametrize("label", ["ROE (%)", "RoAE (%)", "Return on equity (%)", "Return on average equity (%)"])
def test_return_on_equity_is_read_under_each_of_its_names(label):
    got = _kpis(H + f"{label} 15.0 15.5 16.2\n")
    assert got.get(("roe", "Q2 FY27")) == 16.2


def test_both_lines_on_one_page_give_roe_from_the_roe_line_only():
    got = _kpis(H + "ROA (%) 1.10 1.12 1.15\nROE (%) 15.0 15.5 16.2\n")
    assert got.get(("roe", "Q2 FY27")) == 16.2 and BD.READER == "bank-deck-3"
