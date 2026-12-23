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


# The coordinator's decisions of 22 Dec 2026 03:50 UTC: jobs measured once carry p95 x 1.4 (the gate relearns upward after any overshoot), and
# every job declared below its measured p95 is declared at the gate's own measured figure (p95 + 10%, rounded up to 10 MB), so registry.py says
# what the gate already reserves: no gate decision changes. Kept: ai-h2h-check 300 (its own path measured 275 MB, #2170; the old outside-engine
# runs age out of the gate's 20-run history), reported-eps 170 (never measured), prism (250 MB per worker: computed, unchanged; the gate measures
# 790 at two workers), and every job whose measured figure reaches the container's 800 MB (declared at 800 it would never start).
import json  # noqa: E402
from pathlib import Path  # noqa: E402

FIX = json.loads((Path(__file__).parent / "fixtures" / "jobs_weights_899.json").read_text())


def test_single_run_jobs_carry_p95_times_1_4_and_the_under_declared_the_gates_figure():
    jobs = {j.name: j for j in build_jobs()}
    assert FIX["single_run_p95_x_1_4"] == {"ai-never-dead-end": 230, "alt-data": 140, "ask-cards": 135, "connection-map": 125,
                                           "unlisted": 150}
    for name, mb in FIX["single_run_p95_x_1_4"].items():
        assert jobs[name].weight_mb == mb, name
    raised = FIX["raised_to_the_gates_measured_figure"]
    assert len(raised) >= 60
    for name, row in raised.items():
        assert jobs[name].weight_mb == row["now"] == min(effective_weight(10, [float(row["p95"])]).mb, 800), name   # what the gate reserves (its cap: 800 MB)
        assert row["now"] > row["before"] and row["p95"] > row["before"], name
    assert jobs["ai-h2h-check"].weight_mb == 300 and jobs["reported-eps"].weight_mb == 170
    # own-embed keeps 350: its documented peak (312 MB in batches of 4, measured 18 Dec) is above its one measured run x 1.4 (255 MB)
    assert jobs["own-embed"].weight_mb == 350 >= 312 * 1.1
    # a job whose measured figure reaches the container's size (800 MB) keeps its declared weight: declared at 800 it would never start
    # (registry.disabled_reason); the gate already reserves the container for it (it runs alone)
    for name, row in FIX["kept_below_the_container"].items():
        assert jobs[name].weight_mb == row["declared"] < 800 and row["gate"] >= 800, name
