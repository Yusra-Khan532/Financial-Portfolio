"""World updates inside the knowledge, part 1 (FinLit AI plan A7, task #828; the owner, 18 Dec 2026).

The Global Desk already reads the world's official wire and press, groups items into stories, tags each story with the world drivers it moves
(story_drivers, the world-tag job) and judges which stories matter to India (story_events.gated, the world-classify job). Its curated rules
(driver_sector_rules, with their channel) say which Indian sector, industry or sub-industry each driver reaches and how. This job writes one
dated, sourced "What changed" line into each Learn industry or sub-industry document a story reaches, so a reader of the document (and FinLit
AI reading it) sees the world moves that touch the industry:

    World: <the story's headline> (<outlet>, <date>). Through <channel>: <what the rule says it tends to do>.

Rules of the desk kept as they are:
- only while the desk is open to everyone (the world_desk switch, Console > Data health > Feature switches): with the switch off nothing is
  written and nothing already written changes (the page reads only lines not held; the desk's lines are held while the desk is closed);
- only stories the desk's gate kept (story_events.gated) whose headline is a headline (not internal, not a tip); a top-tier story only once a
  person has published or approved its card (the desk's own review rule);
- only rules that are active, through an active channel, tagged with a score of at least 0.6 (what the desk's card shows);
- each line passes the Learn checks (call words, sample values, links); a line that fails is stored held, never shown.
Describe, never advise. Nothing is deleted."""
from __future__ import annotations

import html as H
import json
import logging
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence

log = logging.getLogger("finlit.world_lines")

JOB = "world-lines"
LINE_KEY = "world:{story}"
DAYS = 7                 # stories last seen within a week
MIN_SCORE = 0.6          # the desk's card threshold (migration 203)
PER_DOC_DAY = 3          # at most three world lines a document a day: the strongest
IST = timezone(timedelta(hours=5, minutes=30))
LEVEL_DOC = {"industry": "industry", "basic_industry": "sub"}     # sector-level rules reach many industries: left to the sector pages
STRENGTH = {"strong": 3, "moderate": 2, "weak": 1}

CANDIDATES = """
SELECT s.id AS story, s.title, s.last_seen, i.url, coalesce(i.outlet, ws.name, '') AS outlet, d.doc_id, r.tends, c.name AS channel,
       r.strength, sd.score, r.driver
FROM news_stories s
JOIN story_events e ON e.story_id = s.id AND e.gated
JOIN news_items i ON i.id = coalesce(s.anchor_item, s.lead_item)
LEFT JOIN world_sources ws ON ws.id = i.source_id
JOIN story_drivers sd ON sd.story_id = s.id AND sd.score >= $2
JOIN driver_sector_rules r ON r.driver = sd.driver AND r.status = 'active' AND r.level IN ('industry', 'basic_industry')
JOIN world_channels c ON c.code = r.channel AND c.status = 'active'
JOIN doc d ON d.code = r.nse_code AND d.level = CASE r.level WHEN 'basic_industry' THEN 'sub' ELSE r.level END AND d.status = 'live' AND d.family = 'A'
WHERE s.status IN ('open', 'closed') AND s.last_seen >= now() - make_interval(days => $1)
  AND i.display_class = 'headline' AND NOT i.tip_flag
  AND (NOT e.top_tier OR EXISTS (SELECT 1 FROM impact_cards k WHERE k.story_id = s.id AND k.status IN ('published', 'approved')))
"""


def ist_day(t: datetime) -> date:
    return t.astimezone(IST).date()


def pick(rows: Iterable[Dict[str, Any]], per_doc_day: int = PER_DOC_DAY) -> Dict[tuple, Dict[str, Any]]:
    """One line per (document, story): its strongest rule; then at most `per_doc_day` stories a document a day, strongest first. Pure: tested."""
    best: Dict[tuple, Dict[str, Any]] = {}
    for r in rows:
        k = (r["doc_id"], r["story"])
        w = r["score"] * STRENGTH.get(r["strength"], 1)
        if k not in best or w > best[k]["_w"]:
            best[k] = {**r, "_w": w}
    by_day: Dict[tuple, List[Dict[str, Any]]] = {}
    for r in best.values():
        by_day.setdefault((r["doc_id"], ist_day(r["last_seen"])), []).append(r)
    keep = {}
    for group in by_day.values():
        for r in sorted(group, key=lambda x: (-x["_w"], x["story"]))[:per_doc_day]:
            keep[(r["doc_id"], r["story"])] = r
    return keep


def line_html(r: Dict[str, Any]) -> str:
    """The line, from the story's headline and the desk's rule. Pure: tested."""
    day = ist_day(r["last_seen"]).strftime("%-d %b %Y")
    src = f'<a href="{H.escape(r["url"], quote=True)}" rel="nofollow noopener">{H.escape(r["outlet"] or "source")}</a>'
    tends = (r["tends"] or "").strip().rstrip(".")
    return (f"World: {H.escape(r['title'].strip().rstrip('.'))} ({src}, {day}). Through {H.escape(r['channel'])}: {H.escape(tends[:1].lower() + tends[1:])}."
            if tends else f"World: {H.escape(r['title'].strip().rstrip('.'))} ({src}, {day}).")


def calls(title: str) -> bool:
    """A headline with a call word (buy, sell, target, multibagger ...) is held: the Learn checks read FinLit's own wording, a press headline
    needs the stricter rule of the company briefs. Pure: tested."""
    from .company_brief.core import ADVICE
    return bool(ADVICE.search(title or ""))


async def desk_open(conn) -> bool:
    return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = 'world_desk'"))


async def has_work(store) -> bool:
    async with store.pool.acquire() as conn:
        if not await desk_open(conn):     # closed: only the lines still shown need holding
            return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM doc_change WHERE kind = 'world' AND NOT held)"))
        last = await conn.fetchval("SELECT max(published_at) FROM doc_change WHERE kind = 'world'")
        newest = await conn.fetchval("SELECT max(classified_at) FROM story_events WHERE gated")
        return newest is not None and (last is None or newest > last)


async def run(store, days: int = DAYS) -> Dict[str, Any]:
    from .filingday import line_issues
    rep: Dict[str, Any] = {"status": "ok", "candidates": 0, "lines": 0, "written": 0, "held": 0, "docs": 0}
    async with store.pool.acquire() as conn:
        if not await desk_open(conn):
            docs = [r["doc_id"] for r in await conn.fetch("UPDATE doc_change SET held = true WHERE kind = 'world' AND NOT held RETURNING doc_id")]
            res = f"UPDATE {len(docs)}"
            if docs:                # task #829: the held lines leave FinLit AI's search too
                from .learn import change_pieces
                await change_pieces.safe_sync(conn, docs, log)
            rep.update(status="desk_closed", held=int(res.split()[-1]),
                       detail="The world_desk switch is off: no world line is written, and the lines written before are held (not shown) until it is on again.")
            return rep
        rows = [dict(r) for r in await conn.fetch(CANDIDATES, days, MIN_SCORE)]
        rep["candidates"] = len(rows)
        keep = pick(rows)
        touched: set = set()
        rep["lines"], rep["docs"] = len(keep), len({d for d, _ in keep})
        for (doc_id, story), r in keep.items():
            html = line_html(r)
            held = bool(line_issues(html)) or calls(r["title"])
            src = json.dumps({"story": story, "url": r["url"], "outlet": r["outlet"], "driver": r["driver"], "channel": r["channel"],
                              "by": "Global Desk (world/), the desk's driver rules"})
            res = await conn.execute(
                "INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at) "
                "VALUES ($1, $2, $3, 'world', 2, $4::jsonb, $5, $6, CASE WHEN $5 THEN NULL ELSE now() END) "
                "ON CONFLICT (doc_id, line_key) DO UPDATE SET happened_on = EXCLUDED.happened_on, text_html = EXCLUDED.text_html, "
                "source = EXCLUDED.source, held = EXCLUDED.held, published_at = coalesce(doc_change.published_at, EXCLUDED.published_at) "
                "WHERE doc_change.text_html IS DISTINCT FROM EXCLUDED.text_html OR doc_change.held IS DISTINCT FROM EXCLUDED.held",
                doc_id, ist_day(r["last_seen"]), html, src, held, LINE_KEY.format(story=story))
            rep["written"] += res.endswith("1")
            rep["held"] += held
            if res.endswith("1"):
                touched.add(doc_id)
        if touched:                 # task #829 (plan A7 part 2): the new lines into FinLit AI's search
            from .learn import change_pieces
            await change_pieces.safe_sync(conn, touched, log)
    return rep
