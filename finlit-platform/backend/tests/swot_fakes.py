"""Builders of the plain inputs `finlit.swot.metrics` reads (task #551), for the rule, metric and T1-T10 tests. Made-up funds and companies only."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Any, Dict, List, Optional

TODAY = date(2026, 12, 4)


def monthly(start: date, n: int, amount: float = 10000.0, nav0: float = 50.0, growth: float = 0.01) -> List[Dict[str, Any]]:
    lots, d, nav = [], start, nav0
    for _ in range(n):
        lots.append({"units": amount / nav, "invested": amount, "date": d.isoformat()})
        d = date(d.year + (d.month // 12), d.month % 12 + 1, min(d.day, 28))
        nav *= 1 + growth
    return lots


def look(*rows) -> List[Dict[str, Any]]:
    """look(("HDFCBANK", "HDFC Bank", 9.0, "Financial Services", "Large"), ...) -> equity look-through rows."""
    return [{"key": sym, "name": name, "symbol": sym, "pct": pct, "assetClass": "equity", "macro": sector, "size": size} for sym, name, pct, sector, size in rows]


def fund(code: int, name: str, value: float, **kw) -> Dict[str, Any]:
    f = {
        "code": code, "name": name, "amc": kw.pop("amc", f"AMC {code}"), "plan": "Direct", "option": "Growth", "ckey": "flexi-cap", "tab": "equity",
        "category": "Flexi Cap", "value": value, "invested": value * 0.8, "nav": 100.0, "navDate": TODAY.isoformat(),
        "lots": [{"units": value / 100.0, "invested": value * 0.8, "date": "2022-01-10"}],
        "r3y": 15.0, "r5y": 16.0, "retDate": TODAY.isoformat(), "rank3": {"rank": 10, "of": 40}, "rank5": {"rank": 10, "of": 30}, "winRate": 50.0,
        "ter": 0.7, "terMedian": 0.8, "terMedianDirect": 0.8, "terPctile": 40.0, "directTer": 0.7, "fall3y": -15.0, "fallMedian": -17.0,
        "ageMonths": 120, "launch": "2016-01-01", "aumCr": 20000.0, "aumAsOf": "2026-09-30", "exitPct": 1.0, "exitDays": 365,
        "split": {"equity": 97.0, "debt": 0.0, "cash": 3.0, "other": 0.0}, "look": [], "bench": None, "benchWhy": "No index on file in this test.",
        "scoreDrop": None, "tracks": None,
    }
    f.update(kw)
    return f


def mf_input(funds: List[Dict[str, Any]], goal: Optional[Dict[str, Any]] = None, n500: Optional[Dict[str, float]] = None, today: date = TODAY) -> Dict[str, Any]:
    return {"today": today.isoformat(), "goal": goal or {}, "funds": funds,
            "asOf": {"nav": today.isoformat(), "returns": today.isoformat(), "holdings": "2026-10-31", "ter": "2026-11-30", "screen": today.isoformat()},
            "n500": n500 if n500 is not None else {"Financial Services": 33.0, "Information Technology": 10.0, "Consumer Goods": 8.0, "Energy": 9.0,
                                                   "Industrials": 9.0, "Healthcare": 6.0, "Materials": 7.0, "Commodities": 6.0},
            "n500AsOf": today.isoformat()}


def stock(sym: str, value: float, **kw) -> Dict[str, Any]:
    price = kw.pop("price", 1000.0)
    buy = kw.pop("buy", 800.0)
    bought = kw.pop("bought", "2022-06-01")
    qty = value / price
    s = {
        "symbol": sym, "name": kw.pop("name", sym.title()), "sector": "Information Technology", "size": "Large", "qty": qty, "price": price,
        "priceAsOf": TODAY.isoformat(), "value": value, "invested": qty * buy, "lots": [{"qty": qty, "price": buy, "date": bought}],
        "roe3": 18.0, "roce3": 20.0, "sectorRoe": 14.0, "sectorRoce": 15.0, "de": 0.2, "ic": 12.0, "isBank": False, "cfoPat": 95.0, "qUp": 3,
        "qPeriod": "2026-09-30", "qProfitYoy": 12.0, "ttmProfit": 1000.0, "pe": 25.0, "peMedian": 24.0, "ret1y": 12.0, "sectorRet1y": 10.0,
        "divTtm": 10.0, "beta": 0.9, "pledge": 0.0, "pledgeRise": False, "pledgeAsOf": "2026-09-30", "promoterChg": 0.2, "avgTraded": 5e9,
        "resultsDate": None,
    }
    s.update(kw)
    return s


def eq_input(stocks: List[Dict[str, Any]], goal: Optional[Dict[str, Any]] = None, n500: Optional[Dict[str, float]] = None, today: date = TODAY,
             nifty_growth: Optional[float] = 8.0, n500_series: Optional[Dict[str, List[Any]]] = None) -> Dict[str, Any]:
    return {"today": today.isoformat(), "goal": goal or {}, "stocks": stocks, "niftyProfitGrowth": nifty_growth, "n500Series": n500_series,
            "asOf": {"price": today.isoformat(), "results": "2026-09-30", "ownership": "2026-09-30"},
            "n500": n500 if n500 is not None else {"Financial Services": 33.0, "Information Technology": 10.0, "Consumer Goods": 8.0, "Energy": 9.0,
                                                   "Industrials": 9.0, "Healthcare": 6.0, "Materials": 7.0, "Commodities": 6.0}}


def series(start: date, end: date, c0: float = 100.0, yearly: float = 0.12) -> Dict[str, List[Any]]:
    """Daily closes growing at `yearly` a year (ordinals and closes), for index comparisons."""
    d, c, days, closes = start, c0, [], []
    daily = (1 + yearly) ** (1 / 365.25)
    while d <= end:
        days.append(d.toordinal())
        closes.append(c)
        d += timedelta(days=1)
        c *= daily
    return {"d": days, "c": closes}
