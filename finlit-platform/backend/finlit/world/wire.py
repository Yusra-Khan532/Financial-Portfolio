"""The Global Desk's official wire (docs/WORLD.md, Part 3, task #578): every source in use in the register's wire groups (central banks,
regulators, ministries, exchanges, US trade and sanctions, SEC filings, the WTO, press-release wires), read through the Part 22 adapters into the
news core tables (migration 189): one row per item in news_items, its entities (Part 2's matcher) in news_item_entities.

How a run goes (`run`, the world-wire job, every 5 minutes):

  1. Which sources (D33). Every source in a wire group that is in use (status active), switched on and has an adapter is read on its own: a wire
     group lists publishers side by side (the Federal Register, USTR and OFAC are all "US trade"), not stand-ins for one another, so the wire does
     not stop at the first source that answers the way the resolver does for a figure. A source is due when its own refresh interval has passed
     since it was last asked (refresh_s from the register: 5 minutes for the RBI or the Fed, 15 for USTR, an hour for the Federal Register); from
     00:00 to 06:00 IST no source is asked more often than every 15 minutes. A source resting after failures waits for its rest (D14), unless
     an administrator presses "Check now".
  2. Asking. Through world/adapters/http.py: one request at a time per host, at least a second apart, at most 20 a run per host, ETag and
     If-Modified-Since, the relay for a source marked relay. Page readers ask robots.txt first (D34). Each source's health (last success, last
     error, newest item, items, failures, rest) is written to world_sources exactly as the resolver writes it, so the Console and the public
     Sources page show the same truth.
  3. Storing (D35). Each item's key (its address made canonical, or the publisher's own number) is hashed; an item seen before is not stored
     again, so a burst read twice (the RBI's ten releases in 2.3 hours) gives each release once. The title's 64-bit SimHash is kept for Part 4's
     near-duplicate step. A time in the future (a mis-set feed) is stored as the time FinLit read it.
  4. Linking. New items are matched against the entity dictionary (`matcher.link_and_log`: what stays unmatched or ambiguous goes to the
     unresolved log), and the publisher's own entity is added (an RBI release names the RBI). At most LINK_PER_RUN a run; the rest next run.
  5. Summaries (D36). For the newest unsummarised items of the last day, at most SUMMARY_PER_RUN a run, FinLit's own one-line summary is asked
     of the AI router (Part 23, task "card", one cached answer per item); only an answer that passes the router's checks is stored, with its
     label. With no provider ready nothing is asked and the page shows the facts-only line.
  6. The groups. Each wire group read in the run gets its world_groups row (the first fresh source by priority as "serving", the newest items of
     the whole group, what each source gave), and the public route's Redis copy is retired (a new generation).
  7. Once a day, items older than KEEP_DAYS (180) that neither lead nor anchor a story are deleted.

A source failing is recorded on the source and the run is "partial"; only the database failing fails the run. Describes; never advises.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import hashlib
import os
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .. import jsonx
from .. import wording
from . import register
from .adapters import SourceError, adapter_for
from .adapters.base import Item
from .adapters.http import Http
from .resolver import KEEP_ITEMS, _failed, _ist, _succeeded

IST = timezone(timedelta(hours=5, minutes=30))
NIGHT_IST = (0, 6)              # 00:00-06:00 IST: no source more often than every NIGHT_MIN_S
NIGHT_MIN_S = 900
MIN_REFRESH_S = 300
EARLY_S = 30                    # half a minute early is on time (the job starts on a 5-minute clock)
LINK_PER_RUN = 400
SUMMARY_PER_RUN = 6
SUMMARY_MAX_AGE = timedelta(hours=24)
SUMMARY_TRIES = 3
KEEP_DAYS = 180
PRUNE_BATCH = 5000
GEN_KEY = "world:wire:gen"      # the public route's Redis copies carry this generation; a run that stored items moves it on
PRUNE_KEY = "world:wire:pruned"
TRACKING = re.compile(r"^(utm_[a-z]+|fbclid|gclid|mc_cid|mc_eid|ref|cmpid)$", re.I)

# The publisher's own entity (Part 2 ids, migration 180): an item from these sources names it, whatever its headline says.
PUBLISHER: Dict[str, str] = {
    "rbi-press": "cb:rbi", "fed-press": "cb:fed", "ecb-press": "cb:ecb", "boe-news": "cb:boe", "boj-whatsnew": "cb:boj", "pboc-news": "cb:pboc",
    "sebi-rss": "body:sebi", "ustr-press": "body:ustr", "ofac-recent": "body:us-treasury", "wto-news": "body:wto", "imf-news": "body:imf",
    "eu-presscorner": "body:eu-commission", "nse-announcements": "body:nse", "nse-circulars": "body:nse",
}
AGENCY_ENTITY = {"US ITC": "body:usitc", "USTR": "body:ustr", "OFAC": "body:us-treasury"}
KIND_LABEL = {"official": "Official release", "filing": "Company filing", "press-release": "Press release", "news": "News"}


# ------------------------------------------------------------------------------------------------ which sources
is_wire = register.is_wire


def item_kind(row: Dict[str, Any]) -> str:
    if row.get("id", "").startswith("sec-"):
        return "filing"
    return "official" if row.get("kind") == "official" else "press-release"


def interval_s(row: Dict[str, Any], now: datetime) -> int:
    secs = max(MIN_REFRESH_S, int(row.get("refresh_s") or MIN_REFRESH_S))
    if NIGHT_IST[0] <= now.astimezone(IST).hour < NIGHT_IST[1]:
        secs = max(secs, NIGHT_MIN_S)
    return secs


def due(row: Dict[str, Any], now: datetime) -> bool:
    last = row.get("last_attempt_at")
    if row.get("retry_at") and row["retry_at"] > now:
        return False
    return last is None or (now - last).total_seconds() >= interval_s(row, now) - EARLY_S


def readable(row: Dict[str, Any]) -> Tuple[bool, str, str]:
    """(read it?, outcome, detail) before any request: on, has an adapter, has its key."""
    if not row.get("enabled", True):
        return False, "off", "switched off in the Console"
    if adapter_for(row) is None:
        return False, "no-adapter", f"no adapter yet (Part {row.get('part')})"
    if row.get("key_env") and not os.getenv(row["key_env"], "").strip():
        return False, "no-key", f"{row['key_env']} is not set on the server"
    return True, "", ""


# ------------------------------------------------------------------------------------------------ keys, hashes, SimHash
def canonical(url: str) -> str:
    """An address as one item has it whatever way it was linked: scheme and host in lower case, no fragment, no tracking parameters."""
    p = urlsplit((url or "").strip())
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if not TRACKING.match(k)]
    path = p.path or "/"
    return urlunsplit((p.scheme.lower(), (p.netloc or "").lower(), path, urlencode(q), ""))


def item_key(it: Item) -> str:
    return canonical(it.key) if it.key.startswith(("http://", "https://")) else it.key


def digest(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


_WORD = re.compile(r"\w+", re.U)


def simhash(text: str) -> int:
    """The 64-bit SimHash of a title's words (lower case), as a signed bigint. Titles a few words apart are a few bits apart (hamming)."""
    v = [0] * 64
    words = _WORD.findall((text or "").lower())
    for w in words:
        h = int.from_bytes(hashlib.blake2b(w.encode("utf-8"), digest_size=8).digest(), "big")
        for b in range(64):
            v[b] += 1 if (h >> b) & 1 else -1
    out = sum(1 << b for b in range(64) if v[b] > 0)
    return out - (1 << 64) if out >= 1 << 63 else out


def hamming(a: int, b: int) -> int:
    return bin((a ^ b) & ((1 << 64) - 1)).count("1")


# ------------------------------------------------------------------------------------------------ storing
_INSERT = """
INSERT INTO news_items (source_id, dedup_hash, dedup_key, url, title, title_simhash, published_at, time_precision, fetched_at, language, country,
                        region, kind, extra, tip_flag, tip_reason)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'en', $10, $11, $12, $13::jsonb, $14::text IS NOT NULL, $14::text)
ON CONFLICT (dedup_hash) DO UPDATE SET title = EXCLUDED.title, title_simhash = EXCLUDED.title_simhash, linked_at = NULL
    WHERE news_items.source_id = EXCLUDED.source_id AND news_items.title <> EXCLUDED.title
RETURNING id, (xmax = 0) AS inserted
"""


def _country(region: str) -> Optional[str]:
    r = (region or "").upper()
    return r if len(r) == 2 and r not in ("EU",) else None


async def store_items(conn, row: Dict[str, Any], items: Iterable[Item], now: datetime) -> Dict[str, Any]:
    """Writes a source's items; {"new": n, "retitled": n, "narrowed": {reason: n}}. An item seen before (same key) is not stored again; a
    retitled one gets its new title. Task #646 (D110): an item of a catch-all source that its source rule leaves out (world/narrow.py: a PIB
    release of a non-economic ministry, a Commission release outside the economic policy areas, a filing or press release by a company that is
    not a mapped global peer) is counted, never stored."""
    from . import narrow
    new = retitled = 0
    narrowed: Dict[str, int] = {}
    for it in items:
        key = item_key(it)
        url = it.url or (it.key if it.key.startswith("http") else "")
        title = (it.title or "").strip()[:600]
        if not (title and url.startswith(("http://", "https://"))):
            continue
        if row["id"] in narrow.SOURCES:
            ok, why = narrow.keep(row["id"], title, it.extra or {})
            if not ok:
                narrowed[why or "narrowed"] = narrowed.get(why or "narrowed", 0) + 1
                continue
        extra = {k: v for k, v in (it.extra or {}).items() if k != "day"}
        at = min(it.as_of, now)
        kind = item_kind(row)
        tip = wording.tip_reason(title) if kind != "official" else None     # a press release or filing headline worded as a tip is kept, never shown
        r = await conn.fetchrow(_INSERT, row["id"], digest(key), key, url, title, simhash(title), at, "day" if (it.extra or {}).get("day") else "minute",
                                now, _country(row.get("region", "")), row.get("region"), kind, jsonx.dumps(extra).decode(), tip)
        if r is None:
            continue
        if r["inserted"]:
            new += 1
        else:
            retitled += 1
    return {"new": new, "retitled": retitled, "narrowed": narrowed}


# ------------------------------------------------------------------------------------------------ reading one source
async def read_source(store, http: Http, row: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    sid = row["id"]
    ad = adapter_for(row)
    try:
        items = await ad.collect(http, row, row.get("newest_item_at"))
    except Exception as e:      # SourceError has a sentence for a person; anything else is named by its type
        why = str(e) if isinstance(e, SourceError) else f"the adapter failed ({type(e).__name__})"
        async with store.pool.acquire() as conn:
            await _failed(conn, sid, now, why)
        return {"id": sid, "outcome": "failed", "detail": why, "new": 0}
    newest = max(i.as_of for i in items)
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await _succeeded(conn, sid, now, newest, len(items))
            got = await store_items(conn, row, items, now)
    fresh = register.is_fresh(row, newest, now)
    left = sum(got["narrowed"].values())
    if left:
        from . import narrow
        await narrow.count(getattr(store, "redis", None), now.astimezone(IST).date().isoformat(), sid, got["narrowed"])
    return {"id": sid, "outcome": "ok" if fresh else "stale", "new": got["new"], "retitled": got["retitled"], "narrowed": left,
            "detail": f"{len(items)} item(s), {got['new']} new" + (f", {left} left out by the source rule" if left else "")
                      + f", newest {_ist(newest)}" + ("" if fresh else f"; older than {row['max_age_h']} h")}


# ------------------------------------------------------------------------------------------------ linking
async def link_pending(store, limit: int = LINK_PER_RUN, now: Optional[datetime] = None, extractor: str = "wire", media: bool = False) -> Dict[str, int]:
    """Links items not linked yet (newest first) to Part 2's entities, and logs what the matcher could not place. The wire links its own kinds;
    the media lane (Part 4) links its media items (media=True)."""
    from . import matcher
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, source_id, title, extra FROM news_items WHERE linked_at IS NULL AND (kind = 'media') = $2 "
                                "ORDER BY published_at DESC LIMIT $1", limit, media)
        known = {r["id"] for r in await conn.fetch("SELECT id FROM entities WHERE id = ANY($1::text[]) AND status = 'active'",
                                                   list(set(PUBLISHER.values()) | set(AGENCY_ENTITY.values())))}
    linked = links = 0
    for r in rows:
        best: Dict[str, Tuple[str, float]] = {}
        try:
            res = await matcher.link_and_log(store.pool, r["title"], source_ref=f"news_item:{r['id']}", extractor=extractor)
            for lk in res.links:
                if lk.entity_id not in best or lk.confidence > best[lk.entity_id][1]:
                    best[lk.entity_id] = (lk.method, float(lk.confidence))
        except Exception:           # an empty or missing dictionary links nothing; the item is still shown
            pass
        extra = r["extra"]
        extra = jsonx.loads(extra) if isinstance(extra, (str, bytes)) else (extra or {})
        pub = PUBLISHER.get(r["source_id"]) or AGENCY_ENTITY.get(str(extra.get("agency") or ""))
        if pub and pub in known:
            best[pub] = ("publisher", 1.0)
        async with store.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("DELETE FROM news_item_entities WHERE item_id = $1", r["id"])
                if best:
                    await conn.executemany("INSERT INTO news_item_entities (item_id, entity_id, method, confidence) "
                                           "SELECT $1, $2, $3, $4 WHERE EXISTS (SELECT 1 FROM entities WHERE id = $2) ON CONFLICT DO NOTHING",
                                           [(r["id"], e, m, max(0.01, min(1.0, c))) for e, (m, c) in best.items()])
                await conn.execute("UPDATE news_items SET linked_at = $2 WHERE id = $1", r["id"], now)
        linked += 1
        links += len(best)
    return {"linked": linked, "links": links}


# ------------------------------------------------------------------------------------------------ summaries through the AI router (Part 23)
SUMMARY_SCHEMA = {"type": "object", "required": ["summary"], "additionalProperties": False,
                  "properties": {"summary": {"type": "string", "minLength": 20, "maxLength": 240},
                                 "entities": {"type": "array", "items": {"type": "string"}, "maxItems": 8}}}
SUMMARY_SYSTEM = ("You write FinLit's one-line summary of an official announcement, from its headline and publisher only. One plain sentence of at "
                  "most 30 words saying what was announced and by whom. Describe; never advise, rate, predict or give an opinion. State no "
                  "figure that is not in the headline. Answer only JSON: {\"summary\": \"...\", \"entities\": [ids from the candidate list that "
                  "the sentence names]}.")


async def router_ready(store, env: Optional[Dict[str, str]] = None) -> bool:
    """Whether any provider could serve the card task now (on, client built, key set, model chosen); quota is the router's to judge."""
    from ..ai import providers
    try:
        rows = await providers.load(store.pool)
    except Exception:
        return False
    env = env if env is not None else providers.env_now()
    return any(providers.readiness(r, env)[0] == "ready" for r in providers.order(rows, "card"))


@_ai_feature("world_lines")   # task #794 (F2): its outside AI calls follow this feature's mode
async def summarise(store, now: Optional[datetime] = None, limit: int = SUMMARY_PER_RUN, router: Any = None) -> Dict[str, Any]:
    from ..ai.clients import Prompt
    from ..ai.router import Router, card
    from ..ai.validators import Spec
    now = now or datetime.now(timezone.utc)
    if router is None and not await router_ready(store):
        return {"asked": 0, "written": 0, "note": "no AI provider ready: the facts-only line is shown"}
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT i.id, i.title, i.published_at, i.kind, s.name AS source, "
            "COALESCE((SELECT array_agg(e.entity_id) FROM news_item_entities e WHERE e.item_id = i.id), '{}') AS ents "
            "FROM news_items i JOIN world_sources s ON s.id = i.source_id WHERE i.summary IS NULL AND i.summary_tries < $1 AND i.published_at >= $2 "
            "AND i.linked_at IS NOT NULL AND NOT i.tip_flag AND i.display_class = 'headline' AND i.kind <> 'media' ORDER BY i.published_at DESC LIMIT $3",
            SUMMARY_TRIES, now - SUMMARY_MAX_AGE, limit)
    own = router is None
    router = router or Router(store)
    written = 0
    try:
        for r in rows:
            ents = list(r["ents"] or [])
            prompt = Prompt(system=SUMMARY_SYSTEM, max_tokens=200,
                            user=jsonx.dumps({"headline": r["title"], "publisher": r["source"], "kind": KIND_LABEL.get(r["kind"], r["kind"]),
                                               "candidates": ents}).decode())
            spec = Spec(schema=SUMMARY_SCHEMA, candidates=ents, facts={"headline": r["title"]})
            res = await card(router, f"wire:{r['id']}", "1", prompt, spec, facts={"headline": r["title"]})
            text = (res.data or {}).get("summary") if res.ok and isinstance(res.data, dict) else None
            async with store.pool.acquire() as conn:
                if text:
                    await conn.execute("UPDATE news_items SET summary = $2, summary_label = $3, summary_by = $4, summary_at = $5 WHERE id = $1",
                                       r["id"], text.strip(), res.label, res.provider, now)
                    written += 1
                else:
                    await conn.execute("UPDATE news_items SET summary_tries = summary_tries + 1 WHERE id = $1", r["id"])
    finally:
        if own:
            await router.close()
    return {"asked": len(rows), "written": written}


# ------------------------------------------------------------------------------------------------ the groups (Console, Sources page)
async def write_groups(store, groups: Dict[str, List[Dict[str, Any]]], now: datetime, label: str = "official wire") -> None:
    """For each wire group read in this run: its world_groups row (Part 22's table), so Console > World sources and the public Sources page show
    the wire like every other group. "serving" is the group's first source by priority that answered fresh."""
    async with store.pool.acquire() as conn:
        for grp, tried in groups.items():
            srcs = [dict(r) for r in await conn.fetch("SELECT id, name, priority, delay, attribution, max_age_h, newest_item_at, last_success_at, "
                                                       "last_error_at, enabled, status FROM world_sources WHERE grp = $1 AND status = 'active' "
                                                       "ORDER BY priority, id", grp)]
            fresh = [s for s in srcs if s["enabled"] and register.health(s, now) == "ok"]
            serving = fresh[0]["id"] if fresh else None
            items = await conn.fetch("SELECT i.source_id, i.dedup_key, i.title, i.published_at, i.url, s.delay, s.attribution FROM news_items i "
                                     "JOIN world_sources s ON s.id = i.source_id WHERE s.grp = $1 ORDER BY i.published_at DESC LIMIT $2", grp, KEEP_ITEMS)
            js = [Item(source_id=i["source_id"], kind="story", key=i["dedup_key"], title=i["title"], as_of=i["published_at"], delay=i["delay"],
                       attribution=i["attribution"], url=i["url"]).to_json() for i in items]
            newest = items[0]["published_at"] if items else None
            ok = [t for t in tried if t["outcome"] in ("ok", "stale")]
            note = (f"{label}: {len(ok)} of {len(tried)} source(s) read this run" if tried else label)
            await conn.execute(
                "INSERT INTO world_groups (grp, serving, serving_since, checked_at, newest_at, items, tried, note) VALUES ($1, $2, $3, $3, $4, $5::jsonb, $6::jsonb, $7) "
                "ON CONFLICT (grp) DO UPDATE SET serving = EXCLUDED.serving, serving_since = CASE WHEN world_groups.serving IS DISTINCT FROM EXCLUDED.serving "
                "THEN EXCLUDED.serving_since ELSE COALESCE(world_groups.serving_since, EXCLUDED.serving_since) END, checked_at = EXCLUDED.checked_at, "
                "newest_at = COALESCE(EXCLUDED.newest_at, world_groups.newest_at), items = EXCLUDED.items, tried = EXCLUDED.tried, note = EXCLUDED.note",
                grp, serving, now, newest, jsonx.dumps(js).decode(), jsonx.dumps(tried).decode(), note)


async def new_generation(store) -> None:
    """Retires the public route's Redis copies (they carry the generation) and the Sources page's copy."""
    try:
        await store.redis.incr(GEN_KEY)
        await store.redis.delete("world:sources:v1")
    except Exception:
        pass


# ------------------------------------------------------------------------------------------------ retention
async def prune(store, now: datetime, force: bool = False) -> int:
    """Once a day: deletes items older than KEEP_DAYS that neither lead nor anchor a story (in batches); returns how many."""
    try:
        if not force and await store.redis.get(PRUNE_KEY):
            return 0
    except Exception:
        pass
    cutoff = now - timedelta(days=KEEP_DAYS)
    async with store.pool.acquire() as conn:
        n = await conn.fetchval(
            "WITH old AS (SELECT id FROM news_items i WHERE published_at < $1 AND NOT EXISTS (SELECT 1 FROM news_stories s WHERE s.lead_item = i.id "
            "OR s.anchor_item = i.id) LIMIT $2), gone AS (DELETE FROM news_items WHERE id IN (SELECT id FROM old) RETURNING 1) SELECT count(*) FROM gone",
            cutoff, PRUNE_BATCH)
    try:
        await store.redis.set(PRUNE_KEY, now.isoformat(), ex=86400 if int(n or 0) < PRUNE_BATCH else 600)
    except Exception:
        pass
    return int(n or 0)


# ------------------------------------------------------------------------------------------------ the job
async def wire_rows(store) -> List[Dict[str, Any]]:
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch("SELECT * FROM world_sources WHERE status = 'active' ORDER BY grp, priority, id")]
    return [r for r in rows if is_wire(r)]


async def read(store, rows: List[Dict[str, Any]], http: Http, now: datetime, max_minutes: float, started: float) -> Dict[str, Any]:
    groups: Dict[str, List[Dict[str, Any]]] = {}
    left: List[str] = []
    new = narrowed = 0
    for row in rows:
        if time.monotonic() - started > max_minutes * 60:
            left.append(row["id"])
            continue
        r = await read_source(store, http, row, now)
        new += r["new"]
        narrowed += int(r.get("narrowed") or 0)
        groups.setdefault(row["grp"], []).append({"id": r["id"], "outcome": r["outcome"], "detail": r["detail"]})
    return {"groups": groups, "left": left, "new": new, "narrowed": narrowed}


async def run(store, max_minutes: float = 3.0, http: Optional[Http] = None, now: Optional[datetime] = None, router: Any = None,
              summaries: bool = True) -> Dict[str, Any]:
    """The world-wire job."""
    started = time.monotonic()
    now = now or datetime.now(timezone.utc)
    rows = await wire_rows(store)
    todo, skipped = [], {}
    for r in rows:
        ok, outcome, _ = readable(r)
        if not ok:
            skipped[r["id"]] = outcome
        elif due(r, now):
            todo.append(r)
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None))
    try:
        got = await read(store, todo, http, now, max_minutes, started)
    finally:
        if own:
            await http.close()
    linked = await link_pending(store, now=now)
    summary: Dict[str, Any] = {"asked": 0, "written": 0}
    if summaries and time.monotonic() - started < max_minutes * 60:
        try:
            summary = await summarise(store, now, router=router)
        except Exception as e:      # the router is never a reason for the wire to fail
            summary = {"asked": 0, "written": 0, "error": type(e).__name__}
    local: Dict[str, Any] = {"made": 0, "lines": 0}
    if summaries and time.monotonic() - started < max_minutes * 60:   # task #852 (plan F3): the same line with no model, kept beside the model's
        from . import local_lines
        local = await local_lines.run(store, "wire", now)
    await write_groups(store, got["groups"], now)
    if got["new"] or linked["linked"] or summary.get("written"):
        await new_generation(store)
    pruned = await prune(store, now)
    failed = [t["id"] for ts in got["groups"].values() for t in ts if t["outcome"] == "failed"]
    async with store.pool.acquire() as conn:
        sources_24h = int(await conn.fetchval("SELECT count(DISTINCT source_id) FROM news_items WHERE fetched_at >= $1", now - timedelta(hours=24)) or 0)
    return {"status": "ok" if not failed and not got["left"] else "partial", "sources": len(rows), "read": len(todo) - len(got["left"]),
            "new": got["new"], "narrowed": got["narrowed"], "failed": failed, "notReached": got["left"], "notRead": skipped, "linked": linked, "summaries": summary, "localLines": local,
            "pruned": pruned, "sourcesWithItems24h": sources_24h, "requests": http.calls, "seconds": round(time.monotonic() - started, 1)}


async def check_group(store, http: Http, grp: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The Console's "Check now" for a wire group: every source of the group in use is asked now (a resting one too; a switched-off one never)."""
    now = now or datetime.now(timezone.utc)
    rows = [r for r in await wire_rows(store) if r["grp"] == grp]
    tried = []
    for r in rows:
        ok, outcome, detail = readable(r)
        if not ok:
            tried.append({"id": r["id"], "outcome": outcome, "detail": detail})
            continue
        res = await read_source(store, http, r, now)
        tried.append({"id": res["id"], "outcome": res["outcome"], "detail": res["detail"]})
    await link_pending(store, now=now)
    await write_groups(store, {grp: tried}, now)
    await new_generation(store)
    async with store.pool.acquire() as conn:
        g = await conn.fetchrow("SELECT serving, note FROM world_groups WHERE grp = $1", grp)
    answered = any(t["outcome"] in ("ok", "stale") for t in tried)
    return {"group": grp, "serving": g["serving"] if g else None, "answered": answered, "switched": False, "tried": tried,
            "note": g["note"] if g else ""}
