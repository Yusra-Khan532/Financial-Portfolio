"""Institutions' share of one company, from FinLit's own shareholding pattern, as a no-model card (22 Dec 2026, B3; the Iris head-to-head's
COM-31, "Have FIIs or mutual funds been buying or selling this stock?").

The card reads the company's shareholding pattern as FinLit keeps it (the MCP tool get_shareholding, the company page's Ownership section, the
member's plan applied) and states, for foreign institutions (FII) and domestic institutions (DII), their share of the company at the latest
quarter and its change from the quarter before and from a year before, each with its quarter. It describes and never advises, and it says what
these shares cannot tell: a change in a share of the company is not the same as net buying or selling (new shares change it too), and FinLit's
pattern counts mutual funds within domestic institutions (no separate mutual-fund line). The company is the one the question names, else the
page's. Pure helpers tested in tests/test_holding_card.py."""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

from . import companies as C

WHO = re.compile(r"\b(?:fiis?|fpis?|diis?|foreign (?:portfolio )?(?:investors|institutions|funds)|domestic institutions?|institutional "
                 r"(?:investors|holding|stake)|institutions|mutual funds?|mfs)\b", re.I)
WHAT = re.compile(r"\b(?:buy(?:ing)?|bought|sell(?:ing)?|sold|holding|holdings|hold|stake|own(?:s|ed)?|share(?:holding)?|increas\w*|decreas\w*|"
                  r"rais\w*|cut\w*|going (?:up|down)|added|trimmed|exit\w*)\b", re.I)
NOT = re.compile(r"\b(?:should|shall|recommend|good time|worth|why|this (?:month|week)|today|market|indian (?:stocks|equities|markets)|"
                 r"index|sensex|nifty|sector)\b", re.I)
GROUPS: Tuple[Tuple[str, str], ...] = (("fii", "Foreign institutions (FII)"), ("dii", "Domestic institutions (DII, mutual funds included)"))


def asks_holding(question: str) -> bool:
    """A question about institutions' holding of one company (not the market's flows, not why, not advice). Pure: tested."""
    q = question or ""
    return 0 < len(q) <= 160 and WHO.search(q) is not None and WHAT.search(q) is not None and NOT.search(q) is None


def subject(question: str, names: List[Tuple[str, str, bool]], symbols: set, page_symbol: Optional[str]) -> Optional[str]:
    """The one company the question names, else the page's company; None for none or two. Pure: tested."""
    found = C.find(question, names, symbols, limit=2)
    if len(found) == 1:
        return found[0]
    return page_symbol if not found and page_symbol else None


def _change(now: float, before: Optional[float], when: str) -> str:
    if before is None:
        return ""
    d = round(now - before, 1)
    if d == 0:
        return f"unchanged from {when}"
    return f"{'up' if d > 0 else 'down'} {abs(d):.1f} points from {when}"


def card(name: str, sym: str, own: Dict[str, Any], as_of: Optional[str]) -> Optional[Dict[str, Any]]:
    """The card from a shareholding pattern {periods, series}, or None (no quarter, no institution series). Pure: tested."""
    periods: List[str] = list(own.get("periods") or [])
    series: Dict[str, List[Optional[float]]] = own.get("series") or {}
    if not periods:
        return None
    src = f"FinLit shareholding · {as_of}" if as_of else "FinLit shareholding"
    lines = [f"{name} ({sym}), institutions' share of the company, from its shareholding pattern:"]
    for key, label in GROUPS:
        vals = list(series.get(key) or [])
        if len(vals) != len(periods) or vals[-1] is None:
            continue
        now = float(vals[-1])
        parts = [p for p in (_change(now, vals[-2] if len(vals) >= 2 else None, periods[-2] if len(periods) >= 2 else ""),
                             _change(now, vals[-5] if len(vals) >= 5 else None, periods[-5] if len(periods) >= 5 else "")) if p]
        if len(parts) == 2 and parts[0].split(" ")[0] == parts[1].split(" ")[0] and parts[0] != "unchanged":
            parts[1] = parts[1].split(" ", 1)[1]                    # "down 0.2 points from Jun 2026 and 1.6 points from Sep 2025"
        lines.append(f"- {label}: {now:.1f}% at {periods[-1]}" + (", " + " and ".join(parts) if parts else "") + f" [{src}]")
    if len(lines) == 1:
        return None
    lines.append("- A change in a group's share of the company is not the same as net buying or selling: new shares change it too, and "
                 "FinLit's pattern counts mutual funds within domestic institutions. [FinLit shareholding: how to read it]")
    return {"kind": "holding", "text": "\n".join(lines), "pages": [{"to": f"/stocks/{sym}", "label": f"{sym} company report"}],
            "sources": ["get_shareholding"], "shared": False, "subject": {"kind": "company", "id": sym}}


async def holding_card(gw: Any, question: str, page_symbol: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """The card for an institutional-holding question about one company, or None. Reads the company's name and its shareholding pattern."""
    if not asks_holding(question):
        return None
    names, symbols = await C.load(gw)
    sym = subject(question, names, symbols, page_symbol)
    if not sym:
        return None
    import asyncio
    from . import tools
    got, quote = await asyncio.gather(tools.run(gw, "get_shareholding", {"symbol": sym}), tools.run(gw, "get_stock_quote", {"symbol": sym}))
    env = _env(got)
    if env is None:
        return None
    qenv = _env(quote) or {}
    name = ((qenv.get("data") or {}).get("name")) or sym                 # the company's own name, as its report shows it
    return card(name, sym, env.get("data") or {}, env.get("asOf"))


def _env(got: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    if not got or got.get("error"):
        return None
    try:
        env = json.loads(got["text"])
    except (TypeError, ValueError):
        return None
    return env if isinstance(env, dict) else None
