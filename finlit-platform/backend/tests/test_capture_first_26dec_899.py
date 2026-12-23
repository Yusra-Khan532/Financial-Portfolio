"""23 Dec 2026 (for #899, the coordinator; held for the 24 Dec 09:00 IST checkpoint, merged only if the capture is behind): on 26 Dec (the Saturday
after launch, FinEdge's last day, not a market day) the FinEdge capture is first all day, the day hours 09:00-15:45 IST too (CAPTURE_ALL_DAY), so
about 6.75 more capture-first hours at full pace (about 40,000 calls at the measured 5,939 an hour). Launch day (25 Dec) by day keeps the usual
rules, every other job still runs (it only waits; nothing is stopped or skipped), the sector job's own hours keep their place, and from 27 Dec
(FinEdge ended) nothing changes: the rule reads only dates before the capture's due_by."""
from datetime import timedelta

import pytest

from finlit.jobs.registry import FINEDGE_ENDS, build_jobs
from finlit.jobs.supervisor import CAPTURE_ALL_DAY, Supervisor
from jobs_fakes import ist
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla
from test_jobs_capture_night_first_899 import capture
from test_jobs_supervisor import bulk, make


async def _night_with_a_starved_run_alone_job(now, free=100):
    """test_jobs_capture_night_first_899's set-up, with the capture's real end date (FINEDGE_ENDS): stress starved 40 h, needing more memory than
    is free (it runs alone), and the capture due."""
    import dataclasses
    stress = bulk("stress", 43, weight_mb=500, resumable=True, sla=Sla("hours", 30))
    sup, clock = make([stress, dataclasses.replace(capture(), due_by=FINEDGE_ENDS)], free=free, now=now)
    await sup.state.save(JobState(job="stress", first_seen_at=now - timedelta(days=5), last_attempt_at=now - timedelta(hours=40),
                                  last_success_at=now - timedelta(hours=40)))
    await sup.state.save(JobState(job="finedge-capture", first_seen_at=now - timedelta(days=10), last_attempt_at=now - timedelta(minutes=30),
                                  last_success_at=now - timedelta(minutes=30)))
    return sup, clock


def test_26_dec_is_capture_first_all_day_and_25_dec_by_day_is_not():
    import dataclasses
    j = dataclasses.replace(capture(), due_by=FINEDGE_ENDS)
    f = Supervisor._off_market_first
    assert CAPTURE_ALL_DAY == ("2026-12-26",)
    for h, m in ((0, 30), (9, 0), (12, 0), (15, 44), (15, 45), (23, 58)):
        assert f(j, ist(2026, 12, 26, h, m)), (h, m)                                      # 26 Dec: all day
    for h in (9, 11, 15):
        assert not f(j, ist(2026, 12, 25, h, 0)) and not f(j, ist(2026, 12, 24, h, 0))   # launch day and 24 Dec by day: the usual rules
    assert f(j, ist(2026, 12, 25, 20, 0)) and f(j, ist(2026, 12, 24, 23, 0))              # their nights: capture first, as before
    for d, h in ((27, 0), (27, 12), (28, 12)):
        assert not f(j, ist(2026, 12, d, h, 0))                                           # FinEdge ended: back to normal, no switch
    live = {x.name: x for x in build_jobs()}["finedge-capture"]
    assert f(live, ist(2026, 12, 26, 12, 0)) and not f(live, ist(2026, 12, 27, 12, 0))


@pytest.mark.asyncio
async def test_on_26_dec_by_day_the_capture_goes_before_a_starved_run_alone_job_which_only_waits():
    sup, _ = await _night_with_a_starved_run_alone_job(ist(2026, 12, 26, 12, 0))
    plan = await sup.plan()
    assert plan.night_first == ["finedge-capture"] and plan.alone == "finedge-capture"
    assert plan.blocked["stress"].startswith("waiting: finedge-capture needs the memory to itself")   # it waits, never skipped


@pytest.mark.asyncio
async def test_on_25_dec_by_day_the_usual_rules_hold():
    sup, _ = await _night_with_a_starved_run_alone_job(ist(2026, 12, 25, 12, 0))
    plan = await sup.plan()
    assert plan.night_first == [] and plan.alone == "stress"                                # the job starved longest takes the turn, as before


@pytest.mark.asyncio
async def test_on_27_dec_by_day_the_usual_rules_hold():
    sup, _ = await _night_with_a_starved_run_alone_job(ist(2026, 12, 27, 12, 0))
    plan = await sup.plan()
    assert plan.night_first == [] and plan.alone == "stress"
