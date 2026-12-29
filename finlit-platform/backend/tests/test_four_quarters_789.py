"""Task #789 (found by the odd A3 session, 18 Dec 2026, measured on /api/stocks/ALLCARGO/financials): Allcargo's quarters run Sep 2025, Mar 2026,
Jun 2026, Sep 2026 (Dec 2025 is missing), yet the three latest and Sep 2025 were added as "the last four quarters" and gave it a P/E. Four
quarters make a year only when they follow one another; the screener's TTM figures, the nightly Learn figures and the fact builder all ask."""
from finlit.learn import figures
from finlit.normalize.common import consecutive_quarters
from finlit.screener import compute

ALLCARGO = ["2025-06-30", "2025-09-30", "2026-03-31", "2026-06-30", "2026-09-30"]
EVEN = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def test_four_quarters_with_one_skipped_are_not_a_year():
    assert not consecutive_quarters(ALLCARGO) and consecutive_quarters(EVEN)
    assert consecutive_quarters(None) and consecutive_quarters([])           # an old stored table without its ends: unchanged
    assert not consecutive_quarters(EVEN[:3])                                # fewer than four quarters are no year either


def test_the_nightly_figures_give_no_four_quarter_profit_across_a_gap():
    assert figures.ttm_of([10, 10, 10, 10, 10], ALLCARGO) is None
    assert figures.ttm_of([10, 10, 10, 10, 10], EVEN) == 40
    assert figures.ttm_of([10, 10, 10, 10, 10]) == 40                        # no ends known: as before


def test_the_screener_gives_no_ttm_figures_across_a_gap():
    def fin(ends):
        q = {"periods": [f"Q{i}" for i in range(5)], "periodEnds": ends,
             "rows": {"revenue": [100.0] * 5, "net_profit": [10.0] * 5, "operating_profit": [20.0, 21.0, 22.0, 23.0, 24.0], "eps": [1.0] * 5}}
        # (22 Dec 2026: operating profit varies, so the quarters are not taken as copies of the first by the run rule, normalize/duplicates.RUN_MIN)
        return {"financials": {"yearly": {}, "quarterly": {"pl": q}}}
    gap, even = compute.compute(fin(ALLCARGO)), compute.compute(fin(EVEN))
    assert gap.get("ttm_net_profit") is None and gap.get("ttm_revenue") is None and gap.get("ttm_eps") is None
    assert even["ttm_net_profit"] == 40 and even["ttm_revenue"] == 400 and even["ttm_eps"] == 4
