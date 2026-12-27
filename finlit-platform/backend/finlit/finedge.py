"""Async FinEdge client.

The old backend made ~20–40 sequential `requests.get` calls with an 18 s timeout each, on the
request path. Here every endpoint for a stock is fetched concurrently (bounded by a semaphore so
we stay inside FinEdge rate limits), with retries on 429/5xx, and only ever by the worker.
"""

from __future__ import annotations

import asyncio
import gzip
import itertools
import json
import logging
import os
import random
import time
from contextvars import ContextVar
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import quote as urlquote

import httpx

from .config import Settings, get_settings
from .finedge_end import IST
from .normalize.common import parse_date

log = logging.getLogger("finlit.finedge")
from . import dataplatform as _dp  # noqa: E402  (Part 13: hides the key in httpx's own request logs, at any level)

FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "finedge"
RETRY_STATUS = {429, 500, 502, 503, 504}
OPTIONAL = object()  # marker: endpoint failure should not fail the bundle
# task #899 (23 Dec 2026): the days (IST) FinLit's stored copy of the statement and shareholding answers of the bundle being loaded was fetched, so
# the report can say the date of the figures it shows (provider_end.served_day). One list a load; the load's parallel requests share it.
_STORED: ContextVar[Optional[List[str]]] = ContextVar("finedge_stored_days", default=None)
STORED_DAY_PATHS = ("/financials/", "/shareholdings/")


def _note_stored(path: str, fetched_at: Any) -> None:
    days = _STORED.get()
    if days is None or not str(path).startswith(STORED_DAY_PATHS):
        return
    try:
        at = datetime.fromisoformat(str(fetched_at))
    except ValueError:
        return
    days.append((at.astimezone(IST) if at.tzinfo else at).date().isoformat())


THROTTLE_STATUS = {429, 503}      # "too many requests" / "busy": the provider is asking us to slow down, which is not a failure of the data
MAX_RETRY_AFTER = 120.0           # never wait longer than this on one provider instruction
PACE_STEP, PACE_MAX, PACE_DECAY = 0.5, 8.0, 0.7
YIELD_MAX_S, YIELD_WINDOW_S, YIELD_POLL_S = 12.0, 30.0, 0.5   # a bulk job holds back for at most 12 s of every 30 s while a visitor waits (FinEdgeClient.yield_to)
PACE_MAX_BOUNDED = 2.0            # the pace cap of a time-bounded job: a full rebuild fans out ~20 calls, and at 8 s each the queue alone is minutes   # adaptive pace: seconds between calls; doubles on a throttle, recovers on success


class FinEdgeError(RuntimeError):
    def __init__(self, path: str, status: Optional[int], message: str, retry_after: Optional[float] = None):
        super().__init__(f"{path}: {status} {message}")
        self.path, self.status, self.retry_after = path, status, retry_after

    @property
    def throttled(self) -> bool:
        """The provider said 'too many requests' / 'busy' (429, 503): slow down and ask again later; the company itself is fine."""
        return self.status in THROTTLE_STATUS


def parse_retry_after(value: Optional[str]) -> Optional[float]:
    """Retry-After as seconds (a number, or an HTTP date); None when absent or unreadable. Capped at MAX_RETRY_AFTER."""
    if not value:
        return None
    value = value.strip()
    try:
        secs = float(value)
    except ValueError:
        try:
            from email.utils import parsedate_to_datetime
            from datetime import datetime, timezone
            secs = (parsedate_to_datetime(value) - datetime.now(timezone.utc)).total_seconds()
        except Exception:
            return None
    return max(0.0, min(secs, MAX_RETRY_AFTER))


def backoff_delay(attempt: int, retry_after: Optional[float] = None, base: float = 0.5, cap: float = 30.0) -> float:
    """How long to wait before retry number `attempt` (0 = first retry): the provider's Retry-After when it sent one, else exponential with jitter
    (half to full of base*2^attempt, capped), so many callers do not come back at the same moment."""
    if retry_after is not None:
        return min(retry_after, MAX_RETRY_AFTER) + random.uniform(0, 0.25)
    d = min(cap, base * 2 ** attempt)
    return d * random.uniform(0.5, 1.0)


def _p(symbol: str) -> str:
    return urlquote(symbol.strip().upper(), safe="")


def bundle_requests(symbol: str, statement: str) -> Dict[str, Tuple[str, Dict[str, Any], float]]:
    """bundle key -> (path, params, timeout seconds). `statement` is consolidated | standalone."""
    s, t = _p(symbol), ("c" if statement == "consolidated" else "s")
    year = date.today().year
    return {
        "profile": (f"/company-profile/{s}", {}, 8),
        "peers": (f"/peers/{s}", {}, 8),
        "quote": ("/quote", {"symbol": symbol.upper()}, 5),
        "pl_annual": (f"/financials/{s}", {"statement_type": t, "statement_code": "pl", "period": "annual"}, 12),
        "bs_annual": (f"/financials/{s}", {"statement_type": t, "statement_code": "bs", "period": "annual"}, 12),
        "cf_annual": (f"/financials/{s}", {"statement_type": t, "statement_code": "cf", "period": "annual"}, 12),
        "pl_quarterly": (f"/financials/{s}", {"statement_type": t, "statement_code": "pl", "period": "quarterly"}, 12),
        "segments": (f"/segment-revenue/{s}", {"statement_type": t, "statement_code": "pl", "period": "annual"}, 10),
        "ratios_pr": (f"/ratios/{s}", {"statement_type": t, "ratio_type": "pr"}, 10),
        "ratios_le": (f"/ratios/{s}", {"statement_type": t, "ratio_type": "le"}, 10),
        "ratios_li": (f"/ratios/{s}", {"statement_type": t, "ratio_type": "li"}, 10),
        "ratios_ef": (f"/ratios/{s}", {"statement_type": t, "ratio_type": "ef"}, 10),
        "growth": (f"/financial-metrics/{s}", {"statement_type": t, "ratio_type": "gr"}, 10),
        "basic": (f"/basic-financials/{s}", {"statement_type": t, "statement_code": "pl"}, 10),
        "daily_quotes": (f"/daily-quotes/{s}", {"from": str(year - 6), "to": str(year)}, 15),
        "daily_price_ratios": (f"/daily-price-ratios/{s}", {"statement_type": t, "from": str(year - 1), "to": str(year)}, 12),
        "annual_price_ratios": (f"/annual-price-ratios/{s}", {"statement_type": t}, 10),
        "shareholding": (f"/shareholdings/pattern/{s}", {"period": "quarterly"}, 10),
        "dividends": (f"/dividend/{s}", {}, 8),
        "corporate_actions": ("/corporate-actions/all", {"symbol": symbol.upper(), "from_date": f"{year - 6}-01-01", "to_date": f"{year + 1}-12-31"}, 10),
        "announcements": ("/corp-announcements", {"symbol": symbol.upper(), "from_date": f"{year - 1}-01-01", "to_date": f"{year}-12-31"}, 8),
    }


# What the first paint of a report needs: every part its score, key metrics, returns, statements and ratios are worked out from, so what is shown at
# first is final and correct (a score from half the inputs would be a wrong number). A company opened before it is stored is built from these first;
# the parts that feed only the ownership, peers, segments and announcements/events blocks (LATER below) are fetched afterwards, at low priority, and
# those blocks fill in by themselves. Every CORE_PART of the worker is in this set.
ESSENTIAL_KEYS = ("profile", "quote", "pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "ratios_pr", "ratios_le", "ratios_li", "ratios_ef",
                  "growth", "basic", "daily_quotes", "daily_price_ratios", "dividends", "corporate_actions")

# Endpoints whose payload depends on consolidated vs standalone.
STATEMENT_KEYS = {"pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "segments", "ratios_pr", "ratios_le",
                  "ratios_li", "ratios_ef", "growth", "basic", "daily_price_ratios", "annual_price_ratios"}


def _has_rows(payload: Any) -> bool:
    """True when the payload carries data: a non-empty list, or an object with at least one non-empty value
    other than the echoed symbol / label fields (each endpoint wraps its rows under a different key)."""
    if isinstance(payload, dict):
        return any(bool(v) for k, v in payload.items() if k not in {"symbol", "stock_symbol", "company_name", "ratio_type", "status"})
    return bool(payload)


def _rows_of(payload: Any) -> list:
    rows = payload.get("financials") if isinstance(payload, dict) else payload
    return [r for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []


def latest_period_end(payload: Any) -> Optional[date]:
    ends = []
    for r in _rows_of(payload):
        d = parse_date(r.get("period_end")) or (parse_date(f"{r.get('year')}-03-31") if r.get("year") else None)
        if d:
            ends.append(d)
    return max(ends) if ends else None


def stale_reason(bundle: Dict[str, Any], standalone_annual: Any, standalone_quarterly: Any) -> Optional[Dict[str, Any]]:
    """None when the consolidated statements are current; else what is stale. Stale = the standalone latest quarter is at least two quarters
    (about 180 days) newer, or its latest financial year at least a year (about 360 days) newer."""
    cq, sq = latest_period_end(bundle.get("pl_quarterly")), latest_period_end(standalone_quarterly)
    ca, sa = latest_period_end(bundle.get("pl_annual")), latest_period_end(standalone_annual)
    q_stale = bool(cq and sq and (sq - cq).days >= 170)
    a_stale = bool(ca and sa and (sa - ca).days >= 360)
    if not (q_stale or a_stale):
        return None
    return {"consolidatedLatestQuarter": cq.isoformat() if cq else None, "standaloneLatestQuarter": sq.isoformat() if sq else None,
            "consolidatedLatestYear": ca.isoformat() if ca else None, "standaloneLatestYear": sa.isoformat() if sa else None}


# ---------------------------------------------------------------- fixture transport

def _load_fixture(name: str) -> Any:
    path = FIXTURE_DIR / name
    if name.endswith(".gz"):
        with gzip.open(path, "rt") as fh:
            return json.load(fh)
    return json.loads(path.read_text())


def fixture_transport(fixture_dir: Path = FIXTURE_DIR) -> httpx.MockTransport:
    """Serve recorded FinEdge payloads. Matching is by path plus the params the fixture recorded;
    statement_type, dates and token are ignored so any request shape the client makes resolves."""
    index = json.loads((fixture_dir / "index.json").read_text())["fixtures"]
    prefix = urlquote("/api/v1", safe="/")

    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.startswith(prefix):
            path = path[len(prefix):]
        params = dict(request.url.params)
        for entry in index:
            if entry["path"] != path:
                continue
            if all(str(params.get(k, "")).lower() == str(v).lower() for k, v in entry["match"].items()):
                return httpx.Response(200, json=_load_fixture(entry["file"]))
        return httpx.Response(404, json={"message": f"no fixture for {path}"})

    return httpx.MockTransport(handler)


# ---------------------------------------------------------------- client

class _NoLock:
    """An async context manager that does nothing (the normal-priority path of FinEdgeClient.get)."""
    async def __aenter__(self):
        return None

    async def __aexit__(self, *exc):
        return False


# 22 Dec 2026 (for #899, the coordinator's option 3): every LIVE FinEdge call (the visitor lane, drain-queue) is marked in this Redis sorted set
# while it is on the wire, member = a unique call id, score = the call's own deadline (epoch seconds). The FinEdge capture sends a request only when
# no live call is in flight (live_in_flight), so a visitor's call never waits behind it, while a steady stream of builds no longer stops it for a
# whole run. A mark whose process died expires by its own deadline (the call's timeout, 5 to 30 s): nothing can hold the capture back for ever.
LIVE_SET = "finedge:live"
_live_seq = itertools.count()
# A pre-warm build (drain-queue's low lane: a report's peers, and crawler requests) runs on the visitor lane's client but nobody waits for it, so
# its calls are not marked live: the capture must not stand aside for them. Set inside the low lane's own task (worker.drain_queue lane_low); the
# parts it fetches in parallel (asyncio.gather) inherit it, and nothing outside that task sees it.
PREWARM: ContextVar[bool] = ContextVar("finedge_prewarm", default=False)

# 26 Dec 2026 (task #938): about 670 of 852 build runs in 7 days ended at ingest-all's per-company cap, and a cut build threw away every part it
# had fetched (the bundle is gathered in memory and asyncio.wait_for cancels it), so the next try asked for all of them again and a company that
# needs more than the cap at a throttled pace could never finish. While ingest-all builds a company, each part it is answered is kept (KEEP_PARTS,
# set per company by worker.ingest_many) and the next try of a company whose last run was cut takes them instead of asking again.
KEEP_PARTS_S = 12 * 3600                                     # a kept part is used at most this long after it was fetched, then expires
NEVER_KEPT = frozenset({"quote", "daily_quotes", "daily_price_ratios"})   # prices and quotes: always asked live, never from a kept copy
# Redis is shared with members' sessions and caches (256 MB, saved to disk). Measured on a real-size bundle (RELIANCE's fixture): the kept parts
# of one company are about 23 KB of gzip (18 parts; prices and quotes are not kept), about 46 KB when both bases are fetched. At most this many
# companies keep parts at once, the oldest dropped first: about 14 MB at the worst (300 x 46 KB), for the 241 unbuilt companies of 26 Dec.
KEEP_PARTS_MAX = 300


# 26 Dec 2026 (task #938): a build of a company with no stored report (or of one cut at the cap last time) takes a part from the FinEdge
# capture's stored answer (finedge_raw, read through dataplatform.frozen: the exact request, never written) when that answer is fresh enough for
# the part, and asks FinEdge for the rest. The rules (capture_fit):
CAPTURE_AFTER_RESULTS = frozenset({"pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "segments", "ratios_pr", "ratios_le", "ratios_li",
                                   "ratios_ef", "growth", "basic", "annual_price_ratios"})   # stored after the latest results filing FinLit holds
CAPTURE_MAX_AGE_S = {"dividends": 86400, "profile": 7 * 86400, "peers": 7 * 86400}
CAPTURE_SHAREHOLDING = "shareholding"      # its newest quarter at least the latest quarter already due (21 days after the quarter's end, Reg 31)
REG31_DAYS = 21
# never from the stored copy: prices, price ratios, the quote (moved since), corporate actions and announcements (the capture asks them over other
# windows, so no stored answer is the build's own request anyway)


def _utcnow() -> datetime:
    from datetime import timezone
    return datetime.now(timezone.utc)


def _latest_due_quarter(now: datetime) -> Tuple[int, int]:
    """(year, month) of the newest quarter end whose shareholding pattern is due by now (the quarter's end + REG31_DAYS). Pure: tested."""
    from datetime import timedelta
    y = now.year
    ends = [date(yy, mm, dd) for yy in (y, y - 1, y - 2) for mm, dd in ((12, 31), (9, 30), (6, 30), (3, 31))]
    due = [e for e in ends if e + timedelta(days=REG31_DAYS) <= now.date()]
    newest = max(due)
    return newest.year, newest.month


def quarter_before(filed: date) -> Tuple[int, int]:
    """(year, month) of the newest quarter end strictly before a results filing's date: the quarter it reports on when the feed holds no period
    (a late filer reads as a later quarter, so its statements are asked live: the safe side). Pure: tested."""
    ends = [date(y, m, d) for y in (filed.year, filed.year - 1) for m, d in ((12, 31), (9, 30), (6, 30), (3, 31))]
    newest = max(e for e in ends if e < filed)
    return newest.year, newest.month


def capture_fit(part: str, payload: Any, fetched_at: Any, results_at: Optional[float], now: Optional[datetime] = None) -> bool:
    """Is the capture's stored answer for `part`, fetched at `fetched_at` (ISO), fresh enough to build with? Pure: tested."""
    now = now or _utcnow()
    try:
        at = datetime.fromisoformat(str(fetched_at))
    except ValueError:
        return False
    if at.tzinfo is None:
        from datetime import timezone
        at = at.replace(tzinfo=timezone.utc)
    if part in CAPTURE_AFTER_RESULTS:
        return results_at is not None and at.timestamp() > results_at
    if part in CAPTURE_MAX_AGE_S:
        return 0 <= (now - at).total_seconds() <= CAPTURE_MAX_AGE_S[part]
    if part == CAPTURE_SHAREHOLDING:
        cols = (payload or {}).get("columns") if isinstance(payload, dict) else None
        newest = None
        for c in cols or []:
            d = parse_date(f"01-{str(c)[:3]}-{str(c)[-4:]}") if c and len(str(c)) >= 8 else None
            if d and (newest is None or (d.year, d.month) > newest):
                newest = (d.year, d.month)
        return newest is not None and newest >= _latest_due_quarter(now)
    return False


class PartKeeper:
    """The parts one company's build was answered, kept in Redis by the exact request (path and parameters, the key left out), so a consolidated
    answer never serves a standalone request; each with its fetch time, gzip-compressed, expiring after KEEP_PARTS_S. `read` is True only for a
    company whose last run was cut at the cap: the others always ask live (and still keep what they fetch, for their own next try). Never raises:
    Redis is a convenience here, the build goes on without it."""

    INDEX = "ingest:parts:{symbol}"
    PART = "ingest:part:{symbol}:{req}"
    COMPANIES = "ingest:parts:companies"    # sorted set: each company keeping parts, by when it started keeping them (the cap drops the oldest)

    def __init__(self, redis: Any, symbol: str, read: bool, now: Any = time.time, results_at: Optional[float] = None, capture: bool = False,
                 results_quarter: Optional[Tuple[int, int]] = None):
        """`results_at`: when FinLit learned of the company's latest results filing (epoch seconds; feed_items, kind 'result'). A part kept before
        it may hold the old statements, so it is not used."""
        self.redis, self.symbol, self.read, self._now = redis, symbol.strip().upper(), bool(read), now
        self.results_at = results_at
        self.capture = bool(capture)      # task #938: take fresh-enough parts from the FinEdge capture's stored answers (capture_fit)
        # the quarter the latest results filing reports on: the captured statements are taken only when they hold it (_statements_ok)
        self.results_quarter = results_quarter
        self._statements: Dict[str, bool] = {}
        self.reused = self.fetched = self.from_capture = 0

    async def _statements_ok(self, basis: str) -> bool:
        """The coordinator: an answer stored after the filing can still end at the quarter before (the provider takes days to add it). The
        captured statements of one basis are taken only when the captured quarterly P&L's newest quarter is at least the quarter the latest results
        filing reports on, and, for a March-quarter filing, the yearly P&L holds that year too. Otherwise every statement part of that basis is asked
        live, so one report never mixes statement parts from before and after a quarter. Decided once per basis per build."""
        if basis in self._statements:
            return self._statements[basis]
        ok = False
        if self.results_quarter is not None:
            try:
                y, m = self.results_quarter
                req = bundle_requests(self.symbol, "consolidated" if basis == "c" else "standalone")
                q = await _dp.frozen(*req["pl_quarterly"][:2])
                need = date(y, m, {3: 31, 6: 30, 9: 30, 12: 31}[m])
                q_end = latest_period_end(q[0]) if q and capture_fit("pl_quarterly", q[0], q[1], self.results_at) else None
                ok = bool(q_end and q_end >= need)
                if ok and m == 3:
                    a = await _dp.frozen(*req["pl_annual"][:2])
                    a_end = latest_period_end(a[0]) if a and capture_fit("pl_annual", a[0], a[1], self.results_at) else None
                    ok = bool(a_end and a_end >= need)
            except Exception:
                ok = False
        self._statements[basis] = ok
        return ok

    async def stored(self, name: str, path: str, params: Optional[Dict[str, Any]]) -> Optional[Tuple[Any, str]]:
        """(the capture's stored answer, its fetch time ISO) when this keeper takes from the capture and the answer is fresh enough for `name`;
        None otherwise. Never raises: a stored copy that cannot be read means a live call."""
        if not self.capture or name in NEVER_KEPT or not (name in CAPTURE_AFTER_RESULTS or name in CAPTURE_MAX_AGE_S or name == CAPTURE_SHAREHOLDING):
            return None
        if name in CAPTURE_AFTER_RESULTS and not await self._statements_ok(str((params or {}).get("statement_type") or "c")):
            return None
        try:
            got = await _dp.frozen(path, params)
        except Exception:
            return None
        if not got or not capture_fit(name, got[0], got[1], self.results_at):
            return None
        return got

    def _key(self, path: str, params: Optional[Dict[str, Any]]) -> str:
        import hashlib
        p = {str(k): str(v) for k, v in (params or {}).items() if str(k).lower() != "token"}
        req = hashlib.sha1(json.dumps([path, sorted(p.items())]).encode()).hexdigest()   # nosec B324 - a cache key, not security
        return self.PART.format(symbol=self.symbol, req=req)

    async def get(self, name: str, path: str, params: Optional[Dict[str, Any]]) -> Optional[Any]:
        if not self.read or name in NEVER_KEPT or self.redis is None:
            return None
        try:
            raw = await self.redis.get(self._key(path, params))
            if not raw:
                return None
            kept = json.loads(gzip.decompress(raw if isinstance(raw, (bytes, bytearray)) else str(raw).encode("latin-1")))
            at = float(kept.get("at") or 0)
            if kept.get("symbol") != self.symbol or self._now() - at > KEEP_PARTS_S:
                return None
            if self.results_at is not None and at < self.results_at:
                return None              # kept before the company's latest results filing: may be the old statements
            return kept.get("body")
        except Exception:
            return None

    async def put(self, name: str, path: str, params: Optional[Dict[str, Any]], body: Any) -> None:
        if name in NEVER_KEPT or self.redis is None or body is None:
            return
        try:
            key = self._key(path, params)
            raw = gzip.compress(json.dumps({"symbol": self.symbol, "part": name, "at": self._now(), "body": body}).encode(), 6)
            await self.redis.set(key, raw, ex=KEEP_PARTS_S)
            index = self.INDEX.format(symbol=self.symbol)
            await self.redis.sadd(index, key)
            await self.redis.expire(index, KEEP_PARTS_S)
            await self._cap()
        except Exception:   # nosec B110 - the part is in the build anyway; only its next try would ask for it again
            pass

    async def _cap(self) -> None:
        """Counts this company among those keeping parts and drops the oldest companies' parts past KEEP_PARTS_MAX."""
        await self.redis.zadd(self.COMPANIES, {self.symbol: self._now()}, nx=True)
        await self.redis.expire(self.COMPANIES, KEEP_PARTS_S)
        over = int(await self.redis.zcard(self.COMPANIES)) - KEEP_PARTS_MAX
        if over > 0:
            for old in await self.redis.zrange(self.COMPANIES, 0, over - 1):
                name = old.decode() if isinstance(old, (bytes, bytearray)) else str(old)
                await PartKeeper(self.redis, name, read=False).clear()

    async def clear(self) -> None:
        """A build that finished needs no kept parts: the next build asks live."""
        if self.redis is None:
            return
        try:
            index = self.INDEX.format(symbol=self.symbol)
            keys = list(await self.redis.smembers(index) or [])
            await self.redis.delete(*keys, index) if keys else await self.redis.delete(index)
            await self.redis.zrem(self.COMPANIES, self.symbol)
        except Exception:   # nosec B110 - they expire by themselves
            pass


KEEP_PARTS: ContextVar[Optional[PartKeeper]] = ContextVar("finedge_keep_parts", default=None)


class LiveUnknown(Exception):
    """The live marks could not be read (Redis down): the capture treats it as a live call in flight and holds (fail safe)."""


async def live_in_flight(redis: Any, now: Optional[float] = None) -> Tuple[int, Optional[float]]:
    """(live FinEdge calls in flight now, the earliest of their deadlines as epoch seconds or None). Marks past their deadline are dropped first
    (ZREMRANGEBYSCORE -inf now) on every check, so the set never grows. Raises LiveUnknown when Redis cannot be read: the capture then holds."""
    now = time.time() if now is None else now
    if redis is None:
        raise LiveUnknown("no Redis")
    try:
        await redis.zremrangebyscore(LIVE_SET, "-inf", now)
        first = await redis.zrange(LIVE_SET, 0, 0, withscores=True)
        n = await redis.zcard(LIVE_SET)
        return int(n or 0), (float(first[0][1]) if first else None)
    except Exception as exc:
        raise LiveUnknown(type(exc).__name__) from exc


def live_client(client: "FinEdgeClient", redis: Any) -> "FinEdgeClient":
    """THE one way a client that answers a visitor (the on-demand lane, the app's own calls) is set up: each of its FinEdge calls is marked in
    LIVE_SET while on the wire, so the capture never sends a request beside it. A Redis that is down never blocks the call (the mark is skipped).
    tests/test_finedge_capture_live_899.py checks that every client the code constructs is either set up here or is a background job's."""
    client.live_redis = redis
    return client


class FinEdgeClient:
    def __init__(self, settings: Optional[Settings] = None, transport: Optional[httpx.AsyncBaseTransport] = None, routed: bool = True,
                 sleep: Any = None, clock: Any = time.monotonic):
        """`sleep` and `clock` are what the pacing (_wait_turn) and the retry backoff wait with and read the time from. Without `sleep` they wait
        with asyncio.sleep, looked up at each wait exactly as before, and the clock is time.monotonic: that is the server. A test passes a recording
        sleep that moves its own clock, so it checks the same waits without sitting through them (CI speed, 21 Dec 2026)."""
        self.settings = settings or get_settings()
        self._sleep = sleep
        if transport is None and self.settings.finedge_mode == "fixtures":
            transport = fixture_transport()
        if transport is None and not self.settings.finedge_api_key and not getattr(self.settings, "data_platform_api_key", ""):
            raise RuntimeError("FINEDGE_API_KEY is not set (or use FINEDGE_MODE=fixtures for offline work)")
        # Part 13: get() follows each dataset's mode (finlit/dataplatform.py). routed=False: always FinEdge itself (the raw capture, the canary, the
        # integrity and coverage audits, compare-provider: they check FinEdge, so a platform answer must never stand in for it).
        self.routed = routed
        _dp.remember_keys(self.settings)
        self._shadow = None
        self._platform = None
        self._platform_sem: Optional[asyncio.Semaphore] = None
        self._client = httpx.AsyncClient(
            base_url=self.settings.finedge_base_url,
            transport=transport,
            headers={"Accept": "application/json", "User-Agent": "finlit-platform/1.0"},
            http2=False,
            limits=httpx.Limits(max_connections=self.settings.finedge_concurrency * 2, max_keepalive_connections=16),
        )
        self._sem = asyncio.Semaphore(self.settings.finedge_concurrency)
        # Background parts (the rest of a report whose key numbers are already shown) may use at most half of the slots, so a report somebody
        # is waiting on never queues behind them.
        self._low = asyncio.Semaphore(max(1, self.settings.finedge_concurrency // 2))
        self.calls = 0
        # Adaptive pacing, shared by every caller of this client: after a 429/503 calls are spaced `pace` seconds apart (and not before a Retry-After
        # has passed); every success shortens the spacing again until it is gone.
        self.pace = 0.0
        self.pace_max = PACE_MAX        # a time-bounded job lowers this (results: PACE_MAX_BOUNDED) so a throttled provider cannot stretch one call past the run's budget
        self.throttled = 0              # how many 429/503 answers this client has seen
        self._next_at = 0.0             # loop time before which the next call must not start
        self._clock = clock
        # Set on the clients of the bulk jobs (not on the visitor lane): an async callable that is true while a visitor waits on a report. Every provider
        # account has one request limit, so while it is true each bulk call holds back (at most YIELD_MAX_S, so no job is stopped or pushed past its own
        # time limit) and the visitor's calls get the provider's answers first instead of "too many requests".
        self.yield_to = None
        # 22 Dec 2026 (#899): set (to the store's Redis) on the visitor lane's client only: each FinEdge call is marked in LIVE_SET while on the wire
        self.live_redis = None
        self._yield_window = float("-inf")   # start of the current 30 s window; holding is allowed only in its first YIELD_MAX_S

    async def _mark_live(self, timeout: float) -> Optional[str]:
        """Marks this call in LIVE_SET until its deadline (only on a client with live_redis: the visitor lane). Never raises."""
        if self.live_redis is None or PREWARM.get():
            return None
        member = f"{os.getpid()}:{id(self)}:{next(_live_seq)}"
        try:
            await self.live_redis.zadd(LIVE_SET, {member: time.time() + float(timeout) + 1.0})
            return member
        except Exception:
            return None

    async def _unmark_live(self, member: Optional[str]) -> None:
        if member is None or self.live_redis is None:
            return
        try:
            await self.live_redis.zrem(LIVE_SET, member)
        except Exception:   # nosec B110 - the mark expires by its own deadline
            pass

    async def _yield_to_visitor(self) -> None:
        """Wall-clock bound shared by every call of this client: however many calls wait together, the job is held back at most YIELD_MAX_S in every
        YIELD_WINDOW_S, so it always keeps working (at least 60 % of the time) and finishes inside its own time limit."""
        if self.yield_to is None:
            return
        while True:
            now = self._clock()
            if now - self._yield_window >= YIELD_WINDOW_S:
                self._yield_window = now
            if now - self._yield_window >= YIELD_MAX_S:
                return
            try:
                if not await self.yield_to():
                    return
            except Exception:
                return
            await asyncio.sleep(YIELD_POLL_S)

    def _slow_down(self, retry_after: Optional[float]) -> None:
        self.throttled += 1
        self.pace = min(self.pace_max, max(PACE_STEP, self.pace * 2))
        wait = retry_after if retry_after is not None else self.pace
        if self.pace_max < PACE_MAX:      # a time-bounded job never holds the whole client back for longer than its cap
            wait = min(wait, self.pace_max)
        self._next_at = max(self._next_at, self._clock() + wait)
        # 23 Dec 2026 (for #899): a throttle was never logged, so a slow bulk run could not be told from a throttled one
        log.warning("FinEdge asked this client to slow down (throttle %d): calls now %.1f s apart%s", self.throttled, self.pace,
                    f", Retry-After {retry_after:g} s" if retry_after is not None else "")

    def _recovered(self) -> None:
        if self.pace:
            self.pace = 0.0 if self.pace * PACE_DECAY < 0.1 else self.pace * PACE_DECAY

    async def _wait(self, seconds: float) -> None:
        await (self._sleep or asyncio.sleep)(seconds)

    async def _wait_turn(self) -> None:
        """Takes the next call slot: immediately when the provider has not asked us to slow down, else `pace` seconds after the previous slot."""
        if not self.pace and self._next_at <= self._clock():
            return
        now = self._clock()
        slot = max(now, self._next_at)
        self._next_at = slot + self.pace
        if slot > now:
            await self._wait(slot - now)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        await self.aclose()

    async def aclose(self):
        if self._shadow is not None:
            await self._shadow.aclose()
        if self._platform is not None:
            await self._platform.aclose()
        await self._client.aclose()

    async def get(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10, retries: int = 3, low: bool = False, max_wait: Optional[float] = None) -> Any:
        """`max_wait` (seconds) bounds every wait this call makes between tries: a Retry-After longer than it is not waited for, the throttled error is
        raised at once instead (the caller skips the company and asks again on its next run); a backoff sleep is cut to it.

        Part 13: the dataset's mode decides the source (finlit/dataplatform.py). On 'finedge' (every dataset until the owner switches) this is
        exactly the FinEdge call it always was."""
        if not self.routed:
            return await self._get_finedge(path, params, timeout, retries, low, max_wait)
        from . import dataplatform as dp
        mode, refused = dp.route(path, self.settings)
        if refused:
            dp.maybe_recover(self)       # task #923: a "dark" flag is checked again in the background, never on this call's path
        if mode in ("finedge", "shadow") and not refused:
            tee = None
            if mode == "shadow":
                if self._shadow is None:
                    self._shadow = dp.ShadowLane(self.settings)
                lane = self._shadow
                tee = lambda body: lane.offer(path, params, body)   # noqa: E731
            try:
                body = await self._get_finedge(path, params, timeout, retries, low, max_wait, tee=tee)
            except FinEdgeError as exc:
                if exc.status in dp.PLAN_ENDED and dp.dataset_of(path) and await dp.confirm_refused(self, path, exc.status):
                    return await self._fallback(path, params, exc)
                # task #923, B1: FinEdge gone dark without a refusal code (timeouts, refused connections, 5xx, 404 on the core datasets)
                if dp.note_outcome(path, dp.outcome_of(exc.status)) and await dp.confirm_dark(self, path):
                    return await self._fallback(path, params, exc)
                raise
            # an empty answer on a core dataset counts too ("404 everywhere" may come as empty 200s); the empty answer itself is still returned
            # unless the flag was just confirmed, in which case the platform and the stored copy answer instead
            if dp.note_outcome(path, dp.outcome_of(200, body, answered=True)) and await dp.confirm_dark(self, path):
                return await self._fallback(path, params, None)
            return body
        if mode == "frozen":
            got = await dp.frozen(path, params)
            if got is not None:
                _note_stored(path, got[1])
                return got[0]
            return await self._fallback(path, params, None, stored=False)
        return await self._fallback(path, params, None)

    async def _fallback(self, path: str, params: Optional[Dict[str, Any]], original: Optional["FinEdgeError"], stored: bool = True) -> Any:
        """The platform, then FinLit's stored copy. The platform's answer is served as it is, an empty one included (no dividends, no IPO: the
        same empty answer FinEdge gave); the stored copy only when the platform has nothing (404) or fails. Nothing in either: the platform's
        'no data' (404, as FinEdge said it), else the original error (callers keep their last good figures, as on any provider failure).

        The platform could not answer (422: not exactly; any 5xx; a timeout): logged, and FinLit keeps its last good data (the stored copy, else
        the caller keeps the figures it already shows); never a visitor-facing error."""
        from . import dataplatform as dp
        status, empty = None, None
        if dp.platform_configured(self.settings):
            if self._platform is None:
                self._platform = dp.platform_client(self.settings)
            if self._platform_sem is None:
                self._platform_sem = asyncio.Semaphore(dp.PLATFORM_CONCURRENCY)
            payload, waited_out = None, False
            try:   # at most PLATFORM_WAIT_S for a free slot: a long queue goes to the stored copy instead of keeping a visitor waiting
                await asyncio.wait_for(self._platform_sem.acquire(), dp.PLATFORM_WAIT_S)
            except asyncio.TimeoutError:
                status, waited_out = None, True
            else:
                try:
                    status, payload = await dp.ask_platform(self._platform, path, params)
                finally:
                    self._platform_sem.release()
            if status is not None and 200 <= status < 300 and payload is not None and dp.usable(payload):
                if not dp.empty_for(path, payload):
                    return payload
                empty = payload      # task #923, B4: no figures where that means "missing": the stored copy first, this empty answer only if it has none
            if dp.cannot_answer(status) or status in (401, 403, 429):
                dp.note_cannot_answer(path, "no free slot" if waited_out else "no answer" if status is None else f"HTTP {status}")
        got = await dp.frozen(path, params) if stored else None
        if got is not None:
            _note_stored(path, got[1])
            return got[0]
        if empty is not None:
            return empty
        if status == 404:
            raise FinEdgeError(path, 404, "not found on the FinLit Data platform or in the stored copy")
        if original is None and (dp.cannot_answer(status) or status in (401, 403, 429)):
            err = FinEdgeError(path, 503, "the FinLit Data platform could not answer; FinLit keeps its last good figures")
            err.keep_last_good = True      # the report keeps its stored version whole (worker: a part marked "keep" counts as a core part not answered)
            raise err
        raise original or FinEdgeError(path, 503, "no answer from the FinLit Data platform and no stored copy")

    async def _get_finedge(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: float = 10, retries: int = 3, low: bool = False,
                           max_wait: Optional[float] = None, tee=None) -> Any:
        """FinEdge itself (today's get(), unchanged). `tee`: shadow mode only, handed the answer's bytes after it is read (never changes it)."""
        query = {**(params or {}), "token": self.settings.finedge_api_key}
        await self._yield_to_visitor()
        for attempt in range(retries + 1):
            await self._wait_turn()
            async with (self._low if low else _NoLock()), self._sem:
                self.calls += 1
                mark = await self._mark_live(timeout)
                try:
                    response = await self._client.get(path, params=query, timeout=timeout)
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    if attempt == retries:
                        raise FinEdgeError(path, None, type(exc).__name__) from exc
                    response = None
                finally:
                    await self._unmark_live(mark)
            retry_after = None
            if response is not None:
                if response.status_code < 400:
                    try:
                        body = response.json()
                    except ValueError as exc:
                        raise FinEdgeError(path, response.status_code, "non-JSON response") from exc
                    self._recovered()
                    if tee is not None:
                        try:
                            tee(response.content)
                        except Exception:   # nosec B110 - the shadow sample never affects the answer
                            pass
                    return body
                if response.status_code in (401, 403):   # the key is not accepted: remembered for the admin alert (jobs/alerts), the error still goes to the caller
                    from .jobs.signals import report_refused
                    await report_refused(self.settings, "finedge", response.status_code)
                retry_after = parse_retry_after(response.headers.get("retry-after"))
                if response.status_code in THROTTLE_STATUS:
                    self._slow_down(retry_after)
                if response.status_code not in RETRY_STATUS or attempt == retries or (max_wait is not None and retry_after is not None and retry_after > max_wait):
                    from .dataplatform import redact_secrets
                    raise FinEdgeError(path, response.status_code, redact_secrets(response.text[:400], self.settings.finedge_api_key)[:200], retry_after)
            delay = backoff_delay(attempt, retry_after)
            await self._wait(delay if max_wait is None else min(delay, max_wait))
        raise FinEdgeError(path, None, "exhausted retries")  # pragma: no cover

    async def get_raw(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: float = 30) -> Tuple[int, bytes]:
        """One try, no retries: (HTTP status, the answer's bytes exactly as received). For the raw FinEdge capture (finedge_capture.py), which keeps
        every answer as it came and decides itself when to try again. The same pacing, visitor-first hold-back and refused-key report as get(); a
        throttle (429/503) slows the shared pace as in get(). A network failure raises FinEdgeError. The key goes only into the request, never into
        what is returned."""
        query = {**(params or {}), "token": self.settings.finedge_api_key}
        await self._yield_to_visitor()
        await self._wait_turn()
        async with self._low, self._sem:
            self.calls += 1
            try:
                response = await self._client.get(path, params=query, timeout=timeout)
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                raise FinEdgeError(path, None, type(exc).__name__) from exc
        if response.status_code in (401, 403):
            from .jobs.signals import report_refused
            await report_refused(self.settings, "finedge", response.status_code)
        if response.status_code in THROTTLE_STATUS:
            self._slow_down(parse_retry_after(response.headers.get("retry-after")))
        elif response.status_code < 400:
            self._recovered()
        return response.status_code, response.content

    async def _fetch_many(self, requests: Dict[str, Tuple[str, Dict[str, Any], float]], low: bool = False, on_part=None) -> Tuple[Dict[str, Any], Dict[str, str]]:
        keeper = KEEP_PARTS.get()

        async def one(key, spec):
            path, params, timeout = spec
            got, err = None, None
            try:
                kept = await keeper.get(key, path, params) if keeper is not None else None
                stored = await keeper.stored(key, path, params) if keeper is not None and kept is None else None
                if kept is not None:
                    got = kept
                    keeper.reused += 1
                elif stored is not None:
                    got = stored[0]
                    keeper.from_capture += 1
                    _note_stored(path, stored[1])      # the report's as-of is the stored answer's own day (meta.providerAsOf)
                    # not kept (#2694's keeper would date it now, and a cut build's next try would lose the stored day): it is in the database
                else:
                    got = await (self.get(path, params, timeout, low=True) if low else self.get(path, params, timeout))
                    if keeper is not None and got is not None:
                        keeper.fetched += 1
                        await keeper.put(key, path, params, got)
            except FinEdgeError as exc:
                log.info("finedge %s failed: %s", key, exc)
                err = "keep" if getattr(exc, "keep_last_good", False) else str(exc.status or "error")
            if on_part is not None:   # a part the provider does not have (404) also counts as done: the progress shown is "parts answered"
                try:
                    await on_part(key)
                except Exception:   # nosec B110 - a progress report must never fail a load
                    pass
            return key, got, err

        results = await asyncio.gather(*(one(k, spec) for k, spec in requests.items()))
        return {k: v for k, v, _ in results if v is not None}, {k: e for k, _, e in results if e}

    async def fetch_bundle(self, symbol: str, statement: str = "consolidated", only: Optional[Iterable[str]] = None, on_part=None, low: bool = False) -> Dict[str, Any]:
        """All raw payloads for one stock, fetched in parallel. Falls back to standalone when a
        company publishes no consolidated statements (common for single-entity companies).
        `only` limits the load to those parts (ESSENTIAL_KEYS for a first paint); fetch_rest() gets the others. `on_part(key)` is awaited as each part arrives."""
        symbol = symbol.strip().upper()
        requests = bundle_requests(symbol, statement)
        stored: List[str] = []
        _STORED.set(stored)
        wanted = set(only) if only is not None else None
        if wanted is not None:
            requests = {k: v for k, v in requests.items() if k in wanted}
        bundle, errors = await self._fetch_many(requests, low=low, on_part=on_part)
        dropped = [k for k, why in errors.items() if why != "404"]   # 404 = the provider has no such data for this company: not a failure
        if dropped:   # a busy provider drops a few calls: ask once more for just those, a little later
            await asyncio.sleep(1.5)
            again, still = await self._fetch_many({k: requests[k] for k in dropped}, low=low)
            bundle.update({k: v for k, v in again.items() if v is not None})
            errors = {**{k: v for k, v in errors.items() if k not in dropped}, **still}
        effective = statement
        # Standalone only when the provider answered and has no consolidated accounts, never because the request failed.
        if statement == "consolidated" and "pl_annual" not in errors and not _has_rows(bundle.get("pl_annual")):
            standalone = {k: v for k, v in bundle_requests(symbol, "standalone").items() if k in STATEMENT_KEYS and (wanted is None or k in wanted)}
            fallback, fallback_errors = await self._fetch_many(standalone, low=low)
            if _has_rows(fallback.get("pl_annual")):
                for key in STATEMENT_KEYS:
                    bundle.pop(key, None)
                    errors.pop(key, None)
                bundle.update(fallback)
                errors.update(fallback_errors)
                effective = "standalone"
        if effective == "consolidated" and statement == "consolidated" and _has_rows(bundle.get("pl_annual")):
            await self._prefer_current_basis(symbol, bundle, errors, wanted)
            if bundle.get("basisChoice", {}).get("chosen") == "standalone":
                effective = "standalone"
        bundle.update(symbol=symbol, statement=effective, requestedStatement=statement, errors=errors)
        if stored:
            bundle["storedAsOf"] = min(stored)
        return bundle

    async def fetch_rest(self, bundle: Dict[str, Any], on_part=None) -> Dict[str, Any]:
        """The parts a first-paint load (fetch_bundle(only=ESSENTIAL_KEYS)) left out, on the basis that load settled on, at low priority. Merged into
        `bundle` (and its `errors`); a part that fails is recorded there and never raises."""
        symbol, basis = bundle["symbol"], bundle.get("statement") or "consolidated"
        wanted = {k: v for k, v in bundle_requests(symbol, basis).items() if k not in ESSENTIAL_KEYS and bundle.get(k) is None}
        errors = dict(bundle.get("errors") or {})
        stored: List[str] = [bundle["storedAsOf"]] if bundle.get("storedAsOf") else []
        _STORED.set(stored)
        if wanted:
            got, errs = await self._fetch_many(wanted, low=True, on_part=on_part)
            dropped = [k for k, why in errs.items() if why != "404"]
            if dropped:   # a busy provider drops a few calls: once more for just those
                await asyncio.sleep(1.0)
                again, still = await self._fetch_many({k: wanted[k] for k in dropped}, low=True, on_part=on_part)
                got.update({k: v for k, v in again.items() if v is not None})
                errs = {**{k: v for k, v in errs.items() if k not in dropped}, **still}
            bundle.update(got)
            for k in wanted:
                errors.pop(k, None)
            errors.update(errs)
        bundle["errors"] = errors
        if stored:
            bundle["storedAsOf"] = min(stored)
        return bundle

    async def _prefer_current_basis(self, symbol: str, bundle: Dict[str, Any], errors: Dict[str, str], wanted: Optional[set] = None) -> None:
        """Some companies' consolidated statements stop years before their standalone ones (SBFC: consolidated quarters end Mar 2025, standalone
        Sep 2026). Two small extra calls (standalone annual and quarterly P&L; the annual one also serves the revenue guard) find out. When the
        consolidated set is stale, the whole statement set is replaced by the standalone one, so no page mixes the two bases."""
        small = {k: v for k, v in bundle_requests(symbol, "standalone").items() if k in ("pl_annual", "pl_quarterly")}
        got, _errs = await self._fetch_many(small)
        if got.get("pl_annual") is not None:
            bundle["pl_annual_standalone"] = got["pl_annual"]   # worker + snapshot.basis_gaps reuse this instead of fetching it again
        stale = stale_reason(bundle, got.get("pl_annual"), got.get("pl_quarterly"))
        if not stale:
            return
        rest = {k: v for k, v in bundle_requests(symbol, "standalone").items() if k in STATEMENT_KEYS and k not in small and (wanted is None or k in wanted)}
        fallback, fallback_errors = await self._fetch_many(rest)
        for key in STATEMENT_KEYS:
            bundle.pop(key, None)
            errors.pop(key, None)
        bundle.update(fallback)
        bundle.update({k: v for k, v in got.items()})
        errors.update(fallback_errors)
        bundle.pop("pl_annual_standalone", None)
        bundle["basisChoice"] = {"chosen": "standalone", "requested": "consolidated", "reason": "stale_consolidated", **stale}

    async def stock_symbols(self) -> list:
        payload = await self.get("/stock-symbols", timeout=30)
        return payload if isinstance(payload, list) else (payload or {}).get("data") or []
