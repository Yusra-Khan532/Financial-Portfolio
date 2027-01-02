"""The alerts of the admin bell on 2 Jan 2027, at their causes: Technical views stale (marks that outlived their session), ingest-day without a run for
a day (its slice was kept only after two days, and its alert was "resolved" at each start), and the disk bell ringing on one reading."""
from datetime import date, datetime, timedelta

from finlit import prism_technical as pt
from finlit.jobs import freshness
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, build_jobs
from finlit.jobs.resources import DiskBell
from finlit.jobs.supervisor import NO_PROMISE_DAY_DUE_H, NO_PROMISE_DUE_H, Supervisor
from jobs_fakes import FakeNotifier
from test_jobs_supervisor import NOON, bulk, make
from test_integration import store  # noqa: F401

IST = pt.IST
THU, FRI = date(2026, 12, 31), date(2027, 1, 1)


def at(d, h, m=0):
    return datetime(d.year, d.month, d.day, h, m, tzinfo=IST)


# ---- Technical views
async def test_a_mark_answers_for_its_session_only(store):  # noqa: F811
    await pt.mark_no_newer(store.redis, "MKA", THU, at(FRI, 10))                     # the morning after: final for Thursday
    assert await store.redis.ttl(pt.NONEW_PREFIX + "MKA") > 4 * 86400
    assert await pt.no_newer(store.redis, ["MKA", "MKB"], THU) == ["MKA"]
    assert await pt.no_newer(store.redis, ["MKA", "MKB"], FRI) == []                 # Friday's candle is asked for that evening
    await pt.mark_no_newer(store.redis, "MKB", FRI, at(FRI, 18, 30))                 # asked before the evening's candles are all out: soon again
    assert 0 < await store.redis.ttl(pt.NONEW_PREFIX + "MKB") <= 2 * 3600
    await pt.mark_no_newer(store.redis, "MKC", FRI, at(FRI, 22, 27))                 # final: holds through the weekend
    assert await store.redis.ttl(pt.NONEW_PREFIX + "MKC") > 4 * 86400
    await pt.mark_no_newer(store.redis, "MKD", FRI, at(FRI, 23), sure=False)         # Dhan was down: no answer about the company
    assert await store.redis.ttl(pt.NONEW_PREFIX + "MKD") <= 2 * 3600
    await store.redis.set(pt.NONEW_PREFIX + "MKE", "no_candles", ex=60)              # a mark written before this change
    assert await pt.no_newer(store.redis, ["MKB", "MKC", "MKD", "MKE"], FRI) == ["MKB", "MKC", "MKD"]
    await store.redis.delete(*[pt.NONEW_PREFIX + s for s in ("MKA", "MKB", "MKC", "MKD", "MKE")])


# ---- ingest-day
def day_job(**kw):
    return bulk("ingest-day", 85, interval_min=60, active_hours=(9, 14), sla=Sla("none"), resumable=True, catchup=False, max_runtime_min=55, **kw)


def test_a_job_with_its_own_hours_is_overdue_from_the_next_days_first_hour():
    j = day_job()
    done = JobState(job=j.name, last_success_at=at(THU, 9, 6), last_attempt_at=at(FRI, 9, 20))
    assert Supervisor.no_promise_overdue(j, done, at(FRI, 9, 30)) > NO_PROMISE_DAY_DUE_H          # a stopped run does not reset it
    assert Supervisor.no_promise_overdue(j, done, at(THU, 14)) is None                            # the same day: it gives way as before
    other = bulk("data-shadow", 89, interval_min=10, sla=Sla("none"), resumable=True)
    assert Supervisor.no_promise_overdue(other, done, at(FRI, 9, 30)) is None and NO_PROMISE_DUE_H == 48.0
    live = [x for x in build_jobs({}) if x.name == "ingest-day"][0]
    assert live.active_hours == (9, 14) and Supervisor.starved_alert_h(live) == 30.0 and Supervisor.starved_alert_h(other) == 24.0


async def _alerts(sup, clock, st, starved):
    await sup.state.save(st)
    plan = await sup.plan()
    plan.starved = starved
    return await sup.check_alerts(plan, clock.now())


class Bell(FakeNotifier):
    def __init__(self):
        super().__init__()
        self.opened, self.closed = set(), []

    async def alert(self, key, subject, body, now=None):
        new = key not in self.opened
        self.opened.add(key)
        return new

    async def open_keys(self):
        return sorted(self.opened)

    async def resolve(self, key):
        self.opened.discard(key)
        self.closed.append(key)


async def test_the_alert_waits_for_a_whole_days_hours_and_stays_open_until_a_run_ends():
    bell, j = Bell(), day_job()
    sup, clock = make([j], notifier=bell)
    now = NOON
    st = dict(job=j.name, first_seen_at=now - timedelta(days=30), last_attempt_at=now - timedelta(hours=1))
    assert await _alerts(sup, clock, JobState(**st, last_success_at=now - timedelta(hours=26), last_status="killed"), [j.name]) == []
    assert await _alerts(sup, clock, JobState(**st, last_success_at=now - timedelta(hours=49), last_status="killed"), [j.name]) == ["starved:ingest-day"]
    # stopped again, its retry not due yet: it is not on the waiting list this minute, and the alert is still true
    await _alerts(sup, clock, JobState(**st, last_success_at=now - timedelta(hours=49), last_status="killed"), [])
    assert bell.closed == []
    await _alerts(sup, clock, JobState(**st, last_success_at=now - timedelta(minutes=5), last_status="ok"), [])
    assert bell.closed == ["starved:ingest-day"]


# ---- the disk
def test_the_disk_bell_waits_for_fifteen_minutes_and_rings_at_once_where_writing_stops():
    b, t = DiskBell(open=False), NOON
    assert not b.over(83, t) and not b.over(83, t + timedelta(minutes=10))
    assert not b.over(79.5, t + timedelta(minutes=12))                               # a release: cleaned again
    assert not b.over(82, t + timedelta(minutes=20)) and b.over(82, t + timedelta(minutes=35))
    assert b.over(81, t + timedelta(minutes=40)) and b.over(None, t + timedelta(minutes=41))
    assert not b.over(79.9, t + timedelta(minutes=45))
    assert DiskBell(open=False).over(85, t)
    assert DiskBell(open=True).over(82.5, t)                                         # after a restart an open alert stays open


def test_the_freshness_page_and_the_probe_ask_the_same_marks():
    import inspect
    from finlit.jobs import probes
    assert "no_newer(" in inspect.getsource(probes.build) and "prism_technical.no_newer(" in inspect.getsource(freshness)


async def test_a_company_asked_too_early_is_asked_again_in_the_evening_run(store, monkeypatch):  # noqa: F811
    """1 Jan 2027: about 930 companies marked in the day were left out of the 22:27 run, which ended "ok" with them a day behind."""
    await store.redis.set(pt.NONEW_PREFIX + "EVA", THU.isoformat(), ex=3600)
    await pt.mark_no_newer(store.redis, "EVB", FRI, at(FRI, 22))
    skipped = []

    async def newest(state, now):
        return FRI

    async def pending(st, target, limit, skip, **kw):
        skipped.extend(s for s in skip if s in ("EVA", "EVB"))
        return []
    monkeypatch.setattr(pt.prism, "connected", lambda s: True)
    monkeypatch.setattr(pt, "reference_session", newest)
    monkeypatch.setattr(pt, "pending", pending)
    out = await pt.refresh(store, None, client=object(), now=at(FRI, 22, 27))
    assert out["status"] == "ok" and out["targetSession"] == "2027-01-01" and skipped == ["EVB"]
    await store.redis.delete(pt.NONEW_PREFIX + "EVA", pt.NONEW_PREFIX + "EVB", pt.TARGET_KEY)
