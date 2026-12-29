"""Task #773 (the coordinator's decision of 18 Dec 2026): filing-feed-check is ordered at priority 20 until 21 Dec 2026 23:59 IST, then at 57
again by itself; no other job changes."""
from datetime import datetime, timedelta, timezone

from finlit.jobs.due import JobState

from finlit.jobs import registry as R
from finlit.jobs.registry import Sla, build_jobs

from test_jobs_supervisor import NOON, config, light, make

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
    assert (f.cls, f.weight_mb, f.max_runtime_min, f.time_rule, f.min_gap_min) == ("light", 170, 10, R.FEED_CHECK_HOURS, 55)   # nothing else changed; #899 declared at the gate's measured figure (fixtures/jobs_weights_899.json)


async def test_a_raised_job_goes_before_late_world_jobs_while_its_raise_lasts():
    # 20 Dec 2026, 17:07 IST: filing-feed-check (raised to 20, no promise) waited behind world-wire (23, past its promise) and the other late world
    # jobs, every one of which runs alone on the starved host; a job with no promise was never "late", so the raise only ordered it among the rest
    until = (NOON + timedelta(hours=6)).isoformat()
    def jobs():
        return [light("world-wire", 23, interval_min=5, sla=Sla("hours", 1), catchup=False), light("world-markets", 21, interval_min=10, sla=Sla("hours", 1), catchup=False),
                light("filing-feed-check", 57, raised=(20, until), interval_min=60, sla=Sla("none")), light("ath", 4, interval_min=20, sla=Sla("none"))]
    async def first(at, ran_min=None):
        sup, _ = make(jobs(), now=at, cfg=config(light_cap=1))
        for n in ("world-wire", "world-markets"):
            await sup.state.save(JobState(job=n, first_seen_at=at - timedelta(days=5), last_success_at=at - timedelta(hours=3)))   # past the 1-hour promise
        for n in ("filing-feed-check", "ath"):
            ran = at - timedelta(minutes=ran_min) if ran_min is not None else None
            await sup.state.save(JobState(job=n, first_seen_at=at - timedelta(days=5), last_attempt_at=ran, last_success_at=ran))
        plan = await sup.plan()
        return [j.name for j in plan.start], plan.blocked
    started, blocked = await first(NOON)
    assert started == ["filing-feed-check"]                                    # raised: before the late world jobs, by its raised priority
    assert "free light slot" in blocked["world-markets"] and "free light slot" in blocked["world-wire"] and "free light slot" in blocked["ath"]
    # the raise has ended: the late world jobs go first again, as before. The two others ran half an hour ago (task #861: a job that never ran
    # in five days is starved and would rightly go first; this part is about the late world jobs against jobs that are up to date)
    started, _ = await first(NOON + timedelta(hours=7), ran_min=30)
    assert started == ["world-markets"]


async def test_a_raised_job_that_does_not_fit_takes_the_run_alone_turn():
    # 20 Dec 2026, 19:20 IST: filing-feed-check (150 MB) is lighter than the most the container had free (192 MB), so it never counted as a job
    # that runs alone; with about 0 MB free between runs it waited, and the late world jobs (450 MB) took one run-alone turn after another
    until = (NOON + timedelta(hours=6)).isoformat()
    def jobs():
        return [light("world-cluster", 26, interval_min=10, sla=Sla("hours", 1), catchup=False, weight_mb=450),
                light("filing-feed-check", 57, raised=(20, until), interval_min=60, sla=Sla("none"), weight_mb=150)]
    async def plan_at(at, ran=None):
        sup, _ = make(jobs(), now=at, free=0)
        sup._idle_free = [(at.timestamp(), 192)]                                 # the most the container has had free with no job running
        await sup.state.save(JobState(job="world-cluster", first_seen_at=at - timedelta(days=5), last_success_at=at - timedelta(hours=3)))
        await sup.state.save(JobState(job="filing-feed-check", first_seen_at=at - timedelta(days=5), last_attempt_at=ran, last_success_at=ran))
        return sup, await sup.plan()
    sup, plan = await plan_at(NOON)
    assert plan.alone == "filing-feed-check" and sup._alone_claim == "filing-feed-check"     # it holds the turn: looked at first, nothing new beside it
    assert "filing-feed-check needs the memory to itself" in plan.blocked["world-cluster"]
    # the raise has ended: the late world job takes the turn again, as before. Since the fair turn (#1883) a job that never ran counts as starved and
    # would go first, so here filing-feed-check last ran 90 minutes ago: due (its rhythm is 60 minutes) but not starved (rhythm plus STARVE_GRACE_H)
    _, plan = await plan_at(NOON + timedelta(hours=7), ran=NOON + timedelta(hours=7) - timedelta(minutes=90))
    assert plan.alone == "world-cluster" and "world-cluster needs the memory to itself" in plan.blocked["filing-feed-check"]
