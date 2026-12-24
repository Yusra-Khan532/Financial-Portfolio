"""23 Dec 2026 (for #899; MEM's measured numbers and the coordinator's decision at 22:49 UTC): the gate weighed every job at max(declared,
p95 x 1.1), so a stale declared floor could never come down (sectors 450 against a p95 of 206, world-cluster 330 against 260), and while one ran
nothing fitted beside it. Now:
(a) once a job has WEIGHT_TRUST_RUNS (20) measured runs in WEIGHT_DAYS, its weight is what it measured: the larger of p95 x 1.1 and its largest
    recorded peak (out-of-memory runs included, their peak a lower bound), so it is never below a real peak; the declared weight is only the
    cold-start default. A job's documented real-size peak (Job.peak_floor_mb: sectors 364 MB, lab-rsi 287 MB, own-embed 312 MB in batches of 4, 18 Dec) stays a floor.
(b) under 20 runs, max(declared, p95 x 1.1) as before;
(the run-alone gap stays light jobs only: MEM's verdict of 24 Dec 00:39 UTC, a non-light admission waits for a host-calm check, its own PR)
Nothing is stopped, shortened or skipped, and the cap (the container's size) still holds."""


from finlit.jobs.registry import build_jobs
from finlit.jobs.resources import WEIGHT_TRUST_RUNS, Weight, calibrate, effective_weight


def test_twenty_measured_runs_set_the_weight_even_below_a_stale_declared_floor():
    peaks = [190.0] * 18 + [206.0, 210.0]                                     # world-cluster-like: 20 runs, p95 206, largest 210
    w = effective_weight(450, peaks)
    assert WEIGHT_TRUST_RUNS == 20
    assert (w.mb, w.source, w.declared_mb, w.runs) == (230, "measured", 450, 20)   # 206 x 1.1 = 226.6 -> 230, above the largest peak 210


def test_under_twenty_runs_the_declared_weight_is_still_the_floor():
    w = effective_weight(450, [190.0] * 19)
    assert (w.mb, w.source) == (450, "declared")


def test_never_below_the_largest_recorded_peak_out_of_memory_runs_included():
    w = effective_weight(450, [100.0] * 19 + [380.0])                         # one run (an OOM kill's recorded peak) at 380: p95 is 100
    assert w.mb == 380 and w.source == "measured"
    assert effective_weight(450, [100.0] * 19 + [383.0]).mb == 390            # rounded up to the next 10 MB


def test_a_documented_real_size_peak_stays_a_floor():
    w = effective_weight(450, [190.0] * 20, peak_floor_mb=364)
    assert w.mb == 370 and w.source == "measured"                             # never below the 364 MB a real-size run took
    live = {j.name: j for j in build_jobs()}
    assert live["sectors"].peak_floor_mb == 364 and live["lab-rsi"].peak_floor_mb == 287 and live["own-embed"].peak_floor_mb == 312
    assert all(j.peak_floor_mb is None or j.peak_floor_mb <= j.weight_mb for j in live.values())   # a floor is a measured peak, never above the declared


def test_the_cap_still_holds():
    w = effective_weight(250, [900.0] * 20, cap_mb=800)
    assert (w.mb, w.capped) == (800, True)


def test_calibrate_passes_each_jobs_floor():
    out = calibrate({"sectors": 450, "quiet": 80}, {"sectors": [190.0] * 20}, 800, floors={"sectors": 364})
    assert out["sectors"].mb == 370 and out["quiet"] == Weight(80, "declared", 80)
