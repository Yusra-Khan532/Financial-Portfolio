"""The Global Desk's one-liners without an outside model (FinLit AI plan F3, world family, part 1; task #852; docs/finlit-ai/NO-API.md rows 16
and 17; the owner, 18 Dec 2026: FinLit must keep working with no outside AI).

Today a story's one-line summary (world/cluster.py summarise) and an official wire item's (world/wire.py summarise) are written by the AI router
from the headlines alone. With no provider ready, a story shows its facts line and a wire item shows none. This module writes the same line from
the same headlines with no model:

  * a story: its lead headline, chosen among the headlines the router would have read (official first, then the earliest; the same query and
    order as cluster.summarise): the first that reads as a statement (no question, no opinion or explainer label, at least LINE_MIN_WORDS
    words), cleaned (an outlet or section label at either end, "LIVE:", "Breaking:" and the like taken off; spaces tidied; one full stop);
  * a wire item: its headline, with its publisher in front when the headline does not name it ("Reserve Bank of India: ...").

Every local line goes through the very check the model's line passes (ai/validators.check with the caller's own schema and facts: the JSON
schema and its lengths, every number from the headlines at the precision written, the desk wording check). A line that fails is not kept: the
row records why. A headline is a third party's words; the desk shows it as such, and here it is the outlet's own statement, never FinLit's view.

Shadow only (this part): the lines are kept beside the model's line of the same story version or wire item in world_local_lines (migration 287)
with how they compare (the share of the model line's words the local line also has, and the other way round), so the switch to local mode is
decided on measured numbers (plan F2's mode table), never on a guess. Nothing on the Global Desk changes. GET /api/admin/world-local reads the
measure and recent pairs side by side.

Run by the world-cluster and world-wire jobs after their router step, inside the time they already have; plain Python over rows those jobs just
read, so no model, no outside call and no new job. A fault here is never a reason for either job to fail.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from .. import jsonx
from ..ai import validators
from ..auth.routes import NO_STORE, Ctx, admin_ctx
from . import cluster, wire

FEATURES = ("story", "wire")
LINE_MIN_WORDS = 5                  # a headline of fewer words is a label, not a statement
PER_RUN = 300                       # rows made or refreshed a run, per feature (plain Python: milliseconds each)
STORY_HOURS = 24                    # the stories cluster.summarise would ask about: open, seen in the last day, 2 outlets or an official item
READ_DAYS = 7                       # the admin measure: the last 7 days

# A label in front of a headline: a section name or a kind of piece, then a colon or a bar ("LIVE:", "Currency Check |", "Weekly Recap:").
_LEAD_LABEL = re.compile(
    r"^\s*(?:live(?:\s+updates?)?|breaking(?:\s+news)?|exclusive|update[ds]?|just\s+in|watch|video|photos?|podcast|listen|"
    r"currency\s+check|market\s+(?:live|wrap|check)|stock\s+market\s+(?:live|today)|weekly\s+recap|morning\s+brief|"
    r"pre[- ]?market(?:\s+\d{1,2}\s+\w+\s+\d{4})?|newsletter|factbox|fact\s?box|timeline|in\s+charts?|chart)\s*[:|\-\u2013\u2014]\s*",
    re.I)
# A piece that is an opinion, an explainer or a question, not a report of what happened: never the line.
_NOT_A_REPORT = re.compile(r"^\s*(?:opinion|op-ed|view|views|analysis|explained|explainer|editorial|column|comment|q&a|interview|"
                           r"how|why|what|when|where|who|which|should|can|could|will|is|are|do|does)\b", re.I)
_TRAIL_LABEL = re.compile(r"\s*[|\u2013\u2014]\s*[^|\u2013\u2014]{1,40}$")      # " | Mint", " — Reuters" at the end
_TRAIL_BAR = re.compile(r"\s+\|\s+(?P<tail>[^|]{1,60})$")                         # " | Business Standard - newspaper": an outlet's label
_SLUG = re.compile(r"^[A-Z][A-Z0-9/&. ]{2,40}-(?=[A-Z])")                         # a wire desk's slug: "INDIA RUPEE-Rupee to ..."
# A piece that explains or lists rather than reports, after a colon ("Costlier EMIs: Decoding the hike", "...: Key factors to watch").
_EXPLAINER = re.compile(r"(?:^|[:|]\s*)(?:decoding|explained|explainer|all you need to know|what (?:it|this) means|here'?s|key (?:factors|things|"
                        r"takeaways|points)|things to (?:know|watch)|\d+ (?:things|stocks|reasons|ways))\b", re.I)
_SPACES = re.compile(r"\s+")
_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|\u2026)\s*$")


def _outlet_tail(title: str, outlet: str) -> str:
    """The outlet's own name at the end ("... - Reuters"), when an aggregator left it on."""
    o = (outlet or "").strip()
    if o:
        for sep in (" - ", " | ", " \u2013 ", " \u2014 "):
            if title.lower().endswith((sep + o).lower()):
                return title[: -len(sep + o)]
    return title


def clean(title: str, outlet: str = "") -> str:
    """A headline as a line: labels off both ends, spaces tidied, no trailing ellipsis, one full stop. Pure: tested."""
    t = _SPACES.sub(" ", (title or "").replace("\u00a0", " ")).strip()
    t = _outlet_tail(t, outlet)
    for _ in range(2):                       # "LIVE | Currency Check: ..." has two labels
        t2 = _LEAD_LABEL.sub("", t, count=1)
        if t2 == t:
            break
        t = t2
    t = _SLUG.sub("", t, count=1)
    if outlet and _TRAIL_LABEL.search(t) and outlet.lower() in _TRAIL_LABEL.search(t).group(0).lower():
        t = _TRAIL_LABEL.sub("", t)
    m = _TRAIL_BAR.search(t)            # a bar is a label's mark in a headline: the words after the last one go when they are few
    if m and len(m.group("tail").split()) <= 6 and len(t[: m.start()].split()) >= LINE_MIN_WORDS:
        t = t[: m.start()]
    t = _ELLIPSIS.sub("", t).strip(" -|:;,\u2013\u2014")
    if not t:
        return ""
    if t[0].islower():
        t = t[0].upper() + t[1:]
    return t if t[-1] in ".!" else t + "."


def is_report(title: str) -> bool:
    """A headline that reports what happened: not a question, an opinion, an explainer or a label. Pure: tested."""
    t = _LEAD_LABEL.sub("", _SPACES.sub(" ", title or "").strip(), count=1)
    if not t or "?" in t or _NOT_A_REPORT.match(t) or _EXPLAINER.search(t):
        return False
    return len(t.split()) >= LINE_MIN_WORDS


def _checked(line: str, schema: Mapping[str, Any], facts: Mapping[str, Any]) -> List[str]:
    """The model line's own check (ai/validators.check): schema and lengths, numbers from the headlines, the desk wording check."""
    return validators.check(jsonx.dumps({"summary": line}).decode(), validators.Spec(schema=dict(schema), facts=dict(facts))).problems


def story_line(headlines: Sequence[Mapping[str, Any]]) -> Tuple[Optional[str], str]:
    """A story's line from its headlines (official first, then the earliest, as cluster.summarise reads them): (line, how) or (None, why)."""
    heads = [h for h in headlines if (h.get("title") or "").strip()]
    if not heads:
        return None, "no headline"
    facts = {"headlines": " | ".join(h["title"] for h in heads)}
    why = "no headline reads as a report (a question, an opinion or a label)"
    for i, h in enumerate(heads):
        if not is_report(h["title"]):
            continue
        line = clean(h["title"], h.get("outlet") or "")
        problems = _checked(line, cluster.SUMMARY_SCHEMA, facts)
        if not problems:
            return line, f"headline {i + 1} of {len(heads)}" + (f" ({h.get('outlet')})" if h.get("outlet") else "")
        why = f"headline {i + 1} failed the check: {problems[0]}"
    return None, why


def wire_line(title: str, publisher: str = "") -> Tuple[Optional[str], str]:
    """A wire item's line: its headline, its publisher in front when the headline does not name it. (line, how) or (None, why)."""
    t = clean(title)
    if not t:
        return None, "no headline"
    pub = (publisher or "").strip()
    initials = "".join(w[0] for w in pub.split() if w[:1].isupper())        # "Reserve Bank of India" is named by "RBI"
    named = bool(pub) and (cluster.tokens(pub) <= cluster.tokens(t) or (len(initials) >= 2 and initials in re.findall(r"[A-Z]{2,}", t)))
    line = t if named or not pub else f"{pub}: {t}"
    problems = _checked(line, wire.SUMMARY_SCHEMA, {"headline": title})
    if problems and line != t:                 # too long with the publisher in front: the headline alone
        line, problems = t, _checked(t, wire.SUMMARY_SCHEMA, {"headline": title})
    if problems:
        return None, f"failed the check: {problems[0]}"
    return line, "headline" + ("" if named or not pub or line == t else " with its publisher")


def compare(local: Optional[str], model: Optional[str]) -> Dict[str, Any]:
    """How a local line stands against the model's line: the share of the model line's words it also has (recall), the share of its own words
    the model line also has (precision), and both lengths in words. None where there is nothing to compare. Pure: tested."""
    lw, mw = len((local or "").split()), len((model or "").split())
    if not local or not model:
        return {"recall": None, "precision": None, "localWords": lw or None, "modelWords": mw or None}
    lt, mt = cluster.tokens(local), cluster.tokens(model)
    both = len(lt & mt)
    return {"recall": round(both / len(mt), 3) if mt else None, "precision": round(both / len(lt), 3) if lt else None,
            "localWords": lw, "modelWords": mw}


# ------------------------------------------------------------------------------------------------ the shadow rows (world_local_lines)
_UPSERT = """
INSERT INTO world_local_lines (feature, item_id, version, local_line, local_how, model_line, model_by, recall, precision_, local_words,
                               model_words, made_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
ON CONFLICT (feature, item_id) DO UPDATE SET version = EXCLUDED.version, local_line = EXCLUDED.local_line, local_how = EXCLUDED.local_how,
    model_line = EXCLUDED.model_line, model_by = EXCLUDED.model_by, recall = EXCLUDED.recall, precision_ = EXCLUDED.precision_,
    local_words = EXCLUDED.local_words, model_words = EXCLUDED.model_words, made_at = EXCLUDED.made_at
"""


async def _write(conn, feature: str, item_id: int, version: int, line: Optional[str], how: str, model: Optional[str], model_by: Optional[str],
                 now: datetime) -> None:
    c = compare(line, model)
    await conn.execute(_UPSERT, feature, item_id, version, line, how, model, model_by, c["recall"], c["precision"], c["localWords"],
                       c["modelWords"], now)


async def stories(store, now: datetime, limit: int = PER_RUN) -> Dict[str, int]:
    """The local line of each story cluster.summarise would ask about, made once per story version and refreshed when the model's line for
    that version arrives later."""
    made = kept = 0
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT s.id, s.version, CASE WHEN s.summary_version = s.version THEN s.summary END AS model, "
            "CASE WHEN s.summary_version = s.version THEN s.summary_by END AS model_by "
            "FROM news_stories s LEFT JOIN world_local_lines l ON l.feature = 'story' AND l.item_id = s.id "
            "WHERE s.status = 'open' AND s.last_seen >= $1 AND (s.outlets >= 2 OR s.official) AND (l.item_id IS NULL OR l.version < s.version "
            "OR (l.model_line IS NULL AND s.summary_version = s.version AND s.summary IS NOT NULL)) "
            "ORDER BY s.importance DESC, s.last_seen DESC LIMIT $2", now - timedelta(hours=STORY_HOURS), limit)
        for r in rows:
            heads = [dict(x) for x in await conn.fetch(
                "SELECT title, COALESCE(outlet, src.name) AS outlet FROM news_items i JOIN world_sources src ON src.id = i.source_id "
                "WHERE i.story_id = $1 AND NOT i.tip_flag AND i.kind <> 'filing' ORDER BY (i.kind = 'official') DESC, i.published_at LIMIT 8",
                r["id"])]
            line, how = story_line(heads)
            await _write(conn, "story", r["id"], r["version"], line, how, r["model"], r["model_by"], now)
            made += 1
            kept += line is not None
    return {"made": made, "lines": kept}


async def wire_items(store, now: datetime, limit: int = PER_RUN) -> Dict[str, int]:
    """The local line of each wire item wire.summarise would ask about, made once and refreshed when the model's line arrives later."""
    made = kept = 0
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT i.id, i.title, s.name AS source, i.summary AS model, i.summary_by AS model_by "
            "FROM news_items i JOIN world_sources s ON s.id = i.source_id "
            "LEFT JOIN world_local_lines l ON l.feature = 'wire' AND l.item_id = i.id "
            "WHERE i.published_at >= $1 AND i.linked_at IS NOT NULL AND NOT i.tip_flag AND i.display_class = 'headline' AND i.kind <> 'media' "
            "AND (l.item_id IS NULL OR (l.model_line IS NULL AND i.summary IS NOT NULL)) ORDER BY i.published_at DESC LIMIT $2",
            now - wire.SUMMARY_MAX_AGE, limit)
        for r in rows:
            line, how = wire_line(r["title"], r["source"])
            await _write(conn, "wire", r["id"], 1, line, how, r["model"], r["model_by"], now)
            made += 1
            kept += line is not None
    return {"made": made, "lines": kept}


async def run(store, feature: str, now: Optional[datetime] = None) -> Dict[str, Any]:
    """One job's share: "story" from world-cluster, "wire" from world-wire. Never raises: a fault is returned as the counts' error."""
    now = now or datetime.now(timezone.utc)
    try:
        return await (stories(store, now) if feature == "story" else wire_items(store, now))
    except Exception as e:      # the local lines are never a reason for the job to fail
        return {"made": 0, "lines": 0, "error": type(e).__name__}


# ------------------------------------------------------------------------------------------------ the measure (admin)
def _mean(xs: Sequence[Optional[float]]) -> Optional[float]:
    v = [x for x in xs if x is not None]
    return round(sum(v) / len(v), 3) if v else None


async def measure(store, now: Optional[datetime] = None, days: int = READ_DAYS, examples: int = 8) -> Dict[str, Any]:
    """Per feature over the last `days`: rows made, local lines kept, model lines, both, the mean recall and precision where both exist, the
    reasons no local line was kept, and the newest pairs side by side."""
    now = now or datetime.now(timezone.utc)
    out: Dict[str, Any] = {"days": days, "asOf": now.isoformat(), "features": {}}
    async with store.pool.acquire() as conn:
        for f in FEATURES:
            rows = [dict(r) for r in await conn.fetch(
                "SELECT item_id, local_line, local_how, model_line, model_by, recall, precision_, made_at FROM world_local_lines "
                "WHERE feature = $1 AND made_at >= $2 ORDER BY made_at DESC", f, now - timedelta(days=days))]
            both = [r for r in rows if r["local_line"] and r["model_line"]]
            why: Dict[str, int] = {}
            for r in rows:
                if not r["local_line"]:
                    k = (r["local_how"] or "").split(":")[0]
                    why[k] = why.get(k, 0) + 1
            out["features"][f] = {
                "rows": len(rows), "local": sum(1 for r in rows if r["local_line"]), "model": sum(1 for r in rows if r["model_line"]),
                "both": len(both), "recall": _mean([r["recall"] for r in both]), "precision": _mean([r["precision_"] for r in both]),
                "noLocalWhy": why,
                "pairs": [{"id": r["item_id"], "local": r["local_line"], "model": r["model_line"], "modelBy": r["model_by"], "recall": r["recall"],
                           "at": r["made_at"].isoformat()} for r in both[:examples]]}
    return out


admin = APIRouter(prefix="/api/admin/world-local", tags=["admin"])


@admin.get("")
async def world_local(request: Request, ctx: Ctx = Depends(admin_ctx)):
    """The F3 world measure: the local one-liners against the model's, the last 7 days (shadow rows; nothing on the desk changes)."""
    body = await measure(request.app.state.store)
    return Response(jsonx.dumps(body), media_type="application/json", headers=NO_STORE)


__all__ = ["clean", "is_report", "story_line", "wire_line", "compare", "stories", "wire_items", "run", "measure", "admin"]
