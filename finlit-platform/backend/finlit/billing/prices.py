"""The yearly price of each paid plan, from the website's one price source (frontend/src/landing/goliveData.js). No price is written here.

The website build writes plan-prices.json beside its pages from that file (frontend/vite.config.ts, planPrices), so the server charges what the build
it serves shows. In a source checkout (tests, development) the same figures are read out of goliveData.js itself. With neither, there is no price and
nothing can be sold: a price is never guessed."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, Optional, Tuple

PLANS = ("mfetf", "equity", "combined", "gold", "platinum")
NAMES = {"mfetf": "Mutual Fund + ETF", "equity": "Equity Portfolio", "combined": "Combined", "gold": "Gold", "platinum": "Platinum"}   # frontend lib/planNames.ts
SOURCE = Path(__file__).resolve().parents[3] / "frontend" / "src" / "landing" / "goliveData.js"
_kept: Dict[str, Tuple[float, Dict[str, int]]] = {}


def _checked(raw: object) -> Dict[str, int]:
    """Rupees a year for all five paid plans, or a ValueError: a half-read price list sells nothing."""
    if not isinstance(raw, dict) or any(type(raw.get(p)) is not int or not 1 <= raw[p] <= 500_000 for p in PLANS):
        raise ValueError("the plan prices could not be read whole")
    return {p: raw[p] for p in PLANS}


def from_source(text: str) -> Dict[str, int]:
    """The prices in goliveData.js: PLANS.P in its order (Free, then the four plans), and COMBINED.y."""
    head = text[text.index("export const PLANS"):]
    rows = json.loads(re.search(r'"P":\s*(\[.*?\n \])', head, re.S).group(1))  # type: ignore[union-attr]
    if [r[0] for r in rows] != ["Free", NAMES["mfetf"], NAMES["equity"], NAMES["gold"], NAMES["platinum"]]:
        raise ValueError("the plans in goliveData.js are not the ones on sale")
    combined = re.search(r"export const COMBINED = \{.*?\],\s*y:\s*(\d+)", text, re.S)
    return _checked({"mfetf": rows[1][4]["y"], "equity": rows[2][4]["y"], "combined": int(combined.group(1)) if combined else None,
                     "gold": rows[3][4]["y"], "platinum": rows[4][4]["y"]})


def yearly(dist: Optional[str]) -> Dict[str, int]:
    """{plan: rupees a year}. Raises (OSError, ValueError, ...) when the prices are not at hand."""
    built = Path(dist) / "plan-prices.json" if dist else None
    path = built if built and built.is_file() else SOURCE
    at = path.stat().st_mtime
    hit = _kept.get(str(path))
    if hit and hit[0] == at:
        return hit[1]
    text = path.read_text(encoding="utf-8")
    prices = _checked(json.loads(text)) if path is built else from_source(text)
    _kept[str(path)] = (at, prices)
    return prices
