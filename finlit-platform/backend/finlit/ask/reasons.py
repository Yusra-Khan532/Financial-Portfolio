"""The company's own stated reasons for one quarter's change (ANSWER-FORMAT's request, 27 Dec 2026; OWN-AI): whole sentences, word for word
from the company's own results filing, investor presentation or call transcript, each with its document, filed date, page and link, and on a
transcript the speaker.

`reasons(pool_or_store, sym, quarter_end_iso, topics)` gives at most 4, best first:
[{"text", "kind", "filed", "page", "link", "speaker"?, "topic"}]. Topics: "sales", "costs", "operating profit", "other income", "bad loans".

The rules it holds (ANSWER-FORMAT's):
- the whole sentence, word for word as on that page (only runs of spaces and line breaks are made one space);
- from a document filed within 100 days after the quarter's end;
- about this quarter: never guidance ("will", "expect", "going forward", "outlook"), never a sentence that names only another quarter or year;
- a stated reason: the sentence names the topic and a cause ("due to", "driven by", "on account of", ...);
- on a transcript, management's words only: the speaker is read from the page ("Name:" or "Name - Designation:") and must be one of the
  call's management (a designation such as CEO, CFO, MD, Director, or a name the call lists under its management); an analyst's question
  or words, the moderator's, and a sentence whose speaker can't be told are left out;
- no trading call, 8 to 45 words, a link that starts with https://.

Reads only doc_passages (document_pages' text, kept per page); nothing is fetched. Never raises: a fault gives []. `pick` is pure: tested
(tests/test_reasons_own.py)."""

from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.reasons")

WINDOW_DAYS = 100
MOST = 4
MIN_WORDS, MAX_WORDS = 8, 45
ROWS = 1500                        # passages read at most for one company's quarter (three documents of 40 pages are about 150)
KINDS = ("Results filing", "Call transcript", "Investor presentation", "Press release")
KIND_RANK = {"Results filing": 0, "Press release": 0, "Investor presentation": 1, "Call transcript": 2}

TOPICS: Dict[str, "re.Pattern[str]"] = {
    "sales": re.compile(r"\b(?:revenues?|sales|turnover|top[- ]?line|volumes?|realisations?|realizations?|income from operations)\b", re.I),
    "costs": re.compile(r"\b(?:costs?|expenses?|expenditure|raw material|input prices?|employee benefit|freight|power and fuel|commodity prices)\b", re.I),
    "operating profit": re.compile(r"\b(?:ebitda|operating (?:profit|margins?|income)|ebit|margins?|pbit)\b", re.I),
    "other income": re.compile(r"\b(?:other income|treasury (?:income|gains?)|interest income|dividend income)\b", re.I),
    "bad loans": re.compile(r"\b(?:npas?|gross npa|net npa|non[- ]performing|slippages?|provisions?|credit costs?|stressed assets?|write[- ]?offs?)\b",
                            re.I),
}
CAUSE = re.compile(r"\b(?:due to|driven by|on account of|because of|owing to|led by|attributable to|attributed to|as a result of|resulting from"
                   r"|on the back of|supported by|aided by|offset by|impacted by|affected by|primarily from|mainly from|largely from|thanks to)\b", re.I)
GUIDANCE = re.compile(r"\b(?:will|would|shall|expects?|expected|expecting|anticipat\w*|guidance|outlook|going forward|next (?:quarter|year)"
                      r"|coming (?:quarters?|years?)|targets?|aims?|plans? to|hopes?|should)\b", re.I)
CALL = re.compile(r"\b(?:buy|sell|accumulate|book profits?)\b[^.;]{0,60}\b(?:now|target|stop[- ]?loss)\b|\btarget price\b|\bmulti-?bagger\b"
                  r"|\bstrong (?:buy|sell)\b", re.I)
_SENT = re.compile(r"(?<!\bRs\.)(?<!\bNo\.)(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\bvs\.)(?<!\bLtd\.)(?<!\bCo\.)(?<!\be\.g\.)(?<!\bi\.e\.)"
                   r"(?<!\b[A-Z]\.)(?<=[.!?])\s+(?=[A-Z\"'(₹])")
_PERIOD = re.compile(r"\b(?:q([1-4])\s?fy\s?'?(\d{2,4})|([1-4])q\s?fy\s?'?(\d{2,4})|fy\s?'?(\d{2,4})|(?:h[12]\s?fy\s?'?(\d{2,4}))|(20\d{2}))\b", re.I)
DESIGNATION = re.compile(r"\b(?:ceo|cfo|coo|md|managing director|whole[- ]time director|executive director|director|chairman|chairperson"
                         r"|chief \w+ officer|president|head|vice president|group cfo|company secretary|founder|promoter)\b", re.I)
_SPEAKER = re.compile(r"^ {0,8}([A-Z][A-Za-z.' ]{1,40}?)(?: {0,3}[-–—,] {0,3}([A-Za-z &,./()'-]{2,80}?))? {0,3}: ")     # plain spaces, bounded (CodeQL)
_NOT_MGMT = re.compile(r"\b(?:moderator|operator|analyst|participant|investor|question)\b", re.I)


def quarter_labels(quarter_end: date) -> Tuple[int, int, int]:
    """(fiscal quarter 1-4, fiscal year as in "FY27" -> 2027, calendar year) of an Indian quarter ending on quarter_end. Pure: tested."""
    fq = {6: 1, 9: 2, 12: 3, 3: 4}.get(quarter_end.month, (quarter_end.month - 4) // 3 % 4 + 1)
    fy = quarter_end.year + (1 if quarter_end.month >= 4 else 0)
    return fq, fy, quarter_end.year


def _year(y: str) -> int:
    n = int(y)
    return n + 2000 if n < 100 else n


def about_this_quarter(sentence: str, quarter_end: date) -> bool:
    """False when the sentence names a period and none of the periods it names is this quarter (or its fiscal year, or its calendar year):
    a sentence only about an earlier year is not this quarter's reason. A sentence naming no period is taken as the document's own. Pure."""
    fq, fy, cy = quarter_labels(quarter_end)
    named = list(_PERIOD.finditer(sentence))
    if not named:
        return True
    for m in named:
        q1, y1, q2, y2, y3, y4, y5 = m.groups()
        if (q1 and int(q1) == fq and _year(y1) == fy) or (q2 and int(q2) == fq and _year(y2) == fy) or (y3 and _year(y3) == fy) \
                or (y4 and _year(y4) == fy) or (y5 and int(y5) in (cy, fy)):
            return True
    return False


def sentences(text: str) -> List[str]:
    """A page's sentences, each with its spaces and line breaks made single spaces (the words as on the page). A short line with no closing
    mark before a line that starts with a capital is a heading, never part of the sentence after it. Pure: tested."""
    lines = [l for l in str(text or "").split("\n")]
    blocks: List[List[str]] = [[]]
    for i, line in enumerate(lines):
        t = line.strip()
        blocks[-1].append(t)
        nxt = next((x.strip() for x in lines[i + 1:] if x.strip()), "")
        if t and len(t.split()) <= 8 and not re.search(r"[.,;:!?\-–]$", t) and nxt[:1].isupper():
            blocks.append([])
    out: List[str] = []
    for b in blocks:
        flat = " ".join(" ".join(b).split())
        out += [s.strip() for s in _SENT.split(flat) if s.strip()]
    return out


def management(first_pages: str) -> List[str]:
    """The names a call transcript lists under its management (the lines after a "Management" heading on its first pages, up to the
    next heading), lower-cased. Pure: tested."""
    out: List[str] = []
    take = False
    for line in str(first_pages or "").split("\n"):
        t = line.strip()
        if re.match(r"^(?:management|management participants|company participants|from the management|on the call)\b", t, re.I):
            take = True
            continue
        if take and re.match(r"^(?:moderator|analysts?|participants|investors|disclaimer|operator)\b", t, re.I):
            break
        if take and t:
            name = re.split(r"\s*[-–—,:|]\s*", t)[0].strip()
            if 2 <= len(name.split()) <= 5 and not DESIGNATION.fullmatch(name):
                out.append(name.lower())
    return out


def turns(page: str) -> List[Tuple[Optional[str], str, str]]:
    """A transcript page as its speakers' turns: (name, designation, words), a label being a line that starts "Name:" or "Name -
    Designation:"; the words before the page's first label have no speaker (None). Pure: tested."""
    out: List[Tuple[Optional[str], str, List[str]]] = [(None, "", [])]
    for line in str(page or "").split("\n"):
        m = _SPEAKER.match(line)
        if m:
            out.append((m.group(1).strip(), (m.group(2) or "").strip(), [line[m.end():]]))
        else:
            out[-1][2].append(line)
    return [(n, d, "\n".join(w)) for n, d, w in out if "".join(w).strip()]


def _is_management(name: str, designation: str, mgmt: Sequence[str]) -> bool:
    if _NOT_MGMT.search(name) or _NOT_MGMT.search(designation):
        return False
    return bool(DESIGNATION.search(designation)) or name.lower() in mgmt or any(name.lower() in m or m in name.lower() for m in mgmt if len(m) > 4)


def pick(rows: Iterable[Dict[str, Any]], quarter_end: date, topics: Sequence[str], firsts: Optional[Dict[str, str]] = None) -> List[Dict[str, Any]]:
    """The best stated reasons among the pages read: rows {"link", "kind", "filed", "page", "text"} (one page each, its parts joined);
    firsts {link: the first two pages' text} for a transcript's management list. Pure: tested."""
    want = [(t, TOPICS[t]) for t in topics if t in TOPICS]
    if not want:
        return []
    last = quarter_end + timedelta(days=WINDOW_DAYS)
    found: List[Tuple[Tuple[Any, ...], Dict[str, Any]]] = []
    seen = set()
    for r in rows:
        link, kind, filed = str(r.get("link") or ""), str(r.get("kind") or ""), r.get("filed")
        filed_d = filed if isinstance(filed, date) else (date.fromisoformat(str(filed)[:10]) if filed else None)
        if not link.startswith("https://") or not filed_d or not (quarter_end < filed_d <= last):
            continue
        page_text = str(r.get("text") or "")
        transcript = kind == "Call transcript"
        mgmt = management((firsts or {}).get(link, "")) if transcript else []
        parts = turns(page_text) if transcript else [(None, "", page_text)]
        for name, desig, words in parts:
            speaker = None
            if transcript:
                if name is None or not _is_management(name, desig, mgmt):
                    continue                    # an analyst's or the moderator's words, or a speaker that can't be told: left out
                speaker = name + (f", {desig}" if desig else "")
            for s in sentences(words):
                n = len(s.split())
                if not (MIN_WORDS <= n <= MAX_WORDS) or s.endswith("?") or s in seen:
                    continue
                topic = next((t for t, rx in want if rx.search(s)), None)
                if not topic or not CAUSE.search(s) or GUIDANCE.search(s) or CALL.search(s) or not about_this_quarter(s, quarter_end):
                    continue
                seen.add(s)
                figures = bool(re.search(r"\d", s))
                score = (-sum(1 for _, rx in want if rx.search(s)), not figures, KIND_RANK.get(kind, 3), -filed_d.toordinal(), int(r.get("page") or 0))
                found.append((score, {"text": s, "kind": kind, "filed": filed_d.isoformat(), "page": int(r.get("page") or 0), "link": link,
                                      "topic": topic, **({"speaker": speaker} if speaker else {})}))
    found.sort(key=lambda x: x[0])
    out: List[Dict[str, Any]] = []
    for _, item in found:                   # one per topic first, best first; then the rest
        if all(o["topic"] != item["topic"] for o in out):
            out.append(item)
    for _, item in found:
        if item not in out:
            out.append(item)
    return out[:MOST]


SQL = ("SELECT link, kind, filed, page, part, text FROM doc_passages WHERE symbol = $1 AND filed > $2 AND filed <= $3 AND kind = ANY($4) "
       "ORDER BY link, page, part LIMIT " + str(ROWS))


async def reasons(pool_or_store: Any, sym: str, quarter_end_iso: str, topics: Sequence[str]) -> List[Dict[str, Any]]:
    """At most 4 stated reasons for the quarter ending quarter_end_iso, best first (see the module); [] on any fault or when none is held."""
    try:
        qe = date.fromisoformat(str(quarter_end_iso)[:10])
        pool = getattr(pool_or_store, "pool", pool_or_store)
        if pool is None or not sym or not topics:
            return []
        async with pool.acquire() as conn:
            got = await conn.fetch(SQL, str(sym).upper(), qe, qe + timedelta(days=WINDOW_DAYS), list(KINDS))
        pages: Dict[Tuple[str, int], Dict[str, Any]] = {}
        for r in got:
            key = (r["link"], int(r["page"]))
            p = pages.setdefault(key, {"link": r["link"], "kind": r["kind"], "filed": r["filed"], "page": int(r["page"]), "text": ""})
            p["text"] += ("\n" if p["text"] else "") + str(r["text"] or "")
        firsts: Dict[str, str] = {}
        for (link, page), p in sorted(pages.items()):
            if p["kind"] == "Call transcript" and page <= 2:
                firsts[link] = firsts.get(link, "") + "\n" + p["text"]
        return pick(pages.values(), qe, topics, firsts)
    except Exception:  # noqa: BLE001
        log.warning("ask reasons: the stated reasons could not be read", exc_info=True)
        return []
