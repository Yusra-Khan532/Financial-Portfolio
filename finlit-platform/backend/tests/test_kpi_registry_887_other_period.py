"""Task #887 (the coordinator, 27 Dec 2026): a figure of another period (LTM, TTM, trailing or rolling twelve months, YTD, nine months, half
year) is never kept or shown in a quarter's cell: where a reader keeps it, and at the one door (service._figure_withdrawn). Found when a
withdrawal uncovered an AI-read "LTM DEAL WINS … 4,270" shown as a quarter's deal wins. Made-up lines."""
from __future__ import annotations

import asyncio
from datetime import date

import pytest

from finlit.kpireg import deck_more as DM
from finlit.kpireg import deck_results as DR
from finlit.kpireg import service as S
from finlit.kpireg.periods import other_period

F = date(2026, 11, 20)
HEAD = "Particulars Q2FY26 Q3FY26 Q4FY26 Q1FY27 Q2FY27\n"


@pytest.mark.parametrize("text,kpi,caught", [
    ("LTM DEAL WINS, $ MILLION", "deal_wins", True), ("H1 FY27 order inflow", "order_inflow", True), ("9M volume", "volume", True),
    ("Revenue year to date", "us_revenue", True), ("a trailing 12-month average price", "realisation", True), ("Credit cost (H1, annualised)", "credit_cost", True),
    # near misses: never caught
    ("in the first half of the quarter revenue", "us_revenue", False), ("H1N1 vaccine sales", "us_revenue", False), ("FY27 guidance order inflow", "order_inflow", False),
    ("rolling stock orders", "order_inflow", False), ("Return on Assets (annualised)", "roa", False), ("Return on Assets (not annualised)", "roa", False),
    ("Return on Assets (not annualised for quarters/half year)", "roa", False), ("Attrition (LTM)", "attrition", False), ("Book to bill (TTM revenue)", "book_to_bill", False),
])
def test_the_period_words_and_their_near_misses(text, kpi, caught):
    assert bool(other_period(text, kpi)) is caught, text


def test_a_twelve_months_figure_never_stands_in_a_quarters_cell_where_the_reader_keeps_it():
    vals, checks = DR.read_it([HEAD + "LTM DEAL WINS, $ MILLION 3,168 3,518 3,794 4,063 4,270\n"], F)
    assert not any(v["kpi"] == "deal_wins" for v in vals) and checks.get("deal_wins: another period (LTM)") == 1
    # the same row under a table title that names the period
    vals, _ = DR.read_it(["Deal wins - trailing twelve months ($ million)\n" + HEAD + "Total contract value 3,168 3,518 3,794 4,063 4,270\n"], F)
    assert not any(v["kpi"] == "deal_wins" for v in vals), vals
    # a half-year read in a sentence is never the quarter's
    vals, _ = DM.reader_for("capgoods")(["H1 FY27 order inflow stood at Rs 12,400 crore."], F)
    assert not any(v["kpi"] == "order_inflow" for v in vals), vals


def test_a_quarters_figure_beside_half_year_columns_still_reads_and_attrition_says_last_twelve_months():
    vals, _ = DR.read_it(["Particulars Q2FY26 Q1FY27 Q2FY27 H1FY26 H1FY27\nTotal contract value ($ mn) 2,100 2,350 2,600 4,000 4,950\n"], F)
    got = {(v["kpi"], v["period"]): v["value"] for v in vals}
    assert got.get(("deal_wins", "Q2 FY27")) == 2600, got
    vals, _ = DR.read_it([HEAD + "Attrition (LTM) 13.0% 12.8% 12.5% 12.3% 12.1%\n"], F)
    att = [v for v in vals if v["kpi"] == "attrition" and v["period"] == "Q2 FY27"]
    assert att and att[0]["value"] == 12.1 and "last twelve months" in att[0]["basis"], vals


def test_at_the_door_a_hidden_row_naming_another_period_is_never_shown_on_either_path():
    row = {"symbol": "TECHM", "kpi": "deal_wins", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 4270.0, "reader": "x",
           "link": "https://x/t.pdf", "quote": "LTM DEAL WINS, $ MILLION 3,168 3,518 3,794 4,063 4,270"}
    keep, gone = S.withdraw([row, dict(row, quote="Total contract value 2,600", value=2600.0)])
    assert [r["value"] for r in keep] == [2600.0] and gone == [("deal_wins", "https://x/t.pdf")]
    from finlit.ask import kpis as K
    base = {"industry": "it", "unit": "usd_mn", "unit_std": "usd_mn", "source": "filing", "link": "https://x/t.pdf", "kind": "Investor presentation",
            "filed": date(2026, 12, 7), "page": 34, "symbol": "TECHM", "measure": "deal_wins"}
    rows = [dict(base, period="Q2 FY27", period_end=date(2026, 9, 30), value=4270.0, value_std=4270.0, quote="LTM DEAL WINS, $ MILLION 4,063 4,270"),
            dict(base, period="Q1 FY27", period_end=date(2026, 6, 30), value=2350.0, value_std=2350.0, quote="Total contract value 2,350")]

    class Conn:
        async def fetch(self, sql, *args):
            return rows if "FROM company_kpis" in sql else []
    co = asyncio.run(K.for_company(Conn(), "TECHM"))
    assert [v["value"] for m in co["measures"] for v in m["values"] if m["measure"] == "deal_wins"] == [2350.0]
