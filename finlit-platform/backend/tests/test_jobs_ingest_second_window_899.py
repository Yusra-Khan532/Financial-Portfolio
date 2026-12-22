"""22 Dec 2026 (for #899, the coordinator): the top 2,500 rotate in about 6 days at one ingest run a night. From 27 Dec 00:00 IST, once FinEdge's
capture has ended (it holds 15:45-09:00 IST until 26 Dec 23:59), ingest runs a second time between 00:00 and 04:00 IST, one hour after its last
run finished. Before that date nothing changes, no other job changes, and the MORNING window keeps its own hours."""
import dataclasses
from datetime import timedelta

from finlit.jobs.due import Ctx, JobState, need, next_due_at
from finlit.jobs.registry import FINEDGE_ENDS, INGEST_SECOND_FROM, INGEST_SECOND_UNTIL, WindowRun, build_jobs
from jobs_fakes import ist as at

JOBS = {j.name: j for j in build_jobs({})}
INGEST = JOBS["ingest"]


def st(now, ok_ago_h):
    s = JobState(job="ingest", first_seen_at=now - timedelta(days=30))
    s.last_success_at = s.last_attempt_at = now - timedelta(hours=ok_ago_h)
    return s


def test_the_second_window_is_ingests_alone_and_begins_after_finedge_ends():
    assert INGEST_SECOND_FROM == "2026-12-27T00:00:00+05:30" and INGEST_SECOND_FROM > FINEDGE_ENDS and INGEST_SECOND_UNTIL == (4, 0)
    assert INGEST.windows == (WindowRun("NIGHT", 18), WindowRun("MORNING", 14), WindowRun("NIGHT", 1, until=(4, 0), from_at=INGEST_SECOND_FROM))
    others = [j.name for j in JOBS.values() if any(w.until or w.from_at for w in j.windows)]
    assert others == ["ingest"]                                                        # no other job changes
    assert JOBS["score"].windows == (WindowRun("NIGHT", 18), WindowRun("MORNING", 14))


def test_from_27_dec_a_second_run_follows_the_23_00_run_between_00_00_and_04_00():
    """Fails without the entry: 1.5 hours after the 23:00 run, the NIGHT window wants 18 hours, so ingest waited for the next night."""
    for h, m, ago, want in ((1, 30, 1.5, True), (0, 10, 1.2, True), (3, 59, 2.0, True),       # inside 00:00-04:00, an hour after the last run
                            (0, 40, 0.2, False),                                              # less than an hour after it: not yet
                            (4, 0, 2.0, False), (4, 30, 2.0, False), (23, 30, 1.5, False)):   # outside the part past midnight
        now = at(2026, 12, 28, h, m)
        needed, why, _ = need(INGEST, st(now, ago), Ctx(now=now))
        assert needed is want, (h, m, ago, why)
        if want:
            assert why == "night window is open"


def test_before_27_dec_nothing_changes():
    for day in ((2026, 12, 23), (2026, 12, 26)):
        now = at(*day, 1, 30)
        assert need(INGEST, st(now, 1.5), Ctx(now=now))[0] is False                        # the capture's nights: one run, as before
    now = at(2026, 12, 26, 23, 59)
    assert need(INGEST, st(now, 1.5), Ctx(now=now))[0] is False
    now = at(2026, 12, 27, 0, 0)
    assert need(INGEST, st(now, 1.5), Ctx(now=now))[0] is True                              # from 27 Dec 00:00 IST, by date


def test_the_next_due_time_names_the_second_run():
    now = at(2026, 12, 28, 0, 40)
    assert next_due_at(INGEST, st(now, 0.2), Ctx(now=now)) == at(2026, 12, 28, 1, 28)     # an hour after the run that ended at 00:28
    before = dataclasses.replace(INGEST, windows=INGEST.windows[:2])                       # the job as it was, without the entry
    for now, ago in ((at(2026, 12, 26, 0, 40), 0.2),                                       # before the date: as before
                     (at(2026, 12, 28, 3, 30), 0.0)):                                      # its hour falls after 04:00: nothing new tonight
        assert next_due_at(INGEST, st(now, ago), Ctx(now=now)) == next_due_at(before, st(now, ago), Ctx(now=now)), now
