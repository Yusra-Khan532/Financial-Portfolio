"""Tasks #940 and #944: a corrected figure alerts nobody; a new quarter still does (finlit/corrected_alerts.py). Made-up companies."""
import json
from contextlib import asynccontextmanager
from datetime import date

import pytest

from finlit import alertengine, corrected_alerts as ca, plalerts

Q5 = ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]
E5 = ["2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def table(rev, total, np_=(10.0, 10.0, 10.0, 10.0, 11.0), ends=E5, periods=Q5, **rows):
    n = len(ends)
    return {"period": "quarterly", "periods": periods, "periodEnds": ends,
            "rows": {"revenue": list(rev), "total_income": list(total), "net_profit": list(np_), "tax": [1.0] * n, "expenses": [50.0] * n, **rows}}


def raw():
    """As stored before: the newest quarter is the second source's, 150 of total income standing as revenue."""
    t = table([100.0, 101.0, 102.0, 103.0, 150.0], [101.0, 102.0, 103.0, 104.0, None])
    for k in ("tax", "expenses"):
        t["rows"][k][-1] = None
    return t


def rebuilt():
    """After the rebuild: the company's own filing in its place, 120 of revenue and the same 150 of total income."""
    return table([100.0, 101.0, 102.0, 103.0, 120.0], [101.0, 102.0, 103.0, 104.0, 150.0])


class Conn:
    def __init__(self, t, alert=None, notes=()):
        self.t, self.alert, self.notes, self.sent = t, alert, list(notes), []

    async def fetch(self, sql, *a):
        if "FROM alerts" in sql:
            return [self.alert]
        if "FROM users" in sql:
            return [{"id": 1, "email": "a@example.test", "watchlist": json.dumps({"lists": [{"id": "m", "name": "M", "symbols": ["X"]}]}), "prefs": None}]
        if "filingQuarters" in sql:
            return [{"symbol": "X", "notes": json.dumps(self.notes)}]
        if "isBank" in sql:
            return []
        if "'yearly'" in sql:
            return [{"symbol": "X", "body": json.dumps({"yearly": {"pl": None}, "quarterly": {"pl": self.t}})}]
        return [{"symbol": "X", "section": "financials", "body": json.dumps({"quarterly": {"pl": self.t}})}]

    async def fetchval(self, *a):
        return 1

    async def execute(self, sql, *a):
        if sql.startswith("UPDATE alerts SET met"):
            self.alert.update(met=a[1], last_value=a[2])


class Pool:
    def __init__(self, c):
        self.c = c

    @asynccontextmanager
    async def acquire(self):
        yield self.c


def alert(metric="q_revenue", op="below", value=130.0, met=False, last=150.0):
    return {"id": 1, "user_id": 1, "uid": 1, "symbol": "X", "metric": metric, "op": op, "value": value, "met": met, "last_value": last, "email": "a@example.test",
            "plan": "gold", "prefs": None, "last_fired_at": None, "status": "active", "repeat": "always", "s_watchlist": None, "s_portfolio": None, "s_invest": None}


@pytest.fixture
def sent(monkeypatch):
    out = []

    async def deliver(_c, _m, _s, _u, _a, title, *_r):
        out.append(title)
    monkeypatch.setattr(alertengine, "deliver", deliver)
    monkeypatch.setattr(plalerts, "deliver", deliver)
    return out


async def check(conn):
    await alertengine.evaluate(Pool(conn), None, "http://test", "own")


async def test_a_members_alert_is_silent_at_the_switch_and_at_the_rebuild_and_then_works(sent):
    c = Conn(raw(), alert())
    await check(c)
    assert c.alert["met"] is None and c.alert["last_value"] is None and sent == []     # unknown now: the side is learned again
    c.t = rebuilt()
    await check(c)
    assert c.alert["met"] is True and c.alert["last_value"] == 120.0 and sent == []     # 120 is below 130, and nothing happened at the company
    late = {"ends": E5[1:] + ["2026-12-31"], "periods": Q5[1:] + ["Dec 2026"]}
    c.t = table([101.0, 102.0, 103.0, 120.0, 140.0], [102.0, 103.0, 104.0, 150.0, 141.0], **late)
    await check(c)
    c.t = table([102.0, 103.0, 120.0, 140.0, 125.0], [103.0, 104.0, 150.0, 141.0, 126.0], ends=E5[2:] + ["2026-12-31", "2027-03-31"], periods=Q5[2:] + ["Dec 2026", "Mar 2027"])
    await check(c)
    assert len(sent) == 1, "a new quarter alerts as before"


async def test_a_report_rebuilt_before_the_first_check_is_silent_too(sent):
    c = Conn(rebuilt(), alert())
    await check(c)
    assert sent == [] and c.alert["last_value"] == 120.0 and c.alert["met"] is True


async def test_an_alert_on_a_true_figure_is_untouched(sent):
    c = Conn(rebuilt(), alert(last=103.0, op="above", value=110.0))      # the quarter before, a true revenue
    await check(c)
    assert len(sent) == 1


async def test_the_gap_between_revenue_and_profit_growth_is_learned_again(sent):
    before = alertengine.quarter_gap({"revenue": [100.0, 0, 0, 0, 150.0], "net_profit": [10.0, 0, 0, 0, 11.0]})["gap"]       # 40 points
    c = Conn(rebuilt(), alert("rev_profit_gap", "below", 15.0, False, before))
    await check(c)
    assert sent == [] and c.alert["met"] is True and c.alert["last_value"] == 10.0


async def test_the_built_in_alerts_mark_a_corrected_quarter_as_told_and_send_a_true_one(sent):
    big = table([100.0, 101.0, 102.0, 103.0, 180.0], [101.0, 102.0, 103.0, 104.0, 190.0], np_=[10.0, 10.0, 10.0, 10.0, 8.0])
    note = ["2026-09-30: the whole quarter (the second source gave total income only), https://example.test/f.pdf"]
    day = date(2026, 12, 28)
    for notes, n in ((note, 0), ([], 1)):
        sent.clear()
        assert await alertengine.auto_profit_gap(Pool(Conn(big, notes=notes)), None, "http://test", day) == n == len(sent)
        sent.clear()
        got = await plalerts.auto_pl_flags(Pool(Conn(big, notes=notes)), None, "http://test", day)
        assert got == len(sent) and (got == 0) is (n == 0)


def test_which_periods_count_as_corrected():
    assert ca.corrected({**raw(), "flagged": [{"period": "Sep 2026", "periodEnd": "2026-09-30", "rule": "total_only"}]})
    assert not ca.corrected(rebuilt()) and not ca.corrected({}) and not ca.corrected(None)
    later = table([1.0] * 5, [1.0] * 5, ends=E5[1:] + ["2026-12-31"])
    assert not ca.corrected({**later, "flagged": [{"period": "x", "periodEnd": "2026-12-31", "rule": "total_only"}]}), "a new quarter is news"
    year = {"period": "yearly", "periods": ["FY25", "FY26"], "periodEnds": ["2025-06-30", "2026-06-30"], "rows": {"revenue": [1.0, 2.0], "expenses": [1.0, 1.0]}}
    assert ca.corrected(year) and not ca.corrected({**year, "rows": {**year["rows"], "depreciation": [0.1, 0.1]}})
