"""26 Dec 2026 (for #899): on Christmas, an exchange holiday, lab-flow's 15:40 IST closing snapshot asked Dhan's quote feed, which answered HTTP 502,
and its retries went on through the weekend. The jobs that read the market's own prices now run on session days only: a weekday that is not a
listed exchange holiday (the one list, finedge_capture.exchange_holidays). Jobs about filings, members' mail and briefs keep running on weekdays."""
from datetime import date

from finlit.jobs.registry import build_jobs

MARKET = ("quotes", "lab-flow", "lab-rsi", "lab-candles", "lab-oi-flow", "lab-scanner", "etf", "deals")
CONTENT = ("alerts-daily", "screens", "filing-intake", "member-brief")
XMAS, THU, SAT, MON = date(2026, 12, 25), date(2026, 12, 24), date(2026, 12, 26), date(2026, 12, 28)


def _jobs():
    return {j.name: j for j in build_jobs({})}


def test_the_market_data_jobs_skip_a_listed_holiday_and_the_weekend():
    jobs = _jobs()
    for name in MARKET:
        rule = jobs[name].day_rule
        assert rule(THU) and rule(MON), name
        assert not rule(XMAS) and not rule(SAT), name


def test_the_content_jobs_keep_their_weekdays():
    jobs = _jobs()
    for name in CONTENT:
        rule = jobs[name].day_rule
        assert rule(XMAS) and rule(THU) and not rule(SAT), name


def test_a_holiday_added_in_the_environment_counts_too(monkeypatch):
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", "2027-01-26")
    assert not _jobs()["lab-flow"].day_rule(date(2027, 1, 26))
    monkeypatch.delenv("FINEDGE_CAPTURE_HOLIDAYS")
    assert _jobs()["lab-flow"].day_rule(date(2027, 1, 26))
