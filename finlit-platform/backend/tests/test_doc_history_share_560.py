"""Task #560, 12 Dec 2026: the filing history's backfill stood still at 114 of 500 companies from 11 Dec on.

Live (/api/jobs/doc-history, lastRun): every run lasted 5 to 6 s and read 0 files, stopped because "breadth was waiting (waiting for doc-history (bulk
jobs run one at a time))" or "rotation-sets was waiting (waiting for memory: 601 MB free, needs about 700 MB)". A run stepped aside for ANY waiting
job, and on the 2-CPU, 800 MB jobs container some job nearly always waits, so it starved for good.

Now each run has a guaranteed share (dochistory.MIN_SLICE_MIN) before it steps aside for a job with time to spare; a deploy that waits, or a waiting
job that is late, within URGENT_WITHIN_MIN of its promise or inside its own deadline hours, still gets the lane at once. Every kept file is committed
as it is read, so a run that ends mid-share loses nothing. The supervisor never starts a waiting job beside the run (the memory gate and the one bulk
lane are unchanged), so no out-of-memory kill and no deadlock: the run ends by itself at its share or its time cap, then the waiting job goes first.
"""
from __future__ import annotations

import dataclasses
from datetime import date, datetime, timedelta, timezone
from typing import Any

import pytest
from earnings_fakes import make_pdf
from test_ask import pg
from test_doc_history_560 import SYMS, FakeFetcher, _clean
from test_integration import store  # noqa: F401
from test_jobs_supervisor import bulk, make

from finlit import dochistory as DH
from finlit.jobs.due import JobState
from finlit.jobs.registry import Sla, by_name
from finlit.jobs.schedule import IST

NOW = datetime(2026, 12, 12, 14, 0, tzinfo=IST)         # a Saturday: doc-history may start (DOC_HOURS)
FAKE = ("zz-560-job", "zz-560-big")


def jobs() -> dict:
    """Two waiting jobs as live: a bulk job with a 30-hour promise (as breadth's lane wait) and one with no promise that needs memory (rotation-sets)."""
    real = by_name({})
    return {"zz-560-job": dataclasses.replace(real["news-sentiment"], name="zz-560-job"),
            "zz-560-big": dataclasses.replace(real["rotation-sets"], name="zz-560-big")}


# ------------------------------------------------------------------------------------------------ which waiting job cannot wait for the share
def test_a_job_with_time_to_spare_or_no_promise_waits_for_the_share():
    j = jobs()
    assert j["zz-560-job"].sla.kind == "hours" and j["zz-560-big"].sla.kind == "none"
    fresh = JobState(job="zz-560-job", first_seen_at=NOW - timedelta(days=30), last_success_at=NOW - timedelta(hours=2))
    assert DH.urgent(j["zz-560-job"], fresh, NOW) is None
    assert DH.urgent(j["zz-560-big"], JobState(job="zz-560-big", first_seen_at=NOW - timedelta(days=30)), NOW) is None   # no promise: never late
    assert DH.urgent(None, fresh, NOW) is None and DH.urgent(j["zz-560-job"], None, NOW) is None                         # not in the registry


def test_a_late_or_nearly_late_job_cannot_wait():
    j = jobs()["zz-560-job"]
    hours = j.sla.hours
    late = JobState(job="zz-560-job", first_seen_at=NOW - timedelta(days=30), last_success_at=NOW - timedelta(hours=hours + 3))
    assert DH.urgent(j, late, NOW).startswith("late by 3.0 h")
    near = JobState(job="zz-560-job", first_seen_at=NOW - timedelta(days=30), last_success_at=NOW - timedelta(hours=hours) + timedelta(minutes=20))
    assert DH.urgent(j, near, NOW) == "its promise ends in 20 min"
    roomy = JobState(job="zz-560-job", first_seen_at=NOW - timedelta(days=30), last_success_at=NOW - timedelta(hours=hours) + timedelta(minutes=45))
    assert DH.urgent(j, roomy, NOW) is None
    assert DH.URGENT_WITHIN_MIN > DH.MIN_SLICE_MIN             # a job near its promise never waits a whole share past it


def test_the_sector_job_inside_its_morning_hours_cannot_wait():
    sectors = by_name({})["sectors"]
    st = JobState(job="sectors", first_seen_at=NOW - timedelta(days=30), last_success_at=datetime(2026, 12, 15, 5, 0, tzinfo=IST) - timedelta(hours=1))
    assert DH.urgent(sectors, st, datetime(2026, 12, 15, 5, 0, tzinfo=IST)) == "inside its own deadline hours"   # Tuesday 05:00 IST


def test_the_share_fits_inside_the_run_and_the_watchdog():
    j = by_name({})["doc-history"]
    budget = float(j.args[j.args.index("--max-minutes") + 1])
    assert 0 < DH.MIN_SLICE_MIN < budget < j.max_runtime_min and DH.MIN_SLICE_MIN < j.stall_min
    assert j.sla.kind == "hours"                                # it has a promise, so the supervisor never pauses it for a no-promise job's sake


def test_the_share_can_be_set_and_a_bad_value_keeps_the_default(monkeypatch):
    monkeypatch.setenv("DOC_HISTORY_SLICE_MIN", "20")
    assert DH.slice_min() == 20.0
    monkeypatch.setenv("DOC_HISTORY_SLICE_MIN", "soon")
    assert DH.slice_min() == DH.MIN_SLICE_MIN


# ------------------------------------------------------------------------------------------------ the run, against the database
LINKS = [f"https://nsearchives.nseindia.com/corporate/zz560s{i}.pdf" for i in range(3)]


async def _setup(store_: Any, monkeypatch: Any, waiting: list) -> FakeFetcher:
    await _clean(store_)

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "_registry", jobs)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM job_state WHERE job = ANY($1::text[])", list(FAKE))
        for i, link in enumerate(LINKS):
            await conn.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES "
                               "($1, $2, 'Call transcript', 'Transcript', current_date - 5 - $3::int, 2027, 2, 'feed')", link, SYMS[0], i)
        for job, reason, success_h in waiting:
            await conn.execute("INSERT INTO job_state (job, first_seen_at, last_success_at, state, state_reason) VALUES ($1, now() - interval '30 days', "
                               "now() - make_interval(hours => $3::int), 'waiting', $2)", job, reason, success_h)
    return FakeFetcher({link: make_pdf([[f"{SYMS[0]} earnings call transcript"], ["Revenue grew; margin guidance about 4%"]]) for link in LINKS})


async def _done(store_: Any) -> None:
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM job_state WHERE job = ANY($1::text[])", list(FAKE))
    await _clean(store_)


async def _states(store_: Any) -> list:
    async with store_.pool.acquire() as conn:
        return [r["state"] for r in await conn.fetch("SELECT state FROM doc_history WHERE link = ANY($1::text[]) ORDER BY link", LINKS)]


LANE = "waiting for doc-history (bulk jobs run one at a time)"
MEMORY = "waiting for memory: 601 MB free, needs about 700 MB"


@pg
async def test_a_run_reads_its_share_while_jobs_with_time_to_spare_wait(store, monkeypatch):  # noqa: F811
    """The starvation, as live: a job inside its promise waits for the bulk lane and a no-promise job waits for memory. Before: 0 files a run, for ever."""
    f = await _setup(store, monkeypatch, [("zz-560-job", LANE, 2), ("zz-560-big", MEMORY, 2)])
    try:
        for _ in range(2):                                     # run after run: not one starves
            rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
            assert rep["stoppedBecause"] is None and not rep.get("yielded")
        assert f.asked == LINKS and rep["read"] == 0           # each file once; the second run found nothing left
        assert await _states(store) == ["kept", "kept", "kept"]
    finally:
        await _done(store)


@pg
async def test_after_its_share_the_run_steps_aside_for_a_waiting_job(store, monkeypatch):  # noqa: F811
    f = await _setup(store, monkeypatch, [("zz-560-job", LANE, 2)])
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0, min_slice_minutes=0)
        assert f.asked == [] and rep["yielded"] and rep["stoppedBecause"].startswith("zz-560-job was waiting (waiting for doc-history")
        assert rep["stoppedBecause"].endswith("after this run's share")
        assert await _states(store) == ["pending"] * 3        # left for the next run, nothing lost
    finally:
        await _done(store)


@pg
async def test_a_late_job_gets_the_lane_at_once_inside_the_share(store, monkeypatch):  # noqa: F811
    f = await _setup(store, monkeypatch, [("zz-560-big", MEMORY, 2), ("zz-560-job", LANE, 40)])     # 40 h since its last success, promise 30 h
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and rep["yielded"] and rep["stoppedBecause"].startswith("zz-560-job was waiting, late by 10.0 h")
        assert await _states(store) == ["pending"] * 3
    finally:
        await _done(store)


@pg
async def test_a_deploy_gets_the_lane_at_once_inside_the_share(store, monkeypatch):  # noqa: F811
    f = await _setup(store, monkeypatch, [])

    async def hold(redis):
        return {"mode": "draining", "waitingFor": ["doc-history"]}
    monkeypatch.setattr("finlit.jobs.deploy_gate.read_hold", hold)
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and rep["stoppedBecause"] == "a deploy was waiting"
    finally:
        await _done(store)


@pg
async def test_a_batching_move_holds_nothing(store, monkeypatch):  # noqa: F811
    f = await _setup(store, monkeypatch, [])

    async def hold(redis):
        return {"mode": "batching", "waitingFor": ["doc-history"]}
    monkeypatch.setattr("finlit.jobs.deploy_gate.read_hold", hold)
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == LINKS and rep["stoppedBecause"] is None
    finally:
        await _done(store)


# ------------------------------------------------------------------------------------------------ with the supervisor: no OOM, no deadlock
async def _work():
    return True


@pytest.mark.asyncio
async def test_the_supervisor_starts_nothing_beside_the_run_and_the_waiting_job_goes_first_after_it():
    """While doc-history reads its share the waiting bulk job is not started beside it (one bulk lane, the memory gate: no out-of-memory kill) and the
    supervisor does not stop it (it has a promise); when the run ends by itself the waiting job starts first, doc-history after it (no deadlock)."""
    dh = by_name({})["doc-history"]
    other = bulk("zz-560-job", 44, weight_mb=300, max_runtime_min=60, sla=Sla("hours", 30), probe="zz", resumable=True, catchup=True)
    wanted = {"zz": False}

    async def zz():
        return wanted["zz"]
    sup, clock = make([dh, other], now=NOW.astimezone(timezone.utc), free=780, probes={"doc-history": _work, "zz": zz})
    clock.advance(seconds=600)                                 # past the start-up settle
    await sup.state.ensure(sup.jobs, clock.now())
    st = (await sup.state.load_all())["zz-560-job"]
    st.last_success_at = clock.now() - timedelta(hours=2)    # inside its 30-hour promise, nothing new to do yet
    await sup.state.save(st)
    await sup.step()
    assert sup.runner.started == ["doc-history"]
    wanted["zz"] = True
    for _ in range(14):                                        # 14 minutes of its share: the other job waits, nothing is started or stopped
        clock.advance(seconds=60)
        await sup.step()
        assert sup.runner.started == ["doc-history"] and sup.running["doc-history"].term_at is None
    states = await sup.state.load_all()
    assert states["zz-560-job"].state == "waiting" and states["zz-560-job"].state_reason.startswith("waiting for doc-history")
    assert DH.urgent(other, states["zz-560-job"], clock.now()) is None          # inside its promise: it waits for the share
    sup.runner.of("doc-history").finish(0)                    # the run ends by itself at its share
    clock.advance(seconds=5)
    await sup.step()
    clock.advance(seconds=60)
    await sup.step()
    assert sup.runner.started == ["doc-history", "zz-560-job"]   # the waiting job first; doc-history goes last


def test_the_status_states_the_rule():
    assert "15 minutes" in DH.__doc__ and "MIN_SLICE_MIN" in DH.__doc__
    assert "at least 15 minutes" in by_name({})["doc-history"].what


def test_today_is_saturday():
    assert NOW.weekday() == 5 and by_name({})["doc-history"].time_rule.ok(NOW) and date(2026, 12, 12) == NOW.date()


@pg
async def test_when_the_promises_cannot_be_read_the_run_steps_aside_at_once(store, monkeypatch):  # noqa: F811
    """The safe side: a deadline job never waits on a guess."""
    f = await _setup(store, monkeypatch, [("zz-560-job", LANE, 2)])

    def broken():
        raise RuntimeError("registry")
    monkeypatch.setattr(DH, "_registry", broken)
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and rep["stoppedBecause"].endswith("its promise could not be read")
    finally:
        await _done(store)
