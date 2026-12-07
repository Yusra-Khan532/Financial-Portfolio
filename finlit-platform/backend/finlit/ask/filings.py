"""FinLit AI: a company's filing history, by period (task #560, 6 Dec 2026).

FinLit AI read only each company's newest results filing, presentation and transcript, so questions over several quarters failed (the 6 Dec
head-to-head: Q7, JLR's guidance against the actual over four quarters; S2, HDFC Bank's margin over six quarters; S3, four life insurers). The
doc-history job (finlit/dochistory.py) now keeps 8 quarters of results filings, investor presentations and call transcripts, plus annual reports and
investor-day / analyst-meet decks, for the 500 largest companies. `search_company_filings` lists what FinLit holds for a company quarter by quarter
and, with a question, finds the page of each document that answers it, so one call answers "how did X move over the last N quarters".
Only kept text is searched here (no download, so it is quick); a filing found but not read yet is listed, and read_company_document with its
period reads it from the exchange."""

from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from ..mcp.gateway import Gateway
from ..mcp.schema import SYMBOL_SCHEMA, clean_symbol
from ..mcp.tools import Out, Tool
from . import docstore
from . import pages as P

SOURCE = ("FinLit's Documents and News & filings pages (finlitventures.com/documents, /news): the results filings, investor presentations, call "
          "transcripts, annual reports and investor-day decks the company filed with the exchange, kept by FinLit for 8 quarters")
KIND_KEYS = {"results_filing": "Results filing", "investor_presentation": "Investor presentation", "call_transcript": "Call transcript",
             "annual_report": "Annual report", "investor_day": "Investor day"}
SHORT = {"Results filing": "results", "Investor presentation": "presentation", "Call transcript": "transcript", "Investor day": "investorDay",
         "Annual report": "annualReport"}
QUARTERLY = ("Results filing", "Investor presentation", "Call transcript")
MAX_DOCS = 24                 # documents searched in one call (8 quarters x 3 kinds)
COMMON_SHARE = 0.6            # a word on more than this share of a document's pages (the company's name, the quarter) does not pick a page
MIN_PER_DOC = 500


def _fy_filter(text: str) -> Optional[Tuple[Optional[int], Optional[int]]]:
    """The period a call asks for: (fy, quarter) for "Q2 FY26", (fy, None) for "FY26" / "2025-26", None for none."""
    from ..earnings import transcripts as T
    t = (text or "").strip()
    if not t:
        return None
    per = T.period_from_text(t)
    if per:
        return per
    m = re.search(r"\bq\s*([1-4])\b", t, re.I)
    m2 = re.search(r"\bfy\s*'?(\d{2}|\d{4})\b", t, re.I) or re.search(r"\b(20\d\d)\s*[-–/]\s*(\d{2})\b", t)
    if m2:
        fy = (int(m2.group(2)) + 2000) if m2.lastindex == 2 else int(m2.group(1)) % 100 + 2000
        return fy, (int(m.group(1)) if m else None)
    return None


def _period(d: Dict[str, Any]) -> Tuple[int, int]:
    from .. import dochistory as DH
    if d.get("fy"):
        return int(d["fy"]), int(d.get("quarter") or 0)
    filed = d.get("filed")
    if not isinstance(filed, date):
        filed = date.fromisoformat(str(filed)[:10])
    return DH.period_of(d["kind"], d.get("title") or "", filed)


def _lines(page: str, words: Tuple[str, ...], chars: int) -> str:
    t = P._measure_lines(page, words, keep=2) if words else ""
    if not t:
        t = re.sub(r"[ \t]+", " ", page).strip()
    return t[:chars]


def best_page(pages: List[str], query: str) -> Optional[Tuple[int, int, Tuple[str, ...]]]:
    """The page (0-based) of one document that answers the query best, its score and the words that picked it; None when no page names any of the
    query's words. Words on most pages of the document (its name, the quarter) are left out, so they never decide the page."""
    terms = P._terms(query)
    n = len(pages) or 1
    keep = []
    for grp in terms:
        df = sum(1 for p in pages if P._score(p, [grp]))
        if df and (df <= max(2, int(n * COMMON_SHARE)) or n <= 3):
            keep.append(grp)
    if not keep:
        return None
    scored = sorted(((P._score(p, keep), i) for i, p in enumerate(pages)), key=lambda x: (-x[0], x[1]))
    if not scored or scored[0][0] <= 0:
        return None
    return scored[0][1], scored[0][0], tuple(g for grp in keep for g in grp)


async def search_company_filings(gw: Gateway, a: Dict[str, Any]) -> Out:
    from .. import dochistory as DH
    sym = clean_symbol(a["symbol"])
    store = docstore.store_of(gw)
    today = date.today()
    quarters, years = DH.wanted(today)
    n = int(a.get("quarters") or 4)
    kinds = [KIND_KEYS[k] for k in (a.get("documents") or [])] or list(QUARTERLY)
    pf = _fy_filter(a.get("period") or "")
    if pf:
        fy, q = pf
        sel = [(f, qq) for f, qq in quarters if f == fy and (q is None or qq == q)]
        ar_years = [fy] if q is None else []
    else:
        sel, ar_years = quarters[:n], years
    got = await docstore.listing(store, sym)
    docs = [{**d, "kept": True} for d in got["kept"]] + [{**d, "kept": False} for d in got["found"]]
    for d in docs:
        try:
            d["fy"], d["quarter"] = _period(d)
        except (ValueError, TypeError, KeyError):
            d["fy"], d["quarter"] = None, None
    want = [d for d in docs if d["kind"] in kinds and d.get("fy") and
            ((d["kind"] == "Annual report" and d["fy"] in ar_years) or (d["kind"] != "Annual report" and (d["fy"], d["quarter"]) in sel))]
    want.sort(key=lambda d: (d["fy"], d["quarter"] or 0, str(d.get("filed") or "")), reverse=True)
    q_text = (a.get("query") or "").strip()

    def entry(d: Dict[str, Any], link: bool) -> Dict[str, Any]:
        e: Dict[str, Any] = {"filed": str(d.get("filed") or "")[:10] or None}
        if not d["kept"]:
            e["state"] = ("not read yet: read_company_document with this period reads it" if d.get("state") in (None, "pending", "letter")
                          else f"could not be read: {d.get('reason') or d.get('state')}")
        if link:
            e["link"] = d["link"]
        return e

    by_q: List[Dict[str, Any]] = []
    missing: List[str] = []
    for fy, q in sel:
        label = DH.period_label(fy, q)
        row: Dict[str, Any] = {"period": label}
        for k in [k for k in kinds if k != "Annual report"]:
            here = [d for d in want if d["kind"] == k and (d["fy"], d["quarter"]) == (fy, q)]
            if here:
                row[SHORT[k]] = [entry(d, not q_text) for d in here[:2]] if len(here) > 1 else entry(here[0], not q_text)
            elif k in QUARTERLY:
                missing.append(f"{label} {k.lower()}")
        by_q.append(row)
    annual = [{"year": DH.period_label(d["fy"], 0), "title": (d.get("title") or "")[:120], **entry(d, not q_text)} for d in want if d["kind"] == "Annual report"]
    data: Dict[str, Any] = {"symbol": sym, "periods": [r["period"] for r in by_q], "byQuarter": by_q}
    if annual:
        data["annualReports"] = annual
    notes = ["Each quarter is named as the company's fiscal quarter (FY27 = April 2026 to March 2027), from the filing's own words or else its date. "
             "Quote each quarter only from its own document, with the document, the page, the date it was filed and its link."]
    if missing:
        data["notHeld"] = missing[:24]
        notes.append("notHeld: FinLit holds no such document for those quarters (not filed yet, filed under another name, or before FinLit's history "
                     "reaches). Say so plainly for each one; never fill it from another quarter. The web may have the company's own copy.")
    if q_text:
        budget = int(a.get("max_chars") or 7000)
        kept = [d for d in want if d["kept"]][:MAX_DOCS]
        texts = await docstore.pages_many(store, [d["link"] for d in kept])
        per = max(MIN_PER_DOC, budget // max(1, len(kept)))
        matches, no_match, used = [], [], 0
        for d in kept:
            pages = texts.get(d["link"])
            label = f"{DH.period_label(d['fy'], d['quarter'])} {d['kind'].lower()}"
            hit = best_page(pages, q_text) if pages else None
            if hit is None:
                no_match.append(label)
                continue
            i, score, words = hit
            t = _lines(pages[i], words, min(per, max(0, budget - used)))
            if not t:
                break
            used += len(t)
            matches.append({"period": DH.period_label(d["fy"], d["quarter"]), "document": d["kind"], "title": (d.get("title") or "")[:100],
                            "filed": str(d.get("filed") or "")[:10], "link": d["link"], "page": i + 1, "of": len(pages), "text": t})
        data["query"] = q_text
        data["matches"] = matches
        if no_match:
            data["noPageNames"] = no_match
            notes.append("noPageNames: those documents were searched and no page names the question's words. Read one with read_company_document "
                         "(its period and a question in other words) before saying it does not give the figure.")
        notes.append("matches: the page of each document that names the question's words most, cut to the lines around them; the figures are the "
                     "company's own words. Line them up quarter by quarter, oldest to newest when the question asks how something moved.")
    nothing = not any(len(r) > 1 for r in by_q) and not annual
    if nothing:
        notes.append(f"FinLit holds no documents of {sym} for these periods yet: its filing history is being filled (GET /api/jobs/doc-history). "
                     "Use get_news_and_filings and read_company_document, then the web.")
    return Out(data, as_of=str(want[0].get("filed") or "")[:10] if want else None, source=SOURCE, routes=["/api/feed"], notes=notes)


TOOL = Tool(
    "search_company_filings", "Company filing history",
    "A company's filing history on FinLit, quarter by quarter: its results filings, investor presentations and call transcripts of the last 8 quarters, "
    "plus its annual reports and investor-day / analyst-meet decks, with the date each was filed. With `query`, it searches every one of those "
    "documents at once and returns, for each quarter, the page that answers it (page number, filed date, link). Use it for any question over several "
    "quarters or years (how guidance, margins, a segment or management's words moved; guidance against what was delivered; the last N quarters), "
    "and call it once per company for questions across companies. Then read_company_document with a period reads a whole document.",
    {"symbol": dict(SYMBOL_SCHEMA),
     "query": {"type": "string", "maxLength": 200, "description": "What to look for in each document, e.g. 'EBIT margin guidance', 'net interest margin', 'VNB margin'"},
     "quarters": {"type": "integer", "minimum": 1, "maximum": 8, "default": 4, "description": "How many of the latest quarters (at most 8)"},
     "period": {"type": "string", "maxLength": 40, "description": "Optional: one quarter or year only, e.g. 'Q2 FY26', 'FY26'"},
     "documents": {"type": "array", "maxItems": 5, "items": {"type": "string", "enum": list(KIND_KEYS)},
                   "description": "Optional: which kinds (default: results filings, investor presentations and call transcripts)"},
     "max_chars": {"type": "integer", "minimum": 2000, "maximum": 8000, "default": 7000, "description": "Optional: at most this many characters of pages"}},
    search_company_filings, ["symbol"])
