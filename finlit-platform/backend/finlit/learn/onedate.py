"""Task #890 step e (FinLit AI A14, UPGRADE-PLAN.md L4: quick and full views from one source with one data date).

A deep report's market figures are live figures: the nightly row fills them with that night's prices (learn/figures.py, task #764), so the
page says one date for them (its `as_of`, the date mark `data-lv="d"`). But writers also wrote the date in words beside them, "(prices of
20 Dec 2026)", and those words stayed when the figures moved on: the airline report of 23 Dec 2026 read "the median one-year return across
the 4 is −20.1% (prices of 20 Dec 2026)" with the 23 Dec figure. Measured on the deep reports of 23 Dec 2026: "prices of <date>" in 3,238
sentences; 433 hold only live figures, 880 live and written figures, 1,925 written figures only.

`align` (called by figures.fill, so the page, the crawler HTML and FinLit AI's chunks say the same) moves "prices of <date>" to the figures'
date in a sentence where every priced figure is a live figure filled that night:
  - a sentence with a written priced figure (a ₹ amount, a %, a × or "times" outside a live figure) keeps its written date: that figure is of
    the written day;
  - a live figure that kept its written value (no row for it that night: `lv lv-old`) keeps the written date too;
  - "₹100 Cr or more" (any "₹N Cr or more") is a fixed threshold, not a price, so it does not count as a written figure;
  - a table's caption or cell keeps its date (it is the table's, whose cells may be written figures);
  - other dates ("FinLit's data of 20 Dec 2026", a filing's date) are never touched; with no date for the night's figures nothing changes.
Pure: no database; tested on every deep report (tests/test_learn_890_one_date.py).
"""
from __future__ import annotations

import html as htmlmod
import re
from datetime import date
from typing import List, Optional, Tuple

_PRICES = re.compile(r"\bprices of (\d{1,2} (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) 20\d\d)\b")
_LIVE = re.compile(r'<span class="lv( lv-old)?"[^>]*>[^<]*</span>')
_BLOCK_TAG = re.compile(r"<(?:/?(?:p|li|td|th|tr|h[1-6]|div|caption|table|ul|ol|details|summary)\b|br\b)[^>]*>", re.I)
_TAG = re.compile(r"<[^>]*>")
_TABLE = re.compile(r"<table\b[\s\S]*?</table>", re.I)
_ENTITY = re.compile(r"&#?\w+;")
# a sentence ends at . ! or ? that is not a decimal point, before a space and a capital, a figure mark or a bracket, or at the end
_END = re.compile(r"[.!?](?!\d)(?=\s+[A-Z§¤(\"“]|\s*$)")
# a live figure with the unit written around it ("₹§ Cr", "§%", "§×")
_LIVE_UNIT = re.compile(r"₹\s?[§¤]\s?(?:lakh\s+)?(?:Cr\b|crore\b)?|[§¤]\s?(?:%|×|x\b|times\b|Cr\b|crore\b)?")
_THRESHOLD = re.compile(r"₹\s?\d[\d,]*(?:\.\d+)?\s?(?:lakh\s+)?(?:Cr|crore)\s+or\s+more")
_PRICED = re.compile(r"₹\s?\d|[−+-]?\d[\d,]*(?:\.\d+)?\s?(?:%|×|times\b|Cr\b|crore\b)")


def _day(iso: str) -> Optional[str]:
    try:
        d = date.fromisoformat(str(iso)[:10])
    except (TypeError, ValueError):
        return None
    return f"{d.day} {d.strftime('%b')} {d.year}"


def _project(h: str) -> Tuple[str, List[int]]:
    """The text a reader reads, with each character's offset in the HTML: a filled live figure is "§", a kept one "¤", a block's edge a new
    line, other tags nothing, an entity its character."""
    out: List[str] = []
    at: List[int] = []
    i = 0
    while i < len(h):
        if h[i] == "<":
            m = _LIVE.match(h, i)
            if m:
                out.append("¤" if m.group(1) else "§")
                at.append(i)
                i = m.end()
                continue
            t = _TAG.match(h, i)
            if t:
                if _BLOCK_TAG.match(t.group(0)):
                    out.append("\n")
                    at.append(i)
                i = t.end()
                continue
        if h[i] == "&":
            e = _ENTITY.match(h, i)
            if e:
                out.append(htmlmod.unescape(e.group(0)))
                at.append(i)
                i = e.end()
                continue
        out.append(h[i])
        at.append(i)
        i += 1
    return "".join(out), at


def _sentence(plain: str, a: int, z: int) -> str:
    """The sentence around plain[a:z]: back to the previous sentence end or block edge, on to the next."""
    start = max(plain.rfind("\n", 0, a) + 1, max((m.end() for m in _END.finditer(plain, 0, a)), default=0))
    nl = plain.find("\n", z)
    stop = nl if nl >= 0 else len(plain)
    m = _END.search(plain, z, stop)
    return plain[start:(m.end() if m else stop)]


def live_only(sentence: str) -> bool:
    """True when the sentence's priced figures are all filled live figures (at least one), none kept as written. Pure."""
    if "§" not in sentence or "¤" in sentence:
        return False
    rest = _PRICES.sub(" ", sentence)
    rest = _THRESHOLD.sub(" ", _LIVE_UNIT.sub(" ", rest))
    return not _PRICED.search(rest)


def align(h: str, as_of: Optional[str]) -> str:
    """The HTML with each "prices of <date>" of a sentence of filled live figures set to `as_of`'s day. Pure."""
    new = _day(as_of) if as_of else None
    if not h or not new or "prices of" not in h:
        return h
    plain, at = _project(h)
    tables = [(m.start(), m.end()) for m in _TABLE.finditer(h)]
    edits: List[Tuple[int, int]] = []
    for m in _PRICES.finditer(plain):
        if m.group(1) == new or not live_only(_sentence(plain, m.start(), m.end())):
            continue
        hs = at[m.start(1)]
        if any(a <= hs < z for a, z in tables):
            continue                        # a caption's or a cell's date is the table's, whose cells may be written figures
        he = at[m.end(1) - 1] + 1
        if h[hs:he] == m.group(1):          # the date is plain text in the HTML (never inside a tag or an entity)
            edits.append((hs, he))
    for hs, he in reversed(edits):
        h = h[:hs] + new + h[he:]
    return h
