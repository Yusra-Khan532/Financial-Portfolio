"""Which sentence My investments report shows, and with which words (task #957, the pack's file 04 part 4). Pure: figures in, text out.

Every sentence describes; none advises. No sentence says more than its condition: a figure that is missing leaves its sentence out. A text that names a
rupee amount comes twice: `t` with the amounts and `h` for "Hide amounts" (a percentage in its place, or nothing). The page writes them as they are.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence

MONTHS = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December")
WORDS = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten")
SAFE = 6.0             # what money is taken to earn without risk, in the "return for the risk" figure
MINUS = "\u2212"


# ------------------------------------------------------------------------------------------------ how numbers and dates are written

def rs(v: float) -> str:
    """Whole rupees in the Indian grouping: ₹34,93,514."""
    n = str(int(abs(v) + 0.5))
    if len(n) > 3:
        head, tail = n[:-3], n[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        n = ",".join([head] * bool(head) + parts + [tail])
    return f"{MINUS if v < 0 and n != '0' else ''}₹{n}"


def srs(v: float) -> str:
    t = rs(abs(v))
    return t if t == "₹0" else f"{'+' if v > 0 else MINUS}{t}"


def pc(v: float, d: int = 1) -> str:
    """A change in percent, with its sign; no decimals from 1,000%."""
    if abs(v) >= 1000:
        d = 0
    t = f"{abs(v):,.{d}f}"
    return f"{'' if float(t.replace(',', '')) == 0 else '+' if v > 0 else MINUS}{t}%"


def pct(v: float, d: int = 1) -> str:
    return f"{abs(v):.{d}f}%"


def count(n: int, one: str, many: Optional[str] = None) -> str:
    return f"{n} {one if n == 1 else many or one + 's'}"


def word(n: int, cap: bool = False) -> str:
    t = WORDS[n] if 0 <= n <= 10 else str(n)
    return t[:1].upper() + t[1:] if cap else t


def day(v: Any, today: Optional[date] = None) -> str:
    """17 December; with the year when it is not this year's."""
    d = v if isinstance(v, date) else date.fromisoformat(str(v)[:10])
    return f"{d.day} {MONTHS[d.month - 1]}" + (f" {d.year}" if today and d.year != today.year and abs((d - today).days) > 200 else "")


def names(xs: Sequence[str]) -> str:
    xs = list(xs)
    return "" if not xs else xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def is_are(sector: str) -> str:
    """Industrials are, Healthcare is."""
    return "are" if sector.lower() in ("industrials", "utilities", "commodities", "financial services", "services", "fast moving consumer goods", "consumer goods") else "is"


def up_down(v: float) -> str:
    return "up" if v >= 0 else "down"


def rose_fell(v: float) -> str:
    return "rose" if v >= 0 else "fell"


def text(t: str, h: Optional[str] = None) -> Dict[str, str]:
    return {"t": t} if h is None or h == t else {"t": t, "h": h}


def item(topic: str, title: Dict[str, str], body: Dict[str, str], go: str, link: str) -> Dict[str, Any]:
    return {"topic": topic, "title": title, "text": body, "go": go, "link": link}


# ------------------------------------------------------------------------------------------------ five things to know

def _result(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    r = f.get("result")
    if not r or r["cover"] < 0.5 or not r["paid"]:
        return None
    g, p = r["gain"], r["gain"] / r["paid"] * 100
    side = "above" if g > 0 else "below"
    on = f" on the {r['n']} holdings with a buy price" if r["n"] < r["of"] else ""
    shares = ""
    if r.get("shares"):
        k = r["up"] if g > 0 else r["down"]
        shares = f" {k} of your {count(r['shares'], 'share')} {'is' if k == 1 else 'are'} {side} {'theirs' if on else 'their buy price' if k != 1 else 'its buy price'}."
    if abs(p) < 1:
        return item("result", text("You are about where you started"), text(f"The difference is {srs(g)}, or {pc(p)}{on}.{shares}", f"The difference is {pc(p)}{on}.{shares}"), "Gain or loss, one by one", "all:perf")
    return item("result", text(f"You are {rs(abs(g))} {side} what you paid", f"You are {pct(p)} {side} what you paid"), text(f"That is {pc(p)}{on}.{shares}"),
                "Gain or loss, one by one", "all:perf")


def _index(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    a = f.get("against")
    if not a or a["cover"] < 0.5 or not a["paid"] or (a.get("days") or 0) < 91:
        return None
    own, ix = (a["now"] / a["paid"] - 1) * 100, (a["twin"] / a["paid"] - 1) * 100
    gap = a["twin"] - a["now"]
    beat = f"{a['beat']} of {count(a['n'], 'share')} did better than the index."
    ours = f"It would be {up_down(ix)} {pct(ix)}, and yours {'is' if a['n'] == 1 else 'are'} {up_down(own)} {pct(own)}."
    if abs(own - ix) < 1:
        return item("index", text("The same money in the Nifty 500 would have done about the same"), text(f"{ours} {beat}"), "You against the index", "did")
    how = "better" if gap > 0 else "worse"
    return item("index", text(f"The same money in the Nifty 500 would have done {how}"),
                text(f"It would be worth {rs(abs(gap))} {'more' if gap > 0 else 'less'} today. {beat}", f"{ours} {beat}"), "You against the index", "did")


def _growth(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    p = f.get("price")
    if not p or p["n"] < 5 or p.get("growth") is None or p.get("ixGrowth") is None or not p.get("pe") or not p.get("ixPe") or p["pe"] <= 0:
        return None
    g, ig, pe, ipe = p["growth"], p["ixGrowth"], p["pe"], p["ixPe"]
    same_g = abs(g - ig) <= 0.1 * max(abs(ig), 1)
    same_p = abs(pe / ipe - 1) <= 0.1
    fast = "about as fast as" if same_g else "faster than" if g > ig else "slower than"
    cost = "about the same" if same_p else "more" if pe > ipe else "less"
    good = not same_g and not same_p and ((g > ig) != (pe > ipe))
    verb = "Profit rose" if g >= 0 else "Profit fell"
    other = f"{pct(ig, 0)} for the Nifty 50" if (ig >= 0) == (g >= 0) else f"a {'rise' if ig >= 0 else 'fall'} of {pct(ig, 0)} for the Nifty 50"
    return item("growth", text(f"Your companies grew {fast} the index, {'but' if good else 'and'} cost {cost}"),
                text(f"{verb} {pct(g, 0)}, against {other}. You pay {pe:.1f} times profit, against {ipe:.1f}."), "The comparison", "price")


def _bet(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    b = f.get("bet")
    if not b:
        return None
    if b["pct"] < 20:
        return item("bet", text("Your money is spread across sectors"), text(f"No sector is above {pct(b['pct'])} of {f['of']}."), "All sectors", "own")
    ind = f": {names(b['industries'])}" if b.get("industries") else ""
    return item("bet", text(f"{b['sector']} {is_are(b['sector'])} your biggest bet"),
                text(f"{pct(b['pct'])} of {f['of']}, in {b['k']} of your {count(b['n'], 'share')}{ind}." if b.get("k") else f"{pct(b['pct'])} of {f['of']}."), "All sectors", "own")


def _risk(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    r = f.get("risk")
    if not r or r.get("beta") is None:
        return None
    fall = r["beta"] * 10
    cost = text(f"A 10% market fall would cost about {rs(r['value'] * fall / 100)}." if r.get("value") else f"A 10% market fall would cost about {pct(fall)}.",
                f"A 10% market fall would cost about {pct(fall)}.")
    if r.get("shareRisk") is not None:
        s = r["shareRisk"]
        if 40 < s < 60:
            head, say = "Risk is shared between your shares and your funds", f"Shares cause {pct(s, 0)} of the ups and downs."
        else:
            who = "Shares" if s >= 60 else "Funds and ETFs"
            head, say = f"{who} carry most of the risk", f"They cause {pct(s if s >= 60 else 100 - s, 0)} of the ups and downs."
        return item("risk", text(head), text(f"{say} {cost['t']}", f"{say} {cost.get('h', cost['t'])}"), "The risk", "risk")
    b, who = r["beta"], f["who"]
    if f["view"] == "eq":
        head = f"{who} move {'with' if 0.9 <= round(b, 2) < 1.1 else 'more than' if b >= 1.1 else 'less than'} the market"
    else:
        head = f"They swing {'about as much as' if 0.9 <= round(b, 2) < 1.1 else 'more than' if b >= 1.1 else 'less than'} the Indian market"
    base = f"A 10% fall in the Nifty 500 would cost you about {pct(fall)}"
    return item("risk", text(head), text(base + (f", or {rs(r['value'] * fall / 100)}." if r.get("value") else "."), base + "."), "The risk", "risk")


def _large(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    c = f.get("largest")
    if not c or c["pct"] < 10:
        return None
    return item("large", text(f"{c['name']} is {pct(c['pct'])} of {f['of']}"), text("It is the largest single company you hold."), "Your largest companies", "own")


def _abroad(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    m = f.get("mix")
    if f["view"] != "fd" or not m or max(m.get("abroad", 0), m.get("gold", 0)) < 25:
        return None
    a, g = m.get("abroad", 0), m.get("gold", 0)
    head = f"{pct(a, 0)} is in shares abroad, and {pct(g, 0)} is gold and silver" if a >= 1 and g >= 1 else f"{pct(a, 0)} is in shares abroad" if a >= g else f"{pct(g, 0)} is gold and silver"
    rest = [f"{pct(m['indian'], 0)} is in Indian shares you can see." if m.get("indian") else "", f"{pct(m['notLoaded'], 0)} is in funds with no file yet." if m.get("notLoaded") else ""]
    return item("abroad", text(head), text(" ".join(x for x in rest if x) or "From the monthly file of each fund and ETF."), "What is inside", "own")


def _etf_year(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    e = f.get("etfYear")
    if f["view"] != "fd" or not e or e.get("y") is None or e.get("ix") is None:
        return None
    y, ix = e["y"], e["ix"]
    low = f" {e['low']} fell most." if e.get("low") and y < 0 else ""
    head = f"Your ETFs {rose_fell(y)} while the market {rose_fell(ix)}" if (y >= 0) != (ix >= 0) else f"Your ETFs {rose_fell(y)}, and so did the market"
    return item("etf", text(head), text(f"{up_down(y).capitalize()} {pct(y)} in a year, against {pc(ix)} for the Nifty 500.{low}"), "ETF by ETF", "did")


def _cost(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    c = f.get("cost")
    if f["view"] != "fd" or not c or not c.get("rs"):
        return None
    parts = [f"{pct(c['etfPct'], 2)} on the ETFs" if c.get("etfPct") is not None else "", f"{pct(c['mfPct'], 2)} on the funds" if c.get("mfPct") is not None else ""]
    parts = [p for p in parts if p]
    top = f" {c['top']} costs most, at {pct(c['topPct'], 2)}." if c.get("top") else ""
    return item("cost", text(f"They cost you {rs(c['rs'])} a year", f"They cost you about {pct(c['pct'])} a year"), text(f"{names(parts)}.{top}"), "Cost by cost", "funds")


def _repeat(f: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    ps = [p for p in f.get("repeats") or [] if p["pct"] >= 30]
    if f["view"] != "fd" or not ps:
        return None
    n = len(ps)
    return item("repeat", text(f"{word(n, True)} {'pair holds' if n == 1 else 'pairs hold'} much the same thing"),
                text(names([f"{p['a']} with {p['b']} ({pct(p['pct'], 0)})" for p in ps[:3]]) + "."), "The overlap", "funds")


ORDER = (_result, _index, _growth, _bet, _risk, _large, _abroad, _etf_year, _cost, _repeat)


def five(f: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The first five of the list that hold, each topic once, in the list's order."""
    out: List[Dict[str, Any]] = []
    for rule in ORDER:
        x = rule(f)
        if x:
            out.append(x)
        if len(out) == 5:
            break
    return out


# ------------------------------------------------------------------------------------------------ the line under each title

def own_line(f: Dict[str, Any]) -> Optional[Dict[str, str]]:
    b, top, n = f.get("bet"), f.get("top10"), f.get("companies") or 0
    if f["view"] == "fd":
        m = f.get("mix") or {}
        parts = [f"{pct(m[k], 0)} {w}" for k, w in (("abroad", "in shares abroad"), ("gold", "in gold and silver"), ("indian", "in Indian shares you can see")) if (m.get(k) or 0) >= 1]
        return text((f"{names(parts)}. " if parts else "") + (f"{count(n, 'company', 'companies')} {'sits' if n == 1 else 'sit'} inside." if n else "")) if parts or n else None
    if not b or not top:
        return None
    head = f"{b['sector']} {is_are(b['sector'])} {pct(b['pct'])} of {f['of']}. "
    if n < 15:
        return text(head + (f"Your three largest companies are {pct(f['top3'])}." if n > 3 else f"You hold {count(n, 'company', 'companies')}."))
    return text(head + f"Your ten largest companies are {pct(top)}" + (f", out of {n} held directly or through funds." if f["view"] == "all" else "."))


def did_line(f: Dict[str, Any]) -> Optional[Dict[str, str]]:
    a = f.get("against")
    if f["view"] == "fd" or not a or not a["paid"]:
        e = f.get("etfYear")
        if not e or e.get("y") is None or e.get("ix") is None:
            return None
        return text(f"Your ETFs are {up_down(e['y'])} {pct(e['y'])} over the past year, while the Nifty 500 is {up_down(e['ix'])} {pct(e['ix'])}.")
    own, ix = (a["now"] / a["paid"] - 1) * 100, (a["twin"] / a["paid"] - 1) * 100
    who = "The share with a buy date is" if a["n"] == 1 else f"The {a['n']} shares with a buy date are"
    return text(f"{who} {up_down(own)} {pct(own)}. The same money in the Nifty 500 would be {up_down(ix)} {pct(ix)}.")


def tax_line(n_sales: int, total: float, dividends: float, companies: int, known: bool = True, lost: bool = True) -> Dict[str, str]:
    div = f"dividends brought {rs(dividends)}" if dividends else "no dividend came in"
    if not n_sales:
        return text(f"You sold nothing since 1 April, and {div}.", "You sold nothing since 1 April." + (f" Dividends came from {count(companies, 'company', 'companies')}." if companies else ""))
    if not known:
        head = f"{'The sale' if n_sales == 1 else 'The sales'} since 1 April {'lacks' if n_sales == 1 else 'lack'} a buy price or a sale price, so the profit is not known."
        return text(f"{head} {div[:1].upper() + div[1:]}.", head + (f" Dividends came from {count(companies, 'company', 'companies')}." if companies else ""))
    verb = "made" if total >= 0 else "lost"
    after = " after losses" if lost else ""
    return text(f"Sales since 1 April {verb} {rs(abs(total))}{after}, and {div}." if total >= 0 else f"Sales since 1 April lost {rs(abs(total))}, and {div}.",
                f"Your sales since 1 April made a {('profit, after losses' if lost else 'profit') if total >= 0 else 'loss'}." + (f" Dividends came from {count(companies, 'company', 'companies')}." if companies else ""))


def strong_line(f: Dict[str, Any]) -> Optional[Dict[str, str]]:
    s = f.get("strength")
    if not s:
        return None
    if s.get("prism") and s.get("rated"):
        n = s["n"]
        weak = s["weak"]
        return text(f"{s['good']} of your {count(n, 'company', 'companies')} {'is' if s['good'] == 1 else 'are'} Strong or Healthy, and {weak or 'none'} {'is' if weak == 1 else 'are'} Weak or Poor.")
    g = s.get("growth")
    lead = f"{s['ahead']} of the {s['n']} {'is' if s['ahead'] == 1 else 'are'} ahead of their peers" if s.get("compared") else ""
    if g is None:
        return text(lead + ".") if lead else None
    return text(f"Their profit {rose_fell(g)} {pct(g, 0)} together" + (f", and {lead}." if lead else "."))


def times(g: float, ig: float) -> str:
    """How fast the companies grew next to the index: about nine times as fast, faster, about as fast, slower."""
    if abs(g - ig) <= 0.1 * max(abs(ig), 1):
        return "about as fast"
    if ig > 0 and g / ig >= 2:
        n = g / ig
        return "more than ten times as fast" if n > 10.5 else "about twice as fast" if round(n) == 2 else f"about {word(round(n))} times as fast"
    return "faster" if g > ig else "slower"


def price_line(f: Dict[str, Any]) -> Optional[Dict[str, str]]:
    p = f.get("price")
    if not p or not p.get("pe") or not p.get("ixPe"):
        return text("Together your companies made a loss over the last four quarters, so there is no price for their profit.") if p and p.get("loss") else None
    x = (p["pe"] / p["ixPe"] - 1) * 100
    head = "You pay about the same as the Nifty 50 for each rupee of profit" if abs(x) <= 5 else f"You pay {pct(x, 0)} {'more' if x > 0 else 'less'} than the Nifty 50 for each rupee of profit"
    g = f", for companies growing {times(p['growth'], p['ixGrowth'])}" if p.get("growth") is not None and p.get("ixGrowth") is not None and p["growth"] > 0 else ""
    return text(f"{head}{g}.")


def risk_line(f: Dict[str, Any]) -> Optional[Dict[str, str]]:
    r = f.get("risk")
    if not r or r.get("beta") is None:
        return None
    base = f"A 10% fall in the Nifty 500 would cost you about {pct(r['beta'] * 10)}"
    return text(base + (f", or {rs(r['value'] * r['beta'] / 10)}." if r.get("value") else "."), base + ".")


def funds_line(total: Optional[float], high: Optional[float], low: Optional[float]) -> Optional[Dict[str, str]]:
    rest = "" if high is None else f"The ETF takes {pct(high, 2)} a year." if low is None or low == high else f"The costliest ETF takes {pct(high, 2)}, the cheapest {pct(low, 2)}."
    if not total:
        return text(rest) if rest else None
    return text(f"They cost {rs(total)} a year. {rest}".strip(), rest or "Their cost is taken from the price every day.")


def month_line(m: Dict[str, Any]) -> Optional[Dict[str, str]]:
    if m.get("change") is None:
        return None
    a = f"From {day(m['from'])} to {day(m['to'])} you are {up_down(m['change'])} "
    mostly = f", mostly on {m['mostly']}" if m.get("mostly") else ""
    ix = f" The Nifty 500 {rose_fell(m['ix'])} {pct(m['ix'])}." if m.get("ix") is not None else ""
    return text(f"{a}{rs(abs(m['change']))}, or {pct(m['pct'])}{mostly}.{ix}", f"{a}{pct(m['pct'])}{mostly}.{ix}")


# ------------------------------------------------------------------------------------------------ in plain words (what you pay)

def plain(kind: str, mine: Optional[float], index: Optional[float]) -> Optional[str]:
    if mine is None or index is None:
        return None
    if kind == "growth":
        if mine < 0:
            return "Their profit fell"
        t = times(mine, index)
        return "Grew more slowly" if t == "slower" else "Grew faster" if t == "faster" else f"Grew {t}"
    if index <= 0:
        return None
    r = mine / index
    x = (r - 1) * 100
    same, more = abs(x) <= 5, x > 0
    if kind == "pe":
        return "About the same as the Nifty 50" if same else f"You pay {pct(x, 0)} {'more than for the Nifty 50' if more else 'less'}"
    if kind == "pb":
        return "About the same" if same else f"{pct(x, 0)} {'more' if more else 'less'}"
    if kind == "dy":
        return "About the same" if same else "More than twice" if r > 2 else "Less than half" if r < 0.5 else f"{pct(x, 0)} {'more' if more else 'less'}"
    if kind == "roe":
        return f"Your companies earn {'about the same' if same else 'more' if more else 'less'} on their own money"
    return None


# ------------------------------------------------------------------------------------------------ the boxes

def gap_box(g: Optional[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    if not g:
        return None
    d = date.fromisoformat(g["d"])
    head = f"More than half of the {'gap to' if g['behind'] else 'lead over'} the index opened since {day(d)}"
    if g["then"] <= 0:
        return text(f"{head}: it is {rs(g['now'])} now.", f"{head}: it is {pct(g['nowPct'], 0)} of what you paid now.")
    return text(f"{head}: it was {rs(g['then'])} then and is {rs(g['now'])} now.", f"{head}: it was {pct(g['thenPct'], 0)} of what you had paid then and is {pct(g['nowPct'], 0)} now.")


def look_box(who: str, y: Optional[float], iy: Optional[float], q: Optional[float], iq: Optional[float], own: Optional[float], cheaper: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, str]]:
    """Under "Today's list, looked back a year": what the list did against the index, and why it is not the member's own result when the two pull apart."""
    if y is None or iy is None:
        return None
    a = y - iy
    s = f"{who} {'beat' if a >= 0 else 'trail'} the Nifty 500 by {abs(a):.1f} points over a year"
    if q is not None and iq is not None:
        b = q - iq
        s += f", {'but' if (a >= 0) != (b >= 0) else 'and'} {'beat' if b >= 0 else 'trail'} it by {abs(b):.1f} points over three months"
    s += "."
    if own is not None and ((y >= 0) != (own >= 0) or abs(y - own) >= 10):
        s += " That is not your own result: it starts on the day you bought, and this looks at the whole year."
        if cheaper and abs(cheaper["pct"]) >= 10:
            s += (f" The shares you bought from {cheaper['month']} on cost you {pct(cheaper['pct'], 0)} {'more' if cheaper['pct'] > 0 else 'less'} than they did a year ago."
                  + (" The rise came before you bought." if cheaper["pct"] > 0 and own < 0 else ""))
    return text(s)


def turning_box(rows: Sequence[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    if not rows:
        return None
    return text("Turning long term next: " + ", ".join(f"{'part of ' if r['part'] else ''}{r['n']} on {day(r['on'])}" for r in rows) + ".")


def yearly_box(total: Optional[float], y: Optional[float], ix: Optional[float]) -> Optional[Dict[str, str]]:
    if not total or y is None:
        return None
    t = f" The Nifty 50 pays {ix:.2f}%." if ix else ""
    return text(f"At last year\u2019s rate your shares pay about {rs(total)} a year, {y:.2f}% of what they are worth.{t}", f"At last year\u2019s rate your shares pay {y:.2f}% of what they are worth in a year.{t}")


def sell_box(rows: Sequence[Dict[str, Any]], what: str, of: int, funds: bool) -> Optional[Dict[str, str]]:
    """rows: [{n, days, tv}] hardest first; `of`: every one asked about."""
    if not rows:
        return None
    slow = [r for r in rows if r["days"] > 1]
    top = rows[0]
    tv = f"only about ₹{top['tv']:.0f} Cr" if top["tv"] >= 1 else "under ₹1 Cr"
    if not slow:
        who = f"All {of} {what}" if of > 1 else f"Your {what}"
        s = f"{who} could be sold within a day without taking more than a tenth of the day\u2019s trading. The hardest is {top['n']}: {tv} of it changes hands in a day."
    else:
        s = (f"{len(rows) - len(slow)} of {len(rows)} could be sold within a day without taking more than a tenth of the day\u2019s trading. "
             f"{top['n']} would take about {top['days']} days.")
    if len(rows) < of:
        s += f" {of - len(rows)} {'has' if of - len(rows) == 1 else 'have'} no trading figures yet."
    return text(s + (" Mutual fund units go back to the fund house at the day\u2019s NAV." if funds else ""))


def reward_box(who: str, y: Optional[float], swing: Optional[float], iy: Sequence[Optional[float]]) -> Optional[Dict[str, str]]:
    if y is None or swing is None:
        return None
    x = y - SAFE
    s = f"Over the past year {who} paid {abs(x):.1f} points {'more' if x >= 0 else 'less'} than a safe {SAFE:.0f}%, for a swing of {pct(swing)}."
    known = [v for v in iy if v is not None]
    if len(known) == 2 and all(v < SAFE for v in known):
        s += f" Both indices paid less than {SAFE:.0f}%{' too' if x < 0 else ''}."
    elif len(known) == 2 and all(v >= SAFE for v in known):
        s += f" Both indices paid more than {SAFE:.0f}%{' too' if x >= 0 else ''}."
    return text(s)


def alike_box(pairs: Sequence[Dict[str, Any]]) -> Optional[Dict[str, str]]:
    ps = [p for p in pairs if p["corr"] >= 0.90]
    if not ps:
        return None
    p = ps[0]
    return text(f"By price, {p['a']} and {p['b']} move almost as one, at {p['corr']:.2f}. Their files are not loaded yet, so what they hold cannot be compared.")


def every(answer: Any) -> List[str]:
    """Every text of an answer (for the wording check in the tests)."""
    out: List[str] = []
    if isinstance(answer, dict):
        if isinstance(answer.get("t"), str):
            out += [answer["t"]] + ([answer["h"]] if isinstance(answer.get("h"), str) else [])
        for v in answer.values():
            out += every(v)
    elif isinstance(answer, list):
        for v in answer:
            out += every(v)
    return out
