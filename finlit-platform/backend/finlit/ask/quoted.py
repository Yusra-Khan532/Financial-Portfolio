"""Answers from quoted sentences (task #830, docs/finlit-ai/PLAN.md F5 and NO-API.md: "for explain / why / what changed questions that answer
cards do not cover, an answer built from the best pieces' own sentences, each with its source and date, figures checked (B4),
describe-never-advise checks as today").

quoted_for(conn, question, levels) -> a card-like dict ({kind: "quoted", text, pages, sources, subject, shared}) or None.

How it is built, with no model:
  1. The Learn pieces this tier opens that answer the question best (learn/search.py: keywords, companies and, when the website makes them, our
     vectors), at most PIECES.
  2. Every sentence of those pieces scored by the question's own words it holds (each word weighted by how rare it is among the pieces read, and
     the piece's rank); a sentence that reads like advice (service.reads_like_advice), a bare source line, or one too short to stand alone is never
     used.
  3. The best sentences (at most MAX_SENTENCES, at most two of one piece, in the order of their pieces), quoted word for word, each with its
     piece's citation (doc › section › heading · date) as its source chip, and the sections as links.
  4. Given only when the sentences together hold enough of the question's words (COVER of them, and every word that names a company or a doc
     subject); otherwise None and the next rung answers (the written answer, or B7's "what FinLit has on this").
  5. Every figure of the answer is checked against the pieces it was quoted from (ask/figcheck.py, B4); a sentence whose figure is not found is
     left out (it cannot happen for a sentence quoted whole, and the check proves it each time).

Used by POST /api/ask when no model can write (no key at all: after the answer card) and by B7's ladder as its no-model rung."""

from __future__ import annotations

import math
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .cards import content
from .qbank import _LIVE

SKIP = {"gloss", "src", "meth"}      # the terms list, sources and method: not sentences that answer a question
PIECES = 6
MAX_SENTENCES = 5
MIN_WORDS = 6
COVER = 0.6
KIND = "quoted"
LABEL = "Quoted answer: FinLit's Learn docs, word for word, no AI model"
_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9₹(“\"])")
_SOURCE_LINE = re.compile(r"^(?:sources?|data|method|figures?)\b[^.]{0,40}:", re.I)
# a sentence that leans on the one before it ("It trades at ..."), a link line ("Open the HDFC Bank company report") or FinLit's own boilerplate
_LEANS = re.compile(r"^(?:it|its|this|that|these|those|they|their|the second|the first|the table|both|here)\b", re.I)
_BOILER = re.compile(r"^open the\b|^see the\b|^read the\b|\bFinLit (?:describes|does not|shows what)\b|\bnot (?:a recommendation|investment advice)\b", re.I)
# F5's questions: explain / why / what changed (the bank's intent EXP, or these words); never advice, a forecast or a plain figure (cards, B3)
_EXPLAIN = re.compile(r"^\s*(?:why\b|explain\b|describe\b|how (?:does|do|did|would|will|could|can|is|are) .{2,80}\b(?:affect|impact|work|matter|hit|help|hurt|"
                      r"change|drive|influence|make money|earn|grow|fund|price|priced|valued)|what (?:has |have )?changed\b|what (?:drives|caused|causes|explains|"
                      r"is behind|happens|happened|would happen)\b|what are the (?:main |key |biggest )?(?:risks|drivers|reasons|factors|causes)\b)", re.I)


def asks_to_explain(question: str) -> bool:
    """An explain / why / what-changed question, and not one asking for advice. Pure but for the bank's classifier: tested."""
    from .advice import advice_intent
    from .qbank import classify
    if advice_intent(question):
        return False
    if _EXPLAIN.search(question):
        return True
    try:
        return classify(question).intent == "EXP"
    except Exception:
        return False


def section_key(piece_id: str) -> str:
    """'A-I-...--banks#risk~3' -> 'risk'. Pure: tested."""
    return piece_id.split("#", 1)[-1].split("~", 1)[0] if "#" in piece_id else ""


def split_sentences(text: str) -> List[str]:
    """A piece's text as sentences (never cut inside 12.4% or ₹1.2 L Cr). Pure: tested."""
    import html
    return [s.strip() for s in _SPLIT.split(" ".join(html.unescape(text or "").split())) if s.strip()]


def by_doc(pieces: Sequence[Dict[str, Any]]) -> List[List[Dict[str, Any]]]:
    """The pieces grouped by doc, in the order the search ranks each doc first: one answer quotes one document, never a sentence about another
    industry. Pure: tested."""
    groups: Dict[str, List[Dict[str, Any]]] = {}
    for p in pieces:
        groups.setdefault(p.get("doc_id") or "", []).append(p)
    return list(groups.values())


def subject_of(group: Sequence[Dict[str, Any]]) -> frozenset:
    """The words that name a doc's subject: its name (as cards.doc_keys reads it) and the names of the companies its pieces link to. Pure: tested."""
    from .cards import doc_keys
    words = set(doc_keys(group[0].get("doc") or "")) if group else set()
    for p in group:
        for sym in p.get("symbols") or []:
            words |= content(sym)
        h = p.get("heading") or ""
        if p.get("symbols") and "·" in h:            # a company snapshot's heading: "UltraTech Cement · ₹3,55,236 Cr"
            words |= content(h.split("·")[0])
    return frozenset(words)


def cover_of(question: str, chosen: Sequence[Tuple[int, str]]) -> int:
    asked = content(question)
    return len(asked & set().union(*[content(s) for _, s in chosen])) if chosen else 0


def usable(sentence: str) -> bool:
    """A sentence that can stand alone in an answer: long enough, not a source or method line, not advice. Pure: tested."""
    from .service import reads_like_advice
    words = sentence.split()
    return (len(words) >= MIN_WORDS and not _SOURCE_LINE.match(sentence) and not _LEANS.match(sentence) and not _BOILER.search(sentence)
            and not reads_like_advice(sentence) and not sentence.endswith((":", "?")) and sentence.count(" · ") < 2)


def pick(question: str, pieces: Sequence[Dict[str, Any]], subject: frozenset = frozenset()) -> Optional[List[Tuple[int, str]]]:
    """(piece index, sentence) of the answer, or None when the pieces do not hold enough of the question. `subject`: the doc's own name words and
    its companies' words; the doc must be named in the question by one of them, and every sentence must hold a word of the question beyond them
    (the topic, not only the industry's name). Pure: tested."""
    asked = content(question)
    if len(asked) < 2 or (subject and not (asked & subject)):
        return None
    sents: List[Tuple[int, int, str, set]] = []
    df: Dict[str, int] = {}
    for i, p in enumerate(pieces):
        for j, s in enumerate(split_sentences(p.get("text") or "")):
            if not usable(s):
                continue
            w = content(s)
            sents.append((i, j, s, w))
            for x in w & asked:
                df[x] = df.get(x, 0) + 1
    if not sents:
        return None
    n = len(sents)
    weight = {x: math.log(1 + n / (1 + df.get(x, 0))) for x in asked}
    names = {x for p in pieces for sym in (p.get("symbols") or []) for x in content(sym)} & asked
    scored = []
    need = 2 if len(asked) >= 4 else 1
    for i, j, s, w in sents:
        hit = w & asked
        if len(hit) < need or not (hit - subject):
            continue
        score = sum(weight[x] for x in hit) / (1 + 0.15 * i)
        scored.append((score, i, j, s, hit))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    chosen: List[Tuple[int, int, str]] = []
    covered: set = set()
    per: Dict[int, int] = {}
    for score, i, j, s, hit in scored:
        if len(chosen) >= MAX_SENTENCES:
            break
        if per.get(i, 0) >= 2 or not (hit - covered or score >= scored[0][0] * 0.8):
            continue
        chosen.append((i, j, s))
        covered |= hit
        per[i] = per.get(i, 0) + 1
    if not chosen:
        return None
    if len(covered) < COVER * len(asked) or not names <= covered:
        return None
    chosen.sort(key=lambda x: (x[0], x[1]))
    return [(i, s) for i, _, s in chosen]


async def quoted_for(conn: Any, question: str, levels: Sequence[str], qv: Any = None, model: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The quoted answer for an explain / why / what-changed question from the pieces this tier opens, or None (see the module's notes)."""
    from ..learn.search import search
    from . import figcheck
    from .service import reads_like_advice
    q = " ".join((question or "").split())
    if len(q) < 8 or len(q) > 300 or _LIVE.search(q) or not asks_to_explain(q):
        return None
    plan = "plat" if "paid" in levels else "free"
    pieces = await search(conn, q, plan, limit=PIECES * 2, qv=qv, model=model)
    pieces = [p for p in pieces if p.get("access") in levels and section_key(p.get("piece") or "") not in SKIP]
    best = None
    for group in by_doc(pieces)[:3]:              # one answer quotes one document: the doc whose sentences hold most of the question
        got = pick(q, group, subject_of(group))
        if got and (best is None or cover_of(q, got) > cover_of(q, best[1])):
            best = (group, got)
    if best is None:
        return None
    pieces, chosen = best
    lines = ["From FinLit's Learn docs, quoted as written:"]
    reads = []
    pages: List[Dict[str, str]] = []
    for i, s in chosen:
        p = pieces[i]
        lines.append(f"- {s} [{p['cite']}]")
        reads.append(("search_documents", {"query": q}, p.get("text") or ""))
        if p.get("link") and p["link"] not in [x["to"] for x in pages]:
            pages.append({"to": p["link"], "label": f"Learn: {p.get('doc')}"[:60]})
    text = "\n".join(lines)
    fc = figcheck.check(text, reads)
    if fc.get("lines"):                  # a quoted sentence whose figure is not found in its piece: the coverage no longer holds, so no answer
        return None
    if reads_like_advice(text):
        return None
    first = pieces[chosen[0][0]]
    return {"kind": KIND, "text": text, "pages": pages[:4], "sources": ["search_documents"], "shared": True, "label": LABEL,
            "subject": {"kind": "sector" if first.get("doc_id", "").startswith("A-") else "general", "id": (first.get("doc_id") or "")[:80].lower()},
            "figures": {"figures": fc.get("figures", 0), "found": fc.get("found", 0)}, "pieces": [pieces[i]["piece"] for i, _ in chosen]}
