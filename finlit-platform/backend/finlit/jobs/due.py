"""When is a job due? Pure functions of (job, its stored state, the clock and a few facts): no I/O, no sleeping, so every rule is tested with a fake clock.

A job is DUE when something needs it now: its SLA is breached, a quiet window is open and the job has not run for long enough, its interval has passed,
its daily time has passed without a success, a probe says there is work, the freshness checker found its data stale, or a retry is owed. It is never
"missed": a late supervisor, a busy box or a restart simply find the job still due at the next look.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Mapping, Optional, Tuple

from .registry import Job, JobsConfig, disabled_reason
from .schedule import (IST, fmt_ist, in_active_hours, ist, is_weekday, latest_ready, market_hours, market_open, next_active_start, next_window_start, night_shift,
                       open_windows, session_ready_at, shift_start, window_open)

RETRY_STEPS_MIN = (30, 60, 120)        # after the 1st, 2nd, 3rd and later failure in a row; reset by a success
HELD_RETRY_MIN = 120                   # a job held after max_attempts failures is still retried this often
HELD_MAX_WAIT_MIN = 180                # whatever retry time is stored, a failed or held job is never left waiting longer than this after its last attempt
DEGRADED_RETRY_MIN = 240               # a job that finished degraded (essential step ok, an optional one not) is tried again after this long, without counting a failure
DEGRADED_RETRY_SLA_SHARE = 0.5         # ... but never after more than this share of the job's own promise in hours (degraded_retry_min)
NIGHT_RETRY_MIN = 30                   # in the night shift (23:00 to 08:00 IST) a failed job is tried again after at most this long ...
NIGHT_HELD_RETRY_MIN = 60              # ... and a held one after at most this long, so nothing is left undone by the morning
YIELD_RETRY_MIN = 2                    # a resumable job that reached its time cap yields and continues after this long


def retry_delay_min(failures: int) -> int:
    return RETRY_STEPS_MIN[min(max(failures, 1), len(RETRY_STEPS_MIN)) - 1]


def degraded_retry_min(job: Job) -> float:
    """How long a degraded job waits for its next try: DEGRADED_RETRY_MIN, but inside its own promise when that is shorter (27 Dec 2026, for #899:
    offload-dispatch, promised every 2 hours, ended degraded at 04:11 IST because one runner had not delivered; the 4-hour wait held back every pass
    of the job, so it was reported overdue from 06:11 and nothing it does (sending, expiring) ran until 08:11)."""
    if job.sla.kind != "hours" or not job.sla.hours:
        return DEGRADED_RETRY_MIN
    return min(DEGRADED_RETRY_MIN, max(job.interval_min or 0, job.sla.hours * 60 * DEGRADED_RETRY_SLA_SHARE))


def effective_retry_at(st: "JobState", now: Optional[datetime] = None) -> Optional[datetime]:
    """When the job is tried again: the stored retry time, but never later than HELD_MAX_WAIT_MIN after its last attempt (a held job, or a retry time
    written by an older rule, cannot leave a job waiting for days). In the night shift the wait is at most NIGHT_RETRY_MIN (NIGHT_HELD_RETRY_MIN when held),
    so a job that failed at night gets several more tries before the morning. A degraded job keeps its own, longer rhythm."""
    if st.retry_at is None:
        return None
    if st.last_status == "partial" or st.last_attempt_at is None:
        return st.retry_at
    cap = HELD_MAX_WAIT_MIN
    if now is not None and night_shift(now):
        cap = NIGHT_HELD_RETRY_MIN if st.held_until else NIGHT_RETRY_MIN
    return min(st.retry_at, st.last_attempt_at + timedelta(minutes=cap))


@dataclass
class JobState:
    job: str
    first_seen_at: Optional[datetime] = None
    last_success_at: Optional[datetime] = None
    last_attempt_at: Optional[datetime] = None
    last_status: Optional[str] = None
    next_due_at: Optional[datetime] = None
    consecutive_failures: int = 0
    retry_at: Optional[datetime] = None
    held_until: Optional[datetime] = None
    held_reason: Optional[str] = None
    forced_at: Optional[datetime] = None
    forced_attempts: int = 0
    state: str = "idle"
    state_reason: Optional[str] = None
    running: bool = False


@dataclass
class PauseInfo:
    until: datetime
    by: Optional[str] = None
    since: Optional[datetime] = None
    legacy: bool = False


@dataclass
class Ctx:
    now: datetime
    pause: Optional[PauseInfo] = None
    visitor_active: bool = False
    alerts_active: bool = True
    probes: Dict[str, Optional[bool]] = field(default_factory=dict)
    env: Mapping[str, str] = field(default_factory=dict)
    config: JobsConfig = field(default_factory=JobsConfig)


@dataclass
class Verdict:
    state: str                       # idle | due | waiting | held | disabled | running
    reason: str
    due: bool = False
    next_due_at: Optional[datetime] = None


@dataclass
class SlaStatus:
    applicable: bool
    deadline: Optional[datetime]
    age_hours: Optional[float]
    lateness_hours: float
    breached: bool
    overdue: bool                   # more than 1.5 x the SLA


def _hours(a: datetime, b: datetime) -> float:
    return (a - b).total_seconds() / 3600.0


def _active_add(anchor: datetime, hours: float, span: Tuple[int, int]) -> datetime:
    """anchor + hours of ACTIVE time (the clock only runs inside the active hours, IST)."""
    t = anchor if in_active_hours(anchor, span) else next_active_start(anchor, span)
    rem = timedelta(hours=hours)
    for _ in range(400):
        i = ist(t)
        seg_end = i.replace(hour=span[1], minute=59, second=59, microsecond=0)
        avail = seg_end - i
        if rem <= avail:
            return t + rem
        rem -= avail
        t = next_active_start(seg_end + timedelta(seconds=1), span)
    return t


def _first_ready_after(t: datetime) -> datetime:
    """The first trading-day data-final moment (18:30 IST) strictly after t."""
    d = ist(t).date()
    for _ in range(12):
        if is_weekday(d) and session_ready_at(d) > t:
            return session_ready_at(d)
        d += timedelta(days=1)
    return session_ready_at(d)


def close_owed_since(job: Job, st: JobState, now: datetime) -> Optional[datetime]:
    """24 Dec 2026: since when a live-price job (a daily_at with Sla.market_hours, or with a market interval and a slower idle one: listing 15:50 IST,
    quotes 15:47 IST) owes the day's closing prices, or None. It owes
    them from its daily time on a weekday until a run that started after the close succeeds, through the night and the weekend, up to the next open
    (from there its market-hours promise holds). Pure: tested."""
    if not (job.sla.market_hours or (job.interval_market and job.interval_idle_min)) or not job.daily_at or market_open(now):
        return None
    t = ist(now)
    due = t.replace(hour=job.daily_at[0], minute=job.daily_at[1], second=0, microsecond=0)
    while due > t or not is_weekday(due.date()):
        due -= timedelta(days=1)
    return due if st.last_success_at is None or st.last_success_at < due else None


def sla_status(job: Job, st: JobState, now: datetime) -> SlaStatus:
    sla = job.sla
    if sla.kind == "none" or not sla.hours:
        return SlaStatus(False, None, None, 0.0, False, False)
    anchor = st.last_success_at or st.first_seen_at or now
    age = _hours(now, st.last_success_at) if st.last_success_at else None
    if sla.kind == "hours":
        deadline = anchor + timedelta(hours=sla.hours)
    elif sla.kind == "active":
        deadline = _active_add(anchor, sla.hours, job.active_hours or (8, 23))
    else:   # session: a success must exist after each trading day's data is final; overdue sla.hours after the FIRST session that was missed
        deadline = _first_ready_after(anchor) + timedelta(hours=sla.hours)
    span = sla.hours
    if sla.market_hours and market_open(now):
        # 24 Dec 2026: in market hours a run within market_hours of the later of the last success and today's open (the frozen listing, 07:48Z)
        from datetime import time as _time
        opened = datetime.combine(ist(now).date(), _time(9, 15), IST)
        start = max(anchor, opened)     # stored times are timezone-aware UTC (as the age above needs); C2's review: no naive branch
        mdeadline = start + timedelta(hours=sla.market_hours)
        if mdeadline < deadline:
            deadline, span = mdeadline, sla.market_hours
    owed = close_owed_since(job, st, now)
    if owed is not None and sla.market_hours and owed + timedelta(hours=sla.market_hours) < deadline:
        deadline, span = owed + timedelta(hours=sla.market_hours), sla.market_hours     # the closing prices, within the same hour of their daily time
    late = _hours(now, deadline)
    return SlaStatus(True, deadline, age, max(late, 0.0), late > 0, late > 0.5 * span)


# The urgency rule a job that steps aside for others reads (dochistory.waiting_for_me; R1, #899): here, in the light jobs package, so the supervisor
# reads the same rule without importing the job's module (fastapi and the rest stay out of the supervisor's own memory).
URGENT_WITHIN_MIN = 30.0                # a waiting job whose promise ends within this is treated as late (dochistory.URGENT_WITHIN_MIN is this)


def in_deadline_hours(job: Job, now: datetime) -> bool:
    """A job that may START only in a few hours of the day and continues after them (the sector job: new builds 03:30 to 07:30 IST): inside them."""
    tr = job.time_rule
    return tr is not None and tr.continue_until is not None and tr.ok(ist(now))


def urgent_waiting(job: Optional[Job], st: Optional[JobState], now: datetime) -> Optional[str]:
    """Why the waiting `job` (with its JobState `st`) cannot wait through another job's run, or None when it has time to spare: past its promise,
    within URGENT_WITHIN_MIN of it, or inside its own deadline hours. A job with no time promise, or with no job or state, is never urgent. Pure."""
    if job is None or st is None:
        return None
    if in_deadline_hours(job, now):
        return "inside its own deadline hours"
    sla = sla_status(job, st, now)
    if not sla.applicable or sla.deadline is None:
        return None
    if sla.breached:
        return f"late by {sla.lateness_hours:.1f} h"
    left = (sla.deadline - now).total_seconds() / 60
    return f"its promise ends in {left:.0f} min" if left <= URGENT_WITHIN_MIN else None


def _day_ok(job: Job, now: datetime) -> bool:
    return (job.day_rule is None or job.day_rule(ist(now).date())) and (job.time_rule is None or job.time_rule.ok(ist(now)))


def _age_h(st: JobState, now: datetime) -> float:
    return _hours(now, st.last_success_at) if st.last_success_at else float("inf")


def _visitor_gate(job: Job, ctx: Ctx) -> Tuple[bool, Optional[float]]:
    """(allowed, interval override in minutes)."""
    g = job.visitor_gate
    if not g:
        return True, None
    if g.startswith("env:"):
        return (ctx.env.get(g[4:], "0") != "1" or ctx.visitor_active), None
    if g == "visitor":
        return ctx.visitor_active, None
    if g == "alerts":
        return ctx.alerts_active, None
    if g == "visitor_or_alerts":
        if ctx.visitor_active:
            return True, job.interval_min
        return ctx.alerts_active, job.interval_idle_min or job.interval_min
    return True, None


def _window_hit(job: Job, st: JobState, ctx: Ctx) -> Optional[str]:
    now = ctx.now
    if not _day_ok(job, now):
        return None
    age = _age_h(st, now)
    for wr in job.windows:
        if not window_open(wr.window, now):
            continue
        if wr.not_before and (ist(now).hour, ist(now).minute) < wr.not_before:
            continue
        if job.sla.kind == "session":
            _, ready = latest_ready(now)
            if not st.last_success_at or st.last_success_at < ready:
                return f"{wr.window.lower().replace('_', '-')} window is open and the latest session's data is not processed yet"
            continue
        if age >= wr.min_age_h:
            return f"{wr.window.lower().replace('_', '-')} window is open"
    return None


NIGHT_OWED_TEXT = "the night shift from"      # the reason of a makes_up_by_day job that is due only because its night was missed (the supervisor reads it)


def night_owed_since(job: Job, st: JobState, now: datetime) -> Optional[datetime]:
    """Since when a first_in_shift job (mf) owes the run of the latest night shift: 23:00 IST of that shift, until a run that ended after it
    succeeds; None for every other job. It holds through the day after a missed night (29 Dec 2026, #881: neither window nor promise brought mf
    back before 11:21 IST, while every fund page lacked the day's NAV). Pure: tested."""
    if not job.first_in_shift:
        return None
    t = ist(now)
    start = t.replace(hour=23, minute=0, second=0, microsecond=0)
    if start > t:
        start -= timedelta(days=1)
    if not _day_ok(job, start) or (st.last_success_at is not None and st.last_success_at >= start):
        return None
    # an evening run young enough for the night window is the night's run too (facts, 14 hours): nothing is owed
    age = min((wr.min_age_h for wr in job.windows if wr.window == "NIGHT"), default=0.0)
    if st.last_success_at is not None and st.last_success_at + timedelta(hours=age) > start:
        return None
    return start


def _night_carry(job: Job, st: JobState, ctx: Ctx) -> Optional[str]:
    """23 Dec 2026 (for #899, the coordinator: learning-loop was due all through its NIGHT window behind run-alone turns, then read "up to date" at 05:00
    IST with its last success 27 hours old): NIGHT and MORNING are one night shift (NIGHT_SHIFT). A job with a NIGHT window (and no MORNING window of its
    own) that was due in tonight's NIGHT window and has not started since keeps its turn while the MORNING window of the same shift is open; never
    into the day. A run started tonight (a failure follows the retry rule) or a job not yet old enough by the window's end does not carry."""
    now = ctx.now
    rules = [wr for wr in job.windows if wr.window == "NIGHT"]
    if not rules or any(wr.window == "MORNING" for wr in job.windows) or job.sla.kind == "session" or not window_open("MORNING", now):
        return None
    start = shift_start(now)
    if start is None or not _day_ok(job, start):
        return None
    end = start + timedelta(hours=6)                     # 05:00 IST, when NIGHT closes
    if st.last_attempt_at is not None and st.last_attempt_at >= start:
        return None
    for wr in rules:
        due_from = start
        if wr.not_before:
            due_from = max(due_from, start.replace(hour=wr.not_before[0], minute=wr.not_before[1]))
        if st.last_success_at is not None:
            due_from = max(due_from, st.last_success_at + timedelta(hours=wr.min_age_h))
        if due_from < end:
            return f"due in the night window from {fmt_ist(due_from)} and not started: its turn continues in the morning window of the same night shift"
    return None


# A late job waits for a quiet moment (no visitors) at most this long, then runs anyway: the screens job waited a whole day behind visitors on 13 Nov 2026,
# so the 12 Nov lists were never stored (task #64, D-1). Jobs never stop: a wait is bounded.
SOFT_WAIT_MAX_H = 2.0


def need(job: Job, st: JobState, ctx: Ctx) -> Tuple[bool, str, bool]:
    """(needed, why, soft): soft = a SLA breach that waits for a quiet moment instead of starting now."""
    now = ctx.now
    if st.forced_at and (st.last_attempt_at is None or st.last_attempt_at < st.forced_at):
        return True, "its data is stale (freshness check): running now", False
    retry_at = effective_retry_at(st, now)
    if retry_at and now >= retry_at:
        return True, f"retrying after {st.last_status or 'a failed run'} (attempt {st.consecutive_failures + 1})", False
    if st.last_success_at is None and job.catchup:
        return True, "has never succeeded: catching up", False
    w = _window_hit(job, st, ctx)
    w = w or _night_carry(job, st, ctx)
    if w:
        return True, w, False
    age_min = _age_h(st, now) * 60
    allowed, override = _visitor_gate(job, ctx)
    probe = ctx.probes.get(job.probe) if job.probe else None
    if job.probe and probe is True and (st.last_attempt_at is None or _hours(now, st.last_attempt_at) * 60 >= job.min_gap_min) and _day_ok(job, now):
        return True, f"there is work waiting ({job.probe})", False
    interval = override or job.interval_min
    if interval and allowed and _day_ok(job, now) and in_active_hours(now, job.active_hours) and (not job.interval_market or market_hours(now)) \
            and age_min >= interval and not (job.probe and probe is False):
        return True, f"every {interval:g} minutes", False
    if job.daily_at and _day_ok(job, now):
        t = ist(now).replace(hour=job.daily_at[0], minute=job.daily_at[1], second=0, microsecond=0)
        if now >= t and (st.last_success_at is None or st.last_success_at < t):
            return True, f"daily run from {job.daily_at[0]:02d}:{job.daily_at[1]:02d} IST has not succeeded yet", False
    sla = sla_status(job, st, now)
    owed = night_owed_since(job, st, now)
    if job.makes_up_by_day and owed is not None and not (sla.breached and sla.lateness_hours > min(job.sla.hours, SOFT_WAIT_MAX_H)):
        return True, f"{NIGHT_OWED_TEXT} {fmt_ist(owed)} has not brought it yet, so it runs by day, whoever is on the site", False
    if sla.breached:
        if open_windows(now) or not ctx.visitor_active or sla.lateness_hours > min(job.sla.hours, SOFT_WAIT_MAX_H):
            return True, f"SLA breached by {sla.lateness_hours:.1f} h", False
        return True, f"SLA breached by {sla.lateness_hours:.1f} h; waiting for a quiet moment (visitors are on the site)", True
    return False, "", False


def continues_after_hours(job: Job, st: JobState, now: datetime) -> bool:
    """True when a resumable job may continue outside its time rule's hours: its last run today (IST) was cut by its time cap or a restart (timeout or
    killed), and it is still before the rule's continue_until. Every run of the day started in the hours (a continuation only follows one), so this
    finishes the run that began there; it never starts a new one (10 Dec 2026: the sector job, TimeRule.continue_until)."""
    tr = job.time_rule
    if tr is None or tr.continue_until is None or not job.resumable or st.last_status not in ("timeout", "killed") or st.last_attempt_at is None:
        return False
    t = ist(now)
    return ist(st.last_attempt_at).date() == t.date() and (t.hour, t.minute) < tr.continue_until


def catches_up_after_hours(job: Job, st: JobState, now: datetime) -> bool:
    """True when a job whose hours were missed today may start one build outside them (18 Dec 2026, TimeRule.catch_up_from): a weekday (IST), between
    catch_up_from and continue_until, no run of it started today, and its session promise is already late. A run that started today (in its hours or
    by this catch-up) never qualifies again, so it is one build at most; its continuation follows continues_after_hours as before."""
    tr = job.time_rule
    if tr is None or tr.catch_up_from is None or tr.continue_until is None:
        return False
    t = ist(now)
    if not is_weekday(t.date()) or not (tr.catch_up_from <= (t.hour, t.minute) < tr.continue_until):
        return False
    if st.last_attempt_at is not None and ist(st.last_attempt_at).date() == t.date():
        return False
    return sla_status(job, st, now).breached


def evaluate(job: Job, st: JobState, ctx: Ctx) -> Verdict:
    now = ctx.now
    off = disabled_reason(job, ctx.env)
    if off:
        return Verdict("disabled", off)
    if job.external:
        return Verdict("idle", "kept alive by deploy/scheduler.sh")
    if st.running:
        return Verdict("running", "running")
    # Hours of the week the job may start in (the sector job: its mornings and weekend nights). Checked first: a retry, a freshness force and a breached
    # SLA all wait for the next allowed moment; the continuation of today's resumable run waits only when the rule has no continue_until.
    if job.time_rule and not job.time_rule.ok(ist(now)) and not continues_after_hours(job, st, now) and not catches_up_after_hours(job, st, now):
        nxt = job.time_rule.next_start(ist(now))
        return Verdict("idle", f"{job.time_rule.text}; next from {fmt_ist(nxt)}", False, nxt)
    retry_at = effective_retry_at(st, now)
    if retry_at and now < retry_at:
        if st.last_status == "partial":     # finished with its essential step done: degraded, not failed; the next try is a courtesy, not a retry of a failure
            return Verdict("degraded", f"degraded: {st.state_reason or 'an optional step did not work'}; next try at {fmt_ist(retry_at)}", False, retry_at)
        held = st.consecutive_failures >= job.max_attempts
        why = f"{'held after ' + str(st.consecutive_failures) + ' failures in a row; ' if held else ''}retry at {fmt_ist(retry_at)} after {st.last_status or 'a failed run'}"
        return Verdict("held" if held else "waiting", why, False, retry_at)
    needed, why, soft = need(job, st, ctx)
    if not needed:
        return Verdict("idle", "up to date", False, next_due_at(job, st, ctx))
    # The pause never stops scheduled work: not in the morning, after-close or night window, and not for a job already past its promise.
    if job.honours_pause and ctx.pause and not open_windows(now) and not sla_status(job, st, now).breached:
        return Verdict("waiting", f"paused by the admin until {fmt_ist(ctx.pause.until)}; resumes automatically (wanted: {why})", False, ctx.pause.until)
    if soft:
        return Verdict("waiting", why, False, None)
    return Verdict("due", why, True, now)


def next_due_at(job: Job, st: JobState, ctx: Ctx) -> Optional[datetime]:
    """Best estimate of when the job next becomes due (for the status page); None when nothing is scheduled."""
    if job.external or disabled_reason(job, ctx.env):
        return None
    now = ctx.now
    cands: List[datetime] = []
    if effective_retry_at(st, now) and effective_retry_at(st, now) > now:
        cands.append(effective_retry_at(st, now))
    base = st.last_success_at or now
    if job.interval_min:
        t = base + timedelta(minutes=job.interval_min)
        if job.active_hours and not in_active_hours(t, job.active_hours):
            t = next_active_start(t, job.active_hours)
        cands.append(max(t, now))
    for wr in job.windows:
        s = next_window_start(wr.window, now)
        for _ in range(9):
            t = s
            if wr.not_before:
                t = t.replace(hour=wr.not_before[0], minute=wr.not_before[1])
            if st.last_success_at and job.sla.kind != "session" and not job.probe:
                t = max(t, st.last_success_at + timedelta(hours=wr.min_age_h))
            if (job.day_rule is None or job.day_rule(ist(t).date())) and (job.time_rule is None or job.time_rule.ok(ist(t))):
                cands.append(t)
                break
            s += timedelta(days=1)
    if job.daily_at:
        d = ist(now).date()
        for k in range(9):
            t = datetime(d.year, d.month, d.day, job.daily_at[0], job.daily_at[1], tzinfo=IST) + timedelta(days=k)
            if t > now and (job.day_rule is None or job.day_rule(t.date())) and (job.time_rule is None or job.time_rule.ok(t)):
                cands.append(t)
                break
    sla = sla_status(job, st, now)
    if sla.deadline:
        cands.append(max(sla.deadline, now))
    return min(cands) if cands else None
