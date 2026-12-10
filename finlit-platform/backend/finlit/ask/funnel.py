"""Task #618: the metadata-first document funnel (the owner, 7 Dec 2026: "search the financial document funnel ... make all everything perfect
combinely"). Before any text is searched, the question is read for WHICH documents it is about:

- the company: an NSE symbol (TCS, HDFCBANK) or the company's name as filed ("HDFC Bank", "Larsen & Toubro"), among the companies FinLit keeps
  documents for;
- the kind of document: results filing, investor presentation, call transcript, annual report, investor day;
- the period, in the Indian fiscal year (FY27 = April 2026 to March 2027): "Q2 FY27", "Q2FY27", "2QFY27", "FY26", "FY 2025-26", "H1 FY27", or
  "latest" / "last quarter" / "most recent" (the newest document of each company and kind, Multibagg's latest-document-per-group).

The search then runs only over those documents (doc_passages filtered by symbol, kind and filing date), which is how Multibagg and the
financial-RAG papers keep a page from the wrong quarter or the wrong company out of an answer. When the narrowed search finds nothing it widens one
step at a time (the period first, then the kind of document) and says what it widened, so an answer never claims a quarter it did not read.

A period becomes a FILING window: documents about a quarter are filed after it ends (results within 45 days, 60 for the fourth quarter; the
transcript and presentation with them), and an annual report within six months of the year's end. Pure functions here are tested on their own."""

from __future__ import annotations

import re
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

KINDS = ("Results filing", "Investor presentation", "Call transcript", "Annual report", "Investor day")

# the words investors use for each kind of document (lower case, matched as whole words)
KIND_WORDS: Dict[str, Tuple[str, ...]] = {
    "Call transcript": ("transcript", "transcripts", "concall", "con call", "con-call", "conference call", "earnings call", "analyst call",
                        "call", "management commentary on the call"),
    "Investor presentation": ("investor presentation", "presentation", "investor deck", "deck", "ppt", "slides"),
    "Annual report": ("annual report", "annual reports", "ar"),
    "Investor day": ("investor day", "analyst day", "capital markets day"),
    "Results filing": ("results filing", "result filing", "financial results", "results statement", "reg 33", "regulation 33", "audited results",
                       "unaudited results"),
}
# whole-word phrases that are not about a kind of document even though a kind word is inside them
_KIND_FALSE = ("call option", "call options", "margin call", "call money", "on call")

LATEST_WORDS = ("latest", "most recent", "last quarter", "recent quarter", "this quarter", "current quarter", "newest", "just reported",
                "last reported", "previous quarter")

QUARTER_DAYS = 80          # documents about a quarter: filed within this many days of its end (results 45 days, then the call and the deck)
Q4_DAYS = 95               # the fourth quarter: results within 60 days, then the call and the deck
AR_DAYS = 200              # an annual report: within about six months of the year's end (the AGM)

_NAME_DROP = re.compile(r"\b(limited|ltd\.?|the|co\.?|corporation|corp\.?|company|india|of)\b", re.I)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9& ]", " ", text.lower())).strip()


def _has(text: str, phrase: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", text) is not None


# ---------------------------------------------------------------------------------------------------- the kind of document
def kinds_in(question: str) -> List[str]:
    """The kinds of document a question names, in KINDS order. 'AR' counts only in capitals (never the word 'ar' inside a sentence). Pure."""
    low = _norm(question)
    for f in _KIND_FALSE:
        low = low.replace(f, " ")
    out = []
    for kind in KINDS:
        for w in KIND_WORDS[kind]:
            if w == "ar":
                if re.search(r"(?<![A-Za-z])AR(?![A-Za-z])", question):
                    out.append(kind)
                    break
                continue
            if _has(low, w):
                out.append(kind)
                break
    if "Investor day" in out and "Investor presentation" in out and not _has(low, "presentation") and not _has(low, "deck"):
        out.remove("Investor presentation")
    return out


# ---------------------------------------------------------------------------------------------------- the period
def _fy(y: str) -> int:
    """'27' -> 2027, '2027' -> 2027 (the year the fiscal year ends in)."""
    n = int(y)
    return 2000 + n if n < 100 else n


ORDINAL = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}


def quarter_end(fy: int, q: int) -> date:
    """The last day of quarter q of fiscal year fy (FY27 = April 2026 to March 2027). Pure."""
    return {1: date(fy - 1, 6, 30), 2: date(fy - 1, 9, 30), 3: date(fy - 1, 12, 31), 4: date(fy, 3, 31)}[q]


def period_in(question: str, today: Optional[date] = None) -> Optional[Dict[str, Any]]:
    """The period a question asks about, as a label and the window the documents about it were filed in; or {'latest': True}; or None. Pure.

    Q2 FY27, Q2FY27, 2QFY27, Q2 of FY27, Q2 FY2026-27, Q2 2026-27: the quarter. H1 FY27 / H2 FY27: the half. FY26, FY 2025-26, FY2026, 2025-26:
    the year. latest / last quarter / most recent: the newest document of each company and kind."""
    t = question
    fy_pat = r"(?:FY\s?'?(\d{4}|\d{2})(?:\s?[-/]\s?(\d{2,4}))?|(\d{4})\s?[-/]\s?(\d{2,4}))"

    def fy_of(m: "re.Match[str]", g: int) -> Optional[int]:
        a, b, c, d = m.group(g), m.group(g + 1), m.group(g + 2), m.group(g + 3)
        first, second = (a, b) if a else (c, d)
        if second:                                                   # a span: 2025-26, FY 2025-26, FY25-26; the second year must follow the first
            y1, y2 = _fy(first), _fy(second)
            return y2 if y2 == y1 + 1 else None
        return _fy(first) if a else None                             # FY27 -> 2027, FY2026 -> 2026; a bare year alone is not a fiscal year

    m = (re.search(r"\bQ([1-4])\s?(?:of\s|,\s?)?" + fy_pat, t, re.I) or re.search(r"\b([1-4])Q\s?" + fy_pat, t, re.I)
         or re.search(r"\b(first|second|third|fourth|1st|2nd|3rd|4th)\s+quarter\s+(?:of\s+|in\s+)?(?:the\s+)?" + fy_pat, t, re.I))
    fy = fy_of(m, 2) if m else None
    if m and fy and 2000 < fy < 2100:
        q = ORDINAL.get(m.group(1).lower()) or int(m.group(1))
        end = quarter_end(fy, q)
        days = Q4_DAYS if q == 4 else QUARTER_DAYS
        return {"label": f"Q{q} FY{fy % 100:02d}", "since": end + timedelta(days=1), "until": end + timedelta(days=days), "quarter": q, "fy": fy}
    m = re.search(r"\bH([12])\s?" + fy_pat, t, re.I)
    fy = fy_of(m, 2) if m else None
    if m and fy and 2000 < fy < 2100:
        h = int(m.group(1))
        end = quarter_end(fy, 2 if h == 1 else 4)
        return {"label": f"H{h} FY{fy % 100:02d}", "since": end + timedelta(days=1), "until": end + timedelta(days=Q4_DAYS if h == 2 else QUARTER_DAYS),
                "half": h, "fy": fy}
    for m in re.finditer(r"(?<![A-Za-z0-9-])" + fy_pat + r"(?![0-9-])", t, re.I):
        fy = fy_of(m, 1)
        if fy and 2000 < fy < 2100:
            start = date(fy - 1, 4, 1)
            # every document about the year: its quarters' documents (filed from July) and its annual report (filed by about October)
            return {"label": f"FY{fy % 100:02d}", "since": start + timedelta(days=91), "until": date(fy, 3, 31) + timedelta(days=AR_DAYS), "fy": fy}
    low = _norm(t)
    if any(_has(low, w) for w in LATEST_WORDS):
        return {"label": "latest", "latest": True}
    return None


def narrow_for_kind(period: Optional[Dict[str, Any]], kinds: Sequence[str]) -> Optional[Dict[str, Any]]:
    """A year asked of the annual report means the report ABOUT that year (filed after it ends), not the reports filed during it. Pure."""
    if period and period.get("fy") and not period.get("quarter") and not period.get("half") and list(kinds) == ["Annual report"]:
        end = date(period["fy"], 3, 31)
        return {**period, "since": end + timedelta(days=1), "until": end + timedelta(days=AR_DAYS + 90)}
    return period


# ---------------------------------------------------------------------------------------------------- the company
def name_keys(name: str) -> List[str]:
    """The ways a filed company name is written in a question: 'HDFC Bank Limited' -> ['hdfc bank']; 'Larsen & Toubro Ltd.' -> ['larsen & toubro',
    'larsen and toubro']. Pure."""
    base = _norm(_NAME_DROP.sub(" ", name))
    keys = [base] if len(base) >= 4 else []
    if "&" in base:
        keys.append(re.sub(r"\s*&\s*", " and ", base))
    return [k for k in dict.fromkeys(keys) if k]


def companies_in(question: str, known: Dict[str, str], limit: int = 5) -> List[str]:
    """The companies a question names, among `known` (symbol -> filed name), in the order they appear. A symbol counts when written as a word
    (any case for symbols of 4+ letters that are not English words; capitals for shorter ones, so 'ITC' and 'LT' but never 'it' or 'lt');
    a name counts when its key is in the question. Pure."""
    low = _norm(question)
    hits: List[Tuple[int, str]] = []
    for sym, name in known.items():
        pos = -1
        if sym in ACRONYMS:
            m = None
        else:
            m = re.search(r"(?<![A-Za-z0-9])" + re.escape(sym) + r"(?![A-Za-z0-9])", question)
        if m:
            pos = m.start() / max(1, len(question))
        elif len(sym) >= 5 and sym.lower() not in COMMON:
            # any case, but written as a name ("Reliance", "Infosys"): never the plain word ("reliance on debt")
            m = re.search(r"(?<![A-Za-z0-9])" + re.escape(sym) + r"(?![A-Za-z0-9])", question, re.I)
            pos = m.start() / max(1, len(question)) if (m and m.group(0)[0].isupper()) else -1
        if pos < 0:
            for k in name_keys(name or ""):
                m = re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", low)
                if m:
                    pos = m.start() / max(1, len(low))
                    break
        if pos >= 0:
            hits.append((pos, sym))
    hits.sort()
    out: List[str] = []
    for _, s in hits:
        if s not in out:
            out.append(s)
    return out[:limit]


# finance words written in capitals that are never read as a company's symbol
ACRONYMS = {"EPS", "PAT", "PBT", "NIM", "NII", "ROE", "ROA", "ROCE", "GST", "EBIT", "EBITDA", "CASA", "GNPA", "NNPA", "PCR", "CAGR", "YOY", "QOQ",
            "FY", "AR", "PE", "PB", "EV", "AUM", "SIP", "NAV", "IPO", "CEO", "CFO", "MD", "USD", "INR", "RBI", "SEBI", "NSE", "BSE", "GDP", "ESG",
            "OPM", "NPM", "CAPEX", "OPEX", "FCF", "EMI", "LTV", "ARPU", "CET", "LCR", "CRAR", "RWA", "OCF", "DSO", "ESOP", "QIP", "OFS", "FPI",
            "FII", "DII", "MF", "ETF", "IT", "AI", "US", "UK", "EU", "OK"}
COMMON = {"titan", "trent", "delta", "unity", "orient", "global", "prime", "power", "steel", "bank", "india", "infra", "metro", "royal",
          "jubilant", "vision", "future", "union", "vista", "nexus", "atlas", "alpha", "gold", "silver", "ideal", "smart", "solar", "think"}

_known: Dict[str, Any] = {"at": 0.0, "map": {}}
KNOWN_SECONDS = 3600


async def known_companies(store: Any) -> Dict[str, str]:
    """Symbol -> filed name for every company with a kept document (an hour's cache; one small query)."""
    if store is None:
        return {}
    if _known["map"] and time.monotonic() - _known["at"] < KNOWN_SECONDS:
        return _known["map"]
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT d.symbol, coalesce(c.name, d.symbol) AS name FROM (SELECT DISTINCT symbol FROM document_pages) d "
                                "LEFT JOIN companies c ON c.symbol = d.symbol")
    _known.update(at=time.monotonic(), map={r["symbol"]: r["name"] for r in rows})
    return _known["map"]


# ---------------------------------------------------------------------------------------------------- the plan
def plan(question: str, given: Dict[str, Any], known: Dict[str, str], today: Optional[date] = None) -> Dict[str, Any]:
    """What to search: what the model passed wins; what it left out is read from the question (and from `period` if it passed one). Pure."""
    syms = [s.strip().upper() for s in str(given.get("symbols") or given.get("symbol") or "").split(",") if s.strip()][:5]
    found = {"companies": "given" if syms else None, "document": None, "period": None}
    if not syms and known:
        syms = companies_in(question, known)
        found["companies"] = "question" if syms else None
    kinds = [given["document"]] if given.get("document") in KINDS else []
    if kinds:
        found["document"] = "given"
    else:
        kinds = kinds_in(question)
        found["document"] = "question" if kinds else None
    period = None
    if given.get("period"):
        period = period_in(str(given["period"]), today)
        found["period"] = "given" if period else None
    if period is None:
        period = period_in(question, today)
        found["period"] = "question" if period else None
    period = narrow_for_kind(period, kinds)
    since = given.get("since") or (period or {}).get("since")
    until = given.get("until") or (period or {}).get("until")
    if isinstance(since, str):
        since = date.fromisoformat(since)
    if isinstance(until, str):
        until = date.fromisoformat(until)
    return {"symbols": syms, "kinds": kinds, "since": since, "until": until, "latest": bool((period or {}).get("latest") or given.get("latest")),
            "period": (period or {}).get("label"), "found": found}


def steps(p: Dict[str, Any]) -> List[Tuple[str, Dict[str, Any]]]:
    """The searches to try in turn: the full plan, then without the period, then without the kind of document. Never drops the company: a page of
    another company is never an answer about this one. Pure."""
    out: List[Tuple[str, Dict[str, Any]]] = [("", p)]
    if p.get("since") or p.get("until") or p.get("latest"):
        p = {**p, "since": None, "until": None, "latest": False, "period": None}
        out.append(("period", p))
    if p.get("kinds"):
        p = {**p, "kinds": []}
        out.append(("document", p))
    return out


def describe(p: Dict[str, Any], widened: Sequence[str]) -> Dict[str, Any]:
    """What the search narrowed by, for the answer and the trace."""
    return {"companies": p["symbols"] or "all", "document": p["kinds"] or "all", "period": p.get("period") or "any",
            "filedFrom": p["since"].isoformat() if p.get("since") else None, "filedTo": p["until"].isoformat() if p.get("until") else None,
            "latestOnly": bool(p.get("latest")), "readFrom": p["found"], "widened": list(widened)}
