"""The ETF side of the portfolio summary (task #929, change 6): the same card as the fund and stock summaries, for the member's ETFs.

  etf_inputs(app, user_id)   the member's ETFs as All my investments reads them (myinvest.api._etfs): units, last close, yearly cost, gap between price
                             and NAV, what each follows, its class, one year, its closes; only this member's rows are read
  etf_metrics(inp, cfg)      the figures the rules of swot_rules.json ("portfolio_type": "etf") check: what the list costs, ETFs that follow the same
                             index, the gap between price and value, the largest one, the part outside India, the falls
  fingerprint(app, user_id)  changes with the member's ETFs, their prices' day and the day

An ETF without units is followed, not held, and is left out. Missing figures stay None with the reason; nothing is estimated.
Information only, not investment advice.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from . import words as w
from .metrics import H, Metric, P, item, r1

SRC_PRICE = "NSE closing prices"
SRC_TER = "AMFI expense ratios (TER)"
ABROAD, METAL = ("international",), ("gold", "silver")


def _worst_fall(closes: List[float]) -> Optional[float]:
    high, worst = None, 0.0
    for c in closes:
        high = c if high is None or c > high else high
        worst = min(worst, c / high - 1)
    return worst * 100 if high else None


async def fingerprint(app, user_id: str) -> str:
    from .data import today
    async with app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT symbol, qty FROM etf_holdings WHERE user_id = $1 ORDER BY symbol", user_id)
        day = await conn.fetchval("SELECT max(price_date) FROM etf_funds") if rows else None
    raw = json.dumps([[r["symbol"], str(r["qty"])] for r in rows]) + f"|{day}|{today().isoformat()}"
    return hashlib.sha256(raw.encode()).hexdigest()[:20]


async def etf_inputs(app, user_id: str, goal: Dict[str, Any]) -> Dict[str, Any]:
    from ..mfportfolio import risk as mfrisk
    from ..myinvest.api import _etfs
    from .data import today
    rows, _gone = await _etfs(app, user_id)
    out = []
    for e in rows:
        if not e.get("qty") or not e.get("price"):
            continue
        fall = None
        if e.get("days"):
            _d, v = mfrisk.window(e["days"], e["closes"], max(e["days"]))
            fall = _worst_fall([float(x) for x in v]) if len(v) >= 200 else None
        out.append({"symbol": e["symbol"], "name": e["name"] or e["symbol"], "value": float(e["qty"]) * float(e["price"]), "ter": e.get("ter"),
                    "premium": e.get("premium"), "tracks": e.get("tracks") or {}, "assetClass": (e.get("assetClass") or "").lower(),
                    "category": e.get("category"), "chg1y": e.get("chg1y"), "worstFall": fall})
    prices = [e["priceDate"] for e in rows if e.get("priceDate")]
    return {"today": today().isoformat(), "asOf": {"price": max(prices) if prices else None}, "etfs": out, "goal": goal}


def etf_metrics(inp: Dict[str, Any], cfg: Dict[str, Any]) -> Dict[str, Metric]:
    from ..etfportfolio.calc import repeats
    etfs = [e for e in inp.get("etfs") or [] if e.get("value")]
    day = (inp.get("asOf") or {}).get("price")
    total = sum(e["value"] for e in etfs)
    for e in etfs:
        e["w"] = e["value"] / total * 100 if total else None
    ref = lambda e: {"kind": "etf", "symbol": e["symbol"]}   # noqa: E731
    out: Dict[str, Metric] = {"portfolio_value": P("portfolio_value", "Value of your ETFs", "rs", r1(total, 0) if total else None, SRC_PRICE, day,
                                                   why="None of your ETFs has units and a price.")}
    ters = [e for e in etfs if e.get("ter") is not None]
    cost = sum(e["value"] * e["ter"] for e in ters) / sum(e["value"] for e in ters) if ters and len(ters) == len(etfs) else None
    out["etf_cost"] = P("etf_cost", "What your ETFs cost a year", "%", r1(cost, 2), SRC_TER, day, why="A yearly cost is missing for at least one ETF.",
                        rupees=r1(total * cost / 100, 0) if cost is not None else None, extra={"rupees": w.rupees(total * cost / 100)} if cost is not None else None)
    out["etf_ter"] = H("etf_ter", "Yearly cost of an ETF", "%", SRC_TER, day, [item(e["symbol"], e["name"], ref(e), r1(e["ter"], 2), e["w"]) for e in ters],
                       [{"name": e["name"], "why": "Its yearly cost is not published."} for e in etfs if e.get("ter") is None], why="No yearly cost is published for these ETFs.")
    big = max(etfs, key=lambda e: e["w"] or 0) if len(etfs) > 1 else None
    out["etf_largest"] = P("etf_largest", "Your largest ETF's part of the money", "%", r1(big["w"]) if big else None, SRC_PRICE, day,
                           why="Needs two ETFs or more.", share=r1(big["w"]) if big else None, ref=ref(big) if big else None, name=big["name"] if big else None)
    # ETFs that follow the same index: one item a group, with the cheapest and the costliest of it
    by = {e["symbol"]: e for e in etfs}
    groups = []
    for g in repeats({e["symbol"]: e.get("tracks") or {} for e in etfs}):
        xs = [by[s] for s in g["symbols"]]
        cost_of = sorted((e for e in xs if e.get("ter") is not None), key=lambda e: e["ter"])
        gap = cost_of[-1]["ter"] - cost_of[0]["ter"] if len(cost_of) == len(xs) else None
        groups.append(item(g["key"], g["label"], {"kind": "etf", "symbol": xs[0]["symbol"]}, float(len(xs)), sum(e["w"] for e in xs),
                           extra={"names": w.names([e["name"] for e in xs]), "low": w.pct(cost_of[0]["ter"], 2) if gap else "–", "high": w.pct(cost_of[-1]["ter"], 2) if gap else "–"}))
    out["etf_same_index"] = H("etf_same_index", "ETFs that follow the same index", "count", "FinLit's ETF list", day, groups, why="No two of your ETFs follow the same index.")
    out["etf_repeat_groups"] = P("etf_repeat_groups", "Indices followed twice or more", "count", float(len(groups)) if len(etfs) > 1 else None, "FinLit's ETF list", day,
                                 why="Needs two ETFs or more.")
    prem = [e for e in etfs if e.get("premium") is not None]
    out["etf_gap"] = H("etf_gap", "Gap between price and value (NAV)", "%", "NSE closing prices and AMFI NAVs", day,
                       [item(e["symbol"], e["name"], ref(e), r1(abs(e["premium"]), 2), e["w"], extra={"side": "above" if e["premium"] > 0 else "below"}) for e in prem],
                       [{"name": e["name"], "why": "No NAV for the day of its price."} for e in etfs if e.get("premium") is None], why="No ETF has a price and a NAV of the same day.")
    widest = max((abs(e["premium"]) for e in prem), default=None)
    out["etf_gap_widest"] = P("etf_gap_widest", "Widest gap between price and value", "%", r1(widest, 2) if prem and len(prem) == len(etfs) else None,
                              "NSE closing prices and AMFI NAVs", day, why="At least one ETF has no NAV for the day of its price.")
    for mid, label, cls in (("etf_abroad", "Part of the money in ETFs that follow markets abroad", ABROAD), ("etf_metal", "Part of the money in gold and silver ETFs", METAL)):
        v = sum(e["w"] for e in etfs if (e.get("assetClass") or "") in cls) if etfs and all((e.get("assetClass") or "") for e in etfs) else None
        out[mid] = P(mid, label, "%", r1(v), SRC_PRICE, day, why="An ETF's class is not known.", share=r1(v))
    kinds = {"metal" if (e.get("assetClass") or "") in METAL else (e.get("assetClass") or "") for e in etfs if (e.get("assetClass") or "")}
    out["etf_kinds"] = P("etf_kinds", "Kinds of asset your ETFs cover", "count", float(len(kinds)) if kinds else None, "FinLit's ETF list", day, why="No ETF's class is known.")
    out["etf_fall"] = H("etf_fall", "Largest fall in 3 years", "%", SRC_PRICE, day, [item(e["symbol"], e["name"], ref(e), r1(e["worstFall"]), e["w"], extra={"fall": w.pct(abs(e["worstFall"]))})
                                                                                  for e in etfs if e.get("worstFall") is not None],
                        [{"name": e["name"], "why": "Under a year of prices."} for e in etfs if e.get("worstFall") is None], why="No ETF has a year of prices.")
    out["etf_year"] = H("etf_year", "Price change over one year", "%", SRC_PRICE, day, [item(e["symbol"], e["name"], ref(e), r1(e["chg1y"]), e["w"], extra={"abs": w.pct(abs(e["chg1y"]))})
                                                                                    for e in etfs if e.get("chg1y") is not None],
                        [{"name": e["name"], "why": "Under a year of prices."} for e in etfs if e.get("chg1y") is None], why="No ETF has a year of prices.")
    return out
