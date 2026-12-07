"""The Global Desk's widget layer (Part 25, docs/WORLD.md): live FX, crypto, CFD world indices and the economic calendar from TradingView's free web
components, loaded in the visitor's browser at no server cost.

The server holds configuration only. Each widget is a row of the source register (`world_sources`, kind "widget") whose `widget` column (migration
182, written from world/register_data.py) is its symbol map: the slot of the page it fills, the custom element, fixed attributes, the symbols with
FinLit's own labels, and the keys of FinLit's own /api/global-markets rows that stand in as the fallback tile. GET /api/world/widgets serves them
with the partner referral id (TRADINGVIEW_REFERRAL_ID in the server's environment; unset = TradingView's own links). A widget an administrator
switches off in the Console (World sources) is served as off with its reason, and the page shows the fallback tile.

The page's one wrapper (frontend components/world/LiveWidget.tsx) loads the script only when the widget is on screen (desktop) or on a tap (phones),
passes the site's theme, the locale and these symbols, and falls back to FinLit's own figures when the script is blocked, fails or is slow.
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from typing import Any, Dict, Iterable, List, Optional

SCRIPT_HOST = "https://widgets.tradingview-widget.com"    # every widget's ES module and its data frame; allowed in the site's CSP (finlit/web.py)
LOCALE = "en"                                               # the path segment of the script address (/w/en/...): the site is in English
CACHE_KEY = "world:widgets:v1"
CACHE_SECONDS = 300
REFERRAL_ENV = "TRADINGVIEW_REFERRAL_ID"
_REF = re.compile(r"^[A-Za-z0-9_-]{1,40}$")
# Where a symbol in a widget leads when the referral id is set: the symbol's page on TradingView, carrying the partner id. Unset: the widget's default.
SYMBOL_URL = "https://www.tradingview.com/symbols/{tvexchange}-{tvsymbol}/?aff_id=%s"
OFF_WHY = "FinLit has paused this live widget."
WHAT = {"strip": "Live FX, crypto and index CFD prices", "board": "Live board: India abroad, indices, FX, commodities and crypto",
        "calendar": "Economic calendar"}


def referral_id(settings: Any = None) -> Optional[str]:
    """The TradingView partner id from the server's environment, or None (unset or not a plain id)."""
    raw = (getattr(settings, "tradingview_referral_id", None) or os.getenv(REFERRAL_ENV, "")).strip()
    return raw if _REF.match(raw) else None


def _map(raw: Any) -> Optional[Dict[str, Any]]:
    if raw is None:
        return None
    if isinstance(raw, (str, bytes)):
        try:
            raw = json.loads(raw)
        except ValueError:
            return None
    return raw if isinstance(raw, dict) else None


def public_widget(r: Dict[str, Any], delay_label: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """One widget as the page needs it, or None when the row carries no usable symbol map."""
    w = _map(r.get("widget"))
    if not w or w.get("slot") not in WHAT:
        return None
    pairs = [{"symbol": s, "label": l} for s, l in (w.get("symbols") or [])]
    sections = [{"name": n, "symbols": [{"symbol": s, "label": l} for s, l in syms]} for n, syms in (w.get("sections") or [])]
    on = r.get("status") == "active" and bool(r.get("enabled", True))
    return {"id": r["id"], "slot": w["slot"], "element": w["element"], "name": r["name"], "what": WHAT[w["slot"]],
            "attrs": dict(w.get("attrs") or {}), "symbols": pairs, "sections": sections, "fallback": list(w.get("fallback") or []),
            "delay": delay_label.get(r["delay"], r["delay"]), "attribution": r["attribution"], "limits": r["limits"],
            "on": on, "why": None if on else OFF_WHY}


def build(rows: Iterable[Dict[str, Any]], delay_label: Dict[str, str], referral: Optional[str], now: Optional[datetime] = None) -> Dict[str, Any]:
    """Every widget by its slot (the first of a slot by priority that is switched on wins; else the first), the referral id, script host and locale."""
    by_slot: Dict[str, List[Dict[str, Any]]] = {}
    for r in sorted(rows, key=lambda r: (r.get("priority") or 1, r["id"])):
        if r.get("method") != "widget" or r.get("status") == "retired":
            continue
        w = public_widget(r, delay_label)
        if w:
            by_slot.setdefault(w["slot"], []).append(w)
    widgets = {slot: next((w for w in ws if w["on"]), ws[0]) for slot, ws in by_slot.items()}
    return {"widgets": widgets, "referral": referral, "symbolUrl": (SYMBOL_URL % referral) if referral else None,
            "scriptHost": SCRIPT_HOST, "locale": LOCALE, "asOf": (now or datetime.now(timezone.utc)).isoformat()}
