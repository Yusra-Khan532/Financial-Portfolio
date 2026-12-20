"""Task #789 (found by the odd A3 session, 18 Dec 2026, measured on /api/stocks/SGMART/financials): SG Mart's yearly results run FY19, then FY24,
FY25 and FY26; growth rates counted back by position ("five years back") reached FY19 across four missing years. A yearly table now holds only the
latest unbroken run of years; a moved year end is not a gap."""
from finlit.normalize import statements


def _y(end, revenue):
    return {"period_end": end, "revenue": revenue}


def test_a_yearly_table_holds_only_the_latest_unbroken_run_of_years():
    rows = [_y("2019-03-31", 50.0), _y("2024-03-31", 2000.0), _y("2025-03-31", 3000.0), _y("2026-03-31", 4000.0)]
    assert [r["period_end"] for r in statements.unbroken(rows)] == ["2024-03-31", "2025-03-31", "2026-03-31"]


def test_a_moved_year_end_and_an_unbroken_run_are_unchanged():
    gillette = [_y("2023-06-30", 1.0), _y("2024-06-30", 1.0), _y("2025-03-31", 1.0), _y("2026-03-31", 1.0)]    # June to March: nine months
    siemens = [_y("2024-09-30", 1.0), _y("2025-09-30", 1.0), _y("2026-03-31", 1.0)]                          # six months
    plain = [_y(f"20{y}-03-31", 1.0) for y in range(18, 27)]
    for rows in (gillette, siemens, plain):
        assert statements.unbroken(rows) == rows
