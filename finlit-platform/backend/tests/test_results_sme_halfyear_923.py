"""Task #923: an SME results filing, made half-yearly (SEBI LODR Reg 33 for SME-listed companies): the half year, the previous half year, the
same half year a year ago, then the year (or the year and the year before, with the March half). Its columns are read as their own period kinds
(H1: six months to 30 September, H2: six months to 31 March, FY), with every tie of the quarterly reader; no column is a quarter (Q), so the
store, the proof and the XBRL check, which take quarters only, are unchanged. The fixtures are SYNTHETIC (the layout C2 found in Rajesh Power's
filing, 544291) until a real kept filing confirms them."""
from pathlib import Path

import pytest

from finlit.resultsread import pl

LAKH = 1e5
FIX = Path(__file__).parent / "fixtures" / "results_reader_923"


def _read(name):
    return pl.read([(FIX / name).read_text(encoding="utf-8")])


def test_a_september_half_year_filing_is_read_as_half_years_and_the_year():
    (tab,) = _read("abc_sme_h1fy27_standalone_SYNTHETIC.txt")
    assert tab["basis"] == "standalone" and tab["unit"] == "lakh"
    assert [(c["periodEnd"], c["kind"]) for c in tab["columns"]] == [("2026-09-30", "H1"), ("2026-03-31", "H2"), ("2025-09-30", "H1"),
                                                                     ("2026-03-31", "FY")]
    h1 = tab["columns"][0]
    assert all(h1["ties"].values()) and {"income", "expenses", "pbt", "pat", "eps"} <= set(h1["ties"])
    assert h1["row"]["revenueFromOperations"] == pytest.approx(6412.35 * LAKH)
    assert h1["row"]["profitBeforeTax"] == pytest.approx(961.70 * LAKH)
    assert h1["row"]["profitLossForPeriod"] == pytest.approx(727.25 * LAKH)
    assert h1["row"]["eps"] == pytest.approx(5.82)
    fy = tab["columns"][3]
    assert fy["row"]["revenueFromOperations"] == pytest.approx(10994.85 * LAKH) and all(fy["ties"].values())
    assert tab["counts"]["dropped"] == 0


def test_a_march_half_year_filing_has_the_year_and_the_year_before():
    (tab,) = _read("abc_sme_h2fy26_standalone_SYNTHETIC.txt")
    assert [(c["periodEnd"], c["kind"]) for c in tab["columns"]] == [("2026-03-31", "H2"), ("2025-09-30", "H1"), ("2025-03-31", "H2"),
                                                                     ("2026-03-31", "FY"), ("2025-03-31", "FY")]
    assert tab["columns"][0]["row"]["exceptionalItemsBeforeTax"] == pytest.approx(-15.00 * LAKH)
    assert all(all(c["ties"].values()) for c in tab["columns"]) and tab["counts"]["dropped"] == 0


def test_no_half_year_column_is_a_quarter_so_what_takes_quarters_is_unchanged():
    from finlit.resultsread import proof, store
    for name in ("abc_sme_h1fy27_standalone_SYNTHETIC.txt", "abc_sme_h2fy26_standalone_SYNTHETIC.txt"):
        (tab,) = _read(name)
        assert not [c for c in tab["columns"] if c["kind"] == "Q"]
        rows, changes = store.plan([tab], {"standalone": None, "consolidated": None})
        assert changes == [] and rows and {r["statement"] for r in rows} == {"pl_halfyear"}      # kept as half years (342), never a quarter
        res = proof.compare("ABC", [{"link": "x", "filed": "", "tables": [tab]}], {"quarterly": []}, quarters=4)
        assert res["lines"] == []


def test_dates_six_months_apart_without_half_year_words_are_not_read_as_a_half_year_table():
    text = (FIX / "abc_sme_h1fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")
    assert pl.read([text.replace("Half year ended", "Period ended").replace("FOR THE HALF YEAR ENDED", "FOR THE PERIOD ENDED")]) == []


def test_a_quarterly_filing_is_read_as_before():
    (tab,) = pl.read([(FIX / "xyz_q2fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")])
    assert [c["kind"] for c in tab["columns"]] == ["Q", "Q", "Q", "H1", "H1", "FY"]


# ------------------------------------------------------------------------------------------------ the real layout (Rajesh Power, 544291)
import json  # noqa: E402

RP = json.loads((FIX / "rajeshpower_h1fy27_stand_LAYOUT_FIXTURE.json").read_text(encoding="utf-8"))


def test_the_real_sme_scan_is_read_its_garbled_figures_dropped_never_guessed():
    """Rajesh Power's own published H1 FY27 results (a scan with a text layer, as pypdf gives it): the mixed head ("September [ March 31,2026
    ..." over "30,2026 30,2025"), the column rules and the misread serials and words are read; every figure kept ties the filing's totals."""
    (tab,) = pl.read(RP["pages"])
    assert tab["basis"] == "standalone" and tab["unit"] == "lakh"
    assert [(c["periodEnd"], c["kind"]) for c in tab["columns"]] == [("2026-09-30", "H1"), ("2026-03-31", "H2"), ("2025-09-30", "H1"),
                                                                     ("2026-03-31", "FY")]
    h1 = tab["columns"][0]
    assert {k for k, ok in h1["ties"].items() if ok} >= {"income", "expenses", "before_exc", "pbt"}
    assert h1["row"]["revenueFromOperations"] == pytest.approx(92926.09 * LAKH)
    assert h1["row"]["income"] == pytest.approx(93201.20 * LAKH)
    assert h1["row"]["expenses"] == pytest.approx(82646.89 * LAKH)
    assert h1["row"]["profitBeforeTax"] == pytest.approx(10554.31 * LAKH)
    assert h1["row"]["costOfMaterialsConsumed"] == pytest.approx(74864.61 * LAKH)
    # the scan's garbled figures (2,243.28 read "224328", 225.53 read "22553") are dropped with their reason
    dropped = {(d["column"], d["kind"], d["field"]): d["reason"] for d in tab["dropped"]}
    assert dropped[("2026-03-31", "H2", "employeeBenefitExpense")].startswith("does not tie")
    assert dropped[("2025-09-30", "H1", "otherIncome")].startswith("does not tie")
    assert all(v is None or abs(v) < 2e5 * LAKH for c in tab["columns"] for v in c["row"].values() if not isinstance(v, str))


def test_a_mixed_month_head_takes_the_missing_days_in_order_from_the_line_below():
    head = "Particulars Half Year ended Year ended\nSeptember [ March 31,2026 September | March 31,2026\n30,2026 30,2025\n"
    assert [d.isoformat() for _, d in sorted(pl.mixed_month_dates(head), key=lambda x: x[0])][:2] == ["2026-03-31", "2026-03-31"]
    assert [d.isoformat() for _, d in pl.mixed_month_dates(head)] == ["2026-09-30", "2026-03-31", "2025-09-30", "2026-03-31"]
    assert pl.mixed_month_dates(head.replace("30,2026 30,2025", "30,2026")) == []          # a month left without its day: none


def test_column_rules_and_misread_words_are_taken_out_without_touching_a_digit():
    line = "Changes in inventories 224.40 (3636.74)|  (2.573.06) (6,209.80)\nW |Profit/(ioss) before tax 1,234.50 | 99.10\n"
    out = pl._rules_out(line)
    assert "(3636.74) " in out and "|" not in out and "Profit/(loss) before tax 1,234.50" in out
    assert [c for c in out if c.isdigit()] == [c for c in line if c.isdigit()]
