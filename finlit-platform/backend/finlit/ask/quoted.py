"""OWN-AI (docs/finlit-ai/NO-API.md F5; docs/finlit-ai/NO-KEY-READINESS.md W1 and W2): answers from quoted sentences, with no model.

With no model to write, the ladder's data rung listed the first FinLit Learn pieces its search found, whole and often off the question's subject
(measured 22 Dec 2026 on the question bank with every key off: 365 of 549 piece lists held no piece on the question's own words). This builds
the answer from FinLit's own sentences instead:

  1. Only pieces on the question's subject: a piece (its document, heading and text) must carry at least half of the question's own words.
  2. In those pieces, the sentences that carry the question's words, best first. A sentence that only restates the section's heading, a table
     fragment, a question, or a sentence too short or too long to stand alone is not used. A "Questions people ask" answer that follows its own
     question is used when that question matches.
  3. At most MAX_SENTENCES sentences, at most PER_PIECE from one piece, each quoted word for word (so every figure is the source's own) with
     its source, date and link; every sentence passes the advice check (service.reads_like_advice) or is left out.
  4. Nothing on the subject: None, and the ladder goes on (the piece list or "what FinLit has on this"). Nothing is padded or worked out.

Pure functions; the ladder (ask/ladder.no_model) calls `compose` with the pieces it read."""
from __future__ import annotations

import html
import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

INTRO = ("From FinLit's own documents, in their own words (each sentence is quoted with its source and date; no AI model wrote this "
         "answer):")
MAX_SENTENCES = 4
PER_PIECE = 2
MIN_WORDS, MAX_WORDS = 7, 70
_WORD = re.compile(r"[a-z][a-z0-9&-]{3,}")
_TOKEN = re.compile(r"[a-z][a-z0-9&'-]*")
# The ladder's common words (ladder._COMMON) and a few more that carry no subject on their own.
_COMMON = {"what", "which", "when", "where", "does", "about", "with", "from", "that", "this", "have", "will", "there", "their", "much", "many",
           "company", "companies", "india", "indian", "today", "latest", "outlook", "explain", "tell", "work", "works", "mean", "means", "they",
           "them", "your", "should", "would", "could", "into", "over", "under", "more", "most", "less", "than", "been", "were", "every",
           "each", "some", "make", "made", "doing", "done", "show", "step", "steps", "simple", "simply", "between", "versus", "compare",
           "compared", "against", "change", "changed", "changes", "right", "after", "before", "next", "last", "year", "years", "now", "current"}
# Lines every report carries that say nothing about a question (the advice note, a link to a company report, a table's lead-in).
_BOILER = re.compile(r"^short answers (to|about)\b|makes no call|not a recommendation|investment advice|^open the |company report \.?$|^see the |^source:|^sources?:", re.I)
_GLOSSARY = re.compile(r"terms used|glossary|definitions", re.I)
_NEVER = re.compile(r"which plan has it|sources and dates|method and sources", re.I)      # sections about the site or the method
_DEFINE = re.compile(r"^\s*(what (is|are) (an? |the )?\S+( \S+)?\??$|define|meaning of|what does \S+( \S+)? mean)", re.I)
# The question's named subjects: acronyms (SEC, UK, GDP, NRIs, F&O) and proper names (Nestle, Fed, Vietnam). An acronym is the subject
# itself, so a sentence must carry every one; of the proper names, at least one. Four-letter words alone would drop "SEC" and "UK".
_ACRONYM = re.compile(r"\b([A-Z][A-Z0-9&]{1,6})(?:s|'s)?\b")
_PROPER = re.compile(r"(?<![.?!]\s)(?<!^)\b([A-Z][a-z][A-Za-z&-]{2,})\b")
_NOT_NAMES = {"What", "Which", "When", "Where", "Why", "How", "Who", "Is", "Are", "Does", "Do", "Did", "Can", "Should", "Will", "Would", "The",
              "India", "Indian", "Indians", "And", "Or", "In", "On", "For"}
# A question about "this company", "the bank" or the member's own holdings has its subject on the page or in the member's data, not in
# its words: quoted sentences from other documents would answer another subject.
_DEICTIC = re.compile(r"\b(this|that|the|these) (company|company's|stock|stock's|share|bank|bank's|fund|fund's|firm|business|two funds)\b|"
                      r"\b(my|mine|i|i'm|me)\b", re.I)
_SPLIT = re.compile(r"(?<=[.?!])\s+(?=[A-Z0-9₹\"'(])")


def words_of(question: str) -> List[str]:
    """The question's own words (four letters or more, not common), each once, in order. Pure: tested."""
    seen: List[str] = []
    for w in _WORD.findall((question or "").lower()):
        w = w.strip("-")
        if w and w not in _COMMON and w not in seen:
            seen.append(w)
    return seen


def anchors_of(question: str) -> Tuple[List[str], List[str]]:
    """The question's acronyms (each must be carried) and proper names (one must be). Pure: tested."""
    q = question or ""
    acr = [a for a in dict.fromkeys(_ACRONYM.findall(q)) if a not in ("I",) and len(a) >= 2]
    names = [n for n in dict.fromkeys(_PROPER.findall(q)) if n not in _NOT_NAMES and n.upper() not in acr]
    return acr, names


def _carries(acr: Sequence[str], names: Sequence[str], text: str) -> bool:
    """Whether a text carries every acronym (as written) and at least one proper name (a name's first five letters). Pure."""
    for a in acr:
        if not re.search(r"(?<![A-Za-z])" + re.escape(a) + r"(?![a-z])", text):
            return False
    if names and not any(re.search(r"\b" + re.escape(n[:5]), text, re.I) for n in names):
        return False
    return True


def _stem(w: str) -> str:
    """A word's stem for matching: inflections set aside (margins/margin, falling/fall, rates/rate). Pure."""
    for suf in ("ings", "ing", "ies", "ied", "es", "ed", "s", "ly"):
        if len(w) - len(suf) >= 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def _hits(words: Sequence[str], text: str) -> int:
    """How many of the question's words a text carries (by stem, at a word's start). Pure."""
    toks = {_stem(t) for t in _TOKEN.findall((text or "").lower())}
    pre = {t[:6] for t in toks if len(t) >= 6}
    n = 0
    for w in words:
        s = _stem(w)
        if s in toks or (len(s) >= 6 and s[:6] in pre):
            n += 1
    return n


def need_of(words: Sequence[str]) -> int:
    """How many of the question's words a sentence must carry: three in five, rounded up, and at least two when the question has two or more
    (one shared word, "ratio" or "result", is not the subject). Pure: tested."""
    n = len(words)
    return 1 if n <= 1 else max(2, -(-3 * n // 5))


def sentences_of(text: str) -> List[str]:
    """A piece's text as sentences, its markup and entities undone. Pure: tested."""
    t = html.unescape(re.sub(r"<[^>]+>", " ", str(text or "")))
    t = re.sub(r"\s+", " ", t).strip()
    return [s.strip() for s in _SPLIT.split(t) if s.strip()]


def _standalone(s: str, lead: str) -> bool:
    """A sentence that reads on its own: a whole sentence, not a heading restated, not a table fragment, not a question. Pure."""
    n = len(s.split())
    if n < MIN_WORDS or n > MAX_WORDS or not s.endswith((".", "%)", ")")) or s.endswith("?"):
        return False
    if s.count(" · ") >= 1 or s.count("|") >= 2 or s.lower().startswith(lead.lower()) and n <= len(lead.split()) + 3:
        return False
    if _BOILER.search(s):
        return False
    return True


def pick(question: str, pieces: Sequence[Dict[str, Any]]) -> List[Tuple[str, Dict[str, Any]]]:
    """The quoted sentences for a question, best first, each with its piece. Empty when no piece is on the question's subject. Pure: tested."""
    from .service import reads_like_advice
    words = words_of(question)
    if not words or _DEICTIC.search(question or ""):
        return []
    need = need_of(words)
    acr, names = anchors_of(question)
    define = bool(_DEFINE.search(question or ""))
    scored: List[Tuple[float, int, int, str, Dict[str, Any]]] = []
    for pi, p in enumerate(pieces):
        if not isinstance(p, dict) or not str(p.get("text") or "").strip():
            continue
        title = f"{p.get('doc') or ''} {p.get('section') or ''} {p.get('heading') or ''}"
        where = f"{p.get('section') or ''} {p.get('heading') or ''}"
        if (_GLOSSARY.search(where) and not define) or _NEVER.search(where):
            continue                                                       # a list of terms answers only a "what is" question
        if _hits(words, f"{title} {p.get('text')}") < need:
            continue                                                       # the piece is not on the question's subject
        title_hits = _hits(words, title)
        lead = f"{p.get('doc') or ''}, {p.get('section') or ''}: {p.get('heading') or ''}."
        sents = sentences_of(str(p["text"]))
        for si, s in enumerate(sents):
            if not _standalone(s, lead) or reads_like_advice(s) or not _carries(acr, names, f"{s} {title}"):
                continue
            h = _hits(words, s)
            prev_q = si > 0 and sents[si - 1].endswith("?") and _hits(words, sents[si - 1]) >= need
            # the sentence carries the subject itself (half of the question's words), or answers a matching question of a "Questions
            # people ask" list, or carries all but one of them with at least two and its heading carries one more
            if not (h >= need or (prev_q and h >= 1) or (h >= 2 and h >= need - 1 and title_hits >= need)):
                continue
            score = h + 0.5 * title_hits + (1.5 if prev_q else 0.0) - 0.05 * pi
            scored.append((score, pi, si, s, p))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    out: List[Tuple[str, Dict[str, Any]]] = []
    per: Dict[int, int] = {}
    seen: set = set()
    for _, pi, _, s, p in scored:
        key = s.lower()[:80]
        if per.get(pi, 0) >= PER_PIECE or key in seen:
            continue
        per[pi] = per.get(pi, 0) + 1
        seen.add(key)
        out.append((s, p))
        if len(out) >= MAX_SENTENCES:
            break
    return out


def pieces_of(reads: Sequence[Tuple[str, Dict[str, Any], Any]]) -> List[Dict[str, Any]]:
    """The FinLit Learn pieces inside an answer's reads (search_documents' "learn" list), in the search's order. Pure: tested."""
    from .ladder import _env
    out: List[Dict[str, Any]] = []
    for name, _args, text in reads:
        env = _env(text) if name == "search_documents" else None
        data = env.get("data") if isinstance(env, dict) else None
        if isinstance(data, dict) and isinstance(data.get("learn"), list):
            out += [p for p in data["learn"] if isinstance(p, dict)]
    return out


def cite_of(p: Dict[str, Any]) -> str:
    cite = str(p.get("cite") or " · ".join(str(x) for x in (p.get("doc"), p.get("heading"), p.get("as_of")) if x))
    link = str(p.get("link") or "")
    return cite + (f", finlitventures.com{link}" if link.startswith("/") else "")


def compose(question: str, pieces: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The quoted answer: {"text", "pieces"} (the pieces quoted, in order), or None when nothing on the question's subject was found. Pure."""
    got = pick(question, pieces)
    if not got:
        return None
    lines = [INTRO, ""]
    used: List[Dict[str, Any]] = []
    for s, p in got:
        lines.append(f"- \u201c{s}\u201d ({cite_of(p)})")
        if p not in used:
            used.append(p)
    return {"text": "\n".join(lines), "pieces": used}
