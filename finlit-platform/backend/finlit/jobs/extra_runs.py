"""When an EXTRA run, forced by the freshness check, may start (29 Dec 2026, for #899; the coordinator, the owner's written yes asked for).

The freshness check (Supervisor.check_freshness) forces every owner of a stale dataset due now (JobState.forced_at), at most FORCE_MAX_ATTEMPTS
times. Measured live: on 28 Dec prism (800 MB) started such a run at 10:25 IST and the shared live price stood 59 minutes; on 29 Dec technicals ran
08:42-09:28 and again 10:25-11:10 on the force, so the price stood from 10:18 to 11:12 (54 minutes), and at 11:11, one minute after an ok run, it
was due a third time. The judgement was right each time (29 Dec: 2,636 of 5,872 reports behind, 1,705 still on 24 Dec's bars; a run updates about
1,400 before its limit or the site backend stops it), so nothing is hidden: only when the extra run starts changes.

Two rules, for a run that is due ONLY because of the force (its regular schedule, windows, probe and retries would not make it due now):
1. It keeps the job's own min_gap_min after its last good run, at least EXTRA_MIN_GAP_MIN (technicals has none): a force right after an ok run
   waits for the gap, then runs if the data is still stale.
2. A long job (bulk or audit) that owns no market-live dataset (quotes, ticker), whose own promise ends after the close (or that has none), does
   not START from 08:30 to 15:30 IST on a trading day (a weekday that is not a listed exchange holiday); after 15:30 it waits while the day's
   closing prices are owed or written, and starts at 16:50 IST at the latest. A job past its promise, or whose promise ends inside market hours,
   starts as before.
Nothing is skipped: the force stays set and the run starts the moment its rule allows. Regular runs, windows, limits, retries and promises are
unchanged; a job already running is never touched. Tests: tests/test_extra_runs_899.py."""
from __future__ import annotations

import dataclasses
from datetime import date, datetime, time, timedelta
from typing import Optional

from .deploy_gate import LONG_CLASSES
from .due import Ctx, JobState, evaluate, sla_status
from .registry import Job
from .schedule import IST, fmt_ist, ist

HOLD_FROM = time(8, 30)       # IST: the pre-open quotes and listing runs come first from here
CLOSE = time(15, 30)          # IST
LATEST = time(16, 50)         # IST: freshness.CLOSE_RUN_BY, the closing prices' run is due at 15:50 and promised within the hour
EXTRA_MIN_GAP_MIN = 120       # a forced run's gap after a good run, for a job with no (or a shorter) min_gap_min of its own
MARKET_LIVE = frozenset({"quotes", "ticker"})     # supervisor.MARKET_LIVE_OWNS (kept equal by a test)


def trading_day(d: date) -> bool:
    """A weekday that is not a listed exchange holiday (finedge_capture.exchange_holidays, the one list)."""
    if d.weekday() >= 5:
        return False
    try:
        from ..finedge_capture import exchange_holidays
        return d not in exchange_holidays()
    except Exception:   # the list cannot be read: a weekday counts as a trading day (the safe side for the live prices)
        return True


def forced_only(job: Job, st: Optional[JobState], ctx: Ctx) -> bool:
    """True when the job is due now only because the freshness check forced it: without the force it would not be due."""
    if st is None or st.forced_at is None or (st.last_attempt_at is not None and st.last_attempt_at >= st.forced_at):
        return False
    return not evaluate(job, dataclasses.replace(st, forced_at=None), ctx).due


def hold(job: Job, st: Optional[JobState], ctx: Ctx, closing: bool) -> Optional[str]:
    """Why a forced-only run does not start now (the job's waiting line), or None. `closing`: the day's closing prices are owed or being written
    (a live-price job owes them or is running). Pure apart from the holiday list: tested."""
    if not forced_only(job, st, ctx):
        return None
    now = ctx.now
    gap = max(job.min_gap_min or 0, EXTRA_MIN_GAP_MIN)
    if st.last_success_at is not None and now - st.last_success_at < timedelta(minutes=gap):
        return (f"waiting: an extra run for stale data keeps {gap} minutes after the last good run; it starts at "
                f"{fmt_ist(st.last_success_at + timedelta(minutes=gap))} if the data is still stale (29 Dec 2026, #899)")
    if job.cls not in LONG_CLASSES or MARKET_LIVE & set(job.owns or ()):
        return None
    i = ist(now)
    if not trading_day(i.date()) or not (HOLD_FROM <= i.time() < LATEST):
        return None
    close = datetime.combine(i.date(), CLOSE, IST)
    deadline = sla_status(job, st, now).deadline
    if deadline is not None and deadline <= close:
        return None              # its promise ends inside market hours (or has passed): it starts now, as before
    if i.time() < CLOSE:
        return ("waiting: an extra run for stale data of a long job does not start in market hours (08:30 to 15:30 IST on a trading day; its "
                "promise ends after the close); it starts once the day's closing prices are written, at 16:50 IST at the latest (29 Dec 2026, #899)")
    if closing:
        return "waiting: an extra run for stale data starts once the day's closing prices are written, at 16:50 IST at the latest (29 Dec 2026, #899)"
    return None
