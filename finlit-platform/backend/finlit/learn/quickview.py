"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step e): a deep report's Quick view (about 10 minutes) and its Full report from one source,
with one data date.

Before this, a deep report's Quick view was the team pack's own text, written and dated apart from the Full report (the owner's 20 Dec 2026 run:
the quick and full views of one page showed different data dates). Now the Quick view of every deep report (learn/data/deep) is composed from the
Full report's own stored sections when it is read, so both views carry the same words, the same figures and, through the same live-figure fill
(learn/figures.fill_doc, api.stored_doc), the same date:
  - the live blocks of the Quick view stay as they are (At a glance, What changed, Where it stands now, For you, Sources): they read FinLit's
    nightly data, not written text;
  - the Full report's Key highlights and Questions people ask come in whole;
  - every other section comes as its one-line answer and its opening paragraphs and lists (a word budget each, stepped down until the view reads in
    about 10 minutes; at least the first block; never a table), with a link to
    the whole section in the Full report; tables, company snapshots, the glossary and the method stay in the Full report;
  - each section keeps the Full report's access (a paid section stays a stub for a reader below Gold, as in the Full report).
No database write: the stored sections are read, cut and returned. Describes, never advises; the text is the report's own.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

WHOLE = ("key", "faq")                                   # Full report sections the Quick view carries whole
LEFT_OUT = ("cos", "gloss", "meth")                      # reference sections: only in the Full report
BUDGET = {"overview": 160}                               # words of opening paragraphs per section (DEFAULT_BUDGET otherwise)
DEFAULT_BUDGET = 90
LIVE_FIRST = ("glance",)                                  # live blocks placed before the text, in this order
LIVE_AFTER = {"changed": "key", "now": "quarter"}         # a live block placed after the named text section
LIVE_LAST = ("you", "src")                                # live blocks at the end
PARA = re.compile(r"<(p|ul|ol)\b[^>]*>[\s\S]*?</\1>", re.I)      # a paragraph or a list; never a table
TAG = re.compile(r"<[^>]+>")


def words(html: str) -> int:
    return len(TAG.sub(" ", html or "").split())


def opening(body: str, budget: int) -> str:
    """The section's opening paragraphs and lists (never a table), up to `budget` words, at least the first block that has words."""
    out: List[str] = []
    n = 0
    for m in PARA.finditer(body or ""):
        p = m.group(0)
        w = words(p)
        if not w:
            continue
        if out and n + w > budget:
            break
        out.append(p)
        n += w
        if n >= budget:
            break
    return "".join(out)


TARGET_MINUTES = 10.5                                    # "about 10 minutes": the opening budget steps down until the view fits
WPM = 230                                                # the page's reading speed (api.reading)
SCALE = (1.0, 0.75, 0.55, 0.4, 0.25)                     # the steps of the opening budget


def minutes(sections: List[Dict[str, Any]]) -> float:
    """Reading minutes as the page counts them (api.reading): every section's one-line answer and its text and blocks, at 230 words a minute,
    plus 2 seconds per table row."""
    w = rows = 0
    for s in sections:
        w += words(s.get("lead") or "")
        body = (s.get("body_html") or "") + "".join(b.get("html") or "" for b in s.get("blocks") or [])
        w += words(re.sub(r"<table[\s\S]*?</table>|<svg[\s\S]*?</svg>", " ", body))
        rows += len(re.findall(r"<tr[\s>]", body))
    return w / WPM + rows * 2 / 60


def compose(full: List[Dict[str, Any]], quick: List[Dict[str, Any]], full_to: Optional[str]) -> List[Dict[str, Any]]:
    """The Quick view's sections from the Full report's (`full`, as api.stored_doc builds them) and the Quick view's live blocks (`quick`), at
    the largest opening budget (SCALE) that reads in TARGET_MINUTES or less, then with Questions people ask cut too; the smallest when none does."""
    out: List[Dict[str, Any]] = []
    for whole in (WHOLE, WHOLE[:1]):                     # last of all, Questions people ask is cut to its opening too
        for k in SCALE:
            out = _compose(full, quick, full_to, k, whole)
            if minutes(out) <= TARGET_MINUTES:
                return out
    return out


def _compose(full: List[Dict[str, Any]], quick: List[Dict[str, Any]], full_to: Optional[str], scale: float,
             whole: tuple = WHOLE) -> List[Dict[str, Any]]:
    live = {s["key"]: s for s in quick if s.get("live")}
    text: List[Dict[str, Any]] = []
    for s in full:
        if s["key"] in LEFT_OUT or s.get("live"):
            continue
        sec = dict(s, from_full=True)
        if s["key"] not in whole and not s.get("writing"):
            cut = opening(s.get("body_html") or "", round(scale * BUDGET.get(s["key"], DEFAULT_BUDGET)))
            more = (f'<p class="lkq-more"><a href="{full_to}#{s["key"]}">Read the whole section in the full report</a></p>'
                    if full_to and cut != (s.get("body_html") or "") else "")
            sec["body_html"] = cut + more
            sec["blocks"] = []
        text.append(sec)
    out: List[Dict[str, Any]] = [live[k] for k in LIVE_FIRST if k in live]
    for sec in text:
        out.append(sec)
        for k, after in LIVE_AFTER.items():
            if after == sec["key"] and k in live:
                out.append(live[k])
    placed = {s["key"] for s in out}
    for k, after in LIVE_AFTER.items():                  # a live block whose anchor the report lacks goes before the end blocks
        if k in live and k not in placed:
            out.append(live[k])
    out += [live[k] for k in LIVE_LAST if k in live and k not in placed]
    return out
