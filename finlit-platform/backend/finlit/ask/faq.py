"""FinLit AI with no model: a member's question matched to a question in FinLit Learn's "Questions people ask" (OWN-AI, after B7's finding of
22 Dec 2026 that matching a question to answer text picks off-subject lines, while Learn's FAQ pairs are explicit question-and-answer pairs).

The member's QUESTION is matched to the FAQ's QUESTION, never to the answer text; the FAQ's answer is then quoted word for word with its cite.
The rules are strict on purpose: a wrong quote is worse than the fuller answer the next rung gives, so most questions match nothing.

  * the same kind of question (why / how much / what / is ...);
  * the member's question points at nothing outside itself ("this stock", "they", "here"), since the FAQ's context is a Learn page;
  * every name and acronym on either side is on the other (an FAQ about Varun Beverages never answers a question that does not name it);
  * the same direction (most / least, rise / fall);
  * at most one content word missing, and only on one side (one or two of the member's extra words, or one acronym, may be in the FAQ's
    own answer instead: "as a share of GDP" for an answer of "2.0% of GDP"); the shared words name a subject, not only a measure ("grew fastest");
  * an FAQ question that leans on its page ("Why did profit fall?") needs the page's subject named by the member;
  * an answer that leans on its page ("This one ...") needs the page's subject named; "should I" questions are never matched (advice);
  * a question for a value ("now", "last month") takes only an answer that gives a figure.

A two-part question ("What is X, and when did it change?") may be answered for its first part, and the reply says which part it answers.

Measured on 22 Dec 2026 (NO-API.md F5b): 9 matches on the 596-question bank, 9 on subject; 3 matches on 470 unseen questions from the site's
own text, on subject; none on the 27-question launch smoke set. Pairs are read from the live Learn sections (doc_section, section_key 'faq',
current, not held, Free access, live docs), about 1,350 pairs and 160 KB, kept in process for FAQ_SECONDS. Pure functions are tested."""
from __future__ import annotations

import asyncio
import html
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.faq")

FAQ_ENV = "ASK_FAQ"              # "off" stops the rung (default on)
FAQ_SECONDS = 1800               # the pairs are read again after this
INTRO = 'From FinLit Learn\'s "Questions people ask" on {title}:'
PART_NOTE = "This answers the first part of your question: {part}"

_PAIR = re.compile(r"<summary>(.*?)</summary>\s*<div>(.*?)</div>", re.S)
_TAG = re.compile(r"<[^>]+>")
_STOP = set("""what which who whom how why when where is are was were the a an of in on for to and or do does did can could should would will
it its this that these those there their they them i me my we our you your be been being has have had by at from with as about into than
then so if not no yes any all some more most much many very just also over under up down out after before between per vs versus now today
latest current recent recently last next year years month months week quarter india indian india's s while because despite still even
although though yet""".split())
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9&'’-]+")
_ACR = re.compile(r"\b[A-Z][A-Z&]{1,6}s?\b")
_PROPER = re.compile(r"(?<!^)(?<![.?!] )\b[A-Z][a-z]{2,}\b")
_KIND = re.compile(r"(why|when|where|who|how (?:much|many|fast|big|large|far|often|long|high|low)|how|what|which|is|are|does|do|did|can|will|has|have"
                   r"|should)\b")
_NUM = re.compile(r"^\d")
_LEANS = re.compile(r"\b(here|this|these|it|its|the company|the sector|the industry|they|them)\b", re.I)
_POINTS = re.compile(r"\b(should i|should we|the stock|this stock|the company|this company|my|the fund|this fund|this deal|the deal|this|these|they|them|their|here|its)\b",
                     re.I)
_POLAR = (("most", "highest", "largest", "biggest", "fastest", "best", "top", "more"),
          ("least", "lowest", "smallest", "slowest", "worst", "fewest", "less"),
          ("rise", "rose", "up", "gain", "grew", "grow", "growing", "increase"),
          ("fall", "fell", "down", "drop", "decline", "lose", "shrink"))
_SPLIT = re.compile(r",?\s+and\s+(?=(?:what|how|when|why|which|who|where|is|are|does|did|can|will)\b)|;\s*|\?\s+(?=[A-Z])", re.I)
_ANSWER_LEANS = re.compile(r"(This|These|Here|It|Its|They|Their)\b")
_VALUE = re.compile(r"\b(last month|last year|this year|today|now|currently|latest|so far|was|were)\b", re.I)


def stem(w: str) -> str:
    w = w.lower().strip("'’")
    for suf in ("ing", "ies", "es", "ed", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)] + ("y" if suf == "ies" else "")
    return w


def words(s: str) -> set:
    return {stem(w) for w in _WORD.findall(s or "") if w.lower() not in _STOP and len(w) > 1}


_GENERIC = {stem(w) for w in """grow grew growth fast fastest big biggest large largest much many rise rose fall fell change changed share price prices
volume profit profits sale sales revenue margin margins company companies stock stocks sector sectors industry industries market markets who high
low higher lower best worst top most least""".split()}


def acronyms(s: str) -> set:
    return {a[:-1].lower() if a.endswith("s") and a[:-1].isupper() else a.lower() for a in _ACR.findall(s or "")}


def names(s: str) -> set:
    return {stem(w) for w in _PROPER.findall((s or "").strip())} - {stem(w) for w in _STOP}


def kind(q: str) -> str:
    m = _KIND.match((q or "").strip().lower())
    k = m.group(1) if m else ""
    if k.startswith("how "):
        return "how-much"
    if k in ("what", "which"):
        return "what"
    if k in ("is", "are", "does", "do", "did", "can", "will", "has", "have", "should"):
        return "yes-no"
    return k


def polar(s: str) -> set:
    w = set(re.findall(r"[a-z]+", (s or "").lower()))
    return {i for i, g in enumerate(_POLAR) if w & set(g)}


def pairs_of(body_html: str) -> List[Tuple[str, str]]:
    """The (question, answer) pairs of one FAQ section's HTML (<details><summary>Q</summary><div>A</div></details>). Pure: tested."""
    out = []
    for q, a in _PAIR.findall(body_html or ""):
        q = " ".join(html.unescape(_TAG.sub("", q)).split())
        a = " ".join(html.unescape(_TAG.sub(" ", a)).split())
        if q.endswith("?") and a:
            out.append((q, a))
    return out


def fits(question: str, faq_q: str, title: str, answer: str = "") -> Optional[Tuple[int, int]]:
    """Whether a Learn FAQ question asks the member's question, by the rules above; a sort key (lower is closer) or None. Pure: tested."""
    q, f = (question or "").strip(), (faq_q or "").strip()
    if not q or not f or _POINTS.search(q):
        return None
    if kind(q) != kind(f) or not kind(q) or polar(q) != polar(f):
        return None
    mine, theirs, page = words(q), words(f), words(title)
    if not names(f) <= mine or not acronyms(f) <= (acronyms(q) | mine):
        return None
    said = words(answer) | acronyms(answer)
    lost = (acronyms(q) - (acronyms(f) | acronyms(title) | theirs | page)) | (names(q) - (theirs | page))
    if len(lost) > 1 or (lost - said):
        return None              # one name or acronym may be in the answer instead ("as a share of GDP": "2.0% of GDP")
    m = {w for w in mine if not _NUM.match(w)}
    t = {w for w in theirs if not _NUM.match(w)}
    if len(m) < 2 or not t:
        return None
    if (_LEANS.search(f) or len(t) <= 2) and not (page & m):
        return None
    miss_m, miss_f = m - t - page, t - m
    in_answer = miss_m & said
    if len(in_answer) <= 2 and not miss_f:
        miss_m = miss_m - in_answer      # the member's extra words the answer itself covers (at most two)
    if len(miss_m) > 1 or len(miss_f) > 1 or (miss_m and miss_f):
        return None
    shared = t & m
    if not (shared - _GENERIC):
        return None
    if len(shared) < 2 and not (len(t) == 1 and t <= m):
        return None
    return (len(miss_m) + len(miss_f), -len(shared))


def parts(question: str) -> List[str]:
    """The question, or its first part alone when it asks two things. Pure: tested."""
    q = (question or "").strip()
    bits = [b.strip(" ?,") for b in _SPLIT.split(q) if b and b.strip(" ?,")]
    if len(bits) > 1:
        return [bits[0][0].upper() + bits[0][1:] + "?"]      # only the first part, so the reply always says which part it answers
    return [q]


def best(question: str, pairs: Sequence[Dict[str, Any]]) -> Optional[Tuple[str, Dict[str, Any]]]:
    """(the part answered, the pair) for the closest fitting FAQ, or None. Pure: tested."""
    for part in parts(question):
        top: Optional[Tuple[Tuple[int, int], Dict[str, Any]]] = None
        for p in pairs:
            k = fits(part, p["q"], p["title"], p["a"])
            if k is not None and _ANSWER_LEANS.match(p["a"]) and not (words(p["title"]) & words(part)):
                k = None                 # "This one ..." leans on its page: only when the member names that page's subject
            if k is not None and (top is None or k < top[0]):
                top = (k, p)
        if top is None:
            continue
        p = top[1]
        if _VALUE.search(part) and not re.search(r"\d", p["a"]):
            continue
        return part, p
    return None


def reply(question: str, part: str, p: Dict[str, Any]) -> Dict[str, Any]:
    """The answer the ladder serves: the FAQ quoted word for word with its cite and page. Pure: tested."""
    from ..learn.search import cite_of, link_of
    cite = cite_of(p["title"], "Questions people ask", p["q"], p.get("as_of"))
    head = [INTRO.format(title=p["title"]), ""]
    if part.strip() != (question or "").strip():
        head = [PART_NOTE.format(part=part), ""] + head
    text = "\n".join(head + [p["q"], p["a"], "", f"Source: {cite}"])
    return {"text": text, "pages": [{"to": link_of(p["slug"], p["view"], "faq"), "label": p["title"]}], "cite": cite, "faq": p["q"]}


def serves() -> bool:
    return (os.environ.get(FAQ_ENV) or "on").strip().lower() != "off"


_cache: Dict[str, Any] = {"at": 0.0, "pairs": []}
_lock = asyncio.Lock()


async def load(pool: Any) -> List[Dict[str, Any]]:
    """The live FAQ pairs, read at most once per FAQ_SECONDS (one reader at a time; the last good list is kept if a read fails)."""
    if _cache["pairs"] and time.monotonic() - _cache["at"] < FAQ_SECONDS:
        return _cache["pairs"]
    async with _lock:
        if _cache["pairs"] and time.monotonic() - _cache["at"] < FAQ_SECONDS:
            return _cache["pairs"]
        try:
            async with pool.acquire() as conn:
                rows = await conn.fetch(
                    "SELECT s.view, s.as_of, s.body_html, d.title, d.slug FROM doc_section s JOIN doc d ON d.doc_id = s.doc_id "
                    "WHERE s.section_key = 'faq' AND s.is_current AND NOT s.held AND s.access = 'free' AND d.status = 'live' "
                    "ORDER BY s.doc_id, s.view")
        except Exception:
            log.warning("ask faq: the Learn FAQ pairs could not be read", exc_info=True)
            _cache["at"] = time.monotonic() - FAQ_SECONDS + 60          # try again in a minute
            return _cache["pairs"]
        out = [{"q": q, "a": a, "title": r["title"], "slug": r["slug"], "view": r["view"], "as_of": r["as_of"]}
               for r in rows for q, a in pairs_of(r["body_html"])]
        _cache.update(at=time.monotonic(), pairs=out)
        return out


async def answer_for(pool: Any, question: str) -> Optional[Dict[str, Any]]:
    """The FAQ answer to this question, or None. Never raises."""
    if not serves() or pool is None:
        return None
    try:
        pairs = await load(pool)
        got = await asyncio.to_thread(best, question, pairs) if pairs else None
        return reply(question, *got) if got else None
    except Exception:
        log.warning("ask faq: the FAQ match failed", exc_info=True)
        return None
