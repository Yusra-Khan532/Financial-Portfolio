"""Gold-plan market and fundamentals tools.

The data comes from the site backend's FinEdge feeds (market events, indices, commodities, raw fundamentals). Those feeds are slow on
the first call, so this gateway keeps every answer in Redis and serves it instantly: fresh for a few minutes, then "stale while
revalidate" for a day (the member gets the saved copy at once and a background call refreshes it). A warmer keeps the default views
hot, so the pages open in well under a second. Gold members and administrators only; the check is made here, not in the browser.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import json
import logging
import re
import time
import gzip
import hashlib as _hashlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional, Tuple

import httpx
from fastapi import APIRouter, Depends, Query, Request, Response

from .auth.entitlements import has, sees_all
from .auth.routes import NO_STORE, Ctx, fail, secure_ctx
from .background import spawn

log = logging.getLogger("finlit.premium")
router = APIRouter(prefix="/api/premium")

FRESH_SECONDS = {"markets": 300, "commodities": 900, "fundamentals": 900, "search": 3600}
STALE_SECONDS = 24 * 3600
# Task #923, B5 (22 Dec 2026): FinEdge's feed ends (finedge_end.py). Every good answer is also kept, compressed, well past the day-long copy,
# so that once the provider stops a member sees the last figures with their date, never an error. Redis on the 2 GB server has a fixed
# maxmemory (256 MB, allkeys-lru, deploy/aws/docker-compose.aws.yml) shared with the live caches and sessions, and the views a member can ask
# for are unbounded (any company x basis x period, any search, any date window), so the kept copies have a hard total:
#   - one Redis hash KEPT_HASH (field: the view's key, value: when fetched + the compressed answer), an index KEPT_INDEX (oldest first) and a
#     byte counter KEPT_BYTES;
#   - a copy larger than KEPT_MAX_BYTES compressed is not kept;
#   - past KEPT_BUDGET_BYTES or KEPT_MAX_KEYS the oldest copies are dropped first, so the total never passes the budget (worst case about
#     KEPT_BUDGET_BYTES + KEPT_MAX_BYTES + the index, under 9 MB, 3.5 % of maxmemory);
#   - a copy older than KEPT_SECONDS is not served; the three keys expire KEPT_SECONDS after the last copy was kept.
# If Redis evicts the hash under pressure, the index and counter are reset with it at the next keep; if it evicts the counter or the index
# alone, both are rebuilt from the copies. Redis keeps nothing across a restart (no persistence), so these copies are a fallback, never the
# only record: FinLit's durable copy of FinEdge is finedge_raw.
KEPT_SECONDS = 120 * 24 * 3600
KEPT_MAX_BYTES = 128 * 1024
KEPT_BUDGET_BYTES = 8 * 1024 * 1024
KEPT_MAX_KEYS = 800
KEPT_HASH, KEPT_INDEX, KEPT_BYTES = "prem:kept", "prem:kept:idx", "prem:kept:bytes"
# The durable copy (migration 336, premium_kept): Redis keeps nothing across a restart, so each view's last good answer is also in Postgres,
# read only when Redis has none. Bounded for the server's tight database: at most DB_MAX_ROWS rows and DB_BUDGET_BYTES of answers, the oldest
# pruned first; written only when the answer changed or DB_REFRESH_S after the last write.
DB_MAX_ROWS = 400
DB_BUDGET_BYTES = 4 * 1024 * 1024
DB_REFRESH_S = 24 * 3600
UNAVAILABLE = "This data is temporarily unavailable, and FinLit holds no earlier copy of this view. Please try again later."
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SECTIONS = ("ipo", "results", "announcements", "transcripts", "indices", "valuations")


async def premium_ctx(request: Request, ctx: Ctx = Depends(secure_ctx)) -> Ctx:
    if not sees_all(ctx) and not has(ctx.plan, "gold"):
        raise fail(403, "plan_required", "The market and fundamentals dashboards are part of the Gold plan.", plan="gold")
    return ctx


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def gateway_token(secret: str, ttl: int = 120, sub: str = "premium-gateway") -> str:
    """A short-lived token the site backend accepts; it never leaves this server. `sub` names who it is for (FinLit Prism binds its
    signed snapshots to it, so the PDF of a report must be asked for with the same subject)."""
    now = int(time.time())
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps({"sub": sub, "role": "admin", "iat": now, "exp": now + ttl}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest())
    return f"{head}.{body}.{sig}"


def _client(app) -> httpx.AsyncClient:
    client = getattr(app.state, "premium_client", None)
    if client is None:
        client = app.state.premium_client = httpx.AsyncClient(base_url=app.state.settings.site_api_url, timeout=httpx.Timeout(45.0, connect=10.0),
                                                              limits=httpx.Limits(max_connections=12))
    return client


def _key(path: str, params: Dict[str, str]) -> str:
    raw = path + "?" + "&".join(f"{k}={params[k]}" for k in sorted(params))
    return "prem:" + hashlib.sha1(raw.encode()).hexdigest()  # nosec B324 - cache key, not security


async def _upstream(app, path: str, params: Dict[str, str], timeout: Optional[float] = None) -> Tuple[int, bytes]:
    settings = app.state.settings
    if not settings.site_api_url or len(settings.cms_jwt_secret.encode()) < 32:
        return 503, json.dumps({"detail": "This tool is not connected yet."}).encode()
    try:
        extra = {} if timeout is None else {"timeout": httpx.Timeout(timeout, connect=10.0)}      # a background build (Stress Lab) may wait longer than a member does
        r = await _client(app).get(path, params=params, headers={"Authorization": "Bearer " + gateway_token(settings.cms_jwt_secret)}, **extra)
    except httpx.HTTPError as exc:
        log.warning("premium upstream unreachable: %s", type(exc).__name__)
        return 502, json.dumps({"detail": "The data provider is not answering. Please try again in a moment."}).encode()
    if r.status_code != 200:
        log.warning("premium upstream %s for %s answered %s", path, params.get("query") or params.get("symbol") or "", r.status_code)      # the reason a company is "not ready" has to be findable
    return r.status_code, r.content


ERR_SECONDS = 900


async def _refresh(app, key: str, path: str, params: Dict[str, str], fresh: int, timeout: Optional[float] = None) -> Optional[bytes]:
    """Fetch once even when many members ask together, and store the answer. `timeout` (seconds) lets a background caller wait longer than the usual 45; when the provider
    does not answer with 200, what it said is kept under key + ":err" for a quarter of an hour, so the caller can say why."""
    redis = app.state.store.redis
    lock = key + ":lock"
    got = await redis.set(lock, "1", nx=True, ex=int(max(50, (timeout or 45) + 10)))
    if not got:
        for _ in range(100 if timeout is None else int(timeout / 0.3) + 10):  # someone else is fetching: wait for their answer instead of a second slow call
            await asyncio.sleep(0.3)
            cached = await redis.get(key)
            if cached:
                return json.loads(cached)["b"].encode()
            if not await redis.exists(lock):
                break
    status, body = await _upstream(app, path, params, timeout)
    try:
        if status == 200:
            await redis.set(key, json.dumps({"t": time.time(), "f": fresh, "b": body.decode()}), ex=STALE_SECONDS)
            await keep(redis, key, body)
            await keep_durable(getattr(app.state.store, "pool", None), key, path, body)
            await redis.delete(key + ":err")
        else:
            await redis.set(key + ":err", f"provider answered {status}: " + body[:160].decode("utf-8", "replace"), ex=ERR_SECONDS)
        await redis.delete(lock)
    except Exception:
        pass
    return body if status == 200 else None


async def keep(redis, key: str, body: bytes, at: Optional[float] = None) -> bool:
    """Keeps a good answer as the last copy (task #923): compressed, with the time it was fetched, inside the hard total (KEPT_BUDGET_BYTES,
    KEPT_MAX_KEYS; the oldest copies dropped first). Never raises; False when not kept."""
    try:
        now = at or time.time()
        value = json.dumps({"t": now}).encode() + b"\n" + gzip.compress(body)
        if len(value) > KEPT_MAX_BYTES:
            return False
        if not await redis.exists(KEPT_HASH):          # first copy, or Redis evicted the hash: start the index and the count afresh
            await redis.delete(KEPT_INDEX, KEPT_BYTES)
        elif await redis.get(KEPT_BYTES) is None or not await redis.exists(KEPT_INDEX):
            await _recount(redis)                       # LRU evicted the counter or the index but not the copies: rebuilt from the copies
        old = int(await redis.hstrlen(KEPT_HASH, key) or 0)
        await redis.hset(KEPT_HASH, key, value)
        await redis.zadd(KEPT_INDEX, {key: now})
        total = int(await redis.incrby(KEPT_BYTES, len(value) - old))
        count = int(await redis.zcard(KEPT_INDEX))
        while total > KEPT_BUDGET_BYTES or count > KEPT_MAX_KEYS:
            popped = await redis.zpopmin(KEPT_INDEX, 1)
            if not popped:
                break
            gone = popped[0][0]
            gone = gone.decode() if isinstance(gone, bytes) else gone
            size = int(await redis.hstrlen(KEPT_HASH, gone) or 0)
            await redis.hdel(KEPT_HASH, gone)
            total = int(await redis.incrby(KEPT_BYTES, -size))
            count -= 1
        for k in (KEPT_HASH, KEPT_INDEX, KEPT_BYTES):
            await redis.expire(k, KEPT_SECONDS)
        return await redis.hexists(KEPT_HASH, key)
    except Exception:
        return False


async def keep_durable(pool, key: str, path: str, body: bytes, at: Optional[float] = None) -> bool:
    """The view's answer in premium_kept (migration 336): written only when it changed (sha256) or the row is DB_REFRESH_S old, then the
    oldest rows past DB_MAX_ROWS or DB_BUDGET_BYTES pruned. True when a row was written. Never raises."""
    if pool is None:
        return False
    try:
        packed = gzip.compress(body)
        if len(packed) > KEPT_MAX_BYTES:
            return False
        sha = _hashlib.sha256(body).hexdigest()
        when = datetime.fromtimestamp(at or time.time(), timezone.utc)
        async with pool.acquire() as conn:
            wrote = await conn.fetchval(
                "INSERT INTO premium_kept (view_key, path, body_gz, sha256, bytes, fetched_at) VALUES ($1, $2, $3, $4, $5, $6) "
                "ON CONFLICT (view_key) DO UPDATE SET path = EXCLUDED.path, body_gz = EXCLUDED.body_gz, sha256 = EXCLUDED.sha256, "
                "bytes = EXCLUDED.bytes, fetched_at = EXCLUDED.fetched_at "
                "WHERE premium_kept.sha256 <> EXCLUDED.sha256 OR premium_kept.fetched_at < EXCLUDED.fetched_at - make_interval(secs => $7) "
                "RETURNING 1", key, path[:200], packed, sha, len(packed), when, float(DB_REFRESH_S))
            if wrote:
                await conn.execute(
                    "WITH ranked AS (SELECT view_key, sum(bytes) OVER w AS run, row_number() OVER w AS n FROM premium_kept "
                    "WINDOW w AS (ORDER BY fetched_at DESC, view_key)) "
                    "DELETE FROM premium_kept p USING ranked r WHERE p.view_key = r.view_key AND (r.run > $1 OR r.n > $2)",
                    DB_BUDGET_BYTES, DB_MAX_ROWS)
        return bool(wrote)
    except Exception as exc:
        log.warning("premium copy not kept in the database: %s", type(exc).__name__)
        return False


async def durable_copy(pool, key: str) -> Optional[Tuple[bytes, float]]:
    """(answer, fetched at) from premium_kept, or None. Never raises."""
    if pool is None:
        return None
    try:
        async with pool.acquire() as conn:
            row = await conn.fetchrow("SELECT body_gz, fetched_at FROM premium_kept WHERE view_key = $1", key)
        if row is None:
            return None
        return gzip.decompress(bytes(row["body_gz"])), row["fetched_at"].timestamp()
    except Exception as exc:
        log.warning("premium copy not read from the database: %s", type(exc).__name__)
        return None


async def _recount(redis) -> None:
    """The index and the byte count rebuilt from the kept copies themselves (at most KEPT_MAX_KEYS of them, about 8 MB: rare)."""
    copies = await redis.hgetall(KEPT_HASH) or {}
    index, total = {}, 0
    for field, value in copies.items():
        field = field.decode() if isinstance(field, bytes) else field
        try:
            index[field] = float(json.loads(bytes(value).partition(b"\n")[0])["t"])
        except Exception:
            index[field] = 0.0                          # unreadable: oldest, the first to go
        total += len(value)
    await redis.delete(KEPT_INDEX, KEPT_BYTES)
    if index:
        await redis.zadd(KEPT_INDEX, index)
    await redis.incrby(KEPT_BYTES, total)


def kept_body(raw: bytes) -> Tuple[bytes, float]:
    """(the answer as kept, when it was fetched). Pure."""
    head, _, packed = bytes(raw).partition(b"\n")
    return gzip.decompress(packed), float(json.loads(head)["t"])


def labelled(body: bytes, at: float) -> bytes:
    """The kept answer with its date: an object answer gains `keptCopy` (its other keys untouched, so every page reads it as before); a list
    answer is served as it is (its date goes in the headers). Pure."""
    when = datetime.fromtimestamp(at, timezone.utc)
    try:
        data: Any = json.loads(body)
    except ValueError:
        return body
    if not isinstance(data, dict):
        return body
    day = when.astimezone(timezone(timedelta(hours=5, minutes=30)))     # the date in India
    data["keptCopy"] = {"asOf": when.isoformat(timespec="seconds"), "note": f"provider figures as of {day.day} {day.strftime('%b %Y')}",
                        "why": "The data provider did not answer; this is the last copy FinLit kept."}
    return json.dumps(data, ensure_ascii=False).encode()


async def serve_kept(redis, key: str, pool=None) -> Optional[Response]:
    """The last kept copy, labelled with its date, or None when there is none: Redis first; when Redis has none (after a restart, or evicted),
    the database's copy (premium_kept), which is put back into Redis for the next member."""
    got = None
    try:
        raw = await redis.hget(KEPT_HASH, key)
        if raw:
            got = kept_body(raw)
    except Exception:
        got = None
    source = "kept"
    if got is None:
        got = await durable_copy(pool, key)
        source = "kept-db"
        if got is not None:
            await keep(redis, key, got[0], at=got[1])
    if got is None:
        return None
    body, at = got
    if time.time() - at > KEPT_SECONDS:
        return None
    age = int(time.time() - at)
    return Response(content=labelled(body, at), media_type="application/json",
                    headers={**NO_STORE, "X-Cache": source, "X-Data-Age": str(age), "X-Data-As-Of": datetime.fromtimestamp(at, timezone.utc).isoformat(timespec="seconds")})


async def cached_get(request: Request, kind: str, path: str, params: Dict[str, str]) -> Response:
    app = request.app
    key, fresh = _key(path, params), FRESH_SECONDS[kind]
    redis = app.state.store.redis
    try:
        raw = await redis.get(key)
    except Exception:
        raw = None
    if raw:
        hit = json.loads(raw)
        age = time.time() - hit["t"]
        if age > fresh:
            spawn(_refresh(app, key, path, params, fresh))  # serve the saved copy now, update behind the scenes
        return Response(content=hit["b"], media_type="application/json", headers={**NO_STORE, "X-Cache": "hit" if age <= fresh else "stale", "X-Data-Age": str(int(age))})
    status, body = await _upstream(app, path, params)
    if status == 200:
        try:
            await redis.set(key, json.dumps({"t": time.time(), "f": fresh, "b": body.decode()}), ex=STALE_SECONDS)
        except Exception:
            pass
        await keep(redis, key, body)
        spawn(keep_durable(getattr(app.state.store, "pool", None), key, path, body))   # off the member's path
        return Response(content=body, media_type="application/json", headers={**NO_STORE, "X-Cache": "miss"})
    if status in (400, 404, 422):
        return Response(content=body, status_code=status, media_type="application/json", headers=NO_STORE)
    # Anything else (the provider refusing our key, timing out, failing; after its last day its feed has ended) is the provider's problem, never the
    # member's session: the last copy FinLit kept, labelled with its date (task #923, B5); only with no copy at all the friendly error, which says so
    kept = await serve_kept(redis, key, getattr(app.state.store, "pool", None))
    if kept is not None:
        return kept
    raise fail(502, "provider_unavailable", UNAVAILABLE)


def _date(v: Optional[str]) -> Optional[str]:
    if v is None or v == "":
        return None
    if not DATE.match(v):
        raise fail(400, "bad_request", "Use dates like 2026-10-19.")
    return v


@router.get("/markets/{section}")
async def markets(request: Request, section: str, from_date: Optional[str] = None, to_date: Optional[str] = None,
                  symbol: Optional[str] = Query(None, max_length=30, pattern=r"^[A-Za-z0-9.&-]*$"),
                  index_symbol: Optional[str] = Query(None, max_length=60, pattern=r"^[A-Za-z0-9_.& -]*$"), _ctx: Ctx = Depends(premium_ctx)):
    if section not in SECTIONS:
        raise fail(404, "not_found", "Unknown market section.")
    params = {k: v for k, v in {"from_date": _date(from_date), "to_date": _date(to_date), "symbol": symbol or None, "index_symbol": index_symbol or None}.items() if v}
    return await cached_get(request, "markets", f"/api/market-data/{section}", params)


@router.get("/commodities")
async def commodities(request: Request, category: str = Query("monthly_index", pattern=r"^(monthly_index|core_infra)$"), _ctx: Ctx = Depends(premium_ctx)):
    return await cached_get(request, "commodities", "/api/commodities", {"category": category})


@router.get("/commodities/{code}")
async def commodity(request: Request, code: str, _ctx: Ctx = Depends(premium_ctx)):
    if not re.fullmatch(r"[0-9]{1,12}", code):
        raise fail(400, "bad_request", "Select a valid commodity code.")
    return await cached_get(request, "commodities", f"/api/commodities/{code}", {})


@router.get("/fundamentals/search")
async def fundamentals_search(request: Request, query: str = Query(..., min_length=2, max_length=80), _ctx: Ctx = Depends(premium_ctx)):
    return await cached_get(request, "search", "/api/stocks/admin/fundamentals/search", {"query": query.strip().lower()})


@router.get("/fundamentals/browse")
async def fundamentals_browse(request: Request, group: str = Query(..., pattern=r"^(sector|industry)$"), value: str = Query(..., min_length=1, max_length=120),
                              _ctx: Ctx = Depends(premium_ctx)):
    return await cached_get(request, "search", "/api/stocks/admin/fundamentals/browse", {"group": group, "value": value.strip()})


@router.get("/fundamentals")
async def fundamentals(request: Request, query: str = Query(..., min_length=2, max_length=80),
                       statement_type: str = Query("consolidated", pattern=r"^(consolidated|standalone)$"),
                       period: str = Query("yearly", pattern=r"^(yearly|quarterly)$"), _ctx: Ctx = Depends(premium_ctx)):
    return await cached_get(request, "fundamentals", "/api/stocks/admin/fundamentals", {"query": query.strip(), "statement_type": statement_type, "period": period})


WARM = [("/api/market-data/ipo", {}), ("/api/market-data/results", {}), ("/api/market-data/announcements", {}), ("/api/market-data/transcripts", {}),
        ("/api/market-data/indices", {}), ("/api/commodities", {"category": "monthly_index"}), ("/api/commodities", {"category": "core_infra"})]


async def warmer(app, every: int = 240) -> None:
    """Keep the default dashboard views fresh so the first member of the day does not wait on the data provider."""
    await asyncio.sleep(20)
    while True:
        for path, params in WARM:
            try:
                key = _key(path, params)
                kind = "commodities" if "commodities" in path else "markets"
                raw = await app.state.store.redis.get(key)
                if not raw or time.time() - json.loads(raw)["t"] > FRESH_SECONDS[kind] * 0.6:
                    await _refresh(app, key, path, params, FRESH_SECONDS[kind])
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                log.warning("premium warm-up skipped %s: %s", path, type(exc).__name__)
            await asyncio.sleep(2)
        await asyncio.sleep(every)
