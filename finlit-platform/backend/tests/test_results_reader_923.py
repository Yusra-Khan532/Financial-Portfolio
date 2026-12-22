"""Task #923 (RESULTS-READER): the profit and loss of a results filing read by rules, every figure tied to the filing's own totals."""
import json
from pathlib import Path

import pytest

from finlit.normalize import statements
from finlit.resultsread import pl

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"
CR, LAKH = 1e7, 1e5


def _text(name):
    return (FIX / name).read_text(encoding="utf-8")


def _lt():
    return json.loads((FIX / "lt_sep2026_pages.json").read_text(encoding="utf-8"))["pages"]


def _by_basis(tables):
    return {t["basis"]: t for t in tables}


# ------------------------------------------------------------------------------------------------ pieces
@pytest.mark.parametrize("head,unit", [
    ("(₹ in crore, except per share data)", "crore"), ("Crore\nYear ended", "crore"), ("(Rs. in lakhs)", "lakh"), ("Rs. in Lacs", "lakh"),
    ("(₹ in million)", "million"), ("Amount in ₹ '000", "thousand"), ("₹ Cr.", "crore"), ("(Amount in ₹)\n", "rupee"),
])
def test_the_unit_is_read_from_the_head(head, unit):
    assert pl.unit_of(head)[1] == unit


def test_no_unit_is_no_unit():
    assert pl.unit_of("STATEMENT OF RESULTS FOR THE QUARTER") is None


def test_a_row_splits_into_label_and_figures():
    assert pl.split_row("(c) Changes in inventories (45.20) 30.15 -") == ("(c) Changes in inventories", ["(45.20)", "30.15", "-"])
    # "(refer note 4)" is part of the label: its "4)" is not a figure
    assert pl.split_row("4 Exceptional items (refer note 4) (25.00) - 40.00") == ("4 Exceptional items (refer note 4)", ["(25.00)", "-", "40.00"])
    assert pl.split_row("Revenue from operations 5,10,230.00 4,75,120.00")[1] == ["5,10,230.00", "4,75,120.00"]


def test_printed_figures_become_values():
    assert pl.value_of("(45.20)") == (-45.2, 2)
    assert pl.value_of("5,10,230.00") == (510230.0, 2)
    assert pl.value_of("-") == (None, 0)
    assert pl.value_of("NIL") == (None, 0)
    assert pl.value_of("1,234") == (1234.0, 0)


@pytest.mark.parametrize("label,key", [
    ("(a) Revenue from operations", "revenue"), ("b) Other income (net)", "other_income"), ("Total income (1+2)", "total_income"),
    ("Total comprehensive income (7+8)", None), ("e) Finance costs", "finance"),
    ("b) Finance cost of financial services business and finance lease activity", None),
    ("Depreciation, amortisation, impairment and obsolescence", "depreciation"), ("Total expenses", "total_expenses"),
    ("3 Profit before exceptional items and tax (1-2)", "pre_exc"), ("4 Exceptional items (loss)", "exceptional"),
    ("5 Profit/(loss) before tax (3+4)", "pbt"), ("Total tax expense", "tax_total"), ("(a) Current tax", "tax_current"),
    ("7 Net profit/(loss) after tax (5-6)", "pat"), ("Net profit for the period (5-6)", "pat"),
    ("Profit for the period from continuing operations", "pat_cont"), ("Profit from discontinued operations after tax", "discontinued"),
    ("Attributable to: Owners of the Company", "owners"), ("Non-controlling interests", "nci"),
    ("8 Share in profit/(loss) after tax of joint ventures/associates (net)", "associates"),
    ("Share of profit of associates and joint ventures", "associates"),
    ("10 Paid-up equity share capital (face value of share: 2 each)", "capital"), ("(a) Basic EPS ( )", "eps_basic"),
    ("(b) Diluted (₹)", "eps_diluted"), ("Basic and diluted (Rs.)", "eps_basic"),
    ("Items that will not be reclassified to profit or loss", None), ("Other comprehensive income", None), ("Other equity", None),
])
def test_labels_are_classified(label, key):
    assert pl.classify(label) == key


def test_the_face_value_is_read_without_the_rupee_sign():
    assert pl.face_value("Paid-up equity share capital (face value of share:  2 each)") == 2.0
    assert pl.face_value("(Face value of ₹ 10 each)") == 10.0
    assert pl.face_value("equity shares of Rs. 5 each") == 5.0


def test_column_dates_split_across_lines_are_paired():
    head = "Year ended\nSeptember 30, June 30, September 30, September 30, September 30, March 31,\n2026\n[Reviewed]\n2026\n[Reviewed]\n2025\n" \
           "[Reviewed]\n2026\n[Reviewed]\n2025\n[Reviewed]\n2026\n[Audited]\n"
    got = [d.isoformat() for _, d in pl.split_dates(head)]
    assert got == ["2026-09-30", "2026-06-30", "2025-09-30", "2026-09-30", "2025-09-30", "2026-03-31"]
    assert pl.split_dates("September 30, June 30, March 31,\n2026 2025\n") == []      # counts differ: never guessed


# ------------------------------------------------------------------------------------------------ synthetic tables
def test_a_standalone_table_ties_in_every_column():
    (tab,) = pl.read([_text("xyz_q2fy27_standalone_SYNTHETIC.txt")])
    assert tab["basis"] == "standalone" and tab["unit"] == "crore" and tab["faceValue"] == 10.0
    assert [c["kind"] for c in tab["columns"]] == ["Q", "Q", "Q", "H1", "H1", "FY"]
    assert tab["counts"]["dropped"] == 0 and not tab["dropped"]
    for col in tab["columns"]:
        assert all(col["ties"].values()), col["ties"]
    q = tab["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(4512.30 * CR)
    assert q["expenses"] == pytest.approx(3776.80 * CR)
    assert q["exceptionalItemsBeforeTax"] == pytest.approx(-25.0 * CR)
    assert q["changesInInventories"] == pytest.approx(-45.20 * CR)
    assert q["profitLossForPeriod"] == q["profitOrLossAttributableToOwners"] == pytest.approx(595.35 * CR)
    assert q["eps"] == 23.81 and q["dilutedEps"] == 23.79 and q["shares"] == 250_000_000
    # a column printed "-" for the exceptional items holds 0, as FinEdge stores it
    assert tab["columns"][1]["row"]["exceptionalItemsBeforeTax"] == 0.0


def test_a_consolidated_table_in_lakhs_ties_owners_and_associates():
    (tab,) = pl.read([_text("xyz_q2fy27_consolidated_SYNTHETIC.txt")])
    assert tab["basis"] == "consolidated" and tab["unit"] == "lakh"
    q = tab["columns"][0]
    assert q["ties"] == {"income": True, "expenses": True, "pbt": True, "pat": True, "owners": True, "eps": True}
    assert q["row"]["revenueFromOperations"] == pytest.approx(510230.00 * LAKH)
    assert q["row"]["profitOrLossOfAssociates"] == pytest.approx(1200.00 * LAKH)
    assert q["row"]["profitOrLossAttributableToOwners"] == pytest.approx(65100.00 * LAKH)
    assert q["row"]["taxExpense"] == pytest.approx(22400.00 * LAKH)          # current + deferred: no total line printed
    assert q["row"]["eps"] == 26.04


def test_a_figure_that_does_not_tie_is_dropped_with_its_reason():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("(a) Revenue from operations      4,512.30", "(a) Revenue from operations      4,521.30")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["income"] is False
    assert "revenueFromOperations" not in col["row"] and "otherIncome" not in col["row"]
    assert col["row"]["income"] == pytest.approx(4597.50 * CR)       # the total still holds against the expenses and the profit
    dropped = {d["field"]: d["reason"] for d in tab["dropped"] if d["column"] == "2026-09-30"}
    assert dropped == {"revenueFromOperations": "does not tie (income)", "otherIncome": "does not tie (income)"}
    assert tab["counts"]["dropped"] == 2
    assert all(all(c["ties"].values()) for c in tab["columns"][1:])   # the other columns are untouched


def test_a_profit_that_does_not_tie_is_dropped_and_the_eps_never_vouches_for_it():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("Net profit for the period (5-6)    595.35", "Net profit for the period (5-6)    605.35")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["pat"] is False and col["ties"]["eps"] is True     # 605.35 / 25 crore shares is within 3% of 23.81
    assert "profitLossForPeriod" not in col["row"] and "profitOrLossAttributableToOwners" not in col["row"]
    assert col["row"]["profitBeforeTax"] == pytest.approx(795.70 * CR)   # held by its own tie
    assert {d["field"]: d["reason"] for d in tab["dropped"]} == {"profitLossForPeriod": "does not tie (pat)"}


def test_a_column_whose_totals_contradict_each_other_is_dropped_whole():
    # tax raised by 1,000 lakh in its lines and in a printed total: the tax tie holds, profit before tax holds, profit for the period holds
    # against the owners' and minorities' shares, yet profit before tax - tax is not profit for the period: the column is inconsistent
    text = _text("xyz_q2fy27_consolidated_SYNTHETIC.txt").replace(
        "Current tax  21,500.00", "Current tax  22,500.00").replace(
        "Deferred tax  900.00  700.00  400.00  1,600.00  900.00  2,300.00",
        "Deferred tax  900.00  700.00  400.00  1,600.00  900.00  2,300.00\nTotal tax expense  23,400.00  19,700.00  17,200.00  42,100.00  33,300.00  72,400.00")
    (tab,) = pl.read([text])
    col = tab["columns"][0]
    assert col["ties"]["tax"] is True and col["ties"]["pat"] is False and col["ties"]["owners"] is True
    assert col["row"] == {}
    assert all("inconsistent" in d["reason"] for d in tab["dropped"] if d["column"] == "2026-09-30")
    assert all(all(c["ties"].values()) for c in tab["columns"][1:])


def test_a_row_that_cannot_be_read_does_not_fail_the_ties_it_is_in():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace(
        "4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -        40.00",
        "4   Exceptional items (refer note 4)   (25.00)          -            -         (25.00)          -")
    (tab,) = pl.read([text])
    assert tab["notRead"] == ["exceptional: 5 figures for 6 columns"]
    col = tab["columns"][0]
    assert "pbt" not in col["ties"]                                  # not run: the exceptional items could not be read
    assert col["row"]["revenueFromOperations"] == pytest.approx(4512.30 * CR)
    assert col["row"]["profitLossForPeriod"] == pytest.approx(595.35 * CR)


def test_a_table_without_a_unit_keeps_nothing():
    text = _text("xyz_q2fy27_standalone_SYNTHETIC.txt").replace("(₹ in crore, except per share data)", "")
    (tab,) = pl.read([text])
    assert tab["unit"] is None and tab["columns"] == [] and tab["dropped"][0]["reason"] == "the table states no unit"


def test_a_page_without_a_results_table_is_not_read():
    assert pl.read(["Outcome of board meeting\nThe board approved the results.\n"]) == []


# ------------------------------------------------------------------------------------------------ a real filing (L&T, Sep 2026 quarter)
def test_lt_sep_2026_both_statements_tie_everywhere():
    tabs = _by_basis(pl.read(_lt()))
    assert set(tabs) == {"consolidated", "standalone"}
    assert tabs["consolidated"]["page"] == 1 and tabs["standalone"]["page"] == 6
    for tab in tabs.values():
        assert tab["unit"] == "crore" and tab["faceValue"] == 2.0
        assert tab["counts"]["dropped"] == 0
        assert [c["periodEnd"] for c in tab["columns"]] == ["2026-09-30", "2026-06-30", "2025-09-30", "2026-09-30", "2025-09-30", "2026-03-31"]
        for col in tab["columns"]:
            assert all(col["ties"].values()), (tab["basis"], col["periodEnd"], col["ties"])


def test_lt_consolidated_figures_are_the_filings():
    con = _by_basis(pl.read(_lt()))["consolidated"]
    q = con["columns"][0]["row"]
    assert q["revenueFromOperations"] == pytest.approx(78749.94 * CR)
    assert q["income"] == pytest.approx(81056.20 * CR)
    assert q["expenses"] == pytest.approx(73415.14 * CR)
    assert q["financeCosts"] == pytest.approx(472.94 * CR)            # not the financial services business's finance cost
    assert q["profitBeforeTax"] == pytest.approx(7641.06 * CR)
    assert q["profitOrLossOfAssociates"] == pytest.approx(34.00 * CR)
    assert q["profitLossForPeriod"] == pytest.approx(5949.15 * CR)    # after the share of JVs (the row whose label the PDF lost)
    assert q["profitOrLossAttributableToOwners"] == pytest.approx(5202.10 * CR)
    assert q["nonControllingInterests"] == pytest.approx(747.05 * CR)
    assert q["eps"] == 37.81
    fy = con["columns"][5]
    assert fy["kind"] == "FY" and fy["row"]["exceptionalItemsBeforeTax"] == pytest.approx(-1722.44 * CR)


def test_lt_standalone_year_ago_loss_reads_with_its_sign():
    sa = _by_basis(pl.read(_lt()))["standalone"]
    ya = sa["columns"][2]["row"]
    assert ya["exceptionalItemsBeforeTax"] == pytest.approx(-5413.00 * CR)
    assert ya["profitBeforeTax"] == pytest.approx(-2981.77 * CR)
    assert ya["profitLossForPeriod"] == pytest.approx(-3591.17 * CR)
    assert ya["eps"] == -26.11


def test_quarter_rows_feed_the_sites_own_normalisation():
    rows = pl.quarter_rows(pl.read(_lt()))
    assert [r["period_end"] for r in rows["consolidated"]] == [20260930, 20260630, 20250930]
    table = statements.profit_and_loss(rows["consolidated"], period="quarterly")
    assert table["unit"] == "Cr"
    i = table["periodEnds"].index("2026-09-30") if "periodEnds" in table else -1
    assert table["rows"]["revenue"][i] == pytest.approx(78749.94)
    assert table["rows"]["net_profit"][i] == pytest.approx(5202.10)
    assert table["rows"]["eps"][i] == pytest.approx(37.81)
