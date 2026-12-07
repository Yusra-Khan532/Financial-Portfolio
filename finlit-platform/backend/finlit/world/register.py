"""The Global Desk's source register (Part 0, docs/WORLD.md): checks the seed in register_data.py and keeps table world_sources (migration 173) in
step with it.

  * validate(sources) -> the problems in the seed (empty when it is sound): every field present and of the allowed kind, ids unique, https addresses,
    one priority per place in a fallback group. tests/test_world_register.py runs it on the real seed, so a bad entry fails CI, not production.
    A widget (method "widget", Part 25) also carries `widget`, its symbol map (validate_widget); no other source may.
  * sync(pool) -> upserts the configuration columns of every entry on each start (store.migrate, after the SQL files). It never touches the health
    columns the fetchers write, nor an administrator's enabled switch, and marks a row that left the seed as retired instead of deleting its history.
    It never raises: a failure is logged and the site starts as before.
  * age_h(row, newest, now) -> how old the newest item is, in hours. A source published on business days (delay "daily" or "eod") counts only
    Monday-to-Friday hours (UTC), so Thursday's H.15 figure read on Monday morning is about 49 h old, not 97 (task #567 follow-up, seen live
    on Monday 7 Dec 2026: every business-day source turned "stale" over each weekend).
  * health(row, now) -> "ok", "stale" (newest item older than max_age_h by age_h), "failing" (the last attempt failed after the last success), "off"
    (switched off by an administrator) or "waiting" (no fetch yet, as for every source until its part ships).
"""
from __future__ import annotations

import json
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
OPTIONAL = ("widget",)          # Part 25 (migration 182): a widget's symbol map; absent (None) for every other source
SLOTS = ("strip", "board", "calendar")   # where on the page a widget goes: the Live strip above the tiles, the live board, the calendar tab
RESERVED_ATTRS = ("theme", "transparent", "symbols", "symbol-sectors", "symbol-url", "locale")   # set by the page's wrapper, never by the seed
_ID = re.compile(r"^[a-z0-9][a-z0-9-]*$")
_TAG = re.compile(r"^tv-[a-z][a-z-]*$")
_ATTR = re.compile(r"^[a-z][a-z-]*$")
_SYMBOL = re.compile(r"^[A-Z0-9_]+:[A-Z0-9_.!]+$")
_KEY = re.compile(r"^[a-z0-9_]+$")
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
        extra = [f for f in s if f not in FIELDS and f not in OPTIONAL]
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
        if s.get("method") == "widget" or s.get("widget") is not None:
            out.extend(f"{sid}: {p}" for p in validate_widget(s.get("widget"), s.get("method")))
        place = (s["group"], s["priority"])
        if place in places and s["status"] != "retired":
            out.append(f"{sid}: priority {s['priority']} in group {s['group']} is also {places[place]}'s")
        places.setdefault(place, sid)
    return out


def validate_widget(w: Any, method: Optional[str] = "widget") -> List[str]:
    """The problems in one widget's symbol map: a slot of the page, a TradingView custom element, plain attributes (never the ones the wrapper sets),
    symbols as EXCHANGE:SYMBOL with FinLit's own label, sections for the board, and the global-markets keys of its fallback tile."""
    if method != "widget":
        return ["widget belongs only to a source whose method is widget"]
    if not isinstance(w, dict):
        return ["widget must be the widget's symbol map"]
    out: List[str] = []
    unknown = [k for k in w if k not in ("slot", "element", "attrs", "symbols", "sections", "fallback")]
    if unknown:
        out.append(f"widget has unknown key {', '.join(unknown)}")
    if w.get("slot") not in SLOTS:
        out.append(f"widget slot {w.get('slot')!r}")
    if not (isinstance(w.get("element"), str) and _TAG.match(w["element"])):
        out.append("widget element must be a tv- custom element")
    attrs = w.get("attrs") or {}
    if not isinstance(attrs, dict) or any(not (isinstance(k, str) and _ATTR.match(k)) or k in RESERVED_ATTRS or not isinstance(v, (str, bool)) for k, v in attrs.items()):
        out.append("widget attrs must map plain attribute names (not theme, symbols or symbol-url) to text or True/False")
    pairs = list(w.get("symbols") or ())
    for name, syms in (w.get("sections") or ()):
        if not (isinstance(name, str) and name.strip() and syms):
            out.append("widget section needs a name and symbols")
        pairs.extend(syms or ())
    for p in pairs:
        if not (isinstance(p, (tuple, list)) and len(p) == 2 and isinstance(p[0], str) and _SYMBOL.match(p[0]) and isinstance(p[1], str) and p[1].strip()):
            out.append(f"widget symbol {p!r} must be (EXCHANGE:SYMBOL, label)")
    if w.get("slot") in ("strip", "board") and not pairs:
        out.append("widget for prices lists no symbols")
    if w.get("sections") and w.get("symbols"):
        out.append("widget has both symbols and sections")
    if not all(isinstance(k, str) and _KEY.match(k) for k in (w.get("fallback") or ())):
        out.append("widget fallback lists global-markets keys")
    return out


def widget_json(w: Optional[Dict[str, Any]]) -> Optional[str]:
    """A widget's symbol map as the JSON the table keeps (tuples become lists); None for every other source."""
    if w is None:
        return None
    return json.dumps({"slot": w["slot"], "element": w["element"], "attrs": dict(w.get("attrs") or {}),
                       "symbols": [list(p) for p in (w.get("symbols") or ())],
                       "sections": [[n, [list(p) for p in syms]] for n, syms in (w.get("sections") or ())],
                       "fallback": list(w.get("fallback") or ())}, ensure_ascii=False)


_UPSERT = """
INSERT INTO world_sources (id, name, kind, uses, region, homepage, endpoint, method, relay, key_env, refresh_s, delay, limits, grp, priority,
                           max_age_h, attribution, evidence, part, status, note, widget, updated_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, $18, $19, $20, $21, $22::jsonb, now())
ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name, kind = EXCLUDED.kind, uses = EXCLUDED.uses, region = EXCLUDED.region,
    homepage = EXCLUDED.homepage, endpoint = EXCLUDED.endpoint, method = EXCLUDED.method, relay = EXCLUDED.relay, key_env = EXCLUDED.key_env,
    refresh_s = EXCLUDED.refresh_s, delay = EXCLUDED.delay, limits = EXCLUDED.limits, grp = EXCLUDED.grp, priority = EXCLUDED.priority,
    max_age_h = EXCLUDED.max_age_h, attribution = EXCLUDED.attribution, evidence = EXCLUDED.evidence, part = EXCLUDED.part,
    status = EXCLUDED.status, note = EXCLUDED.note, widget = EXCLUDED.widget, updated_at = now()
WHERE (world_sources.name, world_sources.kind, world_sources.uses, world_sources.region, world_sources.homepage, world_sources.endpoint,
       world_sources.method, world_sources.relay, world_sources.key_env, world_sources.refresh_s, world_sources.delay, world_sources.limits,
       world_sources.grp, world_sources.priority, world_sources.max_age_h, world_sources.attribution, world_sources.evidence, world_sources.part,
       world_sources.status, world_sources.note, world_sources.widget)
  IS DISTINCT FROM
      (EXCLUDED.name, EXCLUDED.kind, EXCLUDED.uses, EXCLUDED.region, EXCLUDED.homepage, EXCLUDED.endpoint, EXCLUDED.method, EXCLUDED.relay,
       EXCLUDED.key_env, EXCLUDED.refresh_s, EXCLUDED.delay, EXCLUDED.limits, EXCLUDED.grp, EXCLUDED.priority, EXCLUDED.max_age_h,
       EXCLUDED.attribution, EXCLUDED.evidence, EXCLUDED.part, EXCLUDED.status, EXCLUDED.note, EXCLUDED.widget)
"""


def _args(s: Dict[str, Any]) -> tuple:
    return (s["id"], s["name"], s["kind"], list(s["uses"]), s["region"], s["homepage"], s["endpoint"], s["method"], s["relay"], s["key_env"],
            s["refresh_s"], s["delay"], s["limits"], s["group"], s["priority"], s["max_age_h"], s["attribution"], s["evidence"], s["part"],
            s["status"], s["note"], widget_json(s.get("widget")))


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


def is_wire(row: Dict[str, Any]) -> bool:
    """A source the official wire reads (Part 3, world/wire.py, decision D33) rather than the resolver: a member of a wire group read for
    announcements. Every such source in use is read on its own; the resolver serves only the other groups."""
    return str(row.get("grp") or row.get("group") or "").startswith("wire-") and "wire" in (row.get("uses") or ())


MEDIA_GROUPS = ("news-india-media", "news-global-media", "news-discovery")


def is_media(row: Dict[str, Any]) -> bool:
    """A source the media lane reads (Part 4, world/media.py, decision D53) rather than the resolver: a publisher's feed or a news aggregator in
    a media group. Like the wire, a media group lists outlets side by side, so each source in use is read on its own pace."""
    return str(row.get("grp") or row.get("group") or "") in MEDIA_GROUPS and "news" in (row.get("uses") or ()) and not is_wire(row)


BUSINESS_DAY_DELAYS = frozenset({"daily", "eod"})


def weekday_hours(start: datetime, end: datetime) -> float:
    """Hours between start and end that fall on Monday to Friday (UTC)."""
    if end <= start:
        return 0.0
    start, end = start.astimezone(timezone.utc), end.astimezone(timezone.utc)
    total = 0.0
    t = start
    while t < end:
        nxt = min(end, datetime(t.year, t.month, t.day, tzinfo=timezone.utc) + timedelta(days=1))
        if t.weekday() < 5:
            total += (nxt - t).total_seconds()
        t = nxt
    return total / 3600


def age_h(row: Dict[str, Any], newest: datetime, now: datetime) -> float:
    """How old the newest item is, in hours; weekend hours are not counted for a source published on business days."""
    if row.get("delay") in BUSINESS_DAY_DELAYS:
        return weekday_hours(newest, now)
    return (now - newest).total_seconds() / 3600


def is_fresh(row: Dict[str, Any], newest: datetime, now: datetime) -> bool:
    return age_h(row, newest, now) <= int(row.get("max_age_h") or 24)


def health(row: Dict[str, Any], now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    if not row.get("enabled", True):
        return "off"
    ok, err, newest = row.get("last_success_at"), row.get("last_error_at"), row.get("newest_item_at")
    if ok is None and err is None:
        return "waiting"
    if err is not None and (ok is None or err > ok):
        return "failing"
    if newest is not None and not is_fresh(row, newest, now):
        return "stale"
    return "ok"
