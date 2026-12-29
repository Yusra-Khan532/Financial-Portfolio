"""For #881/#899 (26 Dec 2026): fetch-nse counted a 404 for any day up to 3 days old as "could not be fetched", so the sector run of 26 Dec read
"2 days could not be fetched" for Christmas (an NSE holiday) and Saturday, while the run itself was done (24 Dec held). A recent weekend day or
listed exchange holiday with no file is now no session; a 404 on a real session stays a failed day. Stubbed: NSE is never asked."""
import datetime as dt
import gzip

import pytest

from finlit import sector_job as sj
from finlit_technicals import fetch


class _Day(dt.date):
    @classmethod
    def today(cls):
        return cls(2026, 12, 26)                     # Saturday, the day after Christmas


class _Clock:
    date, timedelta, datetime = _Day, dt.timedelta, dt.datetime


class _All404:
    def __init__(self):
        self.asked = []

    def get(self, url, referer=None):
        self.asked.append(url)
        return 404, b""


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "dt", _Clock)
    here = tmp_path / "nse"                         # its parent holds data/prices/_CALENDAR.csv, as on the server
    (here / "bhav" / "2026").mkdir(parents=True)
    monkeypatch.setattr(fetch, "HERE", here)
    monkeypatch.setattr(fetch, "LOG", open(here / "fetch_log.txt", "a"))
    return here


def _hold(folder, day):
    with gzip.open(folder / "bhav" / day[:4] / f"{day.replace('-', '')}.csv.gz", "wt") as g:
        g.write("x\n")


def _step(fail):
    return sj.interpret_fetch(0, [f"Done. 1 trading days of stock prices and 0 of index closes saved; {fail} days could not be fetched this run."])


def test_christmas_and_the_weekend_are_no_session_and_the_step_is_ok(folder, monkeypatch):
    monkeypatch.setenv("FINLIT_NSE_HOLIDAYS", sj.listed_holidays())
    _hold(folder, "2026-12-24")
    nse = _All404()
    got, miss, fail = fetch.fetch_days(nse, _Day(2026, 12, 24), _Day(2026, 12, 26))
    assert (got, miss, fail) == (0, 2, 0) and nse.asked                    # 25 and 26 Dec asked, neither a failure
    assert _step(fail)["status"] == "ok"
    written_off = (folder / "bhav" / "_no_session.txt").read_text().split()
    assert "2026-12-25" not in written_off and "2026-12-26" not in written_off   # asked again next run (a special session would still land)


def test_without_the_list_the_holiday_is_still_a_failed_day_as_before(folder, monkeypatch):
    monkeypatch.delenv("FINLIT_NSE_HOLIDAYS", raising=False)
    _hold(folder, "2026-12-24")
    got, miss, fail = fetch.fetch_days(_All404(), _Day(2026, 12, 25), _Day(2026, 12, 25))
    assert (got, miss, fail) == (0, 0, 1) and _step(fail)["status"] == "partial"


def test_a_404_on_a_real_session_stays_a_failed_day(folder, monkeypatch):
    monkeypatch.setenv("FINLIT_NSE_HOLIDAYS", sj.listed_holidays())
    got, miss, fail = fetch.fetch_days(_All404(), _Day(2026, 12, 24), _Day(2026, 12, 24))      # Thursday 24 Dec, a session, not held
    assert (got, miss, fail) == (0, 0, 1) and _step(fail)["status"] == "partial"
    # a weekend day the market's own calendar knows as a session (a special session) stays a failed day too
    cal = folder.parent / "data" / "prices"
    cal.mkdir(parents=True, exist_ok=True)
    (cal / "_CALENDAR.csv").write_text("2026-12-26,x\n")
    got, miss, fail = fetch.fetch_days(_All404(), _Day(2026, 12, 26), _Day(2026, 12, 26))
    assert (got, miss, fail) == (0, 0, 1)


def test_the_job_passes_the_one_holiday_list_to_fetch_nse(monkeypatch):
    assert "2026-12-25" in sj.listed_holidays().split(",")
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", "2027-01-27")  # 27 Dec 2026 (for #899, the coordinator's written OK): moved from 26 Jan 2027, now in the code's list, where it no longer proved the environment path; same assertion
    assert "2027-01-27" in sj.listed_holidays().split(",")
