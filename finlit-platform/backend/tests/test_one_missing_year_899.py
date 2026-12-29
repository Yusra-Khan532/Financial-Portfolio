"""22 Dec 2026 (for #899, the coordinator's decision of 01:37 UTC): NMDC's stored years run FY19 to FY24, then FY26 (the provider holds no FY25).
Under #1841 (task #789: only the latest unbroken run of years) its next rebuild would show FY26 alone: one missing year wiped six years of a
NIFTY 100 company. Now a single missing year is a gap shown blank ("FY25 not in the data"), kept in its place so every growth rate counted back by
position still lands on the right year; the run breaks only at two or more missing years in a row (SG Mart's FY19, then FY24-FY26, still breaks).
A moved year end (Siemens, Gillette) is no gap. NMDC's figures as stored on the live site, read on 22 Dec 2026."""
from finlit.normalize import statements

NMDC_ENDS = ["2019-03-31", "2020-03-31", "2021-03-31", "2022-03-31", "2023-03-31", "2024-03-31", "2026-03-31"]
NMDC_REVENUE = [12152.67, 11699.22, 15370.06, 25881.73, 17666.88, 21307.85, 32070.89]


def _rows(ends, revenue):
    return [{"period_end": e, "rev": r} for e, r in zip(ends, revenue)]


def _pl(rows):
    return statements._table(rows, "yearly", {"revenue": lambda r: r["rev"]}, 10)


def test_nmdc_keeps_its_six_years_with_fy25_blank_and_its_reason():
    t = _pl(_rows(NMDC_ENDS, NMDC_REVENUE))
    assert t["periods"] == ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24", "FY25", "FY26"]
    assert t["periodEnds"][6] == "2025-03-31"
    assert t["rows"]["revenue"] == NMDC_REVENUE[:6] + [None] + NMDC_REVENUE[6:]
    assert t["missing"] == [{"period": "FY25", "periodEnd": "2025-03-31", "reason": "FY25 not in the data"}]


def test_two_or_more_missing_years_still_break_the_run_sg_mart():
    sg = _pl(_rows(["2019-03-31", "2024-03-31", "2025-03-31", "2026-03-31"], [50.0, 2000.0, 3000.0, 4000.0]))
    assert sg["periods"] == ["FY24", "FY25", "FY26"] and "missing" not in sg
    two = _pl(_rows(["2021-03-31", "2022-03-31", "2025-03-31", "2026-03-31"], [1.0, 2.0, 3.0, 4.0]))   # FY23 and FY24 missing
    assert two["periods"] == ["FY25", "FY26"]


def test_a_moved_year_end_is_no_gap():
    for ends in (["2023-06-30", "2024-06-30", "2025-03-31", "2026-03-31"],          # Gillette: June to March, nine months
                 ["2024-09-30", "2025-09-30", "2026-03-31"],                         # Siemens: six months
                 ["2022-03-31", "2023-03-31", "2024-12-31", "2025-12-31"]):          # Cockerill: March to December, a 21-month period
        t = _pl(_rows(ends, [1.0] * len(ends)))
        assert len(t["periods"]) == len(ends) and "missing" not in t and None not in t["rows"]["revenue"]


def test_every_statement_table_of_nmdc_carries_the_same_years():
    bs = statements._table([{"period_end": e, "ta": 100.0 + i} for i, e in enumerate(NMDC_ENDS)], "yearly", {"total_assets": lambda r: r["ta"]}, 10)
    assert bs["periods"] == _pl(_rows(NMDC_ENDS, NMDC_REVENUE))["periods"] and bs["rows"]["total_assets"][6] is None


def test_quarterly_tables_are_unchanged():
    q = statements._table([{"period_end": e, "rev": 1.0} for e in ("2025-06-30", "2025-12-31")], "quarterly", {"revenue": lambda r: r["rev"]}, 12)
    assert q["periods"] == ["Jun 2025", "Dec 2025"] and "missing" not in q
