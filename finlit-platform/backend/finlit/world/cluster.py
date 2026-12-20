"""The Global Desk's story clustering (docs/WORLD.md, Part 4, task #587; D55): one story per event, from the official wire's items and the media
lane's, in news_stories. FinLit's own method, run on the server (no outside service):

  Blocking. Each item's headline words (lower case, common words left out, "JV" read as "joint venture", plural and -ing/-ed endings trimmed)
  get a 32-value MinHash; banded 8 x 4 (LSH), two headlines sharing most words land in one bucket. An item is compared only with the members of
  stories that share a bucket or a named entity with it (a company, central bank, public body, commodity, index, currency or person: countries
  and broad factors name too much to block on).
  1. Near-duplicate: the title SimHash (Part 3) within NEAR_BITS bits of a member's, or word Jaccard >= NEAR_JACCARD.
  2. Entity agreement: with two or more of those entities shared with the story, word Jaccard >= ENT2_JACCARD or headline cosine >= ENT2_COS;
     with one, Jaccard >= ENT1_JACCARD or cosine >= ENT1_COS. A headline in another language (GDELT's translingual file) joins on two shared
     entities alone, since its words cannot be compared with English ones. A commodity, index or currency counts half (gold, the Sensex and
     the rupee are named in every market report).
  3. Embedding: no shared entity, but headline cosine >= EMB_COS and Jaccard >= EMB_JACCARD (world/embed.py: bge-small, int8, on the server).
     When the model is not in the image, step 3 and the cosine halves of step 2 are skipped and the result says so.
  Guards: two items naming companies, with no company in common, never join (TCS's results and Infosys's results are two stories, however
  alike the words); two headlines naming different calendar days ("Gold rate on December 4", "... December 6") are a daily column, never
  one story; an item joins a story only within JOIN_GAP_H of its last item and WINDOW_H of its first. A tip naming a company the story is
  about joins it to be counted.
  Anchor: an official item (a central bank, regulator, ministry or exchange) that joins a story becomes its anchor and its lead; otherwise the
  earliest item leads. Tip and brokerage-call headlines (D54) and company filings join a story only (counted in hidden_tips, never shown);
  they never start one.

A story's figures are recomputed whenever an item joins: items shown (coverage), distinct outlets, first and last seen, the official anchor,
the lead and its title, entities and languages, its region, and a simple importance (more outlets, an official anchor). Its version moves on,
so its summary is asked again (at most once every RESUMMARY_H). Stories with no item for WINDOW_H are closed.

FinLit's own summary (D56): for open stories carried by at least two outlets or anchored by an official item, at most SUMMARY_PER_RUN a run,
through the AI router (Part 23, task "card", one cached answer per story version), from the headlines and outlet names only; stored only when
it passes the router's checks, with its label. Describes; never advises.
"""
from __future__ import annotations

from ..ai_modes import feature as _ai_feature   # task #794 (F2)

import math
import re
from array import array
import time
import zlib
from dataclasses import dataclass, field
from functools import lru_cache
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .. import jsonx
from . import embed, gate_model, wire
from .media import norm_title

WINDOW_H = 72
JOIN_GAP_H = 48
PER_RUN = 3000
NEAR_BITS = 3
NEAR_JACCARD = 0.6
ENT2_JACCARD, ENT2_COS = 0.2, 0.80
ENT1_JACCARD, ENT1_COS = 0.34, 0.82
EMB_COS, EMB_JACCARD = 0.88, 0.2
BANDS, ROWS = 8, 4
SEEDS = tuple(zlib.crc32(f"finlit-minhash-{i}".encode()) for i in range(BANDS * ROWS))
VECTOR_DAYS = 4
SUMMARY_PER_RUN = 6
RETRY_PAUSE_S = 5.0
SUMMARY_TRIES = 3
RESUMMARY_H = 2
GEN_KEY = "world:stories:gen"
STRONG_KINDS = frozenset(("company", "central_bank", "body", "commodity", "index", "currency", "person"))
BROAD_KINDS = frozenset(("commodity", "index", "currency"))     # named in every market report: half weight in step 2
JOIN_ONLY_KINDS = frozenset(("filing",))
HOW_RANK = {"near-duplicate": 3, "entities": 2, "embedding": 1}

STOP = frozenset("""a an the of to in on for and or but with by at from as is are was were be been being it its this that these those into over
under after before about than then up down out off new says said say will would could may might can has have had not no amid via vs per
s o t re ve ll d m year years day days week month today live update updates news report reports latest""".split())
_WORD = re.compile(r"[^\W_]+", re.U)


# ------------------------------------------------------------------------------------------------ words, MinHash
def _stem(w: str) -> str:
    if len(w) > 5 and w.endswith("ing"):
        return w[:-3]
    if len(w) > 4 and w.endswith("ed"):
        return w[:-2]
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def tokens(title: str) -> frozenset:
    """A headline's comparable words: lower case, common words left out, light stemming; "JV" counts as "joint venture"."""
    out: Set[str] = set()
    for w in _WORD.findall((title or "").lower()):
        if w == "jv" or w == "jvs":
            out.update(("joint", "venture"))
            continue
        if w in STOP or (len(w) == 1 and not w.isdigit()):
            continue
        out.add(_stem(w))
    return frozenset(out)


_MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
_DAY = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+" + _MONTH + r"\b|\b" + _MONTH + r"\.?\s+(\d{1,2})\b", re.I)


@lru_cache(maxsize=8192)
def days(title: str) -> frozenset:
    """The calendar days a headline names ("December 4", "7 Dec"), as (month, day); a dated column is a new story each day."""
    out = set()
    for m in _DAY.finditer(title or ""):
        if m.group(1):
            out.add((m.group(2).lower()[:3], int(m.group(1))))
        else:
            out.add((m.group(3).lower()[:3], int(m.group(4))))
    return frozenset(out)


def jaccard(a: frozenset, b: frozenset) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def minhash(words: Iterable[str]) -> Tuple[int, ...]:
    hs = [zlib.crc32(w.encode("utf-8")) for w in words]
    if not hs:
        return ()
    return tuple(min((h ^ s) * 2654435761 % 4294967296 for h in hs) for s in SEEDS)


def bands(sig: Tuple[int, ...]) -> List[Tuple[int, Tuple[int, ...]]]:
    if not sig:
        return []
    return [(b, sig[b * ROWS:(b + 1) * ROWS]) for b in range(BANDS)]


# ------------------------------------------------------------------------------------------------ in-memory items and stories
@dataclass
class It:
    id: int
    kind: str
    tip: bool
    at: datetime
    title: str
    simhash: int
    words: frozenset
    strong: frozenset               # entity ids of the strong kinds
    companies: frozenset
    language: str = "en"
    vec: Sequence[float] = ()
    story: Optional[int] = None
    broad: frozenset = frozenset()  # those of a broad kind (a commodity, an index, a currency): half weight in step 2


@dataclass
class Story:
    id: int
    first: datetime
    last: datetime
    members: List[It] = field(default_factory=list)
    strong: Set[str] = field(default_factory=set)
    companies: Set[str] = field(default_factory=set)
    broad: Set[str] = field(default_factory=set)
    anchored: bool = False

    def add(self, it: It) -> None:
        self.members.append(it)
        if not it.tip:
            self.first = min(self.first, it.at)
            self.last = max(self.last, it.at)
        self.strong |= it.strong
        self.companies |= it.companies
        self.broad |= it.broad
        it.story = self.id


class Index:
    """LSH buckets and an entity index over the stories' members."""

    def __init__(self) -> None:
        self.buckets: Dict[Tuple[int, Tuple[int, ...]], Set[int]] = {}
        self.by_entity: Dict[str, Set[int]] = {}

    def add(self, sid: int, it: It) -> None:
        for b in bands(minhash(it.words)):
            self.buckets.setdefault(b, set()).add(sid)
        for e in it.strong:
            self.by_entity.setdefault(e, set()).add(sid)

    def candidates(self, it: It) -> Set[int]:
        out: Set[int] = set()
        for b in bands(minhash(it.words)):
            out |= self.buckets.get(b, set())
        for e in it.strong:
            out |= self.by_entity.get(e, set())
        return out


def match(it: It, st: Story) -> Optional[Tuple[str, float]]:
    """(how, score) when the item belongs in the story by the steps above, else None."""
    if it.at - st.last > timedelta(hours=JOIN_GAP_H) or it.at - st.first > timedelta(hours=WINDOW_H) or st.first - it.at > timedelta(hours=JOIN_GAP_H):
        return None
    if it.companies and st.companies and not (it.companies & st.companies):
        return None
    both = it.strong & st.strong
    broad = both & (it.broad | st.broad)
    shared = len(both) - 0.5 * len(broad)
    best: Optional[Tuple[str, float]] = None
    english = it.language == "en"
    mine = days(it.title)
    if mine:
        named = frozenset().union(*(days(m.title) for m in st.members)) if st.members else frozenset()
        if named and not (mine & named):
            return None                 # "Gold rate on December 4" and "... December 6": the same column, two days
    for m in st.members:
        j = jaccard(it.words, m.words)
        if it.language == m.language and (wire.hamming(it.simhash, m.simhash) <= NEAR_BITS or j >= NEAR_JACCARD):
            return "near-duplicate", round(max(j, 1 - wire.hamming(it.simhash, m.simhash) / 64), 3)
        cos = embed.cosine(it.vec, m.vec) if english and m.language == "en" else 0.0
        got: Optional[Tuple[str, float]] = None
        if shared >= 2 and (j >= ENT2_JACCARD or cos >= ENT2_COS or not english or m.language != "en"):
            got = ("entities", round(max(j, cos), 3))
        elif shared >= 1 and (j >= ENT1_JACCARD or cos >= ENT1_COS):
            got = ("entities", round(max(j, cos), 3))
        elif shared < 1 and cos >= EMB_COS and j >= EMB_JACCARD:
            got = ("embedding", round(cos, 3))
        if got and (best is None or (HOW_RANK[got[0]], got[1]) > (HOW_RANK[best[0]], best[1])):
            best = got
    if best is None and it.tip and it.companies & st.companies:
        # a call on a company the story is about (never shown, only counted): "Buy Aether Industries; target ..." beside the joint venture
        best = ("entities", round(max(jaccard(it.words, m.words) for m in st.members), 3) if st.members else 0.0)
    return best


def assign(items: List[It], stories: Dict[int, Story], index: Index, new_story: Callable[[It], int]) -> List[Tuple[It, Optional[str], float]]:
    """Places each item (oldest first): the best matching story, or a new one. Returns (item, how, score); how None for an item left alone."""
    out: List[Tuple[It, Optional[str], float]] = []
    for it in sorted(items, key=lambda x: (x.at, x.id)):
        best: Optional[Tuple[Tuple[int, float], int, str, float]] = None
        for sid in index.candidates(it):
            st = stories.get(sid)
            if st is None:
                continue
            m = match(it, st)
            if m and (best is None or (HOW_RANK[m[0]], m[1]) > best[0]):
                best = ((HOW_RANK[m[0]], m[1]), sid, m[0], m[1])
        if best is not None:
            st = stories[best[1]]
            how = best[2]
            if it.kind == "official" and not it.tip and not st.anchored:
                how = "anchor"
                st.anchored = True
            st.add(it)
            index.add(st.id, it)
            out.append((it, how, best[3]))
            continue
        if it.tip or it.kind in JOIN_ONLY_KINDS:
            out.append((it, None, 0.0))
            continue
        sid = new_story(it)
        st = stories[sid] = Story(id=sid, first=it.at, last=it.at, anchored=it.kind == "official")
        st.add(it)
        index.add(sid, it)
        out.append((it, "first", 1.0))
    return out


# ------------------------------------------------------------------------------------------------ the database side
_ITEMS = """
SELECT i.id, i.kind, i.tip_flag, i.published_at, i.title, i.title_simhash, i.language, i.story_id,
       COALESCE((SELECT array_agg(ie.entity_id || '|' || e.kind) FROM news_item_entities ie JOIN entities e ON e.id = ie.entity_id
                 WHERE ie.item_id = i.id), '{}') AS ents,
       v.vec
FROM news_items i LEFT JOIN news_item_vectors v ON v.item_id = i.id
"""



WRITE_BATCH = 250   # rows per executemany: one statement's time limit covers a bounded amount of work
OLD_CHUNK = 500     # open stories' members are read in chunks of this many rows, each turned into its compact form before the next is read


def compact(vec: Any) -> Sequence[float]:
    """A stored headline vector as 4-byte floats (array 'f'): the column is real[] (4 bytes a number), so nothing is lost, and an item's vector
    takes about 1.5 KB instead of about 12 KB as a list of Python floats. With every open story's members of the last 72 hours in memory at
    once, the lists alone grew past the job's memory share as the press lane grew (10 Dec 2026: three runs in a row killed, most likely out of
    memory, and the stories went stale); the comparison (embed.cosine) reads both forms the same way."""
    return array("f", vec) if vec else ()


def _it(r: Any) -> It:
    strong, comp, broad = set(), set(), set()
    for x in r["ents"] or ():
        eid, _, kind = str(x).rpartition("|")
        if kind in STRONG_KINDS:
            strong.add(eid)
        if kind in BROAD_KINDS:
            broad.add(eid)
        if kind == "company":
            comp.add(eid)
    return It(id=r["id"], kind=r["kind"], tip=bool(r["tip_flag"]), at=r["published_at"], title=r["title"], simhash=int(r["title_simhash"]),
              words=tokens(r["title"]), strong=frozenset(strong), companies=frozenset(comp), language=r["language"] or "en",
              vec=compact(r["vec"]), story=r["story_id"], broad=frozenset(broad))


async def embed_pending(store, now: datetime, embedder: Optional[Callable[[List[str]], List[List[float]]]], version: str, limit: int = PER_RUN) -> int:
    """Vectors for English items of the window that have none yet (the model is loaded once per process)."""
    if embedder is None:
        return 0
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT i.id, i.title FROM news_items i LEFT JOIN news_item_vectors v ON v.item_id = i.id WHERE v.item_id IS NULL "
                                "AND i.published_at >= $1 AND i.language = 'en' AND i.display_class = 'headline' ORDER BY i.published_at DESC LIMIT $2",
                                now - timedelta(hours=WINDOW_H), limit)
    if not rows:
        return 0
    vecs = embedder([r["title"] for r in rows])        # the model works with no connection held (it can take a while on a busy server)
    data = [(r["id"], version, v, now) for r, v in zip(rows, vecs) if v]
    async with store.pool.acquire() as conn:
        for k in range(0, len(data), WRITE_BATCH):       # bounded statements: each batch has its own time limit
            await conn.executemany("INSERT INTO news_item_vectors (item_id, model, vec, at) VALUES ($1, $2, $3::real[], $4) ON CONFLICT (item_id) DO NOTHING",
                                   data[k:k + WRITE_BATCH])
    return len(data)


async def _new_story(conn, it: It, now: datetime) -> int:
    return int(await conn.fetchval("INSERT INTO news_stories (title, first_seen, last_seen, coverage, outlets, status, updated_at, lead_item, anchor_item, official) "
                                   "VALUES ($1, $2, $2, 1, 1, 'open', $3, $4, $5, $6) RETURNING id", it.title[:600], it.at, now, it.id,
                                   it.id if it.kind == "official" else None, it.kind == "official"))


_RECOMPUTE = """
WITH m AS (
    SELECT i.* FROM news_items i WHERE i.story_id = $1
), shown AS (SELECT * FROM m WHERE NOT tip_flag AND kind <> 'filing'),
anchor AS (SELECT id FROM shown WHERE kind = 'official' ORDER BY published_at, id LIMIT 1),
lead AS (SELECT id, title, region FROM shown ORDER BY (kind = 'official') DESC, published_at, id LIMIT 1),
ents AS (SELECT ie.entity_id, count(*) AS n FROM news_item_entities ie JOIN entities e ON e.id = ie.entity_id
         WHERE ie.item_id IN (SELECT id FROM shown) AND e.kind NOT IN ('country', 'place') GROUP BY ie.entity_id ORDER BY n DESC, ie.entity_id LIMIT 12)
UPDATE news_stories s SET
    coverage = (SELECT count(*) FROM shown),
    outlets = (SELECT count(DISTINCT COALESCE(outlet_domain, source_id)) FROM shown),
    hidden_tips = (SELECT count(*) FROM m WHERE tip_flag),
    first_seen = COALESCE((SELECT min(published_at) FROM shown), s.first_seen),
    last_seen = COALESCE((SELECT max(published_at) FROM shown), s.last_seen),
    anchor_item = (SELECT id FROM anchor),
    official = EXISTS (SELECT 1 FROM anchor),
    lead_item = COALESCE((SELECT id FROM lead), s.lead_item),
    title = COALESCE((SELECT title FROM lead), s.title),
    region = (SELECT region FROM lead),
    entities = COALESCE((SELECT array_agg(entity_id ORDER BY n DESC, entity_id) FROM ents), '{}'),
    languages = COALESCE((SELECT array_agg(DISTINCT language) FROM shown), '{}'),
    importance = round((ln(1 + (SELECT count(DISTINCT COALESCE(outlet_domain, source_id)) FROM shown)) * 2
                        + CASE WHEN EXISTS (SELECT 1 FROM anchor) THEN 1.5 ELSE 0 END
                        + least((SELECT count(*) FROM shown), 20) * 0.05)::numeric, 3),
    version = s.version + 1,
    summary_tries = 0,
    status = CASE WHEN s.status = 'closed' THEN 'open' ELSE s.status END,
    updated_at = $2
WHERE s.id = $1
"""


async def recompute(conn, sid: int, now: datetime) -> None:
    await conn.execute(_RECOMPUTE, sid, now)


async def cluster_pending(store, now: datetime, limit: int = PER_RUN) -> Dict[str, Any]:
    """One pass: places the window's unclustered items in stories, writes them, recomputes the stories touched, closes the quiet ones."""
    since = now - timedelta(hours=WINDOW_H)
    async with store.pool.acquire() as conn:
        aged = await conn.execute("UPDATE news_items SET clustered_at = $1 WHERE clustered_at IS NULL AND published_at < $2", now, since)
        # an item still waiting to be linked (Part 2's matcher) waits one run, so it is compared with its entities
        new_rows = await conn.fetch(_ITEMS + " WHERE i.clustered_at IS NULL AND i.published_at >= $1 AND i.display_class = 'headline' "
                                    "AND (i.linked_at IS NOT NULL OR i.fetched_at < $3) ORDER BY i.published_at, i.id LIMIT $2", since, limit,
                                    now - timedelta(minutes=30))
        if not new_rows:
            closed = await conn.execute("UPDATE news_stories SET status = 'closed', updated_at = $1 WHERE status = 'open' AND last_seen < $2", now, since)
            return {"items": 0, "joined": 0, "stories": 0, "touched": 0, "closed": _n(closed), "aged": _n(aged)}
        # only stories a new item can still join (match: within JOIN_GAP_H of the story's last item) are read: with 7,900 items a day (11 Dec
        # 2026) the 72-hour window held about 24,000 open members, and those last seen more than 48 hours before the oldest new item can never match
        floor = max(since, min(r["published_at"] for r in new_rows) - timedelta(hours=JOIN_GAP_H))
        heads = await conn.fetch("SELECT id, first_seen, last_seen, official FROM news_stories WHERE status = 'open' AND last_seen >= $1", floor)
        stories: Dict[int, Story] = {r["id"]: Story(id=r["id"], first=r["first_seen"], last=r["last_seen"], anchored=bool(r["official"])) for r in heads}
        index = Index()
        # the open stories' members, read in chunks and kept only in their compact form (never every raw row at once)
        async with conn.transaction():
            cur = await conn.cursor(_ITEMS + " JOIN news_stories s ON s.id = i.story_id WHERE s.status = 'open' AND s.last_seen >= $1", floor)
            while True:
                chunk = await cur.fetch(OLD_CHUNK)
                if not chunk:
                    break
                for r in chunk:
                    it = _it(r)
                    st = stories.get(it.story or -1)
                    if st is not None:
                        st.members.append(it)
                        st.strong |= it.strong
                        st.companies |= it.companies
                        st.broad |= it.broad
                        index.add(st.id, it)
                del chunk
    items = [_it(r) for r in new_rows]
    del new_rows
    touched: Set[int] = set()
    created = 0
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            pending: List[It] = []

            def make(it: It) -> int:
                pending.append(it)
                return -len(pending)          # a placeholder id, replaced below once the row exists

            placed = assign(items, stories, index, make)
            real: Dict[int, int] = {}
            for k, it in enumerate(pending, start=1):
                real[-k] = await _new_story(conn, it, now)
                created += 1
            rows = []
            for it, how, score in placed:
                sid = real.get(it.story, it.story) if it.story is not None else None
                if how is not None and sid is not None:
                    touched.add(sid)
                rows.append((it.id, sid if how is not None else None, how, score if how is not None else None, now))
            for k in range(0, len(rows), WRITE_BATCH):    # bounded statements (a single statement for 3,000 rows passed its time limit on a busy server)
                await conn.executemany("UPDATE news_items SET story_id = $2, cluster_how = $3, cluster_score = $4, clustered_at = $5 WHERE id = $1",
                                       rows[k:k + WRITE_BATCH])
            for sid in sorted(touched):
                await recompute(conn, sid, now)
        closed = await conn.execute("UPDATE news_stories SET status = 'closed', updated_at = $1 WHERE status = 'open' AND last_seen < $2", now, since)
    joined = sum(1 for _, how, _ in placed if how not in (None, "first"))
    return {"items": len(items), "joined": joined, "stories": created, "touched": len(touched), "alone": sum(1 for _, how, _ in placed if how is None),
            "closed": _n(closed), "aged": _n(aged)}


def _n(status: str) -> int:
    try:
        return int(str(status).split()[-1])
    except (ValueError, IndexError):
        return 0


# ------------------------------------------------------------------------------------------------ summaries (D56)
SUMMARY_SCHEMA = {"type": "object", "required": ["summary"], "additionalProperties": False,
                  "properties": {"summary": {"type": "string", "minLength": 20, "maxLength": 280},
                                 "entities": {"type": "array", "items": {"type": "string"}, "maxItems": 8}}}
SUMMARY_SYSTEM = ("You write FinLit's one-line summary of a news story, from the headlines different outlets gave it and nothing else. One plain "
                  "sentence of at most 35 words saying what happened and who is involved. Describe; never advise, rate, predict or give an "
                  "opinion. State no figure that is not in a headline. Answer only JSON: {\"summary\": \"...\", \"entities\": [ids from the "
                  "candidate list that the sentence names]}.")


@_ai_feature("world_lines")   # task #794 (F2): its outside AI calls follow this feature's mode
async def summarise(store, now: datetime, limit: int = SUMMARY_PER_RUN, router: Any = None) -> Dict[str, Any]:
    from ..ai.clients import Prompt
    from ..ai.router import Router, card
    from ..ai.validators import Spec
    if router is None and not await wire.router_ready(store):
        return {"asked": 0, "written": 0, "note": "no AI provider ready: the facts line is shown"}
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT id, version, title, entities FROM news_stories WHERE status = 'open' AND last_seen >= $1 AND (outlets >= 2 OR official) "
            "AND summary_tries < $2 AND (summary_version IS NULL OR (summary_version < version AND summary_at < $3)) "
            "ORDER BY importance DESC, last_seen DESC LIMIT $4", now - timedelta(hours=24), SUMMARY_TRIES, now - timedelta(hours=RESUMMARY_H), limit)
        heads = {r["id"]: [dict(x) for x in await conn.fetch(
            "SELECT title, COALESCE(outlet, s.name) AS outlet FROM news_items i JOIN world_sources s ON s.id = i.source_id WHERE i.story_id = $1 "
            "AND NOT i.tip_flag AND i.kind <> 'filing' ORDER BY (i.kind = 'official') DESC, i.published_at LIMIT 8", r["id"])] for r in rows}
    own = router is None
    router = router or Router(store)
    written = 0
    try:
        for r in rows:
            ents = list(r["entities"] or [])
            lines = heads.get(r["id"]) or [{"title": r["title"], "outlet": ""}]
            facts = {"headlines": " | ".join(x["title"] for x in lines)}
            prompt = Prompt(system=SUMMARY_SYSTEM, max_tokens=220,
                            user=jsonx.dumps({"headlines": [{"headline": x["title"], "outlet": x["outlet"]} for x in lines], "candidates": ents}).decode())
            res = await card(router, f"story:{r['id']}", str(r["version"]), prompt, Spec(schema=SUMMARY_SCHEMA, candidates=ents, facts=facts), facts=facts)
            text = (res.data or {}).get("summary") if res.ok and isinstance(res.data, dict) else None
            async with store.pool.acquire() as conn:
                if text:
                    await conn.execute("UPDATE news_stories SET summary = $2, summary_label = $3, summary_by = $4, summary_at = $5, summary_version = $6 "
                                       "WHERE id = $1", r["id"], text.strip(), res.label, res.provider, now, r["version"])
                    written += 1
                else:
                    await conn.execute("UPDATE news_stories SET summary_tries = summary_tries + 1 WHERE id = $1", r["id"])
    finally:
        if own:
            await router.close()
    return {"asked": len(rows), "written": written}


# ------------------------------------------------------------------------------------------------ the job
async def new_generation(store) -> None:
    try:
        await store.redis.incr(GEN_KEY)
    except Exception:
        pass


async def run(store, max_minutes: float = 4.0, now: Optional[datetime] = None, embedder: Any = "model", router: Any = None,
              summaries: bool = True) -> Dict[str, Any]:
    """The world-cluster job. embedder: "model" (world/embed.py's model, when its files are in the image), None (steps 1 and 2 only), or a
    function from headlines to unit vectors (tests)."""
    started = time.monotonic()
    now = now or datetime.now(timezone.utc)
    version = "none"
    fn: Optional[Callable[[List[str]], List[List[float]]]] = None
    if embedder == "model":
        m = embed.model()
        if m is not None:
            fn, version = m.embed, m.version
    elif callable(embedder):
        fn, version = embedder, getattr(embedder, "version", "test")
    vectors = 0
    if fn is not None:
        try:
            vectors = await embed_pending(store, now, fn, version)
        except Exception as e:      # the model is never a reason for clustering to fail: steps 1 and 2 still run
            fn = None
            version = f"failed ({type(e).__name__})"
    from ..store import retry_transient
    # one pass is one transaction for its writes: a pass that ends on a slow or dropped connection left nothing half-written, so it is run
    # again after a pause (11 Dec 2026: two runs in a row ended on "connection is closed" after a statement timed out, and the stories went late)
    placed = await retry_transient(lambda: cluster_pending(store, now), "world-cluster: clustering pass", pause_s=RETRY_PAUSE_S)
    summary: Dict[str, Any] = {"asked": 0, "written": 0}
    if summaries and time.monotonic() - started < max_minutes * 60:
        try:
            summary = await summarise(store, now, router=router)
        except Exception as e:
            summary = {"asked": 0, "written": 0, "error": type(e).__name__}
    local: Dict[str, Any] = {"made": 0, "lines": 0}
    if summaries and time.monotonic() - started < max_minutes * 60:   # task #852 (plan F3): the same line with no model, kept beside the model's
        from . import local_lines
        local = await local_lines.run(store, "story", now)
    async def tidy():
        async with store.pool.acquire() as conn:
            gone = await conn.execute("DELETE FROM news_item_vectors WHERE at < $1", now - timedelta(days=VECTOR_DAYS))
            return gone, int(await conn.fetchval("SELECT count(*) FROM news_stories WHERE status = 'open'") or 0)
    dropped, open_n = await retry_transient(tidy, "world-cluster: old vectors", pause_s=RETRY_PAUSE_S)
    if placed["items"] or placed["closed"] or summary.get("written"):
        await new_generation(store)
    return {"status": "ok", "embedding": version if fn is not None else ("not in this image" if embedder == "model" else str(version)),
            "vectors": vectors, "vectorsDropped": _n(dropped), **placed, "open": open_n, "summaries": summary, "localLines": local,
            # task #646 stage 2 (D141): whether the market gate's learned check can read the vectors this run stores
            "learnedGate": gate_model.status(version if fn is not None else None),
            "seconds": round(time.monotonic() - started, 1)}


def importance(outlets: int, official: bool, coverage: int) -> float:
    """The same importance the recompute writes (for tests and the view's ordering)."""
    return round(math.log(1 + outlets) * 2 + (1.5 if official else 0) + min(coverage, 20) * 0.05, 3)


__all__ = ["tokens", "jaccard", "minhash", "match", "assign", "run", "cluster_pending", "summarise", "norm_title", "importance"]
