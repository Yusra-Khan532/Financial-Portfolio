"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step c): every figure in a report linked to the document it came from.

One contract for the three places a figure is made (docs/finlit-ai/SOURCES.md):
  - the fact builder (scripts/deep_report_facts.py, learn/nightfacts.py; A13, tasks #887 and #888) attaches a `src` to each figure;
  - the writers wrap the figure with `mark()`: A3-auto's handle renderer (learn/autowrite/handles.py, #862) and the session-written reports;
  - the page (frontend learn/FigureSources.tsx) numbers each marked figure and lists its source under the section, as text, readable on a phone.

A src is a small dict:

    {"doc": "HDFC Bank, results for Jul–Sep 2026",   the document, in plain words (who and what)
     "url": "https://www.bseindia.com/...pdf",       where it is; https only, never another research site
     "page": 5,                                       the page of the document that holds the figure, or None when not known
     "date": "2026-10-18",                            the document's own date (filed, released, published)
     "kind": "results"}                               results | presentation | annual_report | call | official | rating | filing | finlit

A figure with a url and a page links to that page (`url#page=N`, which every PDF reader opens); with a url and no page, to the document; without a
url, its source and date are shown as text. `check()` refuses a src that would mislead (no document name, a date that is not a day, an http or
competitor link, a page that is not a positive whole number), so a bad src never reaches a reader: the figure is then written unmarked.
Describes, never advises: the label names the document, never what to do.
"""
from __future__ import annotations

import html
import re
from datetime import date
from typing import Any, Dict, Optional
from urllib.parse import urlparse

KINDS = ("results", "presentation", "annual_report", "call", "official", "rating", "filing", "finlit")
KIND_WORD = {"results": "results", "presentation": "investor presentation", "annual_report": "annual report", "call": "earnings call",
             "official": "official release", "rating": "rating rationale", "filing": "exchange filing", "finlit": "FinLit data"}
# research and market sites a FinLit figure never cites as its source (the working rules: FinLit's figures come only from its own data, filings
# and official sources; the 20 Dec 2026 run: "never a competitor as source")
NOT_A_SOURCE = ("multibagg", "screener.in", "tickertape", "trendlyne", "moneycontrol", "valueresearch", "tijori", "stockedge", "marketsmojo",
                "simplywall", "investing.com", "economictimes", "livemint", "business-standard")
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
CLASS = "fsrc"


def check(src: Any) -> Optional[Dict[str, Any]]:
    """The src cleaned to the contract's shape, or None when it would mislead (the figure is then written without a mark)."""
    if not isinstance(src, dict):
        return None
    doc = re.sub(r"\s+", " ", str(src.get("doc") or "")).strip()
    if not doc or len(doc) > 160:
        return None
    try:
        day = date.fromisoformat(str(src.get("date") or "")[:10]).isoformat()
    except ValueError:
        return None
    url = str(src.get("url") or "").strip() or None
    if url:
        u = urlparse(url)
        host = (u.hostname or "").lower()
        if u.scheme != "https" or not host or any(b in host for b in NOT_A_SOURCE) or re.search(r"[\s\"'<>]", url):
            return None
        url = url.split("#")[0]
    page = src.get("page")
    if page is not None:
        if isinstance(page, bool) or not isinstance(page, int) or page < 1:
            return None
        if not url:
            page = None                     # a page of a document nobody can open says nothing
    kind = src.get("kind") if src.get("kind") in KINDS else ("finlit" if not url else "filing")
    return {"doc": doc, "url": url, "page": page, "date": day, "kind": kind}


def href(src: Dict[str, Any]) -> Optional[str]:
    """Where the figure's link goes: the page of the document, else the document, else nowhere."""
    if not src.get("url"):
        return None
    return f"{src['url']}#page={src['page']}" if src.get("page") else src["url"]


def day_words(iso: str) -> str:
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def label(src: Dict[str, Any]) -> str:
    """The source in plain words, as the page lists it: "HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5"."""
    out = f"{src['doc']}, {day_words(src['date'])}"
    return out + (f", page {src['page']}" if src.get("page") else "")


def mark(figure_html: str, src: Any) -> str:
    """The figure wrapped with its source: a link to the page (or document) when there is one, else a span whose title names the source and
    date. A src that fails `check` leaves the figure as it is. `figure_html` is already escaped HTML (a live mark may sit inside)."""
    s = check(src)
    if not s:
        return figure_html
    t = html.escape(label(s), quote=True)
    h = href(s)
    if h:
        return f'<a class="{CLASS}" href="{html.escape(h, quote=True)}" title="{t}">{figure_html}</a>'
    return f'<span class="{CLASS}" title="{t}">{figure_html}</span>'


def _file(url: Optional[str]) -> str:
    return str(url or "").split("#")[0]


def matched(cell_src: Any, doc_link: Optional[str], doc_src: Any = None) -> Optional[Dict[str, Any]]:
    """The source a figure may carry when its record holds both its own src and the document it is printed in (A13's KPI cells, #1975; the
    acceptance rule of A3-auto and the coordinator, 21 Dec 2026). Without a document link: the src checked. Without a src: the document's
    (`doc_src`, else nothing). With both: the src when its file is the document's file and both pass check(); otherwise the document's
    own source (`doc_src`, with the document's page and date), checked, so a stale src never points away from the document; with no
    `doc_src`, or one that fails check(), the figure is unmarked (A3-auto's spec, 21 Dec 2026)."""
    c = check(cell_src) if cell_src else None
    if not doc_link:
        return c
    if not cell_src:
        return check(doc_src) if doc_src else None
    doc_ok = check({"doc": "document", "date": "2000-01-01", "url": doc_link}) is not None     # the document's link alone passes the check
    if c and doc_ok and _file(c["url"]) == _file(doc_link):
        return c
    # otherwise the document's own source: its page and date, never the stale src's, which describe another file; none given, unmarked
    return check(doc_src) if doc_src else None
