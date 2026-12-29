"""For #899 (25 Dec 2026, the owner: "run all jobs as soon as possible"; the live /api/jobs/status at 15:42 IST). presets had waited 25.6 hours
and basket-changes (after presets) 26.5 hours, each "waiting: world-cluster is past its promise and needs the memory first". prism, presets'
prerequisite, runs every 2 hours, so it is due nearly always. It had newer output than presets' last run, so it already yielded to presets, yet
the starved filter read "prism is due" and kept presets off the starved list, and each late world job went first, cycle after cycle. A due
prerequisite now holds the fair turn only while the dependent should wait for it (Supervisor._waits_for_due), as the yield rule already says."""
from datetime import timedelta

from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla

from test_jobs_supervisor import NOON, bulk, light, make

LIVE_FREE = 96          # the gate's free memory on the live table


def jobs():   # the live rhythms: presets 60 min (Supervisor.period_min of the registry job), prism 2 h, world-cluster 10 min
    return [bulk("prism", 40, weight_mb=500, interval_min=120, sla=Sla("hours", 26)),
            bulk("presets", 42, weight_mb=350, prerequisites=("prism",), interval_min=60, sla=Sla("hours", 30)),
            light("world-cluster", 26, weight_mb=280, interval_min=10, sla=Sla("hours", 1))]


async def _setup(prism_ran_h: float):
    sup, clock = make(jobs(), free=LIVE_FREE)
    presets_ran = NOON - timedelta(hours=25.6)
    await sup.state.save(JobState(job="presets", first_seen_at=NOON - timedelta(days=5), last_attempt_at=presets_ran, last_success_at=presets_ran))
    prism_ran = NOON - timedelta(hours=prism_ran_h)
    await sup.state.save(JobState(job="prism", first_seen_at=NOON - timedelta(days=5), last_attempt_at=prism_ran, last_success_at=prism_ran))
    wc = NOON - timedelta(hours=2)                                               # past its 1-hour promise, waiting for 280 MB
    await sup.state.save(JobState(job="world-cluster", first_seen_at=NOON - timedelta(days=5), last_attempt_at=wc, last_success_at=wc))
    sup._idle_free = [((NOON - timedelta(hours=1)).timestamp(), 600)]
    for n in ("presets", "prism", "world-cluster"):
        sup._due_since[n] = (NOON - timedelta(hours=3)).timestamp()
    sup.resources.free_mb = LIVE_FREE
    return sup


async def test_a_dependent_whose_prerequisite_already_has_newer_output_gets_its_fair_turn():
    """Fails on the old filter: presets was not starved, and waited for world-cluster ('past its promise ... needs the memory first')."""
    sup = await _setup(prism_ran_h=5)                                            # prism ran after presets' last run, and is due again
    plan = await sup.plan()
    assert "presets" in plan.starved, plan.blocked
    assert "past its promise" not in plan.blocked.get("presets", ""), plan.blocked["presets"]


async def test_a_dependent_still_waits_for_a_prerequisite_with_nothing_new_while_inside_its_promise():
    """The dependency rule keeps its say: prism has nothing newer than presets' last run, so presets (inside its 30-hour promise) waits for it."""
    sup = await _setup(prism_ran_h=27)
    plan = await sup.plan()
    assert "presets" not in plan.starved
