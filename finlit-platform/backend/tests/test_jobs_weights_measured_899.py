"""22 Dec 2026 (for #899, the coordinator after company-docs, alt-data and reported-eps waited behind the memory gate): every job declared above
1.5x its measured p95 peak with at least 3 measured runs is declared at p95 x 1.3 (/api/jobs/status at 03:49 UTC). The gate still takes the larger
of declared and p95 + 10%, so a heavier run raises a weight by itself. sectors and lab-rsi keep their documented higher peaks (test_jobs_world_cluster_weight)."""
import math

from finlit.jobs.registry import build_jobs
from finlit.jobs.resources import effective_weight

LIVE = {"score": (198, 13), "doc-articles-local": (109, 4), "filing-lines": (85, 3)}     # p95 (MB), measured runs


def margin(p95):
    return int(math.ceil(p95 * 1.3 / 10) * 10)


def test_the_over_declared_jobs_with_three_runs_carry_p95_times_1_3():
    jobs = {j.name: j for j in build_jobs()}
    assert {n: jobs[n].weight_mb for n in LIVE} == {"score": 260, "doc-articles-local": 150, "filing-lines": 120}
    for name, (p95, runs) in LIVE.items():
        assert runs >= 3 and jobs[name].weight_mb == margin(p95), name
        assert jobs[name].weight_mb <= 1.5 * p95, name                                 # no longer over 1.5x its measurement
        assert jobs[name].weight_mb >= effective_weight(10, [float(p95)] * runs).mb, name   # never under the gate's own measured weight
    assert jobs["sectors"].weight_mb == 450 and jobs["lab-rsi"].weight_mb == 320          # kept: documented higher peaks
