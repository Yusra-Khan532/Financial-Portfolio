"""Task #923: a block of columns whose dates are followed by a status line ("Unaudited Unaudited"), as Sun Pharma's Sep 2026 filing prints
them, is put back beside the rows (pl.stitch_blocks). Only lines of status words are passed over; any other line still ends the block, and a
row that prints one figure for two columns still leaves the block out (which column is blank is never guessed)."""
from datetime import date

from finlit.resultsread import pl

HEAD = ("Statement of Unaudited Standalone Financial Results\nQuarter ended Half Year ended\nParticulars 30.09.2026 30.06. 2026\n"
        "Unaudited Un audited\nRevenue from operations 100.0 90.0\nOther income 10.0 9.0\nTotal income 110.0 99.0\nF\nG\nH\nI\n")


def test_a_status_line_under_the_block_dates_is_passed_over():
    st, cols = pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Unaudited\n80.0 190.0\n8.0 19.0\n88.0 209.0\n")
    assert cols == [date(2026, 9, 30), date(2026, 6, 30), date(2025, 9, 30), date(2026, 9, 30)]
    assert "Revenue from operations 100.0 90.0 80.0 190.0" in st and "Total income 110.0 99.0 88.0 209.0" in st


def test_each_block_may_carry_its_own_status_line_and_ocr_spacing():
    text = (HEAD + "30.09.2025 30.09.2026\nUn audited Unaudited\n80.0 190.0\n8.0 19.0\n88.0 209.0\n"
            "30.09.2025 31.03.2026\nUnaudited Audited\n170.0 400.0\n17.0 40.0\n187.0 440.0\n")
    st, cols = pl.stitch_blocks(text)
    assert len(cols) == 6 and cols[-1] == date(2026, 3, 31)
    assert "Total income 110.0 99.0 88.0 209.0 187.0 440.0" in st


def test_a_line_that_is_not_only_status_words_still_ends_the_block():
    assert pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Refer note 3\n80.0 190.0\n8.0 19.0\n88.0 209.0\n") is None


def test_a_row_with_one_figure_for_two_columns_still_leaves_the_block_out():
    # Sun Pharma's second cause: "315.3" alone in a block of two columns; the block is 2 lines short, so it is not paired, never guessed
    assert pl.stitch_blocks(HEAD + "30.09.2025 30.09.2026\nUnaudited Unaudited\n80.0 190.0\n8.0\n88.0 209.0\n") is None


def test_the_reader_version_moved_so_kept_filings_are_read_again():
    assert pl.READER == "results-pl-4"
