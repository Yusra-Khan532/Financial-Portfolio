"""Task #923 step 5: the balance sheet reader (finlit/resultsread/bs.py), on pages of real filings saved as fixtures, plus the rules that keep
a wrong pairing from passing."""
import json
from pathlib import Path

from finlit.resultsread import bs
from finlit.normalize import statements as ST

FIX = Path(__file__).parent / "fixtures" / "results_reader_923"


def _pages(name):
    return json.loads((FIX / name).read_text(encoding="utf-8"))["pages"]


def _crore(row, key):
    return round(row[key] / 1e7, 2)


def test_techm_standalone_one_line_per_label_ties_whole():
    (tab,) = bs.read(_pages("techm_sep2026_stand_bs_page.json"))
    assert tab["basis"] == "standalone" and tab["unit"] == "million"
    assert tab["counts"] == {"kept": 32, "dropped": 0, "labelInferred": 0}
    sep, mar = tab["columns"]
    assert (sep["periodEnd"], mar["periodEnd"]) == ("2026-09-30", "2026-03-31")
    assert all(sep["ties"].values()) and set(sep["ties"]) == {"nca", "ca", "eq", "ncl", "cl", "assets", "equity_liabilities"}
    r = sep["row"]
    assert _crore(r, "assets") == 37317.9 and _crore(r, "equityAndLiabilities") == 37317.9
    assert _crore(r, "tradeReceivablesCurrent") == 12309.7          # billed 61,696 + unbilled 61,401
    assert _crore(r, "liabilities") == 14851.2                      # the two printed totals; the suspense account is not a liability line
    assert _crore(r, "equityCapital") == 490.1 and _crore(r, "reserves") == 20746.2


def test_reliance_labels_and_figures_in_separate_blocks_are_put_back():
    (tab,) = bs.read(_pages("reliance_sep2026_bs_page.json"))
    assert tab["basis"] == "consolidated" and tab["unit"] == "crore"
    assert tab["counts"]["dropped"] == 0 and tab["counts"]["kept"] == 40
    sep, mar = tab["columns"]
    assert all(mar["ties"].values())
    m = dict(mar["row"], date=mar["periodEnd"])
    shown = {k: fn(m) for k, fn in ST.BS_FIELDS.items()}
    # the store's FY26 figures for Reliance, as the site shows them today
    assert shown["total_assets"] == 2178140.0 and shown["borrowings"] == 374421.0 and shown["investments"] == 248332.0
    assert shown["total_equity"] == 904030.0 and shown["minority_interest"] == 181836.0 and shown["total_liabilities"] == 1092274.0
    assert shown["receivables"] == 58491.0 and shown["cash"] == 145977.0 and shown["current_liabilities"] == 541254.0
    assert _crore(sep["row"], "assets") == 2275033.0


def test_tata_consumer_second_column_as_a_block_and_unlabelled_totals():
    (tab,) = bs.read(_pages("tataconsum_sep2026_stand_bs_page.json"))
    assert tab["counts"] == {"kept": 34, "dropped": 0, "labelInferred": 4}
    sep, mar = tab["columns"]
    assert all(sep["ties"].values()) and all(mar["ties"].values())
    assert _crore(sep["row"], "noncurrentAssets") == 17596.56 and _crore(mar["row"], "currentLiabilities") == 3625.06
    assert _crore(sep["row"], "assets") == 22732.87


def test_a_block_of_the_wrong_length_is_not_paired():
    text = "\n".join(["Balance Sheet as at 30 September 2026", "(Rs. in crore)", "As at 30.09.2026 As at 31.03.2026", "ASSETS",
                      "Non-current assets", "Property, plant and equipment", "Investments", "Total non-current assets",
                      "Current assets", "Cash and cash equivalents", "Total current assets", "Total assets",
                      "EQUITY AND LIABILITIES", "Total equity and liabilities",
                      "10", "20", "30", "5", "5", "35"])       # six figures for seven figure lines: one is missing
    assert bs.columnise(text) is None


def test_a_wrong_pairing_fails_the_ties_and_nothing_is_kept():
    lines = ["Balance Sheet as at 30 September 2026", "(Rs. in crore)", "Particulars As at 30.09.2026 As at 31.03.2026", "ASSETS",
             "Non-current assets", "Property, plant and equipment 10.00 9.00", "Investments 20.00 19.00",
             "Total non-current assets 31.00 28.00",            # does not add up: 10 + 20 is 30
             "Current assets", "Cash and cash equivalents 5.00 4.00", "Total current assets 5.00 4.00", "Total assets 36.00 32.00",
             "EQUITY AND LIABILITIES", "Equity", "Equity share capital 1.00 1.00", "Other equity 35.00 31.00", "Total equity 36.00 32.00",
             "Total equity and liabilities 36.00 32.00"]
    tab = bs.read_page("\n".join(lines))
    sep = tab["columns"][0]
    assert sep["ties"]["nca"] is False
    assert "propertyPlantAndEquipment" not in sep["row"] and "noncurrentAssets" not in sep["row"]
    assert any(d["field"] == "propertyPlantAndEquipment" and "does not tie" in d["reason"] for d in tab["dropped"])
    assert sep["row"]["cashAndCashEquivalents"] == 5e7 and sep["row"]["equityCapital"] == 1e7


def test_a_page_without_two_dated_columns_is_not_read():
    assert bs.read_page("Balance Sheet as at 30 September 2026\nTotal assets 10.00\n") is None


def test_running_subtotal_without_the_word_total_is_not_counted_twice():
    rows = [[(1.0, 2)], [(2.0, 2)], [(3.0, 2)], [(4.0, 2)]]          # 1 + 2 = 3 is a subtotal; then 4
    assert [r[0][0] for r in bs._without_running_subtotals(rows, 0)] == [1.0, 2.0, 4.0]
