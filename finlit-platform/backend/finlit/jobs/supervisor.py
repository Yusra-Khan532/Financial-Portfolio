"""The job supervisor: decides what is due, runs it within the machine's limits, watches it, retries it, and says so when something is wrong.

!!! THE FOUNDER'S RULE (registry.JOBS_RULE): background jobs NEVER stop; every scheduled job runs every day and completes every day. Nothing in this
!!! file may skip, drop or indefinitely postpone a due job: it may only order the queue (late jobs first) and wait for memory or a running prerequisite.
!!! One job stopping, failing, being held or switched off never stops another job: a prerequisite that is not running never blocks for ever.

Every step is a method that takes its inputs from injected objects (state store, process runner, resources, Redis signals, clock, pause source, notifier),
so the whole thing runs under a fake clock and a fake process runner in the tests. docs/JOBS.md explains the rules in plain words.
"""
from __future__ import annotations

import asyncio
import logging
import signal as sigmod
import time
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from typing import Any, Awaitable, Callable, Dict, List, Mapping, Optional, Tuple

from .deploy_gate import LONG_CLASSES, draining, hold_reason, read_hold, yields_to_move
from .due import (HELD_RETRY_MIN, YIELD_RETRY_MIN, Ctx, JobState, Verdict, close_owed_since, continues_after_hours, degraded_retry_min, effective_retry_at, evaluate,
                  retry_delay_min, sla_status, RETRY_STEPS_MIN, night_owed_since, NIGHT_OWED_TEXT)
from .causes import cause_of
from .reasons import PARTIAL_EXIT, explain, failed_steps
from .registry import Job, JobsConfig, disabled_reason
from .resources import WEIGHT_DAYS, WEIGHT_HEADROOM, WEIGHT_PERCENTILE, WEIGHT_RUNS, WEIGHTS_KEY, WEIGHTS_REFRESH_S, Weight, calibrate
from .schedule import fmt_ist, ist, market_open, shift_start

log = logging.getLogger("finlit.jobs")
TERM_GRACE_S = 20.0
SHUTDOWN_WAIT_S = 20.0
PROBE_EVERY_S = 300.0
FRESHNESS_EVERY_S = 600.0
FORCE_MAX_ATTEMPTS = 2
STARVED_ALERT_H = 24.0   # task #928: a due job waiting this long for its turn raises an admin alert (every job runs every day)
# A job that needs more memory than this container has had free with no job running (in the last IDLE_WINDOW_S) can never fit beside another job:
# it runs ALONE. The jobs started before it finish, nothing new starts beside it, and once nothing else runs it starts, even below its weight, after
# ALONE_SETTLE_S with nothing running (memory a moment ago in use by the report lane or the page cache gets the chance to come back first). Never
# skipped, never waiting for ever (11 Dec 2026).
ALONE_SETTLE_S = 600.0
# ... but a job with nothing running and the free memory already back near that most (within ALONE_NEAR_MB) starts at once: waiting cannot free
# more (until 18 Dec 2026 only a job bigger than the whole container did).
# Measured on the server on 11 Dec 2026: prism (p95 692 MB) and presets (717 MB) can never have their weight plus the bulk reserve free in the 800 MB
# container, so they always run alone; without this every one of their runs began with ten idle minutes.
ALONE_NEAR_MB = 50
# ... and a job with nothing of ours running for ALONE_STEADY_S, while the free memory read in that time stayed within ALONE_STEADY_MB, starts then
# (task #881, 20 Dec 2026): nothing of ours is still giving memory back, so the rest of the ten minutes cannot free more. On the 2 GB server the
# gate's free memory (the server's MemAvailable less HOST_RESERVE_MB) swings between about 0 and 200 MB with the website's own use, so the
# ALONE_NEAR_MB rule almost never held and every run-alone job began with ten idle minutes: 58 jobs waiting, 19 late, 17 overdue and 18 never run
# at 14:46 UTC that day, with nothing running. With a 60 s tick this is three readings in a row.
ALONE_STEADY_S = 180.0
ALONE_STEADY_MB = 30
# 22 Dec 2026 (for #899, the coordinator: 55 jobs waiting, each a run-alone turn): when the free memory reads ALONE_ZERO_MB or less on two ticks
# in a row with nothing of ours running for ALONE_ZERO_STEADY_S, the turn starts then. The settle exists so memory our last job, the report lane
# or the page cache still hold can come back before a job starts below its weight; at 0 MB there is nothing of ours left to give back (the
# readings are the server's MemAvailable less HOST_RESERVE_MB, held by the website and the database), so two minutes more cannot change it.
ALONE_ZERO_MB = 10
ALONE_ZERO_STEADY_S = 60.0
# 22 Dec 2026 (for #899, the coordinator from A13's 09:35Z reading on cb14069: nothing running, "results" in its ten-minute settle, 50 jobs behind
# it): the free memory swung between 1 and 334 MB with the website's own use, so neither rule above held and every run-alone turn began with up
# to ten idle minutes, on a host where nearly every job runs alone. A job's memory is back the moment its process ends, and the swings are the
# website's, not ours: with nothing of ours running for ALONE_IDLE_START_S (one tick, at least two readings) the run-alone job starts. It
# subsumes the two rules above, which stay only as names.
# 27 Dec 2026 (for #881, the owner: jobs must not wait so long): 15 s, was 60. The minute was the length of one tick, not a measured need, and nearly
# every job runs alone, so a 6-second job cost a minute of an empty server. The wait now counts from the moment our last job really ended
# (_finished), and while it runs the supervisor decides every ALONE_RECHECK_S, so two readings are still taken before the job starts.
ALONE_IDLE_START_S = 15.0
ALONE_RECHECK_S = 5.0
IDLE_WINDOW_S = 6 * 3600.0
# 21 Dec 2026 (for #881, the coordinator): the idle readings above lived only in the supervisor's memory, so every restart of the jobs container
# (23:00, 00:54 and 02:20 UTC that night) wiped them; for a while after each one the most seen free was a few minutes' worth, and 200 MB jobs
# (world-classify, 210 MB) counted as "runs alone" and held everything behind them. They are kept in Redis now (IDLE_KEY, a server-wide reading,
# nothing personal, expiring with the window) and read back at the first decision after a start; without Redis the supervisor starts empty, as before.
IDLE_KEY = "jobs:idle-free"
# 24 Dec 2026 (task #9 for #899, the coordinator's launch fix): when each due job became due (_due_since) lived only in the supervisor's memory, so
# every restart of the jobs container (each deploy) set it back to the restart: a job starved for 24 hours had to wait STARVED_WAIT_S again before it
# could take the run-alone turn. After the 19:45 UTC move on 24 Dec, ownership-insights (24 h starved) claimed only at 20:45, and data-shadow's retry
# took the box 2.5 minutes before (it then held the queue about 47 minutes). It is kept in Redis now (DUE_KEY: job names and times only) and read
# back once after a start, for jobs still due at that moment whose time is not in the future and not older than their last success. Missing,
# unreadable or Redis down: the supervisor starts empty, as before. Who goes first, the slices, the promises and STARVED_WAIT_S are unchanged.
DUE_KEY = "jobs:due-since"
DUE_KEY_TTL_S = 2 * 86400
# 20 Dec 2026 (the coordinator, from the live /api/jobs/status): on the 2 GB host nearly every job runs alone, and the world jobs, always past
# their promise, took every run-alone turn: own-embed, doc-kpis, learning-loop, learn-tell-me and connection-map had never been attempted since
# they merged, and quotes had not run since 18 Dec. A due job that has waited longer than its own rhythm plus STARVE_GRACE_H (since its last
# attempt, or since it was first seen when it never ran) is starved, and gets the next turn before the late jobs, the longest wait first.
STARVE_GRACE_H = 3.0
# for #881 (21 Dec 2026): a starved job due this long that does not fit takes the run-alone turn itself (supervisor._blocker), so no job waits for ever
STARVED_WAIT_S = 3600
# R1 (27 Dec 2026, for #899, the coordinator): a job that steps aside for urgent waiting jobs (doc-history) lets the light jobs that would cut its run
# short start first (plan.first_before), but never waits for that longer than this: then it starts anyway, and its run's two-file floor still holds
FIRST_BEFORE_MAX_WAIT_S = 3600
# The capture-first hours (Job.first_off_market; the coordinator's choice (A), 22 Dec 2026): 15:45 to 09:00 IST every day until the job's due_by.
# 09:00-15:45 keeps the usual rules on every day, holidays and weekends included, so launch day's own jobs (world, Learn, docs, lists) run by day.
CAPTURE_DAY_FROM, CAPTURE_DAY_TO = (9, 0), (15, 45)
# In those hours these jobs, when past their promise, also go before the capture (members' daily data: reports, the screener's scores, Prism,
# portfolio analytics, the ready-made lists, fund scores and NAVs, indices, macro, flows; and company-docs, the company pages' documents, added
# 22 Dec 2026 at the coordinator's ask: member-facing, past its 30-hour promise it must not wait for the morning), with the same two-hour guard
# for the capture; and
# data-shadow (its nightly comparison, 00:00-07:00 IST, needs four clean nights before FinEdge ends) goes before it whenever it is due.
CAPTURE_YIELDS_TO = ("ingest", "score", "prism", "portfolios", "presets", "score-mf", "mf", "indices", "macro", "flows", "company-docs")
CAPTURE_GIVES_WAY = ("data-shadow",)
# 22 Dec 2026 (for #899, the coordinator: listing, a 6-hour promise, 6.8 hours late at 02:10 UTC, waited behind finedge-capture's run-alone turn):
# a job past a MARKET-FACING promise (kind active or session, or hours under MARKET_PROMISE_H) goes before a due_by job (finedge-capture, overdue
# whenever due until FinEdge ends), which takes its turn right after. A due_by job passed over for DUE_BY_PASSED_MAX_S in a row takes the next
# turn whatever is late, so it can never be starved (Supervisor._market_late, _due_by_passed).
MARKET_PROMISE_H = 12.0
DUE_BY_PASSED_MAX_S = 2 * 3600
# 22 Dec 2026 (for #899, the coordinator from A13's 13:46Z reading: company-mix had never run after 5 hours, each time behind another run-alone job):
# in active hours a job past an active promise and the held run-alone claim were ordered before every starved job, and on this host results,
# market-mood and calendars are late again every cycle, so a starved light job had no bound. A starved job waiting longer than its own rhythm plus
# STARVE_GRACE_H plus STARVED_FIRST_EXTRA_H goes right after the live prices and the deadline jobs, before those (tests/test_jobs_starved_bound_899.py)
STARVED_FIRST_EXTRA_H = 2.0
# 22 Dec 2026 (for #899, the coordinator: alt-data waited 30 hours inside its 50-hour promise, against the owner's rule that every job runs every
# day): a job inside its promise counts as starved too once DAILY_TURN_H have passed since it last ran (and its own rhythm plus STARVE_GRACE_H
# has), so it takes its fair turn, oldest first, within the day. The #881 exception (a job just run, inside its promise, is not starved) holds
# for the first DAILY_TURN_H.
DAILY_TURN_H = 24.0
# 22 Dec 2026 (for #899, the coordinator): a running job with a progress key (Job.progress_key: finedge-capture) that has run this long and sent
# no provider request for this long keeps no overdue standing: a run-alone job or a late job waiting for memory gets the memory (_alone_yields)
IDLE_YIELD_S = 600
# 20 Dec 2026 (task #899, the coordinator, from the live /api/jobs/status): data-shadow (audit, no time promise, resumable) had not completed since
# 17 Dec. A job with no time promise gives way to every other: it waits behind each run-alone turn (only light jobs go in the gap), steps aside
# for a late job waiting for memory, and once running it is stopped for the next run-alone job (yields_to_move). On the 2 GB host a run-alone
# world job is nearly always waiting, so it never had a turn. Jobs never stop: one that has not completed for NO_PROMISE_DUE_H (since its last
# success, or since it was first seen) takes the run-alone turn itself and is not asked to give way to a run-alone or late job until it has
# run. A deploy's drain still stops it (it is resumable and continues after the move).
NO_PROMISE_DUE_H = 48.0
MEMBER_LIVE_JOBS = ("quotes", "scores-live")   # for #899 (24 Dec 2026): what members see change through the market day; see Supervisor._member_live
# 21 Dec 2026 (for #881; D16 and the coordinator): inside market hours (schedule.market_open: weekdays 09:15 to 15:30 IST) what members see live,
# scores-live first of all, never waits on a long job with no promise. There an overdue job (above) still steps aside for a run-alone job, does not
# take the run-alone turn itself and gives way to a late job, as before; it keeps its starved place, so it takes the next turn once that job has run.
# 21 Dec 2026 (for #881, the coordinator, from the live /api/jobs/status): quotes (live prices, every minute with a visitor, every 15 minutes
# for member alerts) did not run from the 09:15 open until past 10:50 IST. At 190 MB it is heavier than the container had free with no job
# running (168 MB), so it runs alone, and every starved job (own-embed, the world jobs, ath, scores-live) took the run-alone turn before it,
# one after another; a deploy's move at 10:00 cut its one attempt. Inside market hours (schedule.market_open) a live-price job (interval_market
# with a slower interval_idle_min: quotes) whose last success is older than that slower interval goes first, before the claim and the starved
# jobs, and a resumable long job with no promise steps aside for it as for any run-alone job. Once it has run it takes its place by the old
# rules again, so the other jobs keep their turns between its runs; outside market hours nothing changes.
# 27 Dec 2026 (for #881, the owner: "all job must run without waiting so much of time"): on the live table at 05:04 IST 56 jobs waited, most of them
# jobs of 5 to 20 seconds. One long job runs at a time (26 to 80 minutes each) and on the 2 GB server nothing fits beside it; when it ended, the
# next long job was often started first, so a 10-second job waited through three of them in a row (ingest, score-mf, portfolios: 02:12 to 04:04 IST).
# Now, when no long job runs, every due light job whose measured run time (resources.runtime_s, never a guess) is at most SHORT_JOB_S gets one run
# before the next long job starts. One run each, and at most SHORT_ROUND_MAX_S in all; then the long job it held back takes the very next turn. Nothing
# running is stopped, paused or shortened, and no schedule, time limit, weight or memory rule changes (Supervisor._short_first).
SHORT_JOB_S = 120.0
SHORT_ROUND_MAX_S = 900.0
# The round is kept in Redis (its start, the long job it holds back, the short jobs that had their run) and read back once after a start, as DUE_KEY is:
# a restart of the jobs container in the middle of a round goes on with it and never opens a second one (C2's review, 27 Dec 2026)
ROUND_KEY = "jobs:short-round"
ROUND_KEY_TTL_S = 86400
NOTE_JOBS = {"calendars": "calendars", "results": "results", "results-light": "results-light", "technicals": "technicals"}   # the names /api/results/status reads


def kind(reason: Optional[str]) -> str:
    """The reason without its changing numbers and lists: 'waiting for memory: 312 MB free ...' is one reason, not a new one every minute."""
    import re
    return re.sub(r"\d+", "#", (reason or "").split(" (")[0].split(":")[0])



def _capacity_mb():
    """The memory limit of the container the supervisor runs in (the jobs container since 14 Nov 2026), or None. The website's container has its own, smaller
    limit, and the status page (served by the website) must not judge the jobs by it: on 14 Nov it called ingest and prism 'can never start here' (500 MB)
    while they run in the 800 MB jobs container."""
    try:
        from .resources import container_limit_mb
        return container_limit_mb()
    except Exception:
        return None

def _version() -> str:
    """The commit the running code was built from (the image's APP_VERSION); 'unknown' outside an image."""
    import os
    return os.environ.get("APP_VERSION") or "unknown"


MOVED_TEXT = "the jobs container moved to new code ({old} to {new}) while this run was in progress"
RESTART_TEXT = "the supervisor restarted while this run was in progress"
STOP_TEXT = "the supervisor was stopped"


class LockHeld(RuntimeError):
    pass


# 24 Dec 2026 (the coordinator, member-visible, from the live table at 07:48-07:51 UTC): prices stood at 10:31 IST for 2 h 50 min with the market
# open. listing (it alone writes the screener's and the ticker's prices) waited behind lab-rsi's run-alone turn, which waited for finedge-export,
# and finedge-export was started again ("retrying after killed") inside that waiting turn, so the turn never came and nothing behind it moved.
# In market hours a run-alone turn never holds a job that owns one of these datasets: it starts beside the waiting turn when the memory gate lets it
# (_blocker). A job's retry does not start while another job's run-alone turn waits for the lane to empty, so the turn comes (_blocker). A running
# job with a date to finish by, overdue or behind its pace, keeps its slice against a run-alone claimant in market hours; a late job waiting for
# memory still gets it first (_alone_yields).
# The same evening the closing run (15:50 IST) waited too: market hours were over, so the rules above no longer held, finedge-capture and ingest had
# the memory and results-light the next run-alone turn, and the prices stood at 10:31 IST at 17:05. While the day's closing prices are owed
# (due.close_owed_since) listing (and quotes, whose closing run came with #2601) goes first, takes the run-alone turn itself when it does not fit, and a resumable long job with no promise steps
# aside for it, overdue or not. It is one run of under a minute a day; once it has succeeded every other rule is as before.
MARKET_LIVE_OWNS = frozenset({"quotes", "ticker"})


def market_live(job: Job) -> bool:
    """A job that owns a dataset members see move through the trading day (listing, quotes). Pure: tested."""
    return bool(MARKET_LIVE_OWNS & set(job.owns or ()))


@dataclass
class Running:
    job: Job
    run_id: int
    handle: Any
    started: datetime
    attempt: int
    peak_mb: int = 0
    kill_reason: Optional[str] = None
    kill_status: Optional[str] = None
    term_at: Optional[float] = None
    kill_cause: Optional[str] = None
    oom_at_start: Optional[int] = None     # the container's OOM-kill counter when the job started (resources.oom_kills)
    cpu_s: Optional[float] = None          # task #743 (15 Dec 2026): CPU seconds of the job's process(es) at the last sample (runner.Handle.cpu_s)


@dataclass
class Plan:
    ctx: Ctx
    states: Dict[str, JobState]
    verdicts: Dict[str, Verdict]
    start: List[Job] = field(default_factory=list)
    blocked: Dict[str, str] = field(default_factory=dict)
    deploy_hold: Optional[str] = None      # a new version waits for the running long job: no new long job starts (deploy_gate.py)
    yield_for: Optional[str] = None        # the job a no-promise job pauses for (one that runs alone, or a late one waiting for memory)
    draining: bool = False                 # the move drains: a resumable job with no time promise yields (deploy_gate.yields_to_move)
    alone: Optional[str] = None            # a job too big to share the container: nothing else starts this tick (ALONE_SETTLE_S)
    between: List[str] = field(default_factory=list)   # light jobs let in while `alone` waits for memory (Supervisor._between_ok)
    alone_info: Optional[Dict[str, Any]] = None        # the run-alone turn's numbers for the status page (22 Dec 2026, for #899)
    starved: List[str] = field(default_factory=list)   # due jobs past their own rhythm plus STARVE_GRACE_H, longest wait first (a fair turn)
    first: Optional[str] = None            # the job that has the long-job lane to itself now (Job.first_in: the sector job on weekend nights)
    demoted: List[str] = field(default_factory=list)     # due_by jobs that go after the market-facing late jobs this tick (MARKET_PROMISE_H)
    due_by_first: List[str] = field(default_factory=list)  # due_by jobs passed over for DUE_BY_PASSED_MAX_S: they take the next turn
    night_first: List[str] = field(default_factory=list)   # due_by jobs outside market hours (Job.first_off_market): before the claim and the rest
    idle: List[str] = field(default_factory=list)        # running jobs with a progress key that sent nothing for IDLE_YIELD_S (_idle_running)
    late_due: List[str] = field(default_factory=list)   # due jobs past their promise, not running (they come before a run-alone turn, #881)
    deadline: List[str] = field(default_factory=list)   # due jobs inside their own start hours with a hard end (the sector build, #898)
    live: List[str] = field(default_factory=list)       # due live-price jobs whose prices are behind now: looked at first, may take the run-alone turn
    close_owed: List[str] = field(default_factory=list)  # due live-price jobs that owe the day's closing prices (due.close_owed_since: listing)
    price_due: List[str] = field(default_factory=list)   # live-price jobs due and not running, in market hours only (quotes, listing; #881)
    owed_night: List[str] = field(default_factory=list)  # due first_in_shift jobs without a success in the latest night shift (mf, #881)
    first_before: List[str] = field(default_factory=list)  # due light jobs that start before a job that steps aside for them (R1, #899)
    weekly: List[str] = field(default_factory=list)       # due jobs inside the only start window of their week (TimeRule.weekly_chance: deep-auto)
    weekly_ahead: List[str] = field(default_factory=list)  # late or deadline-hours jobs that could start now: they keep the turn ahead of `weekly`
    behind: List[str] = field(default_factory=list)     # jobs whose behind_probe says they are behind their pace line (the capture, #899)
    starved_first: List[str] = field(default_factory=list)   # jobs starved past the bound (STARVED_FIRST_EXTRA_H): the short jobs never hold them back
    short_first: List[str] = field(default_factory=list)   # due short light jobs that get their one run before the next long job (_short_first)
    has_work: Dict[str, Optional[bool]] = field(default_factory=dict)   # late jobs' work_probe answers (Job.work_probe; None = unknown)


# The owner's written exception (21 Nov 2026): "Saturday night till Sunday morning the sector job is given priority; other jobs can be stopped at that
# time." On 21 Nov its build was 3 of 4 parts done when its 90-minute slice ended, then it went to the back of the queue and score took the long-job
# lane for the rest of the night. Now, inside its hours and while it is due or running, it goes first and other long jobs wait or are paused.
PAUSED_FOR = "paused for "
ALONE_YIELD_TEXT = PAUSED_FOR + "{job}, which needs the memory to itself: this job has no time promise, so {job} does not wait for it; it continues afterwards"
LATE_YIELD_TEXT = PAUSED_FOR + "{job}, which is late and waits for memory: this job has no time promise, so {job} does not wait for it; it continues afterwards"
MOVE_YIELD_TEXT = PAUSED_FOR + "the move of the jobs container to new code: it has no time promise, so the move does not wait for it; it continues where it stopped after the move"


class Supervisor:
    def __init__(self, *, jobs: List[Job], state: Any, runner: Any, resources: Any, signals: Any, pause: Any, clock: Any, config: JobsConfig,
                 env: Mapping[str, str], probes: Optional[Dict[str, Callable[[], Awaitable[Optional[bool]]]]] = None, notifier: Any = None,
                 freshness: Optional[Callable[[datetime], Awaitable[Dict[str, Any]]]] = None, extra_alerts: Optional[Callable[[datetime], Awaitable[List[tuple]]]] = None,
                 legacy: Optional[Callable[[], Awaitable[Dict[str, tuple]]]] = None,
                 run_detail: Optional[Callable[[str], Awaitable[Optional[Dict[str, Any]]]]] = None,
                 every_cycle: Optional[Callable[[], Awaitable[Any]]] = None) -> None:
        # every_cycle(): a small, self-limiting job that rides on every round of the loop (the commodity prices); it never raises into the loop and never overlaps itself
        self.every_cycle = every_cycle
        self._cycle_task: Optional[asyncio.Task] = None
        # run_detail(command) -> the job's own stored result (`run:<command>` in mf_meta: status, per-step reasons, errors), used to say WHY in the run history and the alerts
        self.run_detail = run_detail
        self.jobs = {j.name: j for j in jobs}
        self.order = sorted(jobs, key=lambda j: (j.priority, j.name))
        self.state, self.runner, self.resources, self.signals, self.pause, self.clock = state, runner, resources, signals, pause, clock
        self.cfg, self.env, self.probes, self.notifier, self.freshness_fn, self.extra_alerts = config, env, probes or {}, notifier, freshness, extra_alerts
        self.legacy = legacy
        self.running: Dict[str, Running] = {}
        self.started_at = clock.now()
        self.ticks = 0
        self.lock_errors = 0           # lock refreshes in a row that Redis did not answer (step)
        self._last_decide = 0.0
        self._last_fresh = -1e9
        self._probe_cache: Dict[str, tuple] = {}
        self._last_reason: Dict[str, str] = {}
        self._due_since: Dict[str, float] = {}
        self._due_loaded = False                    # DUE_KEY read back once after a start (task #9)
        self._due_saved: Optional[Dict[str, float]] = None
        self.last_fresh_report: Optional[Dict[str, Any]] = None
        self.last_error: Optional[str] = None
        self.db_ok = True
        # the memory each job really takes (resources.effective_weight), read from job_runs every WEIGHTS_REFRESH_S; declared weights until then
        self.weights: Dict[str, Weight] = {}
        self.weights_at: Optional[datetime] = None
        self._weights_mono = -1e18
        self._first_before_since: Dict[str, float] = {}   # R1: since when a stepping-aside job has been held back by plan.first_before
        self._idle_free: List[tuple] = []           # (time, free MB) read while no job of ours was running: the most this container can give
        self._idle_loaded = False                   # IDLE_KEY read back once after a start (#881)
        self._alone_since: Dict[str, float] = {}
        # 18 Dec 2026 (the owner, through the coordinator: light jobs starved for hours behind run-alone jobs counting down for memory): each job's
        # recent good run time (resources.runtime_s, read with the weights), and the light jobs started in such a wait (_between_ok)
        self.runtimes: Dict[str, Optional[float]] = {}
        self._between: set = set()
        self._alone_info: Optional[Dict[str, Any]] = None   # the last decision's run-alone turn (Plan.alone_info), published in the heartbeat
        self._last_busy: float = clock.now().timestamp()   # task #881: a start counts as busy, so the steady wait begins after it
        self._due_by_passed: Dict[str, float] = {}  # due_by job -> since when it has been passed over for a market-facing late job, unbroken
        self._late_claim: Optional[str] = None      # the claim of a job past its promise, kept until it has started (#881, 29 Dec 2026)
        self._alone_claim: Optional[str] = None     # the job waiting to run alone: it is looked at first, so frequent jobs cannot keep it out
        self._short_done: set = set()               # light jobs started since the last long job started or ended: each gets one run a round (_short_first)
        self._short_since: Optional[float] = None   # since when the present round has held a long job back (SHORT_ROUND_MAX_S)
        self._short_owed: Optional[str] = None      # the long job it held back first: it takes the next turn once the round is over
        self._round_loaded = False                  # ROUND_KEY read back once after a start
        self._round_saved: Optional[Dict[str, Any]] = None
        self._draining = False                      # the last deploy flag read was a draining (or deploying) one

    # ------------------------------------------------------------------------------------------------ start-up
    async def reconcile(self) -> int:
        """Runs still marked 'running' from a supervisor that died: stop any leftover process, mark them 'killed', schedule the retry (no failure counted)."""
        now = self.clock.now()
        await self.state.ensure(self.jobs, now)
        states = await self.state.load_all()
        # 11 Dec 2026: was this start a move of the jobs container to new code, or a restart of the same code? The previous supervisor's heartbeat
        # names the code it ran; a different one here means a deploy moved the container. Runs cut by it are labelled so (cause deploy-move), and
        # the runs the old supervisor recorded as "stopped" on its way out get the same cause, so the status says which deploys cut which runs.
        prev = await self._previous_beat()
        old, new = str(prev.get("version") or "unknown"), _version()
        moved = old != new and "unknown" not in (old, new)
        cause, text = ("deploy-move", MOVED_TEXT.format(old=old, new=new)) if moved else ("supervisor-restart", RESTART_TEXT)
        if moved:
            relabel = getattr(self.state, "relabel_stopped", None)
            if relabel is not None:
                try:
                    await relabel(now - timedelta(minutes=15), STOP_TEXT, text, cause)
                except Exception:   # nosec B110 - a label only
                    log.warning("could not relabel the runs the previous supervisor stopped")
        n = 0
        for row in await self.state.running_runs():
            self.runner.reap_orphan(row.get("pid"))
            started = row["started_at"]
            await self.state.finish_run(row["id"], now, "killed", text, None, (now - started).total_seconds(), None, {"cause": cause})
            st = states.get(row["job"])
            if st:
                st.last_status, st.state, st.state_reason = "killed", "waiting", ("continuing after the move to new code" if moved else "restarting after the supervisor restarted")
                st.retry_at = now + timedelta(minutes=1)
                await self.state.save(st)
            n += 1
            log.warning("reconciled a stale running row: %s (run %s) -> killed, retry in 1 minute", row["job"], row["id"])
        await self._seed_from_legacy(states, now)
        return n

    async def _previous_beat(self) -> Dict[str, Any]:
        fn = getattr(self.signals, "previous_beat", None)
        if fn is None:
            return {}
        try:
            return await fn() or {}
        except Exception:
            return {}

    async def _seed_from_legacy(self, states: Dict[str, JobState], now: datetime) -> int:
        """First start after the upgrade: a job the old scheduler ran recently left `run:<command>` in mf_meta (record_run). Take that as its last success, so
        the supervisor does not re-run the whole night's work just because its own history is empty."""
        if not self.legacy:
            return 0
        try:
            runs = await self.legacy()
        except Exception:
            log.warning("legacy run records not read")
            return 0
        n = 0
        for name, job in self.jobs.items():
            st = states.get(name)
            if st is None or st.last_success_at is not None or st.last_attempt_at is not None or not job.args:
                continue
            rec = runs.get(job.args[0])
            if rec and rec[1] in ("ok", "partial") and rec[0] <= now:
                st.last_success_at = rec[0]
                await self.state.save(st)
                n += 1
        return n

    # ------------------------------------------------------------------------------------------------ the decision
    async def _probe(self, name: str, now: datetime) -> Optional[bool]:
        fn = self.probes.get(name)
        if fn is None:
            return None
        t, val = self._probe_cache.get(name, (-1e9, None))
        mono = now.timestamp()
        if mono - t < PROBE_EVERY_S:
            return val
        try:
            val = await asyncio.wait_for(fn(), 30)
        except Exception as exc:   # an unanswerable probe means "unknown": the job then follows its clock
            log.warning("probe %s failed: %s", name, type(exc).__name__)
            val = None
        self._probe_cache[name] = (mono, val)
        return val

    async def make_ctx(self, now: datetime) -> Ctx:
        pause = await self.pause.current(now)
        probes = {n: await self._probe(n, now) for n in {j.probe for j in self.jobs.values() if j.probe}}
        return Ctx(now=now, pause=pause, visitor_active=await self.signals.visitor_active(), alerts_active=await self.signals.alerts_active(),
                   probes=probes, env=self.env, config=self.cfg)

    def _could_start(self, job: Job, plan: Plan, free_mb: float, load: float, reserved: Dict[str, float], now: datetime) -> bool:
        """Would `job` start at this moment, were it looked at first? Asked only: nothing the look writes down (the turn, its wait, the round) is kept."""
        kept = (dict(self._alone_since), self._short_since, self._short_owed)
        try:
            return not self.running.get(job.name) and self._blocker(job, replace(plan, start=[], between=[], blocked={}), free_mb, load, reserved, now) is None
        finally:
            self._alone_since, self._short_since, self._short_owed = kept

    def _blocker(self, job: Job, plan: Plan, free_mb: float, load: float, reserved: Dict[str, float], now: datetime) -> Optional[str]:
        if plan.price_due and plan.verdicts[job.name].reason.startswith(NIGHT_OWED_TEXT):
            return f"waiting: the live prices go first in market hours ({', '.join(plan.price_due)}); this job makes up for a missed night right after"
        for p in job.prerequisites:
            pj = self.jobs.get(p)
            if not pj:
                continue
            if p in self.running or any(j.name == p for j in plan.start):
                return f"waiting for {p} to finish first"
            if plan.verdicts[p].due and self._waits_for_due(job, p, plan, now):
                return f"waiting for {p} to finish first"
        for name in [r.job.name for r in self.running.values()] + [j.name for j in plan.start]:
            if job.name in self.jobs[name].prerequisites:
                return f"waiting for {name} to finish first (it reads this job's output)"
        claim = self._alone_claim
        # never the sector build inside its start hours (#898) nor a late market-facing job's retry (#2535: candles, price-sections): C2's review
        if (claim and claim != job.name and claim not in self.running and claim in plan.verdicts and plan.verdicts[claim].due
                and not (market_open(now) and market_live(job)) and job.name not in plan.close_owed
                and not self._in_deadline_hours(job, now) and job.name not in plan.deadline
                and not (job.name in plan.late_due and self._market_facing(job))):
            st = plan.states.get(job.name)
            retry_at = effective_retry_at(st, now) if st is not None else None
            if retry_at is not None and now >= retry_at:
                return (f"waiting: {claim}'s run-alone turn waits for the jobs running to finish; this retry starts after that turn "
                        "(24 Dec 2026: a retry started inside the waiting turn kept it from ever coming)")
        if plan.first and plan.first != job.name and job.cls in LONG_CLASSES:
            return f"waiting: the {plan.first} job has this time to itself (owner, 21 Nov 2026); this one starts when it has finished"
        if plan.deploy_hold and job.cls in LONG_CLASSES and not job.deploy_hold_exempt and not self._in_deadline_hours(job, now):
            # 27 Nov 2026: the night of 26 Nov brought deploy after deploy and the hold kept every bulk job waiting, so the ready-made lists (about 80 s,
            # database only) did not run all night and still said 23 Nov on the 27th. A job marked deploy_hold_exempt is short and re-run by its probe if a
            # restart cuts it, so it goes on; the long ones still wait, as the gate intends (deploy_gate.py)
            return plan.deploy_hold           # the running long job finishes, the deploy goes in the gap, then this one starts on the new version
        # 6 Dec 2026: the audit lane waits too. It used to start 40 s after a restart while bulk jobs still waited for the web server; the next merge then
        # found a long job running (finedge-capture, re-run every 5 minutes) and held its deploy, and a held deploy starts no bulk job. Restart after restart
        # the audit capture (no time promise) took the gap and prune, late since 3 Dec, never started. Now every long job starts after the same settle,
        # late bulk jobs first by priority, each lane at once
        if plan.short_first and self._waits_for_short(job, plan, now):
            if self._short_since is None:
                self._short_since, self._short_owed = now.timestamp(), job.name      # the first long job in the order: the next turn after the round is its
            return (f"waiting: {len(plan.short_first)} short jobs go first, one run each ({', '.join(plan.short_first[:3])}"
                    f"{' and others' if len(plan.short_first) > 3 else ''}); this long job starts after them, at most {int(SHORT_ROUND_MAX_S // 60)} min later")
        if job.cls in LONG_CLASSES or job.group == "funds":
            since = (now - self.started_at).total_seconds()
            if since < self.cfg.boot_delay_s:
                return f"waiting for the web server to settle after the start ({int(self.cfg.boot_delay_s - since)} s)"
        running_bulk = [r.job.name for r in self.running.values() if r.job.cls == "bulk"] + [j.name for j in plan.start if j.cls == "bulk"]
        running_light = [r.job.name for r in self.running.values() if r.job.cls == "light"] + [j.name for j in plan.start if j.cls == "light"]
        running_audit = [r.job.name for r in self.running.values() if r.job.cls == "audit"] + [j.name for j in plan.start if j.cls == "audit"]
        # 23 Dec 2026 (for #899, the coordinator: the capture waited two hours behind data-shadow, which re-runs back to back, while its lead on
        # the pace line fell): a job behind its pace line (plan.behind) may take ONE place beyond the audit lane's cap. Only the lane count changes:
        # the memory gate below, the run-alone turn and every other rule still apply, and the running audit is never stopped, paused or shortened.
        extra = job.name in plan.behind and job.name not in running_audit and len(running_audit) < self.cfg.audit_cap + 1
        if job.cls == "audit" and len(running_audit) >= self.cfg.audit_cap and not extra:
            return f"waiting for {running_audit[0]} (audits run one at a time, in their own lane)"
        if job.cls == "bulk" and len(running_bulk) >= self.cfg.bulk_concurrency:
            return f"waiting for {running_bulk[0]} (bulk jobs run one at a time)"
        if job.cls == "light" and len(running_light) >= self.cfg.light_cap:
            return f"waiting for a free light slot ({', '.join(running_light)} running)"
        if job.group:
            for name in [r.job.name for r in self.running.values()] + [j.name for j in plan.start]:
                if name != job.name and self.jobs[name].group == job.group:
                    return f"waiting for {name} (one {job.group} job at a time)"
        overdue = self.no_promise_overdue(job, plan.states.get(job.name), now) is not None and not market_open(now)   # #899; never in market hours
        late = self._late_memory_wait(plan, now) if yields_to_move(job) and (not overdue or job.name in plan.demoted) else None
        if late:
            # 12 Dec 2026: after the move, finedge-capture (no time promise, about 180 MB) slipped into the memory sectors (44 hours late, needs
            # about 550 MB) was waiting for, and sectors waited for its whole run. A late job with a promise gets the memory first.
            return f"waiting: {late} is late and needs the memory first (this job has no time promise; it starts once {late} has started)"
        if job.steps_aside_for_urgent:
            started = {j.name for j in plan.start}
            first = [n for n in plan.first_before if n not in self.running and n not in started]
            if first:
                # R1 (#899): they would end this run at once if they waited through it; they start first, then the run has its time
                return (f"waiting: {', '.join(first)} would need the memory during this job's run (late or near its promise by its end); "
                        "they start first, so this run is not cut short")
        if plan.alone and plan.alone != job.name and not (market_open(now) and market_live(job)):
            why = self._between_ok(job, plan, free_mb, reserved, now)
            if why:
                return f"waiting: {plan.alone} needs the memory to itself (about {self.weight_mb(self.jobs[plan.alone])} MB) and runs alone first{why}"
            plan.between.append(job.name)       # a light job that fits now and is done before the wait would end: it goes in the gap
        need = self.weight_mb(job) + (self.cfg.reserve_mb if job.cls == "bulk" else 0)
        avail = free_mb - reserved["mb"]
        if avail < need:
            most = self.most_free_mb(now)
            # 20 Dec 2026 (task #773): filing-feed-check (150 MB, raised) is lighter than the most the container has had free (192 MB), so it never
            # ran alone: it waited for 150 MB to be free at the moment it was looked at, while each late world job (450 MB and the like) took the
            # run-alone turn ahead of it, and the free memory read near 0 between them. While its raise lasts, a raised light job that does not fit
            # takes the run-alone turn itself, so it is looked at first and starts as soon as the memory frees (or its wait ends). Only the order
            # changes; no job is skipped or weakened, and from the raise's end it falls back by itself (priority_at).
            raised = job.cls == "light" and job.priority_at(now) != job.priority
            # 21 Dec 2026 (for #881, the coordinator from the live table at 12:05 UTC): results (190 MB, a 2-hour promise in active hours) was 5.5 hours
            # late. Lighter than the most the container had free with nothing running (226 MB), it waited for 190 MB to be free at the moment it was
            # looked at, which never came while the server swapped (the gate takes the server's free memory too), while each run-alone job started
            # after its settle whatever was free. A job whose promise runs in active hours (results, results-light, calendars, market-mood: what
            # members see through the day) and is past it takes the run-alone turn itself, as a raised job does.
            raised = raised or (job.sla.kind == "active" and job.name in plan.late_due)
            # 24 Dec 2026 (for #899, the live table at 02:05 UTC, before the open): after the jobs move nothing ran and the gate read 0 MB free for
            # hours (the new processes resident); candles, technicals (a session promise) and price-sections were late and each waited for its
            # weight to be free at that moment, as only a late ACTIVE job took the turn. A late job with a market-facing promise (_market_facing:
            # active or session, or a short promise on a dataset members see) takes the run-alone turn itself the same way; long jobs only (bulk
            # and audit: candles, technicals, price-sections, lab-scanner, sectors), light jobs as before (the coordinator, 24 Dec 02:03 UTC)
            raised = raised or (job.cls in LONG_CLASSES and job.name in plan.late_due and self._market_facing(job))
            # #898: a job inside its own start hours with a hard end (the sector build) takes the run-alone turn itself, as a raised job does
            raised = raised or job.name in plan.deadline
            # 24 Dec 2026: the day's closing prices are owed (MARKET_LIVE_OWNS): one short run takes the turn itself, the same way
            raised = raised or job.name in plan.close_owed
            # 29 Dec 2026 (#881): the night's NAVs are owed (Job.first_in_shift): one run of about a minute takes the turn itself
            raised = raised or job.name in plan.owed_night
            # R1 (#899): a due light job that would cut a stepping-aside job's run short takes the turn itself, so it goes first
            raised = raised or job.name in plan.first_before
            # 27 Dec 2026 (#899): its one weekly chance (TimeRule.weekly_chance), never ahead of a late job or one in its deadline hours
            weekly = job.name in plan.weekly and not raised
            if weekly:
                ahead = [n for n in plan.weekly_ahead if n != job.name and n not in self.running and self._only_memory_stops(n, plan)]
                if ahead:
                    self._alone_since.pop(job.name, None)
                    return (f"waiting for memory: {int(avail)} MB free, needs about {need} MB; its weekly window is open, but {', '.join(ahead)} "
                            "(late or in its deadline hours) keeps the turn")
                raised = True
            # 25 Dec 2026, from the live table: with #2573 live, quotes last ran at 09:31 IST and still waited at 10:55 ("-88 MB free, needs about 220
            # MB"). It was looked at first, but at 220 MB it is lighter than the most the container had free (338 MB), so it waited for that much to
            # be free at the moment, and at 10:19 score, starved, took the run-alone turn instead. In market hours a live-price job past its slower
            # interval (quotes) takes the turn itself, unless another job already has it this tick. So does listing past its market hour: at 12:38
            # IST it had not run since 10:15 (190 MB, 220 the most free with nothing running, about 40 to 70 free between runs) while brsr, prism,
            # world-entities, ai-never-dead-end and learn-facts ran or took the turn, one after another
            raised = raised or (plan.alone in (None, job.name) and job.name in plan.live)
            # 21 Dec 2026 (for #881, the coordinator from the live table at 17:30 UTC): gov-schemes (120 MB) had never started. It was starved (the fair
            # turn put it ahead of the late jobs), but lighter than the most the container had free with nothing running, so on its turn it waited
            # for 120 MB to be free at that moment, which never came while the server's free memory less JOBS_HOST_RESERVE_MB stayed near 0. A starved
            # job that has been due for STARVED_WAIT_S or more takes the run-alone turn itself when it does not fit, as a raised one does: one job at
            # a time, after the settle, nothing beside it. A job that has only just become due still waits for its memory as before (#1948).
            raised = raised or (job.name in plan.starved and now.timestamp() - self._due_since.get(job.name, now.timestamp()) >= STARVED_WAIT_S)
            # 27 Dec 2026 (for #881): a short job on its round's one run (_short_first) takes the turn too. kpi-registry, results-reader, fpi-sectors and
            # company-mix (6 to 20 s each) otherwise waited for their weight to be free at the moment they were looked at, up to DAILY_TURN_H
            raised = raised or job.name in plan.short_first
            # Task #899: a job with no time promise that has not completed for NO_PROMISE_DUE_H takes the run-alone turn the same way.
            if (most is None or need <= most) and not raised and not overdue:
                self._alone_since.pop(job.name, None)
                return f"waiting for memory: {int(avail)} MB free, needs about {need} MB"
            # 21 Dec 2026 (for #881, the coordinator from the live table at 02:49 UTC): ai-h2h-check (light, 650 MB, a 192-hour promise, inside it)
            # took the run-alone turn at 02:40 and every job waited for its whole run, twelve of them past their promise (the world jobs,
            # filing-lines, offload-dispatch). A job inside its promise does not take the run-alone turn while a job past its promise is waiting
            # for memory: that one goes first, and this one takes the turn once it has started. A starved job (the fair turn) and a raised one keep
            # theirs, so the late jobs never hold a job back for ever; nothing is skipped, stopped or re-weighted.
            late = None if job.name in plan.late_due or job.name in plan.starved or raised else self._late_waiting(plan)
            if late:
                self._alone_since.pop(job.name, None)
                return (f"waiting: {late} is past its promise and needs the memory first (this job needs it to itself and is inside its promise; "
                        f"it takes that turn once {late} has started)")
            if self._draining and plan.deploy_hold and not job.deploy_hold_exempt and not self._in_deadline_hours(job, now):
                # 22 Dec 2026 (for #899): while a move drains, a job that would run alone waits like a long job (the gate counts one running
                # alone as long), so the move goes once the running ones finish; it starts on the new version right after
                self._alone_since.pop(job.name, None)
                return plan.deploy_hold
            # more than this container has had free with no job running: it can never fit beside another job, so it runs alone (never skipped)
            plan.alone = job.name
            busy = [r.job.name for r in self.running.values()] + [j.name for j in plan.start]
            head = f"waiting for memory: {int(avail)} MB free, needs about {need} MB, more than this container has free with no job running ({most} MB): it runs alone"
            between = [n for n in busy if n in self._between or n in plan.between]
            # 22 Dec 2026 (for #899, the coordinator): the turn's numbers on /api/jobs/status (supervisor heartbeat "aloneTurn"): what it needs, the
            # most this container has had free with nothing running, what is free now, and what it still waits for
            end = self._busy_end(plan, now)
            plan.alone_info = {"job": job.name, "needMb": int(need), "bestFreeMb": most, "freeMb": max(0, int(avail)),
                               "waitsFor": [n for n in busy if n not in between], "letIn": between,
                               "runningEndAt": datetime.fromtimestamp(end, now.tzinfo).isoformat(timespec="seconds") if end else None,
                               "since": now.isoformat(timespec="seconds")}
            if busy and len(between) < len(busy):
                self._alone_since.pop(job.name, None)
                return f"{head}; {', '.join(busy)} first finish, nothing new starts beside it"
            if between:
                # light jobs let in during this wait do not start it again: they end before it would (_between_ok), so this job waits at most
                # until they finish, one cycle more at the very worst
                self._alone_since.setdefault(job.name, now.timestamp())
                return f"{head}; {', '.join(between)} (let in while it waits) first finish"
            since = self._alone_since.setdefault(job.name, now.timestamp())
            left = ALONE_SETTLE_S - (now.timestamp() - since)
            cap = self.capacity_mb()
            never_fits = cap is not None and need > cap            # more than the whole container: waiting can only free memory up to `most`
            # 18 Dec 2026: once the idle memory has been watched for at least ALONE_SETTLE_S, `most` is what waiting can give back, so a job already
            # near it starts at once, whatever its size. Before, only a job bigger than the whole container did; since the gate also counts the
            # server's free memory (resources.free_memory_mb), even quotes (190 MB) ran alone, each after ten idle minutes: on 18 Dec quotes did not
            # run from 10:14 to past 17:40 IST. Right after a start (one reading only) the job still gives the memory the ten minutes, as before.
            known = bool(self._idle_free) and self._idle_free[0][0] <= now.timestamp() - ALONE_SETTLE_S
            if left > 0 and not ((never_fits or known) and avail >= most - ALONE_NEAR_MB) and not self._memory_steady(now):
                soon = min(left, max(0.0, max(since, self._last_busy) + ALONE_IDLE_START_S - now.timestamp()))   # ALONE_IDLE_START_S (#899)
                return f"{head}; starts in {int(soon // 60) + 1} min if memory does not free up first"
            log.warning("%s starts alone: needs about %s MB, %s MB free, at most %s MB with no job running", job.name, need, int(avail), most)
        self._alone_since.pop(job.name, None)
        if job.cls == "bulk" and (self.running or plan.start) and load > self.cfg.max_load_per_cpu:
            return f"waiting for the CPU: load {load:.1f} per core is above {self.cfg.max_load_per_cpu:g}"
        return None

    def _short_first(self, plan: Plan, now: datetime) -> List[str]:
        """The due light jobs that get one run before the next long job starts (SHORT_JOB_S), the one that ran longest ago first; [] while a long job runs (nothing to
        hold back), once each has had its run, or once the round has held a long job for SHORT_ROUND_MAX_S."""
        if any(r.job.cls in LONG_CLASSES for r in self.running.values()):
            return []
        if self._short_since is not None and now.timestamp() - self._short_since >= SHORT_ROUND_MAX_S:
            return []
        out = []
        for n, j in self.jobs.items():
            rt = self.runtimes.get(n)
            if j.cls != "light" or n in self._short_done or n in self.running or not plan.verdicts[n].due or rt is None or rt > SHORT_JOB_S:
                continue
            if any(p in self.jobs and self._waits_for_due(j, p, plan, now) for p in j.prerequisites if p in plan.verdicts and plan.verdicts[p].due):
                continue           # it reads the output of a job that is still due: it could not start now, so it holds nobody back
            st = plan.states.get(n)
            out.append((st.last_attempt_at.timestamp() if st is not None and st.last_attempt_at else 0.0, n))
        return [n for _, n in sorted(out)]

    def _waits_for_short(self, job: Job, plan: Plan, now: datetime) -> bool:
        """True for a long job that lets the short jobs go first. Not the job that has the lane to itself (first_in), the sector build in its own
        hours, a late job with a market-facing promise, a job starved past the bound (STARVED_FIRST_EXTRA_H), nor a due_by job on its turn: those keep
        the places they were given."""
        if job.cls not in LONG_CLASSES or job.name == plan.first or job.name in plan.deadline or self._in_deadline_hours(job, now):
            return False
        if job.name in plan.due_by_first or job.name in plan.night_first or job.name in plan.starved_first or market_live(job):
            return False
        return not (job.name in plan.late_due and self._market_facing(job))

    @staticmethod
    def period_min(job: Job) -> float:
        """A job's own rhythm in minutes: its interval (the slower one when it has two), a probe job's least gap, else a day. Pure: tested."""
        every = job.interval_idle_min or job.interval_min or (job.min_gap_min if job.probe else None)
        return float(every) if every else 24 * 60.0

    @classmethod
    def starved_h(cls, job: Job, st: Optional[JobState], now: datetime) -> Optional[float]:
        """Hours a due job has waited since it last ran (its last attempt or success; since it was first seen, when it never ran), when that is more than its own rhythm
        plus STARVE_GRACE_H; None when it is not starved, or has completed and is still inside its promise. The caller only asks this of due jobs. Pure: tested."""
        if st is None:
            return None
        # 21 Dec 2026 (for #881): a job that has completed and is still inside its promise is not starved, however short its probe's gap.
        # ai-h2h-check (probe every 30 minutes, a 192-hour promise) last ran 8 hours before its set changed, so it counted as starved the moment
        # its work appeared and took the run-alone turn at 02:40 ahead of twelve jobs past their promise. A job that never completed, or is past
        # its promise, or has none, is counted as before.
        ran = [t for t in (st.last_attempt_at, st.last_success_at) if t is not None]
        since = max(ran) if ran else st.first_seen_at
        if since is None:
            return None
        waited = (now - since).total_seconds() / 3600
        if st.last_success_at is not None and job.sla.kind != "none" and not sla_status(job, st, now).breached and waited < DAILY_TURN_H:
            return None
        return waited if waited > cls.period_min(job) / 60 + STARVE_GRACE_H else None

    @staticmethod
    def market_stale_min(job: Job, st: Optional[JobState], now: datetime) -> Optional[float]:
        """Minutes since a live-price job (interval_market with an interval_idle_min: quotes) last succeeded, inside market hours, when that is more
        than its interval_idle_min (no success at all counts as stale); None otherwise, and always None outside market hours. Pure: tested."""
        if not (job.interval_market and job.interval_idle_min) or not market_open(now):
            return None
        since = st.last_success_at if st is not None else None
        if since is None:
            return float("inf")
        waited = (now - since).total_seconds() / 60
        return waited if waited > job.interval_idle_min else None

    @staticmethod
    def no_promise_overdue(job: Job, st: Optional[JobState], now: datetime) -> Optional[float]:
        """Hours since a job that gives way (yields_to_move: no time promise, resumable, long) last completed, when that is more than
        NO_PROMISE_DUE_H (since it was first seen, when it never completed); None otherwise. Counted from the last success, so a run that was
        stopped does not reset it. Pure: tested."""
        if st is None or not yields_to_move(job):
            return None
        since = st.last_success_at or st.first_seen_at
        if job.due_by and now < datetime.fromisoformat(job.due_by) and not market_open(now):
            # for #899: work that must be done by a date (FinEdge's capture before its access ends) is overdue whenever it is due, not after two
            # days; outside market hours only, so inside them it never takes a turn ahead of a run-alone job only to be stopped for it again
            return max((now - since).total_seconds() / 3600, 0.01) if since is not None else NO_PROMISE_DUE_H
        if since is None:
            return None
        waited = (now - since).total_seconds() / 3600
        return waited if waited > NO_PROMISE_DUE_H else None

    def _first_before(self, verdicts: Dict[str, Verdict], states: Dict[str, JobState], now: datetime,
                      held_by_prereq: Optional[Callable[[Job], bool]] = None) -> List[str]:
        """R1 (#899): the due light jobs, not running, that a due job which steps aside for urgent waiting jobs (Job.steps_aside_for_urgent:
        doc-history) would have to step aside for before its run could end: urgent (due.urgent_waiting, which dochistory.urgent reads: late, within URGENT_WITHIN_MIN of the
        promise, or in deadline hours) at the end of its max_runtime_min. They start first. Empty when no such job is due.
        Only a job that could start now if it had the memory counts (the coordinator, 27 Dec): due by its verdict (so not one waiting for a quiet
        moment, its window or hours, a retry time, a hold or a switch: their verdict is not due) and not held by a prerequisite. And once a job has
        been held back for FIRST_BEFORE_MAX_WAIT_S it starts anyway (the run's two-file floor still holds); the clock restarts when it is not held."""
        yielders = [j for n, j in self.jobs.items() if j.steps_aside_for_urgent and n in verdicts and verdicts[n].due and n not in self.running]
        for n in list(self._first_before_since):
            if n in self.running or n not in verdicts or not verdicts[n].due:
                self._first_before_since.pop(n, None)        # started (or no longer due): the next hold starts a fresh hour
        if not yielders:
            return []
        waited = [n for n in (j.name for j in yielders) if now.timestamp() - self._first_before_since.get(n, now.timestamp()) >= FIRST_BEFORE_MAX_WAIT_S]
        if waited and len(waited) == len(yielders):
            return []                    # held back long enough: it starts anyway (the clock is reset when it starts or stops being held)
        from .due import URGENT_WITHIN_MIN, urgent_waiting
        end = now + timedelta(minutes=max(float(j.max_runtime_min) for j in yielders))
        # Only a job that starting early takes out of the way: its promise outlasts the run and the margin. A job with a shorter promise (the world
        # jobs: 1 hour, against 35 minutes plus 30) is urgent again before the run could end however early it starts, so holding the run back for
        # it would hold it back for ever (the 06:58Z replay); the run gives it the lane after its first files, as before.
        horizon_h = (end - now).total_seconds() / 3600 + URGENT_WITHIN_MIN / 60
        first = sorted(n for n, j in self.jobs.items()
                       if j.cls == "light" and not j.steps_aside_for_urgent and n in verdicts and verdicts[n].due and n not in self.running
                       and not (held_by_prereq is not None and held_by_prereq(j)) and j.sla.hours and j.sla.hours > horizon_h
                       and urgent_waiting(j, states.get(n), end))
        if first:
            for j in yielders:           # the hour counts from the first tick it was held back; it restarts only once it has started or is not due
                self._first_before_since.setdefault(j.name, now.timestamp())
        return first

    @staticmethod
    def _in_deadline_hours(job: Job, now: datetime) -> bool:
        """A job that may START only in a few hours of the day and continues after them (the sector job: new builds 03:30 to 07:30 IST) is never
        held by a waiting move inside those hours: the hold would cost it the day (11 Dec 2026). The move then waits for it like any running job."""
        from .due import in_deadline_hours
        return in_deadline_hours(job, now)

    def _goes_last(self, job: Job, st: Optional[JobState], now: datetime) -> bool:
        """True for a bulk job that should let late jobs go first: it is continuing a run it already started (it reached its time cap, or was stopped
        by a restart) or it is still inside its SLA. Light, audit and on-demand jobs keep their place."""
        if job.cls != "bulk" or st is None:
            return False
        if job.first_in is not None and job.first_in.ok(ist(now)):
            return False          # its own hours: it continues at once instead of going to the back of the queue
        if continues_after_hours(job, st, now):
            # 11 Dec 2026: the sector build needs two 90-minute slices (about 1 h 50 min) and must be done before the 09:15 open. Its morning
            # continuation went to the back of the queue, technicals (past its own promise, so not sent back) took the one bulk lane from 07:38 to
            # 08:54 IST, and the board stayed on the 9 Dec close past the open. The run that began in its hours keeps its place by priority instead.
            return False
        if job.resumable and st.last_status in ("timeout", "killed"):
            return True
        return not sla_status(job, st, now).breached

    def _waits_for_due(self, job: Job, p: str, plan: Plan, now: datetime) -> bool:
        """Should `job` wait for its prerequisite `p`, which is due but not running? Only while waiting makes sense: `p` has nothing new since `job`
        last succeeded, and `job` is still inside its promise. A resumable prerequisite that yields at its time cap is due again two minutes later,
        and an interval job (prism, every 10 minutes) is due almost all the time; without this rule the jobs after them waited for days
        (7 Nov 2026: presets, score-mf and mf-screen were 3 days old behind prism, ingest and portfolios)."""
        st = plan.states.get(job.name) or JobState(job=job.name, first_seen_at=now)
        if continues_after_hours(job, st, now):
            return False          # 11 Dec 2026: a continuation finishes the build it began on the inputs it took; the next round of `p` waits for the next build
        ps = plan.states.get(p)
        if ps and ps.last_success_at and (st.last_success_at is None or ps.last_success_at > st.last_success_at):
            # newer input is already there: use it now; the next round of `p` is picked up next time. A nightly_inputs job (score-mf) inside the night
            # shift counts only TONIGHT's run of `p`: last night's run is always newer than last night's score, so the score ran before the night's
            # NAVs, facts and portfolios every night and scored a day-old picture (task #281, 20 Nov 2026).
            start = shift_start(now) if job.nightly_inputs else None
            if start is None or ps.last_success_at >= start:
                return False
        if sla_status(job, st, now).breached:
            return False          # past its promise: run on what is there rather than wait for ever
        return True

    async def _deploy_hold(self, now: datetime) -> Optional[str]:
        """The reason to start no new long job while a deploy waits, or None. Any error here means no hold: the jobs never wait on a broken flag."""
        redis = getattr(self.signals, "redis", None)
        self._draining = False
        if redis is None:
            return None
        try:
            hold = await read_hold(redis)
            why = hold_reason(hold, now.timestamp())
            self._draining = bool(why) and draining(hold)
            return why
        except Exception:
            return None

    def _move_yields(self, plan: Plan, now: datetime) -> List[Running]:
        """The running jobs that stop now because a move drains: resumable long jobs with no time promise, only when they are all the move still
        waits for (while another long job runs the move waits for it anyway, so they keep working until it finishes). A job that has its hours
        (the sector job's first_in) or the long-job lane to itself is never stopped here."""
        if not plan.draining:
            return []
        live = [r for r in self.running.values() if r.job.cls in LONG_CLASSES and r.term_at is None]
        # 23 Dec 2026 (for #899, the coordinator): inside its capture-first hours (15:45-09:00 IST, until FinEdge ends; #2160) the FinEdge capture
        # is never stopped for a move: every move used to stop its run at the drain point and hold it until the move (22 to 23 Dec: its 01:32 UTC
        # run stopped at 02:03, held from then), while each hour of access counts. It finishes its run (its own limit), the move waits for it like
        # any running long job (within the hard bound), and the drain keeps it from starting again, so the move goes in the gap after that run.
        if not live or not all(yields_to_move(r.job) and r.job.name != plan.first and not self._in_deadline_hours(r.job, now)
                               and not self._off_market_first(r.job, now) for r in live):
            return []
        return live

    @staticmethod
    def _late_waiting(plan: Plan) -> Optional[str]:
        """The first job past its promise that is waiting for memory now (plan.late_due, in the order they were looked at), or None (#881)."""
        for name, why in plan.blocked.items():
            if name in plan.late_due and why.startswith("waiting for memory"):
                return name
        return None

    def _only_memory_stops(self, name: str, plan: Plan) -> bool:
        """For deep-auto's weekly turn (#899, the coordinator): True when the job `name` could start now but for memory. Looked at this tick: its
        reason is "waiting for memory" (as _late_waiting tests). Not looked at yet: its lane (bulk, audit, light places, its group) is free; a
        prerequisite is already left out (plan.weekly_ahead), and a window, retry time, hold or switch makes its verdict not due. A late job
        waiting for a lane loses nothing when a light job takes the memory turn, so it does not keep it."""
        if name in self.running or any(j.name == name for j in plan.start):
            return False
        if name in plan.blocked:
            return plan.blocked[name].startswith("waiting for memory")
        job = self.jobs[name]
        busy = [r.job for r in self.running.values()] + list(plan.start)
        if job.cls == "bulk" and sum(1 for j in busy if j.cls == "bulk") >= self.cfg.bulk_concurrency:
            return False
        if job.cls == "audit" and sum(1 for j in busy if j.cls == "audit") >= self.cfg.audit_cap:
            return False
        if job.cls == "light" and sum(1 for j in busy if j.cls == "light") >= self.cfg.light_cap:
            return False
        if job.group and any(j.group == job.group and j.name != name for j in busy):
            return False
        return True

    def _late_memory_wait(self, plan: Plan, now: datetime) -> Optional[str]:
        """The first job with a time promise, past it, that is waiting for memory now (None if there is none)."""
        for name, why in plan.blocked.items():
            job = self.jobs.get(name)
            if job is None or not why.startswith("waiting for memory") or job.sla.kind == "none" or yields_to_move(job) or name in self.running:
                continue
            st = plan.states.get(name)
            if st is not None and sla_status(job, st, now).breached:
                return name
        return None

    def _alone_yields(self, plan: Plan, now: datetime) -> List[Running]:
        """12 Dec 2026, right after the move: finedge-capture (no time promise) started first, and rotation-sets, which needs the memory to itself,
        then waited for its whole run (up to 55 minutes) with sectors and doc-history queued behind it. A resumable long job with no time promise
        steps aside the same way for a job that must run alone and is not such a job itself, only when it is all that job still waits for among the
        long jobs (light jobs are short). It continues once the job that runs alone has started."""
        alone = self.jobs.get(plan.alone) if plan.alone and plan.alone in plan.blocked and plan.alone not in self.running else None
        if alone is None or yields_to_move(alone):
            late = self._late_memory_wait(plan, now)      # the same for a late job with a promise that waits for memory (see _blocker)
            if late is None:
                return []
            plan.yield_for = late
        else:
            plan.yield_for = alone.name
            # 24 Dec 2026 (the frozen prices): when the run-alone claimant is not members' live work but a late job waiting for memory is
            # (listing past its market hour), that job is what a running no-promise job steps aside for
            if market_open(now) and not self._member_live(alone.name, plan, now):
                late = self._late_memory_wait(plan, now)
                if late is not None and self._member_live(late, plan, now):
                    plan.yield_for = late
        live = [r for r in self.running.values() if r.job.cls in LONG_CLASSES and r.term_at is None]
        # 24 Dec 2026 (for #899, MEM with the coordinator at 07:55 UTC: finedge-export 71 hours without completing, stopped 17 s into each start
        # "for lab-rsi"): an overdue no-promise job, or a due_by job behind its pace line, no longer steps aside in market hours for any job that
        # runs alone, only for members' live work (_member_live). Off market hours it keeps the earlier rule (it never steps aside while overdue).
        # An idle one still steps aside.
        # The day's closing prices (plan.close_owed) are the one thing off market hours an overdue one steps aside for (24 Dec 2026).
        member_live = self._member_live(plan.yield_for, plan, now)
        closing = plan.yield_for in plan.close_owed
        if not live or not all(yields_to_move(r.job) and r.job.name != plan.first and not self._in_deadline_hours(r.job, now)
                               and not (not closing and self._keeps_slice(r, plan, now, member_live) and r.job.name not in plan.idle) for r in live):
            return []
        return live

    def _keeps_slice(self, r: Running, plan: Plan, now: datetime, member_live: bool) -> bool:
        """A running no-promise job that is overdue (no_promise_overdue), or a due_by job behind its pace line (plan.behind), keeps its slice:
        off market hours always (the earlier rule), in market hours unless what it would step aside for is members' live work. Pure: tested."""
        overdue = self.no_promise_overdue(r.job, plan.states.get(r.job.name), now) is not None or bool(r.job.due_by and r.job.name in plan.behind)
        return overdue and (not market_open(now) or not member_live)

    def _member_live(self, name: Optional[str], plan: Plan, now: datetime) -> bool:
        """True when the job a no-promise job would step aside for is members' live work in market hours: quotes or scores-live
        (MEMBER_LIVE_JOBS), a job owning a market-hours dataset (market_live: listing), a live-price job past its interval (market_stale_min), or
        a job past a market-facing promise (_market_facing: candles, price-sections, lab-*), and results only while its work probe says a
        declared result is waiting. A late job that is not market-facing (ingest, ingest-day, concalls, world-*) and lab-rsi's 15-minute heatmap
        are not: they wait for an overdue job's slice and run right after it. (MEM's rule, branch claude/export-no-yield.)"""
        job = self.jobs.get(name) if name else None
        if job is None:
            return False
        if name in MEMBER_LIVE_JOBS or market_live(job) or self.market_stale_min(job, plan.states.get(name), now) is not None:
            return True
        if not (name in plan.late_due and self._market_facing(job)):
            return False      # a late job that is not market-facing (ingest, ingest-day, concalls, world-*) never takes an overdue job's slice
        # 24 Dec 2026 (09:20:03Z, the coordinator): a late market-facing job with a work probe (results) is members' live work only while it has
        # work waiting (a declared result not yet read); nothing waiting, the overdue export keeps its slice. An unanswerable probe counts as
        # waiting. A late market-facing job without one (candles, price-sections, lab-*: what members see) stays members' live work
        return not (job.work_probe and plan.has_work.get(name) is False)

    async def _idle_running(self, now: datetime) -> List[str]:
        """The running jobs with a progress key (Job.progress_key) that have run IDLE_YIELD_S and whose latest provider request is older than
        IDLE_YIELD_S (or that sent none). A key that cannot be read counts as working: the job keeps its standing (never stopped on a guess)."""
        redis = getattr(self.signals, "redis", None)
        out: List[str] = []
        if redis is None:
            return out
        for r in self.running.values():
            key = r.job.progress_key
            if not key or r.term_at is not None or (now - r.started).total_seconds() < IDLE_YIELD_S:
                continue
            try:
                raw = await redis.get(key)
                last = float(raw.decode() if isinstance(raw, bytes) else raw) if raw is not None else None
            except Exception:
                continue
            if last is None or now.timestamp() - last >= IDLE_YIELD_S:
                out.append(r.job.name)
        return out

    async def plan(self) -> Plan:
        now = self.clock.now()
        await self.state.ensure(self.jobs, now)
        states = await self.state.load_all()
        for n, s in states.items():
            s.running = n in self.running
        ctx = await self.make_ctx(now)
        verdicts = {n: evaluate(j, states.get(n) or JobState(job=n, first_seen_at=now), ctx) for n, j in self.jobs.items()}
        plan = Plan(ctx=ctx, states=states, verdicts=verdicts)
        plan.deploy_hold = await self._deploy_hold(now)
        plan.idle = await self._idle_running(now)
        # 23 Dec 2026 (for #899): a job behind its own pace line (Job.behind_probe; the FinEdge capture under CAPTURE_LANE_FLOOR_H) may take one
        # extra place in its class's lane (_blocker). An unanswerable probe means not behind: nothing changes
        plan.behind = [n for n, j in self.jobs.items() if j.behind_probe and await self._probe(j.behind_probe, now) is True]
        plan.draining = self._draining
        plan.first = next((n for n, j in self.jobs.items() if j.first_in is not None and j.first_in.ok(ist(now))
                           and (n in self.running or verdicts[n].due)), None)
        await self.refresh_weights(now)
        snap = self.resources.snapshot()
        await self._load_idle(now)
        if not self.running:
            self._idle_free.append((now.timestamp(), int(snap.free_mb)))
        else:
            self._last_busy = now.timestamp()          # the last tick a job of ours ran (ALONE_STEADY_S counts from it)
        self._idle_free = [(t, f) for t, f in self._idle_free if t > now.timestamp() - IDLE_WINDOW_S][-500:]
        if not self.running:
            await self._save_idle()
        # 11 Dec 2026: the free memory read now does not yet include what a job that started a minute ago will still take: a bulk job loads for
        # a while before it reaches its weight, and a second heavy job started into that gap pushed the container over its limit (SIGKILL). Every
        # running job's weight not yet reached (weight minus its peak so far) is kept free for it, so two heavy jobs never collide.
        reserved = {"mb": float(self.outstanding_mb())}
        await self._load_due(now, verdicts, states)
        for n, v in verdicts.items():
            if v.due:
                self._due_since.setdefault(n, now.timestamp())
            else:
                self._due_since.pop(n, None)
        await self._save_due()
        # priority first, then first come first served among equals
        # Late jobs first, then the rest by priority. A bulk job that is only continuing (a resumable job back after its time cap or a restart) or is
        # still inside its promise goes to the back of the queue, so a long or repeating job (ingest, portfolios, prism) never holds up the jobs that
        # are already late (founder, 7 Nov 2026: "jisske karan job ruke usko last me kardo, baki job continue rakho").
        last = {n: self._goes_last(j, states.get(n), now) for n, j in self.jobs.items()}
        # 13 Dec 2026: world-cluster (every 10 minutes, 1-hour promise) was 1.6 hours old and overdue: both light slots were held by ath (no promise,
        # work waiting every 20 minutes, priority 4) and doc-articles, and each freed light slot went to the better priority, so ath took it again and
        # again. A light job past its promise now goes before the others; every other job keeps its place as before.
        late_light = {n for n, j in self.jobs.items() if j.cls == "light" and n in states and sla_status(j, states[n], now).breached}
        # 20 Dec 2026 (task #773): filing-feed-check had its priority raised to 20 until 21 Dec (Job.raised) and still never started. On the starved
        # 2 GB host every job runs alone and the world jobs are all past their promise, so they always went first as late light jobs; a job with no
        # promise is never "late", so the raised priority only ordered it among the jobs nobody was waiting for. While its raise lasts, a raised
        # light job is ordered with the late light jobs, by its raised priority (20: just above the world jobs, 21 and up). Only the order changes:
        # no job is skipped or weakened, and from the raise's end it falls back by itself (priority_at).
        late_light |= {n for n, j in self.jobs.items() if j.cls == "light" and j.priority_at(now) != j.priority}
        # A prerequisite that already delivered fresh input to a due dependent lets that dependent go first: prism repeats every 10 minutes and has the
        # better priority, so the night of 12 Nov 2026 it took every slot and presets (the screen lists and their history) never ran (task #64, D-1).
        yields = {p for n, j in self.jobs.items() if verdicts[n].due for p in j.prerequisites
                  if p in self.jobs and verdicts[p].due and not self._waits_for_due(j, p, plan, now)}
        # 29 Dec 2026 (#881): in market hours the live prices go before a night made up by day, always (the coordinator's condition): while quotes or
        # listing is due and not running, mf neither starts nor claims the turn (_blocker). No late claim is kept in market hours (below).
        plan.price_due = [n for n, j in self.jobs.items() if market_open(now) and verdicts[n].due and n not in self.running
                          and (market_live(j) or bool(j.interval_market and j.interval_idle_min))]
        claim = self._alone_claim if (self._alone_claim in verdicts and verdicts[self._alone_claim].due and self._alone_claim not in self.running) else None
        # 20 Dec 2026: a fair turn. A starved job (see STARVE_GRACE_H) goes before the late jobs, the longest wait first; the job already counting down
        # to run alone (claim) keeps its turn, so the turn never flips back and forth. Only the order changes: nothing is skipped, weakened or re-weighted.
        # The dependency rules keep their say: a prerequisite its due dependent goes without (yields), and a job whose own prerequisite is due or
        # running (it reads that job's output), are never moved up by it.
        # 25 Dec 2026 (for #899, the owner: "run all jobs as soon as possible"): a due prerequisite blocks the fair turn only while the dependent
        # should wait for it (_waits_for_due). presets (prism every 2 hours, so prism is due nearly always) and basket-changes (after presets) had
        # waited 25.6 and 26.5 hours on the live table at 15:42 IST: prism had newer output than presets' last run, so it already yielded to presets,
        # yet this filter still read "prism is due" and kept presets off the starved list, so each late world job went first, cycle after cycle.
        def held_by_prereq(j: Job) -> bool:
            return any(p in self.running or (p in verdicts and verdicts[p].due and self._waits_for_due(j, p, plan, now)) for p in j.prerequisites)

        starved = {n: w for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and n not in yields
                   and not held_by_prereq(j)
                   for w in [self.starved_h(j, states.get(n), now)] if w is not None}
        # a light job whose priority is raised for now (Job.raised: filing-feed-check until 21 Dec 2026, task #773) keeps the first turn while the
        # raise lasts: it counts as starved with the longest wait, so no starved job outranks it
        starved.update({n: float("inf") for n, j in self.jobs.items() if j.cls == "light" and verdicts[n].due and n not in self.running
                        and j.priority_at(now) != j.priority})
        # task #899: a job with no time promise that has not completed for NO_PROMISE_DUE_H counts as starved from its last success, so a stopped
        # run does not send it to the back
        for n, j in self.jobs.items():
            w = self.no_promise_overdue(j, states.get(n), now) if verdicts[n].due and n not in self.running and n not in yields else None
            if w is not None and not held_by_prereq(j):
                starved[n] = max(starved.get(n, 0.0), w)
        plan.starved = sorted(starved, key=lambda n: -starved[n])
        # #881: the due jobs past their promise (no-promise jobs are never "late"); a run-alone claim held by a job inside its promise, not starved,
        # does not keep its turn over them: they are looked at first, and the claim goes back to the queue
        plan.late_due = [n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and j.sla.kind != "none" and n in states
                         and not yields_to_move(j) and sla_status(j, states[n], now).breached]
        for n in plan.late_due:       # 24 Dec 2026: a late job's own work probe (results), read only while it is late (Job.work_probe)
            if self.jobs[n].work_probe:
                plan.has_work[n] = await self._probe(self.jobs[n].work_probe, now)
        if claim and claim not in plan.late_due and claim not in starved and plan.late_due:
            claim = None
        # for #881: inside market hours a live-price job past its slower interval goes before the claim and the starved jobs (see the note at the top)
        live = {n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and self.market_stale_min(j, states.get(n), now) is not None}
        # 24 Dec 2026: and after the close a job that owes the day's closing prices (MARKET_LIVE_OWNS)
        plan.close_owed = [n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and n in states
                           and close_owed_since(j, states[n], now) is not None]
        live |= set(plan.close_owed)
        if market_open(now):                                          # and listing past its market hour (25 Dec 2026, see _blocker)
            live |= {n for n in plan.late_due if market_live(self.jobs[n]) and self.jobs[n].sla.market_hours}
        plan.live = sorted(live)
        # for #881 (21 Dec 2026): a job whose promise runs in active hours (what members see through the day: results, calendars) and is past it
        # goes before the run-alone claim and the starved jobs, right after the live prices
        active_late = {n for n in plan.late_due if self.jobs[n].sla.kind == "active"}
        # 24 Dec 2026 (for #899, the coordinator at 02:21 UTC): a late long job with a market-facing promise (candles, technicals,
        # price-sections, lab-scanner, sectors: the pre-open chain) is looked at before the starved jobs, so it takes the next run-alone turn
        # (_blocker) ahead of them; one at a time, and the starved jobs come right after it. The dependency rule keeps its say, as for the
        # starved jobs: a prerequisite its due dependent goes without (yields: technicals while the morning sector build continues) is not moved up
        market_late_long = {n for n in plan.late_due if self.jobs[n].cls in LONG_CLASSES and self._market_facing(self.jobs[n]) and n not in yields}
        # for #898 (22 Dec 2026, 05:15 IST, the live table): the sector build may START only 03:30-07:30 IST and needs about 1 h 50 min before the
        # 09:15 open, but it waited behind world-cluster's run-alone claim and, being inside its own promise, would give way to every late job
        # waiting for memory (eight world jobs were overdue), so the board would open on the last session's figures. A due job inside its own
        # start hours with a hard end (time_rule.continue_until: _in_deadline_hours) goes right after the live prices and takes the run-alone turn
        # itself (see _blocker). It still waits for the jobs running to finish (FinEdge's capture keeps its turn, #1964); outside those hours
        # nothing changes.
        deadline = {n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and self._in_deadline_hours(j, now)}
        plan.deadline = sorted(deadline)
        # 27 Dec 2026 (for #899, the coordinator's R1): doc-history read nothing for days. It took the run-alone turn, the light jobs waited behind
        # that claim (filing-lines, calendars) and drew near their promise, and the moment it started it saw them waiting near-late and stepped
        # aside after 8 to 20 seconds (dochistory.waiting_for_me), every run. Now, before a job that steps aside for an urgent waiting job
        # (Job.steps_aside_for_urgent) starts, every due light job that would be urgent for it within its own run (late, near its promise or in its
        # deadline hours by the end of max_runtime_min: due.urgent_waiting, the rule dochistory reads) starts first, early rather than late, and may take the run-alone turn
        # itself. Only the order changes: no promise, limit, window, weight or schedule; both get more, not less.
        plan.first_before = self._first_before(verdicts, states, now, held_by_prereq)
        # 27 Dec 2026 (for #899, the coordinator): deep-auto's only start of the week (Saturday 23:00 to 01:00 IST) passed on 26 Dec with no attempt:
        # it was due, but waited for 150 MB to be free, which on the 2 GB server rarely happens at night, and none of the rules that take the turn
        # applied to it (not late, not starved, not raised). Inside such a window it takes the run-alone turn itself, unless a job past its
        # promise or one inside its own deadline hours is due and waiting: those keep their turn (TimeRule.weekly_chance).
        plan.weekly = sorted(n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and j.time_rule is not None
                             and j.time_rule.weekly_chance and j.time_rule.ok(ist(now)))
        # the jobs that keep the turn ahead of it: late or in deadline hours AND able to start now if the memory were there. A late job waiting for a
        # quiet moment, its own window, a retry time, a hold or a switch has a verdict that is not due, so it is not in late_due at all; one held by a
        # prerequisite is left out here (the same rule as first_before, R1)
        plan.weekly_ahead = [n for n in plan.late_due + plan.deadline if not held_by_prereq(self.jobs[n])] if plan.weekly else []
        market_late = {n for n in plan.late_due if self._market_facing(self.jobs[n])}
        if any(self._off_market_first(j, now) for j in self.jobs.values()):   # capture-first hours: members' daily data and data-shadow go before it
            market_late |= {n for n in plan.late_due if n in CAPTURE_YIELDS_TO}
            # 23 Dec 2026 (for #899, the coordinator): data-shadow re-runs back to back while it has work waiting, so giving way to it whenever it
            # is due starved the capture for hours. While a due_by job is behind its pace line (plan.behind) it no longer gives way to
            # CAPTURE_GIVES_WAY: it takes the lane at data-shadow's next re-run boundary, and data-shadow simply re-runs after the capture's slice.
            # A running data-shadow is never stopped or shortened.
            if not any(self.jobs[n].due_by for n in plan.behind):
                market_late |= {n for n in CAPTURE_GIVES_WAY if n in self.jobs and verdicts[n].due and n not in self.running}
        plan.demoted, plan.due_by_first = self._demote_due_by({n: w for n, w in starved.items() if n not in CAPTURE_GIVES_WAY}, market_late, now)
        demoted, first = set(plan.demoted), set(plan.due_by_first)
        plan.night_first = [n for n, j in self.jobs.items() if verdicts[n].due and n not in self.running and n not in demoted and self._off_market_first(j, now)]
        night = set(plan.night_first)
        # while a due_by job is demoted: the market-facing late jobs first, then it, then the rest by the usual order. One passed over for
        # DUE_BY_PASSED_MAX_S goes before them all (a run-alone claim included), so it is never starved. Otherwise nothing changes.
        # outside market hours (Job.first_off_market) a due_by job goes before the claim, the starved and the batch jobs, after the above
        rank = ((lambda n: 0 if n in first else 1 if n in market_late else 2 if n in night else 3 if n in demoted else 4)
                if demoted or first or night else (lambda n: 0))
        # a due_by job keeps its own bound (DUE_BY_PASSED_MAX_S) and stays after the market-facing late jobs (#2155)
        # 23 Dec 2026 (for #899, the coordinator: finedge-export starved 62 hours): a due_by job was left out of this bound altogether, so behind a
        # run-alone claim and the late jobs it could wait for ever. It keeps its own bound (DUE_BY_PASSED_MAX_S, after the market-facing late
        # jobs, #2155) for a day; past DAILY_TURN_H it counts like any other starved job (every job runs every day)
        starved_first = {n for n, w in starved.items() if w >= self.period_min(self.jobs[n]) / 60 + STARVE_GRACE_H + STARVED_FIRST_EXTRA_H
                         and (not self.jobs[n].due_by or w >= DAILY_TURN_H)}
        if claim and starved_first and claim not in starved_first and claim not in night:
            claim = None              # the claim goes back to the queue behind a job starved past the bound (STARVED_FIRST_EXTRA_H)
        # a due_by job passed over for DUE_BY_PASSED_MAX_S takes the next turn whatever is late or starved (#2155: never starved itself)
        # inside the capture-first hours the capture also goes before a job starved past the bound (#2160): night holds it only when no
        # market-facing job is late (else it is demoted), and the starved job gets its turn once the capture is done or at 09:00 IST
        plan.starved_first = sorted(starved_first)
        await self._load_round(now, verdicts, states)
        plan.short_first = self._short_first(plan, now)
        if self._short_owed is not None and not (self._short_owed in verdicts and verdicts[self._short_owed].due):
            self._short_since, self._short_owed = None, None        # it is not due any more: nothing is held back, the next long job counts afresh
        owed = self._short_owed if not plan.short_first else None
        # 29 Dec 2026 (#881): facts, past its promise, held the run-alone claim at 07:37 IST. The short round is sorted ahead of the claim, one of its
        # jobs then took the turn itself, the claim was gone, and ingest-day (no promise, the longest wait) got the next turn for 43 minutes.
        # A claim whose job is past its promise now stays (_late_claim) until that job has started, and goes before a job WITHOUT a promise that
        # took the claim, starves or was held back by the round; the round itself and every job with a promise keep their places
        # In market hours no claim is kept at all, so the live prices meet the order they had
        if market_open(now):
            self._late_claim = None
        late_claim = self._late_claim if self._late_claim in plan.late_due else None
        no_promise = lambda n: n in self.jobs and self.jobs[n].sla.kind == "none"
        if late_claim and claim != late_claim and no_promise(claim):
            claim = None
        before_owed = late_claim if late_claim and no_promise(owed) else None
        fair = lambda n: (0 if n in starved and not (late_claim and no_promise(n)) else 1 if n == late_claim else 2 if n in starved else 3)
        # 29 Dec 2026 (#881): mf stepped back for facts (it reads mf and already had newer NAVs), while facts, inside its promise, had no right to the
        # run-alone turn it needs: each could hold the other. The night's first run of mf (first_in_shift) goes first, then facts; it steps back
        # only for another job that reads it and can start at this moment.
        plan.owed_night = sorted((n for n, j in self.jobs.items() if j.first_in_shift and verdicts[n].due and n not in self.running
                                  and (shift_start(now) is not None or (j.makes_up_by_day and not plan.price_due))
                                  and night_owed_since(j, states.get(n) or JobState(job=n), now) is not None
                                  and not any(verdicts[d].due and n in r.prerequisites and not r.first_in_shift
                                              and self._could_start(r, plan, snap.free_mb, snap.load_per_cpu, reserved, now) for d, r in self.jobs.items())),
                                 key=lambda n: self.jobs[n].priority)
        owed_night = {n: i for i, n in enumerate(plan.owed_night)}
        turn = {n: i for i, n in enumerate(plan.short_first)}       # inside a round: the longest since its last run first, after members' late work
        for job in sorted(self.order, key=lambda j: (j.name != plan.first, j.name not in live, j.name not in deadline, owed_night.get(j.name, len(owed_night)), j.name not in first,
                                                     j.name not in night, j.name not in market_late_long, j.name not in starved_first, j.name not in active_late, rank(j.name), j.name != before_owed, j.name != owed, turn.get(j.name, len(turn)), j.name != claim, fair(j.name), -starved.get(j.name, 0.0),
                                                     j.name not in late_light, last[j.name], j.name in yields, j.priority_at(now),
                                                     self._due_since.get(j.name, 0.0), j.name)):
            if not verdicts[job.name].due:
                continue
            why = self._blocker(job, plan, snap.free_mb, snap.load_per_cpu, reserved, now)
            if why:
                plan.blocked[job.name] = why
            else:
                plan.start.append(job)
                reserved["mb"] += self.weight_mb(job)
        await self._save_round()
        self._alone_claim = plan.alone if plan.alone and plan.alone in plan.blocked else None
        started = {j.name for j in plan.start}
        if not market_open(now) and (late_claim is None or late_claim in started):         # it only orders the queue: while its job waits for anything else, nobody waits for it
            c = self._alone_claim
            self._late_claim = c if c in plan.late_due and not yields_to_move(self.jobs[c]) else None      # type: ignore[index]
        self._between = {n for n in self._between if n in self.running} | set(plan.between)
        prev = self._alone_info
        self._alone_info = plan.alone_info
        if prev and self._alone_info and prev.get("job") == self._alone_info.get("job"):
            self._alone_info["since"] = prev.get("since")          # the turn's start, not this tick's
        return plan

    @staticmethod
    def _off_market_first(job: Job, now: datetime) -> bool:
        """True for a job with first_off_market, before its due_by, outside 09:00-15:45 IST (any day). Pure: tested."""
        if not job.first_off_market or not job.due_by or now >= datetime.fromisoformat(job.due_by):
            return False
        t = ist(now)
        return not (CAPTURE_DAY_FROM <= (t.hour, t.minute) < CAPTURE_DAY_TO)

    @staticmethod
    def _market_facing(job: Job) -> bool:
        """A promise members see the day by: kind active or session, or hours under MARKET_PROMISE_H for a job that owns a dataset (listing:
        quotes and the ticker). Not the world jobs (1 to 3-hour promises, late most of the time on this host: they would hold the capture back
        nearly always) nor internal jobs that own no dataset (offload-dispatch, filing-lines). Pure: tested."""
        if job.sla.kind in ("active", "session"):
            return True
        return (job.sla.kind == "hours" and 0 < job.sla.hours < MARKET_PROMISE_H and bool(job.owns) and not job.name.startswith("world-"))

    def _demote_due_by(self, starved: Dict[str, float], market_late: set, now: datetime) -> Tuple[List[str], List[str]]:
        """(the due_by jobs, starved because overdue, that go after the market-facing late jobs this tick; those passed over for more than
        DUE_BY_PASSED_MAX_S in a row, which take the next turn). The count starts again once a job is not passed over (it ran, or nothing
        market-facing is late)."""
        out: List[str] = []
        first: List[str] = []
        for n in list(starved):
            j = self.jobs[n]
            if not j.due_by or not market_late:
                self._due_by_passed.pop(n, None)
                continue
            since = self._due_by_passed.setdefault(n, now.timestamp())
            (out if now.timestamp() - since <= DUE_BY_PASSED_MAX_S else first).append(n)
        for n in [k for k in self._due_by_passed if k not in starved]:
            self._due_by_passed.pop(n, None)          # it ran (or is no longer due): the next wait counts from nothing
        return out, first

    async def _load_idle(self, now: datetime) -> None:
        """Once after a start: the idle readings of the last IDLE_WINDOW_S kept in Redis (IDLE_KEY), before this run's own. Any failure (no Redis,
        an unreadable value) leaves the list as it is: the supervisor then learns the memory again from nothing, as before (#881)."""
        if self._idle_loaded:
            return
        self._idle_loaded = True
        try:
            kept = await self.signals.get_json(IDLE_KEY) or []
            since = now.timestamp() - IDLE_WINDOW_S
            old = [(float(t), int(f)) for t, f in kept if since < float(t) <= now.timestamp()]
        except Exception:                       # nosec B110 - a missing or odd value only means starting empty, as before
            log.info("jobs: the idle memory readings were not read back from Redis; starting empty", exc_info=True)
            return
        if old:
            self._idle_free = sorted(old + self._idle_free)[-500:]

    async def _load_due(self, now: datetime, verdicts: Mapping[str, Verdict], states: Mapping[str, JobState]) -> None:
        """Once after a start: when each job that is still due became due, as kept in Redis (DUE_KEY), before this run counts its own. Kept only
        for a job that is due now, with a time not in the future and not older than its last success (a job that ran since starts clean). Any
        failure (no Redis, a missing or odd value) leaves the counts as they are: each due job counts from now, as before (task #9)."""
        if self._due_loaded:
            return
        self._due_loaded = True
        try:
            kept = await self.signals.get_json(DUE_KEY)
        except Exception:                       # nosec B110 - a missing value only means counting from now, as before
            log.info("jobs: when the due jobs became due was not read back from Redis; counting from now", exc_info=True)
            return
        if not isinstance(kept, dict):
            return
        back = 0
        for name, t in kept.items():
            v = verdicts.get(name)
            if v is None or not v.due or name in self._due_since or isinstance(t, bool) or not isinstance(t, (int, float)):
                continue
            t = float(t)
            st = states.get(name)
            if t > now.timestamp() or (st is not None and st.last_success_at is not None and t < st.last_success_at.timestamp()):
                continue
            self._due_since[name] = t
            back += 1
        if back:
            log.info("jobs: %d due jobs keep the time they became due across the restart (%s)", back, DUE_KEY)

    async def _save_due(self) -> None:
        """The due times, kept for the next start (only when they changed). A failure is logged; the supervisor carries on without it."""
        if self._due_saved == self._due_since:
            return
        try:
            await self.signals.set_json(DUE_KEY, {n: round(t, 1) for n, t in self._due_since.items()}, ttl=DUE_KEY_TTL_S)
            self._due_saved = dict(self._due_since)
        except Exception:                       # nosec B110 - kept for the next start only
            log.info("jobs: the due times were not kept in Redis", exc_info=True)

    async def _load_round(self, now: datetime, verdicts: Mapping[str, Verdict], states: Mapping[str, JobState]) -> None:
        """Once after a start: the round in progress, as kept in Redis (ROUND_KEY), so a restart never holds the same long job for a second round. Kept only
        while the long job it held back is still due and has not been started since, with a start not in the future. Any failure (no Redis, a missing
        or odd value) begins with no round, as a first start does."""
        if self._round_loaded:
            return
        self._round_loaded = True
        try:
            kept = await self.signals.get_json(ROUND_KEY)
        except Exception:                       # nosec B110 - a missing value only means a fresh round
            log.info("jobs: the short jobs' round was not read back from Redis; starting without one", exc_info=True)
            return
        if not isinstance(kept, dict) or self._short_since is not None:
            return
        since, owed, done = kept.get("since"), kept.get("owed"), kept.get("done")
        if isinstance(since, bool) or not isinstance(since, (int, float)) or since > now.timestamp() or not isinstance(owed, str):
            return
        v, st = verdicts.get(owed), states.get(owed)
        if v is None or not v.due or (st is not None and st.last_attempt_at is not None and st.last_attempt_at.timestamp() >= since):
            return
        self._short_since, self._short_owed = float(since), owed
        self._short_done |= {n for n in (done if isinstance(done, list) else []) if n in self.jobs}

    async def _save_round(self) -> None:
        """The round in progress, kept for the next start (only when it changed). A failure is logged; the supervisor carries on without it."""
        cur = {"since": self._short_since, "owed": self._short_owed, "done": sorted(self._short_done)} if self._short_since is not None else {}
        if self._round_saved == cur:
            return
        try:
            await self.signals.set_json(ROUND_KEY, cur, ttl=ROUND_KEY_TTL_S)
            self._round_saved = cur
        except Exception:                       # nosec B110 - kept for the next start only
            log.info("jobs: the short jobs' round was not kept in Redis", exc_info=True)

    async def _save_idle(self) -> None:
        try:
            await self.signals.set_json(IDLE_KEY, [[round(t, 1), f] for t, f in self._idle_free], ttl=int(IDLE_WINDOW_S))
        except Exception:                       # nosec B110 - kept for the next start only; the supervisor carries on without it
            log.info("jobs: the idle memory readings were not kept in Redis", exc_info=True)

    def _memory_steady(self, now: datetime) -> bool:
        """True when no job of ours has run for ALONE_IDLE_START_S with at least two readings since (22 Dec 2026, for #899), or, as before, for
        ALONE_STEADY_S with the free memory read in that time (at least three readings) moving by no more than ALONE_STEADY_MB: nothing of ours is
        still giving memory back, so the rest of a run-alone job's wait cannot free more (task #881)."""
        t = now.timestamp()
        since_busy = [f for ts, f in self._idle_free if ts >= self._last_busy]     # the readings since a job of ours last ran
        if t - self._last_busy >= ALONE_IDLE_START_S and len(since_busy) >= 2:
            return True       # nothing of ours running for a tick: what is free is the most this job will get (ALONE_IDLE_START_S)
        if t - self._last_busy < ALONE_STEADY_S:
            return False
        recent = [f for ts, f in self._idle_free if ts >= t - ALONE_STEADY_S]
        return len(recent) >= 3 and max(recent) - min(recent) <= ALONE_STEADY_MB

    def _between_ok(self, job: Job, plan: Plan, free_mb: float, reserved: Dict[str, float], now: datetime) -> str:
        """"" when a light job may start while plan.alone waits for memory, else the reason it may not (added to the waiting line). It may when:
        it is light; the run-alone job's wait has begun; the job's measured run time (resources.runtime_s: the p95 of its recent good runs plus
        10%, never a guess; before it has three, its own hard limit max_runtime_min) ends before that wait would end; and its weight fits in the
        memory free now. It never shortens the run-alone job's wait
        or its memory, and nothing it would not do anyway is skipped."""
        if job.cls != "light":
            return " (only light jobs go in the gap)"
        since = self._alone_since.get(plan.alone or "")
        if since is None:
            # 22 Dec 2026 (for #899, the coordinator from the live table at 07:30 UTC: market-mood, 520 MB, waited for technicals to finish, and
            # kpi-registry, due by 08:45 UTC, waited behind it with "its wait has not begun"): while the run-alone job waits for the running jobs to
            # finish, its wait cannot begin before the last of them is expected to end (each one's start plus its measured run time). A light job
            # that is done before then, and fits now, goes in that gap too: it never delays the run-alone job. Unknown run times: no gap, as before.
            end = self._busy_end(plan, now)
            if end is None:
                return " (its wait has not begun)"
            left = end - now.timestamp()
            ends = f"the running jobs are expected to end in {max(0, int(left))} s"
        else:
            # the run-alone job starts once nothing of ours has run for ALONE_IDLE_START_S (_memory_steady), so a light job goes in only when it is
            # done inside that
            left = min(ALONE_SETTLE_S - (now.timestamp() - since), max(since, self._last_busy) + ALONE_IDLE_START_S - now.timestamp())
            ends = f"the wait ends in {max(0, int(left))} s"
        rt = self.runtimes.get(job.name)
        if rt is None:
            # 23 Dec 2026 (for #899, the coordinator: kpi-registry and company-mix, 86 MB, waited all night behind one run-alone turn after another
            # with one good run each): with no measured run time yet, the job's own hard limit bounds it (the watchdog stops it at max_runtime_min,
            # never a guess). It goes in only when that limit ends before the gap does and it fits now, as a measured job; from its third good run
            # the measured time decides
            cap = float(job.max_runtime_min) * 60.0
            if cap >= left:
                return f" (this job's run time is not measured yet; its limit, {int(cap)} s, is not shorter: {ends})"
            rt = cap
        if rt >= left:
            return f" (this job takes about {int(rt)} s, {ends})"
        if self.weight_mb(job) > free_mb - reserved["mb"]:
            return f" (this job needs about {self.weight_mb(job)} MB, {max(0, int(free_mb - reserved['mb']))} MB free)"
        return ""

    def _busy_end(self, plan: Plan, now: datetime) -> Optional[float]:
        """When the jobs running now (and those starting this tick) are expected to have ended: the latest of each one's start plus its measured run
        time (resources.runtime_s); None when nothing runs or any of them has no measured run time. Never earlier than now."""
        ends: List[float] = []
        for r in self.running.values():
            rt = self.runtimes.get(r.job.name)
            if rt is None:
                return None
            ends.append(r.started.timestamp() + rt)
        for j in plan.start:
            rt = self.runtimes.get(j.name)
            if rt is None:
                return None
            ends.append(now.timestamp() + rt)
        return max(ends) if ends else None

    def alone_names(self) -> List[str]:
        """The jobs running alone now (for the deploy gate, #881): a running job heavier than the most this container has had free with no job running.
        Empty before the first idle reading. 22 Dec 2026 (for #899, the move drained from 14:44Z "waiting for market-mood", a 16-second job that was
        idle): the job queued to run alone is no longer named. A move loses it nothing, and on this host one is nearly always queued, so the drain
        never found a gap. While a move drains, such a job does not start (_blocker), so the gap comes once the running ones finish."""
        most = self.idle_max_mb()
        if most is None:
            return []
        return sorted(r.job.name for r in self.running.values() if self.weight_mb(r.job) > most)

    def outstanding_mb(self) -> int:
        """Memory the running jobs are still expected to take: for each, its effective weight minus the peak it has reached so far (never below 0)."""
        return sum(max(0, self.weight_mb(r.job) - (r.peak_mb or 0)) for r in self.running.values())

    # ------------------------------------------------------------------------------------------------ the memory each job really takes
    def weight_mb(self, job: Job) -> int:
        """The weight the gate counts: the calibrated one (max of declared and measured, capped) once read, else the declared weight."""
        w = self.weights.get(job.name)
        return w.mb if w is not None else job.weight_mb

    def weight_of(self, job: Job) -> Weight:
        return self.weights.get(job.name) or Weight(job.weight_mb, "declared", job.weight_mb)

    def capacity_mb(self) -> Optional[int]:
        fn = getattr(self.resources, "capacity_mb", None)
        try:
            return fn() if fn else None
        except Exception:
            return None

    def idle_max_mb(self) -> Optional[int]:
        """The most memory this container had free with no job of ours running, in the last IDLE_WINDOW_S; None before the first such reading."""
        return max((f for _, f in self._idle_free), default=None)

    def most_free_mb(self, now: datetime) -> Optional[int]:
        """The most memory a waiting job can count on. As a rule idle_max_mb(), the best of the last IDLE_WINDOW_S. But once nothing of ours has run
        for ALONE_IDLE_START_S (two readings or more), it is the best reading since then: nothing of ours is left to give memory back, so a better
        moment hours ago is not coming because a job waits for it (_memory_steady's own reason).
        25 Dec 2026, live from 15:01 UTC: one 361 MB reading made every job of 130 to 360 MB wait for its weight to be free at that moment, the
        website kept all but 0 to 83 MB, and the jobs above 361 MB gave way to a late one that was itself waiting. 54 jobs waited and none
        started, with nothing running. Now such a job takes the run-alone turn, one at a time, as the bigger ones already did."""
        since = [f for t, f in self._idle_free if t >= self._last_busy]
        if not self.running and now.timestamp() - self._last_busy >= ALONE_IDLE_START_S and len(since) >= 2:
            return max(since)
        return self.idle_max_mb()

    async def refresh_weights(self, now: datetime, force: bool = False) -> None:
        """Read the recent peaks again (every WEIGHTS_REFRESH_S, or at once after an out-of-memory kill) and publish what the gate now uses. A failed
        read keeps the last calibration (or the declared weights): the gate never stops for it."""
        mono = now.timestamp()
        if not force and mono - self._weights_mono < WEIGHTS_REFRESH_S:
            return
        self._weights_mono = mono
        fetch = getattr(self.state, "recent_peaks", None)
        if fetch is None:
            return
        try:
            peaks = await fetch(WEIGHT_DAYS, WEIGHT_RUNS)
        except Exception as exc:
            log.warning("job weights not recalibrated (%s); the last ones stay in use", type(exc).__name__)
            return
        cap = self.capacity_mb()
        self.weights = calibrate({n: j.weight_mb for n, j in self.jobs.items()}, peaks, cap, floors={n: j.peak_floor_mb for n, j in self.jobs.items()})
        fetch_d = getattr(self.state, "recent_durations", None)
        if fetch_d is not None:
            try:
                from .resources import runtime_s
                self.runtimes = {n: runtime_s(v) for n, v in (await fetch_d(WEIGHT_DAYS, WEIGHT_RUNS)).items()}
            except Exception as exc:
                log.warning("job run times not read (%s); no light job goes between run-alone jobs until they are", type(exc).__name__)
        self.weights_at = now
        raised = {n: (w.declared_mb, w.mb) for n, w in self.weights.items() if w.source == "measured"}
        if raised:
            log.info("memory weights from measured peaks: %s", ", ".join(f"{n} {a}->{b} MB" for n, (a, b) in sorted(raised.items())))
        try:
            await self.signals.set_json(WEIGHTS_KEY, {
                "at": now.isoformat(timespec="seconds"), "capMb": cap, "percentile": WEIGHT_PERCENTILE, "headroom": WEIGHT_HEADROOM,
                "runs": WEIGHT_RUNS, "days": WEIGHT_DAYS, "refreshMinutes": int(WEIGHTS_REFRESH_S // 60), "idleFreeMb": self.idle_max_mb(),
                "jobs": {n: w.public() for n, w in self.weights.items()}}, 3 * 86400)
        except Exception:   # nosec B110 - the status line only; the gate already uses the new weights
            pass

    async def decide(self) -> Plan:
        plan = await self.plan()
        now = self.clock.now()
        if plan.first:
            for r in list(self.running.values()):
                if r.job.name != plan.first and r.job.cls in LONG_CLASSES and r.term_at is None:
                    self._terminate(r, "killed", f"{PAUSED_FOR}the {plan.first} job (owner, 21 Nov 2026); it continues when that has finished", "paused")
        for r in self._move_yields(plan, now):
            self._terminate(r, "killed", MOVE_YIELD_TEXT, "move-yield")
        for r in self._alone_yields(plan, now):
            if r.term_at is None:
                text = ALONE_YIELD_TEXT if plan.yield_for == plan.alone else LATE_YIELD_TEXT
                self._terminate(r, "killed", text.format(job=plan.yield_for), "paused")
        for job in plan.start:
            await self._start(job, plan.states.get(job.name) or JobState(job=job.name, first_seen_at=now), plan.verdicts[job.name], now)
        await self._persist(plan, now)
        return plan

    async def _start(self, job: Job, st: JobState, verdict: Verdict, now: datetime) -> None:
        attempt = st.consecutive_failures + 1
        forced = bool(st.forced_at and (st.last_attempt_at is None or st.last_attempt_at < st.forced_at))
        try:
            handle = self.runner.start(job)
        except Exception as exc:   # the process could not even be created: a recorded failure with a retry, not a silent skip
            run_id = await self.state.start_run(job.name, now, attempt, None)
            await self._complete_raw(job, st, run_id, now, "failed", f"could not start: {type(exc).__name__}: {exc}"[:300], None, 0.0, None, {"cause": "could-not-start"})
            await self.state.save(st)
            return
        run_id = await self.state.start_run(job.name, now, attempt, handle.pid)
        self.running[job.name] = Running(job, run_id, handle, now, attempt, oom_at_start=self._oom_kills())
        if job.cls in LONG_CLASSES:                # a long job started: the round is over (_short_first)
            self._short_done, self._short_since, self._short_owed = set(), None, None
        else:
            self._short_done.add(job.name)
        st.last_attempt_at, st.last_status, st.retry_at, st.state, st.state_reason, st.running = now, "running", None, "running", verdict.reason, True
        if forced:
            st.forced_attempts += 1
        await self.state.save(st)
        try:
            await self.signals.job_started(job.name, now)
        except Exception:   # nosec B110 - a Redis hiccup must not stop the job
            pass
        log.info("start %s (%s)", job.name, verdict.reason)

    def _oom_kills(self) -> Optional[int]:
        fn = getattr(self.resources, "oom_kills", None)
        try:
            return fn() if fn else None
        except Exception:
            return None

    async def _persist(self, plan: Plan, now: datetime) -> None:
        for name, job in self.jobs.items():
            st = plan.states.get(name) or JobState(job=name, first_seen_at=now)
            v = plan.verdicts[name]
            if name in self.running:
                state, reason = "running", st.state_reason or "running"
            elif name in plan.blocked:
                state, reason = "waiting", plan.blocked[name]
            elif v.due:
                continue   # was just started (state saved by _start)
            else:
                state, reason = v.state, v.reason
            changed = (st.state, kind(st.state_reason), st.next_due_at) != (state, kind(reason), v.next_due_at)
            if not changed:
                continue
            st.state, st.state_reason, st.next_due_at = state, reason, v.next_due_at
            await self.state.save(st)
            if state == "waiting" and name in plan.blocked and self._last_reason.get(name) != kind(reason):
                await self.state.record_skip(name, now, reason)   # every non-start has a recorded reason
                log.info("%s not started: %s", name, reason)
                if name in NOTE_JOBS:
                    try:
                        await self.signals.note(NOTE_JOBS[name], f"waiting: {reason}")
                    except Exception:   # nosec B110
                        pass
            self._last_reason[name] = kind(reason)

    # ------------------------------------------------------------------------------------------------ watching the running jobs
    async def poll(self) -> bool:
        """Checks every running job; returns True when one finished (the caller then looks for the next job at once)."""
        any_done = False
        now = self.clock.now()
        for name in list(self.running):
            r = self.running[name]
            rc = r.handle.poll()
            rss = r.handle.rss_mb()
            if rss:
                r.peak_mb = max(r.peak_mb, rss)
            self._sample_cpu(r)
            if rc is None:
                self._watchdog(r, now)
                continue
            await self._finished(r, rc, now)
            any_done = True
        return any_done

    @staticmethod
    def _sample_cpu(r: Running) -> Optional[float]:
        """task #743 (15 Dec 2026): read the job's CPU seconds beside its memory. A handle without cpu_s() (an older shape, a test fake) or a failed
        read leaves the last value as it was; measuring never changes what happens to the job."""
        fn = getattr(r.handle, "cpu_s", None)
        if callable(fn):
            try:
                v = fn()
            except Exception:   # nosec B110 - a measurement only
                v = None
            if isinstance(v, (int, float)):
                r.cpu_s = max(r.cpu_s or 0.0, float(v))
        return r.cpu_s

    def _watchdog(self, r: Running, now: datetime) -> None:
        if r.term_at is not None:
            if time.monotonic() - r.term_at > TERM_GRACE_S:
                r.handle.kill()
            return
        runtime_min = (now - r.started).total_seconds() / 60
        if runtime_min > r.job.max_runtime_min:
            self._terminate(r, "timeout", f"ran longer than its {r.job.max_runtime_min:g}-minute limit", "timeout")
        elif r.job.stall_min and now.timestamp() - r.handle.last_activity() > r.job.stall_min * 60:
            self._terminate(r, "timeout", f"no output or heartbeat for {r.job.stall_min:g} minutes (hung)", "hung")

    def _terminate(self, r: Running, status: str, reason: str, cause: Optional[str] = None) -> None:
        log.warning("stopping %s: %s", r.job.name, reason)
        r.kill_status, r.kill_reason, r.term_at, r.kill_cause = status, reason, time.monotonic(), cause
        r.handle.terminate()

    async def _finished(self, r: Running, rc: int, now: datetime) -> None:
        del self.running[r.job.name]
        if r.job.cls in LONG_CLASSES:
            self._short_done = set()               # a long job ended: every short job may have its one run again before the next (_short_first)
        self._last_busy = now.timestamp()          # its memory is back from now on (ALONE_IDLE_START_S counts from the real end, not the last tick)
        tail = r.handle.tail()
        duration = (now - r.started).total_seconds()
        detail = await self._detail(r.job, r.started) if (rc not in r.job.ok_exit and not r.kill_status) else None
        counts: Dict[str, Any] = {"tail": tail} if tail else {}
        if r.kill_status:
            status, reason = r.kill_status, r.kill_reason
            if r.kill_cause:
                counts["cause"] = r.kill_cause
        elif rc in r.job.ok_exit:
            status, reason = "ok", None
        elif rc < 0:
            name = sigmod.Signals(-rc).name if -rc in {s.value for s in sigmod.Signals} else str(-rc)
            status, reason = "killed", f"killed by {name}"
            if name == "SIGKILL":
                # 11 Dec 2026: was always "most likely out of memory". The container's OOM counter says whether the memory limit did it.
                after = self._oom_kills()
                if r.oom_at_start is not None and after is not None:
                    oom = after > r.oom_at_start
                    reason += (f" (out of memory: the container's memory limit killed it at a peak of {r.peak_mb or '?'} MB; its weight is {self.weight_mb(r.job)} MB)"
                               if oom else " (not by the memory limit: the container's out-of-memory count did not change)")
                    counts["cause"] = "oom" if oom else "sigkill"
                    if oom:
                        self._weights_mono = -1e18     # its peak counts at the next decision: the weights are read again at once
                else:
                    reason += " (most likely out of memory)"
                    counts["cause"] = "oom"
                    self._weights_mono = -1e18
        elif rc == PARTIAL_EXIT or (detail and detail.get("status") == "partial"):
            # the job's essential step is done and an optional one is not (fund facts: scheme master ok, expense ratios or fund size not): degraded, not failed.
            # The last good figures stay in use; the reason names each step that did not work.
            status, reason = "partial", explain(detail) or (f"exit code {rc}: {tail}" if tail else f"exit code {rc}")
            # 22 Dec 2026 (for #899, the coordinator: price-sections stopped at its 40-minute time box with 1,415 reports left and was not tried
            # again for 4 hours, so #812's charts never cleared): a resumable job whose own result says work is left (`left`) continues after its
            # min_gap (it picks up where it stopped), not after DEGRADED_RETRY_MIN; a degraded optional step keeps its own, longer rhythm
            left = detail.get("left") if isinstance(detail, dict) else None
            if r.job.resumable and isinstance(left, int) and not isinstance(left, bool) and left > 0:
                counts["continues"] = left
        else:
            why_text = explain(detail) or tail     # the job's own stored reason first, then the end of its output
            status, reason = "failed", f"exit code {rc}" + (f": {why_text}" if why_text else "")
        if detail:
            counts["steps"] = failed_steps(detail)
        if r.peak_mb:
            counts["peakMb"] = r.peak_mb
        if r.cpu_s is not None:      # task #743 (15 Dec 2026): CPU seconds of the run (user + system), read like the peak memory
            counts["cpuS"] = round(r.cpu_s, 1)
        if status in ("failed", "killed", "timeout") and "cause" not in counts:
            counts["cause"] = cause_of(status, reason, counts)
        st = (await self.state.load_all()).get(r.job.name) or JobState(job=r.job.name, first_seen_at=now)
        await self._complete_raw(r.job, st, r.run_id, now, status, reason, rc, duration, r.peak_mb or None, counts)
        await self.state.save(st)
        log.info("done %s: %s%s", r.job.name, status, f" ({reason})" if reason else "")

    async def _complete_raw(self, job: Job, st: JobState, run_id: int, now: datetime, status: str, reason: Optional[str], rc: Optional[int],
                            duration: float, peak: Optional[int], counts: Dict[str, Any]) -> None:
        await self.state.finish_run(run_id, now, status, reason, rc, duration, peak, counts)
        st.running, st.last_attempt_at, st.last_status = False, st.last_attempt_at or now, status
        if status == "ok":
            st.last_success_at, st.consecutive_failures, st.retry_at, st.held_until, st.held_reason, st.forced_at = now, 0, None, None, None, None   # forced_attempts is cleared only when the data turns fresh
            st.state, st.state_reason = "idle", "finished"
            await self._clear_alerts(job.name)
            return
        if status == "partial":
            # degraded: counts as done for the schedule (the last good figures are served), is never a failure, is not held, and is tried again after a while
            st.last_success_at, st.consecutive_failures, st.held_until, st.held_reason, st.forced_at = now, 0, None, None, None
            st.retry_at = now + timedelta(minutes=max(YIELD_RETRY_MIN, job.min_gap_min or 0) if counts.get("continues") else degraded_retry_min(job))
            st.state, st.state_reason = "degraded", (reason or "an optional step did not work")[:300]
            await self._clear_alerts(job.name)
            return
        if status == "killed" and reason and reason.startswith(PAUSED_FOR):
            # paused for the job that has the time to itself, or for a move (MOVE_YIELD_TEXT): not a failure, it continues afterwards (a move's
            # flag holds the restart until the new code runs)
            st.retry_at = now + timedelta(minutes=YIELD_RETRY_MIN)
            st.state, st.state_reason = "waiting", reason[:300]
            return
        if status == "timeout" and job.resumable and reason and reason.startswith("ran longer"):
            st.retry_at = now + timedelta(minutes=YIELD_RETRY_MIN)    # a resumable job yields at its time cap and continues: not a failure
            st.state, st.state_reason = "waiting", f"reached its time limit; continues at {fmt_ist(st.retry_at)} (resumable)"
            return
        st.consecutive_failures += 1
        held = st.consecutive_failures >= job.max_attempts
        delay = HELD_RETRY_MIN if held else retry_delay_min(st.consecutive_failures)
        if job.interval_market and market_open(now):
            # 24 Dec 2026 (C2's review of the frozen-prices fix): a market-interval job (quotes, listing) that fails in market hours is tried again
            # at its own slower rhythm at most, and never held there: one frozen-feed minute ("stored nothing newer") must not stop the prices for
            # 30 to 120 minutes
            delay, held = min(delay, job.interval_idle_min or job.interval_min or RETRY_STEPS_MIN[0]), False
        st.retry_at = now + timedelta(minutes=delay)
        if held:
            st.held_until, st.held_reason = st.retry_at, f"failed {st.consecutive_failures} times in a row; last: {reason or status}"[:300]
        st.state, st.state_reason = ("held" if held else "waiting"), f"{status}: {reason or ''}; retry at {fmt_ist(st.retry_at)}"[:300]

    async def _detail(self, job: Job, started: datetime) -> Optional[Dict[str, Any]]:
        """The job's own stored result of THIS run (not an older one), or None."""
        if not self.run_detail or not job.args:
            return None
        try:
            info = await self.run_detail(job.args[0])
            at = datetime.fromisoformat(str(info["at"])) if info and info.get("at") else None
        except Exception:
            return None
        return info if info and at and at >= started - timedelta(seconds=120) else None

    async def _clear_alerts(self, name: str) -> None:
        """A run succeeded (or finished degraded): the 'failing' and 'overdue' alerts of this job end, and the next problem is reported at once."""
        clear = getattr(self.notifier, "clear", None)
        if clear is None:
            return
        for key in (f"failing:{name}", f"overdue:{name}"):
            try:
                await clear(key)
            except Exception:   # nosec B110 - the alert simply repeats at its normal rate
                pass

    async def _why(self, name: str) -> str:
        """The reason of the job's latest run that did not end ok (from its stored run), as 'Why: ...'; empty when none is on record."""
        try:
            for run in await self.state.recent_runs(8, name):
                if run.get("status") in ("failed", "killed", "timeout", "partial") and run.get("reason"):
                    return f" Why: {run['reason']}"[:420]
        except Exception:   # nosec B110
            pass
        return ""

    # ------------------------------------------------------------------------------------------------ freshness, alerts
    async def check_freshness(self, now: datetime) -> None:
        if not self.freshness_fn:
            return
        report = await self.freshness_fn(now)
        self.last_fresh_report = report
        try:
            await self.signals.set_json("jobs:freshness", report)
        except Exception:   # nosec B110
            pass
        states = await self.state.load_all()
        stale_owners: Dict[str, List[str]] = {}
        for d in report.get("datasets", []):
            if d["status"] == "stale":
                for owner in d.get("jobs", []):
                    stale_owners.setdefault(owner, []).append(d["key"])
        for name, job in self.jobs.items():
            st = states.get(name)
            if st is None or job.external or disabled_reason(job, self.env):
                continue
            if name in stale_owners and name not in self.running:
                if st.retry_at and st.retry_at > now:
                    continue    # in backoff: the retry rule already owns it
                if st.forced_attempts < FORCE_MAX_ATTEMPTS and (st.last_attempt_at is None or (now - st.last_attempt_at).total_seconds() >= 600) and not st.forced_at:
                    st.forced_at = now
                    await self.state.save(st)
                    log.warning("data stale (%s): %s forced due now", ",".join(stale_owners[name]), name)
            elif name not in stale_owners and st.forced_attempts and name not in self.running:
                st.forced_attempts, st.forced_at = 0, None
                await self.state.save(st)

    async def check_alerts(self, plan: Plan, now: datetime) -> List[str]:
        sent: List[str] = []
        if not self.notifier:
            return sent
        problems: List[tuple] = []
        for name, job in self.jobs.items():
            st, v = plan.states.get(name), plan.verdicts[name]
            if st is None or v.state == "disabled" or job.external:
                continue
            sla = sla_status(job, st, now)
            if sla.overdue and not (job.honours_pause and plan.ctx.pause):
                problems.append((f"overdue:{name}", f"FinLit job overdue: {name}",
                                 f"{name} ({job.what}) has not succeeded for {sla.age_hours:.1f} hours; its promise is {job.sla.hours:g} hours ({job.sla.kind}). "
                                 f"State: {v.state}: {v.reason}. Last result: {st.last_status}.{await self._why(name)} Open /api/jobs/status for the full picture."
                                 if sla.age_hours is not None else f"{name} ({job.what}) has never succeeded and is {sla.lateness_hours:.1f} hours past its promise. State: {v.state}: {v.reason}.{await self._why(name)}"))
            if st.consecutive_failures >= 3:
                problems.append((f"failing:{name}", f"FinLit job failing: {name}",
                                 f"{name} has failed {st.consecutive_failures} times in a row ({st.last_status}).{await self._why(name)} {st.state_reason or ''} It is retried automatically "
                                 f"{'every 2 hours (never later than 3)' if st.consecutive_failures >= job.max_attempts else 'with a growing delay'}; the alert ends when a run succeeds. "
                                 f"Look at /tmp/job-{name}.log in the jobs container (docker exec finlit-jobs-1 tail -n 50 /tmp/job-{name}.log)."))
        if self.last_fresh_report:
            states = plan.states
            for d in self.last_fresh_report.get("datasets", []):
                if d["status"] != "stale":
                    continue
                # task #928 (the owner, 24 Dec 2026: "make it alert on admin and everywhere"): a stale dataset alerts the moment it is seen, not only
                # after its job was forced twice (that could take hours). The text says what has been done about it; when the forced runs did not
                # help, the alert is updated to say so.
                owners = [states.get(o) for o in d.get("jobs", []) if o in states]
                if owners and all(o.forced_attempts >= FORCE_MAX_ATTEMPTS for o in owners if o) and not any(o.running for o in owners if o):
                    done = "even after the job was run again twice."
                elif owners:
                    done = "its job has been asked to run again now."
                else:
                    done = "no job is set to refresh it automatically."
                problems.append((f"stale:{d['key']}", f"FinLit data is stale: {d['label']}",
                                 f"{d['label']} is stale (expected {d.get('expected')}, found {d.get('actual')}): {done} {d.get('detail') or ''}"))
        # task #928: a due job that has waited more than STARVED_ALERT_H for its turn (memory, the lane, a run-alone job) alerts too, also one with no
        # time promise (the FinEdge export waited 65 hours in Dec 2026 with no alert at all); a job already reported overdue is not repeated
        overdue_keys = {k for k, _, _ in problems if k.startswith("overdue:")}
        for name in plan.starved:
            job, st, v = self.jobs.get(name), plan.states.get(name), plan.verdicts.get(name)
            if job is None or st is None or v is None or f"overdue:{name}" in overdue_keys:
                continue
            waits = [w for w in (self.starved_h(job, st, now), self.no_promise_overdue(job, st, now)) if w is not None and w != float("inf")]
            if waits and max(waits) >= STARVED_ALERT_H:
                problems.append((f"starved:{name}", f"FinLit job has not run for a day: {name}",
                                 f"{name} ({job.what}) has waited {max(waits):.1f} hours for its turn and has not run since. State: {v.state}: {v.reason}. "
                                 f"Last result: {st.last_status}. Open /api/jobs/status for the full picture."))
        if self.extra_alerts:
            try:
                problems += await self.extra_alerts(now)
            except Exception:
                log.exception("extra alert checks failed")
        for key, subject, body in problems:
            if await self.notifier.alert(key, subject, body, now):
                sent.append(key)
        digest = getattr(self.notifier, "daily_digest", None)
        if digest is not None and problems:     # task #928: one mail a day per admin while anything is open (alerts.Notifier.daily_digest)
            try:
                await digest(now)
            except Exception:
                log.exception("the daily digest failed")
        open_keys = getattr(self.notifier, "open_keys", None)
        if open_keys is not None:       # a problem that is no longer there closes its alert, with a short 'resolved' notice
            live = {k for k, _, _ in problems}
            try:
                for key in await open_keys():
                    if key not in live:
                        await self.notifier.resolve(key)
            except Exception:
                log.exception("closing resolved alerts failed")
        return sent

    async def _safe_cycle(self) -> None:
        try:
            await self.every_cycle()   # type: ignore[misc]
        except Exception:
            log.exception("the every-cycle task failed (the next cycle tries again)")

    # ------------------------------------------------------------------------------------------------ the loop
    async def step(self) -> None:
        now = self.clock.now()
        self.ticks += 1
        try:
            held = await self.signals.refresh_lock()
        except Exception as exc:
            # 11 Dec 2026: the supervisor restarted 14 times in an afternoon and every restart killed the running jobs (the sector build four times).
            # Its Redis calls give up after 3 s, and with the CPU at 3-5 per core (deploys, the jobs' lower CPU weight) one slow answer here used to
            # end the process. A Redis that does not answer cannot hand the lock to anyone else either, so the loop keeps watching its jobs; the
            # next refresh takes the lock again, or raises LockHeld if another supervisor really holds it.
            self.lock_errors += 1
            self.last_error = f"lock refresh: {type(exc).__name__}"
            log.warning("could not refresh the supervisor lock (%s, %d in a row); the running jobs go on", type(exc).__name__, self.lock_errors)
            held = True
        else:
            self.lock_errors = 0
        if not held:
            raise LockHeld("another supervisor took over")
        try:
            await self.signals.heartbeat(now, {"pid": __import__("os").getpid(), "ticks": self.ticks, "running": sorted(self.running), "startedAt": self.started_at.timestamp(),
                                               "dbOk": self.db_ok, "lastError": self.last_error, "version": _version(),
                                               "runningSince": {n: r.started.timestamp() for n, r in self.running.items()},
                                               "capacityMb": _capacity_mb(),   # this container's memory limit: the status page judges "can never start here" by it
                                               "alone": self.alone_names(),   # for #881: the deploy gate waits for these as for a long job
                                               "aloneTurn": self._alone_info})   # for #899: the run-alone turn's numbers, for the status page
        except Exception:   # nosec B110 - the heartbeat is best effort; the loop goes on
            pass
        if self.every_cycle is not None and (self._cycle_task is None or self._cycle_task.done()):
            self._cycle_task = asyncio.create_task(self._safe_cycle())
        finished = False
        try:
            finished = await self.poll()
        except Exception as exc:
            self.last_error = f"poll: {type(exc).__name__}"
            log.exception("poll failed")
        mono = now.timestamp()
        # nothing of ours runs and a job waits for its run-alone turn: look again at once, not at the next tick (ALONE_RECHECK_S)
        settling = not self.running and self._alone_claim is not None and mono - self._last_decide >= ALONE_RECHECK_S
        if finished or settling or mono - self._last_decide >= self.cfg.tick_s:
            self._last_decide = mono
            try:
                plan = await self.decide()
                self.db_ok, self.last_error = True, None
                if mono - self._last_fresh >= FRESHNESS_EVERY_S:
                    self._last_fresh = mono
                    await self.state.prune_runs(now, 60)
                    await self.check_freshness(now)
                await self.check_alerts(plan, now)
            except LockHeld:
                raise
            except Exception as exc:   # database down, Redis down: keep watching the running jobs, try again next tick
                self.db_ok, self.last_error = False, f"{type(exc).__name__}: {exc}"[:200]
                log.exception("tick failed")

    async def run_forever(self, stop: Optional[asyncio.Event] = None) -> None:
        stop = stop or asyncio.Event()
        if not await self.signals.acquire_lock():
            raise LockHeld("another supervisor is running")
        try:
            try:
                await self.reconcile()
            except Exception:
                log.exception("reconcile failed (will retry on the next start)")
            while not stop.is_set():
                await self.step()
                await self.clock.sleep(self.cfg.poll_s)
        finally:
            await self.shutdown()

    async def shutdown(self) -> None:
        """Stops the jobs it started and marks them 'killed', so the next supervisor retries them at once instead of finding stale rows."""
        now = self.clock.now()
        # 11 Dec 2026: every job gets the stop signal first and up to SHUTDOWN_WAIT_S to save what it did (a resumable job continues from there);
        # only then is a job that is still alive killed. The container's own stop grace (30 s, docker-compose.aws.yml) is longer than this wait.
        for r in self.running.values():
            r.handle.terminate()
        deadline = time.monotonic() + SHUTDOWN_WAIT_S
        while time.monotonic() < deadline and any(r.handle.poll() is None for r in self.running.values()):
            await asyncio.sleep(0.5)
        for name in list(self.running):
            r = self.running.pop(name)
            if r.handle.poll() is None:
                r.handle.kill()
            stop_counts: Dict[str, Any] = {"cause": "supervisor-stop"}
            if self._sample_cpu(r) is not None:     # task #743 (15 Dec 2026): the CPU it used until the stop
                stop_counts["cpuS"] = round(r.cpu_s, 1)
            try:
                await self.state.finish_run(r.run_id, now, "killed", STOP_TEXT, None, (now - r.started).total_seconds(), r.peak_mb or None, stop_counts)
                st = (await self.state.load_all()).get(name)
                if st:
                    st.running, st.last_status, st.retry_at, st.state = False, "killed", now + timedelta(minutes=1), "waiting"
                    await self.state.save(st)
            except Exception:
                log.exception("could not record the stop of %s", name)
        try:
            await self.signals.release_lock()
        except Exception:   # nosec B110
            pass

    async def run_once(self, wait: bool = True, timeout_s: float = 6 * 3600) -> Plan:
        """One pass: start what is due now (no new jobs afterwards), optionally wait for those to finish. Used by `supervise --once` and tests."""
        plan = await self.decide()
        if wait:
            t0 = self.clock.now()
            while self.running and (self.clock.now() - t0).total_seconds() < timeout_s:
                await self.clock.sleep(self.cfg.poll_s)
                await self.poll()
        return plan
