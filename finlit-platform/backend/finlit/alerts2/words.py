"""What each alert says: the title and text in FinLit (the bell and Sent alerts), one line for a list of names, and the WhatsApp template with its variables
(the pack's 3-spec/whatsapp-messages.md). Every sentence states what happened and the figure; none says what to do.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable, Dict, List, NamedTuple, Optional

from . import catalog
from .text import IST, clock, crore, day, number, pct, price, updown

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")


class Said(NamedTuple):
    title: str
    body: str
    line: str                 # in a list: "Malabar Shipping up 5.4%"
    what: str = ""            # finlit_ready_alert {{2}}: "fund score dropped below 60"
    latest: str = ""          # finlit_ready_alert {{3}}: "58"


def quarter(end: date) -> str:
    """The quarter that ends on a day: "October to December"."""
    m = end.month
    return f"{MONTHS[(m - 3) % 12]} to {MONTHS[m - 1]}"


def _way(v: float) -> str:
    return "up" if v >= 0 else "down"


def _pp(v: float) -> str:
    """Percentage points: 1.4 -> "1.4 points"."""
    f = f"{abs(v):.2f}".rstrip("0").rstrip(".")
    return f"{f} point" + ("" if f == "1" else "s")


def _times(v: float) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") + " times"


def _day_move(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    move = f"{_way(s['change'])} {pct(s['change'])}"
    return Said(f"{n} {move} today", f"{price(s['price'], k)} at {at}. You asked to know when it {catalog_verb(s)} {catalog.plain(v)}% or more.", f"{n} {move}", f"{move} today", price(s["price"], k))


def catalog_verb(s: Dict[str, Any]) -> str:
    return {"price_rise_day": "rises", "price_fall_day": "falls"}.get(s.get("alert", ""), "moves")


def _above(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"went above {price(v, k)}"
    return Said(f"{n} {t}", f"{price(s['price'], k)} at {at}.", f"{n} {t}", t, price(s["price"], k))


def _below(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"fell below {price(v, k)}"
    return Said(f"{n} {t}", f"{price(s['price'], k)} at {at}.", f"{n} {t}", t, price(s["price"], k))


def _high(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: new 52-week high", f"{price(s['high'], k)} today. The highest of the 52 weeks before was {price(s['before'], k)}.", f"{n} at {price(s['high'], k)}", "new 52-week high", price(s["high"], k))


def _low(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: new 52-week low", f"{price(s['low'], k)} today. The lowest of the 52 weeks before was {price(s['before'], k)}.", f"{n} at {price(s['low'], k)}", "new 52-week low", price(s["low"], k))


def _volume(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = _times(s["times"])
    return Said(f"{n}: volume is {t} the usual", f"{number(s['volume'], 0)} shares traded by {at}. The average of the last 20 days is {number(s['usual'], 0)}.", f"{n} {t} the usual", f"volume is {t} the usual",
                f"{number(s['volume'], 0)} shares")


def _circuit(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"hit its {s['side']} circuit"
    return Said(f"{n} {t}", f"{price(s['price'], k)} at {at}. This is the most the price is allowed to move in one day.", f"{n} {s['side']} circuit", t, price(s["price"], k))


def _week(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"{_way(s['change'])} {pct(s['change'])}"
    return Said(f"{n} {t} in a week", f"It closed at {price(s['price'], k)} on {at}, against the close 5 trading days before.", f"{n} {t}", f"{t} in a week", price(s["price"], k))


def _rsi(word: str) -> Callable[..., Said]:
    def say(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
        return Said(f"{n}: RSI {word} {catalog.plain(v)}", f"RSI is {s['rsi']:.1f} on {at}. It was {s['was']:.1f} the trading day before.", f"{n} at {s['rsi']:.1f}", f"RSI {word} {catalog.plain(v)}", f"{s['rsi']:.1f}")
    return say


def _cross(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"crossed {s['side']} its {s['days']}-day average"
    return Said(f"{n} {t}", f"It closed at {price(s['price'], k)} on {at}. The average is {price(s['average'], k)}.", f"{n} {s['side']}", t, price(s["price"], k))


def _quarter_figure(what: str, key: str) -> Callable[..., Said]:
    def say(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
        q = quarter(s["quarter"])
        fig = crore(s[key]) if s.get(key) is not None else None
        if s.get("loss"):
            return Said(f"{n}: a loss this quarter", f"{('A loss of ' + crore(abs(s[key]))) if fig else 'A loss'} in {q}. The same quarter last year was a profit.", f"{n}: a loss", "profit turned into a loss", fig or "a loss")
        t = f"quarterly {what} {updown(s['growth'])}"
        return Said(f"{n}: {t}", f"{what.capitalize()} {'were' if what == 'sales' else 'was'} {fig or 'reported'} in {q}, {updown(s['growth'])} from the same quarter last year.", f"{n} {updown(s['growth'])}", t, fig or updown(s["growth"]))
    return say


def _pe(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: P/E below {catalog.plain(v)}", f"P/E is {number(s['pe'], 1)} on {at}.", f"{n} at {number(s['pe'], 1)}", f"P/E went below {catalog.plain(v)}", number(s["pe"], 1))


def _yield(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: dividend yield above {catalog.plain(v)}%", f"Dividends of the last 12 months are {pct(s['yield'], 2)} of the price on {at}.", f"{n} at {pct(s['yield'], 2)}", f"dividend yield went above {catalog.plain(v)}%",
                pct(s["yield"], 2))


def _score(what: str, word: str) -> Callable[..., Said]:
    def say(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
        t = f"{what} {word} {catalog.plain(v)}" if word == "dropped below" else f"{what} fell {s['was'] - s['score']} points"
        return Said(f"{n}: {t}", f"The score is {s['score']}. It was {s['was']} before.", f"{n} {s['was']} to {s['score']}", t, str(s["score"]))
    return say


def _holding(who: str, did: str) -> Callable[..., Said]:
    def say(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
        t = f"{who} share {did} {_pp(s['points'])}"
        return Said(f"{n}: {t}", f"{who} share of the company is {pct(s['share'], 2)} in the {day(s['quarter'])} filing. It was {pct(s['was'], 2)} in the quarter before.", f"{n} {pct(s['was'], 2)} to {pct(s['share'], 2)}", t,
                    pct(s["share"], 2))
    return say


def _pledge(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: promoter pledge rose", f"{pct(s['share'], 2)} of the promoters' shares are pledged in the {day(s['quarter'])} filing. It was {pct(s['was'], 2)} in the quarter before.",
                f"{n} {pct(s['was'], 2)} to {pct(s['share'], 2)}", "promoter pledge rose", pct(s["share"], 2))


def _rows(title: str, src: str) -> Callable[..., Said]:
    def say(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
        rows = s["rows"]
        more = f" And {len(rows) - 3} more." if len(rows) > 3 else ""
        return Said(f"{n}: {title}", " ".join(f"{r['text']}, {day(r['of'])}." for r in rows[:3]) + more + f" From {src}.", f"{n}: {rows[0]['text']}", title, rows[0]["text"])
    return say


def _nav(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"NAV {_way(s['change'])} {pct(s['change'])} in a week"
    return Said(f"{n}: {t}", f"NAV is ₹{number(s['nav'])} on {at}, against the NAV 5 trading days before.", f"{n}: NAV {_way(s['change'])} {pct(s['change'])}", t, "₹" + number(s["nav"]))


def _size(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    t = f"fund size down {pct(s['change'])} in a month"
    return Said(f"{n}: {t}", f"The fund holds {crore(s['size'])} at the end of {MONTHS[s['month'].month - 1]}.", f"{n} down {pct(s['change'])}", t, crore(s["size"]))


def _ratio(n: str, k: str, v: Any, s: Dict[str, Any], at: str) -> Said:
    return Said(f"{n}: expense ratio went up", f"The yearly fee is {pct(s['ratio'], 2)}. It was {pct(s['was'], 2)} before.", f"{n} {pct(s['was'], 2)} to {pct(s['ratio'], 2)}", "expense ratio went up", pct(s["ratio"], 2))


SAY: Dict[str, Callable[..., Said]] = {
    "price_move_day": _day_move, "price_rise_day": _day_move, "price_fall_day": _day_move, "price_move_week": _week, "price_above": _above, "price_below": _below, "high_52w": _high, "low_52w": _low,
    "volume_spike": _volume, "circuit_hit": _circuit, "rsi_above": _rsi("went above"), "rsi_below": _rsi("went below"), "dma_50_cross": _cross, "dma_200_cross": _cross,
    "profit_up": _quarter_figure("profit", "profit"), "profit_down": _quarter_figure("profit", "profit"), "sales_up": _quarter_figure("sales", "sales"), "pe_below": _pe, "dividend_yield_above": _yield,
    "prism_below": _score("Prism score", "dropped below"), "promoter_sell": _holding("Promoter", "down"), "fii_buy": _holding("FII", "up"), "fii_sell": _holding("FII", "down"), "pledge_up": _pledge,
    "superinvestor_trade": _rows("a superinvestor's holding changed", "the exchange's deals and the shareholding filings"), "insider_trade": _rows("insider trade filed", "the company's filing with the exchange"),
    "nav_fall_week": _nav, "nav_rise_week": _nav, "fund_score_fall": _score("fund score", "fell"), "fund_score_below": _score("fund score", "dropped below"), "fund_size_fall": _size, "expense_ratio_up": _ratio}

ONCE = "This alert was set to once, so it is now off."


def ready(alert: str, name: str, kind: str, value: Any, say: Dict[str, Any], at: Any, once: bool = False) -> Said:
    """`at`: the moment of a live price, or the day of the figures."""
    when = clock(at) if isinstance(at, datetime) else day(at)
    s = SAY[alert](name, kind, value, {**say, "alert": alert}, when)
    return s._replace(body=f"{s.body} {ONCE}") if once else s


# ------------------------------------------------------------------------------------------------------------------ WhatsApp

def listed(lines: List[str], shown: int = 3) -> str:
    """If a list is too long: the first 3, then "and 4 more"."""
    more = len(lines) - shown
    return ", ".join(lines[:shown]) + (f" and {more} more" if more > 0 else "")


def template(events: List[Dict[str, Any]]) -> tuple:
    """(template, [variables]) for one message that holds these alerts. Each event is a row of alert_events; its `facts` hold what the template needs:
    {"tpl": [name, [variables]]} for an automatic alert; {"line", "what", "latest", "as_of", "value", "move", "price"} for a ready-made one."""
    first = events[0]
    f = first["facts"]
    if len(events) == 1:
        if f.get("tpl"):
            return f["tpl"][0], list(f["tpl"][1])
        if f.get("move"):
            return "finlit_price_move", [f["name"], f["move"][0], f["move"][1], f["latest"], f["value"]]
        return "finlit_ready_alert", [f["name"], f["what"], f["latest"], f["as_of"]]
    rules = {e["rule_id"] for e in events}
    if len(rules) == 1 and first["rule_id"] is not None:
        lines = [e["facts"]["line"] for e in events]
        if all(e["facts"].get("move") for e in events):
            return "finlit_price_moves_many", [str(len(events)), f["value"], listed(lines)]
        what = {"fund": "funds"}.get(first["kind"] or "", "stocks")
        return "finlit_ready_alert", [f"{len(events)} of your {what}", f["label"], listed(lines), f["as_of"]]
    return "finlit_held", [str(len(events)), listed([e["title"] for e in events])]


def event_facts(alert: str, name: str, kind: str, value: Any, said: Said, say: Dict[str, Any], at: Any) -> Dict[str, Any]:
    out = {"name": name, "line": said.line, "what": said.what, "latest": said.latest, "as_of": day(at.astimezone(IST) if isinstance(at, datetime) else at), "label": catalog.label(alert, value, kind)}
    if alert in ("price_move_day", "price_rise_day", "price_fall_day"):
        out.update({"move": [_way(say["change"]), pct(say["change"])], "value": f"{catalog.plain(value)}%"})
    return out


def sentence(v: Optional[str]) -> str:
    return " ".join((v or "").split())
