"""18 Dec 2026: quotes has no time promise, so every light job past its own went before it. On a day of jobs running alone the world jobs (all late)
took every turn and quotes last ran at 10:14 IST, not again that session. In market hours a market-hours job more than two of its slowest rhythm
behind now counts as late too, and goes by its priority among the late ones. Outside market hours, and when it is up to date, nothing changes."""
from datetime import timedelta

import pytest

from finlit.jobs.due import JobState
from finlit.jobs.registry import Job, Sla
from jobs_fakes import ist
from test_jobs_supervisor import NOON, make

pytestmark = pytest.mark.asyncio


def quotes():
    return Job("quotes", ("quotes",), cls="light", priority=4, weight_mb=100, interval_min=1, interval_idle_min=15, interval_market=True, catchup=False)


def world():
    return Job("world-tag", ("world-tag",), cls="light", priority=26, weight_mb=100, interval_min=10, sla=Sla("hours", 1))


async def seed(sup, now, quotes_age_min):
    await sup.state.save(JobState(job="quotes", first_seen_at=now - timedelta(days=5), last_status="ok",
                                  last_attempt_at=now - timedelta(minutes=quotes_age_min), last_success_at=now - timedelta(minutes=quotes_age_min)))
    await sup.state.save(JobState(job="world-tag", first_seen_at=now - timedelta(days=5), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=3), last_success_at=now - timedelta(hours=3)))


async def test_in_market_hours_quotes_hours_behind_goes_before_a_late_world_job():
    sup, _ = make([world(), quotes()], free=150)          # room for one of the two
    await seed(sup, NOON, quotes_age_min=180)
    await sup.step()
    assert sup.runner.started == ["quotes"]


async def test_quotes_up_to_date_keeps_its_place_behind_the_late_job():
    sup, _ = make([world(), quotes()], free=150)
    await seed(sup, NOON, quotes_age_min=20)                # inside two of its 15-minute rhythm: not behind
    plan = await sup.plan()
    assert [j.name for j in plan.start] == ["world-tag"]


async def test_outside_market_hours_nothing_changes():
    evening = ist(2026, 10, 30, 19, 0)
    sup, _ = make([world(), quotes()], now=evening, free=150)
    await seed(sup, evening, quotes_age_min=300)
    assert not sup._market_behind(quotes(), (await sup.state.load_all())["quotes"], evening)
