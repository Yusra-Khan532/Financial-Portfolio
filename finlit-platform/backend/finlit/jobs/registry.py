"""The declarative list of every background job (docs/JOBS.md, "How to add a job").

!!! THE FOUNDER'S RULE (7 Nov 2026), above every other line in this package: background jobs NEVER stop. Every scheduled job runs every day and
!!! completes every day. Never switch off, pause, skip, disable or weaken a job, its schedule, its time limit or its retries. See JOBS_RULE below.

One Job per thing the supervisor runs. Nothing here runs anything: due.py decides WHEN from this data, supervisor.py runs it.
Changing a schedule, an SLA or a priority is a one-line edit here plus a test; there is no scheduling logic to touch.

Fields in plain words
  cls            bulk: strictly one (BULK_CONCURRENCY) at a time, niced, first by priority. light: up to LIGHT_CONCURRENCY beside the bulk job.
                 audit: slow checks that are never urgent (coverage, integrity): their own lane, one (AUDIT_CONCURRENCY) at a time, niced, so a 15-minute audit can never hold a light slot that results or calendars are waiting for.
                 ondemand: its own always-on process kept by deploy/scheduler.sh (visible in the status, never started by the supervisor).
  windows        quiet windows in which the job runs when its last success is at least min_age_h old (not_before: not earlier than that IST time).
  interval_min   also run when the last success is this old (inside active_hours / market hours when those are set).
  daily_at       also run once a day from this IST time (until it has succeeded since).
  day_rule       the job's windows / daily_at / interval apply only on days where this is true (Saturday, weekdays ...); never starves: the SLA still applies.
  sla            the freshness promise. 'hours': a success within N hours. 'active': N hours, counted only from 08:00 IST (results). 'session': a success
                 after the latest trading day's data is final (18:30 IST), and overdue N hours after that. 'none': no promise (visitor-driven jobs).
  probe          a cheap question ("is there anything to do?") asked at most every 5 minutes; the job runs when the answer is yes (unknown = run on the clock).
  prerequisites  jobs that must not be running or due right now (a failing prerequisite never blocks for long: it is held or in backoff).
  resumable      the job continues where it stopped, so reaching max_runtime is a polite yield (retried in 2 minutes), not a failure.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Mapping, Optional, Tuple

from .. import finedge_end


JOBS_RULE = ('Background jobs NEVER stop. Every scheduled job runs every day and completes every day. Never switch off, pause, skip, disable or weaken a job, its schedule, its time limit or its retries, and never ship a change that leaves a job stopped or unfinished. If a job cannot complete, the cause is fixed the same day. One job stopping, failing or being switched off never stops any other job: the others keep running on the data that is there. Only the founder can make an exception, in writing, for a named job (now: the sector job, which runs every morning before the market opens and on weekend nights by the owner\'s decisions of 18 Nov and 5 Dec 2026).')
"""The founder's rule for every background job, shown on GET /api/jobs/status and in the Admin Console. Do not weaken it."""


@dataclass(frozen=True)
class WindowRun:
    window: str
    min_age_h: float
    not_before: Optional[Tuple[int, int]] = None


@dataclass(frozen=True)
class Sla:
    kind: str = "none"          # none | hours | active | session
    hours: float = 0.0
    # 24 Dec 2026 (the coordinator, member-visible: listing stood at 10:31 IST for 2 h 50 min with the market open and its row said "not late"):
    # in market hours the job also promises a run within this many hours, counted from the later of its last success and the day's open
    # (due.sla_status); outside market hours `hours` alone holds
    market_hours: Optional[float] = None


@dataclass(frozen=True)
class Gate:
    """An environment switch. kind 'equals': enabled only when env[var] == wants (default used when unset). kind 'set': enabled when env[var] is non-empty."""
    var: str
    message: str
    wants: str = "1"
    default: str = "1"
    kind: str = "equals"
    forced: bool = False        # an always-on job: no environment value can switch it off (the founder's rule: scheduled night jobs never stop)

    def disabled_reason(self, env: Mapping[str, str]) -> Optional[str]:
        if self.forced:
            return None
        if self.kind == "set":
            return None if env.get(self.var) else self.message
        return None if str(env.get(self.var, self.default)).strip() == self.wants else self.message


@dataclass(frozen=True)
class TimeRule:
    """The hours of the week (IST) a job may start in, checked before everything else: its windows, retries after a failure, the continuation of a
    resumable run, a freshness force and a breached SLA all wait for the next allowed moment. `ok(t)` takes an IST datetime; `next_start(t)` gives the
    next allowed moment at or after t; `text` is the sentence shown in the status."""
    ok: Callable[[datetime], bool]
    next_start: Callable[[datetime], datetime]
    text: str
    # 10 Dec 2026: the CONTINUATION of a resumable run that started in these hours today and was cut by its time cap or a restart (status timeout or
    # killed) may still start until this IST time the same day (due.continues_after_hours). New runs, retries after a failure, freshness forces and
    # breached SLAs still wait for the hours. None: continuations wait too.
    continue_until: Optional[tuple[int, int]] = None
    # 18 Dec 2026: a MISSED day. When no run of this job started today (IST, a weekday) and its session promise is already late, one new build may start
    # from this IST time until continue_until (due.catches_up_after_hours). The sector job: its 03:30 to 07:30 start fell in a night the server spent
    # out of memory, so the board would have stayed on the older session until the next morning. None: a missed morning waits for the next hours.
    catch_up_from: Optional[tuple[int, int]] = None
    # 27 Dec 2026 (for #899, the coordinator: deep-auto's Saturday run of 26 Dec never started): the only start of the week. Inside these hours a due
    # job of this rule takes the run-alone turn itself when it does not fit (Supervisor plan.weekly), as the sector build does in its own hours, so it
    # gets its one weekly chance; never ahead of a job past its promise or one inside its own deadline hours. SATURDAY_NIGHT only.
    weekly_chance: bool = False


# The sector job (owner, 18 Nov 2026): market data changes only on weekdays and the job is heavy (about 2.5 h of one core), so it runs once a week on the
# weekend nights, after every daily and weekly job of the night: Saturday 23:00 IST to Sunday 08:00 (the main run), and Sunday 23:00 to Monday 03:30 as a
# catch-up, so a 90-minute run started at the latest moment still ends by 05:00, before Monday morning's jobs. Never on a weekday night.
def _weekend_nights(t: datetime) -> bool:
    wd, hm = t.weekday(), (t.hour, t.minute)
    return (wd == 5 and hm >= (23, 0)) or (wd == 6 and (hm < (8, 0) or hm >= (23, 0))) or (wd == 0 and hm < (3, 30))


def _weekend_nights_next(t: datetime) -> datetime:
    if _weekend_nights(t):
        return t
    for k in range(8):
        d = (t + timedelta(days=k)).replace(second=0, microsecond=0)
        for h in ((23, 0),) if d.weekday() in (5, 6) else ():
            c = d.replace(hour=h[0], minute=h[1])
            if c >= t:
                return c
    return t + timedelta(days=7)


WEEKEND_NIGHTS = TimeRule(_weekend_nights, _weekend_nights_next,
                          "runs only on weekend nights, after every other job of the night: Saturday 23:00 to Sunday 08:00 IST, and Sunday 23:00 to Monday 03:30 as a catch-up")


# 5 Dec 2026 (owner: "it can be daily updated as well"): the sector job now reads FinLit's own price store (finlit/sector_feed.py) instead of waiting on NSE's
# archive, so it builds every morning on the previous session's close: from 03:30 IST, after the night's daily jobs, with the last start at 07:30 so a 90-minute
# run ends by 09:00, before the market opens at 09:15. The weekend nights stay as before (they also give it the long-job lane to itself first, first_in).
SECTOR_MORNING = ((3, 30), (7, 30))


def _sector_hours(t: datetime) -> bool:
    return _weekend_nights(t) or SECTOR_MORNING[0] <= (t.hour, t.minute) < SECTOR_MORNING[1]


def _sector_hours_next(t: datetime) -> datetime:
    if _sector_hours(t):
        return t
    morning = t.replace(hour=SECTOR_MORNING[0][0], minute=SECTOR_MORNING[0][1], second=0, microsecond=0)
    if morning < t:
        morning += timedelta(days=1)
    return min(morning, _weekend_nights_next(t))


# 10 Dec 2026 (owner, 8 Dec: "it should be updated daily"): a run takes 77 to 95 minutes, so one that started after about 06:00 reached its 90-minute cap
# after 07:30 and its continuation could not start: on 8 and 10 Dec the board stayed on the older session all day. The run that started in its hours may
# now continue until the 15:30 close (SECTOR_CONTINUE_UNTIL); a new build still starts only from 03:30 to 07:30 (or on the weekend nights).
# 11 Dec 2026: the morning's run was killed at 15:08 IST (the supervisor restarted 14 times that afternoon) and its continuation could not start after
# 15:30, so the board missed a whole session. A run that began in its hours and was cut by its cap or a restart now
# continues until 21:30 IST the same day, so the slice ends by 23:00, before the weekday night's chain; a new build still starts only 03:30 to 07:30.
# 18 Dec 2026: the morning's build never started (the server was out of memory from 01:00 to 04:10 UTC, 06:30 to 09:40 IST, past the 07:30 last start), so
# the board would have missed the 17 Dec session all day. A weekday whose morning build did not start at all, with the board already late on its session,
# now gets one build after the market closes: from 15:45 IST, until the same 21:30 (catch_up_from). Never during market hours, never a second build.
SECTOR_CONTINUE_UNTIL = (21, 30)
SECTOR_CATCH_UP_FROM = (15, 45)
SECTOR_HOURS = TimeRule(_sector_hours, _sector_hours_next,
                        "runs every morning from 03:30 IST, after the night's daily jobs, with the last start at 07:30 so it ends before the market opens "
                        "(a run cut by its time limit or a restart continues until 21:30 the same day; a weekday whose morning build did not start and whose board is late "
                        "builds once from 15:45 to 21:30); also on weekend nights (Saturday 23:00 to Sunday 08:00, Sunday 23:00 to Monday 03:30)",
                        continue_until=SECTOR_CONTINUE_UNTIL, catch_up_from=SECTOR_CATCH_UP_FROM)


# Task #560 (6 Dec 2026): the filing history's downloads start only off-peak: every night from 21:30 IST (after the evening's results) to 08:30 (before
# the market opens), and all of Saturday and Sunday.
def _doc_hours(t: datetime) -> bool:
    hm = (t.hour, t.minute)
    return t.weekday() >= 5 or hm >= (21, 30) or hm < (8, 30)


def _doc_hours_next(t: datetime) -> datetime:
    if _doc_hours(t):
        return t
    return t.replace(hour=21, minute=30, second=0, microsecond=0)


DOC_HOURS = TimeRule(_doc_hours, _doc_hours_next, "starts only off-peak: every night 21:30 to 08:30 IST, and all of Saturday and Sunday")


# For #881 (21 Dec 2026, the coordinator from the live job table): ai-h2h-check (650 MB measured, so it runs alone) took the run-alone turn at 12:29
# IST on a market day, with quotes, kpi-registry, company-docs and the FinEdge capture waiting behind it, though its set runs only in the quiet
# hours (LIMIT_POLICY) and a daytime run ends in a second. It now starts only every night from 21:30 to 08:30 IST.
def _quiet_nights(t: datetime) -> bool:
    hm = (t.hour, t.minute)
    return hm >= (21, 30) or hm < (8, 30)


def _quiet_nights_next(t: datetime) -> datetime:
    if _quiet_nights(t):
        return t
    return t.replace(hour=21, minute=30, second=0, microsecond=0)


QUIET_NIGHTS = TimeRule(_quiet_nights, _quiet_nights_next, "starts only every night from 21:30 to 08:30 IST")


# Task #773 (FinLit AI plan C0): the filing-feed check asks FinEdge and the data platform for the day's announcements every evening hour, from 16:00
# (after the close) to 02:00 IST, and once from 08:00 to 09:00 (the night's late filings); never in market hours, never in the sector job's hours.
def _feed_check_hours(t: datetime) -> bool:
    hm = (t.hour, t.minute)
    return (hm >= (16, 0) or hm < (2, 0) or (8, 0) <= hm < (9, 0)) and not _sector_hours(t)


def _feed_check_hours_next(t: datetime) -> datetime:
    if _feed_check_hours(t):
        return t
    step = t.replace(second=0, microsecond=0)
    step += timedelta(minutes=5 - step.minute % 5)
    for _ in range(3 * 24 * 12):
        if _feed_check_hours(step):
            return step
        step += timedelta(minutes=5)
    return step


FINEDGE_ENDS = finedge_end.ENDS   # for #899: when FinEdge's access ends, 22 Jan 2027 23:59 IST (the owner, 23 Dec 2026): Job.due_by of its capture and export
INGEST_DAY_UNTIL = finedge_end.LAST_DAY   # for #899: ingest-day's last day, FinEdge's last day of access (FINEDGE_ENDS)
FEED_CHECK_RAISED_UNTIL = "2026-12-21T23:59:59+05:30"   # task #773: filing-feed-check ordered at 20 until then (Job.raised)
FEED_CHECK_HOURS = TimeRule(_feed_check_hours, _feed_check_hours_next, "starts only from 16:00 to 02:00 IST and from 08:00 to 09:00, never in the "
                            "sector job's hours")


# Task #768 (FinLit AI plan C2, filing-day updates): the evening job that reads a new filing at once starts only outside market hours (Monday to
# Friday 09:15 to 15:30 IST: nothing new slows the site then) and never in the sector job's hours (03:30 to 07:30, and its weekend nights).
def _filing_hours(t: datetime) -> bool:
    if t.weekday() < 5 and (9, 15) <= (t.hour, t.minute) < (15, 30):
        return False
    return not _sector_hours(t)


def _filing_hours_next(t: datetime) -> datetime:
    if _filing_hours(t):
        return t
    step = t.replace(second=0, microsecond=0)
    step += timedelta(minutes=5 - step.minute % 5)
    for _ in range(3 * 24 * 12):            # the next allowed 5-minute mark (the hours all start on one); never more than a weekend away
        if _filing_hours(step):
            return step
        step += timedelta(minutes=5)
    return step


FILING_HOURS = TimeRule(_filing_hours, _filing_hours_next, "starts only outside market hours (Monday to Friday 09:15 to 15:30 IST) and outside the "
                        "sector job's hours (03:30 to 07:30, and its weekend nights)")


# Global Desk Part 14a (task #590): the factor statistics are dispatched on weekday nights only, Monday to Friday from 23:00 IST until 03:30 the next
# morning, so the sector job keeps its mornings (from 03:30) and its weekend nights (Saturday 23:00 to Monday 03:30) to itself (section 4b).
def _weekday_nights(t: datetime) -> bool:
    wd, hm = t.weekday(), (t.hour, t.minute)
    return (wd <= 4 and hm >= (23, 0)) or (1 <= wd <= 5 and hm < (3, 30))


def _weekday_nights_next(t: datetime) -> datetime:
    if _weekday_nights(t):
        return t
    for k in range(8):
        c = (t + timedelta(days=k)).replace(hour=23, minute=0, second=0, microsecond=0)
        if c >= t and c.weekday() <= 4:
            return c
    return t + timedelta(days=7)


WEEKDAY_NIGHTS = TimeRule(_weekday_nights, _weekday_nights_next,
                          "starts only on weekday nights, Monday to Friday from 23:00 IST to 03:30 the next morning (the sector job has the mornings "
                          "and the weekend nights)")


# Task #862 (FinLit AI plan A3-auto, the owner's Sunday plan of 20 Dec 2026): the deep reports' writer is sent to the free machine once a week,
# Saturday 23:00 to Sunday 01:00 IST (the offload dispatcher sends only in the NIGHT window). One GitHub call: a light job, beside the sector
# job's weekend night (which only long jobs wait for); the reports come back on Sunday, when the market is closed.
def _saturday_night(t: datetime) -> bool:
    return (t.weekday() == 5 and (t.hour, t.minute) >= (23, 0)) or (t.weekday() == 6 and t.hour < 1)


def _saturday_night_next(t: datetime) -> datetime:
    if _saturday_night(t):
        return t
    for k in range(8):
        c = (t + timedelta(days=k)).replace(hour=23, minute=0, second=0, microsecond=0)
        if c >= t and c.weekday() == 5:
            return c
    return t + timedelta(days=7)


SATURDAY_NIGHT = TimeRule(_saturday_night, _saturday_night_next,
                          "starts only on Saturday night, 23:00 IST to 01:00 on Sunday (once a week; the reports come back for Sunday)", weekly_chance=True)


# Task #951 (27 Dec 2026, the owner's admin strip: "world-gdelt is overdue ... waiting: lab-flow needs the memory to itself"). Dhan's market feed
# (/marketfeed/quote and /marketfeed/ltp) answers HTTP 502 on days without a session: measured on Sunday 27 Dec, to any caller, while its /profile
# answered normally. lab-flow's closing snapshot fell due on the 25 Dec exchange holiday, failed, and its retries ran all weekend (19 in a row), each
# taking the run-alone turn (180 MB measured) that light jobs such as world-gdelt wait behind; dhan-check failed the same way on Sunday. The jobs that
# read the live feed now start only on a trading day (Monday to Friday, not a listed exchange holiday: finedge_capture.exchange_holidays, the one
# list), retries included; nothing is skipped, since a day without a session has no snapshot to take, and Monday's first run reads the feed again.
def _session_day(t: datetime) -> bool:
    from ..finedge_capture import exchange_holidays   # lazy: the registry is imported by every process; the list reads the environment
    return t.weekday() < 5 and t.date() not in exchange_holidays()


def _session_day_next(t: datetime) -> datetime:
    if _session_day(t):
        return t
    for k in range(1, 15):
        c = (t + timedelta(days=k)).replace(hour=0, minute=0, second=0, microsecond=0)
        if _session_day(c):
            return c
    return t + timedelta(days=1)


SESSION_DAYS = TimeRule(_session_day, _session_day_next,
                        "starts only on trading days, Monday to Friday and not an exchange holiday (Dhan's market feed answers HTTP 502 on other days)")


@dataclass(frozen=True)
class Job:
    name: str
    args: Tuple[str, ...] = ()
    module: str = "finlit.worker"
    cls: str = "light"
    priority: int = 50
    max_runtime_min: float = 30
    weight_mb: int = 100
    group: Optional[str] = None
    windows: Tuple[WindowRun, ...] = ()
    interval_min: Optional[float] = None
    interval_idle_min: Optional[float] = None       # quotes: the slower rhythm when only member alerts (no visitor) need the prices
    interval_market: bool = False                   # the interval applies only in market hours
    active_hours: Optional[Tuple[int, int]] = None
    daily_at: Optional[Tuple[int, int]] = None
    day_rule: Optional[Callable[[date], bool]] = None
    time_rule: Optional["TimeRule"] = None          # the only hours of the week the job may START in, retries and continuations included (the sector job: weekend nights)
    # Inside these hours, while the job is due or running, it has the server's long-job lane to itself (owner's written exception, 21 Nov 2026, the sector
    # job only): it goes first, every other bulk or audit job waits, and one already running is paused (it continues afterwards, never counted as a failure).
    first_in: Optional["TimeRule"] = None
    sla: Sla = field(default_factory=Sla)
    probe: Optional[str] = None
    min_gap_min: float = 30.0                       # probe-driven re-runs: at least this long after the last attempt
    prerequisites: Tuple[str, ...] = ()
    nightly_inputs: bool = False                    # in the night shift, a prerequisite counts as delivered only if it succeeded TONIGHT (score-mf: task #281)
    resumable: bool = False
    max_attempts: int = 5
    honours_pause: bool = True
    stall_min: Optional[float] = 25.0               # no output and no heartbeat for this long: the job is hung and is killed
    shards: int = 1
    ok_exit: Tuple[int, ...] = (0,)
    gate: Optional[Gate] = None
    visitor_gate: Optional[str] = None              # visitor | alerts | visitor_or_alerts | env:NAME (only when that env var is 1)
    deploy_hold_exempt: bool = False                # 27 Nov 2026: a short job whose restart costs at most a re-run is never held by a waiting deploy
    catchup: bool = True                            # a job that never succeeded is due at once (first start / boot catch-up); False for jobs that send mail or follow visitors
    boot: bool = False                              # a first-start load: BOOT_LOAD_ENABLED=0 stops it from starting just because it never ran
    external: bool = False
    owns: Tuple[str, ...] = ()                      # freshness datasets this job keeps current
    what: str = ""
    # A priority raised for a while (task #773, 18 Dec 2026): (the raised priority, the instant it ends, ISO with its offset). Until then the
    # supervisor orders the job by the raised priority; from then on by `priority` again, with no deploy and no restart (priority_at).
    raised: Optional[Tuple[int, str]] = None
    # Work that must be done by an instant (for #899: FinEdge's access ends at FINEDGE_ENDS), ISO with its offset. Until then a job with no time
    # promise counts as overdue whenever it is due (supervisor.no_promise_overdue), so outside market hours it is not stopped for a run-alone
    # job and takes its turn; from then on the usual rules apply by themselves.
    due_by: Optional[str] = None
    # 22 Dec 2026 (for #899, the coordinator's choice (A): FinEdge's capture needs its working hours before FINEDGE_ENDS): until the job's
    # due_by, from 15:45 to 09:00 IST every day, the job goes before the run-alone claim, the starved jobs and the other batch jobs
    # (Supervisor._off_market_first). Still before it: the live prices, a job past an active promise, a job past a market-facing promise or one of
    # members' daily-data jobs past its promise (rule (a) and CAPTURE_YIELDS_TO, with the two-hour guard), data-shadow when due, the sector job's
    # own hours (first_in), and the memory gate. 09:00-15:45 keeps the usual rules every day. It ends by date: after due_by nothing changes.
    first_off_market: bool = False
    # 27 Dec 2026 (for #899, the coordinator's R1: doc-history read 0 files for days): a job that ends its own run at once for a waiting job that is
    # late or near its promise (dochistory.waiting_for_me). Before it starts, every due light job that would be that urgent within its run
    # (max_runtime_min) starts first and may take the run-alone turn itself (Supervisor: plan.first_before); then the run has its time.
    steps_aside_for_urgent: bool = False
    # 22 Dec 2026 (for #899, the coordinator: price-sections 64.7 hours late, waiting to run alone while finedge-capture held the memory and sent
    # no request): a Redis key the job sets to the time of its latest provider request (epoch seconds). A due_by job's overdue standing (it is not
    # stopped for a run-alone job at night) holds only while it works: once it has run IDLE_YIELD_S and sent nothing for IDLE_YIELD_S, it steps
    # aside like any job with no promise (supervisor._idle_running), and continues once that job has started.
    progress_key: Optional[str] = None
    # 23 Dec 2026 (for #899): a real-size peak measured on the server that the recent runs may not show (sectors: a full folder took 364 MB,
    # docs/SECTORS.md; lab-rsi: 287 MB on 11 Dec). Once a job's weight comes from its own runs (resources.WEIGHT_TRUST_RUNS), it never goes below
    # this. Never above weight_mb.
    peak_floor_mb: Optional[int] = None
    # 23 Dec 2026 (for #899, the coordinator): a probe answering True when the job is behind its own pace line by more than its floor (the FinEdge
    # capture: finedge_capture.behind_line, CAPTURE_LANE_FLOOR_H). While it says so the job may run beside a job already in its class's lane (one
    # extra place, the audit lane), if the memory gate lets it; nothing running is stopped, paused or shortened (Supervisor._blocker, docs/JOBS.md).
    behind_probe: Optional[str] = None
    # 24 Dec 2026 (the coordinator, from 09:20:03Z: finedge-export paused "for results" the 11th time in 24 hours): a probe answering whether the
    # job has work waiting right now (results: a declared result not yet read). A late job with one counts as members' live work in market hours
    # (Supervisor._member_live) only while it answers True; an unanswerable probe changes nothing
    work_probe: Optional[str] = None

    def priority_at(self, now: datetime) -> int:
        """The priority the supervisor orders by at `now`: the raised one until its end, then `priority`. Pure: tested."""
        if self.raised and now < datetime.fromisoformat(self.raised[1]):
            return self.raised[0]
        return self.priority

    @property
    def command(self) -> str:
        return " ".join(self.args)

    @property
    def argv(self) -> List[str]:
        return ["-m", self.module, *self.args]


def _weekdays(d: date) -> bool:
    return d.weekday() < 5


def _until_finedge_ends(d: date) -> bool:
    """ingest-day's days (22 Dec 2026, for #899): up to and including the last day of FinEdge's access (FINEDGE_ENDS, IST). Pure: tested."""
    return d <= INGEST_DAY_UNTIL


def _saturday(d: date) -> bool:
    return d.weekday() == 5


def _sunday(d: date) -> bool:
    return d.weekday() == 6


def _first_five_days(d: date) -> bool:
    """report-copies: the 1st of the month, and the days after it so that a missed morning is made up on the next."""
    return d.day <= 5


def _first_sunday_of_month(d: date) -> bool:
    return d.weekday() == 6 and d.day <= 7


def _first_sunday_of_quarter(d: date) -> bool:
    return d.weekday() == 6 and d.day <= 7 and d.month % 3 == 1


@dataclass(frozen=True)
class JobsConfig:
    """Resource and behaviour knobs, all from the environment with safe defaults (docs/JOBS.md, "Resource knobs")."""
    bulk_concurrency: int = 1
    light_cap: int = 2
    audit_cap: int = 1
    tick_s: float = 60.0
    poll_s: float = 5.0
    reserve_mb: int = 100                   # memory left alone for the website beyond a job's own weight
    max_load_per_cpu: float = 3.0           # a new job waits while the 1-minute load average per CPU is above this
    boot_delay_s: float = 240.0
    boot_load_enabled: bool = True
    quotes_every_min: float = 1.0
    web_port: int = 8000
    oom_score_adj: int = 500
    nice: int = 15

    @staticmethod
    def from_env(env: Mapping[str, str]) -> "JobsConfig":
        def num(k, d, cast=float):
            try:
                return cast(env.get(k, d))
            except (TypeError, ValueError):
                return cast(d)
        return JobsConfig(
            bulk_concurrency=max(1, num("BULK_CONCURRENCY", 1, int)), light_cap=max(1, num("LIGHT_CONCURRENCY", 2, int)), audit_cap=max(1, num("AUDIT_CONCURRENCY", 1, int)),
            tick_s=max(5.0, num("JOBS_TICK_S", 60.0)), poll_s=max(1.0, num("JOBS_POLL_S", 5.0)),
            reserve_mb=max(0, num("JOBS_RESERVE_MB", 100, int)), max_load_per_cpu=num("JOBS_MAX_LOAD_PER_CPU", 3.0),
            boot_delay_s=max(0.0, num("BOOT_LOAD_DELAY_S", 240.0)), boot_load_enabled=str(env.get("BOOT_LOAD_ENABLED", "1")) == "1",
            quotes_every_min=max(1.0, num("QUOTES_EVERY_MINUTES", 1.0)), web_port=num("PORT", 8000, int))


SECTORS_WEIGHT_MB = 450         # measured on a synthetic folder of the real size (docs/SECTORS.md, section 8): the staged job's largest moment was 364 MB (job process + the stage working), 450 leaves a margin for real NSE files having more securities
BREADTH_WEIGHT_MB = 490        # 22 Dec 2026 (for #899): raised to the gate's measured figure (p95 442 MB over 5 runs + 10%); before: 400, the sector job's prepare stage (panel memory-mapped + the universe: 268 MB measured, docs/SECTORS.md section 8) plus the counted stocks' prices for two years
ROTATION_SETS_WEIGHT_MB = 600   # measured on big_fixture.py's real-size folder (2,820 stocks): 459 MB at its peak and 98 s on a busy machine (the industry rotation as the sector job builds it, the four size groups, then 300 one-stock groups at a time); 600 leaves a margin
LEARNING_WEIGHT_MB = 200       # task #821: the learning loop's measured peak (docs/JOBS.md row "learning-loop")
UNLISTED_WEIGHT_MB = 150       # task #791; 22 Dec 2026 (for #899, the coordinator): its measured peak 106 MB (1 run) x 1.4, the gate relearns upward after any overshoot
TRADE_POLICY_WEIGHT_MB = 150   # task #884: 123 MB peak measured for the worker process storing DGFT's two saved lists (docs/JOBS.md row "trade-policy")
FUNDS_GATE = Gate("FUND_LOADS_ENABLED", "ETF and fund loads are switched off: set FUND_LOADS_ENABLED=1 in /opt/finlit/.env.aws and restart", wants="1", default="1", forced=True)


# What happens to each job when its time limit is reached. A job that does not say is not allowed (tests/test_jobs_limits.py): a job must never be written
# so that the supervisor kills it at its limit with nothing saved (the nightly `coverage` audit failed 19 times in 3 days exactly like that, and every
# time the founder saw "overdue"). resume = it continues where it stopped (Job.resumable). The others are declared here, with the reason:
#   deadline   it stops starting new work by itself before the limit and records what it did (the flag is in its arguments; the test checks it)
#   fixed      a small, fixed amount of work whatever the data size
#   database   works on tables already held, no provider calls
#   measured   no hard bound known: the typical run is far below the limit, and the early warning (status.near_limit) tells the admin before it nears it
LIMIT_POLICY: Dict[str, str] = {
    "filing-intake": "fixed: at most ten small platform requests a run (today, the three days before on the day's first run, 19 to 24 Dec once), each bounded by the platform client's own timeout, then a few database writes; no file is read; a run cut short loses nothing, the next run asks the same days again (limit 8)",
    "forecast-calibrate": "database: stored financials and the screener table only, no provider calls; measured 2.9 s of testing for 1,149 companies on a local copy (limit 15), one transaction at the end",
    "learn-docs": "database: the Learn docs written again from the package's own files and FinLit's tables (one transaction, no provider calls); measured in seconds (limit 10)",
    "promise-tracker": "deadline: starts no new company after --max-minutes 10 (limit 20) and records what it checked; database reads and one transaction per company",
    "ask-cards": "deadline: builds no new card after --max-minutes 20 (limit 30) and records what it built; 500 questions, each read against the Glossary and the Learn library in memory and at most two small database reads; measured 4 s for 500 questions on a copy of the full library",
    "connection-map": "deadline: stops reading passages at --max-minutes (20, limit 30); the companies it finished are kept and the rest stay as they were until the next night",
    "ai-never-dead-end": "measured: 40 questions at five a minute, each a no-model answer of a few seconds (its reads capped at 12 s, a question cut at 45 s): 8 min 16 s measured on 18 Dec 2026 against a 25-minute limit; a run cut short records nothing, so the probe starts tonight's drill again",
    "ai-recheck": "fixed: ends in a second when not due; when due (only after a deploy or once a week, only 21:30 to 08:30 IST), the owner's recheck set of 9 questions (task #867, ask/recheck867.py SET_ROWS) one at a time 12.5 s apart, each answer cut at 75 s, so at most about 13 minutes (limit 25); each answer is kept as it comes, and a run cut short is not marked done, so the set stays due and the probe starts it again 30 minutes later",
    "ai-h2h-check": "fixed: ends in a second when the set is not due; when due (only in the quiet hours, 21:30 to 08:30 IST, since B8 grew the set to 100 prompts; 130 since task #873 added the 30 industry prompts of 20 Dec), one prompt at a time 12.5 s apart, each answer cut at 75 s, so at most about 190 minutes for all 130 and about 105 at the usual 35 s an answer (limit 195); each answer is kept as it comes, and a run cut short is not marked done, so the set stays due and the probe starts it again 30 minutes later",
    "doc-search-test": "deadline: tests no new question after --max-minutes 25 (limit 35); a question is four searches of the kept passages (one Perplexity call for the question's meaning, one reader call of at most 10 s), a new question one short model call; about 60 questions in 5 to 10 minutes, and a run cut short records what it tested",
    "trade-policy": "fixed: robots.txt and three DGFT list pages, 4 s apart (CBIC is a static not-covered row, never asked): four requests, each cut at 15 s, so at most about 1.2 minutes (limit 5); each family is stored as it is read, so a run stopped at its limit keeps what it read and the next night reads the lists again",
    "eod-candles": "fixed: two downloads and two inserts, done in a minute; a run stopped at its limit stored nothing half-way (each exchange's file is one statement) and the probe asks again 10 minutes later",
    "ath": "deadline: stops itself after --max-minutes 8 (limit 12)",
    "coverage": "deadline: stops itself after --max-minutes 13 and records what it checked (limit 22)",
    "calendars": "fixed: two provider calendars (IPO and results dates); measured about 9 s",
    "indexnow": "fixed: the site's own key file and sitemap, then at most one call for the home page and one per 500 due addresses, at most 2,000 changed and 250 never sent a run (six calls), each request with 60 s; nothing is marked sent until IndexNow accepts it, so a run stopped at its limit sends the same addresses next time",
    "ipo-prices": "deadline: no new file after --max-minutes 10 and at most --max-dates 250 listing dates a run, one file a second (limit 14)",
    "deals": "deadline: no new request after --max-minutes 8, today's three NSE files plus at most --backfill-months 1 month of history (three requests), one a second, and it stops after 5 refusals (limit 12)",
    "ipo-gmp": "deadline: no new page or NSE request after --max-minutes 10, at most --limit 300 pages and --nse-limit 80 NSE books a run, one a second (limit 14)",
    "quotes": "deadline: no new slice after --max-minutes 7 (each slice followed up inside it), Dhan phase 90 s, a company 30 s (limit 10)",
    "alerts-live": "fixed: members' own alerts only; measured about 3 s",
    "market-mood": "fixed: eight Google News topics, about 100 new headlines scored by the sentiment model; measured about 30 s",
    "learning-loop": "database: the votes not read yet, at most 20 batches of 500 a night, each labelled by the question bank's classifier (pure, well under a millisecond) and one Learn keyword search; no outside call",
    "unlisted": "deadline: no new source family is started after --max-minutes 5 (limit 12); each request has 15 s, at least 2 s apart to a host, at most 10 to a host a run; AMFI: 4 small JSON answers (about 10 KB each), weekly; TRAI: one list page (about 420 KB) every 3 days and its release PDF (about 6 MB, streamed to a temporary file, the first 6 pages read) only when a new month is out; GI Council (a list page and a 450 KB PDF) and FADA (its home page and a 740 KB PDF) the same way, every 3 days; SEBI's list of draft offer documents every 2 days and at most 3 new abridged prospectuses (under 1 MB each) a run; then a few hundred rows at most",
    "world-entities": "deadline: no new Wikidata batch and no GDELT step after --max-minutes 12 (limit 18); each request has 15 s, at least 5 s apart to a host, at most 300 to a host a run; NSE's two rename files through the relay, the dictionary rebuilt from FinLit's own tables (seconds), Wikidata in batches of 100 codes and 80 items (the first nights about 140 queries each until every entity was tried, continuing where the last run stopped; then only entities not read in 30 days; a 429 ends the Wikidata step for that run), one GDELT file of about 2 MB",
    "world-gdelt": "deadline: no new file and no DOC API call after --max-minutes 5 (limit 10); each request has 15 s, one at a time to a host, at least 1 s apart; per lane (English, translingual) one manifest and at most 4 files a run, newest first, only files from the last 12 hours not counted yet and never one newer than GDELT's manifest names (about 2.5 MB and 4 to 8 MB zipped, streamed to a temporary file and read line by line; measured 0.2 s and 0.3 s of counting a file on 7 Dec 2026); then at most 2 drivers' DOC API timelines (2 calls each, 7 s apart, one 30 s pause after a 429, then the rest wait for the next run); with each new file, the media lane's GDELT articles picked in the same pass (at most 60 English and 30 translingual a file) written as media items (Part 4)",
    "world-gold": "deadline: --max-minutes 2 (limit 5); 300 headlines through the dictionary and the rules held in memory (measured on 10 Dec 2026 with the offline dictionary: 0.1 s to score, plus loading the dictionary), one insert; no outside request at all; then the desk's housekeeping (Part 16, world/retention.py): six tables, at most 4 deletes of 5,000 rows each a table, every statement under 30 s (an empty night: six small index reads)",
    "ai-canary": "deadline: no new provider after --max-minutes 4 (limit 8); one call per enabled provider with its key and model id (8 rows in the table, so at most 8 calls), each with 30 s; with no key set it records 'no provider configured' in a second",
    "world-alerts": "deadline: no new member after --max-minutes 3 (limit 6); no outside request except the opt-in e-mails through Amazon SES (at most one a member a run, at most 200 a run, each 20 s); while world_desk or world_alerts is off, one run row and its own 90-day housekeeping only; otherwise the stories of the last 6 hours (and, once an evening, of the day or the week) read once, the driver library and the members' followed companies read once, every match in memory; measured on 11 Dec 2026 on a local copy: 4.6 s and a peak of 159 MB for the whole worker process, held or not",
    "world-brief": "deadline: the whole run stops after --max-minutes 3 (limit 8; the AI summary is given what is left, less 30 s); no outside request except at most one call per AI provider through the router's brief task; reads FinLit's own tables only (the screen's store, the gauges, flows, the index store, one day's candles, the calendar, the desk's stories and their impact cards); one row upserted; measured peak 161 MB for the whole worker process, 7.1 s (0.34 s for the brief itself)",
    "world-calendar": "deadline: nothing more is asked after --max-minutes 3 (limit 6); each request has 15 s, at least 1 s apart to a host, at most 20 to a host a run, and a Nasdaq day that does not answer ends the Nasdaq step for that run; a release-window run asks one Nasdaq day (one small JSON); the full read asks 15 Nasdaq days, the three meeting pages once a week and the Cleveland Fed file (about 8 MB, of which only the last three months are decoded) once a day",
    "world-news": "deadline: no new source after --max-minutes 3 (limit 8); each request has 15 s, one at a time to a host and at least 1 s apart, at most 20 to a host a run; 12 media sources, each only when its own interval has passed (10 minutes for the ten publisher feeds, 30 for Google News, whose 16 searches go one at a time, 6 for Currents when its key is set; at least 15 minutes from 00:00 to 06:00 IST), so a run asks about 10 small feeds (an unchanged one answers 304); then linking (at most 400 items against the in-memory dictionary) and, once a day, the 30-day prune of media items in batches of 5,000",
    "world-cluster": "deadline: no summary is asked after --max-minutes 4 (limit 9); one pass over at most 3,000 unclustered items of the last 72 hours against the open stories' members, in memory (measured on 7 Dec 2026 feeds: about 600 items a day; the headline model embeds 14 headlines in 0.04 s and holds about 130 MB), then at most 6 story summaries through the AI router, each call under the router's own time limit",
    "world-classify": "deadline: no new step after --max-minutes 4 (limit 8); at most 400 stories of the last 72 hours a run (only those new or changed, or read by an older engine, or waiting for the router), the rules in memory (the 300-story gold set in about 0.2 s), then at most 2 batched classify calls and 6 impact-card calls through the AI router, under the engine's own day caps (40 and 60, Redis, IST day) and the kill switch; each call has the router's 90-second deadline; one transaction for the events; the dictionary is the one the matcher keeps in memory (shared with the gold check)",
    "world-tag": "deadline: no new batch after --max-minutes 2 (limit 5); no outside request at all; at most 600 stories of the last 7 days a run (only those new or changed since they were last read, or read by an older version of the rules), 50 to a batch, each batch one read of at most 40 reports a story and one transaction; the rules are held in memory (27 drivers, the dictionary's names that carry a driver; measured on 7 Dec 2026: the 188-headline gold set in about 0.1 s)",
    "world-sources": "deadline: no new group after --max-minutes 3 (limit 8); each request has 15 s, one at a time to a host, at most 20 to a host a run; today 1 group (US yields from H.15, the Treasury second; the wire groups moved to world-wire with Part 3), about 2 small downloads, an unchanged feed answers 304",
    "world-wire": "deadline: no new source after --max-minutes 3 (limit 8); each request has 15 s, one at a time to a host and at least 1 s apart, at most 20 to a host a run; 22 official sources, each only when its own interval has passed (5 minutes for the RBI, SEBI, NSE, the Fed, ECB, BoE, BoJ and SEC, 10 to 60 for the rest; at least 15 minutes from 00:00 to 06:00 IST), so a run asks about 8 small feeds (an unchanged one answers 304); PIB is not asked since 21 Dec 2026 (it refuses the reader with 403); then linking (at most 400 items against the in-memory dictionary), at most 6 one-line summaries through the AI router (none when no provider is ready) and, once a day, the 180-day prune in batches of 5,000",
    "offload-dispatch": "deadline: no new task after --max-minutes 3 (limit 8); per task a few ledger reads, at most one GitHub call (20 s) and, only when the runner did not deliver, the reduced version on the server (world betas of the 100 largest companies: one export of about 25,000 closes and the arithmetic, measured in seconds)",
    "deep-auto": "deadline: --max-minutes 3 (limit 8): at most one GitHub call (20 s) to send the week's deep-writer task, the expiry of a run past "
                 "its 6-hour deadline; no model and no report building here (the reports are checked when their results arrive: 0.3 s and 75 MB "
                 "each, measured 20 Dec 2026)",
    "own-writer": "deadline: no new pack is read after --max-minutes 15 (limit 25), each pack's reads cut at 10 s; then at most one GitHub call (20 s) and, only when the runner did not deliver, the facts-only version (no model: the packs' own lines); the packs are read only in the NIGHT window, once a night; measured before it ships (see the PR)",
    "impact-stats": "deadline: no new task after --max-minutes 3 (limit 8); a few ledger reads, at most one GitHub call (20 s) and, only when the runner did not deliver, the reduced version on the server (the 35 sectors and the 100 largest companies over 751 sessions: one export and the arithmetic; measured on 7 Dec 2026 with a production-sized store of 1,200 companies over 1,150 sessions: 7.2 s and a peak of 164 MB for the whole job process); Part 14b adds analog-stats to the same pass, after factor-betas (its reduced run: the 35 sectors over 1,200 calendar days, 280 logged events and 100 placebo draws; the Nifty 500 from the index store, else at most one FinEdge call to make that copy): measured on 10 Dec 2026 on a copy of the same store, both reduced runs in one job process took 9.5 s with a peak of 176 MB (analog-stats alone 5.9 s and 164 MB)",
    "exposure-extract": "deadline: no new report after --max-minutes 10 (limit 15); at most 40 annual reports a run, each one database read of its stored pages (at most 120), the page pre-selection in memory (no model; measured on 16 real reports: under 0.1 s each) and one AI router call of at most 60,000 characters (12 pages), under the router's own time limit and the provider's daily and minute caps; when a cap is reached the run stops and says it waits for the next window, never a failed run",
    "global-cues": "deadline: nothing more is asked after --max-minutes 2 (limit 5); each request has 15 s and a publisher that does not answer is not asked again that run, so a publisher that hangs costs 15 s, not 9 x 60 s as on 28 Nov 2026 when FRED stopped answering; about 6 small downloads from the Federal Reserve Board (H.15 and H.10), New York Fed and EIA (the US Treasury's yearly yield file, 1 or 2 more, only when the Board did not give the yields; FRED only for a series no publisher gave); measured from a cloud machine on 28 Nov 2026: about 1 s, 13 s while the Board was building its file",
    "world-gauges": "deadline: nothing more is asked after --max-minutes 3 (limit 8); each request has 15 s, one request at a time per host at least 1 s apart and at most 20 a host a run; Yahoo Finance (9 small answers) every run, the ECB, Bank of England and Bank of Japan rates and IMF PortWatch and Drewry twice a day, the World Bank Pink Sheet (one 0.6 MB workbook, read-only) once a day; then six formulas over at most 400 days each from tables already held, an unchanged row not rewritten",
    "world-screen": "deadline: nothing more is asked after --max-minutes 2 (limit 5); each request has 15 s, one request at a time per host at least 1 s apart and at most 20 a host a run; every run NSE IX (2 small JSON answers) and Coinbase (2), every 10 minutes Yahoo Finance (4 spark answers of at most 20 symbols), when a trading day is missing NSE IX's report list and at most 2 bhavcopy files, every 6 hours Cboe's VIX history (one CSV) and CCIL's yields page (through the relay), weekly the World Bank (6 calls); then at most a few hundred rows written, an unchanged daily row not rewritten",
    "world-markets": "deadline: nothing more is asked after --max-minutes 2 (limit 5); each request has 15 s and a publisher that does not answer is not asked again that run; the official series global-cues did not fetch in the last 3 hours (often none: about 6 small downloads at most) and the market series not asked in the last 45 minutes (11 at most: 5 FRED downloads, then Twelve Data or EODHD, EODHD answers kept 12 hours) are asked at the same time, then about 4,000 rows are written to world_quotes_daily from tables already held, an unchanged row not rewritten",
    "lab-flow": "fixed: one Dhan quote call for every F&O stock and its two futures contracts; missing previous-session open interest is filled for at most 90 s a run, the rest next run (limit 4)",
    "lab-rsi": "deadline: stops starting Dhan calls after --max-minutes 6 (limit 9: the contract wants 3 minutes of room) and builds the grid from what is stored; stocks not reached keep their candles. Budget: about 27 runs a weekday x 210 F&O stocks, about 5,700 candle calls a day (about 6% of the 90,000 daily cap), at most 1 a second through the shared pacer (intraday.slot share=True); the 09:00 run and the runs after the closing pass make no call",
    "lab-candles": "deadline: stops starting Dhan calls after --max-minutes 6 (limit 10) and keeps what it stored; shares not reached go first next run (the fewest stored sessions, then the oldest last bar). Budget: about 210 calls for the first fill (one 89-day call per F&O share), then about 210 a weekday (one per share, the 19:30 run only for shares the 15:55 run missed), at most 1 a second through the shared pacer (intraday.slot share=True), well inside the 90,000 daily cap",
    "lab-oi-flow": "fixed: at most five option-chain calls (one per index), each in the site-wide chain turn of 3.1 s, an index whose turn is more than 15 s away skipped until the next run; about 20 s (limit 4)",
    "rotation-sets": "fixed: one pass of the rotation engine on the sector job's cached price panel: the industry rotation (the yardstick), four size groups and every stock with a close as its own group, 300 at a time; no provider calls; an unchanged board ends at once",
    "breadth": "fixed: one pass over the stocks Sector Pulse scans (about 1,300) on the sector job's cached price panel, two years of sessions each, then only the sessions not stored yet are written; no provider calls; an unchanged board ends at once",
    "listing": "fixed: two provider calls for the whole market list; measured about 13 s",
    "lab-scanner": "deadline: no new batch of stocks after --max-minutes 12 (limit 16); what it checked is stored with a 'stopped early after N of M stocks' note; stored candles only; measured 26 s and 229 MB at its peak for 2,300 stocks on one core",
    "alerts-flag": "fixed: one flag in Redis; measured about 4 s",
    "alerts-daily": "fixed: members' own alerts only; measured about 4 s",
    "alerts2-market": "fixed: one round of quotes and one pass over the members' alerts; 20,000 alerts of 1,000 members take under a minute (tests/test_alerts_v2_speed_958.py)",
    "alerts2-evening": "fixed: the figures of the names that have an alert, 200 names at a time, then one pass over the alerts",
    "alerts2-hourly": "fixed: a few reads of the day's filings and dates for the members' names",
    "alerts2-send": "deadline: no member is started after 4 minutes, four at once, one call of at most 15 seconds each; the rest goes in the next run",
    "alerts2-news": "deadline: at most 20 files of up to 4 MB, none started after 4 minutes; sorting a day's 600 filings by rules takes under a second",
    "whatsapp-send": "fixed: opted-in paid members only, one message each a run with a random 3 to 8 s gap, at most WHATSAPP_MEMBER_DAILY a member and WHATSAPP_DAILY_CAP in all a day; one WAHA call a member",
    "screens": "fixed: members' saved screens only; measured about 2 s",
    "portfolio-notes": "fixed: only members who chose a note on a portfolio page, one notice each a day; database, saved indices and the nightly sector files, no provider call per member",
    "portfolio-notes-week": "fixed: as portfolio-notes, for the members who chose the Saturday note",
    "portfolio-warm": "deadline: no new list after --max-minutes 8 (limit 12); lists of members seen in the last 14 days, one at a time; Redis and database only",
    "digest": "fixed: members who switched the digest on; measured about 6 s",
    "index-history": "fixed: database only (no provider call): the capture's stored index answers read in batches of 200 into index_levels, one upsert per day; measured in tests at well under a minute",
    "errors-mail": "fixed: three Redis reads of one day's error counts (at most 300 rows) and one mail to the team; measured under 1 s",
    "scores-live": "deadline: stops itself at --max-minutes; at most RT_PRISM_PER_RUN companies a run, what is left stays queued",
    "prune": "database: deletes old rows; measured about 9 s",
    "basket-changes": "database: each saved Query builder basket run once on the in-memory screener table (one table load, then a few milliseconds a basket) and its last run read and written; at most one bell alert a basket a day",
    "scores-export": "database: reads stored scores and screen lists only, at most one new day plus 3 back-fill days a run; measured in seconds",
    "presets": "database: builds the prebuilt screens from tables already held and runs the eleven chart-pattern scans on the stored daily candles; screens about 4 s, scans a few minutes (its own guard, so a scan problem never stops the screens)",
    "leadership": "database: weekly labels from stored prices, Saturdays only",
    "watchlist-prices": "database: reads members' saved watchlists and stored daily closes; writes only the missing added prices; measured in seconds",
    "peer-labels": "database: one time, builds the weekly peer-label record from the stored weekly readings (task #409)",
    "score-mf": "database: scores from tables already held; measured about 2 s",
    "mf-screen": "database: one transaction over tables already held; measured about 4 s",
    "mf-flags": "database: one transaction over tables already held, in memory; the 5-year back-test reads the same month-end NAVs again",
    "fund-checks": "fixed: AMFI's NAV file once, then one transaction over tables already held (task #656 F); every live scheme and ETF once",
    "backtest-leadership": "database: quarterly, stored weekly prices only",
    "ai-cost-rollup": "database: one grouped INSERT over 3 days of ai_cost_log (an index on day); measured under a second on the test database",
    "ai-coverage": "database: four small grouped queries (job runs, Learn sections, What changed lines, Postgres's own row estimates); measured under a second",
    "rebuild-metrics": "database: only the companies still missing their screener values (--only-missing)",
    "universe": "fixed: one provider list, Sundays only",
    "indices": "fixed: one membership list per index; measured about 6 s",
    "integrity": "fixed: a sample of at most 40 companies, one provider call each; measured about 25 s",
    "data-checks": "deadline: no new company after --max-minutes 6 (limit 12); 20 companies, 20 funds and at most 20 corporate actions, a few stored rows each and at most 3 Upstox calls a company when a token is set; then every company's share count (task #935), 100 at a time for at most 3 of those minutes; read-only",
    "logos": "measured: about 132 s against a 30-minute limit; the early warning watches it",
    "macro": "measured: about 50 s against a 20-minute limit; the early warning watches it",
    "macro-outlook": "database: scores 35 sectors from tables already held, no provider calls; measured about 5 s",
    "flows": "measured: about 20 s against a 20-minute limit; the early warning watches it",
    "fpi-sectors": "deadline: no new request after --max-minutes 4 and at most --max-reports 8 report pages a run (plus the list page), two seconds apart (limit 8)",
    "history-probe": "measured: a read-only count per source; the early warning watches it",
    "dhan-check": "fixed: a handful of calls that prove the credentials; limit 5 minutes",
    "canary": "fixed: a few reference companies; measured about 6 s",
    "instruments": "fixed: one public file; measured about 5 s",
    "mf": "measured: about 56 s against a 20-minute limit (AMFI's NAV file); the early warning watches it",
    "facts": "measured: about 159 s against a 20-minute limit (AMFI files, often unreachable from AWS); the early warning watches it",
    "industry": "measured: about 25 s against a 20-minute limit (one AMFI report a month); the early warning watches it",
    "etf": "measured: about 20 s against a 30-minute limit and it can --resume; the early warning watches it",
}


def limit_policy(job: "Job") -> Optional[str]:
    """How the job behaves at its time limit: "resume", or the declared text above; None for the always-on lanes (they have no limit to hit)."""
    if job.cls == "ondemand":
        return None
    return "resume" if job.resumable else LIMIT_POLICY.get(job.name)


def build_jobs(env: Optional[Mapping[str, str]] = None) -> List[Job]:
    env = os.environ if env is None else env
    W = WindowRun
    limit = ["--limit", env["INGEST_LIMIT"]] if env.get("INGEST_LIMIT", "0") not in ("", "0") else []
    qe = JobsConfig.from_env(env).quotes_every_min
    ingest_cap = float(env.get("NIGHT_INGEST_MAX_MIN", 90) or 90)
    prism_workers = max(1, int(env.get("PRISM_WORKERS", 2) or 2))
    parallel = str(env.get("INGEST_PARALLEL", 2) or 2)
    night_morning = (W("NIGHT", 18), W("MORNING", 14))
    jobs = [
        # ---------------------------------------------------------------- results and calendars: light, never paused by the admin switch, never starved
        Job("results", ("refresh-results",), priority=1, max_runtime_min=20, weight_mb=190, honours_pause=False, stall_min=15, resumable=True,
            interval_min=25, active_hours=(8, 23), windows=(W("MORNING", 4),), sla=Sla("active", 1.5), visitor_gate="env:RESULTS_NEED_VISITOR",
            owns=("results",), work_probe="results-waiting", what="rebuild companies that have just declared quarterly results"),
        Job("results-light", ("refresh-results-light",), priority=2, max_runtime_min=30, weight_mb=120, honours_pause=False, stall_min=15, resumable=True,
            interval_min=55, active_hours=(8, 23), windows=(W("MORNING", 4),), sla=Sla("active", 2.0), visitor_gate="env:RESULTS_NEED_VISITOR",
            owns=("results",), what="quarter figures of smaller companies that declared (one provider call each)"),
        Job("ath", ("backfill-history", "--limit", "120", "--max-minutes", "8", "--results-first"), priority=4, max_runtime_min=12, weight_mb=200, stall_min=10,
            interval_min=20, active_hours=(8, 23), windows=(W("MORNING", 4),), sla=Sla("none"), probe="ath", min_gap_min=15,
            what="all-time highs: long price history of the companies that declared results first (the results calendar's all-time-high column)"),
        Job("ipo-gmp", ("refresh-ipo-gmp", "--limit", "300", "--nse-limit", "80", "--pause", "1", "--max-minutes", "10"), priority=3, max_runtime_min=14, weight_mb=170, honours_pause=False,
            stall_min=12, interval_min=30, sla=Sla("none"),     # round the clock, every 30 min: the first fill of ~1,400 issues takes hours, not days; later runs read only new and unlisted issues
            what="Every IPO's record and GMP from InvestorGain's IPO page, one page at a time, then NSE's subscription by category of listed mainboard issues (IPO calendar, all-IPOs table, IPO report)"),
        # task #927: the offer documents. A new link is checked before its button shows; an open or upcoming issue's every day, the others every 45 days.
        # Hourly so the first fill (about 4,800 links, 3,000 of them on the exchanges' sites) takes days, not months; once it is done a run with nothing due asks the database and ends.
        Job("ipo-docs", ("refresh-ipo-docs", "--limit", "600", "--hunts", "6", "--max-minutes", "10"), priority=4, max_runtime_min=14, weight_mb=170,
            stall_min=12, interval_min=60, sla=Sla("none"), resumable=True,
            what="Each IPO's offer documents (DRHP, RHP, prospectus) as links: from our IPO data, SEBI's lists, the company's and the lead managers' websites; each opened at its "
                 "source and kept only when its first page names the company. Links only, never the PDF (the Read DRHP button and /ipo/<id>/drhp)"),
        Job("ipo-prices", ("refresh-ipo-prices", "--max-dates", "250", "--max-minutes", "10"), priority=3, max_runtime_min=14, weight_mb=120, honours_pause=False,
            stall_min=12, interval_min=30, sla=Sla("none"),
            what="Each listed IPO's listing-day open, high, low and close, and its latest close, from the NSE and BSE daily price files (all-IPOs table, IPO report)"),
        # NSE posts the day's bulk and block files after the close: every 30 minutes from 16:00 to 22:00 IST on weekdays, and once in the morning
        # (the previous evening's files if the evening runs missed them, and the next month of history). docs/DEALS.md
        Job("deals", ("refresh-deals", "--backfill-months", "1", "--max-minutes", "8"), priority=3, max_runtime_min=12, weight_mb=90, honours_pause=False,
            stall_min=10, interval_min=30, active_hours=(16, 21), day_rule=_weekdays, windows=(W("MORNING", 10),), sla=Sla("none"),
            deploy_hold_exempt=True, what="NSE's bulk, block and short-selling deals (today's files, then two years of history a month a run): Bulk & Block Deals page, IPO report, company report"),
        Job("calendars", ("refresh-calendars",), priority=3, max_runtime_min=10, weight_mb=160, honours_pause=False, stall_min=10,
            interval_min=40, active_hours=(8, 23), windows=(W("MORNING", 4),), sla=Sla("active", 1.0), visitor_gate="env:RESULTS_NEED_VISITOR",
            owns=("results_calendar", "ipo_calendar"), what="IPO and results calendars (board-meeting dates)"),
        # ---------------------------------------------------------------- prices and alerts
        Job("quotes", ("refresh-quotes", "--max-minutes", "7"), priority=4, max_runtime_min=10, weight_mb=210, honours_pause=False, stall_min=10,
            interval_min=qe, interval_idle_min=15, interval_market=True, visitor_gate="visitor_or_alerts", owns=("quotes",),
            # 24 Dec 2026: the last run was at 14:03 and none came before 15:45, so every company page kept the 14:03 price after the close (listing writes
            # another table). One run a weekday after the session, visitors or not, is owed until it succeeds: the closing prices.
            daily_at=(15, 47), day_rule=_weekdays, catchup=False, what="live prices into stored summaries: every minute while a visitor is on the site, every 15 minutes when only member alerts need them, and once after the close"),
        Job("scores-live", ("refresh-scores-live", "--max-minutes", "10"), priority=7, max_runtime_min=15, weight_mb=420, honours_pause=False, stall_min=10, probe="scores-live", min_gap_min=3,
            windows=(W("MORNING", 6),), catchup=False, owns=("score_lag",),
            what="real-time scores: the FinLit Prism rating of every company whose results were just stored, recalculated within minutes, one at a time (docs/REALTIME-SCORES.md)"),
        Job("alerts-live", ("check-alerts", "--kind", "live"), priority=5, max_runtime_min=10, weight_mb=160, honours_pause=False, stall_min=10,
            interval_min=15, interval_market=True, visitor_gate="alerts", prerequisites=("quotes",), catchup=False, what="member price alerts during market hours"),
        Job("lab-flow", ("refresh-lab-flow",), priority=6, max_runtime_min=4, weight_mb=90, honours_pause=False, stall_min=4,
            interval_min=3, interval_market=True, daily_at=(15, 40), day_rule=_weekdays, time_rule=SESSION_DAYS, catchup=False,
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"),
            what="Trading Lab Order Flow: change, futures open interest and build-up, VWAP and pivot zone of every F&O stock, every 3 minutes in market hours plus the closing snapshot (docs/TRADING-LAB.md)"),
        # weight_mb 320 (was 90): the server measured a peak of about 287 MB on 11 Dec 2026 (job_runs.peak_rss_mb), plus 10% for the sampling gap
        Job("lab-rsi", ("refresh-lab-rsi", "--max-minutes", "6"), priority=6, max_runtime_min=9, weight_mb=320, peak_floor_mb=287, honours_pause=False, stall_min=9,
            interval_min=15, interval_market=True, daily_at=(15, 45), day_rule=_weekdays, catchup=False,
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"),
            what="Trading Lab RSI heatmap: RSI(14) of every F&O stock on 5-minute, 15-minute, hourly and daily bars, every 15 minutes in market hours plus a closing pass (docs/TRADING-LAB.md)"),
        Job("lab-candles", ("refresh-lab-candles", "--max-minutes", "6"), priority=7, max_runtime_min=10, weight_mb=180, honours_pause=False, stall_min=10,
            daily_at=(15, 55), windows=(W("AFTER_CLOSE", 3, not_before=(19, 30)),), day_rule=_weekdays, catchup=True,
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"),
            what="Trading Lab Time Machine: 5-minute candles of every F&O share into candles_5m (about 100 days), weekdays from 15:55 IST and again from 19:30 for shares not reached (docs/TRADING-LAB.md)"),
        Job("lab-oi-flow", ("refresh-lab-oi-flow",), priority=6, max_runtime_min=4, weight_mb=100, honours_pause=False, stall_min=4,
            interval_min=3, interval_market=True, day_rule=_weekdays, catchup=False,
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"),
            what="Trading Lab OI Flow: call and put open interest by strike of each index's nearest expiry, every 3 minutes in market hours (docs/TRADING-LAB.md)"),
        Job("listing", ("refresh-listing", "--force"), priority=6, max_runtime_min=15, weight_mb=150, honours_pause=False, stall_min=10,
            interval_min=30, interval_market=True, daily_at=(15, 50), windows=(W("AFTER_CLOSE", 2), W("MORNING", 6)),
            sla=Sla("hours", 6, market_hours=1.0), owns=("quotes", "ticker"), what="price, market cap and 52-week range of every listed company (two provider calls); final prices after the close"),
        Job("alerts-flag", ("refresh-alerts",), module="finlit.wake", priority=8, max_runtime_min=3, weight_mb=60, honours_pause=False, stall_min=3,
            windows=(W("MORNING", 4), W("AFTER_CLOSE", 4), W("NIGHT", 4)), what="refreshes the 'any member alert exists' flag"),
        Job("alerts-daily", ("check-alerts", "--kind", "daily"), priority=9, max_runtime_min=10, weight_mb=170, honours_pause=False, stall_min=10,
            daily_at=(19, 10), day_rule=_weekdays, sla=Sla("hours", 80), catchup=False, what="daily member alerts, weekdays after the close"),
        # task #958 (docs/ALERTS-V2.md): the three runs of the new Alerts. The two that repeat are started by a question to the database, so while the feature
        # is open to nobody they start no process at all; the evening run then ends in a second
        Job("alerts2-market", ("alerts2", "market"), priority=5, max_runtime_min=8, weight_mb=160, honours_pause=False, stall_min=8, probe="alerts2-market", min_gap_min=4,
            catchup=False, what="new Alerts: price, volume, circuit and 52-week alerts, every 5 minutes in market hours"),
        Job("alerts2-evening", ("alerts2", "evening"), priority=9, max_runtime_min=15, weight_mb=200, honours_pause=False, stall_min=10, daily_at=(20, 15), windows=(W("MORNING", 6),),
            sla=Sla("hours", 30), catchup=False, what="new Alerts: averages, RSI, results, scores, owners and funds, once the day's figures are in and again in the morning for what the night worked out"),
        Job("alerts2-hourly", ("alerts2", "hourly"), priority=8, max_runtime_min=10, weight_mb=160, honours_pause=False, stall_min=10, probe="alerts2-hourly", min_gap_min=9,
            catchup=False, what="new Alerts: results dates and results, calls, corporate actions, shareholding, plans that end, the weekly and monthly messages; every 10 minutes, 8:00 to 22:00 IST"),
        Job("alerts2-news", ("alerts2", "news", "--max-minutes", "4"), cls="light", priority=12, max_runtime_min=10, weight_mb=160, honours_pause=False, stall_min=8, probe="alerts2-news", min_gap_min=5,
            catchup=False, what="new Alerts, company news: the new filings sorted into the 10 kinds, at most 20 small files read a run (one at a time, 4 minutes), and the news a team member approved sent to the members who follow the company"),
        Job("alerts2-send", ("alerts2", "send", "--max-minutes", "4"), cls="light", priority=5, max_runtime_min=8, weight_mb=130, honours_pause=False, stall_min=8, probe="alerts2-send", min_gap_min=1,
            catchup=False, what="new Alerts, WhatsApp through Meta: the messages whose time has come (docs/ALERTS-V2.md); never starts while no message waits or Meta's keys are not set"),
        Job("whatsapp-send", ("send-whatsapp",), priority=6, max_runtime_min=10, weight_mb=60, honours_pause=False, stall_min=10,
            interval_min=5, active_hours=(7, 23), sla=Sla("none"), catchup=False, gate=Gate("WAHA_URL", "WhatsApp is not set up (WAHA_URL empty; docs/WHATSAPP.md)", kind="set"),
            what="forwards members' fresh alerts to WhatsApp (opted-in paid members; batched, paced and capped)"),
        # task #672 (launch L6 part 2): yesterday's errors (server 5xx and browser errors, by fingerprint; errortrack.py) mailed once to the team, from 00:10 IST
        # 24 Dec 2026 (for #899, CMD-10): each index's long price history from the capture's stored answers (finlit/index_history.py), so
        # /api/indices/<code>/history reaches back as far as FinEdge gave; database only, idempotent, at once after a deploy (catchup), then nightly
        Job("index-history", ("index-history",), priority=70, max_runtime_min=10, weight_mb=120, windows=(W("NIGHT", 20),), sla=Sla("hours", 30),
            catchup=True, what="each index's long price history read from the FinEdge capture's stored answers (index:price-historical) into "
                               "index_levels, FinEdge's own dates, the newest answer winning; no provider call; the history route serves the days "
                               "older than its live five years"),
        Job("errors-mail", ("errors-mail",), priority=9, max_runtime_min=5, weight_mb=60, daily_at=(0, 10), sla=Sla("hours", 30), catchup=False,
            deploy_hold_exempt=True, what="the day's errors list mailed to the team (one message a day)"),
        Job("screens", ("check-screens",), priority=9, max_runtime_min=15, weight_mb=180, windows=(W("MORNING", 20),), day_rule=_weekdays,
            sla=Sla("hours", 80), catchup=False, what="emails members when a company newly matches a saved screen"),
        # task #929: the portfolio pages' "Tell me" notes (finlit/portfolio_pages/tell.py) and the saved lists' spread and risk worked out before the day starts (warm.py)
        Job("portfolio-notes", ("portfolio-notes",), priority=9, max_runtime_min=10, weight_mb=170, stall_min=10, daily_at=(19, 25), day_rule=_weekdays, sla=Sla("hours", 80),
            catchup=False, what="New for you on the portfolio pages, as a notice to members who asked for one each evening or on a change"),
        Job("portfolio-notes-week", ("portfolio-notes",), priority=9, max_runtime_min=10, weight_mb=170, stall_min=10, daily_at=(8, 40), day_rule=_saturday, sla=Sla("hours", 192),
            catchup=False, what="New for you on the portfolio pages, as one notice on Saturday morning to members who asked for it weekly"),
        Job("portfolio-warm", ("portfolio-notes", "--warm", "--max-minutes", "8"), priority=60, max_runtime_min=12, weight_mb=330, stall_min=12, daily_at=(7, 35), sla=Sla("hours", 48),
            catchup=False, what="spread and risk of the saved share lists, ready before the day starts so the Equity portfolio opens at once"),
        Job("digest", ("send-digest",), priority=9, max_runtime_min=15, weight_mb=80, daily_at=(19, 10), day_rule=_sunday, sla=Sla("hours", 192),
            catchup=False, what="weekly week-ahead email"),
        # task #664 (search pipeline S4): IndexNow. Company pages whose own figures changed, and addresses never sent, 250 a run (finlit/indexnow.py);
        # until IndexNow accepts the key, only the home page. Light: two requests to the site itself and at most six IndexNow calls.
        Job("indexnow", ("indexnow",), priority=60, max_runtime_min=10, weight_mb=80, stall_min=8, interval_min=180, active_hours=(7, 23),
            deploy_hold_exempt=True, sla=Sla("hours", 30), owns=(),
            what="tells Bing and the other IndexNow engines which public addresses are new or changed (task #664)"),
        # ---------------------------------------------------------------- bulk: one at a time, in this order
        Job("prune", ("prune",), cls="bulk", priority=5, max_runtime_min=30, weight_mb=210, windows=(W("NIGHT", 20),), sla=Sla("hours", 30),
            owns=("disk",), what="old prices and logs out of the database (keeps the disk from filling); never-confirmed accounts after 7 days"),
        # weight_mb 100 (was 350): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 84 MB over 20 runs; declared 350, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("technicals", ("refresh-technicals",), cls="bulk", priority=10, max_runtime_min=75, weight_mb=100, resumable=True, probe="technicals",
            windows=(W("AFTER_CLOSE", 0), W("MORNING", 0)), sla=Sla("session", 12), owns=("technicals", "daily_prices"),
            what="technical view of every stored Prism report from fresh Dhan daily candles (resumable, yields to members)"),
        # task #325 (developer file 26, 5.5): the exchange's own daily candles (NSE first, Dhan) for prices, volume and the chart patterns; three years on first
        # sight, then only new sessions; resumable (the longest-unloaded company first). Task #394 (developer file 37, F1): it finishes every night: the
        # time box is 150 minutes (was 45, which left companies a night behind), and a run that still stops with companies left exits partial (degraded,
        # with the count) so the supervisor tries it again, never silently "done"
        # 26 Nov 2026 (the founder: after the 15:30 close the screens move to that day's data as fast as possible): the exchanges' own end-of-day files,
        # one download each with every company's official close, written into daily_candles the moment they are out (asked every 10 minutes from
        # 16:30 IST until both are in); the candles job below fills what they did not have. Light: two downloads and two statements
        Job("eod-candles", ("refresh-eod",), priority=8, max_runtime_min=10, weight_mb=180, stall_min=8, honours_pause=False, probe="eod-candles",
            min_gap_min=10, catchup=False, owns=("daily_candles",),
            what="the day's official closes of every company from NSE's and BSE's end-of-day files, as soon as they are published (16:30 to 23:30 IST)"),
        Job("candles", ("refresh-candles", "--max-minutes", "150"), cls="bulk", priority=9, max_runtime_min=160, weight_mb=180, resumable=True,
            probe="candles", min_gap_min=60,   # task #394: a session Dhan published after the evening run is loaded the same morning, not the next evening
            windows=(W("AFTER_CLOSE", 0), W("MORNING", 0)), sla=Sla("session", 12), owns=("daily_candles",),
            what="daily candles from the exchange (Dhan, NSE first, BSE only where there is no NSE row) into daily_candles: the prices, volume and chart patterns read them"),
        # task #394 (developer file 37, F1 and W1): the charts of every stored report from the candles just loaded; database only, a few minutes
        Job("price-sections", ("refresh-price-sections", "--max-minutes", "40"), cls="bulk", priority=11, max_runtime_min=50, weight_mb=250, resumable=True,
            prerequisites=("candles",), probe="price-sections", min_gap_min=30,
            windows=(W("AFTER_CLOSE", 0), W("MORNING", 0)), sla=Sla("session", 12), owns=("price_sections",),
            deploy_hold_exempt=True, what="the price charts (1M to MAX, and 3Y on daily candles) of every stored report from daily_candles, after the candles job: every chart ends on the latest close, no part-day candle; no provider calls"),
        # task #460: the daily history of every MCX commodity (Dhan's near-month futures candles) into commodity_daily. A few dozen calls a night, one every
        # 1.5 s; three years on first sight, then only new sessions. Probe: a commodity not brought up to date in the job day (05:00 to 05:00 IST, after
        # MCX's late close); resumable (a run that stops at its time box, or with a refused call, exits partial and those commodities go first next time)
        Job("commodity-history", ("refresh-commodity-history", "--max-minutes", "12"), cls="bulk", priority=14, max_runtime_min=20, weight_mb=180, stall_min=10,
            resumable=True, probe="commodity-history", min_gap_min=60, windows=(W("MORNING", 12),), sla=Sla("hours", 30),
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"),
            what="daily candles of every MCX commodity on the site (Dhan, near-month futures, three years) into commodity_daily, with the contract of each day; the commodity charts read them (task #460)"),
        # Trading Lab > Setup scanner (docs/TRADING-LAB.md): every NSE stock's latest daily bar against the 23 fixed rules of the Strategy backtest. Weekday
        # evenings once the session's candles are stored: AFTER_CLOSE from 19:40 IST (NSE's end-of-day file is in daily_candles from about 17:00), never while
        # the candle jobs it reads are running or due (prerequisites), and again when a newer session reaches the candle store later (probe, e.g. the next
        # morning). In the bulk lane, right after price-sections, so it never runs beside a heavier bulk job; database and Redis only, no provider calls
        Job("lab-scanner", ("refresh-lab-scanner", "--max-minutes", "12"), cls="bulk", priority=12, max_runtime_min=16, weight_mb=380, stall_min=10,
            prerequisites=("eod-candles", "candles"), probe="lab-scanner", min_gap_min=60, day_rule=_weekdays,
            windows=(W("AFTER_CLOSE", 0, (19, 40)), W("MORNING", 0)), sla=Sla("session", 14), catchup=False,
            what="Trading Lab Setup scanner: the NSE stocks whose latest daily bar matches each of the 23 fixed rules, with each rule's past results on the stock (stored candles only; docs/TRADING-LAB.md)"),
        # every morning on the previous session's close (5 Dec 2026; docs/JOBS.md "The sector job"): it reads FinLit's own price store (finlit/sector_feed.py),
        # so it no longer waits for NSE's archive; every daily job of the night goes first (SECTOR_HOURS). Weekend nights as before.
        # Priority 13 (owner, 8 Dec 2026: "it should be updated daily"): in its morning hours it is the one long job with a hard deadline (last start 07:30, done
        # before the 09:15 open), so it goes right after the session chain it reads (candles, technicals, price-sections, lab-scanner: 9 to 12) and before
        # every job that can still start later in the day (ingest, score, prism, the fund jobs: 26 to 30 hours; the back-fills: a week or more). At 95 (the
        # lowest) it waited behind them all: on the first weekday morning, 8 Dec, a deploy hold had pushed the night's jobs back, nine long jobs were queued
        # ahead of it at 05:00 and its 07:30 last start would have passed, leaving the board on Friday's close all day. Weekday nights are untouched (it may
        # start only from 03:30) and on weekend nights it has the lane first anyway (first_in).
        Job("sectors", ("refresh-sectors",), cls="bulk", priority=13, max_runtime_min=90, weight_mb=SECTORS_WEIGHT_MB, peak_floor_mb=364, stall_min=45, prerequisites=("technicals",), resumable=True,
            windows=(W("NIGHT", 0), W("MORNING", 0)), time_rule=SECTOR_HOURS, first_in=WEEKEND_NIGHTS, sla=Sla("session", 16), owns=("sectors",), catchup=False,
            probe="sectors-view", min_gap_min=60,   # task #192: a live set without the Sectors view gets it added (minutes, same files), in these hours only
            gate=Gate("SECTORS_JOB", "The sector job is switched off by SECTORS_JOB=off in /opt/finlit/.env.aws: Sector Pulse and Rotation keep the last published data. Remove the line (or set it to on) and restart the jobs container to bring back the daily build (docs/JOBS.md section 4b)", wants="on", default="on"),   # on since the owner's decision of 18 Nov 2026; daily since 5 Dec 2026; SECTORS_JOB=off still switches it off
            what="Sector Pulse: the day's prices from FinLit's own store (NSE's end-of-day file and Dhan), then every industry's breadth state, leader flags and ranked stocks, swapped in whole (docs/SECTORS.md)"),
        # Phase 2 pack 01 (task #632): market breadth for Sector Pulse, counted from the panel the sector job has just cached and the live board's groups, right
        # after each sector build (probe: the board holds a session the breadth tables do not; prerequisite: never beside a running sector build). A new job:
        # no existing job's schedule, limit or retries changed. Bulk, so it never runs beside another heavy job; about the sector job's prepare stage in memory.
        Job("breadth", ("refresh-breadth",), cls="bulk", priority=16, max_runtime_min=30, weight_mb=BREADTH_WEIGHT_MB, stall_min=20, prerequisites=("sectors",),
            probe="breadth", min_gap_min=30, windows=(W("MORNING", 20),),
            what="Market breadth on Sector Pulse: how many of the stocks the page scans closed above their simple 20/50/200-day averages, rose or fell, made a new 52-week high or low, each session of the past year and by company size (finlit/breadth_job.py; new sessions only, a stored one is never recounted)"),
        # Task #640 rework (point 5): FinLit Learn's docs follow the nightly data. Right after each sector build (probe: the board holds a session the docs
        # are not stamped with; prerequisite: never beside a running sector build), the docs are written again with that session as their data date.
        # A new job: no existing job's schedule, limit or retries changed. Light: database work only, seconds.
        Job("learn-docs", ("refresh-learn-docs",), cls="light", priority=55, max_runtime_min=10, weight_mb=150, stall_min=8, prerequisites=("sectors",),
            probe="learn-docs", min_gap_min=30, windows=(W("MORNING", 20),), sla=Sla("hours", 30), catchup=True, max_attempts=5,
            what="FinLit Learn's docs written again after each Sector Pulse build (task #640): the pre-publish checks, FinLit AI's chunks and the "
                 "data date of every section that reads FinLit's data, so the hub and every doc show the same nightly data date (finlit/learn/loader.py)"),
        # A14 (21 Dec 2026, launch 25 Dec): the deep reports' key highlights, quarter lines and charts read doc_facts, which learn-docs works out in
        # a 240-second share of its 10 minutes (learn/nightfacts.py BUDGET_S), the rest "the next night": 3 of 89 reports had highlights, and about
        # 227 reports are due by launch, the last merged on 24 Dec. This job, right after learn-docs (its prerequisite), works out every report whose
        # facts are older than the docs' last write, the oldest first, 20 minutes a run, and runs again while any is left (probe), so one night
        # covers all of them. learn-docs keeps its own limit and step; database only, the same process as learn-docs (its weight).
        Job("learn-facts", ("refresh-learn-facts", "--max-minutes", "20"), cls="light", priority=55, max_runtime_min=25, weight_mb=150, stall_min=10,
            prerequisites=("learn-docs",), probe="learn-facts", min_gap_min=5, sla=Sla("none"), resumable=True, catchup=True, max_attempts=5,
            what="The deep reports' facts (A14; learn/nightfacts.py): every Learn doc with a Full report whose facts are older than the docs' last "
                 "nightly write worked out from FinLit's database (results of its largest companies, the quarter's sums on two bases, the split), "
                 "the oldest first, 20 minutes a run and again while any is left, so the key highlights, quarter lines and charts are filled every night"),
        # task #845 (FinLit AI C4): "tell me when", after each learn-docs run: database only, a cursor over doc_change, one bell item a member; measured below.
        Job("learn-tell-me", ("learn-tell-me",), cls="light", priority=56, max_runtime_min=10, weight_mb=150, stall_min=8, prerequisites=("learn-docs",),
            windows=(W("MORNING", 20),), sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=3,
            what="Tell me when (task #845, FinLit AI C4): after each learn-docs run, each member is told once, in one bell item, of the new published "
                 "What changed lines and rewritten sections of the Learn docs they follow, and the lines that name a company or a topic they watch; a "
                 "cursor over doc_change and each doc's section versions, so nothing is told twice; database only (finlit/learn/tellme.py)"),
        # Phase 2 pack 02 (task #632): Company size and My stocks on the rotation map. The rotation engine run on four size groups and on every stock as a group
        # of one, against the Industries view's average group, right after each sector build (probe: the board holds a session the tables do not; prerequisite:
        # never beside a running sector build). A new job: no existing job's schedule, limit or retries changed.
        Job("rotation-sets", ("refresh-rotation-sets",), cls="bulk", priority=17, max_runtime_min=45, weight_mb=ROTATION_SETS_WEIGHT_MB, stall_min=30,
            prerequisites=("sectors",), probe="rotation-sets", min_gap_min=30, windows=(W("MORNING", 25),),
            what="Sector Rotation map, Company size and My stocks: the rotation engine on four company-size groups and on every NSE stock as its own group, against the average group (finlit/rotation_sets_job.py); the website draws a person's portfolio, watchlist or basket from the stored rows"),
        Job("ingest-flagship", ("ingest", "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN", "ITC", "LT", "BHARTIARTL", "HINDUNILVR"), cls="bulk",
            priority=15, max_runtime_min=30, weight_mb=300, windows=(W("NIGHT", 144),), sla=Sla("hours", 400), boot=True, resumable=True,
            what="the ten flagship companies first (first start: visitors see them before the long load)"),
        # weight_mb 200 (was 450): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 174 MB over 12 runs; declared 450, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("ingest", ("ingest-all", "--hours", "20", *limit, "--parallel", parallel, "--max-minutes", f"{max(10.0, ingest_cap - 15):g}"), cls="bulk", priority=20, max_runtime_min=ingest_cap, weight_mb=200,
            windows=night_morning, sla=Sla("hours", 26), resumable=True, boot=True, owns=("daily_prices",), prerequisites=("ingest-flagship",),
            what="load or reload every company's statements (resumable; one run is capped so other bulk jobs get their turn)"),
        # 22 Dec 2026 (for #899, the coordinator: 896 of the top 2,500 had no stored report; build them while FinEdge answers live, so launch-day
        # visitors find built pages, not "preparing"): the same loader by day, 09:00-15:00 IST starts, an hour apart, 25 minutes a run, until
        # FinEdge ends (INGEST_DAY_UNTIL, by its day rule: after that day it never starts again). Low in the order (priority 85): the live prices,
        # the market-facing jobs and any run-alone turn go first, the memory gate keeps it from starting where price-sections or listing need the
        # room, and as a bulk job it never runs beside the nightly ingest.
        Job("ingest-day", ("ingest-all", "--hours", "20", *limit, "--parallel", parallel, "--max-minutes", "40"), cls="bulk", priority=85,
            max_runtime_min=55, weight_mb=200, interval_min=60, active_hours=(9, 14), day_rule=_until_finedge_ends, sla=Sla("none"), resumable=True,
            catchup=False, what=f"the nightly loader's set and the unbuilt companies up to rank 2,500, by day until FinEdge ends ({finedge_end.LAST_DAY_TEXT}), so "
                                "they are built from FinEdge's live answers"),
        # weight_mb 260 (was 300): measured weight with margin (for #899, 22 Dec 2026, the coordinator: declared weights over 1.5x the measured p95
        # starved jobs behind the memory gate): p95 198 MB over 13 runs x 1.3; a heavier run raises it again by itself
        Job("score", ("score-all", "--max-minutes", "70"), cls="bulk", priority=30, max_runtime_min=90, weight_mb=260, windows=night_morning, sla=Sla("hours", 26), resumable=True,
            boot=True, prerequisites=("ingest",), owns=("scores",), what="The retired overall score of every listed company (kept running, not shown, task #283)"),
        Job("prism", ("precompute-prism", "--max-minutes", "55", "--limit", "800"), cls="bulk", priority=40, max_runtime_min=60, weight_mb=250 * prism_workers,
            # 1 Dec 2026 (owner): at most one start every 2 hours, day and night (was every 10-30 minutes while the probe said work was waiting): each start
            # makes the FinEdge capture step aside. The NIGHT/MORNING windows fire only when the last success is 20/14 hours old, so in practice the
            # 2-hour gap rules: about 12 runs a day of up to 55 minutes (about 220 companies a run on 2 workers, some 2,600 a day: the weekly re-rating of
            # about 540 fits easily; a model change that makes every company stale takes a day and a half)
            shards=prism_workers, resumable=True, probe="prism", interval_min=120, min_gap_min=120, windows=(W("NIGHT", 20), W("MORNING", 14)), sla=Sla("hours", 26), boot=True, prerequisites=("ingest", "score"),
            gate=Gate("PRISM_PRECOMPUTE_ENABLED", "Prism pre-compute is switched off: PRISM_PRECOMPUTE_ENABLED is not 1", forced=True), owns=("prism",),
            what="FinLit Prism rating of every company with a full report (resumable, one company at a time per worker)"),
        # task #394 (developer file 37, F4): the ready-made lists are built only after the charts are brought up to the newest candles (price-sections,
        # itself after candles), so a list, its figures and its charts read one close
        Job("presets", ("refresh-presets",), cls="bulk", priority=42, max_runtime_min=40, weight_mb=350, windows=(W("NIGHT", 20), W("MORNING", 14)), sla=Sla("hours", 30),
            prerequisites=("prism", "price-sections"), catchup=False,
            probe="presets", min_gap_min=60,   # task #394: candles that arrive after the night's run move the lists the same day, with the charts
            deploy_hold_exempt=True, what="prebuilt screens: momentum and growth scores, industry breadth and theme states, every screen's list into the cache (after the Prism batch; database only)"),
        # task #326: one file per market day for the owner's archive, started by the presets job's completion (its probe sees the finished day without a file;
        # presets is its prerequisite, so it never reads while the lists are being rewritten). Stored results only: a few seconds. Back-fill of earlier days,
        # a few a run, only in the night shift. A run with nothing to do is a success (weekends, holidays).
        Job("scores-export", ("export-scores",), priority=44, max_runtime_min=10, weight_mb=440, stall_min=8, probe="scores-export", min_gap_min=5,
            prerequisites=("presets",), sla=Sla("hours", 30), owns=(), what="the day's scores and every ready-made screen, one file a market day, for the owner's archive (/internal/export/scores)"),
        # task #621 part F (pack 02): each saved Query builder basket compared with its last run after every close (joined / left, the rules crossed),
        # and the day's basket alerts. Started by the presets job finishing a day that some basket has no run for (probe; presets is its prerequisite, so
        # it reads the day's table once the lists are built). Runs whatever the page switch p1_baskets_log says, so no record day is lost (RELEASE.md).
        Job("basket-changes", ("log-baskets",), priority=45, max_runtime_min=15, weight_mb=400, stall_min=10, probe="basket-changes", min_gap_min=5,
            prerequisites=("presets",), sla=Sla("hours", 30), owns=(), what="saved Query builder baskets: what joined and left after each close, and the basket alerts (docs/JOBS.md)"),
        Job("stress", ("refresh-stress", "--max-minutes", "40"), cls="bulk", priority=43, max_runtime_min=50, weight_mb=420, stall_min=20, windows=(W("NIGHT", 20), W("MORNING", 14)),
            sla=Sla("hours", 30), resumable=True, prerequisites=("ingest", "macro"), catchup=True, max_attempts=5, probe="stress", min_gap_min=5,
            what="Stress Lab: builds and stores the page and the company pack of every covered company (₹10,000 Cr or more: large, mid and small caps that are not banks, NBFCs or insurers), companies with no "
                 "page first, then the oldest; resumable: a run that reaches its time cap with companies left is run again a few minutes later (probe), so every company is "
                 "built every day; a company that fails is logged with the reason and tried again (docs/STRESS.md)"),
        # Forecast v2 part 2 (13 Dec 2026, docs/forecast/API.md): the accuracy test behind the forecast page's ranges, after the night's statement load
        # (ingest). Database only, numpy only, a few seconds of work: measured on a local copy of 1,149 companies (31,666 scored estimates) at 2.9 s of
        # testing and a 123 MB peak for the whole worker process (imports included); light, so it never holds the bulk lane. It replaces its table in
        # one transaction, and a failed run keeps the previous rows (the page keeps its ranges).
        Job("forecast-calibrate", ("forecast-calibrate",), cls="light", priority=56, max_runtime_min=15, weight_mb=440, stall_min=10,
            windows=(W("NIGHT", 20), W("MORNING", 14)), sla=Sla("hours", 30), prerequisites=("ingest",), catchup=True, max_attempts=5,
            what="Forecast accuracy (forecast v2): the walk-forward test of the models the forecast page shows (revenue: the combination; profit: the "
                 "revenue estimate x the recent net margin, scored against the latest year held flat, and Theta for quarters) over every company's "
                 "stored financials, by company size; writes the measured ranges and "
                 "accuracy to forecast_calibration in one transaction for GET /api/forecast (finlit/forecast/job.py)"),
        # weight_mb 180 (was 250): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 159 MB over 12 runs; declared 250, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("earnings-calls", ("refresh-earnings-calls",), cls="bulk", priority=44, max_runtime_min=60, weight_mb=180, stall_min=40, windows=(W("NIGHT", 20), W("MORNING", 14)),
            sla=Sla("hours", 48), resumable=True, catchup=False, max_attempts=3,
            gate=Gate("GEMINI_API_KEY", "Earnings-call summaries are off: GEMINI_API_KEY is empty (docs/EARNINGS-CALLS.md)", kind="set"),
            what="earnings-call summaries: finds the latest transcripts of the largest companies, reads their text and answers ten fixed questions with the language model, quote by quote (bounded per run, free tier)"),
        # for #881 (21 Dec 2026, the coordinator from the live job table): its measured peak is 720 MB (reading up to 80 pages of a presentation), so
        # it runs alone, and its probe re-ran it every 5 minutes at any hour while presentations were left: at 13:42 IST on a market day it was next
        # in line for the run-alone turn, ahead of kpi-registry and company-docs. It starts only every night from 21:30 to 08:30 IST (QUIET_NIGHTS).
        Job("discovery", ("refresh-discovery", "--max-minutes", "40", "--limit", "300"), cls="bulk", priority=48, max_runtime_min=50, weight_mb=250, stall_min=25,
            windows=(W("NIGHT", 20), W("MORNING", 14)), time_rule=QUIET_NIGHTS, sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=5, probe="discovery", min_gap_min=5,
            what="Discovery (task #221): reads each company's newest investor presentation from Documents (first 80 pages) and puts the company in the founder's 35 "
                 "themes by their keywords, with the sentences that hold figures; only companies with a new presentation (or a failed read a day old); resumable: a run "
                 "that stops with presentations left is run again a few minutes later (probe); a file the exchange does not give is recorded with the reason (docs/DISCOVERY.md)"),
        Job("concalls", ("refresh-concalls", "--max-minutes", "20", "--limit", "160"), priority=49, max_runtime_min=30, weight_mb=180, stall_min=20,
            windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=120, sla=Sla("hours", 12), resumable=True, catchup=True,
            what="Concall Monitor (task #278): new earnings-call filings (schedule, recording, transcript, presentation) from the stored announcements; reads each "
                 "letter once from the exchange (the call's date and time, the audio link), keeps a transcript's text for the page and FinLit AI; 160 letters a run, "
                 "newest first, none started after 20 min; a file the exchange does not give is tried again on later runs (three tries, the reason kept) (docs/CONCALLS.md)"),
        # task #560: FinLit AI's filing history (finlit/dochistory.py). The last of the bulk jobs before the sector job, off-peak only. Each run has a
        # 15-minute share before it steps aside for a job with time to spare (12 Dec 2026: stepping aside for any waiting job left it at 0 files a run);
        # a deploy, or a waiting job that is late, near its promise or in its deadline hours, gets the lane at once
        # weight_mb 110 (was 250): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 97 MB over 20 runs; declared 250, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("doc-history", ("refresh-doc-history", "--max-minutes", "25", "--limit", "300"), cls="bulk", priority=94, max_runtime_min=35, weight_mb=110,
            stall_min=20, windows=(W("NIGHT", 20), W("MORNING", 14)), time_rule=DOC_HOURS, sla=Sla("hours", 30), resumable=True, catchup=True,
            max_attempts=5, probe="doc-history", min_gap_min=10, steps_aside_for_urgent=True,
            what="FinLit AI's filing history (task #560): the last 8 quarters of results filings, investor presentations and call transcripts, plus annual "
                 "reports and investor-day / analyst-meet decks, of the 500 largest companies, found in the filings FinLit stores (and NSE's list for older "
                 "quarters) and read once each from the exchange archive, new filings first, then the largest companies; one request at a time with a "
                 "pause, robots.txt obeyed; starts only 21:30 to 08:30 IST and at weekends; each run reads for at least 15 minutes, then steps aside for "
                 "any job waiting for it; at once for a deploy, or for a waiting job that is late, near its promise or in its deadline hours; stops downloading at 85% disk (the disk ladder, after the 82% alert); resumable (progress: /api/jobs/doc-history)"),
        # task #566: FinLit AI's head-to-head set re-run by the server (finlit/ask/irisjob.py). Daily; it asks the model only when the set changed or
        # its last run is 7 days old, so most days it ends in a second
        # for #881: QUIET_NIGHTS, so it is never due by day and never takes the run-alone turn in market hours
        Job("ai-h2h-check", ("run-h2h-check", "--own-when-no-key"), cls="light", priority=72, max_runtime_min=195, weight_mb=300, stall_min=15, windows=(W("NIGHT", 20),),
            time_rule=QUIET_NIGHTS, sla=Sla("hours", 192), catchup=True, max_attempts=3, probe="ai-h2h-check", min_gap_min=30,
            what="FinLit AI's head-to-head set (task #566): its prompts asked through the site's own question path with the Answer check on (no "
                 "allowance used, nothing cached or remembered) and scored, only when the set changed or the last run is 7 days old (then at any hour, 30 min after the last try, while no other check is asking); each prompt's "
                 "verdict next to the 6 Dec grade at /api/jobs/ai-h2h-check (never an answer's text), the answers in Console > Answer check; starts only 21:30 to 08:30 IST"),
        # task #867: the owner's recheck set asked by the server after each deploy (finlit/ask/recheckjob.py), on FinLit's own path only (no outside
        # key), five questions a minute at most, in the quiet hours; ranked after the head-to-head so it waits behind it and every long job. Declared
        # weight as the head-to-head's (the same path in the same process: the site's own app answering one question at a time), 9 questions instead
        # of 130; a heavier measured run raises it by itself. Promise 8 days: with no deploy it is due once a week, so a quiet week never reads late
        Job("ai-recheck", ("run-recheck",), cls="light", priority=76, max_runtime_min=25, weight_mb=300, stall_min=10, windows=(W("NIGHT", 20),),
            time_rule=QUIET_NIGHTS, sla=Sla("hours", 192), catchup=True, max_attempts=3, probe="ai-recheck", min_gap_min=30,
            what="FinLit AI's owner recheck set (task #867): the recheck questions that need no member's own data, asked through the site's own "
                 "question path with the Answer check on (no allowance used, nothing cached or remembered) on FinLit's own path only (no outside "
                 "key), five a minute at most, each answer graded by code; only after a deploy (the code version changed since its last run) or "
                 "once a week, only 21:30 to 08:30 IST, while no other check is asking; the result on the scorecard's Owner recheck row and in "
                 "Console > Answer check"),
        # task #807 (FinLit AI A4): one document per listed company (finlit/company_docs.py), built by code from FinLit's public data, no model;
        # light, the night shift; resumable (the companies never built first, then the oldest)
        # weight_mb 200 (was 300): measured weight with margin (for #899, 22 Dec 2026, the coordinator): peak 152 MB x 1.3, one measured run; declared
        # 300 it fitted only an empty container (313 MB idle free) and waited from 21 Dec 10:21Z; a heavier run (an out-of-memory one included)
        # raises it again by itself
        Job("company-docs", ("company-docs", "--max-minutes", "25", "--limit", "400"), cls="light", priority=74, max_runtime_min=35, weight_mb=200,
            stall_min=12, windows=(W("NIGHT", 40),), sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=3, probe="company-docs",
            min_gap_min=30,
            what="One document per listed company (task #807, FinLit AI A4): the company report of D5 (overview, results, industry measures from "
                 "filings with their page, checked filing articles, strengths and watch-outs) built by code from FinLit's public data as a visitor "
                 "(the same for everyone), every figure traced, no outside model; the companies never built first, then the oldest past 20 hours; "
                 "resumable; served at /api/company-docs/<symbol>"),
        # task #811 (FinLit AI D4): the connection map (finlit/connections.py), rules over the classification and the filing passages, no model;
        # light, the night shift, once a night
        Job("connection-map", ("connection-map", "--max-minutes", "20"), cls="light", priority=75, max_runtime_min=30, weight_mb=125, stall_min=12,
            windows=(W("NIGHT", 40),), sla=Sla("hours", 30), catchup=True, max_attempts=3, probe="connection-map", min_gap_min=60,
            what="The connection map (task #811, FinLit AI D4): which companies and industries are linked to which raw materials, customer groups, "
                 "policies and indicators, from FinLit's classification and each company's own filing pages by a fixed lexicon (a link kept when at "
                 "least two pages name it, with two exact sentences and their pages), no model; served at /api/connections"),
        # task #771 (FinLit AI B7, never a dead end): the daily drill (finlit/ask/drill.py). Light: no model, no outside API; 40 questions at five a
        # minute (about 8 minutes), night shift only
        Job("ai-never-dead-end", ("ai-never-dead-end", "--sample", "40"), cls="light", priority=73, max_runtime_min=25, weight_mb=230, stall_min=12,
            windows=(W("NIGHT", 40),), sla=Sla("hours", 30), catchup=True, max_attempts=3, probe="ai-never-dead-end", min_gap_min=30,
            what="FinLit AI's never-a-dead-end drill (task #771): 40 questions of the team's bank (a different 40 each night) asked through the site's own "
                 "question path with every outside engine switched off in that process (no API call, no cost, no real outage), proving each still "
                 "gets an answer from FinLit's own data; the share answered by rung on the scorecard's Unanswered row (Redis ask:drill:last)"),
        # task #615: FinLit AI's document search (finlit/ask/passages.py). Light: database work and short calls to Perplexity's embeddings; runs
        # round the clock in short runs, so a document kept by FinLit AI, the Concall Monitor, Discovery or doc-history is searchable by meaning soon
        Job("doc-index", ("index-documents", "--max-minutes", "20", "--limit", "400"), cls="light", priority=60, max_runtime_min=30, weight_mb=200,
            stall_min=15, interval_min=60, sla=Sla("hours", 12), resumable=True, catchup=True, max_attempts=5, probe="doc-index", min_gap_min=30,
            what="FinLit AI's document search (task #615): every kept document (results filings, presentations, call transcripts, annual reports) "
                 "split into page passages searchable by keyword, then each passage's meaning from Perplexity's contextual embeddings "
                 "(pplx-embed-v2-context-0.6b, about $0.02 per million words of text; skipped until the Perplexity key is set); newest documents first; resumable"),
        # task #759 (FinLit AI plan B1): FinLit's own vectors, made on our own server by the image's bge-small model (no outside service). Bulk, in
        # the night shift only, under the memory gate (measured 18 Dec 2026: 121 MB loaded, 312 MB at the peak in batches of 4), and a run stops by
        # itself when the host's free memory falls below OWN_EMBED_MIN_FREE_MB (the website comes first); resumable, the next night continues
        # weight_mb stays 350 (for #899, 23 Dec 2026): its documented peak is 312 MB in batches of 4 (measured 18 Dec, above), above the one
        # measured run behind p95 x 1.4 (255 MB), so it is kept at its documented peak with margin, as sectors and lab-rsi are
        Job("own-embed", ("own-embed", "--max-minutes", "40", "--limit", "4000"), cls="bulk", priority=62, max_runtime_min=50, weight_mb=350, peak_floor_mb=312,
            stall_min=20, windows=(W("NIGHT", 0),), sla=Sla("none"), resumable=True, catchup=False, max_attempts=5, probe="own-embed", min_gap_min=30,
            what="FinLit's own vectors (task #759, docs/finlit-ai/PLAN.md B1): every FinLit Learn piece (task #760: the sections cut at their sub-"
                 "headings, at most half of a run while passages wait) and every kept filing passage embedded on our own server by the small open "
                 "model already in the image (bge-small-en-v1.5, int8), the retrieval test's pages first; night shift "
                 "only, stops when the server's free memory is low; the weekly retrieval test compares them with Perplexity's. Task #899: the "
                 "free Learn pieces are also made on GitHub's free machines (the offload own-embed-learn, the same model and code); while those "
                 "results are inside their 30-hour promise and at most one offload run (8,000 pieces) waits, this job leaves the free pieces out "
                 "(passages and paid pieces as before); with more waiting it reads every piece from the other end of its order"),
        # task #767 (FinLit AI plan B3): the answer cards of the 500 questions asked most, built from the Glossary and the Learn docs for both Learn
        # tiers and kept in Redis until after the next night, so they answer at once. Light: database reads and Redis writes only, no model, no
        # provider (measured 18 Dec 2026 on a copy of the full library, 383 docs: 161 MB peak, the same as the job process doing nothing, so the
        # cards add nothing measurable; 4 s for 500 questions)
        Job("ask-cards", ("build-ask-cards", "--max-minutes", "20", "--limit", "500"), cls="light", priority=73, max_runtime_min=30, weight_mb=135,
            stall_min=15, windows=(W("NIGHT", 20),), sla=Sla("hours", 48), catchup=True, max_attempts=3, probe="ask-cards", min_gap_min=60,
            what="FinLit AI's answer cards (task #767, docs/finlit-ai/PLAN.md B3): the 500 questions asked most in the last 90 days (the question "
                 "memory and the Learn question log, counted by their words, topped up from the team's question bank), each given its card from the "
                 "Glossary and the Learn docs for the Free and the paid Learn tier, kept in Redis (ask:card:*) for 36 hours; no model, no outside "
                 "service; the share answered and the cards by kind at /api/mf/status (run:build-ask-cards)"),
        # task #839 (FinLit AI plan D3): the management promise tracker, from the checked call-transcript articles and the stored results; light,
        # database only (no model, no provider)
        Job("promise-tracker", ("build-promises", "--max-minutes", "10"), cls="light", priority=74, max_runtime_min=20, weight_mb=200,
            stall_min=10, windows=(W("NIGHT", 20),), sla=Sla("hours", 48), catchup=True, max_attempts=3, probe="promise-tracker", min_gap_min=60,
            what="FinLit AI's promise tracker (task #839, docs/finlit-ai/PLAN.md D3): each guidance or margin point of the checked call-transcript "
                 "articles read by rules as a claim (measure, range, period) and checked against the company's reported quarters, into promise_claims; "
                 "no model; the counts at /api/mf/status (run:build-promises)"),
        Job("doc-search-test", ("eval-doc-search", "--sample", "60", "--max-minutes", "25"), cls="light", priority=70, max_runtime_min=35, weight_mb=730,
            stall_min=20, daily_at=(13, 10), day_rule=_sunday, sla=Sla("hours", 192), catchup=True, max_attempts=3,
            what="FinLit AI's document search tested every week (task #623): a frozen set of 60 questions, each written once for one sampled page, searched "
                 "by keywords, keywords and meaning, the funnel and the funnel re-ranked; how often that page comes first and within six, by kind of "
                 "document, at /api/mf/status (run:eval-doc-search) with the last 26 runs' summaries; skipped without the Anthropic key"),
        # task #768 (FinLit AI plan C2): a new results filing, presentation or transcript of the 500 largest companies read the same evening, its
        # article written, its passages given their meaning and its industry's What changed line written; probe-driven, every 10 minutes while
        # there is work, outside market hours and the sector job's hours (FILING_HOURS); light: no model in memory; measured 18 Dec 2026 on 30
        # real filings of 12 companies (scripts/filing_day_measure.py): 275 MB at the peak (doc-history's PDF reader), 112 s for the run
        Job("filing-day", ("filing-day-updates", "--max-minutes", "12", "--limit", "60"), cls="light", priority=58, max_runtime_min=20, weight_mb=300,
            stall_min=12, time_rule=FILING_HOURS, sla=Sla("none"), resumable=True, catchup=True, max_attempts=5, probe="filing-day", min_gap_min=10,
            what="Filing-day updates (task #768, docs/finlit-ai/PLAN.md C2): each new results filing, investor presentation and call transcript of the "
                 "500 largest companies read once from the exchange archive as soon as FinLit stores it (searchable by keyword at once), its passages' "
                 "meaning and its checked article made, and one line per company and quarter written in its industry's Learn \"What changed\" with "
                 "FinLit's own figures for that quarter; outside market hours and the sector job's hours; the time of each step kept per filing "
                 "(/api/jobs/filing-day)"),
        # FinLit AI plan A7 part 1 (task #828): each Global Desk story the gate kept, written as a dated, sourced "What changed" line in every
        # Learn industry and sub-industry document its driver rules reach; only while the world_desk switch is on (closed: the lines are held).
        Job("world-lines", ("world-lines",), cls="light", priority=59, max_runtime_min=8, weight_mb=120, stall_min=6,
            time_rule=FILING_HOURS, sla=Sla("none"), resumable=True, catchup=True, max_attempts=3, probe="world-lines", min_gap_min=60,
            what="World updates in the Learn documents (plan A7, finlit/world_lines.py): each story the Global Desk's gate kept in the last 7 days "
                 "(a top-tier story only once its card is published), one line in each industry and sub-industry document the desk's active driver "
                 "rules reach (headline, outlet, date, the channel and what the rule says it tends to do), at most 3 a document a day, checked like "
                 "every Learn line; at most hourly, outside market hours and the sector job's hours; nothing while the world_desk switch is off"),
        # FinLit AI plan A6 (task #825): each new PIB release (the official wire's pib-rss items) linked to the central scheme it names, the outlay
        # and period only from a release that states them, a release announcing a scheme not yet listed kept for a person; database only.
        Job("gov-schemes", ("gov-schemes", "--limit", "20000"), cls="light", priority=71, max_runtime_min=10, weight_mb=120, stall_min=8,
            daily_at=(21, 50), sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=3,
            what="Government schemes (plan A6, finlit/schemes.py): the PIB releases not read yet linked to the central scheme each names, outlays and "
                 "periods only from a release that states them, new-scheme releases kept for a person (gov_schemes, /api/schemes, FinLit AI's "
                 "get_government_schemes); every evening at 21:50 IST"),
        # FinLit AI plan F0 (task #780): every outside AI call is a row of ai_cost_log (ai/ledger.py); this sums the last 3 days per feature into
        # ai_cost_daily for Console > FinLit AI, "Outside AI by feature". One grouped INSERT, database only.
        Job("ai-cost-rollup", ("ai-cost-rollup",), cls="light", priority=73, max_runtime_min=5, weight_mb=170, stall_min=4, interval_min=60,
            sla=Sla("hours", 30), catchup=True, max_attempts=3,
            what="Outside AI by feature (plan F0, ai/ledger.py): the last 3 days of ai_cost_log summed per day, feature, provider and model into "
                 "ai_cost_daily (calls, failed calls, text sent and received, cost, seconds), read by Console > FinLit AI; hourly, one grouped query"),
        # FinLit AI plan A8 (task #823): every data family FinLit holds, checked three ways (FinLit AI reads it, a document carries it, it is fresh), stored
        # once a month so the change is visible; the AI scorecard shows the same table live. Database only, under a second.
        Job("ai-coverage", ("ai-coverage",), cls="light", priority=72, max_runtime_min=5, weight_mb=120, stall_min=4,
            daily_at=(13, 40), day_rule=_first_sunday_of_month, sla=Sla("hours", 24 * 38), catchup=True, max_attempts=3,
            what="FinLit AI's coverage table (plan A8, ask/coverage.py): every data family checked three ways, whether FinLit AI can read it, whether "
                 "a Learn document carries it and whether its jobs ran recently; one row a month in ai_coverage_runs (Console > AI scorecard)"),
        # task #773 (FinLit AI plan C0, FinEdge ends 20 Dec 2026): the day's announcements counted from FinEdge, the data platform and FinLit's
        # store, every evening hour, so the switch of the Announcements dataset is decided on measured numbers; two small requests a run
        # Task #773 (the coordinator's decision of 18 Dec 2026): FinEdge ends on 20 Dec and the verdict needs evenings both sources answered, but
        # after the jobs move of 18 Dec the check waited behind one run-alone job after another (calendars, results, world-news). Until 21 Dec 2026
        # 23:59 IST it is ordered at priority 20 (above the world jobs); from 22 Dec it falls back to 57 by itself. Only the order changes: no job
        # is skipped or weakened, every other job keeps its priority, memory, schedule and limit, and the world jobs still run on their turn.
        Job("filing-feed-check", ("filing-feed-check",), cls="light", priority=57, raised=(20, FEED_CHECK_RAISED_UNTIL), max_runtime_min=10, weight_mb=170, stall_min=8,
            time_rule=FEED_CHECK_HOURS, sla=Sla("none"), resumable=True, catchup=True, max_attempts=3, probe="filing-feed", min_gap_min=55,
            what="The filing feed after FinEdge (task #773, docs/finlit-ai/PLAN.md C0): the day's and yesterday's market-wide announcements asked "
                 "of FinEdge (while it answers) and of the FinLit Data platform, and FinLit's stored filings read, each announcement kept once per "
                 "source with when it was first seen; counts, companies and delay from the exchange's time per day and source, what one source "
                 "has that the other has not, and the verdict on switching Announcements (the team switches it in Console > Data source); "
                 "every hour 16:00 to 02:00 IST and at 08:00 (/api/jobs/filing-feed)"),
        # for #899 (the coordinator's decision of 21 Dec 2026): Announcements is on FinLit Data since 21 Dec 00:43 IST, but nothing wrote the
        # day's filings into the feed in market hours (the check and filing-day keep out of them), so at 10:46 IST the feed had none of 21 Dec.
        # Light: one small request to the platform and the database, no file read; lower priority than quotes. weight_mb 130: the whole worker
        # process peaked at 116 MB on a local copy (101 MB of it imports and the database pool) in the heaviest run there is, six days of 3,000
        # filings each (the day's first run with the backfill), plus 10%; below the 168 MB the container has free with no job running, so it
        # never runs alone, and inside market hours stale quotes go before it (tests/test_filing_intake_899.py).
        Job("filing-intake", ("filing-intake",), cls="light", priority=30, max_runtime_min=8, weight_mb=130, stall_min=6, interval_min=30,
            interval_market=True, day_rule=_weekdays, sla=Sla("none"), catchup=False, max_attempts=3,
            what="The day's filings in market hours (for #899): every 30 minutes the FinLit Data platform's announcement list of the day, and each "
                 "filing of a company FinLit lists that the feed lacks written to it (company, time, category, words and exchange link; no file is "
                 "read: the words inside stay with filing-text and filing-day after hours); the day's first run also asks the three days before "
                 "(evening and weekend filings), and 19 to 24 Dec once (the store missed them)"),
        # FinLit AI plan F3 (local modes): each kept document's article from its own sentences by rules, no outside model, compared with the
        # model's article of the same document; database and regular expressions only; at most 40 documents a run in market hours
        # weight_mb 150 (was 200): measured weight with margin (for #899, 22 Dec 2026): p95 109 MB over 4 runs x 1.3; a heavier run raises it again by itself
        Job("doc-articles-local", ("write-local-articles", "--max-minutes", "15", "--limit", "400"), cls="light", priority=63, max_runtime_min=25,
            weight_mb=150, stall_min=15, interval_min=60, sla=Sla("none"), resumable=True, catchup=True, max_attempts=5, probe="doc-articles-local",
            min_gap_min=30,
            what="Filing articles without an outside model (docs/finlit-ai/PLAN.md F3): each kept document's article written from its own "
                 "sentences by section cues and checked like the model's (quote on its page, figures printed there), compared with the model's "
                 "article of the same document; FinLit AI reads it only where no model article exists"),
        # task #793 (FinLit AI plan C5): a line for every filing, by rules alone (no model); database and regular expressions only, every 15
        # minutes so a new filing has its line within the hour; in market hours at most filing_lines.MARKET_LIMIT lines a run
        # weight_mb 120 (was 150): measured weight with margin (for #899, 22 Dec 2026): p95 85 MB over 3 runs x 1.3; a heavier run raises it again by itself
        Job("filing-lines", ("filing-lines", "--max-minutes", "6"), cls="light", priority=56, max_runtime_min=12, weight_mb=120, stall_min=10,
            interval_min=15, sla=Sla("hours", 2), resumable=True, catchup=True, max_attempts=5, probe="filing-lines", min_gap_min=10,
            what="A line for every filing (task #793, docs/finlit-ai/PLAN.md C5): each exchange announcement FinLit stores gets its kind and a "
                 "one-line summary made by rules from its own category, subject and opening text (no model; every figure in a line printed in the "
                 "filing), newest first; sent by /api/feed as line and lineKind for the filings timeline and FinLit AI"),
        Job("doc-articles", ("write-doc-articles", "--max-minutes", "20", "--limit", "60"), cls="light", priority=61, max_runtime_min=30, weight_mb=190,
            stall_min=15, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="doc-articles", min_gap_min=30,
            what="FinLit AI's document articles (task #620, Multibagg's articles from long documents): a page-cited article for each kept document "
                 "(results filings, presentations, call transcripts, annual reports) in fixed sections by kind, every point's quote checked on its page "
                 "and every figure found there; newest documents first, within a daily cap (DOC_ARTICLES_PER_DAY, DOC_ARTICLES_USD_PER_DAY); skipped until "
                 "the Anthropic key is set; resumable"),
        Job("doc-kpis", ("write-doc-kpis", "--max-minutes", "20", "--limit", "60"), cls="light", priority=62, max_runtime_min=30, weight_mb=150,
            stall_min=15, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="doc-kpis", min_gap_min=30,
            what="Industry KPIs from filings (task #763, FinLit AI plan A2): once a day, cash flow from operations, capex and net debt of every company "
                 "from its stored yearly statements; then the kept results filings, presentations and call transcripts of the banks, cement, IT, "
                 "pharma and automobile companies, newest first, read by the model for their industry's measures (CASA, GNPA, NIM; volume, EBITDA "
                 "per tonne; constant-currency growth, attrition; US revenue, R&D; volumes by segment, EV share), every value's quote checked on its "
                 "page and its figure found there; within a daily cap (DOC_KPIS_PER_DAY, DOC_KPIS_USD_PER_DAY); without the Anthropic key only "
                 "the statement rows; resumable"),
        Job("kpi-registry", ("kpi-registry", "--max-minutes", "10", "--limit", "200"), cls="light", priority=63, max_runtime_min=15, weight_mb=180,
            stall_min=10, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="kpi-registry", min_gap_min=30,
            what="The Industry KPI registry's rule readers (task #887, docs/finlit-ai/UPGRADE-PLAN.md L1a), no model, database only: each kept results "
                 "filing of a bank, insurer and NBFC read for the ratios its regulator's format makes it print (capital adequacy, CET1, NPA, RoA; "
                 "solvency, persistency; Stage 3, CRAR, provision coverage), and each kept results filing, presentation, investor day and call of "
                 "the other 28 registry industries for their operating KPIs (IT, Pharma, Cement: A14's readers; Autos, Power, Telecom, metals, "
                 "FMCG, Chemicals, Realty, Capital goods, Airlines, Hotels, Retail, Oil, Petroleum products, Gas, Coal, Hospitals, Ports and "
                 "airports, Construction, Capital markets, Fertilisers, Logistics, Cinemas, Restaurants, Minerals: A13's), each value kept with its page "
                 "and line; newest first; "
                 "the per-company tables at /api/kpi-registry; resumable"),
        Job("company-mix", ("company-mix", "--max-minutes", "10", "--limit", "300"), cls="light", priority=65, max_runtime_min=15, weight_mb=180,
            stall_min=10, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="company-mix", min_gap_min=30,
            what="A company's revenue mix by segment and by geography (task #889, docs/finlit-ai/UPGRADE-PLAN.md section 3 point 5): each kept "
                 "results filing read by rules, no model, for the segment revenue table SEBI's Reg 33 makes every company with more than one "
                 "segment print (three quarters and the full year a filing), each row kept with its page and line and only when the segments "
                 "add up to the printed total; newest first; then, in the time left, the geography note of the kept annual reports (Ind AS 108, "
                 "kpireg/geo_annual.py), largest company first, only the pages that mention geography; database only; /api/company-mix/<symbol>; "
                 "resumable"),
        Job("brsr", ("brsr", "--max-minutes", "10", "--limit", "120"), cls="light", priority=66, max_runtime_min=15, weight_mb=180,
            stall_min=10, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="brsr", min_gap_min=30,
            what="A company's ESG figures from the BRSR in its annual report (task #888, docs/finlit-ai/UPGRADE-PLAN.md L1): each kept annual "
                 "report read by rules, no model, for the BRSR Core rows SEBI's format fixes (total and renewable energy, energy intensity, Scope 1 "
                 "and 2 emissions, water withdrawn and consumed, employees and the share of women), both years a report prints, each with its page "
                 "and line, only the pages that look like a BRSR leaving the database; newest first; database only; /api/industry-facts/esg; resumable"),
        Job("reported-eps", ("reported-eps", "--max-minutes", "8", "--limit", "120", "--batch", "20"), cls="light", priority=64, max_runtime_min=12,
            weight_mb=170, stall_min=10, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5, probe="reported-eps",
            min_gap_min=30,
            what="Reported EPS (task #896, docs/finlit-ai/REPORTED-EPS.md): each kept results filing and annual report read by rules, no model, "
                 "for the EPS the company printed (basic and diluted, consolidated or standalone, with its page), kept only when the filing's own "
                 "profit and share figures bear it out, beside the provider's figure, never over it; then the stored financials section of each "
                 "company read gets its epsReported block afresh; newest first, 20 documents at a time; database only; resumable"),
        # --limit 600 (26 Dec 2026, task #923): 120 filings took 16 s and 9.7 s on the server (24 and 26 Dec), the time went on waiting for a turn; one
        # filing's pages are in memory at a time, so the peak (86 MB measured) does not grow with the limit; --max-minutes 8 still ends a slow run
        Job("results-reader", ("results-reader", "--max-minutes", "8", "--limit", "600", "--batch", "10"), cls="light", priority=63,
            max_runtime_min=12, weight_mb=170, stall_min=10, interval_min=60, sla=Sla("hours", 24), resumable=True, catchup=True, max_attempts=5,
            probe="results-reader", min_gap_min=30,
            what="Results reader (task #923, docs/finlit-ai/RESULTS-READER.md): each kept results filing read by rules, no model, for its "
                 "quarterly profit and loss (consolidated and standalone), every figure kept only when the filing's own totals tie it, the rest "
                 "dropped with its reason; the quarters kept in filing_statement_rows (migration 333, source filing, with the document) and "
                 "merged at every report build: a quarter the provider copy lacks is filled, a held one changes only where the filing's own "
                 "column differs (logged in filing_statement_changes); newest first, 10 documents at a time; database only; resumable"),
        Job("news-sentiment", ("score-sentiment", "--max-minutes", "30", "--limit", "40000"), cls="bulk", priority=44, max_runtime_min=40, weight_mb=550,
            stall_min=20, windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=180, sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=5,
            probe="news-sentiment",
            what="News sentiment (task #365): scores every news item and exchange filing not scored yet with the financial-news language model "
                 "(finlit/sentiment.py: an int8 ONNX DistilRoBERTa, one thread, about 300 MB), newest first, up to 40,000 a run; the score is "
                 "P(positive) - P(negative) from -1 to +1. Database only; continues where it stopped. Task #899: the fallback of the offload "
                 "news-sentiment (GitHub's free machines, the same model): while those results are inside this job's 30-hour promise and at "
                 "most one offload run (12,000 items) waits, it scores nothing and finishes at once, and its every-3-hours runs are held by its "
                 "probe; with more waiting it scores too, oldest first (the offload reads newest first)"),
        Job("market-mood", ("refresh-market-mood",), priority=30, max_runtime_min=10, weight_mb=520, stall_min=10,
            interval_min=30, active_hours=(6, 23), sla=Sla("active", 2.0), catchup=False,
            what="Trading Lab Market mood: world headlines from Google News for eight topics that move Indian markets (the Fed, crude, the rupee, "
                 "US and Chinese markets, foreign investors, ...), each scored by the news-sentiment model; the last 48 hours kept (lab/mood.py)"),
        # task #365 re-check (28 Nov 2026): the filings' own words for the sentiment job, which until then read only the exchange's subject line. Light
        # (network-bound, one small PDF at a time, about 120 MB), its own lane beside the bulk jobs; resumable: every outcome is kept, the next run continues.
        Job("filing-text", ("read-filings", "--max-minutes", "20", "--limit", "300"), priority=45, max_runtime_min=30, weight_mb=280, stall_min=20,
            windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=180, sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=5,
            what="Filing text (task #365): the opening paragraphs of exchange filings that have no text beyond their subject line, from the first two pages "
                 "of their PDFs on the exchange's archive (letterhead, addresses and signatures taken out), for the sentiment score; newest first, 300 a run, "
                 "none started after 20 min, one request at a time with a pause, robots.txt obeyed; routine filings are not fetched; a file that fails is "
                 "tried again after 3, 9 and 27 days, a scan with no text is not asked for again (finlit/filing_text.py)"),
        # task #831 (FinLit AI D10): the morning brief, built in the MORNING window (05:00 to 08:00 IST) on weekdays from tables already held. Measured on a
        # local copy: 1,000 members (10 companies each, 400 filings, 200 companies' quarters) in 2 s, 106 MB peak for the whole worker process.
        Job("member-brief", ("member-brief", "--max-minutes", "15"), priority=40, max_runtime_min=20, weight_mb=200, stall_min=15,
            windows=(W("MORNING", 20),), day_rule=_weekdays, interval_min=1200, sla=Sla("hours", 30), resumable=True, catchup=True, max_attempts=3,
            what="Morning brief (task #831, FinLit AI D10): for each member with the equity portfolio and watchlists, what was filed and published "
                 "since their last brief about the companies they hold and follow (filings, results with their figures, insider and SAST trades), "
                 "the day's Indian policy releases, and a holding's measure that left its own range of the previous 8 quarters; one brief and one bell "
                 "item per member, each trend break its own bell item once; database only, by code; members who switched it off get none (finlit/brief/)"),
        # task #957 (My investments report): the month-end copies. From the 1st of the month until every member has theirs: a run with nobody left asks one
        # query and ends. It starts after the night's NAVs, ETF prices and ratings, and holds none of them back for longer than its own 15 minutes.
        Job("report-copies", ("report-copies", "--max-minutes", "15"), priority=41, max_runtime_min=20, weight_mb=200, stall_min=15,
            windows=(W("MORNING", 0.5),), day_rule=_first_five_days, min_gap_min=30, sla=Sla("hours", 24 * 28), prerequisites=("mf", "etf", "prism"),
            resumable=True, catchup=True, max_attempts=3, owns=("report_copies",),
            what="Month-end copies of My investments report (task #957): for each member with a portfolio plan and five holdings or more, the whole report as "
                 "of the month's last trading day, kept once and never changed (report_copies), with one bell row unless the member switched it off; one "
                 "member at a time, those done are skipped; database and Redis only, no outside request while a copy is made (finlit/myreport/copies.py)"),
        # task #826 (FinLit AI A9): official alternate data. Light and short: a live run (GST, FADA, AMFI's copy, UPI's check) took 30 s at 127 MB peak.
        Job("alt-data", ("alt-data",), priority=46, max_runtime_min=10, weight_mb=140, stall_min=8,
            windows=(W("NIGHT", 20),), interval_min=720, sla=Sla("hours", 50), resumable=True, catchup=True, max_attempts=3,
            what="Official alternate data (task #826, FinLit AI A9): GST collections from the GST Network's monthly release, vehicle registrations "
                 "from FADA's monthly retail data (compiled from VAHAN), mutual fund flows from FinLit's copy of AMFI's monthly report, power generation, "
                 "installed capacity and peak demand from the Central Electricity Authority's monthly reports (task #894; npp.gov.in, cea.nic.in); each release "
                 "checked by its own sums and stored by month with its link (alt_point, a revised value supersedes the old); UPI recorded as refused "
                 "(NPCI's robots.txt; PIB, DFS and RBI refused or did not answer); robots.txt asked first, at most 3 files a family a run, a release read once (finlit/altdata/)"),
        # task #884 (FinLit AI A8 gap): official trade-policy notices. Light and short: robots.txt and three DGFT list pages a few seconds apart;
        # CBIC is recorded as not covered without a request (23 Dec 2026). Measured live (23 Dec 2026, one full first night, 514 notices): 19.1 s,
        # 157 MB peak for the whole worker process, the same floor as any worker job (alt-data's CEA run: 157 MB; the import alone: 65 MB).
        Job("trade-policy", ("trade-policy",), priority=46, max_runtime_min=5, weight_mb=TRADE_POLICY_WEIGHT_MB, stall_min=4,
            windows=(W("NIGHT", 20),), sla=Sla("hours", 50), catchup=True, max_attempts=3,
            what="Trade policy and tariffs (task #884, FinLit AI A8): DGFT's notifications, public notices and trade notices, read from their "
                 "list pages once a night (robots.txt asked first, one request at a time 4 s apart, FinLit's own agent); each new notice kept once "
                 "with its number, date, title as published, official link and the HS chapters its title names, mapped to Learn industries "
                 "(trade_notice, never changed in place; a corrigendum is its own row); a refused or failed list is recorded and the run is partial, "
                 "never failed; CBIC's customs notifications recorded as refused (its certificate chain does not verify) (finlit/tradepolicy/)"),
        # task #820 (FinLit AI A10): insider and SAST trades from the filings already in the feed. Light like filing-text (one small PDF at a time;
        # 165 MB peak measured for the whole worker process reading 40 real filings in 15.5 s, Dabur's 35-page batch the largest), its own lane, resumable.
        Job("insider-trades", ("insider-trades", "--max-minutes", "10", "--limit", "150"), priority=45, max_runtime_min=15, weight_mb=290, stall_min=12,
            windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=360, sla=Sla("hours", 36), resumable=True, catchup=True, max_attempts=5,
            what="Insider and SAST trades (task #820, FinLit AI A10): the insider-trading (SEBI Form C) and substantial-acquisition (Regulation 29) "
                 "filings already in the feed, newest first, each PDF fetched once from the exchange's archive (one request at a time with a pause, "
                 "robots.txt obeyed) and read by rules; a row is kept only when the form's own sum agrees (held before +/- traded = held after); "
                 "150 a run, none started after 10 min; a file that fails is tried again after 3, 9 and 27 days (finlit/insider/)"),
        Job("feed-sort", ("feed-sort", "--max-minutes", "20"), priority=45, max_runtime_min=30, weight_mb=170, stall_min=20,
            windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=180, sla=Sla("hours", 30), resumable=True, catchup=True,
            what="News & filings sorting (task #309): when the feed's sorting rules change (feed.SORT_RULES), re-sorts every stored filing once into result / "
                 "document / news and its FinLit topic, 5,000 rows at a time by id, continuing where the last run stopped; when the rules are current it does nothing"),
        Job("company-brief", ("refresh-company-brief",), cls="bulk", priority=46, max_runtime_min=60, weight_mb=430, stall_min=40, windows=(W("NIGHT", 20), W("MORNING", 14)),
            sla=Sla("hours", 72), resumable=True, catchup=False, max_attempts=3,
            what="company brief (the About section): reads the annual report and the latest filings of followed and largest companies, asks the language model to write what the company does, "
                 "the group, the businesses and the money mix with a citation for every line, checks each citation against its PDF page and stores a DRAFT for a person to review (only companies "
                 "with new filings; bounded per night; no key = recorded as not configured, nothing written; docs/COMPANY-BRIEF.md)"),
        Job("ownership-insights", ("refresh-ownership", "--max-minutes", "20", "--limit", "120", "--concurrency", "3"), priority=47, max_runtime_min=30, weight_mb=150, stall_min=20,
            windows=(W("NIGHT", 20), W("MORNING", 14)), interval_min=180, sla=Sla("hours", 36), resumable=True, catchup=True, prerequisites=("ingest",), owns=("ownership",),
            what="ownership insights of every company: a row from the stored shareholding, then the premium filing details (shareholders, pledge, share count, lock-in, named holders) for companies that lack them, 3 at a time, 120 a run (docs/OWNERSHIP.md)"),
        Job("leadership", ("refresh-leadership", "--if-stale", "--backfill-from", "2022-10-01"), cls="bulk", priority=45, max_runtime_min=60, weight_mb=250,
            windows=(W("NIGHT", 144),), day_rule=_saturday, sla=Sla("hours", 192), boot=True, owns=("leadership",),
            what="weekly Leader / In line / Laggard labels (Saturday, after Friday's close)"),
        # task #408: the price each watchlist entry was added at ("Since added"). While an entry saved before the page stored it has a close to take (probe
        # "watchlist-prices"), fill it from the stored daily closes. Idempotent: once every entry has its price the probe says no and it does not run.
        Job("watchlist-prices", ("backfill-watchlist-prices",), priority=46, max_runtime_min=10, weight_mb=80, stall_min=8, probe="watchlist-prices", min_gap_min=60,
            sla=Sla("none"), catchup=False, owns=(), what="watchlist entries without an added price: the close of the day they were added, from the stored daily prices (task #408)"),
        # task #409: one time. While the weekly peer-label record is empty and stored weekly readings exist (probe "peer-labels"), build it from them with
        # the two-run rule, so every page reads one label from the day this ships, not from the next Saturday. Afterwards the probe says no: it never runs again.
        Job("peer-labels", ("rebuild-peer-labels",), cls="bulk", priority=44, max_runtime_min=20, weight_mb=250, probe="peer-labels", min_gap_min=30,
            sla=Sla("none"), catchup=False, owns=(), what="one time: the weekly peer-label record from the stored weekly readings (task #409)"),
        Job("portfolios", ("refresh-portfolios",), cls="bulk", priority=50, max_runtime_min=120, weight_mb=310, group="funds", windows=night_morning,
            sla=Sla("hours", 26), resumable=True, gate=FUNDS_GATE, boot=True, what="fund holdings, sector split and exit loads (resumable)"),
        Job("score-mf", ("score-mf",), cls="bulk", priority=55, max_runtime_min=60, weight_mb=250, group="funds", windows=night_morning,
            sla=Sla("hours", 26), prerequisites=("mf", "facts", "portfolios"), nightly_inputs=True, gate=FUNDS_GATE, boot=True, owns=("fund_scores",),
            what="Mutual Fund Score (each night after that night's NAVs, fund facts and portfolios)"),
        Job("mf-screen", ("refresh-mf-screen",), cls="bulk", priority=57, max_runtime_min=30, weight_mb=300, group="funds", windows=night_morning,
            sla=Sla("hours", 30), prerequisites=("facts", "industry", "portfolios"), gate=FUNDS_GATE, boot=True,
            what="Mutual Fund Screener figures: risk from month-end NAVs, ranks in category, exit load, portfolio and category-flow summaries, theme tags (database only; docs/MF-FILTERS.md)"),
        Job("mf-flags", ("refresh-mf-flags",), cls="bulk", priority=58, max_runtime_min=30, weight_mb=400, group="funds", windows=night_morning,
            sla=Sla("hours", 30), prerequisites=("mf", "facts", "portfolios"), nightly_inputs=True, gate=FUNDS_GATE, boot=True,
            what="Mutual fund red flags (task #655): each fund's Amber / Red / Watch flags from the stored NAVs, AUM, portfolios and costs, and the 5-year back-test (database only; docs/MF-RED-FLAGS.md)"),
        # weight_mb 170 (was 300): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 152 MB over 7 runs; declared 300, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("fund-checks", ("check-funds",), cls="bulk", priority=59, max_runtime_min=20, weight_mb=170, group="funds", windows=night_morning,
            sla=Sla("hours", 30), prerequisites=("mf", "facts", "portfolios"), nightly_inputs=True, gate=FUNDS_GATE, boot=True,
            what="Mutual fund and ETF figures checked against their public sources (task #656 F): NAV against AMFI's file, AUM month and value, expense ratio, returns worked out again, ETF price date, premium and index; the admin report (docs/FUND-CHECKS.md)"),
        Job("mf-swot", ("write-mf-swot", "--max-minutes", "20", "--limit", "400"), cls="light", priority=62, max_runtime_min=30, weight_mb=200, group="funds",
            windows=night_morning, stall_min=15, sla=Sla("hours", 30), prerequisites=("mf", "facts", "portfolios"), nightly_inputs=True, resumable=True,
            gate=FUNDS_GATE, max_attempts=5,
            what="Mutual fund pages' AI summary (SWOT) (task #751 A1; finlit/mf_ai_swot.py): each fund written once with the cheapest fast model from the "
                 "figures its page shows (no score: it is Gold), every line checked (no advice or prediction word, no figure that is not in the input), "
                 "and written again only when its data refreshes; largest funds first, within a daily cap (MF_SWOT_PER_DAY, MF_SWOT_USD_PER_DAY); "
                 "with outside AI off, or no Anthropic key, FinLit's own rules write the card from the same figures at no cost (its footer says so); resumable"),
        Job("backfill-mf", ("backfill-mf",), cls="bulk", priority=60, max_runtime_min=120, weight_mb=200, group="funds", windows=night_morning,
            sla=Sla("hours", 192), resumable=True, gate=FUNDS_GATE, boot=True, what="the full NAV history since April 2006, one fund house at a time (resumable; task #162)"),
        Job("backfill-dii", ("backfill-dii",), cls="bulk", priority=66, max_runtime_min=20, weight_mb=100, windows=(W("NIGHT", 144),), day_rule=_saturday,
            sla=Sla("hours", 24 * 14), resumable=True, catchup=False, what="earlier days of DII flows from NSDL's own date form, weekly until the floor of NSDL's history is found (insert-only)"),
        Job("mf-returns", ("fill-mf-returns", "--limit", "400", "--max-minutes", "10"), priority=27, max_runtime_min=14, weight_mb=120, stall_min=10, interval_min=30,
            windows=night_morning, sla=Sla("hours", 30), gate=FUNDS_GATE, prerequisites=("mf",), resumable=True,
            what="1, 3 and 5 year returns of every fund that has none, from the mirror of AMFI's data (held funds first; also run at once when a fund is added)"),
        # weight_mb 170 (was 250): measured weight (for #881, 21 Dec 2026): the gate's own p95 peak over its recent runs plus 10%; a heavier run raises it again by itself (p95 147 MB over 11 runs; declared 250, it ran alone above the 426 MB idle max or held the memory others needed)
        Job("backfill-history", ("backfill-history",), cls="bulk", priority=65, max_runtime_min=120, weight_mb=170, windows=night_morning,
            sla=Sla("hours", 192), resumable=True, boot=True, what="weekly closes back to 2004 for the leadership backtest (resumable)"),
        Job("backtest-leadership", ("backtest-leadership",), cls="bulk", priority=70, max_runtime_min=60, weight_mb=250, windows=(W("NIGHT", 24 * 80),),
            day_rule=_first_sunday_of_quarter, sla=Sla("hours", 24 * 100), catchup=False, what="quarterly: has leadership held in each peer group?"),
        Job("rebuild-metrics", ("rebuild-metrics", "--only-missing"), cls="bulk", priority=71, max_runtime_min=45, weight_mb=250, windows=(W("NIGHT", 144),),
            sla=Sla("hours", 400), boot=True, what="screener filters for companies loaded before they existed (database only)"),
        Job("short-history", ("refresh-short-history", "--max-minutes", "45"), cls="bulk", priority=72, max_runtime_min=60, weight_mb=250, windows=(W("NIGHT", 144),),
            sla=Sla("hours", 400), resumable=True, boot=True, what="reload stored reports with four years or fewer of statements"),
        # ---------------------------------------------------------------- light jobs of the nightly chain and the evening data
        Job("universe", ("refresh-universe",), priority=12, max_runtime_min=15, weight_mb=150, windows=(W("NIGHT", 144),), day_rule=_sunday,
            sla=Sla("hours", 192), what="the company list (Sundays)"),
        Job("indices", ("refresh-indices",), priority=60, max_runtime_min=15, weight_mb=170, windows=night_morning, sla=Sla("hours", 30), owns=("indices",),
            what="NIFTY index membership"),
        Job("coverage", ("audit-coverage", "--sample", "60", "--max-minutes", "13", "--record"), cls="audit", priority=62, max_runtime_min=22, weight_mb=160, ok_exit=(0, 1), windows=night_morning,
            sla=Sla("hours", 30), what="compares what the provider sends with what the reports show (exit 1 = mismatches found, recorded)"),
        # FinEdge capture (29 Nov 2026, before the FinEdge subscription ends): a raw copy of every FinEdge answer (finlit/finedge_capture.py). The audit
        # lane's last place (priority 90): coverage and integrity, with their 30-hour promise, always go first. About 25 minutes of every 30 while
        # requests are waiting; quiet (the probe says no) once every request is ok, empty or failed, until the weekly plan refresh and 1% re-check.
        # Owner, 29 Nov 2026: a run starting 00:00-07:00 IST works 50 minutes instead of 25 (the limit is 55, so the run in hand and its summary fit). The
        # audit lane runs one job at a time without pre-emption: coverage or integrity, if due meanwhile, waits at most one such run, far inside
        # their 30-hour promise. stall_min stays 25: the worker's heartbeat (every 20 s) keeps a long run alive.
        # for #899 (the owner, 21 Dec 2026: FinEdge's access has an end, FINEDGE_ENDS; every capture run missed is data lost for good): on the 2 GB host it
        # was stopped for every run-alone job (paused for stress at 05:25 and commodity-history at 02:14 on 21 Dec) and has not completed since 18 Dec
        # with 156,540 requests left. Until FINEDGE_ENDS it counts as overdue whenever due (Job.due_by), as does its export.
        Job("finedge-capture", ("capture-finedge", "--max-minutes", "25", "--night-max-minutes", "50"), cls="audit", priority=90, max_runtime_min=55,
            weight_mb=120, stall_min=25,
            resumable=True, probe="finedge-capture", min_gap_min=5, sla=Sla("none"), due_by=FINEDGE_ENDS, first_off_market=True, progress_key="finedge:capture:last_request", behind_probe="finedge-capture-behind",
            what="the raw copy of every FinEdge answer, every company and market-wide endpoint, both bases, the longest history FinEdge gives (finedge_capture.py)"),
        # 30 Nov 2026 (owner, for the platform's loader): each tier is exported as soon as it has nothing left to capture, with its own manifest, so the
        # export goes before the capture in the audit lane (88): a tier export is rare (once, then at most daily when it holds newer answers) and short.
        # 23 Dec 2026 (for #899, the coordinator: "every job completes every day"): the export had not run for 62 hours. At night the capture
        # (first_off_market) took every boundary of the audit lane, the starved-past-the-bound rule leaves a due_by job out, and by day the
        # run-alone turns held it. With the capture-first hours too, its own order applies inside the night group (starved, then priority 88
        # before the capture's 90): it takes the lane at the capture's next boundary, and the capture continues after it. Nothing is stopped.
        Job("finedge-export", ("export-finedge-capture", "--if-due", "--max-minutes", "40"), cls="audit", priority=88, max_runtime_min=55, weight_mb=170,
            stall_min=25, resumable=True, probe="finedge-export", min_gap_min=30, sla=Sla("none"), due_by=FINEDGE_ENDS, first_off_market=True,
            what="writes each FinEdge capture tier to the exports volume (gzipped NDJSON parts and the tier's own manifest) as soon as the tier has nothing left to capture; continues where it stopped"),
        # Part 13 (30 Nov 2026): the nightly shadow comparison for the FinEdge -> FinLit Data platform switch. Quiet unless the platform key is set
        # and a dataset is in shadow mode (Console > Data source); then once a night, 00:00-07:00 IST, ahead of the capture (it asks the platform
        # only, never FinEdge). Resumable: a night it does not finish in one run continues in the next.
        # task #898 (20 Dec 2026, the 2 GB server): declared 120 MB, measured over its last 20 runs (the gate's whole window) at a peak of 86 MB, so
        # p95 + 10% is about 95 MB, under the 105 MB the jobs container has had free with no job running. Declared at 95 it runs in the gap instead of
        # waiting for a run-alone turn; the gate still takes the larger of this and the measured p95 + 10%, so a heavier run raises it by itself.
        # for #899 (21 Dec 2026): four clean nights in a row are needed before FinEdge ends (FINEDGE_ENDS); like the capture, it counts as overdue whenever
        # due until then (Job.due_by), so it is not stopped for a run-alone job at night
        Job("data-shadow", ("shadow-compare", "--max-minutes", "45"), cls="audit", priority=89, max_runtime_min=55, weight_mb=95, stall_min=25,
            resumable=True, probe="data-shadow", min_gap_min=10, sla=Sla("none"), due_by=FINEDGE_ENDS,
            what="compares the FinLit Data platform with FinEdge's stored answers for the datasets in shadow mode (Console > Data source)"),
        # Part 13R (1 Dec 2026): the company report PDFs an administrator asked for (Console > Data source > Download PDFs): FinEdge's report, the
        # FinLit Data platform's and the comparison, one company at a time (about 25 FinEdge calls and 25 platform calls a basis). Quiet unless a
        # company is queued; resumable (a company stays queued until its PDFs are written). A visitor's report goes first on FinEdge's limit.
        Job("report-pdfs", ("report-pdfs", "--max-minutes", "20"), cls="light", priority=60, max_runtime_min=30, weight_mb=250, stall_min=15,
            resumable=True, probe="report-pdfs", min_gap_min=1, catchup=False, sla=Sla("none"),
            what="the company report PDFs an administrator asked for in Console > Data source: FinEdge, the FinLit Data platform and the comparison (report_job.py)"),
        # Launch pipeline L9 (task #675): three read-only data checks, once a night after the integrity audit's lane opens (finlit/datachecks.py).
        Job("data-checks", ("audit-data-checks", "--max-minutes", "6"), cls="audit", priority=64, max_runtime_min=12, weight_mb=80, windows=(W("NIGHT", 20),),
            sla=Sla("hours", 30), what="L9 data checks: 20 companies against a second source, splits and bonuses end to end, last-updated dates, every company's market value against the share count held (Console > Data health)"),
        Job("integrity", ("audit-integrity",), cls="audit", priority=63, max_runtime_min=25, weight_mb=190, ok_exit=(0, 1), windows=night_morning, sla=Sla("hours", 30),
            what="nightly data integrity sample"),
        Job("logos", ("refresh-logos",), priority=80, max_runtime_min=30, weight_mb=170, windows=(W("NIGHT", 20),), sla=Sla("hours", 60), what="company and fund-house logos"),
        Job("macro", ("refresh-macro",), priority=20, max_runtime_min=20, weight_mb=180, windows=(W("AFTER_CLOSE", 18, (19, 10)), W("MORNING", 14)),
            sla=Sla("hours", 30), owns=("macro",), what="India macro data (MoSPI, RBI)"),
        Job("global-cues", ("refresh-global-cues", "--max-minutes", "2"), priority=21, max_runtime_min=5, weight_mb=180, windows=(W("MORNING", 6), W("AFTER_CLOSE", 6)),
            sla=Sla("hours", 30), what="Trading Lab Global cues: US 10-year and 2-year yields (Federal Reserve Board H.15; the US Treasury's file when the Board does not give them), Fed funds (New York Fed), dollar index and EUR/JPY/CNY (Federal Reserve Board H.10), WTI/Brent crude (EIA); FRED only as the last fallback (docs/TRADING-LAB.md)"),
        # Global Desk Part 1 (docs/WORLD.md): the world data store that the public world tracker reads (Dashboard, Markets today), every hour as the
        # tracker read its feeds before (an hour's cache); it asks only for the official series global-cues did not fetch in the last 3 hours, so
        # the two jobs never download the same file twice in a morning, and each market series at most once an hour.
        Job("world-markets", ("refresh-world-markets", "--max-minutes", "2"), priority=21, max_runtime_min=5, weight_mb=100, interval_min=60,
            sla=Sla("hours", 3), catchup=False, owns=("world_rates", "world_crude", "world_indices"),
            what="Global Desk world data store (world_quotes_daily): S&P 500, Nasdaq, Dow and Nikkei 225 (FRED), FTSE 100, DAX, CAC 40, Hang Seng, "
                 "Shanghai and gold (Twelve Data, else EODHD; the FTSE 100 through a tracker fund), US yields (Federal Reserve Board H.15, the US "
                 "Treasury second), dollar index and euro, yen, yuan (H.10), Fed funds (New York Fed), WTI and Brent (EIA), FRED as their fallback, "
                 "and the FBIL rupee, each day under its register source; read by /api/global-markets (world/markets.py)"),
        # Global Desk Part 26 (docs/WORLD.md): FinLit-computed gauges. Hourly, as the overnight India signal and the ADR premium follow New York's
        # session; the slower inputs (rates abroad, PortWatch, Drewry twice a day; the Pink Sheet once a day, the monthly basket) are asked only when due.
        Job("world-gauges", ("refresh-world-gauges", "--max-minutes", "3"), priority=25, max_runtime_min=8, weight_mb=150, interval_min=60,
            sla=Sla("hours", 3), catchup=False,
            what="Global Desk computed gauges (world_gauges): the overnight India signal and the Indian ADR premium (India funds and ADRs from Yahoo "
                 "Finance, the rupee, NSE closes), the dollar gauge (Fed funds less the ECB, Bank of England and Bank of Japan rates, beside the broad "
                 "dollar index), the India import basket (World Bank Pink Sheet, monthly), shipping-lane stress (IMF PortWatch, Drewry) and the Nifty "
                 "50's realised volatility, each with its inputs (world/gauges.py)"),
        # Global Desk Part 7 (docs/WORLD.md): the world markets screen. Every 5 minutes, as GIFT Nifty and crypto trade almost round the clock; Yahoo
        # Finance only every 10 minutes (4 calls), the slow sources (Cboe, CCIL every 6 hours; the World Bank weekly) only when due.
        Job("world-screen", ("refresh-world-screen", "--max-minutes", "2"), priority=26, max_runtime_min=5, weight_mb=170, interval_min=5,
            sla=Sla("hours", 1), catchup=False,
            what="Global Desk world markets screen (world_quotes_live, world_quotes_daily): world indices, US index futures, US and India funds, "
                 "Indian ADRs, currencies, commodity futures and the US VIX (Yahoo Finance, delayed 15 min), GIFT Nifty (NSE IX market watch, its "
                 "daily settlement), bitcoin and ether (Coinbase), the VIX close (Cboe), India's 10-year yield (CCIL) and India beside sixteen "
                 "emerging economies (World Bank); read by /api/world/markets (world/screen.py)"),
        # Global Desk Part 22 (docs/WORLD.md): each fallback group served from its first healthy source; a failing source is recorded on the source
        # (Console > World sources) and the next one serves, so a source failing never fails the run.
        Job("world-sources", ("refresh-world-sources", "--max-minutes", "3"), priority=24, max_runtime_min=8, weight_mb=150, interval_min=15,
            sla=Sla("hours", 2), catchup=False,
            what="Global Desk sources: each fallback group outside the official wire (US 2-year and 10-year yields from the Federal Reserve "
                 "Board's H.15, the US Treasury's file second) served from its first healthy source, every source's health recorded (world/resolver.py)"),
        # Global Desk Part 3 (docs/WORLD.md, task #578): the official wire. Every official source in use is read on its own pace into news_items
        # (each new item linked to the entity dictionary); a source failing is recorded on the source and the run is "partial", never failed.
        Job("world-wire", ("refresh-world-wire", "--max-minutes", "3"), priority=23, max_runtime_min=8, weight_mb=150, interval_min=5,
            sla=Sla("hours", 1), catchup=False, owns=("world_wire",),
            what="Global Desk official wire: the RBI, SEBI, PIB, NSE and BSE, the Fed, US trade and sanctions (Federal Register, USTR, OFAC), "
                 "SEC 8-Ks, EIA, the ECB and European Commission, the Bank of England and GOV.UK, the Bank of Japan, the WTO and PR Newswire, each "
                 "at its own pace, into news_items with their names linked (world/wire.py)"),
        # Global Desk Part 4 (docs/WORLD.md, task #587): the media lane beside the wire (publisher feeds, Google News searches, Currents) and the
        # story clusterer. A source failing is recorded on the source and the run is "partial"; the model missing only skips the third step.
        Job("world-news", ("refresh-world-news", "--max-minutes", "3"), priority=24, max_runtime_min=8, weight_mb=160, interval_min=10,
            sla=Sla("hours", 1), catchup=False, owns=("world_news",),
            what="Global Desk media lane (Part 4): ten publisher feeds (The Economic Times, Mint, The Hindu, BusinessLine, NDTV Profit, the BBC, "
                 "the FT, Bloomberg, SCMP, Al Jazeera), 16 Google News searches (India and US editions) and Currents, each at its own pace, into "
                 "news_items as media items (headline, link, outlet, time), tip and brokerage-call headlines held back with their reason, names "
                 "linked (world/media.py)"),
        # weight_mb 450 (was 250): about 308 MB measured on the server on 11 Dec 2026 plus the headline model (about 130 MB) loaded once a run;
        # three out-of-memory kills that day. The gate also learns from each run's peak (resources.effective_weight)
        # weight_mb 330 (was 450), for #881 (21 Dec 2026): the gate's own measurement over its last 20 runs (memoryGate: 14 days, out-of-memory
        # kills counted as lower bounds) is a p95 peak of 297 MB, the whole process with the headline model loaded, so p95 + 10% is 330. Declared at
        # 450 it was heavier than the most the container had free with no job running (426 MB), so it ran alone every time it was due (every 10
        # minutes, a 1-hour promise) and quotes, world-news and the rest waited behind it. A heavier run raises the weight again by itself.
        Job("world-cluster", ("refresh-world-cluster", "--max-minutes", "4"), priority=26, max_runtime_min=9, weight_mb=330, interval_min=10,
            sla=Sla("hours", 1), catchup=False, owns=("world_stories",),
            what="Global Desk stories (Part 4): the wire's and the press's items of the last 72 hours grouped into one story per event "
                 "(near-duplicates, shared names, then a small headline-embedding model on the server), each story's outlets, first and last "
                 "seen and official anchor, and FinLit's own one-line summary through the AI router for at most 6 stories a run (world/cluster.py)"),
        # Global Desk Part 10 (docs/WORLD.md D74): the story impact tags. Rules only, no outside request, so light; it follows the clusterer's pace.
        Job("world-tag", ("refresh-world-tag", "--max-minutes", "2"), priority=26, max_runtime_min=5, weight_mb=170, interval_min=10,
            sla=Sla("hours", 1), catchup=False, owns=("world_tags",),
            what="Global Desk story impact tags (Part 10): the world drivers each new or changed story of the last 7 days is about, by FinLit's rules "
                 "(headline words with their context, the names linked in its reports, GDELT's article themes, the publisher's own topic), each "
                 "with what matched, into story_drivers for the card \"How this reaches India\" (world/impact.py)"),
        # Global Desk Part 15 (docs/WORLD.md D97-D104, task #643): the impact engine v2. Rules first; the AI router only for the headlines the rules
        # cannot type and for the gated cards, under the engine's own day caps and kill switch. Light: a few small calls a run, the dictionary shared
        # with the matcher's cache; it follows the tagger (a story is read once Part 10 has tagged its version).
        Job("world-classify", ("refresh-world-classify", "--max-minutes", "4"), priority=26, max_runtime_min=8, weight_mb=210, interval_min=30,
            sla=Sla("hours", 2), catchup=False, owns=("world_events",),
            what="Global Desk impact engine v2 (Part 15): each new or changed story of the last 72 hours typed by event (FinLit's rules first, the "
                 "AI router's batched classification for the rest), its names linked only among Part 2's candidates, the factor move in standard "
                 "deviations, novelty and India relevance into story_events; the importance gate; for gated stories an evidenced card (rules, "
                 "statistics, disclosed company facts, every statement cited and checked) into impact_cards, top-tier ones for review in Console "
                 "(world/classify.py, world/impact_v2.py)"),
        # Global Desk Part 5 (docs/WORLD.md): GDELT coverage and tone. GDELT writes a file every 15 minutes, so the job reads at that pace; a file
        # GDELT names before it is up (the translingual one is about an hour behind) is asked again next run, and a missed hour is caught up in
        # about two runs. Light: files are streamed, never held whole.
        Job("world-gdelt", ("refresh-world-gdelt", "--max-minutes", "5"), priority=25, max_runtime_min=10, weight_mb=200, interval_min=15,
            sla=Sla("hours", 2), catchup=False,
            what="Global Desk coverage and tone (Part 5): GDELT's 15-minute Global Knowledge Graph files, English and translingual, streamed; each "
                 "article linked to the entities and drivers; articles, outlets and tone per entity, driver and IST day (world_coverage_daily); the "
                 "DOC API's 90-day context for two drivers a run; the day's India-story organisation names for the world-entities job; the media "
                 "lane's GDELT articles from the same pass (Part 4, world/media.py) (world/coverage.py)"),
        # Global Desk Part 8 (docs/WORLD.md D52): the economic calendar. A full read twice a day (MORNING and AFTER_CLOSE: Nasdaq's 15 days, the
        # official meeting pages once a week, the nowcast file once a day); between them the probe wakes it only while a scheduled release is in its
        # 35-minute window without its figure, at most every 5 minutes, one small request per day in a window: light on the 2 GB server.
        Job("world-calendar", ("refresh-world-calendar", "--max-minutes", "3"), priority=25, max_runtime_min=6, weight_mb=180,
            windows=(W("MORNING", 6), W("AFTER_CLOSE", 6)), probe="world-calendar", min_gap_min=5, sla=Sla("hours", 30), owns=("world_calendar",),
            what="Global Desk economic calendar (Part 8): Nasdaq's economic calendar (yesterday and the next 14 days, actual, consensus and prior), the "
                 "Fed, ECB and Bank of Japan meeting dates from their own pages, and the Cleveland Fed's inflation nowcast, into econ_events; "
                 "release-day reads for the figures as they come (world/calendar.py)"),
        # Global Desk Part 11 (docs/WORLD.md D89-D92, task #641): the India pre-open brief and the evening wrap. Light: FinLit's own tables only and at
        # most one AI call per provider. Two editions a day, every day (weekends and holidays too, marked as such): from 07:50 IST, after the sector
        # job's last start (07:30) and before NSE's 09:00 pre-open, and from 20:30 IST, after the flows job's evening run. The probe owes a morning
        # edition until 15:30 (a busy or restarted server) and an evening one until midnight; an edition already stored is kept.
        # weight_mb 170: the whole worker process peaked at 161 MB (7.1 s, most of it imports; the brief itself 0.34 s) on a local copy (LIMIT_POLICY).
        Job("world-brief", ("refresh-world-brief", "--max-minutes", "3"), priority=24, max_runtime_min=8, weight_mb=220,
            windows=(W("MORNING", 6, not_before=(7, 50)), W("AFTER_CLOSE", 6, not_before=(20, 30))), probe="world-brief", min_gap_min=10,
            sla=Sla("hours", 14), catchup=False, owns=("world_brief",),
            what="Global Desk India pre-open brief and evening wrap (Part 11): GIFT Nifty or the overnight India signal, the US close and India's funds "
                 "and ADRs in New York, Asia, Brent, the FBIL rupee and the US 10-year, the prior session's FPI and DII flows, the night's top stories "
                 "with how each reaches India and the day's calendar (evening: the Nifty 50 close, breadth and sector medians from FinLit's own "
                 "stores, what the world did and the next day's calendar), each figure with its source and as-of, into world_briefs; an optional "
                 "AI-assisted summary through the router's brief task, checked, the template its floor (world/brief.py)"),
        # Global Desk Part 19 (docs/WORLD.md D117-D120, task #648): alerts on new market-moving stories that reach a member's saved feeds, holdings
        # and watchlists, and the daily (from 21:00 IST, after the evening wrap) and Sunday weekly exposure digests. Rules only; it follows the tagger's
        # 10-minute pace. While world_desk or world_alerts is off it still runs and records "held: ... off", and sends or stores nothing else.
        Job("world-alerts", ("refresh-world-alerts", "--max-minutes", "3"), priority=28, max_runtime_min=6, weight_mb=170, interval_min=10,
            sla=Sla("hours", 1), catchup=False,
            what="Global Desk alerts and exposure digests (Part 19): each new story the market gate keeps that reaches a member's saved feed, holding or "
                 "watchlist stock (Part 18's links, Part 13's figures, Part 9's channel rules), one alert a story a member, quiet hours and a daily "
                 "number, every text through the alert wording check; the daily and weekly digests by holding and by driver; opt-in e-mail through "
                 "the designed mail (world/alerts_job.py). Held while world_desk or world_alerts is off"),
        Job("world-entities", ("refresh-world-entities", "--max-minutes", "12"), priority=27, max_runtime_min=18, weight_mb=250, windows=(W("NIGHT", 20),),
            sla=Sla("hours", 30),
            what="Global Desk entity dictionary (Part 2): NSE's company rename files, the entities and aliases rebuilt from FinLit's tables and the curated "
                 "file, Wikidata's names in 16 languages, GDELT's organisation names into the unresolved log (world/entities_job.py)"),
        # Global Desk Part 23 (docs/WORLD.md): the AI router's daily canary. 14:10 IST is early in every provider's day (Gemini turns over at 13:30 IST
        # in winter, 12:30 in summer; Workers AI at 05:30) and after the morning brief, so the one call a provider costs never touches the brief's reserve.
        Job("ai-canary", ("run-ai-canary", "--max-minutes", "4"), priority=62, max_runtime_min=8, weight_mb=170, daily_at=(14, 10),
            sla=Sla("hours", 30),
            what="AI router canary: a fixed set of five headlines through each enabled provider (one batched call each), scored; a provider whose "
                 "score drops is demoted to the end of every order (ai/canary.py). With no key set it records \"no provider configured\""),
        # Global Desk Part 12 (docs/WORLD.md D77, task #637): the gold set scored nightly with the dictionary and rules the server holds, so a change
        # in the names, the aliases or the driver taxonomy that loses tags shows in Console > World health and the admin bell the same evening.
        # Rules only, no outside request; 21:40 IST is before the NIGHT window and outside the sector job's morning hours.
        Job("world-gold", ("refresh-world-gold", "--max-minutes", "2"), priority=62, max_runtime_min=5, weight_mb=190, daily_at=(21, 40),
            sla=Sla("hours", 30),
            what="Global Desk gold set (Part 12): the 300 labelled stories of finlit/world/gold_set.txt run through the entity dictionary and the "
                 "impact rules the server holds now; precision and recall for driver tags, entity links and India relevance stored in world_gold_runs "
                 "with the versions (world/gold.py). A score under a floor is an admin alert, never a failed run. Then the desk's housekeeping (Part 16, "
                 "world/retention.py): audit rows kept 400 days, run logs 90 days, rows a published card or story still needs never deleted"),
        # Global Desk Part 24 (docs/WORLD.md): heavy batch work offloaded to free runners. This job only decides and asks: in the NIGHT window it
        # sends each offloaded task to its runner (GitHub's workflow_dispatch), expires runs that miss their deadline and, when the runner had its
        # chance and did not deliver (or no key is set), computes the task's reduced version here (world betas: the 100 largest companies, seconds).
        # The offloaded tasks themselves show in /api/jobs/status beside this one (class "offload", world/offload/ledger.py).
        Job("offload-dispatch", ("offload-dispatch", "--max-minutes", "3"), priority=26, max_runtime_min=8, weight_mb=170, interval_min=30,
            sla=Sla("hours", 2), catchup=False, deploy_hold_exempt=True, honours_pause=False,
            what="Global Desk offloaded compute: sends each offloaded task (world betas of Indian companies) to GitHub Actions in the NIGHT window, "
                 "expires runs past their deadline and, when the runner did not deliver, computes the reduced version on the server (world/offload/dispatch.py)"),
        # Task #814 (FinLit AI plan F6): our own writer. Light: no model here (the model runs on GitHub's free machines). In the NIGHT window it
        # reads tonight's packs (the most-asked questions' FinLit data, as the Free plan sees it; no outside AI host), then, like offload-dispatch,
        # sends own-writer to GitHub Actions, expires a run past its deadline and, when the runner did not deliver, stores the facts-only version.
        # Task #862 (FinLit AI plan A3-auto): the deep reports written by the pipeline. Light: no model here. Weekly, Saturday night: sends the
        # deep-writer task to the free machine (Kaggle's GPU or GitHub Actions), expires a run past its deadline; the results are checked on arrival.
        Job("deep-auto", ("deep-auto", "--max-minutes", "3"), cls="light", priority=28, max_runtime_min=8, weight_mb=150, interval_min=7 * 24 * 60,
            time_rule=SATURDAY_NIGHT, sla=Sla("hours", 8 * 24), catchup=False, max_attempts=3,
            what="FinLit Learn deep reports written by the pipeline (task #862, A3-auto): each Saturday night sends the week's docs (the "
                 "rewrites due before 90 days, the queue's next docs, a few shadow docs) to a free machine where our own open model writes the "
                 "prose around figures code fills from each fact file; every report is checked again and audited here when it comes back, and "
                 "published only while the switch deep_auto_publish is on (learn/autowrite, world/offload/deep_writer*.py)"),
        # weight_mb 120 (was 300): measured weight with margin (for #899, 22 Dec 2026, the coordinator): peak 85 MB x 1.4, one measured run; declared
        # 300 it waited for an empty container like company-docs; a heavier run raises it again by itself
        Job("own-writer", ("own-writer", "--max-minutes", "15"), cls="light", priority=27, max_runtime_min=25, weight_mb=120, interval_min=30,
            sla=Sla("hours", 30), catchup=False, max_attempts=3, stall_min=12,
            what="FinLit AI's own writer (task #814, plan F6): reads the night's data packs for the most-asked questions and the head-to-head set "
                 "(FinLit's own data as the Free plan sees it, no outside AI), sends them to GitHub Actions where a small open model writes short "
                 "answers, and keeps each answer only when every figure traces and it passes the advice, judgement and direction checks; nothing "
                 "is shown to members until the drill scores it at least equal to the outside model (ask/ownwriter.py, world/offload/writer.py)"),
        # Global Desk Part 14a (docs/WORLD.md D65-D68, task #590): factor statistics. Like offload-dispatch it only decides and asks, for one task,
        # factor-betas: on weekday nights it sends the task to GitHub Actions, expires a run past its deadline and, when the runner did not deliver,
        # computes the reduced version here (the 35 sectors and the 100 largest companies). Its promise is one snapshot after each trading day.
        # weight_mb 200: the reduced run's measured peak was 164 MB for the whole job process (7.2 s) on a production-sized store (LIMIT_POLICY).
        # Part 14b (docs/WORLD.md D85-D88, task #639) adds analog-stats (analogs and event studies) to the same job: both reduced runs in one
        # process peaked at 176 MB (9.5 s), so the weight stays 200.
        Job("impact-stats", ("impact-stats", "--max-minutes", "3"), priority=26, max_runtime_min=8, weight_mb=200, interval_min=30,
            time_rule=WEEKDAY_NIGHTS, sla=Sla("session", 16), catchup=False, deploy_hold_exempt=True, honours_pause=False,
            what="Global Desk factor statistics (Part 14a): sends the factor-betas task (how the 35 sectors and the 500 largest companies moved with "
                 "15 world series over 250 and 750 sessions, with Newey-West errors, R squared, sign stability, N and sample period) to GitHub Actions "
                 "on weekday nights, expires a run past its deadline and, when the runner did not deliver, computes the sectors and the 100 largest "
                 "companies on the server (world/offload/factors.py); and, after it, the analog-stats task (Part 14b: what the 35 sectors did against the Nifty 500 after past episodes of sharp moves in Brent, the US 10-year yield, the rupee and the broad dollar, and around US FDA alerts, tariff announcements and peers' guidance cuts), the same way, with the 35 sectors on the server (world/offload/analogs.py)"),
        # Global Desk Part 13b (docs/WORLD.md D81-D84, task #638): cited extraction. On weekday nights it reads stored annual reports (new ones
        # first, within a month of being stored, then the 500 largest companies by market value), chooses the pages by keyword and table cues,
        # asks the AI router's extract task for figures with exact quotes, and stores only the quote-checked ones as waiting rows for review.
        # A used-up free quota makes it wait for the next window (status "waiting"), never a failed run. weight_mb 150: pages and one answer.
        Job("exposure-extract", ("exposure-extract", "--max-minutes", "10"), priority=27, max_runtime_min=15, weight_mb=170, interval_min=30,
            time_rule=WEEKDAY_NIGHTS, sla=Sla("hours", 96), catchup=False, deploy_hold_exempt=True, honours_pause=False,
            what="Global Desk cited extraction (Part 13b): reads stored annual reports on weekday nights (each new one within a month, then the "
                 "500 largest companies), chooses pages by keyword and table cues for segment and geographic revenue, exports, imports, FX and "
                 "hedging, customer concentration, US FDA sites, foreign-currency borrowings and pricing, asks the AI router for figures with "
                 "exact quotes and keeps only quote-checked figures as waiting rows for review (world/exposure_extract.py)"),
        # FinLit AI plan D9 (task #821): the learning loop. Database only and rules only (the question bank's classifier and the Learn keyword
        # search), so it runs in the night window beside the other light jobs; at most 20 batches of 500 votes a night.
        Job("learning-loop", ("learning-loop",), priority=63, max_runtime_min=10, weight_mb=LEARNING_WEIGHT_MB, windows=(W("NIGHT", 20),),
            sla=Sla("hours", 30),
            what="The learning loop (FinLit AI D9): each new thumbs-down on a FinLit AI answer labelled by the question bank and matched to the Learn "
                 "document FinLit's search finds, counted by bank id (never the member's words); feeds the Answer check's set 'members' and the "
                 "next documents (finlit/ask/learning.py)"),
        # FinLit AI plan A12b (task #791, part of #790): unlisted companies and their reported figures. Weekday nights, once a night (interval 20 h),
        # light: the register, the per-industry files, the listed check, then each source family only when due on its own publication rhythm
        # (AMFI's quarter weekly, TRAI's monthly release every 3 days). Rules only, no outside AI model; free official sources; each request 15 s,
        # at least 2 s apart to a host, at most 10 to a host a run. weight_mb: the measured peak, LIMIT_POLICY.
        Job("unlisted", ("refresh-unlisted", "--max-minutes", "5"), priority=29, max_runtime_min=12, weight_mb=UNLISTED_WEIGHT_MB, interval_min=20 * 60,
            time_rule=WEEKDAY_NIGHTS, sla=Sla("hours", 96), catchup=False, deploy_hold_exempt=True,
            what="Unlisted companies (FinLit AI A12b): the editor's register and the checked per-industry files, the listed check against FinLit's "
                 "universe, then AMFI's fund-house average AUM, TRAI's operator-wise broadband tables, GI Council's insurer-wise premiums, FADA's maker-wise vehicle retail and the restated figures in SEBI's draft offer documents when each is due; every figure with its link, "
                 "period and exact quote, never estimated; a new or changed figure flags its documents (finlit/unlisted/job.py)"),
        Job("macro-outlook", ("refresh-macro-outlook",), priority=22, max_runtime_min=10, weight_mb=180, windows=(W("AFTER_CLOSE", 8, (19, 40)), W("MORNING", 8)),
            interval_min=360, probe="macro-outlook", min_gap_min=20, prerequisites=("macro", "flows"), sla=Sla("hours", 30), owns=("macro_outlook",),
            what="Macro & Sector Outlook: sector scores from the stored macro, flows and commodity series (database only; also when new data arrives)"),
        # flows-nse (the exchange's same-day FII/DII report on its own) was retired by the owner's written decision of 28 Nov 2026: NSE's Akamai refuses
        # AWS and Cloudflare, so it failed every run. The `flows` job below keeps asking NSE on every run (its `nse` step: the same-day figure whenever
        # NSE answers) and NSDL gives the official figures every day; a refused NSE step leaves `flows` "partial", which is a success. docs/JOBS.md.
        Job("flows", ("refresh-flows",), priority=21, max_runtime_min=20, weight_mb=100, windows=(W("AFTER_CLOSE", 1.5, (19, 10)), W("MORNING", 6)),
            sla=Sla("hours", 30), owns=("flows",), what="FII/DII flows: NSDL (official, every day), NSE's same-day report whenever NSE answers, NSE archive files",
            # task #564: one extra run as soon as this code reaches the jobs container, to keep NSDL's own figures beside NSE's (probe "flows" says yes
            # only until that run has succeeded); the windows above are unchanged
            probe="flows", min_gap_min=30),
        # Task #562 (6 Dec 2026): NSDL's fortnightly sector-wise FPI report, for FinLit AI's "which sector turned, and who bought". Its own small job so
        # the `flows` job's daily run is never longer or riskier: one list page and at most 8 report pages a run, newest first, two seconds apart,
        # none already read; after the evening flows run and again in the morning. A failure leaves every other job (flows included) untouched.
        Job("fpi-sectors", ("refresh-fpi-sectors", "--max-reports", "8", "--max-minutes", "4"), priority=84, max_runtime_min=8, weight_mb=180,
            windows=(W("AFTER_CLOSE", 20, (20, 30)), W("MORNING", 20)), sla=Sla("hours", 72),
            what="FPI flows by sector: NSDL's fortnightly sector-wise report, the fortnights not yet read (about 13 months kept), newest first, a few pages a run"),
        Job("history-probe", ("history-probe",), priority=85, max_runtime_min=15, weight_mb=180, windows=(W("NIGHT", 144),), sla=Sla("hours", 400),
            what="read-only count of yearly statements per source"),
        Job("dhan-check", ("dhan-check",), priority=85, max_runtime_min=5, weight_mb=100, windows=(W("NIGHT", 144), W("MORNING", 144)), time_rule=SESSION_DAYS, sla=Sla("hours", 400),
            gate=Gate("DHAN_CLIENT_ID", "Dhan is not set up (DHAN_CLIENT_ID empty)", kind="set"), what="proves the Dhan credentials work"),
        Job("canary", ("canary",), priority=7, max_runtime_min=10, weight_mb=220, honours_pause=False, windows=(W("MORNING", 10), W("AFTER_CLOSE", 10, (19, 0))),
            sla=Sla("hours", 30), owns=("canary",), what="re-fetches a few reference companies from the provider and compares them with what we hold"),
        # ---------------------------------------------------------------- funds (one at a time among themselves: group 'funds')
        Job("instruments", ("refresh-instruments",), priority=22, max_runtime_min=15, weight_mb=180, group="funds", windows=(W("MORNING", 20),), sla=Sla("hours", 30),
            gate=FUNDS_GATE, what="Dhan's public instrument file"),
        # task #656 (12 Dec 2026): the evening run needed 20 h since the last success and the morning one 6 h, so a run at 02:18 IST (on AMFI's file
        # before some fund houses had published, PPFAS Flexi Cap and ICICI Multi Asset still on 10 Dec) meant no morning retry (08:18 is past the
        # window) and no 21:10 run either (22:18): those schemes kept the day-old NAV for 20 hours. Now the evening run comes every day after AMFI
        # publishes, the night runs every 1.5 h, and a morning retry follows every night run, for the fund houses that publish late.
        Job("mf", ("refresh-mf",), priority=23, max_runtime_min=20, weight_mb=230, group="funds",
            windows=(W("AFTER_CLOSE", 3, (21, 10)), W("NIGHT", 1.5), W("MORNING", 2.5)), sla=Sla("hours", 26),
            gate=FUNDS_GATE, owns=("mf_nav",),
            what="mutual fund NAVs (AMFI publishes by 11 pm)"),
        # task #281: a NIGHT window too, so the facts (plan and option from AMFI's scheme master, AUM, TER) are in before the night's score run;
        # it ran only at 05:00 IST, an hour after score-mf, so a fixed fund (HSBC Small Cap, 20 Nov) waited a whole day for its score
        Job("facts", ("refresh-facts",), priority=24, max_runtime_min=20, weight_mb=200, group="funds",
            windows=(W("AFTER_CLOSE", 20, (21, 10)), W("NIGHT", 14), W("MORNING", 14)),
            sla=Sla("hours", 30), prerequisites=("mf",), gate=FUNDS_GATE, what="fund size, expense ratios, launch dates (AMFI)"),
        Job("industry", ("refresh-industry",), priority=25, max_runtime_min=20, weight_mb=180, group="funds", windows=(W("AFTER_CLOSE", 20, (19, 10)), W("MORNING", 14)),
            sla=Sla("hours", 30), gate=FUNDS_GATE, what="AMFI monthly category report"),
        Job("etf", ("refresh-etf", "--resume"), priority=26, max_runtime_min=30, weight_mb=180, group="funds", day_rule=_weekdays,
            windows=(W("AFTER_CLOSE", 20, (21, 10)), W("NIGHT", 1.5), W("MORNING", 14)), sla=Sla("hours", 80), prerequisites=("instruments",), gate=FUNDS_GATE,
            owns=("etf_prices",), what="ETF prices and metrics, weekdays (a second pass picks up what the first could not reach)"),
        # ---------------------------------------------------------------- always-on processes kept alive by deploy/scheduler.sh (shown, not scheduled)
        Job("drain-queue", ("drain-queue", "--loop"), cls="ondemand", external=True, honours_pause=False, what="builds stocks a visitor opened before they were loaded; its own always-on process, outside every gate"),
        Job("commodities", ("refresh-commodities", "--loop"), cls="ondemand", external=True, honours_pause=False,
            gate=Gate("COMMODITIES_WORKER", "COMMODITIES_WORKER=0", wants="1", default="1"), what="commodity prices into Redis (always-on loop)"),
    ]
    return jobs


def by_name(env: Optional[Mapping[str, str]] = None) -> Dict[str, Job]:
    return {j.name: j for j in build_jobs(env)}


RESERVE_MB = 100   # what a bulk job leaves for the website (JobsConfig.reserve_mb)


def unfit_reason(job: Job, capacity_mb: Optional[int]) -> Optional[str]:
    """A job that needs more memory than this server's app container can ever give it can never start here: the supervisor's memory gate would make it wait
    for ever, and the founder would be told every day that it is "overdue". It is reported as what it is instead (disabled, with the reason), never as late."""
    if not capacity_mb or job.cls == "ondemand":
        return None
    need = job.weight_mb + (RESERVE_MB if job.cls == "bulk" else 0)
    if need <= capacity_mb:
        return None
    return (f"needs about {job.weight_mb} MB of memory and this server's app container has {capacity_mb} MB, so it can never start here "
            f"(build its data on a PC and upload it, or give the container more memory: see the job's document)")


def disabled_reason(job: Job, env: Mapping[str, str]) -> Optional[str]:
    """Why the job is switched off: its own gate (an env setting), or the server being too small for it. Tests pass their own env dict (JOBS_CAPACITY_MB to try
    a size); the real process environment also reads the container's real limit."""
    if job.gate:
        off = job.gate.disabled_reason(env)
        if off:
            return off
    cap = env.get("JOBS_CAPACITY_MB")
    if cap is None and env is os.environ:
        from .resources import container_limit_mb
        return unfit_reason(job, container_limit_mb())
    return unfit_reason(job, int(cap)) if cap and str(cap).isdigit() else None
