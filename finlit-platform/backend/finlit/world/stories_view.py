"""What GET /api/world/stories shows (docs/WORLD.md, Part 4, task #587, D56): the desk's stories, one per event, most important first.

Each story: its headline (the lead item's: the official item where one anchors it, else the earliest report), the lead's link and outlet,
FinLit's own one-line summary only where the AI router wrote one that passed its checks (with its label, "AI-assisted · not reviewed"),
otherwise the line of facts FinLit holds ("Reported by 6 outlets since 14:05 IST. Names: BASF, Aether Industries."), how many outlets carry it,
when it was first and last seen, whether an official release anchors it, the names in it, and how many tip or brokerage-call headlines in it
are held back under FinLit's no-advice rule. GET /api/world/stories/{id} adds the reports themselves: headline, outlet, link and time each
(never an article's text), the official anchor first; a headline found through GDELT's machine translation says so and in which language.

Filters: region (the wire's bands), hours (the last 1-72 hours, 48 by default), min_outlets (1 by default), limit (1-50, 20 by default).

Part 6 (task #591, D69-D72): the desk's feed. build_base() reads every story of the last 72 hours once (at most 1500), with what each is about
(world/desk.py: countries, region tabs, drivers, NSE sectors, markets, corporate activity, outlets, India relevance), shared for a minute in
Redis; latest() and counts() rank it and apply the desk's filters (desk.Filters) to that one copy. One story also carries its importance parts,
every report's stored details and its timeline. "Updated HH:MM IST" is when the clusterer last stored a story.

Task #646 (D109-D112): every story read here carries the market gate's decision (world/market_gate.py) as `market`: kept or dropped, the
reason, and the Indian sectors and listed shares it reaches. The feed, its counts and facets, the brief's top stories, the sector heat map and
FinLit AI's page reader show only the stories the gate keeps, ranked by importance v2 (reach, market move, coverage, recency, an official
weight only for a market event), global before domestic on the World tab. One story by its id still carries its decision, kept or not.
Describes; never advises.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from . import wording   # Part 16: the Global Desk's one wording module (Part 0's advice words, labels, desk rules)
from . import desk
from .media import mt_label
from .wire_view import BANDS, IST, KIND_LABEL

MAX_LIMIT = 50
MAX_HOURS = 72
CACHE_S = 60
AI_LABEL = wording.LABEL_AI_NOT_REVIEWED   # D5 (Part 16: the one copy is finlit/world/wording.py)
FACTS_LABEL = "Facts only"
EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)     # one story by its id: whenever it was seen
KIND_LABEL = {**KIND_LABEL, "media": "News report"}
NOTE = ("Stories are grouped by FinLit from the headlines of the official wire and the press: one story per event. Each report shows the "
        "outlet's own headline, its link, its name and the time; never the article's text. A one-line summary appears only where FinLit's AI "
        "writing help produced one that passed its checks, labelled as such; otherwise the line of facts FinLit holds. Headlines worded as tips "
        "or brokerage calls are held back and only counted.")


def hhmm(at: datetime) -> str:
    t = at.astimezone(IST)
    return t.strftime("%H:%M") + " IST"


def when_text(at: datetime) -> str:
    t = at.astimezone(IST)
    return f"{t.day} {t.strftime('%b %Y, %H:%M')} IST"


def facts_line(outlets: int, first: datetime, names: List[str], official: Optional[str]) -> str:
    """"Reported by 6 outlets since 14:05 IST. Official release from the Reserve Bank of India. Names: ..."."""
    line = f"Reported by {outlets} outlet{'s' if outlets != 1 else ''} since {hhmm(first)}"
    if official:
        line += f". Official release from {official}"
    if names:
        line += ". Names: " + ", ".join(names[:4])
    return line + "."


def outlets_text(outlets: int, first: datetime) -> str:
    return f"{outlets} outlet{'s' if outlets != 1 else ''} · First reported {hhmm(first)}"


def credit(attribution: str, outlet: str) -> str:
    """The source's credit line with the outlet named where the register leaves it open ("Source: [outlet], found via Google News.")."""
    att = attribution or ""
    return att.replace("[outlet]", outlet) if "[outlet]" in att else att


def hidden_text(n: int) -> Optional[str]:
    if not n:
        return None
    return f"{n} tip or brokerage-call headline{'s' if n != 1 else ''} held back under FinLit's no-advice rule"


_STORIES = """
SELECT s.*, li.title AS lead_title, li.url AS lead_url, li.kind AS lead_kind, li.published_at AS lead_at, li.language AS lead_lang, li.translated AS lead_tl,
       li.country AS lead_country, li.region AS lead_region, li.outlet_domain AS lead_domain, li.outlet AS lead_item_outlet,
       lv.vec AS lead_vec, lv.model AS lead_vec_model,
       COALESCE(li.outlet, ls.name) AS lead_outlet, ls.attribution AS lead_attribution, ls.id AS lead_source, ai.outlet AS anchor_outlet,
       COALESCE((SELECT json_agg(json_build_object('id', e.id, 'name', e.name, 'kind', e.kind, 'country', e.country, 'drivers', e.drivers,
                                                   'industry', e.codes->>'industry', 'nse', e.codes->>'nse', 'level', e.codes->>'level',
                                                   'parent', e.codes->>'parent', 'india', e.codes->'india') ORDER BY array_position(s.entities, e.id))
                 FROM entities e WHERE e.id = ANY(s.entities)), '[]'::json) AS ents,
       (SELECT name FROM world_sources WHERE id = ai.source_id) AS anchor_source
FROM news_stories s
JOIN news_items li ON li.id = s.lead_item
JOIN world_sources ls ON ls.id = li.source_id
LEFT JOIN news_item_vectors lv ON lv.item_id = s.lead_item
LEFT JOIN news_items ai ON ai.id = s.anchor_item
WHERE s.status IN ('open', 'closed') AND s.last_seen >= $1 AND NOT li.tip_flag
  AND ($2::bigint IS NULL OR s.id = $2) AND ($4::bigint[] IS NULL OR s.id = ANY($4::bigint[]))
ORDER BY s.last_seen DESC, s.id DESC
LIMIT $3
"""

# Part 17 (task #642, D95): Part 10's drivers of each story read (the card's threshold), and each driver's NSE sectors through Part 9's active rules.
_TAGGED = "SELECT story_id, driver, score FROM story_drivers WHERE story_id = ANY($1::bigint[]) AND score >= $2 ORDER BY story_id, score DESC, driver"
_REACH = ("SELECT r.driver, r.level, r.nse_code, r.strength FROM driver_sector_rules r JOIN world_channels c ON c.code = r.channel "
          "AND c.status = 'active' WHERE r.status = 'active'")


async def driver_reach_strength(conn) -> Dict[str, Dict[str, str]]:
    """Each driver's NSE sectors through Part 9's active rules (a rule on an industry or basic industry reaches the sector above it), each with
    the strongest rule's strength (the market gate weighs a sector by it). Only rules whose target exists at its level count, as in the driver
    library (world/channels.py library)."""
    from .channels import nodes
    from .market_gate import STRENGTH_W
    ns = nodes()
    out: Dict[str, Dict[str, str]] = {}
    for r in await conn.fetch(_REACH):
        n = ns.get(r["nse_code"])
        if n and n["level"] == r["level"]:
            cur = out.setdefault(r["driver"], {})
            sc = n["sectorCode"]
            if STRENGTH_W.get(r["strength"] or "", 0.5) > STRENGTH_W.get(cur.get(sc, ""), 0.0):
                cur[sc] = r["strength"] or "weak"
    return out


async def driver_reach(conn) -> Dict[str, List[str]]:
    """Each driver's NSE sector codes through Part 9's active rules, in NSE's order."""
    return {d: sorted(v) for d, v in (await driver_reach_strength(conn)).items()}


# The Indian listed companies by the first words of their names (market_gate.NameIndex), read from the entity table once and kept NAMES_S.
NAMES_S = 6 * 3600
_NAMES: Dict[str, Any] = {"at": None, "index": None}
_COMPANIES = ("SELECT id, name, codes->>'industry' AS industry FROM entities WHERE kind = 'company' AND country = 'IN' AND status = 'active' "
              "AND id LIKE 'co:%'")


async def name_index(conn, now: datetime) -> Any:
    from .market_gate import NameIndex
    at = _NAMES["at"]
    if _NAMES["index"] is not None and at is not None and (now - at).total_seconds() < NAMES_S:
        return _NAMES["index"]
    try:
        rows = [dict(r) for r in await conn.fetch(_COMPANIES)]
    except Exception:   # nosec B110 - the index is an addition: without it the gate reads Part 2's links alone
        rows = []
    _NAMES.update(at=now, index=NameIndex(rows) if rows else None)
    return _NAMES["index"]

# Every shown report of the stories read (Part 6): its headline (for the driver phrases and corporate words), outlet, and the countries it names
# (a story's countries are not in news_stories.entities, which keeps the names a story is about, not the places).
_SHOWN = """
SELECT i.story_id, i.title, i.language, COALESCE(i.outlet, ws.name) AS outlet, i.source_id,
       ARRAY(SELECT e.country FROM news_item_entities ie JOIN entities e ON e.id = ie.entity_id
             WHERE ie.item_id = i.id AND e.kind = 'country' AND e.country IS NOT NULL) AS ctys
FROM news_items i JOIN world_sources ws ON ws.id = i.source_id
WHERE i.story_id = ANY($1::bigint[]) AND NOT i.tip_flag AND i.kind <> 'filing'
"""

_MEMBERS = """
SELECT i.id, i.title, i.url, i.kind, i.published_at, i.time_precision, i.language, i.translated, i.cluster_how, COALESCE(i.outlet, s.name) AS outlet,
       s.attribution, s.id AS source_id, i.extra
FROM news_items i JOIN world_sources s ON s.id = i.source_id
WHERE i.story_id = $1 AND NOT i.tip_flag AND i.kind <> 'filing'
ORDER BY (i.kind = 'official') DESC, i.published_at, i.id
LIMIT $2
"""


def _ents(v: Any) -> List[Dict[str, Any]]:
    return jsonx.loads(v) if isinstance(v, (str, bytes)) else (v or [])


def story_json(r: Dict[str, Any]) -> Dict[str, Any]:
    ents = _ents(r["ents"])
    names = [e["name"] for e in ents if e.get("kind") not in ("country", "place")] or [e["name"] for e in ents]
    official = (r.get("anchor_source") or r.get("anchor_outlet")) if r.get("official") else None
    summary = None
    if r.get("summary") and wording.ok(r["summary"], "desk"):
        summary = {"text": r["summary"], "label": wording.fixed_label(r.get("summary_label")) or AI_LABEL}
    lead_outlet = r["lead_outlet"] or ""
    return {"id": r["id"], "title": r["lead_title"] or r["title"],
            "lead": {"url": r["lead_url"], "outlet": lead_outlet, "kind": r["lead_kind"], "kindLabel": KIND_LABEL.get(r["lead_kind"], r["lead_kind"]),
                     "credit": credit(r["lead_attribution"], lead_outlet), "publishedAt": r["lead_at"].astimezone(timezone.utc).isoformat(),
                     "language": r["lead_lang"], "translation": mt_label(r["lead_lang"]) if r["lead_tl"] else None},
            "summary": summary, "facts": facts_line(int(r["outlets"]), r["first_seen"], names, official),
            "outlets": int(r["outlets"]), "items": int(r["coverage"]), "outletsText": outlets_text(int(r["outlets"]), r["first_seen"]),
            "firstSeen": r["first_seen"].astimezone(timezone.utc).isoformat(), "lastSeen": r["last_seen"].astimezone(timezone.utc).isoformat(),
            "firstSeenText": when_text(r["first_seen"]), "official": bool(r["official"]), "officialSource": official,
            "hiddenTips": int(r["hidden_tips"] or 0), "hiddenText": hidden_text(int(r["hidden_tips"] or 0)),
            "languages": list(r.get("languages") or []), "region": r.get("region"), "status": r["status"], "version": int(r["version"]),
            "entities": [{"id": e["id"], "name": e["name"], "kind": e["kind"]} for e in ents[:6]]}


def member_json(m: Dict[str, Any]) -> Dict[str, Any]:
    outlet = m["outlet"] or ""
    out = {"id": m["id"], "title": m["title"], "url": m["url"], "outlet": outlet, "kind": m["kind"], "kindLabel": KIND_LABEL.get(m["kind"], m["kind"]),
           "credit": credit(m["attribution"], outlet), "publishedAt": m["published_at"].astimezone(timezone.utc).isoformat(),
           "when": when_text(m["published_at"]), "language": m["language"], "translation": mt_label(m["language"]) if m["translated"] else None,
           "how": m["cluster_how"]}
    if m["kind"] in ("official", "filing", "press-release"):     # Part 6: what FinLit holds about an official item beyond its headline
        out["detail"] = desk.official_detail(m.get("extra"))
    return out


def updated_text(at: Optional[datetime]) -> Optional[str]:
    return f"Updated {hhmm(at)}" if at else None


def held_back_text(n: int) -> str:
    if not n:
        return "No tip or brokerage-call headline held back in the last 24 hours"
    return f"{n} tip or brokerage-call headline{'s' if n != 1 else ''} held back in the last 24 hours under FinLit's no-advice rule"


async def collect(conn, now: datetime, story_id: Optional[int] = None, cap: int = desk.BASE_CAP, ctx: Optional[desk.Context] = None,
                  hours: int = desk.WINDOW_H, ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
    """The stories of the last 72 hours (or one story, whenever it was seen), each as story_json gives it plus the desk's fields (world/desk.py).
    Part 17: `hours` and `ids` read the given stories of a longer window (the sector heat map's 7 days) with the same fields."""
    since = now - timedelta(hours=hours) if story_id is None else EPOCH
    rows = [dict(r) for r in await conn.fetch(_STORIES, since, story_id, cap, ids)]
    if not rows:
        return []
    ctx = ctx or await desk.load_context(conn)
    from . import gate_model, market_gate
    from .tag_data import SHOW_MIN
    tagged: Dict[int, List[Dict[str, Any]]] = {}
    strength: Dict[str, Dict[str, str]] = {}
    try:
        for t in await conn.fetch(_TAGGED, [r["id"] for r in rows], SHOW_MIN):
            tagged.setdefault(int(t["story_id"]), []).append({"code": t["driver"], "score": round(float(t["score"]), 2)})
    except Exception:   # nosec B110 - Part 10's tags are an addition here: the desk reads without them
        tagged = {}
    try:
        strength = await driver_reach_strength(conn)
    except Exception:   # nosec B110 - without Part 9's table the gate reads the seeded rules (market_gate.seed_reach)
        strength = {}
    strength = strength or market_gate.seed_reach()
    reach_of = {d: sorted(v) for d, v in strength.items()}
    names = await name_index(conn, now)
    from .channels import pulse_groups
    groups = pulse_groups()
    shown: Dict[int, List[Dict[str, Any]]] = {}
    for m in await conn.fetch(_SHOWN, [r["id"] for r in rows]):
        shown.setdefault(m["story_id"], []).append(dict(m))
    out = []
    for r in rows:
        ents = _ents(r["ents"])
        mem = shown.get(r["id"]) or []
        ctys = list(dict.fromkeys(c for m in mem for c in (m["ctys"] or ())))
        places = [{"id": f"cty:{c}", "kind": "country", "country": c, "name": ctx.country_names.get(c, c)} for c in ctys]
        lead = r["lead_title"] or r["title"]
        titles = [lead] + [m["title"] for m in mem if m["language"] == "en" and m["title"] != lead][:12]
        outlets = [r["lead_outlet"] or ""] + [m["outlet"] for m in mem]
        s = story_json(r)
        s["lastSeenText"] = desk.hhmm_day(r["last_seen"], now)
        s["lastSeenFull"] = when_text(r["last_seen"])
        s = desk.enrich(s, ents + places, titles, outlets, r.get("lead_country"), r.get("lead_region"), ctx)
        tags = tagged.get(int(r["id"])) or []
        s["tagged"] = [{"code": t["code"], "name": (ctx.drivers.get(t["code"]) or {}).get("name", t["code"]), "score": t["score"]} for t in tags]
        _ind, sec_names = desk.sectors_map()
        s["reach"] = [{"code": c, "name": sec_names.get(c, c)} for c in sorted({c for t in tags for c in reach_of.get(t["code"], ())})]
        lead_cty = str(r.get("lead_country") or "").upper() or market_gate.tld_country(r.get("lead_domain"))
        srcs = list(dict.fromkeys([r.get("lead_source") or ""] + [m["source_id"] for m in mem if m.get("source_id")]))
        d = market_gate.decide(titles, ents + places, tags, strength, sources=srcs, official=bool(r.get("official")), india_outlet=lead_cty == "IN",
                               outlet_country=lead_cty, names=names, outlet_domain=r.get("lead_domain") or "")
        # task #646 stage 2 (D138-D141): the learned check on the lead headline's stored vector; a no-op without the model or the vector
        d = gate_model.review(d, lead, r.get("lead_vec"), vec_model=r.get("lead_vec_model"), sources=srcs, official=bool(r.get("official")),
                              outlet=r.get("lead_item_outlet") or "")
        s["market"] = market_gate.slim(market_gate.with_links(d, groups))
        s["scope"] = desk.scope_of(s["countries"])
        s["leadSource"] = r.get("lead_source")
        out.append(s)
    return out


async def totals(conn, now: datetime) -> Dict[str, Any]:
    stats = await conn.fetchrow("SELECT count(*) FILTER (WHERE status = 'open') AS open, max(updated_at) AS updated FROM news_stories")
    media = await conn.fetchrow("SELECT count(*) AS items, count(DISTINCT outlet_domain) AS outlets, count(*) FILTER (WHERE tip_flag) AS tips "
                                "FROM news_items WHERE kind = 'media' AND fetched_at >= $1", now - timedelta(hours=24))
    held = int(media["tips"] or 0)
    return {"open": int(stats["open"] or 0), "mediaItems24h": int(media["items"] or 0), "outlets24h": int(media["outlets"] or 0),
            "heldBack24h": held, "heldBackText": held_back_text(held),
            "updated": stats["updated"].astimezone(timezone.utc).isoformat() if stats["updated"] else None, "updatedText": updated_text(stats["updated"])}


async def build_base(store, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The desk's shared copy (world/desk.py): every story of the last 72 hours with its desk fields, the totals and the country names."""
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        ctx = await desk.load_context(conn)
        stories = await collect(conn, now, ctx=ctx)
        tot = await totals(conn, now)
    return {"stories": stories, "totals": tot, "countryNames": ctx.country_names, "builtAt": now.isoformat()}


def _desk_echo(f: desk.Filters) -> Dict[str, Any]:
    return {"tab": f.tab, "market": list(f.market), "corporate": list(f.corporate), "country": list(f.country), "outlet": list(f.outlet),
            "driver": list(f.driver), "sector": list(f.sector), "importance": f.importance or None, "official": f.official, "lang": list(f.lang),
            "symbols": len(f.symbols), "q": f.q or None, "tagged": list(f.tagged), "reach": list(f.reach)}


async def latest(store, region: str = "", hours: int = 48, min_outlets: int = 1, limit: int = 20, now: Optional[datetime] = None,
                 story_id: Optional[int] = None, members: int = 0, filters: Optional[desk.Filters] = None, offset: int = 0,
                 base: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """The desk's stories, ranked India-first (importance v1, D69) and filtered (Part 6); or one story with its reports, timeline and importance."""
    now = now or datetime.now(timezone.utc)
    hours = max(1, min(MAX_HOURS, int(hours)))
    limit = max(1, min(MAX_LIMIT, int(limit)))
    min_outlets = max(1, min(20, int(min_outlets)))
    if story_id is not None:
        async with store.pool.acquire() as conn:
            out = await collect(conn, now, story_id=story_id, cap=1)
            for s in out:
                s["importance"] = desk.score(s, now)
                if members:
                    s["reports"] = [member_json(dict(m)) for m in await conn.fetch(_MEMBERS, s["id"], members)]
                    s["timeline"] = desk.timeline(s["reports"])
            tot = await totals(conn, now)
        return {"stories": out, "count": len(out), "filters": {"region": None, "hours": hours, "minOutlets": 1, "limit": 1},
                "totals": tot, "note": NOTE, "asOf": now.isoformat()}
    f = filters or desk.parse(region=region, hours=hours, min_outlets=min_outlets, bands=tuple(BANDS))
    base = base or await build_base(store, now)
    picked = desk.select(base["stories"], f, now, BANDS)
    offset = max(0, int(offset))
    out = picked[offset:offset + limit]
    return {"stories": out, "count": len(out), "total": len(picked), "offset": offset,
            "filters": {"region": f.region or None, "hours": f.hours, "minOutlets": f.min_outlets, "limit": limit}, "desk": _desk_echo(f),
            "totals": base["totals"], "note": NOTE, "asOf": now.isoformat()}


async def counts(store, filters: desk.Filters, now: Optional[datetime] = None, base: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """GET /api/world/counts: the filter chips' numbers, the held-back counter and the time of the last update (Part 6)."""
    now = now or datetime.now(timezone.utc)
    base = base or await build_base(store, now)
    out = desk.facets(base["stories"], filters, now, BANDS, base.get("countryNames") or {})
    return {**out, "top20Codes": list(desk.TOP20), "filters": _desk_echo(filters), "hours": filters.hours, "totals": base["totals"],
            "asOf": now.isoformat()}


GATE_ITEMS = 300


def gate_report(base: Dict[str, Any], now: datetime, hours: int = 48) -> Dict[str, Any]:
    """The Console's "Not market-moving" view (task #646, D109): the stories of the last `hours` the market gate kept and dropped, by the source
    that leads each and by reason, and the newest dropped stories with their reason, so the team sees what the gate leaves out."""
    from .market_gate import REASON_LABEL
    since = now - timedelta(hours=hours)
    stories = [x for x in base.get("stories") or () if datetime.fromisoformat(x["lastSeen"]) >= since and x.get("market")]
    by_source: Dict[str, Dict[str, int]] = {}
    by_reason: Dict[str, int] = {}
    dropped = []
    for x in stories:
        m = x["market"]
        src = x.get("leadSource") or "unknown"
        row = by_source.setdefault(src, {"kept": 0, "dropped": 0})
        row["kept" if m.get("kept") else "dropped"] += 1
        if not m.get("kept"):
            code = m.get("notice") or m.get("code") or "none"
            by_reason[code] = by_reason.get(code, 0) + 1
            dropped.append(x)
    dropped.sort(key=lambda x: (x["lastSeen"], x["id"]), reverse=True)
    kept_n = sum(1 for x in stories if x["market"].get("kept"))
    return {"hours": hours, "stories": len(stories), "kept": kept_n, "dropped": len(stories) - kept_n,
            "bySource": sorted(({"source": k, **v} for k, v in by_source.items()), key=lambda r: (-r["dropped"], -r["kept"], r["source"])),
            "byReason": sorted(({"code": k, "label": REASON_LABEL.get(k, k), "n": v} for k, v in by_reason.items()), key=lambda r: (-r["n"], r["code"])),
            "items": [{"id": x["id"], "title": x["title"], "outlet": (x.get("lead") or {}).get("outlet"), "url": (x.get("lead") or {}).get("url"),
                       "source": x.get("leadSource"), "lastSeen": x["lastSeen"], "when": x.get("lastSeenText"), "outlets": x["outlets"],
                       "official": x.get("official"), "notice": x["market"].get("notice"), "code": x["market"].get("code"),
                       "reason": x["market"].get("reason"), "rules": x["market"].get("rules")} for x in dropped[:GATE_ITEMS]],
            "more": max(0, len(dropped) - GATE_ITEMS), "asOf": now.isoformat()}
