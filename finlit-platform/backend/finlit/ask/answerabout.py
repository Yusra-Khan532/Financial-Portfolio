"""Fills the answer documents about one company over time (ANSWER-PRESENTATION.md, section 4), on one base: "tell me about X" (overview), "how has
X changed" (change) and "what happened with X lately" (lately).

The base is the company's yearly figures set against five years earlier (or the earliest year held), its latest quarter as the results answer
reads it, its filings and its owners. A year is read with the same lines as a quarter (answerfill._Lines), so a loss, a share and a change are
said the same way everywhere. A business sold or separated in the years is said first: such years are not like for like.

Pure: tested (tests/test_answer_about.py)."""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answercompare as C
from . import answerdoc as D
from . import answerfill as F
from . import answersplit
from . import companywords as W
from . import answermove as M
from .answerplan import BLOCKS

YEARS = 5
MOST_FILED = 6
OWNERS = {"promoters": "Promoters", "fii": "Foreign institutions", "dii": "Domestic institutions", "public": "Retail and other holders"}
_TOLD = re.compile(r"^.{0,90}?\b(?:has |have )?(?:informed|intimated|submitted to|filed with|notified) (?:to )?(?:the )?(?:stock )?exchanges?\b\s*(?:that|about|regarding|of|a copy of)?\s*", re.I)
_EMPTY = re.compile(r"please find|as attached|enclosed|general update|\bregulation \d|\bpursuant\b|with reference to", re.I)


MANY = 10                          # from here "times" says little: the two amounts are told
# A business that joined inside the years shown, checked by hand: {symbol: (the calendar year its first full-size year ends in, the sentence, the
# offset of that year)}. HDFC Ltd was merged into HDFC Bank with effect from 1 July 2023 (the bank's own filings), so FY24 is the first year with it.
JOINED: Dict[str, Tuple[str, str, int]] = {"HDFCBANK": ("2024", "HDFC Ltd merged into the bank in July 2023", 0)}


JOINED_SRC = {"HDFCBANK": ("FinLit Learn: General Insurance, growth drivers (HDFC Limited's merger into the bank, 1 July 2023)", "2026-12-21", "/learn/sectors/financial-services/insurance/general-insurance?view=full")}


# the rule below that sees a merger in the figures alone (sales and the number of shares both jump) speaks only once it has been shown on three real mergers
RULE_SHOWN = False


def unsure_debt(who: Dict[str, Any]) -> bool:
    """A jeweller's gold on loan may stand outside its borrowings, and FinLit's figures cannot say: the amounts are shown in the table and nothing is concluded from them."""
    return who.get("symbol") == "TITAN" or bool(re.search(r"\bjewel", str(who.get("industry") or ""), re.I))


class _Years:
    """The company's yearly figures: the newest year against the one five years earlier, or the earliest held."""

    def __init__(self, who: Dict[str, Any], whole: bool = False) -> None:
        """`whole`: when a business joined inside the years, start at the first full year after it, so that every change shown is a real one."""
        self.who, self.own, self.x = who, F._Doc(who["symbol"]), None
        self.joined, self.joined_src, self.since = "", "", ""
        year = ((who.get("fin") or {}).get("yearly") or {}) if isinstance(who.get("fin"), dict) else {}
        pl = year.get("pl") or {}
        ends, periods = pl.get("periodEnds") or [], pl.get("periods") or []
        rows = {k: list(v) for k, v in (pl.get("rows") or {}).items() if isinstance(v, list)}
        n = len(ends)
        if not n or len(periods) != n or F._at(rows, "revenue", n - 1) is None:
            return
        for part, keys in (("bs", ("borrowings",)), ("cf", ("free_cash_flow",))):        # the same years, from the other two statements
            t = year.get(part) or {}
            at = {str(e)[:10]: i for i, e in enumerate(t.get("periodEnds") or [])}
            for k in keys:
                rows[k] = [F._at(t.get("rows") or {}, k, at.get(str(e)[:10])) for e in ends]
        now = int(str(ends[-1])[:4])
        base = [i for i, e in enumerate(ends[:-1]) if 2 <= now - int(str(e)[:4]) <= YEARS and F._at(rows, "revenue", i) is not None]
        if not base and n == 2 and F._at(rows, "revenue", 0) is not None:          # a company listed after a split: two years are all there is
            base = [0]
        if not base:
            return
        known = JOINED.get(who["symbol"]) if whole else None
        after = next((i + 1 for i in range(base[0] + 1, n - 2) if known and str(ends[i])[:4] == known[0]), None)
        if known and after is not None and F._at(rows, "revenue", after) is not None:
            base = [after]
            self.since = f"{known[1]}, so the years are compared from {periods[after]}, the first full year after it."
        basis = str(((who["fin"].get("meta") or {}).get("statement")) or "")
        q = {"i": n - 1, "j": base[0], "against": "year", "before": None, "rows": rows, "periods": periods, "ends": ends, "basis": basis}
        src = self.own.source(f"FinLit company report, yearly results, {who['name']}, {periods[base[0]]} to {periods[-1]}", link=f"/stocks/{who['symbol']}#financials")
        x = F._Lines(self.own, q, who.get("lender") or "company", src)
        x.vs, x.span = f"in {periods[base[0]]}", "year"
        x.share()
        self.x, self.count, self.first, self.last = x, now - int(str(ends[base[0]])[:4]), periods[base[0]], periods[-1]
        gone = [abs(F._at(rows, "discontinued_profit", i) or 0) >= F.MATERIAL * abs(F._at(rows, "net_profit", i) or 1) for i in range(base[0], n)]
        self.short = n == 2 and base[0] == 0 and who["symbol"] in answersplit.SPLITS          # FinLit's own report counts its newest year alone as comparable
        self.split = any(gone) or self.short or answersplit.across(who["symbol"], ends[base[0]], ends[-1])                          # a business sold, closed or separated: sales and profit are not like for like
        self.bent = any(abs(x.v("exc", w) or 0) >= F.MATERIAL * abs(x.v("pbt", w) or 1) for w in ("now", "then"))

        self.joined = self._joined(ends, rows, base[0], n)

    def _joined(self, ends: Sequence[Any], rows: Dict[str, Any], first: int, n: int) -> str:
        """The sentence on a business that joined between the two years, when one did: a merger on the reviewed list, else a year in which sales and
        the number of shares both jumped (profit for each share against profit). '' when nothing of the kind is seen."""
        known = JOINED.get(self.who["symbol"])
        for i in range(first + 1, n):
            if known and known[0] == str(ends[i])[:4]:
                return f"{known[1]}, so the years before and after {self.x.q['periods'][known[2] + i]} are not like for like and not all of the rise is growth."

            def shares(k: int) -> float:
                a, e = F._at(rows, "net_profit", k), F._at(rows, "eps", k)
                return a / e if a and e and a * e > 0 and abs(e) >= 0.5 else 0.0
            a, b, u, v = shares(i - 1), shares(i), F._at(rows, "revenue", i - 1) or 0, F._at(rows, "revenue", i) or 0
            if RULE_SHOWN and a > 0 and b > 0 and u > 0 and 1.15 <= b / a <= 1.9 and v / u >= 1.4:
                return f"In {self.x.q['periods'][i]} sales and the number of shares both jumped, as when a business joins, so not all of the rise is its own growth."
        return ""

    def low(self) -> str:
        """The first year named as a low one, when its sales had fallen on the year before."""
        x, j = self.x, self.x.q["j"]
        top = "nii" if x.kind != "company" else "rev"
        a, b = (x.line(top, j - 1) if j > 0 else None), x.line(top, j)
        if a is None or b is None or a <= 0 or b >= 0.98 * a or (x.v(top) or 0) <= b:
            return ""
        x.at["base"] = j - 1
        x.c(top, "base"), x.c(top, "then")
        self.own.put("low.chg", D.derive("growth", "the change in percent", [f"{top}.then", f"{top}.base"], self.own.cells, "pct", f"{self.first} against {x.period('base')}", signed=True))
        self.own.put("low.by", D.derive("size", "the size of the change", ["low.chg"], self.own.cells, "pct", self.first))
        return f"{self.first} was itself a low year: sales had fallen {{low.by}} on {x.period('base')}, so the rise since starts from a low base."

    def words(self, text: str) -> str:
        return D.REF.sub(lambda m: "{y." + m.group(1) + "}", text)

    def profit(self) -> str:
        """The newest year's result, with the one-off or the business sold that bent it."""
        x, v = self.x, self.x.v("np") or 0
        said = f"a net {'loss' if v < 0 else 'profit'} of {x.size('np')}"
        gone, one = x.v("disc") or 0, x.v("exc") or 0
        if abs(gone) >= F.MATERIAL * abs(v or 1):
            return said + f", {x.size('disc')} of it from a business sold or separated" if gone > 0 < v else said + ", bent by a business sold or separated"
        return said + (f", with a one-off {'gain' if one > 0 else 'charge'} of {x.size('exc')} in it" if abs(one) >= F.MATERIAL * abs(x.v("pbt") or 1) else "")

    def times(self, key: str) -> Optional[str]:
        """"{rev.times}", how many times the earlier figure, when it is at least twice as much."""
        a, b = self.x.v(key), self.x.v(key, "then")
        if a is None or b is None or b <= 0 or (key == "debt" and unsure_debt(self.who)) or not 2 <= a / b < MANY:
            return None
        self.x.c(key), self.x.c(key, "then")
        self.own.put(f"{key}.times", D.derive("times", f"the {self.last} figure divided by the {self.first} one", [f"{key}.now", f"{key}.then"], self.own.cells, "x", f"{self.last} against {self.first}"))
        return "{" + f"{key}.times" + "}"

    def moved(self, key: str, span: bool = False) -> str:
        """How a line went over the years, in the one form used everywhere: "were 4.0 times the FY21 figure" from twice up, the two amounts when
        it began close to nothing, else "rose 43.2%". '' without a percent."""
        p, t = self.x.pct(key), self.times(key)
        if p is None:
            return ""
        when = f", {self.first} to {self.last}" if span else ""
        return f"grew to {t} the {self.first} figure" if t else f"went from {self.x.c(key, 'then')} to {self.x.c(key)}{when}" if p >= 100 * (MANY - 1) else f"{F._moved(p)} {self.x.by(key)}{when}"

    def peak(self) -> str:
        """The operating margin's best year in the span, when the newest is two points or more under it: its period; the cell is opm.peak."""
        x, at = self.x, range(self.x.q["j"], self.x.q["i"] + 1)
        kept = {i: 100 * o / r for i in at for o, r in [(F._at(x.q["rows"], "operating_profit", i), F._at(x.q["rows"], "revenue", i))] if o is not None and r}
        if x.kind != "company" or self.split or x.taxed("then") or len(kept) < 3 or x.at["now"] not in kept or x.v("opm") is None:
            return ""
        best = max(kept, key=lambda i: kept[i])
        if kept[best] - kept[x.at["now"]] < 2:
            return ""
        x.at["peak"] = best
        return str(x.q["periods"][best])

    def owes_faster(self) -> bool:
        """Whether borrowings grew faster than sales over the years, by an amount that is not lost beside a year's sales."""
        now, was, a, b = self.x.v("debt"), self.x.v("debt", "then"), self.x.v("rev"), self.x.v("rev", "then")
        return self.x.kind == "company" and not self.split and None not in (now, was, a, b) and now > was and now >= 0.01 * a and (was <= 0 or b <= 0 or now / was > a / b)

    def unsure(self) -> bool:
        """Whether borrowings rose so far, or belong to such a trade, that what is counted may have changed: told with its caution in every answer."""
        now, was = self.x.v("debt"), self.x.v("debt", "then") or 0
        return self.owes_faster() and (unsure_debt(self.who) or (not self.leapt() and was > 0 and (now or 0) >= MANY * was))

    def unsure_words(self, table: bool = True) -> str:
        """Without the year's table beside it, line one already has what sales did."""
        rest = f"while sales {self.moved('rev', True)}" if table or not self.times("rev") else "far faster than sales"
        return f"Borrowings went from {self.x.c('debt', 'then')} to {self.x.c('debt')}, {rest}. FinLit's figures don't show whether what is counted changed."

    def leapt(self) -> str:
        """The year that alone made three quarters of the rise in borrowings, at four times the year before: what is counted may have changed then, so
        only what is owed now is told. '' when they grew over several years."""
        x, at = self.x, list(range(self.x.q["j"], self.x.q["i"] + 1))
        held = [F._at(x.q["rows"], "borrowings", i) for i in at]
        if len(held) < 4 or any(v is None for v in held):
            return ""
        steps = [float(b) - float(a) for a, b in zip(held, held[1:])]          # type: ignore[arg-type]
        big = max(range(len(steps)), key=lambda n: steps[n])
        return str(x.q["periods"][at[big + 1]]) if steps[big] >= 0.75 * sum(steps) and float(held[big + 1]) >= 4 * max(float(held[big]), 1.0) else ""          # type: ignore[arg-type]

    def close(self, doc: F._Doc) -> None:
        if (self.joined or self.since) and self.who["symbol"] in JOINED_SRC:
            name, day, link = JOINED_SRC[self.who["symbol"]]
            self.joined_src = doc.source(name, words=self.joined or self.since or "", date=day, link=link)
        ids = {s["id"]: doc.source(s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")}) for s in self.own.sources}
        for cid, c in self.own.cells.items():
            c = {**c, "source": ids[c["source"]]}
            if c.get("derived"):
                c["derived"] = {**c["derived"], "inputs": [f"y.{i}" for i in c["derived"]["inputs"]]}
            doc.cells[f"y.{cid}"] = c


def what_it_does(stock: Any, name: str) -> str:
    """The first sentence of the company's description on FinLit, when it is short, holds no figure and reads as one sentence; else ''."""
    text = " ".join(str(((stock or {}).get("profile") or {}).get("description") or "").split())
    m = re.match(r"(.+?(?<!Ltd)(?<!Co)(?<!Inc)(?<!Corp)(?<!Pvt)\.)(?:\s|$)", text)
    said = m.group(1) if m else ""
    said = re.sub(r"^.{2,70}?\b(?:Limited|Ltd\.?|Corporation|Co\.)(?: \(.{2,20}\))?,? ", name + " ", said, count=1)
    return said if said and 5 <= len(said.split()) <= 26 and not D.typed_figure(said) and not re.search(r"\b(?:leading|largest|best|premier|renowned|world.class)\b", said, re.I) else ""


def _kept(x: Any) -> int:
    """1 when the operating margin is clearly higher than in the earlier year, -1 when lower, 0 when about the same (or not held)."""
    m, w = x.v("opm"), x.v("opm", "then")
    if m is None or w is None or x.taxed("then") or not (abs(m - w) >= 1 or abs(m - w) >= 0.3 and abs(m - w) >= 0.1 * w):
        return 0
    return 1 if m > w else -1


def x_by(x: Any) -> str:
    """"a rise of 113.7%", the size a cell."""
    return f"a {'rise' if (x.pct('np') or 0) > 0 else 'fall'} of {x.by('np')}"


NOTHING = "Nothing stood out here in the years and the quarter FinLit holds."


def _low(text: str, name: str) -> str:
    """A sentence as part of another: its first letter small, unless it is the company's name."""
    return text if text.startswith(name.split()[0]) else text[:1].lower() + text[1:]


def _slipped(y: _Years) -> bool:
    """Whether any row of the years' table went the weaker way: then a reader is never told that nothing stood out."""
    x = y.x
    if x is None or y.split:
        return True
    down = [k for k in ("rev", "op", "opm", "np", "nii", "fcf") if (a := x.v(k)) is not None and (b := x.v(k, "then")) is not None and a < b]
    return bool(down) or bool(x.kind == "company" and (y.peak() or y.owes_faster()))


def _trend(y: _Years, table: bool = False) -> List[Tuple[bool, float, str]]:
    """What the years show, as (stronger, how much it matters, the point): each with its two figures. `table`: the years stand in a table beside
    them, so a point that would only read two of its rows aloud is left out."""
    x, out = y.x, []
    if x is None:
        return out
    top = "nii" if x.kind != "company" else "rev"
    sales = {"bank": "Net interest income", "nbfc": "Income after interest", "company": "Sales"}[x.kind]
    span = f"{y.first} to {y.last}"
    a, b = x.pct(top), x.pct("np")
    if not y.split and not y.joined and a is not None and abs(a) >= 5:
        vals = [x.at["now"] - k for k in range(x.at["now"] - x.at["then"] + 1)][::-1]
        got = [x.line(top, i) for i in vals]
        ups = [v > u for u, v in zip(got, got[1:]) if u is not None and v is not None]
        t = y.times(top)
        if len(ups) == len(vals) - 1 >= 2:
            y.own.put("n.ups", D.cell(sum(ups), "count", span, x.src))
            y.own.put("n.steps", D.cell(len(ups), "count", span, x.src))
            out.append((a > 0, 5, f"{sales} {'grew' if a > 0 else 'fell'} from {y.first} to {y.last}. {'They' if sales == 'Sales' else 'It'} {'rose in every one of the {n.steps} years' if all(ups) else 'rose in {n.ups} of the {n.steps} years'}" +
                        ("." if t else f", from {x.c(top, 'then')} to {x.c(top)}." if a >= 100 * (MANY - 1) else f", {x.by(top)} {'more' if a > 0 else 'less'} in all.")))
    if not table and not y.split and not y.bent and a is not None and b is not None and abs(a - b) >= 10:
        if min(a, b) <= 0:
            told = f"Profit and {sales.lower()} moved apart. Net profit {F._moved(b)} {x.by('np')} while {sales.lower()} {F._moved(a)} {x.by(top)}, {span}."
        else:                                              # the two multiples are in the first line: here only what they come to
            told = f"Profit grew {'faster' if b > a else 'more slowly'} than {sales.lower()}. "
            told += f"It kept {x.c('npm')} of its sales as net profit in {y.last}, against {x.c('npm', 'then')} in {y.first}." if x.kind == "company" and y.times("np") and y.times(top) and None not in (x.v("npm"), x.v("npm", "then")) else \
                f"Net profit {y.moved('np')} and {sales.lower()} {y.moved(top, True)}."
        out.append((b > a, 4, told))
    elif (x.v("np") or 0) < 0:
        out.append((False, 6, f"It made a loss in {y.last}. The net loss was {x.size('np')}."))
    elif (x.v("np", "then") or 0) < 0 < (x.v("np") or 0) and not y.bent:
        out.append((True, 6, f"It turned a loss into a profit. It lost {x.size('np', 'then')} in {y.first} and made {x.c('np')} in {y.last}."))
    if x.kind != "company":
        return out
    p, up = x.pct("op"), _kept(x)
    peak = y.peak()                                        # a margin well under its best year always stands on the weaker side, and is not called higher beside it
    if peak:
        out.append((False, 4.6, f"Its operating margin is well under its best year. It was {x.c('opm')} in {y.last}, against {x.c('opm', 'peak')} in {peak}."))
        up = min(up, 0)
    if up and p is not None and a is not None and not y.split and not table:
        out.append((up > 0, 4.5, f"Its operating margin is {'higher' if up > 0 else 'lower'}. It was {x.c('opm')} in {y.last}, against {x.c('opm', 'then')} in {y.first}."))
    faster = y.owes_faster()
    if faster:                                             # always told, with both amounts, and nothing concluded from them
        leap = y.leapt()
        far = y.unsure()          # so far apart that what is counted may differ: told, and never first
        out.append((False, 2 if far and table else 5.2, y.unsure_words(table) if far else f"It owes more than it did. Borrowings were {x.c('debt')} in {y.last}; most of the rise came in one year, {leap}, and FinLit's figures don't say why." if leap else
                    f"Borrowings grew faster than sales. They went from {x.c('debt', 'then')} to {x.c('debt')}" + ("." if y.times("rev") and not table else f", while sales {y.moved('rev', True)}.")))
    debt, was, eq = x.v("debt"), x.v("debt", "then"), x.v("op")
    if not y.split and not faster and debt is not None and was is not None and eq and not unsure_debt(y.who) and max(debt, was) >= eq and abs(debt - was) >= 0.25 * max(was, 1):
        out.append((debt < was, 5.5 if debt >= MANY * max(was, 1) else 3, f"It {'owes less' if debt < was else 'owes more'}. Borrowings were {x.c('debt')} in {y.last} and {x.c('debt', 'then')} in {y.first}, against an operating profit of {x.c('op')} in {y.last}."))
    rows = x.q["rows"].get("free_cash_flow") or []
    held = [(i, rows[i]) for i in range(x.q["j"], x.q["i"] + 1) if i < len(rows) and rows[i] is not None]
    below = [i for i, v in held if v < 0]
    if len(held) >= 3 and (len(below) * 2 >= len(held) or not below):
        y.own.put("n.years", D.cell(len(held), "count", span, x.src))
        if below:
            y.own.put("n.below", D.cell(len(below), "count", span, x.src))
        out.append((not below, 2, "Cash was left after running costs and new plant in every year. That was so in all {n.years} years held." if not below else
                    "More cash went out than came in. That was so in {n.below} of {n.years} years, after running costs and spending on new plant."))
    return out


def _every(y: _Years) -> Optional[Dict[str, Any]]:
    """Every year held, one to a row, so a reader sees the road and not its two ends."""
    x = y.x
    if x is None:
        return None
    keys = {"company": ("rev", "opm", "np", "debt"), "bank": ("nii", "oi", "exp", "np"), "nbfc": ("rev", "fin", "nii", "np")}[x.kind]
    names = {"rev": "Sales" if x.kind == "company" else x.names["rev"], "debt": "Borrowings"}
    rows = []
    for i in range(x.q["j"], x.q["i"] + 1):
        when = "now" if i == x.q["i"] else "then" if i == x.q["j"] else f"y{i - x.q['j']}"
        x.at[when] = i
        rows.append({"good": "none", "cells": {"year": {"text": x.q["periods"][i]}, **{k: {"cell": "y." + x.c(k, when)[1:-1]} if x.v(k, when) is not None else {"blank": "below zero" if k == "opm" and x.v("op", when) is not None else "not held"} for k in keys}}})
    shown = [k for k in keys if any("cell" in r["cells"][k] for r in rows)]
    if len(rows) < 3 or len(shown) < 2:
        return None
    return {"kind": "table", "title": f"Year by year, {y.first} to {y.last}", "columns": [{"key": "year", "label": "Year", "type": "text", "priority": 1}, *(
        {"key": k, "label": names.get(k, x.names[k]), "type": "percent" if k == "opm" else "number", "priority": 1 if k in ("rev", "nii", "np") else 2, **({} if k == "opm" else {"unit": "\u20b9 crore"})} for k in shown)],
        "rows": [{**r, "cells": {k: r["cells"][k] for k in ("year", *shown)}} for r in rows]}


def _cash(y: _Years) -> Dict[str, Any]:
    """The change in free cash flow where a year ended below zero: a percent of such a figure says nothing, so it is told in words."""
    x = y.x
    now, was = x.v("fcf") or 0, x.v("fcf", "then") or 0          # type: ignore[union-attr]
    if now >= 0 or was >= 0:
        return {"text": "cash was left, after a year when more went out" if now >= 0 else "more went out than came in, after a year with cash left"}
    if now == was:
        return {"text": "as much went out"}
    diff = x.more("fcf")                                   # type: ignore[union-attr]
    y.own.put("fcf.gap", D.derive("size", "the size of the change", [diff], y.own.cells, "inr_cr", y.own.cells[diff]["period"]))
    return {"text": f"{{y.fcf.gap}} {'more' if now < was else 'less'} went out"}


def _table(y: _Years) -> Optional[Dict[str, Any]]:
    """The newest year beside the earlier one."""
    x = y.x
    if x is None:
        return None
    keys = {"company": ("rev", "op", "opm", "np", "debt", "fcf"), "bank": ("nii", "oi", "exp", "np"), "nbfc": ("rev", "fin", "nii", "np")}[x.kind]
    means = {"rev": "What it sold in the year; businesses bought are counted." if x.kind == "company" else "Mostly interest on the loans it has given.",
             "op": "What is left after running costs.", "opm": "Operating profit as a share of sales.", "debt": "What it owes to lenders.", "np": "What is left for shareholders.",
             "fcf": "Cash left after running costs and spending on new plant.", "nii": "What it earns from lending after paying for its money" + ("; businesses bought are counted." if y.joined else "."),
             "oi": "Fees, insurance and gains on investments.", "exp": "Interest, running costs and money set aside for bad loans.", "fin": "What it pays for the money it lends."}
    rows = []
    for k in keys:
        if x.v(k) is None or x.v(k, "then") is None:
            continue
        plain = k == "fcf" and min(x.v(k) or 0, x.v(k, "then") or 0) <= 0
        bent = bool(y.joined) or y.split or k == "np" and y.bent
        note = means[k] if y.joined else "One of the two years holds a large one-off item or a business sold, so they are not like for like." if bent else means[k]
        name = "Sales" if k == "rev" and x.kind == "company" else x.names[k]
        rows.append({"good": "none" if bent or plain or k in ("rev", "oi", "exp", "fin") else "down" if k == "debt" else "up", "cells": {
            "name": {"text": name}, "now": {"cell": "y." + x.c(k)[1:-1]}, "then": {"cell": "y." + x.c(k, "then")[1:-1]},
            "chg": ({"cell": "y." + t[1:-1]} if (t := y.times(k)) else {"cell": f"y.{x.more(k)}"}) if (x.pct(k) or 0) >= 200 and not (bent or plain) else {"blank": "not like for like"} if bent else _cash(y) if plain else {"cell": f"y.{x.chg(k)}"}, "means": {"text": note}}})
    if len(rows) < 2:
        return None
    unit = {"unit": "\u20b9 crore"}
    return {"kind": "table", "title": f"{y.last} against {y.first}", "columns": [
        {"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "now", "label": y.last, "type": "number", "priority": 1, **unit},
        {"key": "then", "label": y.first, "type": "number", "priority": 2, **unit}, {"key": "chg", "label": "Change", "type": "number", "priority": 2},
        {"key": "means", "label": "What it means", "type": "text", "priority": 3}], "rows": rows}


def _picture(y: _Years, name: str, doc: F._Doc) -> Optional[Dict[str, Any]]:
    x = y.x
    if x is None:
        return None
    a, b = x.q["j"], x.q["i"]
    key = "revenue" if x.kind == "company" else "net_profit"
    vals = [F._at(x.q["rows"], key, i) for i in range(a, b + 1)]
    if sum(v is not None for v in vals) < 3:
        return None
    what = "sales" if key == "revenue" else "net profit"
    title = f"{F.whose(name)} {what} each year, {y.first} to {y.last}"
    held = [v for v in vals if v is not None]
    if not y.split and vals[0] is not None and vals[-1] is not None and min(held) > 0:          # what the bars show, unless a business sold bends them
        steps = [v > u for u, v in zip(held, held[1:])]
        short = "rev" if key == "revenue" else "np"
        title = f"{F.whose(name)} {what} {'rose' if steps[0] else 'fell'} every year from {y.first} to {y.last}" if len(set(steps)) == 1 and len(held) == len(vals) else \
            y.words(F.ran(f"{F.whose(name)} {what}", vals[0], vals[-1], x.c(short, "then"), x.c(short), f", {y.first} to {y.last}"))
    return {"kind": "chart", "form": "bar", "unit": "inr_cr", "title": title, "x": [x.q["periods"][i] for i in range(a, b + 1)],
            "series": [{"name": "Sales" if key == "revenue" else "Net profit", "values": vals, "loss": key == "net_profit"}], "source": doc.source(y.own.sources[0]["name"], link=y.own.sources[0]["link"]),
            **({"note": "A business was sold or separated in these years, so the bars are not like for like."} if y.split else
                {"note": f"{JOINED[y.who['symbol']][1]}, so the bars after it hold its business too."} if y.who.get("symbol") in JOINED and str(x.q["ends"][a])[:4] < JOINED[y.who["symbol"]][0] else {})}


def _quarters(b: "_Base") -> Optional[Dict[str, Any]]:
    """The last quarters' picture, where the years held together are too few for one."""
    got = F._chart(b.s.x) if b.s.q is not None else None
    src = next((s for s in b.s.own.sources if got and s["id"] == got["source"]), None)
    return {**got, "title": b.s.words(got["title"]), "source": b.doc.source(src["name"], date=str(src.get("date") or ""), link=src["link"])} if got and src else None


def _owner(who: Dict[str, Any], doc: F._Doc) -> Optional[Dict[str, Any]]:
    """Who holds most of it, and the holder whose share moved most in a year."""
    own = who.get("ownership") if isinstance(who.get("ownership"), dict) else {}
    held = [r for r in own.get("latest") or [] if isinstance(r, dict) and r.get("key") in OWNERS and isinstance(r.get("value"), (int, float)) and r["value"] > 0]
    if len(held) < 2 or not own.get("asOf"):
        return None
    src = doc.source(f"FinLit company report, shareholding, {who['name']}", link=f"/stocks/{who['symbol']}#ownership")
    top = max(held, key=lambda r: r["value"])
    doc.put(f"own.{top['key']}", D.cell(round(float(top["value"]), 1), "pct", str(own["asOf"]), src))
    claim = f"{OWNERS[top['key']]} hold the largest part of the company, {{own.{top['key']}}}."
    moved = [r for r in held if isinstance(r.get("change1yPts"), (int, float)) and abs(r["change1yPts"]) >= 1]
    if not moved or not own.get("comparedWith"):
        return {"claim": claim, "about": "owners"}
    r = max(moved, key=lambda r: abs(r["change1yPts"]))
    doc.put(f"own.{r['key']}.by", D.cell(round(abs(float(r["change1yPts"])), 1), "pp", f"{own['asOf']} against {own['comparedWith']}", src))
    return {"claim": claim, "meaning": f"{OWNERS[r['key']]} hold {{own.{r['key']}.by}} {'more' if r['change1yPts'] > 0 else 'less'} than in {own['comparedWith']}.", "about": "owners"}


class _Base:
    """What the three kinds share: the years, the quarter and its findings, and the plain words for both."""

    def __init__(self, who: Dict[str, Any], whole: bool = False) -> None:
        self.who, self.doc, self.name, self.short = who, F._Doc(who["symbol"]), who["name"], who.get("short") or who["name"]
        self.y = _Years(who, whole)
        self.s = C._Side(self.doc, "q", who, None)
        self.words = who.get("words") or {}
        self.does = self._does()
        self.behind = W.behind(self.words, self.s.q["ends"][self.s.q["i"]], ("profit",), 1) if self.s.q is not None else []
        self.found: List[F.Finding] = []
        if self.s.q is not None:
            self.s.open()
            if self.s.x.main:
                self.found = F.findings(self.s.x, self.s.x.main) + F._both_counts(self.s.x)
                self.found.sort(key=lambda f: (not f.first, f.late, -f.effect))

    def _does(self) -> str:
        """What the company does: FinLit's own report's line, else its description's first sentence."""
        held = self.words.get("does") or self.words.get("makes")
        if not held:
            return what_it_does(self.who.get("stock"), self.name)
        self.does_src = W.sourced(self.doc, held)
        return self.name + held["text"][len(held["name"]):] if held["text"].startswith(held["name"]) else held["text"]

    def most(self) -> str:
        """The largest part of the quarter's change in profit before tax, in rupees: arithmetic, when it went the way the profit did."""
        x = self.s.x
        got = F.bridge(x) if self.s.q is not None and x.main else None
        now, was = (x.v("np"), x.v("np", x.main)) if got else (None, None)
        if got is None or now is None or was is None or (x.d.cells[got[0]["total"]["cell"]]["value"] > 0) != (now > was):
            return ""
        return self.s.words(got[1].split(", but ")[0]) + "."            # the part that went the profit's way; the rest stands on its side below

    def quarter(self) -> str:
        """"In the Sep 2026 quarter its net profit rose 5.6% on a year earlier"."""
        x = self.s.x
        if self.s.q is None or x.v("np") is None:
            return ""
        when = f"In the {x.period('now')} quarter "
        vs = "on a year earlier" if x.main == "then" else "on the quarter before"
        if (x.v("np") or 0) < 0:
            return when + f"it made a net loss of {self.s.words(x.size('np'))}"
        p = x.pct("np") if x.main else None
        if p is not None:
            return when + f"its net profit {F._moved(p)} {self.s.words(x.by('np'))} {vs}"
        return when + f"it made a net profit of {self.s.ref('np')}"

    def one_off(self) -> str:
        """"or 54% without a one-time gain": said in the same sentence wherever a quarter's move is told; '' when none is held."""
        s = self.s
        return W.apart(self.doc, self.words, s.q["ends"][s.q["i"]], F.went(s.x)) if s.q is not None and s.x.main == "then" and s.x.pct("np") is not None else ""

    def cause(self) -> str:
        """", after a smaller fair-value gain than a year earlier": what a report says this quarter's result came after, or ''."""
        s = self.s
        if s.q is None or s.x.v("np") is None or s.x.main != "then":
            return ""
        turn = F.turned(s.x)
        if turn:                                           # leaving the one-offs out turns the story: never the result alone
            return f", but {s.words(turn)}"
        told = self.one_off() or W.cause(self.doc, self.words, s.q["ends"][s.q["i"]], F.went(s.x)) or W.apart(self.doc, self.words, s.q["ends"][s.q["i"]], F.went(s.x)) or F.lies(self.doc, self.words, s.q["ends"][s.q["i"]], s.x, s.words)[0]
        return f", {told}" if told else ""

    def watch(self, next_results: Optional[str]) -> Optional[Dict[str, Any]]:
        bad, good = [f for f in self.found if f.watch and not f.good], [f for f in self.found if f.watch and f.good]
        items = list(dict.fromkeys(f.watch for f in bad + good))[:3]
        why = {f.watch: f.why for f in self.found if f.why}
        when = {"date": next_results} if D.day(next_results) else {}
        return {"kind": "watch", "title": "What to watch next", "items": [{"measure": self.s.words(w), **({"why": self.s.words(why[w])} if why.get(w) else {}), **when} for w in items]} if items else None

    def sides(self, titles: Tuple[str, str], quarter: bool) -> Optional[Dict[str, Any]]:
        """The years' points on their sides, then the quarter's strongest one on each."""
        out: Dict[str, Any] = {"kind": "twosides"}
        trend = sorted(_trend(self.y, quarter), key=lambda t: -t[1])
        said = [t for n, w in enumerate(W.risks(self.words)) if (t := W.carried(self.doc, w, f"r{n}."))] if quarter else []
        for side, good, title in (("left", True, titles[0]), ("right", False, titles[1])):
            pts = [self.y.words(t) for g, _, t in trend if g is good][:3]
            if quarter and self.found:
                if not good:
                    pts = [*pts[:2], *said]
                # less or more from other income is a reason for the quarter's profit, told above, and no strength or risk
                f = next((f for f in self.found if f.good is good and not f.late and "other income" not in f.text.split(". ")[0]), None)
                if f:
                    said_why = f.text.replace("; " + F.UNKNOWN, "")            # what is not known stands on neither side
                    pts.append(f"In the {self.s.x.period('now')} quarter: {self.s.words(C._low(said_why))}")
            out[side] = {"title": title, "points": pts[:4], **({} if pts else {"emptyWhy": NOTHING if good or not _slipped(self.y) else "No large fall. The table shows the lines that were lower."})}
        return out if out["left"]["points"] or out["right"]["points"] else None

    def finish(self, kind: str, verdict: str, scope: str, blocks: Dict[str, Any], follow: Sequence[str]) -> Dict[str, Any]:
        if self.s.q is not None:
            self.s.close()
        self.y.close(self.doc)
        used = _named(verdict, scope, blocks)
        for cid in list(used):                              # what a figure is worked out from stays with it
            todo = [cid]
            while todo:
                c = self.doc.cells.get(todo.pop()) or {}
                new = [i for i in (c.get("derived") or {}).get("inputs", []) if i not in used]
                used.update(new)
                todo += new
        cells = {k: v for k, v in self.doc.cells.items() if k in used}
        told = ({self.y.joined_src} if self.y.joined_src and (NOT_ALIKE.sub("", self.y.joined) or self.y.since) in str([verdict, blocks]) else set()) | ({self.does_src} if self.does and (self.words.get("does") or self.words.get("makes")) else set()) | {c["source"] for c in cells.values()} | {b.get("source") for b in blocks.values() if b} | {i.get("source") for b in blocks.values() if b for i in b.get("items") or [] if isinstance(i, dict)}
        if ((self.y.x and self.y.x.wide) or self.s.x.wide) and D.words_in(f"{scope} {F.SHARES}.", {}) <= F.VERDICT_WORDS:
            scope += f" {F.SHARES}."
        body = [blocks[k] for k in BLOCKS[kind] if blocks.get(k)]
        D.short_claims(body, cells)
        return {"v": D.VERSION, "type": kind, "subject": {"kind": "company", "id": self.who["symbol"], "name": self.name}, "private": False, "cells": cells,
                "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *body, *([blocks["nothold"]] if blocks.get("nothold") else []),
                           {"kind": "sources", "items": [s for s in self.doc.sources if s["id"] in told]}, {"kind": "followups", "items": [{"text": t} for t in follow[:3]]}]}


def _named(verdict: str, scope: str, blocks: Dict[str, Any]) -> set:
    out = set(D.refs(verdict)) | set(D.refs(scope))
    for b in blocks.values():
        out |= set(D._cell_ids(b)) if b else set()
    return out


NOT_ALIKE = re.compile(r", so (the years before and after \S+ are not like for like) and not all of the rise is growth\.$")


def _story(b: _Base) -> str:
    """Sales, profit and margin over the years, in one or two sentences."""
    y, x = b.y, b.y.x
    top, word = ("rev", "sales") if x.kind == "company" else ("nii", "net interest income" if x.kind == "bank" else "income after interest")
    if y.short:
        return f"{b.name} had {word} of {x.c(top)} in {y.last} and made {y.profit()}. {y.first}, the only other year held, is not like for like with it."
    if y.split:
        return f"A business was sold or separated after {y.first}, so the years are not like for like. In {y.last} {b.short} had {word} of {x.c(top)} and {y.profit()}."
    p = x.pct(top)
    t = y.times(top)
    if y.joined:                        # a rise with a merger in it is never called growth
        if (x.v("np") or 0) > 0 and (x.v("np", "then") or 0) > 0 and not y.bent and NOT_ALIKE.search(y.joined):          # both amounts in line one; the years that differ go to the scope
            tn = y.times("np")
            tail = NOT_ALIKE.sub(", so not all of the rise is growth.", y.joined)
            if t and tn:                    # how many times as much, both lines: the growth asked for, with the merger beside it; the first year's amounts stand in the table
                short = f"{F.whose(b.name)} {word} in {y.last} was {t} the {y.first} figure, at {x.c(top)}, and its net profit {tn}, at {x.c('np')}. {tail}"
                if D.words_in(short, y.own.cells) <= F.VERDICT_WORDS:
                    return short
            return f"{F.whose(b.name)} {word} went from {x.c(top, 'then')} in {y.first} to {x.c(top)} in {y.last}, and its net profit from {x.c('np', 'then')} to {x.c('np')}. {tail}"
        return f"{F.whose(b.name)} {word} {'were' if word == 'sales' else 'was'} {x.c(top)} in {y.last} and {x.c(top, 'then')} in {y.first}. {y.joined}"
    lead = f"{F.whose(b.name)} {word} in {y.last} were {t} the {y.first} figure" if t and word == "sales" else f"{F.whose(b.name)} {word} in {y.last} was {t} the {y.first} figure" if t else \
        (f"{F.whose(b.name)} {word} {y.moved(top, True)}" if p >= 100 * (MANY - 1) else f"{F.whose(b.name)} {word} {F._moved(p)} {x.by(top)} from {y.first} to {y.last}") if p is not None else f"{b.name} had {word} of {x.c(top)} in {y.last}"
    now, was = x.v("np") or 0, x.v("np", "then") or 0
    if y.bent:
        lead += f"; it made {y.profit()}" if abs(x.v("exc") or 0) >= F.MATERIAL * abs(x.v("pbt") or 1) else f"; it made {y.profit()}, but {y.first} held a large one-off item"
    elif now < 0 or was < 0:
        lead += f"; it {'lost' if now < 0 else 'made'} {x.size('np')} in {y.last}, after {'a loss' if was < 0 else 'a profit'} of {x.size('np', 'then')} in {y.first}"
    elif x.pct("np") is not None:
        tn = y.times("np")
        lead += f", and its net profit {'was ' + tn if tn else y.moved('np')}"
    m, w = x.v("opm"), x.v("opm", "then")
    if x.kind != "company" or m is None or w is None:
        return lead + "."
    if x.taxed("then"):                                    # what its sales count changed in between: no word on which way the margin went
        return lead + f". Its sales count a duty from {x.taxed('then')}, so its margins are not like for like."
    if not _kept(x):
        return lead + f". Its operating margin is about the same as in {y.first}: {x.c('opm')}."
    return lead + f". Its operating margin {'rose' if m > w else 'fell'} to {x.c('opm')}, from {x.c('opm', 'then')}."


def change(who: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """How the company changed over the years held; None without two years at least two apart."""
    b = _Base(who)
    y, x = b.y, b.y.x
    if x is None:
        return None
    verdict, does = y.words(_story(b)), b.does
    points: List[Dict[str, Any]] = []
    debt, owed = x.v("debt"), x.v("debt", "then")
    heavy = x.kind == "company" and not unsure_debt(who) and debt is not None and owed is not None and debt >= MANY * max(owed, 1) and debt >= (x.v("op") or 0)
    if does and D.words_in(f"{does} {verdict}", {}) <= F.VERDICT_WORDS - 2:
        verdict = f"{does} Its{verdict[len(F.whose(b.name)):]}" if verdict.startswith(F.whose(b.name) + " ") else f"{does} {verdict}"
    elif does:
        points.append({**D.claimed(does, {}, f"What {b.short} does"), "about": "business"})
    if heavy:
        more = y.words(f" Its borrowings went from {x.c('debt', 'then')} to {x.c('debt')}.")
        if D.words_in(verdict + more, {}) <= F.VERDICT_WORDS - 2:
            verdict += more
    if y.joined and NOT_ALIKE.sub("", y.joined) not in verdict:
        points.append({"claim": y.joined, "about": "joined"})
    low = "" if y.joined or y.split else y.low()
    if low:
        head, _, rest = low.partition(": ")
        points.append({"claim": head + ".", "meaning": y.words(rest[0].upper() + rest[1:]), "about": "base"})
    a, n = x.q["j"], x.q["i"]
    key, word = ("revenue", "Sales") if x.kind == "company" else ("net_profit", "Net profit")
    vals = [(i, F._at(x.q["rows"], key, i - 1), F._at(x.q["rows"], key, i)) for i in range(a + 1, n + 1)]
    steps = [(v / u - 1, i, u, v) for i, u, v in vals if u and v and u > 0 and v > 0]
    if len(steps) >= 3 and len(steps) == len(vals) and not y.split and not y.joined:
        def step(name: str, s: Tuple[float, int, float, float]) -> str:
            g, i, u, v = s
            y.own.put(f"{name}.then", D.cell(u, "inr_cr", x.q["periods"][i - 1], x.src, x.basis))
            y.own.put(f"{name}.now", D.cell(v, "inr_cr", x.q["periods"][i], x.src, x.basis))
            y.own.put(f"{name}.chg", D.derive("growth", "the change in percent", [f"{name}.now", f"{name}.then"], y.own.cells, "pct", f"{x.q['periods'][i]} against {x.q['periods'][i - 1]}", signed=True))
            y.own.put(f"{name}.by", D.derive("size", "the size of the change", [f"{name}.chg"], y.own.cells, "pct", x.q["periods"][i]))
            return f"{{y.{name}.by}}"
        best, worst = max(steps), min(steps)
        fell = [s for s in steps if s[0] < 0]
        points.append({"claim": f"{word} grew fastest in {x.q['periods'][best[1]]}, by {step('best', best)}." if best[0] > 0 else f"{word} fell in every year.",
                       "meaning": f"The weakest year was {x.q['periods'][worst[1]]}, when {'they' if word == 'Sales' else 'it'} {'fell' if worst[0] < 0 else 'grew'} {step('worst', worst)}." if best[0] > 0 else f"The largest fall was {step('worst', worst)}.", "about": "pace"})
        if not fell:
            points[-1]["claim"] = f"{word} grew every year, fastest in {x.q['periods'][best[1]]}: {step('best', best)}."
    now = b.quarter()
    if now:
        turn, once = F.turned(b.s.x) if b.s.x.main == "then" else "", b.one_off()
        said = f"The change is {once.removeprefix('or ')}." if once else (lambda t: f"{t[0].upper()}{t[1:]}.")(b.s.words(turn)) if turn else ""          # never the move alone where a one-off is in it
        more = " ".join(t for t in (said, b.most()) if t)
        points.append({"claim": now + ".", **({"meaning": more} if more else {}), "about": "quarter"})
    own = _owner(who, b.doc)
    if own and own.get("meaning"):
        points.append(own)
    blocks = {"table": _every(y) or _table(y), "chart": _picture(y, b.name, b.doc), "points": {"kind": "points", "title": "What to know about those years", "items": points[:5]} if len(points) >= 2 else None,
              "twosides": b.sides(("What got stronger", "What got weaker"), False)}
    less = "" if y.count == YEARS else f" FinLit's figures start in {y.first}." if x.q["j"] == 0 else ""
    follow = [f"What went well and what did not in {F.whose(b.name)} latest results?", f"How is {b.name} valued against its own history?", f"What are {F.whose(b.name)} strengths and risks?"]
    unlike = NOT_ALIKE.search(y.joined)
    alike = f" {unlike[1][0].upper()}{unlike[1][1:]}." if unlike and "like for like" not in verdict and D.words_in(f"{less} {unlike[1]}", {}) <= 30 else ""
    return b.finish("change", verdict, f"{b.name}, {y.last} against {y.first}; {x.q['basis']}.{less}{alike}", blocks, follow)


_COMES_FROM = re.compile(r"\bwhere\b.{0,50}\b(?:revenue|sales|money|income)\b.{0,20}\b(?:comes? from|made|earned)\b|\b(?:most|bulk|largest (?:part|share)) of (?:its|their|the company's) (?:revenue|sales|income)\b", re.I)


_OTHER_SPLIT = re.compile(r"\b(?:abroad|overseas|exports?|countr(?:y|ies)|regions?|customers?|clients?)\b", re.I)          # a split a segment table doesn't answer


def asks_source(question: str) -> bool:
    """Whether a question about what a company does also asks where its revenue comes from (COM-01)."""
    return bool(_COMES_FROM.search(question or "")) and not _OTHER_SPLIT.search(question or "")


def _comes_from(b: "_Base", main: Dict[str, Any]) -> str:
    """The largest segment and its part of the segments' revenue, from the company's own table; else that it isn't read. `main`:
    answerfacts.main_part, with "broke" when the read failed."""
    if main.get("broke"):
        return "FinLit couldn't read how its revenue splits by business just now."
    if not main.get("held") or not main.get("share") or not main.get("segment"):
        return "FinLit hasn't read how its revenue splits by business."
    src = b.doc.source(f"{b.name}, revenue by segment, from its own filing", link=f"/stocks/{b.who['symbol']}")
    b.doc.put("main", D.cell(float(main["share"]), "pct", str(main.get("label") or ""), src))
    return f"Its largest segment is {main['segment']}, with {{main}} of its segments' revenue in {main.get('label')}."


def overview(who: Dict[str, Any], sides: Tuple[str, str] = ("Strengths", "Risks")) -> Optional[Dict[str, Any]]:
    """The company on one page: what it does, its size, how it has grown, its latest quarter, its two sides. None without its years."""
    b = _Base(who, whole=True)
    y, x = b.y, b.y.x
    if x is None:
        return None
    does, now = b.does, b.quarter()
    top, word = ("rev", "sales") if x.kind == "company" else ("nii", "net interest income" if x.kind == "bank" else "income after interest")
    size = y.words(f"had {word} of {x.c(top)} in {y.last}, and {y.profit()}")
    less = y.words(f"had {word} of {x.c(top)} in {y.last}")
    most = b.most()
    cause = b.cause() if now else ""
    room = {**b.doc.cells, **{f"y.{k}": c for k, c in y.own.cells.items()}, **{f"q.{k}": c for k, c in b.s.own.cells.items()}}
    if does and cause and D.words_in(f"{does} {now}{cause}.", room) > F.VERDICT_WORDS:
        cause = ""                                         # what the company does is never dropped for it: the reason stands in the points
    if cause.startswith(", but without one-off") and D.words_in(f"{b.name} {size}. {now}{cause}.", room) > F.VERDICT_WORDS:
        cause = most = ""                                  # the year's own one-off comes first; the loss alone then stands with no word on which way it went
    tail = f". {now}" + (cause or (f": {_low(most, b.name).rstrip('.')}" if most and now else ""))
    lead = f"{b.name}" + (f", listed under {who['industry']}," if who.get("industry") else "")
    cut = re.match(r"(.+?) (?:the most: )?(\{q\.\w+\.effby\})", most)            # "lower other income took away ₹427 crore", without what it is a part of
    short = f". {now}: {_low(cut[1], b.name)} {cut[2]}" if cut and now and not cause else tail
    tries = ([f"{does} It {size}{tail}.", f"{does} It {less}{tail}.", f"{does} It {size}{short}.", f"{does} It {less}{short}.", f"{does} It {size}. {now}.", f"{does} It {less}. {now}.", f"{does} It {less}."] if does and now else [f"{does} It {size}."] if does else []) + \
        ([f"{lead} {size}{tail}.", *([f"{b.name} {size}{short}.", f"{b.name} {less}{short}."] if short != tail and lead == b.name else []), f"{lead} {size}. {now}.", f"{b.name} {size}. {now}.", f"{b.short} {size}. {now}."] if now else []) + [f"{b.name} {size}.", f"{b.name} {less}."]
    if cause:                                              # the reason is worth more than the year's size
        tries = [t for t in tries if cause in t and does in t] + ([f"{does} {now}{cause}."] if does else [t for t in tries if cause in t]) + [f"{b.name} {less}. {now}{cause}.", f"{b.name}: {now[0].lower()}{now[1:]}{cause}."] + tries
    if isinstance(who.get("main"), dict):                  # where its revenue comes from was asked too: that part stands in line one, the quarter below
        part = _comes_from(b, who["main"])
        room = {**room, **b.doc.cells}
        tries = ([f"{does} {part} It {size}.", f"{does} {part} It {less}.", f"{does} {part}"] if does else []) + [f"{lead} {size}. {part}", f"{b.name} {less}. {part}", f"{b.short} {less}. {part}"]
    verdict = next((t for t in tries if D.words_in(t, room) <= F.VERDICT_WORDS), f"{b.name} {less}.")
    points: List[Dict[str, Any]] = []
    if does and does not in verdict:
        points.append({**D.claimed(does, {}, f"What {b.short} does"), "about": "business"})
    story = _story(b).split(". ", 1)
    points.append({"claim": y.words(story[0].rstrip(".") + "."), **({"meaning": y.words(story[1])} if len(story) > 1 else {}), "about": "years"})
    if y.since:
        points[-1]["meaning"] = " ".join(t for t in (points[-1].get("meaning"), y.since) if t)
    behind = W.carried(b.doc, b.behind[0], "b.") if b.behind and not (cause and cause in verdict) else ""
    if now and not (cause and cause in verdict) and (now not in verdict or behind or (most and short not in verdict and tail not in verdict)):
        told = now in verdict and behind                      # the opening line has the figure: here only what lies behind it
        points.append({**D.claimed(behind, b.doc.cells), "about": "quarter"} if told else {"claim": now + ".", **({"meaning": behind or most} if behind or most else {}), "about": "quarter"})
        if behind and re.search(r"\bexcluding\b|\bone-off\b|\bone-time\b", behind) and (b.s.x.v("ois") or 0) >= 20 and "meaning" not in points[-1] and b.s.x.pct("np") is not None:
            points[-1]["meaning"] = b.s.words(f"The reported change was {x_by(b.s.x)}; other income was {b.s.x.c('ois')} of the quarter's profit before tax.")
    best = next((f for f in b.found if not f.late), None)
    if best and len(points) < 2:              # else it stands on its side below, and is not told twice
        head, _, body = best.text.partition(". ")
        points.append({"claim": f"In the latest quarter, {b.s.words(C._low(head))}.", "meaning": b.s.words(body), "about": "finding"})
    tiles = []
    if b.s.q is not None:
        for key, name in (("roce", "Return on capital (ROCE)") if x.kind == "company" else ("roe", "Return on equity (ROE)"), ("pe", "P/E"), ("debt_to_equity", "Debt against equity") if x.kind == "company" else ("pb", "P/B")):
            c = b.s.ratio(key)
            if "cell" in c:
                level = b.s.own.cells[c["cell"][2:]]["value"]
                in_words(b, c["cell"])
                span = b.s.own.cells[c["cell"][2:]]["period"]
                tiles.append({"name": f"{name}, {span[0].lower() + span[1:] if span.startswith('As of') else span}", "cell": c["cell"], "good": "none", **_said(key, level)})
    blocks = {"points": {"kind": "points", "title": "What to know first", "items": points[:5]} if len(points) >= 2 else None, "keyfigures": {"kind": "keyfigures", "items": tiles} if len(tiles) >= 2 else None,
              "table": _table(y), "chart": _picture(y, b.name, b.doc) or _quarters(b), "twosides": b.sides(sides, True), "watch": b.watch(who.get("next"))}
    ended = f"; latest quarter ended {D.day(b.s.q['ends'][b.s.q['i']])}" if b.s.q else ""
    follow = [f"What went well and what did not in {F.whose(b.name)} latest results?", f"How has {b.name} changed over the last five years?", f"How is {b.name} valued against its own history?"]
    return b.finish("overview", verdict, f"{b.name}: years {y.first} to {y.last}{ended}; {x.q['basis']}.", blocks, follow)


def _said(key: str, v: float) -> Dict[str, str]:
    """A ratio at either end of its range, in words beside its figure."""
    if key == "pe" and v > 100:
        return {"says": "profit is small beside the price"}
    return {}


def in_words(b: "_Base", ref: str) -> None:
    """Debt that rounds to zero beside the owners' money is told as "no debt" (none on its balance sheet) or "almost no debt", never as "0.0 times"."""
    c = b.s.own.cells.get(ref.partition(".")[2])
    if ref.endswith("debt_to_equity.now") and c and isinstance(c["value"], (int, float)) and abs(c["value"]) < 0.05:
        owes = b.y.x.v("debt") if b.y.x is not None else None
        b.s.own.cells[ref.partition(".")[2]] = D.cell("no debt" if owes == 0 else "almost no debt", "text", c["period"], c["source"])


_ROUTINE = re.compile(r"\b(?:investor (?:meet|conference)|analysts?|con\.? ?call|transcript|audio recording|registrar|newspaper|trading window|esop|esos|stock options?|loss of share|duplicate|"
                      r"record of|book closure|corporate office|institutional investors?|investor presentation|stock units?)\b", re.I)
_LEADS = re.compile(r"\b(?:acqui\w+|subsidiary|merger|amalgamation|demerger|scheme|settlement|agreement|partnership|orders? (?:worth|won)|contracts?|dividend|buy ?back|bonus|split|results|"
                    r"fund rais\w+|penalty|default|resign\w*|appoint\w*|approv\w+|public offer|stake|plant|capacity)\b", re.I)
_OPENS = re.compile(r"^(?:(?:this is to inform|we wish to inform|we (?:hereby )?inform|please note|kindly note)(?: you)? that\s*[,:]?\s*|please find (?:attached|enclosed) .{0,60}?\btitled\s+|(?:a )?(?:press|media) release (?:dated .{6,20}?, )?titled\s+|pursuant to .{5,120}?, (?=[A-Z][a-z]))", re.I)


def filing(f: Dict[str, Any]) -> Tuple[str, str, bool]:
    """(what the filing says in its own words or '', its category, whether the words are the filing's text and not its title). The text the filing
    gives (`text`, with `words` naming where it was read) comes before its title; a title that only repeats its category says nothing."""
    cat = " ".join(str(f.get("category") or "").split())
    own = " ".join(str(f.get("text") or "").split()) if f.get("words") in ("exchange", "pdf") else ""
    if own and own.endswith((".", "!")) and len(own.split()) <= 45:
        return own, cat, True
    text = " ".join(str(f.get("description") or "").split())
    if not text or "\u2026" in text or "..." in text or "{" in text:
        return "", cat, False
    said = _OPENS.sub("", _TOLD.sub("", text, count=1)).strip(" '\"")
    said = _OPENS.sub("", said)
    first = re.split(r"(?<=[a-z)])\. (?=[A-Z])", said)[0].strip(" .")
    bare = re.sub(r"\W+", " ", first).lower().replace(" of the company", "").strip()
    whole = first != text or text.endswith(".") or len(text.split()) <= 25                    # a long title with no end was cut by the exchange
    if len(first.split()) < 4 or len(first.split()) > 36 or not whole or bare in re.sub(r"\W+", " ", cat).lower() or re.match(r"(?:general )?updates?\b|disclosure under|this is further|in continuation|update to disclosure", bare) or \
            re.search(r"please find|attached|enclosed|\bregulation \d", first, re.I):
        return "", cat, False
    return first[0].upper() + first[1:], cat, False


def _head(cat: str) -> str:
    """A category inside a sentence: "Credit Rating" is a credit rating, "ESG" stays."""
    return " ".join(w if w.isupper() and len(w) > 1 else w.lower() for w in cat.split())


# an exchange's category as a person would say it
_HEADS = (("change in director", "a change of director"), ("change in management", "a change in senior management"), ("change in auditor", "a change of auditor"), ("credit rating", "a credit rating"),
          ("allotment of securities", "an allotment of securities"), ("amalgamation", "a merger"), ("acquisition", "an acquisition"), ("outcome of board meeting", "the outcome of a board meeting"),
          ("appointment", "an appointment"), ("resignation", "a resignation"), ("retirement", "a retirement"), ("record date", "a record date"), ("sale or disposal", "a sale or disposal"), ("agreements", "an agreement"),
          ("press release", "a press release"), ("dividend", "a dividend"))


def _heading(cat: str, day: str) -> str:
    said = next((w for k, w in _HEADS if _head(cat).startswith(k)), f"a notice headed \u201c{cat}\u201d")
    return f"{said} ({D.day(day)})"


def _listed(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else f"{', '.join(items[:-1])} and {items[-1]}"


def filed_words(f: Dict[str, Any]) -> str:
    """What a filing says in one line: its own words when they are plain and hold no figure, else its category."""
    cat, text = " ".join(str(f.get("category") or "").split()), " ".join(str(f.get("description") or "").split())
    said = _TOLD.sub("", text, count=1).strip(" .'\"")
    if said and said != text and 3 <= len(said.split()) <= 20 and not _EMPTY.search(said) and not D.typed_figure(said) and "\u2026" not in said and "..." not in said and "{" not in said:
        return said[0].upper() + said[1:]
    return "" if re.fullmatch(r"(?:general )?updates?|others?", cat, re.I) else cat


def lately(who: Dict[str, Any], today: str, question: str = "", prices: Any = None) -> Optional[Dict[str, Any]]:
    """What the company filed in the time asked (a month when none is named), its latest results and its share price over that time."""
    b = _Base(who)
    x = b.s.x
    kind, n = M.asked_span(question)
    days = {"sessions": 1 if n == 1 else 7, "months": 0}[kind] or round(n * 30.5)
    since = (date.fromisoformat(today) - timedelta(days=days)).isoformat()
    events = who.get("events") if isinstance(who.get("events"), dict) else {}
    items: List[Dict[str, Any]] = []
    seen, titles = set(), []
    for f in sorted((f for f in events.get("announcements") or [] if isinstance(f, dict)), key=lambda f: str(f.get("date")), reverse=True):
        day, (what, cat, says) = str(f.get("date") or "")[:10], filing(f)
        if not (since <= day <= today) or not str(f.get("link") or "").startswith("https://") or _ROUTINE.search(f"{cat} {what or f.get('description') or ''}"):
            continue
        if not what:                                          # only its category is known: told in one closing line
            if M._MATTERS.search(cat) and cat.lower() not in [c.lower() for c, *_ in titles]:
                titles.append((cat, day, f["link"]))
            continue
        if what.lower() in seen or not (says or _LEADS.search(what) or M._MATTERS.search(f"{cat} {what}")):
            continue
        seen.add(what.lower())
        src = b.doc.source(f"{cat or 'Filing'}, filed with the exchange", date=day, link=f["link"])
        told = W.as_cells(b.doc, what, D.day(day), src, f"f{len(items)}.")
        if told:
            items.append({"date": day, "what": f"The filing says: {told}" if says else f"\u201c{told.rstrip('.')}\u201d", "source": src, "lead": bool(_LEADS.search(what))})
    if b.s.q is None or x.v("np") is None:
        return None
    headed = ""
    parts = [b.quarter()]
    rows = M._closes(prices)
    if isinstance(prices, dict) and prices.get("provisionalLastBar"):
        rows = rows[:-1]
    at = M._start(rows, kind, n) if len(rows) > 2 else None
    acts = events.get("actions") or []
    cut = at is not None and any(M._REWRITES.search(str(a.get("type") or "")) and rows[at][0] <= str(a.get("date") or "")[:10] <= rows[-1][0] for a in acts if isinstance(a, dict))
    if at is not None and not cut and date.fromisoformat(today) - date.fromisoformat(rows[-1][0]) <= timedelta(days=7):
        src = b.doc.source(f"FinLit daily closing prices, {b.name}", link=f"/stocks/{who['symbol']}")
        b.doc.put("px.then", D.cell(rows[at][1], "inr", D.day(rows[at][0]), src))
        b.doc.put("px.now", D.cell(rows[-1][1], "inr", D.day(rows[-1][0]), src))
        chg = D.derive("growth", "the change in percent", ["px.now", "px.then"], b.doc.cells, "pct", f"{D.day(rows[at][0])} to {D.day(rows[-1][0])}", signed=True)
        b.doc.put("px.chg", chg)
        b.doc.put("px.by", D.derive("size", "the size of the change", ["px.chg"], b.doc.cells, "pct", chg["period"]))
        parts.append(f"The share price {F._moved(chg['value'])} {{px.by}} between {D.day(rows[at][0])} and {D.day(rows[-1][0])}" if chg["value"] else f"The share price did not change between {D.day(rows[at][0])} and {D.day(rows[-1][0])}")
    ended = D.day(b.s.q["ends"][b.s.q["i"]])
    why = b.cause()                                        # a move is told with what lies behind it: the reason held, else the part that moved it most
    part = re.match(r"(.+?) (?:the most: )?(\{q\.\w+\.effby\})", b.most()) if not why and parts[0] else None
    moved = re.match(r"(.+?) (?:the most: )?(\{q\.\w+\.effby\})", b.most()) if parts[0] else None
    bare = f"{F.whose(b.name)} latest results are for the {x.period('now')} quarter: {parts[0].split(' quarter ', 1)[1]}"
    parts[0] = bare + (why or (f", and {_low(part[1], b.name)} {part[2]}" if part else ""))
    full = parts[0]
    lead_src = ""
    items = sorted(sorted(items, key=lambda i: not i["lead"])[:MOST_FILED], key=lambda i: i["date"], reverse=True)
    top = next((i for i in items if i.pop("lead")), items[0]) if items else None
    for i in items:
        i.pop("lead", None)
    if top:                                                    # what happened comes first: the filing that says most, then the quarter
        said = top["what"].removeprefix("The filing says: ").strip("\u201c\u201d").rstrip(".")
        said = f"\u201c{said}\u201d"                          # the filing's own words, marked as such
        lead_src = top["source"]
        parts.insert(0, f"{b.name} told the exchange on {D.day(top['date'])}: {said}")
    elif titles:
        headed = f"It also filed {_listed([_heading(c, d) for c, d, _ in titles[:2]])}; FinLit holds only {'their headings' if len(titles) > 1 else 'its heading'}"
        parts.append(headed)
    else:
        parts.append(f"No filing of note came in from {D.day(since)} to {D.day(today)}")
    blocks: Dict[str, Any] = {"watch": b.watch(who.get("next"))}
    room = {**b.doc.cells, **{f"q.{k}": c for k, c in b.s.own.cells.items()}}
    # every filing named has its line and its link here, those with only a heading too
    heads = [{"date": d, "what": (w := _heading(c, d).rpartition(" (")[0])[0].upper() + w[1:], "source": b.doc.source(f"{c}, filed with the exchange", date=d, link=link)} for c, d, link in titles[:MOST_FILED + 1 - len(items)]]
    if len(items) + len(heads) >= 2:
        blocks["timeline"] = {"kind": "timeline", "title": "What the company filed" + ("" if items and heads and heads[0]["date"] > items[-1]["date"] else ", newest first"), "items": items + heads}          # those with words first, then those with only a heading
    named = [h["source"] for h in heads]
    if x.main:
        got = [r for r in F._rows(x) if r["key"] in ("rev", "nii", "op", "pbt", "np")][:5]
        cols = (("name", "Measure", "text", 1, 0), ("now", x.period("now"), "number", 1, 1), ("then", x.period(x.main), "number", 4, 1), ("chg", "Change", "number", 2, 0), ("means", "What it means", "text", 3, 0))
        if len(got) >= 2:
            def own(v: Dict[str, Any]) -> Dict[str, Any]:
                return {"cell": f"q.{v['cell']}"} if "cell" in v else {k: b.s.words(t) for k, t in v.items()}
            blocks["table"] = {"kind": "table", "title": f"The {x.period('now')} quarter against {'a year earlier' if x.main == 'then' else 'the quarter before'}",
                               "columns": [{"key": k, "label": w, "type": t, "priority": p, **({"unit": "\u20b9 crore"} if u else {})} for k, w, t, p, u in cols],
                               "rows": [{"good": "down" if r["cells"]["name"].get("text") in F.LOSSES.values() else F._good(r["key"]), "cells": {k: own(r["cells"][k]) for k, *_ in cols}} for r in got]}
    if F.went(x) != "loss" and x.main == "then" and x.pct("np") is not None:
        apart = W.apart(b.doc, b.words, b.s.q["ends"][b.s.q["i"]], F.went(x))
        if apart:
            F.plain(blocks.get("table"), apart)
    good_bad = {g: [b.s.words(f.text.replace("; " + F.UNKNOWN, "")) for f in b.found if f.good is g and not f.late][:2] for g in (True, False)}          # the same two sides as the quarter's own answer
    if not good_bad[True] and x.main == "then" and min(x.pct("rev") or 0, x.pct("op") or 0) > 0:          # growth is never passed over, as in the quarter's own answer
        good_bad[True] = [b.s.words(f"Sales and operating profit both grew. Sales rose {x.by('rev')} and operating profit {x.by('op')} on a year earlier.")]
    if any(good_bad.values()):
        blocks["twosides"] = {"kind": "twosides", "title": f"The {x.period('now')} quarter", **{side: {"title": title, "points": good_bad[g], **({} if good_bad[g] else {"emptyWhy": NOTHING})}
                                                                                                    for side, g, title in (("left", True, "What went well"), ("right", False, "What did not"))}}
    blocks["nothold"] = {"kind": "nothold", "text": "This is from the company's own filings and FinLit's figures. Press reports are not read, and routine notices are left out."}
    room |= {f"q.{k}": c for k, c in b.s.own.cells.items()}
    tail = full.removeprefix(bare)
    for told in (f"{b.quarter()}{tail}", *([b.quarter() + tail.replace(", and the company said ", ", and it said "), b.quarter().replace(" on a year earlier", " on the year") + tail.replace(", and the company said ", "; it said ")]
                   if ", and the company said " in tail else []),
                 *([b.quarter() + f", and {_low(moved[1], b.name)} {moved[2]}"] if moved else []), bare):            # the shorter way to say it, and only then without what moved it
        if D.words_in(". ".join(p for p in parts if p), room) > F.VERDICT_WORDS:
            parts = [told if p == full else p for p in parts]
            full = told
    while D.words_in(". ".join(p for p in parts if p), room) > F.VERDICT_WORDS and len(parts) > 1:
        parts.pop()                                          # the results stand in the table right below
    if top and D.words_in(parts[0], room) > F.VERDICT_WORDS:
        parts[0] = f"{b.name} filed \u201c{top['what'].strip(chr(0x201c) + chr(0x201d)).split(',')[0]}\u201d"
    if heads:
        blocks["nothold"]["text"] = f"FinLit holds only the heading of {_listed([_heading(c, d) for c, d, _ in titles[:len(heads)]])}. " * (headed not in parts) + blocks["nothold"]["text"]
    if parts[0].startswith("In the ") and " quarter it" in parts[0]:          # line one names its company, whichever way it was shortened
        parts[0] = re.sub(r" quarter (its|it)\b", lambda m: f" quarter {F.whose(b.name) if m[1] == 'its' else b.name}", parts[0], count=1)
    follow = [f"What went well and what did not in {F.whose(b.name)} latest results?", f"Why did {b.name} move this month?", f"Tell me about {b.name}"]
    out = b.finish("lately", ". ".join(p for p in parts if p) + ".", f"{b.name}, filings from {D.day(since)} to {D.day(today)}; results for the quarter ended {ended}, {b.s.q['basis']}.", blocks, follow)
    if lead_src:                                           # the filing line one quotes is one of its sources
        out["blocks"][0]["sources"] = list(dict.fromkeys([lead_src, *(out["cells"][c]["source"] for c in D.refs(out["blocks"][0]["text"]))]))
    if headed and headed in parts:                         # line one names them, so it carries their links
        listed = next(bl for bl in out["blocks"] if bl["kind"] == "sources")["items"]
        out["blocks"][0]["sources"] = list(dict.fromkeys([*(out["cells"][c]["source"] for c in D.refs(out["blocks"][0]["text"])), *named[:2]]))
        listed += [s for s in b.doc.sources if s["id"] in named[:2] and s not in listed]
    return out
