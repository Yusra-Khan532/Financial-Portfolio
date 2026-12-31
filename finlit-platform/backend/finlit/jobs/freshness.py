"""Data-freshness invariants: is the NEWEST DATA in each dataset as new as the IST clock, the trading calendar and the declaration calendar say it must be?

A job can 'succeed' and still leave stale data (a provider that answers with yesterday's figures, a run that updated nothing). So this module does not look
at jobs at all: it reads the newest data date of every dataset, compares it with what is expected NOW, and says fresh | late | stale per dataset, with the
job that owns it. The supervisor runs it every 10 minutes, forces the owning job to run when a dataset is stale, and alerts if it stays stale after two runs.

Holidays: the expected session comes from the same rule as prism_technical.expected_session (latest weekday whose session is complete: today from 16:00 IST).
Exchange holidays are not guessed: when the technicals job has found the newest session (its Redis target, set only on a day it ran) and that session is
older than the weekday rule says, the older date is what is expected.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

from .resources import DISK_ALERT_PCT, disk_percent  # noqa: F401  (DISK_ALERT_PCT is read from here by storage.py and the alerts: the disk ladder in resources.py)
from .schedule import IST, active_elapsed, expected_session, fmt_ist, ist, is_weekday, market_open, session_ready_at

log = logging.getLogger("finlit.jobs.freshness")
REFERENCE = ("RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "SBIN")     # the large companies that trade every session: the Nifty 50 proxy for "did the market print a bar"


@dataclass
class Dataset:
    key: str
    label: str
    jobs: List[str]
    status: str = "fresh"          # fresh | late | stale | unknown
    expected: Optional[str] = None
    actual: Optional[str] = None
    lag: Optional[float] = None
    lagUnit: Optional[str] = None
    detail: str = ""
    buckets: Optional[Dict[str, Any]] = None   # results: the explicit buckets (counts, oldest, reasons); other datasets leave it empty


def _d(x: Any) -> Optional[date]:
    if x is None:
        return None
    if isinstance(x, datetime):
        return ist(x if x.tzinfo else x.replace(tzinfo=timezone.utc)).date()
    return x if isinstance(x, date) else date.fromisoformat(str(x)[:10])


def _lag_days(a: Optional[date], e: Optional[date]) -> Optional[int]:
    return (e - a).days if a and e else None


def effective_expected(now: datetime, found_target: Optional[date]) -> date:
    exp = expected_session(now)
    return min(exp, found_target) if found_target else exp


def _prev_weekday(d: date) -> date:
    d -= timedelta(days=1)
    while not is_weekday(d):
        d -= timedelta(days=1)
    return d


def judge_session(key: str, label: str, jobs: List[str], actual: Any, expected: date, now: datetime, grace_h: float, stale_h: float, detail: str = "") -> Dataset:
    """A dataset that gets one new bar per trading session. The bar for `expected` is due `grace_h` hours after that session's data is final (18:30 IST);
    from then it is late, and stale `stale_h` hours after it was due. Before it is due, the previous session's bar is what must be there."""
    a = _d(actual)
    ds = Dataset(key, label, jobs, expected=expected.isoformat(), actual=a.isoformat() if a else None, detail=detail)
    if a is None:
        ds.status, ds.detail = "unknown", detail or "no data found"
        return ds
    if a >= expected:
        ds.lag, ds.lagUnit = 0, "sessions"
        return ds
    over = (now - (session_ready_at(expected) + timedelta(hours=grace_h))).total_seconds() / 3600
    if over < 0:      # today's bar is not due yet: the previous session's must be here
        return judge_session(key, label, jobs, actual, _prev_weekday(expected), now, grace_h, stale_h, detail)
    ds.lag, ds.lagUnit = (expected - a).days, "days"
    ds.status = "late" if over < stale_h else "stale"
    return ds


def judge_age(key: str, label: str, jobs: List[str], newest: Optional[datetime], now: datetime, fresh_h: float, stale_h: float, detail: str = "", active: Optional[tuple] = None) -> Dataset:
    """A dataset refreshed on a clock: fresh while its newest row is younger than fresh_h hours, stale beyond stale_h. `active` (first hour, last hour, IST): the job only runs by
    day, so only the hours it was due to be running count towards the age (it is not late for the night it is meant to be off)."""
    ds = Dataset(key, label, jobs, expected=f"newer than {fresh_h:g} h", detail=detail)
    if newest is None:
        ds.status, ds.detail = "unknown", detail or "no data found"
        return ds
    n = newest if newest.tzinfo else newest.replace(tzinfo=timezone.utc)
    age = active_elapsed(n, now, active) if active else (now - n).total_seconds() / 3600
    ds.actual, ds.lag, ds.lagUnit = fmt_ist(n), round(age, 1), "hours"
    ds.status = "fresh" if age <= fresh_h else "late" if age <= stale_h else "stale"
    return ds


def _us_close(d: Any) -> Optional[datetime]:
    """A US trading day's close (16:00 New York is 21:00 UTC in winter; an hour of difference in summer does not change a judgement in days)."""
    d = _d(d)
    return datetime.combine(d, time(21, 0), timezone.utc) if d else None


def judge_world(rates: Any, crude: Any, now: datetime, indices: Any = None) -> List[Dataset]:
    """Global Desk Part 1: the world data store (world_quotes_daily) that the public world tracker reads. The US 10-year yield: the Federal Reserve
    Board publishes a day's yield the next US business day, and the hourly world-markets job stores it within the hour, so a Friday close is the newest
    until about Wednesday morning IST (about 102 h), a US holiday adds a day: fresh within 120 h of the close, stale after 168 h. Brent: EIA publishes
    its daily spot prices once a week, so the newest close can be about 12 days old: fresh within 312 h, stale after 408 h. The S&P 500 (FRED's
    daily close, posted the next US business day; the job asks every hour): the same rhythm as the yields, fresh within 120 h, stale after 168 h."""
    return [judge_age("world_indices", "World markets: index levels (end of day)", ["world-markets"], _us_close(indices), now, 120.0, 168.0,
                      "newest S&P 500 close in world_quotes_daily (FRED)"),
            judge_age("world_rates", "World markets: US yields and dollar (official, end of day)", ["world-markets"], _us_close(rates), now, 120.0, 168.0,
                      "newest US 10-year close in world_quotes_daily (Federal Reserve H.15)"),
            judge_age("world_crude", "World markets: Brent and WTI crude (EIA, end of day)", ["world-markets"], _us_close(crude), now, 312.0, 408.0,
                      "newest Brent close in world_quotes_daily (EIA publishes weekly)")]


# ------------------------------------------------------------------------------------------------ Global Desk lanes (Part 12, docs/WORLD.md D79)
@dataclass(frozen=True)
class Lane:
    """One world lane: how new its last good read must be (fresh_h; stale after stale_h), the job that keeps it, the register rows it reads
    (`groups` / `ids`; their own health names the late ones) and, for a lane one source decides (the calendar: Nasdaq's figures), that source."""
    key: str
    label: str
    jobs: Tuple[str, ...]
    fresh_h: float
    stale_h: float
    basis: str                              # what the age is measured from (the detail line)
    lane: str                               # the lane in plain words (Console, methodology page)
    promise: str                            # how often it should be read, in plain words
    groups: Tuple[str, ...] = ()
    prefix: str = ""
    ids: Tuple[str, ...] = ()
    primary: Tuple[str, ...] = ()
    fact: str = ""                          # a fact of gather() that gives the lane's last good read, when the register does not

    def has(self, row: Dict[str, Any]) -> bool:
        g = str(row.get("grp") or "")
        return (bool(self.prefix) and g.startswith(self.prefix)) or g in self.groups or row.get("id") in self.ids


WORLD_LANES: Tuple[Lane, ...] = (
    Lane("world_wire", "Global Desk: official wire (central banks, regulators, exchanges)", ("world-wire",), 0.5, 2.0,
         "the last time an official wire source answered (world_sources)", "Official wire", "every 30 minutes", prefix="wire-"),
    Lane("world_news", "Global Desk: media lane (publisher feeds, Google News, Currents)", ("world-news",), 1.0, 3.0,
         "the last time a media source answered (world_sources)", "Media", "every hour", groups=("news-india-media", "news-global-media", "news-discovery")),
    Lane("world_tone", "Global Desk: GDELT coverage and tone", ("world-gdelt",), 3.0, 6.0,
         "the last GDELT file counted (world_sources)", "GDELT coverage and tone", "every 3 hours", groups=("coverage-gdelt",),
         primary=("gdelt-gkg-en", "gdelt-gkg-translingual")),
    Lane("world_markets", "World markets: end-of-day reads (FRED, the Federal Reserve, Treasury, EIA, market feeds)", ("world-markets",), 30.0, 54.0,
         "the last market or official series fetched with figures (macro_meta glob.sources, world.quotes)", "Markets, end of day", "every 30 hours",
         fact="world_markets_read"),
    # task #654: either calendar decides; a full read of Nasdaq's (directly or through FinLit's relay) or of the ForexFactory stand-in keeps it fresh
    Lane("world_calendar", "World economic calendar (Nasdaq or its stand-in, Fed, ECB, BoJ)", ("world-calendar",), 24.0, 30.0,
         "the last full read of the release figures (Nasdaq's economic calendar, or the ForexFactory weekly calendar standing in)", "Economic calendar",
         "daily", groups=("calendar-official", "consensus"), primary=("nasdaq-econ-calendar", "ff-weekly-calendar"), fact="world_calendar_full"),
    Lane("world_stories", "Global Desk: stories (clustering)", ("world-cluster",), 1.0, 3.0,
         "the last item placed in a story or checked by the clusterer (news_items)", "Story clusters", "every hour", fact="world_stories_placed"),
    Lane("world_tags", "Global Desk: story impact tags", ("world-tag",), 1.0, 3.0,
         "the last run of the story tagger (world_meta)", "Driver labels", "every hour", fact="world_tags_run"),
    Lane("world_events", "Global Desk: impact engine v2 (event types, gate, cards)", ("world-classify",), 1.0, 3.0,
         "the last run of the impact engine v2 (world_meta)", "Event types", "every hour", fact="world_classify_run"),
    Lane("world_gauges", "Global Desk: FinLit gauges", ("world-gauges",), 3.0, 6.0,
         "the last run of the gauges job (macro_meta world.gauges)", "FinLit gauges", "every 3 hours",
         ids=("yahoo-chart", "imf-portwatch", "drewry-wci", "worldbank-pinksheet", "ecb-policy-rates", "boe-bank-rate", "boj-api"), fact="world_gauges_ran"),
)

_ADDR = re.compile(r"https?://[^\s;,)]+")
_CAPS = re.compile(r"\b[A-Z][A-Z0-9_]*\b")
_KEY_ENDS = ("_KEY", "_TOKEN", "_SECRET")


def _plain(text: Any, n: int = 120) -> str:
    """A source's last error, fit for the public /api/jobs/status: no address (only its host), no key name, one short line."""
    t = str(text or "").replace("\n", " ").strip()
    t = _ADDR.sub(lambda m: urlparse(m.group(0)).hostname or "an address", t)
    t = _CAPS.sub(lambda m: "a key" if m.group(0).endswith(_KEY_ENDS) else m.group(0), t)   # one pass over each capitals word, no backtracking
    return t[:n] + ("…" if len(t) > n else "")


def _late_sources(rows: List[Dict[str, Any]], now: datetime) -> List[str]:
    """The lane's sources that are failing or behind their own staleness threshold (register.health), each with when it last answered."""
    from ..world.register import health
    out = []
    for r in sorted(rows, key=lambda r: (r.get("last_success_at") or datetime.min.replace(tzinfo=timezone.utc))):
        h = health(r, now)
        if h not in ("failing", "stale"):
            continue
        ok = r.get("last_success_at")
        since = f"last answered {fmt_ist(ok)}" if ok else "has not answered yet"
        why = f": {_plain(r.get('last_error'))}" if h == "failing" and r.get("last_error") else ""
        out.append(f"{r.get('name') or r.get('id')} ({'not answering' if h == 'failing' else 'behind'}, {since}{why})")
    return out


def judge_lane(lane: Lane, f: Dict[str, Any], now: datetime) -> Dataset:
    """A world lane: its age is the last good read (the lane's own fact, else the newest answer of its register rows; for a lane with a deciding
    source, that source's). The detail names every late source. A lane whose deciding source never answered while its other sources hold data
    is stale with the reason, never "unknown" (the world_calendar line while Nasdaq's calendar fails, seen live on 10 Dec 2026)."""
    rows = [r for r in (f.get("world_sources") or []) if lane.has(r) and r.get("enabled", True)]
    prim = [r for r in rows if r.get("id") in lane.primary]
    oks = [r["last_success_at"] for r in rows if r.get("last_success_at")]
    newest = f.get(lane.fact) if lane.fact else None
    if lane.primary:
        p_ok = [r["last_success_at"] for r in prim if r.get("last_success_at")]
        newest = max([x for x in (newest, *p_ok) if x is not None], default=None)
    elif newest is None and oks:
        newest = max(oks)
    late = _late_sources(rows, now) if rows else []
    extra = list(f.get(lane.key + "_late") or [])
    note = ("; late: " + "; ".join(late[:3]) + (f"; and {len(late) - 3} more" if len(late) > 3 else "")) if late else ""
    if extra:
        note += "; not read on the last try: " + "; ".join(extra[:3]) + (f"; and {len(extra) - 3} more" if len(extra) > 3 else "")
    by = f.get(lane.key + "_by")      # which source gave the last full read (the calendar: Nasdaq, Nasdaq through the relay, or the stand-in)
    ds = judge_age(lane.key, lane.label, list(lane.jobs), newest, now, lane.fresh_h, lane.stale_h,
                   lane.basis + (f"; last full read from {by}" if by and newest is not None else "") + note)
    if newest is None:
        others = max(oks, default=None) if oks else f.get(lane.key + "_data")
        if others is not None or (lane.primary and prim):
            who = " and ".join(str(r.get("name") or r.get("id")) for r in prim) or "its sources"
            why = "; ".join(_plain(r.get("last_error")) for r in prim if r.get("last_error"))
            ds.status = "stale"
            ds.actual = fmt_ist(others) if isinstance(others, datetime) else None
            ds.detail = (f"{who} {'have' if len(prim) > 1 else 'has'} not given a good read yet" + (f" ({why})" if why else "") +
                         (f"; the lane's other sources last answered {fmt_ist(others)}" if isinstance(others, datetime) else "") + note)
        else:
            ds.detail = f"no read yet: {lane.basis}" + note
    elif ds.status == "fresh" and lane.primary and prim and all((r.get("last_error_at") and (not r.get("last_success_at") or r["last_error_at"] > r["last_success_at"])) for r in prim):
        ds.status = "late"     # the deciding source's last attempt failed: the figures shown are from its last good read
    return ds


def _when_of(v: Any) -> Optional[datetime]:
    try:
        t = datetime.fromisoformat(str(v)) if v else None
    except ValueError:
        return None
    return t.replace(tzinfo=timezone.utc) if t and not t.tzinfo else t


def _markets_facts(glob: Any, quotes: Any, now: datetime) -> Dict[str, Any]:
    """The markets lane from the world-markets job's own notes: glob.sources (an official series' last download, only when it came) and
    world.quotes (a market series' last attempt and, when it did not come, why)."""
    load = lambda v: (json.loads(v) if isinstance(v, str) else v) or {}   # noqa: E731
    got: List[datetime] = []
    late: List[str] = []
    for k, v in load(glob).items():
        t = _when_of(v.get("fetchedAt")) if isinstance(v, dict) else None
        if t:
            got.append(t)
    for k, v in load(quotes).items():
        if not isinstance(v, dict):
            continue
        t = _when_of(v.get("fetchedAt"))
        if t and not v.get("why"):
            got.append(t)
        elif v.get("why"):
            late.append(f"{k} ({_plain(v['why'], 80)})")
    return {"world_markets_read": max(got, default=None), "world_markets_late": sorted(late)}


def calendar_facts(body: Any) -> Dict[str, Any]:
    """The calendar lane's last full read from the world-calendar job's notes (task #654): Nasdaq's ("full", "full_via") or the ForexFactory
    stand-in's ("standin_full"), the newer of the two, and a name for it."""
    try:
        m = (json.loads(body) if isinstance(body, str) else body) or {}
    except ValueError:
        m = {}
    nas, ff = _when_of(m.get("full")), _when_of(m.get("standin_full"))
    if nas is None and ff is None:
        return {"world_calendar_full": None, "world_calendar_by": None}
    if ff is None or (nas is not None and nas >= ff):
        return {"world_calendar_full": nas, "world_calendar_by": "Nasdaq through FinLit's relay" if m.get("full_via") == "relay" else "Nasdaq"}
    return {"world_calendar_full": ff, "world_calendar_by": "the ForexFactory weekly calendar (standing in for Nasdaq)"}


def judge_world_lanes(f: Dict[str, Any], now: datetime) -> List[Dataset]:
    return [judge_lane(lane, f, now) for lane in WORLD_LANES]


def lanes_public() -> List[Dict[str, Any]]:
    """The lanes and their promises, for the Console and the methodology page."""
    return [{"key": x.key, "lane": x.lane, "label": x.label, "promise": x.promise, "freshH": x.fresh_h, "staleH": x.stale_h, "basis": x.basis,
             "jobs": list(x.jobs)} for x in WORLD_LANES]


def judge_score_lag(lag: Dict[str, Any], now: datetime, visitors: bool) -> Dataset:
    """Scores that follow their inputs (scorelive.py). A Prism rating that is behind a quarter the FinLit IQ already holds is late after 6 hours (the real-time
    job should have caught up within minutes) and stale after 30 (the nightly batch has also missed it). While the market is open and visitors are on the
    site, the live FinLit IQ recompute must have run within the last hour (the quote job drives it)."""
    ds = Dataset("score_lag", "Scores following filings and prices", ["scores-live", "prism"], expected="Prism not behind a filed quarter for over 6 h")
    n, since = int(lag.get("prism_behind") or 0), lag.get("prism_behind_since")
    worst = 0.0
    if n and since:
        s = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
        worst = (now - s).total_seconds() / 3600
    ds.lag, ds.lagUnit = n, "companies"
    ds.actual = f"{n} behind, queue {int(lag.get('queue') or 0)}"
    if n and worst > 30:
        ds.status = "stale"
    elif n and worst > 6:
        ds.status = "late"
    ds.detail = f"{n} Prism ratings are behind a filed quarter (oldest wait {worst:.0f} h)" if n else "no Prism rating is behind a filed quarter"
    wp = int(lag.get("prism_waiting_provider") or 0)
    if wp:     # their own source has no figures for the new quarter yet: retried when the provider updates, never counted as late
        ds.detail += f"; {wp} more wait for the data provider's figures for the new quarter"
    live = lag.get("live_newest")
    if market_open(now) and visitors:
        if live is None:
            ds.detail += "; no live IQ recompute recorded yet"
        else:
            lv = live if live.tzinfo else live.replace(tzinfo=timezone.utc)
            age = (now - lv).total_seconds() / 60
            ds.detail += f"; newest live IQ recompute {age:.0f} min ago"
            if age > 180 and ds.status == "fresh":
                ds.status = "late"
    return ds


CLOSE_RUN_BY = time(16, 50)      # IST: the closing prices' run is due at 15:50 and promised within the hour (registry.py listing, Sla.market_hours)


def quotes_newest(f: Dict[str, Any], now: datetime) -> Optional[datetime]:
    """The time the Stock quotes dataset is judged by (28 Dec 2026, for #899, the coordinator): in market hours the newest shared live price's trade
    time (livequote), which is what pages and search show, when one is held; the listing table's time is when that table was written, not when a
    price traded (28 Dec: "09:06 IST" at 09:35 while the live prices were of 09:40, and the other way round once quotes stopped). Outside market
    hours, and with no shared price held, the listing table's time as before (the closing run's prices trade just before 15:30)."""
    live = f.get("live_newest")
    if market_open(now) and live is not None:
        return live
    return f.get("listing_newest")


def judge_quotes(newest: Optional[datetime], now: datetime, found_target: Optional[date], exp: date) -> Dataset:
    """Stock quotes: during market hours the newest quote must be minutes old; outside them the newest quote must be the last close's."""
    jobs = ["listing", "quotes"]
    if newest is None:
        return Dataset("quotes", "Stock quotes", jobs, status="unknown", detail="no quotes held")
    n = newest if newest.tzinfo else newest.replace(tzinfo=timezone.utc)
    age_min = (now - n).total_seconds() / 60
    if market_open(now):
        ds = Dataset("quotes", "Stock quotes", jobs, expected="within 60 minutes (market open)", actual=fmt_ist(n), lag=round(age_min), lagUnit="minutes")
        ds.status = "fresh" if age_min <= 60 else "late" if age_min <= 180 else "stale"
        return ds
    i = ist(now)
    today_close = datetime.combine(i.date(), time(15, 30), IST)
    if is_weekday(i.date()) and today_close <= i < session_ready_at(i.date()):
        # 24 Dec 2026: between the close and 18:30 the previous close's quote was enough, so prices frozen at 10:31 IST read "fresh" from 15:30 on.
        # The closing run is due at 15:50 (registry.py listing): until CLOSE_RUN_BY a quote of the session's last hour is what must be there, then one
        # taken after the close. "late", not "stale": the listing job owes the run itself (due.close_owed_since)
        ds = Dataset("quotes", "Stock quotes", jobs, expected=f"taken after the {i.date().isoformat()} close", actual=fmt_ist(n), lag=round(age_min), lagUnit="minutes")
        if n < today_close and (n < today_close - timedelta(minutes=60) or i.time() >= CLOSE_RUN_BY):
            ds.status, ds.detail = "late", "the newest quote was taken before today's close"
        return ds
    # outside market hours: the newest quote must have been taken at or after the close of the expected session
    close = datetime.combine(exp, time(15, 30), IST)
    ds = Dataset("quotes", "Stock quotes", jobs, expected=f"taken after the {exp.isoformat()} close", actual=fmt_ist(n), lag=round(age_min), lagUnit="minutes")
    if n >= close:
        return ds
    over = (now - (session_ready_at(exp) + timedelta(hours=0))).total_seconds() / 3600
    if over < 0:       # the close is final from 18:30; until then the previous close's quote is what must be there
        prev_close = datetime.combine(_prev_weekday(exp), time(15, 30), IST)
        ds.status = "fresh" if n >= prev_close else "late"
        return ds
    ds.status = "late" if over < 14 else "stale"
    ds.detail = "the newest quote was taken before the close"
    return ds


def judge_technicals(total: int, behind: int, newest_bar: Any, expected: date, now: datetime, no_newer: int = 0) -> Dataset:
    """Technical views: the share of Prism reports whose bar date is older than the expected session."""
    a = _d(newest_bar)
    ds = Dataset("technicals", "Technical views", ["technicals"], expected=expected.isoformat(), actual=a.isoformat() if a else None)
    if total <= 0:
        ds.status, ds.detail = "unknown", "no Prism reports yet"
        return ds
    share = behind / total
    ds.lag, ds.lagUnit = behind, "reports"
    ds.detail = f"{behind} of {total} reports ({share:.0%}) are behind the expected session" + (f"; {no_newer} more have no newer trading day from the price provider (not traded or suspended)" if no_newer else "")
    if share <= 0.02:
        return ds
    over = (now - (session_ready_at(expected) + timedelta(hours=1))).total_seconds() / 3600
    if over < 0:
        return ds           # the new session's bars are not due yet
    ds.status = "stale" if (share > 0.25 and over >= 10) else "late"
    return ds


def results_detail(b: Dict[str, Any]) -> str:
    """The plain-words sentence for /api/jobs/status: which bucket holds how many companies and why."""
    ours, wait, gave, queued, filled = b["ours_to_fix"], b["waiting_for_provider"], b["gave_up"], b["queued"], b["filled"]
    if ours["count"]:
        why = "; ".join(f"{n} x {r}" for r, n in (b.get("oursReasons") or {}).items())
        head = f"FOR US TO FIX: {ours['count']} (oldest declaration {ours['oldest']}): {why}"
    else:
        head = "Nothing for us to fix"
    parts = [f"waiting for the provider: {wait['count']} (we asked in the last 12 h and the provider has not published the quarter yet; oldest declaration {wait['oldest'] or 'none'}; information, not an alarm)"]
    if queued["count"]:
        parts.append(f"queued: {queued['count']} (declared today, the next hourly run asks)")
    parts.append(f"gave up chasing every run: {gave['count']} (declared 5 to 14 days ago, still not published; asked once a day; oldest {gave['oldest'] or 'none'}; not an alarm)")
    parts.append(f"figures held: {filled['count']}")
    return head + "; " + "; ".join(parts)


def judge_results(waiting: Any, today: date, declared: int, buckets: Optional[Dict[str, Any]] = None) -> Dataset:
    """Results: companies whose declaration date has passed. The status is judged ONLY on the companies that are ours to fix (the provider has the quarter and
    we did not fill it, or we did not ask in time): stale when one of them has waited 2+ days, late otherwise.
    Companies the provider has not published yet (waiting_for_provider), ones given up on after 4 days (gave_up) and those declared today and not asked yet
    (queued) are listed with counts but never make the dataset late or stale.
    `buckets` is the summary from results_light.summarise_buckets; without it `waiting` (a list of declaration dates of companies with no figures) is judged the
    old way: every one of them counts as ours to fix."""
    ds = Dataset("results", "Quarterly results", ["results", "results-light"], expected="figures within 6 hours of the declaration, unless the provider has not published them")
    if buckets is None:
        old = [d for d in waiting if (today - d).days >= 2]
        yest = [d for d in waiting if (today - d).days == 1]
        ds.actual = f"{len(waiting)} of {declared} declared companies waiting for figures"
        ds.lag, ds.lagUnit = (today - min(waiting)).days if waiting else 0, "days"
        ds.detail = f"{len(old)} waiting since 2+ days, {len(yest)} since yesterday, {len(waiting) - len(old) - len(yest)} today; oldest declaration {min(waiting).isoformat() if waiting else 'none'}"
        ds.status = "stale" if old else "late" if yest else "fresh"
        return ds
    open_n = sum(buckets[k]["count"] for k in ("ours_to_fix", "waiting_for_provider", "queued", "gave_up"))
    ds.actual = f"{open_n} of {buckets.get('declared', declared)} declared companies waiting for figures"
    oldest = buckets["ours_to_fix"]["oldest"]
    ds.lag, ds.lagUnit = ((today - date.fromisoformat(oldest)).days if oldest else 0), "days"
    ds.detail = results_detail(buckets)
    ds.buckets = {k: buckets[k] for k in ("filled", "waiting_for_provider", "queued", "gave_up", "ours_to_fix")}
    ds.buckets["oursReasons"], ds.buckets["oursSample"] = buckets.get("oursReasons", {}), buckets.get("oursSample", [])
    ds.status = buckets.get("oursSeverity") or "fresh"
    return ds


def judge_calendar(upcoming: int, ran_at: Optional[datetime], now: datetime) -> Dataset:
    ds = judge_age("results_calendar", "Results calendar", ["calendars"], ran_at, now, 3.0, 12.0, active=(8, 23))      # the calendars job runs 08:00 to 23:59 IST only
    ds.detail = f"{upcoming} upcoming results dates held"
    if upcoming == 0 and ds.status == "fresh":
        ds.status, ds.detail = "late", "no upcoming results dates are held at all"
    return ds


def judge_nav(newest_nav: Any, now: datetime) -> Dataset:
    """Mutual fund NAV: AMFI publishes by about 11 pm IST. Expected NAV date = the last business day that has passed 23:30 (so yesterday's, until tonight)."""
    ist_now = ist(now)
    d = ist_now.date() if ist_now.time() >= time(23, 30) else ist_now.date() - timedelta(days=1)
    while not is_weekday(d):
        d -= timedelta(days=1)
    a = _d(newest_nav)
    ds = Dataset("mf_nav", "Mutual fund NAV", ["mf"], expected=d.isoformat(), actual=a.isoformat() if a else None)
    if a is None:
        ds.status, ds.detail = "unknown", "no NAV held"
        return ds
    lag = 0
    t = d
    while t > a and lag < 30:
        t -= timedelta(days=1)
        if is_weekday(t):
            lag += 1
    ds.lag, ds.lagUnit = lag, "business days"
    ds.status = "fresh" if a >= d else "late" if lag <= 1 else "stale"     # one business day behind can be an AMFI holiday
    return ds


def judge_weekly(key: str, label: str, jobs: List[str], newest: Any, today: date, fresh_days: int, stale_days: int) -> Dataset:
    a = _d(newest)
    ds = Dataset(key, label, jobs, expected=f"within {fresh_days} days", actual=a.isoformat() if a else None)
    if a is None:
        ds.status, ds.detail = "unknown", "no data held"
        return ds
    ds.lag, ds.lagUnit = (today - a).days, "days"
    ds.status = "fresh" if ds.lag <= fresh_days else "late" if ds.lag <= stale_days else "stale"
    return ds


def judge_bse_filings(m: Dict[str, Any], today: date) -> Dataset:
    """Task #946: the filings of BSE-only companies, from the row the filing check keeps. No owning job: no run of ours brings what the source lacks, so
    nothing is forced; stale alerts the team once and shows on the status page until they arrive again."""
    from ..bsefilings import alarm_text
    n = int(m.get("missingDays") or 0)
    ds = Dataset("bse_filings", "Filings of BSE-only companies", [], expected=m.get("checkedTo"), actual=m.get("heldUntil"), lag=n, lagUnit="trading days")
    ds.status = "stale" if m.get("state") == "missing" else "late" if n else "fresh"
    ds.detail = alarm_text(m) or "the newest trading day with BSE-only filings beside NSE's"
    return ds


FUND_HOUSE_STALE_DAYS = 10    # a house's month is due by the 10th of the next month (SEBI); HDFC's factsheet comes two to three weeks after the month end


def judge_fund_houses(houses: List[Dict[str, Any]], today: date) -> Dataset:
    """Task #493 (C5): has every fund house's monthly portfolio for the latest month due been loaded? houses: [{title, blocked, latest}] (fund_files.
    latest_by_house). A month is due by the 10th of the next month; from then a house behind makes the dataset late, and stale ten days later. HDFC and
    Kotak were missing for October 2026 and nothing said so: their sites refuse the server (the owner's rule: the job never goes around a block), so a
    person uploads their files (Console > Data health > Fund house files). The job owns the dataset only while a house it can read is behind; a house that
    only an upload can fill is named with that step instead (forcing the job again would not fetch it)."""
    from ..fund_files import month_due, month_label
    due = month_due(today)
    due_by = (due + timedelta(days=1)).replace(day=10)
    # by month, not by day: a house's file is dated its last working day (Franklin and quant: 30 Oct 2026), which is the month due all the same
    behind = [h for h in houses if not h.get("latest") or (_d(h["latest"]).year, _d(h["latest"]).month) < (due.year, due.month)]
    ds = Dataset("fund_portfolios", "Fund house portfolios", ["portfolios"] if any(not h.get("blocked") for h in behind) else [],
                 expected=f"{month_label(due)} for every fund house (due by {due_by.day} {month_label(due_by)})",
                 actual=f"{len(houses) - len(behind)} of {len(houses)} fund houses")
    if not houses:
        ds.status, ds.detail = "unknown", "no fund house list"
        return ds
    if not behind:
        ds.lag, ds.lagUnit = 0, "fund houses"
        return ds

    def word(h: Dict[str, Any]) -> str:
        have = f"latest {month_label(_d(h['latest']))}" if h.get("latest") else "none loaded"
        return f"{h['title']} ({have}{'; its site refuses the server, so its file is uploaded on Console > Data health > Fund house files' if h.get('blocked') else ''})"
    ds.lag, ds.lagUnit = len(behind), "fund houses"
    ds.status = "late" if (today - due_by).days <= FUND_HOUSE_STALE_DAYS else "stale"
    ds.detail = f"{month_label(due)} not loaded for: " + "; ".join(word(h) for h in behind) + "."
    return ds


def judge_report_copies(newest: Any, today: date) -> Dataset:
    """My investments report's month-end copies (task #957): made on the morning of the 1st, late on the 2nd, stale from the 4th."""
    d = _d(newest)
    want = (today.replace(day=1) - timedelta(days=1)).replace(day=1)
    behind = d is not None and d < want
    status = "fresh" if not behind or today.day < 2 else "late" if today.day < 4 else "stale"
    return Dataset("report_copies", "My investments report: month-end copies", ["report-copies"], status, expected=want.isoformat()[:7], actual=d.isoformat()[:7] if d else None,
                   detail="the newest month with a copy (report_copies)")


def judge_index(newest_t: Optional[float], now: datetime, visitors: bool) -> Dataset:
    ds = Dataset("index_levels", "Index levels", [], expected="fetched on demand while a visitor is looking")
    if newest_t is None:
        ds.status, ds.detail = "unknown", "no index level cached"
        return ds
    age = now.timestamp() - newest_t
    ds.actual, ds.lag, ds.lagUnit = fmt_ist(datetime.fromtimestamp(newest_t, timezone.utc)), round(age / 60), "minutes"
    if market_open(now) and visitors:
        ds.status = "fresh" if age <= 600 else "late" if age <= 1800 else "stale"
        ds.expected = "within 10 minutes while the market is open and someone is looking"
    return ds


def judge_system(disk_pct: Optional[float], db_mb: Optional[float]) -> Dict[str, Any]:
    return {"diskPercent": disk_pct, "diskAlertAt": DISK_ALERT_PCT, "diskOk": disk_pct is None or disk_pct < DISK_ALERT_PCT, "databaseMb": db_mb}


def assemble(datasets: List[Dataset], system: Dict[str, Any], credentials: List[Dict[str, str]], now: datetime) -> Dict[str, Any]:
    stale = [d.key for d in datasets if d.status == "stale"]
    late = [d.key for d in datasets if d.status == "late"]
    return {"checkedAt": now.isoformat(timespec="seconds"), "dataFresh": not stale, "stale": stale, "late": late,
            "datasets": [asdict(d) for d in datasets], "system": system, "credentials": credentials}


# ------------------------------------------------------------------------------------------------ reading the facts
async def _one(conn: Any, sql: str, *args: Any) -> Any:
    try:
        return await conn.fetchval(sql, *args)
    except Exception as exc:
        log.warning("freshness fact failed (%s): %s", type(exc).__name__, sql[:60])
        return None


async def gather(store: Any, now: datetime) -> Dict[str, Any]:
    today = ist(now).date()
    f: Dict[str, Any] = {}
    try:   # 28 Dec 2026 (for #899): the newest shared live price's trade time (livequote), what pages and search show in market hours
        from ..livequote import newest as live_newest
        f["live_newest"] = await live_newest(store.redis)
    except Exception:
        f["live_newest"] = None
    async with store.pool.acquire() as conn:
        f["listing_newest"] = await _one(conn, "SELECT max(updated_at) FROM listing_quotes")
        f["price_ref"] = await _one(conn, "SELECT max(day) FROM price_daily WHERE symbol = ANY($1)", list(REFERENCE))
        f["scores_newest"] = await _one(conn, "SELECT max(updated_at) FROM scores")
        f["prism_newest"] = await _one(conn, "SELECT max(generated_at) FROM prism_reports")
        f["calendars_ran"] = None
        raw = await _one(conn, "SELECT value FROM mf_meta WHERE key = 'run:refresh-calendars'")
        if raw:
            v = json.loads(raw) if isinstance(raw, str) else raw
            try:
                f["calendars_ran"] = datetime.fromisoformat(v["at"])
            except Exception:   # nosec B110
                pass
        f["results_upcoming"] = int(await _one(conn, "SELECT count(*) FROM feed_items WHERE kind = 'result' AND item_date >= $1", today) or 0)
        f["ipo_updated"] = await _one(conn, "SELECT max(updated_at) FROM ipos")
        # Global Desk Part 1: the world data store's newest close of the US 10-year yield (H.15), of Brent (EIA) and of the S&P 500 (FRED)
        f["world_rates_newest"] = await _one(conn, "SELECT max(date) FROM world_quotes_daily WHERE symbol = 'us10y'")
        f["world_crude_newest"] = await _one(conn, "SELECT max(date) FROM world_quotes_daily WHERE symbol = 'brent'")
        f["world_indices_newest"] = await _one(conn, "SELECT max(date) FROM world_quotes_daily WHERE symbol = 'sp500'")
        # Global Desk Part 8: the economic calendar's last full read of the release figures (macro_meta world.calendar): Nasdaq's 15 days
        # ("full", set only when Nasdaq answered every day, directly or through the relay: "full_via") or the stand-in's week ("standin_full",
        # task #654), whichever is newer, and which one it was
        f.update(calendar_facts(await _one(conn, "SELECT body FROM macro_meta WHERE key = 'world.calendar'")))
        # Global Desk Parts 3, 4, 5, 8 and 26 (lanes, Part 12): every source in use with its health columns; each lane takes its own rows
        # (official wire: wire-*; media: the media groups; GDELT; the calendar; the gauges' feeds) and names the late ones
        try:
            f["world_sources"] = [dict(r) for r in await conn.fetch(
                "SELECT id, name, grp, delay, max_age_h, enabled, last_success_at, last_error_at, last_error, newest_item_at FROM world_sources "
                "WHERE status = 'active'")]
        except Exception as exc:
            log.warning("freshness fact failed (%s): world_sources", type(exc).__name__)
            f["world_sources"] = None
        # the clusterer's last placed item (world/cluster.py, job world-cluster; the press publishes around the clock, so a quiet hour means the
        # job is not running)
        f["world_stories_placed"] = await _one(conn, "SELECT max(clustered_at) FROM news_items WHERE clustered_at IS NOT NULL")
        # Global Desk Part 10: the last run of the story tagger (world/impact.py, job world-tag), kept in world_meta
        f["world_tags_run"] = await _one(conn, "SELECT updated_at FROM world_meta WHERE key = 'world_tag_run'")
        # Global Desk Part 11: the newest edition of the India pre-open brief or evening wrap (world/brief.py, job world-brief)
        f["world_brief_built"] = await _one(conn, "SELECT max(built_at) FROM world_briefs")
        # Part 15: the last run of the impact engine v2 (world/classify.py, job world-classify)
        f["world_classify_run"] = await _one(conn, "SELECT updated_at FROM world_meta WHERE key = 'world_classify_run'")
        # Part 12: the markets lane (Part 1's world-markets job): the newest series fetched with figures, and the series not read (the reason);
        # the gauges lane (Part 26): the gauges job's last run
        f.update(_markets_facts(await _one(conn, "SELECT body FROM macro_meta WHERE key = 'glob.sources'"),
                                await _one(conn, "SELECT body FROM macro_meta WHERE key = 'world.quotes'"), now))
        g = await _one(conn, "SELECT body FROM macro_meta WHERE key = 'world.gauges'")
        f["world_gauges_ran"] = _when_of((json.loads(g) if isinstance(g, str) else g or {}).get("ran"))
        f["world_calendar_data"] = await _one(conn, "SELECT max(updated_at) FROM econ_events")
        f["macro_outlook_run"] = await _one(conn, "SELECT max(finished_at) FROM macro_run_log WHERE status IN ('ok', 'partial')")
        f["flows_newest"] = await _one(conn, "SELECT max(d) FROM flows_daily")
        f["mf_nav"] = await _one(conn, "SELECT max(nav_date) FROM mf_schemes WHERE active")
        f["report_copy_month"] = await _one(conn, "SELECT max(month) FROM report_copies")
        f["mf_score_run"] = await _one(conn, "SELECT max(run_date) FROM mf_scores")
        f["etf_price"] = await _one(conn, "SELECT max(price_date) FROM etf_funds WHERE active")
        # 26 Nov 2026: the close the ready-made screens are built on (they read "Updated after the 23 Nov close" on 26 Nov and nothing said so)
        f["lists_day"] = await _one(conn, "SELECT max(as_of) FROM preset_results")
        # 26 Nov 2026: the newest day whose official closes are in for most companies (at least 90% of the busiest day of the last three weeks)
        f["closes_day"] = await _one(conn, "WITH c AS (SELECT day, count(*) AS n FROM daily_candles WHERE day >= current_date - 21 GROUP BY day) "
                                           "SELECT max(day) FROM c WHERE n >= 0.9 * (SELECT max(n) FROM c)")
        f["news_newest"] = await _one(conn, "SELECT max(item_date) FROM feed_items WHERE kind = 'news'")
        f["bse_filings"] = await _one(conn, "SELECT body FROM flows_meta WHERE key = 'bse-filings:held'")     # task #946 (finlit/bsefilings.py)
        f["leadership"] = await _one(conn, "SELECT max(as_of) FROM leadership")
        f["ownership_built"] = None     # the last COMPLETED run of the ownership job (an idle night changes no row, so row dates would look late)
        raw = await _one(conn, "SELECT value FROM mf_meta WHERE key = 'run:refresh-ownership'")
        if raw:
            v = json.loads(raw) if isinstance(raw, str) else raw
            try:
                f["ownership_built"] = datetime.fromisoformat(v["at"])
            except Exception:   # nosec B110
                pass
        f["db_mb"] = await _one(conn, "SELECT pg_database_size(current_database()) / 1048576.0")
        f["tech_total"] = int(await _one(conn, "SELECT count(DISTINCT symbol) FROM prism_reports") or 0)
    from ..prism_technical import current_target
    expected = expected_session(now)
    target = await current_target(store.redis, now)
    f["tech_target"] = target
    # count the reports behind the session the judgement shows (the expected one), not behind the technicals job's newest target: while that job is still
    # working through a new session every report not reached yet counted as "behind" a session that was not due (12 Nov 2026: "expected 11 Nov, 867 behind")
    tech_cut = effective_expected(now, target)
    async with store.pool.acquire() as conn:
        behind_rows = await conn.fetch("SELECT symbol FROM (SELECT symbol, min(COALESCE(card->>'technicalBarDate', report #>> '{technicalAssessment,asOf}')) AS bar "
                                       "FROM prism_reports GROUP BY symbol) t WHERE bar IS NULL OR bar < $1", tech_cut.isoformat())
    # A company the price provider has no newer daily bar for (not traded that session, or suspended) was checked by the technicals job, which keeps it until the
    # next day (prism_technical NONEW marker): there is nothing newer to show, so it is counted apart, never as "behind" (12 Nov 2026: 864 of 2217 "behind").
    no_newer = 0
    try:
        from ..prism_technical import NONEW_PREFIX
        syms = [r["symbol"] for r in behind_rows]
        for i in range(0, len(syms), 500):
            async with store.redis.pipeline(transaction=False) as pipe:
                for s_ in syms[i:i + 500]:
                    pipe.exists(NONEW_PREFIX + s_)
                no_newer += sum(1 for x in await pipe.execute() if x)
    except Exception:   # nosec B110 - all counted as behind, as before
        no_newer = 0
    f["tech_behind"], f["tech_no_newer"] = len(behind_rows) - no_newer, no_newer
    async with store.pool.acquire() as conn:
        f["tech_newest_bar"] = await _one(conn, "SELECT max(COALESCE(card->>'technicalBarDate', report #>> '{technicalAssessment,asOf}')) FROM prism_reports")
    try:
        from .. import scorelive
        f["score_lag"] = await scorelive.facts(store, now)
    except Exception as exc:
        log.warning("score-lag fact failed: %s", type(exc).__name__)
        f["score_lag"] = None
    try:
        from .. import sector_data
        f["sector_enabled"] = sector_data.enabled()
        try:
            import os as _os
            from .registry import build_jobs as _jobs, disabled_reason as _off
            f["sector_job_off"] = next((_off(j, _os.environ) for j in _jobs(_os.environ) if j.name == "sectors"), None)
        except Exception:   # nosec B110 - judged as before
            f["sector_job_off"] = None
        f["sector_board_date"] = sector_data.board_date()
    except Exception:    # the sector pages must never break the freshness report
        f["sector_enabled"], f["sector_board_date"] = False, None
    try:   # task #493 (C5): the newest month of holdings stored for each fund house
        from ..fund_files import BLOCKED, latest_by_house
        async with store.pool.acquire() as conn:
            f["fund_houses"] = [{"title": h.title, "blocked": h in BLOCKED, "latest": d} for h, d in await latest_by_house(conn)]
    except Exception as exc:     # the freshness report never breaks on one fact
        log.warning("fund-house months fact failed: %s", type(exc).__name__)
        f["fund_houses"] = None
    f["expected"] = expected
    try:   # Global Desk Part 24: the results of each offloaded task (the run ledger)
        from ..world.offload.ledger import freshness_facts
        async with store.pool.acquire() as conn:
            f["offload"] = await freshness_facts(conn)
    except Exception as exc:     # the freshness report never breaks on one fact
        log.warning("offload fact failed: %s", type(exc).__name__)
        f["offload"] = None
    try:
        raw = await store.redis.get("prism:tech:target")
        got = json.loads(raw) if raw else None
        f["found_target"] = date.fromisoformat(got["target"]) if got and got.get("expected") == expected.isoformat() else None
    except Exception:
        f["found_target"] = None
    try:
        from .. import indices
        raw = await store.redis.get(indices.DHAN_KEY)
        f["index_t"] = json.loads(raw)["t"] if raw else None
    except Exception:
        f["index_t"] = None
    try:
        from .. import wake
        f["visitors"] = await wake.visitor_active(store.redis)
    except Exception:
        f["visitors"] = False
    try:
        from ..results_light import bucket_facts
        b = await bucket_facts(store, today, now)
        f["results_declared"] = b["declared"]
        f["results_buckets"] = b
        f["results_waiting"] = []
    except Exception as exc:
        log.warning("results freshness fact failed: %s", type(exc).__name__)
        f["results_declared"], f["results_waiting"], f["results_buckets"] = 0, None, None
    return f


def evaluate_facts(f: Dict[str, Any], now: datetime, credentials: Optional[List[Dict[str, str]]] = None, disk: Optional[float] = None) -> Dict[str, Any]:
    today = ist(now).date()
    exp = effective_expected(now, f.get("found_target"))
    ds: List[Dataset] = []
    ds.append(judge_quotes(quotes_newest(f, now), now, f.get("found_target"), exp))
    ds.append(judge_session("daily_prices", "Daily price history", ["technicals", "ingest"], f.get("price_ref"), exp, now, 1.0, 14.0, "newest bar of the large reference companies"))
    ds.append(judge_index(f.get("index_t"), now, bool(f.get("visitors"))))
    ds.append(judge_technicals(int(f.get("tech_total") or 0), int(f.get("tech_behind") or 0), f.get("tech_newest_bar"), exp, now, int(f.get("tech_no_newer") or 0)))
    # only while the sector pages AND the sector job are switched on: with the job switched off by the founder's written exception (SECTORS_JOB), the board keeps the
    # last published data on purpose, and the console already says so as "switched off by configuration" (not a second, red "stale" line)
    if f.get("sector_enabled") and not f.get("sector_job_off"):
        # the sector job builds every morning on the previous session (5 Dec 2026, finlit/sector_feed.py): a session's board is due by 09:30 IST the next
        # morning (15 hours after its data is final at 18:30), late from then, stale a day later (a second morning missed)
        sec = judge_session("sectors", "Sector pulse", ["sectors"], f.get("sector_board_date"), exp, now, 15.0, 24.0, "board date (the last session it holds)")
        if sec.status == "late" and sec.actual and sec.expected and date.fromisoformat(sec.actual) < _prev_weekday(date.fromisoformat(sec.expected)):
            sec.status = "stale"      # two or more sessions missing: a second morning was missed, whichever session is due now
        sec.expected = f"{sec.expected}: the previous session's close, built every morning before the market opens"
        ds.append(sec)
    ds.append(judge_age("prism", "Prism ratings", ["prism"], f.get("prism_newest"), now, 30.0, 60.0))
    ds.append(judge_age("scores", "Retired overall scores (not shown)", ["score"], f.get("scores_newest"), now, 30.0, 60.0))
    if f.get("score_lag") is not None:
        ds.append(judge_score_lag(f["score_lag"], now, bool(f.get("visitors"))))
    if f.get("results_waiting") is not None:
        ds.append(judge_results(f["results_waiting"], today, int(f.get("results_declared") or 0), f.get("results_buckets")))
    ds.append(judge_calendar(int(f.get("results_upcoming") or 0), f.get("calendars_ran"), now))
    ipo = judge_age("ipo_calendar", "IPO calendar", ["calendars"], f.get("ipo_updated"), now, 30.0, 96.0)
    ds.append(ipo)
    flows = judge_session("flows", "FII / DII flows", ["flows"], f.get("flows_newest"), exp, now, 3.0, 16.0)
    ds.append(flows)
    ds.append(judge_age("macro_outlook", "Macro & Sector Outlook", ["macro-outlook"], f.get("macro_outlook_run"), now, 30.0, 54.0, "last successful scoring run"))
    ds.extend(judge_world(f.get("world_rates_newest"), f.get("world_crude_newest"), now, f.get("world_indices_newest")))
    # Part 12 (D79): every world lane against its promise (official wire 30 min, media 1 h, GDELT tone 3 h, markets 30 h, calendar daily, stories
    # and tags 1 h, gauges 3 h), naming the late sources; world_wire, world_news, world_calendar, world_stories and world_tags keep their keys
    ds.extend(judge_world_lanes(f, now))
    # Part 11: two editions a day (07:50 and 20:30 IST), at most 12 h 40 apart; a day without one is stale
    ds.append(judge_age("world_brief", "Global Desk: India pre-open brief and evening wrap", ["world-brief"], f.get("world_brief_built"), now, 14.0, 30.0,
                        "the newest edition built (world_briefs)"))
    ds.append(judge_nav(f.get("mf_nav"), now))
    if f.get("report_copy_month"):           # task #957: watched from the first copy on
        ds.append(judge_report_copies(f["report_copy_month"], today))
    ds.append(judge_age("fund_scores", "Fund scores", ["score-mf"], datetime.combine(_d(f["mf_score_run"]), time(12, 0), IST) if f.get("mf_score_run") else None, now, 40.0, 80.0))
    ds.append(judge_session("etf_prices", "ETF prices", ["etf"], f.get("etf_price"), exp, now, 3.0, 16.0))
    if f.get("fund_houses") is not None:
        ds.append(judge_fund_houses(f["fund_houses"], today))
    # the day's official closes for (nearly) every company: due by 19:30 IST, an hour after the exchanges' end-of-day files normally appear; stale at 22:30
    ds.append(judge_session("closing_prices", "Closing prices (every company)", ["eod-candles", "candles"], f.get("closes_day"), exp, now, 1.0, 3.0,
                            "the newest day with official closes for at least 90% of companies"))
    # the lists follow the exchange candles, which can arrive late in the evening: due by 02:30 IST (8 h after the data is final), stale 16 h later
    ds.append(judge_session("ready_lists", "Ready-made screens", ["presets", "candles"], f.get("lists_day"), exp, now, 8.0, 16.0,
                            "the close every ready-made list is built on"))
    ds.append(judge_weekly("news", "News and filings", ["calendars"], f.get("news_newest"), today, 3, 6))
    bse = f.get("bse_filings")
    bse = json.loads(bse) if isinstance(bse, str) else bse
    if bse and bse.get("state") in ("missing", "arriving"):
        ds.append(judge_bse_filings(bse, today))
    ds.append(judge_weekly("leadership", "Leadership labels", ["leadership"], f.get("leadership"), today, 9, 14))
    if f.get("ownership_built") is not None:
        ds.append(judge_age("ownership", "Ownership insights", ["ownership-insights"], f.get("ownership_built"), now, 40.0, 96.0))
    ticker = judge_quotes(f.get("listing_newest"), now, f.get("found_target"), exp)
    ticker.key, ticker.label = "ticker", "Ticker quotes"
    ds.append(ticker)
    if f.get("offload"):   # Global Desk Part 24: offloaded results (a failed run keeps the previous results and makes the dataset late at once)
        from ..world.offload.ledger import judge as judge_offload
        ds.extend(judge_offload(f["offload"], now))
    sysd = judge_system(disk if disk is not None else disk_percent(), f.get("db_mb"))
    return assemble(ds, sysd, credentials or [], now)


async def check(store: Any, signals: Any, now: datetime) -> Dict[str, Any]:
    f = await gather(store, now)
    creds = []
    try:
        for k, v in (await signals.credential_refused()).items():
            creds.append({"provider": k, "detail": v})
    except Exception:   # nosec B110
        pass
    return evaluate_facts(f, now, creds)
