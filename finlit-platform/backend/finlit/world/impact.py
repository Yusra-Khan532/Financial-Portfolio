"""Story impact cards v1, rule-based (Global Desk Part 10, docs/WORLD.md, task #592; D73 to D76): which world drivers a story is about, by rules
alone, and how each reaches India through Part 9's channel rule base.

The tagger (D73). For every report of a story (the official wire's and the press's items Part 4 grouped; tips and company filings are never read),
each driver's rule in world/tag_data.py is applied to four kinds of evidence:
  keyword      the headline's words: a sure phrase, or a cue phrase with its context (an English headline only; a translated one is read by the
               other three)
  entity       the names Part 2's matcher linked in the report that carry the driver (world_drivers.entities and entities.drivers), by weight: a
               commodity, a market factor or a strait matches alone, a central bank or a company only supports a match
  gdelt-theme  GDELT's article themes, for an article that came through GDELT (Part 5's rule: the driver's themes mentioned at least THEME_MIN
               times, in the places the driver needs; the themes are kept on the item by world/media.py store_gkg)
  provider     the publisher's own topic (USTR on trade, OFAC on sanctions)
An "avoid" phrase or name cancels the cue and name evidence of that driver in that headline (D73: "crude palm oil" is not crude oil). A story's
score for a driver is its strongest evidence, plus EXTRA_METHOD for each further method at or above 0.5 and EXTRA_ITEM for each further report that
matched; at or above SHOW_MIN the card shows it. Every match keeps what made it: the phrases, the names, the themes and the publisher.

The job `world-tag` (refresh-world-tag --max-minutes 2, every 10 minutes, light; D74): the stories of the last WINDOW_D days whose version moved
since they were last read, or that were read by an older version of the rules, newest first, at most PER_RUN a run, BATCH at a time, each batch in
one transaction (story_drivers rewritten for the story; news_stories.tagged_version / tagged_rules / tagged_at set). Nothing is asked of any
outside service.

Describes; never advises. The card's lines are the FinLit team's (tag_data.py, channel_data.py) and pass finlit.wording.problems.
"""
from __future__ import annotations

import hashlib
import logging
import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from .. import jsonx
from . import entity_data as ED
from . import tag_data as T
from .coverage import DRIVER_RULES, THEME_MIN
from .entities import norm, phrase_in

log = logging.getLogger("finlit.world.impact")

WINDOW_D = 7              # stories seen in the last week are read again when they change
PER_RUN = 600             # at most this many stories a run (about 600 media items a day form fewer stories than this)
BATCH = 50
ITEMS_PER_STORY = 40      # the reports read per story: the official anchor first, then the earliest
STORE_MIN = 0.3           # matches weaker than this are not stored
MAX_TERMS = 8
GEN_KEY = "world:impact:gen"
RUN_META = "world_tag_run"
METHODS = ("keyword", "entity", "provider", "gdelt-theme")
_FED = re.compile(r"\bFed\b")          # a capitalised "Fed" as written (fixed token, no backtracking)
_CASE = {"Fed": _FED}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _norm_all(xs: Iterable[str]) -> Tuple[str, ...]:
    out = []
    for x in xs:
        if x.startswith("@"):
            out.append(x)
            continue
        n = norm(x)
        if n:
            out.append(n)
    return tuple(dict.fromkeys(out))


def rules_version() -> str:
    """The version stamp of the rules: tag_data's VERSION and a hash of every rule, weight and theme it reads, so any edit retags the open stories."""
    body = jsonx.dumps([T.VERSION, T.RULES, T.PROVIDERS, T.ENTITY_KIND, [T.SURE, T.CUE_CTX, T.CUE_BARE, T.THEME, T.PROVIDER, T.SHOW_MIN,
                                                                           T.CTX_ENTITY, T.EXTRA_METHOD, T.EXTRA_ITEM],
                         {k: [list(v["themes"]), list(v.get("where") or ())] for k, v in sorted(DRIVER_RULES.items())}, THEME_MIN])
    return f"{T.VERSION}:{hashlib.sha1(body, usedforsecurity=False).hexdigest()[:10]}"   # a change stamp, not security


# ------------------------------------------------------------------------------------------------ one report
@dataclass
class Report:
    """One report of a story as the tagger reads it."""
    title: str
    language: str = "en"
    source_id: str = ""
    india: bool = False                                     # an Indian outlet or publisher (news_items.country)
    entities: Tuple[str, ...] = ()                          # Part 2's links, the publisher's own entity left out
    themes: Mapping[str, int] = field(default_factory=dict)  # GDELT theme -> mentions (GDELT items only)
    where: Tuple[str, ...] = ()                             # GDELT's FIPS country codes of the article's places


@dataclass
class Hit:
    """One driver in one report (or, summed, in a story)."""
    weights: Dict[str, float] = field(default_factory=dict)
    terms: List[str] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)
    themes: List[str] = field(default_factory=list)
    providers: List[str] = field(default_factory=list)
    sure: bool = False
    items: int = 0

    def best(self) -> float:
        return max(self.weights.values()) if self.weights else 0.0

    def method(self) -> str:
        if not self.weights:
            return "keyword"
        top = self.best()
        return next(m for m in METHODS if self.weights.get(m) == top)

    def score(self) -> float:
        if not self.weights:
            return 0.0
        top = self.best()
        main = self.method()
        others = sum(1 for m, w in self.weights.items() if m != main and w >= 0.5)
        s = top + T.EXTRA_METHOD * others + T.EXTRA_ITEM * min(max(self.items - 1, 0), T.MAX_EXTRA_ITEMS)
        return round(min(0.99, s), 3)


@dataclass
class _Rule:
    driver: str
    sure: Tuple[str, ...]
    cue: Tuple[str, ...]
    ctx: Tuple[str, ...]
    avoid: Tuple[str, ...]
    avoid_entities: frozenset
    defer: Tuple[str, ...]
    entity: Dict[str, float]
    case: Tuple[str, ...]
    avoid_all: bool
    themes: frozenset
    where: frozenset


class Tagger:
    """The rules, compiled once. `ent_drivers`: entity id -> the drivers it carries; `kinds`: entity id -> kind."""

    def __init__(self, ent_drivers: Mapping[str, Iterable[str]], kinds: Mapping[str, str], active: Optional[Iterable[str]] = None):
        act = set(active) if active is not None else {d["code"] for d in ED.DRIVERS}
        self.rules: List[_Rule] = []
        for r in T.RULES:
            if r["driver"] not in act:
                continue
            cov = DRIVER_RULES.get(r["driver"]) or {}
            self.rules.append(_Rule(driver=r["driver"], sure=_norm_all(r["sure"]), cue=_norm_all(r["cue"]), ctx=_norm_all(r["ctx"]),
                                    avoid=_norm_all(r["avoid"]), avoid_entities=frozenset(r["avoid_entities"]), defer=tuple(r["defer"]),
                                    entity=dict(r["entity"]), case=tuple(r["case"]), avoid_all=r["avoid_all"], themes=frozenset(cov.get("themes") or ()),
                                    where=frozenset(cov.get("where") or ())))
        self.by_driver = {r.driver: r for r in self.rules}
        self.ent_drivers: Dict[str, Set[str]] = {}
        for e, ds in ent_drivers.items():
            self.ent_drivers.setdefault(e, set()).update(ds)
        for r in self.rules:                     # a name the rule weighs carries its driver even if the dictionary has not tagged it yet
            for e, w in r.entity.items():
                if w > 0:
                    self.ent_drivers.setdefault(e, set()).add(r.driver)
        self.kinds = dict(kinds)
        self.providers = {sid: [(d, _norm_all(words)) for d, words in pairs] for sid, pairs in T.PROVIDERS.items()}

    def weight(self, rule: _Rule, eid: str) -> float:
        if eid in rule.entity:
            return rule.entity[eid]
        return T.ENTITY_KIND.get(self.kinds.get(eid, ""), 0.0)

    def report(self, rep: Report) -> Dict[str, Hit]:
        """The drivers one report names, with their evidence."""
        english = (rep.language or "en").split("-")[0] == "en"
        padded = " " + norm(rep.title) + " " if english else ""
        prov = {d: words for d, words in self.providers.get(rep.source_id, ())}
        ents = [e for e in dict.fromkeys(rep.entities) if e]
        out: Dict[str, Hit] = {}
        for r in self.rules:
            h = Hit()
            provider_here = r.driver in prov
            blocked = any(e in r.avoid_entities for e in ents) or (bool(padded) and any(phrase_in(a, padded) for a in r.avoid))
            if padded and not (blocked and r.avoid_all):
                sure = [p for p in r.sure if phrase_in(p, padded)]
                sure += [w for w in r.case if _CASE.get(w) and _CASE[w].search(rep.title or "")]
                if sure:
                    h.weights["keyword"] = T.SURE
                    h.sure = True
                    h.terms += sure
            mine = [e for e in ents if r.driver in self.ent_drivers.get(e, ()) and self.weight(r, e) > 0]
            if not blocked:
                if padded:
                    cues = [c for c in r.cue if phrase_in(c, padded) and not any(phrase_in(c, f" {t} ") for t in h.terms)]
                    if cues:
                        # the context: a context phrase other than the cue itself ("military" never vouches for "military"), an Indian
                        # outlet, the driver's own publisher, or one of the driver's names that weighs at least CTX_ENTITY
                        ctx = any((c == "@in" and rep.india) or (c == "@provider" and provider_here)
                                  or (not c.startswith("@") and phrase_in(c, padded) and not any(phrase_in(c, f" {q} ") for q in cues))
                                  for c in r.ctx) or any(self.weight(r, e) >= T.CTX_ENTITY for e in mine)
                        h.weights["keyword"] = max(h.weights.get("keyword", 0.0), T.CUE_CTX if ctx else T.CUE_BARE)
                        h.terms += cues
                for e in mine:
                    h.weights["entity"] = max(h.weights.get("entity", 0.0), self.weight(r, e))
                    h.entities.append(e)
            if r.themes and rep.themes:
                hits = sorted(t for t in r.themes if rep.themes.get(t))
                placed = not r.where or bool(set(rep.where) & r.where)
                if placed and sum(int(rep.themes.get(t) or 0) for t in hits) >= THEME_MIN:
                    h.weights["gdelt-theme"] = T.THEME
                    h.themes += hits
            if provider_here:
                words = prov[r.driver]
                if not words or (padded and any(phrase_in(w, padded) for w in words)):
                    h.weights["provider"] = T.PROVIDER
                    h.providers.append(rep.source_id)
            if h.weights:
                out[r.driver] = h
        for d, h in list(out.items()):           # a driver that defers keeps only its sure phrases beside a sure match of the other
            r = self.by_driver[d]
            if r.defer and any(out.get(x) and out[x].sure for x in r.defer):
                if h.sure:
                    h.weights = {"keyword": T.SURE}
                    h.terms = [t for t in h.terms if t in r.sure or t in r.case]
                    h.entities = []
                else:
                    del out[d]
        for h in out.values():
            h.items = 1
        return out

    def story(self, reports: Sequence[Report]) -> Dict[str, Hit]:
        """The drivers a story names: each method's strongest evidence across its reports, the phrases, names, themes and publishers that made it,
        and how many reports matched (at 0.5 or more)."""
        out: Dict[str, Hit] = {}
        for rep in reports:
            for d, h in self.report(rep).items():
                s = out.setdefault(d, Hit())
                for m, w in h.weights.items():
                    s.weights[m] = max(s.weights.get(m, 0.0), w)
                s.terms += [t for t in h.terms if t not in s.terms]
                s.entities += [e for e in h.entities if e not in s.entities]
                s.themes += [t for t in h.themes if t not in s.themes]
                s.providers += [p for p in h.providers if p not in s.providers]
                s.sure = s.sure or h.sure
                if h.best() >= 0.5:
                    s.items += 1
        return out

    def tags(self, reports: Sequence[Report], show_min: float = T.SHOW_MIN) -> List[Tuple[str, float, Hit]]:
        """(driver, score, evidence) at or above show_min, strongest first."""
        got = [(d, h.score(), h) for d, h in self.story(reports).items()]
        return sorted([g for g in got if g[1] >= show_min], key=lambda g: (-g[1], g[0]))


def tagger_from(entities: Mapping[str, Mapping[str, Any]], drivers: Iterable[Mapping[str, Any]] = ED.DRIVERS) -> Tagger:
    """A tagger from an entity dictionary held in memory (entities.build's), for tests and the measured gold set."""
    ent_drivers: Dict[str, Set[str]] = {}
    act = []
    for d in drivers:
        act.append(d["code"])
        for e in d.get("entities") or ():
            ent_drivers.setdefault(e, set()).add(d["code"])
    for eid, e in entities.items():
        for c in e.get("drivers") or ():
            ent_drivers.setdefault(eid, set()).add(c)
    return Tagger(ent_drivers, {eid: str(e.get("kind") or "") for eid, e in entities.items()}, act)


async def load_tagger(conn) -> Tagger:
    drivers = [dict(r) for r in await conn.fetch("SELECT code, entities FROM world_drivers WHERE status = 'active'")]
    if not drivers:                              # the start-up sync has not written the taxonomy yet: the curated file
        drivers = [{"code": d["code"], "entities": list(d["entities"])} for d in ED.DRIVERS]
    tagged = await conn.fetch("SELECT id, kind, drivers FROM entities WHERE status = 'active' AND cardinality(drivers) > 0")
    ent_drivers: Dict[str, Set[str]] = {}
    for d in drivers:
        for e in d.get("entities") or ():
            ent_drivers.setdefault(e, set()).add(d["code"])
    for r in tagged:
        ent_drivers.setdefault(r["id"], set()).update(r["drivers"] or ())
    ids = sorted(set(ent_drivers) | {e for r in T.RULES for e in r["entity"]})
    kinds = {r["id"]: r["kind"] for r in await conn.fetch("SELECT id, kind FROM entities WHERE id = ANY($1::text[])", ids)}
    return Tagger(ent_drivers, kinds, [d["code"] for d in drivers])


# ------------------------------------------------------------------------------------------------ the job
_PENDING = """
SELECT id, version FROM news_stories
WHERE status IN ('open', 'closed') AND last_seen >= $1 AND (tagged_version IS DISTINCT FROM version OR tagged_rules IS DISTINCT FROM $2)
ORDER BY last_seen DESC, id DESC
LIMIT $3
"""

_ITEMS = """
SELECT * FROM (
  SELECT i.id, i.story_id, i.title, i.language, i.source_id, i.country, i.extra,
         COALESCE(array_agg(e.entity_id) FILTER (WHERE e.entity_id IS NOT NULL AND e.method <> 'publisher'), '{}') AS ents,
         row_number() OVER (PARTITION BY i.story_id ORDER BY (i.kind = 'official') DESC, i.published_at, i.id) AS n
  FROM news_items i LEFT JOIN news_item_entities e ON e.item_id = i.id
  WHERE i.story_id = ANY($1::bigint[]) AND NOT i.tip_flag AND i.kind <> 'filing'
  GROUP BY i.id
) x WHERE n <= $2
"""


def _extra(v: Any) -> Dict[str, Any]:
    if isinstance(v, (str, bytes)):
        try:
            v = jsonx.loads(v)
        except jsonx.JSONDecodeError:
            return {}
    return v if isinstance(v, dict) else {}


def report_of(r: Mapping[str, Any]) -> Report:
    ex = _extra(r.get("extra"))
    themes = ex.get("themes") if isinstance(ex.get("themes"), dict) else {}
    return Report(title=str(r.get("title") or ""), language=str(r.get("language") or "en"), source_id=str(r.get("source_id") or ""),
                  india=(r.get("country") or "") == "IN", entities=tuple(r.get("ents") or ()),
                  themes={str(k): int(v) for k, v in themes.items() if isinstance(v, (int, float))},
                  where=tuple(str(x) for x in (ex.get("where") or ()) if isinstance(x, str)))


async def tag_batch(conn, tagger: Tagger, stories: Sequence[Tuple[int, int]], rv: str, now: datetime) -> Tuple[int, int]:
    """Reads and rewrites the tags of a batch of (story id, version), in one transaction. Returns (stories with a shown tag, rows written)."""
    ids = [s for s, _ in stories]
    reps: Dict[int, List[Report]] = {s: [] for s in ids}
    for r in await conn.fetch(_ITEMS, ids, ITEMS_PER_STORY):
        reps[r["story_id"]].append(report_of(dict(r)))
    rows = []
    shown = 0
    for sid, ver in stories:
        hits = [(d, h.score(), h) for d, h in tagger.story(reps[sid]).items()]
        hits = [x for x in hits if x[1] >= STORE_MIN]
        if any(x[1] >= T.SHOW_MIN for x in hits):
            shown += 1
        for d, score, h in hits:
            rows.append((sid, d, h.method(), sorted(h.weights), h.terms[:MAX_TERMS], h.entities[:MAX_TERMS], h.themes[:MAX_TERMS], h.providers[:4],
                         score, h.items, rv, ver, now))
    async with conn.transaction():
        await conn.execute("DELETE FROM story_drivers WHERE story_id = ANY($1::bigint[])", ids)
        if rows:
            await conn.executemany(
                "INSERT INTO story_drivers (story_id, driver, method, methods, terms, entities, themes, providers, score, items, rule_version, "
                "story_version, tagged_at) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)", rows)
        await conn.executemany("UPDATE news_stories SET tagged_version = $2, tagged_rules = $3, tagged_at = $4 WHERE id = $1",
                               [(s, v, rv, now) for s, v in stories])
    return shown, len(rows)


async def run(store, max_minutes: float = 2.0, now: Optional[datetime] = None, limit: int = PER_RUN) -> Dict[str, Any]:
    """The world-tag job: the stories that changed since they were last read, newest first. Stops starting batches after max_minutes."""
    now = now or _now()
    t0 = time.monotonic()
    rv = rules_version()
    deadline = t0 + max_minutes * 60
    done = shown = written = 0
    stopped = False
    async with store.pool.acquire() as conn:
        tagger = await load_tagger(conn)
        pending = [(int(r["id"]), int(r["version"])) for r in await conn.fetch(_PENDING, now - timedelta(days=WINDOW_D), rv, limit)]
        for i in range(0, len(pending), BATCH):
            if time.monotonic() > deadline:
                stopped = True
                break
            s, w = await tag_batch(conn, tagger, pending[i:i + BATCH], rv, now)
            done += len(pending[i:i + BATCH])
            shown += s
            written += w
        left = await conn.fetchval("SELECT count(*) FROM news_stories WHERE status IN ('open', 'closed') AND last_seen >= $1 AND "
                                   "(tagged_version IS DISTINCT FROM version OR tagged_rules IS DISTINCT FROM $2)", now - timedelta(days=WINDOW_D), rv)
        await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, "
                           "updated_at = now()", RUN_META, now.isoformat())
    if done:
        try:
            await store.redis.incr(GEN_KEY)
        except Exception:   # nosec B110 - the card's copy expires within a minute anyway
            pass
    return {"status": "ok", "stories": done, "withTags": shown, "rows": written, "left": int(left or 0), "stopped": stopped,
            "ruleVersion": rv, "ms": int((time.monotonic() - t0) * 1000)}
