"""A complete raw copy of every FinEdge answer, before the subscription ends (Part 1 of the move to FinLit's own data platform, 29 Nov 2026).

What it is for: the yardstick for checking the new platform's figures company by company, a fallback while that platform is built, and history the
official sources may not give. For FinLit's own use only: never resold, and every stored answer keeps its source (endpoint, path, params, when).

How it works
  * finedge_plan holds one row per request (migration 159). The plan is built from FinEdge's own /stock-symbols list: every per-company endpoint the
    site or the research backend has ever called (finedge.bundle_requests plus the site backend's extra calls), for BOTH bases where an endpoint
    depends on consolidated vs standalone (FinEdge's consolidated flag is only a hint), plus the market-wide endpoints. Tiers decide the order
    (0 market-wide .. 5 daily series), and inside a tier the largest companies go first.
  * History is asked for in the widest windows that work. Yearly and 5-year windows are walked newest first and stop after two empty windows in a
    row. A window FinEdge refuses (a 4xx other than 404, or an error answer) is split in two and both halves are asked; a split never counts as
    empty. Every answer records its first and last period, so the report shows how deep each endpoint really goes.
  * Each answer is stored gzip-compressed with the sha256 of the bytes exactly as received (finedge_raw, unique per request and content).
    A 404 or an answer without rows is "empty", not a failure.
  * Polite: one call a second, one every two seconds in market hours (09:15-15:30 IST on weekdays); a visitor's report always goes first
    (the client's yield_to); a throttled request goes back in the queue for 15 minutes, and after 5 throttles in 5 minutes the run pauses 10
    minutes. A refused key (401/403) ends the run at once and marks nothing failed. No new request starts when the disk is 85% full (the disk ladder, jobs/resources.py; the founder is alerted at 82% first).
  * Every week about 1% of the finished, unchanging requests are fetched again and their sha256 compared (the re-check). When nothing is left
    to do, the job writes the export by itself (one gzipped NDJSON file per tier and a manifest) to the exports volume.
The API key is never stored or logged: params never carry it (get_raw adds it to the request only), and every stored reason and summary is redacted.
"""
from __future__ import annotations

import asyncio
import contextlib
import gzip
import hashlib
import json
import logging
import os
import re
import signal
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote as urlquote
from zoneinfo import ZoneInfo

from . import finedge_end
from .finedge import FinEdgeError, STATEMENT_KEYS, _has_rows   # noqa: F401  (STATEMENT_KEYS: the same basis-dependent set the site uses)

log = logging.getLogger("finlit.finedge_capture")
IST = ZoneInfo("Asia/Kolkata")

REPORT_LATE = "the database was busy (prism running), so these counts are from the run before; the next run refreshes them"
# 23 Dec 2026 (for #899; the coordinator: "an attempt that leaves no run, with pending flat at 158,206 since 01:03Z"): the supervisor pauses the
# capture for a job that needs the memory to itself, or stops it for a move, with SIGTERM (SIGKILL TERM_GRACE_S later). The process had no handler
# and died before the rate, the day and the summary were written, so every paused run was invisible and the status kept the last clean finish's
# counts. Now SIGTERM cancels the run (stop_on_term) and the run writes them, its counts refreshed from finedge_plan (one GROUP BY, not the report's
# scan of finedge_raw), within STOP_WRITE_S; the rest of the report is the last finished run's, marked REPORT_STOPPED.
STOPPED_TEXT = "stopped by the supervisor (paused for another job, or a move): every answer stored stays, and it continues where it stopped"
REPORT_STOPPED = "counts from the plan at the stop; the rest from the last finished run (the run was stopped by the supervisor)"
STOP_WRITE_S = 15.0
META_LAST = "finedge-capture:last"          # the latest run's summary (flows_meta)
META_PLAN = "finedge-capture:plan"          # when the plan was last built from /stock-symbols
META_RECHECK = "finedge-capture:recheck"    # the weekly 1% re-check: when it started and how many came back the same
META_EXPORT = "finedge-capture:export"      # the last export's manifest
META_EXPORT_RUN = "finedge-capture:export-run"   # an export in progress (tiers already written), so the export job continues where it stopped
META_EXPORT_PARTIAL_RUN = "finedge-capture:export-partial-run"   # a partial tier export in progress (13 Dec 2026)
META_KEY = "finedge-capture:key-refused"   # when FinEdge last refused the key: the job stays quiet for KEY_QUIET, then tries once
META_LIMIT = "finedge-capture:daily-limit" # owner, 1 Dec 2026: FinEdge said its daily limit is reached: the capture stops at once, alerts, and waits for the next IST day
META_DAILY = "finedge-capture:daily"       # per IST day: calls, throttles, pauses, runs and working seconds (the morning report: real calls and throttles an hour)
SLOW_FIRST_S, SLOW_MAX_S = 300, 1200       # owner, 1 Dec 2026: after a throttle, 1 a second for 5 minutes; a throttle inside that time doubles it (10, 20 min)
# a daily (or plan) limit, never a burst: a word for the day AND a word for the limit, on a 429, 402 or 403 only ("API rate limit exceeded" or
# "Too many requests" is a throttle, handled by the slowdown)
LIMIT_DAY_RE = re.compile(r"\b(daily|per[\s-]day|today|for\s+the\s+day|24[\s-]?hours?|day's)\b", re.I)
LIMIT_WORD_RE = re.compile(r"\b(limit|quota|exhausted|exceeded|reached|used\s+up)\b", re.I)
LIMIT_STATUSES = (402, 403, 429)
KEY_QUIET = timedelta(hours=6)
# Task #899: FinEdge's plan ends on 22 Jan 2027 at 23:59 IST (the owner, 23 Dec 2026, provisional; the date lives in finedge_end.py). A run that meets the plan-ended refusal (dataplatform.PLAN_ENDED:
# 401, 402, 403 or 410 on the market-wide company list, or 401/403 on a request) ends at once and is recorded as a completed run with this note:
# nothing is captured, nothing is marked failed, and finedge_raw is left as it is. It does not read the whole store for the report (about 1 GB),
# so the run takes seconds. Retiring the job is the owner's decision (in writing); until then it asks once after each KEY_QUIET and says so.
PLAN_ENDED_NOTE = "FinEdge refused the key (its plan has ended); nothing to capture; the stored copy finedge_raw is unchanged"
MAX_SPLIT_DEPTH = 6                         # a refused window is halved at most this many times
MAX_REFUSALS = 3                            # a chain whose windows are refused this many times in a row stops walking back
EXPORTS_KEPT = 1                            # 11 Dec 2026 (the owner: clear what is waste): the newest complete, checksummed export per tier is the durable copy; an older one is superseded
META_RATE = "finedge-capture:rate"          # the measured pace of the latest runs (calls and seconds), for a true time-left estimate
RATE_RUNS = 12
WEEK_DAYS = 7                               # FinEdge: "from_date cannot be more than 7 days before to_date" (announcements, transcripts)
YEAR_DAYS = 365                             # FinEdge: "from_date must be within 1 year" (it keeps one year for those endpoints)
ANNOUNCEMENTS_RETIRED = ("FinEdge serves announcements in 7-day windows within the last year only, so they are copied market-wide week by week "
                         "(about 52 requests for every company) instead of company by company (about 300,000)")
MAX_THROTTLES = 12                          # a request answered "busy" this many times (3 hours of 15-minute waits) is failed, not waited on for ever
PART_LINES = 5000                           # an export tier is written in parts of at most this many answers, so a long tier resumes mid-way
FLOOR_YEAR = 1990
# FinEdge's earliest "from" year for the daily series (13 Dec 2026). FinEdge answers "HTTP 400: invalid from year" to a daily-quotes or daily-price-ratios
# request whose `from` is older than the history it serves. Measured on the live capture: all 108,263 failures of tier 5 were that refusal, and their
# mix (33 failed single years to 34 split windows a company, 108,263 / 111,548 = 0.971) is exactly what the old halving makes when every from year before
# 2018 is refused (2013 and 2023 give the same ratio, but the site asks from year-6 = 2020 and the stress lab from 2018 every day without a refusal,
# and the answers per company fit 2018, not 2013). The floor is learned again from FinEdge's own answers every run (learn_from_floors): the highest
# refused from year + 1, kept only while no older from year was accepted; DAILY_FROM_YEAR is the first guess for an endpoint with no evidence yet.
DAILY_FROM_YEAR = 2018
DAILY_ENDPOINTS = ("daily-quotes", "daily-price-ratios")
# Measured live later on 13 Dec 2026, once the learning ran (lastRun.fromYear.floors): daily-quotes is served from 2013 (every one of its 38,115
# refusals was a from year before 2013, and FinEdge answered from 2013 with data), daily-price-ratios from 2018. These are the first guesses now;
# the learned floor still wins. Until the learning ran, every daily series used 2018 (CLAMPED_FROM): refill_from_gap asks daily-quotes'
# 2013-2017 again for the requests closed or cut at 2018 in that time.
_FROM_DEFAULT: Dict[str, int] = {"daily-quotes": 2013, "daily-price-ratios": DAILY_FROM_YEAR}
CLAMPED_FROM = 2018
META_GAP = "finedge-capture:from-gap"
FROM_YEAR_TEXT = "invalid from year"
REFUSED_AGAIN = "FinEdge refused this year again when asked a second time, although it holds an earlier year of the series"
_FROM_FLOOR: Dict[str, int] = {}           # endpoint -> the earliest from year FinEdge accepts, as learned from its answers (this run)
REPLAN_BATCH = 2000                         # rows closed per statement (each well inside the job's 120 s command timeout)
BEYOND_HISTORY = "beyond FinEdge's history: FinEdge serves this series from {floor} only (it refuses an older from year with 'invalid from year')"
# Pace (owner's decision, 29 Nov 2026): 2 calls a second outside Indian market hours, 0.5 a second in them (09:00-16:00 IST on weekdays); after
# a single throttle in a run, at most 1 a second for the rest of it. Evidence for 2 a second: the results-light job's 0.4 s pause ran without 503s
# (results.py THROUGHPUT note); what drew 503s there was a burst of ~60 requests at once, so starts are paced and at most MAX_INFLIGHT are in flight.
INTERVAL_S, INTERVAL_THROTTLED_S, INTERVAL_MARKET_S = 0.5, 1.0, 2.0
MARKET_FROM, MARKET_TO = (9, 0), (16, 0)    # this job's market window (IST, weekdays): wider than the session, so the capture keeps clear of the open and close
MAX_INFLIGHT = 4                            # FinEdge answers in ~1.8 s, so 2 starts a second need a few requests in flight (the bulk lane has 4 of the client's 8)
DAY_MINUTES, NIGHT_MINUTES, NIGHT_HOURS = 25.0, 50.0, (0, 7)   # a run starting 00:00-07:00 IST may work 50 minutes
THROTTLE_REQUEUE = timedelta(minutes=15)
THROTTLE_BURST, THROTTLE_WINDOW_S, THROTTLE_PAUSE_S = 5, 300, 600
FINEDGE_HOSTS = ("data.finedgeapi.com",)     # Part 13 safety rule: the capture copies FinEdge's own answers, from FinEdge's own host only
_SOURCE = {"host": None}                     # the host this run captures from (stored with every answer, exported with every record)
YIELD_TO_JOBS = ("prism",)                   # owner, 30 Nov 2026: the site's own FinEdge jobs go first; the capture runs in the gaps (same key, same limit)
BUSY_CHECK_S = 30.0                          # how often a running capture asks whether one of them has started
BACKOFF_MAX_S = 8.0                          # each throttle in the last 5 minutes doubles the gap after the first (1, 2, 4, 8 s): slower than 1 a second
LEASE = timedelta(minutes=10)               # a claimed row comes back by itself if the run is killed mid-request
MAX_ATTEMPTS = 5
from .jobs.resources import DISK_STOP_WRITES_PCT as DISK_STOP_PCT   # the disk ladder (jobs/resources.py): 85%, after the 82% alert; was 80, before the alert
RECHECK_EVERY = timedelta(days=7)
RECHECK_SHARE = 0.01
PLAN_EVERY = timedelta(days=7)              # new listings join the plan once a week
# The dates below follow FinEdge's end (finedge_end.py; moved from Dec 2026 on 23 Dec 2026 for #899, when the owner renewed FinEdge for a month).
# PARTIAL_FROM: from then on a tier in PARTIAL_TIERS still being captured (the daily series) is exported by itself as it is, marked partial, so what
# is held is on disk before the end; the full export follows when the tier is finished.
PARTIAL_FROM = datetime(2027, 1, 20, 0, 0, tzinfo=IST)
PARTIAL_TIERS = (5,)
# The final pass: held answers that can still change (new quarters, results, prices) are fetched once more before FinEdge stops, so the copy is
# current at the cut-off. It starts at FINAL_EARLIEST once nothing else is left to capture, and at FINAL_LATEST in any case. A pass row is a re-check
# (recheck = true): it never makes a finished tier unfinished, and its answer is stored as a new version only when it changed. Same pace, throttle
# and daily-limit rules. Measured on 23 Dec 2026: the pass of 15 Dec put 237,203 answers back and 146,119 were still waiting eight days later, at about
# 355 calls an hour. So a second whole pass cannot finish, and rows left waiting would block the final export: the pass now takes only what fits in
# the days left at the measured pace (final_pass_room), the prices first. From FINAL_EARLIEST the weekly refresh and the weekly re-check stop
# adding rows; the pass takes their place.
FINAL_EARLIEST = datetime(2027, 1, 17, 0, 0, tzinfo=IST)
FINAL_LATEST = datetime(2027, 1, 19, 20, 0, tzinfo=IST)
FINAL_ROOM = 0.8                             # the share of the calls expected until the end that the final pass may fill
FINEDGE_ENDS = finedge_end.ENDS_AT
CAPTURE_STOPS_AT = finedge_end.CAPTURE_STOPS_AT   # no capture request goes out from here on (the owner, 23 Dec 2026: 22 Jan 2027 23:30 IST at the latest)

# ------------------------------------------------------------------------------------------------ the pace line and the capture's own lane rule
# 23 Dec 2026 (for #899; the coordinator's decisions of 23 Dec): the capture is paced to the coordinator's earlier pacing date, PACE_LINE_DONE_AT
# (finedge_end's later end is margin, never a reason to slow down): the line falls PACE_LINE_RATE requests a working hour over the capture-first
# hours, 15:45 to 09:00 IST (10:15Z to 03:30Z, as supervisor.CAPTURE_DAY_FROM/TO), and reaches 0 at PACE_LINE_DONE_AT (09:00 IST that day). Its
# checkpoints: at most 105,000 pending at 09:00 IST on 24 Dec, 53,000 a day later, 0 a day after that. The lead is how many working hours the pending
# requests are below the line. When it falls under CAPTURE_LANE_FLOOR_H the capture may run beside a job already in the audit lane (data-shadow
# re-runs back to back and held the lane for hours on the night of 23 Dec), if the memory gate lets it (Job.behind_probe, Supervisor._blocker).
# Nothing running is stopped, paused or shortened for it. After PACE_LINE_DONE_AT a capture with work left counts as behind.
PACE_LINE_RATE = 3050
PACE_LINE_DONE_AT = datetime(2026, 12, 26, 3, 30, tzinfo=timezone.utc)
CAPTURE_LANE_FLOOR_H = 3.0
_CAPTURE_FROM_UTC = (10, 15)     # 15:45 IST
_CAPTURE_TO_UTC = (3, 30)        # 09:00 IST


def pace_hours_left(now: datetime, done_at: datetime = PACE_LINE_DONE_AT) -> float:
    """The capture-first hours (10:15Z to 03:30Z each night) from `now` to `done_at`. Pure: tested."""
    now = now.astimezone(timezone.utc)
    if now >= done_at:
        return 0.0
    total, day = 0.0, (now - timedelta(days=1)).date()
    while True:
        start = datetime(day.year, day.month, day.day, *_CAPTURE_FROM_UTC, tzinfo=timezone.utc)
        end = datetime(day.year, day.month, day.day, *_CAPTURE_TO_UTC, tzinfo=timezone.utc) + timedelta(days=1)
        if start >= done_at:
            return total
        lo, hi = max(start, now), min(end, done_at)
        if hi > lo:
            total += (hi - lo).total_seconds() / 3600
        day += timedelta(days=1)


def pace_lead_hours(pending: int, now: datetime) -> float:
    """Working hours the pending requests are below the pace line (negative: behind it). Pure: tested."""
    return (pace_hours_left(now) * PACE_LINE_RATE - max(0, int(pending))) / PACE_LINE_RATE


def behind_line(pending: int, now: datetime) -> bool:
    """Is the capture's lead under CAPTURE_LANE_FLOOR_H (with work left)? Pure: tested."""
    return int(pending) > 0 and pace_lead_hours(pending, now) < CAPTURE_LANE_FLOOR_H


async def behind(store) -> Optional[bool]:
    """The supervisor's probe finedge-capture-behind: True while the capture is behind its pace line by the floor and still has work to ask
    (has_work's own end applies: nothing once the capture is over). None when it cannot be read (the lane rule then changes nothing)."""
    now = datetime.now(timezone.utc)
    if (CAPTURE_STOPS_AT - now).total_seconds() <= STOP_MARGIN_S:
        return False
    async with store.pool.acquire() as conn:
        pending = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending'")
    return behind_line(int(pending or 0), now)

STOP_MARGIN_S = 90.0                         # the last request starts this long before it, so its answer (60 s at most) is in by then
CAPTURE_OVER = f"the capture ended at 23:30 IST on {finedge_end.LAST_DAY_TEXT}, before FinEdge's access does: no request is sent any more; the stored copy is unchanged"
META_FINAL = "finedge-capture:final-pass"
# Its order (lowest tier first) would leave the daily prices for last. The prices are what still changes, so from FINAL_PRICES_FROM (the evening of
# Tuesday 19 Jan 2027, three evenings before the end) the final re-checks of FINAL_PRICES go first (lane -1), about 23,000 calls.
FINAL_PRICES_FROM = datetime(2027, 1, 19, 20, 0, tzinfo=IST)
FINAL_PRICES = ("daily-quotes", "daily-price-ratios", "quote")
# Requests the operator asked for again (finedge_ask_again.py, 23 Dec 2026 for #899): meta `reask` while waiting, asked before everything else
REASK_LANE = -2
# 24 Dec 2026 (for #899, the coordinator at 21:17 UTC): of the 63,573 pending requests that night, 61,143 were the final pass's second look at
# answers already held (recheck) and only 2,430 had never been captured (corporate actions, a few quotes, ratios, metrics, peers, profiles,
# dividends). In the old order (lane, tier, rank) a never-captured request in a later tier or lane waited behind thousands of re-checks; if the
# hours run out, what cannot be got anywhere else must already be in. mark_verification now puts a pending re-check of lane 1 (the companies of
# the verification index or that members follow) in RECHECK_LANE_FOLLOWED and of lane 2 in RECHECK_LANE, after every never-captured request.
# The ask-again lane (-2), the at-risk lane and the last prices' re-checks (-1) and the verification lane (0) keep their places; inside each
# group the old tier and rank order holds. The claim query and its index are unchanged; nothing is skipped or dropped; the retry rules are the
# same (a failing request waits for its next_try_at, so it never holds the head); an answered re-check goes back to its own lane at the next
# marking.
RECHECK_LANE_FOLLOWED = 3
RECHECK_LANE = 4
# 23 Dec 2026 (for #899; the coordinator, after A12b's read of Store.prune): the 21 Dec prune ran before the no-copy guard (#2206) and dropped
# companies' stored reports and daily prices without checking for a capture copy, and FinEdge's renewal is provisional. The pending statement,
# shareholding and daily-price requests of every company FinLit no longer holds a report for (a page-facts row kept at the drop, seo_facts, and
# no snapshots row) go first, behind only REASK_LANE (mark_verification). Shares -1 with the final pass's price re-checks, which start only on
# FINAL_PRICES_FROM. An answered request goes back to its own lane at the next marking.
AT_RISK_LANE = -1
AT_RISK_ENDPOINTS = ("financials:%", "shareholdings:%", "daily-quotes")
META_CLASSIFY = "finedge-capture:classifications"   # when the stock-search classification requests were last planned from the held profiles
EXPORT_DIR = os.getenv("FINEDGE_CAPTURE_EXPORT_DIR", "/data/exports/finedge_capture")
DUTY_DAY, DUTY_NIGHT = 25 / 30, 50 / 55   # minutes working of every run plus its 5-minute gap
TIER_NAMES = {0: "market-wide", 1: "shareholding", 2: "statements, segments, notes", 3: "ratios, metrics, dividends, corporate actions",
              4: "announcements, profile, peers, quote", 5: "daily quotes and daily price ratios"}


# ------------------------------------------------------------------------------------------------ the key never leaves the request
_TOKEN_RE = re.compile(r"(token=)[^&\s\"'<>]+", re.I)
_KEY = {"value": ""}       # set by install_redaction (the run) so stored bodies can be cleaned too


def redact(text: Any, key: Optional[str] = None) -> str:
    s = str(text if text is not None else "")
    key = key if key is not None else (_KEY["value"] or os.environ.get("FINEDGE_API_KEY", ""))
    if key:
        s = s.replace(key, "***").replace(urlquote(key, safe=""), "***")
    return _TOKEN_RE.sub(r"\1***", s)


class RedactFilter(logging.Filter):
    """Installed on the root logger for a capture run: any log line that would carry the key (an echoed URL, an exception text) is redacted."""
    def __init__(self, key: str):
        super().__init__()
        self.key = key

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        clean = redact(msg, self.key)
        if clean != msg:
            record.msg, record.args = clean, ()
        if record.exc_info:                   # a traceback could carry an exception text with the URL: format it once, cleaned
            text = logging.Formatter().formatException(record.exc_info)
            record.exc_info, record.exc_text = None, redact(text, self.key)
        elif record.exc_text:
            record.exc_text = redact(record.exc_text, self.key)
        return True


def install_redaction(key: str) -> None:
    _KEY["value"] = key or ""
    root = logging.getLogger()
    if not any(isinstance(f, RedactFilter) for f in root.filters):
        root.addFilter(RedactFilter(key))
    for h in root.handlers:
        if not any(isinstance(f, RedactFilter) for f in h.filters):
            h.addFilter(RedactFilter(key))


# ------------------------------------------------------------------------------------------------ the plan
def _p(symbol: str) -> str:
    return urlquote(symbol.strip().upper(), safe="")


def req_key(path: str, params: Dict[str, Any]) -> str:
    """Endpoint path plus its sorted params: stable, unique, readable. Never contains the key."""
    clean = {k: str(v) for k, v in (params or {}).items() if k.lower() != "token"}
    return path + "?" + "&".join(f"{k}={clean[k]}" for k in sorted(clean))


def _row(tier: int, rank: int, endpoint: str, path: str, params: Optional[Dict[str, Any]] = None, symbol: Optional[str] = None,
         basis: Optional[str] = None, volatile: bool = False, meta: Optional[Dict[str, Any]] = None, parent: Optional[str] = None) -> Dict[str, Any]:
    params = {k: str(v) for k, v in (params or {}).items()}
    assert "token" not in {k.lower() for k in params}, "the key must never be part of a stored request"
    return {"req_key": req_key(path, params), "tier": tier, "rank": rank, "endpoint": endpoint, "path": path, "params": params, "symbol": symbol,
            "basis": basis, "volatile": volatile, "meta": meta or {}, "parent": parent}


def _year_chain(fmt: str, from_key: str, to_key: str, step: int, first_to: int, floor: int = FLOOR_YEAR, min_days: int = 7) -> Tuple[Dict[str, str], Dict[str, Any]]:
    """The newest window of a chain walked backwards: years [first_to-step+1 .. first_to], as dates (YYYY-01-01..YYYY-12-31) or as years."""
    a = max(floor, first_to - step + 1)
    params = ({from_key: f"{a}-01-01", to_key: f"{first_to}-12-31"} if fmt == "date" else {from_key: str(a), to_key: str(first_to)})
    return params, {"chain": True, "fmt": fmt, "from_key": from_key, "to_key": to_key, "step": step, "floor": floor, "empties": 0, "min_days": min_days}


def company_rows(symbol: str, rank: int, today: date) -> List[Dict[str, Any]]:
    """Every request for one company (both bases where the endpoint depends on the basis)."""
    s, S, y = _p(symbol), symbol.strip().upper(), today.year
    rows: List[Dict[str, Any]] = []
    add = rows.append
    # tier 1: shareholding
    for kind in ("pattern", "summary", "distribution", "declaration"):
        add(_row(1, rank, f"shareholdings:{kind}", f"/shareholdings/{kind}/{s}", {"period": "quarterly"}, S))
    add(_row(1, rank, "shareholdings:ownership-current", f"/shareholdings/ownership-current/{s}", {}, S, volatile=True))
    for b in ("c", "s"):
        # tier 2: statements, segments, notes
        for code in ("pl", "bs", "cf"):
            for period in ("annual", "quarterly"):
                add(_row(2, rank, f"financials:{code}:{period}", f"/financials/{s}", {"statement_type": b, "statement_code": code, "period": period}, S, b))
        add(_row(2, rank, "segment-revenue", f"/segment-revenue/{s}", {"statement_type": b, "statement_code": "pl", "period": "annual"}, S, b))
        for period in ("annual", "quarterly"):
            add(_row(2, rank, f"notes:{period}", f"/notes/{s}", {"statement_type": b, "period": period}, S, b))
        # tier 3: ratios, metrics, basic financials, annual price ratios
        for kind in ("pr", "le", "li", "ef"):
            add(_row(3, rank, f"ratios:{kind}", f"/ratios/{s}", {"statement_type": b, "ratio_type": kind}, S, b))
        for kind in ("gr", "cu", "av"):
            add(_row(3, rank, f"financial-metrics:{kind}", f"/financial-metrics/{s}", {"statement_type": b, "ratio_type": kind}, S, b))
        add(_row(3, rank, "basic-financials", f"/basic-financials/{s}", {"statement_type": b, "statement_code": "pl"}, S, b))
        add(_row(3, rank, "annual-price-ratios", f"/annual-price-ratios/{s}", {"statement_type": b}, S, b))
        # tier 5: daily price ratios, 5-year windows, newest first
        params, meta = _year_chain("year", "from", "to", 5, y)
        add(_row(5, rank, "daily-price-ratios", f"/daily-price-ratios/{s}", {"statement_type": b, **params}, S, b, volatile=True, meta=meta))
    # tier 3: dividends and corporate actions (one wide window; split if refused)
    add(_row(3, rank, "dividend", f"/dividend/{s}", {}, S))
    add(_row(3, rank, "corporate-actions", "/corporate-actions/all", {"symbol": S, "from_date": f"{FLOOR_YEAR}-01-01", "to_date": f"{y + 1}-12-31"}, S,
             volatile=True, meta={"split": True, "fmt": "date", "from_key": "from_date", "to_key": "to_date", "min_days": 31}))
    # tier 4: profile, peers, quote (announcements are copied market-wide, week by week: see market_rows and ANNOUNCEMENTS_RETIRED)
    add(_row(4, rank, "company-profile", f"/company-profile/{s}", {}, S))
    add(_row(4, rank, "peers:sector", f"/peers/{s}", {}, S))
    add(_row(4, rank, "peers:industry", f"/peers/{s}", {"group": "industry"}, S))
    add(_row(4, rank, "quote", "/quote", {"symbol": S}, S, volatile=True))
    # tier 5: daily quotes: from 1990 in one request; if refused, 5-year windows newest first
    add(_row(5, rank, "daily-quotes", f"/daily-quotes/{s}", {"from": str(FLOOR_YEAR), "to": str(y)}, S, volatile=True,
             meta={"split": True, "fmt": "year", "from_key": "from", "to_key": "to", "fallback_chain": 5}))
    return rows


def market_rows(today: date) -> List[Dict[str, Any]]:
    y = today.year
    rows = [_row(0, 0, "stock-symbols", "/stock-symbols", {}, volatile=True),
            _row(0, 0, "index:daily-feed", "/index/market-price/daily-feed", {}, volatile=True),
            _row(0, 0, "quote:market", "/quote", {}, volatile=True)]          # no symbol: the whole market in one answer (screener/listing.py)
    for ep in ("results-calendar", "ipo-calendar"):
        params, meta = _year_chain("date", "from_date", "to_date", 1, y + 1)     # next year too: calendars look ahead
        rows.append(_row(0, 0, ep, f"/{ep}", params, volatile=True, meta=meta))
    # calendar weeks, Monday to Sunday (this week's Sunday may be ahead): the same windows all week, so a new day adds no new request and a new
    # week adds one; the oldest week is the first Monday inside FinEdge's last year
    sunday = today + timedelta(days=6 - today.weekday())
    oldest = today - timedelta(days=YEAR_DAYS - 1)
    first_monday = oldest + timedelta(days=(7 - oldest.weekday()) % 7)
    for ep, path in (("investor-call-transcripts", "/investor-call-transcripts"), ("corp-announcements:market", "/corp-announcements")):
        rows += week_rows(0, 0, ep, path, first_monday, sunday)
    for cat in ("monthly_index", "core_infra"):
        rows.append(_row(0, 0, f"commodity-list:{cat}", "/commodity-list", {"category": cat}, volatile=True))
    return rows


def derived_rows(row: Dict[str, Any], payload: Any, today: date) -> List[Dict[str, Any]]:
    """Requests that can only be planned once another answer is in: each index's history from the daily feed, each commodity from its list."""
    out: List[Dict[str, Any]] = []
    lst = _longest_list(payload) or []
    if row["endpoint"] == "index:daily-feed":
        codes = sorted({str(r.get("index_symbol") or "").strip().upper() for r in lst if isinstance(r, dict)} - {""})
        for code in codes:
            for ep, path in (("index:valuation-historical", "/index/valuation/historical"), ("index:price-historical", "/index/market-price/historical")):
                params, meta = _year_chain("date", "from_date", "to_date", 5, today.year)
                out.append(_row(0, 0, ep, path, {"index_symbol": code, **params}, volatile=True, meta=meta))
    elif row["endpoint"].startswith("commodity-list:"):
        codes = sorted({str(r.get("code") or "") for r in lst if isinstance(r, dict)} - {""})
        for code in codes:
            if re.fullmatch(r"[0-9]{1,12}", code):
                out.append(_row(0, 0, "commodity-price", f"/commodity-price/{code}", {}, volatile=True))
                out.append(_row(0, 0, "commodity-pct-change", f"/commodity-pct-change/{code}", {}, volatile=True))
    return out


def week_rows(tier: int, rank: int, endpoint: str, path: str, start: date, end: date, extra: Optional[Dict[str, Any]] = None,
              symbol: Optional[str] = None, parent: Optional[str] = None) -> List[Dict[str, Any]]:
    """7-day windows (from_date..to_date at most 6 days apart) covering start..end, newest first: what FinEdge accepts for announcements and
    transcripts. No chain and no splitting: a week is the narrowest window."""
    out, b = [], end
    while b >= start:
        a = max(start, b - timedelta(days=WEEK_DAYS - 1))
        out.append(_row(tier, rank, endpoint, path, {**(extra or {}), "from_date": a.isoformat(), "to_date": b.isoformat()}, symbol, volatile=True,
                        meta={"fmt": "date", "from_key": "from_date", "to_key": "to_date", "week": True}, parent=parent))
        b = a - timedelta(days=1)
    return out


WEEKLY_MARKET = ("corp-announcements", "corp-announcements:market", "investor-call-transcripts")
WEEKLY_COVERED = "covered by the market-wide calendar weeks of announcements and transcripts (FinEdge serves 7-day windows within the last year only)"


def _said(err: Optional[str], body: bytes, n: int) -> str:
    """What FinEdge said, for a reason (shown publicly in failedReasons): the key is hidden before the text is cut, so a cut never leaves part of it."""
    return redact(err if err else body[:4096].decode("utf-8", "replace"))[:n]


def limit_kind(text: str) -> Optional[str]:
    """Which of FinEdge's window rules a refusal names: 'week' (at most 7 days) or 'year' (only the last year), else None."""
    t = (text or "").lower()
    if "more than 7 days" in t:
        return "week"
    if "within 1 year" in t:
        return "year"
    return None


def from_floor(endpoint: str) -> Optional[int]:
    """The earliest from year FinEdge accepts for this endpoint: learned from its answers, else _FROM_DEFAULT for the daily series, else None."""
    if endpoint in _FROM_FLOOR:
        return _FROM_FLOOR[endpoint]
    return _FROM_DEFAULT.get(endpoint)


def from_year_refused(text: str) -> bool:
    return FROM_YEAR_TEXT in (text or "").lower()


def next_window(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The next older window of a chain, or None at the floor (the chain's own, or FinEdge's earliest from year for a year-window series)."""
    m, p = row["meta"], dict(row["params"])
    a = int(str(p[m["from_key"]])[:4])
    to = a - 1
    floor = m.get("floor", FLOOR_YEAR)
    if m.get("fmt") == "year" and from_floor(row["endpoint"]):
        floor = max(floor, from_floor(row["endpoint"]) or floor)
    if to < floor:
        return None
    params, _ = _year_chain(m["fmt"], m["from_key"], m["to_key"], m["step"], to, floor, m.get("min_days", 7))
    p.update(params)
    return _row(row["tier"], row["rank"], row["endpoint"], row["path"], p, row.get("symbol"), row.get("basis"), row.get("volatile", False),
                {**m, "empties": m.get("empties", 0)})


def split_window(row: Dict[str, Any]) -> Optional[List[Dict[str, Any]]]:
    """Two halves of a refused window, or None when it cannot be split further."""
    m, p = row["meta"], row["params"]
    fk, tk = m.get("from_key"), m.get("to_key")
    if not fk or fk not in p or tk not in p:
        return None
    if int(m.get("depth", 0)) >= MAX_SPLIT_DEPTH:
        return None
    child_meta = {k: v for k, v in m.items() if k not in ("chain", "fallback_chain", "empties", "refusals")}
    child_meta["split"], child_meta["depth"] = True, int(m.get("depth", 0)) + 1
    if m.get("fmt") == "year":
        a, b = int(p[fk]), int(p[tk])
        if b <= a:
            return None
        mid = (a + b) // 2
        halves = [(str(a), str(mid)), (str(mid + 1), str(b))]
    else:
        a, b = date.fromisoformat(p[fk]), date.fromisoformat(p[tk])
        if (b - a).days < max(2, 2 * int(m.get("min_days", 7))):
            return None
        mid = a + (b - a) / 2
        halves = [(a.isoformat(), mid.isoformat()), ((mid + timedelta(days=1)).isoformat(), b.isoformat())]
    return [_row(row["tier"], row["rank"], row["endpoint"], row["path"], {**p, fk: x, tk: z}, row.get("symbol"), row.get("basis"),
                 row.get("volatile", False), child_meta, parent=row["req_key"]) for x, z in halves]


def fallback_chain(row: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Daily quotes asked from 1990 in one request and refused: 5-year windows, newest first."""
    m, p = row["meta"], row["params"]
    step = int(m.get("fallback_chain") or 0)
    if not step:
        return None
    params, meta = _year_chain(m["fmt"], m["from_key"], m["to_key"], step, int(p[m["to_key"]]))
    return _row(row["tier"], row["rank"], row["endpoint"], row["path"], {**p, **params}, row.get("symbol"), row.get("basis"), row.get("volatile", False),
                meta, parent=row["req_key"])


# ------------------------------------------------------------------------------------------------ reading an answer
LIST_KEYS = ("financials", "ratios", "price_ratios", "price", "prices", "dividend", "dividends", "segment_revenues", "segments", "notes", "ownerships",
             "rows", "peers", "data", "results", "items", "ipos", "calendar", "announcements", "transcripts", "quotes")


def _longest_list(payload: Any) -> Optional[list]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        for k in LIST_KEYS:
            if isinstance(payload.get(k), list):
                return payload[k]
        lists = [v for v in payload.values() if isinstance(v, list)]
        if lists:
            return max(lists, key=len)
    return None


_MON = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}


def _period(v: Any) -> Optional[str]:
    """A period in a sortable form: YYYY-MM-DD, YYYY-MM or YYYY. None for TTM and anything unknown."""
    if v is None or isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        n = int(v)
        if 19000101 <= n <= 21001231:
            return f"{n // 10000:04d}-{n // 100 % 100:02d}-{n % 100:02d}"
        if 1900 <= n <= 2100:
            return f"{n:04d}"
        return None
    s = str(v).strip()
    if not s or s.upper() == "TTM":
        return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.match(r"^(\d{1,2})[-/ ]([A-Za-z]{3})[A-Za-z]*[-/ ](\d{4})", s)
    if m and m.group(2).lower() in _MON:
        return f"{m.group(3)}-{_MON[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = re.match(r"^([A-Za-z]{3})[A-Za-z]*[-' ]+(\d{4})$", s)
    if m and m.group(1).lower() in _MON:
        return f"{m.group(2)}-{_MON[m.group(1).lower()]:02d}"
    m = re.match(r"^(\d{8})$", s)
    if m:
        return _period(int(s))
    m = re.match(r"^(\d{4})$", s)
    return s if m else None


PERIOD_KEYS = ("period_end", "result_date", "quote_date", "date", "announcement_date", "tradetime", "ex_date", "record_date", "year", "header", "period")


def summarise(payload: Any) -> Tuple[Optional[int], Optional[str], Optional[str]]:
    """(rows, first period, last period) of an answer, whatever its shape. rows is None when the shape is unknown."""
    lst = _longest_list(payload)
    periods: List[str] = []
    if isinstance(payload, dict) and isinstance(payload.get("columns"), list):      # shareholding pattern: periods are the columns
        periods += [p for p in (_period(c) for c in payload["columns"]) if p]
    if lst is None:
        if isinstance(payload, dict) and _has_rows(payload):
            for k in PERIOD_KEYS:
                p = _period(payload.get(k))
                if p:
                    periods.append(p)
            return 1, (min(periods) if periods else None), (max(periods) if periods else None)
        return (0 if payload in ({}, [], None) else None), None, None
    for r in lst:
        if isinstance(r, dict):
            for k in PERIOD_KEYS:
                p = _period(r.get(k))
                if p:
                    periods.append(p)
                    break
    return len(lst), (min(periods) if periods else None), (max(periods) if periods else None)


def error_in(payload: Any) -> Optional[str]:
    """A 200 answer that is really an error: a status other than success, or only a message."""
    if isinstance(payload, dict):
        st = payload.get("status")
        if isinstance(st, str) and st.strip().lower() not in ("success", "ok", "true"):
            return f"status {st}: {payload.get('message') or payload.get('error') or ''}".strip()
        if set(payload) and set(payload) <= {"message", "error", "detail", "errors", "status", "code"} and (payload.get("error") or payload.get("message")):
            return str(payload.get("error") or payload.get("message"))[:200]
    return None


# ------------------------------------------------------------------------------------------------ plan building
async def _ranks(conn) -> Dict[str, int]:
    """Larger companies first: by the latest market cap the site holds (Rs crore)."""
    try:
        rows = await conn.fetch("SELECT symbol, max(market_cap) AS mc FROM listing_quotes WHERE market_cap IS NOT NULL GROUP BY symbol ORDER BY mc DESC")
    except Exception:
        return {}
    return {r["symbol"].upper(): i + 1 for i, r in enumerate(rows)}


async def insert_rows(conn, rows: Iterable[Dict[str, Any]]) -> int:
    rows = list(rows)
    if not rows:
        return 0
    n = 0
    for i in range(0, len(rows), 2000):
        part = rows[i:i + 2000]
        n += await conn.fetchval(
            "WITH ins AS (INSERT INTO finedge_plan (req_key, tier, rank, endpoint, path, params, symbol, basis, volatile, meta, parent) "
            "SELECT * FROM unnest($1::text[], $2::smallint[], $3::int[], $4::text[], $5::text[], $6::jsonb[], $7::text[], $8::text[], $9::bool[], $10::jsonb[], $11::text[]) "
            "ON CONFLICT (req_key) DO NOTHING RETURNING 1) SELECT count(*) FROM ins",
            [r["req_key"] for r in part], [r["tier"] for r in part], [r["rank"] for r in part], [r["endpoint"] for r in part], [r["path"] for r in part],
            [json.dumps(r["params"]) for r in part], [r.get("symbol") for r in part], [r.get("basis") for r in part], [bool(r.get("volatile")) for r in part],
            [json.dumps(r.get("meta") or {}) for r in part], [r.get("parent") for r in part])
    return n


async def build_plan(store, client, today: Optional[date] = None) -> Dict[str, Any]:
    """The plan from FinEdge's own company list (the answer is kept as a tier-0 row, so the manifest states the universe)."""
    today = today or datetime.now(IST).date()
    from .dataplatform import PLAN_ENDED
    status, body = await client.get_raw("/stock-symbols", timeout=60)
    if status in PLAN_ENDED:            # the market-wide list refused: the key or the plan (402 or 410 here means the plan, not one endpoint)
        raise KeyRefused(status)
    if status != 200:
        raise FinEdgeError("/stock-symbols", status, redact(body[:200]))
    payload = json.loads(body)
    symbols = payload if isinstance(payload, list) else (payload or {}).get("data") or []
    async with store.pool.acquire() as conn:
        refreshed = await refresh_volatile(conn) if datetime.now(IST) < FINAL_EARLIEST and await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_plan)") else 0
        ranks = await _ranks(conn)
        big = len(ranks) + 1
        market = market_rows(today)
        added = await insert_rows(conn, market)
        planned, seen, batch = len(market), set(), []
        for r in sorted(symbols, key=lambda r: (ranks.get(str(r.get("symbol") or "").upper(), big), str(r.get("symbol") or ""))):
            sym = str(r.get("symbol") or "").strip()
            if not sym or sym.upper() in seen:
                continue
            seen.add(sym.upper())
            batch += company_rows(sym, ranks.get(sym.upper(), big), today)
            if len(seen) % 100 == 0:                     # 100 companies at a time: the whole plan never sits in memory
                added += await insert_rows(conn, batch)
                planned, batch = planned + len(batch), []
        added += await insert_rows(conn, batch)
        planned += len(batch)
        extra = await held_not_listed(conn, seen)            # coverage: companies FinLit holds that FinEdge no longer lists, after every listed one
        batch = [r for sym in extra for r in company_rows(sym, big + 1, today)]
        added += await insert_rows(conn, batch)
        planned += len(batch)
        ss = next(r for r in market if r["endpoint"] == "stock-symbols")
        await store_answer(conn, ss, 200, body, "capture")
        await conn.execute("UPDATE finedge_plan SET state = 'ok', done_at = now(), last_status = 200 WHERE req_key = $1", ss["req_key"])
        from .flows import set_meta
        await set_meta(conn, META_PLAN, {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "companies": len(seen), "heldNotListed": len(extra), "planned": planned,
                                         "added": added, "refreshed": refreshed})
    return {"companies": len(seen), "planned": planned, "added": added, "refreshed": refreshed}


async def refresh_volatile(conn) -> int:
    """The weekly refresh: snapshots (quote, ownership, the index feed, commodity lists) and every window that reached up to the day it was fetched
    (this year's announcements, calendars, corporate actions to next year, the newest price windows) are asked again, so nothing after the capture
    day is missed. Older windows and fixed requests are never asked twice (except by the 1% re-check). The daily series (tier 5) are not refreshed: each
    would add a full new copy every week, and the exchange files already carry the newest days."""
    return int(await conn.fetchval(
        "WITH r AS (UPDATE finedge_plan SET state = 'pending', attempts = 0, next_try_at = now(), recheck = false WHERE state IN ('ok', 'empty') AND volatile AND tier < 5 "
        "AND NOT (endpoint = 'corp-announcements' AND symbol IS NOT NULL) "
        "AND NOT recheck AND (NOT (meta ? 'to_key') OR (params ->> (meta ->> 'to_key')) >= to_char(done_at, CASE WHEN meta ->> 'fmt' = 'year' THEN 'YYYY' ELSE 'YYYY-MM-DD' END)) "
        "RETURNING 1) SELECT count(*) FROM r") or 0)


# ------------------------------------------------------------------------------------------------ storing
def clean_body(body: bytes) -> bytes:
    """An answer exactly as received, except that the key (should the provider ever echo a request URL) never reaches the database."""
    key = _KEY["value"] or os.environ.get("FINEDGE_API_KEY", "")
    if key and key.encode() in body:
        body = body.replace(key.encode(), b"***")
    return _TOKEN_RE.sub(r"\1***", body.decode("latin-1")).encode("latin-1") if b"token=" in body.lower() else body


async def store_answer(conn, row: Dict[str, Any], status: int, body: bytes, via: str, payload: Any = None) -> Dict[str, Any]:
    body = clean_body(body)
    sha = hashlib.sha256(body).hexdigest()
    rows = first = last = None
    if payload is None and status == 200:
        try:
            payload = json.loads(body)
        except ValueError:
            payload = None
    if payload is not None:
        rows, first, last = summarise(payload)
    prev = await conn.fetchval("SELECT sha256 FROM finedge_raw WHERE req_key = $1 ORDER BY fetched_at DESC LIMIT 1", row["req_key"])
    await conn.execute(
        "INSERT INTO finedge_raw (req_key, endpoint, path, params, symbol, basis, http_status, bytes, sha256, body_gz, rows, first_period, last_period, via, "
        "source_host) VALUES ($1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15) ON CONFLICT (req_key, sha256) DO NOTHING",
        row["req_key"], row["endpoint"], row["path"], json.dumps(row["params"]), row.get("symbol"), row.get("basis"), status, len(body), sha,
        gzip.compress(body, 6), rows, first, last, via, _SOURCE["host"])
    return {"sha": sha, "prev": prev, "rows": rows, "first": first, "last": last}


# ------------------------------------------------------------------------------------------------ the run
class PlanUnavailable(Exception):
    pass


class Yielded(Exception):
    """A job in YIELD_TO_JOBS was already running when the run began: no request at all, not even the weekly plan refresh."""


class KeyRefused(Exception):
    def __init__(self, status: int):
        super().__init__(f"FinEdge refused the key (HTTP {status})")
        self.status = status


# 24 Dec 2026 (for #899; the coordinator, after the owner's renewal note: "fetch all the data ... run the jobs now"): the exchange's trading holidays
# this capture paces at the night pace (its own window only: the site's visitor lane, site_first, and every other job's market hours are unchanged).
# Only days held from a source; more can be given without a code change in FINEDGE_CAPTURE_HOLIDAYS (comma-separated YYYY-MM-DD; a value that is not
# a date is ignored). NSE's holiday page refuses automated clients, so the list was not fetched; a day is added here only from a source.
# 27 Dec 2026 (for #899, the coordinator's written OK): NSE's weekday trading holidays of 2027, from its holiday circular of 22 Dec 2026. NSE refuses
# automated clients, so the circular itself was not read; the dates are the ones both published copies give, identical in date, weekday and name:
# ANI's story of 22 Dec 2026 17:02 IST (devdiscourse.com, "NSE releases trading holidays schedule for calendar year 2027") and INDmoney's
# "Stock Market Holidays 2027" (22 Dec 2026). Both name ten weekday holidays and nine on a Saturday or Sunday (6 Mar, 1 May, 15 Aug, 4 Sep,
# 2 Oct, 9 Oct, 30 Oct, 14 Nov, 25 Dec 2027: no weekday is lost). The tenth weekday, Fri 29 Oct 2027 (Diwali Laxmi Pujan), is left out on
# purpose: both copies say a Muhurat trading session is held that day, so a file may come, and a day that is not sure stays a session (a missing
# session warns, which is the safe side).
EXCHANGE_HOLIDAYS = frozenset({
    date(2026, 12, 25),                                                     # Christmas
    date(2027, 1, 26),                                                      # Republic Day (Tue)
    date(2027, 3, 10),                                                      # Id-ul-Fitr / Ramzan Eid (Wed)
    date(2027, 3, 22),                                                      # Holi (Mon)
    date(2027, 3, 26),                                                      # Good Friday (Fri)
    date(2027, 4, 14),                                                      # Dr. Baba Saheb Ambedkar Jayanti (Wed)
    date(2027, 4, 15),                                                      # Shri Ram Navami (Thu)
    date(2027, 4, 19),                                                      # Shri Mahavir Jayanti (Mon)
    date(2027, 5, 17),                                                      # Bakri Id (Mon)
    date(2027, 6, 16),                                                      # Muharram (Wed)
})
EXCHANGE_HOLIDAYS_SOURCE = ("Christmas (25 Dec) is an NSE trading holiday every year (NSE's annual holiday circular); the 2027 weekday holidays are "
                            "NSE's circular of 22 Dec 2026 as two published copies give it (ANI via devdiscourse, INDmoney), 29 Oct 2027 left a session "
                            "for its Muhurat trading; the list was not fetched (NSE refuses automated clients); further dates go in "
                            "FINEDGE_CAPTURE_HOLIDAYS")


def exchange_holidays() -> frozenset:
    """EXCHANGE_HOLIDAYS plus any valid date in FINEDGE_CAPTURE_HOLIDAYS. Pure apart from the environment: tested."""
    extra = set()
    for part in (os.getenv("FINEDGE_CAPTURE_HOLIDAYS") or "").split(","):
        try:
            extra.add(date.fromisoformat(part.strip()))
        except ValueError:
            continue
    return EXCHANGE_HOLIDAYS | frozenset(extra)


def market_hours(now: Optional[datetime] = None) -> bool:
    """09:00-16:00 IST on weekdays that are not an exchange holiday (exchange_holidays). A holiday not in the list is paced as a market day: slower,
    never faster."""
    t = (now or datetime.now(IST)).astimezone(IST)
    return t.weekday() < 5 and t.date() not in exchange_holidays() and MARKET_FROM <= (t.hour, t.minute) < MARKET_TO


def pace(now: Optional[datetime] = None, throttled: bool = False, recent: int = 0) -> float:
    """Seconds between the starts of two requests, asked before every call: 2.0 in market hours, else 0.5, or 1.0 once FinEdge has throttled this run.
    `recent` throttles in the last 5 minutes back it off further (seen live 30 Nov 2026: 15 throttles in a run at 1 a second while another job also
    asked FinEdge): 1, 2, 4, then 8 seconds, never faster than the rule above; 5 minutes without one and it is back."""
    base = INTERVAL_MARKET_S if market_hours(now) else INTERVAL_THROTTLED_S if throttled else INTERVAL_S
    if recent >= 1:
        return max(base, min(BACKOFF_MAX_S, INTERVAL_THROTTLED_S * 2 ** (recent - 1)))
    return base


def overlap(now: Optional[datetime] = None, throttled: bool = False, cap: int = MAX_INFLIGHT, recent: int = 0) -> int:
    """How many requests may be in flight at once (seen live 30 Nov 2026: 4 at once in market hours drew 17 throttles in one run). In market hours 1
    (one every 2 seconds, each answer about 1.8 s, so one at a time keeps that pace); once FinEdge has throttled the run, 2 (enough for 1 a second);
    otherwise `cap` (4). Two throttles in the last 5 minutes: 1."""
    if market_hours(now) or recent >= 2:
        return 1
    return min(2, cap) if throttled else cap


def run_minutes(now: Optional[datetime] = None, day: float = DAY_MINUTES, night: float = NIGHT_MINUTES) -> float:
    """A run's own time box (owner, 1 Dec 2026): `night` (50) minutes whenever it starts outside market hours, at night, in the evening and at weekends,
    ending by 09:00 IST on a weekday morning; `day` (25) minutes in market hours (09:00-16:00 IST on weekdays)."""
    t = (now or datetime.now(IST)).astimezone(IST)
    if market_hours(t):
        return day
    if t.weekday() < 5 and t.date() not in exchange_holidays() and (t.hour, t.minute) < MARKET_FROM:
        to_open = (MARKET_FROM[0] * 60 + MARKET_FROM[1]) - (t.hour * 60 + t.minute)
        return max(1.0, min(night, to_open - 1))
    return night


SLOW_SETTLE_S = 10.0    # the requests already in flight when a slowdown starts may come back throttled too: one event, not three


def next_slow(now: float, slow_until: float, slow_s: float, slow_started: float = float("-inf")) -> Tuple[float, float, float]:
    """After a throttle: (slow until, slow period, when it started). The run keeps to at most 1 a second for SLOW_FIRST_S; a throttle that comes back
    inside that time (after the slowdown has taken effect) doubles it (5, 10, 20 minutes, never more); one after it has passed starts again at 5."""
    if now < slow_until and slow_s:
        if now - slow_started < SLOW_SETTLE_S:
            return slow_until, slow_s, slow_started          # the same event (answers of requests already in flight)
        s = min(SLOW_MAX_S, slow_s * 2)
        return now + s, s, now
    return now + SLOW_FIRST_S, SLOW_FIRST_S, now


def limit_message(body: Any, status: Optional[int] = 429) -> Optional[str]:
    """FinEdge's words when the account's DAILY limit is reached (a day word and a limit word, on a 429, 402 or 403), else None. A per-second
    throttle ("API rate limit exceeded", "Too many requests") is not one. Never the key: the text is redacted and cut."""
    if status not in LIMIT_STATUSES:
        return None
    try:
        text = (body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body or ""))[:2000]
    except Exception:
        return None
    return redact(text[:200]).strip() if LIMIT_DAY_RE.search(text) and LIMIT_WORD_RE.search(text) else None


LIVE_BACKOFF_S = 60.0   # a throttle while a live FinEdge call is in flight: the capture waits a minute so the live calls go first (#899, 22 Dec 2026)


async def site_first(client, deadline: float, clock, sleep) -> float:
    """Owner, 1 Dec 2026: the capture never delays FinLit's own live FinEdge calls.

    22 Dec 2026 (for #899, the coordinator's option 3): the capture had made no call since 21 Dec 00:41 UTC. It held for a whole run while a visitor
    waited on a report (the bulk loader's flag), and with a steady stream of on-demand builds that flag never dropped. With the client's live_check
    (finedge.live_in_flight: the live FinEdge calls actually on the wire, marked by the visitor lane) the capture now gives way per request: no
    capture request is sent while a live call is in flight; it waits for that call to finish (each mark ends at the call's own deadline at the
    latest) and then sends one. A live call never queues behind the capture, and builds with no call on the wire no longer stop it. Without
    live_check (older callers, tests) the former hold on yield_to applies. Returns the seconds held."""
    check = getattr(client, "live_check", None)
    if check is not None:
        held0 = clock()
        while clock() < deadline:
            try:
                n, _first = await check()
            except Exception:   # the marks cannot be read (Redis down): fail safe, hold as if a live call were in flight
                n = 1
            if not n:
                break
            await sleep(0.25)
        return clock() - held0
    if getattr(client, "yield_to", None) is None:
        return 0.0
    held, t0 = 0.0, clock()
    while clock() < deadline:
        try:
            if not await client.yield_to():
                break
        except Exception:   # nosec B110 - cannot tell: the shared helper's rule applies
            await client._yield_to_visitor()
            break
        await sleep(0.25)
    held = clock() - t0
    return held


def wire_live(client, redis) -> None:
    """#899 (22 Dec 2026): the capture client as the worker sets it up: it no longer holds on the bulk loader's flag (yield_to) and gives way per
    request to the live FinEdge calls actually in flight (finedge.live_in_flight over LIVE_SET, which the visitor lane marks)."""
    from .finedge import live_in_flight
    client.yield_to = None
    client.live_check = lambda: live_in_flight(redis)


async def _live_now(client) -> bool:
    """True when the client's live_check says a live FinEdge call is in flight now (False without live_check, or when it cannot tell)."""
    check = getattr(client, "live_check", None)
    if check is None:
        return False
    try:
        return bool((await check())[0])
    except Exception:   # cannot tell (Redis down): fail safe, back off as if a live call were in flight
        return True


def limit_alert(meta: Optional[Dict[str, Any]], now: Optional[datetime] = None) -> Optional[Tuple[str, str, str]]:
    """The admin alert while FinEdge's daily limit stopped the capture (in the last 24 hours): (key, subject, body), else None."""
    if not meta or not meta.get("at"):
        return None
    if meta.get("day") != (now or datetime.now(timezone.utc)).astimezone(IST).date().isoformat():
        return None                                           # a new IST day: the capture works again
    return ("finedge:limit", "FinEdge's daily limit is reached: the FinEdge capture stopped",
            f"FinEdge answered HTTP {meta.get('status')} with a limit message at {meta['at']} ({meta.get('message', '')[:160]}). The capture stopped at once "
            "and starts again on the next IST day. Visitors are not affected beyond FinEdge's own limit. /api/jobs/finedge-capture shows each day's calls.")


def calls_per_hour() -> float:
    """Requests the job makes in an average hour of the week at the planned pace: 35 market hours at 0.5 a second working 25 of every 30 minutes, the
    other 133 hours at 2 a second working 50 of every 55 (owner, 1 Dec 2026). Throttles slow this down; the estimate does not know about them."""
    market_h = 5 * ((MARKET_TO[0] * 60 + MARKET_TO[1]) - (MARKET_FROM[0] * 60 + MARKET_FROM[1])) / 60
    off_h = 168 - market_h
    per_week = 3600 * (market_h * DUTY_DAY / INTERVAL_MARKET_S + off_h * DUTY_NIGHT / INTERVAL_S)
    return per_week / 168


async def apply_plan_changes(conn, today: date) -> int:
    """Once a run: the plan follows what FinEdge accepts. Company-by-company announcement requests still waiting are closed (empty, with the reason),
    because the market-wide weekly requests below cover every company; the market-wide rows of today's plan are added if missing."""
    # once only: requests that failed on FinEdge's 7-day or 1-year rule before those rules were known are asked again, so the rules above decide
    await conn.execute(
        "UPDATE finedge_plan SET state = 'pending', attempts = 0, next_try_at = now(), done_at = NULL, meta = meta || '{\"rules\": 1}'::jsonb "
        "WHERE state = 'failed' AND NOT (meta ? 'rules') AND (reason ILIKE '%more than 7 days%' OR reason ILIKE '%within 1 year%')")
    # a request whose answer is already held (put back by an earlier weekly refresh) goes back to ok; only the never-answered ones are closed
    retired = int(await conn.fetchval(
        "WITH r AS (UPDATE finedge_plan p SET state = CASE WHEN p.done_at IS NOT NULL AND EXISTS (SELECT 1 FROM finedge_raw w WHERE w.req_key = p.req_key "
        "AND w.http_status = 200) THEN 'ok' ELSE 'empty' END, done_at = coalesce(p.done_at, now()), "
        "reason = CASE WHEN p.done_at IS NOT NULL AND EXISTS (SELECT 1 FROM finedge_raw w WHERE w.req_key = p.req_key AND w.http_status = 200) "
        "THEN p.reason ELSE $1 END WHERE p.tier = 4 AND p.endpoint = 'corp-announcements' AND p.symbol IS NOT NULL AND p.state = 'pending' "
        "RETURNING p.state) SELECT count(*) FILTER (WHERE state = 'empty') FROM r", ANNOUNCEMENTS_RETIRED) or 0)
    await insert_rows(conn, market_rows(today))
    return retired


async def give_up_killed(conn) -> int:
    """Once a run, before the queue: a request the run was killed in the middle of (out of memory, a stall) MAX_ATTEMPTS times is failed with that
    reason; a re-check row in the same position simply goes back to ok (its answer is already held)."""
    await conn.execute("UPDATE finedge_plan SET state = 'ok', recheck = false, attempts = 0 WHERE state = 'pending' AND recheck AND attempts >= $1", MAX_ATTEMPTS)
    return int(await conn.fetchval(
        "WITH f AS (UPDATE finedge_plan SET state = 'failed', done_at = now(), reason = $1 WHERE state = 'pending' AND NOT recheck AND attempts >= $2 "
        "AND next_try_at <= now() RETURNING 1) SELECT count(*) FROM f", f"the run stopped during this request {MAX_ATTEMPTS} times", MAX_ATTEMPTS) or 0)


# ------------------------------------------------------------------------------------------------ the verification set first (owner, 3 Dec 2026)
VERIFY_INDEX = "NIFTY500"
VERIFY_ENDPOINTS = ("ratios:pr", "ratios:le", "ratios:li", "ratios:ef", "basic-financials", "financial-metrics:gr", "annual-price-ratios",
                    "peers:sector", "peers:industry")
VERIFY_BANK_INDEX = "NIFTYBANK"


async def mark_verification(conn, now: Optional[datetime] = None) -> Dict[str, int]:
    """Owner, 3 Dec 2026: the platform's NIFTY 500 verification set is captured first: VERIFY_ENDPOINTS of every NIFTY 500 company (both bases)
    and the statements (financials:*) of its banks and lenders (FinLit's own isBank, or NIFTY Bank). They get lane 0. 22 Dec 2026 (for #899, the
    coordinator: whatever is not captured by FinEdge's end must be the least valuable): every other request of a NIFTY 500 company or of a
    company a member follows or has opened (user_companies) lane 1; the rest lane 2.
    Nothing is skipped or removed and the tiers stay as they are: only the order in which pending requests are asked changes (lane, then tier,
    then rank). Without the index list (NSE's file not loaded) nothing is marked and the order is the tiers' own. Returns the set's counts.
    From FINAL_PRICES_FROM the final pass's re-checks of FINAL_PRICES get lane -1, ahead of everything (17 Dec 2026)
    except the requests the operator asked for again (meta `reask`), which keep REASK_LANE until they are answered (23 Dec 2026), and, behind
    those, the pruned companies' statements, shareholding and daily prices (AT_RISK_LANE, 23 Dec 2026)."""
    prices = (now or datetime.now(IST)) >= FINAL_PRICES_FROM
    banks = await conn.fetch(
        "SELECT DISTINCT upper(symbol) AS s FROM snapshots WHERE section = 'summary' AND (body::jsonb #>> '{dataQuality,isBank}') = 'true' "
        "UNION SELECT upper(symbol) FROM index_members WHERE index_code = $1", VERIFY_BANK_INDEX)
    await conn.execute(
        "WITH n AS (SELECT upper(symbol) AS s FROM index_members WHERE index_code = $1), "
        "gone AS (SELECT DISTINCT upper(f.symbol) AS s FROM seo_facts f WHERE NOT EXISTS (SELECT 1 FROM snapshots x WHERE upper(x.symbol) = upper(f.symbol))), "
        "want AS (SELECT p.req_key, CASE WHEN p.state = 'pending' AND p.meta ? 'reask' THEN $6::int "
        "WHEN p.state = 'pending' AND p.symbol IN (SELECT s FROM gone) AND p.endpoint LIKE ANY($8::text[]) THEN $7::int WHEN $4 AND p.state = 'pending' AND p.recheck AND p.meta ? 'final' AND p.endpoint = ANY($5::text[]) THEN -1 "
        "WHEN p.symbol IN (SELECT s FROM n) AND (p.endpoint = ANY($2::text[]) OR "
        "(p.endpoint LIKE 'financials:%' AND p.symbol = ANY($3::text[]))) THEN 0 "
        "WHEN p.symbol IN (SELECT s FROM n) OR p.symbol IN (SELECT upper(symbol) FROM user_companies) THEN (CASE WHEN p.state = 'pending' AND p.recheck THEN $9::int ELSE 1 END) "
        "ELSE (CASE WHEN p.state = 'pending' AND p.recheck THEN $10::int ELSE 2 END) END AS lane FROM finedge_plan p) "
        "UPDATE finedge_plan p SET lane = w.lane FROM want w WHERE w.req_key = p.req_key AND p.lane IS DISTINCT FROM w.lane",
        VERIFY_INDEX, list(VERIFY_ENDPOINTS), [r["s"] for r in banks], prices, list(FINAL_PRICES), REASK_LANE, AT_RISK_LANE, list(AT_RISK_ENDPOINTS),
        RECHECK_LANE_FOLLOWED, RECHECK_LANE)
    r = await conn.fetchrow("SELECT count(*) AS planned, count(*) FILTER (WHERE state = 'pending') AS pending, "
                            "count(*) FILTER (WHERE state IN ('ok', 'empty')) AS done FROM finedge_plan WHERE lane = 0")
    return {"planned": int(r["planned"]), "pending": int(r["pending"]), "done": int(r["done"])}


async def _claim(conn, skip: Optional[List[str]] = None) -> Optional[Dict[str, Any]]:
    """The next request due. `skip`: path prefixes of datasets in platform mode, never claimed (they stay pending, with the reason in the run's
    summary, and are captured again if the dataset goes back to FinEdge)."""
    r = await conn.fetchrow(
        "UPDATE finedge_plan SET next_try_at = now() + $1::interval, attempts = attempts + 1 WHERE req_key = ("
        "SELECT req_key FROM finedge_plan WHERE state = 'pending' AND next_try_at <= now() AND NOT (path LIKE ANY($2::text[])) "
        "ORDER BY lane, tier, rank, req_key FOR UPDATE SKIP LOCKED LIMIT 1) "
        "RETURNING req_key, tier, rank, endpoint, path, params, symbol, basis, volatile, meta, attempts, recheck",
        LEASE, list(skip or []))
    if not r:
        return None
    d = dict(r)
    d["params"] = json.loads(d["params"]) if isinstance(d["params"], str) else d["params"]
    d["meta"] = json.loads(d["meta"]) if isinstance(d["meta"], str) else (d["meta"] or {})
    return d


async def _finish(conn, row: Dict[str, Any], state: str, status: Optional[int], reason: Optional[str]) -> None:
    await conn.execute("UPDATE finedge_plan SET state = $2, last_status = $3, reason = $4, done_at = now(), recheck = false, meta = meta - 'reask' WHERE req_key = $1",
                       row["req_key"], state, status, (redact(reason)[:300] if reason else None))


async def recheck_answer(conn, row: Dict[str, Any], status: Optional[int], body: bytes, stats: Dict[str, Any]) -> str:
    """The weekly re-check: the answer is stored (as a new version if it changed) and compared; the request keeps its state (ok) whatever comes back."""
    final = bool((row.get("meta") or {}).get("final"))
    if status == 200:
        got = await store_answer(conn, row, status, body, "final" if final else "recheck")
        result = "recheck_same" if got["prev"] == got["sha"] else "recheck_changed"
    else:
        result = "recheck_unanswered"
    if final:                                  # the final pass keeps its own counts (META_FINAL), not the weekly re-check's
        await _add_final_counts(conn, result.replace("recheck_", ""))
        stats["final_" + result.replace("recheck_", "")] = stats.get("final_" + result.replace("recheck_", ""), 0) + 1
    else:
        stats[result] += 1
    await conn.execute("UPDATE finedge_plan SET state = 'ok', recheck = false, attempts = 0, meta = meta - 'reask', done_at = CASE WHEN $2 THEN now() ELSE done_at END "
                       "WHERE req_key = $1", row["req_key"], final and status == 200)
    return result


async def handle(conn, row: Dict[str, Any], status: int, body: bytes, today: date, stats: Dict[str, Any]) -> str:
    """Store one answer and decide what happens to its row (and what to ask next). Returns the row's new state."""
    if row.get("recheck"):
        return await recheck_answer(conn, row, status, body, stats)
    via = "capture"
    payload, err = None, None
    if status == 200:
        try:
            payload = json.loads(body) if body else None
        except ValueError:
            err = "the answer was not JSON"
        err = err or error_in(payload)
    meta = row["meta"] or {}
    refused = (400 <= status < 500 and status not in (401, 403, 404, 429)) or (status == 200 and err is not None)
    rule = limit_kind(err or body[:300].decode("utf-8", "replace")) if refused else None
    fk, tk = meta.get("from_key"), meta.get("to_key")
    if rule and meta.get("fmt") == "date" and fk in row["params"] and tk in row["params"]:
        a, b = date.fromisoformat(row["params"][fk][:10]), date.fromisoformat(row["params"][tk][:10])
        if status != 200 or body:
            await store_answer(conn, row, status, body, via)
        oldest = today - timedelta(days=YEAR_DAYS - 1)
        if rule == "week" and row["endpoint"] in WEEKLY_MARKET and not meta.get("week"):
            # an older yearly window of announcements or transcripts: the market-wide calendar weeks already cover its last-year part, so weeks
            # counted from its own dates would only overlap them (and older than a year FinEdge does not serve)
            await _finish(conn, row, "empty", status, WEEKLY_COVERED)
            stats["empty"] += 1
            return "empty"
        if rule == "year" and b < oldest:                             # entirely older than FinEdge keeps: the walk back ends here
            await _finish(conn, row, "empty", status, "older than FinEdge keeps for this request (it serves the last year only)")
            stats["empty"] += 1
            return "empty"
        if rule == "year" and a < oldest:            # partly inside the last year: ask for that part only
            more, why = [_row(row["tier"], row["rank"], row["endpoint"], row["path"], {**row["params"], fk: oldest.isoformat()}, row.get("symbol"),
                              row.get("basis"), True, {k: v for k, v in meta.items() if k not in ("chain", "empties", "refusals")}, parent=row["req_key"])], \
                "asked again for its part inside the last year"
        elif rule == "week" and not meta.get("week") and b >= oldest:  # wider than a week: the same days in 7-day windows (never older than a year)
            more, why = week_rows(row["tier"], row["rank"], row["endpoint"], row["path"], max(a, oldest), b,
                                  {k: v for k, v in row["params"].items() if k not in (fk, tk)}, row.get("symbol"), row["req_key"]), "asked again in 7-day windows"
        else:
            more, why = [], None
        if more and why:
            await insert_rows(conn, more)
            await _finish(conn, row, "split", status, f"FinEdge: {_said(err, body, 120)}; {why}")
            stats["split"] += 1
            return "split"
        # otherwise (a week refused as wider than a week, or a window inside the last year refused as older): the usual handling below
    if refused and meta.get("fmt") == "year" and fk in row["params"] and tk in row["params"] and from_year_refused(err or body[:300].decode("utf-8", "replace")):
        return await _from_year(conn, row, status, body, err, stats)
    if refused and (meta.get("split") or meta.get("chain") or meta.get("fallback_chain")):
        more = fallback_chain(row) if meta.get("fallback_chain") else None
        halves = [more] if more else split_window(row)
        if halves:
            if status != 200 or body:
                await store_answer(conn, row, status, body, via)
            await insert_rows(conn, halves)
            refusals = int(meta.get("refusals", 0)) + 1
            if meta.get("chain") and refusals < MAX_REFUSALS:      # a window refused again and again: the endpoint does not take it, stop walking back
                nxt = next_window({**row, "meta": {**meta, "empties": meta.get("empties", 0), "refusals": refusals}})
                if nxt:
                    await insert_rows(conn, [nxt])
            reason = f"HTTP {status}: {_said(err, body, 160)}; asked again in narrower windows"
            await _finish(conn, row, "split", status, reason)
            stats["split"] += 1
            return "split"
    if status == 404 or (status == 200 and err is None):
        got = await store_answer(conn, row, status, body, via, payload)
        empty = status == 404 or not _has_rows(payload) or got["rows"] == 0
        state = "empty" if empty else "ok"
        reason = ("404 not found" if status == 404 else "answered with no rows") if empty else None
        await _finish(conn, row, state, status, reason)
        stats[state] += 1
        if meta.get("chain"):
            empties = meta.get("empties", 0) + 1 if empty else 0
            if empties < 2:
                nxt = next_window({**row, "meta": {**meta, "empties": empties, "refusals": 0}})
                if nxt:
                    await insert_rows(conn, [nxt])
        if state == "ok":
            extra = derived_rows(row, payload, today)
            if extra:
                stats["derived"] += await insert_rows(conn, extra)
        return state
    # anything else is a failure of this request (a refused fixed request, or an error answer)
    if status or body:
        await store_answer(conn, row, status, body, via)
    reason = f"HTTP {status}: {_said(err, body, 160)}"
    await _finish(conn, row, "failed", status, reason)
    stats["failed"] += 1
    return "failed"


def _from_child(row: Dict[str, Any], start: int) -> Dict[str, Any]:
    """The same request from FinEdge's earliest from year on: one request, never halved, never walked further back."""
    m = row["meta"] or {}
    child_meta = {k: v for k, v in m.items() if k not in ("chain", "fallback_chain", "empties", "refusals", "split", "depth", "throttles")}
    child_meta["fromyear"] = start
    return _row(row["tier"], row["rank"], row["endpoint"], row["path"], {**row["params"], m["from_key"]: str(start)}, row.get("symbol"), row.get("basis"),
                row.get("volatile", False), child_meta, parent=row["req_key"])


async def _from_year(conn, row: Dict[str, Any], status: int, body: bytes, err: Optional[str], stats: Dict[str, Any]) -> str:
    """FinEdge refused the window's from year ("invalid from year", 13 Dec 2026): that year is older than the series it serves. The window is asked
    again once, from FinEdge's earliest from year to the same end (no halving, no older window); a window that ends before that year is empty,
    beyond FinEdge's history, not a failure. The next run learns the floor from the answers held (learn_from_floors)."""
    m = row["meta"]
    a, b = int(str(row["params"][m["from_key"]])[:4]), int(str(row["params"][m["to_key"]])[:4])
    floor = max(a + 1, from_floor(row["endpoint"]) or a + 1)
    if status != 200 or body:
        await store_answer(conn, row, status, body, "capture")
    if m.get("pricegap") and a == b:           # asked again because FinEdge holds an earlier year (finedge_ask_again.py): not "beyond its history"
        await _finish(conn, row, "empty", status, f"HTTP {status}: {_said(err, body, 80)}; {REFUSED_AGAIN}")
        stats["empty"] += 1
        return "empty"
    if floor > b:
        await _finish(conn, row, "empty", status, BEYOND_HISTORY.format(floor=floor))
        stats["empty"] += 1
        return "empty"
    await insert_rows(conn, [_from_child(row, floor)])
    await _finish(conn, row, "split", status, f"HTTP {status}: {_said(err, body, 80)}; asked again from {floor}, FinEdge's earliest year for it")
    stats["split"] += 1
    return "split"


PLAN_TIERS = list(range(0, 10))             # every tier, so the (tier, endpoint, basis, state) index serves the per-endpoint statements below
REPLAN_BUDGET_S = 480.0                     # the re-plan's share of one run; the rest of the run captures, and the next run carries on


def _yr(params: Dict[str, Any], key: Optional[str]) -> Optional[int]:
    v = str((params or {}).get(key or "", ""))
    return int(v) if re.fullmatch(r"[0-9]{4}", v) else None


def _js(v: Any) -> Any:
    return json.loads(v) if isinstance(v, str) else (v or {})


async def learn_from_floors(conn) -> Dict[str, int]:
    """The daily series' earliest accepted from year, from FinEdge's own answers held in the plan: the highest from year it refused with
    "invalid from year" BELOW the oldest from year it ever answered with data (state ok), plus one (an answer with no rows proves nothing about
    where the history starts). So no from year under the floor was ever accepted, and a refusal of a newer year for one company (should FinEdge
    refuse by company) never moves the floor for all: that request walks on by itself (_from_year). Sets _FROM_FLOOR for the run and returns it.
    13 Dec 2026: one statement over the whole plan passed the job's 120 s command timeout live, so each endpoint is read by its own statements
    through the (tier, endpoint, basis, state) index, and the comparison is done here."""
    found: Dict[str, int] = {}
    for ep in DAILY_ENDPOINTS:
        refused = [_yr(_js(r["params"]), _js(r["meta"]).get("from_key")) for r in await conn.fetch(
            "SELECT params, meta FROM finedge_plan WHERE tier = ANY($1::int[]) AND endpoint = $2 AND state IN ('failed', 'split') "
            "AND reason ILIKE '%' || $3 || '%'", PLAN_TIERS, ep, FROM_YEAR_TEXT)]
        accepted = [_yr(_js(r["params"]), _js(r["meta"]).get("from_key")) for r in await conn.fetch(
            "SELECT params, meta FROM finedge_plan WHERE tier = ANY($1::int[]) AND endpoint = $2 AND state = 'ok' AND last_status = 200 "
            "AND meta ->> 'fmt' = 'year'", PLAN_TIERS, ep)]
        oldest = min([a for a in accepted if a is not None], default=None)
        below = [a for a in refused if a is not None and (oldest is None or a < oldest)]
        if below:
            found[ep] = max(below) + 1
    _FROM_FLOOR.clear()
    _FROM_FLOOR.update(found)
    return dict(_FROM_FLOOR)


async def replan_from_year(conn, budget_s: float = REPLAN_BUDGET_S, clock=time.monotonic, out: Optional[Dict[str, int]] = None) -> Dict[str, int]:
    """Once a run, after learn_from_floors: requests that failed with "invalid from year" (the old code halved such a window down to single years and
    failed each) and requests still waiting whose window starts before FinEdge's earliest from year are planned again by the rule of _from_year:
    a window that ends before that year is closed as empty, beyond FinEdge's history (no call); one that reaches into it is asked from that year
    (one request). Nothing stored is removed: the refusals FinEdge gave stay in finedge_raw. Returns the counts (also kept in `out` as it goes,
    so a timeout keeps what was done; "left" is true when the time budget ended first and the next run carries on).
    The daily series always use from_floor (learned, else DAILY_FROM_YEAR), the floor next_window and _from_year use: live on 13 Dec 2026 no floor
    was learned and nothing was planned again. Every statement is short and served by an index (the job's 120 s command timeout)."""
    out = out if out is not None else {}
    out.setdefault("beyond", 0)
    out.setdefault("reasked", 0)
    start = clock()
    floors = {ep: from_floor(ep) for ep in set(_FROM_FLOOR) | set(DAILY_ENDPOINTS)}
    for ep, floor in sorted((e, f) for e, f in floors.items() if f):
        skip: List[str] = []
        for state in ("failed", "pending"):
            while True:
                if clock() - start >= budget_s:
                    out["left"] = 1
                    return out
                if state == "failed":
                    rows = await conn.fetch(
                        "SELECT req_key, tier, rank, endpoint, path, params, symbol, basis, volatile, meta FROM finedge_plan "
                        "WHERE tier = ANY($1::int[]) AND endpoint = $2 AND state = 'failed' AND reason ILIKE '%' || $3 || '%' "
                        "AND NOT (req_key = ANY($4::text[])) LIMIT $5", PLAN_TIERS, ep, FROM_YEAR_TEXT, skip, REPLAN_BATCH)
                else:
                    rows = await conn.fetch(
                        "SELECT req_key, tier, rank, endpoint, path, params, symbol, basis, volatile, meta FROM finedge_plan "
                        "WHERE tier = ANY($1::int[]) AND endpoint = $2 AND state = 'pending' AND NOT recheck AND meta ->> 'fmt' = 'year'AND NOT (meta ? 'reask') "
                        "AND (params ->> (meta ->> 'from_key')) ~ '^[0-9]{4}$' AND (params ->> (meta ->> 'from_key')) < $3 "
                        "AND NOT (req_key = ANY($4::text[])) LIMIT $5", PLAN_TIERS, ep, str(floor), skip, REPLAN_BATCH)
                if not rows:
                    break
                beyond: List[str] = []
                for r in rows:
                    d = dict(r)
                    d["params"], d["meta"] = _js(d["params"]), _js(d["meta"])
                    m = d["meta"]
                    a, b = _yr(d["params"], m.get("from_key")), _yr(d["params"], m.get("to_key"))
                    if m.get("fmt") != "year" or a is None or b is None:
                        skip.append(d["req_key"])               # not a year window: left as it is
                    elif b < floor:
                        beyond.append(d["req_key"])
                    elif a >= floor:            # refused although it starts at the learned year: asked once more by itself, the refusal rule then walks on
                        skip.append(d["req_key"])
                        if state == "failed" and not m.get("fromyear_retry"):
                            await conn.execute("UPDATE finedge_plan SET state = 'pending', attempts = 0, next_try_at = now(), done_at = NULL, "
                                               "meta = meta || '{\"fromyear_retry\": 1}'::jsonb WHERE req_key = $1", d["req_key"])
                            out["reasked"] += 1
                    else:
                        await insert_rows(conn, [_from_child(d, floor)])
                        await conn.execute("UPDATE finedge_plan SET state = 'split', done_at = coalesce(done_at, now()), recheck = false, reason = $2 "
                                           "WHERE req_key = $1", d["req_key"],
                                           f"planned again from {floor}, FinEdge's earliest from year for {ep} (it refuses older ones with 'invalid from year')")
                        out["reasked"] += 1
                if beyond:
                    out["beyond"] += int(await conn.fetchval(
                        "WITH u AS (UPDATE finedge_plan SET state = 'empty', done_at = now(), reason = $2, recheck = false "
                        "WHERE req_key = ANY($1::text[]) AND state IN ('failed', 'pending') RETURNING 1) SELECT count(*) FROM u",
                        beyond, BEYOND_HISTORY.format(floor=floor)) or 0)
    out.pop("left", None)
    return out


async def refill_from_gap(conn) -> Dict[str, int]:
    """Once per learned floor below CLAMPED_FROM (13 Dec 2026): before the learning ran live, every daily series stopped at 2018, so a request whose
    from year FinEdge refused was asked again from 2018 or closed as beyond FinEdge's history, and a chain stopped at its window from 2018. For
    daily-quotes (served from 2013) that left 2013-2017 unasked for the companies walked in that time. Each such request gets the missing years
    asked: the cut window's years from the floor to 2017 as one request, and a chain that stopped at 2018 its next window. Inserted by request
    key, so nothing is asked twice; nothing stored is touched. Short statements through the (tier, endpoint, basis, state) index."""
    from .flows import get_meta, set_meta
    done = await get_meta(conn, META_GAP) or {}
    out: Dict[str, int] = {}
    for ep in DAILY_ENDPOINTS:
        floor = from_floor(ep)
        if not floor or floor >= CLAMPED_FROM or done.get(ep) == floor:
            continue
        new: List[Dict[str, Any]] = []
        for state in ("split", "empty", "ok"):
            rows = await conn.fetch(
                "SELECT req_key, tier, rank, endpoint, path, params, symbol, basis, volatile, meta, reason FROM finedge_plan "
                "WHERE tier = ANY($1::int[]) AND endpoint = $2 AND state = $3 AND meta ->> 'fmt' = 'year' "
                "AND (reason ILIKE '%from ' || $4 || '%' OR (meta ? 'chain' AND params ->> (meta ->> 'from_key') = $4))",
                PLAN_TIERS, ep, state, str(CLAMPED_FROM))
            for r in rows:
                d = dict(r)
                d["params"], d["meta"] = _js(d["params"]), _js(d["meta"])
                m = d["meta"]
                a, b = _yr(d["params"], m.get("from_key")), _yr(d["params"], m.get("to_key"))
                if a is None or b is None:
                    continue
                if f"from {CLAMPED_FROM}" in (d["reason"] or ""):
                    lo, hi = max(a, floor), min(b, CLAMPED_FROM - 1)
                    if lo <= hi:
                        meta = {k: v for k, v in m.items() if k not in ("chain", "fallback_chain", "empties", "refusals", "split", "depth", "throttles")}
                        new.append(_row(d["tier"], d["rank"], ep, d["path"], {**d["params"], m["from_key"]: str(lo), m["to_key"]: str(hi)}, d.get("symbol"),
                                        d.get("basis"), d.get("volatile", False), {**meta, "fromyear": lo, "gap": CLAMPED_FROM}, parent=d["req_key"]))
                elif m.get("chain") and a == CLAMPED_FROM and state in ("ok", "empty"):
                    nxt = next_window(d)
                    if nxt:
                        new.append(nxt)
        out[ep] = await insert_rows(conn, new)
        done[ep] = floor
        await set_meta(conn, META_GAP, done)
    return out


async def _retry_later(conn, row: Dict[str, Any], reason: str, stats: Dict[str, Any]) -> None:
    """A network failure or a 5xx: asked again later; failed with its reason after MAX_ATTEMPTS. A re-check is simply counted as unanswered."""
    if row.get("recheck"):
        await recheck_answer(conn, row, None, b"", stats)
        return
    if row["attempts"] >= MAX_ATTEMPTS:
        await _finish(conn, row, "failed", None, f"{reason} ({row['attempts']} tries)")
        stats["failed"] += 1
    else:
        await conn.execute("UPDATE finedge_plan SET next_try_at = now() + $2::interval, reason = $3 WHERE req_key = $1",
                           row["req_key"], timedelta(minutes=10 * row["attempts"]), redact(reason)[:300])
        stats["retry_later"] += 1


async def _throttled(conn, row: Dict[str, Any], status: int, stats: Dict[str, Any]) -> None:
    """A throttle: back in the queue for 15 minutes, not counted as a try. A request answered "busy" MAX_THROTTLES times is failed with that reason
    (an endpoint that is simply broken must not keep the job busy for ever); a re-check row goes back to ok."""
    n = int((row.get("meta") or {}).get("throttles", 0)) + 1
    if n >= MAX_THROTTLES:
        if row.get("recheck"):
            await recheck_answer(conn, row, None, b"", stats)
        else:
            await _finish(conn, row, "failed", status, f"HTTP {status} (busy) {n} times in a row")
            stats["failed"] += 1
        return
    await conn.execute("UPDATE finedge_plan SET attempts = greatest(attempts - 1, 0), next_try_at = now() + $2::interval, "
                       "meta = jsonb_set(meta, '{throttles}', to_jsonb($3::int)) WHERE req_key = $1", row["req_key"], THROTTLE_REQUEUE, n)


async def _undo_claim(conn, row: Dict[str, Any], later: timedelta) -> None:
    await conn.execute("UPDATE finedge_plan SET attempts = greatest(attempts - 1, 0), next_try_at = now() + $2::interval WHERE req_key = $1",
                       row["req_key"], later)


async def start_recheck(conn, now: datetime) -> Optional[int]:
    """Once a week: about 1% of the finished, unchanging requests go back in the queue to be fetched again and compared."""
    from .flows import get_meta, set_meta
    last = await get_meta(conn, META_RECHECK)
    at = datetime.fromisoformat(last["at"]) if last and last.get("at") else None
    if now >= FINAL_EARLIEST:                         # the final pass takes its place: nothing is added that the days left cannot hold
        return None
    if at and now - at < RECHECK_EVERY:
        return None
    ok = await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'ok' AND NOT volatile")
    if not ok and await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_plan WHERE state = 'pending' AND NOT recheck)"):
        return None                                   # nothing finished yet: the re-check waits for the first answers
    n = max(1, int(ok * RECHECK_SHARE)) if ok else 0
    picked = int(await conn.fetchval(
        "WITH p AS (SELECT req_key FROM finedge_plan WHERE state = 'ok' AND NOT volatile AND NOT (path LIKE ANY($2::text[])) ORDER BY random() LIMIT $1), "
        "u AS (UPDATE finedge_plan f SET state = 'pending', recheck = true, attempts = 0, next_try_at = now() FROM p WHERE f.req_key = p.req_key RETURNING 1) "
        "SELECT count(*) FROM u", n, _skip_prefixes(await platform_skips(conn))) or 0)
    previous = {k: last.get(k) for k in ("at", "picked", "same", "changed", "unanswered")} if last else None
    await set_meta(conn, META_RECHECK, {"at": now.isoformat(timespec="seconds"), "picked": picked, "same": 0, "changed": 0, "unanswered": 0, "previous": previous})
    return picked


async def _add_final_counts(conn, what: str) -> None:
    from .flows import get_meta, set_meta
    m = await get_meta(conn, META_FINAL) or {}
    m[what] = int(m.get(what) or 0) + 1
    m["lastAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    await set_meta(conn, META_FINAL, m)


async def final_pass_room(conn, now: datetime) -> int:
    """How many more requests fit before CAPTURE_STOPS_AT: the calls of an average day (the last 7 finished IST days in META_DAILY, a day without a
    run counting as 0; the planned pace when nothing was measured) times the days left, FINAL_ROOM of it, less what is already waiting."""
    from .flows import get_meta
    m, today = await get_meta(conn, META_DAILY) or {}, now.astimezone(IST).date()
    days = [(today - timedelta(days=i)).isoformat() for i in range(1, 8)]
    a_day = sum(int((m.get(d) or {}).get("calls") or 0) for d in days) / 7 if any(d in m for d in days) else calls_per_hour() * 24
    left = max(0.0, (CAPTURE_STOPS_AT - now).total_seconds() / 86400)
    return int(a_day * left * FINAL_ROOM) - int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending'") or 0)


async def start_final_pass(conn, now: datetime, skip: Optional[List[str]] = None) -> Optional[int]:
    """Once before FinEdge's end: from FINAL_EARLIEST, as soon as no request is left to capture (or at FINAL_LATEST in any case), the ok answers that
    can still change are put back in the queue as re-checks: everything except a window that ended before this year (an old window does not
    change), but only as many as fit before the end (final_pass_room), the prices first, then the order of the queue. With no room it is not
    recorded, and the next run looks again. A pass of an earlier end date (15 Dec 2026) does not count as this one; its counts are kept under
    `previous`. Returns how many, or None when not due."""
    from .flows import get_meta, set_meta
    last = await get_meta(conn, META_FINAL)
    if now < FINAL_EARLIEST or (last and datetime.fromisoformat(last["at"]) >= FINAL_EARLIEST):
        return None
    waiting = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_plan WHERE state = 'pending' AND NOT recheck AND NOT (path LIKE ANY($1::text[])))",
                                  list(skip or []))
    if waiting and now < FINAL_LATEST:
        return None
    room = await final_pass_room(conn, now)
    if room <= 0:
        return None
    year = str(now.astimezone(IST).year)
    keys = [r["req_key"] for r in await conn.fetch(
        "SELECT req_key FROM finedge_plan WHERE state = 'ok' AND NOT recheck AND NOT (path LIKE ANY($1::text[])) "
        "AND (NOT (meta ? 'to_key') OR NOT (params ? (meta ->> 'to_key')) OR left(params ->> (meta ->> 'to_key'), 4) >= $2) "
        "ORDER BY (endpoint = ANY($3::text[])) DESC, lane, tier, rank, req_key", list(skip or []), year, list(FINAL_PRICES))]
    wanted, keys = len(keys), keys[:room]
    n = 0
    for i in range(0, len(keys), REPLAN_BATCH):          # in batches: each statement short (the job's 120 s command timeout)
        n += int(await conn.fetchval(
            "WITH u AS (UPDATE finedge_plan SET state = 'pending', recheck = true, attempts = 0, next_try_at = now(), meta = meta || '{\"final\": 1}'::jsonb "
            "WHERE req_key = ANY($1::text[]) AND state = 'ok' AND NOT recheck RETURNING 1) SELECT count(*) FROM u", keys[i:i + REPLAN_BATCH]) or 0)
    await set_meta(conn, META_FINAL, {"at": now.isoformat(timespec="seconds"), "picked": n, "same": 0, "changed": 0, "unanswered": 0,
                                      "leftOut": wanted - len(keys), "startedWithCaptureLeft": bool(waiting),
                                      "previous": {k: last.get(k) for k in ("at", "picked", "same", "changed", "unanswered")} if last else None})
    return n


async def plan_classifications(conn, today: date) -> int:
    """Coverage (13 Dec 2026): the website's classification search (site-api, /stock-search with group sector or industry and the exact name)
    is planned for every sector and industry name in the company profiles held (tier 4). Weekly with the plan; the answers are market-wide."""
    from .flows import get_meta, set_meta
    last = await get_meta(conn, META_CLASSIFY)
    if last and datetime.now(timezone.utc) - datetime.fromisoformat(last["at"]) < PLAN_EVERY:
        return 0
    names: Dict[str, set] = {"sector": set(), "industry": set()}
    keys = [r["req_key"] for r in await conn.fetch("SELECT req_key FROM finedge_plan WHERE endpoint = 'company-profile' AND state = 'ok'")]
    bodies: List[Any] = []
    for i in range(0, len(keys), 500):        # by request key (finedge_raw's unique index), never a scan of the answers table
        bodies += await conn.fetch("SELECT DISTINCT ON (req_key) body_gz FROM finedge_raw WHERE req_key = ANY($1::text[]) AND http_status = 200 "
                                   "ORDER BY req_key, fetched_at DESC", keys[i:i + 500])
    for r in bodies:
        try:
            p = json.loads(gzip.decompress(r["body_gz"]))
        except (ValueError, OSError):
            continue
        p = p[0] if isinstance(p, list) and p else p
        if isinstance(p, dict):
            for g in names:
                v = str(p.get(g) or "").strip()
                if v and len(v) <= 120:
                    names[g].add(v)
    rows = [_row(4, 0, f"stock-search:{g}", "/stock-search", {"group": g, "value": v}, volatile=True) for g in names for v in sorted(names[g])]
    added = await insert_rows(conn, rows)
    await set_meta(conn, META_CLASSIFY, {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "sector": len(names["sector"]),
                                         "industry": len(names["industry"]), "added": added})
    return added


async def held_not_listed(conn, listed: Iterable[str]) -> List[str]:
    """Coverage (13 Dec 2026): companies FinLit holds a report for that are not in FinEdge's /stock-symbols list today (delisted, renamed,
    suspended): their requests are planned too, after every listed company, so whatever FinEdge still gives for them is kept."""
    have = {s.upper() for s in listed}
    try:
        rows = await conn.fetch("SELECT DISTINCT upper(symbol) AS s FROM snapshots WHERE section = 'summary'")
    except Exception:   # nosec B110 - no snapshots table (a bare test database): nothing to add
        return []
    return sorted(r["s"] for r in rows if r["s"] and r["s"] not in have and re.fullmatch(r"[A-Z0-9&._-]{1,30}", r["s"]))


async def _add_recheck_counts(conn, same: int, changed: int, unanswered: int = 0) -> None:
    if not (same or changed or unanswered):
        return
    from .flows import get_meta, set_meta
    m = await get_meta(conn, META_RECHECK) or {}
    m["same"], m["changed"] = int(m.get("same") or 0) + same, int(m.get("changed") or 0) + changed
    m["unanswered"] = int(m.get("unanswered") or 0) + unanswered
    await set_meta(conn, META_RECHECK, m)


async def report(conn) -> Dict[str, Any]:
    """The completeness report: per tier, endpoint and basis, how many requests are planned, ok, empty, failed, split and pending; bytes stored;
    the time left at the current pace; the main failure reasons; how deep each endpoint goes."""
    rows = await conn.fetch("SELECT tier, endpoint, coalesce(basis, '-') AS basis, state, count(*) AS n FROM finedge_plan GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3")
    table: Dict[str, Dict[str, int]] = {}
    totals = {"planned": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0}
    tiers: Dict[int, Dict[str, int]] = {}
    for r in rows:
        k = f"{r['tier']}|{r['endpoint']}|{r['basis']}"
        t = table.setdefault(k, {"planned": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0})
        t[r["state"]] += r["n"]
        t["planned"] += r["n"]
        totals[r["state"]] += r["n"]
        totals["planned"] += r["n"]
        tt = tiers.setdefault(r["tier"], {"planned": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0})
        tt[r["state"]] += r["n"]
        tt["planned"] += r["n"]
    stored = await conn.fetchrow("SELECT count(*) AS answers, coalesce(sum(bytes), 0) AS raw_bytes, pg_total_relation_size('finedge_raw') AS stored_bytes FROM finedge_raw")
    last_answer = await conn.fetchval("SELECT max(done_at) FROM finedge_plan WHERE state = 'ok'")   # shows it plainly if the capture goes quiet (prism first)
    reasons = await conn.fetch("SELECT left(reason, 120) AS reason, count(*) AS n FROM finedge_plan WHERE state = 'failed' GROUP BY 1 ORDER BY 2 DESC LIMIT 8")
    vrows = await conn.fetch("SELECT endpoint, state, count(*) AS n FROM finedge_plan WHERE lane = 0 GROUP BY 1, 2")
    verification = {"planned": 0, "pending": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "byEndpoint": {}}
    for r in vrows:
        verification["planned"] += r["n"]
        verification[r["state"]] = verification.get(r["state"], 0) + r["n"]
        e = verification["byEndpoint"].setdefault(r["endpoint"], {"planned": 0, "pending": 0})
        e["planned"] += r["n"]
        e["pending"] += r["n"] if r["state"] == "pending" else 0
    depth = await conn.fetch("SELECT endpoint, min(first_period) AS first, max(last_period) AS last FROM finedge_raw WHERE first_period IS NOT NULL GROUP BY 1 ORDER BY 1")
    planned_eta = totals["pending"] / calls_per_hour()   # at the planned pace; requests planned so far
    from .flows import get_meta
    runs = ((await get_meta(conn, META_RATE)) or {}).get("runs") or []
    # each run's calls against what the planned pace for its time of day would have made in the same seconds: the share the runs really reach
    # (throttles, slow answers, visitors first), applied to the planned week, so a market-hours run and a night run count alike
    runs = [r for r in runs if r.get("expected")]
    calls, expected = sum(r["calls"] for r in runs), sum(r["expected"] for r in runs)
    observed = calls / expected * calls_per_hour() if expected else None    # requests an hour, as the latest runs really went
    secs = (totals["pending"] / observed if observed else planned_eta) * 3600
    try:
        comp = await completeness(conn, table)
    except (asyncio.TimeoutError, TimeoutError):        # never a reason to lose the run's summary
        comp = None
    progress = await progress_line(conn, totals["pending"])
    return {"totals": totals, "tiers": {str(k): v for k, v in sorted(tiers.items())}, "byEndpoint": table, "completeness": comp,
            "answers": stored["answers"], "rawBytes": int(stored["raw_bytes"]), "storedBytes": int(stored["stored_bytes"]),
            "etaHours": round(secs / 3600, 1), "etaPlannedHours": round(planned_eta, 1), "observedPerHour": round(observed) if observed else None,
            "rateRuns": len(runs), "failedReasons": [dict(r) for r in reasons], "verification": verification,
            "lastAnswerAt": last_answer.isoformat(timespec="seconds") if last_answer else None,
            "depth": {r["endpoint"]: {"first": r["first"], "last": r["last"]} for r in depth}, "progress": progress}


async def progress_line(conn, pending: int, now: Optional[datetime] = None) -> Dict[str, Any]:
    """22 Dec 2026 (for #899, the coordinator): the requests pending, the requests finished in the last hour, and the finish projected at that rate,
    against the end of FinEdge's access (jobs.registry.FINEDGE_ENDS). No request finished in the last hour: no projection."""
    from .jobs.registry import FINEDGE_ENDS as ENDS
    now = now or datetime.now(timezone.utc)
    done = int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE done_at > $1 AND state <> 'pending'", now - timedelta(hours=1)) or 0)
    ends = datetime.fromisoformat(ENDS)
    finish = now + timedelta(hours=pending / done) if done and pending else (now if not pending else None)
    return {"pending": pending, "doneLastHour": done, "projectedFinish": finish.isoformat(timespec="minutes") if finish else None,
            "finedgeEnds": ends.isoformat(), "hoursLeft": round((ends - now).total_seconds() / 3600, 1),
            "onTrack": (finish <= ends) if finish else None}


def _reason_kind(state: str, reason: Optional[str]) -> str:
    """A short, stable name for why a request is empty, failed or split (the completeness report groups by it)."""
    r = (reason or "").lower()
    if state == "empty":
        if "beyond finedge's history" in r or "older than finedge keeps" in r:
            return "out of range (FinEdge's history does not go back that far)"
        if REFUSED_AGAIN.lower() in r:
            return "refused twice, although an earlier year is held"
        if r.startswith("covered by") or "copied market-wide" in r:
            return "covered by another request"
        if "404" in r:
            return "404: FinEdge has no such item"
        return "answered with no rows" if "no rows" in r else (reason or "empty")[:80]
    if state == "split":
        if "earliest" in r or "planned again from" in r:
            return "asked again from FinEdge's earliest year"
        if "7-day" in r or "last year" in r:
            return "asked again in FinEdge's window rules"
        return "asked again in narrower windows"
    return (reason or state)[:100]


async def completeness(conn, table: Optional[Dict[str, Dict[str, int]]] = None) -> Dict[str, Any]:
    """The completeness report (13 Dec 2026): per endpoint, planned, captured (ok), empty, failed, split and pending, why each empty, failed or split
    request is so, and the newest answer's fetched_at; per tier the same reasons; and `complete`, true only when nothing is pending and nothing
    failed (an empty request is FinEdge having nothing, or out of range proven by FinEdge's own refusal). The final pass's progress too."""
    from .flows import get_meta
    rows = await conn.fetch("SELECT tier, endpoint, state, reason, count(*) AS n FROM finedge_plan WHERE state IN ('empty', 'failed', 'split') "
                            "GROUP BY 1, 2, 3, 4")
    # the newest answer per endpoint from the plan (done_at is set when an answer is stored, the final pass included): a scan of finedge_raw
    # (about 1 GB) every run is too slow on the busy server
    newest = {r["endpoint"]: r["at"] for r in await conn.fetch("SELECT endpoint, max(done_at) AS at FROM finedge_plan WHERE state IN ('ok', 'empty') GROUP BY 1")}
    if table is None:
        table = {}
        for r in await conn.fetch("SELECT tier, endpoint, coalesce(basis, '-') AS basis, state, count(*) AS n FROM finedge_plan GROUP BY 1, 2, 3, 4"):
            t = table.setdefault(f"{r['tier']}|{r['endpoint']}|{r['basis']}", {"planned": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0})
            t[r["state"]] += r["n"]
            t["planned"] += r["n"]
    eps: Dict[str, Dict[str, Any]] = {}
    for k, v in table.items():
        tier, ep, _ = k.split("|", 2)
        e = eps.setdefault(ep, {"tier": int(tier), "planned": 0, "captured": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0, "why": {}})
        for x, y in (("planned", "planned"), ("captured", "ok"), ("empty", "empty"), ("failed", "failed"), ("split", "split"), ("pending", "pending")):
            e[x] += int(v.get(y, 0))
    by_tier: Dict[str, Dict[str, Dict[str, int]]] = {}
    for r in rows:
        kind = _reason_kind(r["state"], r["reason"])
        e = eps.setdefault(r["endpoint"], {"tier": int(r["tier"]), "planned": 0, "captured": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0, "why": {}})
        w = e["why"].setdefault(r["state"], {})
        w[kind] = w.get(kind, 0) + int(r["n"])
        t = by_tier.setdefault(str(r["tier"]), {}).setdefault(r["state"], {})
        t[kind] = t.get(kind, 0) + int(r["n"])
    # a final-pass or weekly re-check is pending but already holds its answer (17 Dec 2026: the page showed quote and company-profile as
    # 0 captured while they were being refreshed): counted as captured, and as refreshing, never as left to capture
    for r in await conn.fetch("SELECT endpoint, count(*) AS n FROM finedge_plan WHERE state = 'pending' AND recheck GROUP BY 1"):
        e = eps.get(r["endpoint"])
        if e is not None:
            n = min(int(r["n"]), e["pending"])
            e["captured"] += n
            e["pending"] -= n
            e["refreshing"] = n
    for ep, e in eps.items():
        e.setdefault("refreshing", 0)
        at = newest.get(ep)
        e["newestFetchedAt"] = at.isoformat(timespec="seconds") if at else None
        e["complete"] = e["pending"] == 0 and e["failed"] == 0
    pending = sum(e["pending"] for e in eps.values())
    failed = sum(e["failed"] for e in eps.values())
    out_of_range = sum(n for e in eps.values() for k, n in (e["why"].get("empty") or {}).items() if k.startswith("out of range"))
    fp = await get_meta(conn, META_FINAL)
    final = None
    if fp:
        left = int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE recheck AND meta ? 'final' AND state = 'pending'") or 0)
        final = {**{k: fp.get(k) for k in ("at", "picked", "same", "changed", "unanswered", "lastAt")}, "left": left}
    return {"complete": bool(eps) and pending == 0 and failed == 0, "pending": pending, "failed": failed, "emptyOutOfRange": out_of_range,
            "refreshing": sum(e["refreshing"] for e in eps.values()), "finalPricesFrom": FINAL_PRICES_FROM.isoformat(),
            "endpoints": dict(sorted(eps.items(), key=lambda kv: (kv[1]["tier"], kv[0]))), "byTier": dict(sorted(by_tier.items())),
            "finalPass": final, "finalPassFrom": FINAL_EARLIEST.isoformat(), "finalPassLatest": FINAL_LATEST.isoformat(), "finedgeEnds": FINEDGE_ENDS.isoformat(),
            "rule": "complete = nothing left to capture and nothing failed (a re-check being refreshed already holds its answer: captured, and "
                    "counted in refreshing); an empty request is FinEdge having nothing (404 or no rows), covered by another request, or out of range "
                    "proven by FinEdge's own refusal"}


async def record_day(conn, stats: Dict[str, Any], seconds: float, now: datetime) -> None:
    """Adds one run to its IST day (META_DAILY, the last 14 days kept): calls, throttles, pauses, runs and working seconds, for the morning report. A
    run that crossed midnight IST is shared between the two days by its time on each."""
    from .flows import get_meta, set_meta
    m = await get_meta(conn, META_DAILY) or {}
    end = now.astimezone(IST)
    start = end - timedelta(seconds=max(seconds, 0))
    parts = [(end.date(), 1.0)]
    if start.date() != end.date() and seconds > 0:
        before = (datetime.combine(end.date(), datetime.min.time(), IST) - start).total_seconds() / seconds
        parts = [(start.date(), before), (end.date(), 1.0 - before)]
    for day, share in parts:
        key = day.isoformat()
        d = m.get(key) or {"calls": 0, "throttled": 0, "pauses": 0, "runs": 0, "seconds": 0, "heldForSite": 0}
        d.update(calls=d["calls"] + round(int(stats.get("calls", 0)) * share), throttled=d["throttled"] + round(int(stats.get("throttled", 0)) * share),
                 pauses=d["pauses"] + round(int(stats.get("pauses", 0)) * share), runs=d["runs"] + (1 if day == end.date() else 0),
                 seconds=d["seconds"] + int(seconds * share), heldForSite=round(d.get("heldForSite", 0) + float(stats.get("heldForSite", 0)) * share, 1))
        m[key] = d
    await set_meta(conn, META_DAILY, {k: m[k] for k in sorted(m)[-14:]})


def daily_report(m: Optional[Dict[str, Any]], now: Optional[datetime] = None) -> List[Dict[str, Any]]:
    """Each IST day: real calls and throttles an hour of the clock (24 hours, or the hours so far today) and an hour of work."""
    now = (now or datetime.now(timezone.utc)).astimezone(IST)
    out = []
    for day, d in sorted((m or {}).items(), reverse=True):
        hours = 24.0 if day != now.date().isoformat() else max(now.hour + now.minute / 60, 0.25)
        work = d["seconds"] / 3600 or None
        out.append({"day": day, "calls": d["calls"], "throttles": d["throttled"], "pauses": d["pauses"], "runs": d["runs"],
                    "callsPerHour": round(d["calls"] / hours), "throttlesPerHour": round(d["throttled"] / hours, 1),
                    "callsPerWorkingHour": round(d["calls"] / work) if work else None, "workingHours": round(work, 1) if work else 0,
                    "heldForSiteSeconds": d.get("heldForSite", 0)})
    return out


async def record_rate(conn, calls: int, seconds: float, now: datetime, start: Optional[datetime] = None) -> None:
    """Keeps the calls and working seconds of the latest RATE_RUNS runs, with the calls the planned pace for that time of day would have made
    (`expected`, from the pace at the start and at the end): the measured pace behind the time-left estimate."""
    if seconds < 60 or calls <= 0:
        return
    start = start or now
    expected = seconds / ((pace(start) + pace(now)) / 2)
    from .flows import get_meta, set_meta
    m = await get_meta(conn, META_RATE) or {}
    runs = (m.get("runs") or [])[-(RATE_RUNS - 1):] + [{"calls": int(calls), "seconds": round(seconds), "expected": round(expected),
                                                     "at": now.isoformat(timespec="minutes")}]
    await set_meta(conn, META_RATE, {"runs": runs})


def _disk_pct() -> Optional[float]:
    from .jobs.resources import disk_percent
    return disk_percent("/")


# 22 Dec 2026 (for #899): the time of the latest request sent, for the supervisor (Job.progress_key): a capture pass that sends nothing for ten
# minutes gives the memory up to a run-alone or late job waiting for it. Written at most every PROGRESS_EVERY_S; a failure here never stops a request.
PROGRESS_KEY = "finedge:capture:last_request"
PROGRESS_EVERY_S = 30.0


async def note_request(client, now: Optional[float] = None) -> None:
    redis = getattr(client, "progress_redis", None)
    if redis is None:
        return
    now = time.time() if now is None else now
    if now - getattr(client, "_progress_at", float("-inf")) < PROGRESS_EVERY_S:
        return
    client._progress_at = now
    try:
        await redis.set(PROGRESS_KEY, f"{now:.0f}", ex=86400)
    except Exception:   # nosec B110 - the mark is advisory: the supervisor treats an unreadable mark as working
        pass


async def _fetch(client, row: Dict[str, Any]) -> Tuple[Dict[str, Any], Optional[int], bytes, Optional[Exception]]:
    await note_request(client)
    try:
        status, body = await client.get_raw(row["path"], row["params"], timeout=60)
        return row, status, body, None
    except asyncio.CancelledError:
        raise
    except Exception as exc:          # any failure of one request (network, decoding) is that request's problem: asked again later
        return row, None, b"", exc


async def _work(store, client, today: date, stats: Dict[str, Any], deadline: float, clock, sleep, interval: Optional[float], disk, inflight: int,
                now_ist, busy=None, skip: Optional[List[str]] = None) -> str:
    tasks: set = set()
    try:
        return await _work_loop(store, client, today, stats, deadline, clock, sleep, interval, disk, inflight, now_ist, tasks, busy, skip)
    finally:                           # never leave a request running after the run ends (an unexpected error, a cancel): cancel and wait for it
        for t in tasks:
            t.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)


async def _work_loop(store, client, today: date, stats: Dict[str, Any], deadline: float, clock, sleep, interval: Optional[float], disk, inflight: int,
                     now_ist, tasks: set, busy=None, skip: Optional[List[str]] = None) -> str:
    """The queue, paced: a new request starts no sooner than pace() after the previous start (asked before every start, so a run crossing 09:00 or
    16:00 IST switches), with at most overlap() requests in flight (1 in market hours, 2 once throttled, else `inflight`). Answers are stored one
    at a time as they come. A 429/503 caps the pace at 1 a second for 5 minutes (a throttle inside that time doubles it: 10, then 20 minutes; owner,
    1 Dec 2026), and each throttle in the last 5 minutes backs it off
    further (1, 2, 4, 8 s; one at a time from the second); 5 in 5 minutes pause it 10 minutes (no new start, the ones in flight finish), after which
    the run carries on at one every 2 seconds or slower, one at a time. A refused key: nothing new starts, the ones in flight finish, then the run ends."""
    throttles: List[float] = []
    throttled_run, pause_due, refused, limited = False, False, None, None
    slow_until, slow_s, slow_started = float("-inf"), 0.0, float("-inf")
    last_disk, last_busy, next_start = -1e9, -1e9, clock()
    claim_more, stop = True, "time is up; the next run carries on"
    drained = False                    # the queue had nothing due: ask again only after an answer in flight is stored (it may plan new requests)
    while True:
        now = clock()
        throttles = [x for x in throttles if now - x < THROTTLE_WINDOW_S]
        recent = len(throttles) + (2 if stats["pauses"] else 0)   # after a pause the run never goes back to the pace that drew 5 throttles
        slow = now < slow_until                                   # after a throttle: 1 a second for the slow period (5, 10, 20 minutes), then the planned pace
        limit = inflight if interval is not None else overlap(now_ist(), slow, inflight, recent)   # `interval`: tests only
        starting = claim_more and refused is None and limited is None and not pause_due and now < deadline
        if starting and now - last_disk >= 60:
            pct, last_disk = disk(), now
            if pct is not None and pct >= DISK_STOP_PCT:
                stop, claim_more, starting = f"disk {pct}% full (stops at {DISK_STOP_PCT:.0f}%)", False, False
        if starting and skip is not None and now - last_busy >= BUSY_CHECK_S:
            async with store.pool.acquire() as conn:          # a dataset switched to the platform mid-run is not captured from then on
                skip[:] = _skip_prefixes(await platform_skips(conn))
        if starting and busy is not None and now - last_busy >= BUSY_CHECK_S:
            last_busy = now
            try:
                other = await busy()
            except Exception as exc:                   # the check itself failed (the database blinked): carry on, ask again in 30 s
                log.warning("could not check whether prism is running: %s", redact(exc)[:200])
                other = None
            if other:                                  # prism started: nothing new starts, the ones in flight finish, the run ends and frees the lane
                stop, claim_more, starting = yield_reason(other), False, False
                stats["yielded"] = other
        if starting and not drained and len(tasks) < limit and now >= next_start:
            held = await site_first(client, deadline, clock, sleep)   # the site's own FinEdge calls always go first; the pace counts from when this request goes out
            if held:
                stats["heldForSite"] = round(stats.get("heldForSite", 0) + held, 1)
                if clock() >= deadline:
                    continue
            async with store.pool.acquire() as conn:
                row = await _claim(conn, skip)
            if row is None:
                if tasks:
                    drained = True
                else:
                    claim_more, stop = False, "queue empty"
            else:
                stats["calls"] += 1
                sent = clock()
                tasks.add(asyncio.ensure_future(_fetch(client, row)))
                next_start = sent + (interval if interval is not None else pace(now_ist(), slow, recent))   # `interval`: tests only
                continue
        if not tasks:
            if refused is not None:
                stats["throttledRun"] = throttled_run
                raise KeyRefused(refused)
            if limited is not None:
                stats["throttledRun"] = throttled_run
                return limited
            if pause_due:                                  # 5 throttles in 5 minutes: the run waits 10 minutes, then carries on
                pause_due = False
                await sleep(THROTTLE_PAUSE_S)
                next_start = clock()
                continue
            if not claim_more or now >= deadline:
                stats["throttledRun"] = throttled_run
                return stop if not claim_more else "time is up; the next run carries on"
            await sleep(max(0.0, next_start - now))
            continue
        wait_for = max(0.0, next_start - now) if starting and not drained and len(tasks) < limit else None
        done, _ = await asyncio.wait(tasks, timeout=wait_for, return_when=asyncio.FIRST_COMPLETED)
        drained = drained and not done
        for t in done:
            tasks.discard(t)
            row, status, body, exc = t.result()
            before = (stats["recheck_same"], stats["recheck_changed"], stats["recheck_unanswered"])
            said = limit_message(body, status) if exc is None and status is not None else None
            if exc is not None:
                async with store.pool.acquire() as conn:
                    await _retry_later(conn, row, f"network: {redact(exc)}", stats)
            elif said:                                     # FinEdge's daily limit: stop at once (nothing new starts), alert, wait for the next IST day
                async with store.pool.acquire() as conn:
                    await _undo_claim(conn, row, timedelta(0))
                    from .flows import set_meta
                    await set_meta(conn, META_LIMIT, {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status, "message": said,
                                                      "day": datetime.now(IST).date().isoformat()})
                stats["dailyLimit"] = status
                if limited is None:
                    limited = f"FinEdge says its daily limit is reached (HTTP {status}): the capture stopped at once and starts again on the next IST day"
                    claim_more, stop = False, limited
            elif status in (401, 403):
                async with store.pool.acquire() as conn:
                    await _undo_claim(conn, row, timedelta(0))
                refused = refused or status
            elif status in (429, 503):
                stats["throttled"] += 1
                throttled_run = True
                tnow = clock()
                throttles = [x for x in throttles if tnow - x < THROTTLE_WINDOW_S] + [tnow]
                slow_until, slow_s, slow_started = next_slow(tnow, slow_until, slow_s, slow_started)
                stats["slowMinutes"] = max(stats.get("slowMinutes", 0), round(slow_s / 60))
                next_start = max(next_start, tnow + (INTERVAL_THROTTLED_S if interval is not None else pace(now_ist(), True, len(throttles) + (2 if stats["pauses"] else 0))))
                if await _live_now(client):        # #899: a throttle while visitors are served: a minute's wait, the live calls go first
                    next_start = max(next_start, tnow + LIVE_BACKOFF_S)
                    stats["liveBackoffs"] = stats.get("liveBackoffs", 0) + 1
                async with store.pool.acquire() as conn:
                    await _throttled(conn, row, status, stats)
                if len(throttles) >= THROTTLE_BURST:
                    stats["pauses"] += 1
                    throttles = []
                    if tnow + THROTTLE_PAUSE_S >= deadline:
                        stop, claim_more = "FinEdge asked us to slow down 5 times in 5 minutes; the next run carries on", False
                    else:
                        pause_due = True
            elif status >= 500:
                async with store.pool.acquire() as conn:
                    await _retry_later(conn, row, f"HTTP {status}", stats)
            else:
                async with store.pool.acquire() as conn, conn.transaction():
                    await handle(conn, row, status, body, today, stats)
            after = (stats["recheck_same"], stats["recheck_changed"], stats["recheck_unanswered"])
            if after != before:
                async with store.pool.acquire() as conn:
                    await _add_recheck_counts(conn, *(a - b for a, b in zip(after, before)))


async def run(store, client, max_minutes: float = 25.0, today: Optional[date] = None, clock=time.monotonic, sleep=asyncio.sleep,
              interval: Optional[float] = None, disk=_disk_pct, inflight: Optional[int] = None, now_ist=None, busy=None) -> Dict[str, Any]:
    """One time-boxed run: build or refresh the plan when due, start the weekly re-check when due, then work the queue until the time is up,
    the queue is empty, the disk is 85% full (DISK_STOP_PCT) or the key is refused. Writes the summary to flows_meta (finedge-capture:last). The export is its own
    job (export-finedge-capture), so a long export never eats this run's time box."""
    from .flows import get_meta, set_meta
    install_redaction(client.settings.finedge_api_key or "")
    from .finedge import PACE_MAX_BOUNDED
    client.pace_max = min(getattr(client, "pace_max", PACE_MAX_BOUNDED), PACE_MAX_BOUNDED)   # a time-boxed run: a throttle never holds a request past 2 s here
    if getattr(client, "progress_redis", None) is None:   # #899: the time of each request sent, for the supervisor (note_request, Job.progress_key)
        client.progress_redis = getattr(store, "redis", None)
    client.routed = False                       # Part 13: FinEdge itself, never the data source modes
    host = finedge_host(client)
    now_ist = now_ist or (lambda: datetime.now(IST))
    started_ist = now_ist()
    to_stop = (CAPTURE_STOPS_AT - started_ist).total_seconds() - STOP_MARGIN_S
    started, deadline = clock(), clock() + min(max_minutes * 60, to_stop)   # no request starts after the capture's own end, whatever the time box
    today = today or datetime.now(IST).date()
    stats = {"calls": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "derived": 0, "throttled": 0, "retry_later": 0, "recheck_same": 0,
             "recheck_changed": 0, "recheck_unanswered": 0, "pauses": 0}
    stop, plan_info, recheck = "queue empty", None, None
    if to_stop <= 0:                            # over: no request at all, not even the check of a refused key
        async with store.pool.acquire() as conn:
            prev = await get_meta(conn, META_LAST) or {}
            await set_meta(conn, META_LAST, {**prev, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop": CAPTURE_OVER, "seconds": 0, "run": stats})
        return {"status": "capture-over", "stop": CAPTURE_OVER, "run": stats}
    if host not in FINEDGE_HOSTS and getattr(client.settings, "finedge_mode", "live") != "fixtures":
        # Part 13 safety rule: FINEDGE_BASE_URL points somewhere else (the platform, a proxy): nothing is captured, and the reason is recorded
        stats["skippedHost"] = host or "none"
        stop = f"FINEDGE_BASE_URL points to {host or 'no host'}, not FinEdge's own host ({', '.join(FINEDGE_HOSTS)}): nothing captured"
        async with store.pool.acquire() as conn:
            prev = await get_meta(conn, META_LAST) or {}
            await set_meta(conn, META_LAST, {**prev, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop": stop, "seconds": 0, "run": stats})
        return {"status": "skipped", "stop": stop, "run": stats}
    async with store.pool.acquire() as conn:
        lim = await get_meta(conn, META_LIMIT)
    if lim and lim.get("day") == now_ist().date().isoformat():
        return {"status": "limit-wait", "stop": f"FinEdge's daily limit was reached at {lim.get('at')}: the capture waits for the next IST day", "run": stats}
    async with store.pool.acquire() as conn:
        before = await get_meta(conn, META_KEY)
    if before:
        # FinEdge refused before (its plan has ended): one request for the market-wide list first, before any planning or the report
        from .dataplatform import PLAN_ENDED
        stats["calls"] += 1
        try:
            status, _ = await client.get_raw("/stock-symbols", timeout=60)
        except Exception:               # the network: the normal run below decides
            status = None
        if status in PLAN_ENDED:
            stats["key_refused"] = status
            stop = f"FinEdge refused the key (HTTP {status}): {PLAN_ENDED_NOTE}"
            async with store.pool.acquire() as conn:
                await set_meta(conn, META_KEY, {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": status})
                prev = await get_meta(conn, META_LAST) or {}
                await set_meta(conn, META_LAST, {**prev, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop": stop,
                                                 "seconds": round(clock() - started), "run": stats})
            return {"status": "plan-ended", "stop": stop, "run": stats}
    async with store.pool.acquire() as lock_conn:
        if not await lock_conn.fetchval("SELECT pg_try_advisory_lock(hashtext('finedge-capture'))"):
            return {"status": "busy", "stop": "another capture run holds the lock", "run": stats}
        _SOURCE["host"] = host if host in FINEDGE_HOSTS else "fixtures"   # what every answer of this run is stored with
        try:
            try:
                if busy is None:
                    async def busy() -> Optional[str]:
                        async with store.pool.acquire() as c:
                            return await other_job_running(c)
                try:
                    other = await busy()
                except Exception:                      # the check failed: the loop asks again every 30 s
                    other = None
                if other:
                    stats["yielded"] = other
                    raise Yielded(yield_reason(other))
                async with store.pool.acquire() as conn:
                    skips = await platform_skips(conn)
                    if skips:
                        pending = {ds: int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE state = 'pending' AND path LIKE ANY($1::text[])", ps))
                                   for ds, ps in skips.items()}
                        stats["skipped"] = {ds: {"pending": n, "why": SKIP_REASON} for ds, n in pending.items()}
                    last_plan = await get_meta(conn, META_PLAN)
                at = datetime.fromisoformat(last_plan["at"]) if last_plan and last_plan.get("at") else None
                if (at is None or datetime.now(timezone.utc) - at >= PLAN_EVERY) and "symbols" not in skips:   # the plan's company list is FinEdge's symbols
                    stats["calls"] += 1
                    try:
                        plan_info = await build_plan(store, client, today)
                    except KeyRefused:
                        raise
                    except (FinEdgeError, ValueError, KeyError) as exc:      # the company list did not come: carry on with the plan already held
                        plan_info = {"error": redact(exc)[:200]}
                        if at is None:
                            raise PlanUnavailable(plan_info["error"]) from exc
                async with store.pool.acquire() as conn:
                    await give_up_killed(conn)
                    stats["retired"] = await apply_plan_changes(conn, today)
                    # a slow statement here never fails the run: the next run plans again. Learning and re-planning are separate (13 Dec 2026: the
                    # learning timed out live and the re-plan never ran); without a learned floor the daily series use DAILY_FROM_YEAR
                    fy: Dict[str, Any] = {}
                    try:
                        fy["floors"] = await learn_from_floors(conn)
                    except (asyncio.TimeoutError, TimeoutError) as exc:
                        fy["floors"], fy["learnError"] = dict(_FROM_FLOOR), type(exc).__name__
                    try:
                        await replan_from_year(conn, out=fy)
                    except (asyncio.TimeoutError, TimeoutError) as exc:
                        fy["error"] = type(exc).__name__
                        log.warning("finedge capture: planning again from FinEdge's first year did not finish: %s", type(exc).__name__)
                    try:
                        fy["gap"] = await refill_from_gap(conn)
                    except (asyncio.TimeoutError, TimeoutError) as exc:
                        fy["gapError"] = type(exc).__name__
                    stats["fromYear"] = fy
                    try:                                  # the verification set first (lane 0); a failure only leaves the tiers' own order
                        stats["verification"] = await mark_verification(conn, now_ist())
                    except Exception as exc:              # nosec B110 - the order is a preference, never a reason to stop the capture
                        log.warning("finedge capture: verification set not marked: %s", type(exc).__name__)
                async with store.pool.acquire() as conn:
                    try:
                        stats["classifications"] = await plan_classifications(conn, today)
                    except Exception as exc:              # nosec B110 - includes a timeout              # nosec B110 - coverage extra, never a reason to stop the capture
                        log.warning("finedge capture: classification requests not planned: %s", type(exc).__name__)
                    final = await start_final_pass(conn, now_ist(), _skip_prefixes(skips)) if today >= FINAL_EARLIEST.date() else None
                    if final is not None:
                        stats["finalPass"] = final
                    recheck = await start_recheck(conn, datetime.now(timezone.utc))
                stop = await _work(store, client, today, stats, deadline, clock, sleep, interval, disk, inflight or MAX_INFLIGHT, now_ist, busy,
                                   _skip_prefixes(skips))
            except Yielded as exc:
                stop = str(exc)
            except PlanUnavailable as exc:
                stop = f"the company list could not be read, so no plan yet: {exc}"
            except KeyRefused as exc:
                stop = f"{exc}: {PLAN_ENDED_NOTE}"
                stats["key_refused"] = exc.status
                async with store.pool.acquire() as conn:
                    await set_meta(conn, META_KEY, {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": exc.status})
            except asyncio.CancelledError:
                try:
                    await asyncio.wait_for(_record_stop(store, stats, clock() - started, now_ist, started_ist, plan_info, recheck, disk), STOP_WRITE_S)
                except (Exception, asyncio.CancelledError) as exc:   # never hold the stop: the supervisor kills the process after its grace
                    log.warning("finedge capture: the stopped run's summary was not written: %s", type(exc).__name__)
                raise
            async with store.pool.acquire() as conn:
                await record_rate(conn, stats.get("calls", 0), clock() - started, now_ist(), started_ist)
                await record_day(conn, stats, clock() - started, now_ist())
            # 13 Dec 2026: while prism ran, every run yielded at once and then failed here with a bare "TimeoutError" (3 in a row): the report scans
            # finedge_raw (about 1 GB) and, with prism busy on the database, passed the job's 120 s statement limit. The answers were already safe;
            # only the report was late. A slow report now keeps the last one (marked not refreshed, with the reason) and the run ends ok; the next
            # run refreshes it. A cancelled statement can close its connection, so the summary is written on a fresh one.
            try:
                if stats.get("key_refused"):     # task #899: nothing was captured, so the last report stands (no 1 GB scan for a refused run)
                    async with store.pool.acquire() as conn:
                        prev = (await get_meta(conn, META_LAST) or {}).get("report") or {}
                    rep = {**prev, "notRefreshed": PLAN_ENDED_NOTE}
                else:
                    async with store.pool.acquire() as conn:
                        rep = await report(conn)
            except (asyncio.TimeoutError, TimeoutError) as exc:
                log.warning("finedge capture: the report did not finish in time; the last one is kept: %s", type(exc).__name__)
                async with store.pool.acquire() as conn:
                    prev = (await get_meta(conn, META_LAST) or {}).get("report") or {}
                rep = {**prev, "notRefreshed": REPORT_LATE}
            async with store.pool.acquire() as conn:
                summary = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop": redact(stop), "seconds": round(clock() - started),
                           "run": stats, "plan": plan_info, "recheckStarted": recheck, "disk": disk(), "report": rep,
                           "recheck": await get_meta(conn, META_RECHECK)}
                await set_meta(conn, META_LAST, json.loads(redact(json.dumps(summary, default=str))))
        finally:
            await lock_conn.execute("SELECT pg_advisory_unlock(hashtext('finedge-capture'))")
    return summary


async def _record_stop(store, stats: Dict[str, Any], seconds: float, now_ist, started_ist, plan_info, recheck, disk) -> None:
    """The rate, the day and the summary of a run the supervisor stopped (STOPPED_TEXT), its totals counted from finedge_plan as they are now."""
    from .flows import get_meta, set_meta
    async with store.pool.acquire() as conn:
        await record_rate(conn, stats.get("calls", 0), seconds, now_ist(), started_ist)
        await record_day(conn, stats, seconds, now_ist())
        prev = (await get_meta(conn, META_LAST) or {}).get("report") or {}
        totals = {"planned": 0, "ok": 0, "empty": 0, "failed": 0, "split": 0, "pending": 0}
        for r in await conn.fetch("SELECT state, count(*) AS n FROM finedge_plan GROUP BY 1"):
            if r["state"] in totals:
                totals[r["state"]] += r["n"]
            totals["planned"] += r["n"]
        summary = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stop": STOPPED_TEXT, "seconds": round(seconds), "run": stats,
                   "plan": plan_info, "recheckStarted": recheck, "disk": disk(), "report": {**prev, "totals": totals, "notRefreshed": REPORT_STOPPED},
                   "recheck": await get_meta(conn, META_RECHECK)}
        await set_meta(conn, META_LAST, json.loads(redact(json.dumps(summary, default=str))))


@contextlib.contextmanager
def stop_on_term(task: "asyncio.Future[Any]"):
    """While the capture runs as a job: SIGTERM (the supervisor's pause or move) cancels the run, so it records itself before the process ends."""
    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, task.cancel)
    try:
        yield
    finally:
        loop.remove_signal_handler(signal.SIGTERM)


def plan_ended(summary: Dict[str, Any]) -> Optional[str]:
    """The run's note when FinEdge refused it (its plan has ended; no date is involved): the job records a completed run with it, else None. Pure: tested."""
    if summary.get("status") == "plan-ended" or (summary.get("run") or {}).get("key_refused"):
        return f"finedge capture: {summary.get('stop') or PLAN_ENDED_NOTE}"
    return None


def one_line(summary: Dict[str, Any]) -> str:
    """The last line of the job's output, shown as the run's reason on the jobs status page."""
    t = (summary.get("report") or {}).get("totals") or {}
    r = summary.get("run") or {}
    return (f"finedge capture: {r.get('calls', 0)} calls this run; {t.get('ok', 0) + t.get('empty', 0) + t.get('failed', 0) + t.get('split', 0)} of "
            f"{t.get('planned', 0)} done (ok {t.get('ok', 0)}, empty {t.get('empty', 0)}, failed {t.get('failed', 0)}), {t.get('pending', 0)} left; "
            f"{(summary.get('report') or {}).get('storedBytes', 0) / 1e6:.0f} MB; stopped: {summary.get('stop')}"
            + (f"; not captured (platform mode): {', '.join(sorted(r['skipped']))}" if r.get("skipped") else "")
            + ("; stopped by the supervisor, counts from the plan at the stop" if (summary.get("report") or {}).get("notRefreshed") == REPORT_STOPPED
               else "; counts from the run before (the database was busy)" if (summary.get("report") or {}).get("notRefreshed") else ""))


# ------------------------------------------------------------------------------------------------ export
def _disk_bytes() -> Optional[Dict[str, int]]:
    from .storage import disk as disk_now
    return disk_now()


def _sha_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_interim(manifest: Path) -> bool:
    """A tier manifest written while requests were still left to capture (partial: true, finished: false). An unreadable one counts as interim,
    so it never makes a complete export look superseded."""
    try:
        return json.loads(manifest.read_text()).get("partial") is True
    except (OSError, ValueError, AttributeError):
        return True


def _tier_files(out: Path, tier: Any, stamp: str) -> List[Path]:
    """One tier export's parts and plan file."""
    return [*out.glob(f"finedge_tier{tier}_p*_{stamp}.ndjson.gz"), out / f"finedge_plan_tier{tier}_{stamp}.ndjson.gz"]


def _prune_exports(out: Path, keep: int = EXPORTS_KEPT) -> None:
    """Per tier, keep the newest `keep` complete exports (a tier manifest, its answer files and its plan file); remove older ones and any
    half-written file. An interim export (23 Dec 2026) never counts as a complete one: it is kept only while it is the newest interim export and newer
    than the newest complete one, and it never removes a complete export."""
    for part in out.glob("*.part"):
        part.unlink(missing_ok=True)
    by_tier: Dict[str, List[Tuple[str, bool]]] = {}
    for m in out.glob("manifest_tier*_*.json"):
        tier, _, stamp = m.name[len("manifest_tier"):-len(".json")].partition("_")
        by_tier.setdefault(tier, []).append((stamp, _is_interim(m)))
    for tier, found in by_tier.items():
        full = sorted((x for x, interim in found if not interim), reverse=True)
        interim = sorted((x for x, i in found if i), reverse=True)
        kept = set(full[:keep]) | {x for x in interim[:1] if not full or x > full[0]}
        for old in [x for x, _ in found if x not in kept]:
            for f in _tier_files(out, tier, old) + [out / f"manifest_tier{tier}_{old}.json"]:
                f.unlink(missing_ok=True)


def _line(r) -> str:
    """One exported answer: the request, its metadata, and the answer text exactly as stored (sha256 of body_text in UTF-8 equals the stored sha256;
    an answer that is not UTF-8 is given as base64 in body_b64 instead)."""
    raw = gzip.decompress(r["body_gz"])
    params = json.loads(r["params"]) if isinstance(r["params"], str) else r["params"]
    out = {"source": "finedge", "source_host": r["source_host"], "req_key": r["req_key"], "endpoint": r["endpoint"], "path": r["path"], "params": params,
           "symbol": r["symbol"], "basis": r["basis"], "fetched_at": r["fetched_at"].isoformat(), "http_status": r["http_status"], "bytes": r["bytes"], "sha256": r["sha256"],
           "rows": r["rows"], "first_period": r["first_period"], "last_period": r["last_period"], "via": r["via"]}
    try:
        out["body_text"] = raw.decode("utf-8")
    except UnicodeDecodeError:
        import base64
        out["body_b64"] = base64.b64encode(raw).decode("ascii")
    return json.dumps(out, default=str, ensure_ascii=False) + "\n"


SELECT_TIER = ("SELECT r.id, r.req_key, r.endpoint, r.path, r.params, r.symbol, r.basis, r.fetched_at, r.http_status, r.bytes, r.sha256, r.body_gz, "
               "r.rows, r.first_period, r.last_period, r.via, r.source_host FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key "
               "WHERE p.tier = $1 AND r.id > $2 AND r.id <= $3 ORDER BY r.id LIMIT 100")


async def _write_part(conn, tier: int, after_id: int, max_id: int, path: Path, deadline: Optional[float], clock) -> Tuple[int, int, bool]:
    """Up to PART_LINES answers of one tier after `after_id` into one gzip file. (lines, last id written, whether the tier is finished)."""
    n, last = 0, after_id
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=6) as fh:
        while n < PART_LINES and not (deadline and clock() >= deadline and n):   # time up: the part ends here, complete, and the tier carries on next run
            batch = await conn.fetch(SELECT_TIER, tier, last, max_id)
            if not batch:
                return n, last, True
            for r in batch:
                fh.write(_line(r))
            n, last = n + len(batch), batch[-1]["id"]
    finished = not await conn.fetchval("SELECT EXISTS (" + SELECT_TIER.replace(" ORDER BY r.id LIMIT 100", "") + ")", tier, last, max_id)
    return n, last, finished


async def _skipped_prefixes(conn) -> List[str]:
    return _skip_prefixes(await platform_skips(conn))


async def tiers_ready(conn) -> List[int]:
    """Tiers with nothing left to capture: no pending request (the weekly re-check's own re-fetches and the datasets in platform mode, which are
    not captured, do not count) and at least one answer held."""
    skip = await _skipped_prefixes(conn)
    rows = await conn.fetch(
        "SELECT p.tier, count(*) FILTER (WHERE p.state = 'pending' AND NOT p.recheck AND NOT (p.path LIKE ANY($1::text[]))) AS pending "
        "FROM finedge_plan p GROUP BY p.tier ORDER BY p.tier", skip)
    out = []
    for r in rows:   # answers held of any kind (ok, empty, and the stored refusals of failed or split requests)
        if r["pending"] == 0 and await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_raw w JOIN finedge_plan p ON p.req_key = w.req_key WHERE p.tier = $1)",
                                                     r["tier"]):
            out.append(int(r["tier"]))
    return out


async def mode_left_at(conn) -> Dict[str, Any]:
    """Part 13: finedge_mode_left_at, when a dataset first left 'finedge' mode (any switch in Console > Data source, shadow included, or the
    refused-key safety net), empty until then; finedge_mode_left, which dataset, to what and how; finedge_served_until, when a dataset was first
    served from something other than FinEdge (platform, frozen or the safety net: shadow still serves FinEdge), empty until then."""
    import asyncpg
    try:
        r = await conn.fetchrow("SELECT at, dataset, to_mode, via FROM data_source_log WHERE from_mode = 'finedge' AND to_mode <> 'finedge' ORDER BY at, id LIMIT 1")
        served = await conn.fetchval("SELECT min(at) FROM data_source_log WHERE from_mode IN ('finedge', 'shadow') AND to_mode NOT IN ('finedge', 'shadow')")
    except asyncpg.exceptions.UndefinedTableError:   # before migration 161 nothing can have left finedge mode
        r, served = None, None
    iso = lambda t: t.astimezone(timezone.utc).isoformat(timespec="seconds") if t else ""   # noqa: E731
    return {"finedge_mode_left_at": iso(r["at"]) if r else "",
            "finedge_mode_left": {"dataset": "all (safety net)" if r["dataset"] == "*" else r["dataset"], "to": r["to_mode"], "via": r["via"]} if r else None,
            "finedge_served_until": iso(served)}


async def _tier_manifest(conn, tier: int, t: Dict[str, Any], stamp: str) -> Dict[str, Any]:
    stats = await conn.fetchrow("SELECT min(r.fetched_at) AS first, max(r.fetched_at) AS last FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key "
                                "WHERE p.tier = $1 AND r.id <= $2", tier, t["max_id"])
    hosts = {r["h"] or "unknown": int(r["n"]) for r in await conn.fetch(
        "SELECT r.source_host AS h, count(*) AS n FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key WHERE p.tier = $1 AND r.id <= $2 GROUP BY 1",
        tier, t["max_id"])}
    plan = dict(t["states"])                  # counted with the plan file, so the two always agree
    skip = await _skipped_prefixes(conn)
    not_captured = int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE tier = $1 AND state = 'pending' AND path LIKE ANY($2::text[])", tier, skip) or 0)
    return {"source": "FinEdge (finedgeapi.com), raw answers as received; for FinLit's own use only, not for resale",
            "format": "gzipped NDJSON, one answer a line; each line has source_host and fetched_at; sha256 is of body_text encoded as UTF-8 (or of the bytes in body_b64)",
            "tier": tier, "what": TIER_NAMES.get(tier), "stamp": stamp, "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "files": [{"file": x["file"], "lines": x["lines"], "sha256": x["sha256"], "bytes": x["bytes"]} for x in t["parts"]],
            "planFiles": [dict(t["plan"])],
            "lines": t["lines"], "expected": t["expected"], "finished": t["finished"], "countsMatch": t["finished"] and t["lines"] == t["expected"],
            "sourceHosts": hosts, "fetchedFrom": stats["first"].isoformat() if stats["first"] else None,
            "fetchedTo": stats["last"].isoformat() if stats["last"] else None, "plan": plan,
            "notCapturedPlatformMode": not_captured, **await mode_left_at(conn)}


class NotFinal(Exception):
    """A final export was asked of a tier that still has pending requests (`counts`)."""

    def __init__(self, tier: int, counts: Dict[str, int]):
        super().__init__(f"tier {tier} still has {counts['pending']} pending requests ({counts['toCapture']} left to capture, {counts['refreshing']} "
                         f"refreshes of answers already held, {counts['platform']} in platform mode, which the capture does not ask)")
        self.tier, self.counts = tier, counts


async def tier_counts(conn, tier: int, skip: List[str]) -> Dict[str, int]:
    """A tier's pending requests: all of them, those left to capture (what tiers_ready counts), refreshes of answers already held, platform mode."""
    r = await conn.fetchrow(
        "SELECT count(*) AS pending, count(*) FILTER (WHERE path LIKE ANY($2::text[])) AS platform, "
        "count(*) FILTER (WHERE recheck AND NOT (path LIKE ANY($2::text[]))) AS refreshing, "
        "count(*) FILTER (WHERE NOT recheck AND NOT (path LIKE ANY($2::text[]))) AS capture FROM finedge_plan WHERE tier = $1 AND state = 'pending'", tier, skip)
    return {"pending": int(r["pending"]), "toCapture": int(r["capture"]), "refreshing": int(r["refreshing"]), "platform": int(r["platform"])}


async def _snapshot(conn, out: Path, tier: int, t: Dict[str, Any], prefix: str) -> None:
    """The moment a tier export describes, read in one database snapshot (23 Dec 2026, for #899): the newest answer (max_id), how many answers there are
    (expected), what is still pending, and the plan file: every finedge_plan row of the tier, whatever its state, one JSON line each
    {req_key, endpoint, basis, state, reason}, with the plan's own state and reason unchanged. The answers' parts follow from max_id, so the plan and
    the answers are of the same moment. Raises NotFinal for a final export of a tier with anything pending."""
    name = f"{prefix.replace('tier', 'plan_tier')}{tier}_{t['stamp']}.ndjson.gz"
    tmp, lines, states = out / (name + ".part"), 0, {}
    skip = await _skipped_prefixes(conn)
    async with conn.transaction(isolation="repeatable_read", readonly=True):
        counts = await tier_counts(conn, tier, skip)
        if t.get("kind") == "final" and counts["pending"]:
            raise NotFinal(tier, counts)
        max_id = int(await conn.fetchval("SELECT coalesce(max(r.id), 0) FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key WHERE p.tier = $1", tier))
        expected = int(await conn.fetchval("SELECT count(*) FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key WHERE p.tier = $1 AND r.id <= $2",
                                           tier, max_id))
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as fh:
            async for r in conn.cursor("SELECT req_key, endpoint, basis, state, reason FROM finedge_plan WHERE tier = $1 ORDER BY req_key", tier, prefetch=2000):
                fh.write(json.dumps({"req_key": r["req_key"], "endpoint": r["endpoint"], "basis": r["basis"], "state": r["state"], "reason": r["reason"] or ""},
                                    ensure_ascii=False) + "\n")
                lines += 1
                states[r["state"]] = states.get(r["state"], 0) + 1
    os.replace(tmp, out / name)
    t.update(max_id=max_id, expected=expected, counts=counts, states=states,
             plan={"file": name, "lines": lines, "sha256": _sha_file(out / name), "bytes": (out / name).stat().st_size})


async def _write_tier(conn, out: Path, tier: int, t: Dict[str, Any], save, deadline: Optional[float], clock, disk_bytes, prefix: str) -> Optional[Dict[str, Any]]:
    """Writes the plan file and the parts of one tier export (`t`, resumable) until it is finished. None when finished, else the stop
    ({"status": "continues" | "disk"}). A run without its plan file (begun before 23 Dec 2026), or whose files are gone, starts from a new snapshot."""
    if not t.get("plan") or not all((out / x["file"]).is_file() for x in [t["plan"], *t["parts"]]):
        for x in t["parts"]:                                  # an unfinished export's own parts (no manifest names them)
            (out / x["file"]).unlink(missing_ok=True)
        t.update({"parts": [], "lines": 0, "last_id": 0, "finished": False})
        d = disk_bytes()
        if d and d["used"] / d["total"] * 100 >= DISK_STOP_PCT:
            return {"status": "disk", "tier": tier, "reason": f"the disk is at {DISK_STOP_PCT:.0f}% or more, so tier {tier} was not started"}
        await _snapshot(conn, out, tier, t, prefix)
        await save()
    while not t["finished"]:
        if deadline and clock() >= deadline:
            await save()
            return {"status": "continues", "tier": tier}
        need = int(await conn.fetchval("SELECT coalesce(sum(length(r.body_gz)), 0) FROM (SELECT r.body_gz FROM finedge_raw r JOIN finedge_plan p "
                                       "ON p.req_key = r.req_key WHERE p.tier = $1 AND r.id > $2 AND r.id <= $3 ORDER BY r.id LIMIT $4) r",
                                       tier, t["last_id"], t["max_id"], PART_LINES) or 0)
        d = disk_bytes()
        if d and (d["used"] + need * 1.2) / d["total"] * 100 >= DISK_STOP_PCT:
            await save()
            return {"status": "disk", "tier": tier,
                    "reason": f"the next part of tier {tier} (about {need / 1e9:.2f} GB) would take the disk past {DISK_STOP_PCT:.0f}%"}
        name = f"{prefix}{tier}_p{len(t['parts']) + 1:03d}_{t['stamp']}.ndjson.gz"
        tmp = out / (name + ".part")
        lines, last, finished = await _write_part(conn, tier, t["last_id"], t["max_id"], tmp, deadline, clock)
        os.replace(tmp, out / name)
        t["parts"].append({"file": name, "lines": lines, "sha256": _sha_file(out / name), "bytes": (out / name).stat().st_size})
        t["lines"] += lines
        t["last_id"], t["finished"] = last, finished
        await save()
    return None


def _new_tier_run(tier: int, kind: str = "full") -> Dict[str, Any]:
    return {"kind": kind, "what": TIER_NAMES.get(tier), "stamp": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"), "parts": [], "lines": 0, "last_id": 0, "finished": False}


EXPORT_LOCK = "finedge-export"


async def export(store, out_dir: str, max_minutes: Optional[float] = None, clock=time.monotonic, disk_bytes=_disk_bytes,
                 partial: Optional[Iterable[int]] = None, force: Optional[Iterable[int]] = None, final: bool = False) -> Dict[str, Any]:
    """Each tier as soon as it has nothing left to capture (tiers_ready), on its own: its gzipped NDJSON parts (at most PART_LINES answers each),
    its plan file (planFiles: one line for every request of the tier) and manifest_tier<t>_<stamp>.json (files with lines and sha256, lines, expected,
    finished, countsMatch, source hosts, fetched times, finedge_mode_left_at). Lowest tier first. A tier is exported again when it holds answers
    newer than its last export (at most daily). Resumable mid-tier (META_EXPORT_RUN); each tier exports the answers held when it started (its
    `max_id`), so the counts are exact. Before each part the disk must stay under DISK_STOP_PCT (85%) with it added. Keeps the last EXPORTS_KEPT exports of
    each tier. Then the partial exports (export_partial) of the tiers in `partial`, or due by PARTIAL_FROM (13 Dec 2026).

    `force` (23 Dec 2026, for #899): exactly these tiers, now, due or not. A tier with requests left to capture is written as it is and says so: partial:
    true, finished: false, pendingAtExport (an interim export: the FinLit Data platform's uploader takes it, expected = the answers held). `final` with
    `force`: the last export: final: true, refused for a tier with anything pending (the others are still written). One export at a time (EXPORT_LOCK)."""
    async with store.pool.acquire() as lock_conn:
        if not await lock_conn.fetchval("SELECT pg_try_advisory_lock(hashtext($1))", EXPORT_LOCK):
            return {"status": "busy", "reason": "another export is running", "written": []}
        try:
            return await _export(store, out_dir, max_minutes, clock, disk_bytes, partial, None if force is None else sorted(set(force)), final)
        finally:
            await lock_conn.execute("SELECT pg_advisory_unlock(hashtext($1))", EXPORT_LOCK)


async def _export(store, out_dir: str, max_minutes: Optional[float], clock, disk_bytes, partial: Optional[Iterable[int]], force: Optional[List[int]],
                  final: bool) -> Dict[str, Any]:
    from .flows import get_meta, set_meta
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    deadline = clock() + max_minutes * 60 if max_minutes else None
    written: List[Dict[str, Any]] = []
    refused: List[Dict[str, Any]] = []
    async with store.pool.acquire() as conn:
        run = await get_meta(conn, META_EXPORT_RUN) or {}
        if "done" in run or "stamp" in run:                   # an unfinished export of the earlier whole-capture format: started again per tier
            run = {}
        summary = await get_meta(conn, META_EXPORT) or {}
        if "tiers" not in summary:
            summary = {"tiers": {}}
        for part in out.glob("*.part"):
            part.unlink(missing_ok=True)

        async def save_run() -> None:
            if run:
                await set_meta(conn, META_EXPORT_RUN, run)
            else:
                await conn.execute("DELETE FROM flows_meta WHERE key = $1", META_EXPORT_RUN)

        # lowest tier first, a half-way one included
        todo = force if force is not None else sorted({int(x) for x in run} | set(await _due_tiers(conn, summary)))
        for tier in todo:
            key = str(tier)
            kind = ("final" if final else "forced") if force is not None else None
            t = run.get(key)
            if t and kind and t.get("kind", "full") != kind:       # half-way with another kind of export: this one starts afresh, its unnamed files go
                for f in _tier_files(out, tier, t["stamp"]):
                    f.unlink(missing_ok=True)
                t = None
            t = t or _new_tier_run(tier, kind or "full")
            stamp = t["stamp"]

            async def save() -> None:
                run[key] = t
                await set_meta(conn, META_EXPORT_RUN, run)

            try:
                stopped = await _write_tier(conn, out, tier, t, save, deadline, clock, disk_bytes, "finedge_tier")
            except NotFinal as exc:
                refused.append({"tier": tier, "why": str(exc), **exc.counts})
                if run.pop(key, None):
                    await save_run()
                continue
            if stopped:
                return {**stopped, "written": written, **({"refused": refused} if refused else {})}
            manifest = await _tier_manifest(conn, tier, t, stamp)
            left = t["counts"]
            interim = left["toCapture"] > 0
            ended = interim and force is None and await capture_over(conn)
            if ended:                                         # #899: nothing more can be asked; this is the tier's export, and it says what it lacks
                interim = False
                manifest.update(finished=False, notCaptured=left["toCapture"],
                                note=(f"The capture has ended (FinEdge can no longer be asked): {left['toCapture']} requests of tier {tier} were never captured "
                                      "(planFiles gives each one, state pending). It holds every answer of the tier stored, with matching counts."))
            if interim:
                still = (await tiers_left(conn)).get(tier, {}).get("open", 0) if force is None else 0
                manifest.update(finished=False, partial=True, pendingAtExport=left["pending"], leftToCapture=left["toCapture"],
                                note=(f"INTERIM: {left['toCapture']} requests of tier {tier} were still to be captured when this was written, and {left['refreshing']} "
                                      "answers already held were waiting to be refreshed. It holds every answer of the tier stored at that moment, with matching "
                                      "counts; planFiles gives each request's state. A complete export follows once nothing is left to capture."))
                if still:
                    manifest.update(stillOpen=still, note=manifest["note"] + f" Still open: {still} (a window that is not over yet; asked again once it is).")
            if t.get("kind") == "final":
                manifest["final"] = True
            mname = f"manifest_tier{tier}_{stamp}.json"
            (out / (mname + ".part")).write_text(json.dumps(manifest, indent=1))
            os.replace(out / (mname + ".part"), out / mname)
            summary = await get_meta(conn, META_EXPORT) or summary
            entry = {"manifest": mname, "created_at": manifest["created_at"], "lines": manifest["lines"], "expected": manifest["expected"],
                     "countsMatch": manifest["countsMatch"], "max_id": t["max_id"], "files": [x["file"] for x in manifest["files"]],
                     "planFiles": [x["file"] for x in manifest["planFiles"]], "finedge_mode_left_at": manifest["finedge_mode_left_at"]}
            if interim:                                       # never counted as the tier's export: that one is still due (_due_tiers reads `tiers`)
                summary.setdefault("interim", {})[key] = {**entry, "partial": True, "pendingAtExport": left["pending"], "leftToCapture": left["toCapture"],
                                                          **({"stillOpen": manifest["stillOpen"]} if manifest.get("stillOpen") else {})}
            else:
                summary.setdefault("tiers", {})[key] = {**entry, **({"final": True} if manifest.get("final") else {}),
                                                        **({"notCaptured": manifest["notCaptured"]} if manifest.get("notCaptured") else {})}
                summary.get("interim", {}).pop(key, None)
                summary.update(created_at=manifest["created_at"], countsMatch=all(v["countsMatch"] for v in summary["tiers"].values()))
            await set_meta(conn, META_EXPORT, summary)
            run.pop(key, None)
            await save_run()
            written.append({"tier": tier, "manifest": mname, **{k: manifest[k] for k in ("lines", "expected", "countsMatch", "finedge_mode_left_at")},
                            "planLines": t["plan"]["lines"], "pending": left["pending"], **({"interim": True} if interim else {}),
                            **({"final": True} if manifest.get("final") else {})})
    _prune_exports(out)
    want = sorted(set(partial or []) | (set(await partial_due(store)) if force is None else set()))
    for tier in want:
        left = (deadline - clock()) / 60 if deadline else None
        if left is not None and left <= 0:
            return {"status": "continues", "tier": tier, "written": written}
        res = await export_partial(store, out_dir, tier, max_minutes=left, clock=clock, disk_bytes=disk_bytes)
        if res.get("written"):
            written.append(res["written"])
        elif res.get("status") in ("continues", "disk"):
            return {**res, "written": written}
    if refused:
        return {"status": "refused", "reason": "; ".join(x["why"] for x in refused), "refused": refused, "written": written}
    return {"status": "done" if written else "nothing due", "written": written}


async def export_preview(store, tiers: Iterable[int], final: bool = False) -> List[str]:
    """What a forced export of these tiers would be now, one line a tier: counts only, nothing written (the command's --dry-run)."""
    out = []
    async with store.pool.acquire() as conn:
        skip = await _skipped_prefixes(conn)
        for tier in sorted(set(tiers)):
            c = await tier_counts(conn, tier, skip)
            planned = int(await conn.fetchval("SELECT count(*) FROM finedge_plan WHERE tier = $1", tier) or 0)
            what = ("REFUSED: requests are pending" if c["pending"] else "final: true") if final else \
                   ("interim (partial: true, finished: false)" if c["toCapture"] else "complete (finished: true)")
            out.append(f"tier {tier}: {planned} requests in the plan, {c['pending']} pending ({c['toCapture']} left to capture, {c['refreshing']} refreshes, "
                       f"{c['platform']} in platform mode): {what}")
    return out + ["dry run: nothing was written"]


async def export_partial(store, out_dir: str, tier: int, max_minutes: Optional[float] = None, clock=time.monotonic, disk_bytes=_disk_bytes) -> Dict[str, Any]:
    """A PARTIAL export of a tier still being captured (13 Dec 2026, so the FinLit Data platform can load what is held before FinEdge stops):
    every answer of the tier held when it starts, as partial_manifest_tier<t>_<stamp>.json and finedge_partial_tier<t>_p<nnn>_<stamp>.ndjson.gz.
    The manifest says partial: true, complete: false and how many requests were still pending; its counts match the answers it holds. It never
    replaces, and is never removed by, the full tier export (manifest_tier<t>_...), which follows once the tier has nothing left to capture.
    Resumable (META_EXPORT_PARTIAL_RUN). The newest partial of each tier is recorded in the export summary under `partial`."""
    from .flows import get_meta, set_meta
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    deadline = clock() + max_minutes * 60 if max_minutes else None
    key = str(tier)
    async with store.pool.acquire() as conn:
        run = await get_meta(conn, META_EXPORT_PARTIAL_RUN) or {}
        t = run.get(key) or _new_tier_run(tier)

        async def save() -> None:
            run[key] = t
            await set_meta(conn, META_EXPORT_PARTIAL_RUN, run)

        await save()
        stopped = await _write_tier(conn, out, tier, t, save, deadline, clock, disk_bytes, "finedge_partial_tier")
        if stopped:
            return stopped
        manifest = await _tier_manifest(conn, tier, t, t["stamp"])
        pending = int((manifest.get("plan") or {}).get("pending", 0))
        manifest.update(partial=True, complete=False, pendingAtExport=pending,
                        note=(f"PARTIAL: tier {tier} was still being captured when this was written ({pending} requests pending). It holds every answer "
                              "of the tier stored at that moment, with matching counts. The full export (manifest_tier" f"{tier}_<stamp>.json) follows "
                              "once the tier has nothing left to capture and supersedes this one."))
        mname = f"partial_manifest_tier{tier}_{t['stamp']}.json"
        (out / (mname + ".part")).write_text(json.dumps(manifest, indent=1))
        os.replace(out / (mname + ".part"), out / mname)
        summary = await get_meta(conn, META_EXPORT) or {"tiers": {}}
        summary.setdefault("partial", {})[key] = {"manifest": mname, "created_at": manifest["created_at"], "lines": manifest["lines"],
                                                  "expected": manifest["expected"], "countsMatch": manifest["countsMatch"], "max_id": t["max_id"],
                                                  "pendingAtExport": pending, "partial": True, "files": [x["file"] for x in manifest["files"]]}
        await set_meta(conn, META_EXPORT, summary)
        run.pop(key, None)
        if run:
            await set_meta(conn, META_EXPORT_PARTIAL_RUN, run)
        else:
            await conn.execute("DELETE FROM flows_meta WHERE key = $1", META_EXPORT_PARTIAL_RUN)
    return {"status": "done", "written": {"tier": tier, "manifest": mname, "partial": True, "pendingAtExport": pending,
                                          **{k: manifest[k] for k in ("lines", "expected", "countsMatch", "finedge_mode_left_at")}}}


async def partial_due(store, now: Optional[datetime] = None) -> List[int]:
    """Tiers whose partial export is due by itself: a partial export half-way, or, from PARTIAL_FROM on, a tier in PARTIAL_TIERS that still has
    requests left to capture, holds answers and has no partial export since then (one automatic partial a tier; a later one only by hand, --partial)."""
    from .flows import get_meta
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        run = await get_meta(conn, META_EXPORT_PARTIAL_RUN) or {}
        due = {int(k) for k in run}
        if now >= PARTIAL_FROM:
            summary = await get_meta(conn, META_EXPORT) or {}
            ready = set(await tiers_ready(conn))
            for tier in PARTIAL_TIERS:
                last = (summary.get("partial") or {}).get(str(tier))
                if tier in ready or (last and datetime.fromisoformat(last["created_at"]) >= PARTIAL_FROM):
                    continue
                if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_raw w JOIN finedge_plan p ON p.req_key = w.req_key WHERE p.tier = $1)", tier):
                    due.add(tier)
    return sorted(due)


async def _due_tiers(conn, summary: Dict[str, Any], now: Optional[datetime] = None) -> List[int]:
    """Ready tiers never exported, or holding answers newer than their last export that is at least a day old. Also (for #899) a tier
    that still has requests to capture but can no longer be finished by waiting: the capture can no longer ask (capture_over), or every request left
    has a window that is not over yet (the market-wide weekly windows: a new one each week, so such a tier may never read 0; not a PARTIAL_TIERS
    tier, which has its own partial export). Those are written on
    the same day rule, as an interim export that says so (_export)."""
    now = now or datetime.now(timezone.utc)
    out = []
    for tier in await tiers_ready(conn):
        last = (summary.get("tiers") or {}).get(str(tier))
        if not last:
            out.append(tier)
            continue
        if now - datetime.fromisoformat(last["created_at"]) < timedelta(days=1):
            continue
        if await _newer_answers(conn, tier, last):
            out.append(tier)
    over = await capture_over(conn, now)
    for tier, left in (await tiers_left(conn, now)).items():
        if tier in out or left["toCapture"] == 0 or not (over or (left["open"] == left["toCapture"] and tier not in PARTIAL_TIERS)):
            continue                                      # a PARTIAL_TIERS tier still open has its own partial export (partial_due)
        if not await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_raw w JOIN finedge_plan p ON p.req_key = w.req_key WHERE p.tier = $1)", tier):
            continue
        entries = [e for e in ((summary.get("tiers") or {}).get(str(tier)), (summary.get("interim") or {}).get(str(tier))) if e]
        last = max(entries, key=lambda e: e["created_at"]) if entries else None
        if last and (now - datetime.fromisoformat(last["created_at"]) < timedelta(days=1) or not await _newer_answers(conn, tier, last)):
            continue
        out.append(tier)
    return sorted(out)


async def _newer_answers(conn, tier: int, last: Dict[str, Any]) -> bool:
    return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_raw r JOIN finedge_plan p ON p.req_key = r.req_key WHERE p.tier = $1 AND r.id > $2)",
                                    tier, int(last.get("max_id") or 0)))


async def tiers_left(conn, now: Optional[datetime] = None) -> Dict[int, Dict[str, int]]:
    """Per tier: the requests still to capture (pending, not a re-check, not a dataset in platform mode, as tiers_ready counts them) and how many of
    them have a window that is not over yet (its to-date, or to-year, is today or later in IST)."""
    today = (now or datetime.now(timezone.utc)).astimezone(IST).date()
    skip = await _skipped_prefixes(conn)
    rows = await conn.fetch(
        "SELECT p.tier, count(*) AS left, count(*) FILTER (WHERE p.meta ? 'to_key' AND ("
        "((p.meta->>'fmt') = 'date' AND (p.params->>(p.meta->>'to_key'))::text >= $2) OR "
        "((p.meta->>'fmt') = 'year' AND (p.params->>(p.meta->>'to_key'))::text >= $3))) AS open "
        "FROM finedge_plan p WHERE p.state = 'pending' AND NOT p.recheck AND NOT (p.path LIKE ANY($1::text[])) GROUP BY p.tier",
        skip, today.isoformat(), str(today.year))
    return {int(r["tier"]): {"toCapture": int(r["left"]), "open": int(r["open"])} for r in rows}


async def capture_over(conn, now: Optional[datetime] = None) -> bool:
    """True once the capture can no longer ask: past its own last request time (CAPTURE_STOPS_AT less STOP_MARGIN_S), or its latest run met
    FinEdge's plan-ended refusal (META_LAST)."""
    from .flows import get_meta
    now = now or datetime.now(timezone.utc)
    if (CAPTURE_STOPS_AT - now).total_seconds() <= STOP_MARGIN_S:
        return True
    last = await get_meta(conn, META_LAST) or {}
    return PLAN_ENDED_NOTE in str(last.get("stop") or "") or bool((last.get("run") or {}).get("key_refused"))


async def export_due(store) -> bool:
    """The export job's probe: a tier export is half-way, or a tier has nothing left to capture and is not exported yet (or holds newer answers than
    its export of at least a day ago)."""
    from .flows import get_meta
    async with store.pool.acquire() as conn:
        run = await get_meta(conn, META_EXPORT_RUN) or {}
        if run and "done" not in run and "stamp" not in run:
            return True
        summary = await get_meta(conn, META_EXPORT) or {}
        if await _due_tiers(conn, summary if "tiers" in summary else {"tiers": {}}):
            return True
    return bool(await partial_due(store))


async def other_job_running(conn) -> Optional[str]:
    """The name of a job in YIELD_TO_JOBS that is running now (a run row in job_runs, started within the last 90 minutes (prism's runs end by 60), so a row left by a crash never
    holds the capture for ever), else None."""
    return await conn.fetchval("SELECT job FROM job_runs WHERE job = ANY($1::text[]) AND status = 'running' AND started_at > now() - interval '90 minutes' "
                               "ORDER BY started_at DESC LIMIT 1", list(YIELD_TO_JOBS))


def yield_reason(job: str) -> str:
    return f"{job} is running and gets FinEdge first (the site's scores); the next run carries on when it ends"


def finedge_host(client) -> Optional[str]:
    """The host this client really asks (its base URL); the capture runs only when it is FinEdge's own."""
    try:
        return (client._client.base_url.host or "").lower() or None
    except Exception:
        return None


async def platform_skips(conn) -> Dict[str, Any]:
    """Datasets in 'platform' mode (Console > Data source): FinLit serves the platform for them, so FinEdge's answers are not captured for them.
    {dataset: [path prefixes]}. Empty before migration 161 or when nothing is on the platform."""
    from .dataplatform import ROUTES
    import asyncpg
    try:
        rows = await conn.fetch("SELECT dataset FROM data_source_mode WHERE mode = 'platform'")
    except asyncpg.exceptions.UndefinedTableError:   # before migration 161 only
        return {}
    out: Dict[str, Any] = {}
    for r in rows:
        out[r["dataset"]] = [p + "%" for p, d in ROUTES if d == r["dataset"]]
    return out


def _skip_prefixes(skips: Dict[str, Any]) -> List[str]:
    return [p for ps in skips.values() for p in ps]


SKIP_REASON = "in platform mode (Console > Data source): FinLit serves the FinLit Data platform for it, so FinEdge's answers are not captured"


async def has_work(store) -> bool:
    """The capture job's probe: a request is waiting (now or within 5 minutes), the plan was never built or is a week old, or the re-check is due.
    Quiet for KEY_QUIET after FinEdge refused the key (one try then, not one every few minutes)."""
    from .flows import get_meta
    now = datetime.now(timezone.utc)
    if (CAPTURE_STOPS_AT - now).total_seconds() <= STOP_MARGIN_S:      # the capture is over: nothing is asked any more
        return False
    async with store.pool.acquire() as conn:
        refused = await get_meta(conn, META_KEY)
        if refused and now - datetime.fromisoformat(refused["at"]) < KEY_QUIET:
            return False
        lim = await get_meta(conn, META_LIMIT)
        if lim and lim.get("day") == datetime.now(IST).date().isoformat():   # FinEdge's daily limit: quiet until the next IST day
            return False
        if await other_job_running(conn):              # prism first: the capture is not started while it runs, and starts again once it ends
            return False
        if await conn.fetchval("SELECT 1 FROM data_source_state WHERE key = 'finedge' AND body ? 'refused'"):   # Part 13: FinEdge refused the key
            return False
        skips = await platform_skips(conn)
        if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM finedge_plan WHERE state = 'pending' AND next_try_at <= now() + interval '5 minutes' "
                               "AND NOT (path LIKE ANY($1::text[])))", _skip_prefixes(skips)):
            return True
        plan = await get_meta(conn, META_PLAN)
        if (not plan or now - datetime.fromisoformat(plan["at"]) >= PLAN_EVERY) and "symbols" not in skips:   # the plan reads FinEdge's symbols
            return True
        rc = await get_meta(conn, META_RECHECK)
        return bool(now < FINAL_EARLIEST and (not rc or now - datetime.fromisoformat(rc["at"]) >= RECHECK_EVERY))
