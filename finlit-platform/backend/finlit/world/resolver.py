"""The Global Desk resolver (docs/WORLD.md, Part 22): each fallback group is served from the first healthy source in it.

For a group, the sources are tried in priority order (world_sources.priority, 1 first). A source is passed over, with the reason recorded, when:
    it is switched off in the Console (enabled = false);
    it has no adapter yet (its part has not been built);
    it needs a key that is not set on the server (key_env);
    it is resting after failures (retry_at; the rest doubles from backoff_s after each failure past fail_after, at most 6 hours).
The first source that answers with items newer than its max_age_h serves the group. A source that answers with older items is kept as the
answer only if no source after it has anything fresher. Every attempt writes that source's health (last success or last error, the newest item's
time, the failure count and when it is next tried), so the Console and the public Sources page show the same truth. Because every run starts
again from priority 1, the primary takes over again on the first run after it recovers.

The group's state goes in world_groups: which source serves it, since when, the items it gave (each with its source_id), and what was tried.
If nothing answers, the last items stay (with their own times), and the note says nothing answered.

run_due() is the `world-sources` job (worker command refresh-world-sources): every group with an active source that has an adapter (except the
wire groups, which the world-wire job reads source by source since Part 3, world/wire.py, and the media groups, which the world-news job reads
the same way since Part 4, world/media.py), when the
group's shortest refresh interval has passed; it stops starting groups after --max-minutes. A source failing is recorded, never a failed run.
"""
from __future__ import annotations

import os
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from . import register
from .adapters import SourceError, adapter_for
from .adapters.http import Http

KEEP_ITEMS = 60
MIN_REFRESH_S = 60
REST_CAP_S = 6 * 3600
PUBLIC_CACHE = "world:sources:v1"


def _iso(d: Optional[datetime]) -> Optional[str]:
    return d.astimezone(timezone.utc).isoformat() if d else None


def _ist(d: datetime) -> str:
    return (d.astimezone(timezone(timedelta(hours=5, minutes=30)))).strftime("%d %b %H:%M IST")


async def _succeeded(conn, sid: str, now: datetime, newest: datetime, n: int) -> None:
    await conn.execute("UPDATE world_sources SET last_success_at = $2, last_attempt_at = $2, newest_item_at = $3, items_last = $4, fail_count = 0, "
                       "retry_at = NULL WHERE id = $1", sid, now, newest, n)


async def _failed(conn, sid: str, now: datetime, why: str) -> Optional[datetime]:
    return await conn.fetchval(
        "UPDATE world_sources SET last_error_at = $2, last_attempt_at = $2, last_error = $3, fail_count = fail_count + 1, "
        "retry_at = CASE WHEN fail_count + 1 >= fail_after THEN $2::timestamptz + make_interval(secs => LEAST(backoff_s * power(2, fail_count + 1 - fail_after), $4::float8)) "
        "ELSE NULL END WHERE id = $1 RETURNING retry_at", sid, now, why[:300], float(REST_CAP_S))


async def resolve_group(store, http: Http, grp: str, now: Optional[datetime] = None, force: bool = False) -> Dict[str, Any]:
    """Serve one group. force (the Console's "Check now") also asks a source that is resting after failures; a switched-off source never."""
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE grp = $1 AND status <> 'retired' ORDER BY priority, id", grp)]
        before = await conn.fetchrow("SELECT serving, newest_at FROM world_groups WHERE grp = $1", grp)
    tried: List[Dict[str, Any]] = []
    chosen = best = None
    for row in rows:
        sid = row["id"]
        ad = adapter_for(row)
        if not row["enabled"]:
            tried.append({"id": sid, "outcome": "off", "detail": "switched off in the Console"})
            continue
        if ad is None:
            tried.append({"id": sid, "outcome": "no-adapter", "detail": f"no adapter yet (Part {row['part']})"})
            continue
        if row.get("key_env") and not os.getenv(row["key_env"], "").strip():
            tried.append({"id": sid, "outcome": "no-key", "detail": f"{row['key_env']} is not set on the server"})
            continue
        if not force and row.get("retry_at") and row["retry_at"] > now:
            tried.append({"id": sid, "outcome": "resting", "detail": f"resting after {row['fail_count']} failed attempt(s); next try {_ist(row['retry_at'])}"})
            continue
        try:
            items = await ad.collect(http, row, row.get("newest_item_at"))
        except Exception as e:      # SourceError has a sentence for a person; anything else is named by its type
            why = str(e) if isinstance(e, SourceError) else f"the adapter failed ({type(e).__name__})"
            async with store.pool.acquire() as conn:
                await _failed(conn, sid, now, why)
            tried.append({"id": sid, "outcome": "failed", "detail": why})
            continue
        newest = max(i.as_of for i in items)
        async with store.pool.acquire() as conn:
            await _succeeded(conn, sid, now, newest, len(items))
        fresh = register.is_fresh(row, newest, now)     # weekend hours do not count for a business-day source
        tried.append({"id": sid, "outcome": "ok" if fresh else "stale", "detail": f"{len(items)} item(s), newest {_ist(newest)}" + ("" if fresh else f"; older than {row['max_age_h']} h")})
        if fresh:
            chosen = (row, items, newest)
            break
        if best is None or newest > best[2]:
            best = (row, items, newest)
    chosen = chosen or best
    async with store.pool.acquire() as conn:
        if chosen:
            row, items, newest = chosen
            items = sorted(items, key=lambda i: i.as_of, reverse=True)[:KEEP_ITEMS]
            switched = bool(before and before["serving"] and before["serving"] != row["id"])
            note = (f"{row['name']} took over from {before['serving']}" if switched else f"served by {row['name']}") + (" (nothing fresher answered)" if chosen is best and best else "")
            await conn.execute(
                "INSERT INTO world_groups (grp, serving, serving_since, checked_at, newest_at, items, tried, note) VALUES ($1, $2, $3, $3, $4, $5::jsonb, $6::jsonb, $7) "
                "ON CONFLICT (grp) DO UPDATE SET serving = EXCLUDED.serving, serving_since = CASE WHEN world_groups.serving IS DISTINCT FROM EXCLUDED.serving "
                "THEN EXCLUDED.serving_since ELSE COALESCE(world_groups.serving_since, EXCLUDED.serving_since) END, checked_at = EXCLUDED.checked_at, "
                "newest_at = EXCLUDED.newest_at, items = EXCLUDED.items, tried = EXCLUDED.tried, note = EXCLUDED.note",
                grp, row["id"], now, newest, jsonx.dumps([i.to_json() for i in items]).decode(), jsonx.dumps(tried).decode(), note)
        else:
            note = "no source answered; the last items stay" if before and before["serving"] else "no source has answered yet"
            await conn.execute(
                "INSERT INTO world_groups (grp, checked_at, tried, note) VALUES ($1, $2, $3::jsonb, $4) ON CONFLICT (grp) DO UPDATE SET "
                "checked_at = EXCLUDED.checked_at, tried = EXCLUDED.tried, note = EXCLUDED.note", grp, now, jsonx.dumps(tried).decode(), note)
    try:
        await store.redis.delete(PUBLIC_CACHE)
    except Exception:
        pass
    return {"group": grp, "serving": chosen[0]["id"] if chosen else (before["serving"] if before else None), "answered": bool(chosen),
            "switched": bool(chosen and before and before["serving"] and before["serving"] != chosen[0]["id"]), "tried": tried, "note": note}


async def due_groups(store, now: Optional[datetime] = None, everything: bool = False) -> List[str]:
    """Groups the job serves: those with an active, switched-on source that has an adapter; due when the shortest refresh interval among those
    sources has passed since the group was last checked (most overdue first). everything: every group with such a source, due or not."""
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status = 'active' AND enabled")]
        checked = {r["grp"]: r["checked_at"] for r in await conn.fetch("SELECT grp, checked_at FROM world_groups")}
    every: Dict[str, int] = {}
    for r in rows:
        if register.is_wire(r):        # Part 3: the world-wire job reads every wire source on its own pace (world/wire.py, D33)
            continue
        if register.is_media(r):       # Part 4: the world-news job reads every media source on its own pace (world/media.py, D53)
            continue
        if adapter_for(r) is not None:
            every[r["grp"]] = min(every.get(r["grp"], 10 ** 9), max(MIN_REFRESH_S, int(r["refresh_s"]) or MIN_REFRESH_S))
    due = []
    for g, secs in every.items():
        last = checked.get(g)
        late = (now - last).total_seconds() - secs if last else float("inf")
        if everything or late >= -30:      # half a minute early is on time (the job is started on a 15-minute clock)
            due.append((late, g))
    return [g for _, g in sorted(due, key=lambda x: (-x[0], x[1]))]


async def run_due(store, max_minutes: float = 3.0, http: Optional[Http] = None, now: Optional[datetime] = None) -> Dict[str, Any]:
    started = time.monotonic()
    groups = await due_groups(store, now)
    done: Dict[str, Any] = {}
    left: List[str] = []
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None))
    try:
        for g in groups:
            if time.monotonic() - started > max_minutes * 60:
                left.append(g)
                continue
            r = await resolve_group(store, http, g, now)
            done[g] = {"serving": r["serving"], "answered": r["answered"], "switched": r["switched"]}
    finally:
        if own:
            await http.close()
    silent = [g for g, r in done.items() if not r["answered"]]
    return {"status": "ok" if not silent and not left else "partial", "groups": done, "unanswered": silent, "notReached": left,
            "requests": http.calls, "seconds": round(time.monotonic() - started, 1)}
