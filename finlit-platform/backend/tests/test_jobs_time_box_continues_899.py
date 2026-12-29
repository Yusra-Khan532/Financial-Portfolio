"""22 Dec 2026 (for #899, the coordinator from data-even's live round): price-sections stopped at its 40-minute time box at 02:44Z with 1,415
reports left and was not tried again until 12:14 IST (DEGRADED_RETRY_MIN, 4 hours), so a run never finished and #812's charts (JSW Dulux
vsEma200Pct) never cleared. A resumable job whose own result says work is left continues after its min_gap; it picks up where it stopped (a chart
already at its newest candle is skipped). A degraded optional step keeps its 4-hour rhythm."""
from datetime import timedelta

from finlit.jobs.due import DEGRADED_RETRY_MIN, YIELD_RETRY_MIN
from finlit.jobs.reasons import PARTIAL_EXIT
from test_jobs_health import FACTS, job, make, record


async def _run(detail_rec, **kw):
    box = {}

    async def detail(cmd):
        return box["rec"]
    sup, clock = make([job("charts", **kw)], detail)
    box["rec"] = record(clock, **detail_rec)
    await sup.step()
    sup.runner.of("charts").finish(PARTIAL_EXIT)
    await sup.poll()
    return sup, clock, (await sup.state.load_all())["charts"]


async def test_a_resumable_job_stopped_at_its_time_box_continues_after_its_min_gap():
    """Fails without the rule: the retry was DEGRADED_RETRY_MIN (240 minutes) away."""
    sup, clock, s = await _run({"left": 1415, "why": "1415 reports left at the 40-minute time box"}, resumable=True, min_gap_min=30)
    assert s.state == "degraded" and s.consecutive_failures == 0 and s.held_until is None
    assert s.retry_at == clock.now() + timedelta(minutes=30)
    assert sup.state.runs[0]["counts"]["continues"] == 1415
    clock.advance(minutes=30, seconds=5)
    await sup.step()
    assert sup.runner.started.count("charts") == 2                          # it continues, half an hour later


async def test_without_a_min_gap_it_continues_after_the_yield_pause():
    sup, clock, s = await _run({"left": 3}, resumable=True, min_gap_min=0)
    assert s.retry_at == clock.now() + timedelta(minutes=max(YIELD_RETRY_MIN, 0))


async def test_a_degraded_optional_step_or_a_job_that_cannot_resume_keeps_its_four_hours():
    for rec, kw in ((FACTS, {"resumable": True, "min_gap_min": 30}),            # an optional step failed: nothing is left to continue
                    ({"left": 1415}, {"min_gap_min": 30}),                       # not resumable: it would start from the beginning
                    ({"left": 0}, {"resumable": True, "min_gap_min": 30}),       # nothing left
                    ({"left": True}, {"resumable": True, "min_gap_min": 30})):   # not a count
        sup, clock, s = await _run(rec, **kw)
        assert s.retry_at == clock.now() + timedelta(minutes=DEGRADED_RETRY_MIN), (rec, kw)
        assert "continues" not in sup.state.runs[0]["counts"]


def test_price_sections_is_resumable_with_a_half_hour_gap_and_records_what_is_left():
    import inspect
    from finlit import worker
    from finlit.jobs.registry import build_jobs
    ps = {j.name: j for j in build_jobs()}["price-sections"]
    assert ps.resumable and ps.min_gap_min == 30
    src = inspect.getsource(worker)
    assert '{"status": "partial", "why": f"{res[\'left\']} reports left at the {args.max_minutes:g}-minute time box", **res}' in src   # `left` is in its result
