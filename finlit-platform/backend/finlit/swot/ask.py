"""FinLit AI and the portfolio summary (task #551): "Summarise my portfolio (SWOT)" in the assistant returns the same cached summary the portfolio pages
show (no new figures, no model call, no question used), with its figures handed back for follow-ups (the panel sends them with the next question, as
for "What's new in my holdings?"). An advice question asked after it ("so which fund should I exit?", the spec's T9) is declined politely, without
the model, pointing to the summary's own comparison facts and the Compare page.

Information only, not investment advice.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from . import words as w

QUESTION = "Summarise my portfolio (SWOT)"
_SWOT = re.compile(r"\bswot\b|\b(summari[sz]e|summary of|sum up|review|overview of|strengths and weaknesses of)\s+(?:my|mere|meri|mera)\s+(?:own\s+)?"
                   r"(portfolio|holdings?|investments?|funds?|mutual funds?|stocks?|shares?)\b", re.I)
_NOT = re.compile(r"\b(how (?:do|can|to)|add|import|upload|delete|remove)\b", re.I)
_FUNDS = re.compile(r"\b(funds?|mutual|mf|sip)\b", re.I)
_STOCKS = re.compile(r"\b(stocks?|shares?|equity|equities)\b", re.I)
_ADVICE = re.compile(r"\b(which|what)\s+(?:(?:one|fund|funds|stock|stocks|share|shares|holding|holdings)\s+)?(?:should|shall|do|must|to)\s+i\s+"
                     r"(exit|sell|switch|hold|keep|buy|add|redeem|drop|book|cut|reduce|stop)\b"
                     r"|\bshould\s+i\s+(exit|sell|switch|hold|keep|buy|add|redeem|drop|book|cut|reduce|stop)\b"
                     r"|\b(exit|sell|switch|redeem|drop)\s+(?:which|what)\b", re.I)
DECLINE = ("I can't make that choice between your funds or stocks for you: it depends on your goals, tax position and timing, and FinLit describes "
           "rather than advises.")
PAGE = {"mf": ("/mf-portfolio", "Mutual fund portfolio"), "eq": ("/holdings", "Equity portfolio"), "combined": ("/my-investments", "All my investments")}
LINKS = {"compare": ("/funds/compare", "Compare"), "overlap": ("/mf-portfolio", "Overlap"), "funds": ("/funds", "Mutual funds"), "sectors": ("/sectors", "Sector Pulse"),
         "results": ("/results", "Results"), "mfportfolio": PAGE["mf"], "holdings": PAGE["eq"], "myinvestments": PAGE["combined"], "etfportfolio": ("/etf-portfolio", "ETF portfolio"), "etf": ("/etf-portfolio", "ETF portfolio")}


MAX_Q = 600  # a question is short; the patterns never run on more than this


def asks_swot(question: str) -> bool:
    q = (question or "")[:MAX_Q]
    return bool(_SWOT.search(q)) and not _NOT.search(q.replace("summarise", "").replace("summarize", ""))


def asks_advice_after(question: str, history: List[Any]) -> bool:
    """T9: an advice question ("which fund should I exit?") right after a portfolio summary in the same chat."""
    if not _ADVICE.search((question or "")[:MAX_Q]):
        return False
    return any(getattr(t, "role", None) == "assistant" and "Worth reviewing first" in (getattr(t, "content", "") or "") for t in history or [])


def kind_for(question: str, tabs: List[str]) -> Optional[str]:
    f, s = bool(_FUNDS.search(question or "")), bool(_STOCKS.search(question or ""))
    if f and not s and "mf" in tabs:
        return "mf"
    if s and not f and "eq" in tabs:
        return "eq"
    for k in ("combined", "mf", "eq"):
        if k in tabs:
            return k
    return None


def link_of(item: Dict[str, Any]) -> Dict[str, str]:
    ref = item.get("ref") or {}
    if item.get("page") == "fund" and ref.get("code"):
        return {"to": f"/funds/{ref['code']}", "label": "Mutual fund page"}
    if item.get("page") == "stock" and ref.get("symbol"):
        return {"to": f"/stocks/{ref['symbol']}", "label": "Stock page"}
    if item.get("page") == "compare" and ref.get("codes"):
        return {"to": "/funds/compare?ids=" + ",".join(str(c) for c in ref["codes"]), "label": "Compare"}
    to, label = LINKS.get(item.get("page") or "", ("/mf-portfolio", "Portfolio"))
    return {"to": to, "label": label}


def answer(s: Dict[str, Any]) -> Dict[str, Any]:
    """The summary as an assistant answer: {text, pages, figures, disclaimer}."""
    to, label = PAGE[s["kind"]]
    if s.get("status") == "empty":
        return {"text": s.get("message") or "Add your holdings to get a summary.", "pages": [{"to": to, "label": label}], "figures": None, "disclaimer": w.DISCLAIMER}
    lines = [f"**{s['headline']}**", ""]
    if (s.get("snapshot") or {}).get("text"):
        lines += [s["snapshot"]["text"], ""]
    if s.get("goalNote"):
        lines += [s["goalNote"], ""]
    if s.get("note"):
        lines += [s["note"], ""]
    names = {"S": "Strengths", "W": "Weaknesses", "O": "Opportunities (things to look into)", "T": "Threats"}
    for q in ("S", "W") if s.get("status") == "few" else ("S", "W", "O", "T"):
        lines.append(f"**{names[q]}**")
        pts = s["points"][q]
        lines += [f"- {p['text']}" for p in pts] if pts else [f"- {w.NOTHING}"]
        lines.append("")
    if s.get("review"):
        lines.append("**Worth reviewing first**")
        lines += [f"- {r['text']} ({link_of(r)['label']})" for r in s["review"]]
        lines.append("")
    dates = " · ".join(d["text"] + (" (older than usual)" if d.get("stale") else "") for d in s.get("dates") or [])
    if dates:
        lines.append(f"Data: {dates}.")
    pages = [{"to": f"{to}#ai-summary", "label": f"{label}: AI summary"}] + [link_of(r) for r in s.get("review") or []]
    seen, uniq = set(), []
    for p in pages:
        if p["to"] not in seen:
            seen.add(p["to"])
            uniq.append(p)
    figs = []
    for q in "SWOT":
        for p in s["points"][q]:
            figs.append(f"{p.get('holding') or p['focus']}: {p['valueText']} ({p['focus']}, {p.get('asOf') or ''})")
    figures = ("Portfolio summary (SWOT) figures: " + "; ".join(figs))[:590] if figs else None
    return {"text": "\n".join(lines).strip(), "pages": uniq[:4], "figures": figures, "disclaimer": w.DISCLAIMER}


def decline(s: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """T9: no choice made for the member; the summary's own comparison facts and the Compare page instead."""
    lines = [DECLINE, ""]
    facts = (s or {}).get("review") or []
    if facts:
        lines.append("What your summary flags for a closer look:")
        lines += [f"- {r['text']} ({link_of(r)['label']})" for r in facts]
        lines.append("")
    lines.append("The Compare page puts funds side by side on returns, costs, risk and overlap, so you can weigh them yourself; a SEBI-registered "
                 "investment adviser can help with the decision.")
    pages = [{"to": "/funds/compare", "label": "Compare"}] + [link_of(r) for r in facts]
    return {"text": "\n".join(lines), "pages": pages[:4], "figures": None, "disclaimer": w.DISCLAIMER}


async def lookup(app, ctx, question: str, history: List[Any]) -> Optional[Dict[str, Any]]:
    """The assistant's answer for a SWOT question or the T9 advice question after it; None for any other question (answered as before)."""
    swot_q = asks_swot(question)
    advice = not swot_q and asks_advice_after(question, history)
    if not swot_q and not advice:
        return None
    from .api import summary_for, tabs_for
    t = await tabs_for(app, ctx)
    k = kind_for(question, t["tabs"])
    if k is None:
        return {"text": "The portfolio summary is part of the plans with a portfolio (Mutual Fund + ETF, Equity Portfolio, combined, Gold and Platinum).",
                "pages": [{"to": "/plans", "label": "Plans"}], "figures": None, "disclaimer": w.DISCLAIMER}
    if k != "combined" and not t["counts"].get(k) and t["counts"].get("eq" if k == "mf" else "mf") and ("eq" if k == "mf" else "mf") in t["tabs"]:
        k = "eq" if k == "mf" else "mf"
    s = await summary_for(app, ctx.user_id, k, {"years": None, "risk": None})
    return decline(s) if advice else answer(s)
