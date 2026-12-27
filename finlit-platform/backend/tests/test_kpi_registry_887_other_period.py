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
from finlit.kpireg.periods import label_of, other_period

F = date(2026, 11, 20)
HEAD = "Particulars Q2FY26 Q3FY26 Q4FY26 Q1FY27 Q2FY27\n"


# whole lines, through label_of (the coordinator's lines, 27 Dec): the label ends at the first FIGURE, names with a digit read past
@pytest.mark.parametrize("line,kpi", [
    ("Last 12 months deal wins 4,270", "deal_wins"), ("Trailing 12-month deal wins 4,270", "deal_wins"), ("9M FY27 order inflow 12,300", "order_inflow"),
    ("H1 FY27 order inflow (₹ cr) 12,300 9,800", "order_inflow"), ("Order inflow H1 FY27 12,300", "order_inflow"), ("Order inflow (6 months) 12,300", "order_inflow"),
    ("2W volumes, YTD 1,200", "vol_2w"), ("Attrition H1 12.1%", "attrition"), ("LTM DEAL WINS, $ MILLION 3,168 3,518 3,794 4,063 4,270", "deal_wins"),
    ("Revenue for the full year FY26 1,200", "us_revenue"), ("FY26 order inflow 45,000", "order_inflow"), ("Credit cost (H1, annualised) 1.2%", "credit_cost"),
    ("a trailing 12-month average price of Rs 5,400", "realisation"), ("FY27 guidance order inflow 50,000", "order_inflow"),
    # the coordinator's five of 27 Dec 04:05Z: a name of digit + letters (5G) read past, 1H/2H like H1/H2, a span of months longer than three,
    # cumulative for a flow measure
    ("5G order inflow YTD 1,300", "order_inflow"), ("TCV of deals won in 1H FY27 2,000", "deal_wins"), ("Deal wins 2H 2,000", "deal_wins"),
    ("April-September order inflow 900", "order_inflow"), ("Apr-Sep 2026 inflow 900", "order_inflow"), ("April to December order inflow 900", "order_inflow"),
    ("Cumulative order inflow 900", "order_inflow"),
    # still caught beside the quarter tokens: a full year named as the figure's own
    ("Revenue for the year FY26 1,200", "us_revenue"), ("Q2 FY27 and FY26 order inflow 45,000", "order_inflow"),
    # the coordinator's of 06:54Z: nine months, six or twelve months, YTD with an FY tail (with or without a space, hyphen or apostrophe), and a
    # span of quarters
    ("Average for 9MFY27 30", "realisation"), ("Order inflow 9MFY27 12,000", "order_inflow"), ("Order inflow 9M-FY27 12,000", "order_inflow"),
    ("Order inflow 9M'FY27 12,000", "order_inflow"), ("YTDFY27 order inflow 900", "order_inflow"), ("6MFY27 order inflow 900", "order_inflow"),
    ("12M FY27 deal wins 900", "deal_wins"), ("Q1 to Q3 FY27 order inflow 900", "order_inflow"), ("Q1-Q3FY27 order inflow 900", "order_inflow"),
    ("1Q-3Q FY27 inflow 900", "order_inflow"),
])
def test_a_line_naming_another_period_is_caught_through_its_label(line, kpi):
    assert other_period(label_of(line), kpi), (line, label_of(line))


@pytest.mark.parametrize("line,kpi", [
    ("NIM (annualised) 3.45", "nim"), ("Attrition (last 12 months) 12.1%", "attrition"), ("2W volumes 1,200", "vol_2w"), ("Q2 FY27 revenue 1,200", "us_revenue"),
    ("Order book as on 30 Sep 2026 4,10,000", "order_book"), ("Order book FY26 4,10,000", "order_book"), ("Gross Stage 3 % 3.25% 3.29%", "gnpa"),
    ("CET 1 ratio 13.1", "cet1"), ("in the first half of the quarter revenue 1,200", "us_revenue"), ("H1N1 vaccine sales 300", "us_revenue"),
    ("rolling stock orders 12,000", "order_inflow"), ("Return on Assets (not annualised for quarters/half year) (0.24%)", "roa"),
    ("Return on Assets (annualised) 1.02", "roa"), ("Book to bill (TTM revenue) 3.1", "book_to_bill"), ("Total contract value 2,600", "deal_wins"),
    # one near miss for each of the five: a 5G figure of the quarter, a quarter's TCV, a quarter's span of months, a KPI the registry defines
    # as cumulative or held at a date
    ("5G order inflow 1,300", "order_inflow"), ("TCV of deals won in Q2 FY27 2,000", "deal_wins"), ("July-September order inflow 900", "order_inflow"),
    ("Jul-Sep 2026 inflow 900", "order_inflow"), ("Cumulative ANDAs filed 520", "anda_filed"), ("Cumulative order book 4,10,000", "order_book"),
    # the coordinator's five of 05:14Z: a word that only begins with a month's letters is no month
    ("EBITDA margin – decrease 18.2%", "ebitda_margin"), ("Market to decline 1,200", "us_revenue"), ("Marine – Separate segment 300", "revenue"),
    ("Maybe to December 1,200", "order_inflow"), ("Janitorial – Decline 40", "revenue"),
    # the coordinator's four of 06:50Z: a quarter's name is one token, whatever joins Q2 and FY; a year named only to compare with
    ("2Q FY27 order inflow 1,200", "order_inflow"), ("Q2'FY27 deal wins 1,200", "deal_wins"), ("Q2-FY27 deal wins 1,200", "deal_wins"),
    ("Order inflow (vs FY26 average) 1,200", "order_inflow"), ("Q2/FY27 deal wins 900", "deal_wins"), ("2QFY27 order inflow 900", "order_inflow"),
    ("Q2'27 order inflow 900", "order_inflow"), ("Order inflow, up 12% over FY26 900", "order_inflow"),
    # three months of FY27 is one quarter; a quarter in words; a bare 12M is a unit, never a period
    ("3MFY27 order inflow 900", "order_inflow"), ("Second quarter FY27 order inflow 900", "order_inflow"),
    ("Quarter ended FY27 order inflow 900", "order_inflow"), ("Q2 FY 2026-27 order inflow 900", "order_inflow"), ("2Q27 order inflow 900", "order_inflow"),
    ("Subscribers 12M", "subscribers"), ("Q2-Q2 FY27 order inflow 900", "order_inflow"),
])
def test_a_quarters_line_and_the_near_misses_are_not_caught(line, kpi):
    assert not other_period(label_of(line), kpi), (line, label_of(line), other_period(label_of(line), kpi))


def test_a_head_of_quarter_and_half_year_columns_is_read_apart():
    vals, _ = DM.reader_for("capgoods")(["Particulars Q2 FY27 H1 FY27\nOrder inflow (Rs crore) 5,000 12,300\n"], F)
    got = {(v["kpi"], v["period"]): v["value"] for v in vals}
    assert got.get(("order_inflow", "Q2 FY27")) == 5000 and len([k for k in got if k[0] == "order_inflow"]) == 1, got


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


def test_a_unit_after_a_digit_is_the_figure_never_a_name():
    assert label_of("Revenue 5Cr") == "Revenue " and label_of("Volume 5M tonnes") == "Volume " and label_of("3PL revenue 400") == "3PL revenue "


def test_a_quarter_name_with_a_year_range_or_a_short_year_is_read_past_to_the_figure():
    assert label_of("Q2 FY 2026-27 order inflow 900") == "Q2 FY 2026-27 order inflow "
    assert label_of("2Q27 order inflow 900") == "2Q27 order inflow "
