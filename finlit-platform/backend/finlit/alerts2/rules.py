"""One small function for each of the 32 ready-made alerts (the pack's 3-spec/alert-rules.md, section 3): figures in, answer out. No database, no network.

Each takes the figures of one name (facts.py), the member's value and the figure of the last check, and gives
  None        a figure is missing or too old: nothing is said, the run counts it
  Seen(...)   `on` True when the alert fires on these figures; `now` the figure to keep for the next check; `key` what the figures belong to (a quarter, a
              filing, a month), so the same figures never fire twice; `say` the figures of the message.
How often an alert may fire, and what is kept between two checks, is fire.py's.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Callable, Dict, List, NamedTuple, Optional

Facts = Dict[str, Any]
SMA = {"dma_50_cross": 50, "dma_200_cross": 200}


class Seen(NamedTuple):
    on: bool
    now: Optional[float]
    say: Dict[str, Any]
    key: Optional[str] = None            # None: the day of the check
    since: Optional[date] = None         # the day these figures came out: an alert added later does not fire on them. None: figures of the day itself


Rule = Callable[[Facts, Optional[float], Optional[float]], Optional[Seen]]


def near(v: float) -> float:
    """Percentages are compared as they are shown to two decimals, so a move of exactly 5.00% counts as 5%."""
    return round(v, 2)


# ------------------------------------------------------------------------------------------------------------------ market hours

def day_change(f: Facts) -> Optional[float]:
    p, prev = f.get("price"), f.get("prev")
    return (p / prev - 1) * 100 if p and prev else None


def _day(hit: Callable[[float, float], bool]) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        c = day_change(f)
        if c is None or value is None or f.get("split"):         # on the day of a split or bonus the price and the previous close are not of the same share
            return None
        return Seen(hit(near(c), float(value)), c, {"change": c, "price": f["price"]})
    return rule


price_move_day = _day(lambda c, v: abs(c) >= v)
price_rise_day = _day(lambda c, v: c >= v)
price_fall_day = _day(lambda c, v: c <= -v)


def _level(crossed: Callable[[float, float, float], bool]) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        p = f.get("price")
        if not p or value is None:
            return None
        ok = last is not None and not f.get("split") and crossed(float(last), float(value), p)
        return Seen(ok, p, {"price": p, "level": float(value)})
    return rule


price_above = _level(lambda last, v, p: last <= v < p)
price_below = _level(lambda last, v, p: last >= v > p)


def high_52w(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    if f.get("high") is None or f.get("high52") is None or f.get("split"):
        return None
    return Seen(f["high"] > f["high52"], f["high"], {"high": f["high"], "before": f["high52"], "price": f.get("price")})


def low_52w(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    if f.get("low") is None or f.get("low52") is None or f.get("split"):
        return None
    return Seen(f["low"] < f["low52"], f["low"], {"low": f["low"], "before": f["low52"], "price": f.get("price")})


def volume_spike(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    v, usual = f.get("volume"), f.get("volume20")
    if v is None or not usual or value is None or f.get("split"):
        return None
    return Seen(near(v / usual) >= float(value), v / usual, {"times": v / usual, "volume": v, "usual": usual, "price": f.get("price")})


def circuit_hit(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    p, up, low = f.get("price"), f.get("upper"), f.get("lower")
    if not p or not f.get("band") or (up is None and low is None):       # `band`: the share has a fixed band
        return None
    side = "upper" if up is not None and p == up else "lower" if low is not None and p == low else None
    return Seen(side is not None, p, {"side": side, "price": p})


# ------------------------------------------------------------------------------------------------------------------ evening: prices

def price_move_week(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    c = f.get("closes") or []
    if len(c) < 6 or not c[-6] or value is None or f.get("broken"):
        return None
    w = (c[-1] / c[-6] - 1) * 100
    return Seen(abs(near(w)) >= float(value), w, {"change": w, "price": c[-1]})


def _rsi(hit: Callable[[float, float, float], bool]) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        from ..analytics.indicators import rsi
        c = f.get("closes") or []
        if len(c) < 30 or value is None or f.get("broken"):              # two weeks for the first average and two more for it to settle
            return None
        r = rsi([float(x) for x in c], 14)
        was, now = r[-2], r[-1]
        if was is None or now is None:
            return None
        return Seen(hit(was, float(value), now), now, {"rsi": now, "was": was})
    return rule


rsi_above = _rsi(lambda was, v, now: was <= v < now)
rsi_below = _rsi(lambda was, v, now: was >= v > now)


def _average(days: int) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        c = f.get("closes") or []
        if len(c) < days + 1 or f.get("broken"):
            return None
        was, now = sum(c[-days - 1:-1]) / days, sum(c[-days:]) / days
        side = "above" if c[-2] <= was and c[-1] > now else "below" if c[-2] >= was and c[-1] < now else None
        return Seen(side is not None, c[-1], {"side": side, "price": c[-1], "average": now, "days": days})
    return rule


dma_50_cross = _average(50)
dma_200_cross = _average(200)


# ------------------------------------------------------------------------------------------------------------------ evening: results and value

def profit_up(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    g = f.get("profit_yoy")                 # none when the same quarter of last year was a loss: no growth can be worked out
    if g is None or value is None or not f.get("quarter"):
        return None
    return Seen(near(g) >= float(value), g, {"growth": g, "profit": f.get("profit"), "quarter": f["quarter"]}, str(f["quarter"]), f.get("result_on"))


def profit_down(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    g = f.get("profit_yoy")
    if g is None or value is None or not f.get("quarter"):
        return None
    loss = (f.get("profit") or 0) < 0        # last year was a profit (else there is no growth figure) and this quarter is a loss
    return Seen(near(g) <= -float(value) or loss, g, {"growth": g, "profit": f.get("profit"), "loss": loss, "quarter": f["quarter"]}, str(f["quarter"]), f.get("result_on"))


def sales_up(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    g = f.get("sales_yoy")
    if g is None or value is None or not f.get("quarter"):
        return None
    return Seen(near(g) >= float(value), g, {"growth": g, "sales": f.get("sales"), "quarter": f["quarter"]}, str(f["quarter"]), f.get("result_on"))


def pe_below(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    pe = f.get("pe")
    if not pe or pe <= 0 or value is None:
        return None
    return Seen(last is not None and last >= float(value) > pe, pe, {"pe": pe})


def dividend_yield_above(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    y = f.get("yield")
    if y is None or value is None:
        return None
    return Seen(last is not None and last <= float(value) < y, y, {"yield": y})


def prism_below(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    was, now = f.get("prism_was"), f.get("prism")
    if was is None or now is None or value is None:
        return None
    return Seen(was >= float(value) > now, now, {"score": now, "was": was}, str(f["prism_day"]), f["prism_day"])


# ------------------------------------------------------------------------------------------------------------------ evening: owners

def _points(now: str, hit: Callable[[float, float], bool]) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        b, a = f.get(now), f.get(now + "_was")
        if a is None or b is None or value is None or not f.get("holders_of"):
            return None
        return Seen(hit(near(b - a), float(value)), b, {"points": b - a, "share": b, "was": a, "quarter": f["holders_of"]}, str(f["holders_of"]), f.get("holders_on"))
    return rule


promoter_sell = _points("promoters", lambda d, v: d <= -v)
fii_buy = _points("fii", lambda d, v: d >= v)
fii_sell = _points("fii", lambda d, v: d <= -v)


def pledge_up(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    b, a = f.get("pledge"), f.get("pledge_was")
    if a is None or b is None or not f.get("pledge_of"):
        return None
    return Seen(near(b) > near(a), b, {"share": b, "was": a, "quarter": f["pledge_of"]}, str(f["pledge_of"]), f.get("pledge_on"))


def superinvestor_trade(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    """`moves`: what tracked investors did, newest first: {"who", "did", "on", "text", "ref"}."""
    return _trades(f.get("moves"))


def insider_trade(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    """`trades`: purchases and sales in the market, newest first; gifts and staff shares are left out where they are read."""
    return _trades(f.get("trades"))


def _trades(rows: Optional[List[Dict[str, Any]]]) -> Optional[Seen]:
    if rows is None:
        return None
    if not rows:
        return Seen(False, None, {})
    return Seen(True, None, {"rows": rows}, str(rows[0]["ref"]), rows[0]["on"])


# ------------------------------------------------------------------------------------------------------------------ evening: funds

def _nav(hit: Callable[[float, float], bool]) -> Rule:
    def rule(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
        n = f.get("navs") or []
        if len(n) < 6 or not n[-6] or value is None:
            return None
        w = (n[-1] / n[-6] - 1) * 100
        return Seen(hit(near(w), float(value)), w, {"change": w, "nav": n[-1]}, str(f["nav_day"]))
    return rule


nav_fall_week = _nav(lambda w, v: w <= -v)
nav_rise_week = _nav(lambda w, v: w >= v)


def fund_score_fall(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    was, now = f.get("score_was"), f.get("score")
    if was is None or now is None or value is None:
        return None
    return Seen(was - now >= float(value), now, {"score": now, "was": was}, str(f["score_week"]), f["score_week"])


def fund_score_below(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    was, now = f.get("score_was"), f.get("score")
    if was is None or now is None or value is None:
        return None
    return Seen(was >= float(value) > now, now, {"score": now, "was": was}, str(f["score_week"]), f["score_week"])


def fund_size_fall(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    was, now = f.get("size_was"), f.get("size")
    if not was or now is None or value is None:
        return None
    c = (now / was - 1) * 100
    return Seen(near(c) <= -float(value), now, {"change": c, "size": now, "month": f["size_month"]}, str(f["size_month"]), f.get("size_on"))


def expense_ratio_up(f: Facts, value: Optional[float], last: Optional[float]) -> Optional[Seen]:
    was, now = f.get("ter_was"), f.get("ter")
    if was is None or now is None:
        return None
    return Seen(near(now) > near(was), now, {"ratio": now, "was": was}, str(f["ter_on"]), f["ter_on"])


RULES: Dict[str, Rule] = {n: globals()[n] for n in (
    "price_move_day", "price_rise_day", "price_fall_day", "price_move_week", "price_above", "price_below", "high_52w", "low_52w", "volume_spike", "circuit_hit", "rsi_above", "rsi_below",
    "dma_50_cross", "dma_200_cross", "profit_up", "profit_down", "sales_up", "pe_below", "dividend_yield_above", "prism_below", "promoter_sell", "pledge_up", "fii_buy", "fii_sell",
    "superinvestor_trade", "insider_trade", "nav_fall_week", "nav_rise_week", "fund_score_fall", "fund_score_below", "fund_size_fall", "expense_ratio_up")}
CROSSING = frozenset({"price_above", "price_below", "pe_below", "dividend_yield_above"})      # judged against the figure of the last check


def too_old(at: Optional[datetime], now: datetime, minutes: float) -> bool:
    """A price with no trade time is not used: nobody can say how old it is."""
    return at is None or (now - at).total_seconds() > minutes * 60
