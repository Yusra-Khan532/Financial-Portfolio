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

The Knowledge Centre documents (family K) are not in this shared ranking unless the docs given name them: go_deeper(question) lists them apart,
under the answer, matched only on each page's own title, search words and FAQ questions, so no first place of today's pages ever changes (the
coordinator, 27 Dec 2026, after KC-PLAN measured that no weighting of the shared ranking kept the concept docs' answers first).
"""
from __future__ import annotations

import os
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

RRF_K = 60
CANDIDATES = 60
MAX_PER_SECTION = 2
TEXT_WORDS = 260
# the shared ranking leaves out the Knowledge Centre documents unless the docs given name them ($2 is the docs given; NULL: every doc)
NO_K = "AND ($2::text[] IS NOT NULL OR p.doc_id !~ '^K[0-9]{3}$') "
GO_DEEPER_MAX = 3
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


def symbols_in(question: str, known: Iterable[str]) -> List[str]:
    """The NSE symbols of `known` the question names as a word of its own: written in capitals ('TCS', 'M&M', 'IDEA'), or in any case when the
    symbol is long or not a plain word ('persistent', 'hdfcbank', 'm&m'), so 'a good idea' never reads as Vodafone Idea. Pure: tested."""
    raw = " " + re.sub(r"[^A-Za-z0-9&.-]+", " ", question or "") + " "
    up = raw.upper()
    out = []
    for s in known:
        s = (s or "").upper()
        if not s or f" {s} " not in up:
            continue
        if f" {s} " in raw or len(s) >= 6 or re.search(r"[^A-Z]", s):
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
        # K documents leave the shared ranking (NO_K), so they leave its word weights too: a word common in the Knowledge Centre ("option" in
        # "growth option") must not lose weight for the pieces still ranked (B94's options question, found by KC-1, 27 Dec 2026)
        _COUNT.update(at=time.monotonic(), n=int(await conn.fetchval("SELECT count(*) FROM ai_piece WHERE doc_id !~ '^K[0-9]{3}$'") or 0))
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


VISITOR_LEAD = 2  # a full-access read keeps a visitor's best this many pieces first
GENUINE_PAID = 0.75  # a Full report piece whose doc, section and heading hold this share of the question's words still leads a full-access read
FAQ_LEAD = 0.6     # a documented question this alike to the one asked (shared words over all words of both) leads the answer


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w


def asked_alike(question: str, heading: str) -> float:
    """How alike a documented question is to the one asked: the words both hold over the words either holds (plural or not); 1.0 when it is
    the question asked. Pure: tested."""
    q = {_stem(w) for w in words_of(question)}
    h = {_stem(w) for w in words_of(heading)}
    return len(q & h) / len(q | h) if q and h else 0.0


def asked_cover(question: str, title: str) -> float:
    """The share of the question's search words a title holds (plural or not). Pure: tested."""
    q = {_stem(w) for w in words_of(question)}
    t = {_stem(w) for w in words_of(title)}
    return len(q & t) / len(q) if q else 0.0


def is_asked(question: str, heading: str) -> bool:
    """A documented question that is the one asked, or nearly: alike by FAQ_LEAD with three words shared at least (never "latest quarter" alone).
    The rule _asked_faq_first leads by; FinLit AI's no-key answer leads such a FAQ's answer with its question (ask/ladder.piece_text). Pure: tested."""
    shared = {_stem(w) for w in words_of(question)} & {_stem(w) for w in words_of(heading)}
    return bool(question and heading) and asked_alike(question, heading) >= FAQ_LEAD and len(shared) >= 3


async def _asked_faq_first(conn: Any, question: str, fused: List[str]) -> List[str]:
    """The documented questions ("Questions people ask") among the candidates that are the question asked, or nearly (FAQ_LEAD), lead in that
    order, the first one's doc's next best piece after them; the rest keep their places. Whatever the plan opens, so a full-access read never buries the piece written for exactly this question
    (#873, 23 Dec 2026)."""
    if not fused:
        return fused
    rows = await conn.fetch("SELECT piece_id, heading FROM ai_piece WHERE piece_id = ANY($1::text[]) AND section_key = 'faq'", fused[:CANDIDATES * 2])
    alike = sorted(((asked_alike(question, r["heading"] or ""), r["piece_id"]) for r in rows), key=lambda x: (-x[0], fused.index(x[1])))
    heads = {r["piece_id"]: r["heading"] or "" for r in rows}
    shared = {ref: len({_stem(w) for w in words_of(question)} & {_stem(w) for w in words_of(heads[ref])}) for _, ref in alike}
    first = [ref for a, ref in alike if a >= FAQ_LEAD and shared[ref] >= 3]      # three words at least: never "latest quarter" alone
    if not first:
        return fused
    # the doc written for the question asked comes next: its best other piece follows its question ("How can I buy government bonds through
    # RBI Retail Direct?" is followed by the doc's Retail Direct section with the steps)
    def doc_of(ref: str) -> str:          # 'B43#faq~2' (an economy doc) and 'A-I-...:full#cos~3' (an industry doc's view) alike
        return ref.split("#", 1)[0].split(":", 1)[0]
    same = next((r for r in fused if r not in first and doc_of(r) == doc_of(first[0])), None)
    first += [same] if same else []
    return first + [r for r in fused if r not in first]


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
            "SELECT x.term, (SELECT count(*) FROM ai_piece p WHERE p.tsv @@ to_tsquery('english', x.term) "
            "AND ($2::text[] IS NOT NULL OR p.doc_id !~ '^K[0-9]{3}$')) AS df "
            "FROM unnest($1::text[]) x(term) WHERE numnode(to_tsquery('english', x.term)) > 0", terms, docs)
        n = await piece_count(conn)
        kept = [(r["term"], idf(n, r["df"])) for r in stats if r["df"]]
        if kept:
            rows = await conn.fetch(
                "SELECT p.piece_id, sum(t.w * ts_rank(p.tsv, t.q)) AS s FROM ai_piece p "
                "JOIN (SELECT to_tsquery('english', x.term) AS q, x.w FROM unnest($3::text[], $4::float8[]) x(term, w)) t ON p.tsv @@ t.q "
                "WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[])) " + NO_K +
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
            "SELECT p.piece_id FROM ai_piece p WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[])) " + NO_K +
            "AND p.symbols && $3::text[] ORDER BY cardinality(p.symbols), p.view DESC, p.piece_id LIMIT $4",
            *args, [s.upper() for s in named], CANDIDATES)
        about = [r["piece_id"] for r in rows]
        lists.append(about)
    if qv is not None and model:
        from ..ask import ownvec
        allowed = [r["piece_id"] for r in await conn.fetch(
            "SELECT p.piece_id FROM ai_piece p WHERE p.access = ANY($1::text[]) AND ($2::text[] IS NULL OR p.doc_id = ANY($2::text[])) " + NO_K, *args)]
        if allowed:
            lists.append([ref for ref, _ in await ownvec.search(conn, "learn", qv, model, allowed, top=CANDIDATES)])
    fused = fuse(*lists)
    if about:
        # task #778: a question that names companies reads first the pieces about them, then the rest by score (with 15 deep reports, a
        # company's piece could fall behind other industries' pieces that merely share the question's words)
        mine = set(about)
        fused = [r for r in fused if r in mine] + [r for r in fused if r not in mine]
    if "paid" in levels and "free" in levels:
        # a full-access read only adds to what a visitor reads: the visitor's best pieces keep the lead and the Full report's follow (#873,
        # 23 Dec 2026: for a Gold reader, Diversified Retail's paid sections buried the Retail Direct FAQ, Realty's policy section the neutral-rate
        # FAQ, and a REIT's "tenant exits" the exit-load answer; a Gold reader got a worse answer than a visitor)
        # (keywords and companies: the vector list is searched once, above, over everything this plan opens)
        free = [p["piece"] for p in await search(conn, question, "free", doc_ids, VISITOR_LEAD, None, None, symbols)]
        # ... unless a Full report piece is the genuine match: about the company the question names, or titled for it (its doc, section and
        # heading alike to the question, GENUINE_PAID): "How did TCS do?" -> TCS's snapshot; "tenant exit risks for REITs" -> REITs › Tenant exits
        mine = set(about)
        rows = await conn.fetch(
            "SELECT p.piece_id, d.title, coalesce(s.title, p.section_key) AS section, p.heading FROM ai_piece p JOIN doc d ON d.doc_id = p.doc_id "
            "LEFT JOIN doc_section s ON s.doc_id = p.doc_id AND s.view = p.view AND s.section_key = p.section_key AND s.is_current "
            "WHERE p.piece_id = ANY($1::text[]) AND p.access = 'paid'", fused[:20])
        titled = {r["piece_id"]: asked_cover(question, f"{r['title']} {r['section']} {r['heading'] or ''}") for r in rows}
        genuine = [r for r in fused[:20] if r not in free and (r in mine and r in titled or titled.get(r, 0.0) >= GENUINE_PAID)][:VISITOR_LEAD]
        free = genuine + [r for r in free if r not in genuine]
        fused = free + [r for r in fused if r not in free]
    fused = await _asked_faq_first(conn, question, fused)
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


# ------------------------------------------------------------------------------------------------ "Go deeper": the Knowledge Centre, apart
# The words a question asks with, never its subject: they never make a page match ("What does X mean?" is about X, not about meaning).
QUESTION_WORDS = {
    "mean", "means", "meaning", "happen", "happens", "happened", "reliable", "get", "gets", "getting", "good", "bad", "work", "works", "explain",
    "explained", "simple", "example", "should", "can", "could", "would", "will", "now", "current", "currently", "latest", "really", "still",
    "best", "better", "worse", "compare", "compared", "comparison", "difference", "different", "between", "same", "like", "use", "used", "make",
    "makes", "need", "needs", "if", "we", "our", "us", "one", "keep", "hearing", "go", "going", "done", "doing", "changed", "change", "changes",
    "new", "today", "way", "ways", "kind", "type", "types", "usually", "behave", "look", "see", "know", "take", "give", "matter", "matters",
    "important", "so", "than", "then", "more", "most", "less", "out", "up", "into", "over", "all", "any", "some", "every",
    "each", "only", "just", "also", "very", "far", "think", "read", "given", "affect", "affects", "impact", "worth", "right",
    "wrong", "help", "helps", "real", "true", "kya", "hai", "ka", "ki", "ke", "se"}
GO_DEEPER_ALIKE = 0.6     # a page's own FAQ question this alike to the one asked (FAQ_LEAD's measure) is the question asked
GO_DEEPER_COVER = 0.6     # a page's title or search word, held whole in the question, covers at least this share of its subject words (0.5 let
                          # "mutual funds" answer "Which mutual funds hold the most of this stock?"; KC-PLAN's reader, 27 Dec 2026)


def subject_words(text: str) -> set:
    """The words a question or a page's line is about: its search words less the question words, plural or not, a hyphenated word counted as
    its parts ("debt-to-GDP" meets "debt to GDP"; KC-2, 27 Dec 2026). "not", "no", "before" and "after" stay: they change what is asked.
    Pure: tested."""
    out = set()
    for w in words_of(text):
        for part in (w.split("-") if "-" in w else [w]):
            if len(part) > 1 and part not in QUESTION_WORDS and part not in _STOP:
                out.add(_stem(part))
    return out


def deeper_closeness(question: str, lines: Sequence[str]) -> float:
    """How close the question is to the nearest of a page's own lines (subject words, shared over joined): the tie-break between pages that
    match equally, so the page whose own line is the question comes first ("What is an index fund?" lists K057; KC-1, 27 Dec 2026). Pure."""
    qs = subject_words(question)
    best = 0.0
    for line in lines:
        ls = subject_words(line)
        if qs and ls:
            best = max(best, len(qs & ls) / len(qs | ls))
    return best


def deeper_match(question: str, title: str, synonyms: Sequence[str], faqs: Sequence[str]) -> Optional[Tuple[float, str]]:
    """How one Knowledge Centre page answers a question on its own lines, or None. A FAQ question of the page matches when it is the question
    asked (alike by GO_DEEPER_ALIKE) or holds every subject word of it (two at least); the title or a search word matches when all its subject
    words are in the question and they cover GO_DEEPER_COVER of the question's. Returns (score, the page's line that matched): the FAQ
    question itself, or '' for a title or search word. Nothing loose: "put-call ratio" never meets a page that only says "ratio". Pure: tested."""
    qs = subject_words(question)
    if not qs:
        return None
    best: Optional[Tuple[float, str]] = None
    for f in faqs:
        fs = subject_words(f)
        a = asked_alike(question, f)
        if fs and (a >= GO_DEEPER_ALIKE or (len(qs) >= 2 and qs <= fs)):
            sc = max(a, len(qs & fs) / len(qs))
            if best is None or sc > best[0]:
                best = (sc, f)
    for line in [title, *synonyms]:
        ls = subject_words(line)
        if ls and ls <= qs and len(ls) / len(qs) >= GO_DEEPER_COVER:
            sc = len(ls) / len(qs)
            if best is None or sc > best[0]:
                best = (sc, "")
    return best


_LINES: Dict[Any, List[Dict[str, Any]]] = {}


def _knowledge_lines() -> List[Dict[str, Any]]:
    """The written Knowledge Centre documents' own lines: id, title, path, as-of date, search words and FAQ questions (no answer text). Read
    again only when a file or the doc list changes (their names, sizes and times are the key)."""
    from . import knowledge
    files = knowledge.files()
    key = tuple((k, p.stat().st_mtime_ns, p.stat().st_size) for k, p in files.items()) + (
        (knowledge.LIST.stat().st_mtime_ns,) if knowledge.LIST.exists() else ())
    if key in _LINES:
        return _LINES[key]
    reg = {r["doc_id"]: r for r in knowledge.registry()}
    out = []
    for doc_id in knowledge.files():
        d = knowledge.load(doc_id) or {}
        r = reg.get(doc_id) or {}
        out.append({"doc_id": doc_id, "title": d.get("title") or r.get("title") or doc_id, "path": d.get("path") or r.get("path") or "",
                    "as_of": d.get("as_of"), "synonyms": [x.strip() for x in (r.get("synonyms") or "").split(";") if x.strip()],
                    "faqs": [q.get("q") or "" for q in d.get("questions") or [] if q.get("q")]})
    _LINES.clear()
    _LINES[key] = out
    return out


def go_deeper(question: str, shown: Iterable[str] = (), pages: Optional[Sequence[Dict[str, Any]]] = None,
              limit: int = GO_DEEPER_MAX) -> List[Dict[str, Any]]:
    """The "Go deeper" list under an answer: at most `limit` Knowledge Centre pages that answer the question on their own title, search words or
    FAQ questions (deeper_match), best first, none already among the docs shown above (`shown`, doc ids). Each line holds the page's title, its
    matching FAQ question when one matched, its as-of date and the link (the FAQ section when a question matched): never answer text, so a
    plan that cannot open a page's locked sections reads nothing of them here. Pure given `pages`: tested."""
    seen = set(shown)
    hits = []
    for p in (pages if pages is not None else _knowledge_lines()):
        if p["doc_id"] in seen:
            continue
        m = deeper_match(question, p["title"], p.get("synonyms") or [], p.get("faqs") or [])
        if m:
            close = deeper_closeness(question, [p["title"], *(p.get("synonyms") or []), *(p.get("faqs") or [])])
            hits.append((-m[0], -close, p["doc_id"], p, m[1]))
    hits.sort(key=lambda h: (h[0], h[1], h[2]))
    return [{"doc_id": p["doc_id"], "title": p["title"], "question": q or None, "as_of": p.get("as_of"),
             "link": f"{p['path']}#{'faq' if q else 'summary'}"} for _, _, _, p, q in hits[:limit]]
