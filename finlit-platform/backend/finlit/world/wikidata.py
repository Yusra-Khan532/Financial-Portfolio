"""Wikidata's labels as aliases for the entity dictionary (Part 2, docs/WORLD.md; the zero-budget plan: Wikidata's multilingual names are CC0).

Two steps, both through Wikidata's public SPARQL endpoint (query.wikidata.org), a few hundred entities per request:

  1. Find each entity's Wikidata id (qid) from a code, never typed by hand, each code in turn until one finds the item: a listed company by its
     NSE symbol (the ticker, P249, on its NSE listing, P414), then by its ISIN (P946; Wikidata has far fewer of these: on 6 Dec 2026 the ISINs
     found 60 of 5,578 listed companies), a country by its ISO 3166 code (P297), a currency by its ISO 4217 code (P498), anything
     else by its English Wikipedia title (entities.wiki). A code that finds two items is not used. An entity no code finds keeps no qid and is
     tried again after RECHECK_DAYS.
  2. Read the labels and "also known as" names of every entity with a qid in LANGS, and write them as aliases with source 'wikidata':
       * active (the matcher uses it) when it is safe on its own: a name in Latin letters that is the item's main label, of two words or
         more and at least five letters, that no other entity already uses and that is not an everyday word; a name in another script
         (Devanagari, Tamil, Arabic, Cyrillic ...), label or "also known as", of two letters or more that no other entity uses;
       * a candidate (Console > World names, for an editor) otherwise: every "also known as" in Latin letters (Wikidata lists "Arabian Gulf"
         for the Red Sea and "the States" for the US), one word ("Reliance"), short, or clashing with another entity's name;
       * skipped: a name the entity already has in any language, names over 80 characters, and names with brackets, colons or slashes
         (Wikidata's disambiguations, "Tata Motors (India)"). A leading "the" is dropped.
     An alias an editor reviewed keeps the status the editor gave it, and a curated or company alias with the same key is never overwritten.

Chinese and Japanese are not read: headlines in them have no spaces between words, so a name could not be found in one without a segmenter.

The world-entities job (worker refresh-world-entities) runs both steps after the tables refresh, inside its deadline.
"""
from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .. import jsonx
from . import entity_data as D
from .entities import Alias, alnum_len, norm

log = logging.getLogger("finlit.world.wikidata")

ENDPOINT = "https://query.wikidata.org/sparql"
LANGS = ("en", "hi", "mr", "gu", "bn", "ta", "te", "kn", "ml", "pa", "ur", "ar", "ru", "de", "fr", "es")
QID_BATCH = 100
LABEL_BATCH = 80
RECHECK_DAYS = 30
MAX_LEN = 80

# which code finds an entity's item, by kind and the code's key in entities.codes
CODE_PROPS = (("nse", "NSE"), ("isin", "P946"), ("iso2", "P297"), ("iso4217", "P498"))      # tried in this order, then the Wikipedia title
NSE_ITEM = "Q638740"                    # National Stock Exchange of India


def _lit(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


# ------------------------------------------------------------------------------------------------ step 1: the qid
def qid_query(prop: str, values: Sequence[str]) -> str:
    """Items whose `prop` (ISIN, ISO code) is one of `values`."""
    vals = " ".join(_lit(v) for v in values)
    return f"SELECT ?item ?code WHERE {{ VALUES ?code {{ {vals} }} ?item wdt:{prop} ?code . }}"


def ticker_query(symbols: Sequence[str], exchange: str = NSE_ITEM) -> str:
    """Items listed on `exchange` (P414) under one of `symbols` (the qualifier P249, ticker symbol)."""
    vals = " ".join(_lit(v) for v in symbols)
    return f"SELECT ?item ?code WHERE {{ VALUES ?code {{ {vals} }} ?item p:P414 ?st . ?st ps:P414 wd:{exchange} ; pq:P249 ?code . }}"


def wiki_query(titles: Sequence[str]) -> str:
    """Items whose English Wikipedia article has one of `titles`."""
    vals = " ".join(_lit(t) + "@en" for t in titles)
    return ("SELECT ?item ?code WHERE { VALUES ?code { " + vals + " } ?article schema:about ?item ; "
            "schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?code . }")


def _qid(uri: str) -> Optional[str]:
    q = (uri or "").rsplit("/", 1)[-1]
    return q if q[:1] == "Q" and q[1:].isdigit() else None


def parse_qids(payload: Any) -> Dict[str, str]:
    """{code: qid} from a qid_query or wiki_query answer; a code that found two items is left out (it cannot pick one)."""
    data = jsonx.loads(payload) if isinstance(payload, (str, bytes)) else payload
    found: Dict[str, set] = {}
    for b in (data or {}).get("results", {}).get("bindings", []):
        q = _qid(b.get("item", {}).get("value", ""))
        code = b.get("code", {}).get("value")
        if q and code:
            found.setdefault(code, set()).add(q)
    return {c: next(iter(qs)) for c, qs in found.items() if len(qs) == 1}


def choices(e: Dict[str, Any]) -> List[Tuple[str, str]]:
    """The (property, code) pairs that can find an entity's item, in the order they are tried."""
    codes = e.get("codes") or {}
    if isinstance(codes, (str, bytes)):
        codes = jsonx.loads(codes)
    out = [(prop, codes[key]) for key, prop in CODE_PROPS if isinstance(codes.get(key), str) and codes[key]]
    if e.get("wiki"):
        out.append(("wiki", e["wiki"]))
    return out


def lookups(entities: Iterable[Dict[str, Any]], turn: int = 0) -> Dict[str, Dict[str, str]]:
    """{property, "NSE" or "wiki": {code: entity id}}: each entity's `turn`-th way of being found (0: the first)."""
    out: Dict[str, Dict[str, str]] = {}
    for e in entities:
        ch = choices(e)
        if turn < len(ch):
            prop, code = ch[turn]
            out.setdefault(prop, {})[code] = e["id"]
    return out


def _query(prop: str, part: Sequence[str]) -> str:
    return wiki_query(part) if prop == "wiki" else ticker_query(part) if prop == "NSE" else qid_query(prop, part)


# ------------------------------------------------------------------------------------------------ step 2: the labels
def labels_query(qids: Sequence[str], langs: Sequence[str] = LANGS) -> str:
    vals = " ".join(f"wd:{q}" for q in qids)
    ls = ", ".join(_lit(x) for x in langs)
    return ("SELECT ?item ?name ?alt WHERE { VALUES ?item { " + vals + " } "
            "{ ?item rdfs:label ?name . BIND(false AS ?alt) } UNION { ?item skos:altLabel ?name . BIND(true AS ?alt) } "
            f"FILTER(LANG(?name) IN ({ls})) }}")


def parse_labels(payload: Any) -> Dict[str, List[Tuple[str, str, bool]]]:
    """{qid: [(name, language, is "also known as")]} from a labels_query answer."""
    data = jsonx.loads(payload) if isinstance(payload, (str, bytes)) else payload
    out: Dict[str, List[Tuple[str, str, bool]]] = {}
    for b in (data or {}).get("results", {}).get("bindings", []):
        q = _qid(b.get("item", {}).get("value", ""))
        nm = b.get("name", {})
        if not q or not nm.get("value"):
            continue
        out.setdefault(q, []).append((nm["value"], nm.get("xml:lang", "en"), b.get("alt", {}).get("value") == "true"))
    return out


def _latin(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if ord(c) < 0x250) / len(letters) > 0.5


def label_aliases(entity_id: str, kind: str, names: Iterable[Tuple[str, str, bool]], have: set, owners: Dict[str, set]) -> List[Alias]:
    """The aliases Wikidata's names give one entity, each active or a candidate (rules in the module note).
    have: the keys (norm) this entity already has; owners: norm -> the entity ids whose active aliases use it."""
    out: List[Alias] = []
    seen = set(have)
    for text, lang, alt in sorted(names, key=lambda x: (x[2], x[1] != "en")):        # main labels first, English first
        text = (text or "").strip()
        if text.lower().startswith("the "):
            text = text[4:].strip()
        if lang not in LANGS or not text or len(text) > MAX_LEN or any(c in text for c in "()[]:/"):
            continue
        k = norm(text)
        if not k or k in seen:
            continue
        seen.add(k)
        clash = bool(owners.get(k, set()) - {entity_id})
        words = k.count(" ") + 1
        latin = _latin(text)
        if latin:
            safe = not alt and words >= 2 and alnum_len(text) >= 5 and not clash and k not in D.COMMON_WORDS and kind != "sector"
        else:
            safe = alnum_len(text) >= 2 and not clash
        case = latin and alnum_len(text) <= 4
        out.append(Alias(entity_id, text, lang, 0.85 if alt else 0.9, case, (), (), "wikidata", "active" if safe else "candidate"))
    return out


# ------------------------------------------------------------------------------------------------ the run
async def _sparql(http, query: str) -> Any:
    ans = await http.get(ENDPOINT, params={"query": query, "format": "json"}, conditional=False,
                         headers={"Accept": "application/sparql-results+json"})
    return jsonx.loads(ans.text)


def _chunks(xs: Sequence[Any], n: int) -> Iterable[Sequence[Any]]:
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


async def resolve_qids(pool, http, deadline: float, clock) -> Dict[str, int]:
    """Step 1 for every active entity without a qid that was not checked in RECHECK_DAYS: each entity's next untried way (entities.qid_tries),
    a batch at a time, until every way was tried or the deadline. What a run did not reach continues from there next run."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=RECHECK_DAYS)
    async with pool.acquire() as conn:
        await conn.execute("UPDATE entities SET qid_tries = 0 WHERE qid IS NULL AND qid_checked_at < $1 AND qid_tries > 0", cutoff)
        rows = [dict(r) for r in await conn.fetch(
            "SELECT id, codes, wiki, qid_tries FROM entities WHERE status = 'active' AND qid IS NULL AND (qid_checked_at IS NULL OR qid_checked_at < $1) "
            "ORDER BY kind <> 'company', id", cutoff)]
    found = asked = 0
    left = {e["id"]: e for e in rows}
    while left:
        by: Dict[str, Dict[str, str]] = {}
        spent = []
        for e in left.values():
            ch = choices(e)
            if e["qid_tries"] >= len(ch):
                spent.append(e["id"])
            else:
                prop, code = ch[e["qid_tries"]]
                by.setdefault(prop, {})[code] = e["id"]
        if spent:                               # every way was tried: looked up again after RECHECK_DAYS
            async with pool.acquire() as conn:
                await conn.execute("UPDATE entities SET qid_checked_at = now(), qid_tries = 0 WHERE id = ANY($1::text[])", spent)
            for eid in spent:
                left.pop(eid)
        for prop, by_code in by.items():
            for part in _chunks(sorted(by_code), QID_BATCH):
                if clock() > deadline:
                    return {"asked": asked, "found": found, "stopped": 1}
                got = parse_qids(await _sparql(http, _query(prop, part)))
                asked += len(part)
                hits = [(by_code[c], got[c]) for c in part if c in got]
                misses = [by_code[c] for c in part if c not in got]
                async with pool.acquire() as conn:
                    await conn.executemany("UPDATE entities SET qid = $2, qid_checked_at = now(), qid_tries = 0 WHERE id = $1", hits)
                    await conn.execute("UPDATE entities SET qid_tries = qid_tries + 1 WHERE id = ANY($1::text[])", misses)
                for eid, _ in hits:
                    left.pop(eid, None)
                for eid in misses:
                    left[eid]["qid_tries"] += 1
                found += len(hits)
    return {"asked": asked, "found": found, "stopped": 0}


_WD_UPSERT = """
INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, confidence, case_sensitive, status, updated_at)
VALUES ($1, $2, $3, $4, 'wikidata', $5, $6, $7, now())
ON CONFLICT (entity_id, norm, lang) DO UPDATE SET alias = EXCLUDED.alias, confidence = EXCLUDED.confidence, case_sensitive = EXCLUDED.case_sensitive,
    status = CASE WHEN entity_aliases.reviewed_at IS NULL THEN EXCLUDED.status ELSE entity_aliases.status END, updated_at = now()
WHERE entity_aliases.source = 'wikidata'
  AND (entity_aliases.alias, entity_aliases.confidence, entity_aliases.case_sensitive, entity_aliases.status)
      IS DISTINCT FROM (EXCLUDED.alias, EXCLUDED.confidence, EXCLUDED.case_sensitive,
                        CASE WHEN entity_aliases.reviewed_at IS NULL THEN EXCLUDED.status ELSE entity_aliases.status END)
"""


async def write_labels(pool, labels: Dict[str, List[Tuple[str, str, bool]]]) -> Dict[str, int]:
    """Step 2's writing, for the qids in `labels`: the aliases each gives (label_aliases), and the time they were read."""
    if not labels:
        return {"active": 0, "candidate": 0}
    async with pool.acquire() as conn:
        ents = [dict(r) for r in await conn.fetch("SELECT id, kind, qid FROM entities WHERE qid = ANY($1::text[]) AND status = 'active'", list(labels))]
        ids = [e["id"] for e in ents]
        mine = await conn.fetch("SELECT entity_id, norm FROM entity_aliases WHERE entity_id = ANY($1::text[]) AND source <> 'wikidata'", ids)
        owners_rows = await conn.fetch("SELECT norm, array_agg(DISTINCT entity_id) AS ids FROM entity_aliases WHERE status = 'active' GROUP BY norm")
    have: Dict[str, set] = {}
    for r in mine:
        have.setdefault(r["entity_id"], set()).add(r["norm"])
    owners = {r["norm"]: set(r["ids"]) for r in owners_rows}
    rows, counts = [], {"active": 0, "candidate": 0}
    for e in ents:
        for a in label_aliases(e["id"], e["kind"], labels.get(e["qid"], ()), have.get(e["id"], set()), owners):
            rows.append((a.entity_id, a.text[:200], a.norm[:200], a.lang, round(a.conf, 3), a.case, a.status))
            counts[a.status] += 1
    async with pool.acquire() as conn:
        async with conn.transaction():
            if rows:
                await conn.executemany(_WD_UPSERT, rows)
            await conn.execute("UPDATE entities SET wikidata_at = now() WHERE id = ANY($1::text[])", ids)
    return counts


async def read_labels(pool, http, deadline: float, clock) -> Dict[str, int]:
    """Step 2 for every entity with a qid whose names were not read in RECHECK_DAYS, oldest first. Stops at the deadline."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=RECHECK_DAYS)
    async with pool.acquire() as conn:
        qids = [r["qid"] for r in await conn.fetch(
            "SELECT DISTINCT ON (qid) qid, wikidata_at FROM entities WHERE status = 'active' AND qid IS NOT NULL "
            "AND (wikidata_at IS NULL OR wikidata_at < $1) ORDER BY qid, wikidata_at NULLS FIRST", cutoff)]
    total = {"entities": 0, "active": 0, "candidate": 0, "stopped": 0}
    for part in _chunks(qids, LABEL_BATCH):
        if clock() > deadline:
            total["stopped"] = 1
            break
        labels = parse_labels(await _sparql(http, labels_query(part)))
        for q in part:
            labels.setdefault(q, [])
        c = await write_labels(pool, labels)
        total["entities"] += len(part)
        total["active"] += c["active"]
        total["candidate"] += c["candidate"]
    return total
