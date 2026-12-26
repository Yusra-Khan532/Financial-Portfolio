"""Task #923 (A13's question, 24 Dec): a line counts as nil only when the filing prints it as nil, zero or "-"; an absent line is a gap. Finance
costs, depreciation, purchases of stock-in-trade and changes in inventories printed "-" or "NIL" are kept as 0.0 when the column's ties hold
(FinEdge's own rows hold 0 there too); a line the filing does not print stays absent."""
from pathlib import Path

import pytest

from finlit.resultsread import pl

CR = 1e7
TEXT = (Path(__file__).parent / "fixtures" / "results_reader_923" / "xyz_q2fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")
PURCH = "    (b) Purchases of stock-in-trade    120.10       110.35        98.40        230.45       190.20       395.60\n"
OTHER = "    (g) Other expenses                 780.35       720.10       690.25      1,500.45     1,360.85     2,780.30\n"
OTHER_WITH_PURCH = "    (g) Other expenses                 900.45       830.45       788.65      1,730.90     1,551.05     3,175.90\n"   # the totals unchanged


def _q(text):
    (tab,) = pl.read([text])
    return tab["columns"][0]


@pytest.mark.parametrize("nil", ["-", "NIL", "Nil"])
def test_purchases_printed_as_nil_are_kept_as_zero(nil):
    assert PURCH in TEXT and OTHER in TEXT
    text = TEXT.replace(PURCH, "    (b) Purchases of stock-in-trade " + "   ".join([nil] * 6) + "\n").replace(OTHER, OTHER_WITH_PURCH)
    q = _q(text)
    assert q["ties"]["expenses"] is True
    assert q["row"]["purchasesOfStockInTrade"] == 0.0
    assert q["row"]["otherExpenses"] == pytest.approx(900.45 * CR)


def test_finance_depreciation_and_inventories_printed_as_dash_are_kept_as_zero():
    fin = "    (e) Finance costs                   55.30        52.10        60.75        107.40       121.30       238.90\n"
    dep_lab = "    (f) Depreciation and amortisation expense\n"
    dep = "                                       145.60       142.30       135.20        287.90       268.40       545.10\n"
    inv = "                                       (45.20)       30.15       (12.30)       (15.05)      (20.10)      (35.40)\n"
    assert fin in TEXT and dep_lab + dep in TEXT and inv in TEXT
    # the three lines' amounts moved into other expenses, so every total still ties
    moved = [55.30 + 145.60 - 45.20, 52.10 + 142.30 + 30.15, 60.75 + 135.20 - 12.30, 107.40 + 287.90 - 15.05, 121.30 + 268.40 - 20.10,
             238.90 + 545.10 - 35.40]
    base = [780.35, 720.10, 690.25, 1500.45, 1360.85, 2780.30]
    new_other = "    (g) Other expenses " + " ".join(f"{b + m:,.2f}" for b, m in zip(base, moved)) + "\n"
    dash6 = "   ".join(["-"] * 6)
    text = (TEXT.replace(fin, f"    (e) Finance costs {dash6}\n").replace(dep_lab + dep, f"    (f) Depreciation and amortisation expense {dash6}\n")
            .replace(inv, f"                                       {dash6}\n").replace(OTHER, new_other))
    q = _q(text)
    assert q["ties"]["expenses"] is True
    assert q["row"]["financeCosts"] == 0.0 and q["row"]["depreciationAndAmortisation"] == 0.0 and q["row"]["changesInInventories"] == 0.0


def test_a_line_the_filing_does_not_print_stays_a_gap():
    q = _q(TEXT.replace(PURCH, "").replace(OTHER, OTHER_WITH_PURCH))
    assert q["ties"]["expenses"] is True and "purchasesOfStockInTrade" not in q["row"]


def test_a_nil_whose_column_does_not_tie_is_not_kept():
    text = TEXT.replace(PURCH, "    (b) Purchases of stock-in-trade " + "   ".join(["-"] * 6) + "\n")    # 120.10 now missing from the sum
    q = _q(text)
    assert q["ties"]["expenses"] is False and "purchasesOfStockInTrade" not in q["row"]


def test_the_reader_version_moved():
    assert pl.READER == "results-pl-4"   # 3: this change; 4: the block status line (test_results_block_status_923)
