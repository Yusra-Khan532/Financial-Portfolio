"""24 Dec 2026 (task #9 for #899, the coordinator's launch fix): when each due job became due (_due_since) lived only in the supervisor's memory,
so every restart of the jobs container set it back to the restart, and a starved job had to wait STARVED_WAIT_S again before it could take the
run-alone turn (ownership-insights, 24 h starved, claimed only an hour after the 19:45 UTC move; data-shadow's retry took the box first). It is
kept in Redis (DUE_KEY) and read back once after a start: only for jobs still due, with a time not in the future and not older than their last
success. Missing, unreadable or Redis down: exactly the old behaviour."""
from datetime import timedelta

import pytest

from finlit.jobs import supervisor as S
from finlit.jobs.due import JobState
from test_jobs_supervisor import light, make

pytestmark = pytest.mark.asyncio


def starved_job():
    """A light job that fits beside nothing now (0 MB free) but is lighter than the best idle free: without the starved turn it waits for memory."""
    return light("ownership-insights", 10, weight_mb=120, interval_min=60)


async def _first_run(now_offset_h=0.0):
    sup, clock = make([starved_job()], free=0)
    now = clock.now()
    sup._idle_free = [(now.timestamp() - 3600 + 60 * i, 355) for i in range(30)]
    await sup.state.save(JobState(job="ownership-insights", first_seen_at=now - timedelta(days=5), last_status="ok",
                                  last_attempt_at=now - timedelta(hours=10), last_success_at=now - timedelta(hours=10)))
    await sup.plan()
    return sup, clock


async def _restart(sup, clock):
    """A new supervisor on the same Redis and the same job state, as after a deploy."""
    sup2, _ = make([starved_job()], free=0, now=clock.now())
    sup2.signals, sup2.state, sup2.clock = sup.signals, sup.state, clock
    sup2._idle_free = list(sup._idle_free)
    return sup2


async def test_a_restart_keeps_when_a_due_job_became_due_and_its_starved_turn_comes_at_once():
    sup, clock = await _first_run()
    t0 = sup._due_since["ownership-insights"]
    assert sup.signals.json[S.DUE_KEY]["ownership-insights"] == round(t0, 1)
    assert sup.signals.ttls[S.DUE_KEY] == S.DUE_KEY_TTL_S
    clock.advance(seconds=S.STARVED_WAIT_S + 60)                     # due for over an hour; then a deploy restarts the jobs container
    sup2 = await _restart(sup, clock)
    plan = await sup2.plan()
    assert sup2._due_since["ownership-insights"] == pytest.approx(t0, abs=0.1)
    assert "ownership-insights" in plan.starved
    assert "it runs alone" in plan.blocked["ownership-insights"]          # it takes the starved run-alone turn at once


async def test_without_the_kept_time_the_restart_counts_from_now_as_before():
    sup, clock = await _first_run()
    clock.advance(seconds=S.STARVED_WAIT_S + 60)
    sup.signals.json.pop(S.DUE_KEY)
    sup2 = await _restart(sup, clock)
    plan = await sup2.plan()
    assert sup2._due_since["ownership-insights"] == clock.now().timestamp()
    assert "it runs alone" not in plan.blocked["ownership-insights"]      # it waits another STARVED_WAIT_S, as before


async def test_a_job_that_is_no_longer_due_starts_clean():
    sup, clock = await _first_run()
    st = (await sup.state.load_all())["ownership-insights"]
    st.last_attempt_at = st.last_success_at = clock.now() + timedelta(seconds=30)   # it ran after the time was kept
    await sup.state.save(st)
    clock.advance(seconds=60)
    sup2 = await _restart(sup, clock)
    await sup2.plan()
    assert "ownership-insights" not in sup2._due_since                 # not due now: nothing read back
    assert "ownership-insights" not in sup2.signals.json[S.DUE_KEY]


async def test_a_time_older_than_the_last_success_is_ignored():
    sup, clock = await _first_run()
    st = (await sup.state.load_all())["ownership-insights"]
    clock.advance(seconds=S.STARVED_WAIT_S + 60)
    st.last_success_at = st.last_attempt_at = clock.now() - timedelta(minutes=70)   # it succeeded after the kept time and is due again
    await sup.state.save(st)
    sup.signals.json[S.DUE_KEY]["ownership-insights"] = clock.now().timestamp() - 7200    # kept before that success
    sup2 = await _restart(sup, clock)
    plan = await sup2.plan()
    assert plan.verdicts["ownership-insights"].due
    assert sup2._due_since["ownership-insights"] == clock.now().timestamp()


async def test_a_time_in_the_future_is_ignored():
    sup, clock = await _first_run()
    clock.advance(seconds=60)
    sup.signals.json[S.DUE_KEY]["ownership-insights"] = clock.now().timestamp() + 3600
    sup2 = await _restart(sup, clock)
    await sup2.plan()
    assert sup2._due_since["ownership-insights"] == clock.now().timestamp()


@pytest.mark.parametrize("value", ["garbage", ["ownership-insights", 1], {"ownership-insights": "x"}, {"ownership-insights": True},
                                   {"ownership-insights": None}, 42])
async def test_an_unreadable_value_means_counting_from_now(value):
    sup, clock = await _first_run()
    clock.advance(seconds=S.STARVED_WAIT_S + 60)
    sup.signals.json[S.DUE_KEY] = value
    sup2 = await _restart(sup, clock)
    plan = await sup2.plan()
    assert sup2._due_since["ownership-insights"] == clock.now().timestamp()
    assert "it runs alone" not in plan.blocked["ownership-insights"]


async def test_redis_down_on_read_or_write_means_the_old_behaviour():
    sup, clock = await _first_run()
    clock.advance(seconds=S.STARVED_WAIT_S + 60)
    sup2 = await _restart(sup, clock)

    async def down(*a, **k):
        raise ConnectionError("redis down")
    sup2.signals.get_json = down
    sup2.signals.set_json = down
    plan = await sup2.plan()                                           # no exception, the decision is made
    assert sup2._due_since["ownership-insights"] == clock.now().timestamp()
    assert "it runs alone" not in plan.blocked["ownership-insights"]


async def test_read_back_only_once_after_a_start():
    sup, clock = await _first_run()
    sup.signals.json[S.DUE_KEY]["ownership-insights"] = 1.0                # changed behind its back later: not read again
    clock.advance(seconds=60)
    await sup.plan()
    assert sup._due_since["ownership-insights"] != 1.0


async def test_the_key_is_written_only_when_the_times_change():
    sup, clock = await _first_run()
    calls = []
    orig = sup.signals.set_json

    async def counting(key, value, ttl=0):
        if key == S.DUE_KEY:
            calls.append(value)
        await orig(key, value, ttl)
    sup.signals.set_json = counting
    clock.advance(seconds=30)
    await sup.plan()
    assert calls == []                                                    # nothing changed: no write
