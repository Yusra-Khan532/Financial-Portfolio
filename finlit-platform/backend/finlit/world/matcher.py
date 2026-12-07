"""The deterministic matcher (Global Desk Part 2, docs/WORLD.md): which entities a headline or story names, by the entity dictionary alone, so no
model ever invents a ticker.

Three steps, in this order, longest name first, left to right:
  exact       the words as written equal an alias as written (capitals kept; spacing, possessive "'s" and a legal suffix such as "Ltd" ignored);
  normalised  equal after case, punctuation, "&"/"and" and Latin accents are set aside ("Larsen and Toubro" for "Larsen & Toubro");
  fuzzy       a capitalised run of words or an organisation name ("... Industries", "... Ltd") within a small edit of one company or body's name
              (bounded: names of 8 letters or more, a similarity of at least 0.92, and clear of the next best by 0.04). Conservative on purpose.
An alias with context words (entity_data.py: ITC, L&T, Tata, Titan, IOC, BSE, Siemens ...) links only when one of its words is in the text, and
never when one of its "avoid" words is. When a name could still be more than one entity, nothing is linked: the candidates come back as an
ambiguous mention, and the caller logs it (entities.log_mentions) with the names nothing matched, for an editor (Console > World names).

    d = Dictionary.from_aliases(aliases, entities)     # or await load(pool): the active aliases in the database, cached for a minute
    r = d.match("L&T bags mega order from NHAI")
    r.links -> [Link(entity_id="co:LT", method="exact", confidence=0.95, text="L&T", ...)]; r.ambiguous; r.unresolved

The guardrail for every later model call (Part 15): `only_candidates(chosen, result)` keeps only ids the matcher offered for that text.
"""
from __future__ import annotations

import difflib
import time
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from . import entity_data as D
from .entities import Alias, Mention, Tok, alnum_len, core, norm, phrase_in, tokens

MAX_WORDS = 8
FUZZY_MIN_LEN, FUZZY_MIN_RATIO, FUZZY_MARGIN = 8, 0.92, 0.04
CONF = {"exact": 1.0, "normalised": 0.9, "fuzzy": 0.7}
CONTEXT_FACTOR = 0.95          # a link that needed a context word is a little less certain than a plain one
ORG_WORDS = frozenset((
    "ltd", "limited", "inc", "corp", "corporation", "plc", "llc", "industries", "bank", "group", "holdings", "motors", "pharma", "pharmaceuticals",
    "technologies", "technology", "labs", "laboratories", "airlines", "airways", "energy", "power", "finance", "financial", "capital", "ventures",
    "enterprises", "systems", "steel", "steels", "cement", "cements", "infra", "infrastructure", "solutions", "securities", "insurance", "logistics",
    "foods", "chemicals", "petroleum", "refineries", "exports", "textiles", "mills", "metals", "mining", "minerals", "electricals", "electronics",
    "auto", "automotive", "realty", "developers", "hospitals", "healthcare", "telecom", "communications", "networks", "ports", "shipping",
    "aviation", "fertilisers", "fertilizers", "agro", "retail", "media", "entertainment", "software", "services", "company", "co", "sa", "ag", "nv", "se",
))
NOT_NAMES = frozenset((
    "ceo", "cfo", "cto", "md", "ipo", "ipos", "gdp", "cpi", "wpi", "iip", "pmi", "fy", "yoy", "qoq", "ev", "evs", "ai", "mpc", "omc", "omcs", "psu",
    "psus", "dii", "etf", "etfs", "nav", "sip", "sips", "it", "fmcg", "cng", "png", "lpg", "mw", "gw", "gwh", "mt", "mtpa", "bps", "pc", "ofs", "qip",
    "ncd", "ncds", "adr", "adrs", "gdr", "nbfc", "nbfcs", "aum", "ebitda", "pat", "eps", "roe", "q1", "q2", "q3", "q4", "h1", "h2", "fy25", "fy26", "fy27", "fy28", "usd",
    "inr", "eur", "jpy", "gbp", "cny", "rs", "bn", "mn", "cr", "tn", "us", "uk", "eu", "un", "new", "the", "a", "an", "in", "on", "at", "of", "for",
    "to", "and", "as", "by", "with", "from", "after", "amid", "over", "ahead", "says", "said", "how", "why", "what", "who", "when", "this", "that",
    "its", "his", "her", "their", "rbi", "sebi", "gst", "dgca", "ed", "cbi", "sc", "hc", "nclt", "nclat", "f&o", "fno", "covid", "ltd", "inc",
))


@dataclass
class Link:
    entity_id: str
    kind: str
    name: str
    text: str
    start: int
    end: int
    method: str             # exact | normalised | fuzzy
    confidence: float
    alias: str
    alias_id: Optional[int] = None
    context: bool = False   # linked because a context word was present

    def as_dict(self) -> Dict[str, Any]:
        return {"entityId": self.entity_id, "kind": self.kind, "name": self.name, "text": self.text, "start": self.start, "end": self.end,
                "method": self.method, "confidence": round(self.confidence, 3), "alias": self.alias, "aliasId": self.alias_id, "context": self.context}


@dataclass
class Ambiguous:
    text: str
    start: int
    end: int
    candidates: List[str]
    reason: str             # "several entities" | "needs a context word"

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "start": self.start, "end": self.end, "candidates": self.candidates, "reason": self.reason}


@dataclass
class Result:
    text: str
    links: List[Link] = field(default_factory=list)
    ambiguous: List[Ambiguous] = field(default_factory=list)
    unresolved: List[str] = field(default_factory=list)

    @property
    def entity_ids(self) -> List[str]:
        seen: List[str] = []
        for lk in self.links:
            if lk.entity_id not in seen:
                seen.append(lk.entity_id)
        return seen

    @property
    def candidate_ids(self) -> List[str]:
        """Every id a later step may choose from for this text: the links and the ambiguous candidates."""
        out = list(self.entity_ids)
        for a in self.ambiguous:
            out += [c for c in a.candidates if c not in out]
        return out

    def mentions(self, example: str = "", source_ref: str = "") -> List[Mention]:
        """What goes to the unresolved log: names nothing matched, and names that stayed ambiguous."""
        out = [Mention(u, reason="unmatched", kind_hint="organisation", example=example or self.text, source_ref=source_ref) for u in self.unresolved]
        out += [Mention(a.text, reason="ambiguous", candidates=tuple(a.candidates), example=example or self.text, source_ref=source_ref) for a in self.ambiguous]
        return out

    def as_dict(self) -> Dict[str, Any]:
        return {"text": self.text, "links": [x.as_dict() for x in self.links], "ambiguous": [x.as_dict() for x in self.ambiguous],
                "unresolved": self.unresolved, "candidateIds": self.candidate_ids}


def only_candidates(chosen: Iterable[str], result: Any) -> Tuple[List[str], List[str]]:
    """The guardrail for any later model call: of the entity ids a model chose, keep those the matcher offered for this text (once each, in
    order) and drop the rest (returned second, to be logged). A model never adds an entity the dictionary did not give. `result` is the
    matcher's Result, or a plain list of ids (the AI router's canary, ai/canary.py); None offers nothing."""
    allowed = set(getattr(result, "candidate_ids", result) or ())
    keep, dropped = [], []
    for c in chosen:
        (keep if c in allowed and c not in keep else dropped).append(c)
    return keep, dropped


class Dictionary:
    def __init__(self, aliases: Iterable[Alias], entities: Dict[str, Dict[str, Any]]):
        self.entities = entities
        self.index: Dict[str, List[Alias]] = {}
        self.max_words = 1
        cue_norms = {k: tuple(norm(w) or w for w in v) for k, v in D.CUES.items()}
        self._cues = cue_norms
        for a in aliases:
            if a.status != "active" or a.entity_id not in entities or not a.norm:
                continue
            a._core = core(a.text)                  # type: ignore[attr-defined]
            a._ctx = tuple(_expand(a.ctx, cue_norms))   # type: ignore[attr-defined]
            a._avoid = tuple(norm(w) for w in a.avoid if norm(w))   # type: ignore[attr-defined]
            self.index.setdefault(a.norm, []).append(a)
            self.max_words = max(self.max_words, min(MAX_WORDS, a.norm.count(" ") + 1))
        # fuzzy: multi-word names of companies and bodies of 8 letters or more, blocked by their first three letters
        self._fuzzy: Dict[str, List[Tuple[str, Alias]]] = {}
        for k, lst in self.index.items():
            if len(k) < FUZZY_MIN_LEN or " " not in k:
                continue
            for a in lst:
                if not a._ctx and entities[a.entity_id]["kind"] in ("company", "body", "central_bank"):   # type: ignore[attr-defined]
                    self._fuzzy.setdefault(k[:3], []).append((k, a))

    @classmethod
    def from_aliases(cls, aliases: Iterable[Alias], entities: Dict[str, Dict[str, Any]]) -> "Dictionary":
        return cls(aliases, entities)

    # ---------------------------------------------------------------------------------------- matching
    def lookup(self, name: str) -> Optional[Link]:
        """A name on its own (GDELT's organisation list, an editor's search), capitals ignored: the entity whose alias it is (method exact or
        normalised; the first, when several entities share it), or a fuzzy near-spelling of one company or body's name, or None."""
        toks = tokens(name)
        if not toks:
            return None
        key = _strip(" ".join(t.norm for t in toks))
        cands = self.index.get(key, [])
        start, end = toks[0].start, toks[-1].end
        if cands:
            a = cands[0]
            e = self.entities[a.entity_id]
            method = "exact" if " ".join(t.core for t in toks) == a._core else "normalised"     # type: ignore[attr-defined]
            return Link(a.entity_id, e["kind"], e["name"], name[start:end], start, end, method, CONF[method] * a.conf, a.text, a.id)
        res = Result(name)
        if self._fuzzy_link(name[start:end], toks, res):
            return res.links[0]
        return None

    def match(self, text: str) -> Result:
        toks = tokens(text)
        res = Result(text)
        if not toks:
            return res
        padded = " " + " ".join(t.norm for t in toks) + " "
        letters = [c for c in text if c.isalpha()]
        all_caps = len(letters) >= 12 and sum(1 for c in letters if c.isupper()) / len(letters) > 0.8
        covered = [False] * len(toks)
        title_case = len(toks) >= 4 and sum(1 for t in toks if t.core[:1].isupper() or t.core[:1].isdigit()) / len(toks) > 0.6
        i = 0
        while i < len(toks):
            hit = None
            for L in range(min(self.max_words, len(toks) - i), 0, -1):
                span = toks[i:i + L]
                key = " ".join(t.norm for t in span)
                key = _strip(key)
                cands = self.index.get(key)
                if not cands:
                    continue
                surface = " ".join(t.core for t in span)
                ok = [a for a in cands if _case_ok(a, span, surface, all_caps)]
                if L == 1 and not (all_caps or title_case) and _inside_name(toks, covered, i):
                    ok = [a for a in ok if not a.text[:1].islower()]     # "Gujarat Gas": an everyday word inside a name nothing knows
                if not ok:
                    if all_caps and L > 1:          # "OIL INDIA": a name that needs its capitals; the words inside are not read as other names
                        start, end = span[0].start, span[-1].end
                        hit = (L, Ambiguous(text[start:end], start, end, list(dict.fromkeys(a.entity_id for a in cands)), "written in capitals"))
                        break
                    continue
                decided = self._decide(ok, padded, span, text, surface)
                if decided is None:
                    continue
                hit = (L, decided)
                break
            if hit is None:
                i += 1
                continue
            L, decided = hit
            span = toks[i:i + L]
            start, end = span[0].start, span[-1].end
            if isinstance(decided, Ambiguous):
                res.ambiguous.append(decided)
            else:
                res.links.append(decided)
            for k in range(i, i + L):
                covered[k] = True
            i += L
        self._fuzzy_and_unresolved(text, toks, covered, res, all_caps)
        return res

    def _decide(self, cands: List[Alias], padded: str, span: Sequence[Tok], text: str, surface: str):
        strong, plain, needed = [], [], []
        span_norm = " " + " ".join(t.norm for t in span) + " "
        rest = padded.replace(span_norm, " ", 1)
        for a in cands:
            if any(phrase_in(w, padded) for w in a._avoid):     # type: ignore[attr-defined]
                continue
            if a._ctx:                                          # type: ignore[attr-defined]
                # a context word elsewhere in the text, or a context phrase that holds the name itself ("bse shares")
                if any(phrase_in(w, rest) or (span_norm in f" {w} " and phrase_in(w, padded)) for w in a._ctx):     # type: ignore[attr-defined]
                    strong.append(a)
                else:
                    needed.append(a)
            else:
                plain.append(a)
        start, end = span[0].start, span[-1].end
        written = text[start:end]
        pool = strong or plain
        if pool:
            ids = list(dict.fromkeys(a.entity_id for a in pool))
            if len(ids) == 1:
                a = max(pool, key=lambda x: x.conf)
                method = "exact" if surface == a._core else "normalised"       # type: ignore[attr-defined]
                conf = CONF[method] * a.conf * (CONTEXT_FACTOR if strong else 1.0)
                e = self.entities[a.entity_id]
                return Link(a.entity_id, e["kind"], e["name"], written, start, end, method, conf, a.text, a.id, bool(strong))
            return Ambiguous(written, start, end, ids, "several entities")
        if needed:
            return Ambiguous(written, start, end, list(dict.fromkeys(a.entity_id for a in needed)), "needs a context word")
        return None

    def _fuzzy_and_unresolved(self, text: str, toks: List[Tok], covered: List[bool], res: Result, all_caps: bool) -> None:
        caps = [t.core[:1].isupper() or t.core[:1].isdigit() for t in toks]
        title_case = len(toks) >= 4 and sum(caps) / len(toks) > 0.6
        spans: List[Tuple[int, int, bool]] = []     # (start, end, has an organisation word)
        i = 0
        while i < len(toks):
            if covered[i] or not toks[i].core[:1].isupper() or toks[i].norm in NOT_NAMES:
                i += 1
                continue
            j = i
            while j < len(toks) and not covered[j] and (toks[j].core[:1].isupper() or toks[j].core == "&") and toks[j].norm not in NOT_NAMES - {"ltd", "inc"}:
                j += 1
            org = any(toks[k].norm in ORG_WORDS for k in range(i + 1, j))
            spans.append((i, j, org))
            i = max(j, i + 1)
        for i, j, org in spans:
            n = j - i
            span = toks[i:j]
            if org:
                # the organisation word ends the name: keep at most four words before it
                last = max(k for k in range(i, j) if toks[k].norm in ORG_WORDS)
                first = max(i, last - 4)
                span = toks[first:last + 1]
            elif title_case or all_caps or n < 2:
                if n == 1 and not title_case and not all_caps and _acronym(toks[i]) and i > 0:
                    res.unresolved.append(toks[i].core)
                continue
            written = text[span[0].start:span[-1].end]
            if self._fuzzy_link(written, span, res):
                continue
            if org or n >= 2:
                res.unresolved.append(written)

    def _fuzzy_link(self, written: str, span: Sequence[Tok], res: Result) -> bool:
        key = _strip(" ".join(t.norm for t in span))
        if len(key) < FUZZY_MIN_LEN or " " not in key:
            return False
        block = self._fuzzy.get(key[:3], [])
        scored: List[Tuple[float, str, Alias]] = []
        for k, a in block:
            if abs(len(k) - len(key)) > 4:
                continue
            sm = difflib.SequenceMatcher(None, key, k)
            if sm.real_quick_ratio() < FUZZY_MIN_RATIO or sm.quick_ratio() < FUZZY_MIN_RATIO:
                continue
            r = sm.ratio()
            if r >= FUZZY_MIN_RATIO:
                scored.append((r, k, a))
        if not scored:
            return False
        scored.sort(key=lambda x: -x[0])
        best = scored[0]
        others = [s for s in scored[1:] if s[2].entity_id != best[2].entity_id]
        if others and best[0] - others[0][0] < FUZZY_MARGIN:
            return False
        a = best[2]
        e = self.entities[a.entity_id]
        res.links.append(Link(a.entity_id, e["kind"], e["name"], written, span[0].start, span[-1].end, "fuzzy", CONF["fuzzy"] * a.conf * best[0], a.text, a.id))
        return True


def _expand(ctx: Sequence[str], cues: Dict[str, Tuple[str, ...]]) -> List[str]:
    out: List[str] = []
    for w in ctx:
        if w.startswith("@"):
            out += list(cues.get(w, ()))
        else:
            k = norm(w) or w
            out.append(k)
    return [w for w in dict.fromkeys(out) if w]


def _strip(key: str) -> str:
    parts = key.split(" ")
    while len(parts) > 1 and parts[-1] in ("ltd", "limited", "plc", "inc", "incorporated", "llc", "corp"):
        parts.pop()
    return " ".join(parts)


def _acronym(t: Tok) -> bool:
    c = t.core
    return 2 <= len(c) <= 6 and c.isupper() and c.isalpha() and t.norm not in NOT_NAMES


def _inside_name(toks: Sequence[Tok], covered: List[bool], i: int) -> bool:
    """A capitalised word that follows a capitalised word no entity took, mid-sentence: part of a name ("Gujarat Gas", "Indraprastha Gas")."""
    if i == 0 or not toks[i].core[:1].isupper():
        return False
    prev = toks[i - 1]
    return not covered[i - 1] and prev.core[:1].isupper() and prev.norm not in NOT_NAMES and (i - 1 > 0 or len(prev.core) > 1)


def _case_ok(a: Alias, span: Sequence[Tok], surface: str, all_caps: bool) -> bool:
    if not a.case:
        return True
    if all_caps:                           # an all-capitals headline cannot tell "Titan" from "TITAN": only uppercase codes of 4 or more ("ONGC")
        return a.text.isupper() and alnum_len(a.text) >= 4 and surface == a._core and not a._ctx   # type: ignore[attr-defined]
    want = a._core                         # type: ignore[attr-defined]
    if surface == want:
        return True
    if surface.isupper() and surface == want.upper() and any(ch.islower() for ch in want) and alnum_len(want) >= 4:
        return True                        # "TITAN" for "Titan" in an otherwise normal headline
    if want.islower() and surface == want[:1].upper() + want[1:]:
        return True                        # "Yen" for "yen" at the start of a headline
    return False


# ------------------------------------------------------------------------------------------------ the dictionary in the database
_cache: Dict[str, Any] = {"at": 0.0, "stamp": None, "dict": None}
CACHE_S = 60


async def load(pool, force: bool = False) -> Dictionary:
    """The active dictionary from the database, rebuilt when an alias or entity changed (checked at most once a minute)."""
    now = time.monotonic()
    if not force and _cache["dict"] is not None and now - _cache["at"] < CACHE_S:
        return _cache["dict"]
    async with pool.acquire() as conn:
        stamp = await conn.fetchval("SELECT concat_ws('|', (SELECT max(updated_at) FROM entity_aliases), (SELECT max(updated_at) FROM entities), "
                                    "(SELECT count(*) FROM entity_aliases), (SELECT count(*) FROM entities))")
        if not force and _cache["dict"] is not None and stamp == _cache["stamp"]:
            _cache["at"] = now
            return _cache["dict"]
        ents = {r["id"]: dict(r) for r in await conn.fetch("SELECT id, kind, name, country FROM entities WHERE status = 'active'")}
        rows = await conn.fetch("SELECT id, entity_id, alias, norm, lang, source, confidence, case_sensitive, context, avoid, status "
                                "FROM entity_aliases WHERE status = 'active'")
    aliases = [Alias(r["entity_id"], r["alias"], r["lang"], float(r["confidence"]), bool(r["case_sensitive"]), tuple(r["context"] or ()),
                     tuple(r["avoid"] or ()), r["source"], r["status"], r["id"], r["norm"]) for r in rows]
    d = Dictionary(aliases, ents)
    _cache.update(at=now, stamp=stamp, dict=d)
    return d


def forget() -> None:
    _cache.update(at=0.0, stamp=None, dict=None)


async def link_and_log(pool, text: str, source_ref: str = "", extractor: str = "matcher") -> Result:
    """For the wire (Part 3) and the stories (Part 4): match `text` against the dictionary in the database, and log what stayed unmatched or
    ambiguous (entities.log_mentions), so an editor sees the names the dictionary is missing."""
    from .entities import log_mentions
    res = (await load(pool)).match(text)
    ms = res.mentions(source_ref=source_ref)
    if ms:
        await log_mentions(pool, ms, extractor)
    return res
