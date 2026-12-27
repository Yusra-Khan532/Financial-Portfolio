"""Task #935, step C5, on top of task #938 (#2689): a report is not refused because its newest share count is of before a bonus or split."""
from datetime import date

import pytest

from finlit import quality

NOTICE = {"date": "2026-12-09", "description": "Made Up Limited has informed the Exchange that Record date for the purpose of Bonus  is 16-Dec-2026."}


def _sections(cap_shares, quarter=None, events=None):
    return {"summary": {"quote": {"price": 100.0, "marketCapCr": 100.0 * cap_shares}, "keyMetrics": [], "dataQuality": {}},
            "financials": {"yearly": {"pl": {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": {"diluted_shares_cr": [10.0]}}},
                           "quarterly": {"pl": {"periods": ["Dec 2026"], "periodEnds": ["2026-12-31"], "rows": {"diluted_shares_cr": [quarter]}}}}, "events": events or {}}


@pytest.mark.parametrize("shares,quarter,events,severity", [
    (30.0, None, {}, "critical"),                                                                                    # nothing explains it: refused as before
    (1000.0, None, {}, "critical"),                                                                                  # a unit slip
    (30.0, 30.0, {}, "warning"),                                                                                     # the newer quarter has the new count
    (30.0, None, {"announcements": [NOTICE]}, "warning"),
    (30.0, 10.0, {"announcements": [NOTICE]}, "critical"),                                                            # the quarter of after the notice still has the old count: not explained
    (100.0, None, {"actions": [{"date": "2026-10-22", "type": "split"}]}, "warning"),                                # a 10:1 split
    (30.0, None, {"actions": [{"date": "2025-10-22", "type": "split"}]}, "critical"),                                # before the accounts: already in them
    (30.0, None, {"announcements": [{**NOTICE, "description": "Board to consider a bonus issue"}]}, "critical"),     # only planned
])
def test_a_bonus_or_split_no_longer_refuses_the_report(shares, quarter, events, severity):
    issue = next(i for i in quality.run(_sections(shares, quarter, events), date(2027, 1, 5))["issues"] if i["key"] == "market_cap_consistent")
    assert issue["severity"] == severity
