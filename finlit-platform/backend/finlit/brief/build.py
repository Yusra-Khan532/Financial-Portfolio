"""What goes into a member's morning brief (task #831, D10). Pure reads of FinLit's own tables; describes, never advises.

Each line: {kind, group, symbol, company, title, figure, source, link, date}
  kind   result | filing | policy | trade | trend
  group  held (equity portfolio) | followed (watchlists only) | economy
A line always names where it comes from (`source`, and `link` when there is one) and, where there is a number, the number itself (`figure`)."""

from __future__ import annotations

import json
import math
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

MAX_LINES = 25
TREND_QUARTERS = 8          # a measure is set against its own previous 8 quarters
TREND_MIN = 6               # and only when at least 6 of them are known
MEASURES = (("opm", "Operating margin", "%"), ("npm", "Net margin", "%"), ("sales_yoy", "Revenue growth (year on year)", "%"),
            ("profit_yoy", "Net profit growth (year on year)", "%"))
GROUP_ORDER = {"held": 0, "followed": 1, "economy": 2}
KIND_ORDER = {"trend": 0, "result": 1, "trade": 2, "filing": 3, "policy": 4}


def _parse(v: Any) -> Dict[str, Any]:
    if isinstance(v, str):
        try:
            v = json.loads(v)
        except ValueError:
            return {}
    return v if isinstance(v, dict) else {}


def member_symbols(watchlist: Any, portfolio: Any) -> Tuple[List[str], List[str]]:
    """(held, followed): the equity portfolio's companies, and the watchlists' companies not already held."""
    p, w = _parse(portfolio), _parse(watchlist)
    held = list(dict.fromkeys(str(h["symbol"]).upper() for h in (p.get("holdings") or []) if isinstance(h, dict) and h.get("symbol")))
    followed: List[str] = []
    for lst in (w.get("lists") or []):
        if isinstance(lst, dict):
            followed += [str(x).upper() for x in (lst.get("symbols") or []) if isinstance(x, str) and x]
    hs = set(held)
    return held, [s for s in dict.fromkeys(followed) if s not in hs]


def money(v: Optional[float]) -> Optional[str]:
    """Rs crore as FinLit's results pages write it: 100 and more without decimals, 10 to 99.9 one decimal, below 10 two."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    a = abs(v)
    s = f"{v:,.0f}" if a >= 100 else f"{v:,.1f}" if a >= 10 else f"{v:,.2f}"
    return f"Rs {s} cr"


def pct(v: Optional[float], signed: bool = True) -> Optional[str]:
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return f"{v:+.1f}%" if signed else f"{v:.1f}%"


def quarter_label(q: str) -> str:
    y, m = q.split("-")
    return f"{('Mar', 'Jun', 'Sep', 'Dec')[int(m) // 3 - 1]} {y}"


def result_figure(q: Optional[Dict[str, Any]]) -> Optional[str]:
    """'Revenue Rs 1,234 cr (+12.3% YoY) · net profit Rs 123 cr (-4.0% YoY), quarter to Sep 2026' from a quarter_light row."""
    if not q:
        return None
    parts = []
    if q.get("revenue") is not None:
        g = pct(q.get("sales_yoy"))
        parts.append(f"Revenue {money(q['revenue'])}" + (f" ({g} YoY)" if g else ""))
    if q.get("net_profit") is not None:
        g = pct(q.get("profit_yoy"))
        parts.append(f"net profit {money(q['net_profit'])}" + (f" ({g} YoY)" if g else ""))
    if not parts:
        return None
    return " · ".join(parts) + f", quarter to {quarter_label(q['quarter'])}"


def trend_break(history: Sequence[Dict[str, Any]], measure: str) -> Optional[Dict[str, Any]]:
    """Whether the newest quarter's `measure` lies outside its own range of the previous TREND_QUARTERS quarters and at least two standard
    deviations from their mean. history: quarter_light rows, oldest first. Returns {value, low, high, mean, direction} or None."""
    rows = [r for r in history if r.get(measure) is not None]
    if len(rows) < TREND_MIN + 1:
        return None
    last, prior = rows[-1], rows[-1 - TREND_QUARTERS:-1]
    if len(prior) < TREND_MIN:
        return None
    vals = [float(r[measure]) for r in prior]
    v = float(last[measure])
    mean = sum(vals) / len(vals)
    sd = math.sqrt(sum((x - mean) ** 2 for x in vals) / (len(vals) - 1))
    lo, hi = min(vals), max(vals)
    if sd <= 0 or lo <= v <= hi or abs(v - mean) < 2 * sd:
        return None
    return {"quarter": last["quarter"], "value": round(v, 2), "low": round(lo, 2), "high": round(hi, 2), "mean": round(mean, 2),
            "direction": "above" if v > hi else "below", "quarters": len(vals)}


def trend_line(symbol: str, company: Optional[str], measure: str, b: Dict[str, Any]) -> Dict[str, Any]:
    label, unit = next((lbl, u) for k, lbl, u in MEASURES if k == measure)
    fv = (lambda x: f"{x:.1f}{unit}") if unit == "%" else str
    return {"kind": "trend", "group": "held", "symbol": symbol, "company": company or symbol, "measure": measure, "quarter": b["quarter"],
            "title": f"{label} {b['direction']} its own range",
            "figure": f"{fv(b['value'])} in the quarter to {quarter_label(b['quarter'])}; the previous {b['quarters']} quarters ran from "
                      f"{fv(b['low'])} to {fv(b['high'])}",
            "source": "FinLit's quarterly results (the company's filed results)", "link": f"/stocks/{symbol}", "date": None}


FILINGS_SQL = """
SELECT f.id, f.kind, f.symbol, f.company, f.title, f.category, f.topic, f.link, f.item_date, f.created_at
FROM feed_items f
WHERE f.auto AND f.source = $1 AND f.symbol = ANY($2::text[]) AND f.created_at > $3 AND f.created_at <= $4
ORDER BY f.created_at DESC LIMIT 300"""

QUARTERS_SQL = """
SELECT symbol, quarter, period_end, revenue, net_profit, sales_yoy, profit_yoy, opm, npm, checked_at
FROM quarter_light WHERE filled AND symbol = ANY($1::text[]) ORDER BY symbol, quarter"""

POLICY_SQL = """
SELECT title, actual, prior, consensus, source_url, values_at, scheduled_at, category FROM econ_events
WHERE country = 'IN' AND importance >= 2 AND status = 'released' AND actual IS NOT NULL AND values_at > $1 AND values_at <= $2
ORDER BY values_at DESC LIMIT 6"""

TRADES_SQL = """
SELECT symbol, company, person, category, direction, how, shares, before_pct, after_pct, form, filed, link
FROM (SELECT t.*, f.link FROM insider_trade t LEFT JOIN feed_items f ON f.id = t.feed_id) x
WHERE symbol = ANY($1::text[]) AND read_at > $2 AND read_at <= $3 ORDER BY filed DESC LIMIT 40"""


def _day(v: Any) -> Optional[str]:
    return v.isoformat()[:10] if isinstance(v, (date, datetime)) else None


def _short(title: str, n: int = 170) -> str:
    t = " ".join((title or "").split())
    return t if len(t) <= n else t[:n - 1].rsplit(" ", 1)[0] + "…"


async def quarters_by_symbol(conn, symbols: Sequence[str]) -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in await conn.fetch(QUARTERS_SQL, list(symbols)):
        out.setdefault(r["symbol"], []).append(dict(r))
    return out


async def lines_for(conn, held: Sequence[str], followed: Sequence[str], since: datetime, until: datetime,
                    quarters: Optional[Dict[str, List[Dict[str, Any]]]] = None, policy: Optional[List[Dict[str, Any]]] = None,
                    has_trades: bool = False) -> List[Dict[str, Any]]:
    """Every line of one member's brief for the window (since, until]. `quarters` and `policy` may be passed in, read once for all members."""
    from ..feed import FILING_SOURCE, TOPIC_LABEL, shown_title
    from ..sentiment import is_routine

    symbols = list(dict.fromkeys(list(held) + list(followed)))
    group = {s: "held" for s in held}
    group.update({s: "followed" for s in followed if s not in group})
    quarters = quarters if quarters is not None else await quarters_by_symbol(conn, symbols)
    out: List[Dict[str, Any]] = []
    if symbols:
        for r in await conn.fetch(FILINGS_SQL, FILING_SOURCE, symbols, since, until):
            if r["kind"] != "result" and is_routine(r["kind"], r["category"], r["title"]):
                continue
            line = {"kind": "result" if r["kind"] == "result" else "filing", "group": group.get(r["symbol"], "followed"),
                    "symbol": r["symbol"], "company": r["company"] or r["symbol"], "title": _short(shown_title(r["title"], r["category"]) or ""),
                    "topic": TOPIC_LABEL.get(r["topic"] or "", None), "figure": None, "source": "Exchange filing", "link": r["link"],
                    "date": _day(r["item_date"])}
            if line["kind"] == "result":
                qs = quarters.get(r["symbol"]) or []
                newest = qs[-1] if qs else None
                if newest and newest.get("period_end") and r["item_date"] and 0 <= (r["item_date"] - newest["period_end"]).days <= 120:
                    line["figure"] = result_figure(newest)
                else:
                    line["figure"] = None
                    line["note"] = "figures not in FinLit yet"
            out.append(line)
        if has_trades:
            for r in await conn.fetch(TRADES_SQL, symbols, since, until):
                who = r["person"] or ("the promoter group" if r["category"] in ("promoter", "promoter_group") else "an insider")
                move = f"{r['direction']} {int(r['shares']):,} shares" + (f" ({r['how']})" if r["how"] else "")
                hold = (f"; holding {float(r['before_pct']):.2f}% to {float(r['after_pct']):.2f}%"
                        if r["before_pct"] is not None and r["after_pct"] is not None else "")
                out.append({"kind": "trade", "group": group.get(r["symbol"], "followed"), "symbol": r["symbol"], "company": r["company"] or r["symbol"],
                            "title": f"{who} {move}", "figure": move + hold, "source": "Insider / SAST disclosure filed with the exchange",
                            "link": r["link"], "date": _day(r["filed"])})
        for s in held:
            qs = quarters.get(s) or []
            if not qs or not qs[-1].get("checked_at") or not (since < qs[-1]["checked_at"] <= until):
                continue
            for m, _, _ in MEASURES:
                b = trend_break(qs[-1 - TREND_QUARTERS:], m)
                if b:
                    out.append(trend_line(s, None, m, b))
    for p in (policy if policy is not None else await policy_lines(conn, since, until)):
        out.append(p)
    out.sort(key=lambda x: (GROUP_ORDER.get(x["group"], 9), KIND_ORDER.get(x["kind"], 9), x.get("symbol") or "", x.get("date") or ""))
    return out[:MAX_LINES]


async def policy_lines(conn, since: datetime, until: datetime) -> List[Dict[str, Any]]:
    out = []
    for r in await conn.fetch(POLICY_SQL, since, until):
        fig = str(r["actual"]) + (f" (previous {r['prior']})" if r["prior"] else "")
        out.append({"kind": "policy", "group": "economy", "symbol": None, "company": None, "title": _short(r["title"], 120), "figure": fig,
                    "source": "FinLit's economic calendar (the publisher's release)", "link": r["source_url"], "date": _day(r["values_at"])})
    return out


def counts(lines: Iterable[Dict[str, Any]]) -> Dict[str, int]:
    c: Dict[str, int] = {}
    for x in lines:
        c[x["kind"]] = c.get(x["kind"], 0) + 1
        c[x["group"]] = c.get(x["group"], 0) + 1
    return c


def bell_title(day: date, lines: Sequence[Dict[str, Any]]) -> str:
    comp = len({x["symbol"] for x in lines if x.get("symbol")})
    n = len(lines)
    what = f"{n} update{'s' if n != 1 else ''}" + (f" on {comp} of your companies" if comp else "")
    return f"Your morning brief, {day.strftime('%d %b')}: {what}"
