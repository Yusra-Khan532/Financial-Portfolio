"""11 Dec 2026: the supervisor restarted 14 times in one afternoon and each restart stopped every running job (the sector build four times).
A Redis call that gives up after 3 s while the CPU is busy, or any other error a step did not expect, must not end the supervisor process."""
from types import SimpleNamespace

import pytest

from finlit.jobs import cli
from finlit.jobs.registry import Job
from finlit.jobs.state import MemoryState
from finlit.jobs.supervisor import LockHeld, Supervisor
from jobs_fakes import FakeClock, FakePause, FakeResources, FakeRunner, FakeSignals, config, ist

pytestmark = pytest.mark.asyncio
NOON = ist(2026, 12, 11, 12, 0)


class FlakySignals(FakeSignals):
    """Redis that does not answer the lock refresh `fails` times, then answers `answer` (True: ours; False: another supervisor holds it)."""

    def __init__(self, fails: int = 0, answer: bool = True) -> None:
        super().__init__()
        self.fails, self.answer = fails, answer

    async def refresh_lock(self) -> bool:
        if self.fails > 0:
            self.fails -= 1
            raise TimeoutError("Timeout reading from redis:6379")
        return self.answer


def make(signals):
    clock = FakeClock(NOON)
    job = Job("sectors", ("sectors",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=300)
    sup = Supervisor(jobs=[job], state=MemoryState(), runner=FakeRunner(clock), resources=FakeResources(900), signals=signals, pause=FakePause(), clock=clock,
                     config=config(), env={})
    return sup, clock


async def test_a_lock_refresh_redis_does_not_answer_leaves_the_running_job_alone():
    sup, clock = make(FlakySignals())
    await sup.step()
    handle = sup.runner.of("sectors")
    assert "sectors" in sup.running
    sup.signals.fails = 3                                   # three slow answers in a row, as under a CPU load of 5 per core
    for _ in range(3):
        clock.advance(minutes=1)
        await sup.step()                                    # no exception: the loop goes on
    assert "sectors" in sup.running and not handle.terminated
    assert sup.lock_errors == 3
    beat = sup.signals.beats[-1]                            # the heartbeat still says what runs, and why the lock was not refreshed
    assert beat["running"] == ["sectors"] and beat["lastError"] == "lock refresh: TimeoutError"
    clock.advance(minutes=1)
    await sup.step()                                        # Redis answers again
    assert sup.lock_errors == 0 and "sectors" in sup.running


async def test_another_supervisor_holding_the_lock_still_stops_this_one():
    sup, _ = make(FlakySignals(answer=False))
    with pytest.raises(LockHeld):
        await sup.step()


async def test_after_a_silent_redis_a_lock_taken_meanwhile_stops_this_one():
    sup, clock = make(FlakySignals(fails=1, answer=False))
    await sup.step()                                        # silent: goes on
    clock.advance(minutes=1)
    with pytest.raises(LockHeld):                           # Redis back, and the lock is someone else's
        await sup.step()


class FakeSup:
    """Stands in for the supervisor in `cli.supervise`: its step fails with an error nobody expected, then another supervisor takes the lock."""

    def __init__(self, errors) -> None:
        self.errors, self.steps, self.shutdowns = list(errors), 0, 0
        self.cfg = SimpleNamespace(poll_s=0.001)
        self.signals = SimpleNamespace(acquire_lock=self._yes)

    async def _yes(self):
        return True

    async def reconcile(self):
        return None

    async def step(self):
        self.steps += 1
        raise self.errors.pop(0)

    async def shutdown(self):
        self.shutdowns += 1


async def test_an_error_a_step_did_not_expect_does_not_end_the_supervisor(monkeypatch):
    import finlit.store as store_mod

    class Store:
        async def close(self):
            return None

    async def connect(settings, migrate=False):
        return Store()

    fake = FakeSup([RuntimeError("something nobody expected"), ConnectionError("db went away"), LockHeld("another supervisor took over")])

    async def build(settings, store, dry_run):
        return fake

    monkeypatch.setattr(store_mod.Store, "connect", staticmethod(connect))
    monkeypatch.setattr(cli, "build_supervisor", build)
    rc = await cli.supervise(SimpleNamespace())
    assert fake.steps == 3            # the two unexpected errors were logged and the loop went on
    assert rc == 3 and fake.shutdowns == 1   # only the lock held elsewhere ended it (and stopped its jobs once)
