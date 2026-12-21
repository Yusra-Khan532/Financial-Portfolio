"""For #881 (21 Dec 2026, the coordinator from the live /api/jobs/status): world-cluster was declared at 450 MB while the gate measured a p95 peak of
297 MB over its last 20 runs. The declared weight wins in the gate (max of declared and p95 + 10%), so at 450 it was heavier than the most the
container had free with no job running (426 MB) and took the run-alone turn every 10 minutes, with quotes and the world jobs waiting behind it.
Declared at its measurement (330) it shares the container when the memory is there, and a heavier run still raises its weight by itself."""
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.resources import effective_weight

from test_jobs_supervisor import NOON, light, make


def test_world_cluster_is_declared_at_its_measured_weight():
    j = {x.name: x for x in build_jobs()}["world-cluster"]
    assert j.weight_mb == 330
    assert effective_weight(j.weight_mb, [297.0] * 20).mb == 330            # the live measurement: p95 297 MB + 10%
    assert effective_weight(j.weight_mb, [400.0] * 20).mb == 440            # a heavier run raises it again by itself


async def test_with_the_live_idle_memory_world_cluster_runs_beside_a_light_job_instead_of_alone():
    """Fails at 450: it was more than the 426 MB the container had free with nothing running, so it ran alone and the light job waited."""
    wc = {x.name: x for x in build_jobs()}["world-cluster"]
    sup, clock = make([wc, light("world-news", 26, interval_min=10, sla=Sla("hours", 1), catchup=False, weight_mb=60)], free=426)
    for n in ("world-cluster", "world-news"):
        at = NOON.replace(hour=4)
        await sup.state.save(JobState(job=n, first_seen_at=NOON.replace(day=1), last_attempt_at=at, last_success_at=at))
    plan = await sup.plan()
    assert plan.alone is None
    assert sorted(j.name for j in plan.start) == ["world-cluster", "world-news"]


def test_the_declared_heavy_jobs_carry_their_measured_weight():
    """For #881 (21 Dec 2026, /api/jobs/status at 07:57 UTC): every job declared above 1.5x its measured p95 with 5+ runs, except sectors (364 MB on
    a real-size folder, docs/SECTORS.md) and lab-rsi (287 MB measured on the server on 11 Dec), whose documented peaks a short p95 can miss."""
    live = {"ingest": (174, 12), "technicals": (84, 20), "fund-checks": (152, 7), "earnings-calls": (159, 12), "doc-history": (97, 20),
            "backfill-history": (147, 11)}
    jobs = {x.name: x for x in build_jobs()}
    for name, (p95, n) in live.items():
        assert jobs[name].weight_mb == effective_weight(10, [float(p95)] * n).mb, name        # p95 + 10%, the gate's own rounding
    assert jobs["ingest"].weight_mb < 426                                                     # no longer a run-alone job at the live idle memory
    assert jobs["sectors"].weight_mb == 450 and jobs["lab-rsi"].weight_mb == 320              # kept: documented higher peaks
