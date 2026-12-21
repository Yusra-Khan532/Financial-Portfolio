"""The Global Desk's entity dictionary (Part 2, docs/WORLD.md): who and what a story can name, every way it can be written, and the world drivers and
event types the later parts tag against. Tables (migration 180): `entities`, `entity_aliases`, `world_drivers`, `event_types` and the log of names
nothing matched, `unresolved_mentions`.

Where the rows come from (nothing is typed twice):
  * unlisted companies (task #806): `unlisted_company`, one entity `unl:<key>` each (kind company; never `co:`), its names of two words or more;
  * listed companies: `companies` (name, NSE and BSE codes), the ISIN from the exchange's listing (`dhan_instruments`; `company_classification`
    only where the exchange gives none; a code whose check digit fails is never used) and the NSE sector: one entity `co:<symbol>` each, with
    aliases cut from the name (legal suffix off, "(India)" off, a single word only when it is not an everyday word);
  * NSE's sectors and industries: data/nse_classification.json (taxonomy.py), `sec:<NSE code>`;
  * MCX commodities: commodity_specs.CARDS, `cmd:<card code>`; Indian indices: indices.DHAN_INDEX, `idx:<code>`; world indices: lab/global_cues.YAHOO;
  * everything else (ADRs, PSU abbreviations, brands, foreign parents, countries, currencies, international commodities, central banks, factors,
    people, bodies, drivers, event types, and the context rules for short names): world/entity_data.py;
  * renames: NSE's name-change and symbol-change files (old names and symbols stay as aliases, so a story using the old name still links);
  * Wikidata (world/wikidata.py): multilingual labels for every entity with a Wikidata id;
  * the editors: Console > World names adds an alias to an entity, approves or rejects an alias candidate, and links or dismisses a logged mention.

`sync_seed(pool)` writes the curated part on every start (it never raises); `refresh(pool)` rebuilds everything that comes from tables (the
`world-entities` job). Editors' choices survive both: an alias an editor reviewed keeps its status, an editor's alias is never overwritten.
"""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

from .. import jsonx
from . import entity_data as D

log = logging.getLogger("finlit.world.entities")

SUFFIXES = frozenset(("ltd", "limited", "plc", "inc", "incorporated", "llc", "corp"))
SYSTEM_SOURCES = ("seed", "companies", "taxonomy", "mcx", "indices", "exchange")      # rebuilt by sync/refresh; never an editor's or an import's
SOURCES = SYSTEM_SOURCES + ("wikidata", "gdelt", "editor")
ALIAS_STATUSES = ("active", "candidate", "rejected")
_APOS = "'’"


# ------------------------------------------------------------------------------------------------ text
@dataclass(frozen=True)
class Tok:
    core: str      # the word as written, possessive "'s" removed
    norm: str      # lower case, Latin accents removed, "&" read as "and"
    start: int
    end: int


def _word_char(ch: str) -> bool:
    return unicodedata.category(ch)[0] in "LMN"


def _fold(word: str) -> str:
    out: List[str] = []
    for ch in unicodedata.normalize("NFKD", word):
        if unicodedata.combining(ch) and out and ord(out[-1]) < 0x250:
            continue                                   # a Latin accent; Indic vowel signs and other scripts' marks stay
        out.append(ch)
    return unicodedata.normalize("NFC", "".join(out)).casefold()


def tokens(text: str) -> List[Tok]:
    """Words, "&" and currency signs, with their places in `text`. "Reddy's" is "Reddy"; "L&T" is L, &, T; "U.S." is U, S."""
    out: List[Tok] = []
    s = text or ""
    i, n = 0, len(s)
    while i < n:
        ch = s[i]
        if _word_char(ch):
            j = i + 1
            while j < n and (_word_char(s[j]) or (s[j] in _APOS and j + 1 < n and _word_char(s[j + 1]))):
                j += 1
            word = s[i:j]
            core = word
            for a in _APOS:
                if core.endswith(a + "s") or core.endswith(a + "S"):
                    core = core[:-2]
                    break
            if j < n and s[j] in _APOS and (j + 1 >= n or not _word_char(s[j + 1])):
                j += 1                                  # "Divis'" : the trailing apostrophe belongs to the word
            out.append(Tok(core, _fold(core), i, j))
            i = j
        elif ch == "&":
            out.append(Tok("&", "and", i, i + 1))
            i += 1
        elif unicodedata.category(ch) == "Sc":
            out.append(Tok(ch, ch, i, i + 1))
            i += 1
        else:
            i += 1
    return out


def _strip_suffix(toks: Sequence[Any], key=lambda t: t.norm) -> Sequence[Any]:
    k = len(toks)
    while k > 1 and key(toks[k - 1]) in SUFFIXES:
        k -= 1
    return toks[:k]


def norm(text: str) -> str:
    """The matching key: "Larsen & Toubro Ltd." and "larsen and toubro" give "larsen and toubro"."""
    return " ".join(t.norm for t in _strip_suffix(tokens(text)))


def core(text: str) -> str:
    """The written form used to tell an exact match: capitals kept, punctuation, possessive and legal suffix off."""
    return " ".join(t.core for t in _strip_suffix(tokens(text)))


def alnum_len(text: str) -> int:
    return sum(1 for ch in text if _word_char(ch))


def phrase_in(phrase_norm: str, padded_text_norm: str) -> bool:
    return f" {phrase_norm} " in padded_text_norm


# ------------------------------------------------------------------------------------------------ aliases
@dataclass
class Alias:
    entity_id: str
    text: str
    lang: str = "en"
    conf: float = 1.0
    case: bool = False
    ctx: Tuple[str, ...] = ()
    avoid: Tuple[str, ...] = ()
    source: str = "seed"
    status: str = "active"
    id: Optional[int] = None
    norm: str = field(default="")

    def __post_init__(self) -> None:
        if not self.norm:
            self.norm = norm(self.text)


def alias_from_spec(entity_id: str, spec: Any, source: str = "seed") -> Alias:
    if isinstance(spec, str):
        spec = {"t": spec}
    t = spec["t"]
    case = spec.get("case")
    if case is None:
        case = alnum_len(t) <= 4
    return Alias(entity_id, t, spec.get("lang", "en"), float(spec.get("conf", 1.0)), bool(case), tuple(spec.get("ctx", ())), tuple(spec.get("avoid", ())), source)


# ------------------------------------------------------------------------------------------------ the curated part (entity_data.py)
def _row(e: Dict[str, Any], source: str = "seed") -> Dict[str, Any]:
    return {"id": e["id"], "kind": e["kind"], "name": e["name"], "country": e.get("country"), "codes": dict(e.get("codes") or {}),
            "drivers": list(e.get("drivers") or ()), "wiki": e.get("wiki"), "source": source}


def curated_entities() -> List[Dict[str, Any]]:
    return list(D.COUNTRIES) + list(D.CURRENCIES) + list(D.COMMODITIES) + list(D.CENTRAL_BANKS) + list(D.FACTORS) + list(D.PEOPLE) + list(D.BODIES) \
        + list(D.FOREIGN_COMPANIES) + list(D.PLACES) + list(D.INDEX_EXTRA)


def validate() -> List[str]:
    """Problems in entity_data.py (empty when it is sound). tests/test_world_entities.py runs it, so a bad entry fails CI."""
    out: List[str] = []
    ids: set = set()
    for e in curated_entities():
        if e["id"] in ids:
            out.append(f"{e['id']}: id used twice")
        ids.add(e["id"])
        if e["kind"] not in D.KINDS:
            out.append(f"{e['id']}: kind {e['kind']!r}")
        if not re.match(r"^(cty|cur|cmd|cb|fac|per|body|xco|idx|place):[A-Za-z0-9&-]+$", e["id"]):
            out.append(f"{e['id']}: id must be <prefix>:<code>")
        for a in e.get("aliases") or ():
            out += _check_alias(e["id"], a)
    drivers = {d["code"] for d in D.DRIVERS}
    if len(drivers) != len(D.DRIVERS):
        out.append("a driver code is used twice")
    for d in D.DRIVERS:
        for f in ("code", "name", "family", "cadence", "what"):
            if not str(d.get(f) or "").strip():
                out.append(f"driver {d.get('code')}: {f} is empty")
        if not d.get("terms"):
            out.append(f"driver {d['code']}: no terms")
    codes = [t["code"] for t in D.EVENT_TYPES]
    if len(set(codes)) != len(codes):
        out.append("an event type code is used twice")
    for t in D.EVENT_TYPES:
        for c in t["cameo"]:
            if not re.match(r"^\d{2,4}$", c) or not 1 <= int(c[:2]) <= 20:
                out.append(f"event type {t['code']}: CAMEO code {c!r}")
        for a in t["acled"]:
            if a not in D.ACLED_TYPES:
                out.append(f"event type {t['code']}: ACLED type {a!r}")
        for d in t["drivers"]:
            if d not in drivers:
                out.append(f"event type {t['code']}: driver {d!r}")
    for e in curated_entities():
        for d in e.get("drivers") or ():
            if d not in drivers:
                out.append(f"{e['id']}: driver {d!r}")
    for k, v in list(D.ADRS.items()):
        if not (isinstance(v, tuple) and len(v) == 2):
            out.append(f"ADR {k}: (ticker, exchange)")
    for table in (D.PSU_ABBREVIATIONS, D.INDIAN_SHORT_NAMES):
        for sym, specs in table.items():
            for a in specs:
                out += _check_alias(f"co:{sym}", a)
    for cue in D.CUES:
        if not cue.startswith("@"):
            out.append(f"cue {cue}: must start with @")
    return out


def _check_alias(eid: str, a: Any) -> List[str]:
    out = []
    spec = {"t": a} if isinstance(a, str) else a
    if not isinstance(spec, dict) or not str(spec.get("t") or "").strip():
        return [f"{eid}: an alias has no text"]
    extra = set(spec) - {"t", "lang", "conf", "case", "ctx", "avoid"}
    if extra:
        out.append(f"{eid}: alias {spec['t']!r} has unknown field(s) {sorted(extra)}")
    if not norm(spec["t"]):
        out.append(f"{eid}: alias {spec['t']!r} has no letters")
    if not 0 < float(spec.get("conf", 1.0)) <= 1:
        out.append(f"{eid}: alias {spec['t']!r} confidence")
    for c in spec.get("ctx", ()):
        if c.startswith("@") and c not in D.CUES:
            out.append(f"{eid}: alias {spec['t']!r} names unknown cue {c}")
    return out


# ------------------------------------------------------------------------------------------------ what comes from tables
def generic_words(names: Iterable[str], at: int = 8) -> frozenset:
    """Words too common to stand for one company: the curated everyday words plus every word found in `at` or more company names."""
    c: Counter = Counter()
    for n in names:
        c.update({t.norm for t in tokens(n)})
    return frozenset(D.COMMON_WORDS | {w for w, k in c.items() if k >= at} | {"of", "the", "and", "&", "co", "company"})


_ISIN = re.compile(r"[A-Z]{2}[A-Z0-9]{9}[0-9]")
_TRAIL_INDIA = re.compile(r"\s*(\((india|i)\)|\bindia)\s*$", re.I)
_LEAD_THE = re.compile(r"^the\s+", re.I)


def company_aliases(symbol: str, name: str, nse_code: Optional[str], generic: frozenset, eid: Optional[str] = None) -> List[Alias]:
    """The aliases a company's own name gives. Never a lone everyday word, never a name cut to end in "of" or "and"; a name of only everyday words
    matches only as written and with company words around it ("Indian Bank"), or as written when it is three words or more ("Bank of India") or
    one of its two words is a group name ("Tata Steel", entity_data.GROUP_WORDS). `eid` is the entity's id when it is not co:<symbol> (an
    unlisted company, unl:<key>, task #806)."""
    eid = eid or f"co:{symbol}"
    out: List[Alias] = []
    full = (name or "").strip()
    if not full:
        return out
    seen = set()

    def add(text: str, conf: float = 1.0) -> None:
        toks = list(_strip_suffix(tokens(text)))
        if not toks:
            return
        k = " ".join(t.norm for t in toks)
        if k in seen or k in D.NEVER_ALIASES:
            return
        seen.add(k)
        words = [t for t in toks if t.norm not in ("and", "of", "the")]
        all_generic = all(t.norm in generic for t in words)
        if len(toks) == 1:
            t = toks[0]
            if not nse_code or t.norm in generic or alnum_len(t.core) < 3:
                return
            if t.core.isupper() and alnum_len(t.core) <= 3:
                out.append(Alias(eid, text, conf=conf, case=True, ctx=("@corp",), source="companies"))
            else:
                out.append(Alias(eid, text, conf=conf, case=True, source="companies"))
            return
        if toks[-1].norm in ("of", "and", "&", "the"):     # "Bank of India" cut to "Bank of": not a name
            return
        if all_generic and len(words) <= 2 and not any(t.norm in D.GROUP_WORDS for t in words):
            out.append(Alias(eid, text, conf=conf, case=True, ctx=("@corp",), source="companies"))
        elif all_generic:
            out.append(Alias(eid, text, conf=conf, case=True, source="companies"))
        else:
            out.append(Alias(eid, text, conf=conf, case=alnum_len(text) <= 4, source="companies"))

    add(full)
    short = _LEAD_THE.sub("", core(full))
    add(short)
    no_india = _TRAIL_INDIA.sub("", short).strip()
    if no_india and no_india != short:
        add(no_india)
    return out


@dataclass
class Built:
    entities: Dict[str, Dict[str, Any]]
    aliases: List[Alias]

    def by_entity(self) -> Dict[str, List[Alias]]:
        out: Dict[str, List[Alias]] = {}
        for a in self.aliases:
            out.setdefault(a.entity_id, []).append(a)
        return out


def _sector_entities() -> Tuple[Dict[str, Dict[str, Any]], List[Alias]]:
    from .. import taxonomy
    rows = taxonomy.tree()["rows"]
    ents: Dict[str, Dict[str, Any]] = {}
    aliases: List[Alias] = []
    sector_names = {}
    for r in rows:
        sector_names[r["sector_code"]] = r["sector"]
    names_taken: Dict[str, str] = {}
    levels = (("sector", "sector_code", "sector", "macro_sector_code"), ("macro_sector", "macro_sector_code", "macro_sector", None),
              ("industry", "industry_code", "industry", "sector_code"))
    for level, code_f, name_f, parent_f in levels:
        for r in rows:
            code, name = r[code_f], r[name_f]
            eid = f"sec:{code}"
            if eid in ents:
                continue
            k = norm(name)
            if k in names_taken:           # the same name at a broader or narrower level ("Realty", "Power"): one entity, the sector's
                continue
            names_taken[k] = eid
            ents[eid] = {"id": eid, "kind": "sector", "name": name, "country": "IN", "codes": {"nse": code, "level": level, **({"parent": r[parent_f]} if parent_f else {})},
                         "drivers": [], "wiki": None, "source": "taxonomy"}
            words = [t for t in tokens(name) if t.norm not in ("and",)]
            if level != "macro_sector" and len(words) >= 2:
                aliases.append(Alias(eid, name, source="taxonomy"))
            stem = name if len(words) == 1 else None
            if stem or level == "macro_sector":
                for suffix in (" sector", " stocks", " shares", " companies"):
                    aliases.append(Alias(eid, name + suffix, source="taxonomy"))
    for code, specs in D.SECTOR_ALIASES.items():
        eid = f"sec:{code}"
        if eid not in ents:
            continue
        for s in specs:
            aliases.append(alias_from_spec(eid, s, "seed"))
    return ents, aliases


def _mcx_entities() -> Tuple[Dict[str, Dict[str, Any]], List[Alias]]:
    from .. import commodity_specs
    ents, aliases = {}, []
    for c in commodity_specs.CARDS:
        eid = f"cmd:{c['code']}"
        ents[eid] = {"id": eid, "kind": "commodity", "name": c["name"], "country": None,
                     "codes": {k: v for k, v in (("mcx", c.get("mcx")), ("group", c["group"]), ("unit", c.get("mcx_unit"))) if v},
                     "drivers": list(D.MCX_DRIVERS.get(c["code"], ())), "wiki": D.MCX_WIKI.get(c["code"]), "source": "mcx"}
        if c["code"] != "lead":                      # "lead" is first a verb: only "lead prices" and "lead metal" (entity_data.MCX_ALIASES)
            aliases.append(Alias(eid, c["name"], source="mcx"))
        if c.get("mcx") and c["mcx"] != c["name"].upper():
            aliases.append(Alias(eid, c["mcx"], case=True, source="mcx"))
        for s in D.MCX_ALIASES.get(c["code"], ()):
            aliases.append(alias_from_spec(eid, s, "seed"))
    return ents, aliases


def _index_entities() -> Tuple[Dict[str, Dict[str, Any]], List[Alias]]:
    from .. import indices
    from ..lab import global_cues
    ents, aliases = {}, []
    for code, (_sid, dhan_name, name) in indices.DHAN_INDEX.items():
        eid = f"idx:{code}"
        ents[eid] = {"id": eid, "kind": "index", "name": name, "country": "IN", "codes": {"finedge": code, "dhan": dhan_name}, "drivers": [], "wiki": None, "source": "indices"}
        aliases.append(Alias(eid, name, source="indices"))
        if norm(dhan_name) != norm(name):
            aliases.append(Alias(eid, dhan_name, case=True, source="indices"))
    keys = {v[0]: (sym, v) for sym, v in global_cues.YAHOO.items()}
    for key in D.WORLD_INDEX_KEYS:
        if key not in keys:
            continue
        sym, (k, label, _grp, _unit, _what) = keys[key]
        eid = f"idx:{key}"
        ents[eid] = {"id": eid, "kind": "index", "name": label, "country": D.WORLD_INDEX_COUNTRY.get(key), "codes": {"yahoo": sym}, "drivers": [], "wiki": None, "source": "indices"}
        aliases.append(Alias(eid, label, source="indices"))
    for e in D.INDEX_EXTRA:
        ents[e["id"]] = _row(e)
        aliases += [alias_from_spec(e["id"], a) for a in e["aliases"]]
    for code, specs in D.INDEX_ALIASES.items():
        eid = f"idx:{code}"
        if eid in ents:
            aliases += [alias_from_spec(eid, s) for s in specs]
    return ents, aliases


def build(companies: Iterable[Dict[str, Any]] = (), isins: Optional[Dict[str, str]] = None, sectors: Optional[Dict[str, str]] = None,
          renames: Iterable[Dict[str, Any]] = (), symbol_changes: Iterable[Dict[str, Any]] = (), unlisted: Iterable[Dict[str, Any]] = ()) -> Built:
    """Every entity and alias, from the curated file and the given tables (pure: the tests build the same dictionary from the recorded company list).

    companies: rows with symbol, name, nse_code, bse_code; isins: symbol -> ISIN; sectors: symbol -> NSE industry code; renames: NSE name changes
    (symbol, old, new, date); symbol_changes: NSE symbol changes (old, new, date); unlisted: FinLit's unlisted companies (key, name, cin;
    unlisted_company, task #806), one entity `unl:<key>` each, kind company, never `co:` (so nothing treats one as a stock). Only names of two words
    or more are their aliases, never a lone word ("Toyota" stays the world's Toyota, not Toyota Kirloskar), and a name a listed company already
    gives is not taken; the curated file's aliases win over them (_dedupe)."""
    isins, sectors = isins or {}, sectors or {}
    ents: Dict[str, Dict[str, Any]] = {}
    aliases: List[Alias] = []
    for e in curated_entities():
        if e["id"].startswith("idx:"):
            continue
        ents[e["id"]] = _row(e)
        aliases += [alias_from_spec(e["id"], a) for a in e["aliases"]]
    for part in (_sector_entities(), _mcx_entities(), _index_entities()):
        ents.update(part[0])
        aliases += part[1]

    rows = [r for r in companies if r.get("symbol")]
    generic = generic_words(r.get("name") or "" for r in rows)
    symbols = set()
    for r in rows:
        sym = str(r["symbol"]).upper()
        symbols.add(sym)
        eid = f"co:{sym}"
        codes = {k: v for k, v in (("nse", r.get("nse_code")), ("bse", r.get("bse_code")), ("isin", isins.get(sym)), ("industry", sectors.get(sym))) if v}
        if sym in D.ADRS:
            codes["adr"] = {"ticker": D.ADRS[sym][0], "exchange": D.ADRS[sym][1]}
        parents = [x["id"] for x in D.FOREIGN_COMPANIES if sym in (x["codes"].get("india") or ())]
        if parents:
            codes["parent"] = parents[0]
        ents[eid] = {"id": eid, "kind": "company", "name": r.get("name") or sym, "country": "IN", "codes": codes, "drivers": [], "wiki": None, "source": "companies"}
        aliases += company_aliases(sym, r.get("name") or "", r.get("nse_code"), generic)
    listed_names = {norm(core(r.get("name") or "")) for r in rows}
    for r in unlisted:
        key, name = str(r.get("key") or ""), str(r.get("name") or "")
        if not key or not name or norm(core(name)) in listed_names:
            continue
        eid = f"unl:{key}"
        plain = re.sub(r"\s+(private|pvt\.?)(?=\s+(limited|ltd)\b)", "", name, flags=re.I)      # "Kia India Private Limited" is written "Kia India"
        codes = {k: v for k, v in (("unlisted", key), ("cin", r.get("cin"))) if v}
        ents[eid] = {"id": eid, "kind": "company", "name": name, "country": "IN", "codes": codes, "drivers": [], "wiki": None, "source": "companies"}
        made = company_aliases(key, plain, None, generic, eid=eid) + (company_aliases(key, name, None, generic, eid=eid) if plain != name else [])
        aliases += [a for a in made if len(a.norm.split()) >= 2 and a.norm not in listed_names]
    for table in (D.PSU_ABBREVIATIONS, D.INDIAN_SHORT_NAMES):
        for sym, specs in table.items():
            if f"co:{sym}" in ents:
                aliases += [alias_from_spec(f"co:{sym}", s) for s in specs]
    for sym, (ticker, _ex) in D.ADRS.items():
        if f"co:{sym}" in ents:
            aliases.append(Alias(f"co:{sym}", ticker, case=True, ctx=D._ADR_CTX, conf=0.95, source="seed"))

    current = {a.norm for a in aliases}
    for r in renames:
        sym = str(r.get("symbol") or "").upper()
        if sym in symbols and r.get("old"):
            old = _LEAD_THE.sub("", core(r["old"]))
            if norm(old) and norm(old) not in current:        # an old name that is now another company's name is not kept ("Tata Motors")
                aliases.append(Alias(f"co:{sym}", old.title() if old.isupper() else old, conf=0.9, source="exchange"))
    for r in symbol_changes:
        new, old = str(r.get("new") or "").upper(), str(r.get("old") or "").upper()
        if new in symbols and old and old not in symbols and alnum_len(old) >= 4 and norm(old) not in current:
            aliases.append(Alias(f"co:{new}", old, conf=0.85, case=True, source="exchange"))
    return Built(ents, _dedupe(aliases))


_RANK = {"editor": 0, "seed": 1, "companies": 2, "taxonomy": 2, "mcx": 2, "indices": 2, "exchange": 3, "wikidata": 4, "gdelt": 5}


def _dedupe(aliases: List[Alias]) -> List[Alias]:
    """One alias per (entity, key, language): the curated one wins over one cut from a name. And a key the curated file gives with context rules
    is not also given plainly by a cut name of another entity (the curated rule decides between them)."""
    best: Dict[Tuple[str, str, str], Alias] = {}
    for a in aliases:
        if not a.norm:
            continue
        k = (a.entity_id, a.norm, a.lang)
        old = best.get(k)
        if old is None or _RANK.get(a.source, 9) < _RANK.get(old.source, 9):
            best[k] = a
        elif _RANK.get(a.source, 9) == _RANK.get(old.source, 9):
            # Two ways of writing the same key from one source: the one with context or avoid rules decides ("Shell" with its oil words over
            # the plain "Shell plc"); two plain spellings that differ only in capitals ("SEBI", "Sebi") mean either is fine.
            if (a.ctx or a.avoid) and not (old.ctx or old.avoid):
                best[k] = a
            elif not (a.ctx or a.avoid or old.ctx or old.avoid) and a.text != old.text and old.case:
                old.case = a.case and a.text.lower() != old.text.lower()
    curated_keys: Dict[str, set] = {}
    for a in best.values():
        if a.source == "seed":
            curated_keys.setdefault(a.norm, set()).add(a.entity_id)
    out = []
    for a in best.values():
        owners = curated_keys.get(a.norm)
        if a.source != "seed" and owners and a.entity_id not in owners:
            continue
        out.append(a)
    return out


# ------------------------------------------------------------------------------------------------ NSE's name-change and symbol-change files
def _date(s: str) -> Optional[str]:
    try:
        return datetime.strptime(s.strip(), "%d-%b-%Y").date().isoformat()
    except (ValueError, AttributeError):
        return None


def parse_name_changes(text: str) -> List[Dict[str, Any]]:
    """NSE's namechange.csv: SYMBOL, OLD NAME OF THE COMPANY, NEW NAME OF THE COMPANY, EFFECTIVE DATE."""
    out = []
    for row in csv.reader(io.StringIO(text or "")):
        if len(row) < 4 or row[0].strip().upper() == "SYMBOL":
            continue
        out.append({"symbol": row[0].strip().upper(), "old": row[1].strip(), "new": row[2].strip(), "date": _date(row[3])})
    if not out:
        raise ValueError("no name changes in the file")
    return out


def parse_symbol_changes(text: str) -> List[Dict[str, Any]]:
    """NSE's symbolchange.csv: NAME OF THE COMPANY, OLD SYMBOL, NEW SYMBOL, EFFECTIVE DATE."""
    out = []
    for row in csv.reader(io.StringIO(text or "")):
        if len(row) < 4 or row[1].strip().upper() == "OLD SYMBOL":
            continue
        out.append({"name": row[0].strip(), "old": row[1].strip().upper(), "new": row[2].strip().upper(), "date": _date(row[3])})
    if not out:
        raise ValueError("no symbol changes in the file")
    return out


# ------------------------------------------------------------------------------------------------ the database
_ENTITY_UPSERT = """
INSERT INTO entities (id, kind, name, country, codes, drivers, wiki, source, status, updated_at)
VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8, 'active', now())
ON CONFLICT (id) DO UPDATE SET kind = EXCLUDED.kind, name = EXCLUDED.name, country = EXCLUDED.country, codes = EXCLUDED.codes,
    drivers = EXCLUDED.drivers, wiki = EXCLUDED.wiki, source = EXCLUDED.source, status = 'active', updated_at = now()
WHERE (entities.kind, entities.name, entities.country, entities.codes, entities.drivers, entities.wiki, entities.source, entities.status)
  IS DISTINCT FROM (EXCLUDED.kind, EXCLUDED.name, EXCLUDED.country, EXCLUDED.codes, EXCLUDED.drivers, EXCLUDED.wiki, EXCLUDED.source, 'active')
"""
_ALIAS_UPSERT = """
INSERT INTO entity_aliases (entity_id, alias, norm, lang, source, confidence, case_sensitive, context, avoid, status, updated_at)
VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, now())
ON CONFLICT (entity_id, norm, lang) DO UPDATE SET alias = EXCLUDED.alias, source = EXCLUDED.source, confidence = EXCLUDED.confidence,
    case_sensitive = EXCLUDED.case_sensitive, context = EXCLUDED.context, avoid = EXCLUDED.avoid,
    status = CASE WHEN entity_aliases.reviewed_at IS NULL THEN EXCLUDED.status ELSE entity_aliases.status END, updated_at = now()
WHERE entity_aliases.source = ANY($11::text[]) AND entity_aliases.reviewed_at IS NULL      -- an alias an editor reviewed is the editor's from then on
  AND (entity_aliases.alias, entity_aliases.source, entity_aliases.confidence, entity_aliases.case_sensitive, entity_aliases.context, entity_aliases.avoid,
       entity_aliases.status)
      IS DISTINCT FROM (EXCLUDED.alias, EXCLUDED.source, EXCLUDED.confidence, EXCLUDED.case_sensitive, EXCLUDED.context, EXCLUDED.avoid,
       CASE WHEN entity_aliases.reviewed_at IS NULL THEN EXCLUDED.status ELSE entity_aliases.status END)
"""


def _entity_args(e: Dict[str, Any]) -> tuple:
    return (e["id"], e["kind"], e["name"], e.get("country"), jsonx.dumps(e.get("codes") or {}).decode(), list(e.get("drivers") or []), e.get("wiki"), e["source"])


def _alias_args(a: Alias, own: Sequence[str]) -> tuple:
    return (a.entity_id, a.text[:200], a.norm[:200], a.lang, a.source, round(a.conf, 3), a.case, list(a.ctx), list(a.avoid), a.status, list(own))


async def _write(conn, built: Built, own_sources: Sequence[str], kinds: Optional[Sequence[str]] = None) -> Dict[str, int]:
    """Upsert `built`; entities of `kinds` (or every kind) that are no longer built are retired, and aliases of `own_sources` no longer built are
    removed (an editor's, Wikidata's or one an editor reviewed are never removed here)."""
    ents = list(built.entities.values())
    await conn.executemany(_ENTITY_UPSERT, [_entity_args(e) for e in ents])
    ids = [e["id"] for e in ents]
    retired = 0
    if kinds:
        res = await conn.execute("UPDATE entities SET status = 'retired', updated_at = now() WHERE status = 'active' AND kind = ANY($1::text[]) "
                                 "AND source = ANY($2::text[]) AND NOT (id = ANY($3::text[]))", list(kinds), list(own_sources), ids)
        retired = int(res.split()[-1])
    await conn.executemany(_ALIAS_UPSERT, [_alias_args(a, own_sources) for a in built.aliases])
    keep = [f"{a.entity_id}\x1f{a.norm}\x1f{a.lang}" for a in built.aliases]
    res = await conn.execute("DELETE FROM entity_aliases WHERE source = ANY($1::text[]) AND reviewed_at IS NULL "
                             "AND NOT ((entity_id || chr(31) || norm || chr(31) || lang) = ANY($2::text[]))", list(own_sources), keep)
    return {"entities": len(ents), "aliases": len(built.aliases), "retired": retired, "removed": int(res.split()[-1])}


async def _write_taxonomy(conn) -> None:
    await conn.executemany(
        """INSERT INTO world_drivers (code, name, family, cadence, what, entities, terms, sort, updated_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8, now())
           ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, family = EXCLUDED.family, cadence = EXCLUDED.cadence, what = EXCLUDED.what,
           entities = EXCLUDED.entities, terms = EXCLUDED.terms, sort = EXCLUDED.sort, status = 'active', updated_at = now()""",
        [(d["code"], d["name"], d["family"], d["cadence"], d["what"], list(d["entities"]), list(d["terms"]), n) for n, d in enumerate(D.DRIVERS)])
    await conn.execute("UPDATE world_drivers SET status = 'retired' WHERE NOT (code = ANY($1::text[]))", [d["code"] for d in D.DRIVERS])
    await conn.executemany(
        """INSERT INTO event_types (code, name, family, cameo, acled, drivers, priority, sort, updated_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8, now())
           ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, family = EXCLUDED.family, cameo = EXCLUDED.cameo, acled = EXCLUDED.acled,
           drivers = EXCLUDED.drivers, priority = EXCLUDED.priority, sort = EXCLUDED.sort, status = 'active', updated_at = now()""",
        [(t["code"], t["name"], t["family"], list(t["cameo"]), list(t["acled"]), list(t["drivers"]), t["priority"], n) for n, t in enumerate(D.EVENT_TYPES)])
    await conn.execute("UPDATE event_types SET status = 'retired' WHERE NOT (code = ANY($1::text[]))", [t["code"] for t in D.EVENT_TYPES])


async def sync_seed(pool) -> int:
    """On every start (store.migrate): the drivers, event types and the curated entities with their aliases. Never raises."""
    try:
        bad = validate()
        if bad:
            log.error("world entity seed not synced, %d problem(s): %s", len(bad), "; ".join(bad[:5]))
            return 0
        b = build()          # everything but the listed companies, which need the companies table (refresh, the world-entities job)
        ents = [_entity_args(e) for e in b.entities.values()]
        als = [_alias_args(a, SYSTEM_SOURCES) for a in b.aliases]
        stamp = D.VERSION + ":" + hashlib.sha1(jsonx.dumps([ents, als, D.DRIVERS, D.EVENT_TYPES], default=list),     # a change stamp, not security
                                               usedforsecurity=False).hexdigest()[:16]
        async with pool.acquire() as conn:
            if await conn.fetchval("SELECT value FROM world_meta WHERE key = 'seed_version'") == stamp:
                return 0          # nothing changed in the curated file since the last start
            async with conn.transaction():
                await _write_taxonomy(conn)
                await conn.executemany(_ENTITY_UPSERT, ents)
                await conn.executemany(_ALIAS_UPSERT, als)
                await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ('seed_version', $1, now()) "
                                   "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()", stamp)
        return len(b.entities)
    except Exception:
        log.exception("world entities: seed sync failed; the tables keep their last rows")
        return 0


def valid_isin(code: Any) -> bool:
    """An ISIN whose ISO 6166 check digit holds (letters as 10 to 35, then the Luhn sum). A made-up or mistyped code finds nothing in Wikidata."""
    if not isinstance(code, str) or not _ISIN.fullmatch(code):
        return False
    digits = "".join(str(int(ch, 36)) for ch in code)
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch) * (2 if i % 2 else 1)
        total += d - 9 if d > 9 else d
    return total % 10 == 0


def pick_isins(exchange: Iterable[Any], classification: Iterable[Any]) -> Dict[str, str]:
    """symbol -> ISIN: the exchange's listing first (Dhan's NSE instrument file, its rows in order of preference, EQ first), FinLit's classification
    only for a company the exchange gives none; an ISIN whose check digit fails is never used (a test fixture's "INE000000A01" once stood in for
    Reliance's in the classification and its Wikidata item was never found, 7 Dec 2026)."""
    out: Dict[str, str] = {}
    for rows in (exchange, classification):
        for r in rows:
            sym, code = r["symbol"], r["isin"]
            if sym not in out and valid_isin(code):
                out[sym] = code
    return out


async def load_tables(pool) -> Dict[str, Any]:
    async with pool.acquire() as conn:
        companies = [dict(r) for r in await conn.fetch("SELECT symbol, name, nse_code, bse_code FROM companies")]
        cls = await conn.fetch("SELECT symbol, isin, industry FROM company_classification")
        dhan = await conn.fetch("SELECT c.symbol, n.isin FROM dhan_instruments n JOIN companies c ON c.nse_code = n.symbol "
                                "WHERE n.exch = 'NSE' AND n.isin LIKE 'IN%' ORDER BY c.symbol, (n.series = 'EQ') DESC, n.security_id")
        unlisted = []
        if await conn.fetchval("SELECT to_regclass('unlisted_company') IS NOT NULL"):     # task #806: FinLit's unlisted companies
            unlisted = [dict(r) for r in await conn.fetch("SELECT key, name, cin FROM unlisted_company WHERE status = 'unlisted'")]
        renames = await conn.fetchval("SELECT value FROM world_meta WHERE key = 'nse_name_changes'")
        symchanges = await conn.fetchval("SELECT value FROM world_meta WHERE key = 'nse_symbol_changes'")
    from .. import taxonomy
    ind = taxonomy.tree()["by"]["industry"]
    sectors = {}
    for r in cls:
        hit = ind.get(taxonomy.key(r["industry"])) if r["industry"] else None
        if hit:
            sectors[r["symbol"]] = hit["industry_code"]
    isins = pick_isins(dhan, cls)
    return {"companies": companies, "isins": isins, "sectors": sectors, "unlisted": unlisted,
            "renames": jsonx.loads(renames) if renames else [], "symbol_changes": jsonx.loads(symchanges) if symchanges else []}


async def refresh(pool) -> Dict[str, Any]:
    """Rebuild every entity and alias that comes from tables and the curated file (the world-entities job). Database only."""
    t = await load_tables(pool)
    built = build(t["companies"], t["isins"], t["sectors"], t["renames"], t["symbol_changes"], t.get("unlisted") or ())
    async with pool.acquire() as conn:
        async with conn.transaction():
            await _write_taxonomy(conn)
            counts = await _write(conn, built, SYSTEM_SOURCES, kinds=D.KINDS)
            await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ('refreshed_at', now()::text, now()) "
                               "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()")
    return {"companies": len(t["companies"]), "unlisted": len(t.get("unlisted") or ()), **counts}


async def store_changes(pool, renames: List[Dict[str, Any]], symbol_changes: List[Dict[str, Any]]) -> None:
    async with pool.acquire() as conn:
        for k, v in (("nse_name_changes", renames), ("nse_symbol_changes", symbol_changes)):
            if v:
                await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) "
                                   "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()", k, jsonx.dumps(v).decode())


# ------------------------------------------------------------------------------------------------ the unresolved-mention log
@dataclass
class Mention:
    """A name an extractor saw that no entity matched (or that matched several and no context word picked one). Any extractor can log one: the
    matcher, GDELT's organisation names, a named-entity model later (Part 4/15)."""
    text: str
    lang: str = "en"
    reason: str = "unmatched"          # unmatched | ambiguous
    kind_hint: Optional[str] = None    # what the extractor thinks it is: organisation, person, place ...
    candidates: Tuple[str, ...] = ()
    example: str = ""
    source_ref: str = ""
    weight: int = 1


async def log_mentions(pool, mentions: Iterable[Mention], extractor: str) -> int:
    """Count each mention against its key (first seen, last seen, how often, which extractors). Never raises; the number logged."""
    rows: Dict[Tuple[str, str], list] = {}
    for m in mentions:
        k = norm(m.text)
        if not k or len(k) < 2 or len(k) > 120:
            continue
        cur = rows.get((k, m.lang))
        if cur:
            cur[5] += max(1, m.weight)
            cur[7] = sorted(set(cur[7]) | set(m.candidates))
            continue
        rows[(k, m.lang)] = [m.text.strip()[:160], k, m.lang, m.reason, m.kind_hint, max(1, m.weight), extractor[:40], list(m.candidates)[:10],
                             (m.example or "")[:400], (m.source_ref or "")[:400]]
    if not rows:
        return 0
    try:
        async with pool.acquire() as conn:
            await conn.executemany(
                """INSERT INTO unresolved_mentions (mention, norm, lang, reason, kind_hint, count, extractors, candidates, example, source_ref)
                   VALUES ($1, $2, $3, $4, $5, $6, ARRAY[$7]::text[], $8, $9, $10)
                   ON CONFLICT (norm, lang) DO UPDATE SET count = unresolved_mentions.count + EXCLUDED.count, last_seen = now(),
                       extractors = (SELECT array_agg(DISTINCT x) FROM unnest(unresolved_mentions.extractors || EXCLUDED.extractors) x),
                       candidates = CASE WHEN cardinality(EXCLUDED.candidates) > 0 THEN EXCLUDED.candidates ELSE unresolved_mentions.candidates END,
                       reason = EXCLUDED.reason, kind_hint = coalesce(EXCLUDED.kind_hint, unresolved_mentions.kind_hint),
                       example = CASE WHEN EXCLUDED.example <> '' THEN EXCLUDED.example ELSE unresolved_mentions.example END,
                       source_ref = CASE WHEN EXCLUDED.source_ref <> '' THEN EXCLUDED.source_ref ELSE unresolved_mentions.source_ref END""",
                list(rows.values()))
        return len(rows)
    except Exception:
        log.exception("world entities: could not log %d mention(s)", len(rows))
        return 0


# ------------------------------------------------------------------------------------------------ GDELT organisation names (alias candidates)
GKG_ORGS, GKG_LOCATIONS, GKG_URL = 13, 9, 4         # GKG 2.1 columns: V1Organizations, V1Locations, DocumentIdentifier


def gdelt_org_mentions(gkg_text: Union[str, Iterable[str]], about: Tuple[str, ...] = ("IN",), limit: int = 300) -> List[Mention]:
    """GDELT's organisation names from a GKG 2.1 file (tab-separated; its text, or its lines as world/gdelt.lines streams them), counted, from
    articles with a location in a country of `about` (GDELT's FIPS codes; India, "IN", by default, so the log holds names Indian stories carry;
    "Indiana, United States" is US). GDELT writes the names in lower case; the most frequent `limit` come back as mentions."""
    counts: Counter = Counter()
    example: Dict[str, str] = {}
    for line in ((gkg_text or "").splitlines() if isinstance(gkg_text, str) else gkg_text):
        cols = line.split("\t")
        if len(cols) <= GKG_ORGS:
            continue
        where = {p.split("#")[2] for p in cols[GKG_LOCATIONS].split(";") if p.count("#") >= 2}
        if about and not where & set(about):
            continue
        for org in {o.strip() for o in cols[GKG_ORGS].split(";") if o.strip()}:
            counts[org] += 1
            example.setdefault(org, cols[GKG_URL])
    return [Mention(o, reason="unmatched", kind_hint="organisation", weight=n, source_ref=example.get(o, "")) for o, n in counts.most_common(limit)]


def org_mentions_from_counts(counts: Dict[str, Any], limit: int = 300) -> List[Mention]:
    """The same mentions from counts the coverage job kept over a whole day of GDELT files (world/gdelt.count_orgs: {name: [articles, example
    address]}, Part 5), so the nightly job reads 96 files' names without fetching any file again."""
    top = sorted(counts.items(), key=lambda kv: (-int(kv[1][0]), kv[0]))[:limit]
    return [Mention(o, reason="unmatched", kind_hint="organisation", weight=int(v[0]), source_ref=str(v[1] or "")) for o, v in top]
