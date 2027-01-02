"""alerts.json, the one place for every alert's name, text and choices (the pack's 3-spec/alerts.json, unchanged), read once and checked when the module is
loaded: a broken file stops with a clear error. What the file does not say, which plan an alert is part of, stands in TIER below: the tiers of today's alerts
(alertengine.METRICS) and of the tools that show the same figures, so no plan gains or loses anything.
"""
from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional

PATH = Path(__file__).with_name("alerts.json")
CHANNELS = ("whatsapp", "dashboard", "community")
KINDS = ("stock", "fund", "etf", "index")

TIER: Dict[str, str] = {
    "dma_50_cross": "silver", "dma_200_cross": "silver", "profit_up": "silver", "profit_down": "silver", "sales_up": "silver", "pe_below": "silver",
    "dividend_yield_above": "silver", "promoter_sell": "silver", "pledge_up": "silver", "fii_buy": "silver", "fii_sell": "silver", "insider_trade": "silver",
    "prism_below": "gold", "superinvestor_trade": "gold", "fund_score_fall": "gold", "fund_score_below": "gold",
    "prism_score_change": "gold", "fund_score_change": "gold",
}


class CatalogError(ValueError):
    pass


def _need(ok: bool, what: str) -> None:
    if not ok:
        raise CatalogError(f"alerts.json is not valid: {what}")


def check(raw: Dict[str, Any]) -> Dict[str, Any]:
    auto, ready = raw.get("automatic"), raw.get("ready_made")
    _need(isinstance(auto, list) and len(auto) == 16, "16 automatic alerts expected")
    _need(isinstance(ready, list) and len(ready) == 32, "32 ready-made alerts expected")
    seen = set()
    for a in auto + ready:
        i = a.get("id")
        _need(bool(i) and i not in seen, f"the id {i!r} is missing or used twice")
        seen.add(i)
        opts = a.get("frequency_options") or []
        _need(bool(opts) and all(o.get("id") and o.get("label") and o.get("help") for o in opts), f"{i}: how often")
        _need(a.get("default_frequency") in {o["id"] for o in opts}, f"{i}: the usual frequency is not one of the choices")
        ch = a.get("allowed_channels") or []
        _need(bool(ch) and all(c in CHANNELS for c in ch) and a.get("default_channel") in ch, f"{i}: where it goes")
    for a in auto:
        _need(bool(a.get("name")) and bool(a.get("description")) and a.get("group") in ("stock", "fund", "plan", "mkt"), f"{a['id']}: name, text or group")
    for a in ready:
        i, vt, vo = a["id"], a.get("value_type"), a.get("value_options")
        _need(bool(a.get("label")) and a.get("tab") in ("price", "trend", "res", "own", "fund"), f"{i}: label or tab")
        _need(bool(a.get("applies_to")) and all(k in KINDS for k in a["applies_to"]), f"{i}: applies_to")
        _need(a.get("checked") in ("market_hours", "evening"), f"{i}: when it is checked")
        _need(vt in ("percent", "number", "price", "none"), f"{i}: value_type")
        _need(("{value}" in a["label"]) == (vt != "none"), f"{i}: the label and the value do not go together")
        if vt in ("percent", "number"):
            _need(bool(vo) and a.get("default_value") in vo, f"{i}: the values")
        else:
            _need(vo is None and a.get("default_value") is None, f"{i}: values that are not used")
    _need(set(TIER) <= seen, "a plan is set for an alert that is not in the file")
    return raw


def load(path: Path = PATH) -> Dict[str, Any]:
    try:
        return check(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as e:
        raise CatalogError(f"alerts.json could not be read: {e}") from e


DATA = load()
AUTO: Dict[str, Dict[str, Any]] = {a["id"]: a for a in DATA["automatic"]}
READY: Dict[str, Dict[str, Any]] = {a["id"]: a for a in DATA["ready_made"]}
PERSONAL: List[str] = [a["id"] for a in DATA["automatic"] if a["personal"]]
ALWAYS_ON = frozenset(a["id"] for a in DATA["automatic"] if a["always_on"])


def tier(alert: str) -> str:
    return TIER.get(alert, "basic")


def frequencies(a: Dict[str, Any]) -> List[str]:
    return [o["id"] for o in a["frequency_options"]]


def applies(alert: str, target: str, kind: Optional[str]) -> bool:
    a = READY.get(alert)
    if not a:
        return False
    if target == "one":
        return kind in a["applies_to"]
    return not a["needs_one_name"] and ("stock" if target == "all_stocks" else "fund") in a["applies_to"]


def clean_value(alert: str, value: Any) -> Optional[Decimal]:
    """The value as it is kept, or ValueError: one of the choices, or a price above 0 with up to 2 decimals."""
    a = READY[alert]
    if a["value_type"] == "none":
        if value is not None:
            raise ValueError("no value")
        return None
    if value is None or isinstance(value, bool):
        raise ValueError("a value is needed")
    try:
        v = Decimal(str(value))
    except InvalidOperation as e:
        raise ValueError("not a number") from e
    if not v.is_finite():
        raise ValueError("not a number")
    if a["value_type"] == "price":
        if not 0 < v < Decimal("1e11") or v != v.quantize(Decimal("0.01")):
            raise ValueError("not a price")
        return v.quantize(Decimal("0.01"))
    if v not in [Decimal(str(o)) for o in a["value_options"]]:
        raise ValueError("not one of the choices")
    return v


def plain(v: Any) -> str:
    """5 -> "5", 2.5 -> "2.5"."""
    d = Decimal(str(v))
    return f"{d.normalize():f}"


def label(alert: str, value: Any = None, kind: Optional[str] = None) -> str:
    """The alert as the member reads it: "Moves 5% or more in a day, up or down", "Goes above ₹800"."""
    a = READY[alert]
    if a["value_type"] == "none" or value is None:
        return a["label"]
    from .text import price
    shown = price(value, kind) if a["value_type"] == "price" else plain(value)
    return a["label"].replace("{value}", shown)
