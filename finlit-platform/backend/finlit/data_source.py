"""Part 13 (30 Nov 2026): the data source switch's own records (migration 161): the mode of each dataset, the switch log with one-click undo, the
"FinEdge refused the key" state, the shadow comparison (nightly and live sample) and the ready-to-switch summary. finlit/dataplatform.py does
the routing; this module keeps the tables and publishes the modes to every process through Redis (dataplatform.REDIS_KEY).

The nightly shadow job (`shadow-compare`) makes no FinEdge call: for every company FinLit holds, it takes the stored FinEdge answer of each dataset
in shadow (finedge_raw, the raw copy) and asks the platform the same request, then compares with the 0.5% rule. A dataset is ready to switch
after DATA_SOURCE_READY_NIGHTS clean nights in a row (4 for the 13-14 Dec cut-over)."""
from __future__ import annotations

import asyncio
import csv
import gzip
import io
import json
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

from . import compare_classify as cc
from . import dataplatform as dp
from .dataplatform_compare import compare_payloads, side_by_side
from .normalize.events import corporate_actions

log = logging.getLogger("finlit.data_source")
IST = ZoneInfo("Asia/Kolkata")
READY_NIGHTS = int(os.getenv("DATA_SOURCE_READY_NIGHTS", "4"))
CLEAN_RATE = float(os.getenv("DATA_SOURCE_CLEAN_RATE", "99.5"))     # % of compared requests whose every figure is within 0.5%
MIN_COMPARED = 20                       # a night with fewer comparisons (and the dataset has more) is not counted as clean
DIFFS_PER_NIGHT = 200                   # worst differences kept per night, dataset and source
NIGHT_HOURS = (0, 7)                    # the nightly comparison runs 00:00-07:00 IST
NIGHT_PACE_S = 0.2                      # between platform requests at night
META_CURSOR = "data-source:shadow-cursor"
META_SLICES = "data-source:shadow-slices"   # per night and dataset: which slice it compared and how many companies it held
# for #899 (21 Dec 2026, the owner's Console reading: most datasets last compared a whole night on 16-17 Dec): a night counted only when every
# company's stored answer was compared, datasets one after another, 45 minutes a run, 00:00-07:00 IST only, so the large per-company datasets
# (peers, price ratios, profile, ratios, segments, shareholding, statements) never finished a night. The coordinator's decision: each night compares
# one of SLICES disjoint slices of the companies (by the first byte of md5 of the company, the same every night), rotating from SLICE_FROM, so
# SLICES nights in a row together cover every company FinLit holds; each night is shown as "slice k of n, N companies", never as a full comparison.
SLICES = int(os.getenv("DATA_SOURCE_SLICES", "4"))
SLICE_FROM = date(2026, 12, 21)             # the night of 21/22 Dec compares slice 1


def slice_of(night: date, n: int = 0) -> int:
    """The slice (0-based) a night compares: rotating from SLICE_FROM. Pure: tested."""
    n = n or SLICES
    return (night - SLICE_FROM).days % n


def night_of(now: Optional[datetime] = None) -> date:
    """The night a time belongs to: 12:00 IST one day to 11:59 the next is the night that started on the first day."""
    t = (now or datetime.now(timezone.utc)).astimezone(IST)
    return (t - timedelta(hours=12)).date()


# ------------------------------------------------------------------------------------------------ modes, log, state
async def load(conn) -> Dict[str, Any]:
    rows = {r["dataset"]: dict(r) for r in await conn.fetch("SELECT dataset, mode, changed_by, changed_at FROM data_source_mode")}
    st = await conn.fetchval("SELECT body FROM data_source_state WHERE key = 'finedge'")
    st = json.loads(st) if isinstance(st, str) else st
    return {"modes": {d: rows[d]["mode"] for d in dp.DATASET_NAMES if d in rows}, "rows": rows,
            "refused": (st or {}).get("refused") if st else None}


def _publish_body(state: Dict[str, Any]) -> Dict[str, Any]:
    return {"modes": {k: v for k, v in state["modes"].items() if v != "finedge"}, "refused": state.get("refused"), "at": int(time.time())}


async def publish(conn, redis) -> Dict[str, Any]:
    """Postgres is the truth; Redis carries it to every process (each reads it once a minute). A refusal confirmed after the last 'FinEdge
    answers again' that only Redis holds (Postgres failed when it was confirmed) is written to Postgres here, so it is never erased; an older
    copy in Redis is not brought back."""
    try:
        raw = await redis.get(dp.REDIS_KEY)
        seen = (json.loads(raw) if raw else {}).get("refused")
    except Exception:
        seen = None
    if seen and seen.get("since"):
        cleared = await conn.fetchval("SELECT body ->> 'at' FROM data_source_state WHERE key = 'finedge-cleared'")
        if not cleared or str(seen["since"]) > cleared:
            await dp.record_refused(seen, conn)
    state = await load(conn)
    body = _publish_body(state)
    try:
        await redis.set(dp.REDIS_KEY, json.dumps(body))
    except Exception as exc:   # every process keeps its last modes for 5 minutes, then finedge; the supervisor publishes again each minute
        log.warning("data source modes not published: %s", type(exc).__name__)
    dp.apply_snapshot(body)
    return state


async def sync(pool, redis) -> Dict[str, Any]:
    """Each supervisor minute: a refused key found by any process (in Redis) is kept in Postgres; then Postgres is published to Redis again
    (Redis restarted, a write that failed). Never raises."""
    try:
        async with pool.acquire() as conn:
            return await publish(conn, redis)
    except Exception as exc:
        log.warning("data source sync failed: %s", type(exc).__name__)
        return {}


async def _set(conn, actor: str, dataset: str, mode: str, via: str, undo_of: Optional[int] = None, batch: Optional[str] = None) -> Optional[int]:
    old = await conn.fetchval("SELECT mode FROM data_source_mode WHERE dataset = $1", dataset) or "finedge"
    if old == mode:
        return None
    await conn.execute("INSERT INTO data_source_mode (dataset, mode, changed_by, changed_at) VALUES ($1, $2, $3, now()) ON CONFLICT (dataset) DO UPDATE "
                       "SET mode = EXCLUDED.mode, changed_by = EXCLUDED.changed_by, changed_at = now()", dataset, mode, actor)
    return await conn.fetchval("INSERT INTO data_source_log (actor, dataset, from_mode, to_mode, via, undo_of, batch) VALUES ($1, $2, $3, $4, $5, $6, $7) RETURNING id",
                               actor, dataset, old, mode, via, undo_of, batch)


async def set_mode(pool, redis, actor: str, dataset: str, mode: str) -> Dict[str, Any]:
    if dataset not in dp.DATASET_NAMES or mode not in dp.MODES:
        raise ValueError("unknown dataset or mode")
    async with pool.acquire() as conn, conn.transaction():
        changed = await _set(conn, actor, dataset, mode, "dataset")
    async with pool.acquire() as conn:
        await publish(conn, redis)
    return {"changed": [dataset] if changed else []}


async def set_main(pool, redis, actor: str, target: str, include_not_ready: bool = False) -> Dict[str, Any]:
    """The main switch: 'finedge' puts every dataset back on FinEdge; 'platform' moves every dataset that is ready (all of them when the admin
    ticks 'include not-ready datasets')."""
    if target not in ("finedge", "platform"):
        raise ValueError("unknown target")
    async with pool.acquire() as conn:
        ready = {r["dataset"]: r["ready"] for r in await readiness(conn)}
    import uuid
    batch = uuid.uuid4().hex
    changed, skipped = [], []
    async with pool.acquire() as conn, conn.transaction():
        for ds in dp.DATASET_NAMES:
            if target == "platform" and not ready.get(ds) and not include_not_ready:
                skipped.append(ds)
                continue
            if await _set(conn, actor, ds, target, "main", batch=batch):
                changed.append(ds)
    async with pool.acquire() as conn:
        await publish(conn, redis)
    return {"changed": changed, "skippedNotReady": skipped}


async def undo(pool, redis, actor: str, log_id: int, platform_ok: bool = True) -> Dict[str, Any]:
    """One click: the dataset goes back to the mode it had before that switch (recorded as a new switch). A main-switch row undoes that whole
    main switch (every dataset it moved), and only datasets still in the mode it set."""
    async with pool.acquire() as conn, conn.transaction():
        row = await conn.fetchrow("SELECT id, dataset, from_mode, to_mode, via, batch FROM data_source_log WHERE id = $1", log_id)
        if row is None or row["dataset"] not in dp.DATASET_NAMES:
            raise ValueError("nothing to undo")
        rows = [row]
        if row["via"] == "main" and row["batch"]:
            rows = await conn.fetch("SELECT id, dataset, from_mode, to_mode FROM data_source_log WHERE batch = $1 ORDER BY id", row["batch"])
        current = {r["dataset"]: await conn.fetchval("SELECT mode FROM data_source_mode WHERE dataset = $1", r["dataset"]) or "finedge" for r in rows}
        todo = [r for r in rows if current[r["dataset"]] == r["to_mode"]]   # only datasets still where that switch put them
        if not platform_ok and any(r["from_mode"] == "platform" for r in todo):
            raise PermissionError("Set DATA_PLATFORM_API_KEY on the server first: undoing this would put a dataset on the platform.")
        changed = []
        for r in todo:
            if await _set(conn, actor, r["dataset"], r["from_mode"], "undo", r["id"]):
                changed.append(r["dataset"])
    async with pool.acquire() as conn:
        await publish(conn, redis)
    return {"changed": changed}


async def clear_refused(pool, redis, actor: str) -> None:
    """FinEdge answers again (the Console button, or a canary call that went through): datasets on finedge use FinEdge again."""
    async with pool.acquire() as conn:
        had = await conn.fetchval("DELETE FROM data_source_state WHERE key = 'finedge' RETURNING 1")
        await conn.execute("INSERT INTO data_source_state (key, body) VALUES ('finedge-cleared', $1::jsonb) ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body, "
                           "updated_at = now()", json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
        if had:
            await conn.execute("INSERT INTO data_source_log (actor, dataset, from_mode, to_mode, via) VALUES ($1, '*', 'platform, then stored copy', 'finedge', "
                               "'safety-net')", actor)
        try:
            raw = await redis.get(dp.REDIS_KEY)
            body = json.loads(raw) if raw else {}
            body["refused"] = None
            await redis.set(dp.REDIS_KEY, json.dumps(body))
            await redis.delete(dp.CONFIRM_LOCK)
        except Exception:   # nosec B110 - the supervisor publishes Postgres again within a minute
            pass
        dp._SNAP.update(confirmed_at=float("-inf"), checked_at=float("-inf"))
        await publish(conn, redis)


async def switch_log(conn, limit: int = 50) -> List[Dict[str, Any]]:
    rows = await conn.fetch("SELECT id, at, actor, dataset, from_mode, to_mode, via, undo_of, batch FROM data_source_log ORDER BY id DESC LIMIT $1", limit)
    return [{**dict(r), "at": r["at"].isoformat(timespec="seconds")} for r in rows]


# ------------------------------------------------------------------------------------------------ shadow results and readiness
async def record_comparison(pool, dataset: str, source: str, path: str, params: Dict[str, Any], result: Dict[str, Any], night: Optional[date] = None,
                            symbol: Optional[str] = None) -> None:
    if pool is None:
        return
    from .finedge_capture import req_key
    night = night or night_of()
    st = result["status"]
    async with pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO data_source_night (night, dataset, source, compared, matched, mismatched, failed, fields, fields_off) VALUES ($1, $2, $3, 1, $4, $5, $6, $7, $8) "
            "ON CONFLICT (night, dataset, source) DO UPDATE SET compared = data_source_night.compared + 1, matched = data_source_night.matched + EXCLUDED.matched, "
            "mismatched = data_source_night.mismatched + EXCLUDED.mismatched, failed = data_source_night.failed + EXCLUDED.failed, "
            "fields = data_source_night.fields + EXCLUDED.fields, fields_off = data_source_night.fields_off + EXCLUDED.fields_off, updated_at = now()",
            night, dataset, source, int(st == "match"), int(st == "mismatch"), int(st == "missing"), result.get("fields", 0), result.get("off", 0))
        if result.get("diffs") or st == "missing":
            kept = await conn.fetchval("SELECT count(*) FROM data_source_diff WHERE night = $1 AND dataset = $2 AND source = $3", night, dataset, source)
            if kept < DIFFS_PER_NIGHT:
                key = dp.redact_secrets(req_key(path, params))
                diffs = result.get("diffs") or [{"field": "(whole answer)", "finedge": "answer", "platform": None, "diffPct": None}]
                for d in diffs[:3]:
                    await conn.execute("INSERT INTO data_source_diff (night, dataset, source, req_key, symbol, field, finedge, platform, diff_pct) "
                                       "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)", night, dataset, source, key, symbol, dp.redact_secrets(d["field"])[:300],
                                       None if d["finedge"] is None else dp.redact_secrets(d["finedge"])[:120],
                                       None if d["platform"] is None else dp.redact_secrets(d["platform"])[:120], d["diffPct"])


def fallback_alert(state: Dict[str, Any]):
    """The one admin alert while FinEdge's key is refused: (key, subject, body), or None."""
    refused = (state or {}).get("refused")
    if not refused:
        return None
    rows = dp.summary_of({"modes": state.get("modes") or {}, "refused": refused})
    plat = [r["label"] for r in rows if r["live"].startswith("platform")]
    return ("finedge:fallback", "FinEdge refused the key: FinLit now serves the FinLit Data platform",
            f"FinEdge refused the key (HTTP {refused.get('status')}, since {refused.get('since')}). Datasets that were on FinEdge now use the FinLit Data "
            f"platform, then FinLit's stored copy where the platform has nothing: {', '.join(plat) or 'none'}. Visitors see no error page. "
            "Console > Data source shows each dataset's source; 'FinEdge answers again' there steps back.")


def _clean(r: Dict[str, Any]) -> bool:
    """A finished night whose comparisons (the stored answers; for a dataset of live snapshots only, the visitors' sample) reach CLEAN_RATE."""
    if not r["done"]:
        return False
    compared, matched = r["compared"], r["matched"]
    if compared <= 0:
        compared, matched = r.get("live_compared") or 0, r.get("live_matched") or 0
        if compared < MIN_COMPARED:
            return False
    return matched * 100.0 / compared >= CLEAN_RATE


async def readiness(conn, nights: int = 14) -> List[Dict[str, Any]]:
    """Per dataset: the latest nightly comparisons, the clean nights in a row (up to the latest) and 'ready' once they reach READY_NIGHTS."""
    since = night_of() - timedelta(days=nights)
    rows = await conn.fetch("SELECT night, dataset, compared, matched, mismatched, failed, fields, fields_off, done FROM data_source_night "
                            "WHERE source = 'night' AND night >= $1 ORDER BY night DESC", since)
    live_rows = await conn.fetch("SELECT night, dataset, compared, matched FROM data_source_night WHERE source = 'live' AND night >= $1", since)
    live_night = {(r["night"], r["dataset"]): r for r in live_rows}
    live_by: Dict[str, Dict[str, int]] = {}
    for r in live_rows:
        t = live_by.setdefault(r["dataset"], {"compared": 0, "matched": 0})
        t["compared"] += r["compared"]
        t["matched"] += r["matched"]
    by: Dict[str, List[dict]] = {}
    for r in rows:
        d = dict(r)
        lv = live_night.get((r["night"], r["dataset"]))
        d["live_compared"], d["live_matched"] = (lv["compared"], lv["matched"]) if lv else (0, 0)
        by.setdefault(r["dataset"], []).append(d)
    tonight = night_of()
    try:
        from .flows import get_meta
        slices = await get_meta(conn, META_SLICES) or {}
    except Exception:
        slices = {}
    out = []
    for ds, label in dp.DATASETS:
        hist = by.get(ds, [])
        streak, expect = 0, tonight
        for h in hist:                                     # newest first: clean nights in a row up to tonight (or last night), one after another
            if h["night"] == tonight and not h["done"]:
                expect = tonight - timedelta(days=1)       # tonight's comparison is still running
                continue
            if h["night"] != expect and not (streak == 0 and expect == tonight and h["night"] == tonight - timedelta(days=1)):
                break                                      # a night with no comparison (or old nights only) ends the run
            if not _clean(h):
                break
            streak += 1
            expect = h["night"] - timedelta(days=1)
        last = next((h for h in hist if h["done"]), None)
        rate = round(last["matched"] * 100.0 / last["compared"], 2) if last and last["compared"] else None
        lv = live_by.get(ds)
        out.append({"dataset": ds, "label": label, "cleanNights": streak, "needed": READY_NIGHTS, "ready": streak >= READY_NIGHTS,
                    "lastNight": last["night"].isoformat() if last else None, "matchRate": rate, "compared": last["compared"] if last else 0,
                    "failed": last["failed"] if last else 0,
                    "liveMatchRate": round(float(lv["matched"]) * 100.0 / float(lv["compared"]), 2) if lv and lv["compared"] else None,
                    "lastSlice": slice_label((slices.get(last["night"].isoformat()) or {}).get(ds)) if last else None,
                    "nights": [{"night": h["night"].isoformat(), "compared": h["compared"], "matched": h["matched"], "failed": h["failed"],
                                "done": h["done"], "clean": _clean(h), "slice": slice_label((slices.get(h["night"].isoformat()) or {}).get(ds))}
                               for h in hist[:7]]})
    return out


async def worst_diffs(conn, limit: int = 10) -> Dict[str, List[Dict[str, Any]]]:
    rows = await conn.fetch("SELECT night, dataset, source, req_key, symbol, field, finedge, platform, diff_pct FROM data_source_diff WHERE night >= $1 "
                            "ORDER BY night DESC, diff_pct DESC NULLS LAST LIMIT 2000", night_of() - timedelta(days=7))
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        lst = out.setdefault(r["dataset"], [])
        if len(lst) < limit:
            lst.append({**dict(r), "night": r["night"].isoformat()})
    return out


# ------------------------------------------------------------------------------------------------ the nightly shadow job
async def has_work(store, settings=None) -> bool:
    """Probe: the platform key is set, a dataset is in shadow, it is night (00:00-07:00 IST) and tonight's comparison is not finished."""
    from .config import get_settings
    settings = settings or get_settings()
    if not dp.platform_configured(settings):
        return False
    h = datetime.now(IST).hour
    if not (NIGHT_HOURS[0] <= h < NIGHT_HOURS[1]):
        return False
    async with store.pool.acquire() as conn:
        shadow = await conn.fetch("SELECT dataset FROM data_source_mode WHERE mode = 'shadow'")
        if not shadow:
            return False
        done = {r["dataset"] for r in await conn.fetch("SELECT dataset FROM data_source_night WHERE night = $1 AND source = 'night' AND done", night_of())}
    return any(r["dataset"] not in done for r in shadow)


async def _note_slice(conn, night: date, ds: str) -> None:
    """Keeps, once per night and dataset, which slice it compares and how many companies that slice and the whole dataset hold (the Console's label)."""
    from .flows import get_meta, set_meta
    meta = await get_meta(conn, META_SLICES) or {}
    key = night.isoformat()
    if ds in (meta.get(key) or {}):
        return
    base = ("SELECT count(DISTINCT coalesce(r.symbol, '~' || r.req_key)) FROM finedge_raw r WHERE r.http_status = 200 AND (r.rows IS NULL OR r.rows > 0) "
            "AND r.path LIKE ANY($1::text[]) AND NOT EXISTS (SELECT 1 FROM finedge_plan p WHERE p.req_key = r.req_key AND p.volatile)")
    total = await conn.fetchval(base, _prefixes(ds))
    mine = await conn.fetchval("SELECT count(*) FROM (SELECT DISTINCT coalesce(r.symbol, '~' || r.req_key) AS k FROM finedge_raw r WHERE r.http_status = 200 "
                               "AND (r.rows IS NULL OR r.rows > 0) AND r.path LIKE ANY($1::text[]) AND NOT EXISTS (SELECT 1 FROM finedge_plan p WHERE "
                               "p.req_key = r.req_key AND p.volatile)) x WHERE get_byte(decode(md5(k), 'hex'), 0) % $2 = $3", _prefixes(ds), SLICES, slice_of(night))
    meta.setdefault(key, {})[ds] = {"slice": slice_of(night) + 1, "of": SLICES, "companies": int(mine or 0), "total": int(total or 0)}
    for old in sorted(meta)[:-14]:               # two weeks of nights are enough for the Console
        meta.pop(old, None)
    await set_meta(conn, META_SLICES, meta)


def slice_label(info: Optional[Dict[str, Any]]) -> Optional[str]:
    """"slice 2 of 4, 1,450 companies" for the Console (never a full comparison). Pure: tested."""
    if not info:
        return None
    return f"slice {info['slice']} of {info['of']}, {info['companies']:,} companies"


def _prefixes(ds: str) -> List[str]:
    return [p + "%" for p, d in dp.ROUTES if d == ds]


async def run_night(store, settings, max_minutes: float = 45.0, clock=time.monotonic, client=None, pace: float = NIGHT_PACE_S) -> Dict[str, Any]:
    """For each dataset in shadow: every company's newest stored FinEdge answer (and the market-wide ones) asked again of the platform and
    compared. Continues where the last run of the same night stopped; marks the dataset done for the night when every company is through."""
    from .flows import get_meta, set_meta
    deadline = clock() + max_minutes * 60
    night = night_of()
    stats = {"night": night.isoformat(), "compared": 0, "matched": 0, "mismatched": 0, "missing": 0, "datasets": {}}
    if not dp.platform_configured(settings):
        return {**stats, "status": "idle", "reason": "DATA_PLATFORM_API_KEY is not set"}
    async with store.pool.acquire() as conn:
        shadow = [r["dataset"] for r in await conn.fetch("SELECT dataset FROM data_source_mode WHERE mode = 'shadow' ORDER BY dataset")]
        cursor = await get_meta(conn, META_CURSOR) or {}
    if cursor.get("night") != night.isoformat():
        cursor = {"night": night.isoformat(), "after": {}}
    own = client is None
    client = client or dp.platform_client(settings)
    status = "done"
    try:
        if "statements" in shadow and priority_list():   # the priority periods first, once a night (their verdicts: priority_checks)
            async with store.pool.acquire() as conn:
                seen = (await get_meta(conn, META_PRIORITY) or {}).get(night.isoformat())
            rows = seen if seen is not None else await priority_checks(store, client, night)
            stats["priority"] = priority_counts(rows)
        async with store.pool.acquire() as conn:   # where each dataset's platform answer comes from, once a night (source_probe)
            known = (await get_meta(conn, META_SOURCES) or {}).get(night.isoformat())
        stats["sources"] = source_counts(known if known is not None else await source_probe(store, client, night))
        for ds in shadow:
            async with store.pool.acquire() as conn:
                done = await conn.fetchval("SELECT done FROM data_source_night WHERE night = $1 AND dataset = $2 AND source = 'night'", night, ds)
            if done:
                continue
            after = cursor["after"].get(ds, "")
            per = stats["datasets"].setdefault(ds, {"compared": 0, "mismatched": 0, "missing": 0})
            async with store.pool.acquire() as conn:
                await _note_slice(conn, night, ds)
            while True:
                if clock() >= deadline:
                    status = "time"
                    break
                async with store.pool.acquire() as conn:
                    # one stored answer per company (a different request each night: md5 of the request and the night), then the market-wide
                    # answers; live snapshots (finedge_plan.volatile: quotes, today's windows) are left out, they change by the minute
                    picks = await conn.fetch(
                        "SELECT DISTINCT ON (k) k, id FROM (SELECT coalesce(r.symbol, '~' || r.req_key) AS k, r.id, r.req_key, r.fetched_at FROM finedge_raw r "
                        "WHERE r.http_status = 200 AND (r.rows IS NULL OR r.rows > 0) AND r.path LIKE ANY($1::text[]) "
                        "AND NOT EXISTS (SELECT 1 FROM finedge_plan p WHERE p.req_key = r.req_key AND p.volatile)) x "
                        "WHERE k > $2 AND get_byte(decode(md5(k), 'hex'), 0) % $4 = $5 ORDER BY k, md5(req_key || $3), fetched_at DESC LIMIT 100",
                        _prefixes(ds), after, night.isoformat(), SLICES, slice_of(night))
                    bodies = {r["id"]: r for r in await conn.fetch("SELECT id, req_key, path, params, symbol, body_gz FROM finedge_raw WHERE id = ANY($1::bigint[])",
                                                                    [p["id"] for p in picks])}
                    batch = [bodies[p["id"]] for p in picks if p["id"] in bodies]      # in the database's own order, the cursor's
                    keys = {p["id"]: p["k"] for p in picks}
                if picks and not batch:                    # those answers went between the two reads: carry on after them
                    after = picks[-1]["k"]
                    continue
                if not batch:
                    async with store.pool.acquire() as conn:
                        await conn.execute("INSERT INTO data_source_night (night, dataset, source, done) VALUES ($1, $2, 'night', true) ON CONFLICT (night, dataset, source) "
                                           "DO UPDATE SET done = true, updated_at = now()", night, ds)
                    break
                for r in batch:
                    if clock() >= deadline:
                        status = "time"
                        break
                    params = json.loads(r["params"]) if isinstance(r["params"], str) else dict(r["params"] or {})
                    _, pf = await dp.ask_platform(client, r["path"], params)
                    fe = json.loads(gzip.decompress(r["body_gz"]))
                    result = await asyncio.to_thread(compare_payloads, fe, pf)
                    await record_comparison(store.pool, ds, "night", r["path"], params, result, night, r["symbol"])
                    stats["compared"] += 1
                    per["compared"] += 1
                    key = {"match": "matched", "mismatch": "mismatched", "missing": "missing"}[result["status"]]
                    stats[key] += 1
                    if key != "matched":
                        per[key] += 1
                    after = keys[r["id"]]
                    if pace:
                        await asyncio.sleep(pace)
                cursor["after"][ds] = after
                async with store.pool.acquire() as conn:
                    await set_meta(conn, META_CURSOR, cursor)
                if status == "time":
                    break
            if status == "time":
                break
    finally:
        if own:
            await client.aclose()
    return {**stats, "status": status}


# ------------------------------------------------------------------------------------------------ the priority periods (22 Dec 2026, for #899)
# A period the provider copied from an earlier one is served blank (task #907). Its real figures may be on the FinLit Data platform: each night,
# before its slice, the shadow job asks the platform for the periods listed in data/shadow_priority.json and records, per period, one of
#   "platform = copy"    the platform's row for the period has the copy's figures (every shared figure within 0.5% of FinEdge's copied row)
#   "platform differs"   it has other figures (perhaps the real ones); "ties" says whether its own profit-and-loss lines add up
#                        (statements.reconcile_row; None for a balance sheet or cash flow, which it does not check)
#   "not on platform"    the platform holds no row for that period (or did not answer)
# Nothing is refilled from here: a refill from the platform is its own change, after these verdicts.
PRIORITY_FILE = os.path.join(os.path.dirname(__file__), "data", "shadow_priority.json")
META_PRIORITY = "data-source:priority"
PRIORITY_SAME_SHARE = 0.9          # shared figures within 0.5% for "platform = copy"
PART_CODES = {"pl_quarterly": ("pl", "quarterly"), "pl_annual": ("pl", "annual"), "bs_annual": ("bs", "annual"), "cf_annual": ("cf", "annual")}


def priority_list() -> List[Dict[str, Any]]:
    try:
        with open(PRIORITY_FILE, encoding="utf-8") as fh:
            return list(json.load(fh).get("periods") or [])
    except FileNotFoundError:
        return []


def _rows_of(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, dict):
        for k in ("financials", "data", "results"):
            if isinstance(payload.get(k), list):
                return [r for r in payload[k] if isinstance(r, dict)]
    return [r for r in payload if isinstance(r, dict)] if isinstance(payload, list) else []


def _row_at(payload: Any, end: str) -> Optional[Dict[str, Any]]:
    want = end.replace("-", "")
    for r in _rows_of(payload):
        if str(r.get("period_end") or "").replace("-", "")[:8] == want:
            return r
    return None


def _numbers(r: Dict[str, Any]) -> Dict[str, float]:
    skip = {"period_end", "period_start", "result_date", "year"}
    return {k: float(v) for k, v in r.items() if k not in skip and isinstance(v, (int, float)) and not isinstance(v, bool)}


def priority_verdict(part: str, copy_row: Optional[Dict[str, Any]], platform_row: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """One period's verdict from FinEdge's copied row and the platform's row for the same period. Pure: tested."""
    if platform_row is None:
        return {"verdict": "not on platform", "same": None, "shared": 0, "ties": None}
    a, b = _numbers(copy_row or {}), _numbers(platform_row)
    shared = [k for k in a if k in b and (a[k] or b[k])]
    same = sum(1 for k in shared if abs(a[k] - b[k]) <= 0.005 * max(abs(a[k]), abs(b[k])))
    if shared and same >= PRIORITY_SAME_SHARE * len(shared):
        return {"verdict": "platform = copy", "same": same, "shared": len(shared), "ties": None}
    ties = None
    if part.startswith("pl_"):
        from .normalize.statements import reconcile_row
        checks = reconcile_row(platform_row)
        ties = all(c["ok"] for c in checks.values()) if checks else None
    return {"verdict": "platform differs", "same": same, "shared": len(shared), "ties": ties}


async def priority_checks(store, client, night: Optional[date] = None) -> List[Dict[str, Any]]:
    """The listed periods, each asked of the platform and judged against the stored FinEdge copy; kept per night (META_PRIORITY, the latest
    three nights) for the Console and returned. One platform request per period; no FinEdge call."""
    from .finedge_capture import _p, req_key
    from .flows import get_meta, set_meta
    night = night or night_of()
    out: List[Dict[str, Any]] = []
    for e in priority_list():
        code, period = PART_CODES.get(e.get("part"), (None, None))
        if code is None:
            continue
        sym = str(e["symbol"]).strip().upper()
        basis = "s" if e.get("statement") == "standalone" else "c"
        path, params = f"/financials/{_p(sym)}", {"statement_type": basis, "statement_code": code, "period": period}
        async with store.pool.acquire() as conn:
            body = await conn.fetchval("SELECT body_gz FROM finedge_raw WHERE req_key = $1 AND http_status = 200 ORDER BY fetched_at DESC LIMIT 1",
                                       req_key(path, params))
        copy_row = _row_at(json.loads(gzip.decompress(body)), e["period"]) if body else None
        _, pf = await dp.ask_platform(client, path, params)
        v = priority_verdict(e["part"], copy_row, _row_at(pf, e["period"]) if pf is not None else None)
        out.append({"symbol": sym, "statement": e.get("statement") or "consolidated", "part": e["part"], "period": e["period"], "copies": e.get("copies"),
                    "storedCopy": copy_row is not None, **v})
    if out:
        async with store.pool.acquire() as conn:
            meta = await get_meta(conn, META_PRIORITY) or {}
            meta[night.isoformat()] = out
            await set_meta(conn, META_PRIORITY, {k: meta[k] for k in sorted(meta)[-3:]})
    return out


# 22 Dec 2026 (for #899, the coordinator): where the platform's answer for each dataset comes from (its X-FDP-Source header: "platform", "finedge-copy",
# "mixed"), so the team knows which datasets keep moving after FinEdge ends (26 Dec) and which freeze at the copy. Once a night: one stored request
# per dataset (the newest answer FinLit holds for it) asked again of the platform, read only; the header (or "not sent", or no answer) is kept.
META_SOURCES = "data-source:sources"


async def source_probe(store, client, night: Optional[date] = None) -> Dict[str, Dict[str, Any]]:
    """{dataset: {"source", "status", "path"}} for every dataset FinLit routes, kept per night (META_SOURCES, the latest three nights)."""
    from .flows import get_meta, set_meta
    night = night or night_of()
    out: Dict[str, Dict[str, Any]] = {}
    for ds, _label in dp.DATASETS:
        async with store.pool.acquire() as conn:
            r = await conn.fetchrow("SELECT path, params FROM finedge_raw WHERE http_status = 200 AND path LIKE ANY($1::text[]) ORDER BY fetched_at DESC LIMIT 1",
                                    _prefixes(ds))
        if r is None:
            out[ds] = {"source": None, "status": None, "path": None, "note": "no stored request to ask"}
            continue
        params = json.loads(r["params"]) if isinstance(r["params"], str) else dict(r["params"] or {})
        status, _payload, src = await dp.ask_platform_full(client, r["path"], params)
        out[ds] = {"source": src or ("not sent" if status else None), "status": status, "path": dp.log_path(r["path"])}
    async with store.pool.acquire() as conn:
        meta = await get_meta(conn, META_SOURCES) or {}
        meta[night.isoformat()] = out
        await set_meta(conn, META_SOURCES, {k: meta[k] for k in sorted(meta)[-3:]})
    return out


def source_counts(sources: Dict[str, Dict[str, Any]]) -> Dict[str, int]:
    out: Dict[str, int] = {}
    for v in sources.values():
        k = v.get("source") or "no answer"
        out[k] = out.get(k, 0) + 1
    return out


def priority_counts(rows: List[Dict[str, Any]]) -> Dict[str, int]:
    out = {"platform = copy": 0, "platform differs": 0, "not on platform": 0}
    for r in rows:
        out[r["verdict"]] = out.get(r["verdict"], 0) + 1
    return out


# ------------------------------------------------------------------------------------------------ the Console compare view
COMPARE_KEYS = ("profile", "quote", "pl_annual", "bs_annual", "cf_annual", "pl_quarterly", "ratios_pr", "ratios_le", "basic", "annual_price_ratios",
                "shareholding", "dividends", "corporate_actions", "segments", "peers")
SOURCE_HINTS = ("source", "_source", "filing", "filing_date", "filed_on", "as_of", "asOf", "_meta")


def _platform_source(payload: Any) -> str:
    if isinstance(payload, dict):
        bits = [f"{k}: {payload[k]}" for k in SOURCE_HINTS if k in payload and not isinstance(payload[k], (list,))]
        if bits:
            return dp.redact_secrets("; ".join(str(b) for b in bits))[:200]
    return "FinLit Data platform"


def _ist_today() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


async def compare_company(settings, symbol: str, statement: str = "consolidated", fe_client=None, pf_client=None, today: Optional[date] = None,
                          fe_bundle: Optional[Dict[str, Any]] = None, pf_bundle: Optional[Dict[str, Any]] = None,
                          pf_answers: Optional[Dict[str, Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Both sources for one company, field by field: FinEdge asked directly (never routed; when FinEdge does not answer, its stored copy), the
    platform asked directly. Works whichever source is live.

    Part 13R: every row also gets its category (same / differs / missing_ours / only_ours / lagging), the reason where one is known, its report
    section and its period; every part its newest period on each side and their ages; the result a page-1 summary (compare_classify.summarize).
    The report PDFs pass the bundles they already fetched (fe_bundle, pf_bundle and the platform's status and X-FDP-Source per part in pf_answers),
    so the comparison asks neither source again."""
    from .finedge import FinEdgeClient, FinEdgeError, bundle_requests
    today = today or _ist_today()
    basis = (fe_bundle or {}).get("statement") or statement
    reqs = {k: v for k, v in bundle_requests(symbol, basis).items() if k in COMPARE_KEYS}
    prefetched = fe_bundle is not None and pf_bundle is not None
    own_fe, own_pf = fe_client is None and not prefetched, pf_client is None and not prefetched
    if not prefetched:
        fe_client = fe_client or FinEdgeClient(settings, routed=False)
        pf_client = pf_client or (dp.platform_client(settings) if dp.platform_configured(settings) else None)
    got: List[Dict[str, Any]] = []
    try:
        for key, (path, params, timeout) in reqs.items():
            fe, fe_src, pf, pf_src, hdr, st = None, "FinEdge (live)", None, "FinLit Data platform", None, None
            if prefetched:
                fe = fe_bundle.get(key)
                fe_src = "FinEdge (live)" if fe is not None else f"FinEdge (no answer{_why(fe_bundle, key)})"
                ans = (pf_answers or {}).get(key) or {}
                pf, st, hdr = pf_bundle.get(key), ans.get("status"), ans.get("source")
                configured = bool(ans) or pf is not None
                pf_src = _platform_source(pf) if pf is not None else f"FinLit Data platform (no answer{'' if st is None else ', HTTP ' + str(st)})"
            else:
                try:
                    fe = await fe_client.get(path, params, timeout=timeout, retries=0)
                except (FinEdgeError, Exception):
                    stored = await dp.frozen(path, params)
                    if stored:
                        fe, fe_src = stored[0], f"FinEdge (stored {stored[1][:10]})"
                    else:
                        fe_src = "FinEdge (no answer)"
                configured = pf_client is not None
                if configured:
                    st, pf, hdr = await dp.ask_platform_full(pf_client, path, params)
                    pf_src = _platform_source(pf) if pf is not None else f"FinLit Data platform (no answer{'' if st is None else ', HTTP ' + str(st)})"
                else:
                    pf_src = "FinLit Data platform (key not set)"
            hdr = dp.redact_secrets(hdr)[:40] if hdr else None
            got.append({"key": key, "path": path, "fe": fe, "fe_src": fe_src, "pf": pf, "pf_src": pf_src, "hdr": hdr, "configured": configured})
    finally:
        if own_fe and fe_client is not None:
            await fe_client.aclose()
        if own_pf and pf_client is not None:
            await pf_client.aclose()
    by_key = {g["key"]: g["fe"] for g in got}
    try:
        actions = corporate_actions(by_key.get("dividends"), by_key.get("corporate_actions"))
    except Exception:   # a malformed answer only costs the per-share reason, never the comparison
        actions = []
    rows: List[Dict[str, Any]] = []
    parts = []
    blank = 0
    for g in got:
        key, fe, pf, hdr = g["key"], g["fe"], g["pf"], g["hdr"]
        ds = dp.dataset_of(g["path"]) or "unmapped"
        ctx = cc.part_context(key, fe, pf, hdr, actions, pf_answered=pf is not None)
        section = cc.PART_SECTION.get(key, "other")
        every = side_by_side(fe, pf)
        part = [r for r in every if not (cc._empty(r["finedge"]) and cc._empty(r["platform"]))]   # blank on both sides: not a figure
        blank += len(every) - len(part)
        lag = cc.part_lagging(ctx, today)
        parts.append({"part": key, "dataset": ds, "section": section, "finedgeSource": g["fe_src"], "platformSource": g["pf_src"], "fields": len(part),
                      "off": sum(1 for r in part if r["off"]), "fdpSource": hdr if g["configured"] else None, **lag})
        for r in part:
            cat, code, why, explained = cc.classify(r, ctx)
            rows.append({"part": key, "dataset": ds, **r, "finedgeSource": g["fe_src"], "platformSource": g["pf_src"], "category": cat,
                         "reasonCode": code, "reason": why, "explained": explained, "section": section, "period": cc.period_of(r["field"])})
    for r in rows:
        for k in ("finedge", "platform"):
            if isinstance(r[k], str):
                r[k] = dp.redact_secrets(r[k])
    summary = cc.summarize(rows, parts)
    return {"symbol": symbol.upper(), "statement": basis, "parts": parts, "rows": rows,
            "off": sum(1 for r in rows if r["off"]), "fields": len(rows), "asOf": today.isoformat(), "blankBothSides": blank,
            "categories": summary["categories"], "sections": summary["sections"], "reasons": summary["reasons"], "top": summary["top"],
            "lagging": summary["lagging"]}


def _why(bundle: Dict[str, Any], key: str) -> str:
    why = (bundle.get("errors") or {}).get(key)
    return f", {why}" if why else ""


def _cell(v: Any) -> str:
    s = "" if v is None else str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") and not _is_number(s) else s


def _is_number(s: str) -> bool:
    try:
        float(s)
        return True
    except ValueError:
        return False


def compare_csv(result: Dict[str, Any]) -> str:
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["Company", "Part", "Dataset", "Field", "FinEdge", "FinLit Data platform", "Difference %", "Over 0.5%", "FinEdge source", "Platform source",
                "Category", "Reason", "Section", "Period"])
    for r in result["rows"]:
        w.writerow([_cell(x) for x in (result["symbol"], r["part"], r["dataset"], r["field"], r["finedge"], r["platform"], r["diffPct"],
                                        "yes" if r["off"] else "", r["finedgeSource"], r["platformSource"],
                                        cc.CATEGORY_LABEL.get(r.get("category") or "", r.get("category") or ""), r.get("reason") or "",
                                        r.get("section") or "", r.get("period") or "")])
    return out.getvalue()
