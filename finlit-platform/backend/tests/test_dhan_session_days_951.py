"""Task #951 (27 Dec 2026, the owner's admin strip: "world-gdelt is overdue ... waiting: lab-flow needs the memory to itself (about 180 MB) and runs
alone first"). Dhan's market feed was down over the 25-27 Dec holiday weekend (HTTP 502 to any caller at 20:30 IST on Sunday, answering again by
23:07 IST); lab-flow's closing snapshot fell due on the holiday and its retries (19 in a row) each took the run-alone turn that light jobs wait behind,
and dhan-check failed the same way on Sunday. A day without a session has no new snapshot to take, so the jobs that read the live feed now start only
on trading days (SESSION_DAYS), retries included, and are due again on the next trading day."""
from datetime import timedelta

from finlit.jobs.due import Ctx, JobState, evaluate
from finlit.jobs.registry import SESSION_DAYS, build_jobs
from finlit.jobs.schedule import ist as in_ist
from jobs_fakes import ist

JOBS = {j.name: j for j in build_jobs()}
HOLIDAY_CLOSE = ist(2026, 12, 25, 15, 40)      # Friday 25 Dec 2026, Christmas: lab-flow's closing snapshot fell due
SUNDAY = ist(2026, 12, 27, 20, 23)             # the live moment of the strip: lab-flow held, its next retry at 22:23 IST
MONDAY_OPEN = ist(2026, 12, 28, 9, 30)
ENV = {"DHAN_CLIENT_ID": "set"}                # Dhan is set up on the server (the gate)


def _failing(now, name):
    """19 failures in a row (Dhan's feed was down), the last 2 minutes ago, a retry already due; last success on 24 Dec."""
    return JobState(job=name, first_seen_at=now - timedelta(days=30), last_attempt_at=now - timedelta(minutes=2),
                    last_success_at=ist(2026, 12, 24, 18, 4), last_status="failed", consecutive_failures=19, retry_at=now - timedelta(minutes=1))


def test_the_session_days_rule():
    ok = lambda *a: SESSION_DAYS.ok(in_ist(ist(*a)))    # noqa: E731  (the rule takes IST times, as due.py passes them)
    assert ok(2026, 12, 24, 15, 40) and ok(2026, 12, 28, 0, 0) and ok(2026, 12, 28, 23, 59) and ok(2026, 12, 31, 12, 0)
    assert not ok(2026, 12, 25, 15, 40)                                       # the exchange holiday (finedge_capture.EXCHANGE_HOLIDAYS)
    assert not ok(2026, 12, 26, 12, 0) and not ok(2026, 12, 27, 20, 23)       # Saturday, Sunday
    assert SESSION_DAYS.next_start(in_ist(HOLIDAY_CLOSE)) == in_ist(ist(2026, 12, 28, 0, 0))     # past the holiday and the weekend
    assert SESSION_DAYS.next_start(in_ist(MONDAY_OPEN)) == in_ist(MONDAY_OPEN)


def test_an_extra_holiday_from_the_environment_counts_too(monkeypatch):
    monkeypatch.setenv("FINEDGE_CAPTURE_HOLIDAYS", "2026-12-28")
    assert not SESSION_DAYS.ok(in_ist(MONDAY_OPEN))
    assert SESSION_DAYS.next_start(in_ist(SUNDAY)) == in_ist(ist(2026, 12, 29, 0, 0))


def test_the_feed_jobs_wait_for_the_next_trading_day_retries_included():
    for name in ("lab-flow", "dhan-check"):
        job = JOBS[name]
        assert job.time_rule is SESSION_DAYS, name
        for now in (HOLIDAY_CLOSE, SUNDAY):
            v = evaluate(job, _failing(now, name), Ctx(now=now, env=ENV))
            assert not v.due and v.state == "idle", (name, now, v)
            assert "trading days" in (v.reason or "") and "28 Dec" in (v.reason or ""), v.reason


def test_lab_flow_runs_again_on_monday():
    job = JOBS["lab-flow"]
    v = evaluate(job, _failing(MONDAY_OPEN, "lab-flow"), Ctx(now=MONDAY_OPEN, env=ENV))
    assert "trading days" not in (v.reason or "")          # the time rule no longer holds it; its own failure rhythm decides


def test_jobs_that_do_not_read_the_live_feed_keep_their_hours():
    """lab-rsi and lab-candles read Dhan's history, not the live feed (both succeeded on 25 Dec): only the two live-feed jobs are held to trading days."""
    for name in ("lab-rsi", "lab-candles", "quotes", "world-gdelt"):
        assert JOBS[name].time_rule is not SESSION_DAYS, name
