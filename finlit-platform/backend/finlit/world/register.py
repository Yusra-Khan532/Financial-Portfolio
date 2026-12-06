"""The Global Desk's source register (Part 0, docs/WORLD.md): checks the seed in register_data.py and keeps table world_sources (migration 173) in
step with it.

  * validate(sources) -> the problems in the seed (empty when it is sound): every field present and of the allowed kind, ids unique, https addresses,
    one priority per place in a fallback group. tests/test_world_register.py runs it on the real seed, so a bad entry fails CI, not production.
  * sync(pool) -> upserts the configuration columns of every entry on each start (store.migrate, after the SQL files). It never touches the health
    columns the fetchers write, nor an administrator's enabled switch, and marks a row that left the seed as retired instead of deleting its history.
    It never raises: a failure is logged and the site starts as before.
  * health(row, now) -> "ok", "stale" (newest item older than max_age_h), "failing" (the last attempt failed after the last success), "off"
    (switched off by an administrator) or "waiting" (no fetch yet, as for every source until its part ships).
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional

log = logging.getLogger("finlit.world.register")

KINDS = ("official", "media", "aggregator", "market", "macro", "calendar", "widget", "reference", "ai", "compute")
USES = ("wire", "news", "coverage", "markets", "macro", "calendar", "entities", "exposure", "freight", "rates", "translation", "ai", "compute")
METHODS = ("rss", "atom", "json", "csv", "xml", "bulk", "page", "api", "widget", "computed")
DELAYS = ("realtime", "intraday", "delayed-15m", "eod", "daily", "weekly", "monthly", "release", "static")
STATUSES = ("planned", "active", "retired")
FIELDS = ("id", "name", "kind", "uses", "region", "homepage", "endpoint", "method", "relay", "key_env", "refresh_s", "delay", "limits", "group",
          "priority", "max_age_h", "attribution", "evidence", "part", "status", "note")
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_ENV = re.compile(r"^[A-Z][A-Z0-9_]*$")


def seed() -> tuple:
    from .register_data import SOURCES
    return SOURCES


def validate(sources: Iterable[Dict[str, Any]]) -> List[str]:
    out: List[str] = []
    seen: set = set()
    places: Dict[tuple, str] = {}
    for n, s in enumerate(sources):
        sid = s.get("id", f"#{n}")
        missing = [f for f in FIELDS if f not in s]
        extra = [f for f in s if f not in FIELDS]
        if missing:
            out.append(f"{sid}: missing {', '.join(missing)}")
            continue
        if extra:
            out.append(f"{sid}: unknown field {', '.join(extra)}")
        if not isinstance(sid, str) or not _ID.match(sid):
            out.append(f"{sid}: id must be a lower-case slug")
        if sid in seen:
            out.append(f"{sid}: id used twice")
        seen.add(sid)
        if s["kind"] not in KINDS:
            out.append(f"{sid}: kind {s['kind']!r}")
        if not s["uses"] or not isinstance(s["uses"], (tuple, list)) or any(u not in USES for u in s["uses"]):
            out.append(f"{sid}: uses {s['uses']!r}")
        if s["method"] not in METHODS:
            out.append(f"{sid}: method {s['method']!r}")
        if s["delay"] not in DELAYS:
            out.append(f"{sid}: delay {s['delay']!r}")
        if s["status"] not in STATUSES:
            out.append(f"{sid}: status {s['status']!r}")
        for f in ("homepage", "evidence"):
            if not (isinstance(s[f], str) and s[f].startswith("https://")):
                out.append(f"{sid}: {f} must be an https address")
        if s["endpoint"] is not None and not (isinstance(s["endpoint"], str) and s["endpoint"].startswith(("https://", "http://", "s3://", "gs://"))):
            out.append(f"{sid}: endpoint must be an address or None")
        if s["key_env"] is not None and not (isinstance(s["key_env"], str) and _ENV.match(s["key_env"])):
            out.append(f"{sid}: key_env must be an environment variable name or None")
        if not isinstance(s["relay"], bool):
            out.append(f"{sid}: relay must be True or False")
        for f, lo, hi in (("refresh_s", 0, 400 * 86400), ("priority", 1, 9), ("max_age_h", 1, 24 * 800), ("part", 0, 26)):
            if not isinstance(s[f], int) or isinstance(s[f], bool) or not lo <= s[f] <= hi:
                out.append(f"{sid}: {f} must be a whole number from {lo} to {hi}")
        for f in ("name", "region", "group", "attribution", "limits", "note"):
            if not (isinstance(s[f], str) and s[f].strip()):
                out.append(f"{sid}: {f} is empty")
        place = (s["group"], s["priority"])
        if place in places and s["status"] != "retired":
            out.append(f"{sid}: priority {s['priority']} in group {s['group']} is also {places[place]}'s")
        places.setdefault(place, sid)
    return out


_UPSERT = """
INSERT INTO world_sources (id, name, kind, uses, region, homepage, endpoint, method, relay, key_env, refresh_s, delay, limits, grp, priority,
                           max_age_h, attribution, evidence, part, status, note, updated_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, now())
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, kind = EXCLUDED.kind, uses = EXCLUDED.uses, region = EXCLUDED.region,
    homepage = EXCLUDED.homepage, endpoint = EXCLUDED.endpoint, method = EXCLUDED.method, relay = EXCLUDED.relay, key_env = EXCLUDED.key_env,
    refresh_s = EXCLUDED.refresh_s, delay = EXCLUDED.delay, limits = EXCLUDED.limits, grp = EXCLUDED.grp, priority = EXCLUDED.priority,
    max_age_h = EXCLUDED.max_age_h, attribution = EXCLUDED.attribution, evidence = EXCLUDED.evidence, part = EXCLUDED.part,
    status = EXCLUDED.status, note = EXCLUDED.note, updated_at = now()
WHERE (world_sources.name, world_sources.kind, world_sources.uses, world_sources.region, world_sources.homepage, world_sources.endpoint,
       world_sources.method, world_sources.relay, world_sources.key_env, world_sources.refresh_s, world_sources.delay, world_sources.limits,
       world_sources.grp, world_sources.priority, world_sources.max_age_h, world_sources.attribution, world_sources.evidence, world_sources.part,
       world_sources.status, world_sources.note)
  IS DISTINCT FROM
      (EXCLUDED.name, EXCLUDED.kind, EXCLUDED.uses, EXCLUDED.region, EXCLUDED.homepage, EXCLUDED.endpoint, EXCLUDED.method, EXCLUDED.relay,
       EXCLUDED.key_env, EXCLUDED.refresh_s, EXCLUDED.delay, EXCLUDED.limits, EXCLUDED.grp, EXCLUDED.priority, EXCLUDED.max_age_h,
       EXCLUDED.attribution, EXCLUDED.evidence, EXCLUDED.part, EXCLUDED.status, EXCLUDED.note)
"""


def _args(s: Dict[str, Any]) -> tuple:
    return (s["id"], s["name"], s["kind"], list(s["uses"]), s["region"], s["homepage"], s["endpoint"], s["method"], s["relay"], s["key_env"],
            s["refresh_s"], s["delay"], s["limits"], s["group"], s["priority"], s["max_age_h"], s["attribution"], s["evidence"], s["part"],
            s["status"], s["note"])


async def sync(pool, sources: Optional[Iterable[Dict[str, Any]]] = None) -> int:
    """Upsert the seed into world_sources; the number of entries written (0 when the seed has problems or the table is missing)."""
    try:
        rows = list(sources if sources is not None else seed())
        bad = validate(rows)
        if bad:
            log.error("world source register not synced, %d problem(s): %s", len(bad), "; ".join(bad[:5]))
            return 0
        async with pool.acquire() as conn:
            async with conn.transaction():
                await conn.executemany(_UPSERT, [_args(s) for s in rows])
                await conn.execute("UPDATE world_sources SET status = 'retired', updated_at = now() WHERE status <> 'retired' AND NOT (id = ANY($1::text[]))",
                                   [s["id"] for s in rows])
        return len(rows)
    except Exception:
        log.exception("world source register: sync failed; the table keeps its last rows")
        return 0


def health(row: Dict[str, Any], now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    if not row.get("enabled", True):
        return "off"
    ok, err, newest = row.get("last_success_at"), row.get("last_error_at"), row.get("newest_item_at")
    if ok is None and err is None:
        return "waiting"
    if err is not None and (ok is None or err > ok):
        return "failing"
    if newest is not None and now - newest > timedelta(hours=int(row.get("max_age_h") or 24)):
        return "stale"
    return "ok"
