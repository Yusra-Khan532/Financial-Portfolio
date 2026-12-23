"""Shareholding: the year-ago comparison is found by date, and a filing that is all zeros is missing (for #899).

PTC Industries (A3-odd depth pass, #2434): FinEdge sends an off-quarter "Oct 2026" pattern (filed after an allotment) after
"Sep 2026", so "four columns back" was Dec 2025, ten months earlier, and the "1 year" change compared the wrong filing.
Venky's: the June 2026 pattern arrives as zeros in every category, which drew a fall to 0% promoters and back.
"""

from finlit.normalize import ownership


def _payload(columns, rows):
    return {"columns": columns, "rows": [{"catagory": cat, "data": dict(zip(columns, vals))} for cat, vals in rows.items()]}


QUARTERS = ["Jun 2025", "Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def test_an_off_quarter_filing_is_compared_with_the_filing_a_year_before_it_not_four_columns_back():
    cols = QUARTERS + ["Oct 2026"]
    out = ownership.shareholding(_payload(cols, {
        "Indian": [59.75, 59.75, 59.72, 59.72, 59.72, 59.68, 56.46],
        "Institutions Foreign": [3.39, 3.41, 3.86, 3.96, 3.95, 4.24, 8.39],
    }))
    assert out["asOf"] == "Oct 2026"
    assert out["comparedWith"] == "Sep 2025"            # the newest filing on or before Oct 2025, not Dec 2025
    latest = {x["key"]: x for x in out["latest"]}
    assert latest["promoters"]["change1yPts"] == round(56.46 - 59.75, 2)
    assert latest["fii"]["change1yPts"] == round(8.39 - 3.41, 2)


def test_quarterly_history_still_compares_with_four_quarters_back():
    out = ownership.shareholding(_payload(QUARTERS, {"Indian": [50, 51, 52, 53, 54, 55]}))
    assert out["comparedWith"] == "Sep 2025"
    assert out["latest"][0]["change1yPts"] == 4


def test_a_missing_quarter_does_not_push_the_comparison_further_back():
    cols = ["Jun 2025", "Sep 2025", "Mar 2026", "Jun 2026", "Sep 2026"]          # Dec 2025 never sent
    out = ownership.shareholding(_payload(cols, {"Indian": [50, 51, 53, 54, 55]}))
    assert out["comparedWith"] == "Sep 2025"            # four columns back would be Jun 2025, fifteen months earlier
    assert out["latest"][0]["change1yPts"] == 4


def test_no_filing_near_a_year_before_means_no_year_change():
    cols = ["Mar 2024", "Jun 2026", "Sep 2026"]
    out = ownership.shareholding(_payload(cols, {"Indian": [40, 54, 55]}))
    assert out["comparedWith"] is None
    assert out["latest"][0]["change1yPts"] is None


def test_a_filing_of_zeros_in_every_category_is_missing_not_zero_percent():
    out = ownership.shareholding(_payload(QUARTERS, {
        "Indian": [56.11, 56.11, 56.11, 56.11, 0.0, 56.11],
        "Institutions Foreign": [1.35, 1.3, 1.4, 1.14, 0.0, 2.02],
        "Non Institutions": [42.37, 42.44, 42.34, 42.62, 0.0, 41.74],
    }))
    assert out["series"]["promoters"][4] is None and out["series"]["fii"][4] is None and out["series"]["public"][4] is None
    assert out["series"]["promoters"][3] == 56.11 and out["series"]["promoters"][5] == 56.11
    assert out["asOf"] == "Sep 2026" and out["comparedWith"] == "Sep 2025"


def test_a_zero_filing_at_the_end_is_not_the_latest():
    out = ownership.shareholding(_payload(QUARTERS, {
        "Indian": [56.0, 56.0, 56.0, 56.0, 56.0, 0.0],
        "Non Institutions": [44.0, 44.0, 44.0, 44.0, 44.0, 0.0],
    }))
    assert out["asOf"] == "Jun 2026" and out["periods"][-1] == "Jun 2026"
    assert out["comparedWith"] == "Jun 2025"
    assert out["latest"][0]["value"] == 56.0 and out["latest"][0]["change1yPts"] == 0


def test_a_single_zero_category_inside_a_real_filing_stays_zero():
    out = ownership.shareholding(_payload(QUARTERS, {
        "Indian": [60, 60, 60, 60, 60, 60],
        "Institutions Foreign": [0.0, 0.0, 0.0, 0.0, 1.0, 0.0],      # FIIs really sold out in Sep 2026
        "Non Institutions": [40, 40, 40, 40, 39, 40],
    }))
    assert out["series"]["fii"][5] == 0.0
    assert out["latest"][1]["change1yPts"] == 0.0
