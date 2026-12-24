"""23 Dec 2026 (for #899, the coordinator from the 23:50 UTC status): learning-loop (NIGHT window, 20 h, a 30-hour promise) was due from 23:00 IST,
waited the whole window behind run-alone turns, and at 05:00 IST, when NIGHT closed, it read "idle: up to date" with its last success 27 hours old. It
would have come back only when its promise broke (02:20 UTC). NIGHT and MORNING are one unbroken night shift (schedule.NIGHT_SHIFT): a job that was
due in tonight's NIGHT window and has not started since keeps its turn through the MORNING window of the same shift, never into the day."""
from dataclasses import replace
from datetime import timedelta

from finlit.jobs.due import Ctx, JobState, evaluate, need
from finlit.jobs.registry import Sla, build_jobs
from jobs_fakes import ist as at

JOBS = {j.name: j for j in build_jobs({})}
DAY = (2026, 12, 24)
LAST_OK = at(2026, 12, 23, 1, 50)          # 20:20 UTC on 22 Dec: learning-loop's last success


def st(job="learning-loop", ok=LAST_OK, attempt=None):
    s = JobState(job=job, first_seen_at=ok - timedelta(days=30))
    s.last_success_at = ok
    s.last_attempt_at = attempt or ok
    return s


def test_learning_loop_is_a_night_window_job_with_a_30_hour_promise():
    j = JOBS["learning-loop"]
    assert [(w.window, w.min_age_h) for w in j.windows] == [("NIGHT", 20)] and j.sla.kind == "hours" and j.sla.hours == 30


def test_due_in_the_night_window():
    assert evaluate(JOBS["learning-loop"], st(), Ctx(now=at(*DAY, 4, 51))).due      # 23:21 UTC: due and waiting


def test_a_job_that_waited_through_the_night_window_keeps_its_turn_in_the_morning():
    for hm in ((5, 0), (5, 22), (7, 59)):
        v = evaluate(JOBS["learning-loop"], st(), Ctx(now=at(*DAY, *hm)))
        assert v.due and "night window" in v.reason, hm


def test_never_into_the_day():
    j = replace(JOBS["learning-loop"], sla=Sla("hours", 48))                     # a promise not yet broken by the evening: only the carry could make it due
    assert need(j, st(), Ctx(now=at(*DAY, 7, 59)))[0]
    for hm in ((8, 0), (12, 0), (22, 59)):
        assert not need(j, st(), Ctx(now=at(*DAY, *hm)))[0], hm


def test_a_job_that_started_in_the_window_does_not_carry():
    ran = at(*DAY, 1, 0)                                                            # tried tonight (a failure is the retry rule's)
    assert not evaluate(JOBS["learning-loop"], st(ok=LAST_OK, attempt=ran), Ctx(now=at(*DAY, 5, 30))).due


def test_a_job_not_yet_old_enough_by_the_windows_end_does_not_carry():
    ok = at(*DAY, 9, 30) - timedelta(days=1)                                         # 09:30 IST yesterday: 20 h old only at 05:30 IST
    assert not evaluate(JOBS["learning-loop"], st(ok=ok), Ctx(now=at(*DAY, 5, 45))).due


def test_a_job_with_its_own_morning_window_is_unchanged():
    j = JOBS["score"]
    assert [(w.window, w.min_age_h) for w in j.windows] == [("NIGHT", 18), ("MORNING", 14)]
    s = st(job="score", ok=at(*DAY, 9, 30) - timedelta(days=1))                     # 20 h old at 05:30 IST: its own MORNING window (14 h) applies
    assert need(j, s, Ctx(now=at(*DAY, 5, 30)))[:2] == (True, "morning window is open")
    young = st(job="score", ok=at(*DAY, 0, 0))                                      # 5.5 h old: neither its window nor any carry
    assert not need(j, young, Ctx(now=at(*DAY, 5, 30)))[0]


def test_only_night_window_jobs_carry():
    after_close = next(j for j in JOBS.values() if [w.window for w in j.windows] == ["AFTER_CLOSE"] and j.sla.kind != "session")
    s = st(job=after_close.name, ok=at(*DAY, 18, 0) - timedelta(days=3))
    # outside its window, any carry would read "night window": an AFTER_CLOSE job never does
    assert "night window" not in need(after_close, s, Ctx(now=at(*DAY, 6, 0)))[1]
