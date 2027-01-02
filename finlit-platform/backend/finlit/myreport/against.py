"""The member's own buys and sales, and the same money in the index (task #957). Pure sums: no database, no network, no pandas.

  walk            buys and sales of each share, first in, first out within each account: what is left of each buy, and which buys each sale closed.
                  The website's own rule (frontend lib/ledger.ts ledgerOf) and the server's (swot.data.open_lots), kept once more here because the report
                  also needs the sales; tests/test_myreport_957.py holds the three to the same answers.
  term / turns    long term: sold, or still held, MORE than 12 months after the buy (sold on the same day a year later is short term)
  twin            the same rupees in the index on the same day: paid / index close that day x index close now (the close before when the market was shut)
  week_by_week    at each week's last close since the first buy: paid so far, what those buys are worth, and their index twin
  by_when         the buys by calendar quarter, by half-year once older than 12 months

Dividends are left out on both sides. Quantities and prices are as the member's list holds them; price series are the adjusted ones the portfolio pages
use, so a share that split after the buy is read on one footing. Describes the past; not a forecast and never advice.
"""
from __future__ import annotations

import bisect
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

Series = Tuple[Sequence[int], Sequence[float]]       # day ordinals (rising), closes
EPS = 1e-9
MONTH = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
MAX_ROWS = 5


def day_of(v: Any) -> Optional[date]:
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def walk(rows: Sequence[Dict[str, Any]], before: Optional[date] = None) -> Tuple[Dict[str, List[Dict[str, Any]]], List[Dict[str, Any]]]:
    """({symbol: open lots [{qty, price, date}]}, sales [{symbol, qty, price, date, parts: [{qty, price, date}]}]).
    `before`: only the rows dated before that day (a row without a date is left out), for the shares held on an ex-date."""
    groups: Dict[Tuple[str, str], List[Tuple[str, int, int, Dict[str, Any]]]] = {}
    for i, r in enumerate(rows):
        if not r.get("owned") or not num(r.get("qty")):
            continue
        d = day_of(r.get("date"))
        if before is not None and (d is None or d >= before):
            continue
        key = (str(r.get("symbol") or "").upper(), r.get("pf") or "main")
        groups.setdefault(key, []).append((r.get("date") or "9999-12-31", 1 if r.get("side") == "sell" else 0, i, r))
    left: Dict[str, List[Dict[str, Any]]] = {}
    sales: List[Dict[str, Any]] = []
    for (sym, _pf), evs in groups.items():
        evs.sort(key=lambda e: e[:3])
        lots: List[Dict[str, Any]] = []
        for _d, side, _i, r in evs:
            q = float(r["qty"])
            if not side:
                lots.append({"qty": q, "price": num(r.get("price")), "date": r.get("date")})
                continue
            if q > sum(x["qty"] for x in lots) + EPS:
                continue                                                  # larger than what was held then: left out of every figure
            parts = []
            need = q
            while need > EPS and lots:
                u = min(lots[0]["qty"], need)
                parts.append({"qty": u, "price": lots[0]["price"], "date": lots[0]["date"]})
                lots[0]["qty"] -= u
                need -= u
                if lots[0]["qty"] <= EPS:
                    lots.pop(0)
            sales.append({"symbol": sym, "qty": q, "price": num(r.get("price")), "date": r.get("date"), "parts": parts})
        if lots:
            left.setdefault(sym, []).extend(lots)
    return left, sales


def held_before(rows: Sequence[Dict[str, Any]], ex: date) -> Dict[str, float]:
    """The shares held at the end of the day before `ex`, from the rows with a date."""
    return {s: sum(x["qty"] for x in lots) for s, lots in walk(rows, before=ex)[0].items()}


# ------------------------------------------------------------------------------------------------ short and long term

def year_on(d: date) -> date:
    """The same day a year later (29 February: 28 February)."""
    try:
        return d.replace(year=d.year + 1)
    except ValueError:
        return d.replace(year=d.year + 1, day=28)


def is_long(bought: Any, on: date) -> Optional[bool]:
    b = day_of(bought)
    return None if b is None else on > year_on(b)


def booked(sales: Sequence[Dict[str, Any]], since: date) -> Dict[str, Any]:
    """The sales since a day: each with what came in, what those shares had cost, the profit or loss, and how much of it is short and long term."""
    rows = []
    s_tot = l_tot = 0.0
    unknown = 0
    for x in sales:
        d = day_of(x.get("date"))
        if d is None or d < since:
            continue
        got = x["qty"] * x["price"] if x["price"] else None
        cost = sum(p["qty"] * p["price"] for p in x["parts"]) if all(p["price"] for p in x["parts"]) else None
        short = long = None
        if got is not None and cost is not None and all(p["date"] for p in x["parts"]):
            short = sum(p["qty"] * (x["price"] - p["price"]) for p in x["parts"] if not is_long(p["date"], d))
            long = sum(p["qty"] * (x["price"] - p["price"]) for p in x["parts"] if is_long(p["date"], d))
            s_tot += short
            l_tot += long
        else:
            unknown += 1
        rows.append({"s": x["symbol"], "d": d.isoformat(), "q": x["qty"], "got": got, "paid": cost, "g": got - cost if got is not None and cost is not None else None,
                     "short": short, "long": long})
    rows.sort(key=lambda r: r["d"], reverse=True)
    return {"rows": rows, "short": s_tot, "long": l_tot, "n": len(rows), "noTerm": unknown, "total": sum(r["g"] for r in rows if r["g"] is not None),
            "won": sum(1 for r in rows if (r["g"] or 0) > 0)}


def terms(lots: Dict[str, List[Dict[str, Any]]], price: Dict[str, float], today: date) -> Dict[str, Dict[str, Any]]:
    """Each share still held: the gain or loss that is short term and long term today, and its first buy. A lot without a date or price is left out and counted."""
    out: Dict[str, Dict[str, Any]] = {}
    for s, ls in lots.items():
        p = price.get(s)
        short = long = 0.0
        out_n, dates = 0, []
        for x in ls:
            if p is None or not x["price"] or day_of(x["date"]) is None:
                out_n += 1
                continue
            dates.append(day_of(x["date"]))
            g = x["qty"] * (p - x["price"])
            if is_long(x["date"], today):
                long += g
            else:
                short += g
        out[s] = {"short": short if dates else None, "long": long if dates else None, "first": min(dates).isoformat() if dates else None, "left": out_n}
    return out


def turning(lots: Dict[str, List[Dict[str, Any]]], today: date, within: int = 60, most: int = 4) -> List[Dict[str, Any]]:
    """The lots that pass 12 months within `within` days, soonest first; "part" when other shares of the company stay short term or already passed."""
    by: Dict[Tuple[date, str], float] = {}
    for s, ls in lots.items():
        for x in ls:
            b = day_of(x["date"])
            if b is None:
                continue
            on = year_on(b) + timedelta(days=1)
            if today < on <= today + timedelta(days=within):
                by[(on, s)] = by.get((on, s), 0.0) + x["qty"]
    out = []
    for (on, s), q in sorted(by.items()):
        out.append({"s": s, "on": on.isoformat(), "part": q < sum(x["qty"] for x in lots[s]) - EPS})
    return out[:most]


# ------------------------------------------------------------------------------------------------ the same money in the index

def close_on(series: Optional[Series], day: int, back: int = 10) -> Optional[float]:
    """The close of that day, or of the last trading day before it (at most `back` days before)."""
    if not series or not series[0]:
        return None
    i = bisect.bisect_right(series[0], day) - 1
    return float(series[1][i]) if i >= 0 and day - series[0][i] <= back and series[1][i] > 0 else None


def lots_for_twin(lots: Dict[str, List[Dict[str, Any]]], price: Dict[str, float], index: Series, end: int) -> List[Dict[str, Any]]:
    """The lots that can be compared: a buy date, a buy price, a price today and an index close on the buy date."""
    now = close_on(index, end)
    out = []
    for s, ls in lots.items():
        for x in ls:
            d = day_of(x["date"])
            if now is None or d is None or not x["price"] or s not in price or d.toordinal() > end:
                continue
            then = close_on(index, d.toordinal())
            if then is None:
                continue
            paid = x["qty"] * x["price"]
            out.append({"s": s, "day": d.toordinal(), "qty": x["qty"], "paid": paid, "now": x["qty"] * price[s], "then": then, "twin": paid / then * now})
    return out


def compare(dated: Sequence[Dict[str, Any]], lots: Dict[str, List[Dict[str, Any]]], end: int) -> Dict[str, Any]:
    """Everything with a buy date together, and each share: paid, worth now, the index twin, how many did better, and how long it was held on average."""
    each: Dict[str, Dict[str, float]] = {}
    for x in dated:
        e = each.setdefault(x["s"], {"paid": 0.0, "now": 0.0, "twin": 0.0, "days": 0.0})
        e["paid"] += x["paid"]
        e["now"] += x["now"]
        e["twin"] += x["twin"]
        e["days"] += x["paid"] * (end - x["day"])
    paid = sum(e["paid"] for e in each.values())
    return {"n": len(each), "paid": paid, "now": sum(e["now"] for e in each.values()), "twin": sum(e["twin"] for e in each.values()),
            "beat": sum(1 for e in each.values() if e["now"] > e["twin"]), "days": sum(e["days"] for e in each.values()) / paid if paid else None,
            "each": {s: {"ix": e["now"] - e["twin"], "paid": e["paid"]} for s, e in each.items()},
            "partial": sorted(s for s in each if sum(1 for x in dated if x["s"] == s) < len(lots[s]))}


def fridays_to(first: int, end: int) -> List[int]:
    """Every Friday from the first one on or after `first` up to `end`, and `end` itself."""
    d = date.fromordinal(first)
    f = first + (4 - d.weekday()) % 7
    out = list(range(f, end, 7))
    return out + [end]


def week_by_week(dated: Sequence[Dict[str, Any]], prices: Dict[str, Series], index: Series, end: int, now: Dict[str, float]) -> List[Dict[str, Any]]:
    """[{d, paid, now, twin}] at each week's last close since the first buy; the last point is the report's own day, at the report's own prices, so it
    equals the totals. A share with no price in a week counts at its last price before, or at what was paid when it has none yet."""
    if not dated:
        return []
    out = []
    for f in fridays_to(min(x["day"] for x in dated), end):
        ix = close_on(index, f)
        if ix is None:
            continue
        paid = worth = twin = 0.0
        for x in dated:
            if x["day"] > f:
                continue
            paid += x["paid"]
            twin += x["paid"] / x["then"] * ix
            if f == end:
                worth += x["qty"] * now[x["s"]]
                continue
            ser = prices.get(x["s"])
            i = bisect.bisect_right(ser[0], f) - 1 if ser else -1
            worth += x["qty"] * float(ser[1][i]) if ser and i >= 0 and ser[0][i] >= x["day"] - 6 else x["paid"]
        out.append({"d": date.fromordinal(f).isoformat(), "paid": paid, "now": worth, "twin": twin})
    return out


def _period(day: int, end: int) -> Tuple[Tuple[int, int], str]:
    d, t = date.fromordinal(day), date.fromordinal(end)
    if t > year_on(d):                                                     # older than 12 months: its half-year
        h = 0 if d.month <= 6 else 1
        return (d.year, h * 6 + 1), f"{'Jan to Jun' if h == 0 else 'Jul to Dec'} {d.year}"
    q = (d.month - 1) // 3
    return (d.year, q * 3 + 1), f"{MONTH[q * 3]} to {MONTH[q * 3 + 2]} {d.year}"


def by_when(dated: Sequence[Dict[str, Any]], end: int) -> List[Dict[str, Any]]:
    """Each buy in the quarter it was made (its half-year when older than 12 months), oldest first; more than five rows: the oldest together."""
    by: Dict[Tuple[int, int, str], Dict[str, Any]] = {}
    for x in dated:
        k, label = _period(x["day"], end)
        r = by.setdefault((*k, label), {"label": label, "paid": 0.0, "now": 0.0, "twin": 0.0, "who": set()})
        r["paid"] += x["paid"]
        r["now"] += x["now"]
        r["twin"] += x["twin"]
        r["who"].add(x["s"])
    keys = sorted(by)
    rows = [by[k] for k in keys]
    if len(rows) > MAX_ROWS:
        cut = len(rows) - MAX_ROWS + 1
        old, rows = rows[:cut], rows[cut:]
        y, m = keys[cut][0], keys[cut][1]
        full = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")[m - 1]
        rows.insert(0, {"label": f"Before {full} {y}", **{k: sum(o[k] for o in old) for k in ("paid", "now", "twin")}, "who": set().union(*(o["who"] for o in old))})
    return [{"label": r["label"], "n": len(r["who"]), "paid": r["paid"], "now": r["now"], "twin": r["twin"]} for r in rows]


def gap_opened(line: Sequence[Dict[str, Any]], end: int) -> Optional[Dict[str, Any]]:
    """The box "more than half of the gap to the index opened since ...": the gap is 5% of what was paid or more, and more than half of it opened within the
    past six months. Names the latest week from which half of today's gap opened."""
    if len(line) < 3:
        return None
    last = line[-1]
    gap = last["twin"] - last["now"]
    if last["paid"] <= 0 or abs(gap) < 0.05 * last["paid"]:
        return None
    sign = 1 if gap > 0 else -1
    pick = None
    for p in line[:-1]:
        d = date.fromisoformat(p["d"]).toordinal()
        if end - d > 183:
            continue
        g = p["twin"] - p["now"]
        if sign * (gap - g) > abs(gap) / 2 and p["paid"] > 0:
            pick = {"d": p["d"], "then": abs(g) if sign * g > 0 else 0.0, "thenPct": abs(g) / p["paid"] * 100, "now": abs(gap), "nowPct": abs(gap) / last["paid"] * 100,
                    "behind": gap > 0}
    return pick
