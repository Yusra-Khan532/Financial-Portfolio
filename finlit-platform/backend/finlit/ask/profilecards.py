"""COM company profile cards (B3, 22 Dec 2026; the coordinator's split with B7 of OWN-AI's no-key gap list): "What does TCS do?", "What are
Reliance's business segments?", "HCLTech revenue by geography". One company named and nothing else asked (no why, no comparison, no change over
time, no forecast, no advice). Two no-model cards, every line with its source and date:

- about: the company brief's published About lines (ask/briefs.py, task #883: written only from the company's own filings, each line with its
  document and PDF page; the brief route serves only a published brief that passed its citation checks) and the company's NSE classification.
  No published brief: no card (the ladder goes on, as before).
- mix: the company's revenue by segment or by geography from its own quarterly results filings (finlit/kpireg/mix.py, task #889): the newest
  quarter that has values, each segment's share of the sum of the segments and its revenue as printed, and the filing it was copied from (filed
  date, page). A company that prints only the other kind gets the mix route's own reason, beside the kind it prints.

Describes the company's own filings; never advises. Pure helpers tested in tests/test_profile_cards_com.py.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence

from ..report_format import day_text
from . import briefs as BR
from . import companies as C

ABOUT = re.compile(r"\bwhat (?:does|do) .+? do\b|\bwhat (?:business|businesses|line of business|kind of (?:company|business)|sort of (?:company|"
                   r"business)) (?:is|are|does) .+?(?: in)?\b|\bwhat (?:is|are) .+?'s? (?:business(?:es)?|line of business|core business)\b(?! segments?| mix| "
                   r"verticals?| model)|\bwhat (?:is|are) .+?'s? business model\b|\bdescribe .+?'s? business\b(?! segments?| mix)|\bwhat .+? does\b|\bwhat is .+? (?:known for|in the business of)\b")
BUSINESS = re.compile(r"\b(?:business |operating |reportable )?segments?\b|\brevenue (?:mix|split|breakdown|break-up|break up|by segments?|by "
                      r"business(?:es)?|by vertical)\b|\bsegment(?:al)? (?:mix|revenue|split|breakdown)\b|\bbusiness mix\b|\bverticals?\b")
GEOGRAPHY = re.compile(r"\b(?:revenue|sales|income)? ?(?:by|across) (?:geography|geographies|region|regions|country|countries|markets?)\b|"
                       r"\bgeographic(?:al)? (?:mix|split|breakdown|revenue|segments?|spread)\b|\bgeography (?:mix|split|wise)\b|"
                       r"\bwhere does .+? (?:earn|make|get) (?:its |their )?(?:money|revenue|sales)\b")
# "Where does it sell?" is where its revenue is earned (its geography), never "sell" the advice word (B3's launch pass, 23 Dec 2026).
SELLS = re.compile(r"\bwhere (?:does|do) (.+?) sell\b(?: (?:its|their) (?:products|goods|services|wares))?")
# "Where does its revenue come from?": the revenue mix (by segment, the way the company is managed).
REVENUE_FROM = re.compile(r"\bwhere (?:does|do) (?:most of )?.+? (?:revenues?|sales|income) come from\b|\b(?:revenues?|sales) comes? from\b")
# Anything beyond describing the company as its filings print it goes to the written answer.
OTHER = re.compile(r"\b(?:why|should|buy|sell|hold|target|forecast|predict|will|would|outlook|future|expect|next (?:year|quarter)|compare[sd]?|"
                   r"comparison|vs|versus|better|best|worst|peers?|rivals?|competitors?|today|now|grow(?:th|n|ing|s)?|grew|rise|rising|fall|fell|"
                   r"falling|change[sd]?|trend|history|over (?:the )?(?:years|quarters)|risks?|valuation|price|share price|dividend|"
                   r"good|bad|safe|worth)\b")

MOST_ABOUT = 4
MOST_SEGMENTS = 8


def norm(question: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9&'.\- ]+", " ", (question or "").lower().replace("’", "'")).split())


def asks_profile(question: str) -> Optional[str]:
    """What the question asks, so a card answers all of it (B3's launch run, 22 Dec 2026: never half a card): 'about', 'business', 'geography',
    'both' (segment and geography), 'about+business' or 'about+geography'; None for anything else. Pure: tested."""
    q = SELLS.sub(r"where does \1 earn revenue", norm(question))
    if not q or OTHER.search(q):
        return None
    geo, bus, about = bool(GEOGRAPHY.search(q)), bool(BUSINESS.search(q) or REVENUE_FROM.search(q)), bool(ABOUT.search(q))
    if geo and bus:
        return "both" if not about else None          # three asks in one: the written answer
    if about and (geo or bus):
        return "about+geography" if geo else "about+business"
    if geo:
        return "geography"
    if bus:
        return "business"
    return "about" if about else None


def _day(iso: Any) -> str:
    try:
        return day_text(date.fromisoformat(str(iso)[:10])) if iso else ""
    except ValueError:
        return ""


def _brief_source(keys: Sequence[str], documents: Dict[str, Any]) -> str:
    """'Annual report 2025-26, 12 Jun 2026, p.2, p.4' for the 'AR p.2', 'AR p.4' a brief line cites: each document once, in order, its pages
    together. Pure: tested."""
    order: List[str] = []
    pages: Dict[str, List[str]] = {}
    for k in keys:
        m = re.match(r"^(\S+)(?: p\.(\d+))?$", str(k))
        if not m or not isinstance(documents.get(m.group(1)), dict):
            continue
        if m.group(1) not in pages:
            order.append(m.group(1))
            pages[m.group(1)] = []
        if m.group(2) and f"p.{m.group(2)}" not in pages[m.group(1)]:
            pages[m.group(1)].append(f"p.{m.group(2)}")
    out = []
    for key in order:
        d = documents[key]
        when = _day(d.get("date"))
        out.append(", ".join([str(d.get("title") or d.get("kind") or "Company filing")] + ([when] if when else []) + pages[key]))
    return "; ".join(out)


def about_card(sym: str, brief: Dict[str, Any], cls: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The about card from the brief tool's compact answer (briefs.compact) and the NSE classification row, or None when there is no published
    brief or none of its About lines can be sourced. Pure: tested."""
    if not isinstance(brief, dict) or brief.get("unavailable") or not brief.get("about"):
        return None
    docs = brief.get("documents") or {}
    name = brief.get("name") or sym
    rows = []
    for a in brief["about"]:
        src = _brief_source(a.get("sources") or [], docs)
        if src:                                     # a line without a source is never printed
            rows.append(f"- {a['text']} [{src}]")
        if len(rows) >= MOST_ABOUT:
            break
    if not rows:
        return None
    checked = "reviewed by a person" if brief.get("status") == "reviewed" else "checked against its sources"
    when = _day(brief.get("asOf"))
    lines = [f"{name} ({sym}): what the company does, from FinLit's brief written from its own filings ({checked}" + (f", as of {when}" if when else "") + "):"]
    lines += rows
    if isinstance(cls, dict) and cls.get("industry"):
        levels = [cls.get(k) for k in ("macro_sector", "sector", "industry", "basic_industry") if cls.get(k)]
        cwhen = _day(cls.get("updated_at"))
        lines.append(f"- NSE classification: {' › '.join(levels)} [NSE industry classification" + (f", {cwhen}" if cwhen else "") + "]")
    return {"kind": "profile", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}#about", "label": f"{sym}: About"}],
            "sources": ["get_company_brief"], "shared": False, "subject": {"kind": "company", "id": sym}}


def _cite(cell: Dict[str, Any]) -> str:
    """'Results filing for Q2 FY27, filed 14 Oct 2026, p.5' from a mix cell's document. Pure: tested."""
    d = cell.get("document") or {}
    parts = [f"Results filing for {cell.get('period')}" if cell.get("period") else "Results filing"]
    when = _day(d.get("filed"))
    if when:
        parts.append(f"filed {when}")
    if d.get("page"):
        parts.append(f"p.{d['page']}")
    return ", ".join(parts)


def _revenue(cell: Dict[str, Any]) -> str:
    v, unit = cell.get("revenue"), cell.get("unit")
    if not isinstance(v, (int, float)) or not unit:
        return ""
    return f", {v:,.2f}".rstrip("0").rstrip(".") + f" {unit} as printed"


def mix_card(sym: str, body: Dict[str, Any], kind: str) -> Optional[Dict[str, Any]]:
    """The revenue-mix card from the mix route's answer (kpireg/mix.company_mix) for the kind asked ('business', 'geography' or 'both'), or
    None when the company has no segment table FinLit read. A kind the company does not print: the route's reason, then the kind it prints.
    Pure: tested."""
    mix = body.get("mix") or {}
    if kind == "both":
        if "business" in mix and "geography" in mix:
            return combined_card(mix_card(sym, body, "business"), mix_card(sym, body, "geography"), kind="mix")
        return mix_card(sym, body, "geography" if "business" in mix else "business")   # the reason for the missing half, then the other
    name = body.get("name") or sym
    note = None
    if kind not in mix:
        other = "geography" if kind == "business" else "business"
        why = ((body.get("missing") or {}).get(kind) or {}).get("why")
        if other not in mix or not why:
            return None
        note, kind = why, other
    block = mix[kind]
    segs = block.get("segments") or []
    labels = block.get("quarters") or []
    at = next((i for i in range(len(labels)) if any(i < len(s.get("quarters") or []) and (s["quarters"][i] or {}).get("share") is not None
                                                    for s in segs)), None)
    if at is None:
        return None
    rows = [(s["segment"], s["quarters"][at]) for s in segs if at < len(s.get("quarters") or []) and s["quarters"][at].get("share") is not None]
    if len(rows) < 2:
        return None
    rows.sort(key=lambda r: -float(r[1]["share"]))
    lines = []
    if note:
        lines.append(f"- {note} [FinLit company mix: {name}]")
    lines.insert(0, f"{name} ({sym}), {str(block.get('title') or 'Revenue mix').lower()}, {labels[at]}: each segment's share of the sum of the "
                    f"segments the company prints, from its own quarterly results filing:")
    for seg, cell in rows[:MOST_SEGMENTS]:
        lines.append(f"- {seg}: {cell.get('shareText') or format(float(cell['share']), '.1f') + '%'}{_revenue(cell)} [{_cite(cell)}]")
    if len(rows) > MOST_SEGMENTS:
        lines.append(f"- {len(rows) - MOST_SEGMENTS} more segments on the company report [FinLit company mix: {name}]")
    pages = [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}]
    d = rows[0][1].get("document") or {}
    if d.get("link") and d.get("page"):
        from .figcheck import filing_id
        pages.append({"to": f"/filing/{filing_id(d['link'])}/{int(d['page'])}"[:199], "label": f"Results filing p.{d['page']} ({labels[at]})"[:80]})
    return {"kind": "mix", "text": "\n".join(lines), "pages": pages, "sources": ["search_documents"], "shared": False,
            "subject": {"kind": "company", "id": sym}}


def combined_card(first: Optional[Dict[str, Any]], second: Optional[Dict[str, Any]], kind: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Two cards that together answer one question, as one card; None when either is missing (never half an answer). Pure: tested."""
    if not first or not second:
        return None
    pages = list(first.get("pages") or []) + [p for p in second.get("pages") or [] if p not in (first.get("pages") or [])]
    return {**first, "kind": kind or first["kind"], "text": first["text"] + "\n" + second["text"], "pages": pages[:4],
            "sources": sorted(set(first.get("sources") or []) | set(second.get("sources") or []))}


# On a company page, "the company", "it" or "this business" is the page's company (B3's launch pass, 23 Dec 2026: "What does the company do and
# where does it sell?" asked on a page got no card).
POINTS = re.compile(r"\b(?:it|its|(?:the|this) (?:company|business|firm|bank|lender|stock|group)'?s?)\b")


def page_subject(question: str, page_symbol: Optional[str]) -> Optional[str]:
    """The page's company, when the question points at it and names no other (even one the index does not resolve). Pure: tested."""
    from .pagecards import OTHER_NAME, wrong_subject
    if not page_symbol or not POINTS.search(norm(question)) or OTHER_NAME.search(question or "") or wrong_subject(question):
        return None
    return page_symbol.upper()


async def profile_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The profile card for a question naming one company (or pointing at the page's company), or None (another ask, not one company, no
    published brief, no segment table)."""
    kind = asks_profile(question)
    if kind is None:
        return None
    names, symbols = await C.load(gw)
    found = C.find(question, names, symbols, limit=2)
    if not found and page_subject(question, page_symbol):
        found = [page_subject(question, page_symbol)]
    if len(found) != 1:
        return None
    sym = found[0]
    about = None
    if kind.startswith("about"):
        brief = BR.compact(await gw.json(BR.ROUTE.format(s=sym), subject=f"The company brief of {sym}"))
        try:
            cls = await gw.json(f"/api/taxonomy/company/{sym}", subject="The classification")
        except Exception:         # the brief stands without its classification line
            cls = None
        about = about_card(sym, brief, cls)
        if kind == "about" or about is None:
            return about
    mix = mix_card(sym, await gw.json(f"/api/company-mix/{sym}", subject=f"The revenue mix of {sym}"), kind.split("+")[-1])
    return combined_card(about, mix) if about is not None else mix
