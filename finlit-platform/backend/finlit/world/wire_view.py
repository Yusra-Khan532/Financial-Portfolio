"""What the public route GET /api/world/wire shows (docs/WORLD.md, Part 3, task #578): the newest items of the official wire.

Each item: the headline, the link to the source's own page, the source's name and credit line, the time (or the date alone when the publisher gives
no time), its kind, the names it was linked to, and FinLit's own one-line summary only where the AI router gave one that passed its checks (with
its label, "AI-assisted · not reviewed"); otherwise the facts-only line, built from the facts FinLit holds: who published it, what kind of item it
is, when, and the names in it. Headlines worded as tips or brokerage calls (a press release's, never a regulator's) are not listed.

Filters: region (in, us, eu, asia, global: the coverage map's bands), kind (official by default; filing, press-release, or all), source (one
register id), limit (1-50, 20 by default). Without a source filter, at most per_source items come from one source (3 by default), so one bursty
publisher (forty SEC filings an hour) never fills the list.

Task #646 (D109): only items the market gate keeps (world/market_gate.py, read on each item's own headline and names, with its story's Part 10
drivers), each with the Indian sectors and shares it reaches; a routine notice (a visit, a greeting, a scheme launch, a parliamentary answer)
is counted as left out, never listed. Describes; never advises.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from .. import jsonx
from . import wording   # Part 16: the Global Desk's one wording module (Part 0's advice words, labels, desk rules)

IST = timezone(timedelta(hours=5, minutes=30))
BANDS: Dict[str, List[str]] = {"in": ["IN"], "us": ["US"], "eu": ["EU", "UK", "GB", "DE", "FR", "CH"],
                               "asia": ["JP", "CN", "HK", "SG", "KR", "TW", "AU", "ID"], "global": ["GLOBAL"]}
KINDS = ("official", "filing", "press-release", "all")
KIND_LABEL = {"official": "Official release", "filing": "Company filing", "press-release": "Press release", "news": "News"}
MAX_LIMIT = 50
CACHE_S = 60
FACTS_LABEL = "Facts only"


def when_text(at: datetime, day: bool) -> str:
    """"7 Dec 2026, 14:30 IST", or "7 Dec 2026" when the publisher gave a date only (the date as the publisher wrote it, in its own zone)."""
    if day:
        return f"{at.day} {at.strftime('%b %Y')}"
    t = at.astimezone(IST)
    return f"{t.day} {t.strftime('%b %Y, %H:%M')} IST"


def facts_line(source: str, kind: str, names: List[str]) -> str:
    line = f"{KIND_LABEL.get(kind, kind)} from {source}"
    if names:
        line += ". Names: " + ", ".join(names[:4])
    return line + "."


SQL = """
WITH pick AS (
    SELECT i.*, s.name AS source_name, s.attribution, s.region AS source_region, s.homepage,
           row_number() OVER (PARTITION BY i.source_id ORDER BY i.published_at DESC, i.id DESC) AS nth
    FROM news_items i JOIN world_sources s ON s.id = i.source_id
    WHERE NOT i.tip_flag AND i.display_class = 'headline' AND s.status <> 'retired' AND i.kind <> 'media'
      AND ($1::text[] IS NULL OR s.region = ANY($1::text[]))
      AND ($2::text IS NULL OR i.kind = $2)
      AND ($3::text IS NULL OR i.source_id = $3)
      AND i.published_at >= $6
)
SELECT p.*, COALESCE((SELECT json_agg(json_build_object('id', e.id, 'name', e.name, 'kind', e.kind, 'country', e.country,
                                                      'industry', e.codes->>'industry', 'india', e.codes->'india') ORDER BY ie.confidence DESC, e.name)
                      FROM news_item_entities ie JOIN entities e ON e.id = ie.entity_id WHERE ie.item_id = p.id), '[]'::json) AS ents
FROM pick p WHERE p.nth <= $4 ORDER BY p.published_at DESC, p.id DESC LIMIT $5
"""


def item_json(r: Dict[str, Any]) -> Dict[str, Any]:
    ents = r["ents"]
    ents = jsonx.loads(ents) if isinstance(ents, (str, bytes)) else (ents or [])
    day = r["time_precision"] == "day"
    names = [e["name"] for e in ents]
    summary = None
    if r.get("summary") and wording.ok(r["summary"], "desk"):
        summary = {"text": r["summary"], "label": wording.fixed_label(r.get("summary_label")) or wording.LABEL_AI_NOT_REVIEWED}
    return {"id": r["id"], "title": r["title"], "url": r["url"], "kind": r["kind"], "kindLabel": KIND_LABEL.get(r["kind"], r["kind"]),
            "source": {"id": r["source_id"], "name": r["source_name"], "credit": r["attribution"], "region": r["source_region"]},
            "publishedAt": r["published_at"].astimezone(timezone.utc).isoformat(), "dateOnly": day,
            "when": when_text(r["published_at"] if not day else r["published_at"].astimezone(_zone(r)), day),
            "summary": summary, "facts": facts_line(r["source_name"], r["kind"], names), "storyId": r.get("story_id"),
            "entities": [{"id": e["id"], "name": e["name"], "kind": e["kind"]} for e in ents[:6]], "market": r.get("market")}


def _zone(r: Dict[str, Any]) -> Any:
    """The publisher's own zone, for printing a date-only item's date as the publisher wrote it."""
    from zoneinfo import ZoneInfo
    region = (r.get("source_region") or "").upper()
    return {"IN": IST, "US": ZoneInfo("America/New_York"), "CN": timezone(timedelta(hours=8)), "JP": timezone(timedelta(hours=9)),
            "UK": ZoneInfo("Europe/London"), "EU": ZoneInfo("Europe/Berlin")}.get(region, timezone.utc)


READ_FACTOR = 6        # items read per item shown, so the items the gate leaves out do not shorten the list
_TAGS = "SELECT story_id, driver, score FROM story_drivers WHERE story_id = ANY($1::bigint[]) AND score >= $2 ORDER BY story_id, score DESC, driver"


async def gate_rows(conn, rows: List[Dict[str, Any]], now: datetime) -> List[Dict[str, Any]]:
    """Each row with the market gate's decision on its own headline and names (and its story's Part 10 drivers), as `market`."""
    from . import market_gate, stories_view
    from .channels import pulse_groups
    from .tag_data import SHOW_MIN
    sids = sorted({int(r["story_id"]) for r in rows if r.get("story_id")})
    tags: Dict[int, List[Dict[str, Any]]] = {}
    strength: Dict[str, Dict[str, str]] = {}
    try:
        for t in (await conn.fetch(_TAGS, sids, SHOW_MIN)) if sids else ():
            tags.setdefault(int(t["story_id"]), []).append({"code": t["driver"], "score": round(float(t["score"]), 2)})
        strength = await stories_view.driver_reach_strength(conn)
    except Exception:   # nosec B110 - Part 10's tags and Part 9's rules are additions: the gate reads the headline without them
        pass
    strength = strength or market_gate.seed_reach()
    names = await stories_view.name_index(conn, now)
    groups = pulse_groups()
    for r in rows:
        ents = r["ents"]
        ents = jsonx.loads(ents) if isinstance(ents, (str, bytes)) else (ents or [])
        cty = (r.get("source_region") or "").upper()
        d = market_gate.decide([r["title"]], ents, tags.get(int(r["story_id"] or 0), []), strength, sources=[r["source_id"]],
                               official=r["kind"] == "official", india_outlet=cty == "IN", outlet_country=cty if len(cty) == 2 else "", names=names,
                               outlet_domain=r.get("outlet_domain") or "")
        r["market"] = market_gate.slim(market_gate.with_links(d, groups))
    return rows


async def latest(store, region: str = "", kind: str = "official", source: str = "", limit: int = 20, per_source: int = 3,
                 now: Optional[datetime] = None, days: int = 30, gate: bool = True) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    kind = kind if kind in KINDS else "official"
    limit = max(1, min(MAX_LIMIT, int(limit)))
    per = limit if source else max(1, min(limit, int(per_source)))
    read_per, read_limit = (per * READ_FACTOR, limit * READ_FACTOR) if gate else (per, limit)
    left_out = 0
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(SQL, BANDS.get(region) if region else None, None if kind == "all" else kind, source or None,
                                                  read_per, read_limit, now - timedelta(days=days))]
        if gate:
            rows = await gate_rows(conn, rows, now)
            left_out = sum(1 for r in rows if not r["market"]["kept"])
            per_src: Dict[str, int] = {}
            keep = []
            for r in rows:
                if not r["market"]["kept"] or per_src.get(r["source_id"], 0) >= per:
                    continue
                per_src[r["source_id"]] = per_src.get(r["source_id"], 0) + 1
                keep.append(r)
            rows = keep[:limit]
        stats = await conn.fetchrow(
            "SELECT count(*) FILTER (WHERE status = 'active') AS active, count(*) FILTER (WHERE status = 'active' AND last_success_at >= $1) AS answered, "
            "max(last_success_at) AS last_read FROM world_sources WHERE grp LIKE 'wire-%' AND 'wire' = ANY(uses) AND kind = 'official'", now - timedelta(hours=24))
    items = [item_json(r) for r in rows]
    return {"items": items, "count": len(items), "filters": {"region": region or None, "kind": kind, "source": source or None, "limit": limit},
            "gate": {"on": gate, "leftOut": left_out, "text": (f"{left_out} routine or non-market item{'s' if left_out != 1 else ''} of the latest "
                                                               f"read left out: only market-moving items are listed") if gate and left_out else None},
            "sources": {"inUse": int(stats["active"] or 0), "answered24h": int(stats["answered"] or 0),
                        "lastRead": stats["last_read"].astimezone(timezone.utc).isoformat() if stats["last_read"] else None},
            "note": "Headline, link, source and time as each publisher gives them. A one-line summary appears only where FinLit's AI writing "
                    "help produced one that passed its checks, labelled as such; otherwise the line of facts FinLit holds.",
            "asOf": now.isoformat()}
