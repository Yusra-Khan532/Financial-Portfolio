"""The words an exchange filing says beside its category, for the company page and FinLit AI (task #899, coordinator 27 Dec 2026).

Members saw only the exchange's category ("Credit Rating", "Press Release") although FinLit holds more: the exchange's own description line
(feed_items.title, cut past 160 characters) and the filing's lead (feed_items.lead: the full description, lead_src 'exchange', or the opening of the
filing's PDF read by the nightly filing-text job, lead_src 'pdf'; finlit/filing_text.py). `filing_words` gives each filing two fields:

  * "words": "exchange" | "pdf" | "none": where the text comes from; "none" when FinLit holds nothing beyond the category or the exchange's bare
    subject line ("... has informed the Exchange about Credit Rating"), decided by the sentiment gate's own tests (sentiment.subject_text and
    label_only, in sentiment.content_of's order); only the minimum length differs for a line that is not the exchange's framed subject line;
  * "text": the opening whole sentences, up to about TEXT_MAX characters and never cut inside a sentence (an opening under SHORT_FIRST characters, which
    says little on its own, takes the next sentence too up to SHORT_MAX; a first sentence longer than TEXT_MAX is kept
    whole up to SENTENCE_MAX; past that it is not a sentence one can show, usually a table run together, and the filing reads as "none"). A sentence
    with contact details (an e-mail address, a telephone or fax number) is left out. The text is the company's own words: a page shows it as what
    "the filing says", never as FinLit's finding.

`with_words` adds the two fields to the stored events section when it is served, from feed_items by each filing's link, so a report stored before
this change is served with them too; a filing FinLit has no feed row for is judged from its own description. If the read fails the section is served
exactly as stored, without the fields: a missing "words" means not known, never "none"."""
from __future__ import annotations

import hashlib
import re
from typing import Any, Dict, List, Optional, Tuple

from .filing_text import LEAD_MAX
from .sentiment import _FRAME, label_only, subject_text

TEXT_MAX = 240          # the coordinator's "up to about 240 characters"
SHORT_FIRST, SHORT_MAX = 100, 400   # a kept opening under 100 characters ("This is further to the disclosure dated ...") takes the next sentence too, up to 400
SENTENCE_MAX = 600      # one sentence longer than this is not shown
SHOW_MIN = 20           # fewer characters than this beside the category are not words worth showing
_SPACE = re.compile(r"\s+")
# a full stop that ends a sentence: followed by a space and a capital, a digit, a quote or a bracket, and not after a short abbreviation
_ABBREV = {"ltd", "pvt", "co", "no", "nos", "rs", "re", "dr", "mr", "mrs", "ms", "smt", "shri", "sh", "st", "sr", "jr", "inc", "corp", "govt", "dept",
           "vs", "viz", "etc", "m/s", "messrs", "ie", "eg", "approx", "ref", "reg", "regd", "sec", "cl", "u/s", "w.e.f", "wef", "est", "bros", "int", "intl", "jan", "feb",
           "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec", "e.g", "i.e", "a", "b", "c", "d"}
_END = re.compile(r"[.!?](?:[\"'’”)\]]*)(?=\s+[\"'‘“(\[]?[A-Z0-9])")
# contact details: an e-mail address, a number after "Tel", "Phone", "Fax" or "Mobile", or an Indian number written with +91 (bare digits are not
# read as a telephone number: amounts and share counts look the same)
_CONTACT = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+|\b(?:tel|telephone|phone|fax|mobile|mob)\b\.?\s*(?:no\.?)?\s*[:.]?\s*[+\d(]|\+91[\s-]*\d", re.I)
_CUT_TITLE = re.compile(r"^[^:]{1,80}:\s")


def _norm(s: Optional[str]) -> str:
    return _SPACE.sub(" ", s or "").strip()


def sentences(text: str) -> Tuple[List[str], str]:
    """(whole sentences, the rest after the last sentence end): a full stop after a short abbreviation (Ltd., Co., Govt., Rs.) or an initial does not end one."""
    out, start = [], 0
    for m in _END.finditer(text):
        word = re.search(r"([\w./]+)[.!?]?[\"'’”)\]]*$", text[start:m.end()])
        w = (word.group(1) if word else "").lower().rstrip(".")
        if text[m.start()] == "." and (w in _ABBREV or (len(w) == 1 and w.isalpha())):
            continue
        out.append(text[start:m.end()].strip())
        start = m.end()
    return out, text[start:].strip()


def opening(text: str, whole: bool) -> Optional[str]:
    """The first whole sentences, at most TEXT_MAX characters together (a longer first sentence alone, up to SENTENCE_MAX); None when there is none.
    `whole` says the text is complete as given (an uncut exchange line), so its last part counts as a sentence even without a full stop."""
    t = _norm(text)
    done, rest = sentences(t)
    if rest and (whole or re.search(r"[.!?][\"'’”)\]]*$", rest)):
        done.append(rest)
    kept: List[str] = []
    for s in (x for x in done if x and not _CONTACT.search(x)):
        if not kept:
            if len(s) > SENTENCE_MAX:
                return None
            kept.append(s)
            if len(s) >= TEXT_MAX:
                break
            continue
        joined = len(" ".join(kept + [s]))
        if joined > TEXT_MAX and not (len(" ".join(kept)) < SHORT_FIRST and joined <= SHORT_MAX):
            break
        kept.append(s)
    return " ".join(kept) or None


def filing_words(category: Optional[str], title: Optional[str], lead: Optional[str] = None, lead_src: Optional[str] = None) -> Dict[str, Any]:
    """{"text", "words"} for one exchange filing, in the sentiment gate's order (sentiment.content_of): its lead when FinLit holds one, else its
    exchange line unless that is only a label. The exchange's framed subject line ("... has informed the Exchange about Credit Rating") is judged by
    the gate's own minimum (MIN_CONTENT_CHARS); any other line by SHOW_MIN, so a short real line ("Initial Public Offer of Jio Platforms Limited") shows."""
    ld = _norm(lead)
    if ld and not label_only(ld, category, min_chars=SHOW_MIN):
        words, base, whole = ("pdf" if lead_src == "pdf" else "exchange"), ld, lead_src != "pdf" and len(ld) < LEAD_MAX
    else:
        t, cat = _norm(title), _norm(category)
        subject = subject_text(t, category)
        if label_only(subject, category) if _FRAME.match(t) else label_only(subject, category, min_chars=SHOW_MIN):
            return {"text": None, "words": "none"}
        cut = t.startswith(cat + ": ") if cat else bool(_CUT_TITLE.match(t)) and len(t) >= 140
        words, base, whole = "exchange", (t[len(cat) + 2:] if cat and t.startswith(cat + ": ") else t), not cut
    text = opening(base, whole)
    return {"text": text, "words": words} if text else {"text": None, "words": "none"}


async def words_by_link(conn, symbol: str, links: List[str]) -> Dict[str, Dict[str, Any]]:
    """{link: {"text", "words"}} for the filings of `symbol` that FinLit stores (feed_items, the exchange-filing rows), one read."""
    links = sorted({x for x in links if x})
    if not links:
        return {}
    rows = await conn.fetch("SELECT link, category, title, lead, lead_src FROM feed_items WHERE symbol = $1 AND auto AND link = ANY($2::text[]) "
                            "ORDER BY (lead IS NULL), id DESC", symbol, links)
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:                       # a filing stored twice (both exchanges): the row with a lead first
        out.setdefault(r["link"], filing_words(r["category"], r["title"], r["lead"], r["lead_src"]))
    return out


async def with_words(pool, symbol: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """The events section with "text" and "words" on each announcement (added; nothing renamed or removed). Raises on a failed read: the caller
    serves the stored section unchanged."""
    items = body.get("announcements") if isinstance(body, dict) else None
    if not isinstance(items, list) or not items:
        return body
    async with pool.acquire() as conn:
        held = await words_by_link(conn, symbol, [str(a.get("link") or "") for a in items if isinstance(a, dict)])
    out = []
    for a in items:
        if not isinstance(a, dict):
            out.append(a)
            continue
        w = held.get(str(a.get("link") or "")) or filing_words(a.get("category"), a.get("description"))
        out.append({**a, **w})
    return {**body, "announcements": out}


def words_etag(etag: str, body: Dict[str, Any]) -> str:
    """The stored section's validator joined with the added words, so a lead that arrives later changes the answer's validator."""
    added = "|".join(f"{a.get('words')}:{a.get('text') or ''}" for a in (body.get("announcements") or []) if isinstance(a, dict))
    return '"' + hashlib.sha1(f"{etag}|words|{added}".encode()).hexdigest()[:20] + '"'  # nosec B324 - cache validator, not security
