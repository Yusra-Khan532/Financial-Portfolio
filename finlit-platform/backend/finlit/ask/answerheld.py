"""One company, one held figure, and what stands behind it: its return on equity and the three things that make it, how long its customers take to
pay, its cash and investments, and how it makes its money. Every figure is a line of its stored yearly statements, or worked out from them with the
sum shown; the way a business is paid is told from FinLit's own report on its industry. Pure: tested."""
from __future__ import annotations

import math
import re
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence

from ..learn import pack
from . import answerdoc as D
from . import answerfill as F
from . import answergate
from . import companywords as W

YEARS = 6
PAGE_GAP = 0.2                     # how far a year's ROE may stand from the company page's own figure, in points
ASKS = (
    ("model", re.compile(r"\bbusiness model\b|\bhow (?:does|do|did) .{2,60}\b(?:make|earn)s? (?:its |their )?(?:money|a living)\b(?!.*\b(?:quarter|results?|q[1-4])\b)", re.I)),
    ("days", re.compile(r"\bworking[- ]capital (?:days|cycle)\b|\bcash conversion cycle\b|\b(?:debtor|receivables?) days\b|\bcollection period\b|\bcollect (?:cash|money|payments?) from (?:its )?customers\b", re.I)),
    ("turned", re.compile(r"\b(?:turn|convert)\w* (?:\w+ ){0,3}profits? (?:in)?to cash\b|\bcash conversion\b(?! cycle)|\b(?:free )?cash flow (?:with|to|against|and|versus|vs\.?) (?:its )?(?:net )?profit\b", re.I)),
    ("returns", re.compile(r"(?=.*\b(?:roce|roe|return on (?:equity|capital employed))\b)(?=.*\b(?:trend|history|over (?:the )?(?:last |past )?\w+ years|each year|by year|chang\w+)\b)", re.I)),
    ("roe", re.compile(r"(?=.*\b(?:roe|return on equity)\b)(?=.*(?:\bwhat (?:drives|makes|decides|explains|lies behind)\b|\bwhy\b|\bexplain\b|\bdrivers?\b))", re.I)),
    ("cash", re.compile(r"^(?!.*\b(?:generat\w*|flows?|burn\w*|paid|pay|return\w*|spen[dt]\w*|rais\w*|using|used?)\b)(?=.*(?:\bhow much cash\b|\bcash (?:and|&) (?:current )?investments\b|\bcash (?:balance|pile|reserves?)\b|\bcash and (?:cash equivalents|bank)\b))", re.I)),
)


def asked(question: str) -> Optional[str]:
    """"model", "days", "turned", "returns", "roe" or "cash", or None. A plain "what is its ROE" keeps its one line: here the question asks what lies behind it."""
    return next((k for k, rx in ASKS if rx.search(question or "")), None)


class _Held:
    """The yearly statements side by side, by year end."""

    def __init__(self, who: Mapping[str, Any]) -> None:
        self.who, self.sym, self.name = who, who["symbol"], who["name"]
        self.doc = F._Doc(self.sym)
        fin = who.get("fin") if isinstance(who.get("fin"), dict) else {}
        self.year = (fin or {}).get("yearly") or {}
        self.basis = str(((fin or {}).get("meta") or {}).get("statement") or "") or None
        if self.basis not in D.BASES:
            self.basis = None
        pl = self.year.get("pl") or {}
        self.ends = [str(e)[:10] for e in pl.get("periodEnds") or []][-YEARS:]
        self.names = [str(p) for p in pl.get("periods") or []][-YEARS:]
        self.src: Dict[str, str] = {}

    def v(self, part: str, key: str, end: str) -> Optional[float]:
        t = self.year.get(part) or {}
        at = {str(e)[:10]: i for i, e in enumerate(t.get("periodEnds") or [])}
        return F._at(t.get("rows") or {}, key, at.get(end))

    def c(self, part: str, key: str, n: int) -> str:
        """The cell of a stored line in the n-th year shown; its id."""
        cid = f"{key}.y{n}"
        if cid not in self.doc.cells:
            what = {"pl": "yearly results", "bs": "balance sheet", "cf": "cash flows"}[part]
            src = self.doc.source(f"FinLit company report, {what}, {self.name}, {self.names[0]} to {self.names[-1]}", link=f"/stocks/{self.sym}#financials")
            v = self.v(part, key, self.ends[n])
            self.doc.put(cid, D.cell(v, "inr_cr", self.names[n], src, self.basis, loss=key == "net_profit"))
        return cid

    def made(self, cid: str, op: str, formula: str, ins: Sequence[str], unit: str, n: int) -> str:
        self.doc.put(cid, D.derive(op, formula, ins, self.doc.cells, unit, self.names[n]))
        return cid

    def run(self, held: Callable[[int], bool]) -> List[int]:
        """The newest years on end for which it holds; [] when the newest one is missing. A gap ends the run: years on either side are not "over the years"."""
        out: List[int] = []
        for n in range(len(self.ends) - 1, -1, -1):
            if not held(n) or (out and int(self.ends[out[0]][:4]) - int(self.ends[n][:4]) != 1):
                break
            out.insert(0, n)
        return out

    def sold(self, n: int) -> float:
        """The profit of a business since sold or separated in that year, where it was large; else 0. The company page leaves it out by the same rule."""
        d, np = self.v("pl", "discontinued_profit", self.ends[n]) or 0.0, self.v("pl", "net_profit", self.ends[n]) or 0.0
        return d if np and abs(d) >= F.MATERIAL * abs(np) else 0.0

    def own(self, n: int) -> str:
        """The cell of that year's net profit, without a large business since sold or separated."""
        np = self.c("pl", "net_profit", n)
        return self.made(f"own.y{n}", "difference", "net profit less the profit of a business since sold or separated", [np, self.c("pl", "discontinued_profit", n)], "inr_cr", n) if self.sold(n) else np

    def once(self, n: int, *only: str) -> Optional[tuple[str, str]]:
        """A one-off item, or a business since sold or separated, large in that year's profit: its cell, and what it was."""
        at = {"net_profit": [self.v("pl", "net_profit", self.ends[n])], "profit_before_tax": [self.v("pl", "profit_before_tax", self.ends[n])],
              **{k: [self.v("pl", k, self.ends[n])] for k in ("discontinued_profit", "exceptional_items")}}
        big = dict(F.large(at, 0)) if at["net_profit"][0] else {}
        for key in only or ("discontinued_profit", "exceptional_items"):
            v = big.get(key) or 0
            if v:
                cid = self.made(f"once.y{n}", "size", "the size of the amount", [self.c("pl", key, n)], "inr_cr", n)
                word = "gain" if v > 0 else "loss" if key == "discontinued_profit" else "charge"
                return cid, f"a one-off {word} of {{{cid}}} before tax" if key == "exceptional_items" else f"a {word} of {{{cid}}} from a business it has since sold or separated"
        return None

    def finish(self, typ: str, verdict: str, scope: str, body: Sequence[Optional[Dict[str, Any]]], follow: Sequence[str], keep: Sequence[str] = ()) -> Dict[str, Any]:
        blocks = [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *[b for b in body if b]]
        used, todo = set(), [i for b in blocks for i in D._cell_ids(b)]
        while todo:                                        # what a figure is worked out from stays with it
            i = todo.pop()
            if i not in used:
                used.add(i)
                todo += ((self.doc.cells.get(i) or {}).get("derived") or {}).get("inputs", [])
        cells = {k: c for k, c in self.doc.cells.items() if k in used}
        told = {c["source"] for c in cells.values()} | {b.get("source") for b in blocks} | set(keep)
        return {"v": D.VERSION, "type": typ, "subject": {"kind": "company", "id": self.sym, "name": self.name}, "private": False, "cells": cells, "blocks": [
            *blocks, {"kind": "sources", "items": [s for s in self.doc.sources if s["id"] in told]}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}


def _how_paid(line: str) -> str:
    """The first sentence of how companies of its kind are paid, short enough for line one ("The firms sell ... for the hours worked or for an
    agreed outcome"): cut at a clause, never inside one."""
    t = line.rstrip(".")
    for cut in (t, *(t[:m.start()] for m in reversed(list(re.finditer(r"; |, and many |, and most |, and some ", t))))):
        if len(cut.split()) <= 24:
            return cut + "."
    return ""


def _went(now: float, then: float, unit: str, cell: str, when: str) -> str:
    """"up from {cell} a year earlier"; two that print alike have not moved."""
    return f"the same as {when}" if D.show(now, unit) == D.show(then, unit) else f"{'up' if now > then else 'down'} from {{{cell}}} {when}"


@D.finished
def roe(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Return on equity in three parts that multiply to it: what is kept of each rupee of sales, the sales each rupee of assets brings, and the assets
    run on each rupee of the owners' money. The profit leaves out a business since sold where that was large, as the company page's own ROE does, and each
    year is checked against that page: a year that differs is blank, and with the newest one not agreeing there is no document. None too without two
    years of all four lines, or in a year of loss."""
    h = _Held(who)
    sold = h.sold
    lines = (("pl", "net_profit"), ("pl", "revenue"), ("bs", "total_equity"), ("bs", "total_assets"))
    at = h.run(lambda n: all((h.v(p, k, h.ends[n]) or 0) > 0 for p, k in lines) and (h.v("pl", "net_profit", h.ends[n]) or 0) > sold(n))
    ratios = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    hist = (ratios or {}).get("history") or {}
    page = {str(p): F.B._num(v) for p, v in zip(hist.get("periods") or [], (hist.get("rows") or {}).get("roe") or [])}
    if str(((ratios or {}).get("meta") or {}).get("statement") or h.basis or "") != str(h.basis or ""):          # the page's ratios on another basis check nothing
        return None

    def agrees(n: int) -> bool:
        held = page.get(h.names[n])
        mine = ((h.v("pl", "net_profit", h.ends[n]) or 0) - sold(n)) / (h.v("bs", "total_equity", h.ends[n]) or 1) * 100
        return held is not None and abs(held - mine) <= PAGE_GAP
    good = [n for n in at if agrees(n)]
    if len(good) < 2 or not at or good[-1] != at[-1]:
        return None
    at = at[at.index(good[0]):]
    sales = "revenue" if who.get("lender") else "sales"
    rows, left = [], []
    for n in at:
        if n not in good:
            why = {"blank": "differs from the company page" if page.get(h.names[n]) is not None else "not on the company page"}
            rows.append({"good": "none", "cells": {"when": {"text": h.names[n]}, **{k: dict(why) for k in ("roe", "kept", "turn", "lev")}}})
            continue
        np, rev, eq, ta = h.c("pl", "net_profit", n), h.c("pl", "revenue", n), h.c("bs", "total_equity", n), h.c("bs", "total_assets", n)
        if sold(n):
            np = h.own(n)
            left.append((n, h.c("pl", "discontinued_profit", n)))
        rows.append({"good": "none", "cells": {
            "when": {"text": h.names[n]}, "roe": {"cell": h.made(f"roe.y{n}", "share", "net profit as a share of shareholders' money at the year's end", [np, eq], "pct", n)},
            "kept": {"cell": h.made(f"kept.y{n}", "share", f"net profit as a share of {sales}", [np, rev], "pct", n)},
            "turn": {"cell": h.made(f"turn.y{n}", "share", f"{sales} as a share of total assets at the year's end", [rev, ta], "pct", n)},
            "lev": {"cell": h.made(f"lev.y{n}", "times", "total assets over shareholders' money, at the year's end", [ta, eq], "x2", n)}}})
    z, a = good[-1], good[0]
    val = lambda k, n: float(h.doc.cells[f"{k}.y{n}"]["value"])          # noqa: E731
    latest = ((ratios or {}).get("latest") or {}).get("roe") or {}
    now = F.B._num(latest.get("value"))
    ttm = now is not None and str(latest.get("period")) == "TTM" and D.show(round(now, 1), "pct") != D.show(val("roe", z), "pct")          # the same figure is no other one
    if now is not None and ttm:
        h.doc.put("roe.ttm", D.cell(round(now, 1), "pct", "last 12 months", h.doc.source(f"FinLit company report, ratios, {h.name}", link=f"/stocks/{h.sym}#ratios")))
    first = f"{F.whose(h.name)} return on equity (ROE) was {{roe.y{z}}} in {h.names[z]}"
    first += f", {_went(val('roe', z), val('roe', z - 1), 'pct', f'roe.y{z - 1}', 'the year before')}." if z - 1 in good else "."
    lead = f"{first} It kept {{kept.y{z}}} of its {sales} as profit, and had assets {{lev.y{z}}} its shareholders' money."
    ones = [(n, o) for n in good if (o := h.once(n, "exceptional_items"))]
    near = next(((n, o) for n, o in reversed(ones) if n >= z - 1), None)
    if near:                                               # what makes a year unusual is told before what it is made of
        held = f" {h.names[near[0]]}'s profit held {near[1][1]}."
        lead = lead + held if D.words_in(lead + held, h.doc.cells) <= F.VERDICT_WORDS else first + held
    elif ttm and D.words_in(lead + " Over the last 12 months it was {roe.ttm}.", h.doc.cells) <= F.VERDICT_WORDS:
        lead += " Over the last 12 months it was {roe.ttm}."
    parts = {"kept": "what it keeps of each rupee", "turn": f"the {sales} its assets bring in", "lev": "how much it borrows and owes beside its own money"}
    moves = {k: math.log(val(k, z) / val(k, a)) for k in parts}
    total = math.log(val("roe", z) / val("roe", a))
    big = max(moves, key=lambda k: moves[k] if total > 0 else -moves[k])
    points: List[Dict[str, Any]] = []
    if abs(val("roe", z) - val("roe", a)) >= 1 and moves[big] * total > 0:
        points.append({"claim": f"Since {h.names[a]}, the part that moved it most was {parts[big]}.", "meaning": f"That went from {{{big}.y{a}}} to {{{big}.y{z}}}, while ROE went from {{roe.y{a}}} to {{roe.y{z}}}."})
    else:
        points.append({"claim": f"It is close to where it was in {h.names[a]}.", "meaning": f"ROE was {{roe.y{a}}} then and {{roe.y{z}}} in {h.names[z]}."})
    if left:
        told = []
        for n, c in left[-2:]:
            h.made(f"gone.y{n}", "size", "the size of the amount", [c], "inr_cr", n)
            told.append(f"In {h.names[n]} it {'added' if sold(n) > 0 else 'took away'} {{gone.y{n}}}.")
        points.append({"claim": "A business since sold or separated is left out of these figures.", "meaning": f"{' '.join(told)} It won't come again, so ROE is worked out without it."})
    if ones:
        points.append({"claim": f"{', '.join(h.names[n] for n, _ in ones[-3:])}: not a usual year.", "meaning": " ".join(f"{h.names[n]}'s profit held {o[1]}, which moves that year's ROE." for n, o in ones[-3:])})
    points.append({"claim": "Three things multiply to make it.", "meaning": f"How much of each rupee of {sales} is kept, how much {sales} the assets bring, and how many rupees of assets stand on each rupee of the owners' money."})
    points.append({"claim": "More borrowing lifts ROE, and the risk with it.", "meaning": "A lender runs on borrowed money, so compare it with other lenders and look at its bad loans beside it." if who.get("lender") in ("bank", "nbfc") else
                   "The same profit on less of the owners' money shows a higher ROE. Look at debt beside it."})
    if ttm:
        points.append({"claim": "The figure for the last 12 months is another one: {roe.ttm}.", "meaning": "It counts the newest quarters, so it differs from the full year's."})
    table = {"kind": "table", "title": f"What makes {F.whose(h.name)} ROE, {h.names[a]} to {h.names[z]}", "columns": [{"key": "when", "label": "Year", "type": "text", "priority": 1}, {"key": "roe", "label": "ROE", "type": "percent", "priority": 1},
             {"key": "kept", "label": f"Profit kept of {sales}", "type": "percent", "priority": 1}, {"key": "turn", "label": f"{sales.capitalize()} for assets", "type": "percent", "priority": 3},
             {"key": "lev", "label": "Assets to own money", "type": "multiple", "priority": 2}], "rows": rows}

    def multiplied(n: int) -> float:
        return round(val("kept", n), 1) * round(val("turn", n), 1) / 100 * round(val("lev", n), 2)
    if any(abs(multiplied(n) - round(val("roe", n), 1)) > 0.1 for n in good):          # a reader's own sum misses only through the rounding of a small part
        table["note"] = "The three parts multiply to ROE. They are rounded here, so your own sum can differ by a few tenths of a point."
    chart = {"kind": "chart", "form": "line", "unit": "pct", "title": F.ran(f"{F.whose(h.name)} ROE", val("roe", good[0]), val("roe", good[-1]), f"{{roe.y{good[0]}}}", f"{{roe.y{good[-1]}}}", f", {h.names[good[0]]} to {h.names[good[-1]]}") if good else "", "x": [h.names[n] for n in at], "series": [{"name": "ROE", "values": [val("roe", n) if n in good else None for n in at]}],
             "source": h.doc.cells[f"roe.y{z}"]["source"]} if len(good) >= 4 else None
    scope = f"{h.name}, years {h.names[a]} to {h.names[z]}" + (f"; {h.basis}" if h.basis else "") + ". Worked out on each year's closing balance sheet."
    if left:
        scope += f" Profit here leaves out a business since sold or separated ({', '.join(h.names[n] for n, _ in left)})."
    return h.finish("measure", lead, scope, [table, chart, {"kind": "points", "title": "What drives it", "items": points[:5]}],
                    ["What is return on equity?", f"What went well and what did not in {F.whose(h.name)} latest results?"])


_CYCLE = re.compile(r"\bworking[- ]capital (?:days|cycle)\b|\bcash conversion cycle\b", re.I)
_COLLECTS = re.compile(r"\bcollect\w*\b|\b(?:debtor|receivables?) days\b", re.I)


@D.finished
def days(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """How many days of sales customers owed at each year's end, and the whole cash cycle where the report holds it; a question that names only the cycle
    gets the cycle first. None for a lender."""
    h = _Held(who)
    at = h.run(lambda n: (h.v("pl", "revenue", h.ends[n]) or 0) > 0 and (h.v("bs", "receivables", h.ends[n]) or 0) > 0)
    if who.get("lender") or len(at) < 2:
        return None
    rows = []
    for n in at:
        rec, rev = h.c("bs", "receivables", n), h.c("pl", "revenue", n)
        h.doc.put("year", D.cell(365, "count", "a year", h.doc.cells[rev]["source"]))
        h.made(f"day.y{n}", "times", "the year's sales divided by 365", [rev, "year"], "inr_cr", n)
        rows.append({"good": "none", "cells": {"when": {"text": h.names[n]}, "rev": {"cell": rev}, "rec": {"cell": rec},
                                               "days": {"cell": h.made(f"days.y{n}", "times", "what customers owed at the year's end, divided by a day's sales", [rec, f"day.y{n}"], "days", n)}}})
    z, y = at[-1], at[-2]
    val = lambda n: float(h.doc.cells[f"days.y{n}"]["value"])          # noqa: E731
    got = ((who.get("ratios") or {}).get("latest") or {}).get("cash_conversion_cycle") or {}
    whole = F.B._num(got.get("value")) if str(got.get("period")) == "TTM" else None
    named = bool(_CYCLE.search(question))
    ahead = named and not _COLLECTS.search(question)       # the one asked for stands first, and the name once
    whose, big = (F.whose(h.name),) * 2 if ahead else ("its", "Its")
    owed = f"{'Its' if ahead else F.whose(h.name)} customers owed it {{days.y{z}}} of sales at the end of {h.names[z]}, {_went(val(z), val(y), 'days', f'days.y{y}', 'a year earlier')}."
    points = [{"claim": "This is roughly how long customers take to pay, on the year-end balance.", "meaning": f"They owed {{receivables.y{z}}} at the year's end, and a day's sales came to {{day.y{z}}}. The first over the second gives the days."}]
    cycle = ""
    if whole is not None:
        h.doc.put("cycle", D.cell(round(whole), "days", "last 12 months", h.doc.source(f"FinLit company report, ratios, {h.name}", link=f"/stocks/{h.sym}#ratios")))
        if round(whole) > 0:
            cycle = f"Counting the stock it holds and the time it takes to pay suppliers, {whose} cash is tied up for {{cycle}}."
            points.append({"claim": "The whole cash cycle is another figure: {cycle}.", "meaning": "It starts when the company pays for goods and ends when the customer pays. FinLit's report has it over the last 12 months."})
        elif round(whole) < 0:
            h.doc.put("cycle.size", D.derive("size", "the size of the figure", ["cycle"], h.doc.cells, "days", "last 12 months"))
            cycle = f"{big} suppliers are paid about {{cycle.size}} after customers have paid, so it runs on its suppliers' money."
            points.append({"claim": "The whole cash cycle is another figure, and here it is below zero.", "meaning": "Goods are sold and the money is in before the suppliers' bills are paid. FinLit's report has it over the last 12 months."})
        else:
            cycle = f"{big} suppliers are paid at about the time its customers pay, so its cash cycle comes to {{cycle}}."
            points.append({"claim": "The whole cash cycle is another figure, and here it is nil.", "meaning": "It starts when the company pays for goods and ends when the customer pays. FinLit's report has it over the last 12 months."})
    elif named:
        cycle = f"FinLit doesn't hold {whose} whole cash cycle."
    lead = " ".join(t for t in ((cycle, owed) if ahead else (owed, cycle)) if t)
    points.append({"claim": "Fewer days is better for cash.", "meaning": "Rising days with rising sales can mean customers are being given longer to pay. Compare it with companies in the same business, as each trade has its own habits."})
    table = {"kind": "table", "title": f"What customers owed {h.name} at each year's end", "columns": [{"key": "when", "label": "Year", "type": "text", "priority": 1}, {"key": "days", "label": "Days of sales owed", "type": "number", "priority": 1},
             {"key": "rec", "label": "Owed by customers", "type": "money", "priority": 2}, {"key": "rev", "label": "Sales", "type": "money", "priority": 3}], "rows": rows}
    return h.finish("measure", lead, f"{h.name}, years {h.names[at[0]]} to {h.names[z]}" + (f"; {h.basis}" if h.basis else "") + ". The days are worked out by FinLit on each year's closing figures.", [table, {"kind": "points", "title": "How to read it", "items": points}],
                    [f"How has {h.name} changed over the last five years?", "What is working capital?"])


@D.finished
def cash(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Cash and investments at the last year ends, beside what is owed to lenders. None for a lender, or with either line missing."""
    h = _Held(who)
    at = h.run(lambda n: h.v("bs", "cash", h.ends[n]) is not None and h.v("bs", "investments", h.ends[n]) is not None)
    if who.get("lender") or len(at) < 2:
        return None
    owes = [n for n in at if h.v("bs", "borrowings", h.ends[n]) is not None]
    rows = []
    for n in at:
        ca, inv = h.c("bs", "cash", n), h.c("bs", "investments", n)
        cells = {"when": {"text": h.names[n]}, "cash": {"cell": ca}, "inv": {"cell": inv}, "both": {"cell": h.made(f"both.y{n}", "sum", "cash plus investments", [ca, inv], "inr_cr", n)}}
        if owes:
            cells["debt"] = {"cell": h.c("bs", "borrowings", n)} if n in owes else {"blank": "not held"}
        rows.append({"good": "none", "cells": cells})
    z, y = at[-1], at[-2]
    val = lambda n: float(h.doc.cells[f"both.y{n}"]["value"])          # noqa: E731
    lead = f"{h.name} held {{both.y{z}}} of cash and investments at the end of {h.names[z]}: {{cash.y{z}}} of cash and {{investments.y{z}}} of investments. That is {_went(val(z), val(y), 'inr_cr', f'both.y{y}', 'a year earlier')}."
    points = [{"claim": "Cash can be used at once; investments may not be.", "meaning": "Investments here can hold funds that are easy to sell and also long-term stakes in other companies. FinLit's figures don't split the two."}]
    if z in owes:
        debt = h.v("bs", "borrowings", h.ends[z]) or 0
        more = "more" if val(z) > debt else "less"
        points.insert(0, {"claim": f"It holds {more} than it owes to lenders.", "meaning": f"Borrowings were {{borrowings.y{z}}} at the end of {h.names[z]}." if debt else f"It had no borrowings at the end of {h.names[z]}."})
    op, paid = h.v("cf", "operating", h.ends[z]), h.v("cf", "dividends_paid", h.ends[z])
    if op is not None and op > 0:
        text = f"Running the business brought in {{operating.y{z}}} of cash in {h.names[z]}."
        h.c("cf", "operating", z)
        if paid:
            c = h.c("cf", "dividends_paid", z)
            h.made("paid.size", "size", "the size of the amount", [c], "inr_cr", z)
            text += " It paid {paid.size} as dividends."
        points.append({"claim": "Cash comes in and goes out through the year.", "meaning": text})
    points.append({"claim": "This is one day's picture.", "meaning": "It is the balance on the last day of the financial year, and it can be higher or lower on other days."})
    table = {"kind": "table", "title": f"{F.whose(h.name)} cash and investments at each year's end", "columns": [{"key": "when", "label": "Year", "type": "text", "priority": 1}, {"key": "both", "label": "Together", "type": "money", "priority": 1},
             {"key": "cash", "label": "Cash", "type": "money", "priority": 2}, {"key": "inv", "label": "Investments", "type": "money", "priority": 2}, *([{"key": "debt", "label": "Borrowings", "type": "money", "priority": 3}] if owes else [])], "rows": rows}
    chart = {"kind": "chart", "form": "bar", "unit": "inr_cr", "title": F.ran(f"{F.whose(h.name)} cash and investments", val(at[0]), val(at[-1]), f"{{both.y{at[0]}}}", f"{{both.y{at[-1]}}}", f", {h.names[at[0]]} to {h.names[at[-1]]}"), "x": [h.names[n] for n in at], "series": [{"name": "Cash and investments", "values": [val(n) for n in at]}],
             "source": h.doc.cells[f"both.y{z}"]["source"]} if len(at) >= 4 else None
    return h.finish("measure", lead, f"{h.name}, years {h.names[at[0]]} to {h.names[z]}" + (f"; {h.basis}" if h.basis else "") + ".", [table, chart, {"kind": "points", "title": "How to read it", "items": points[:5]}],
                    [f"How has {h.name} changed over the last five years?", f"What dividends has {h.name} paid?"])


@D.finished
def turned(who: Mapping[str, Any]) -> Optional[Dict[str, Any]]:
    """Whether profit arrives as cash: net profit beside the cash the business brought in and what was left after capital spending, year by year. None
    for a lender, whose cash flows are its loans, or without two years of both."""
    h = _Held(who)
    at = h.run(lambda n: all(h.v(p, k, h.ends[n]) is not None for p, k in (("pl", "net_profit"), ("cf", "operating"), ("cf", "free_cash_flow"))))
    if who.get("lender") or len(at) < 2:
        return None
    profit = lambda n: (h.v("pl", "net_profit", h.ends[n]) or 0) - h.sold(n)          # noqa: E731
    rows = []
    for n in at:
        np, op, fcf = h.own(n), h.c("cf", "operating", n), h.c("cf", "free_cash_flow", n)
        good = profit(n) > 0
        rows.append({"good": "none", "cells": {"when": {"text": h.names[n]}, "np": {"cell": np}, "op": {"cell": op}, "fcf": {"cell": fcf},
                                               "of": {"cell": h.made(f"of.y{n}", "share", "free cash flow as a share of net profit", [fcf, np], "pct", n)} if good else {"blank": "a loss"}}})
    z, a = at[-1], at[0]
    tot = {}
    for k, part in (("net_profit", "pl"), ("free_cash_flow", "cf")):
        ins = [h.own(n) if part == "pl" else h.c(part, k, n) for n in at]
        h.doc.put(f"all.{k}", D.derive("sum", "the years added up", ins, h.doc.cells, "inr_cr", f"{h.names[a]} to {h.names[z]}"))
        tot[k] = float(h.doc.cells[f"all.{k}"]["value"])
    if tot["net_profit"] <= 0:
        return None
    h.doc.put("all.of", D.derive("share", "free cash flow as a share of net profit", ["all.free_cash_flow", "all.net_profit"], h.doc.cells, "pct", f"{h.names[a]} to {h.names[z]}"))
    share, count = tot["free_cash_flow"] / tot["net_profit"], F.NUMBERS[len(at)]
    says = "Most of its profit arrived as cash" if 0.75 <= share < 1 else "More cash than profit came in" if share >= 1 else "Part of its profit arrived as free cash" if share > 0 else "Its profit did not arrive as free cash"
    if share > 0:
        lead = f"{says}. Over the {count} years from {h.names[a]} to {h.names[z]}, {h.name} made {{all.net_profit}} of net profit and {{all.free_cash_flow}} of free cash flow, {{all.of}} of it."
    else:
        h.made("all.out", "size", "the size of the amount", ["all.free_cash_flow"], "inr_cr", z)
        lead = f"{says}. Over the {count} years from {h.names[a]} to {h.names[z]}, {h.name} made {{all.net_profit}} of net profit, but {{all.out}} more cash went out than came in, after capital spending."
    ones = [(n, o) for n in at if (o := h.once(n, "exceptional_items"))]
    gone = [h.names[n] for n in at if h.sold(n)]
    points = [{"claim": "Free cash flow is what is left after capital spending.", "meaning": "It is the cash the business brings in, less what it spends on plants, stores and machines."}]
    op, np, now = h.v("cf", "operating", h.ends[z]) or 0, profit(z), h.own(z)
    points.insert(0, {"claim": f"In {h.names[z]} the business {'brought in more cash than' if op > np else 'brought in less cash than' if op > 0 else 'used cash beside'} its net profit.",
                      "meaning": f"Its cash from running the business was {{operating.y{z}}}, against a net profit of {{{now}}}."} if np > 0 else {"claim": f"{h.names[z]} was a year of loss.", "meaning": f"Its result was a {{{now}}}."})
    points.append({"claim": "A gap in one year isn't a fault by itself.", "meaning": "Stock bought ahead of sales, customers paying later, or a new plant all take cash first. A gap that lasts for years is worth looking into."})
    table = {"kind": "table", "title": f"{F.whose(h.name)} profit beside its cash, {h.names[a]} to {h.names[z]}", "columns": [{"key": "when", "label": "Year", "type": "text", "priority": 1}, {"key": "np", "label": "Net profit", "type": "money", "priority": 1},
             {"key": "op", "label": "Cash from the business", "type": "money", "priority": 3}, {"key": "fcf", "label": "Free cash flow", "type": "money", "priority": 1}, {"key": "of", "label": "Free cash flow to profit", "type": "percent", "priority": 2}], "rows": rows,
             **({"note": " ".join(f"{h.names[n]}'s profit held {o[1]}." for n, o in ones)} if ones else {})}
    return h.finish("measure", lead, f"{h.name}, years {h.names[a]} to {h.names[z]}" + (f"; {h.basis}" if h.basis else "") + "." + (f" Profit here leaves out a business since sold or separated ({', '.join(gone)})." if gone else ""), [table, {"kind": "points", "title": "How to read it", "items": points}],
                    [f"How much cash and investments does {h.name} hold?", f"How has {h.name} changed over the last five years?"])


RETURNS = {"roce": ("return on capital employed (ROCE)", "ROCE", "It is the operating profit a company earns on all the money put into it, its owners' and its lenders'."),
           "roe": ("return on equity (ROE)", "ROE", "It is the net profit a company earns on its owners' own money.")}


@D.finished
def returns(who: Mapping[str, Any], question: str = "") -> Optional[Dict[str, Any]]:
    """ROCE or ROE by year, as FinLit's company report holds it, with its highest and lowest year. None with fewer than four years on end."""
    key = "roce" if re.search(r"\broce\b|capital employed", question, re.I) else "roe"
    if key == "roce" and who.get("lender"):                # a lender's borrowings are its raw material: ROCE does not describe it
        return None
    long, name, means = RETURNS[key]
    h = _Held(who)
    ratios = who.get("ratios") if isinstance(who.get("ratios"), dict) else {}
    hist = (ratios or {}).get("history") or {}
    got = [(str(p), F.B._num(v)) for p, v in zip(hist.get("periods") or [], (hist.get("rows") or {}).get(key) or [])][-10:]
    first = max((i + 1 for i, (_, v) in enumerate(got) if v is None), default=0)          # the years on end up to the newest
    years = [(p, float(v)) for p, v in got[first:] if v is not None]
    if len(years) < 4:
        return None
    src = h.doc.source(f"FinLit company report, ratios, {h.name}, {years[0][0]} to {years[-1][0]}", link=f"/stocks/{h.sym}#ratios")
    basis = str(((ratios or {}).get("meta") or {}).get("statement") or "")
    basis = basis if basis in D.BASES else ""
    for p, v in years:
        h.doc.put(f"r.{p.lower()}", D.cell(round(v, 1), "pct", p, src, basis or None))
    at = lambda p: f"{{r.{p.lower()}}}"          # noqa: E731
    (p0, v0), (p1, v1) = years[0], years[-1]
    top, low = max(years, key=lambda y: y[1]), min(years, key=lambda y: y[1])
    lead = f"{F.whose(h.name)} {long} was {at(p1)} in {p1}, {_went(v1, v0, 'pct', f'r.{p0.lower()}', f'in {p0}')}. " if D.show(v1, "pct") != D.show(v0, "pct") else f"{F.whose(h.name)} {long} was {at(p1)} in {p1}, the same as in {p0}. "
    if D.show(top[1], "pct") != D.show(low[1], "pct"):
        lead += f"Its highest year was {top[0]}, at {at(top[0])}, and its lowest {low[0]}, at {at(low[0])}."
    rows = []
    for n, (p, _) in enumerate(years):
        c: Dict[str, Any] = {"when": {"text": p}, "v": {"cell": f"r.{p.lower()}"}, "chg": {"blank": "first year shown"}}
        if n:
            cid = f"chg.{p.lower()}"
            h.doc.put(cid, D.derive("difference", "this year less the year before", [f"r.{p.lower()}", f"r.{years[n - 1][0].lower()}"], h.doc.cells, "pp", p, signed=True))
            c["chg"] = {"cell": cid}
        rows.append({"good": "none", "cells": c})
    asked_for = re.search(r"\b(?:10|ten)\b", question)
    return h.finish("measure", lead, f"{h.name}, years {p0} to {p1}" + (f"; {basis}" if basis else "") + ".", [
        {"kind": "chart", "form": "line", "unit": "pct", "title": F.ran(f"{F.whose(h.name)} {name}", years[0][1], years[-1][1], f"{{r.{years[0][0].lower()}}}", f"{{r.{years[-1][0].lower()}}}", f", {p0} to {p1}"), "x": [p for p, _ in years], "series": [{"name": name, "values": [round(v, 1) for _, v in years]}], "source": src},
        {"kind": "table", "title": f"{F.whose(h.name)} {name}, {p0} to {p1}", "columns": [{"key": "when", "label": "Year", "type": "text", "priority": 1}, {"key": "v", "label": name, "type": "percent", "priority": 1}, {"key": "chg", "label": "Change on the year before", "type": "number", "priority": 2}], "rows": rows},
        {"kind": "points", "title": "How to read it", "items": [{"claim": f"What {name} counts.", "meaning": means},
                                                                {"claim": "Look at the run of years, not one.", "meaning": "One year can be bent by a one-off item, a large purchase or a weak market. Compare it with companies in the same business."}]},
        {"kind": "nothold", "text": f"FinLit holds {F.NUMBERS[len(years)] if len(years) < len(F.NUMBERS) else 'nine'} years on end of this figure for {h.name}, not ten."} if asked_for and len(years) < 10 else None],
        [f"How has {h.name} changed over the last five years?", f"What went well and what did not in {F.whose(h.name)} latest results?"])


# the sentence such a paragraph opens with: one kind of company and what it earns on ("A software firm sells its people's time"), never a count of ways
_OPENS = re.compile(r"^An? [\w ,&'-]{3,60}? (?:earns?|sells|makes money|is paid|keeps)\b(?!.{0,60}\b(?:two|three|four|five|different|several) (?:\w+ )?ways\b)")
_OPEN_TO_ALL = re.compile(r"^(?:The|These|Most|Large) (?:[\w-]+ ){0,4}(?:firms|companies|makers|lenders|banks|operators)\b[^.]*\b(?:sell|are paid|bill|earn|charge)\b")          # the same, as an overview puts it
_NOT = re.compile(r"\d|\u27e6|\b(?:above|below|this report|the table|FinLit|quarter|year earlier|worked example|sub-industry)\b|:$", re.I)
PAID_WORDS = 95


def paid(symbol: str, levels: Sequence[str]) -> List[Dict[str, Any]]:
    """How companies in its line of business are paid: whole sentences, with no figure in them, from the narrowest of FinLit's reports on it that says so
    in a part the member may read. [] where that report tells of several kinds of company, as which one this is would be a guess."""
    for doc_id in W.reports_of(symbol)[:2]:                # a wider report speaks of several kinds of business at once
        d = pack.doc(doc_id, "full")
        if not d or not re.fullmatch(r"/learn/[\w/-]+", str(d.get("path") or "")):
            continue
        for key, opens, most in (("money", _OPENS, 4), ("overview", _OPEN_TO_ALL, 2)):
            s = next((s for s in d.get("sections") or [] if s.get("key") == key and not s.get("held") and s.get("access") in levels), None)
            lines = W._split(W._flat(str((s or {}).get("body_html") or "")))
            first = next((i for i, t in enumerate(lines[:1] if key == "money" else lines) if opens.search(t) and not _NOT.search(t)), None)
            if first is None:
                continue
            out: List[Dict[str, Any]] = []
            for t in lines[first:first + most]:
                if _NOT.search(t) or D.CAUSAL.search(t) or "for example" in t or len(t.split()) < 5 or sum(len(o["text"].split()) for o in out) + len(t.split()) > PAID_WORDS:
                    break
                out.append({"text": t, "section": key, "title": str((s or {}).get("title") or ""), "quarters": [], "report": str(d.get("title") or ""), "date": str(d.get("as_of") or "")[:10], "link": f"{d['path']}?view=full"})
            if sum(len(o["text"].split()) for o in out) >= 15:
                return out
    return []


@D.finished
def model(who: Mapping[str, Any], levels: Sequence[str] = ("free",)) -> Optional[Dict[str, Any]]:
    """How a company makes its money: what it does, how companies of its kind are paid, and what it kept of its sales. Where FinLit's reports open to
    the member do not say both of the first two but a report closed to their plan says more (COM-04 on Free), what it kept of its sales, and what this
    answer doesn't have; None otherwise."""
    h = _Held(who)
    words = who.get("words") or {}
    does = words.get("does") or words.get("makes")
    lines = paid(h.sym, levels)
    if not (does and lines) and not who.get("more"):
        return None
    what = (h.name + does["text"][len(does["name"]):] if does["text"].startswith(does["name"]) else does["text"]) if does else \
        f"{h.name} is listed under {who['industry']}." if who.get("industry") else ""
    keep = [W.sourced(h.doc, w) for w in ([does] if does else []) + lines[:1]]
    text = " ".join(t for w in lines if (t := W.carried(h.doc, w, "how.")))
    body: List[Optional[Dict[str, Any]]] = [{"kind": "howtoread", "title": f"How this industry earns: {lines[0]['report']}", "text": text, "source": keep[-1]}] if lines else []
    lender = bool(who.get("lender"))
    z = len(h.ends) - 1
    rev, np = (h.v("pl", "revenue", h.ends[z]), h.v("pl", "net_profit", h.ends[z])) if h.ends else (None, None)
    if not does and lines and (paid_ := _how_paid(lines[0]["text"])):          # its own part is closed to this plan: how its line of work earns is the answer
        what = f"{h.name} is listed under {who['industry']}. {paid_}" if who.get("industry") else paid_
        rest = f" What {h.name} itself does is told in FinLit's reports, part of {answergate.PLANS}."
        what += rest if D.words_in(what + rest, h.doc.cells) <= F.VERDICT_WORDS else ""
    lead = what
    if rev and rev > 0 and np is not None and np > 0:
        r, p = h.c("pl", "revenue", z), h.c("pl", "net_profit", z)
        h.made("kept", "share", "net profit as a share of sales", [p, r], "pct", z)
        sold = f" In {h.names[z]} it had {'revenue' if lender else 'sales'} of {{{r}}}"
        one = h.once(z)
        tails = (f"{sold}, and {{kept}} of that was left as net profit, which held {one[1]}.", f"{sold}.") if one else (f"{sold}, and {{kept}} of that was left as net profit.",)          # a profit bent by a one-off never stands without it
        if not what:
            tails = tuple(t.replace(f" In {h.names[z]} it had", f"In {h.names[z]} {h.name} had", 1) for t in tails)
        lead = next((what + t for t in tails if D.words_in(what + t, h.doc.cells) <= F.VERDICT_WORDS), what)
        rows = []
        for key, label, means in (("revenue", "Revenue" if lender else "Sales", "What came in from customers." if not lender else "Mostly interest on the loans it has given." if who.get("lender") in ("bank", "nbfc") else "What came in, mostly premiums and returns on investments."),
                                  ("operating_profit", "Operating profit", "What was left after running costs."), ("net_profit", "Net profit", "What was left for shareholders at the end.")):
            if (h.v("pl", key, h.ends[z]) or 0) > 0 and not (lender and key == "operating_profit"):
                c = h.c("pl", key, z)
                rows.append({"good": "none", "cells": {"name": {"text": label}, "now": {"cell": c}, "of": {"cell": h.made(f"of.{key}", "share", "as a share of sales", [c, r], "pct", z)} if key != "revenue" else {"blank": "the whole"}, "means": {"text": means}}})
        if len(rows) >= 2:
            body.append({"kind": "table", "title": f"From {'revenue' if lender else 'sales'} to profit, {h.names[z]}", "columns": [{"key": "name", "label": "Line", "type": "text", "priority": 1}, {"key": "now", "label": h.names[z], "type": "money", "priority": 1},
                         {"key": "of", "label": f"Share of {'revenue' if lender else 'sales'}", "type": "percent", "priority": 1}, {"key": "means", "label": "What it means", "type": "text", "priority": 3}], "rows": rows,
                         **({"note": f"{h.names[z]}'s net profit held {one[1]}."} if one else {})})
    if not lines:
        if len(body) < 1:                                  # no year to show: nothing of the question is answered
            return None
        body.append({"kind": "nothold", "text": f"This answer has what {h.name} kept of its {'revenue' if lender else 'sales'}. It doesn't have how a business of its kind is paid."})
    risk = [t for n, w in enumerate(W.risks(words)) if (t := W.carried(h.doc, w, f"risk{n}."))]
    if len(risk) > 1:
        body.append({"kind": "points", "title": "What could hurt it", "items": [{**D.claimed(t, h.doc.cells), "about": "report"} for t in risk]})
        keep += [W.sourced(h.doc, w) for w in W.risks(words)]
    return h.finish("overview", lead, f"{h.name}" + (f"; year {h.names[z]}" + (f", {h.basis}" if h.basis else "") if len(h.doc.cells) else "") + (". How it earns is told of its industry, from FinLit's report on it." if lines else "."), body,
                    [f"How has {h.name} changed over the last five years?", f"What went well and what did not in {F.whose(h.name)} latest results?"], keep)


def make(key: str, who: Mapping[str, Any], levels: Sequence[str] = ("free",), question: str = "") -> Optional[Dict[str, Any]]:
    return model(who, levels) if key == "model" else returns(who, question) if key == "returns" else days(who, question) if key == "days" else {"roe": roe, "cash": cash, "turned": turned}[key](who)
