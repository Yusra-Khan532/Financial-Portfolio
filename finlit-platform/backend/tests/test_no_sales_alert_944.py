"""Tasks #940 and #944 together: a company without revenue from operations, whose other income had been stored as its revenue, is rebuilt; a member's
"revenue below ..." alert on it stays silent. The rebuilt table comes from the real builder (normalize/statements.profit_and_loss). Made-up company."""
import pytest

from finlit.normalize import statements
from test_corrected_alerts_944 import Conn, alert, check, sent  # noqa: F401  (sent is a fixture)

CR = 1e7
ENDS = ("2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30")


def results(end, sales, other=5.0, costs=2.0):
    return {"period_end": end, "revenueFromOperations": sales * CR, "otherIncome": other * CR, "income": (sales + other) * CR, "expenses": costs * CR,
            "financeCosts": 0.0, "depreciationAndAmortisation": 0.0, "profitBeforeTax": (sales + other - costs) * CR, "taxExpense": 1 * CR,
            "profitLossForPeriod": (sales + other - costs - 1) * CR}


def reports(ends=ENDS, sales=(0.0,) * 5):
    """(the report as stored before #940, the same report rebuilt)."""
    new = statements.profit_and_loss([results(e, s, 5.0 + 0.1 * ENDS.index(e) if e in ENDS else 5.7) for e, s in zip(ends, sales)], "quarterly")
    old = {**{k: v for k, v in new.items() if k != "flagged"},
           "rows": {**new["rows"], "revenue": [r if r else o for r, o in zip(new["rows"]["revenue"], new["rows"]["other_income"])]}}
    return old, new


def test_the_two_reports_are_what_they_say():
    old, new = reports()
    assert old["rows"]["revenue"] == [5.0, 5.1, 5.2, 5.3, 5.4] and "flagged" not in old
    assert new["rows"]["revenue"] == [0.0] * 5 and {e["rule"] for e in new["flagged"]} == {"no_sales"}


@pytest.mark.parametrize("checked_between", [True, False], ids=["a check before the rebuild", "rebuilt before the first check"])
async def test_the_rebuild_sends_nothing_and_a_later_quarter_does(sent, checked_between):  # noqa: F811
    old, new = reports()
    c = Conn(old, alert(op="below", value=3.0, met=False, last=5.4))      # 5.4 of "revenue" (other income) stood above the member's 3
    if checked_between:
        await check(c)
    c.t = new
    for _ in range(2):
        await check(c)
    assert sent == [] and c.alert["met"] is True and c.alert["last_value"] == 0.0
    more = ENDS[1:] + ("2026-12-31",)
    c.t = reports(more, (0.0, 0.0, 0.0, 0.0, 8.0))[1]                       # the company starts to sell: above the target again, no alert to give
    await check(c)
    c.t = reports(more[1:] + ("2027-03-31",), (0.0, 0.0, 0.0, 8.0, 1.0))[1]
    await check(c)
    assert len(sent) == 1, "a real fall in a new quarter is told"


async def test_a_blank_newest_quarter_does_not_bring_the_alert_back(sent):  # noqa: F811
    """The alert then reads the last quarter that has a figure, and that one was corrected too."""
    _old, new = reports()
    for v in new["rows"].values():
        v[-1] = None
    c = Conn(new, alert(op="below", value=3.0, met=False, last=5.3))
    await check(c)
    assert sent == [] and c.alert["last_value"] == 0.0
