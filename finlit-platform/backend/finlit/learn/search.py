"""FinLit AI's search over the FinLit Learn pieces (task #760, docs/finlit-ai/PLAN.md B2: "the Learn docs join the same search as the filings").

search(conn, question, plan) -> the pieces (learn/chunker.pieces, table ai_piece) that answer a question best, from every Learn doc or from the docs
given, Quick view and Full report alike, only those this member's plan opens. Three ranked lists are fused by reciprocal rank (the method of the
filing search, ask/passages.py):
  1. keywords: the question's words against the piece's heading (weight A), text (B) and table rows (C), english stemming, any word counts, each
     word weighted by how rare it is in the library (BM25's idf);
  2. companies: the pieces that link to a company the question names, by its NSE symbol or its name (a company snapshot, a peer-table run);
  3. meaning: FinLit's own vectors of the pieces (task #759, ask/ownvec.py), when a query vector is given.
At most MAX_PER_SECTION pieces of one section, so one long section never fills the answer. Each piece comes with its doc, section, heading,
as-of date, a citation and the link to the section.
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

RRF_K = 60
CANDIDATES = 60
MAX_PER_SECTION = 2
TEXT_WORDS = 260
_STOP = {"what", "which", "who", "whom", "how", "why", "when", "where", "is", "are", "was", "were", "the", "a", "an", "of", "in", "on", "for", "to",
         "and", "or", "does", "do", "did", "it", "its", "this", "that", "these", "those", "with", "by", "about", "from", "as", "at", "be", "has", "have",
         "had", "much", "many", "me", "my", "i", "you", "your", "tell", "say", "says", "finlit", "learn", "doc", "docs", "there", "their", "they"}


def query_vector(question: str) -> Tuple[Any, Optional[str]]:
    """The question's vector by our own model, with the model's version, when the website is set to make one (OWN_QUERY_VECTORS=on in the server's
    settings) and the model is in the image; else (None, None) and the search runs on keywords and companies. Off by default: the model adds about
    80 MB to each website worker (measured, task #759). The route on the current 2 GB server is one shared int8 model loaded once for all workers
    (task #898, docs/ASK-AI.md task #808); the jobs make the vectors of the pieces meanwhile."""
    if os.environ.get("OWN_QUERY_VECTORS", "off").strip().lower() != "on" or len((question or "").strip()) < 2:
        return None, None
    try:
        from ..ask import ownvec
    except ImportError:
        return None, None
    enc = ownvec.encoder()
    if enc is None:
        return None, None
    return enc.query(question), enc.version


def access_levels(plan: str) -> List[str]:
    """The ai_piece access values a doc plan ('out', 'free', 'gold', 'plat', learn/access.doc_plan) opens: the free sections for everyone, the paid
    ones from Gold up (learn/access.py NEED and RANK). Pure: tested."""
    from .access import NEED, RANK
    return [a for a in ("free", "paid") if RANK.get(plan, 0) >= NEED[a]]


def words_of(question: str) -> List[str]:
    """The question's search words: lower case, letters and digits, no question words, each once. Pure: tested."""
    out: List[str] = []
    for w in re.findall(r"[a-z0-9]+(?:[.&-][a-z0-9]+)*", (question or "").lower()):
        if len(w) > 1 and w not in _STOP and w not in out:
            out.append(w)
    return out[:24]


def or_query(question: str) -> str:
    """A to_tsquery text where any of the question's words matches ('bank | npa | gross'); '' when there is none. Each word is quoted, so no
    character of the question can break the query. Pure: tested."""
    return " | ".join("'" + w.replace("'", "") + "'" for w in words_of(question))


_SAYS = r"(?:collected at source|collection at source|remit\w*|abroad|overseas|foreign (?:travel|tour|education|remittance)|\blrs\b|liberali[sz]ed remittance|tour package)"
# a finance acronym that is also an NSE symbol, with the words that show the question means the acronym (OWN-AI, 22 Dec 2026, AI-CONTENT's PFT-24:
# "TCS on foreign remittance under LRS" is tax collected at source, never Tata Consultancy Services)
ACRONYM_SENSE: Dict[str, "re.Pattern[str]"] = {
    "TCS": re.compile(_SAYS + r"|\btds\b|\bitr\b|income[- ]tax return", re.I),
    "TDS": re.compile(r"deduct\w*|\bat source\b|\bitr\b|form 16|salary|interest income|refund", re.I),
    "STT": re.compile(r"securities transaction|transaction tax|\bper trade\b|delivery|intraday|f&o|options? trade", re.I),
    "GST": re.compile(r"goods and services|\bslabs?\b|\binput (?:tax )?credit|council|collections?|invoice", re.I),
    "NAV": re.compile(r"mutual fund|\bfund\b|\bunits?\b|scheme|\betf\b|net asset", re.I),
    "SIP": re.compile(r"mutual fund|\bfund\b|monthly|instal\w*|systematic|invest(?:ment|ing)? plan", re.I),
}
# words that show a company is meant even when a sense word is there ("TCS's revenue from overseas clients")
_COMPANY_SAYS = re.compile(r"\bq[1-4]\b|quarter|margin|revenue|profit|results?|earnings|share price|\bshares?\b|\bstock\b|dividend|buyback|"
                           r"market cap|valuation|p/e|\bpe ratio|order book|deal wins?|clients?|employees|attrition|guidance|\bceo\b|'s\b", re.I)


def means_the_acronym(symbol: str, question: str) -> bool:
    """True when a symbol that is also a finance acronym (TCS, TDS, STT, GST, NAV, SIP) is meant as the acronym: the question carries that
    acronym's own words and no word about a company. "TCS on foreign remittance under LRS" -> True; "TCS's Q3 margin" -> False. Pure: tested."""
    sense = ACRONYM_SENSE.get((symbol or "").upper())
    q = (question or "").replace("\u2019", "'")
    return bool(sense and sense.search(q) and not _COMPANY_SAYS.search(q))


def symbols_in(question: str, known: Iterable[str]) -> List[str]:
    """The NSE symbols of `known` the question names as a word of its own: written in capitals ('TCS', 'M&M', 'IDEA'), or in any case when the
    symbol is long or not a plain word ('persistent', 'hdfcbank', 'm&m'), so 'a good idea' never reads as Vodafone Idea; never a finance acronym
    the question means as the acronym ("TCS on foreign remittance under LRS", means_the_acronym). Pure: tested."""
    raw = " " + re.sub(r"[^A-Za-z0-9&.-]+", " ", question or "") + " "
    up = raw.upper()
    out = []
    for s in known:
        s = (s or "").upper()
        if not s or f" {s} " not in up:
            continue
        if (f" {s} " in raw or len(s) >= 6 or re.search(r"[^A-Z]", s)) and not means_the_acronym(s, question):
            out.append(s)
    return out


_NAME_SUFFIX = re.compile(r"\s*(?:₹.*|\(.*\)|\b(?:ltd|limited|ltd\.|co|corp|corporation|inc)\.?)\s*$", re.I)
_NAMES: Dict[str, Any] = {"at": 0.0, "names": []}
NAMES_SECONDS = 6 * 3600


def name_keys(name: str) -> List[str]:
    """The ways a question may name a company: its name without "Ltd", "Limited" or the value the page shows after it, lower case, "'s" dropped.
    Pure: tested."""
    n = (name or "").replace("’", "'").replace("&amp;", "&")
    for _ in range(3):
        n = _NAME_SUFFIX.sub("", n).strip(" .,")
    n = " ".join(re.sub(r"'s\b", "", n.lower()).split())
    return [n] if len(n) >= 3 else []


def name_table(pairs: Iterable[Tuple[str, str]]) -> List[Tuple[str, str]]:
    """(name key, symbol) for every company name, plus a name's first word when it is long (5 letters or more) and names one company only
    ('maruti' -> MARUTI, 'persistent' -> PERSISTENT; never 'tata', which names many). Pure: tested."""
    out: Dict[str, set] = {}
    for name, sym in pairs:
        for k in name_keys(name):
            out.setdefault(k, set()).add(sym)
    firsts: Dict[str, set] = {}
    for k, syms in out.items():
        w = k.split()[0]
        if len(w) >= 5 and len(k.split()) > 1:
            firsts.setdefault(w, set()).update(syms)
    for w, syms in firsts.items():
        if len(syms) == 1 and w not in out and w not in _STOP:
            out[w] = syms
    return sorted(((k, s) for k, syms in out.items() if len(syms) == 1 for s in syms), key=lambda x: -len(x[0]))


def names_in(question: str, table: Sequence[Tuple[str, str]]) -> List[str]:
    """The symbols of the companies a question names in words ('How did Maruti do?' -> MARUTI), longest name first, each once. A one-word name
    counts only when the question writes it with a capital ('Maruti', 'DLF'), so 'how do coal prices move' never reads as Coal India. Pure: tested."""
    def flat(text: str) -> str:
        t = re.sub(r"'s\b", "", re.sub(r"[^A-Za-z0-9&'.-]+", " ", (text or "").replace("’", "'")))
        return " " + " ".join(t.replace(".", " ").split()) + " "
    raw = flat(question)
    q = raw.lower()
    out: List[str] = []
    for k, sym in table:
        if f" {k} " not in q or sym in out:
            continue
        if " " not in k:
            i = q.find(f" {k} ")
            if not raw[i + 1].isupper():
                continue
        out.append(sym)
        q = q.replace(f" {k} ", " " + "#" * len(k) + " ")
    return out[:5]


async def company_names(conn: Any) -> List[Tuple[str, str]]:
    """The name table of every company the pieces link to (their profile headings) and every listed company, kept six hours in this process."""
    import time
    if _NAMES["names"] and time.monotonic() - _NAMES["at"] < NAMES_SECONDS:
        return _NAMES["names"]
    pairs: List[Tuple[str, str]] = [(r["heading"], r["sym"]) for r in await conn.fetch(
        "SELECT DISTINCT heading, symbols[1] AS sym FROM ai_piece WHERE section_key IN ('cos', 'prof') AND cardinality(symbols) = 1")]
    try:
        pairs += [(r["name"], r["symbol"]) for r in await conn.fetch("SELECT symbol, name FROM companies WHERE name IS NOT NULL")]
    except Exception:
        pass
    _NAMES.update(at=time.monotonic(), names=name_table(pairs))
    return _NAMES["names"]


_COUNT: Dict[str, Any] = {"at": 0.0, "n": 0}


async def piece_count(conn: Any) -> int:
    """How many pieces the library has (kept an hour in this process), for the words' idf."""
    import time
    if not _COUNT["n"] or time.monotonic() - _COUNT["at"] > 3600:
        _COUNT.update(at=time.monotonic(), n=int(await conn.fetchval("SELECT count(*) FROM ai_piece") or 0))
    return _COUNT["n"]


def idf(n: int, df: int) -> float:
    """BM25's inverse document frequency: a word in few pieces counts for much, one in most pieces for almost nothing. Pure: tested."""
    import math
    return math.log((max(n, df) - df + 0.5) / (df + 0.5) + 1.0)


def fuse(*lists: Sequence[str], k: int = RRF_K) -> List[str]:
    """Reciprocal rank fusion of ranked id lists: an id high on any list, or on several, comes first. Pure: tested."""
    score: Dict[str, float] = {}
    for lst in lists:
        for rank, ref in enumerate(lst):
            score[ref] = score.get(ref, 0.0) + 1.0 / (k + rank + 1)
    return sorted(score, key=lambda r: -score[r])


def spread(refs: Sequence[str], limit: int, per_section: int = MAX_PER_SECTION) -> List[str]:
    """The first `limit` ids, at most `per_section` from one section ('doc:full#cos~3' and 'doc:full#cos~5' share 'doc:full#cos'). A section's
    Quick view and Full report count as one section (task #844: the same risk row in both views took two of six places). Pure: tested."""
    seen: Dict[str, int] = {}
    out: List[str] = []
    for r in refs:
        sec = r.rsplit("~", 1)[0]
        doc, _, rest = sec.partition(":")
        sec = f"{doc}#{rest.split('#', 1)[-1]}" if "#" in rest else sec
        if seen.get(sec, 0) >= per_section:
            continue
        seen[sec] = seen.get(sec, 0) + 1
        out.append(r)
        if len(out) >= limit:
            break
    return out


def link_of(slug: str, view: str, section_key: str) -> str:
    return f"{slug}{'?view=full' if view == 'full' else ''}#{section_key}"


def cite_of(title: str, section: str, heading: str, as_of: Any) -> str:
    """'FinLit Learn: Banks › Risks › 2. Bad loans rising · 17 Dec 2026'. Pure: tested."""
    if isinstance(as_of, str) and as_of:
        try:
            from datetime import datetime
            as_of = datetime.fromisoformat(as_of)
        except ValueError:
            pass
    day = f"{as_of.day} {as_of.strftime('%b %Y')}" if hasattr(as_of, "strftime") else (str(as_of)[:10] if as_of else "")
    where = f"{title} › {section}" + (f" › {heading}" if heading and heading != section else "")
    return f"FinLit Learn: {where}" + (f" · {day}" if day else "")


async def search(conn: Any, question: str, plan: str, doc_ids: Optional[Sequence[str]] = None, limit: int = 6, qv: Any = None,
                 model: Optional[str] = None, symbols: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    levels = access_levels(plan)
    docs = list(doc_ids) if doc_ids else None
    # every query is a fixed text with bound values: $1 the access levels the plan opens, $2 the docs (NULL: every doc)
    args: List[Any] = [levels, docs]
    lists: List[List[str]] = []
    terms = ["'" + w.replace("'", "") + "'" for w in words_of(question)]
    if terms:
        # each word weighted by how rare it is in the library (BM25's idf), so 'change' (in every "What changed") never outweighs 'h-1b'; a
        # piece scores the sum over its words of idf x ts_rank (heading A 1.0, text B 0.4, table rows C 0.2)
        stats = await conn.fetch(
            "SELECT x.term, (SELECT count(*) FROM ai_piece WHERE tsv @@ to_tsquery('english', x.term)) AS df "
            "FROM unnest($1::text[]) x(term) WHERE numnode(to_tsquery('english', x.term)) > 0", terms)
        n = await piece_count(conn)
        kept = [(r["term"], idf(n, r["df"])) for r in stats if r["df"]]
        if kept:
            rows = await conn.fetch(
                "SELECT p.piece_id, sum(t.w * ts_rank(p.tsv, t.q)) AS s FROM ai_piece p "
                "JOIN (SELECT to_tsquery('english', x.term) AS q, x.w FROM unnest($3::text[], $4::float8[]) x(term, w)) t ON p.tsv @@ t.q "
                "WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[])) "
                "GROUP BY p.piece_id ORDER BY s DESC, p.piece_id LIMIT $5",
                *args, [k[0] for k in kept], [k[1] for k in kept], CANDIDATES)
            lists.append([r["piece_id"] for r in rows])
    named = [x.upper() for x in (symbols or [])]
    if not named:
        cands = [w.upper() for w in re.findall(r"[A-Za-z0-9&.-]{2,24}", question or "")]
        if cands:
            have = await conn.fetch("SELECT DISTINCT s FROM ai_piece, unnest(symbols) s WHERE s = ANY($1::text[])", cands)
            named = symbols_in(question, [r["s"] for r in have])
        named += [x for x in names_in(question, await company_names(conn)) if x not in named]
    about: List[str] = []
    if named:
        rows = await conn.fetch(
            "SELECT p.piece_id FROM ai_piece p WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[])) "
            "AND p.symbols && $3::text[] ORDER BY cardinality(p.symbols), p.view DESC, p.piece_id LIMIT $4",
            *args, [s.upper() for s in named], CANDIDATES)
        about = [r["piece_id"] for r in rows]
        lists.append(about)
    if qv is not None and model:
        from ..ask import ownvec
        allowed = [r["piece_id"] for r in await conn.fetch(
            "SELECT p.piece_id FROM ai_piece p WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[]))", *args)]
        if allowed:
            lists.append([ref for ref, _ in await ownvec.search(conn, "learn", qv, model, allowed, top=CANDIDATES)])
    fused = fuse(*lists)
    if about:
        # task #778: a question that names companies reads first the pieces about them, then the rest by score (with 15 deep reports, a
        # company's piece could fall behind other industries' pieces that merely share the question's words)
        mine = set(about)
        fused = [r for r in fused if r in mine] + [r for r in fused if r not in mine]
    picked = spread(fused, limit)
    if not picked:
        return []
    rows = await conn.fetch(
        "SELECT p.piece_id, p.doc_id, p.view, p.section_key, p.heading, p.access, p.as_of, p.text, p.table_rows, p.symbols, d.title, d.slug, "
        "       s.title AS section_title "
        "FROM ai_piece p JOIN doc d ON d.doc_id = p.doc_id "
        "LEFT JOIN doc_section s ON s.doc_id = p.doc_id AND s.view = p.view AND s.section_key = p.section_key AND s.is_current "
        "WHERE p.piece_id = ANY($1::text[])", picked)
    by = {r["piece_id"]: r for r in rows}
    out = []
    for ref in picked:
        r = by.get(ref)
        if r is None:
            continue
        section = r["section_title"] or r["section_key"]
        out.append({"piece": ref, "doc": r["title"], "doc_id": r["doc_id"], "view": r["view"], "access": r["access"], "section": section, "heading": r["heading"],
                    "as_of": r["as_of"].isoformat() if r["as_of"] else None, "text": " ".join((r["text"] or "").split()[:TEXT_WORDS]),
                    "rows": list(r["table_rows"] or [])[:13], "symbols": list(r["symbols"] or []),
                    "cite": cite_of(r["title"], section, r["heading"], r["as_of"]), "link": link_of(r["slug"], r["view"], r["section_key"])})
    return out
