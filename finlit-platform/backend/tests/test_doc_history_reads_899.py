"""R1 (27 Dec 2026, for #899, the coordinator): doc-history read nothing for days.

Live (/api/jobs/doc-history, lastRun): 26 Dec 04:50Z "calendars was waiting, late by 1.1 h (waiting: doc-history needs the memory to itself ...)",
27 Dec 04:59Z "filing-lines was waiting, its promise ends in 3 min (waiting: doc-history needs the memory to itself ...)": 8 to 20 seconds a run, 0
files, 1,610 pending. The loop: doc-history took the run-alone turn, the light jobs waited behind that claim and drew near their promise, and the
moment it started it saw them waiting near-late and stepped aside (dochistory.waiting_for_me), every run.

The fix, two parts, only the order changes (no promise, limit, window, weight or schedule; both jobs get more, not less):
1. Before a job that steps aside for urgent waiting jobs (Job.steps_aside_for_urgent: doc-history) starts, every due light job that would be urgent
   for it within its own run (late, near its promise or in deadline hours by the end of max_runtime_min: jobs.due.urgent_waiting) starts first, early
   rather than late, and may take the run-alone turn itself (Supervisor plan.first_before).
2. The floor: a run that has not yet tried dochistory.MIN_FIRST_FILES (2) files tries them before it steps aside for a job that is only NEAR its
   promise; a late job, one in its deadline hours and a deploy still get the lane at once.
"""
from __future__ import annotations

import dataclasses
from datetime import datetime, timedelta, timezone
from typing import Any, List, Tuple

import pytest
from earnings_fakes import make_pdf
from test_ask import pg
from test_doc_history_560 import SYMS, FakeFetcher, _clean
from test_integration import store  # noqa: F401
from test_jobs_supervisor import light, make

from finlit import dochistory as DH
from finlit.jobs.due import URGENT_WITHIN_MIN, urgent_waiting
from finlit.jobs.registry import Sla, by_name
from finlit.jobs.schedule import IST

NOW = datetime(2026, 12, 26, 23, 0, tzinfo=IST)         # Saturday 26 Dec, 23:00 IST: doc-history's hours (DOC_HOURS), as on the night it stalled
RUN_MIN = {"filing-lines": 1, "doc-history": 25, "busy": 20, "cal": 2}


async def _yes():
    return True


async def _no():
    return False


def _jobs(flag: bool = True, second: bool = False) -> list:
    R = by_name({})
    dh = dataclasses.replace(R["doc-history"], steps_aside_for_urgent=flag)
    out = [dh, R["filing-lines"], light("busy", 5, weight_mb=100, max_runtime_min=40, interval_min=24 * 60)]   # a job already holding memory
    if second:                                       # a second light job with a 2-hour promise, due at the same moment
        out.append(light("cal", 57, weight_mb=100, max_runtime_min=10, interval_min=15, sla=Sla("hours", 2)))
    return out


async def _replay(flag: bool, fl_ago_min: int, free: int, minutes: int = 50, second: bool = False, cal_ago_min: int = 0) -> Tuple[List[tuple], Any]:
    """The night as it happened, minute by minute: doc-history due (its last success 20 h ago), filing-lines last done fl_ago_min ago (a 2-hour
    promise, due every 15 minutes), and a light job holding memory for its first 20 minutes. Each job ends after its usual run (RUN_MIN); a running
    job's heartbeat is kept. The log: (minute, job started, filing-lines' promise left in minutes, filing-lines urgent for doc-history at its start)."""
    sup, clock = make(_jobs(flag, second), now=NOW.astimezone(timezone.utc), free=free,
                      probes={"doc-history": _yes, "filing-lines": _yes})
    clock.advance(seconds=600)                       # past the start-up settle
    await sup.state.ensure(sup.jobs, clock.now())
    st = await sup.state.load_all()
    agos = {"doc-history": 20 * 60, "filing-lines": fl_ago_min, "busy": 25 * 60, "cal": cal_ago_min}
    for n in sup.jobs:
        s = st[n]
        s.last_success_at = s.last_attempt_at = clock.now() - timedelta(minutes=agos[n])
        s.last_status = "ok"
        await sup.state.save(s)
    fl = sup.jobs["filing-lines"]
    log: List[tuple] = []
    seen = 0
    for minute in range(minutes):
        await sup.step()
        st = await sup.state.load_all()
        for name in sup.runner.started[seen:]:
            left = (st["filing-lines"].last_success_at + timedelta(hours=2) - clock.now()).total_seconds() / 60
            cut = None
            if name == "doc-history" and "filing-lines" not in sup.running:   # would filing-lines, waiting, end this run before it is done?
                cut = urgent_waiting(fl, st["filing-lines"], clock.now()) or urgent_waiting(fl, st["filing-lines"], clock.now() + timedelta(minutes=25))
            log.append((minute, name, left, cut))
        seen = len(sup.runner.started)
        for h in sup.runner.handles:
            h.__dict__.setdefault("t0", clock.now().timestamp())
            if h.rc is None:
                h.activity = clock.now().timestamp()
                if clock.now().timestamp() - h.t0 >= RUN_MIN[h.job.name] * 60:
                    h.finish(0)
        clock.advance(seconds=60)
    return log, sup


# ------------------------------------------------------------------------------------------------ the supervisor: the light jobs first
@pytest.mark.asyncio
async def test_the_night_as_it_happened_before_and_after():
    """Before (no flag): doc-history takes the turn while filing-lines waits behind its claim, and starts with filing-lines 14 minutes from its
    promise, so its first look ends the run with 0 files. After: filing-lines starts first and doc-history starts with nothing urgent waiting."""
    before, _ = await _replay(False, 85, 120)
    dh = [e for e in before if e[1] == "doc-history"][0]
    assert dh[3] == "its promise ends in 14 min"                                       # the stall
    after, _ = await _replay(True, 85, 120)
    starts = [e[1] for e in after]
    assert starts.index("filing-lines") < starts.index("doc-history")                    # early, beside the job already running
    assert all(e[3] is None for e in after if e[1] == "doc-history")                    # nothing would cut its run short
    assert [e for e in after if e[1] == "filing-lines"][0][2] > 0                       # filing-lines inside its promise


@pytest.mark.asyncio
async def test_filing_lines_starts_before_its_promise_and_doc_history_runs_in_every_replay():
    """Every replay in which filing-lines can be served in time (its promise ends after the light job holding memory has finished: 25 minutes or
    more left at the start), at 0, 60, 120 and 300 MB free: filing-lines always starts inside its promise, doc-history starts in every replay, and it
    never starts while filing-lines waits urgent for it. Before the fix the same replays end doc-history's run at its first look."""
    stalled_before = 0
    for free in (0, 60, 120, 300):
        for ago in range(0, 100, 5):
            log, _ = await _replay(True, ago, free)
            assert all(e[2] > 0 for e in log if e[1] == "filing-lines"), (free, ago, log)
            assert any(e[1] == "doc-history" for e in log), (free, ago, log)
            assert all(e[3] is None for e in log if e[1] == "doc-history"), (free, ago, log)
            old, _ = await _replay(False, ago, free)
            stalled_before += any(e[3] for e in old if e[1] == "doc-history")
    assert stalled_before > 0                                                          # the old order does stall in some of them


@pytest.mark.asyncio
async def test_two_light_jobs_due_at_once_both_start_before_doc_history():
    log, sup = await _replay(True, 85, 120, second=True, cal_ago_min=90)
    starts = [e[1] for e in log]
    assert starts.index("filing-lines") < starts.index("doc-history") and starts.index("cal") < starts.index("doc-history")
    st = await sup.state.load_all()
    for n in ("filing-lines", "cal"):
        assert st[n].last_success_at > NOW.astimezone(timezone.utc)                       # both done inside their promise


@pytest.mark.asyncio
async def test_the_reason_while_doc_history_lets_them_go_first():
    sup, clock = make(_jobs(True), now=NOW.astimezone(timezone.utc), free=0, probes={"doc-history": _yes, "filing-lines": _yes})
    clock.advance(seconds=600)
    await sup.state.ensure(sup.jobs, clock.now())
    st = await sup.state.load_all()
    for n, ago in (("doc-history", 20 * 60), ("filing-lines", 100), ("busy", 60)):    # busy not due; filing-lines 20 minutes from its promise
        st[n].last_success_at = st[n].last_attempt_at = clock.now() - timedelta(minutes=ago)
        st[n].last_status = "ok"
        await sup.state.save(st[n])
    await sup.step()
    st = await sup.state.load_all()
    assert st["doc-history"].state == "waiting" and st["doc-history"].state_reason.startswith("waiting: filing-lines would need the memory")
    assert "they start first" in st["doc-history"].state_reason
    assert "it runs alone" in st["filing-lines"].state_reason                         # at 0 MB free it takes the run-alone turn itself
    for _ in range(10):                                                                 # it starts after the turn's settle, doc-history after it
        clock.advance(seconds=60)
        await sup.step()
        for h in sup.runner.handles:
            if h.rc is None and h.job.name == "filing-lines":
                h.finish(0)
    assert sup.runner.started[0] == "filing-lines" and "doc-history" in sup.runner.started


@pytest.mark.asyncio
async def test_nothing_changes_when_no_light_job_would_be_urgent():
    """filing-lines just done (115 minutes of its promise left): doc-history starts as before, nothing is started early."""
    log, _ = await _replay(True, 5, 300)
    assert log[0][1] in ("busy", "doc-history") and [e[1] for e in log[:2]].count("doc-history") == 1


def test_doc_history_keeps_its_claim_promise_and_limits():
    """Only the flag is new: its weight (the memory it claims), promise, limits, hours, windows and arguments are as before."""
    dh = by_name({})["doc-history"]
    assert dh.steps_aside_for_urgent and dh.weight_mb == 110 and dh.max_runtime_min == 35 and dh.sla == Sla("hours", 30)
    assert dh.args == ("refresh-doc-history", "--max-minutes", "25", "--limit", "300") and dh.cls == "bulk" and dh.priority == 94
    assert dh.time_rule.ok(NOW) and dh.stall_min == 20 and dh.min_gap_min == 10
    assert [j.name for j in by_name({}).values() if j.steps_aside_for_urgent] == ["doc-history"]
    fl = by_name({})["filing-lines"]
    assert fl.interval_min == 15 and fl.sla == Sla("hours", 2) and fl.weight_mb == 120   # filing-lines' schedule unchanged


@pytest.mark.asyncio
async def test_the_memory_claim_is_the_same_with_and_without_the_rule():
    """doc-history's run-alone turn asks the same memory whichever order: the gate's numbers are untouched."""
    needs = []
    for flag in (False, True):
        sup, clock = make(_jobs(flag)[:1], now=NOW.astimezone(timezone.utc), free=0, probes={"doc-history": _yes})
        clock.advance(seconds=600)
        await sup.step()
        reason = (await sup.state.load_all())["doc-history"].state_reason
        needs.append((sup.weight_mb(sup.jobs["doc-history"]), reason.split("needs about ")[1].split(" MB")[0]))
    assert needs[0] == needs[1] and needs[0][1] == str(sup.weight_mb(sup.jobs["doc-history"]) + 100)   # its weight plus the bulk reserve, as before


def test_one_urgency_rule_for_the_supervisor_and_the_run():
    R = by_name({})
    fl = R["filing-lines"]
    from finlit.jobs.due import JobState
    st = JobState(job="filing-lines", first_seen_at=NOW - timedelta(days=3), last_success_at=NOW - timedelta(minutes=100))
    assert DH.urgent(fl, st, NOW) == urgent_waiting(fl, st, NOW) == "its promise ends in 20 min"
    assert DH.URGENT_WITHIN_MIN == URGENT_WITHIN_MIN == 30.0
    assert DH.only_near("its promise ends in 20 min") and not DH.only_near("late by 0.1 h") and not DH.only_near("inside its own deadline hours")


# ------------------------------------------------------------------------------------------------ the run: its first files before a nearly-late job
LINKS = [f"https://nsearchives.nseindia.com/corporate/zz899r1s{i}.pdf" for i in range(4)]
FL = "zz-899-fl"
CLAIM = "waiting: doc-history needs the memory to itself (about 140 MB) and runs alone first"


def _reg() -> dict:
    return {FL: dataclasses.replace(by_name({})["filing-lines"], name=FL)}


async def _setup(store_: Any, monkeypatch: Any, fl_ago_min: float) -> FakeFetcher:
    await _clean(store_)

    async def uni(conn, n):
        return list(SYMS)
    monkeypatch.setattr(DH, "universe", uni)
    monkeypatch.setattr(DH, "_registry", _reg)
    monkeypatch.setattr("finlit.jobs.resources.disk_percent", lambda path="/": 50.0)
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM job_state WHERE job = $1", FL)
        for i, link in enumerate(LINKS):
            await conn.execute("INSERT INTO doc_history (link, symbol, kind, title, filed, fy, quarter, source) VALUES "
                               "($1, $2, 'Call transcript', 'Transcript', current_date - 5 - $3::int, 2027, 2, 'feed')", link, SYMS[0], i)
        await conn.execute("INSERT INTO job_state (job, first_seen_at, last_success_at, state, state_reason) VALUES ($1, now() - interval '30 days', "
                           "now() - make_interval(secs => $3::float8 * 60), 'waiting', $2)", FL, CLAIM, fl_ago_min)
    return FakeFetcher({link: make_pdf([[f"{SYMS[0]} earnings call transcript"], ["Revenue grew; margin guidance about 4%"]]) for link in LINKS})


async def _done(store_: Any) -> None:
    async with store_.pool.acquire() as conn:
        await conn.execute("DELETE FROM job_state WHERE job = $1", FL)
    await _clean(store_)


@pg
async def test_27_december_04_59z_replayed_the_run_tries_its_first_two_files_then_steps_aside(store, monkeypatch):  # noqa: F811
    """As live at 04:59Z: filing-lines waiting behind the claim, 3 minutes from its promise. Before: 0 files, "its promise ends in 3 min". Now the
    run tries its first two files, keeps them, then gives filing-lines the lane at once."""
    f = await _setup(store, monkeypatch, 117)
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == LINKS[:DH.MIN_FIRST_FILES] and rep["yielded"]
        assert rep["stoppedBecause"].startswith(f"{FL} was waiting, its promise ends in")
        async with store.pool.acquire() as conn:
            kept = await conn.fetchval("SELECT count(*) FROM doc_history WHERE link = ANY($1::text[]) AND state = 'kept'", LINKS)
        assert kept == DH.MIN_FIRST_FILES
    finally:
        await _done(store)


@pg
async def test_a_late_job_still_gets_the_lane_at_once(store, monkeypatch):  # noqa: F811
    """26 Dec 04:50Z: calendars late by 1.1 h. A late job never waits for the first files."""
    f = await _setup(store, monkeypatch, 186)                                         # 3.1 h after its success, promise 2 h
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == [] and rep["stoppedBecause"].startswith(f"{FL} was waiting, late by 1.1 h")
    finally:
        await _done(store)


@pg
async def test_a_job_with_time_to_spare_still_waits_for_the_share(store, monkeypatch):  # noqa: F811
    f = await _setup(store, monkeypatch, 10)                                          # 110 minutes of its promise left
    try:
        rep = await DH.run(store, fetcher=f, max_minutes=5, gap_s=0)
        assert f.asked == LINKS and rep["stoppedBecause"] is None
    finally:
        await _done(store)


def test_the_floor_is_small_and_inside_the_share():
    assert DH.MIN_FIRST_FILES == 2 and DH.MIN_FIRST_FILES * DH.GAP_S < DH.MIN_SLICE_MIN * 60 and DH.URGENT_WITHIN_MIN > DH.MIN_SLICE_MIN


# ------------------------------------------------------------------------------------------------ only jobs that could start now hold it back
SUN_1228 = datetime(2026, 12, 27, 12, 28, tzinfo=IST)   # Sunday, no night or morning window open: a late job waits for a quiet moment


async def _held(sup) -> str:
    return (await sup.state.load_all())["doc-history"].state_reason or ""


async def _at(jobs, now, free=0, visitor=False, prep=None):
    sup, clock = make(jobs, now=now.astimezone(timezone.utc), free=free, probes={"doc-history": _yes, "filing-lines": _yes})
    sup.signals.visitor = visitor
    clock.advance(seconds=600)
    await sup.state.ensure(sup.jobs, clock.now())
    st = await sup.state.load_all()
    s = st["doc-history"]
    s.last_success_at = s.last_attempt_at = clock.now() - timedelta(hours=20)
    s.last_status = "ok"
    await sup.state.save(s)
    if prep:
        await prep(sup, clock)
    return sup, clock


@pytest.mark.asyncio
async def test_world_gold_late_while_visitors_are_on_the_site_does_not_hold_it_back():
    """06:58Z live: world-gold late (a 30-hour promise), "waiting for a quiet moment (visitors are on the site)". Its verdict is not due, so it
    cannot start now and does not hold doc-history back: doc-history goes on to its own turn."""
    wg = by_name({})["world-gold"]

    async def late(sup, clock):
        s = (await sup.state.load_all())["world-gold"]
        s.last_success_at = s.last_attempt_at = clock.now() - timedelta(hours=wg.sla.hours, minutes=20)   # 20 minutes past its promise
        s.last_status = "ok"
        await sup.state.save(s)
    sup, clock = await _at([by_name({})["doc-history"], wg], SUN_1228, visitor=True, prep=late)
    await sup.step()
    st = await sup.state.load_all()
    assert "quiet moment" in st["world-gold"].state_reason
    assert "would need the memory during this job's run" not in await _held(sup)
    for _ in range(15):
        clock.advance(seconds=60)
        await sup.step()
    assert "doc-history" in sup.runner.started


@pytest.mark.asyncio
async def test_a_light_job_in_its_retry_pause_does_not_hold_it_back():
    fl = by_name({})["filing-lines"]

    async def failed(sup, clock):
        s = (await sup.state.load_all())["filing-lines"]
        s.last_success_at = clock.now() - timedelta(minutes=110)                       # 10 minutes from its promise
        s.last_attempt_at = clock.now() - timedelta(minutes=1)
        s.last_status, s.consecutive_failures = "failed", 1
        s.retry_at = clock.now() + timedelta(minutes=30)                               # in its retry pause
        await sup.state.save(s)
    sup, clock = await _at([by_name({})["doc-history"], fl], NOW, prep=failed)
    await sup.step()
    assert "would need the memory during this job's run" not in await _held(sup)
    for _ in range(15):
        clock.advance(seconds=60)
        await sup.step()
    assert sup.runner.started[0] == "doc-history"


@pytest.mark.asyncio
async def test_held_back_at_most_an_hour_then_it_starts_anyway():
    """filing-lines is urgent and due but cannot start (both light places are taken by long runs): doc-history waits for it, but not for ever: after
    FIRST_BEFORE_MAX_WAIT_S it starts anyway (its run's two-file floor still holds)."""
    from finlit.jobs.supervisor import FIRST_BEFORE_MAX_WAIT_S
    longs = [light(f"long{i}", 1 + i, weight_mb=10, max_runtime_min=300, interval_min=24 * 60) for i in range(2)]

    async def near(sup, clock):
        s = (await sup.state.load_all())["filing-lines"]
        s.last_success_at = s.last_attempt_at = clock.now() - timedelta(minutes=100)
        s.last_status = "ok"
        await sup.state.save(s)
    sup, clock = await _at([by_name({})["doc-history"], by_name({})["filing-lines"], *longs], NOW, free=900, prep=near)
    started_at = None
    for minute in range(90):
        await sup.step()
        for h in sup.runner.handles:
            if h.rc is None:
                h.activity = clock.now().timestamp()
        if "doc-history" in sup.runner.started and started_at is None:
            started_at = minute
        if minute == 5:
            assert "filing-lines would need the memory" in await _held(sup)
        clock.advance(seconds=60)
    assert "filing-lines" not in sup.runner.started                                    # it never got a light place
    assert FIRST_BEFORE_MAX_WAIT_S == 3600 and started_at is not None and 59 <= started_at <= 62


TRACE: list = []
WAITS = __import__('re').compile(r'^waiting for (doc-history|memory|the CPU)|^waiting: .*needs the memory')   # dochistory.WAIT_SQL's reasons
# run lengths in minutes: the world jobs a minute, news-sentiment and technicals their long runs, the other light jobs two minutes
RUN_0658 = {"world-screen": 1, "world-wire": 1, "world-news": 1, "news-sentiment": 30, "technicals": 15, "commodity-history": 10, "doc-history": 25}
LIVE_0658 = {                                                                             # /api/jobs/status at 06:58Z: the waiting list, last success
    "news-sentiment": 30, "technicals": 4, "commodity-history": 10, "concalls": 5, "company-docs": 4.7, "connection-map": 10, "ai-cost-rollup": 10,
    "filing-lines": 1.9, "doc-articles": 6, "doc-kpis": 6, "kpi-registry": 6, "company-mix": 6, "reported-eps": 6, "results-reader": 6,
    "world-screen": 0.9, "world-wire": 0.9, "world-news": 0.9, "doc-history": 2}


@pytest.mark.asyncio
async def test_the_live_list_of_06_58z_replayed():
    """The jobs that waited at 06:58Z (news-sentiment holding the run-alone turn, 600 MB), each with its hours since its last success, at the
    container's 387 MB best and about 0 free between runs. doc-history (due, Sunday: its hours) starts within the replay, and at its start no
    waiting job is urgent for it, so its run keeps its share instead of stepping aside after two files."""
    R = by_name({})
    jobs = [R[n] for n in LIVE_0658]
    sup, clock = make(jobs, now=SUN_1228.astimezone(timezone.utc), free=387,
                      probes={**{j.probe: _no for j in jobs if j.probe}, "doc-history": _yes, "filing-lines": _yes})   # work waits for these two only
    clock.advance(seconds=600)
    await sup.state.ensure(sup.jobs, clock.now())
    st = await sup.state.load_all()
    for n, h in LIVE_0658.items():
        st[n].last_success_at = st[n].last_attempt_at = clock.now() - timedelta(hours=h)
        st[n].last_status = "ok"
        await sup.state.save(st[n])
    seen, dh_start, cut, stop = 0, None, None, None
    for minute in range(240):
        sup.resources.free_mb = max(0, 387 - sum(sup.weight_mb(r.job) for r in sup.running.values()))   # 387 MB with nothing running, less the jobs
        await sup.step()
        for name in sup.runner.started[seen:]:
            if name == "doc-history" and dh_start is None:
                dh_start = minute
                states = await sup.state.load_all()
                waiting = [n for n, s in states.items() if s.state == "waiting" and n != "doc-history"]
                cut = [n for n in waiting if urgent_waiting(sup.jobs[n], states[n], clock.now())]
        seen = len(sup.runner.started)
        if dh_start is not None and stop is None and "doc-history" in sup.running:   # while it reads: would a waiting job end the run?
            states = await sup.state.load_all()
            if any(s.state == "waiting" and n != "doc-history" and WAITS.search(s.state_reason or "") and urgent_waiting(sup.jobs[n], s, clock.now())
                   for n, s in states.items()):
                stop = minute - dh_start
        if minute % 20 == 0:
            TRACE.append((minute, (await sup.state.load_all())["doc-history"].state_reason))
        for h in sup.runner.handles:
            h.__dict__.setdefault("t0", clock.now().timestamp())
            if h.rc is None:
                h.activity = clock.now().timestamp()
                if clock.now().timestamp() - h.t0 >= RUN_0658.get(h.job.name, 2) * 60:
                    h.finish(0)
        clock.advance(seconds=60)
    assert dh_start is not None, "\n".join(f"{m}: {r[:150]}" for m, r in TRACE)
    assert cut == [] or dh_start >= 60, (dh_start, cut)                                # nothing urgent waits, or it waited its hour and the floor holds
    read_min = min(stop if stop is not None else 25, 25)                                # until a waiting job turns urgent, or its 25-minute run
    assert read_min >= 1                                                               # never the 8 to 20 seconds of 26 and 27 Dec
    print(f"doc-history starts after {dh_start} min; urgent waiting at its start: {cut}; it reads {read_min} min before a waiting job is urgent "
          f"(about {max(2, read_min * 60 // 8)} files at 8 s a file)")
