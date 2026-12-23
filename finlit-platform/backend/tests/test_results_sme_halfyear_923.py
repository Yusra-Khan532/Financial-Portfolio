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
        assert store.plan([tab], {"standalone": None, "consolidated": None}) == ([], [])
        res = proof.compare("ABC", [{"link": "x", "filed": "", "tables": [tab]}], {"quarterly": []}, quarters=4)
        assert res["lines"] == []


def test_dates_six_months_apart_without_half_year_words_are_not_read_as_a_half_year_table():
    text = (FIX / "abc_sme_h1fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")
    assert pl.read([text.replace("Half year ended", "Period ended").replace("FOR THE HALF YEAR ENDED", "FOR THE PERIOD ENDED")]) == []


def test_a_quarterly_filing_is_read_as_before():
    (tab,) = pl.read([(FIX / "xyz_q2fy27_standalone_SYNTHETIC.txt").read_text(encoding="utf-8")])
    assert [c["kind"] for c in tab["columns"]] == ["Q", "Q", "Q", "H1", "H1", "FY"]
