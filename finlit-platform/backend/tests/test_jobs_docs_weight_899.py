"""For #899 (22 Dec 2026, the coordinator from B7's report and the live /api/jobs/status at 03:08 UTC): company-docs, member-facing (the company
pages' documents), waited from 21 Dec 10:21Z for 300 MB, its declared weight, while its measured peak was 152 MB. The gate takes the larger of
declared and p95 + 10%, and the container has 313 MB free with nothing running, so at 300 it could start only in an empty container, which never came
all day. own-writer was the same (declared 300, measured 85). Declared at their measurement they share the container, and a heavier run (an
out-of-memory one included) still raises the weight by itself. The coordinator (03:10 UTC) set the margin above the gate's 10%, with one measured
run each: company-docs 200 MB (152 x 1.3), own-writer 120 MB (85 x 1.4).
What an overshoot can kill: the kernel's memory limit kills the process it scores worst, which is mostly the largest one (every job runs at
oom_score_adj 500, the supervisor at its default), so a neighbour may die instead of the job that overshot. The last test shows the gate
records that run as out of memory, retries it, and reads the weights again at once."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.resources import effective_weight

from test_jobs_supervisor import NOON, light, make

LIVE = {"company-docs": 152, "own-writer": 85}      # measured peak (MB), /api/jobs/status 22 Dec 03:08 UTC


def test_company_docs_and_own_writer_are_declared_at_their_measured_weight_with_margin():
    jobs = {x.name: x for x in build_jobs()}
    assert jobs["company-docs"].weight_mb == 200 and jobs["own-writer"].weight_mb == 120
    for name, peak in LIVE.items():
        assert jobs[name].weight_mb >= effective_weight(10, [float(peak)]).mb, name       # never under the gate's own measured weight
        assert jobs[name].weight_mb < 300, name                                          # no longer only an empty container's job
    assert jobs["company-docs"].weight_mb + 60 <= 313                                    # beside a light job in the live idle memory
    assert effective_weight(jobs["company-docs"].weight_mb, [250.0] * 20).mb == 280       # a heavier run raises it again by itself


async def test_with_the_live_idle_memory_company_docs_runs_beside_a_light_job():
    """Fails at 300: more than the 313 MB idle container has beside a 60 MB job, so company-docs ran alone and the light job waited."""
    docs = {x.name: x for x in build_jobs()}["company-docs"]
    other = light("world-news", 26, interval_min=10, sla=Sla("hours", 1), catchup=False, weight_mb=60)
    sup, clock = make([docs, other], free=313)
    at = NOON.replace(hour=4)
    for n, age in (("company-docs", timedelta(hours=31)), ("world-news", timedelta(0))):     # company-docs past its 30-hour promise, as at 16:21Z
        await sup.state.save(JobState(job=n, first_seen_at=NOON.replace(day=1), last_attempt_at=at - age, last_success_at=at - age))
    plan = await sup.plan()
    assert plan.alone is None
    assert sorted(j.name for j in plan.start) == ["company-docs", "world-news"]


async def test_a_neighbour_the_memory_limit_kills_is_counted_as_out_of_memory_and_retried():
    """company-docs overshoots and the kernel kills the neighbour instead: the neighbour's run is recorded with cause oom (the container's OOM counter
    moved), it is retried (not failed for good on one kill), and the weights are read again at once, so the next decision uses the new peaks."""
    docs = {x.name: x for x in build_jobs()}["company-docs"]
    other = light("world-news", 26, interval_min=10, sla=Sla("hours", 1), catchup=False, weight_mb=60)
    sup, clock = make([docs, other], free=313)
    at = NOON.replace(hour=4)
    for n, age in (("company-docs", timedelta(hours=31)), ("world-news", timedelta(0))):
        await sup.state.save(JobState(job=n, first_seen_at=NOON.replace(day=1), last_attempt_at=at - age, last_success_at=at - age))
    sup.resources.oom = 7
    await sup.step()
    assert sorted(sup.runner.started) == ["company-docs", "world-news"]
    sup.resources.oom = 8                                                     # the memory limit killed a process: the neighbour
    sup.runner.of("world-news").finish(-9)
    await sup.poll()
    run = [r for r in sup.state.runs if r["job"] == "world-news" and r["status"] == "killed"][-1]
    assert run["counts"]["cause"] == "oom" and "out of memory" in run["reason"]
    st = (await sup.state.load_all())["world-news"]
    assert st.retry_at is not None and st.state == "waiting" and st.held_until is None    # retried, not held
    assert sup._weights_mono < 0                                              # the weights are read again at the next decision
