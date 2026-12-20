"""Task #773 (the coordinator's decision of 18 Dec 2026): filing-feed-check is ordered at priority 20 until 21 Dec 2026 23:59 IST, then at 57
again by itself; no other job changes."""
from datetime import datetime, timedelta, timezone

from finlit.jobs import registry as R
from finlit.jobs.registry import build_jobs

IST = timezone(timedelta(hours=5, minutes=30))


def job(name):
    return next(j for j in build_jobs({}) if j.name == name)


def test_raised_until_the_end_of_21_december_then_back_by_itself():
    j = job("filing-feed-check")
    assert j.priority == 57 and j.raised == (20, "2026-12-21T23:59:59+05:30")
    assert j.priority_at(datetime(2026, 12, 18, 18, 0, tzinfo=IST)) == 20
    assert j.priority_at(datetime(2026, 12, 21, 23, 59, 58, tzinfo=IST)) == 20
    assert j.priority_at(datetime(2026, 12, 21, 23, 59, 59, tzinfo=IST)) == 57          # from the end instant on
    assert j.priority_at(datetime(2026, 12, 22, 0, 0, tzinfo=IST)) == 57
    assert j.priority_at(datetime(2026, 12, 21, 18, 30, tzinfo=timezone.utc)) == 57     # 22 Dec 00:00 IST, said in UTC


def test_it_goes_above_the_world_jobs_and_no_other_job_changes():
    jobs = build_jobs({})
    world = [j for j in jobs if j.name.startswith("world-")]
    now = datetime(2026, 12, 18, 18, 0, tzinfo=IST)
    assert all(job("filing-feed-check").priority_at(now) < w.priority_at(now) for w in world)
    raised = [j.name for j in jobs if j.raised]
    assert raised == ["filing-feed-check"]                                             # the only job with a raised priority
    assert all(j.priority_at(now) == j.priority for j in jobs if j.name != "filing-feed-check")
    f = job("filing-feed-check")
    assert (f.cls, f.weight_mb, f.max_runtime_min, f.time_rule, f.min_gap_min) == ("light", 150, 10, R.FEED_CHECK_HOURS, 55)   # nothing else changed
