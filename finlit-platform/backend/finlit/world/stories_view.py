"""What GET /api/world/stories shows (docs/WORLD.md, Part 4, task #587, D56): the desk's stories, one per event, most important first.

Each story: its headline (the lead item's: the official item where one anchors it, else the earliest report), the lead's link and outlet,
FinLit's own one-line summary only where the AI router wrote one that passed its checks (with its label, "AI-assisted · not reviewed"),
otherwise the line of facts FinLit holds ("Reported by 6 outlets since 14:05 IST. Names: BASF, Aether Industries."), how many outlets carry it,
when it was first and last seen, whether an official release anchors it, the names in it, and how many tip or brokerage-call headlines in it
are held back under FinLit's no-advice rule. GET /api/world/stories/{id} adds the reports themselves: headline, outlet, link and time each
(never an article's text), the official anchor first; a headline found through GDELT's machine translation says so and in which language.

Filters: region (the wire's bands), hours (the last 1-72 hours, 48 by default), min_outlets (1 by default), limit (1-50, 20 by default).
Describes; never advises.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import orjson

from .. import wording
from .media import mt_label
from .wire_view import BANDS, IST, KIND_LABEL

MAX_LIMIT = 50
MAX_HOURS = 72
CACHE_S = 60
AI_LABEL = "AI-assisted · not reviewed"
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
    return f"{outlets} outlet{'s' if outlets != 1 else ''} · first reported {hhmm(first)}"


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
       COALESCE(li.outlet, ls.name) AS lead_outlet, ls.attribution AS lead_attribution, ls.id AS lead_source, ai.outlet AS anchor_outlet,
       COALESCE((SELECT json_agg(json_build_object('id', e.id, 'name', e.name, 'kind', e.kind) ORDER BY array_position(s.entities, e.id))
                 FROM entities e WHERE e.id = ANY(s.entities)), '[]'::json) AS ents,
       (SELECT name FROM world_sources WHERE id = ai.source_id) AS anchor_source
FROM news_stories s
JOIN news_items li ON li.id = s.lead_item
JOIN world_sources ls ON ls.id = li.source_id
LEFT JOIN news_items ai ON ai.id = s.anchor_item
WHERE s.status IN ('open', 'closed') AND s.last_seen >= $1 AND s.outlets >= $2 AND NOT li.tip_flag
  AND ($3::text[] IS NULL OR s.region = ANY($3::text[]))
  AND ($5::bigint IS NULL OR s.id = $5)
ORDER BY (s.official OR s.outlets >= 2) DESC, s.importance DESC, s.last_seen DESC, s.id DESC
LIMIT $4
"""

_MEMBERS = """
SELECT i.id, i.title, i.url, i.kind, i.published_at, i.time_precision, i.language, i.translated, i.cluster_how, COALESCE(i.outlet, s.name) AS outlet,
       s.attribution, s.id AS source_id
FROM news_items i JOIN world_sources s ON s.id = i.source_id
WHERE i.story_id = $1 AND NOT i.tip_flag AND i.kind <> 'filing'
ORDER BY (i.kind = 'official') DESC, i.published_at, i.id
LIMIT $2
"""


def _ents(v: Any) -> List[Dict[str, Any]]:
    return orjson.loads(v) if isinstance(v, (str, bytes)) else (v or [])


def story_json(r: Dict[str, Any]) -> Dict[str, Any]:
    ents = _ents(r["ents"])
    names = [e["name"] for e in ents if e.get("kind") not in ("country", "place")] or [e["name"] for e in ents]
    official = (r.get("anchor_source") or r.get("anchor_outlet")) if r.get("official") else None
    summary = None
    if r.get("summary") and not wording.problems(r["summary"]):
        summary = {"text": r["summary"], "label": r.get("summary_label") or AI_LABEL}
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
    return {"id": m["id"], "title": m["title"], "url": m["url"], "outlet": outlet, "kind": m["kind"], "kindLabel": KIND_LABEL.get(m["kind"], m["kind"]),
            "credit": credit(m["attribution"], outlet), "publishedAt": m["published_at"].astimezone(timezone.utc).isoformat(),
            "when": when_text(m["published_at"]), "language": m["language"], "translation": mt_label(m["language"]) if m["translated"] else None,
            "how": m["cluster_how"]}


async def latest(store, region: str = "", hours: int = 48, min_outlets: int = 1, limit: int = 20, now: Optional[datetime] = None,
                 story_id: Optional[int] = None, members: int = 0) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    hours = max(1, min(MAX_HOURS, int(hours)))
    limit = max(1, min(MAX_LIMIT, int(limit)))
    min_outlets = max(1, min(20, int(min_outlets)))
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(_STORIES, now - timedelta(hours=hours) if story_id is None else EPOCH,
                                                  min_outlets if story_id is None else 1, BANDS.get(region) if region else None, limit, story_id)]
        out = [story_json(r) for r in rows]
        if members:
            for s in out:
                s["reports"] = [member_json(dict(m)) for m in await conn.fetch(_MEMBERS, s["id"], members)]
        stats = await conn.fetchrow("SELECT count(*) FILTER (WHERE status = 'open') AS open, max(updated_at) AS updated FROM news_stories")
        media = await conn.fetchrow("SELECT count(*) AS items, count(DISTINCT outlet_domain) AS outlets, count(*) FILTER (WHERE tip_flag) AS tips "
                                    "FROM news_items WHERE kind = 'media' AND fetched_at >= $1", now - timedelta(hours=24))
    return {"stories": out, "count": len(out),
            "filters": {"region": region or None, "hours": hours, "minOutlets": min_outlets, "limit": limit},
            "totals": {"open": int(stats["open"] or 0), "mediaItems24h": int(media["items"] or 0), "outlets24h": int(media["outlets"] or 0),
                       "heldBack24h": int(media["tips"] or 0),
                       "updated": stats["updated"].astimezone(timezone.utc).isoformat() if stats["updated"] else None},
            "note": NOTE, "asOf": now.isoformat()}
