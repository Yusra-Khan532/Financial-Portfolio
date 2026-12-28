"""Postgres (source of truth) + Redis (hot path) for precomputed snapshots.

Read path, per request: one Redis HMGET (body + etag) -> bytes on the wire. If Redis is cold,
one Postgres primary-key lookup, then Redis is re-filled. Nothing is computed per request.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import math
import logging
import re
import time
import asyncio
import zlib
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

import asyncpg
import os

from . import botlane, jsonx
import redis.asyncio as aioredis

from .snapshot import LENDER_OP, LENDER_RULE, SNAPSHOT_VERSION
from .normalize.statements import LENDER_SECTORS

LENDER_SECTORS_SQL = ", ".join("'" + s.replace("'", "''") + "'" for s in sorted(LENDER_SECTORS))   # code constants only
# 23 Dec 2026 (for #899): from this moment (27 Dec 00:00 IST, the coordinator's date; set when FinEdge was to end on 26 Dec and kept there after
# #2384 moved that end to 22 Jan 2027) a flagged lender-kind report built before lenderRule 2 is rebuilt also outside the top set
# (Store.LENDER_FLAGGED_KIND); until then only inside it and among the reports members use or opened
LENDER_ALL_FROM = datetime(2026, 12, 26, 18, 30, tzinfo=timezone.utc)
from .config import Settings, get_settings
from .isin import SHARE_FIRST


# Task #542: the house date is "4 Dec 2026". Company sections stored before it was fixed in snapshot.py say "As of 04 Dec 2026" (the
# P/E and P/B date in the summary's keyMetrics and the ratios' latest). Every read of a stored section passes through here, so the
# page, the SEO page, the PDF and the assistant all read the house date until the section is next rebuilt. The validator changes
# with the text, so a browser holding the old copy is sent the new one, not "not modified".
_OLD_AS_OF = re.compile(rb"As of 0([1-9]) (Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) (\d{4})")


def house_dates(body: bytes, etag: str) -> Tuple[bytes, str]:
    """A stored section with any "As of 04 Dec 2026" read as "As of 4 Dec 2026"; unchanged (same bytes, same etag) when there is none."""
    if b"As of 0" not in body:
        return body, etag
    fixed = _OLD_AS_OF.sub(rb"As of \1 \2 \3", body)
    if fixed == body:
        return body, etag
    return fixed, (etag[:-1] + '-d"') if etag.endswith('"') else etag + "-d"


def _guarded(section: str, hit: Tuple[bytes, str]) -> Tuple[bytes, str]:
    """Task #907: a stored financials section with every period that copies an earlier one's figures shown blank, with its reason
    (normalize/duplicates.py), so a report built before the check is served guarded too; its etag gains "-p" only when something changed. The
    stored row and its Redis copy are left exactly as they are (the nightly rebuild stores the guarded section itself)."""
    if section != "financials":
        return hit
    from .normalize.duplicates import guard_body
    return guard_body(bytes(hit[0]), hit[1])


log = logging.getLogger("finlit.store")
MIGRATIONS = Path(__file__).parent / "migrations"
SEARCH_KEY = "search-index:v4"   # v4 (17 Dec 2026, task #750): NSE's 12 macro sectors and industries from the stored classification; v3 (23 Nov 2026, task #336): the list carries each company's NSE industry (`industries`, `ind`); v2 added `bseId`. A new key makes every server build it at once
STOCK_TTL = 6 * 3600
SEARCH_TTL = 6 * 3600   # the name list (~350 KB read from Postgres to build); a load or a universe refresh drops it sooner
QUOTE_SYMBOLS_KEY = "quotes:symbols"   # who the minute-by-minute quote job updates: the list changes when a report is first loaded or pruned, not every minute
QUOTE_SYMBOLS_TTL = 1800
# What the screener figures are worked out from, besides the live summary: unchanged between full loads, so the quote job keeps them in Redis (compressed,
# and cut to the parts screener/compute.py and advanced/derive.py read: the glossary alone is 32 KB of a ratios report) and does not read ~100 KB a company
# from Postgres every minute. If a figure starts to read another part, add it here: tests/test_egress.py compares the figures both ways.
INPUT_SECTIONS = ("financials", "ratios", "ownership", "events", "stats", "price")
INPUT_TTL = 8 * 86400   # renewed every time the quote job reads them
# The same cuts made inside Postgres (j = the section parsed), so a cache miss does not pull the whole report across the wire either.
INPUT_CUT_SQL = ("CASE section "
                 "WHEN 'ratios' THEN jsonb_build_object('latest', j -> 'latest', 'history', j -> 'history', 'valuationHistory', j -> 'valuationHistory')::text "
                 "WHEN 'stats' THEN jsonb_build_object('volatility', jsonb_build_object('current', j #> '{volatility,current}'), 'drawdown', jsonb_build_object('max', j #> '{drawdown,max}'))::text "
                 "WHEN 'events' THEN jsonb_build_object('actions', j -> 'actions', 'dividendsByFY', j -> 'dividendsByFY')::text "
                 "WHEN 'price' THEN jsonb_build_object('daily', jsonb_build_object('t', j #> '{daily,t}', 'c', j #> '{daily,c}', 'v', j #> '{daily,v}', 'h', j #> '{daily,h}', 'l', j #> '{daily,l}'), 'technical', j -> 'technical')::text "
                 "ELSE body END")
# Task #283 PR C: the coverage gap between the retired overall score and FinLit Prism, over listed companies (admin data-health only).
PRISM_GAP_SQL = """WITH iq AS (SELECT DISTINCT symbol FROM scores WHERE model = 'v1' AND overall IS NOT NULL),
       pz AS (SELECT DISTINCT symbol FROM prism_reports WHERE final IS NOT NULL AND status IS DISTINCT FROM 'NOT RATED')
SELECT (SELECT count(*) FROM companies) AS listed,
       (SELECT count(*) FROM companies c JOIN iq ON iq.symbol = c.symbol) AS retired,
       (SELECT count(*) FROM companies c JOIN pz ON pz.symbol = c.symbol) AS prism,
       (SELECT count(*) FROM companies c JOIN iq ON iq.symbol = c.symbol WHERE NOT EXISTS (SELECT 1 FROM pz WHERE pz.symbol = c.symbol)) AS gap"""
VIEWED_KEY = "viewed"   # sorted set: symbol -> last time a member or visitor opened its report (keeps it stored when pruning)
# What the website lists for every company. The 170 screener numbers (scores.metrics) are left out on purpose: they are ~2 KB a company and only /api/screener/query needs them.
LIST_COLUMNS = ("symbol, statement, model, overall, band, pillar_quality, pillar_growth, pillar_profitability, pillar_balance, pillar_technical, price, market_cap, "
                "pe, pb, roe, roce, dividend_yield, debt_to_equity, sales_cagr, profit_cagr, operating_margin, change_pct, return_1m, return_1y, sector, name, updated_at, "
                "(CASE WHEN live_at > updated_at THEN live_at ELSE updated_at END) AS scored_at")   # scored_at: when the score was last worked out (a full build or a live-price recompute)

# The 52-week and return figures the score screeners can show as optional columns, read from the stored screener numbers (scores.metrics).
EXTRA_KEYS = ("pct_from_high", "ret_3m", "ret_6m")
PRICE_EXTRAS = ", ".join(f"NULLIF(metrics ->> '{k}', '')::float8 AS {k}" for k in EXTRA_KEYS)

SCORE_COLUMNS = ("symbol", "statement", "model", "overall", "band", "pillar_quality", "pillar_growth",
                 "pillar_profitability", "pillar_balance", "pillar_technical", "price", "market_cap", "pe", "roe",
                 "dividend_yield", "sector", "name", "pb", "roce", "debt_to_equity", "sales_cagr", "profit_cagr",
                 "operating_margin", "change_pct", "return_1m", "return_1y", "industry", "macro_sector", "metrics")
SCORE_UPSERT = """
INSERT INTO scores (symbol, statement, model, overall, band, pillar_quality, pillar_growth, pillar_profitability,
                    pillar_balance, pillar_technical, price, market_cap, pe, roe, dividend_yield, sector, name, pb, roce,
                    debt_to_equity, sales_cagr, profit_cagr, operating_margin, change_pct, return_1m, return_1y, industry, macro_sector, metrics, updated_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22, $23, $24, $25, $26, $27, $28, $29::jsonb, now())
ON CONFLICT (symbol, statement, model) DO UPDATE SET
    overall = EXCLUDED.overall, band = EXCLUDED.band, pillar_quality = EXCLUDED.pillar_quality,
    pillar_growth = EXCLUDED.pillar_growth, pillar_profitability = EXCLUDED.pillar_profitability,
    pillar_balance = EXCLUDED.pillar_balance, pillar_technical = EXCLUDED.pillar_technical,
    price = EXCLUDED.price, market_cap = EXCLUDED.market_cap, pe = EXCLUDED.pe, roe = EXCLUDED.roe,
    dividend_yield = EXCLUDED.dividend_yield, sector = EXCLUDED.sector, name = EXCLUDED.name, pb = EXCLUDED.pb,
    roce = EXCLUDED.roce, debt_to_equity = EXCLUDED.debt_to_equity, sales_cagr = EXCLUDED.sales_cagr,
    profit_cagr = EXCLUDED.profit_cagr, operating_margin = EXCLUDED.operating_margin,
    change_pct = EXCLUDED.change_pct, return_1m = EXCLUDED.return_1m, return_1y = EXCLUDED.return_1y, industry = EXCLUDED.industry, macro_sector = EXCLUDED.macro_sector,
    metrics = EXCLUDED.metrics, updated_at = now(), changed_at = now()
"""


# Store.save_sections: refresh the fields of a cached company's hash, never create the hash and never touch its TTL (HSET and HDEL keep it).
# KEYS[1] the stock hash; ARGV[1] how many of the following ARGV are field/value pairs to set; the ARGV after those are fields to remove.
REFRESH_IF_CACHED_LUA = """
if redis.call('EXISTS', KEYS[1]) == 0 then return 0 end
local n = tonumber(ARGV[1])
if n > 0 then redis.call('HSET', KEYS[1], unpack(ARGV, 2, n + 1)) end
if #ARGV > n + 1 then redis.call('HDEL', KEYS[1], unpack(ARGV, n + 2, #ARGV)) end
return 1
"""


def dumps(value: Any) -> bytes:
    return jsonx.dumps(value, option=jsonx.OPT_NON_STR_KEYS | jsonx.OPT_SERIALIZE_NUMPY)


def etag_for(body: bytes) -> str:
    return '"' + hashlib.blake2b(body, digest_size=10).hexdigest() + '"'


def stock_key(symbol: str, statement: str) -> str:
    return f"stock:{symbol.upper()}:{statement}"


def _loggable(text: str) -> str:
    """A value from a request, safe for one log line: line breaks would let it forge log entries (CodeQL log injection)."""
    return text.replace("\r", "\\r").replace("\n", "\\n")


def inputs_key(symbol: str, statement: str) -> str:
    return f"mi:{symbol.upper()}:{statement}"


def cut_input(name: str, body: Any) -> Any:
    """A stored section as the screener figures read it (the same cut INPUT_CUT_SQL makes in the database)."""
    g = (lambda d, k: d.get(k) if isinstance(d, dict) else None)
    if name == "ratios":
        return {k: g(body, k) for k in ("latest", "history", "valuationHistory")}
    if name == "stats":
        return {"volatility": {"current": g(g(body, "volatility"), "current")}, "drawdown": {"max": g(g(body, "drawdown"), "max")}}
    if name == "events":
        return {k: g(body, k) for k in ("actions", "dividendsByFY")}
    if name == "price":
        d = g(body, "daily")
        return {"daily": {k: g(d, k) for k in ("t", "c", "v", "h", "l")}, "technical": g(body, "technical")}
    return body


def prepare_dsn(url: str) -> tuple:
    """Managed Postgres hosts (Neon, Supabase...) hand out URLs asyncpg cannot use as they are.
    Drops options asyncpg does not know (channel_binding), and turns off the prepared-statement cache for pooled endpoints
    (PgBouncer in transaction mode, host contains "-pooler"). Returns (dsn, extra create_pool keyword arguments)."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    parts = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() != "channel_binding"]
    extra = {"statement_cache_size": 0} if "-pooler" in (parts.hostname or "") else {}
    return urlunsplit(parts._replace(query=urlencode(query))), extra


async def _upstox_health(redis) -> dict:
    from .upstox import health_line
    return await health_line(redis)


IDLE_CONNECTION_SECONDS = 30.0   # a pooled connection unused for this long is closed (see Store.connect)
REDIS_MAX_CONNECTIONS = int(os.getenv("REDIS_MAX_CONNECTIONS", "40"))   # below Render Key Value's connection cap; the worker opens its own
REDIS_TIMEOUT = 3.0   # seconds: a hung Redis must fail a request quickly (it is a cache: callers fall back to Postgres), not hold it for 15 s


POOL_MAX = 10   # connections the website's pool may hold


def pool_size() -> int:
    """The pool's size: POOL_MAX, or less where FINLIT_DB_POOL_MAX says so. The job runner sets it for every job process (finlit/jobs/runner.py,
    job_env) so the jobs share the database with the website instead of crowding it (9 Dec 2026). Never more than POOL_MAX, never below 2."""
    raw = os.getenv("FINLIT_DB_POOL_MAX", "").strip()
    try:
        return max(2, min(POOL_MAX, int(raw))) if raw else POOL_MAX
    except ValueError:
        return POOL_MAX


def connection_label() -> str:
    """application_name of each connection, so the database's own activity view shows which job (or the website) runs a query."""
    return ("finlit-job:" + os.getenv("FINLIT_JOB_NAME", "").strip())[:63] if os.getenv("FINLIT_JOB_NAME", "").strip() else "finlit"


# How long one statement may take before asyncpg gives up on it (command_timeout) and how long opening a connection may take (11 Dec 2026).
# The website keeps 10 s and 15 s: a visitor must get an answer or an error quickly. A job process (the runner sets FINLIT_JOB_NAME for every job)
# gets 120 s and 60 s: its own time limit (max_runtime_min, at least 8 minutes) is what bounds it. On 11 Dec 2026, with the server busy (load
# 5.9 per core), statements that take one or two seconds on a quiet server passed 10 s, asyncpg cancelled them and the jobs ended with a bare
# "TimeoutError" (doc-articles, results) or, when the cancel itself was not answered within the same 10 s and asyncpg closed the connection,
# "InterfaceError: connection is closed" (world-cluster); lab-rsi and price-sections ended the same way before recording anything.
# FINLIT_DB_COMMAND_TIMEOUT overrides both (seconds).
WEB_COMMAND_TIMEOUT_S = 10.0
JOB_COMMAND_TIMEOUT_S = 120.0
WEB_CONNECT_TIMEOUT_S = 15.0
JOB_CONNECT_TIMEOUT_S = 60.0
# A command an operator runs by hand (docker exec, no FINLIT_JOB_NAME) got the website's 10 s: finedge-ask-again's dry run ended on a TimeoutError on the
# live server (23 Dec 2026, for #899). The worker commands that read the whole FinEdge capture ask for this instead (worker.BY_HAND_LONG).
BY_HAND_COMMAND_TIMEOUT_S = 300.0


def is_job_process() -> bool:
    return bool(os.getenv("FINLIT_JOB_NAME", "").strip())


def command_timeout(by_hand: Optional[float] = None) -> float:
    """`by_hand`: the limit of a command run by hand (not by the job runner). The setting overrides it, and a job process keeps its own."""
    raw = os.getenv("FINLIT_DB_COMMAND_TIMEOUT", "").strip()
    try:
        if raw and float(raw) > 0:
            return float(raw)
    except ValueError:
        pass
    return JOB_COMMAND_TIMEOUT_S if is_job_process() else by_hand or WEB_COMMAND_TIMEOUT_S


def connect_timeout() -> float:
    return JOB_CONNECT_TIMEOUT_S if is_job_process() else WEB_CONNECT_TIMEOUT_S


# Postgres's JIT compiler is off for FinLit's connections (11 Dec 2026). It compiles a query with LLVM whenever the planner's cost estimate is
# above jit_above_cost, and a query over a TimescaleDB hypertable with an array of symbols is estimated in the millions (every chunk, a generic
# row count) however few rows it reads. Measured on a copy of the production shape (price_daily of 5,000 companies over 500 days, compressed
# after 30 days, PostgreSQL 16 + TimescaleDB 2.17): lab-rsi's daily closes of the 218 F&O shares took 1.21 s with JIT (1.0 s of it LLVM
# compiling, every run, nothing cached) and 0.12 s without. On the 2-CPU server that compile is CPU every job pays again on every run.
SERVER_SETTINGS = {"jit": "off"}

# Errors that say the database (or Redis) was slow or the connection dropped, not that the query or the data is wrong: a job tries the step
# again after a pause (retry_transient) instead of ending the whole run.
TRANSIENT_DB_ERRORS: Tuple[type, ...] = (asyncio.TimeoutError, TimeoutError, ConnectionError, asyncpg.exceptions.InterfaceError,
                                        asyncpg.exceptions.ConnectionDoesNotExistError, asyncpg.exceptions.CannotConnectNowError,
                                        asyncpg.exceptions.TooManyConnectionsError, asyncpg.exceptions.QueryCanceledError,
                                        asyncpg.exceptions.DeadlockDetectedError, asyncpg.exceptions.LockNotAvailableError,
                                        aioredis.ConnectionError, aioredis.TimeoutError)


async def retry_transient(step: Callable[[], Awaitable[Any]], what: str, tries: int = 3, pause_s: float = 5.0) -> Any:
    """Run `step` (a coroutine function, called afresh each try), trying again after a pause when it ends with one of TRANSIENT_DB_ERRORS.
    The step must be safe to repeat (a read, or a write inside its own transaction). The last error is raised as it was."""
    for attempt in range(1, tries + 1):
        try:
            return await step()
        except TRANSIENT_DB_ERRORS as exc:
            if attempt == tries:
                raise
            log.warning("%s: %s (try %d of %d); trying again in %g s", what, describe_error(exc), attempt, tries, pause_s * attempt)
            await asyncio.sleep(pause_s * attempt)


def describe_error(exc: BaseException) -> str:
    """One line for a run's record: the error, and the one it happened while handling (asyncpg's "connection is closed" hides the timeout
    that closed it), e.g. "InterfaceError: cannot perform operation: connection is closed (after TimeoutError)"."""
    text = f"{type(exc).__name__}: {exc}".rstrip(": ").strip()
    cause = exc.__cause__ or exc.__context__
    if cause is not None and cause is not exc:
        text += f" (after {type(cause).__name__}" + (f": {cause}" if str(cause) else "") + ")"
    return text[:300]


# The website's database connections (18 Dec 2026). A member's two-step sign-in answered "The member database is temporarily unavailable": the
# website's pool kept no connection while it was quiet (min_size 0, closed after 30 s, a rule made for the Neon database, which had to be able to
# sleep), so the first request after a quiet half-minute had to open a new connection, and on the 2 GB server under memory pressure (272 MB free, swap
# in use) opening one took longer than the 5 s the website waits (`acquire_timeout`). Measured live the same morning: the first sign-in after 45 s of
# quiet took 43 s, 60 s+ and 16 s; the next one at once 3, 25 and 1.4 s. Now, on our own database server (not a serverless host):
#   - the website keeps WEB_WARM_CONNECTIONS (2) connections open and in use every WEB_WARM_EVERY_S, and closes idle ones only after WEB_IDLE_S;
#   - a website request that cannot get a connection within acquire_timeout tries once more, for up to WEB_ACQUIRE_RETRY_S, before it answers 503.
WEB_IDLE_S = 300.0
WEB_WARM_CONNECTIONS = 2
WEB_WARM_EVERY_S = 20.0
WEB_ACQUIRE_RETRY_S = 15.0
ACQUIRE_RETRY_ERRORS: Tuple[type, ...] = (asyncio.TimeoutError, TimeoutError, OSError, asyncpg.exceptions.CannotConnectNowError,
                                          asyncpg.exceptions.TooManyConnectionsError, asyncpg.exceptions.ConnectionDoesNotExistError)


def serverless_host(url: str) -> bool:
    """A database that sleeps when unused and is billed per awake hour (Neon): it must not be kept awake by warm connections."""
    from urllib.parse import urlsplit
    host = (urlsplit(url).hostname or "").lower()
    return host.endswith(".neon.tech") or "neon" in host.split(".")[0]


class _PatientAcquire:
    """`async with pool.acquire() as conn` and `await pool.acquire()` with one more, longer try when the first wait runs out or connecting fails."""
    __slots__ = ("pool", "first", "conn")

    def __init__(self, pool: "_Pool", first: float):
        self.pool, self.first, self.conn = pool, first, None

    async def _get(self):
        try:
            return await asyncpg.pool.Pool.acquire(self.pool, timeout=self.first)
        except ACQUIRE_RETRY_ERRORS as exc:
            logging.getLogger("finlit.store").warning("no database connection within %.0f s (%s): trying once more for up to %.0f s",
                                                      self.first, type(exc).__name__, WEB_ACQUIRE_RETRY_S)
            return await asyncpg.pool.Pool.acquire(self.pool, timeout=WEB_ACQUIRE_RETRY_S)

    def __await__(self):
        return self._get().__await__()

    async def __aenter__(self):
        self.conn = await self._get()
        return self.conn

    async def __aexit__(self, *exc):
        conn, self.conn = self.conn, None
        await self.pool.release(conn)


class _Pool(asyncpg.pool.Pool):
    """asyncpg's pool, but a request waiting for a free connection gives up after `acquire_timeout` seconds instead of waiting forever (once more,
    for up to WEB_ACQUIRE_RETRY_S, when `patient` is set: the website)."""
    __slots__ = ("acquire_timeout", "patient")

    def acquire(self, *, timeout=None):
        if timeout is None and self.acquire_timeout is not None and getattr(self, "patient", False):
            return _PatientAcquire(self, self.acquire_timeout)
        return super().acquire(timeout=self.acquire_timeout if timeout is None else timeout)


async def keep_warm(pool: asyncpg.pool.Pool, n: int = WEB_WARM_CONNECTIONS, every: float = WEB_WARM_EVERY_S) -> None:
    """Keeps n connections of the website's pool open: every `every` seconds n connections are taken at once and used for SELECT 1, so the pool
    never falls back to none while the site is quiet. Never raises; ends when cancelled (the app's shutdown)."""
    log = logging.getLogger("finlit.store")
    failed = False

    async def one():
        async with pool.acquire(timeout=WEB_ACQUIRE_RETRY_S) as conn:
            await conn.fetchval("SELECT 1")

    while True:
        try:
            await asyncio.gather(*(one() for _ in range(n)))
            if failed:
                log.warning("the website's warm database connections are back")
            failed = False
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if not failed:
                log.warning("could not keep the website's database connections warm (%s); trying again every %.0f s", type(exc).__name__, every)
            failed = True
        await asyncio.sleep(every)


def _redis(url: str) -> aioredis.Redis:
    from redis.asyncio.retry import Retry
    from redis.backoff import NoBackoff
    pool = aioredis.BlockingConnectionPool.from_url(url, max_connections=REDIS_MAX_CONNECTIONS, timeout=REDIS_TIMEOUT, socket_timeout=REDIS_TIMEOUT,
                                                    socket_connect_timeout=REDIS_TIMEOUT, health_check_interval=30, retry=Retry(NoBackoff(), 1))
    return aioredis.Redis(connection_pool=pool)


# A report our own accuracy checks refused is not rebuilt on every visit (14 Nov 2026: CHENNPETRO was rebuilt 105 times in a day and five BSE companies
# 20 to 64 times each, about 20 provider calls a time, so the nightly ingest never got through its list). The refusal is held for REFUSED_HOLD_S with the
# code version that made it: a new version (a fixed check) builds it again at the next visit, and the nightly ingest asks again once per refresh window.
REFUSED_HOLD_S = 6 * 3600


def refused_key(symbol: str, statement: str) -> str:
    return f"ingest:refused:{symbol.upper()}:{statement}"


def code_version() -> str:
    return os.getenv("APP_VERSION") or "unknown"


def own_codes(records: List[tuple], nse: Dict[str, set], bse: Dict[str, set], listed: Dict[str, List[str]]) -> Dict[str, Tuple[Optional[str], Optional[str]]]:
    """Task #936: {symbol: (its own NSE code, its own BSE code)} for the shares the provider gives another share's code. A company with two listed
    shares has two instruments and two ISINs, but the provider gives GATECHDVR the NSE code of GATECH, GATECH the BSE code of GATECHDVR (570005), and
    JISLDVREQS no NSE code and the BSE code of the ordinary share (500219). Prices, end-of-day files, ISINs and holdings are matched by these codes,
    so each showed the other share's price. `nse` and `bse`: the ISINs of a symbol on NSE and of a code on BSE; `listed`: the BSE codes of an ISIN.

    Only when the exchanges' lists say so. NSE: the symbol itself trades there today with another ISIN than the code's (without a code: than the
    BSE code's). BSE: the code's ISIN is not the one the share has on NSE, and BSE lists exactly one code with that. So a renamed company's old row
    (its symbol no longer trades), a BSE-only row, and every row when a list is empty or lacks an ISIN keep the codes they were given. Pure."""
    out: Dict[str, Tuple[Optional[str], Optional[str]]] = {}
    for sym, _name, nse_code, bse_code, *_ in records:
        code, own = str(nse_code or "").upper(), nse_code
        mine, theirs = nse.get(sym), nse.get(code) if code else bse.get(str(bse_code or ""))
        if code != sym and mine and theirs and not mine & theirs:
            own = sym
        have, there, own_bse = nse.get(str(own or "").upper()), bse.get(str(bse_code or "")), bse_code
        if have and there and not have & there:
            right = {c for i in have for c in listed.get(i, ())}
            if len(right) == 1:
                own_bse = right.pop()
        if (own, own_bse) != (nse_code, bse_code):
            out[sym] = (own, own_bse)
    return out


async def mixed_shares(store) -> set:
    """Task #936: the shares the provider calls by another share's code, so its quote for them can be the other share's. A read that fails names none."""
    try:
        async with store.pool.acquire() as conn:
            return {r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies WHERE provider_codes IS NOT NULL")}
    except Exception as e:
        log.warning("the shares with corrected codes could not be read; the provider's quote is used for all: %s", e)
        return set()


# The rows whose codes do not agree with each other (a handful of about 5,900), so only their instruments are looked at.
CODES_APART_SQL = """
SELECT r.symbol FROM unnest($1::text[], $2::text[], $3::text[]) AS r(symbol, nse, bse)
WHERE EXISTS (SELECT 1 FROM dhan_instruments n WHERE n.exch = 'NSE' AND n.symbol = r.symbol)
  AND ((r.nse <> '' AND upper(r.nse) <> r.symbol)
       OR (EXISTS (SELECT 1 FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = r.bse AND b.isin <> '')
           AND NOT EXISTS (SELECT 1 FROM dhan_instruments b JOIN dhan_instruments n ON n.isin = b.isin AND n.exch = 'NSE'
                           WHERE b.exch = 'BSE' AND b.security_id = r.bse AND n.symbol = r.symbol)))
"""


async def _with_own_codes(conn, records: List[tuple]) -> Tuple[List[tuple], Dict[str, dict]]:
    """The import's (symbol, name, nse, bse, consolidated) rows with each share's own codes (own_codes), and {symbol: what the provider had called it}."""
    from .dhan import EQUITY_SERIES
    apart = {r["symbol"] for r in await conn.fetch(CODES_APART_SQL, *[[str(r[k] or "") for r in records] for k in (0, 2, 3)])}
    if not apart:
        return records, {}
    rows = [r for r in records if r[0] in apart]
    nse: Dict[str, set] = {}
    bse: Dict[str, set] = {}
    listed: Dict[str, List[str]] = {}
    for r in await conn.fetch("SELECT symbol, isin FROM dhan_instruments WHERE exch = 'NSE' AND symbol = ANY($1::text[]) AND series = ANY($2::text[]) AND isin <> ''",
                              sorted({x for r in rows for x in (r[0], str(r[2] or "").upper()) if x}), list(EQUITY_SERIES)):
        nse.setdefault(r["symbol"], set()).add(r["isin"])
    for r in await conn.fetch("SELECT security_id, isin FROM dhan_instruments WHERE exch = 'BSE' AND isin <> '' AND (security_id = ANY($1::text[]) OR isin = ANY($2::text[]))",
                              [str(r[3]) for r in rows if r[3]], sorted(set().union(*nse.values())) if nse else []):
        bse.setdefault(r["security_id"], set()).add(r["isin"])
        listed.setdefault(r["isin"], []).append(r["security_id"])
    own = own_codes(rows, nse, bse, listed)
    given = {}
    for r in rows:
        if r[0] in own:
            given[r[0]] = {"nse": r[2], "bse": r[3]}
            log.info("companies: %s is a share of its own, NSE %s and BSE %s; the provider's codes for it, NSE %s and BSE %s, are not used", r[0], *own[r[0]], r[2], r[3])
    return [(r[0], r[1], *own[r[0]], *r[4:]) if r[0] in own else r for r in records], given


# Each company's ISIN, the same way the search list finds it: Dhan's NSE instrument (the share first, isin.SHARE_FIRST), else its BSE instrument, else the fund
# disclosure files' ISIN -> symbol list.
COMPANY_ISIN_SQL = """
    SELECT c.symbol,
           COALESCE((SELECT n.isin FROM dhan_instruments n WHERE n.exch = 'NSE' AND n.symbol = c.nse_code AND c.nse_code <> '' AND n.isin IS NOT NULL
                      ORDER BY <share first> LIMIT 1),
                    (SELECT b.isin FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = c.bse_code AND c.bse_code <> '' AND b.isin IS NOT NULL LIMIT 1),
                    (SELECT min(d.isin) FROM disclosure_isin d WHERE d.symbol = c.symbol)) AS isin
    FROM companies c WHERE c.symbol = ANY($1::text[])""".replace("<share first>", SHARE_FIRST.format("n"))   # nosec B608 - constants only



# Daily prices (price_daily): the last PRICE_DAYS days are kept, those older than COMPRESS_AFTER days compressed (TimescaleDB). docs/STORAGE.md
PRICE_DAYS = 500
COMPRESS_AFTER = 30
# Exchange candles (daily_candles, finlit/candles.py): kept CANDLE_DAYS days, a little over what any reader asks for (candles.DEFAULT_DAYS = 1150)
CANDLE_DAYS = 1200

class Store:
    db_tag = ""

    def __init__(self, pool: asyncpg.Pool, redis: aioredis.Redis, timescale: bool = False):
        self.pool, self.redis, self.timescale = pool, redis, timescale

    # ------------------------------------------------------------ lifecycle

    @classmethod
    async def connect(cls, settings: Optional[Settings] = None, migrate: bool = False, acquire_timeout: Optional[float] = None, idle_seconds: float = IDLE_CONNECTION_SECONDS,
                      patient: bool = False, by_hand_timeout: Optional[float] = None) -> "Store":
        """`acquire_timeout`: the API passes a few seconds so a stalled database answers 503 instead of hanging; jobs wait as long as needed.
        `patient`: the website's pool, which tries once more before a 503 (see WEB_ACQUIRE_RETRY_S).
        `by_hand_timeout`: the statement limit of a long command run by hand (see command_timeout)."""
        settings = settings or get_settings()
        dsn, extra = prepare_dsn(settings.database_url)
        # min_size=0 and a 30 s idle lifetime: asyncpg never closes the last "floor" connection of a pool (min_size>=1), so a web server or a job pool with
        # min_size=1 kept one connection open for ever and a serverless database (Neon) could not suspend. Now the pool holds no connection while nothing runs,
        # and nothing connects at start-up (the first query does).
        pool = _Pool(dsn, connection_class=asyncpg.Connection, record_class=asyncpg.Record, init_size=None, min_size=0, max_size=pool_size(), max_queries=50000,
                     loop=None, connect=None, setup=None, init=None, reset=None, max_inactive_connection_lifetime=idle_seconds, command_timeout=command_timeout(by_hand_timeout), timeout=connect_timeout(),
                     server_settings={**SERVER_SETTINGS, **extra.pop("server_settings", {}), "application_name": connection_label()}, **extra)
        pool.acquire_timeout = acquire_timeout
        pool.patient = patient
        await pool
        redis = _redis(settings.redis_url)
        store = cls(pool, redis)
        from urllib.parse import urlsplit
        u = urlsplit(settings.database_url)
        store.db_tag = hashlib.sha1(f"{u.hostname}{u.path}".encode(), usedforsecurity=False).hexdigest()[:8]   # names caches kept in Redis: a new database never reads an old one's
        if migrate:
            await store.migrate()
        return store

    async def close(self):
        await self.pool.close()
        await self.redis.aclose()

    async def migrate(self):
        async with self.pool.acquire() as conn:
            await conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations "
                               "(version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())")
            applied = {r["version"] for r in await conn.fetch("SELECT version FROM schema_migrations")}
            for path in sorted(MIGRATIONS.glob("*.sql")):
                if path.stem not in applied:
                    async with conn.transaction():
                        await conn.execute(path.read_text())
                        await conn.execute("INSERT INTO schema_migrations(version) VALUES($1)", path.stem)
                        applied.add(path.stem)
            self.timescale = await self._enable_timescale(conn)
        # One-time data changes that need Python, after every SQL file, recorded in schema_migrations by their own version (they never raise)
        if not await self._seeds_due():
            return
        from . import iq_retire
        await iq_retire.run_once(self.pool, applied)   # task #283 PR D: members' saved items on the retired FinLit IQ, converted to FinLit Prism
        from .world import register as world_register
        await world_register.sync(self.pool)   # Global Desk Part 0: world_sources kept in step with world/register_data.py (never raises)
        from .world import entities as world_entities
        await world_entities.sync_seed(self.pool)   # Global Desk Part 2: drivers, event types and the curated entities (never raises)
        from .world import channels as world_channels
        await world_channels.sync_seed(self.pool)   # Global Desk Part 9: channels, driver cards and the seeded rules; an editor's rule stands (never raises)
        from .world import exposure as world_exposure
        await world_exposure.sync_seed(self.pool)   # Global Desk Part 13a: the Stress Lab's industry table as labelled industry defaults (never raises)
        from .mfflags import config as mf_flag_config
        await mf_flag_config.sync_seed(self.pool)   # task #655: the red-flag thresholds the table does not have yet; a value the team changed stands (never raises)
        from .learn import loader as learn_loader
        await learn_loader.sync(self.pool)   # FinLit Learn docs (task #640): the doc list, Phase 1 sections, checks, What changed and AI chunks (never raises)
        await self._seeds_done()

    # Every job process starts with Store.connect(migrate=True). The syncs above import the Global Desk's wording checks, which import FinLit
    # AI's tools and the Discover keyword directory (about 900 regular expressions compiled at import) and the model SDK: measured on 11 Dec
    # 2026, 3.5 s of CPU on a fast desktop core for every job start, of which 3.3 s are those imports, while the syncs themselves find nothing
    # to change once a release has run them. With up to about 200 job starts an hour in market hours (quotes every minute, the lab and Global
    # Desk lanes every 3 to 15 minutes) that was a large share of the 2-CPU server, the load behind the 11 Dec timeouts. Now they run once per
    # release and hour (a Redis key per APP_VERSION, SEED_SYNC_TTL_S): the first process of a new release runs them, the others skip them, and
    # they run again within the hour if one failed. Without a known version (tests, a hand run) or without Redis they run every time, as before.
    SEED_SYNC_TTL_S = 3600

    def _seed_key(self) -> Optional[str]:
        v = code_version()
        return None if v in ("", "unknown") else f"store:seeds-synced:{v}"

    async def _seeds_due(self) -> bool:
        key = self._seed_key()
        if key is None:
            return True
        try:
            return not await self.redis.exists(key)
        except Exception:
            return True

    async def _seeds_done(self) -> None:
        key = self._seed_key()
        if key is None:
            return
        try:
            await self.redis.set(key, datetime.now(timezone.utc).isoformat(timespec="seconds"), ex=self.SEED_SYNC_TTL_S)
        except Exception:   # nosec B110 - without Redis the syncs simply run again at the next start
            pass

    async def _enable_timescale(self, conn) -> bool:
        available = await conn.fetchval("SELECT count(*) FROM pg_available_extensions WHERE name = 'timescaledb'")
        if not available:
            log.info("timescaledb not installed; price_daily stays a plain table")
            return False
        await conn.execute("CREATE EXTENSION IF NOT EXISTS timescaledb")
        await conn.execute("SELECT create_hypertable('price_daily', 'day', if_not_exists => TRUE, migrate_data => TRUE)")
        await self._compress_prices(conn)
        await self._candles_5m_hypertable(conn)
        return True

    async def _candles_5m_hypertable(self, conn) -> None:
        """The Trading Lab's 5-minute candles (migration 156, lab/candles5m.py) as a hypertable: 7-day chunks, compressed after 7 days (one segment per
        share, newest bar first), chunks older than 100 days dropped by TimescaleDB's retention job. Idempotent. A failure is logged and the table stays
        a plain one: the fill job then deletes rows older than 100 days itself (it checks which it is on every run)."""
        try:
            await conn.execute("SELECT create_hypertable('candles_5m', 'at', chunk_time_interval => INTERVAL '7 days', if_not_exists => TRUE, migrate_data => TRUE)")
            on = await conn.fetchval("SELECT compression_enabled FROM timescaledb_information.hypertables WHERE hypertable_name = 'candles_5m'")
            if not on:
                await conn.execute("ALTER TABLE candles_5m SET (timescaledb.compress, timescaledb.compress_segmentby = 'security_id', "
                                   "timescaledb.compress_orderby = 'at DESC')")
            await conn.execute("SELECT add_compression_policy('candles_5m', INTERVAL '7 days', if_not_exists => TRUE)")
            await conn.execute("SELECT add_retention_policy('candles_5m', INTERVAL '100 days', if_not_exists => TRUE)")
        except Exception:
            log.exception("candles_5m: the hypertable could not be set up; it stays a plain table and lab-candles prunes it")

    @staticmethod
    async def _plan_per_call(conn) -> None:
        """For the rest of this transaction every statement is planned with its own values (6 Dec 2026). asyncpg runs each SQL text as a prepared
        statement, and after five runs Postgres may switch it to a generic plan, where `symbol = $1` is no longer a known value: TimescaleDB then cannot
        narrow a DELETE on compressed price_daily days to that company's segments and unpacks the whole table. Past 100,000 rows it refuses
        (tuple decompression limit). The prune's sixth batch of companies failed this way every night (445,389 rows unpacked). With a plan per call,
        only the companies named are unpacked. SET LOCAL: it ends with the transaction, nothing else on the connection changes."""
        await conn.execute("SET LOCAL plan_cache_mode = force_custom_plan")

    async def _compress_prices(self, conn) -> None:
        """Daily prices older than COMPRESS_AFTER days are kept compressed (TimescaleDB columnstore, one segment per company, newest day first): usually
        80 to 90% smaller, and every query reads them as before. TimescaleDB's own background job compresses each chunk once it is old enough. Set once,
        then left alone (idempotent). A failure is logged and the site runs on with uncompressed prices."""
        try:
            on = await conn.fetchval("SELECT compression_enabled FROM timescaledb_information.hypertables WHERE hypertable_name = 'price_daily'")
            if not on:
                await conn.execute("ALTER TABLE price_daily SET (timescaledb.compress, timescaledb.compress_segmentby = 'symbol', "
                                   "timescaledb.compress_orderby = 'day DESC')")
            await conn.execute(f"SELECT add_compression_policy('price_daily', INTERVAL '{COMPRESS_AFTER} days', if_not_exists => TRUE)")  # nosec B608 - a constant
        except Exception:
            log.exception("price_daily: compression could not be switched on; prices stay uncompressed")

    async def _drop_old_price_chunks(self, conn, days: int, timeout: float) -> int:
        """Drops the whole price_daily chunks older than `days` and returns how many rows went (counted first, chunk by chunk). TimescaleDB's own
        compression job can hold a chunk at that moment: a deadlock or lock wait is tried again twice, then left for the next night (logged)."""
        for attempt in range(3):
            try:
                async with conn.transaction():
                    chunks = [r["c"] for r in await conn.fetch("SELECT show_chunks('price_daily', older_than => (current_date - $1::int))::text AS c",
                                                               days, timeout=timeout)]
                    rows = 0
                    for c in chunks:
                        rows += int(await conn.fetchval(f"SELECT count(*) FROM {c}", timeout=timeout))   # nosec B608 - a chunk name from show_chunks
                    if chunks:
                        await conn.fetch("SELECT drop_chunks('price_daily', older_than => (current_date - $1::int))", days, timeout=timeout)
                    return rows
            except (asyncpg.exceptions.DeadlockDetectedError, asyncpg.exceptions.LockNotAvailableError):
                if attempt == 2:
                    log.warning("prune: old price chunks were busy (compression job); left for the next night")
                    return 0
                await asyncio.sleep(2 * (attempt + 1))
        return 0

    # ------------------------------------------------------------ writes (worker)

    async def save_snapshot(self, symbol: str, statement: str, sections: Dict[str, dict],
                            score_row: Optional[dict] = None, daily: Optional[dict] = None) -> Dict[str, str]:
        symbol = symbol.upper()
        generated = datetime.fromisoformat(sections["summary"]["meta"]["generatedAt"])
        encoded = {name: dumps(body) for name, body in sections.items()}
        etags = {name: etag_for(body) for name, body in encoded.items()}

        async with self.pool.acquire() as conn, conn.transaction():
            await conn.executemany(
                """INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at)
                   VALUES($1, $2, $3, $4, $5, $6)
                   ON CONFLICT (symbol, statement, section)
                   DO UPDATE SET body = EXCLUDED.body, etag = EXCLUDED.etag, generated_at = EXCLUDED.generated_at""",
                [(symbol, statement, name, body.decode(), etags[name], generated) for name, body in encoded.items()],
            )
            if score_row:
                await self._upsert_score(conn, {**score_row, "statement": statement})
                prof = (sections.get("summary") or {}).get("profile") or {}
                await self._classify(conn, [(symbol, prof.get("subIndustry"), prof.get("industry"), prof.get("sector"), prof.get("macroSector"))])
            if daily and daily.get("t"):
                await self._upsert_prices(conn, symbol, daily)
            if sections.get("events"):
                from .feed import save_announcements
                await save_announcements(conn, symbol, sections["summary"]["profile"].get("name") or symbol, sections["events"].get("announcements") or [])

        await self._cache(symbol, statement, encoded, etags)
        await self._cache_inputs(symbol, statement, sections)
        return etags

    async def save_sections(self, symbol: str, statement: str, sections: Dict[str, Optional[dict]]) -> Dict[str, str]:
        """Some sections of a stored report only (task #394: the nightly chart job rewrites the price-* sections from daily_candles). Each section is
        upserted as save_snapshot upserts it; in Redis only a company already cached is refreshed (see below); nothing else of the report is
        touched: no score row, no prices table, no figure inputs. A section given as None is removed (row and cached copy)."""
        symbol = symbol.upper()
        drop = [name for name, body in sections.items() if body is None]
        encoded = {name: dumps(body) for name, body in sections.items() if body is not None}
        etags = {name: etag_for(body) for name, body in encoded.items()}
        if not encoded and not drop:
            return etags
        # The row keeps the report's own time (meta.generatedAt, as save_snapshot stores it): the canary reads max(generated_at) as "when the
        # report's prices were stored", and the stored-sections audit dates a report by it; a price-only rewrite changes neither meaning.
        def made(body: dict) -> datetime:
            try:
                return datetime.fromisoformat(str(body["meta"]["generatedAt"]).replace("Z", "+00:00"))
            except Exception:
                return datetime.now(timezone.utc)
        times = {name: made(body) for name, body in sections.items() if body is not None}
        async with self.pool.acquire() as conn, conn.transaction():
            if encoded:
                await conn.executemany(
                    """INSERT INTO snapshots(symbol, statement, section, body, etag, generated_at)
                       VALUES($1, $2, $3, $4, $5, $6)
                       ON CONFLICT (symbol, statement, section)
                       DO UPDATE SET body = EXCLUDED.body, etag = EXCLUDED.etag, generated_at = EXCLUDED.generated_at""",
                    [(symbol, statement, name, body.decode(), etags[name], times[name]) for name, body in encoded.items()],
                )
            if drop:
                await conn.execute("DELETE FROM snapshots WHERE symbol = $1 AND statement = $2 AND section = ANY($3::text[])", symbol, statement, drop)
        # Redis: only a company that is already cached there is refreshed (the free Redis is small: a stock nobody opens leaves it, STOCK_TTL), so
        # a nightly rewrite of every report never loads thousands of companies into it. One atomic script: the fields are set (or removed) only if
        # the company's hash exists, and its TTL is left exactly as it is. An uncached company is read from Postgres when it is next opened.
        fields: List[Any] = []
        for name, body in encoded.items():
            if name != "price":   # the full history is never cached (as _cache)
                fields += [name, body, f"{name}:etag", etags[name]]
        try:
            await self.redis.eval(REFRESH_IF_CACHED_LUA, 1, stock_key(symbol, statement), str(len(fields)), *fields,
                                  *[k for name in drop for k in (name, f"{name}:etag")])
        except Exception:
            log.warning("cached copy of %s %s not refreshed: it is replaced from Postgres when it expires (STOCK_TTL)", symbol, statement)
        return etags

    # ------------------------------------------------------------ NSE classification (task #192, finlit/taxonomy.py)

    # 23 Dec 2026 (for #899; A3-auto: TITAGARH, JWL, ORIRAIL "Railway Wagons" on 18 Dec, null after; taxonomy.VERSION 2 of 22 Dec placed every
    # company again from stored data, and a company whose report had gone was placed from its screener row, one level up): a placement that is
    # SHALLOWER than the stored one and agrees with it on every level it names never replaces it. The stored levels stay, with their source, note
    # and date, until a source names a different basic industry or a different level above it. Fixed SQL (code constants only).
    _DEPTH_NEW = ("((EXCLUDED.macro_sector IS NOT NULL)::int + (EXCLUDED.sector IS NOT NULL)::int + (EXCLUDED.industry IS NOT NULL)::int "
                  "+ (EXCLUDED.basic_industry IS NOT NULL)::int)")
    _DEPTH_OLD = ("((company_classification.macro_sector IS NOT NULL)::int + (company_classification.sector IS NOT NULL)::int "
                  "+ (company_classification.industry IS NOT NULL)::int + (company_classification.basic_industry IS NOT NULL)::int)")
    KEEP_KNOWN = (f"({_DEPTH_NEW} < {_DEPTH_OLD} "
                  "AND (EXCLUDED.macro_sector IS NULL OR EXCLUDED.macro_sector = company_classification.macro_sector) "
                  "AND (EXCLUDED.sector IS NULL OR EXCLUDED.sector = company_classification.sector) "
                  "AND (EXCLUDED.industry IS NULL OR EXCLUDED.industry = company_classification.industry) "
                  "AND (EXCLUDED.basic_industry IS NULL OR EXCLUDED.basic_industry = company_classification.basic_industry))")

    async def _classify(self, conn, items: List[tuple], only_new: bool = False) -> int:
        """Place each (symbol, basic, industry, sector, macro) in NSE's four levels and store it with the company's ISIN. Only full report builds
        and classify_all() call this; a quote patch never does. With only_new, a company already placed keeps its place (a score-only save knows
        less than a full report did)."""
        from . import taxonomy
        if not items:
            return 0
        syms = [i[0].upper() for i in items]
        isins = {r["symbol"]: r["isin"] for r in await conn.fetch(COMPANY_ISIN_SQL, syms)}
        rows = []
        for sym, basic, industry, sector, macro in items:
            c = taxonomy.classify(sym, basic, industry, sector, macro)
            rows.append((sym.upper(), isins.get(sym.upper()), c["macro_sector"], c["sector"], c["industry"], c["basic_industry"], c["source"], c["note"],
                         taxonomy.VERSION))
        await conn.executemany(
            """INSERT INTO company_classification(symbol, isin, macro_sector, sector, industry, basic_industry, source, note, rule_version, updated_at)
               VALUES($1, $2, $3, $4, $5, $6, $7, $8, $9, now())
               ON CONFLICT (symbol) DO NOTHING""" if only_new else
            """INSERT INTO company_classification(symbol, isin, macro_sector, sector, industry, basic_industry, source, note, rule_version, updated_at)
               VALUES($1, $2, $3, $4, $5, $6, $7, $8, $9, now())
               ON CONFLICT (symbol) DO UPDATE SET isin = COALESCE(EXCLUDED.isin, company_classification.isin),
                 macro_sector = CASE WHEN {keep} THEN company_classification.macro_sector ELSE EXCLUDED.macro_sector END,
                 sector = CASE WHEN {keep} THEN company_classification.sector ELSE EXCLUDED.sector END,
                 industry = CASE WHEN {keep} THEN company_classification.industry ELSE EXCLUDED.industry END,
                 basic_industry = CASE WHEN {keep} THEN company_classification.basic_industry ELSE EXCLUDED.basic_industry END,
                 source = CASE WHEN {keep} THEN company_classification.source ELSE EXCLUDED.source END,
                 note = CASE WHEN {keep} THEN company_classification.note ELSE EXCLUDED.note END,
                 rule_version = EXCLUDED.rule_version,
                 updated_at = CASE WHEN {keep} THEN company_classification.updated_at ELSE now() END""".format(keep=self.KEEP_KNOWN),  # nosec B608 - code constants only
            rows)
        return len(rows)

    async def classify_all(self, force: bool = False) -> Dict[str, int]:
        """Every listed company not yet placed by the current rules (or all, with force): its FinEdge fields from its stored report, else from its
        screener row, else from the companies list. Reads stored data only (no provider call); about 6,000 companies take a few seconds."""
        from . import taxonomy
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT c.symbol,
                          p.prof ->> 'subIndustry' AS basic,
                          COALESCE(p.prof ->> 'industry', sc.industry, c.industry) AS industry,
                          COALESCE(p.prof ->> 'sector', sc.sector, c.sector) AS sector,
                          COALESCE(p.prof ->> 'macroSector', sc.macro_sector) AS macro
                   FROM companies c
                   LEFT JOIN LATERAL (SELECT body::jsonb -> 'profile' AS prof FROM snapshots n
                                      WHERE n.symbol = c.symbol AND n.section = 'summary' ORDER BY n.generated_at DESC LIMIT 1) p ON true
                   LEFT JOIN LATERAL (SELECT industry, sector, macro_sector FROM scores s WHERE s.symbol = c.symbol
                                      ORDER BY (s.statement = 'consolidated') DESC LIMIT 1) sc ON true
                   LEFT JOIN company_classification k ON k.symbol = c.symbol
                   WHERE $1 OR k.symbol IS NULL OR k.rule_version < $2""", force, taxonomy.VERSION)
            # 23 Dec 2026 (for #899; A3-auto: TITAGARH, JWL, ORIRAIL lost "Railway Wagons"): a company with no stored report has no sub-industry
            # in its screener row; the FinEdge capture keeps every company's profile answer (5,862 of 5,887 on 23 Dec), so its fields are read there
            captured = await self._captured_profiles(conn, [r["symbol"] for r in rows if not r["basic"]])
            items = []
            for r in rows:
                cap = captured.get(r["symbol"]) or {}
                items.append((r["symbol"], r["basic"] or cap.get("subIndustry"), r["industry"] or cap.get("industry"), r["sector"] or cap.get("sector"),
                              r["macro"] or cap.get("macroSector")))
            done = 0
            for i in range(0, len(items), 500):
                async with conn.transaction():
                    done += await self._classify(conn, items[i:i + 500])
            by = await conn.fetch("SELECT COALESCE(source, 'not_classified') AS k, count(*) AS n FROM company_classification GROUP BY 1")
        return {"placed": done, **{r["k"]: r["n"] for r in by}}

    async def _captured_profiles(self, conn, symbols: List[str]) -> Dict[str, dict]:
        """23 Dec 2026 (for #899): the newest answered company profile the FinEdge capture holds for each of `symbols` (finedge_raw), read as the
        report reads it (normalize.market.profile): symbol -> its fields. Never raises: an unreadable answer is skipped."""
        if not symbols:
            return {}
        import gzip
        from .normalize import market
        out: Dict[str, dict] = {}
        try:
            rows = await conn.fetch("SELECT DISTINCT ON (symbol) symbol, body_gz FROM finedge_raw WHERE endpoint = 'company-profile' AND http_status = 200 "
                                    "AND symbol = ANY($1::text[]) ORDER BY symbol, fetched_at DESC", [s.upper() for s in symbols])
        except Exception:
            log.exception("classification: the captured company profiles could not be read; placed from stored data alone")
            return out
        for r in rows:
            try:
                body = json.loads(gzip.decompress(bytes(r["body_gz"])))
                if isinstance(body, list):
                    body = body[0] if body and isinstance(body[0], dict) else {}
                out[r["symbol"]] = market.profile(body)
            except Exception:   # nosec B112 - one unreadable answer never stops the placement of the others
                continue
        return out

    async def classification(self, symbol: str) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT symbol, isin, macro_sector, sector, industry, basic_industry, source, note, updated_at "
                                    "FROM company_classification WHERE symbol = $1", symbol.upper())
        return dict(r) if r else None

    async def classifications(self, symbols: List[str]) -> Dict[str, dict]:
        """NSE's four levels of many companies at once (a watchlist, a portfolio): symbol -> row; a company not placed yet is left out."""
        syms = sorted({s.upper() for s in symbols if isinstance(s, str) and s})
        if not syms:
            return {}
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, isin, macro_sector, sector, industry, basic_industry, source, note "
                                    "FROM company_classification WHERE symbol = ANY($1::text[])", syms)
        return {r["symbol"]: dict(r) for r in rows}

    async def classification_counts(self) -> Dict[str, Dict[str, int]]:
        """Listed companies per name at each level, and how many are not classified at each level."""
        out: Dict[str, Dict[str, int]] = {}
        async with self.pool.acquire() as conn:
            for level in ("macro_sector", "sector", "industry", "basic_industry"):
                out[level] = {(r["k"] if r["k"] is not None else ""): r["n"] for r in await conn.fetch(
                    f"SELECT {level} AS k, count(*) AS n FROM company_classification GROUP BY 1")}  # nosec B608 - level is one of four fixed names
        return out

    async def _cache_inputs(self, symbol: str, statement: str, sections: Dict[str, dict]) -> None:
        """A full load rewrites the figures' inputs: keep the new ones for the quote job (a quote patch carries only the summary and leaves them alone)."""
        if not any(k in sections for k in INPUT_SECTIONS):
            return
        try:
            if all(k in sections for k in INPUT_SECTIONS):
                packed = zlib.compress(jsonx.dumps({k: cut_input(k, sections[k]) for k in INPUT_SECTIONS}), 6)
                await self.redis.set(inputs_key(symbol, statement), packed, ex=INPUT_TTL)
                await self.redis.delete(QUOTE_SYMBOLS_KEY)   # a company that was not being quoted may be now
            else:
                await self.redis.delete(inputs_key(symbol, statement))
        except Exception:
            pass

    async def quote_symbols(self) -> List[Tuple[str, str]]:
        """snapshot_symbols() for the quote job, remembered for 30 minutes (a new report waits at most that long for its first live quote)."""
        try:
            raw = await self.redis.get(QUOTE_SYMBOLS_KEY)
            if raw:
                return [(s, st) for s, st in jsonx.loads(raw)]
        except Exception:
            pass
        items = await self.snapshot_symbols()
        try:
            await self.redis.set(QUOTE_SYMBOLS_KEY, jsonx.dumps(items), ex=QUOTE_SYMBOLS_TTL)
        except Exception:
            pass
        return items

    async def metric_inputs(self, pairs: List[Tuple[str, str]]) -> Dict[Tuple[str, str], Dict[str, dict]]:
        """{(symbol, statement): the stored sections the screener figures are worked out from (INPUT_SECTIONS, price cut down)}. From Redis;
        what it does not hold is read from Postgres once and kept."""
        out: Dict[Tuple[str, str], Dict[str, dict]] = {}
        try:
            async with self.redis.pipeline(transaction=False) as pipe:   # GETEX: reading them keeps them (a weekend does not empty the cache)
                for s, st in pairs:
                    pipe.getex(inputs_key(s, st), ex=INPUT_TTL)
                hits = await pipe.execute()
        except Exception:
            hits = [None] * len(pairs)
        miss = []
        for p, h in zip(pairs, hits):
            try:
                out[p] = jsonx.loads(zlib.decompress(h)) if h else None  # type: ignore[assignment]
            except Exception:
                out[p] = None  # type: ignore[assignment]
            if out[p] is None:
                del out[p]
                miss.append(p)
        if miss:
            grouped: Dict[Tuple[str, str], Dict[str, dict]] = {}
            async with self.pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT symbol, statement, section, " + INPUT_CUT_SQL + " AS body FROM (SELECT symbol, statement, section, body, "  # nosec B608 - fixed text
                    "CASE WHEN section IN ('ratios', 'stats', 'events', 'price') THEN body::jsonb END AS j FROM snapshots "
                    "WHERE (symbol, statement) IN (SELECT * FROM unnest($1::text[], $2::text[])) AND section = ANY($3::text[])) x",
                    [s for s, _ in miss], [st for _, st in miss], list(INPUT_SECTIONS))
            for r in rows:
                grouped.setdefault((r["symbol"], r["statement"]), {})[r["section"]] = jsonx.loads(r["body"])
            for p, sec in grouped.items():
                out[p] = sec
                try:
                    await self.redis.set(inputs_key(*p), zlib.compress(jsonx.dumps(sec), 6), ex=INPUT_TTL)
                except Exception:
                    pass
        return out

    async def _cache(self, symbol: str, statement: str, encoded: Dict[str, bytes], etags: Dict[str, str]):
        mapping: Dict[str, bytes] = {}
        for name, body in encoded.items():
            if name == "price":   # full history: only the worker reads it, from Postgres; the site serves the price-* ranges
                continue
            mapping[name] = body
            mapping[f"{name}:etag"] = etags[name].encode()
        key = stock_key(symbol, statement)
        if not mapping:
            return
        async with self.redis.pipeline(transaction=True) as pipe:
            pipe.hset(key, mapping=mapping)
            pipe.expire(key, STOCK_TTL)   # the free Redis is small: a stock nobody opens leaves it, and is re-read from Postgres when asked
            await pipe.execute()

    async def _upsert_score(self, conn, row: dict):
        vals = [row.get(c) for c in SCORE_COLUMNS]
        vals[-1] = jsonx.dumps(vals[-1]).decode() if vals[-1] else None
        await conn.execute(SCORE_UPSERT, *vals)
        if row.get("overall") is not None:
            await conn.execute(
                "INSERT INTO score_history (symbol, statement, model, day, overall, pillar_quality, pillar_growth, pillar_profitability, "
                "pillar_balance, pillar_technical) VALUES ($1, $2, $3, CURRENT_DATE, $4, $5, $6, $7, $8, $9) "
                "ON CONFLICT (symbol, statement, model, day) DO UPDATE SET overall = EXCLUDED.overall, pillar_quality = EXCLUDED.pillar_quality, "
                "pillar_growth = EXCLUDED.pillar_growth, pillar_profitability = EXCLUDED.pillar_profitability, "
                "pillar_balance = EXCLUDED.pillar_balance, pillar_technical = EXCLUDED.pillar_technical",
                row["symbol"], row["statement"], row.get("model") or "v1", row["overall"], row.get("pillar_quality"), row.get("pillar_growth"),
                row.get("pillar_profitability"), row.get("pillar_balance"), row.get("pillar_technical"))

    async def update_live_scores(self, rows: List[dict]) -> int:
        """The price-driven part of the FinLit IQ worked out again from a live quote (scorelive.py): overall, band and the Technical pillar of the row the
        screener reads, and today's point of the score history. `updated_at` stays the last full build; `live_at` says when this happened."""
        if not rows:
            return 0
        async with self.pool.acquire() as conn, conn.transaction():
            args = [(r["symbol"], r["statement"], r["overall"], r["band"], r["pillar_technical"]) for r in rows]
            await conn.executemany("UPDATE scores SET overall = $3, band = $4, pillar_technical = $5, live_at = now(), changed_at = now() "
                                   "WHERE symbol = $1 AND statement = $2 AND model = 'v1'", args)
            await conn.executemany("UPDATE score_history SET overall = $3, pillar_technical = $4 WHERE symbol = $1 AND statement = $2 AND model = 'v1' AND day = CURRENT_DATE", [(a[0], a[1], a[2], a[4]) for a in args])
        return len(rows)

    async def save_score_only(self, symbol: str, statement: str, score_row: dict) -> None:
        """Keep a company's score and screener figures without its report: about 5 KB instead of about 100 KB (report sections and a year and a half of
        daily prices). The screener and alerts read the score row; the report itself is built when somebody opens the company."""
        async with self.pool.acquire() as conn, conn.transaction():
            await self._upsert_score(conn, {**score_row, "statement": statement})
            await self._classify(conn, [(symbol, None, score_row.get("industry"), score_row.get("sector"), score_row.get("macro_sector"))], only_new=True)

    async def slim_pending(self, days: int = 7, limit: int = 1500, retry_days: int = 7) -> List[str]:
        """Companies that have no score yet, or one older than `days`, biggest first (never-scored before stale ones). A company whose last
        attempt failed or was rejected is left alone for `retry_days`, so the nightly budget is not spent on the same ones every night.
        Companies that already hold a stored report are refreshed by the nightly report job, not here."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT c.symbol FROM companies c
                   LEFT JOIN listing_quotes l ON l.symbol = c.symbol
                   LEFT JOIN LATERAL (SELECT max(updated_at) AS at FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') sc ON true
                   WHERE (sc.at IS NULL OR sc.at < now() - make_interval(days => $1))
                     AND NOT EXISTS (SELECT 1 FROM snapshots n WHERE n.symbol = c.symbol AND n.section = 'summary')
                     AND NOT EXISTS (SELECT 1 FROM ingest_runs r WHERE r.symbol = c.symbol AND r.status IN ('failed', 'rejected')
                                     AND r.started_at > now() - make_interval(days => $3))
                   ORDER BY (sc.at IS NOT NULL), l.market_cap DESC NULLS LAST, (c.symbol ~ '^[0-9]+$'), c.symbol
                   LIMIT $2""", days, limit, retry_days)
        return [r["symbol"] for r in rows]

    async def light_rows(self) -> List[dict]:
        """Every listed company that has no score yet: its name and sector from the symbol list and its price figures from the nightly listing
        refresh (the same rows the full screener lists), so a screener counts every company we hold, scored or not."""
        keys = [k.strip().split(" AS ")[-1] for k in LIST_COLUMNS.split(",") if k.strip() not in ("statement", "model", "updated_at")] + list(EXTRA_KEYS)
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT c.symbol, c.name, c.sector, l.price, l.change_pct, NULLIF(l.market_cap, 0) AS market_cap FROM companies c LEFT JOIN listing_quotes l ON l.symbol = c.symbol "
                "WHERE NOT EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1')")
        return [{**{k: None for k in keys}, **dict(r)} for r in rows]    # every column present (None where unknown), like a scored row

    async def score_history(self, symbol: str, statement: str = "consolidated", model: str = "v1", limit: int = 400) -> List[dict]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT day, overall, pillar_quality, pillar_growth, pillar_profitability, pillar_balance, pillar_technical FROM score_history "
                "WHERE symbol = $1 AND statement = $2 AND model = $3 ORDER BY day DESC LIMIT $4", symbol.upper(), statement, model, limit)
        return [{**dict(r), "day": r["day"].isoformat()} for r in reversed(rows)]

    async def save_coverage(self, symbol: str, statement: str, cov: dict) -> None:
        async with self.pool.acquire() as conn:
            await conn.execute(
                "INSERT INTO data_coverage (symbol, statement, state, mismatches, detail) VALUES ($1, $2, $3, $4::jsonb, $5::jsonb) "
                "ON CONFLICT (symbol, statement) DO UPDATE SET checked_at = now(), state = EXCLUDED.state, mismatches = EXCLUDED.mismatches, detail = EXCLUDED.detail",
                symbol.upper(), statement, cov["state"], json.dumps(cov["mismatches"]), json.dumps({"reasons": cov["reasons"], "provider": cov["provider"], "report": cov["report"]}))

    async def coverage_health(self) -> dict:
        async with self.pool.acquire() as conn:
            by = {r["state"]: r["n"] for r in await conn.fetch("SELECT state, count(*) AS n FROM data_coverage GROUP BY state")}
            bad = await conn.fetch("SELECT symbol, mismatches, checked_at FROM data_coverage WHERE mismatches <> '[]'::jsonb ORDER BY checked_at DESC LIMIT 25")
            empty = await conn.fetch("SELECT d.symbol, c.name FROM data_coverage d LEFT JOIN companies c ON c.symbol = d.symbol WHERE d.state = 'empty' ORDER BY d.checked_at DESC LIMIT 25")
        return {"byState": by, "mismatches": [{"symbol": r["symbol"], "lines": json.loads(r["mismatches"]) if isinstance(r["mismatches"], str) else r["mismatches"], "at": r["checked_at"].isoformat()} for r in bad],
                "providerEmpty": [{"symbol": r["symbol"], "name": r["name"]} for r in empty]}

    async def health(self) -> dict:
        """Counts for the admin data-health panel: how much of the universe is loaded and what recently failed."""
        async with self.pool.acquire() as conn:
            universe = await conn.fetchval("SELECT count(*) FROM companies")
            loaded = await conn.fetchval("SELECT count(DISTINCT symbol) FROM snapshots WHERE section = 'summary'")
            scored = await conn.fetchval("SELECT count(*) FROM scores WHERE overall IS NOT NULL")
            queued = await conn.fetchval("SELECT count(*) FROM ingest_queue")
            last = await conn.fetchval("SELECT max(generated_at) FROM snapshots WHERE section = 'summary'")
            runs = await conn.fetch("SELECT status, count(*) AS n FROM ingest_runs WHERE started_at > now() - interval '24 hours' GROUP BY status")
            cal_res = await conn.fetchval("SELECT max(created_at) FROM feed_items WHERE source = 'FinEdge results calendar'")
            cal_res_to = await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE source = 'FinEdge results calendar'")
            cal_ipo = await conn.fetchval("SELECT max(updated_at) FROM ipos WHERE ext_key IS NOT NULL")
            failed = await conn.fetch("SELECT symbol, status, started_at AS at, errors FROM ingest_runs WHERE status IN ('failed', 'rejected') ORDER BY id DESC LIMIT 15")
        return {"universe": universe, "loaded": loaded, "scored": scored, "queued": queued, "lastLoad": last.isoformat() if last else None,
                "calendars": {"resultsAt": cal_res.isoformat() if cal_res else None, "resultsThrough": cal_res_to.isoformat() if cal_res_to else None, "ipoAt": cal_ipo.isoformat() if cal_ipo else None},
                "runs24h": {r["status"]: r["n"] for r in runs},
                "recentProblems": [{"symbol": r["symbol"], "status": r["status"], "at": r["at"].isoformat(), "detail": str(r["errors"])[:200]} for r in failed],
                "coverage": await self.coverage_health(),
                "prismGap": await self.prism_gap(),
                "secondarySource": await _upstox_health(self.redis)}

    async def prism_gap(self) -> Optional[dict]:
        """Task #283 PR C (admin only, the data-health panel): FinLit Prism is FinLit's only company score. `retiredNoPrism`: listed companies that have
        the retired overall score (its job still writes it, hidden) but no FinLit Prism score (no rating, or "not rated"), so after the switch they read
        "FinLit Prism: not scored yet". `prismScored`: listed companies with a Prism score. None when a table is missing."""
        try:
            async with self.pool.acquire() as conn:
                r = await conn.fetchrow(PRISM_GAP_SQL)
        except Exception:
            return None
        return {"listed": r["listed"], "retiredScored": r["retired"], "prismScored": r["prism"], "retiredNoPrism": r["gap"]}

    async def _upsert_prices(self, conn, symbol: str, daily: dict) -> int:
        """Writes the prices (below) in a savepoint of the report's save. TimescaleDB's compression job can hold a chunk at that moment (a deadlock
        or a lock wait): the write is tried again twice, and then left out, logged, so the report itself is always saved; the next save writes
        the prices (they are compared row by row, so nothing is lost)."""
        for attempt in range(3):
            try:
                async with conn.transaction():
                    return await self._write_prices(conn, symbol, daily)
            except (asyncpg.exceptions.DeadlockDetectedError, asyncpg.exceptions.LockNotAvailableError):
                if attempt == 2:
                    log.warning("price_daily: %s's prices were busy (compression job); left for the next save", symbol)
                    return 0
                await asyncio.sleep(0.2 * (attempt + 1))
        return 0

    async def _write_prices(self, conn, symbol: str, daily: dict) -> int:
        """The company's daily prices into price_daily, which keeps the last PRICE_DAYS days (the nightly prune drops older ones). Only the days inside
        that window are written, and only the rows that are new or changed: a report save used to write all six years again, every time, rows the prune
        then deleted that same night, and every day already stored was rewritten unchanged. With the older days compressed (TimescaleDB), rewriting
        them would unpack and repack them on each save. A split or bonus changes past prices: those rows differ, so they are still written."""
        since = date.today() - timedelta(days=PRICE_DAYS)
        rows = [(symbol, d, daily["o"][i], daily["h"][i], daily["l"][i], daily["c"][i], daily["v"][i])
                for i, t in enumerate(daily["t"]) if (d := date.fromisoformat(t)) >= since]
        if not rows:
            return 0
        await self._plan_per_call(conn)   # the look-up and delete below name one company: only its compressed days are touched, on every save
        await conn.execute("CREATE TEMP TABLE IF NOT EXISTS _prices (LIKE price_daily) ON COMMIT DROP")
        await conn.copy_records_to_table("_prices", records=rows)
        written = await conn.execute(
            """INSERT INTO price_daily SELECT p.* FROM _prices p
               LEFT JOIN price_daily d ON d.symbol = p.symbol AND d.day = p.day
               WHERE d.day IS NULL OR (d.open, d.high, d.low, d.close, d.volume) IS DISTINCT FROM (p.open, p.high, p.low, p.close, p.volume)
               ON CONFLICT (symbol, day) DO UPDATE SET open = EXCLUDED.open, high = EXCLUDED.high,
               low = EXCLUDED.low, close = EXCLUDED.close, volume = EXCLUDED.volume""")
        # Dates the provider no longer reports (bad ticks we dropped) must not linger: looked up first, deleted only when there are some (a delete on
        # compressed days unpacks them even when it finds nothing).
        gone = await conn.fetch("SELECT day FROM price_daily WHERE symbol = $1 AND day >= $2 AND NOT (day = ANY($3::date[]))",
                                symbol, rows[0][1], [r[1] for r in rows])
        if gone:
            await conn.execute("DELETE FROM price_daily WHERE symbol = $1 AND day = ANY($2::date[])", symbol, [r["day"] for r in gone])
        return int(written.split()[-1]) + len(gone)   # rows written (new or changed) and removed; 0 when the save changed nothing

    async def upsert_companies(self, rows: Iterable[dict]) -> int:
        from . import company_names   # task #657: names the provider cut at 35 characters, completed from the depository's list
        records = [(str(r["symbol"]).upper(), r.get("name") or r["symbol"], r.get("nse_code"), r.get("bse_code"),
                    bool(r.get("consolidated_ind", True))) for r in rows if r.get("symbol")]
        async with self.pool.acquire() as conn:
            records, given = await _with_own_codes(conn, records)
            full = await company_names.full_names(conn, [(s, n, nse, bse) for s, n, nse, bse, _c in records])
            await conn.executemany(
                """INSERT INTO companies(symbol, name, nse_code, bse_code, has_consolidated, provider_name) VALUES($1, $2, $3, $4, $5, $6)
                   ON CONFLICT (symbol) DO UPDATE SET name = EXCLUDED.name, nse_code = EXCLUDED.nse_code,
                   bse_code = EXCLUDED.bse_code, has_consolidated = EXCLUDED.has_consolidated, provider_name = EXCLUDED.provider_name, updated_at = now()""",
                company_names.names_for_upsert(records, full))
            # task #936: which shares the provider calls by another share's code (mixed_shares), and what it called them
            await conn.execute("UPDATE companies c SET provider_codes = g.v FROM (SELECT key AS symbol, value AS v FROM jsonb_each($1::jsonb)) g "
                               "WHERE c.symbol = g.symbol AND c.provider_codes IS DISTINCT FROM g.v", json.dumps(given))
            await conn.execute("UPDATE companies SET provider_codes = NULL WHERE provider_codes IS NOT NULL AND symbol = ANY($1::text[]) AND NOT symbol = ANY($2::text[])",
                               [r[0] for r in records], list(given))
        await self.redis.delete(SEARCH_KEY)
        from .dhan import bump_version
        await bump_version(self)   # the symbol-to-Dhan-instrument map is cached by this stamp
        return len(records)

    async def set_company_meta(self, symbol: str, sector: Optional[str], industry: Optional[str], website: Optional[str] = None):
        async with self.pool.acquire() as conn:
            await conn.execute("UPDATE companies SET sector = $2, industry = $3, website = coalesce($4, website), updated_at = now() WHERE symbol = $1",
                               symbol.upper(), sector, industry, (website or "").strip()[:200] or None)

    async def company(self, symbol: str) -> Optional[dict]:
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM companies WHERE symbol = $1", symbol.upper())
        return dict(row) if row else None

    async def timed_out(self, statement: str, symbols: Sequence[str]) -> set:
        """23 Dec 2026 (for #899): of `symbols`, those whose LAST ingest run was cut at ingest-all's per-company cap (errors.error "timed out
        after ..."): the next run gives them worker.INGEST_COMPANY_TIMEOUT_LONG_S."""
        if not symbols:
            return set()
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT s.symbol FROM unnest($2::text[]) AS s(symbol) CROSS JOIN LATERAL (SELECT errors FROM ingest_runs x WHERE x.symbol = s.symbol "
                "AND x.statement = $1 ORDER BY x.started_at DESC LIMIT 1) la WHERE la.errors ->> 'error' LIKE 'timed out after %'",
                statement, [x.upper() for x in symbols])
        return {r["symbol"] for r in rows}

    async def log_run(self, symbol: str, statement: str, status: str, calls: int, duration_ms: int, errors: dict):
        async with self.pool.acquire() as conn:
            await conn.execute(
                # 23 Dec 2026 (for #899): started_at is the run's start (finished_at less its duration), not the moment the row is written
                """INSERT INTO ingest_runs(symbol, statement, status, calls, duration_ms, errors, started_at, finished_at)
                   VALUES($1, $2, $3, $4, $5, $6::jsonb, now() - make_interval(secs => $5::int / 1000.0), now())""",
                symbol.upper(), statement, status, calls, duration_ms, json.dumps(errors))

    # ------------------------------------------------------------ queue

    QUEUE_FLAG = "ingest:queue:pending"
    READER_FLAG = "ingest:reader:waiting"   # somebody is waiting on a report right now: the bulk loader steps aside (expires by itself)

    async def enqueue(self, symbol: str, statement: str):
        """Adds a company to the on-demand queue. Asked again while it waits, it moves to the front (the worker takes the newest request first:
        that is the one a visitor is looking at now).

        #899: inside a crawler's request (botlane.current(), set by crawlers.CrawlerCount) the build goes to the low pre-warm queue instead, the
        reader flag is never raised (the bulk jobs and the FinEdge capture go on), and each build a bot class queued is counted ("<bot>|build")."""
        bot = botlane.current()
        if bot is not None:
            if await self.enqueue_low(symbol, statement):
                try:
                    await botlane.count_build(self.redis, bot)
                except Exception:   # nosec B110 - a counter never changes the lane or the answer
                    pass
            return
        async with self.pool.acquire() as conn:
            try:
                await conn.execute(
                    "INSERT INTO ingest_queue(symbol, statement) VALUES($1, $2) ON CONFLICT (symbol, statement) DO UPDATE SET requested_at = now()",
                    symbol.upper(), statement)
            except asyncpg.InsufficientPrivilegeError:   # an API role without UPDATE (before migration 100): added, not moved
                await conn.execute(
                    "INSERT INTO ingest_queue(symbol, statement) VALUES($1, $2) ON CONFLICT DO NOTHING",
                    symbol.upper(), statement)
        try:  # lets the worker watch Redis instead of polling Postgres, so a serverless database (Neon) can sleep when idle
            await self.redis.set(self.QUEUE_FLAG, 1, ex=3600)
            await self.redis.set(self.READER_FLAG, 1, ex=120)
        except Exception:
            pass

    # THE REFRESH LANE (task #916, 22 Dec 2026). A refresh of a report that is already stored and shown (a day old, behind a declared result, a chart
    # from a screener) used to be queued exactly like a company a visitor is waiting for. Opened thousands of times a day (members, crawlers that run
    # the page's script), those refreshes filled the queue: the cap below answered "busy" to every visitor whose company had no report yet (TALBROAUTO,
    # SUPRAJIT, JAMNAAUTO on 22 Dec), and refreshes queued later went ahead of the visitor's company (the worker takes the newest first).
    # Now a refresh is stored with its time set REFRESH_BACKDATE in the past: the worker's newest-first order serves every waiting visitor before any
    # refresh, the visitors' cap counts only the rows of the last VISITOR_WINDOW, and refreshes are capped on their own (REFRESH_MAX). No new column,
    # so no migration. A visitor who asks for a company already queued as a refresh moves it to the front (enqueue's ON CONFLICT ... requested_at = now()).
    REFRESH_BACKDATE = timedelta(days=30)
    VISITOR_WINDOW = timedelta(days=7)     # a visitor row is never this old (it is built within minutes); a refresh row is always older
    REFRESH_MAX = 1500

    async def enqueue_refresh(self, symbol: str, statement: str) -> bool:
        """Queue a background refresh of a stored report (nobody waits on it). Never moves a visitor's row back, never raises the flag that makes the
        bulk jobs step aside, and skipped when REFRESH_MAX refreshes already wait. Returns whether it was queued.

        #899: inside a crawler's request (botlane.current()) the refresh goes to the low pre-warm queue, as a crawler's first build does
        (Store.enqueue): a crawler never takes a place in the refresh lane members' refreshes use, and each build a bot class queued is counted."""
        bot = botlane.current()
        if bot is not None:
            queued = bool(await self.enqueue_low(symbol, statement))
            if queued:
                try:
                    await botlane.count_build(self.redis, bot)
                except Exception:   # nosec B110 - a counter never changes the lane or the answer
                    pass
            return queued
        async with self.pool.acquire() as conn:
            waiting = await conn.fetchval("SELECT count(*) FROM ingest_queue WHERE requested_at <= now() - $1::interval", self.VISITOR_WINDOW)
            if waiting >= self.REFRESH_MAX:
                return False
            done = await conn.execute(
                "INSERT INTO ingest_queue(symbol, statement, requested_at) VALUES($1, $2, now() - $3::interval) ON CONFLICT DO NOTHING",
                symbol.upper(), statement, self.REFRESH_BACKDATE)
        try:
            await self.redis.set(self.QUEUE_FLAG, 1, ex=3600)
        except Exception:   # nosec B110 - the worker's 2-minute recheck finds it
            pass
        return str(done).endswith(" 1")

    async def visitor_queue_length(self) -> int:
        """Companies a visitor asked for that wait for their first build (or a repair a visitor waits on): what the "busy" cap counts."""
        async with self.pool.acquire() as conn:
            return await conn.fetchval("SELECT count(*) FROM ingest_queue WHERE requested_at > now() - $1::interval", self.VISITOR_WINDOW)

    async def queue_counts(self) -> dict:
        """The report queue as /api/jobs/status shows it: visitors waiting, refreshes waiting, and how long the oldest visitor has waited."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                """SELECT count(*) FILTER (WHERE requested_at > now() - $1::interval) AS visitors,
                          count(*) FILTER (WHERE requested_at <= now() - $1::interval) AS refreshes,
                          extract(epoch FROM now() - min(requested_at) FILTER (WHERE requested_at > now() - $1::interval)) AS oldest
                   FROM ingest_queue""", self.VISITOR_WINDOW)
        oldest = row["oldest"]
        return {"visitors": int(row["visitors"]), "refreshes": int(row["refreshes"]), "oldestVisitorSeconds": None if oldest is None else int(oldest),
                "refreshMax": self.REFRESH_MAX}

    # The pre-warm queue (low priority): peers of a company that was just built. Redis only (the API role cannot change the Postgres queue), capped, and
    # taken by the drain loop only when no visitor is waiting.
    LOW_QUEUE = "ingest:lowq"
    LOW_FLAG = "ingest:lowq:pending"
    LOW_MAX = 300
    VISITOR_WAITING = READER_FLAG

    async def enqueue_low(self, symbol: str, statement: str) -> bool:
        try:
            if await self.redis.zcard(self.LOW_QUEUE) >= self.LOW_MAX:
                return False
            added = await self.redis.zadd(self.LOW_QUEUE, {f"{symbol.upper()}|{statement}": time.time()}, nx=True)
            await self.redis.set(self.LOW_FLAG, 1, ex=3600)
            return bool(added)
        except Exception:
            return False

    async def claim_low(self, limit: int = 1) -> List[Tuple[str, str]]:
        try:
            popped = await self.redis.zpopmin(self.LOW_QUEUE, limit)
        except Exception:
            return []
        out = []
        for member, _score in popped:
            sym, _, st = (member.decode() if isinstance(member, bytes) else member).partition("|")
            out.append((sym, st or "consolidated"))
        return out

    async def unstored(self, symbols: List[str]) -> List[str]:
        """Of these companies (in the given order), those we know but hold no report for yet and have not already queued."""
        syms = [s.upper() for s in symbols if isinstance(s, str)]
        if not syms:
            return []
        async with self.pool.acquire() as conn:
            known = {r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies WHERE symbol = ANY($1::text[])", syms)}
            held = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE section = 'summary' AND symbol = ANY($1::text[])", syms)}
        out = []
        for s_ in syms:
            if s_ in known and s_ not in held and s_ not in out:
                try:
                    if await self.redis.zscore(self.LOW_QUEUE, f"{s_}|consolidated") is not None:
                        continue
                except Exception:   # nosec B110
                    pass
                out.append(s_)
        return out

    async def queue_length(self) -> int:
        async with self.pool.acquire() as conn:
            return await conn.fetchval("SELECT count(*) FROM ingest_queue")

    async def claim(self, limit: int = 10) -> List[Tuple[str, str]]:
        async with self.pool.acquire() as conn, conn.transaction():
            rows = await conn.fetch(
                """DELETE FROM ingest_queue WHERE (symbol, statement) IN (
                       SELECT symbol, statement FROM ingest_queue ORDER BY requested_at DESC
                       LIMIT $1 FOR UPDATE SKIP LOCKED)
                   RETURNING symbol, statement""", limit)
        return [(r["symbol"], r["statement"]) for r in rows]

    async def snapshot_symbols(self, older_than_hours: Optional[int] = None) -> List[Tuple[str, str]]:
        query = "SELECT symbol, statement FROM snapshots WHERE section = 'summary'"
        args: list = []
        if older_than_hours is not None:
            query += " AND generated_at < now() - make_interval(hours => $1)"
            args.append(older_than_hours)
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(query + " ORDER BY symbol", *args)
        return [(r["symbol"], r["statement"]) for r in rows]

    RANKED = ("SELECT c.symbol, row_number() OVER (ORDER BY (ix.symbol IS NULL), m.mc DESC NULLS LAST, (c.symbol ~ '^[0-9]+$'), c.symbol) AS rn FROM companies c "
              "LEFT JOIN (SELECT DISTINCT symbol FROM index_members) ix ON ix.symbol = c.symbol "
              "LEFT JOIN LATERAL (SELECT market_cap AS mc FROM scores WHERE symbol = c.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) m ON true")

    # 27 Dec 2026 (for #899, the coordinator's (a1)): RANKED takes the market cap from `scores` only, and a scores row is written only when a report is
    # built, so a company never built had no size and ranked after every company that has one: outside the top set and prune's kept rank, so
    # never in the nightly set (data-even counted 37 companies above Rs 1,000 crore with no stored report, MAHLIFE Rs 6,187 crore among them), and
    # stored coverage did not count it either. The nightly order (pending_symbols) and stored coverage now rank such a company by its live market
    # value (listing_quotes, the screener's own), unless the nightly share-count check (sharecheck, task #935) holds a finding on it that no
    # announced number of shares explains: a doubted value never lifts a company. prune keeps RANKED as it is, so its kept set does not move.
    @staticmethod
    def ranked_live(doubted: str, live: str) -> str:
        """RANKED with the live market value for a company that has no scores row (rank column rn, and live_size: ranked by it). `doubted` and
        `live` are the SQL parameters ($n) of the doubted symbols (text[]) and of the switch (boolean: false = RANKED's order exactly)."""
        return ("SELECT c.symbol, row_number() OVER (ORDER BY (ix.symbol IS NULL), coalesce(m.mc, lq.mc) DESC NULLS LAST, (c.symbol ~ '^[0-9]+$'), "  # nosec B608 - fixed SQL
                "c.symbol) AS rn, (m.mc IS NULL AND lq.mc IS NOT NULL) AS live_size FROM companies c "
                "LEFT JOIN (SELECT DISTINCT symbol FROM index_members) ix ON ix.symbol = c.symbol "
                "LEFT JOIN LATERAL (SELECT market_cap AS mc FROM scores WHERE symbol = c.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) m ON true "
                "LEFT JOIN LATERAL (SELECT q.market_cap::float8 AS mc FROM listing_quotes q WHERE q.symbol = c.symbol AND q.market_cap > 0 "
                f"AND {live}::boolean AND NOT (c.symbol = ANY({doubted}::text[]))) lq ON true")

    async def doubted_caps(self, conn: Any) -> Tuple[List[str], bool]:
        """(symbols whose live market value the share-count check doubts, whether live values may be used). A finding is doubted unless its level is
        green (an announced number of shares explains the difference); `known` holds every finding, `findings` the 60 largest with their level.
        When the check's last result cannot be read, no live value is used this run (the order is RANKED's, as before), never a guess."""
        try:
            from .datachecks import META_LAST
            raw = await conn.fetchval("SELECT value FROM mf_meta WHERE key = $1", META_LAST)
            res = json.loads(raw) if isinstance(raw, str) else (raw or {})
            check = next((c for c in res.get("checks") or [] if isinstance(c, dict) and c.get("key") == "shares"), None)
            if check is None:
                return [], True          # the check has not run yet: nothing is doubted
            green = {f.get("symbol") for f in check.get("findings") or [] if isinstance(f, dict) and f.get("level") == "green"}
            doubted = {f.get("symbol") for f in check.get("findings") or [] if isinstance(f, dict) and f.get("level") != "green"}
            doubted |= {sym for sym in (check.get("known") or {}) if sym not in green}
            return sorted(x for x in doubted if x), True
        except Exception:
            log.warning("the share-count check's findings could not be read: live market values are not used for the order this run", exc_info=True)
            return [], False

    # 27 Dec 2026 (for #899, the coordinator's (b)): the companies up to prune's kept rank with no stored report waited behind every stale report of
    # the top set (the top set alone is more than a night's budget, so the run rarely reached them). The UNBUILT_PER_RUN largest of them (by the
    # live order above), not attempted within the refresh window, now go right after the cited companies (and the Learn gap's places, which
    # ingest_all puts after those): taken from the stale top-set part of the same run, never from the results jobs; the run's length is unchanged.
    UNBUILT_PER_RUN = int(os.environ.get("UNBUILT_PER_RUN") or 50)

    # A stored report the code says must be rebuilt whatever its age (s = its summary row, r = ranked): saved without a price (half-loaded), built by
    # older code (SNAPSHOT_VERSION), or (task #789) a lender other than a bank built before its operating profit was struck after interest (#1845).
    # pending_symbols selects these and, since 21 Dec 2026, takes them before the merely stale (the lender reports were still waiting days after
    # #1954: the nightly budget went to the top-ranked companies first, every night), once: a rebuild already attempted since the report was built
    # waits its turn in the rotation.
    # task #789: a lender other than a bank whose stored report was built before its operating profit was struck after interest (#1845)
    LENDER_STALE = ("((coalesce((s.body::jsonb -> 'iqInputs' ->> 'lender')::boolean, false) "  # nosec B608 - fixed SQL (code constants only)
                    f"AND coalesce((s.body::jsonb -> 'meta' ->> 'lenderOp')::int, 0) < {LENDER_OP} "
                    "AND NOT EXISTS (SELECT 1 FROM company_classification c WHERE c.symbol = r.symbol AND c.industry = 'Banks')) "
                    # 22 Dec 2026 (for #899, IRFC): a lender by its kind not flagged a lender, built before the lender-by-kind rule: rebuilt once
                    # (a rebuild stamps meta.lenderRule, so it is never asked again whatever the rule decides)
                    f"OR ((s.body::jsonb -> 'profile' ->> 'sector') IN ({LENDER_SECTORS_SQL}) "
                    "AND NOT coalesce((s.body::jsonb -> 'iqInputs' ->> 'lender')::boolean, false) "
                    f"AND coalesce((s.body::jsonb -> 'meta' ->> 'lenderRule')::int, 0) < {LENDER_RULE}))")
    # 23 Dec 2026 (for #899, A3-odd-2: SBI Card and Viji Finance missed #2288's rebuild): a FLAGGED lender (interest earned at least half of
    # revenue) of a lender kind, built before the lender-by-kind rule. LENDER_STALE's branch 2 took only an unflagged one, and branch 1 only a report
    # built before #1845; a rebuild strikes such a company's operating profit after interest (the build marks a lender kind's rows) and stamps
    # lenderRule 2, so it is asked once. Inside the top set and the reports members use it is in REBUILD (first, whatever its age); outside them only
    # from LENDER_ALL_FROM (pending_symbols). The read-time restatement (lender_basis.stale, by_kind) is unchanged: never restated twice.
    LENDER_FLAGGED_KIND = (f"((s.body::jsonb -> 'profile' ->> 'sector') IN ({LENDER_SECTORS_SQL}) "  # nosec B608 - fixed SQL (code constants only)
                           "AND coalesce((s.body::jsonb -> 'iqInputs' ->> 'lender')::boolean, false) "
                           f"AND coalesce((s.body::jsonb -> 'meta' ->> 'lenderRule')::int, 0) < {LENDER_RULE} "
                           "AND NOT EXISTS (SELECT 1 FROM company_classification c WHERE c.symbol = r.symbol AND c.industry = 'Banks'))")
    # (b): an unbuilt company inside prune's kept rank ($5), outside the top set ($3) and members' list ($4), not attempted within the window ($2)
    UNBUILT_SHARE = ("(r.rn > $3 AND r.rn <= $5 AND NOT (r.symbol = ANY($4::text[])) AND (s.symbol IS NULL OR f.held IS NULL) "
                     "AND (la.started_at IS NULL OR la.started_at < now() - make_interval(hours => $2)))")
    REBUILD = ("((s.body::jsonb -> 'quote' ->> 'price') IS NULL "  # nosec B608 - fixed SQL (code constants only)
               f"OR coalesce((s.body::jsonb -> 'meta' ->> 'version')::int, 0) < {SNAPSHOT_VERSION} "
               f"OR {LENDER_STALE} OR {LENDER_FLAGGED_KIND})")

    async def pending_symbols(self, statement: str = "consolidated", older_than_hours: int = 24, limit: Optional[int] = None,
                              keep: Optional[int] = None, first: Optional[Sequence[str]] = None, now: Optional[datetime] = None) -> List[str]:
        """The companies to load or refresh, most important first: members of the NIFTY index lists (NIFTY 50 ... NIFTY 500, midcap and
        smallcap lists), then by market cap. `limit` is the size of that whole set (INGEST_LIMIT): only its companies are ever loaded by
        the bulk jobs. Order (21 Dec 2026): the code-driven rebuilds (REBUILD), then the rest oldest first by the later of its build and its last
        attempt (never built nor attempted first), then rank. Companies outside it are loaded only when someone opens their report, except (22 Dec
        2026, for #899, the coordinator: 896 of the top 2,500 had no stored report, 882 of them ranked above the top set of 500) a company up to
        rank `keep` (prune's kept rank, worker.prune_keep) with no stored report (no summary, or no financials section): after the whole top set,
        by the same order (never built nor attempted first, then rank). `first` (22 Dec 2026, for #899, the coordinator: 152 of the 483 companies
        A3's even batches count read null): the companies a live deep report cites (learn/cited.py); one of them with no stored report, not
        attempted within the refresh window, goes before everything else, by rank, at any rank (prune's guard keeps a deep report's companies)."""
        pinned = [*await self.pinned_symbols(), *await self.viewed_symbols()] if limit is not None else []   # what members use, and what anyone opened lately, outside the top set is refreshed too
        async with self.pool.acquire() as conn:
            doubted, live = await self.doubted_caps(conn)     # (a1): a never-built company ranks by its live market value, unless doubted
            rows = await conn.fetch(
                f"WITH ranked AS ({self.ranked_live('$8', '$9')}) "  # nosec B608 - fixed SQL
                "SELECT r.symbol FROM ranked r LEFT JOIN snapshots s ON s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary' "
                # the financials section's presence only (primary-key look-up): a report with a summary but no financials is half-stored
                "LEFT JOIN LATERAL (SELECT true AS held FROM snapshots f WHERE f.symbol = r.symbol AND f.statement = $1 AND f.section = 'financials') f ON true "
                "LEFT JOIN LATERAL (SELECT status, started_at FROM ingest_runs x WHERE x.symbol = r.symbol AND x.statement = $1 "
                "ORDER BY x.started_at DESC LIMIT 1) la ON true "   # the last attempt (ingest_runs_symbol_idx)
                # task #789 (21 Dec 2026, the coordinator's option b): a lender's report built before #1845 is rebuilt even outside the top set (about
                # 406 of the 571 Finance companies are outside the top 2,500), once each, after the whole top set (ordered first below)
                f"WHERE (r.rn <= $3 OR r.symbol = ANY($4::text[]) OR (s.symbol IS NOT NULL AND ({self.LENDER_STALE} OR ($7::boolean AND {self.LENDER_FLAGGED_KIND}))) "
                "OR ((r.rn <= $5 OR r.symbol = ANY($6::text[])) AND (s.symbol IS NULL OR f.held IS NULL))) "   # 22 Dec 2026: unbuilt up to prune's kept rank, or cited by a live deep report
                "AND (s.symbol IS NULL OR s.generated_at < now() - make_interval(hours => $2) "
                "OR (jsonb_array_length(coalesce(s.body::jsonb -> 'dataQuality' -> 'missing', '[]'::jsonb)) > 0 AND s.generated_at < now() - interval '3 hours') "   # a part the provider failed to send: ask again
                "OR f.held IS NULL "   # 21 Dec 2026 (Bikaji, Dodla, EIFFL answered "busy"): a summary but no financials section is built again, whatever its age
                f"OR {self.REBUILD}) "
                # refused by the accuracy checks within the refresh window: asked again once per window, not first in every run (14 Nov 2026: 105 rebuilds a day)
                "AND NOT coalesce(la.status = 'rejected' AND la.started_at > now() - make_interval(hours => $2), false) "
                # task #789 follow-up and C2's rotation (21 Dec 2026; C2 measured ranks 1-500 at a median 46 h and up to 243 h old): 1) the reports the
                # code says must be rebuilt (bounded sets, each once), unless already attempted since that report was built; 2) everything else oldest
                # first by the later of its build and its last attempt, a company never built nor attempted first of all ('-infinity'); then rank. So
                # the night's budget no longer re-reads the top-ranked companies while a low-ranked lender waits for days, and a company that keeps
                # failing (about 20% of the top set has no page) waits its turn instead of going first every night.
                # 22 Dec 2026 (for #899): an unbuilt company a live deep report cites, not attempted within the refresh window, first of all, by rank
                "ORDER BY CASE WHEN r.symbol = ANY($6::text[]) AND (s.symbol IS NULL OR f.held IS NULL) "
                "AND (la.started_at IS NULL OR la.started_at < now() - make_interval(hours => $2)) THEN r.rn END NULLS LAST, "
                # (b) 27 Dec 2026: the UNBUILT_PER_RUN largest companies up to prune's kept rank, outside the top set, with no stored report and not
                # attempted within the refresh window, go next, largest first (taken from the stale top-set part; the run's length is unchanged)
                f"CASE WHEN {self.UNBUILT_SHARE} THEN CASE WHEN row_number() OVER (PARTITION BY {self.UNBUILT_SHARE} ORDER BY r.rn) <= $10 "
                "THEN r.rn END END NULLS LAST, "
                # 27 Dec 2026 (for #899, SBICARD and HUDCO passed over): a rebuild the code orders keeps its first place until a NEW report is
                # stored. Before, one attempt that stored nothing (failed, rejected, cut at its cap) sent it to the back: sorted by that recent attempt.
                # Now it is first again once its last attempt is older than the refresh window ($2): one try a night, first in line, so a company that
                # fails every time cannot hold the queue (and a rejection inside the window is still left out, as below)
                f"(r.rn <= $3 OR r.symbol = ANY($4::text[])) DESC, (s.symbol IS NOT NULL AND {self.REBUILD} AND (la.started_at IS NULL OR la.started_at <= s.generated_at "
                "OR la.started_at < now() - make_interval(hours => $2))) DESC, "
                # a summary without a financials section, not yet attempted since that summary was built, goes with the never-built ones ('-infinity')
                "coalesce(CASE WHEN s.symbol IS NOT NULL AND f.held IS NULL AND (la.started_at IS NULL OR la.started_at <= s.generated_at) THEN NULL "
                "ELSE greatest(s.generated_at, la.started_at) END, '-infinity'::timestamptz), r.rn",
                statement, older_than_hours, limit or 100000, pinned, keep or 0, list(first or ()),
                (now or datetime.now(timezone.utc)) >= LENDER_ALL_FROM, doubted, live, self.UNBUILT_PER_RUN if keep else 0)
        return [r["symbol"] for r in rows]

    async def lender_rebuilds_pending(self, statement: str = "consolidated", limit: Optional[int] = None,
                                      now: Optional[datetime] = None) -> Dict[str, int]:
        """Task #789: how many non-bank lenders' stored reports are still on the basis before #1845 (no lenderOp), inside the top set (the first
        `limit` by rank) and outside it: ingest-all logs it before and after each run, so the morning check reads a count."""
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                f"WITH ranked AS ({self.RANKED}) "  # nosec B608 - fixed SQL
                # 23 Dec 2026 (for #899): the flagged lender-kind reports too, outside the top set only from LENDER_ALL_FROM (as pending_symbols)
                f"SELECT count(*) FILTER (WHERE r.rn <= $2 AND ({self.LENDER_STALE} OR {self.LENDER_FLAGGED_KIND})) AS top, "
                f"count(*) FILTER (WHERE r.rn > $2 AND ({self.LENDER_STALE} OR ($3::boolean AND {self.LENDER_FLAGGED_KIND}))) AS outside FROM ranked r "
                "JOIN snapshots s ON s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary'",
                statement, limit or 100000, (now or datetime.now(timezone.utc)) >= LENDER_ALL_FROM)
        return {"top": int(row["top"] or 0), "outside": int(row["outside"] or 0)}

    async def financials_missing(self, statement: str = "consolidated", limit: Optional[int] = None) -> int:
        """How many companies of the top set (the first `limit` by rank) have a stored summary but no financials section: ingest-all logs it
        before and after each run (21 Dec 2026: Bikaji, Dodla and EIFFL answered "busy" for their financials)."""
        async with self.pool.acquire() as conn:
            return int(await conn.fetchval(
                f"WITH ranked AS ({self.RANKED}) "  # nosec B608 - fixed SQL
                "SELECT count(*) FROM ranked r JOIN snapshots s ON s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary' "
                "WHERE r.rn <= $2 AND NOT EXISTS (SELECT 1 FROM snapshots f WHERE f.symbol = r.symbol AND f.statement = $1 AND f.section = 'financials')",
                statement, limit or 100000) or 0)

    # ------------------------------------------------------------------ members' own companies (kept stored, kept fresh, opened instantly)
    USER_KEEP = 100          # companies remembered per member (most recent first)
    PINNED_DAYS = 120        # a company nobody has opened for this long stops being kept for its members

    async def touch_user_company(self, user_id: str, symbol: str) -> None:
        """Remember that this member opened this company. At most one database write per member and company every half hour."""
        symbol = symbol.strip().upper()
        try:
            if not await self.redis.set(f"uc:{user_id}:{symbol}", 1, ex=1800, nx=True):
                return
        except Exception:
            pass
        async with self.pool.acquire() as conn:
            if not await conn.fetchval("SELECT 1 FROM companies WHERE symbol = $1", symbol):
                return
            await conn.execute(
                "INSERT INTO user_companies (user_id, symbol) VALUES ($1, $2) ON CONFLICT (user_id, symbol) DO UPDATE SET last_opened = now(), opens = user_companies.opens + 1",
                user_id, symbol)
            await conn.execute(
                "DELETE FROM user_companies WHERE user_id = $1 AND symbol IN (SELECT symbol FROM user_companies WHERE user_id = $1 ORDER BY last_opened DESC OFFSET $2)",
                user_id, self.USER_KEEP)

    @staticmethod
    def _followed(watchlist: Any, portfolio: Any) -> List[str]:
        """Symbols on a member's watchlists and portfolio, in saved order."""
        out: List[str] = []

        def load(v):
            if isinstance(v, str):
                try:
                    return jsonx.loads(v)
                except ValueError:
                    return {}
            return v or {}
        wl, pf = load(watchlist), load(portfolio)
        for lst in (wl.get("lists") or []) if isinstance(wl, dict) else []:
            for sym in (lst.get("symbols") or []) if isinstance(lst, dict) else []:
                if isinstance(sym, str) and sym.upper() not in out:
                    out.append(sym.upper())
        for h in (pf.get("holdings") or []) if isinstance(pf, dict) else []:
            sym = h.get("symbol") if isinstance(h, dict) else None
            if isinstance(sym, str) and sym.upper() not in out:
                out.append(sym.upper())
        return out

    async def pinned_symbols(self, limit: Optional[int] = None) -> List[str]:
        """Companies kept stored and refreshed because members use them: first what members follow (watchlist, portfolio), then what the most
        members opened lately, then the most recently opened. Capped (PINNED_LIMIT, default 300) so a few members cannot fill the free database."""
        cap = limit if limit is not None else int(os.getenv("PINNED_LIMIT") or 300)
        if cap <= 0:
            return []
        out: List[str] = []
        async with self.pool.acquire() as conn:
            followed: Dict[str, int] = {}
            for r in await conn.fetch("SELECT s.watchlist, s.portfolio FROM user_state s JOIN users u ON u.id = s.user_id WHERE u.status = 'active'"):
                for sym in self._followed(r["watchlist"], r["portfolio"]):
                    followed[sym] = followed.get(sym, 0) + 1
            out.extend(sorted(followed, key=lambda k: (-followed[k], k)))
            for r in await conn.fetch(
                    "SELECT uc.symbol FROM user_companies uc JOIN users u ON u.id = uc.user_id WHERE u.status = 'active' AND uc.last_opened > now() - make_interval(days => $1) "
                    "GROUP BY uc.symbol ORDER BY count(DISTINCT uc.user_id) DESC, max(uc.last_opened) DESC LIMIT $2", self.PINNED_DAYS, cap):
                if r["symbol"] not in out:
                    out.append(r["symbol"])
            known = {r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies WHERE symbol = ANY($1::text[])", out[:cap * 2])} if out else set()
        return [s for s in out if s in known][:cap]

    async def my_companies(self, user_id: str, limit: int = 60) -> List[dict]:
        """What this member follows and has opened, most recent first, each with whether its report is stored (opens instantly)."""
        async with self.pool.acquire() as conn:
            state = await conn.fetchrow("SELECT watchlist, portfolio FROM user_state WHERE user_id = $1", user_id)
            opened = await conn.fetch("SELECT symbol, last_opened, opens FROM user_companies WHERE user_id = $1 ORDER BY last_opened DESC LIMIT $2", user_id, limit)
            followed = self._followed(state["watchlist"], state["portfolio"]) if state else []
            order = [r["symbol"] for r in opened] + [s for s in followed if s not in {r["symbol"] for r in opened}]
            order = order[:limit]
            names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", order)}
            ready = {r["symbol"] for r in await conn.fetch("SELECT DISTINCT symbol FROM snapshots WHERE section = 'summary' AND symbol = ANY($1::text[])", order)}
        when = {r["symbol"]: r["last_opened"].isoformat() for r in opened}
        return [{"symbol": s, "name": names.get(s), "ready": s in ready, "followed": s in followed, "lastOpened": when.get(s)} for s in order if s in names]

    async def viewed_symbols(self, limit: Optional[int] = None, days: int = 21) -> List[str]:
        """Companies anybody (signed in or not) opened in the last `days`, most recent first, capped (VIEWED_REFRESH_LIMIT, default 200): kept stored and
        refreshed by the nightly load, so the second visit to a mid or small cap someone looked at is instant and current."""
        cap = limit if limit is not None else int(os.getenv("VIEWED_REFRESH_LIMIT") or 200)
        if cap <= 0:
            return []
        try:
            raw = await self.redis.zrevrangebyscore(VIEWED_KEY, "+inf", time.time() - days * 86400, start=0, num=cap)
        except Exception:
            return []
        return [m.decode() if isinstance(m, bytes) else m for m in raw]

    async def note_view(self, symbol: str) -> None:
        try:
            await self.redis.zadd(VIEWED_KEY, {symbol.upper(): time.time()})
        except Exception:
            pass

    PRUNE_CHUNK = 25                 # companies per delete: each chunk is its own short transaction
    PRUNE_ROWS = 20_000              # rows per delete for the age-based clean-ups
    PRUNE_STMT_S = 120               # time limit of one prune statement (the pool's default is 10 s, made for page requests)
    PRUNE_BUDGET_S = 20 * 60         # no new batch after this long: the job's limit is 30 minutes; what is left goes the next night

    # for #899 (21 Dec 2026, the coordinator's decision, launch 25 Dec): the run of 20 Dec dropped the reports of 240 companies outside the top set,
    # among them 206 of ₹100 Cr or more (Bikaji, Dodla, Mrs Bectors, JBM Auto, Protean), whose pages then had scores but no financials. Prune never
    # drops a company (i) of PRUNE_KEEP_MCAP_CR (₹1,000 Cr) or more, (ii) with results in its feed in the last PRUNE_KEEP_RESULTS_DAYS (30) days, or
    # (iii) inside the group of a Learn doc with a Full report (a deep report's latest results are read from the stored reports). Kept companies are
    # counted by reason in the run's status (kept_by_guard).
    PRUNE_KEEP_MCAP_CR = float(os.getenv("PRUNE_KEEP_MCAP_CR", "1000"))
    PRUNE_KEEP_RESULTS_DAYS = 30
    PRUNE_COPY_ENDPOINT = "financials:pl:annual"   # the capture's statement answer a dropped company must have (prune_guard, "no-copy")
    PRUNE_DROPS_SHOWN = 200                         # the dropped companies named in the run result (the count is always whole)

    # 22 Dec 2026 (the coordinator, from A3-odd-2's gap notes: Rajesh Power, the only company in Multi Utilities; 4 of the 5 Jute companies; 9 of the
    # 12 in Road Transport had no stored results): the companies of Learn's industry docs that have no stored report, outside the top set, judged by
    # their own doc (learn/gapset.py): those whose doc has a Full report first, then those of the A3-extra docs, each by rank, at most
    # LEARN_GAP_LIMIT. ingest-all gives them a share of each run (worker.LEARN_GAP_PER_RUN); prune's guard (iii) above already keeps every company
    # of a Full-report doc's group, the macro and sector docs included, so a loaded one stays. A company whose last attempt failed or was refused (a
    # BSE-only code the provider does not hold) waits LEARN_GAP_RETRY_H before it is asked again, so it never takes the share night after night.
    LEARN_GAP_LIMIT = int(os.getenv("LEARN_GAP_LIMIT") or 300)
    LEARN_GAP_RETRY_H = 72

    async def learn_gap_symbols(self, statement: str = "consolidated", limit: Optional[int] = None, cap: Optional[int] = None) -> List[Tuple[str, str]]:
        """[(symbol, kind)] of the Learn gap set, in load order: kind "named" (a deep report named it, gapset.named(); any rank) first, then
        "report" (its own doc has a Full report) before "extra" (its own doc is an A3-extra doc), each by rank, those only outside the top `limit`;
        every one with no stored summary and not refused within LEARN_GAP_RETRY_H; at most `cap` (LEARN_GAP_LIMIT)."""
        cap = self.LEARN_GAP_LIMIT if cap is None else cap
        if cap <= 0:
            return []
        from .learn import gapset
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                f"WITH ranked AS ({self.RANKED}) "  # nosec B608 - fixed SQL
                "SELECT r.symbol, r.rn, c.macro_sector, c.sector, c.industry, c.basic_industry FROM ranked r "
                "JOIN company_classification c ON c.symbol = r.symbol "
                "LEFT JOIN snapshots s ON s.symbol = r.symbol AND s.statement = $1 AND s.section = 'summary' "
                "LEFT JOIN LATERAL (SELECT status, started_at FROM ingest_runs x WHERE x.symbol = r.symbol AND x.statement = $1 "
                "ORDER BY x.started_at DESC LIMIT 1) la ON true "
                "WHERE r.rn > $2 AND s.symbol IS NULL "
                "AND NOT coalesce(la.status IN ('failed', 'rejected') AND la.started_at > now() - make_interval(hours => $3), false) "
                "ORDER BY r.rn", statement, limit or 0, self.LEARN_GAP_RETRY_H)
            # the named companies (gapset.named(): refills a deep report asked for), at any rank, while they have no stored summary
            named = await conn.fetch(
                "SELECT n.symbol FROM unnest($2::text[]) WITH ORDINALITY AS n(symbol, i) "
                "LEFT JOIN snapshots s ON s.symbol = n.symbol AND s.statement = $1 AND s.section = 'summary' "
                "LEFT JOIN LATERAL (SELECT status, started_at FROM ingest_runs x WHERE x.symbol = n.symbol AND x.statement = $1 "
                "ORDER BY x.started_at DESC LIMIT 1) la ON true "
                "WHERE s.symbol IS NULL "
                "AND NOT coalesce(la.status IN ('failed', 'rejected') AND la.started_at > now() - make_interval(hours => $3), false) "
                "ORDER BY n.i", statement, gapset.named(), self.LEARN_GAP_RETRY_H)
        first = [(r["symbol"], gapset.NAMED) for r in named]
        seen = {s for s, _ in first}
        picked = [(r["symbol"], gapset.kind_of(dict(r))) for r in rows if r["symbol"] not in seen]
        return (first + [(s, k) for s, k in picked if k == gapset.REPORT] + [(s, k) for s, k in picked if k == gapset.EXTRA])[:cap]

    async def prune_guard(self, conn: Any, symbols: List[str], timeout: Optional[float] = None, keep_mcap_cr: Optional[float] = None) -> Dict[str, str]:
        """For #899: of `symbols` (the companies prune would drop), the ones it keeps, with the first reason that holds: "mcap", "results",
        "report", "cited" (23 Dec 2026: a live deep report links it) or "no-copy". Never raises for the report or cited parts (logged; the others
        still hold)."""
        if not symbols:
            return {}
        mcap = self.PRUNE_KEEP_MCAP_CR if keep_mcap_cr is None else keep_mcap_cr
        kept: Dict[str, str] = {}
        rows = await conn.fetch(
            "SELECT c.symbol FROM unnest($1::text[]) AS c(symbol) "
            "LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = c.symbol AND market_cap IS NOT NULL ORDER BY updated_at DESC LIMIT 1) m ON true "
            "LEFT JOIN listing_quotes l ON l.symbol = c.symbol "
            "WHERE greatest(coalesce(m.market_cap, 0), coalesce(l.market_cap, 0)) >= $2", symbols, mcap, timeout=timeout)
        for r in rows:
            kept[r["symbol"]] = "mcap"
        rest = [s for s in symbols if s not in kept]
        if rest:
            for r in await conn.fetch("SELECT DISTINCT symbol FROM feed_items WHERE symbol = ANY($1::text[]) AND kind = 'result' "
                                      "AND item_date >= current_date - $2::int", rest, self.PRUNE_KEEP_RESULTS_DAYS, timeout=timeout):
                kept.setdefault(r["symbol"], "results")
        rest = [s for s in symbols if s not in kept]
        if rest:
            try:
                from .learn import groups, nightfacts
                docs = [groups.of(d) for d in nightfacts.full_report_docs()]
                cls = {r["symbol"]: dict(r) for r in await conn.fetch(
                    "SELECT symbol, macro_sector, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", rest,
                    timeout=timeout)}
                for sym in rest:
                    if any(groups.member(g, cls.get(sym)) for g in docs):
                        kept.setdefault(sym, "report")
            except Exception:
                log.exception("prune guard: the deep reports' companies could not be read; the other reasons still hold")
        rest = [s for s in symbols if s not in kept]
        if rest:
            # 23 Dec 2026 (for #899; the coordinator: NEOGEN, RANEHOLDIN, MANIPALHOS and VINATIORGA built "ok" and then gone): a company a live deep
            # report cites (learn/cited.py) is kept too; the rebuild order takes it first (pending_symbols first=), so dropping it undid that work
            try:
                from .learn import cited
                links = set(await cited.live_cited(conn, timeout=timeout or 30))
                for sym in rest:
                    if sym in links:
                        kept.setdefault(sym, "cited")
            except Exception:
                log.exception("prune guard: the companies the deep reports cite could not be read; the other reasons still hold")
        rest = [s for s in symbols if s not in kept]
        if rest:
            # 22 Dec 2026 (for #899, the owner's rule "no delete without a verified copy", the coordinator after the 21 Dec prune): a company's stored
            # report goes only when FinLit holds its statements elsewhere, the FinEdge capture's stored answer (finedge_plan state 'ok' for its
            # annual P&L, either basis), from which it can be rebuilt with no FinEdge call (dataplatform "frozen"). Without one it stays.
            held = {r["symbol"] for r in await conn.fetch(
                "SELECT DISTINCT symbol FROM finedge_plan WHERE tier = ANY($2::smallint[]) AND endpoint = $3 AND state = 'ok' AND symbol = ANY($1::text[])",
                rest, list(range(0, 10)), self.PRUNE_COPY_ENDPOINT, timeout=timeout)}
            for sym in rest:
                if sym not in held:
                    kept.setdefault(sym, "no-copy")
        return kept

    async def prune(self, keep_top: int, keep_viewed_days: int = 21, price_days: int = 0, feed_days: int = 400,
                    budget_s: Optional[float] = None, keep_mcap_cr: Optional[float] = None, guard: bool = True) -> Dict[str, Any]:
        """Keep the free database inside its storage limit: drop the stored reports and daily prices of companies outside the top `keep_top` that
        nobody opened in `keep_viewed_days` (they are rebuilt in seconds if someone asks again), daily prices older than `price_days`, old feed rows
        and the ingest log. A company's small score row stays (the screeners list and score every company); only scores of companies that left the
        symbol list go. Returns how many rows went, and `left` (companies still to drop) when the time budget ran out.

        Deleted in small batches, each committed on its own with its own statement limit (16 to 18 Nov 2026: the reports of every company to drop went
        in one statement inside one transaction; it hit the pool's 10-second statement limit, rolled back, and every night tried the same, ever larger
        delete again: 15 failures in a row). The same rows go as before; a stopped run keeps what it removed and the next night continues."""
        t0 = time.monotonic()
        budget = self.PRUNE_BUDGET_S if budget_s is None else budget_s
        over = lambda: time.monotonic() - t0 > budget   # noqa: E731
        cutoff = time.time() - keep_viewed_days * 86400
        try:
            recent = [m.decode() if isinstance(m, bytes) else m for m in await self.redis.zrangebyscore(VIEWED_KEY, cutoff, "+inf")]
            await self.redis.zremrangebyscore(VIEWED_KEY, "-inf", cutoff)
        except Exception:
            recent = []
        out: Dict[str, Any] = {"snapshots": 0, "companies": 0}
        failed: Dict[str, str] = {}
        ok_steps = [0]
        T = self.PRUNE_STMT_S

        async def step(name: str, work: Callable[[], Awaitable[Any]], default: Any = 0) -> Any:
            """One clean-up on its own (3 to 5 Dec 2026: one step's error ended the whole run, every night, so nothing at all was removed and the job was
            held after 16 failures). A failed step is logged, named in `failed` with its reason (the worker stores it for /api/mf/status and exits degraded),
            and the other steps still run; it is tried again the next run."""
            try:
                res = await work()
                ok_steps[0] += 1
                return res
            except Exception as exc:
                log.exception("prune: the %s step failed; the other steps go on", name)
                failed[name] = (type(exc).__name__ + (": " + " ".join(str(exc).split())[:120] if str(exc).strip() else "")).rstrip(" :")
                return default

        done: List[str] = []
        async with self.pool.acquire() as conn:
            async def companies() -> List[str]:
                drop = [r["symbol"] for r in await conn.fetch(
                    f"WITH ranked AS ({self.RANKED}) "  # nosec B608 - fixed SQL
                    "SELECT DISTINCT s.symbol FROM snapshots s LEFT JOIN ranked r ON r.symbol = s.symbol "
                    "WHERE (r.rn IS NULL OR r.rn > $1) AND NOT (s.symbol = ANY($2::text[]))", keep_top, recent, timeout=T)]
                kept = await self.prune_guard(conn, drop, timeout=T, keep_mcap_cr=keep_mcap_cr) if guard else {}     # for #899: never these
                by: Dict[str, int] = {}
                for why in kept.values():
                    by[why] = by.get(why, 0) + 1
                out["kept_by_guard"] = by
                drop = [sym for sym in drop if sym not in kept]
                gone: List[str] = []
                try:
                    for i in range(0, len(drop), self.PRUNE_CHUNK):
                        if over():
                            break
                        chunk = drop[i:i + self.PRUNE_CHUNK]
                        async with conn.transaction():   # per company the report and its prices go together; the small score row stays, so the screeners keep every company scored
                            await self._plan_per_call(conn)   # only these companies' compressed days are unpacked, on every batch, not just the first five
                            # task #663: the company page's figures are kept first (table seo_facts), in the same commit, so a page never loses them
                            from . import seofacts
                            kept, _ = await seofacts.keep_before_drop(conn, chunk, timeout=T)
                            out["facts_kept"] = out.get("facts_kept", 0) + kept
                            out["snapshots"] += int((await conn.execute("DELETE FROM snapshots WHERE symbol = ANY($1::text[])", chunk, timeout=T)).split()[-1])
                            await conn.execute("DELETE FROM price_daily WHERE symbol = ANY($1::text[])", chunk, timeout=T)
                        gone += chunk
                        why = (f"outside the kept rank {keep_top}, not opened in {keep_viewed_days} days, under the kept size, no recent results, in no "
                               "deep report; its statements are held in the FinEdge capture")
                        for sym in chunk:
                            if len(out.setdefault("dropped", [])) < self.PRUNE_DROPS_SHOWN:
                                out["dropped"].append({"symbol": sym, "reason": why})
                finally:
                    done.extend(gone)   # what went before a failure stays gone, and its cached copies are cleared below
                    if len(gone) < len(drop):
                        out["left"] = len(drop) - len(gone)
                return gone

            pinned = await step("pinned", self.pinned_symbols, None)
            if pinned is not None:   # what members follow or opened lately stays, whatever its rank; without that list no company is dropped this run
                recent = list({*recent, *pinned})
                await step("companies", companies, [])
            out["companies"] = len(done)
            out["droppedCount"] = len(done)

            async def batched(table: str, where: str, *args: Any) -> int:
                """Rows of `table` matching `where`, deleted PRUNE_ROWS at a time (each its own statement and commit) until none is left or time is up."""
                n = 0
                while not over():
                    k = int((await conn.execute(
                        f"DELETE FROM {table} WHERE ctid IN (SELECT ctid FROM {table} WHERE {where} LIMIT {self.PRUNE_ROWS})",  # nosec B608 - fixed table names and conditions
                        *args, timeout=T)).split()[-1])
                    n += k
                    if k < self.PRUNE_ROWS:
                        break
                return n
            # scores of companies that are no longer in the symbol list (delisted or renamed)
            out["orphan_scores"] = await step("orphan_scores", lambda: batched("scores", "NOT EXISTS (SELECT 1 FROM companies c WHERE c.symbol = scores.symbol)"))
            price_days = price_days or PRICE_DAYS
            if getattr(self, "timescale", False):   # whole chunks older than the window: instant, and the only way for compressed days
                out["price_days"] = 0 if over() else await step("price_days", lambda: self._drop_old_price_chunks(conn, price_days, T))
            else:
                out["price_days"] = await step("price_days", lambda: batched("price_daily", "day < current_date - $1::int", price_days))
            # exchange candles: the readers look back at most candles.DEFAULT_DAYS (1150, the weekly bars of the chart patterns); older ones go
            out["candle_days"] = await step("candle_days", lambda: batched("daily_candles", "day < current_date - $1::int", CANDLE_DAYS))
            out["feed"] = await step("feed", lambda: batched("feed_items", "item_date < current_date - $1::int", feed_days))
            out["runs"] = await step("runs", lambda: batched("ingest_runs", "started_at < now() - interval '30 days'"))
            out["history"] = await step("history", lambda: batched("score_history", "day < current_date - 800"))
            from .mfscore.scorehist import prune as prune_mf_score_history   # Mutual Fund Score history: three years
            out["mf_score_history"] = 0 if over() else await step("mf_score_history", lambda: prune_mf_score_history(conn, timeout=T))
            # accounts that never confirmed their email, older than 7 days and with nothing else on them: they cannot sign in and would hold their
            # mobile for ever (one account per mobile, migration 138). A few rows a night, so it runs even when the time budget is spent; a failure
            # here is logged and counted, and never fails the rest of the prune.
            from .auth.service import prune_unverified_accounts
            out["unverified_accounts"] = await step("unverified_accounts", lambda: prune_unverified_accounts(conn, timeout=T))
            if "unverified_accounts" in failed:
                out["unverified_accounts_failed"] = 1
        for sym in done:
            for st in ("consolidated", "standalone"):
                try:
                    await self.redis.delete(stock_key(sym, st), inputs_key(sym, st))
                except Exception:
                    pass
        if done:
            async def caches() -> None:
                await self.invalidate_search()
                await self.redis.delete(QUOTE_SYMBOLS_KEY)
            await step("caches", caches, None)
        if failed:
            out["failed"], out["okSteps"] = failed, ok_steps[0]
        return out

    # ------------------------------------------------------------ reads (API)

    async def get_section(self, symbol: str, statement: str, section: str) -> Optional[Tuple[bytes, str]]:
        """A stored section as served. Task #789 (data faults): a financials section passes normalize/sanity.py's guard (a likely unit slip or a
        revenue below zero shown blank with its reason; a stale newest quarter flagged with its date); the stored row and its Redis copy stay as
        they are, and the etag changes only when something did."""
        hit = await self._section_stored(symbol, statement, section)
        if hit is None:
            return hit
        if section == "financials":
            from .normalize.sanity import guard_body
            hit = guard_body(bytes(hit[0]), hit[1])
        if section == "ownership":   # 23 Dec 2026 (for #899): #2457's rules on a section built before them (normalize/ownership.guard_body)
            from .normalize.ownership import guard_body as own_guard
            hit = own_guard(bytes(hit[0]), hit[1])
        if section in ("financials", "ratios", "summary"):
            hit = await Store._lender_restated(self, symbol, statement, section, hit)   # called on the class: test doubles of the store keep working
        if section in ("ratios", "summary"):      # task #935: the few companies whose share count was settled from a filing (a dictionary lookup for every other)
            from . import settled_shares
            if settled_shares.covers(symbol):
                try:
                    summ = await self._section_stored(symbol, statement, "summary") if section == "ratios" else None
                    hit = settled_shares.guard_body(section, bytes(hit[0]), hit[1], symbol, bytes(summ[0]) if summ else None)
                except Exception:   # never fail a read over this
                    log.exception("settled share count skipped for %s", _loggable(symbol))
        return hit

    _LENDER_SEEN: Dict[tuple, bool] = {}

    async def _lender_restated(self, symbol: str, statement: str, section: str, hit: Tuple[bytes, str]) -> Tuple[bytes, str]:
        """22 Dec 2026 (for #899): a lender's report stored before #1845 is served with its operating profit after interest
        (normalize/lender_basis.py) until the nightly rebuild replaces it. Whether a company needs it is read from its summary once per stored
        version (remembered by the summary's etag), so a read of any other company costs one Redis field and a dictionary lookup."""
        from .normalize import lender_basis
        try:
            summ = hit if section == "summary" else await self._section_stored(symbol, statement, "summary")
            if summ is None:
                return hit
            key = (symbol.upper(), statement, summ[1])
            need = Store._LENDER_SEEN.get(key)
            summary = None
            if need is None or need:
                summary = jsonx.loads(bytes(summ[0]))
                need = lender_basis.stale(summary)
                if len(Store._LENDER_SEEN) > 20000:
                    Store._LENDER_SEEN.clear()
                Store._LENDER_SEEN[key] = need
            if not need:
                return hit
            fin = None
            if section != "financials":
                raw = await self._section_stored(symbol, statement, "financials")
                fin = jsonx.loads(bytes(raw[0])) if raw else None
            return lender_basis.restate_body(section, bytes(hit[0]), hit[1], summary, fin)
        except Exception:   # never fail a read over this: the stored bytes are served as before
            log.exception("lender restatement skipped for %s", _loggable(symbol))
            return hit

    async def _section_stored(self, symbol: str, statement: str, section: str) -> Optional[Tuple[bytes, str]]:
        key = stock_key(symbol, statement)
        try:
            body, etag = await self.redis.hmget(key, [section, f"{section}:etag"])
        except aioredis.RedisError as exc:   # the cache is busy or down: read the stored copy instead
            log.warning("redis read failed (%s): reading %s from Postgres", type(exc).__name__, _loggable(key))
            body = etag = None
        if body is not None and etag is not None:
            return _guarded(section, house_dates(body, etag.decode()))
        async with self.pool.acquire() as conn:
            row = await conn.fetchrow(
                "SELECT body, etag FROM snapshots WHERE symbol = $1 AND statement = $2 AND section = $3",
                symbol.upper(), statement, section)
        if not row:
            return None
        body = row["body"].encode()
        if section != "price":
            try:
                async with self.redis.pipeline(transaction=True) as pipe:
                    pipe.hset(key, mapping={section: body, f"{section}:etag": row["etag"].encode()})
                    pipe.expire(key, STOCK_TTL)
                    await pipe.execute()
            except aioredis.RedisError:
                pass             # the cache is busy or down: the page is served from Postgres all the same
            except Exception:    # never fail a read over the cache, but a fault that is not Redis's must be seen, not swallowed
                log.exception("cache write-back of %s failed", _loggable(key))
        return _guarded(section, house_dates(body, row["etag"]))

    async def get_etag(self, symbol: str, statement: str, section: str) -> Optional[str]:
        try:
            etag = await self.redis.hget(stock_key(symbol, statement), f"{section}:etag")
        except aioredis.RedisError:
            return None
        return etag.decode() if etag else None

    async def search_index(self) -> Tuple[bytes, bytes, str]:
        """Compact list for client-side search, pre-gzipped once (it is ~600 KB raw for ~5,700 stocks).
        Rows are [symbol, name, bse, ready], biggest company first; the NSE code is sent only when it differs from the symbol.
        Beside the rows, three parallel lists keep the payload small: `sectors` (distinct sector names, most companies first), `sec` (per row: index into
        `sectors`, -1 when unknown) and `mc` (per row: market value in rupees crore rounded up, 0 when unknown) and `isin` (per row: ISIN, empty when not known)
        and `bseId` (per row: the BSE scrip ID, such as SPICY for BSE code 540084, from the exchange's scrip master; empty when it is the symbol or NSE
        code already, or not known). A broker's holdings file names a BSE-only company by that ID, which no other field holds."""
        # Task #728 (14 Dec 2026): the list (about 600 KB, and its gzip) is the same for every visitor and changes a few times a day. The website keeps the
        # copy it last read in memory and asks Redis only for the copy's ETag (a few bytes) on each request: the same ETag serves the kept copy; a new
        # one (a load rebuilt the list) or none (dropped by invalidate_search) reads or builds the list as before.
        mem = self.__dict__.get("_search_mem")
        try:
            tag = await self.redis.hget(SEARCH_KEY, "etag")
        except aioredis.RedisError:
            tag = None
        if mem is not None and tag is not None and mem[2] == (tag.decode() if isinstance(tag, bytes) else str(tag)):
            return mem
        try:
            cached = await self.redis.hmget(SEARCH_KEY, ["body", "gzip", "etag"])
        except aioredis.RedisError as exc:
            log.warning("redis read failed (%s): building the search index from Postgres", type(exc).__name__)
            cached = [None, None, None]
        if cached[0] is not None and cached[1] is not None and cached[2] is not None:
            self.__dict__["_search_mem"] = got = (cached[0], cached[1], cached[2].decode())
            return got
        lock = self.__dict__.setdefault("_search_lock", asyncio.Lock())
        async with lock:    # one build at a time: visitors who arrive meanwhile get that build's copy instead of starting another
            try:
                cached = await self.redis.hmget(SEARCH_KEY, ["body", "gzip", "etag"])
                if cached[0] is not None and cached[1] is not None and cached[2] is not None:
                    self.__dict__["_search_mem"] = got = (cached[0], cached[1], cached[2].decode())
                    return got
            except aioredis.RedisError:
                pass
            got = await self._build_search_index()
            self.__dict__["_search_mem"] = got
            return got

    async def _build_search_index(self) -> Tuple[bytes, bytes, str]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT c.symbol, c.name, c.nse_code, c.bse_code,
                          EXISTS(SELECT 1 FROM snapshots s WHERE s.symbol = c.symbol AND s.section = 'summary') AS ready,
                          COALESCE(NULLIF(m.macro_sector, ''), NULLIF(m.sector, ''), NULLIF(c.sector, '')) AS sector,
                          NULLIF(k.macro_sector, '') AS cls_macro, NULLIF(k.industry, '') AS cls_industry,
                          COALESCE(NULLIF(l.market_cap, 0), x.market_cap)::float8 AS mcap,
                          COALESCE((SELECT n.isin FROM dhan_instruments n WHERE n.exch = 'NSE' AND n.symbol IN (c.symbol, NULLIF(c.nse_code, '')) AND n.isin IS NOT NULL
                                     ORDER BY (n.symbol = c.symbol) DESC, <share first> LIMIT 1),
                                   (SELECT b.isin FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = c.bse_code AND c.bse_code <> '' AND b.isin IS NOT NULL LIMIT 1),
                                   (SELECT min(d.isin) FROM disclosure_isin d WHERE d.symbol = c.symbol)) AS isin,
                          (SELECT b.symbol FROM dhan_instruments b WHERE b.exch = 'BSE' AND b.security_id = c.bse_code AND c.bse_code <> ''
                            ORDER BY b.symbol LIMIT 1) AS bse_id
                   FROM companies c
                   LEFT JOIN listing_quotes l ON l.symbol = c.symbol
                   LEFT JOIN company_classification k ON k.symbol = c.symbol
                   LEFT JOIN LATERAL (SELECT market_cap FROM scores WHERE symbol = c.symbol AND market_cap > 0 ORDER BY updated_at DESC LIMIT 1) x ON true
                   LEFT JOIN LATERAL (SELECT macro_sector, sector FROM scores WHERE symbol = c.symbol AND model = 'v1'
                                      ORDER BY (statement = 'consolidated') DESC, updated_at DESC LIMIT 1) m ON true
                   ORDER BY COALESCE(NULLIF(l.market_cap, 0), x.market_cap) DESC NULLS LAST, c.symbol""".replace("<share first>", SHARE_FIRST.format("n")))  # nosec B608 - constants only; biggest companies first: the order of the list is the ranking the search shows
        # 11 Dec 2026 (website-wide stalls): the list's shaping, its JSON and the level-9 gzip run in a worker thread, not on the event loop
        try:                # task #932: the old symbols and where each company is now
            from . import renames
            async with self.pool.acquire() as conn:
                was = {old: m.now for old, m in (await renames.read(conn))[0].items()}
        except Exception:
            log.warning("search index: the old symbols could not be read; the list goes out without them", exc_info=True)
            was = {}
        body, packed = await asyncio.to_thread(_search_body, rows, was)
        etag = etag_for(body)
        try:
            await self.redis.hset(SEARCH_KEY, mapping={"body": body, "gzip": packed, "etag": etag.encode()})
            await self.redis.expire(SEARCH_KEY, SEARCH_TTL)
        except aioredis.RedisError:
            pass
        return body, packed, etag

    async def invalidate_search(self):
        await self.redis.delete(SEARCH_KEY)

    async def peer_rows(self, symbols: List[str], model: str = "v1") -> List[dict]:
        """Name, NSE industry and basic industry (task #192: the old `sector` field held FinEdge's mixed column, mostly basic industries) and, if
        already scored, score and price for each peer, in the given order."""
        if not symbols:
            return []
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT c.symbol, c.name, k.industry, k.basic_industry, s.overall, s.band, s.price, s.market_cap, s.pe, s.roe
                   FROM companies c
                   LEFT JOIN company_classification k ON k.symbol = c.symbol
                   LEFT JOIN LATERAL (SELECT * FROM scores WHERE symbol = c.symbol AND model = $2
                                      ORDER BY updated_at DESC LIMIT 1) s ON true
                   WHERE c.symbol = ANY($1::text[])""", symbols, model)
        found = {r["symbol"]: {k: (float(v) if hasattr(v, "as_tuple") else v) for k, v in dict(r).items()} for r in rows}
        return [found.get(s, {"symbol": s, "name": None}) for s in symbols]

    async def top_scores(self, model: str = "v1", limit: int = 50) -> List[dict]:
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT {LIST_COLUMNS} FROM scores WHERE model = $1 ORDER BY overall DESC NULLS LAST LIMIT $2", model, limit)  # nosec B608 - fixed column list
        return [dict(r) for r in rows]

    async def screener_rows(self, model: str = "v1", statement: str = "consolidated", limit: int = 10000) -> List[dict]:
        """One row per company for the screener and comparison tool (client-side filtering, so no per-click queries)."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                f"SELECT DISTINCT ON (symbol) {LIST_COLUMNS}, {PRICE_EXTRAS} FROM scores WHERE model = $1 "  # nosec B608 - fixed column lists
                "ORDER BY symbol, (statement = $2) DESC, updated_at DESC LIMIT $3", model, statement, limit)
            out = [dict(r) for r in rows]
            # Task #542 (M70): a report stored without a market cap (None, or the provider's 0) takes the nightly listing's, as the full screener's
            # table does (screener.data._build); with neither it is None, never 0, which no size class can read (SWARAJ: market_cap 0).
            need = [r["symbol"] for r in out if not r.get("market_cap")]
            listed = {q["symbol"]: float(q["market_cap"]) for q in await conn.fetch(
                "SELECT symbol, market_cap FROM listing_quotes WHERE symbol = ANY($1::text[]) AND market_cap > 0", need)} if need else {}
        for r in out:
            if not r.get("market_cap"):
                r["market_cap"] = listed.get(r["symbol"])
        return out

    async def prism_cards(self, symbols: Optional[List[str]] = None, statement: str = "consolidated") -> List[dict]:
        """The newest FinLit Prism rating per company for the screener (consolidated if there is one, else standalone): one query that reads the
        rating columns and the small `card`, never the report. `symbols` limits it (the showcase companies for a plan without Prism)."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                "SELECT DISTINCT ON (symbol) symbol, final, label, status, generated_at, card FROM prism_reports "
                "WHERE ($2::text[] IS NULL OR symbol = ANY($2::text[])) ORDER BY symbol, (statement = $1) DESC, generated_at DESC", statement, symbols)
        return [dict(r) for r in rows]

    async def diversification_facts(self, symbols: List[str]) -> List[dict]:
        """For the Diversification card: each listed company's name, Sector label, market value (Rs crore, the nightly listing first, else the stored
        score) and its market-value rank among all listed companies (1 = largest). Companies the list does not hold are simply absent."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch(
                """SELECT c.symbol, COALESCE(NULLIF(sc.name, ''), c.name) AS name, COALESCE(NULLIF(sc.sector, ''), NULLIF(c.sector, '')) AS sector, m.mcap,
                          CASE WHEN m.mcap IS NULL THEN NULL ELSE (SELECT count(*) + 1 FROM listing_quotes x WHERE x.market_cap > m.mcap) END AS rank
                   FROM companies c
                   LEFT JOIN LATERAL (SELECT name, sector, market_cap FROM scores WHERE symbol = c.symbol AND model = 'v1'
                                      ORDER BY (statement = 'consolidated') DESC, updated_at DESC LIMIT 1) sc ON true
                   LEFT JOIN listing_quotes l ON l.symbol = c.symbol
                   CROSS JOIN LATERAL (SELECT COALESCE(NULLIF(l.market_cap, 0), NULLIF(sc.market_cap, 0))::float8 AS mcap) m
                   WHERE c.symbol = ANY($1::text[])""", symbols)
        return [dict(r) for r in rows]

    async def prism_coverage(self, statement: str = "consolidated") -> List[dict]:
        """symbol and status of every company's newest rating (no json read): the counts behind 'rated X of Y'."""
        async with self.pool.acquire() as conn:
            rows = await conn.fetch("SELECT DISTINCT ON (symbol) symbol, status FROM prism_reports ORDER BY symbol, (statement = $1) DESC, generated_at DESC", statement)
        return [dict(r) for r in rows]

    async def ping(self) -> Dict[str, bool]:
        status = {"postgres": False, "redis": False}
        try:
            async with self.pool.acquire() as conn:
                status["postgres"] = await conn.fetchval("SELECT 1") == 1
        except Exception:  # pragma: no cover - surfaced through /api/health
            log.exception("postgres ping failed")
        try:
            status["redis"] = bool(await self.redis.ping())
        except Exception:  # pragma: no cover
            log.exception("redis ping failed")
        return status


def _get(row, name: str):
    """A column of a database row, or None when the row does not carry it (a test hands plain rows)."""
    try:
        return row[name]
    except (KeyError, IndexError):
        return None


def _search_body(rows, was: Optional[Dict[str, str]] = None) -> Tuple[bytes, bytes]:
    """The search list's JSON and its gzip copy from the companies query (runs in a worker thread: Store.search_index)."""
    from .looplag import off_loop
    off_loop("search index body")
    # Task #750 (search pack 05, D-01 and D-02): the sector is one of NSE's 12 macro sectors and the industry one of NSE's industries, read first from the
    # stored classification (company_classification, task #192: placed for about 5,800 companies), else from NSE's quote pages (industry) or the older
    # mixed field mapped to its macro sector (" Industrials", "SERVICES", "Banks" -> Financial Services). A name that cannot be placed is unknown (-1),
    # never shown as a sector of its own. Before: 32 sector names (duplicates, stray spaces, one-company groups) and 3,248 companies without industry.
    from .taxonomy import industry_name, macro_of, quote_pages
    sec_of = [_get(r, "cls_macro") or macro_of(r["sector"]) for r in rows]
    counts: dict = {}
    for v in sec_of:
        if v:
            counts[v] = counts.get(v, 0) + 1
    sectors = sorted(counts, key=lambda k: (-counts[k], k))      # code 0 = the sector with most companies
    code = {name: i for i, name in enumerate(sectors)}
    # task #336: each company's NSE industry (the classification Sector Pulse groups by), as a table of names and a code per row
    nse_ind = quote_pages()
    ind_of = [_get(r, "cls_industry") or industry_name(nse_ind.get(str(r["symbol"]).upper()) or nse_ind.get(str(r["nse_code"] or "").upper())) for r in rows]
    icount: dict = {}
    for v in ind_of:
        if v:
            icount[v] = icount.get(v, 0) + 1
    industries = sorted(icount, key=lambda k: (-icount[k], k))
    icode = {name: i for i, name in enumerate(industries)}
    ind = [icode.get(v, -1) if v else -1 for v in ind_of]     # -1: industry not known
    out, sec, mc, isin, bse_id = [], [], [], [], []
    for r, sector in zip(rows, sec_of):
        isin.append(r["isin"] or "")
        bid = (r["bse_id"] or "").strip().upper()
        bse_id.append(bid if bid and bid not in (r["symbol"], r["nse_code"], r["bse_code"]) else "")   # only when it adds a name the row lacks      # the current ISIN: the exchanges' (NSE, else BSE), else the funds' disclosure files ("" when none knows it); task #128
        row = [r["symbol"], r["name"], r["bse_code"], int(r["ready"])]
        if r["nse_code"] and r["nse_code"] != r["symbol"]:
            row.append(r["nse_code"])
        out.append(row)
        sec.append(code.get(sector, -1) if sector else -1)          # -1: sector not known
        mc.append(int(math.ceil(r["mcap"])) if r["mcap"] and r["mcap"] > 0 else 0)   # market value in rupees crore, rounded up (every band edge is a whole number, so the band is unchanged); 0: not known
    body = dumps({"fields": ["symbol", "name", "bse", "ready", "nse"], "rows": out, "sectors": sectors, "sec": sec, "mc": mc, "isin": isin, "bseId": bse_id,
                  "industries": industries, "ind": ind,
                  **({"was": was} if was else {})})      # task #932: old symbol -> current one; the old rows stay for look-ups, the lists people see leave them out
    packed = gzip.compress(body, compresslevel=9, mtime=0)
    return body, packed
