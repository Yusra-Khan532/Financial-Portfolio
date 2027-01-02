"""Read-only stock API. Every response is precomputed bytes from Redis (Postgres on a cold cache).

Latency budget per request: one Redis round trip (~0.2 ms on the same VPS) + framework overhead.
Responses carry an ETag and `stale-while-revalidate`, so Cloudflare and the browser can serve
repeat views without reaching the origin at all.
"""

from __future__ import annotations

import os
import gzip
import hashlib
import logging
import re
import time
from pathlib import Path
import asyncio
from datetime import datetime
from contextlib import asynccontextmanager
from typing import List, Optional

from . import jsonx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import ASGIApp, Receive, Scope, Send

from . import botlane, scorelive   # botlane (#899): a crawler's builds go to the low queue
from . import alertapi, commodities, feedback, indices, intraday, leadership_api, notify, ownership_insights, premium, prism, provider_end, renames
from .aliases import SYMBOL_ALIASES
from . import results as results_api
from . import prism_screen
from . import section_batch   # S6 (task #666): several stored sections of one company in one call
from . import peer_scores   # task #502: the peers section carries its figures and Prism scores
from . import isin as isin_mod
from . import company_names   # task #657: the full names of companies the provider cut at 35 characters
from .screener import api as screener_api
from .screener import qapi as screener_qapi
from .advanced import api as advanced_api
from . import compare as compare_api
from . import etf as etf_api
from . import mf as mf_api
from .mfscreen import api as mf_screen_api
from . import mf_insights
from . import sip_pulse
from .mfscore import api as mf_score_api
from .mfscore import upgrade_api as mf_score_upgrade
from .mfscore import admin as mf_score_admin
from . import graphviews as graphviews_api
from . import forum as forum_api
from . import page_feedback as page_feedback_api
from . import ai_feedback as ai_feedback_api   # task #366
from . import dcf as dcf_api
from . import logos as logos_api
from . import amfi_import as amfi_import_api
from . import fund_files as fund_files_api
from . import search as search_api
from . import ext_api
from . import macro as macro_api
from . import clienterrors as clienterrors_api
from . import visits as visits_api
from . import vitals as vitals_api
from . import errortrack
from . import markets as markets_api
from . import flows as flows_api
from . import flows_sectors   # task #562: NSDL's fortnightly FPI flows by sector
from . import fundjobs, sysctl, wake
from . import options as options_api
from .auth import routes as auth_routes
from .mcp import server as mcp_server
from .auth.entitlements import RETIRED_SECTIONS, has, redact_section, redact_universe, strip_retired_score, varies_by_plan, sees_all
from .auth.mailer import ConsoleMailer, ResendMailer
from .auth.service import cookie_name, current
from .modelguard import ModelGuardMiddleware
from .config import Settings, get_settings
from .siteproxy import register_catch_all, register_stock_admin
from .web import mount_frontend
from .security import RateLimiter, SecurityHeadersMiddleware, client_ip
from .head_like_get import HeadLikeGet
from .finedge import ESSENTIAL_KEYS
from .snapshot import PRICE_SECTIONS, SECTIONS, SNAPSHOT_VERSION
from .store import Store, code_version, refused_key
from .background import etag_matches, spawn
from . import ready as ready_mod

# The module's logger for the route handlers inside create_app (23 Dec 2026): the price route's two candle fallbacks called log.exception, but
# `log` was only defined inside install_error_handlers, so the fallback itself raised NameError (a 500).
log = logging.getLogger("finlit.api")
SYMBOL = re.compile(r"^[A-Z0-9&_.\-]{1,24}$")
FIN_BATCH_MAX = 150     # task #660 (A1c): companies per /api/batch/stocks/financials call (a portfolio and its watchlists)
CACHE_STOCK = "public, max-age=60, stale-while-revalidate=600"
CACHE_INDEX = "public, max-age=300, stale-while-revalidate=86400"
PUBLIC_SECTIONS = set(SECTIONS) - {"price"}  # full daily history only via ranges
UNLIMITED_PATHS = ("/api/health", "/api/ping")
# Task #283 PR C: what a retired route answers (410): FinLit Prism is FinLit's only company score.
RETIRED_SCORE = {"status": "retired", "detail": "This score has been retired. FinLit Prism is FinLit's only company score.", "see": "/api/prism/history"}
LIMITED_PREFIX = "/api/"   # website files (scripts, styles, images) are not counted: one page load fetches dozens, and many mobile users share one IP
MAX_BODY = 64 * 1024  # every request body in this API is small JSON
UPLOAD_PREFIXES = ("/api/content/admin/upload", "/api/portfolio/admin/upload")  # forwarded to the site backend, which caps files at 15 MB
MAX_UPLOAD_BODY = 16 * 1024 * 1024
IMPORT_PREFIX = "/api/me/mf-portfolio/import-"   # a member's fund statement, read in the browser and sent as rows (up to 2,000 of them)
MAX_IMPORT_BODY = 2 * 1024 * 1024
# Task #281 round 7: an administrator's file uploads (AMFI's TER workbook, a fund house's monthly portfolio file) are sent as base64 inside JSON. Only a POST
# that carries a session cookie gets the room; the routes themselves are admin-only (admin_ctx) and check the file's type from its bytes.
ADMIN_FILE_PREFIXES = ("/api/admin/amfi/", "/api/admin/fund-files")
MAX_ADMIN_FILE_BODY = 36 * 1024 * 1024
LOGO_MANUAL_PATH = "/api/logos/admin/manual"
MAX_LOGO_BODY = 192 * 1024   # logos.ManualLogoIn: a file of at most 128 KB, as base64 in JSON
OFFLOAD_RESULTS_PREFIX = "/api/world/offload/results/"   # Global Desk Part 24: a runner's signed results (gzip JSON); the route checks the signature
MAX_OFFLOAD_BODY = 8 * 1024 * 1024
META_HOOK_PATH = "/api/webhooks/whatsapp"
MAX_META_HOOK_BODY = 3 * 1024 * 1024
MAX_META_HOOK_CALLS = 6000   # a minute, for each address
CACHE_PRIVATE = "private, no-cache"  # the browser keeps a copy but asks (cheap 304) every time, so a new plan shows at once


class HealthSafeTrustedHost(TrustedHostMiddleware):
    """Host check for everything except the platform's liveness probes, which may arrive with an internal Host header."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] == "http" and scope["path"].startswith(UNLIMITED_PATHS):
            return await self.app(scope, receive, send)
        await super().__call__(scope, receive, send)


class RateLimitMiddleware:
    """Per-client request budget for every API route (health checks excluded). Website files are not counted."""

    def __init__(self, app: ASGIApp, settings: Settings):
        self.app, self.settings = app, settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or not scope["path"].startswith(LIMITED_PREFIX) or scope["path"].startswith(UNLIMITED_PATHS) or scope["method"] == "OPTIONS":
            return await self.app(scope, receive, send)
        state = scope["app"].state
        ip = client_ip(scope, self.settings.client_ip_header)
        scope.setdefault("state", {})["client_ip"] = ip
        logo = scope["path"].startswith("/api/logos/")   # a search shows up to 40 logos at once; they get their own, larger budget
        # task #927: the parts of an offer document open in the reader are counted on their own, so reading one never uses up the page's other calls
        doc = scope["path"].startswith("/api/ipo-docs/") and scope["path"].endswith("/file")
        if scope["path"] == META_HOOK_PATH:   # task #958: Meta sends up to three events for each WhatsApp message, from a few addresses; a STOP among them must not wait
            allowed, retry = await state.limiter.hit("metahook", ip, MAX_META_HOOK_CALLS, 60)
        else:
            allowed, retry = await state.limiter.hit("logo" if logo else "ipodoc" if doc else "api", ip, self.settings.rate_limit_per_minute * (4 if logo else 1), 60)
        if not allowed:
            response = JSONResponse({"status": "rate_limited", "detail": "Too many requests. Please slow down."},
                                    status_code=429, headers={"Retry-After": str(retry), "Cache-Control": "no-store"})
            return await response(scope, receive, send)
        await self.app(scope, receive, send)


class BodyLimitMiddleware:
    """Reject oversized request bodies before they are parsed (declared length first, then bytes actually received)."""

    def __init__(self, app: ASGIApp, limit: int = MAX_BODY):
        self.app, self.limit = app, limit

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope["method"] == "OPTIONS":   # GET and HEAD too: a body sent with them would otherwise be read (and forwarded) in full
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        declared = headers.get(b"content-length")
        upload = scope.get("path", "").startswith(UPLOAD_PREFIXES) and headers.get(b"authorization", b"").strip().lower().startswith(b"bearer ")
        limit = MAX_UPLOAD_BODY if upload else MAX_IMPORT_BODY if scope.get("path", "").startswith(IMPORT_PREFIX) and scope["method"] == "POST" else self.limit   # the large allowance only for a request that carries a CMS token, or a member's fund-statement rows (the route needs a signed-in session and rate limits)
        if scope["method"] == "POST" and scope.get("path", "").startswith(ADMIN_FILE_PREFIXES) and headers.get(b"cookie"):
            limit = MAX_ADMIN_FILE_BODY
        elif scope["method"] == "POST" and scope.get("path", "") == LOGO_MANUAL_PATH and headers.get(b"cookie"):
            limit = MAX_LOGO_BODY   # an administrator's hand-set logo: a 128 KB image is about 175 KB as base64, over the 64 KB JSON cap
        elif scope["method"] == "POST" and scope.get("path", "").startswith(OFFLOAD_RESULTS_PREFIX) and headers.get(b"x-offload-signature"):
            limit = MAX_OFFLOAD_BODY   # Part 24: an offloaded run's results; the route refuses an unsigned or out-of-window post before reading it
        elif scope["method"] == "POST" and scope.get("path", "") == META_HOOK_PATH and headers.get(b"x-hub-signature-256"):
            limit = MAX_META_HOOK_BODY   # task #958: Meta can put up to 1,000 delivery events in one call; the route checks the signature
        too_big = JSONResponse({"status": "too_large", "detail": "Request is too large."}, status_code=413,
                               headers={"Cache-Control": "no-store"})
        if declared and declared.isdigit() and int(declared) > limit:
            return await too_big(scope, receive, send)
        seen = 0

        async def counted():
            nonlocal seen
            message = await receive()
            if message["type"] == "http.request":
                seen += len(message.get("body", b""))
                if seen > limit:
                    raise _TooLarge()
            return message

        try:
            await self.app(scope, counted, send)
        except _TooLarge:
            await too_big(scope, receive, send)


class _TooLarge(Exception):
    pass


def install_error_handlers(app: FastAPI) -> None:
    """Failures a visitor can cause or wait out get a clear answer instead of a bare 500."""
    import asyncpg
    import redis.asyncio as aioredis
    from fastapi.exceptions import RequestValidationError
    log = logging.getLogger("finlit.api")
    busy = {"status": "busy", "detail": "The site is busy for a moment. Please try again."}

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, exc: RequestValidationError):
        # Same shape as FastAPI's own answer, without echoing what was sent (a password typed into a form must not come back in an error).
        errors = [{k: v for k, v in e.items() if k in ("type", "loc", "msg")} for e in exc.errors()]
        return JSONResponse({"detail": errors}, status_code=422, headers={"Cache-Control": "no-store"})

    for exc_type in wake.db_down_errors():   # quota exceeded (InsufficientResourcesError), too many connections, database starting up or unreachable
        @app.exception_handler(exc_type)
        async def database_down(request: Request, exc: Exception):
            log.warning("%s %s: database refused or lost the connection (%s), answered 503", request.method, request.url.path, type(exc).__name__)
            request.scope[errortrack.SCOPE_NOTE] = type(exc).__name__   # task #672: the 503 is counted in "errors today" by its cause
            return JSONResponse({"status": "db_unavailable", "detail": wake.DB_DOWN_MESSAGE}, status_code=503,
                                headers={"Cache-Control": "no-store", "Retry-After": "60"})

    @app.exception_handler(aioredis.RedisError)
    @app.exception_handler(asyncio.TimeoutError)
    async def unavailable(request: Request, exc: Exception):
        log.warning("%s %s: %s, answered 503", request.method, request.url.path, type(exc).__name__)
        request.scope[errortrack.SCOPE_NOTE] = type(exc).__name__   # task #672: the 503 is counted in "errors today" by its cause
        return JSONResponse(busy, status_code=503, headers={"Cache-Control": "no-store", "Retry-After": "5"})

    @app.exception_handler(asyncpg.exceptions.DataError)
    async def bad_value(request: Request, exc: Exception):   # e.g. a NUL byte or an out-of-range number in a query parameter
        return JSONResponse({"status": "bad_request", "detail": "That request has a value we cannot read."}, status_code=400, headers={"Cache-Control": "no-store"})


UNIVERSE_FRESH_S = 180      # the screener list is rebuilt when a request finds it older than this (in the background: see `universe`)
UNIVERSE_KEEP_S = 1800      # an unused copy goes after half an hour: the next visitor then waits for a build
UNIVERSE_LOCK_S = 120       # one background rebuild per access level at a time
# Task #929 (1 Jan 2027, evening): a Gold member's list answered 503 three times out of three after 10 to 12 s. That level's copy is asked for only by
# members, so it was gone after a quiet half-hour; the build then ran against the website's own 10 s limit for one read, was cut off on a busy server,
# kept nothing, and every next ask began again. Now nobody waits long, and a build that was started is finished and kept:
UNIVERSE_QUERY_S = 60       # the build's two long reads may take this long: one build a level runs at a time and no visitor is held by it
UNIVERSE_WAIT_S = 15        # a visitor with no copy at all to show waits this long for the build, then is told the site is busy
UNIVERSE_WAIT_LAST_S = 4    # ... and this long when the last copy is there to be shown instead
UNIVERSE_LAST_S = 12 * 3600 # the last copy of each level (the compressed bytes only, about 0.7 MB), shown while a new one is being built
UNIVERSE_ROWS_MAX = 2500    # companies in one ask of /api/screener/rows
UNIVERSE_GZIP_LEVEL = 6     # compressed once per build (the GZip middleware uses 5 per answer)


class UniverseRowsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbols: List[str] = Field(min_length=1, max_length=UNIVERSE_ROWS_MAX)


def accepts_gzip(header: Optional[str]) -> bool:
    """Whether an Accept-Encoding header takes gzip (an explicit q=0 refuses it)."""
    for part in (header or "").lower().split(","):
        name, _, params = part.strip().partition(";")
        if name.strip() in ("gzip", "*"):
            q = params.replace(" ", "")
            return not (q.startswith("q=0") and q.strip("q=0.") == "")
    return False


def _universe_head(rows: list, light: list, isins: Optional[dict] = None, moves: Optional[dict] = None) -> tuple:
    """The screener list's scored set, score date, all rows and the screener's own count (runs in a worker thread: build_universe)."""
    from .looplag import off_loop
    off_loop("screener universe head")
    scored = {r["symbol"] for r in rows if r.get("overall") is not None}
    stamps = [r["updated_at"] for r in rows if r.get("overall") is not None and hasattr(r.get("updated_at"), "date")]
    as_of = max(stamps).date().isoformat() if stamps else None     # when the newest score in this list was computed
    from .screener.data import twins
    # task #542 (M70): the screener's own count (a BSE code row of a company also listed on NSE is one company), for every page; the twin row stays
    # in the list for pages that look a code up. Task #789: a share ISIN under two symbols is one company too, and each twin row now says which
    # row stands for its company (`twin_of`), so a page that adds the list up counts each company once
    rows = rows + light
    tw = twins(rows, isins, moves)        # task #933: an old symbol by the pages' own rule (renames.py) first
    if tw:
        rows = [dict(r, twin_of=tw[id(r)]) if id(r) in tw else r for r in rows]
    listed = len(rows) - len(tw)
    return scored, as_of, rows, listed


def _universe_prism(cards: list, coverage: list, listed: int, level: str) -> tuple:
    """FinLit Prism's fields per company and the 'rated X of Y' counts (runs in a worker thread: build_universe)."""
    from .looplag import off_loop
    off_loop("screener universe prism")
    stored = prism_screen.cards(cards)
    cover = prism_screen.coverage(coverage, listed)
    cover["as_of"] = max((v["prism_at"] for v in stored.values() if v.get("prism_at")), default=None) if level == "gold" else None
    cover["tech_as_of"] = max((v["prism_tech_at"] for v in stored.values() if v.get("prism_tech_at")), default=None) if level == "gold" else None   # newest bar date the technical columns hold
    cover["per_night"] = prism.widen_per_night()
    return stored, cover


def _universe_body(rows, isins, nse, cls, stored, prism_read, lead, scored, level, showcase, as_of, cover, listed, zipped=True) -> tuple:
    """The screener list's rows shaped for one access level, as JSON bytes, their ETag and the gzip copy (runs in a worker thread: build_universe)."""
    from .looplag import off_loop
    off_loop("screener universe body")
    out = []
    for r in rows:
        r = {k: v for k, v in r.items() if k not in ("statement", "model", "updated_at")}
        r["isin"] = isins.get(r["symbol"])
        sec, ind = nse.get(r["symbol"], (None, None))
        r["nse_sector"], r["nse_industry"] = sec or None, ind or None
        cm, cs, ci = cls.get(r["symbol"], (None, None, None))
        r["cls_macro"], r["cls_sector"], r["cls_industry"] = cm or None, cs or None, ci or None     # task #258: the three NSE levels (null: not classified)
        r.update(stored.get(r["symbol"]) or prism_screen.blank("none" if prism_read else "error"))   # task #621 (rework): unread is not "not rated yet"
        ld = lead.get(r["symbol"])
        if ld:
            r["lead"] = ld["label"]
            r["lead_line"] = f"{ld['rank']} of {ld['ranked']} {ld['group_short'] or ''} peers".replace("  ", " ") if ld["rank"] and ld["ranked"] else None
        r["scored"] = r["symbol"] in scored        # decided before a plan's redaction removes the score, so the page can say how many are scored
        for k, v in list(r.items()):
            if hasattr(v, "isoformat"):
                r[k] = v.isoformat()    # scored_at: when the score was last worked out
            elif v is not None and not isinstance(v, (int, str, bool, float)):
                r[k] = float(v)
            if isinstance(r[k], float):
                r[k] = round(r[k], 2)   # two decimals is all any list shows; it roughly halves the download
        out.append(r)
    out = redact_universe(out, level, showcase)
    body = jsonx.dumps({"rows": out, "as_of": as_of, "prism": cover, "listed": listed})
    etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
    # 11 Dec 2026 (the status page's "Stock screener data" check): the list is about 5 MB of JSON, and every answer used to be compressed again by the
    # GZip middleware (0.3 to 3 s of CPU on the small server, more while the jobs ran). It is now compressed once here, in a thread, and served as is.
    gz = gzip.compress(body, UNIVERSE_GZIP_LEVEL) if zipped else None
    return body, etag, gz


async def single_flight(flights: dict, key: str, start):
    """One build per key at a time: a caller that arrives while one runs waits for it instead of starting another. `start` makes the coroutine.
    22 Dec 2026 (memory headroom): the entry is dropped the moment the build ends (success or failure), so the process does not keep its result:
    the screener universe's whole list (about 5 MB of JSON per level) stayed in memory for ever, though Redis keeps the copy that serves.
    Callers already waiting hold their own reference; a cancelled caller never cancels the shared build (shield). Tested: tests/test_universe_flight.py."""
    flight = flights.get(key)
    if flight is None or flight.done():
        flight = flights[key] = asyncio.ensure_future(start())

        def release(f, key=key):
            if flights.get(key) is f:
                flights.pop(key, None)
            if not f.cancelled() and f.exception() is not None:      # its callers may all have stopped waiting (task #929): said here, once
                log.warning("the shared build %s failed: %s", key, type(f.exception()).__name__)
        flight.add_done_callback(release)
    return await asyncio.shield(flight)


def create_app(settings: Optional[Settings] = None, store: Optional[Store] = None) -> FastAPI:
    settings = settings or get_settings()
    problems = settings.validate()
    if problems:
        raise RuntimeError("Unsafe production configuration: " + "; ".join(problems))

    universe_flights: dict = {}   # level -> the build in progress: concurrent first visitors share ONE build (single flight)

    async def build_universe(level: str):
        """Build the screener list for one access level and keep it in Redis: fresh for UNIVERSE_FRESH_S, kept UNIVERSE_KEEP_S (see `universe`).
        One build per level at a time in this process: a caller that arrives while one runs waits for it instead of starting another."""
        return await single_flight(universe_flights, level, lambda: _build_universe(level))   # the finished build is not kept (22 Dec 2026)

    async def _build_universe(level: str):
        body, etag, gz, prism_read = await _universe_made(level)
        try:
            # task #621 (rework): a copy built while the Prism ratings could not be read counts as stale at once, so the next request rebuilds it
            built = f"{time.time():.0f}" if prism_read else "0"
            await app.state.store.redis.hset(f"universe:{level}", mapping={"body": body, "gz": gz, "etag": etag, "built": built})
            await app.state.store.redis.expire(f"universe:{level}", UNIVERSE_KEEP_S)
            if prism_read:
                await app.state.store.redis.hset(f"universe:{level}:last", mapping={"gz": gz, "etag": etag})
                await app.state.store.redis.expire(f"universe:{level}:last", UNIVERSE_LAST_S)
        except Exception:
            pass
        return body, etag

    async def _universe_made(level: str, only: Optional[list] = None) -> tuple:
        """(JSON bytes, ETag, gzip copy, whether the Prism ratings were read) for one access level: every company, or `only` these symbols. Both go through
        the same rows, the same shaping and the same plan rules (redact_universe), so a company reads the same in either."""
        wait = UNIVERSE_QUERY_S if only is None else None
        rows = await app.state.store.screener_rows(symbols=only, timeout=wait)
        light = await app.state.store.light_rows(only, timeout=wait)      # every listed company, so the screener counts all of them (unscored ones carry no figures but their price)
        # 11 Dec 2026 (website-wide stalls): the list's Python work (about 5,800 rows shaped, the 5 MB of JSON written and compressed) runs in a
        # worker thread; only the database and Redis reads stay on the event loop. The bytes are the same as before.
        isins = await isin_mod.symbol_isins(app)       # task #183: every row carries the company's share ISIN; task #789: one row per ISIN
        moves = {old: m.now for old, m in (await renames.held(app)).items()}
        scored, as_of, rows, listed = await asyncio.to_thread(_universe_head, rows, light, isins, moves)
        # task #789: a listing that no longer trades stays for code look-ups, marked `not_trading` (since when) and off the company count; a
        # rights entitlement is not a company
        from .screener import trading
        rows, off = trading.mark(rows, await trading.not_trading(app.state.store.pool))
        listed -= off
        showcase = set(settings.showcase_symbols)
        prism_read = True
        try:    # FinLit Prism: one small query (rating columns and the card, never the report); a plan below Gold only reads the showcase companies
            cards = await app.state.store.prism_cards(only if level == "gold" else sorted(showcase))
            coverage = await app.state.store.prism_coverage()
            stored, cover = await asyncio.to_thread(_universe_prism, cards, coverage, listed, level)
        except Exception:
            logging.getLogger("finlit.api").exception("screener universe: Prism ratings not read")
            stored, cover, prism_read = {}, None, False
        lead: dict = {}
        if level == "gold":    # Leader / In line / Laggard after the name on the Advanced screener (task #64, V-5), only while the label is switched on for everyone
            try:
                if await leadership_api.public_now(app.state.store):
                    async with app.state.store.pool.acquire() as conn:
                        lead = {x["symbol"]: dict(x) for x in await conn.fetch(   # task #409: the weekly record's label (written into leadership), never replaced on read
                        "SELECT symbol, label, raw_label, rel52, rank, ranked, group_short FROM leadership WHERE label IS NOT NULL")}
            except Exception:
                logging.getLogger("finlit.api").exception("screener universe: leadership labels not read")
        nse: dict = {}
        try:      # task #64, 14 Nov N-28 / N-34: NSE's sector and industry for each company (the 12 sectors and 59 industries the Stock screener filters on)
            from .screener.data import get_table
            t = await get_table(app.state.store)
            from .screener.data import nse_pairs
            nse = await asyncio.to_thread(nse_pairs, t)
        except Exception:
            logging.getLogger("finlit.api").exception("screener universe: NSE sectors not read")
        cls: dict = {}
        try:      # task #258 (20 Nov handoff, SHARED §1): NSE's macro sector (12), sector (22) and industry (59) for each company, from the stored classification (task #192)
            async with app.state.store.pool.acquire() as conn:
                cls = {x["symbol"]: (x["macro_sector"], x["sector"], x["industry"]) for x in await conn.fetch("SELECT symbol, macro_sector, sector, industry FROM company_classification")}
        except Exception:
            logging.getLogger("finlit.api").exception("screener universe: NSE classification not read")
        if only is not None:      # counts of the whole list would be wrong for a part of it: they are left out
            cover = listed = None
        body, etag, gz = await asyncio.to_thread(_universe_body, rows, isins, nse, cls, stored, prism_read, lead, scored, level, showcase, as_of, cover, listed, only is None)
        return body, etag, gz, prism_read

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.readiness = ready_mod.Readiness()   # /api/ping?ready=1 answers 503 until the start-up warm-up is done (at most READY_MAX_S)
        from .store import WEB_IDLE_S, IDLE_CONNECTION_SECONDS, keep_warm, serverless_host
        warm_db = not serverless_host(settings.database_url) and os.environ.get("WEB_DB_WARM", "1") != "0"   # 18 Dec 2026: see store.py, 'The website's database connections'
        app.state.store = store or await Store.connect(settings, acquire_timeout=5, patient=True, idle_seconds=WEB_IDLE_S if warm_db else IDLE_CONNECTION_SECONDS)
        from .hotcache import CACHE
        CACHE.clear()   # answers kept by an earlier start (another database in the tests) are never served
        from . import dataplatform
        dataplatform.set_pool(app.state.store.pool)   # Part 13: the stored copy (frozen) and the shadow results use the API's pool
        app.state.limiter = RateLimiter(app.state.store.redis)
        app.state.settings = settings
        if settings.mail_mode == "resend" and settings.resend_api_key:
            app.state.mailer = ResendMailer(settings.resend_api_key, settings.mail_from)
        else:
            app.state.mailer = ConsoleMailer(app.state.store.pool)
        warm = asyncio.create_task(premium.warmer(app)) if settings.site_api_url and settings.cms_jwt_secret else None   # provider and site-API calls only: no Postgres

        async def keep_lists_warm():
            """Search list and screener list are built once at start, so the first visitor does not wait for them. Not repeated on a timer: that would keep the free database awake all day."""
            try:
                await app.state.store.search_index()
                for level in ("basic", "silver", "gold"):     # gold: task #929, a member was always the one who waited for it
                    await build_universe(level)
                from .screener.data import get_table
                await get_table(app.state.store)
                if settings.finedge_api_key or settings.finedge_mode == "fixtures":
                    await indices.warm(app)
            except Exception:
                logging.getLogger("finlit.api").exception("list warm-up failed")

        async def start_warm_ups():
            """Only when a visitor was on the site in the last 15 minutes (a restart during use). A cold start with nobody here must not wake the metered
            database: the first visitor builds these lists, and every list is cached in Redis for the next one.
            11 Dec 2026: then what the first visitors and the uptime checks ask is asked once here (ready.py), before this process reports ready."""
            if await wake.visitor_active(app.state.store.redis):
                await keep_lists_warm()
                if store is None and os.environ.get("WARM_PATHS", "1") == "1":
                    try:
                        today = results_api.today_ist()
                        host = ready_mod.warm_host(settings.allowed_hosts)
                        await ready_mod.warm_paths(app, host)
                        # the calendar's quarters are built first and waited for: asked at once, the address gives up after 12 s (503) and this process
                        # said it was ready with the quarter still being built, so the first visitors got that 503 too (22 on 23 Dec 2026)
                        if await results_api.warm_calendar(app.state.store, ready_mod.calendar_ranges(today)):
                            await ready_mod.warm_paths(app, host, ready_mod.calendar_paths(today))
                    except Exception:
                        logging.getLogger("finlit.api").exception("page warm-up failed")
            else:
                logging.getLogger("finlit.api").info("list warm-up skipped: no visitor in the last 15 minutes")

        gc_tasks: list = []
        if store is None and os.environ.get("LOOP_WATCH", "1") == "1":
            from . import looplag

            async def warm_then_freeze():
                """11 Dec 2026: once the warm-up is done, what is alive is moved out of the garbage collector's sight (looplag.py, the collector);
                only then does this process report ready (ready.py), so the freeze's full collection never holds a visitor either."""
                try:
                    await start_warm_ups()
                finally:
                    try:
                        looplag.freeze_after_start()
                    finally:
                        app.state.readiness.done()
            looplag.gc_watch_install()
            lists = asyncio.create_task(warm_then_freeze())
            gc_tasks.append(asyncio.create_task(looplag.freeze_maintainer()))
        else:
            async def warm_then_ready():
                try:
                    await start_warm_ups()
                finally:
                    app.state.readiness.done()
            lists = asyncio.create_task(warm_then_ready())
        jobs_watch = None
        if store is None and os.environ.get("JOBS_WATCH", "1") == "1":   # the supervisor cannot report its own death: the web process watches its heartbeat (docs/JOBS.md)
            from .jobs.alerts import watch_supervisor
            jobs_watch = asyncio.create_task(watch_supervisor(app))
        loop_watch = None
        if store is None and os.environ.get("LOOP_WATCH", "1") == "1":   # task #631 PF1: log what holds the event loop for 2 s or more
            from .looplag import LoopWatch
            loop_watch = LoopWatch(redis=app.state.store.redis).start()   # holds of 0.5 s or more are kept for /api/admin/monitoring ("eventLoop")
        app.state.loop_watch = loop_watch
        host_watch = host_alerts = None
        if store is None:   # task #542 rework (18 Dec 2026): the server's memory, swap, CPU and disk waits once a minute, for /api/admin/monitoring ("host")
            from . import hostwatch
            if hostwatch.enabled():
                hostwatch.webmem.watch_root("app.state", app.state)   # what the website holds outside its modules (finlit/webmem.py)
                hostwatch.webmem.watch_heavy()                        # which route first loads numpy, pandas, an AI SDK... (finlit/webmem.py)
                host_watch = asyncio.create_task(hostwatch.run(app.state.store.redis))
                from . import hostalerts   # task #674: one mail to the team when memory or disk runs short, one when it is over
                host_alerts = asyncio.create_task(hostalerts.run(app))
        db_warm = asyncio.create_task(keep_warm(app.state.store.pool)) if store is None and warm_db else None   # sign-in never waits for a new connection
        from . import ai_modes   # task #794 (F2): the AI modes read once a minute; local mode never reaches an outside AI host
        ai_modes.install()
        ai_modes_keep = asyncio.create_task(ai_modes.keep_fresh(app.state.store.pool)) if store is None else None
        from . import modelguard   # task #720: the switch guard_visitor_room, read every 20 seconds
        room_keep = asyncio.create_task(modelguard.keep_room(app.state.store)) if store is None else None
        live_round = None
        if store is None:   # 29 Dec 2026 (for #899): the live price round runs here, not in the jobs container (finlit/quotes_live.py)
            from . import quotes_live
            live_round = asyncio.create_task(quotes_live.keeper(app))
        pages_keep = None
        if store is None and os.environ.get("SECTOR_PAGES_KEEP", "1") == "1":   # task #753 send-back (18 Dec 2026): Sector Pulse / Rotation's model kept ready
            from .sector_api import pages_keeper
            pages_keep = asyncio.create_task(pages_keeper(app))
        yield
        try:      # task #780 (plan F0): the outside calls of the last seconds, written before the website stops
            from .ai import ledger as _ledger
            await _ledger.flush()
            from .ai import pairs as _pairs
            await _pairs.flush()
        except Exception:   # nosec B110 - never blocks a shutdown
            pass
        if live_round:
            live_round.cancel()
        if pages_keep:
            pages_keep.cancel()
        if db_warm:
            db_warm.cancel()
        if ai_modes_keep:
            ai_modes_keep.cancel()
        if room_keep:
            room_keep.cancel()
        if host_watch:
            host_watch.cancel()
        if host_alerts:
            host_alerts.cancel()
        if loop_watch:
            loop_watch.stop()
        lists.cancel()
        for t in gc_tasks:
            t.cancel()
        if jobs_watch:
            jobs_watch.cancel()
        if getattr(app.state, "index_client", None):
            await app.state.index_client.aclose()
        if getattr(app.state, "index_dhan", None):
            await app.state.index_dhan.aclose()
        if getattr(app.state, "options_dhan", None):
            await app.state.options_dhan.aclose()
        if getattr(app.state, "prism_client", None):
            await app.state.prism_client.aclose()
        if getattr(app.state, "prism_dhan", None):
            await app.state.prism_dhan.aclose()
        if getattr(app.state, "quotes_dhan", None):
            await app.state.quotes_dhan.aclose()
        if getattr(app.state, "ipo_docs_http", None):      # task #927: the client the offer documents are passed through
            await app.state.ipo_docs_http.aclose()
        if warm:
            warm.cancel()
        if store is None:
            await app.state.store.close()

    docs = settings.environment == "development"  # no public schema or Swagger UI on any deployed site (staging included)
    app = FastAPI(title="FinLit API", version="0.1.0", lifespan=lifespan,
                  docs_url="/api/docs" if docs else None, redoc_url=None,
                  openapi_url="/api/openapi.json" if docs else None)
    install_error_handlers(app)
    app.state.universe_builds = set()     # background rebuilds of the screener list (see `universe`)
    # Last added runs first: headers wrap everything, then host check, CORS, rate limit, gzip.
    app.add_middleware(GZipMiddleware, minimum_size=1024, compresslevel=5)
    app.add_middleware(HeadLikeGet)   # task #718: HEAD answered like GET (outside GZip, so the headers are GET's)
    app.add_middleware(ModelGuardMiddleware, cookie=cookie_name(settings), header=settings.client_ip_header)
    app.add_middleware(RateLimitMiddleware, settings=settings)
    app.add_middleware(BodyLimitMiddleware)
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["If-None-Match", "Content-Type", "X-CSRF-Token"],
                       expose_headers=["ETag", "Server-Timing", "Retry-After"], allow_credentials=True, max_age=600)
    app.add_middleware(HealthSafeTrustedHost, allowed_hosts=settings.allowed_hosts)
    app.add_middleware(SecurityHeadersMiddleware)
    from .edgecache import SharedCacheGuard
    app.add_middleware(SharedCacheGuard)   # task #673: an answer that sets a cookie, or HTML for a signed-in request, never leaves as `public`
    from .crawlers import CrawlerCount
    app.add_middleware(errortrack.ServerErrors)   # task #672: every answer of 500 or more counted by route and fingerprint ("errors today", errortrack.py)
    app.add_middleware(CrawlerCount)   # task #678: AI and search crawler visits per bot per day (crawlers.py); outside the host check and limits, so refused requests count too
    from .looplag import RequestTag
    app.add_middleware(RequestTag)   # outermost: names the route a held event loop was answering (looplag.py); reads nothing else

    @app.middleware("http")
    async def note_visit(request: Request, call_next):
        """Records that a visitor is here (one cheap Redis write every 20 s), so timers that touch the metered database run only while someone is looking.
        Health checks, keep-alive pings, HEAD requests and static files do not count."""
        path = request.scope.get("path", "")
        if request.method != "HEAD" and path not in UNLIMITED_PATHS and not path.startswith(("/assets/", "/static/", "/demo/")) and "." not in path.rsplit("/", 1)[-1]:
            store = getattr(app.state, "store", None)
            if store is not None:
                await wake.touch_visit(store.redis)
        return await call_next(request)

    @app.middleware("http")
    async def retired_symbols(request: Request, call_next):
        """/api/stocks/TATAMOTORS is answered from TMPV: old links, bookmarks and saved lists keep working after a demerger or a rename. Task #932: so is
        every other old symbol, from the lists finlit/renames.py goes by (the copy at hand: no request waits for it)."""
        parts = request.scope.get("path", "").split("/")
        at = 3 if parts[1:3] == ["api", "stocks"] else 4 if parts[1:4] == ["api", "batch", "stocks"] else 0
        if at and len(parts) > at:
            sym = parts[at].upper()
            move = renames.at_hand(app).get(sym)
            now = SYMBOL_ALIASES.get(sym) or (move.now if move else None)
            if now:
                parts[at] = now
                request.scope["path"] = "/".join(parts)
        return await call_next(request)

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):  # never leak internals
        return JSONResponse({"status": "error", "detail": "Something went wrong."}, status_code=500,
                            headers={"Cache-Control": "no-store"})

    def cached(request: Request, body: bytes, etag: str, cache: str, started: float) -> Response:
        timing = f"app;dur={(time.perf_counter() - started) * 1000:.2f}"
        headers = {"ETag": etag, "Cache-Control": cache, "Server-Timing": timing}
        if etag_matches(request.headers.get("if-none-match"), etag):
            return Response(status_code=304, headers=headers)
        return Response(content=body, media_type="application/json", headers=headers)

    async def wait_for_build(symbol: str, statement: str, budget: float) -> str:
        """Waits (up to `budget` seconds) for the worker to finish the report this visitor is waiting on: "ready", "failed" (the provider did not answer or the
        data was refused: the worker leaves a note) or "waiting" (still being built). Redis only: no database call per look."""
        redis, pending = app.state.store.redis, f"pending:{symbol}:{statement}"
        deadline = time.monotonic() + max(0.0, budget)
        while True:
            try:
                busy = await redis.exists(pending)
            except Exception:
                return "waiting"
            if not busy:
                try:
                    note = await redis.get(f"ingest:fail:{symbol}:{statement}")
                    if not note: return "ready"
                    return "rejected" if (note.decode() if isinstance(note, bytes) else str(note)) == "rejected" else "failed"   # "rejected": built, then refused by our own accuracy checks
                except Exception:
                    return "ready"
            if time.monotonic() >= deadline:
                return "waiting"
            await asyncio.sleep(0.25)

    async def progress_of(symbol: str, statement: str) -> dict:
        """What the page shows while it waits: the company's name and how many of the key parts have arrived (the worker counts them in Redis)."""
        store: Store = app.state.store
        out: dict = {"total": len(ESSENTIAL_KEYS), "done": 0}
        try:
            row = await store.company(symbol)
            if row:
                out["company"] = {"name": row["name"], "sector": row["sector"] if "sector" in row.keys() else None}
            out["done"] = min(len(ESSENTIAL_KEYS), int(await store.redis.get(f"ingest:progress:{symbol}:{statement}") or 0))
        except Exception:   # nosec B110 - the hint is optional
            pass
        return out

    async def queued_reply(symbol: str, statement: str, detail: str = "Preparing this stock's report.") -> JSONResponse:
        return JSONResponse({"status": "queued", "symbol": symbol, "detail": detail, **await progress_of(symbol, statement)},
                            status_code=202, headers={"Retry-After": "1", "Cache-Control": "no-store"})

    async def after_wait(request: Request, symbol: str, statement: str, name: str, state: str) -> Response:
        """The wait is over: the stored report (the same request answers with the page, no second round trip), or what happened instead."""
        if state == "ready":
            hit = await app.state.store.get_section(symbol, statement, name)
            if hit is not None:
                return await serve_hit(request, symbol, statement, name, hit, time.perf_counter())
        elif state == "rejected":
            return JSONResponse({"status": "build_rejected", "symbol": symbol, "detail": "We built this report but it did not pass our own accuracy checks, so we are not showing it rather than show a number we cannot stand behind. The provider answered; nothing is wrong with your connection."},
                                status_code=503, headers={"Retry-After": "3600", "Cache-Control": "no-store"})
        elif state == "failed":
            return JSONResponse({"status": "build_failed", "symbol": symbol, "detail": "We could not build this report right now: the data provider did not answer. Please try again in a minute."},
                                status_code=503, headers={"Retry-After": "30", "Cache-Control": "no-store"})
        return await queued_reply(symbol, statement)

    async def queue_refusal(request: Request, store: Store):
        """Task #916: whether a new first build may start now; None when it may, else a function that makes the 429 answer for a symbol.
        The only limit is the total cap, and it counts only the companies visitors wait for (store.visitor_queue_length; refreshes have their own lane).
        There is no per-visitor hourly allowance (the owner, 22 Dec 2026: no hourly limit of any kind): before, the waiting page's own retries each
        counted against 30 new companies an hour and locked the visitor out of every unstored company. The per-minute request budget
        (RateLimitMiddleware) still applies to every API call, as before."""
        if await store.visitor_queue_length() >= settings.queue_max_pending:
            return lambda symbol: JSONResponse(
                {"status": "busy", "symbol": symbol, "retryAfter": 15, "detail": "Many reports are being prepared right now. This page asks again by itself; nothing is lost by waiting."},
                status_code=429, headers={"Retry-After": "15", "Cache-Control": "no-store"})
        return None
    app.state.queue_refusal = queue_refusal

    async def missing(request: Request, symbol: str, statement: str, name: str = "summary") -> Response:
        store: Store = app.state.store
        if name != "summary" and await store.get_section(symbol, statement, "summary") is not None:
            # The report is stored (key numbers first) and this block is still being fetched: nothing is queued again, the page asks again in a moment.
            return await queued_reply(symbol, statement, "This part of the report is still loading.")
        if await store.company(symbol):
            try:      # refused by our accuracy checks within the last hours, by this same code version: say so at once, no rebuild (worker.REFUSED_HOLD_S)
                held = await store.redis.get(refused_key(symbol, statement))
                if held is not None and (held.decode() if isinstance(held, bytes) else str(held)) == code_version():
                    return await after_wait(request, symbol, statement, name, "rejected")
            except Exception:   # nosec B110 - Redis trouble: the normal build path below
                pass
            if botlane.current() is not None:
                # #899: a crawler's ask is queued on the low pre-warm queue (Store.enqueue) and answered at once: no "pending" mark (a visitor who
                # comes next is not left waiting on it), no wait for the build, and its builds never stand the bulk jobs aside.
                await store.enqueue(symbol, statement)
                return await queued_reply(symbol, statement)
            # Each new stock costs ~21 upstream calls: capped in total (task #916: no per-visitor hourly limit).
            # Already being prepared: the page asks every few seconds while it waits, and those asks must not use up the visitor's allowance.
            pending = f"pending:{symbol.upper()}:{statement}"
            try:
                first = bool(await store.redis.set(pending, 1, nx=True, ex=300))
            except Exception:
                first = True
            if not first:
                return await after_wait(request, symbol, statement, name, await wait_for_build(symbol, statement, settings.ondemand_wait_seconds))
            refusal = await queue_refusal(request, store)
            if refusal is not None:
                try:
                    await store.redis.delete(pending)
                except Exception:   # nosec B110
                    pass
                return refusal(symbol)
            try:
                await store.redis.delete(f"ingest:fail:{symbol.upper()}:{statement}")
            except Exception:   # nosec B110
                pass
            await store.enqueue(symbol, statement)
            # The worker builds the key numbers first; this request waits for them (a short budget) and answers with the real page, so a report that
            # takes a few seconds opens without the "preparing" page at all. Past the budget the page polls (1 s, then 2 s).
            return await after_wait(request, symbol, statement, name, await wait_for_build(symbol, statement, settings.ondemand_wait_seconds))
        return JSONResponse({"status": "not_found", "symbol": symbol}, status_code=404, headers={"Cache-Control": "public, max-age=300"})

    if settings.site_api_url:
        register_stock_admin(app, settings.site_api_url)  # must come before the /api/stocks/{symbol}/{section} routes
    app.include_router(__import__("finlit.ipogmp", fromlist=["router"]).router)   # /api/ipos/gmp-record: GMP against the actual listing (IPO calendar)
    app.include_router(__import__("finlit.ipoapi", fromlist=["router"]).router)   # /api/ipos/history and /api/ipos/record/{id}: all IPOs and the IPO report
    app.include_router(__import__("finlit.ipodocs.api", fromlist=["router"]).router)   # /api/ipo-docs: offer documents (DRHP, RHP, prospectus), links only, the PDF streamed (task #927)
    app.include_router(__import__("finlit.dealsapi", fromlist=["router"]).router)   # /api/deals*: bulk, block and short-selling deals (IPO page, Deals view)
    app.include_router(__import__("finlit.brief.api", fromlist=["router"]).router)   # /api/me/brief: the member's own morning briefs (task #831, D10)
    app.include_router(__import__("finlit.altdata.api", fromlist=["router"]).router)   # /api/alt-data*: official alternate data by month (task #826, A9)
    app.include_router(__import__("finlit.tradepolicy.api", fromlist=["router"]).router)   # /api/trade-policy*: official trade-policy notices (task #884, A8)
    app.include_router(__import__("finlit.insider.api", fromlist=["router"]).router)   # /api/insider*: insider (Form C) and SAST trades as filed (task #820, A10)
    app.include_router(__import__("finlit.filings_desk", fromlist=["router"]).router)   # /api/filings/desk and /items: the News & filings page's one list of facets (task #752)
    app.include_router(intraday.router)   # /api/stocks/{symbol}/intraday: also before the /api/stocks/{symbol}/{section} route
    app.include_router(__import__("finlit.learn.api", fromlist=["router"]).router)   # /api/learn/*: FinLit Learn docs, Phase 1 (task #640; switch learn_docs)
    app.include_router(__import__("finlit.screener.trading_api", fromlist=["admin"]).admin)   # /api/admin/screener/not-trading (task #789)
    app.include_router(__import__("finlit.learn.api", fromlist=["admin"]).admin)   # /api/admin/learn/versions: section versions and deep-report figures (task #764)
    app.include_router(__import__("finlit.unlisted.api", fromlist=["router"]).router)   # /api/unlisted/*: unlisted companies and their reported figures (task #806, FinLit AI A12b)
    app.include_router(__import__("finlit.learn.timemachine", fromlist=["router"]).router)   # /api/learn/versions, /as-of, /changes: the time machine (task #813, D6)
    app.include_router(__import__("finlit.learn.autowrite.api", fromlist=["admin"]).admin)   # /api/admin/learn/deep-auto: the pipeline's deep reports (task #862)
    app.include_router(__import__("finlit.brokerlink", fromlist=["router"]).router)   # /api/me/broker/*: broker import, read-only (task #816, FinLit AI D14; switch broker_link)
    app.include_router(__import__("finlit.ask.learning", fromlist=["admin"]).admin)   # /api/admin/ai/learning: the learning loop's counts (task #821, FinLit AI D9)
    _kpis = __import__("finlit.ask.kpis", fromlist=["router"])
    app.include_router(_kpis.router)   # /api/kpis/company/{symbol}, /api/kpis/industry/{key}: industry KPIs from filings (task #763, FinLit AI A2)
    app.include_router(_kpis.admin)    # /api/admin/kpis/coverage: what the doc-kpis job has read (Console)
    _kpireg = __import__("finlit.kpireg.service", fromlist=["router"])
    app.include_router(_kpireg.router)  # /api/kpi-registry: the Industry KPI registry and its per-company tables (task #887, public)
    _kpimix = __import__("finlit.kpireg.mix", fromlist=["router"])
    app.include_router(_kpimix.router)  # /api/company-mix: a company's revenue by segment and geography from its results filings (task #889, public)
    app.include_router(__import__("finlit.glossary_examples", fromlist=["router"]).router)   # /api/glossary/{term}/examples: task #786, the term page's company examples
    app.include_router(__import__("finlit.p1_flags", fromlist=["router"]).router)   # /api/features: the phase 1 packs' switches (task #621)
    app.include_router(__import__("finlit.seasonality", fromlist=["router"]).router)   # /api/markets/seasonality, /cycles (task #621, pack 03)
    app.include_router(leadership_api.router)   # /api/stocks/{symbol}/leadership and /leadership-history: likewise
    app.include_router(__import__("finlit.ask.promises", fromlist=["router"]).router)   # task #839 (D3): /api/stocks/{symbol}/promises, before the catch-all
    app.include_router(ownership_insights.router)   # /api/stocks/{symbol}/ownership-insights: likewise
    app.include_router(section_batch.router)   # S6 (task #666): /api/batch/stocks/{symbol}/sections, the company page's sections in one call
    app.include_router(__import__("finlit.acc_checks_api", fromlist=["router"]).router)   # /api/stocks/{symbol}/checks: Phase 2 pack 05 (switch p2_checks); likewise
    app.include_router(__import__("finlit.holdings_screen", fromlist=["router"]).router)   # /api/ownership/screen: an index screened by shareholding change (task #561)
    app.include_router(__import__("finlit.industry_facts", fromlist=["router"]).router)   # /api/industry-facts/ownership: an industry's ownership and pledges (task #888)
    app.include_router(__import__("finlit.p2_traits", fromlist=["router"]).router)   # /api/superinvestors/{slug}/traits: Phase 2 pack 03, before the /api/superinvestors/{key} route
    app.include_router(__import__("finlit.superinvestors", fromlist=["router"]).router)   # /api/superinvestors: named investors of 1% or more, by investor (task #212)
    app.include_router(__import__("finlit.superinvestors_follow", fromlist=["router"]).router)   # /api/me/superinvestors: follows, alert choices, your stocks they hold (task #289)
    app.include_router(__import__("finlit.global_markets", fromlist=["router"]).router)   # /api/global-markets: overseas indices, gold, crude, rupee, US yield (task #294)
    app.include_router(__import__("finlit.docscore.api", fromlist=["router"]).router)   # /api/stocks/{symbol}/filing-scores: the three filings scored (task #266)
    app.include_router(__import__("finlit.discovery.api", fromlist=["router"]).router)   # /api/discovery: the themes of companies' investor presentations (task #221)
    from .company_brief import api as _cb
    app.include_router(_cb.router)   # /api/stocks/{symbol}/brief: before the generic section route too
    app.include_router(_cb.admin)   # /api/admin/company-brief/*
    from . import milestones as _ms
    app.include_router(__import__("finlit.report_documents", fromlist=["router"]).router)   # /api/stocks/{symbol}/documents: annual reports and older calls (25 Dec 2026)
    app.include_router(_ms.router)   # /api/stocks/{symbol}/milestones: the company history timeline (task #496), before the generic section route too
    app.include_router(_ms.admin)   # /api/admin/milestones/*
    from . import whatsapp as _wa
    app.include_router(_wa.router)   # /api/whatsapp/hook (WAHA's webhook) and /api/me/whatsapp*: WhatsApp alerts for paid members (docs/WHATSAPP.md)
    app.include_router(_wa.admin)    # /api/admin/whatsapp*: Console > WhatsApp
    from . import newsjournal as _nj
    app.include_router(_nj.router)   # /api/news-journal: the FinLit News Journal, world and market news written by the team (task #535)
    app.include_router(_nj.admin)   # /api/admin/news-journal*
    from . import datastory as _ds
    app.include_router(_ds.router)   # /api/data-stories: FinLit's monthly data stories from its own stored figures (task #787)
    from .world import api as _world
    app.include_router(_world.router)   # /api/world/*: the Global Desk (docs/WORLD.md); Part 0: the source register and the desk switch
    from .world import gauges_api as _world_gauges
    app.include_router(_world_gauges.router)   # /api/world/gauges: Part 26, FinLit-computed gauges (public)
    from .world import screen_api as _world_screen
    app.include_router(_world_screen.router)   # /api/world/markets: Part 7, the world markets screen (public, one cached answer)
    from .world import entities_api as _world_entities
    app.include_router(_world_entities.router)   # /api/world/admin/entities, aliases, mentions, taxonomy: Part 2's Console tab World names
    from .world import coverage as _world_coverage
    app.include_router(_world_coverage.router)   # /api/world/tone: Part 5, GDELT coverage and tone per driver and entity (public, Redis 5 min)
    from .world import channels_api as _world_channels
    app.include_router(_world_channels.router)   # /api/world/drivers, channels, sectors and /api/world/admin/rules*: Part 9, the driver library and its editor
    from .world import impact_api as _world_impact
    app.include_router(_world_impact.router)   # /api/world/stories/{id}/impact: Part 10, the story impact card "How this reaches India" (+ Part 15's v2 card)
    from .world import questions_api as _world_questions
    app.include_router(_world_questions.router)   # /api/world/stories/{id}/questions: Part 20, a story's pre-answered questions (every plan; no AI)
    from .world import impact_v2_api as _world_impact_v2
    app.include_router(_world_impact_v2.router)   # /api/world/admin/impact-cards*: Part 15, the v2 cards' review queue, spend and kill switch
    from .world import calendar_api as _world_calendar
    app.include_router(_world_calendar.router)   # /api/world/calendar (+ markers) and /api/world/admin/calendar: Part 8's economic calendar and macro tiles
    from .world import brief_api as _world_brief
    app.include_router(_world_brief.router)   # /api/world/brief: Part 11, the India pre-open brief and evening wrap (behind world_desk; full edition for Gold and Platinum)
    from .world import exposure_api as _world_exposure
    app.include_router(_world_exposure.router)   # /api/world/exposure/{symbol} and /api/world/admin/exposure*: Part 13a, company exposure and its review queue
    from .ai import api as _ai_router
    app.include_router(_ai_router.admin)   # /api/admin/ai-router*: Console > AI quotas, the free-quota AI router (Global Desk Part 23)
    from .world import betas_api as _world_betas
    app.include_router(_world_betas.router)   # /api/world/betas: Part 14a, factor statistics of sectors and companies (behind world_desk; administrators always)
    from .world import analogs_api as _world_analogs
    app.include_router(_world_analogs.router)   # /api/world/analogs and /api/world/events: Part 14b, analogs and event studies (gated like /api/world/betas)
    from .world import sector_heat_api as _world_heat
    app.include_router(_world_heat.router)   # /api/world/sector-heat: Part 17, sector heat from world events (world_desk, then Gold and Platinum)
    from .world import links_api as _world_links
    app.include_router(_world_links.router)   # /api/world/links/{stock|sector|fund|etf}/*: Part 18, Global links (world_desk, then each part's plan)
    from .world import alerts_api as _world_alerts
    app.include_router(_world_alerts.router)   # /api/world/feeds*, alerts*, digests* and digest/preview: Part 19, saved feeds, alerts and exposure digests (world_desk, then world_alerts)
    from .world.offload import api as _offload
    app.include_router(_offload.router)   # /api/world/offload/* and /api/world/admin/offload: Part 24, offloaded compute (signed export, guarded results)
    from .world import i18n as _world_i18n
    app.include_router(_world_i18n.router)   # /api/world/i18n: Part 21, Hindi for FinLit's own desk words with an English fallback (gated like the driver library)
    from .world import quality_api as _world_quality
    app.include_router(_world_quality.router)   # /api/world/methodology (public) and /api/world/admin/health, gold*, corrections*: Part 12's quality harness
    from .macro_outlook import api as _mo
    app.include_router(_mo.router)   # /api/stocks/{symbol}/macro-outlook: before the generic section route too

    @app.get("/api/ping")
    async def ping(request: Request, ready: int = 0):
        """Always-cheap liveness check: touches no database, so platform health checks and keep-alive pings cannot keep a metered (serverless) database awake.
        `?ready=1` (Caddy's health check and deploy.sh, 11 Dec 2026): 503 until this process has finished its start-up warm-up (ready.py), so visitors
        reach it only once it is warm (at once when this is the only website container, ready.alone), and 503 again once deploy.sh marks it as leaving (ready.draining, 13 Dec 2026). Plain /api/ping answers 200 as soon as
        the process listens (the container's healthcheck: alive)."""
        if ready:
            request.scope[errortrack.SCOPE_PLANNED] = True   # "not yet" and "leaving" are this check's answers, not errors ("errors today", task #672)
            if ready_mod.draining():   # deploy.sh is about to stop this container: Caddy sends new requests to the other one first (#712)
                return JSONResponse({"ok": True, "ready": False, "draining": True}, status_code=503,
                                    headers={"Cache-Control": "no-store", "Retry-After": "2"})
            r = getattr(app.state, "readiness", None)
            if r is not None and not r.ready():
                return JSONResponse({"ok": True, "ready": False}, status_code=503, headers={"Cache-Control": "no-store", "Retry-After": "2"})
            return JSONResponse({"ok": True, "ready": True}, headers={"Cache-Control": "no-store"})
        return JSONResponse({"ok": True}, headers={"Cache-Control": "no-store"})

    # "t" starts as "never checked" (-inf), not 0: time.monotonic() counts from the machine's boot, so with 0 a machine up for less than 10 minutes
    # (a fresh CI runner, the server right after a restart) took the first answer as fresh and never asked Postgres, even with a visitor on the site
    health_cache = {"t": float("-inf"), "postgres": True}

    async def health_status() -> dict:
        """Redis is checked every time. Postgres only when it matters: a monitor polling this URL must not keep the metered database awake, so the last
        answer is reused for 10 minutes and refreshed only while a visitor is on the site, or once a minute while the last answer was a failure (to see it recover).
        Each check gives up after 4 seconds: the health URL always answers quickly, also when the database refuses connections."""
        store: Store = app.state.store
        status = {"postgres": health_cache["postgres"], "redis": False}
        age = time.monotonic() - health_cache["t"]
        if (not health_cache["postgres"] and age > 60) or (age > 600 and await wake.visitor_active(store.redis)):
            try:
                async def one():
                    async with store.pool.acquire() as conn:
                        return await conn.fetchval("SELECT 1") == 1
                status["postgres"] = bool(await asyncio.wait_for(one(), 4))
            except Exception as exc:
                logging.getLogger("finlit.api").warning("postgres health check failed: %s", type(exc).__name__)
                status["postgres"] = False
            health_cache.update(t=time.monotonic(), postgres=status["postgres"])
        try:
            status["redis"] = bool(await asyncio.wait_for(store.redis.ping(), 3))
        except Exception:
            logging.getLogger("finlit.api").warning("redis health check failed")
        return status

    @app.get("/api/health")
    async def health():
        status = await health_status()
        ok = all(status.values())
        body = {"ok": ok, **status} if settings.environment == "development" else {"ok": ok}  # no internals on any deployed site
        body["version"] = os.getenv("APP_VERSION") or "unknown"  # commit the image was built from (Dockerfile ARG GIT_COMMIT)
        return JSONResponse(body, status_code=200 if ok else 503, headers={"Cache-Control": "no-store"})

    # ---- NSE's four classification levels (task #192, finlit/taxonomy.py): public, the same for every visitor
    @app.get("/api/taxonomy")
    async def taxonomy_index():
        from . import taxonomy
        out = taxonomy.levels_index()
        try:
            counts = await app.state.store.classification_counts()
        except Exception:
            counts = {}
        plural = {"macro_sector": "macro_sectors", "sector": "sectors", "industry": "industries", "basic_industry": "basic_industries"}
        for level, name in plural.items():
            per = counts.get(level) or {}
            for row in out[name]:
                row["companies"] = per.get(row[level], 0)
            out.setdefault("notClassified", {})[level] = per.get("", 0)
        out["companies"] = sum((counts.get("macro_sector") or {}).values())
        out["counts"] = {name: len(out[name]) for name in plural.values()}
        return JSONResponse(out, headers={"Cache-Control": "public, max-age=600"})

    @app.get("/api/taxonomy/companies")
    async def taxonomy_companies(symbols: str = Query("", max_length=5000)):
        """NSE's four levels of up to 200 companies (comma-separated symbols): {"companies": {symbol: row}}; a company not placed yet is left out."""
        syms = [s.strip().upper() for s in symbols.split(",") if s.strip()]
        syms = [s for s in dict.fromkeys(syms) if SYMBOL.match(s)][:200]
        rows = await app.state.store.classifications(syms)
        return JSONResponse({"companies": rows}, headers={"Cache-Control": "public, max-age=600"})

    @app.get("/api/taxonomy/company/{symbol}")
    async def taxonomy_company(symbol: str):
        sym = symbol.strip().upper()
        if not SYMBOL.match(sym):
            return JSONResponse({"detail": "Unknown symbol"}, status_code=404)
        row = await app.state.store.classification(sym)
        if not row:
            return JSONResponse({"detail": "Not classified yet", "symbol": sym}, status_code=404, headers={"Cache-Control": "no-store"})
        row["updated_at"] = row["updated_at"].isoformat() if row.get("updated_at") else None
        return JSONResponse(row, headers={"Cache-Control": "public, max-age=600"})

    @app.get("/api/stocks/search-index")
    async def search_index(request: Request):
        started = time.perf_counter()
        body, packed, etag = await app.state.store.search_index()
        if "gzip" in (request.headers.get("accept-encoding") or "") and not etag_matches(request.headers.get("if-none-match"), etag):
            response = cached(request, packed, etag, CACHE_INDEX, started)
            response.headers["Content-Encoding"] = "gzip"
            response.headers["Vary"] = "Accept-Encoding"
            return response
        return cached(request, body, etag, CACHE_INDEX, started)

    @app.get("/api/stocks/{symbol}/price")
    async def price(request: Request, symbol: str, range: str = Query("1Y"), statement: str = Query("consolidated"), grain: str = Query("")):
        name = f"price-{range.upper()}"
        # task #394 W1: 3Y on daily candles when asked (the chart's D button), built from the company's daily_candles on demand and kept in Redis
        # for 30 minutes (price_sections.daily_3y; not stored: about 92 KB a report). When the candles do not cover as much as the weekly 3Y, the
        # stored weekly 3Y is the answer, with no error (it says dailyAvailable false, so the chart keeps D off).
        if grain.strip().lower() == "daily" and name == "price-3Y":
            started = time.perf_counter()
            sym = symbol.strip().upper()
            if SYMBOL.match(sym) and statement in ("consolidated", "standalone"):
                weekly = await app.state.store.get_section(sym, statement, name)
                if weekly is not None:
                    from . import price_sections
                    try:
                        daily = await price_sections.daily_3y(app.state.store, sym, statement, weekly)
                    except Exception:   # the candles could not be read: the weekly 3Y is served
                        log.exception("3Y daily chart not built for %s", sym)
                        daily = None
                    if daily is not None:
                        await rebuild_if_old(sym, statement, weekly[0])
                        return await serve_hit(request, sym, statement, "price-3Y-daily", daily, started)
        # Task #394 re-check (28 Nov): a company with no report yet (on a ready-made list, which is built from the exchange candles) gets its chart
        # from those candles at once, instead of waiting on a report build that a busy queue answers with 429 for minutes. The report is still
        # queued as before when the company's other sections are asked for (the page, its summary).
        sym = symbol.strip().upper()
        if name in PRICE_SECTIONS and SYMBOL.match(sym) and statement in ("consolidated", "standalone") \
                and await app.state.store.get_section(sym, statement, name) is None:
            from . import price_sections
            started = time.perf_counter()
            try:
                built = await price_sections.from_candles(app.state.store, sym, statement, range.upper(), grain.strip().lower() == "daily")
            except Exception:   # the candles could not be read: the usual path (queue the report) answers
                log.exception("chart from the candles not built for %s", sym)
                built = None
            if built is not None:
                daily3 = name == "price-3Y" and grain.strip().lower() == "daily"
                return await serve_hit(request, sym, statement, "price-3Y-daily" if daily3 else name, built, started)   # trimmed to the plan as a stored chart
        return await section(request, symbol, name, statement)

    async def broken(symbol: str, statement: str, body: bytes) -> bool:
        """True for a stored summary that is unusable (no price) or built by older code, and a rebuild has just been queued or is under way.
        False once the rebuild has been tried and the stored report is all that exists, so a company the provider has no price for still opens."""
        try:
            meta = jsonx.loads(body)
            price = (meta.get("quote") or {}).get("price")
            stale = price in (None, 0) or int((meta.get("meta") or {}).get("version") or 0) < SNAPSHOT_VERSION
        except Exception:
            return False
        if not stale:
            # A company outside the always-refreshed set that somebody opens after a day: it opens at once as it is, and is rebuilt in the background
            # (at most once an hour), so the next visit has the newest quarter.
            try:
                made = datetime.fromisoformat(str((meta.get("meta") or {}).get("generatedAt")).replace("Z", "+00:00"))
                age = (datetime.now(made.tzinfo) - made).total_seconds()
                # A first-paint report whose remaining parts never arrived (the worker restarted, the provider failed) is completed: queued again after 2 minutes, at most every 10.
                # #899: a crawler's refresh goes to the low queue (Store.enqueue) under its own keys (botlane.key), so it never holds back a visitor's.
                if (meta.get("meta") or {}).get("partial") and age > 120 and await app.state.store.redis.set(botlane.key(f"complete:{symbol}:{statement}"), 1, nx=True, ex=600):
                    await app.state.store.enqueue(symbol, statement)
                elif age > 24 * 3600 and await app.state.store.redis.set(botlane.key(f"refresh:{symbol}:{statement}"), 1, nx=True, ex=3600):
                    await app.state.store.enqueue_refresh(symbol, statement)   # task #916: the refresh lane, behind every visitor who waits
                elif age > 600 and await scorelive.report_behind_filing(app.state.store, symbol, statement, made) \
                        and await app.state.store.redis.set(botlane.key(f"refresh:{symbol}:{statement}"), 1, nx=True, ex=600):
                    await app.state.store.enqueue_refresh(symbol, statement)   # a result was declared that this report does not hold: rebuilt now, not at night
            except Exception:   # nosec B110
                pass
            return False
        store, key = app.state.store, botlane.key(f"repair:{symbol}:{statement}")
        try:
            if botlane.current() is not None:   # #899: a crawler's rebuild goes to the low queue, with no "pending" mark a visitor would wait on
                if await store.redis.set(key, 1, nx=True, ex=1800):
                    await store.enqueue(symbol, statement)
                return price in (None, 0)
            if await store.redis.set(key, 1, nx=True, ex=1800):     # first time in half an hour: queue the rebuild and wait for it
                await store.enqueue(symbol, statement)
                await store.redis.set(f"pending:{symbol}:{statement}", 1, ex=300)
                return price in (None, 0)
            return price in (None, 0) and bool(await store.redis.exists(f"pending:{symbol}:{statement}"))   # rebuild still running: keep waiting
        except Exception:
            return False

    @app.get("/api/securities/{isin}")
    async def security_by_isin(request: Request, isin: str):
        """Task #183 (ISIN as the key): what one ISIN is and, for a listed share, its company and page (same answer as /api/isin/{isin})."""
        return await isin_mod.security(isin, request)

    async def with_isin(sym: str, hit):
        """The summary with meta.isin added (the company's current share ISIN from the exchanges' lists), or as it was when none is known.
        Task #657: and with the company's full name where the stored report still has the provider's 35-character cut (company_names).
        Task #932: and with the symbols it had before (meta.formerly), so the page can say so and an old address can move to the current one."""
        code = (await isin_mod.symbol_isins(app)).get(sym)
        full = (await company_names.completed(app)).get(sym)
        olds = renames.formerly(renames.at_hand(app), sym)
        if not code and not full and not olds:
            return hit
        try:
            body = jsonx.loads(hit[0])
            if code:
                body.setdefault("meta", {})["isin"] = code
            if olds:
                body.setdefault("meta", {})["formerly"] = olds
            named = company_names.with_full_name(body, full)
        except Exception:
            return hit
        if not code and not named and not olds:
            return hit
        tag = f"{hit[1]}|{code}" + (f"|{full}" if named else "") + (f"|{olds}" if olds else "")
        return jsonx.dumps(body), '"' + hashlib.sha1(tag.encode()).hexdigest()[:20] + '"'  # nosec B324 - cache validator

    @app.get("/api/stocks/{symbol}")
    async def summary(request: Request, symbol: str, statement: str = Query("consolidated")):
        if isin_mod.looks_like_isin(symbol):      # task #183: an ISIN in the path reads as the company it belongs to
            a = await isin_mod.security(symbol, request)
            if not a.get("symbol"):
                raise HTTPException(status_code=404, detail={"status": "not_found", "detail": a.get("note") or "No listed company has this ISIN."})
            symbol = a["symbol"]
        if SYMBOL.match(symbol):
            spawn(app.state.store.note_view(symbol))
        sym = symbol.strip().upper()
        if SYMBOL.match(sym):
            who = await current(request)
            if who.user_id:   # a signed-in member opening a company: it is kept stored and refreshed for them from now on
                spawn(app.state.store.touch_user_company(who.user_id, sym))
        if SYMBOL.match(sym) and statement in ("consolidated", "standalone"):
            hit = await app.state.store.get_section(sym, statement, "summary")
            if hit is not None and await broken(sym, statement, hit[0]):
                # A report saved while the provider was overloaded (no price or profile) is never shown: it is rebuilt, and the page waits for it.
                if botlane.current() is not None:   # #899: a crawler does not wait for a rebuild queued on the low queue
                    return await queued_reply(sym, statement, "Refreshing this stock's report.")
                state = await wait_for_build(sym, statement, settings.ondemand_wait_seconds)
                again = await app.state.store.get_section(sym, statement, "summary") if state == "ready" else None
                if again is not None and not await broken(sym, statement, again[0]):
                    return await serve_hit(request, sym, statement, "summary", again, time.perf_counter())
                return await queued_reply(sym, statement, "Refreshing this stock's report.")
        return await section(request, symbol, "summary", statement)

    @app.get("/api/me/companies")
    async def my_companies(request: Request):
        """The companies this member follows (watchlist, portfolio) and has opened, most recent first, and whether each is ready to open instantly."""
        who = await current(request)
        if not who.user_id:
            return JSONResponse({"status": "unauthenticated"}, status_code=401, headers={"Cache-Control": "no-store"})
        rows = await app.state.store.my_companies(who.user_id)
        return JSONResponse({"companies": rows}, headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})

    @app.get("/api/stocks/{symbol}/score-history")
    async def score_history(request: Request, symbol: str, statement: str = Query("consolidated")):
        """Task #283 PR C: the history of the retired overall score is no longer served (its job keeps writing it, hidden, for a rollback).
        FinLit Prism's own history is /api/prism/history."""
        return JSONResponse(RETIRED_SCORE, status_code=410, headers={"Cache-Control": "no-store"})

    @app.get("/api/stocks/{symbol}/trading")
    async def trading(request: Request, symbol: str):
        """Surveillance flag, F&O and lot size, and the broker's margin-trading leverage, from Dhan's daily instrument file. Read at serve time
        (the file changes every day, the stored report does not) and kept 30 minutes in Redis, so a page view costs one indexed query at most."""
        started = time.perf_counter()
        symbol = symbol.strip().upper()
        if not SYMBOL.match(symbol):
            return JSONResponse({"status": "invalid_symbol"}, status_code=400)
        redis, key = app.state.store.redis, f"trading:{symbol}"
        try:
            body = await redis.get(key)
        except Exception:
            body = None
        if body is None:
            from .dhan import instrument_rows, trading_facts
            from .screener import trading as listing_trading
            facts = {"symbol": symbol, **trading_facts((await instrument_rows(app.state.store, [symbol])).get(symbol))}
            gone = await listing_trading.status(app.state.store.pool, symbol)
            if gone:    # task #789: a listing that no longer trades says so on its page, with since when and why (absent for one that trades)
                facts["notTrading"] = gone
            from . import bsefilings
            bse = (await bsefilings.for_symbols(app.state.store.pool, [symbol])).get(symbol)
            if bse:     # task #946: a company listed only on BSE: up to which day its BSE filings are held (absent for one on NSE)
                facts["bseFilings"] = bse
            body = jsonx.dumps(facts)
            try:
                await redis.set(key, body, ex=1800)
            except Exception:
                pass
        etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
        return cached(request, body, etag, "public, max-age=300, stale-while-revalidate=1800", started)

    @app.get("/api/batch/stocks/financials")
    async def financials_batch(request: Request, symbols: str = Query(..., max_length=4000), statement: str = Query("consolidated")):
        """Task #660 (A1c, 01-n2): the Dashboard asked /api/stocks/<symbol>/financials once per company held or watched (137 calls on one open). This answers
        up to FIN_BATCH_MAX of them in one call: {"items": {SYMBOL: the stored financials, exactly as the single route serves it, or null}}. A company with
        nothing stored yet is null and the page asks the single route for it, which prepares the report as before. Public data, cached like the single route."""
        started = time.perf_counter()
        syms = list(dict.fromkeys(x.strip().upper() for x in symbols.split(",") if x.strip()))
        if not syms or len(syms) > FIN_BATCH_MAX or not all(SYMBOL.match(x) for x in syms):
            return JSONResponse({"status": "invalid_symbols", "detail": f"Send 1 to {FIN_BATCH_MAX} symbols, comma-separated."}, status_code=400)
        if statement not in ("consolidated", "standalone"):
            return JSONResponse({"status": "invalid_statement"}, status_code=400)
        store, sem = app.state.store, asyncio.Semaphore(16)

        async def one(sym: str):
            async with sem:
                return sym, await store.get_section(sym, statement, "financials")

        hits = await asyncio.gather(*(one(x) for x in syms))
        today = provider_end.today_ist()   # task #923: each company carries the results mark (Reg 33) as the single route does (serve_hit)
        hits = [(sym, provider_end.mark_hit("financials", hit, today) if hit else None) for sym, hit in hits]
        # "financials" is the same for every plan and carries no retired score (entitlements.varies_by_plan, RETIRED_SECTIONS): the stored bytes go out as they are
        body = b'{"items":{' + b",".join(jsonx.dumps(sym) + b":" + (bytes(hit[0]) if hit else b"null") for sym, hit in hits) + b"}}"
        etag = '"' + hashlib.sha1(b"|".join((sym.encode() + b"=" + (hit[1].encode() if hit else b"-")) for sym, hit in hits)).hexdigest()[:20] + '"'  # nosec B324 - cache validator
        return cached(request, body, etag, CACHE_STOCK, started)

    @app.get("/api/stocks/{symbol}/answers")
    async def answers(request: Request, symbol: str):
        """Task #663 (search pipeline S3, Phase 1 part 2): the answer-first reading and the questions people ask about a company, in exactly the words
        its crawler page uses (seo.company_answers on seofacts.page, kept ten minutes per process), so people and search engines read the same text.
        Figures a visitor who is not signed in may see, each dated; never advice. 404 for an unknown company; empty lists while its figures are not in."""
        started = time.perf_counter()
        symbol = symbol.strip().upper()
        if not SYMBOL.match(symbol):
            return JSONResponse({"status": "invalid_symbol"}, status_code=400)
        from . import seo, seofacts
        got = await seofacts.page(app, symbol)
        if got is None:
            return JSONResponse({"status": "not_found"}, status_code=404, headers={"Cache-Control": "public, max-age=300"})
        name, _sector, facts, _group = got
        body = jsonx.dumps({"symbol": symbol, **seo.company_answers(name, facts or {})})
        etag = '"' + hashlib.sha1(body).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
        return cached(request, body, etag, "public, max-age=300, stale-while-revalidate=1800", started)

    @app.get("/api/stocks/{symbol}/{name}")
    async def section(request: Request, symbol: str, name: str, statement: str = Query("consolidated"), stored: str = Query("")):
        started = time.perf_counter()
        symbol = symbol.strip().upper()
        if not SYMBOL.match(symbol):
            return JSONResponse({"status": "invalid_symbol"}, status_code=400)
        if statement not in ("consolidated", "standalone"):
            return JSONResponse({"status": "invalid_statement"}, status_code=400)
        allowed = PUBLIC_SECTIONS | set(PRICE_SECTIONS)
        if name not in allowed:
            return JSONResponse({"status": "unknown_section", "sections": sorted(allowed)}, status_code=404)
        hit = await app.state.store.get_section(symbol, statement, name)
        if hit is None:
            if stored == "only":   # task #867: FinLit AI reads the other basis only when it is stored; asking must not queue a build (~21 upstream calls)
                return JSONResponse({"status": "not_stored", "symbol": symbol, "statement": statement}, status_code=404, headers={"Cache-Control": "no-store"})
            return await missing(request, symbol, statement, name)
        if name.startswith("price-"):
            await rebuild_if_old(symbol, statement, hit[0])
        return await serve_hit(request, symbol, statement, name, hit, started)

    async def section_if_stored(request: Request, symbol: str, statement: str, name: str) -> Optional[Response]:
        """S6 (task #666): one stored section answered as its own address answers it, or None when it is not stored (finlit/section_batch.py)."""
        hit = await app.state.store.get_section(symbol, statement, name)
        return None if hit is None else await serve_hit(request, symbol, statement, name, hit, time.perf_counter())
    app.state.section_if_stored = section_if_stored

    async def rebuild_if_old(symbol: str, statement: str, body) -> None:
        """A chart opened from a screener reads only the price section, so a report built by older code (for example before weekly candles and the 9 and 20-day lines)
        would stay old until somebody opened the full report. Opening the chart now queues the same rebuild the full report does (at most once in half an hour);
        the stored chart is served at once meanwhile."""
        try:
            raw = body if isinstance(body, (bytes, str)) else bytes(body)
            m = re.search(rb'"version"\s*:\s*(\d+)', raw if isinstance(raw, bytes) else raw.encode())
            if m and int(m.group(1)) < SNAPSHOT_VERSION and await app.state.store.redis.set(botlane.key(f"repair:{symbol}:{statement}"), 1, nx=True, ex=1800):
                await app.state.store.enqueue_refresh(symbol, statement)   # task #916: the chart is served now, nobody waits on this rebuild
                return
            # QA 23 Nov: a chart opened only from a screener kept the candles of the day its report was built (NRL to 20 Nov, Keltech to 18 Nov) while the
            # list showed the newest close. A report older than a day is refreshed as the full report does it (at most once an hour); the stored one is served now.
            g = re.search(rb'"generatedAt"\s*:\s*"([^"]+)"', raw if isinstance(raw, bytes) else raw.encode())
            if g:
                made = datetime.fromisoformat(g.group(1).decode().replace("Z", "+00:00"))
                if (datetime.now(made.tzinfo) - made).total_seconds() > 24 * 3600 and await app.state.store.redis.set(botlane.key(f"refresh:{symbol}:{statement}"), 1, nx=True, ex=3600):
                    await app.state.store.enqueue_refresh(symbol, statement)
        except Exception:   # nosec B110 - a failed check never stops the chart from being served
            pass

    def without_retired(name: str, hit):
        """Task #283 PR C: the stored section without the retired FinLit IQ (for every plan); the stored report itself is left as the IQ job wrote it."""
        try:
            body = jsonx.dumps(strip_retired_score(name, jsonx.loads(hit[0])))
        except Exception:
            return hit
        return body, '"' + hashlib.sha1(f"{hit[1]}|noiq".encode()).hexdigest()[:20] + '"'  # nosec B324 - cache validator

    async def peers_with_scores(request: Request, hit, started: float) -> Response:
        """Task #502 (dev pack 44, Part C D1): the peers section with the six companies' screener figures and FinLit Prism scores (finlit/peer_scores.py),
        read at request time from the same rows as the Screener and the company page's Prism badge, so the table never shows an older or rounded copy.
        Prism follows the plan (Gold; the showcase companies for everyone), so the answer is private and never kept. A failed read serves the stored
        section as before (the page then says the figures could not be loaded)."""
        ctx = await current(request)
        try:
            body = await peer_scores.augment(app.state.store, jsonx.loads(hit[0]), has(ctx.plan, "gold") or sees_all(ctx), settings.showcase_symbols)
            content = jsonx.dumps(body)
        except Exception:
            logging.getLogger("finlit.api").exception("peers: figures and Prism scores not read")
            try:      # the stored section as before, saying why its figures and scores are blank
                content = jsonx.dumps({**jsonx.loads(hit[0]), "figures": None, "prism": None,
                                        "scoresError": "The peers' figures and FinLit Prism scores could not be read just now. Try again in a moment."})
            except (ValueError, TypeError):   # a stored section that is not a JSON object: serve it exactly as stored
                content = hit[0]
        timing = f"app;dur={(time.perf_counter() - started) * 1000:.2f}"
        return Response(content=content, media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie", "Server-Timing": timing})

    async def serve_hit(request: Request, symbol: str, statement: str, name: str, hit, started: float) -> Response:
        if name in ("ownership", "financials"):   # task #923: shareholding (Reg 31) and results (Reg 33) due and missing after the feed ended
            hit = provider_end.mark_hit(name, hit, provider_end.today_ist())
        if name == "summary":
            hit = await with_isin(symbol, hit)        # task #183: the answer carries the company's ISIN (meta.isin)
        if name in RETIRED_SECTIONS:
            hit = without_retired(name, hit)
        if name == "peers":
            return await peers_with_scores(request, hit, started)
        if not varies_by_plan(name):
            return cached(request, hit[0], hit[1], CACHE_STOCK, started)
        # Plan-dependent: the showcase company is fully open; everything else is trimmed to the caller's plan on the server.
        plan = "gold" if symbol in settings.showcase_symbols else (await current(request)).plan
        if plan == "gold":
            response = cached(request, hit[0], hit[1], CACHE_PRIVATE, started)
        else:
            body, etag = await redacted(symbol, statement, name, plan, hit)
            response = cached(request, body, etag, CACHE_PRIVATE, started)
        response.headers["Vary"] = "Cookie"
        return response

    async def redacted(symbol: str, statement: str, name: str, plan: str, hit) -> tuple:
        etag = '"' + hashlib.sha1(f"{hit[1]}|{plan}".encode()).hexdigest()[:20] + '"'  # nosec B324 - cache key, not security
        key = f"red:{symbol}:{statement}:{name}:{plan}:{etag}"
        redis = app.state.store.redis
        try:
            body = await redis.get(key)
        except Exception:
            body = None
        if body is None:
            body = jsonx.dumps(redact_section(name, jsonx.loads(hit[0]), plan))
            try:
                await redis.set(key, body, ex=3600)
            except Exception:
                pass
        return body, etag

    @app.get("/api/screener/top")
    async def top(request: Request, limit: int = Query(50, ge=1, le=200)):
        """Task #283 PR C: the ranked list was the retired overall score's ranking; it is no longer served. FinLit Prism's ranking is the Advanced
        stock screener (/api/screener/universe, Gold)."""
        return JSONResponse(RETIRED_SCORE, status_code=410, headers={"Cache-Control": "no-store"})

    def universe_stale(built) -> bool:
        try:
            return time.time() - float(built) > UNIVERSE_FRESH_S
        except (TypeError, ValueError):   # a copy from before the build time was kept: rebuild it once
            return True

    async def rebuild_universe_later(level: str) -> None:
        """One rebuild of a stale copy, after this answer, by one request at a time (a Redis lock that lapses by itself)."""
        try:
            if not await app.state.store.redis.set(f"universe:{level}:building", "1", nx=True, ex=UNIVERSE_LOCK_S):
                return
        except Exception:
            return       # the cache is busy: the stored copy is served and the next request tries again

        async def run() -> None:
            try:
                await build_universe(level)
            except Exception:
                logging.getLogger("finlit.api").exception("screener universe: background rebuild (%s) failed; the stored copy stays", level)
            finally:
                try:
                    await app.state.store.redis.delete(f"universe:{level}:building")
                except Exception:
                    pass
        task = asyncio.create_task(run())
        app.state.universe_builds.add(task)          # kept until done, so the task is not collected half-way
        task.add_done_callback(app.state.universe_builds.discard)

    async def universe_level(request: Request) -> str:
        ctx = await current(request)
        return "gold" if has(ctx.plan, "gold") or sees_all(ctx) else "silver" if has(ctx.plan, "silver") else "basic"     # FinLit Prism is a Gold feature

    async def universe_waited(level: str, zipped: bool) -> tuple:
        """(bytes, ETag, whether they are compressed) when no copy is kept: the build, or after a short wait the last copy while the build goes on and is
        kept for the next ask. With neither, the error goes to the visitor as "busy", and the build still goes on (single_flight shields it)."""
        try:
            gz, etag = await app.state.store.redis.hmget(f"universe:{level}:last", ["gz", "etag"])
        except Exception:
            gz = etag = None
        last = gz is not None and etag is not None
        try:
            body, etag_now = await asyncio.wait_for(build_universe(level), UNIVERSE_WAIT_LAST_S if last else UNIVERSE_WAIT_S)
            return body, etag_now, False
        except Exception as exc:
            if not last:
                raise
            log.warning("screener universe (%s): no new copy in time (%s), the last one is shown", level, type(exc).__name__)
            return (gz if zipped else await asyncio.to_thread(gzip.decompress, gz)), etag.decode(), zipped

    @app.post("/api/screener/rows")
    async def universe_rows(request: Request, body: UniverseRowsIn):
        """The same rows as /api/screener/universe, for the companies named (task #929): a page that shows a hundred shares no longer waits for the 5 MB
        list of them all. Open on every plan like the list, with the same plan rules. The names are in the body, never in an address or an access log,
        and the answer is kept by nobody. `prism` and `listed`, which count the whole list, are null."""
        symbols = list(dict.fromkeys(s.strip().upper() for s in body.symbols if s.strip()))
        if any(not auth_routes.SYMBOL.match(s) for s in symbols):
            raise HTTPException(400, {"status": "invalid_symbol", "detail": "That is not a stock symbol."})
        made, _etag, _gz, _read = await _universe_made(await universe_level(request), symbols)
        return Response(made, media_type="application/json", headers={"Cache-Control": "private, no-store", "Vary": "Cookie"})

    @app.get("/api/screener/universe")
    async def universe(request: Request):
        """Every scored company in one response; the website filters and compares in the browser.
        Kept in Redis, one copy per access level (FinLit Prism is a Gold feature; the retired FinLit IQ's fields go to no plan).
        Task #542 (item 1): the copy is fresh for UNIVERSE_FRESH_S; an older one is served at once and rebuilt after the answer (stale while
        revalidate). It used to expire after 3 minutes, so a visitor (and the status page's check, every 5 minutes) usually found no copy and waited
        6 to 9 seconds for a full build: the "Stock screener data" check (8 s) failed about a third of the time. Only a missing copy is built while
        the visitor waits, and then not for long (task #929, universe_waited)."""
        started = time.perf_counter()
        level = await universe_level(request)
        redis = app.state.store.redis
        zipped = accepts_gzip(request.headers.get("accept-encoding"))
        try:   # the compressed copy for a browser (and the status check) that takes gzip: about 0.7 MB instead of 5 MB from Redis, no compression here
            hit = await redis.hmget(f"universe:{level}", ["gz" if zipped else "body", "etag", "built"])
            if zipped and hit[0] is None and hit[1] is not None:   # a copy stored before the compressed one was kept
                zipped, hit[0] = False, await redis.hget(f"universe:{level}", "body")
        except Exception:
            hit = [None, None, None]
        if hit[0] is None or hit[1] is None:
            body, etag, zipped = await universe_waited(level, zipped)
        else:
            body, etag = hit[0], hit[1].decode()
            if universe_stale(hit[2]):
                await rebuild_universe_later(level)
        response = cached(request, body, etag, CACHE_PRIVATE, started)
        response.headers["Vary"] = "Cookie, Accept-Encoding"
        if zipped and response.status_code == 200:
            response.headers["Content-Encoding"] = "gzip"   # the GZip middleware leaves an answer that already names its encoding alone
        return response

    app.include_router(auth_routes.router)
    app.include_router(alertapi.router)
    app.include_router(premium.router)
    app.include_router(indices.router)
    app.include_router(commodities.router)
    app.include_router(notify.router)
    app.include_router(feedback.router)
    app.include_router(screener_api.router)
    app.include_router(screener_qapi.router)
    app.include_router(__import__("finlit.presets.api", fromlist=["router"]).router)   # /api/screener/presets (Gold)
    app.include_router(__import__("finlit.presets.api", fromlist=["gainers_router"]).gainers_router)   # /api/screener/gainers
    app.include_router(__import__("finlit.presets.api", fromlist=["membership_router"]).membership_router)   # /api/screener/membership (Gold, task #408)
    app.include_router(__import__("finlit.presets.selfcheck", fromlist=["router"]).router)   # /api/screener/selfcheck: the screen checks, pass or fail only
    app.include_router(__import__("finlit.earnings.api", fromlist=["router"]).router)   # /api/earnings-calls (the list is open; the answers are Gold)
    app.include_router(__import__("finlit.concall.api", fromlist=["router"]).router)   # /api/concalls: the Concall Monitor (task #278)
    app.include_router(advanced_api.router)
    app.include_router(compare_api.router)
    app.include_router(__import__("finlit.diversification.api", fromlist=["router"]).router)   # POST /api/diversification: the Diversification card (names only)
    app.include_router(etf_api.router)
    app.include_router(mf_score_upgrade.router)   # score history, the fund score screener, the leaderboard and score alerts (Gold)
    app.include_router(mf_score_admin.router)   # /api/admin/mf-score/*
    app.include_router(mf_score_api.router)   # /api/mf/scores and /api/mf/{code}/score: before mf_api, whose /api/mf/{code} would otherwise claim /api/mf/scores
    app.include_router(mf_screen_api.router)   # /api/mf/screen/*: before mf_api, whose /api/mf/{code} would otherwise claim it
    app.include_router(mf_insights.router)   # before mf_api: its /api/mf/{code} would otherwise claim /api/mf/insights
    app.include_router(sip_pulse.router)     # task #550 SIP Pulse: before mf_api too, for the same reason (/api/mf/sip-pulse)
    app.include_router(__import__("finlit.mfflags.api", fromlist=["router"]).router)   # task #655: /api/mf/{code}/red-flags and /api/admin/mf-red-flags
    app.include_router(__import__("finlit.mf_ai_swot", fromlist=["router"]).router)   # task #751 A1: /api/mf/{code}/ai-swot, the stored fund SWOT (reads only)
    app.include_router(__import__("finlit.fundcheck_api", fromlist=["router"]).router)   # task #656 (F): /api/admin/fund-checks, the nightly fund check's report
    from . import fundhouses
    app.include_router(fundhouses.router)   # task #921: /api/mf/houses, before /api/mf/{code} takes the address
    app.include_router(mf_api.router)
    app.include_router(search_api.router)
    app.include_router(__import__("finlit.isin", fromlist=["router"]).router)   # POST /api/isin/resolve: holdings files are read by ISIN (task #128)
    app.include_router(ext_api.router)   # /api/ext/company/{symbol}: the browser extension's one lookup
    app.include_router(logos_api.router)
    app.include_router(amfi_import_api.router)
    app.include_router(fund_files_api.router)
    app.include_router(macro_api.router)
    app.include_router(_mo.admin)   # /api/admin/macro/*
    app.include_router(__import__("finlit.macro_sectors", fromlist=["router"]).router)   # /api/macro/sectors: the macro backdrop per sector (Gold, switched on in the Console)
    app.include_router(markets_api.router)
    app.include_router(clienterrors_api.router)
    app.include_router(visits_api.router)   # POST /api/visits (cookie-free page counter) and GET /api/admin/visitors (Console > Visitors)
    app.include_router(vitals_api.router)   # task #672: POST /api/vitals (real-visitor page speed, daily counts only) and GET /api/admin/vitals (Console > Visitors)
    app.include_router(flows_api.router)
    app.include_router(flows_sectors.router)
    app.include_router(flows_api.admin)
    app.include_router(fundjobs.router)
    app.include_router(sysctl.router)   # /api/admin/system: loads switch, restart, status
    from . import webmem_api
    app.include_router(webmem_api.router)   # /api/admin/memory: where the website's memory lives, on-demand trace (21 Dec 2026)
    app.include_router(__import__("finlit.lab.access", fromlist=["router"]).router)
    app.include_router(__import__("finlit.lab.flow", fromlist=["router"]).router)
    app.include_router(__import__("finlit.lab.global_cues", fromlist=["router"]).router)  # /api/lab/global: Trading Lab > Global cues (docs/GLOBAL-MARKETS.md)
    app.include_router(__import__("finlit.lab.zones", fromlist=["router"]).router)  # /api/lab/zones/{symbol}: Trading Lab > Stock zones (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.lab.backtest", fromlist=["router"]).router)  # /api/lab/backtest/{symbol}: Trading Lab > Strategy backtest (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.lab.rsi", fromlist=["router"]).router)    # /api/lab/rsi: Trading Lab > RSI heatmap (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.lab.walls", fromlist=["router"]).router)  # /api/lab/zones/{symbol}/walls: Stock zones > Liquidity map (option walls)
    app.include_router(__import__("finlit.lab.timemachine", fromlist=["router"]).router)   # POST /api/lab/timemachine: Trading Lab > Time Machine (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.lab.journal", fromlist=["router"]).router)  # /api/lab/journal: Trading Lab > Trading journal, private to each member
    app.include_router(__import__("finlit.lab.mood", fromlist=["router"]).router)  # /api/lab/mood: Trading Lab > Market mood (docs/GLOBAL-MARKETS.md)
    app.include_router(__import__("finlit.lab.oiflow", fromlist=["router"]).router)   # /api/lab/oiflow/{u}: OI Flow, Lab members only
    app.include_router(__import__("finlit.lab.risk", fromlist=["router"]).router)   # /api/lab/risk/{symbol}: Trading Lab > Risk read-out (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.lab.scanner", fromlist=["router"]).router)   # /api/lab/scanner: Trading Lab > Setup scanner (docs/TRADING-LAB.md)
    app.include_router(__import__("finlit.finedge_capture_api", fromlist=["router"]).router)   # /api/admin/finedge-capture and /api/jobs/finedge-capture: the FinEdge capture's progress
    app.include_router(__import__("finlit.ingest_status", fromlist=["router"]).router)   # /api/jobs/ingest: why companies of the loader's set are not built (#899)
    app.include_router(__import__("finlit.data_source_api", fromlist=["router"]).router)   # /api/admin/data-source: Console > Data source (Part 13)
    app.include_router(__import__("finlit.dochistory", fromlist=["router"]).router)   # GET /api/jobs/doc-history: FinLit AI's filing history, counts (task #560)
    app.include_router(__import__("finlit.schemes", fromlist=["router"]).router)   # GET /api/schemes: government schemes from official releases (task #825, plan A6)
    app.include_router(__import__("finlit.filingday", fromlist=["router"]).router)   # GET /api/jobs/filing-day: filing-day updates, measured minutes (task #768)
    app.include_router(__import__("finlit.filingfeed", fromlist=["router"]).router)   # GET /api/jobs/filing-feed: the filing feed after FinEdge (task #773)
    app.include_router(__import__("finlit.ask.irisjob", fromlist=["router"]).router)   # GET /api/jobs/ai-h2h-check: the head-to-head set's verdicts (task #566)
    app.include_router(__import__("finlit.jobs.status", fromlist=["router"]).router)   # GET /api/jobs/status: public, read-only (every job, every dataset's freshness, the pause)
    app.include_router(__import__("finlit.dbusage", fromlist=["admin"]).admin)   # /api/admin/db-usage: top statements by rows returned
    app.include_router(__import__("finlit.storage", fromlist=["admin"]).admin)   # /api/admin/storage: disk, database by table, backups, growth
    app.include_router(__import__("finlit.mf_compare", fromlist=["router"]).router)   # head-to-head Fund Compare, /api/mf-compare
    app.include_router(__import__("finlit.etf_vs_index", fromlist=["router"]).router)   # ETF vs index fund on one index, /api/etf-vs-index
    app.include_router(graphviews_api.router)
    app.include_router(forum_api.router)
    app.include_router(page_feedback_api.router)
    app.include_router(ai_feedback_api.router)   # task #366: thumbs up / down on AI-written text
    app.include_router(__import__("finlit.monitoring", fromlist=["public"]).public)   # /api/status/public and /api/monitor/ingest (docs/MONITORING.md)
    app.include_router(__import__("finlit.monitoring", fromlist=["admin"]).admin)    # /api/admin/monitoring
    app.include_router(dcf_api.router)
    app.include_router(__import__("finlit.stress.router", fromlist=["router"]).router)   # /api/stress/*: Stress Lab (Platinum only: stress/router.py is_platinum)
    app.include_router(options_api.router)
    app.include_router(results_api.router)
    app.include_router(mcp_server.router)   # POST /mcp (MCP for AI assistants) and /.well-known/mcp.json: before the site-backend catch-all and the website
    app.include_router(mcp_server.admin)   # /api/admin/mcp-stats
    from . import crawlers
    app.include_router(errortrack.admin)   # /api/admin/errors (task #672): errors today, server and browser, by fingerprint (Console > Monitoring)
    app.include_router(crawlers.admin)     # /api/admin/crawlers (task #678): crawler visits per bot per day
    from . import guardcount
    app.include_router(guardcount.admin)   # /api/admin/model-guard (task #720): how often the model guard turned a reader away
    app.include_router(__import__("finlit.prism_technical", fromlist=["router"]).router)   # GET /api/technicals/status: public, read-only (when the technical views were last refreshed, and the bar dates held)
    app.include_router(__import__("finlit.breadth", fromlist=["router"]).router)   # GET /api/sectors/breadth (Phase 2 pack 01, flag p2_breadth): before sector_api, whose /api/sectors/{slug} would otherwise claim it
    app.include_router(__import__("finlit.rotation_sets", fromlist=["router"]).router)   # GET /api/rotation?show=size|list (Phase 2 pack 02, flag p2_rotation_sets): before sector_api; every other show is handed to sector_api.rotation_map unchanged
    app.include_router(__import__("finlit.open_access", fromlist=["router"]).router)   # /api/open-access, /api/sectors/open (before /api/sectors/{slug}): what a visitor may open (task #961)
    app.include_router(__import__("finlit.sector_api", fromlist=["router"]).router)   # /api/sectors, /api/sectors/{slug}, /api/sectors/status, /api/technicals/{symbol}/sector: static JSON the nightly refresh-sectors job writes
    app.include_router(prism.router)   # /api/prism/*: the members' door to the site backend's administrator-only /api/premium-reports
    app.include_router(__import__("finlit.outlook.router", fromlist=["router"]).router)   # /api/outlook/{symbol}: Gold profit and revenue forecasting
    app.include_router(__import__("finlit.forecast.router", fromlist=["router"]).router)  # /api/forecast/{symbol}: the tested estimates with measured ranges (docs/forecast/API.md)
    app.include_router(__import__("finlit.mfportfolio.api", fromlist=["router"]).router)   # /api/me/mf-portfolio: My mutual funds (before the site-backend catch-all)
    app.include_router(__import__("finlit.myinvest.api", fromlist=["router"]).router)   # POST /api/me/all-investments: All my investments (task #137)
    app.include_router(__import__("finlit.portfolio_pages.api", fromlist=["router"]).router)   # /api/me/portfolio-pages/{page} and /api/me/whats-new: the four portfolio pages (task #929)
    app.include_router(__import__("finlit.alerts2.api", fromlist=["router"]).router)   # /api/alerts/v2/*: the new Alerts feature (task #958; switch alerts_v2)
    app.include_router(__import__("finlit.alerts2.contacts", fromlist=["router"]).router)   # /api/alerts/v2/whatsapp* and /api/webhooks/whatsapp: WhatsApp through Meta (task #958)
    app.include_router(__import__("finlit.alerts2.admin", fromlist=["router"]).router)   # /api/admin/alerts2/*: the team's news review page, Community posts and settings (task #958)
    app.include_router(__import__("finlit.myreport.api", fromlist=["router"]).router)   # /api/me/report, /api/me/reports: My investments report (task #957; switch my_report)
    app.include_router(__import__("finlit.swot.api", fromlist=["router"]).router)   # /api/me/portfolio-summary: the AI portfolio summary (SWOT), task #551
    app.include_router(__import__("finlit.etfportfolio.api", fromlist=["router"]).router)   # /api/me/etf-portfolio: ETF portfolio, task #136 (before the site-backend catch-all)
    app.include_router(__import__("finlit.calendar_feed", fromlist=["router"]).router)   # /api/me/calendar and /api/calendar/<token>.ics: task #297, Google Calendar
    app.include_router(__import__("finlit.push.api", fromlist=["router"]).router)   # /api/push/*: web push on the installable app (task #854, FinLit AI plan D15)
    app.include_router(__import__("finlit.portfolio_overview", fromlist=["router"]).router)   # POST /api/portfolio/overview: Equity portfolio page, before the site-backend catch-all
    app.include_router(__import__("finlit.portfolio_page.api", fromlist=["router"]).router)
    app.include_router(__import__("finlit.ask.check", fromlist=["admin"]).admin)   # /api/admin/ask-check: the Answer check (Console > FinLit AI)
    app.include_router(__import__("finlit.ask.engine", fromlist=["admin"]).admin)   # /api/admin/ask-engine: Claude, ChatGPT or both (Console > FinLit AI)
    app.include_router(__import__("finlit.ask.scorecard", fromlist=["admin"]).admin)   # /api/admin/ai-scorecard: the FinLit AI plan's eight measures (task #761)
    app.include_router(__import__("finlit.research", fromlist=["router"]).router)
    app.include_router(__import__("finlit.company_docs", fromlist=["router"]).router)   # /api/company-docs: one document per listed company (task #807, A4)   # /api/research: research on demand, no outside model (task #804, D5)
    app.include_router(__import__("finlit.research", fromlist=["router"]).router)   # /api/research: research on demand, no outside model (task #804, D5)
    app.include_router(__import__("finlit.world.local_lines", fromlist=["admin"]).admin)   # /api/admin/world-local: plan F3's world one-liners measure (task #852)
    app.include_router(__import__("finlit.connections", fromlist=["router"]).router)   # /api/connections: the connection map (task #811, D4)
    app.include_router(__import__("finlit.ai_modes", fromlist=["admin"]).admin)   # /api/admin/ai-modes: outside / local / off per AI feature (task #794, F2)
    app.include_router(__import__("finlit.ai.costlog", fromlist=["router"]).router)   # /api/admin/ai-costs: what the background AI features cost (12 Dec 2026)
    app.include_router(__import__("finlit.ask.filingpage", fromlist=["router"]).router)   # task #840 (D7): GET /api/filings/{id}/{page}, a filing page from an answer's figure
    app.include_router(__import__("finlit.ask.opencards", fromlist=["router"]).router)   # task #827 (FinLit AI E1): POST /api/ask/card, answer cards for visitors and the Free plan
    app.include_router(__import__("finlit.ask.api", fromlist=["router"]).router)   # /api/ask: Ask FinLit AI, answered from FinLit's data (before the site-backend catch-all)   # POST /api/portfolio/page: the new Equity portfolio page figures (names only)
    app.include_router(__import__("finlit.ask.history", fromlist=["router"]).router)   # /api/ask/history: the member's FinLit AI history (task #349 PR 2)
    app.include_router(__import__("finlit.mailer", fromlist=["router"]).router)   # /api/admin/mail and /api/mail/unsubscribe: mail from contact@ through SES (task #387), before the site-backend catch-all
    app.include_router(__import__("finlit.scores_export_api", fromlist=["router"]).router)   # /internal/export/scores: the nightly scores export for the owner's archive (task #326), before the website
    __import__("finlit.indexnow", fromlist=["mount"]).mount(app, settings)   # /<key>.txt: the IndexNow key file (task #664), before both catch-alls
    if settings.site_api_url:
        register_catch_all(app, settings.site_api_url)  # last: everything the research API does not own
    if settings.frontend_dist:  # one container serves the website and the API (see finlit/web.py)
        mount_frontend(app, Path(settings.frontend_dist), Path(settings.asset_archive_dir) if settings.asset_archive_dir else None)
    return app

