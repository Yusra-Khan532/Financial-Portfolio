"""Part 13 (30 Nov 2026): the switch from FinEdge to the FinLit Data Platform, request by request.

FinEdge stops on 26 Dec 2026 at 23:59 IST (the owner, 21 Dec 2026; jobs/registry.py FINEDGE_ENDS). The platform (data.finlitventures.com) answers the same requests at /compat/finedge/v1/<same path>. Each FinEdge
request belongs to a dataset (profile, statements, prices ...), and each dataset has a mode, switched from Console > Data source without a deploy:

    finedge   today's behaviour (the default for every dataset)
    shadow    FinEdge serves; a small sample is also asked of the platform in the background and compared (0.5% rule), never delaying the visitor
    platform  the platform serves; where it has nothing, the stored copy
    frozen    FinLit's last good stored figures (the raw FinEdge copy, finedge_raw), then the platform

Safety net: once FinEdge refuses the key (401/403, or 402/410 once its plan ends; confirmed by a second request to another endpoint), every dataset on finedge or shadow falls
through to the platform, then the stored copy, for every process within a minute; one admin alert; a visitor never gets an error page for it.
Task #923 (22 Dec 2026): the same happens when FinEdge goes dark in any other form (timeouts, refused connections, 5xx, 404 or empty answers
on the core datasets): DARK_STREAK bad answers in a row over at least DARK_MIN_S, then every one of DARK_PROBES answering badly too, so one
blip never flips it. Shown in Console > Data source and logged; it clears by itself once every probe answers with figures again.

Zero change while a dataset is on finedge: FinEdgeClient.get() asks route() (a dictionary lookup in memory, no await, never raises) and then runs
today's code unchanged. The modes reach every process through Redis (one read a minute in the background); if it cannot be read for 5 minutes,
everything is finedge.

Keys: the platform key goes only in the Authorization header of the platform request, built afresh by PlatformTransport; the FinEdge `token`
parameter is removed from it. Neither key is ever logged, stored or shown (redact_secrets).
"""
from __future__ import annotations

import asyncio
import collections
import gzip
import json
import logging
import random
import re
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote as urlquote, urlsplit

import httpx

log = logging.getLogger("finlit.dataplatform")


class _RedactLog(logging.Filter):
    """httpx and httpcore log every request URL (INFO / DEBUG), and FinEdge's key is a URL parameter: on those loggers the text is cleaned first, so
    neither key reaches a log whatever level is set."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
            clean = redact_secrets(msg)
            if clean != msg:
                record.msg, record.args = clean, ()
        except Exception:   # nosec B110 - a log line is never lost because of this
            pass
        return True


def install_log_redaction() -> None:
    for name in ("httpx", "httpcore", "httpcore.http11", "httpcore.connection"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, _RedactLog) for f in lg.filters):
            lg.addFilter(_RedactLog())

MODES = ("finedge", "shadow", "platform", "frozen")
DATASETS: Tuple[Tuple[str, str], ...] = (
    ("profile", "Company profile"), ("peers", "Peers"), ("quote", "Quote"), ("statements", "Financial statements"), ("segments", "Segments"),
    ("ratios", "Ratios"), ("metrics", "Metrics"), ("prices", "Daily prices"), ("price_ratios", "Price ratios"), ("shareholding", "Shareholding"),
    ("dividends", "Dividends"), ("corporate_actions", "Corporate actions"), ("announcements", "Announcements"), ("calendars", "Calendars"),
    ("indices", "Indices"), ("transcripts", "Transcripts"), ("commodities", "Commodities"), ("symbols", "Symbols"),
)
DATASET_NAMES = tuple(d for d, _ in DATASETS)
# FinEdge path -> dataset, first match wins ("/quote" alone is exact: "/quote/..." does not exist)
ROUTES: Tuple[Tuple[str, str], ...] = (
    ("/company-profile", "profile"), ("/peers", "peers"), ("/quote", "quote"),
    ("/financials", "statements"), ("/notes", "statements"), ("/segment-revenue", "segments"),
    ("/ratios", "ratios"), ("/financial-metrics", "metrics"), ("/basic-financials", "metrics"),
    ("/daily-quotes", "prices"), ("/daily-price-ratios", "price_ratios"), ("/annual-price-ratios", "price_ratios"),
    ("/shareholdings", "shareholding"), ("/dividend", "dividends"), ("/corporate-actions", "corporate_actions"),
    ("/corp-announcements", "announcements"), ("/results-calendar", "calendars"), ("/ipo-calendar", "calendars"),
    ("/index/", "indices"), ("/investor-call-transcripts", "transcripts"),
    ("/commodity-list", "commodities"), ("/commodity-price", "commodities"), ("/commodity-pct-change", "commodities"),
    ("/stock-symbols", "symbols"), ("/stock-search", "symbols"),
)
# FinLit's own collectors the platform will replace later (Part 13, point 6). Marked only: none of them is stopped by this change.
PLATFORM_REPLACES = ("candles", "eod-candles", "deals", "flows", "macro", "mf", "facts", "ipo-prices")   # price files, deals, flows, macro, AMFI, IPO

CACHE_S = 60.0                 # how old the in-memory modes may be before a background refresh
STALE_S = 300.0                # unreadable this long: every dataset is finedge again (the safe side)
REDIS_KEY = "dataplatform:modes"
CONFIRM_LOCK = "dataplatform:confirm"
PLATFORM_TIMEOUT = httpx.Timeout(6.0, connect=2.0, pool=20.0)   # a visitor never waits long for the platform's answer
PLATFORM_CONCURRENCY = 4      # platform requests in flight per client (its own limit, never FinEdge's)
PLATFORM_WAIT_S = 3.0         # the longest wait for one of those slots
CONFIRM_EVERY_S = 60.0        # a process checks a FinEdge 401/403 at most once a minute
# Task #773, corrected by task #923: FinEdge ends on 26 Dec 2026 at 23:59 IST (the owner, 21 Dec). How a provider says "your plan has ended" varies: 401 or 403 (the key), 402
# (Payment Required) or 410 (Gone). The safety net counts all four, still only once a second, different request answers the same way, so one
# endpoint the plan never covered (a 403 on one path) is still not a refused key.
PLAN_ENDED = (401, 402, 403, 410)
FROZEN_TIMEOUT_MS = 2000
# Task #923 (22 Dec 2026), B1: FinEdge going dark without a refusal code. Only the datasets every report needs are watched (a report is not
# rebuilt without them: worker.CORE_PARTS); a good answer from any of them resets the count.
DARK_DATASETS = ("profile", "quote", "statements", "ratios", "prices")
DARK_STREAK = 12              # bad answers in a row from those datasets, in this process ...
DARK_MIN_S = 120.0            # ... spread over at least this long (a burst of parallel failures within a second is not FinEdge gone)
DARK_PROBES: Tuple[Tuple[str, Dict[str, str]], ...] = (("/company-profile/TCS", {}), ("/company-profile/INFY", {}), ("/quote", {"symbol": "RELIANCE"}))
DARK_PROBE_TIMEOUT = 6.0
DARK_LOCK = "dataplatform:dark"
DARK_RECHECK_S = 600.0        # while dark, one process checks at most this often whether FinEdge answers again
# Task #923, B4: datasets whose empty answer means "nothing here" rather than a real empty list: an empty platform answer for them goes to the
# stored copy first (an empty list of dividends, IPOs or announcements is a real answer and is served as it is)
EMPTY_MEANS_MISSING = ("profile", "quote", "statements", "segments", "ratios", "metrics", "prices", "price_ratios", "shareholding", "peers",
                       "indices", "symbols")
SHADOW_SAMPLE = 0.05           # share of a shadow dataset's live requests also asked of the platform
SHADOW_QUEUE, SHADOW_MAX_BYTES, SHADOW_DEDUPE = 50, 512 * 1024, 2000
DATE_KEYS = ("from_date", "to_date", "start_date", "end_date", "from", "to")


def log_path(path: Any) -> str:
    """A request path made safe for a log line: no query (no key), no line breaks (no forged log lines), at most 120 characters."""
    return str(path or "").split("?")[0].replace("\r", "").replace("\n", "")[:120]


def dataset_of(path: str) -> Optional[str]:
    for prefix, ds in ROUTES:
        if prefix == "/quote":
            if path == "/quote" or path.startswith("/quote?"):
                return ds
            continue
        if path.startswith(prefix):
            return ds
    return None


# ------------------------------------------------------------------------------------------------ keys never leave
_BEARER_RE = re.compile(r"(bearer\s+)\S+", re.I)
_TOKEN_RE = re.compile(r"(token=)[^&\s\"'<>]+", re.I)


_KNOWN_KEYS: set = set()


def remember_keys(settings: Any) -> None:
    """The keys this process uses (from its settings): redact_secrets hides them wherever text is stored, logged or shown."""
    for k in (getattr(settings, "finedge_api_key", ""), getattr(settings, "data_platform_api_key", "")):
        if k and len(k.strip()) >= 4:
            _KNOWN_KEYS.add(k.strip())


def redact_secrets(text: Any, *keys: str) -> str:
    """Hides both keys (as sent and URL-encoded), any token= value and any Bearer value."""
    s = str(text if text is not None else "")
    import os
    for k in (*keys, *_KNOWN_KEYS, os.environ.get("FINEDGE_API_KEY", ""), os.environ.get("DATA_PLATFORM_API_KEY", "")):
        k = (k or "").strip()
        if len(k) >= 4:
            s = s.replace(k, "***").replace(urlquote(k, safe=""), "***")
    return _BEARER_RE.sub(r"\1***", _TOKEN_RE.sub(r"\1***", s))


install_log_redaction()


class PlatformTransport(httpx.AsyncBaseTransport):
    """Sends a FinEdge-shaped request to the platform: the same path below FinEdge's base (/api/v1), the same parameters except `token`, and the
    platform key only in `Authorization: Bearer`. The outgoing request is built afresh (no header or cookie of the original is copied), only https,
    no redirects followed (the inner transport never follows them)."""

    def __init__(self, base_url: str, api_key: str, inner: Optional[httpx.AsyncBaseTransport] = None):
        parts = urlsplit(base_url)
        if parts.scheme != "https" and parts.hostname not in ("testserver",):
            raise ValueError("the data platform URL must be https")
        self.base = base_url.rstrip("/")
        self._key = api_key
        self._inner = inner or httpx.AsyncHTTPTransport(retries=0)

    def build(self, request: httpx.Request) -> httpx.Request:
        raw = request.url.raw_path.decode("ascii").split("?", 1)[0]
        for prefix in ("/api/v1",):
            if raw.startswith(prefix + "/") or raw == prefix:
                raw = raw[len(prefix):]
        params = [(k, v) for k, v in request.url.params.multi_items() if k.lower() != "token"]
        url = httpx.URL(self.base + raw).copy_with(params=params) if params else httpx.URL(self.base + raw)
        headers = {"Accept": "application/json", "User-Agent": "finlit-platform/1.0", "Authorization": f"Bearer {self._key}"}
        return httpx.Request(request.method, url, headers=headers)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        return await self._inner.handle_async_request(self.build(request))

    async def aclose(self) -> None:
        await self._inner.aclose()


def platform_configured(settings: Any) -> bool:
    return bool(getattr(settings, "data_platform_api_key", "")) and bool(getattr(settings, "data_platform_base_url", ""))


def platform_client(settings: Any, inner: Optional[httpx.AsyncBaseTransport] = None) -> httpx.AsyncClient:
    """Its own client (never FinEdge's limits, pace or semaphores). The base URL is FinEdge-shaped so paths stay as the callers write them."""
    remember_keys(settings)
    transport = PlatformTransport(settings.data_platform_base_url, settings.data_platform_api_key, inner or PLATFORM_INNER.get("transport"))
    return httpx.AsyncClient(base_url="https://platform.invalid/api/v1", transport=transport, trust_env=False, follow_redirects=False,
                             timeout=PLATFORM_TIMEOUT, limits=httpx.Limits(max_connections=4, max_keepalive_connections=4))


PLATFORM_INNER: Dict[str, Any] = {}    # tests: an httpx.MockTransport standing in for the platform


# ------------------------------------------------------------------------------------------------ the modes, in memory
_SNAP: Dict[str, Any] = {"modes": {}, "refused": None, "loaded": float("-inf"), "ok": float("-inf"), "task": None, "confirmed_at": float("-inf")}


def snapshot() -> Dict[str, Any]:
    return {"modes": dict(_SNAP["modes"]), "refused": _SNAP["refused"]}


def apply_snapshot(body: Optional[dict], now: Optional[float] = None, from_refresh: bool = False) -> None:
    now = time.monotonic() if now is None else now
    body = body or {}
    modes = {k: v for k, v in (body.get("modes") or {}).items() if k in DATASET_NAMES and v in MODES}
    refused = body.get("refused") or None
    if from_refresh and refused is None and _SNAP["refused"] and now - _SNAP["confirmed_at"] < 2 * CACHE_S:
        refused = _SNAP["refused"]          # a read that started before this process confirmed the refusal must not undo it
    _SNAP.update(modes=modes, refused=refused, loaded=now, ok=now)


def reset() -> None:
    """Tests: back to 'everything finedge, nothing loaded'."""
    _SNAP.update(modes={}, refused=None, loaded=float("-inf"), ok=float("-inf"), task=None, confirmed_at=float("-inf"), checked_at=float("-inf"))
    _DARK.update(streak=0, first=None, last=None, checked_at=float("-inf"), recheck_at=float("-inf"), task=None)


async def refresh(settings: Any) -> None:
    """One Redis read (1 s timeouts). On failure the last modes stay for STALE_S, then everything is finedge. Never raises."""
    try:
        import redis.asyncio as aioredis
        r = aioredis.Redis.from_url(settings.redis_url, socket_timeout=1, socket_connect_timeout=1)
        try:
            raw = await r.get(REDIS_KEY)
        finally:
            await r.aclose()
        apply_snapshot(json.loads(raw) if raw else None, from_refresh=True)
    except Exception as exc:   # Redis down: keep what we had for a while, then the safe side
        _SNAP["loaded"] = time.monotonic()
        if time.monotonic() - _SNAP["ok"] > STALE_S:
            _SNAP.update(modes={}, refused=None)
        log.debug("data source modes not refreshed: %s", type(exc).__name__)


def _maybe_refresh(settings: Any) -> None:
    if time.monotonic() - _SNAP["loaded"] < CACHE_S:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    t = _SNAP.get("task")
    if t is not None and not t.done() and t.get_loop() is loop and not loop.is_closed():
        return
    try:
        _SNAP["loaded"] = time.monotonic()              # one refresh at a time; the next is a minute away
        _SNAP["task"] = loop.create_task(refresh(settings))
    except RuntimeError:
        pass


def route(path: str, settings: Any) -> Tuple[str, bool]:
    """(mode, refused) for a request: a dictionary lookup, no await, never raises. Unknown paths and anything unexpected: ('finedge', False)."""
    try:
        _maybe_refresh(settings)
        ds = dataset_of(path)
        mode = _SNAP["modes"].get(ds, "finedge") if ds else "finedge"
        return (mode if mode in MODES else "finedge"), bool(_SNAP["refused"]) and ds is not None
    except Exception:   # nosec B110 - routing must never break a data call: today's path
        return "finedge", False


# ------------------------------------------------------------------------------------------------ the database (frozen copy, shadow results)
_POOL: Dict[str, Any] = {"pool": None}


def set_pool(pool: Any) -> None:
    """The API and the worker hand over their database pool at start; without one the stored copy and the shadow results are simply not used."""
    _POOL["pool"] = pool


def _params_wo_token(params: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    return {k: v for k, v in (params or {}).items() if str(k).lower() != "token"}


def has_rows(payload: Any) -> bool:
    """True when an answer carries figures (finedge._has_rows: a non-empty list, or an object with a non-empty value besides its labels)."""
    from .finedge import _has_rows
    return _has_rows(payload)


def empty_for(path: str, payload: Any) -> bool:
    """Task #923, B4: an answer with no figures for a dataset where that means "missing" (EMPTY_MEANS_MISSING), not a real empty list."""
    return dataset_of(path) in EMPTY_MEANS_MISSING and not has_rows(payload)


def usable(payload: Any) -> bool:
    """A platform answer to serve as it is: anything but an error body (an empty list is a real answer: no dividends, no IPO)."""
    from .finedge_capture import error_in
    return error_in(payload) is None


async def frozen(path: str, params: Optional[Dict[str, Any]]) -> Optional[Tuple[Any, str]]:
    """The last good stored FinEdge answer for this request: (payload, fetched_at ISO) or None. Exact request first; for a request with a date
    window, the newest stored answer of the same path and other parameters (its window may differ: the newest figures FinLit holds)."""
    pool = _POOL["pool"]
    if pool is None:
        return None
    from .finedge_capture import req_key
    p = _params_wo_token(params)
    try:
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute("SET LOCAL statement_timeout = 2000")    # FROZEN_TIMEOUT_MS: a visitor never waits long for the stored copy
            row = await conn.fetchrow("SELECT body_gz, fetched_at FROM finedge_raw WHERE req_key = $1 AND http_status = 200 AND (rows IS NULL OR rows > 0) "
                                      "ORDER BY fetched_at DESC LIMIT 1", req_key(path, p))
            if row is None and any(k in p for k in DATE_KEYS):
                rest = {k: str(v) for k, v in p.items() if k not in DATE_KEYS}
                row = await conn.fetchrow("SELECT body_gz, fetched_at FROM finedge_raw WHERE path = $1 AND http_status = 200 AND (rows IS NULL OR rows > 0) "
                                          "AND (params - $3::text[]) = $2::jsonb ORDER BY last_period DESC NULLS LAST, fetched_at DESC LIMIT 1",
                                          path, json.dumps(rest), list(DATE_KEYS))
            if row is None and path == ANNOUNCEMENTS_PATH and p.get("symbol"):
                return await _announcements_from_weeks(conn, p)
        if row is None:
            return None
        return json.loads(gzip.decompress(row["body_gz"])), row["fetched_at"].isoformat(timespec="seconds")
    except Exception as exc:
        log.warning("stored copy not read for %s: %s", log_path(path), redact_secrets(type(exc).__name__))
        return None


ANNOUNCEMENTS_PATH = "/corp-announcements"
ANNOUNCEMENT_SYMBOL_KEYS = ("nse_code", "stock_symbol", "symbol", "nse_symbol")   # the provider's names for the company (dochistory.from_provider)


async def _announcements_from_weeks(conn: Any, p: Dict[str, str]) -> Optional[Tuple[Any, str]]:
    """22 Dec 2026 (for #899: a report rebuilt from the capture alone after FinEdge ends): one company's announcements over a window, from the
    capture's market-wide weekly copies (finedge_capture copies announcements market-wide, week by week, not company by company), keeping only that
    company's rows. Shaped as the first weekly answer is (its longest list replaced); None when no stored week overlaps the window."""
    from .finedge_capture import _longest_list
    sym = str(p.get("symbol") or "").strip().upper()
    lo, hi = str(p.get("from_date") or "0000-00-00"), str(p.get("to_date") or "9999-99-99")
    rows = await conn.fetch("SELECT DISTINCT ON (params) body_gz, fetched_at FROM finedge_raw WHERE path = $1 AND http_status = 200 "
                            "AND NOT (params ? 'symbol') AND params->>'to_date' >= $2 AND params->>'from_date' <= $3 "
                            "ORDER BY params, fetched_at DESC", ANNOUNCEMENTS_PATH, lo, hi)
    if not rows:
        return None
    shape: Any = None
    picked: List[Any] = []
    newest = max(r["fetched_at"] for r in rows)
    for r in rows:
        payload = json.loads(gzip.decompress(r["body_gz"]))
        if shape is None:
            shape = payload
        for a in _longest_list(payload) or []:
            if isinstance(a, dict) and any(str(a.get(k) or "").strip().upper() == sym for k in ANNOUNCEMENT_SYMBOL_KEYS):
                picked.append(a)
    if isinstance(shape, dict):
        key = max((k for k, v in shape.items() if isinstance(v, list)), key=lambda k: len(shape[k]), default="data")
        out: Any = {**shape, key: picked}
    else:
        out = picked
    return out, newest.isoformat(timespec="seconds")


# ------------------------------------------------------------------------------------------------ FinEdge refused the key
async def record_refused(refused: Dict[str, Any], conn: Any = None, actor: str = "safety net") -> bool:
    """Keeps a confirmed refusal in Postgres (once; one log row). Without a pool, or if Postgres fails, the copy in Redis stands and the next
    publish (the supervisor's, each minute) writes it here."""
    async def write(c) -> None:
        async with c.transaction():
            if await c.fetchval("INSERT INTO data_source_state (key, body) VALUES ('finedge', $1::jsonb) ON CONFLICT (key) DO NOTHING RETURNING 1",
                                json.dumps({"refused": refused})):
                await c.execute("INSERT INTO data_source_log (actor, dataset, from_mode, to_mode, via) VALUES ($1, '*', 'finedge', "
                                "'platform, then stored copy', 'safety-net')", actor)
    try:
        if conn is not None:
            await write(conn)
            return True
        pool = _POOL["pool"]
        if pool is None:
            return False
        async with pool.acquire() as c:
            await write(c)
        return True
    except Exception as exc:
        log.warning("refused key not recorded in Postgres: %s", type(exc).__name__)
        return False


async def confirm_refused(client: Any, path: str, status: int) -> bool:
    """A 401/403 may be one endpoint the plan does not cover: a second, different request must be refused too. One process checks at a time (a
    Redis lock for 5 minutes); confirmed, the flag goes to Redis at once (every process within a minute) and to Postgres by the supervisor."""
    if _SNAP["refused"]:
        return True
    now = time.monotonic()
    if now - _SNAP.get("checked_at", float("-inf")) < CONFIRM_EVERY_S:
        return False                                       # this process checked a minute ago: the error goes to the caller as before
    settings = client.settings
    try:
        import redis.asyncio as aioredis
        r = aioredis.Redis.from_url(settings.redis_url, socket_timeout=2, socket_connect_timeout=2)
    except Exception:
        _SNAP["checked_at"] = now
        return False
    try:
        try:
            took = await r.set(CONFIRM_LOCK, "1", nx=True, ex=120)
        except Exception:
            _SNAP["checked_at"] = now                      # Redis down: no new connection per refused request, once a minute at most
            return False
        if not took:
            raw = await r.get(REDIS_KEY)                   # another process is checking (or has): use its answer, ask again next time
            body = json.loads(raw) if raw else {}
            if body.get("refused"):
                apply_snapshot(body)
                return True
            return False
        _SNAP["checked_at"] = now
        probe = "/company-profile/TCS" if not path.startswith("/company-profile/TCS") else "/company-profile/INFY"
        try:
            resp = await client._client.get(probe, params={"token": settings.finedge_api_key}, timeout=4)
            second = resp.status_code
        except Exception:
            second = None                                  # the host did not answer: not a refused key
        if second not in PLAN_ENDED:
            await r.delete(CONFIRM_LOCK)                   # not the key: a later refusal is checked again
            return False
        refused = {"since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": int(status), "path": path.split("?")[0][:80]}
        await record_refused(refused)                      # Postgres first (if it fails, the supervisor's next publish writes it from Redis)
        raw = await r.get(REDIS_KEY)
        body = json.loads(raw) if raw else {"modes": dict(_SNAP["modes"])}
        body["refused"] = refused
        await r.set(REDIS_KEY, json.dumps(body))
        apply_snapshot(body)
        _SNAP["confirmed_at"] = time.monotonic()
        log.warning("FinEdge refused the key (HTTP %s twice): datasets on finedge now use the platform, then the stored copy", status)
        return True
    except Exception:
        return False
    finally:
        try:
            await r.aclose()
        except Exception:   # nosec B110
            pass


# ------------------------------------------------------------------------------------------------ FinEdge gone dark (task #923, B1)
_DARK: Dict[str, Any] = {"streak": 0, "first": None, "last": None, "checked_at": float("-inf"), "recheck_at": float("-inf"), "task": None}


def outcome_of(status: Optional[int], payload: Any = None, answered: bool = False) -> Optional[str]:
    """What one FinEdge answer says about FinEdge itself: None good (figures came back), "" neutral (a 400/422 or a rate limit: FinEdge is
    there), else why it is bad ("no answer", "HTTP 503", "HTTP 404", "empty answer"). Pure."""
    if answered:
        return None if has_rows(payload) else "empty answer"
    if status is None:
        return "no answer"
    if status >= 500 or status == 404 or status in PLAN_ENDED:
        return f"HTTP {status}"
    return ""


def note_outcome(path: str, outcome: Optional[str], now: Optional[float] = None) -> bool:
    """Counts one answer from a watched dataset. True once the bad ones in a row reach DARK_STREAK over at least DARK_MIN_S (the caller then
    confirms with the probes). Never raises."""
    try:
        if dataset_of(path) not in DARK_DATASETS or outcome == "":
            return False
        now = time.monotonic() if now is None else now
        if outcome is None:
            _DARK.update(streak=0, first=None, last=None)
            return False
        if _DARK["first"] is None:
            _DARK["first"] = now
        _DARK["streak"] += 1
        _DARK["last"] = outcome
        return _DARK["streak"] >= DARK_STREAK and now - _DARK["first"] >= DARK_MIN_S
    except Exception:
        return False


def is_dark() -> bool:
    return bool(_SNAP["refused"]) and (_SNAP["refused"] or {}).get("kind") == "dark"


async def _probe(client: Any) -> List[Optional[str]]:
    """Each of DARK_PROBES asked of FinEdge once: its outcome_of (None = figures came back)."""
    out: List[Optional[str]] = []
    for path, params in DARK_PROBES:
        try:
            resp = await client._client.get(path, params={**params, "token": client.settings.finedge_api_key}, timeout=DARK_PROBE_TIMEOUT)
        except Exception:
            out.append("no answer")
            continue
        if resp.status_code >= 400:
            out.append(outcome_of(resp.status_code) or f"HTTP {resp.status_code}")
            continue
        try:
            out.append(outcome_of(resp.status_code, resp.json(), answered=True))
        except ValueError:
            out.append("not JSON")
    return out


def dark_reason(streak: int, last: Optional[str], probes: List[Optional[str]]) -> str:
    kinds = sorted({p for p in probes if p})
    return f"{streak} core answers in a row failed (last: {last}); then {len([p for p in probes if p])} of {len(probes)} checks: {', '.join(kinds)}"


async def confirm_dark(client: Any, path: str) -> bool:
    """The streak was reached: every probe must answer badly too. One process checks at a time (a Redis lock), at most once a minute per process.
    Confirmed, the same flag a refused key sets goes to Redis (every process within a minute) and Postgres, with kind "dark" and the reason."""
    if _SNAP["refused"]:
        return True
    now = time.monotonic()
    if now - _DARK["checked_at"] < CONFIRM_EVERY_S:
        return False
    _DARK["checked_at"] = now
    try:
        import redis.asyncio as aioredis
        r = aioredis.Redis.from_url(client.settings.redis_url, socket_timeout=2, socket_connect_timeout=2)
    except Exception:
        return False
    try:
        try:
            took = await r.set(DARK_LOCK, "1", nx=True, ex=120)
        except Exception:
            return False
        if not took:
            raw = await r.get(REDIS_KEY)
            body = json.loads(raw) if raw else {}
            if body.get("refused"):
                apply_snapshot(body)
                return True
            return False
        probes = await _probe(client)
        if not all(probes):
            _DARK.update(streak=0, first=None, last=None)
            await r.delete(DARK_LOCK)
            return False
        reason = dark_reason(_DARK["streak"], _DARK["last"], probes)
        refused = {"since": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "status": None, "kind": "dark", "reason": reason,
                   "path": log_path(path)[:80]}
        await record_refused(refused, actor="safety net (FinEdge dark)")
        raw = await r.get(REDIS_KEY)
        body = json.loads(raw) if raw else {"modes": dict(_SNAP["modes"])}
        body["refused"] = refused
        await r.set(REDIS_KEY, json.dumps(body))
        apply_snapshot(body)
        _SNAP["confirmed_at"] = time.monotonic()
        log.warning("FinEdge went dark (%s): datasets on finedge now use the platform, then the stored copy", reason)
        return True
    except Exception:
        return False
    finally:
        try:
            await r.aclose()
        except Exception:   # nosec B110
            pass


async def recover_dark(client: Any) -> bool:
    """While the flag is "dark" (never a refused key: that one is cleared in the Console): every probe answering with figures clears it, in
    Postgres first (the supervisor publishes Postgres to Redis each minute) and then Redis, with a row in the switch log. Never raises."""
    pool = _POOL["pool"]
    if not is_dark() or pool is None:
        return False
    try:
        import redis.asyncio as aioredis
        r = aioredis.Redis.from_url(client.settings.redis_url, socket_timeout=2, socket_connect_timeout=2)
    except Exception:
        return False
    try:
        if not await r.set(DARK_LOCK + ":recheck", "1", nx=True, ex=int(DARK_RECHECK_S)):
            return False
        probes = await _probe(client)
        if any(probes):
            return False
        async with pool.acquire() as conn, conn.transaction():
            await conn.execute("DELETE FROM data_source_state WHERE key = 'finedge' AND body->'refused'->>'kind' = 'dark'")
            await conn.execute("INSERT INTO data_source_log (actor, dataset, from_mode, to_mode, via) VALUES ('safety net (FinEdge answers again)', '*', "
                               "'platform, then stored copy', 'finedge', 'safety-net')")
        raw = await r.get(REDIS_KEY)
        body = json.loads(raw) if raw else {}
        body["refused"] = None
        await r.set(REDIS_KEY, json.dumps(body))
        await r.delete(DARK_LOCK)
        apply_snapshot(body)
        _DARK.update(streak=0, first=None, last=None, checked_at=float("-inf"))
        log.warning("FinEdge answers again (every check came back with figures): datasets on finedge use FinEdge again")
        return True
    except Exception as exc:
        log.warning("FinEdge recovery check failed: %s", type(exc).__name__)
        return False
    finally:
        try:
            await r.aclose()
        except Exception:   # nosec B110
            pass


def maybe_recover(client: Any) -> None:
    """Starts recover_dark in the background at most once per DARK_RECHECK_S per process: never on a visitor's path. Never raises."""
    try:
        now = time.monotonic()
        if not is_dark() or now - _DARK["recheck_at"] < DARK_RECHECK_S:
            return
        _DARK["recheck_at"] = now
        _DARK["task"] = asyncio.get_running_loop().create_task(recover_dark(client))
    except Exception:   # nosec B110
        pass


# ------------------------------------------------------------------------------------------------ shadow: a background sample, never on the visitor's path
class ShadowLane:
    """offer() only queues (no await); one background task asks the platform with its own client and records the comparison. Full queue, big
    answer, repeated request, no database: dropped. Closed with the FinEdge client (pending work is dropped)."""

    def __init__(self, settings: Any, sample: Optional[float] = None):
        import os
        self.settings = settings
        self.sample = sample if sample is not None else float(os.getenv("DATA_SOURCE_SHADOW_SAMPLE", "") or SHADOW_SAMPLE)
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=SHADOW_QUEUE)
        self.seen: "collections.OrderedDict[str, float]" = collections.OrderedDict()
        self.task: Optional[asyncio.Task] = None
        self.client: Optional[httpx.AsyncClient] = None
        self.done = 0

    def offer(self, path: str, params: Optional[Dict[str, Any]], body: bytes) -> None:
        try:
            if _POOL["pool"] is None or not platform_configured(self.settings) or random.random() >= self.sample or len(body) > SHADOW_MAX_BYTES:  # nosec B311 - sampling, not security
                return
            from .finedge_capture import req_key
            p = _params_wo_token(params)
            key = req_key(path, p)
            now = time.monotonic()
            if now - self.seen.get(key, -1e9) < 600:
                return
            self.seen[key] = now
            while len(self.seen) > SHADOW_DEDUPE:
                self.seen.popitem(last=False)
            self.queue.put_nowait((path, p, body))
            if self.task is None or self.task.done():
                self.task = asyncio.get_running_loop().create_task(self._consume())
        except Exception:   # nosec B110 - a full queue or anything else: the sample is skipped, the visitor's answer is untouched
            pass

    async def _consume(self) -> None:
        while True:
            path, params, fe_body = await self.queue.get()
            try:
                if self.client is None:
                    self.client = platform_client(self.settings)
                resp = await self.client.get(path, params=params)
                pf = resp.json() if resp.status_code < 400 else None
                fe = json.loads(fe_body)
                from .data_source import record_comparison
                from .dataplatform_compare import compare_payloads
                result = await asyncio.to_thread(compare_payloads, fe, pf)
                await record_comparison(_POOL["pool"], dataset_of(path) or "unmapped", "live", path, params, result)
                self.done += 1
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.debug("shadow comparison skipped: %s", redact_secrets(type(exc).__name__))

    async def aclose(self) -> None:
        if self.task is not None:
            self.task.cancel()
            try:
                await self.task
            except BaseException:   # nosec B110 - cancelled on purpose
                pass
        if self.client is not None:
            await self.client.aclose()


SOURCE_HEADER = "X-FDP-Source"     # the platform says where an answer came from: platform | finedge-copy


async def ask_platform_full(client: httpx.AsyncClient, path: str, params: Optional[Dict[str, Any]]) -> Tuple[Optional[int], Any, Optional[str]]:
    """(status, payload, X-FDP-Source) from the platform; (None, None, None) when it did not answer (a timeout, no connection). Never raises.
    The platform's compat API (Part 11): 200 with the answer (an empty wrapper when it holds nothing for the request), 404 for an unknown company or
    path, 422 when it cannot answer exactly."""
    try:
        resp = await client.get(path, params=_params_wo_token(params))
    except Exception as exc:
        log.info("platform did not answer %s: %s", log_path(path), type(exc).__name__)
        return None, None, None
    src = (resp.headers.get(SOURCE_HEADER) or "").strip()[:40] or None
    if resp.status_code >= 400:
        return resp.status_code, None, src
    try:
        return resp.status_code, resp.json(), src
    except ValueError:
        return resp.status_code, None, src


async def ask_platform(client: httpx.AsyncClient, path: str, params: Optional[Dict[str, Any]]) -> Tuple[Optional[int], Any]:
    """(status, payload) from the platform; (None, None) when it did not answer. Never raises."""
    status, payload, _ = await ask_platform_full(client, path, params)
    return status, payload


_NOTED: Dict[str, Any] = {"at": float("-inf"), "n": 0}


def note_cannot_answer(path: str, why: str) -> None:
    """One warning a minute at most (with how many requests it stands for), so a platform outage during a refresh of thousands of companies does
    not flood the log."""
    _NOTED["n"] += 1
    now = time.monotonic()
    if now - _NOTED["at"] >= 60:
        log.warning("platform could not answer %s (%s): FinLit keeps its last good data (%d such requests in the last minute)", log_path(path), why, _NOTED["n"])
        _NOTED.update(at=now, n=0)


def cannot_answer(status: Optional[int]) -> bool:
    """The platform could not answer this request (422: not exactly; any 5xx; a timeout or no connection): FinLit keeps its last good data."""
    return status is None or status == 422 or status >= 500


def summary_of(snapshot_body: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Which source each dataset really uses now (the refused-key safety net included)."""
    modes = snapshot_body.get("modes") or {}
    refused = bool(snapshot_body.get("refused"))
    out = []
    for ds, label in DATASETS:
        m = modes.get(ds, "finedge")
        live = ("platform, then stored copy" if refused and m in ("finedge", "shadow") else
                {"finedge": "FinEdge", "shadow": "FinEdge (platform compared)", "platform": "FinLit Data platform", "frozen": "stored copy"}[m])
        out.append({"dataset": ds, "label": label, "mode": m, "live": live})
    return out
