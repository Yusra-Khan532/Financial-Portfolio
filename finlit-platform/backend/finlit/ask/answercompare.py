"""Fills the answer document for a comparison (ANSWER-PRESENTATION.md, section 4): two or three companies on the same quarter, one column each
and what each row means between them, from the same held figures and the same lines as a results answer (ask/answerfill.py).

Only like is set beside like: the same quarter for every company, one basis said in `scope`, a ratio only on the same basis; a loss is said as a
loss and never given a percent, a one-off is named and taken out before tax, and a company with a discontinued business says so. It says what
the figures show, never which company is better to own.

Pure: tested (tests/test_answer_compare.py)."""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answerfill as F
from . import companywords as W
from .answerplan import BLOCKS

MOST = 3                                       # a name, three companies and what it means: five columns, the most a table holds
LETTERS = "abc"
SPAN_WORDS = {"last 12 months": "12 months", "over 5 years": "5 years", "over 3 years": "3 years"}
LENT = "Lending income"                                  # after the interest paid on deposits and borrowings; the row says so
BUSINESS = "What each does"
GROUPS = ("Size and growth", "What it keeps", "Strength", "Price", "The latest quarter")
# a table has at most ten rows: the ones that give way first
GIVE_WAY = ("opm.then", "roa", "cover", "nii.chg", "nnpa", "casa", "pb", "np.chg")
SPAN = {"TTM": "last 12 months", "5Y": "over 5 years", "3Y": "over 3 years"}
NOT_LIKE = "not like for like"
NOT_RATED = "Not rated"          # a ratio whose profit one-off items bent: the reason stands in the last column
NO_DEBT = "almost none"                                 # what "0.0 times" says
METHOD = {
    "bank": ("How to compare two banks", "net-interest-income-and-nim", "Net interest income",
             "Size says little about strength. Compare how fast net interest income grows, then bad loans, and only then the profit: a bank can grow "
             "quickly by lending to weaker borrowers, and that shows later."),
    "nbfc": ("How to compare two lenders", "net-interest-income-and-nim", "Net interest income",
             "Compare what each keeps after paying interest, then bad loans, and only then the profit. Fast lending can look good for a year or two "
             "before bad loans show."),
    "company": ("How to compare two companies", "operating-profit", "Operating profit",
                "Sales show size, not strength. Compare the operating margin first, then check whether a one-off item has bent the profit, in either "
                "direction. Margins compare well only between businesses of the same kind."),
    "mixed": ("How to compare a lender with another company", "net-profit", "Net profit",
              "A lender's interest is its raw material, so its sales, margin and debt do not mean what they mean elsewhere. Only the profit, how it "
              "moved and what is paid for it can be set side by side."),
}


class _Side:
    """One company's lines, with its cells under its own letter in the shared document."""

    def __init__(self, doc: F._Doc, letter: str, who: Dict[str, Any], asked: Any) -> None:
        self.more, self.unread = bool(who.get("more")), bool(who.get("registry_broke"))
        self.sym, self.name, self.kind = who["symbol"], who["name"], who.get("lender") or "company"
        self.short = who.get("short") or self.name
        self.letter, self.doc, self.own = letter, doc, F._Doc(who["symbol"])
        self.ratios = ((who.get("ratios") or {}).get("latest") or {}) if isinstance(who.get("ratios"), dict) else {}
        notes = (who.get("ratios") or {}).get("notes") or [] if isinstance(who.get("ratios"), dict) else []
        self.once = ((who.get("ratios") or {}).get("oneOff") or {}) if isinstance(who.get("ratios"), dict) else {}          # {"pe" | "roce": what one-off items do to it}
        self.split = any("discontinued operations" in str(n) for n in notes)       # a business sold, closed or separated in the years behind the ratios
        bs = (((who.get("fin") or {}).get("yearly") or {}).get("bs") or {}).get("rows") or {} if isinstance(who.get("fin"), dict) else {}
        held = [v for v in bs.get("total_equity") or [] if isinstance(v, (int, float))]
        self.sunk = bool(held) and held[-1] < 0                                    # it owes more than it owns: no ratio to equity means anything
        self.registry, self.industry = who.get("registry"), who.get("industry")
        self.told = who.get("words") or {}
        self.does = self.told.get("does")                          # what it does, from FinLit's own report (companywords)
        self.q = F.quarter_of(who.get("fin"), asked, who["symbol"])
        self.why, self.why_src = "", ""                             # what a report says this quarter came after, and the report
        self.x: F._Lines = None                                                  # type: ignore[assignment]

    def open(self) -> None:
        q = self.q or {}
        src = self.own.source(f"{F.RESULTS_SRC}, {self.name}, quarter ended {D.day(q['ends'][q['i']])}", link=f"/stocks/{self.sym}#financials")
        self.x = F._Lines(self.own, q, self.kind, src)                                                               # type: ignore[arg-type]
        self.x.know(self.doc, self.told)
        self.x.share()
        if self.x.v("np") is None or self.x.main != "then":
            return
        end = q["ends"][q["i"]]
        self.why = W.cause(self.doc, self.told, end, F.went(self.x), f"{self.letter}why") or F.lies(self.doc, self.told, end, self.x, self.words, f"{self.letter}lies")[0]
        self.why_src = str(getattr(self.doc, "told", "")) if self.why else ""

    def because(self) -> Dict[str, Any]:
        """The same reason as a point of its own, for the list under the table."""
        way = F.went(self.x)
        said = f"{self.short} {self.why.removeprefix('and the company ')}." if self.why.startswith("and the company ") else \
            f"{self.short} made a net loss {self.why}." if way == "loss" else f"{F.whose(self.short)} net profit {'rose' if way == 'up' else 'fell'} {self.why}."
        return {**D.claimed(said, self.doc.cells, f"{self.short}, in FinLit's report"), "about": "report", "source": self.why_src}

    def words(self, text: str) -> str:
        return D.REF.sub(lambda m: "{" + f"{self.letter}.{m.group(1)}" + "}", text)

    def ref(self, key: str, when: str = "now") -> str:
        return self.words(self.x.c(key, when))

    def cell(self, key: str, when: str = "now", none: str = "not held") -> Dict[str, Any]:
        return {"cell": self.ref(key, when)[1:-1]} if self.x.v(key, when) is not None else {"blank": none}

    def chg(self, key: str) -> Dict[str, Any]:
        """The change on the year: a percent, or what happened in words where there is a loss."""
        cid = self.x.chg(key, "then") if self.x.at["then"] is not None else None
        return {"cell": f"{self.letter}.{cid}"} if cid else {"blank": "not held"}

    def by(self, key: str) -> str:
        return self.words(self.x.by(key, "then"))

    def pct(self, key: str) -> Optional[float]:
        return self.x.pct(key, "then") if self.x.at["then"] is not None else None

    def year(self, key: str) -> Optional[str]:
        """The cell id of a line over the last 12 months, the four quarters added up; None when one is not held, or when a one-off or a business
        sold or closed bends a profit."""
        cid = f"{key}.y"
        if f"{key}.y" in self.own.cells:
            return f"{self.letter}.{cid}"
        q = self.q or {}
        idx, back, _ = F._series(q, "net_profit")
        last = idx[-4:] if len(idx) >= 4 and back[-4:] == [9, 6, 3, 0] else []
        if len(last) < 4 or None in last or (key == "np" and self.bent()):
            return None
        span = f"{q['periods'][last[0]]} to {q['periods'][last[-1]]}"
        if key == "nii":
            if self.year("rev") is None or self.year("fin") is None:
                return None
            self.own.put(cid, D.derive("difference", "interest and other revenue less interest paid", ["rev.y", "fin.y"], self.own.cells, "inr_cr", span))
            return f"{self.letter}.{cid}"
        got = [F._at(q["rows"], dict(F.FIELDS)[key], k) for k in last]
        if any(v is None for v in got):
            return None
        for n, (k, v) in enumerate(zip(last, got)):
            self.own.put(f"{key}.y{n + 1}", D.cell(v, "inr_cr", q["periods"][k], self.x.src, self.x.basis, loss=key in F.PROFITS))      # type: ignore[index]
        self.own.put(cid, D.derive("sum", "the four quarters added up", [f"{key}.y{n}" for n in (1, 2, 3, 4)], self.own.cells, "inr_cr", span, loss=key in F.PROFITS))
        return f"{self.letter}.{cid}"

    def yv(self, key: str) -> Optional[float]:
        cid = self.year(key)
        return self.own.cells[cid[2:]]["value"] if cid else None

    def part(self, cid: str, op: str, formula: str, parts: Tuple[str, str], unit: str) -> Dict[str, Any]:
        """A 12-month share or multiple of two lines, both above zero."""
        a, b = (self.yv(p) for p in parts)
        if a is None or b is None or b <= 0:
            return {"blank": "not held"}
        if a <= 0:
            return {"blank": "none, a loss"}
        self.own.put(cid, D.derive(op, formula, [f"{p}.y" for p in parts], self.own.cells, unit, self.own.cells[f"{parts[0]}.y"]["period"]))
        return {"cell": f"{self.letter}.{cid}"}

    def _four(self, field: str) -> float:
        q = self.q or {}
        return sum(F._at(q["rows"], field, k) or 0 for k in F._series(q, "net_profit")[0][-4:] if k is not None)

    def bent(self) -> bool:
        """Whether one-off items, or a business sold or closed, are a large part of the last 12 months' result: then a ratio made from that
        profit (P/E, returns) says nothing about the business."""
        one = max(abs(self._four("exceptional_items")), abs(self._four("discontinued_profit")))
        return one >= F.MATERIAL * max(abs(self._four("profit_before_tax") - self._four("exceptional_items")), 1.0)

    def ratio(self, key: str) -> Dict[str, Any]:
        """One of the company report's own ratios with its period, or why it is not shown."""
        r = self.ratios.get(key)
        v = r.get("value") if isinstance(r, dict) else None
        if key == "pe" and (self._four("net_profit") < 0 or (isinstance(v, (int, float)) and v <= 0)):
            return {"blank": "none, a loss"}
        if key in ("pe", "roe", "roa", "roce") and self.kind == "company" and self.bent():
            return {"blank": NOT_RATED}
        level = (self.once.get(key) or {}).get("level") if isinstance(self.once, dict) else None
        if level in ("most", "unproven") and isinstance(v, (int, float)):          # half of the profit or more, or a share that can't be proved: never compared
            return {"blank": "mostly one-off items" if level == "most" else "may rest on one-off items"}
        if key in ("debt_to_equity", "roe", "pb") and self.sunk:
            return {"blank": "no ratio: its equity is below zero"}
        if key.endswith("cagr_5y") and self.split:
            return {"blank": NOT_LIKE}
        if not isinstance(v, (int, float)) or isinstance(v, bool) or not (r or {}).get("period"):
            return {"blank": "not held"}
        if f"{key}.now" not in self.own.cells:
            src = self.own.source(f"FinLit company report, ratios, {self.name}", link=f"/stocks/{self.sym}#ratios")
            period = str(r["period"])                                                                                 # type: ignore[index]
            self.own.put(f"{key}.now", D.cell(round(float(v), 1), "pct" if key in ("roe", "roa", "roce") or key.endswith("cagr_5y") else "x", SPAN.get(period, period), src))
        return {"cell": f"{self.letter}.{key}.now"}

    def close(self) -> None:
        """This company's cells and sources into the shared document, renamed."""
        ids = {s["id"]: self.doc.source(s["name"], **{k: v for k, v in s.items() if k not in ("id", "name")}) for s in self.own.sources}
        for cid, c in self.own.cells.items():
            c = {**c, "source": ids[c["source"]]}
            if c.get("derived"):
                c["derived"] = {**c["derived"], "inputs": [f"{self.letter}.{i}" for i in c["derived"]["inputs"]]}
            self.doc.cells[f"{self.letter}.{cid}"] = c


def _far(sides: Sequence[_Side], values: Sequence[Optional[float]]) -> Optional[Tuple[_Side, _Side]]:
    """(the side with the highest value, the one with the lowest) when every value is held and they differ, else None."""
    if any(v is None for v in values):
        return None
    order = sorted(zip(values, sides), key=lambda t: -(t[0] or 0))                                                    # type: ignore[arg-type]
    return (order[0][1], order[-1][1]) if order[0][0] != order[-1][0] else None


def _alike(sides: Sequence[_Side]) -> bool:
    """Whether the companies are of one industry: only then does a margin, or a loan book, say which one keeps more."""
    return all(s.kind != "company" for s in sides) or len({s.industry for s in sides}) == 1


def _row(key: str, group: int, label: str, cells: List[Dict[str, Any]], means: str, good: str = "none") -> Dict[str, Any]:
    return {"key": key, "group": GROUPS[group], "label": label, "cells": cells, "means": means, "good": good}


def _value(s: _Side, c: Dict[str, Any]) -> Optional[float]:
    return s.own.cells[c["cell"][2:]]["value"] if "cell" in c else 0.0 if c.get("text") == NO_DEBT else None


def _duty(sides: Sequence[_Side]) -> List[_Side]:
    """The companies whose reported sales have a duty in them: a margin worked out on such sales is not set against another's, or its own past."""
    return [s for s in sides if s.kind == "company" and s.x is not None and s.x.duty[0] and s.x.duty[0] <= str(s.x.q["ends"][s.x.q["i"]])[:10]]


def _on_paper(held: Sequence[_Side]) -> str:
    return " ".join(f"{F.whose(s.short)} sales count a duty from {s.x.duty[1]}, so its margin is lower on paper and not like for like." for s in held)


def _more(sides: Sequence[_Side], cells: Sequence[Dict[str, Any]], say: str, plain: str, low: bool = False) -> str:
    """What a row means between the companies: `say` with the name of the one it is true of; the plain meaning when the businesses differ, when
    a figure is missing, or when they print the same."""
    vals = [_value(s, c) for s, c in zip(sides, cells)]
    hit = _far(sides, vals) if _alike(sides) else None
    return say.format(who=hit[1 if low else 0].short, whose=F.whose(hit[1 if low else 0].short)) if hit else plain


def _times(sides: Sequence[_Side], cells: Sequence[Dict[str, Any]], what: str, plain: str, doc: F._Doc) -> str:
    """"Tata Motors PV's sales were 1.7 times Maruti Suzuki's", for two companies in one business."""
    hit = _far(sides, [_value(s, c) for s, c in zip(sides, cells)]) if _alike(sides) and len(sides) == 2 else None
    if not hit:
        return plain
    ids = {s.letter: c["cell"] for s, c in zip(sides, cells)}
    top, low = hit
    cid = ids[top.letter] + "times"
    doc.cells[cid] = {"_times": (ids[top.letter], ids[low.letter]), "period": top.own.cells[ids[top.letter][2:]]["period"]}
    return f"{F.whose(top.short)} {what} {{{cid}}} {F.whose(low.short)}."


# what a comparison question can name, and the group that answers it
TOPICS = ((re.compile(r"\bbusiness(?:es)?\b", re.I), BUSINESS), (re.compile(r"\b(?:growth|grow\w*|growing)\b", re.I), GROUPS[0]),
          (re.compile(r"\b(?:profitab\w*|margins?|returns?)\b", re.I), GROUPS[1]), (re.compile(r"\b(?:debt|borrow\w*|leverage|asset quality|bad loans)\b", re.I), GROUPS[2]),
          (re.compile(r"\b(?:valuations?|p/?e|expensive|cheap\w*|price)\b", re.I), GROUPS[3]))


# the question's own word for a group, as its heading
WORDS = ((BUSINESS, re.compile(r"\bbusiness(?:es)?\b", re.I), "Business"), (GROUPS[0], re.compile(r"\bgr[eo]w\w*", re.I), "Growth"),
         (GROUPS[1], re.compile(r"\bprofitab\w*", re.I), "Profitability"), (GROUPS[1], re.compile(r"\bmargins?\b", re.I), "Margins"), (GROUPS[1], re.compile(r"\breturns?\b", re.I), "Returns"),
         (GROUPS[2], re.compile(r"\b(?:asset quality|bad loans)\b", re.I), "Asset quality"), (GROUPS[2], re.compile(r"\b(?:debt|borrow\w*|leverage)\b", re.I), "Debt"),
         (GROUPS[3], re.compile(r"\bvaluations?\b", re.I), "Valuation"))


TELLS = ("none, a loss", "mostly one-off items", "may rest on one-off items")          # a reason that is an answer: the row stays though one figure is not there
SHORT_ROWS = 6                                  # what "Auto" shows; "Detailed" shows every row
DECIDES = ("rev.y", "nii.y", "opm.y", "roe", "debt_to_equity", "gnpa", "pe", "np", "np.chg", "np.y", "pbx")          # the rows that settle most comparisons, in turn
ASKED_ROWS = {BUSINESS: ("business",), GROUPS[0]: ("rev.y", "nii.y", "rev.chg", "nii.chg", "revenue_cagr_5y"), GROUPS[1]: ("opm.y", "roe"), GROUPS[2]: ("debt_to_equity", "gnpa"), GROUPS[3]: ("pe", "pb")}


def _short(rows: Sequence[Dict[str, Any]], topics: Sequence[str], named: Sequence[str] = ()) -> set:
    """The keys of the rows a short answer keeps: one for each thing the question names, then those that settle a comparison. A row whose cells all
    say the same thing settles nothing."""
    held = [r["key"] for r in rows if len({str(c.get("text") or c.get("blank") or c.get("cell")) for c in r["cells"]}) > 1]
    keep = [k for k in named if k in held] + [k for t in topics for k in [next((k for k in ASKED_ROWS.get(t, ()) if k in held), None)] if k]
    keep += [k for k in (*DECIDES, *held) if k in held and k not in keep]
    return set(list(dict.fromkeys(keep))[:SHORT_ROWS])


def _one_name(b: Optional[Dict[str, Any]], sides: Sequence[_Side]) -> None:
    """One name for one company in one answer: the report's longer name is told as the short one the table uses."""
    to: Dict[str, str] = {}
    for s in sides:
        for long in (str((s.told.get("does") or {}).get("name") or s.name), f"{s.short} India", s.name):
            to[long] = to[f"{s.short}: {long}"] = s.short
    to.update({s.short: s.short for s in sides})
    rx = re.compile("|".join(re.escape(k) for k in sorted(to, key=len, reverse=True)))
    for i in (b or {}).get("items") or ([b] if b else []):
        for f in ("claim", "meaning", "text"):
            if isinstance(i.get(f), str) and to:
                i[f] = rx.sub(lambda m: to[m[0]], i[f])          # one pass, the longest name first: "Tata Motors" is never found inside "Tata Motors Passenger Vehicles"


def _headed(rows: List[Dict[str, Any]], question: str) -> List[Dict[str, Any]]:
    """The groups under the words the question used for them."""
    for g in (BUSINESS, *GROUPS):
        said = next((w for of, rx, w in WORDS if of == g and rx.search(question or "")), None)
        if said == "Margins" and not any(r["key"] == "opm.y" for r in rows):          # a lender's returns are no margin
            said = None
        for r in rows if said else ():
            if r["group"] == g or r["group"].startswith(g + ", "):
                r["group"] = f"{said}{r['group'][len(g):]}"
    return rows


def asked_topics(question: str) -> List[str]:
    """The groups a question names, in its own order."""
    at = [(m.start(), g) for rx, g in TOPICS for m in [rx.search(question or "")] if m]
    return [g for _, g in sorted(at)]


def _aside(who: Dict[str, Any], asked: Any, doc: F._Doc) -> Optional[Dict[str, Any]]:
    """One more company in one point: its size, what it keeps, its latest quarter."""
    s = _Side(doc, "z", who, asked)
    if s.q is None:
        return None
    s.open()
    sales, keeps = s.year("rev"), s.part("opm.y", "share", "operating profit as a share of revenue over four quarters", ("op", "rev"), "pct")
    now, was = s.x.v("np"), s.x.v("np", "then")
    if not sales or now is None:
        return None
    result = f"made a net loss of {s.words(s.x.size('np'))}" if now < 0 else f"made a net profit of {s.ref('np')}" + \
        (f", after a loss of {s.words(s.x.size('np', 'then'))} a year earlier" if was is not None and was < 0 else f", {'up' if (s.pct('np') or 0) > 0 else 'down'} {s.by('np')} on the year" if s.pct("np") else "")
    out = {"claim": f"{s.short} had sales of {{{sales}}} over the last 12 months.",
           "meaning": (f"It kept {{{keeps['cell']}}} of that as operating profit. " if "cell" in keeps else "") + f"In the {s.x.period('now')} quarter it {result}.", "about": "aside"}
    s.close()
    return out


def _table(sides: Sequence[_Side], kind: str, doc: F._Doc, topics: Sequence[str] = (), keep: Sequence[str] = ()) -> List[Dict[str, Any]]:
    """The rows in their groups, each held for at least two companies (a loss counts as an answer for a P/E), at most ten."""
    lender, two = kind in ("bank", "nbfc"), len(sides) == 2
    er, est = ("er", "more") if two else ("est", "most")
    rows: List[Dict[str, Any]] = []

    def yearly(key: str) -> List[Dict[str, Any]]:
        return [{"cell": s.year(key)} if s.year(key) else {"blank": "bent by one-off items" if key == "np" and s.bent() else "not held"} for s in sides]

    def ratio(key: str, group: int, label: str, say: str, plain: str, good: str = "none", low: bool = False) -> None:
        cells = [s.ratio(key) for s in sides]
        periods = {s.own.cells[c["cell"][2:]]["period"] for s, c in zip(sides, cells) if "cell" in c}
        if len(periods) == 1:                              # two different years are not set side by side
            p = next(iter(periods))
            means = _more(sides, cells, say, plain, low)
            if key == "pe" and any((_value(s, c) or 0) > 100 for s, c in zip(sides, cells)):
                means = "Where it is above a hundred, profit is small beside the price."
            for i, (s, c) in enumerate(zip(sides, cells)):
                if key == "debt_to_equity" and "cell" in c and abs(_value(s, c) or 0) < 0.05:
                    s.own.cells.pop(c["cell"][2:], None)
                    cells[i] = {"text": NO_DEBT}
            low_ = [s.short for s in sides if s.sunk]
            if key == "debt_to_equity" and low_:
                means = f"{' and '.join(low_)}: the owners' money is below zero, so the ratio has no meaning."
            odd = [s.short for s, c in zip(sides, cells) if c.get("blank") == NOT_RATED]
            if odd:
                means = f"{means.rstrip('.')}. {' and '.join(odd)}: one-off items bent the year's profit, so the ratio says little."
            rows.append(_row(key, group, f"{label}, {p[0].lower() + p[1:] if p.startswith('As of') else p}", cells, means, good))
    # ---- size and growth
    if kind == "company":
        got = yearly("rev")
        rows.append(_row("rev.y", 0, "Sales, last 12 months", got, _times(sides, got, "sales were", "What each sold in a year: size, not strength.", doc)))
        ratio("revenue_cagr_5y", 0, "Sales growth", "{whose} sales grew fast" + er + "; businesses bought are counted.", "Growth of sales a year; businesses bought are counted.")
    elif lender:
        got = yearly("nii")
        rows.append(_row("nii.y", 0, LENT + ", last 12 months", got, _times(sides, got, "income after interest was", "What each earns from lending after paying for its money.", doc)))
    else:
        rows.append(_row("np.y", 0, "Net profit, last 12 months", yearly("np"), "What each earned for its shareholders in a year."))
    ratio("profit_cagr_5y", 0, "Profit growth", "{whose} profit grew fast" + er + "; businesses bought are counted.", "Growth of net profit a year; businesses bought are counted.", "up")
    # ---- what it keeps
    if kind == "company":
        got = [s.part("opm.y", "share", "operating profit as a share of revenue over four quarters", ("op", "rev"), "pct") for s in sides]
        rows.append(_row("opm.y", 1, "Operating margin, last 12 months", got, _more(sides, got, f"{{who}} keeps {est} of each rupee of sales, before interest, depreciation and tax.",
                                                                                 "What is left of each rupee of sales after running costs; it ranks only businesses of one kind."), "up"))
        if _duty(sides):
            rows[-1].update(means=_on_paper(_duty(sides)), good="none")
        ratio("roce", 1, "Return on capital", "{who} earns " + est + " on the money put into the business.", "ROCE: the yearly profit made on the money put into the business.", "up")
    else:
        ratio("roe", 1, "Return on equity", "{who} earns " + est + " on its shareholders' money.", "ROE: the yearly profit made on the shareholders' money.", "up")
    if lender:
        ratio("roa", 1, "Return on assets", "{who} earns " + est + " on each rupee of its assets.", "The yearly profit made on all it has lent and holds.", "up")
    # ---- strength
    if kind == "company":
        ratio("debt_to_equity", 2, "Debt against equity", "{who} has borrowed less for each rupee of its owners' money." if two else "{who} has borrowed the least for each rupee of its owners' money.",
              "What is borrowed for each rupee of the owners' money.", "down", low=True)
        got = [s.part("cover.y", "times", "operating profit divided by interest paid over four quarters", ("op", "fin"), "x") for s in sides]
        rows.append(_row("cover", 2, "Interest cover, last 12 months", got, _more(sides, got, "{who} covers its interest more times over." if two else "{who} covers its interest the most times over.",
                                                                                                  "How many times operating profit covers the interest bill."), "up"))
    if lender:
        rows.extend(_bad_loans(sides))
    # ---- price
    ratio("pe", 3, "P/E", "{who} costs " + est + " against a year's profit.", "The share price against a year's profit; it ranks only businesses of one kind.")
    if lender:
        ratio("pb", 3, "P/B", "{who} costs " + est + " against the value of its net assets.", "The share price against what is left for each share after all debts are taken off.")
    # ---- the latest quarter
    if kind == "company":
        got = [s.cell("opm", none="none, a loss") for s in sides]
        rows.append(_row("opm", 4, "Operating margin", got, "The same measure for this quarter alone.", "none" if _duty(sides) else "up"))
        if any(s.x.at["then"] is not None for s in sides):
            moves = [f"{F.whose(s.short)} {'recovered from a loss' if b is None else 'rose' if a > b else 'fell' if a < b else 'held steady'}" for s in sides
                     for a, b in [(s.x.v("opm"), s.x.v("opm", "then"))] if a is not None and (b is not None or (s.x.v("op", "then") or 0) < 0)]
            rows.append(_row("opm.then", 4, "Margin, year earlier", [s.cell("opm", "then", "none, a loss" if (s.x.v("op", "then") or 0) < 0 else "not held") for s in sides],
                             _on_paper(_duty(sides)) if _duty(sides) else "; ".join(moves) + "." if moves else "The same measure a year before.", "none" if _duty(sides) else "up"))
    if lender:
        rows.append(_row("nii.chg", 4, LENT + ", change", [s.chg("nii") for s in sides], "How fast the income from lending grows.", "up"))
    if any(abs(s.x.v("exc") or 0) >= F.MATERIAL * abs(s.x.v("pbt") or 1) for s in sides):
        rows.append(_row("pbx", 4, "Profit before one-offs", [s.cell("pbx") for s in sides], "The result before tax with one-off items left out, so the two can be compared." if two else
                         "The result before tax with one-off items left out, so they can be compared.", "up"))
    losers = [s for s in sides if (s.x.v("np") or 0) < 0]
    saved = [s for s in losers if (s.x.v("exc") or 0) < 0 and (s.x.v("pbx") or 0) > 0]
    rows.append(_row("np", 4, "Net profit", [s.cell("np") for s in sides], f"{saved[0].short} would have made a profit before tax without its one-off charge." if saved else
                     f"{losers[0].short} made a loss." if len(losers) == 1 else "What was left for shareholders.", "up"))
    was = next((s for s in sides if s.x.v("disc", "then")), None)       # a year-earlier profit that is not like for like is said where it is compared
    alone = ""                                              # and what the company said the change was without a gain that does not come back
    for s in sides if was is None else []:
        said = W.apart(doc, s.told, s.q["ends"][s.q["i"]], F.went(s.x)) if s.x.at["then"] is not None else ""
        if said:
            alone = f"{F.whose(s.short)} change is {said[3:]}."
            break
    rows.append(_row("np.chg", 4, "Net profit, change", [s.chg("np") for s in sides], f"{F.whose(was.short)} year-earlier result held {was.ref('disc', 'then')} from discontinued operations."
                     if was else alone or "Against the same quarter a year earlier.", "up"))
    if BUSINESS in topics and any(s.does for s in sides):
        for s in sides:
            if s.does:
                W.sourced(doc, s.does)
        rows.insert(0, {"key": "business", "group": BUSINESS, "label": "What it does", "cells": [{"text": _doing(s)} if s.does else {"text": s.industry} if s.industry else {"blank": "not held"} for s in sides],
                        "means": "Different businesses keep different shares of what they sell.", "good": "none"})
    elif BUSINESS in topics and all(s.industry for s in sides) and len({s.industry for s in sides}) > 1:
        rows.insert(0, {"key": "business", "group": BUSINESS, "label": "Industry", "cells": [{"text": s.industry} for s in sides], "means": "The industry the exchange lists each one under.", "good": "none"})
    if GROUPS[0] in topics and kind == "company" and any(s.x.at["then"] is not None for s in sides):
        rows.insert([r["group"] for r in rows].index(GROUPS[0]) + 1 if any(r["group"] == GROUPS[0] for r in rows) else 0,
                    _row("rev.chg", 0, "Sales, latest quarter", [s.chg("rev") for s in sides], "Growth of the latest quarter's sales on the same quarter a year earlier.", "up"))
    named = {"revenue_cagr_5y": GROUPS[0], "debt_to_equity": GROUPS[2]}                    # a thing the question names is answered, or said not to be held
    rows = [r for r in rows if r["key"] == "business" or named.get(r["key"]) in topics or sum("cell" in c or "text" in c or c.get("blank") in TELLS for c in r["cells"]) >= 2 and any("cell" in c for c in r["cells"])]
    if topics:                                                 # the question's own order, then the rest
        order = [*topics, *(g for g in (BUSINESS, *GROUPS) if g not in topics)]
        rows.sort(key=lambda r: order.index(r["group"]))
    for key in GIVE_WAY:
        if named.get(key) in topics or key in keep:         # a measure the question names stays
            continue
        if len(rows) > F.MOST_ROWS and not (key == "opm.then" and len(rows) <= F.MOST_ROWS):
            rows = [r for r in rows if r["key"] != key]
    return _titled(rows[:F.MOST_ROWS])


def _doing(s: _Side) -> str:
    """What the company does without its name: "Makes cars and SUVs"."""
    text = str(s.does["text"]).removeprefix(str(s.does["name"])).strip()
    text = re.sub(r"^\S+ (?=(?:is|makes|runs|sells|provides)\b)", "", text) if text == s.does["text"] else text
    text = re.sub(r"^is (?=an? |the |India)", "", text).rstrip(".")
    return text[:1].upper() + text[1:]


def _titled(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The time a group's figures cover, once in the group's name when they share it; else short in each row's own name."""
    def span(r: Dict[str, Any]) -> str:
        return next((t for t in SPAN_WORDS if r["label"].endswith(", " + t)), "")
    for g in (BUSINESS, *GROUPS):
        mine = [r for r in rows if r["group"] == g]
        got = {span(r) for r in mine}
        one = len(got) == 1 and got != {""}
        for r in mine:
            t = span(r)
            if t:
                r["label"] = r["label"][: -len(t) - 2] + ("" if one else ", " + SPAN_WORDS[t])
            if one:
                r["group"] = f"{g}, {t}"
            if t:                                          # on a page that shows one row of the group, `when` stands beside that row's name
                r["when"] = t
            if len(mine) == 1:                             # one row needs no heading over it: whoever draws it puts `when` beside its name instead
                r["solo"], r["when"] = True, t
    return rows


def _bad_loans(sides: Sequence[_Side]) -> List[Dict[str, Any]]:
    """Filed lender ratios of this quarter that at least two of the companies hold, on one basis."""
    held: List[Dict[str, Dict[str, Any]]] = []
    for s in sides:
        rows = {r["key"]: r for r in F._measure_rows(s.x, s.registry, "", 6)}
        held.append(rows)
    out = []
    for key in (*F.LENDER_FIRST, "car", "pcr"):
        got = [h.get(key) for h in held]
        cells = [{"cell": f"{s.letter}.{key}.now"} if g else {"blank": "not held"} for s, g in zip(sides, got)]
        bases = {s.own.cells[f"{key}.now"]["basis"] for s, g in zip(sides, got) if g}
        if sum(g is not None for g in got) < 2 or len(bases) > 1:
            continue
        hit = _far(sides, [s.own.cells[f"{key}.now"]["value"] if g else None for s, g in zip(sides, got)])
        first = next(g for g in got if g)
        means = f"{hit[1 if key in F.UP_IS_WEAKER else 0].short} has the {'lower' if key in F.UP_IS_WEAKER else 'higher'} figure." if hit and len(sides) == 2 else first["cells"]["means"]["text"]
        out.append(_row(key, 2, first["label"], cells, means, F._good(key)))
    return out


def _points(sides: Sequence[_Side], rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """What stands out: the companies together first, then the strongest finding of each; a second one only while there is room, and never
    the same thing twice."""
    each: List[List[Dict[str, Any]]] = []
    for s in sides:
        mine: List[Dict[str, Any]] = []
        found = F.findings(s.x, s.x.main) if s.x.main else []
        found.sort(key=lambda f: (f.about != "one-off", -f.effect))
        moved, told = F.bridge(s.x) if s.x.main == "then" else None, ()
        saved = [f for f in found if f.about == "one-off" and f.first]
        if moved and not saved:
            whole = f"{s.short}: {s.words(_low(moved[1]))}."
            head, most, size = whole.partition(" the most: ")          # "... took away the most: 532 of the 1,122 fall": the size is the meaning
            mine.append({"claim": f"{head} the most.", "meaning": f"That was {size}", "about": "bridge"} if most else {**D.claimed(whole, {f"{s.letter}.{k}": c for k, c in s.own.cells.items()}), "about": "bridge"})
            told = SAME.get(re.findall(r"\{(\w+)\.effby\}", moved[1])[0], ())                     # the line it names first
        for f in found:
            if f.about not in told:
                head, _, body = f.text.partition(". ")
                mine.append({"claim": f"{s.short}: {s.words(_low(head))}.", "meaning": s.words(body), **({"about": f.about} if f.about else {}), **({"row": f.row} if f.row else {})})
        each.append(mine)
    pair = _pair(sides, rows)
    out = [m[0] for m in each if m] + [m[1] for m in each if len(m) > 1]
    if pair:                                           # it repeats the table: told last, and only in the detailed answer
        pair["detail"] = True
    return out[:(4 if len(sides) == 2 else 5) - bool(pair and len(out) >= 2)] + ([pair] if pair else [])


# the findings that say what the largest part of a change says already
SAME = {"oi": ("other income",), "exc": ("one-off",), "fin": ("interest cost", "interest"), "dep": ("depreciation",)}
AHEAD = (("rev.y", "sales"), ("nii.y", "income from lending"), ("revenue_cagr_5y", "sales growth"), ("profit_cagr_5y", "profit growth"), ("opm.y", "operating margin"),
         ("roce", "return on capital"), ("roe", "return on equity"), ("debt_to_equity", "lower debt"), ("cover", "interest cover"), ("gnpa", "lower bad loans"))
SIZE_ROWS = ("np", "pbx", "opm.then")          # a larger profit is a larger company, not a stronger one: no best value on these


def _best(sides: Sequence[_Side], r: Dict[str, Any]) -> Optional[str]:
    """The column whose figure is the stronger one, on a row that can be ranked: a direction that is good, one kind of business, two figures that
    differ."""
    held = [(v, s.letter) for s, c in zip(sides, r["cells"]) for v in [_value(s, c)] if isinstance(v, (int, float))]
    if r["good"] not in ("up", "down") or r["key"] in SIZE_ROWS or not _alike(sides) or len(held) < 2 or max(held)[0] == min(held)[0]:
        return None
    top = max(held)[0] if r["good"] == "up" else min(held)[0]
    got = [k for v, k in held if v == top]
    return got[0] if len(got) == 1 else None


def _pair(sides: Sequence[_Side], rows: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Where each one is ahead, over the year's rows."""
    by = {r["key"]: r for r in rows}
    ahead: Dict[str, List[str]] = {}
    for key, word in AHEAD:
        r = by.get(key)
        if not r or not _alike(sides):
            continue
        k = _best(sides, r)
        if key in ("rev.y", "nii.y", "revenue_cagr_5y"):
            hit = _far(sides, [_value(s, c) for s, c in zip(sides, r["cells"])])
            k = hit[0].letter if hit else None
        if k:
            ahead.setdefault(next(s.short for s in sides if s.letter == k), []).append(word)
    said = [f"{who} on {', '.join(ws[:-1]) + ' and ' + ws[-1] if len(ws) > 1 else ws[0]}" for who, ws in ahead.items()]
    return {"claim": "Where each has the higher or stronger figure.", "meaning": "; ".join(said) + ".", "about": "pair"} if said else None


def _low(text: str) -> str:
    return text if text[:2].isupper() else text[0].lower() + text[1:]


# what a question can ask of companies side by side, and how line one tells it: (its words, the group, the rows that answer it in turn, for lenders
# alone or companies alone or both, the clause for three and for two, whether the lowest is meant)
_ASKS = (
    (re.compile(r"\bgr[eo]w\w*", re.I), GROUPS[0], "company", ("revenue_cagr_5y",), "{whose} sales grew the fastest over five years", "{whose} sales grew faster over five years", False),
    (re.compile(r"\bgr[eo]w\w*", re.I), GROUPS[0], "lender", ("profit_cagr_5y",), "{whose} profit grew the fastest over five years", "{whose} profit grew faster over five years", False),
    (re.compile(r"\b(?:roa|returns? on assets)\b", re.I), GROUPS[1], "lender", ("roa",), "{who} earns the most on its assets", "{who} earns more on its assets", False),
    (re.compile(r"\bprofitab\w*", re.I), GROUPS[1], "lender", ("roe",), "{who} earns the most on its shareholders' money", "{who} earns more on its shareholders' money", False),
    (re.compile(r"\b(?:roe|returns? on equity)\b", re.I), GROUPS[1], "", ("roe",), "{who} earns the most on its shareholders' money", "{who} earns more on its shareholders' money", False),
    (re.compile(r"\bprofitab\w*|\b(?:operating )?margins?\b", re.I), GROUPS[1], "company", ("opm.y",), "{who} keeps the most of each rupee of sales", "{who} keeps more of each rupee of sales", False),
    (re.compile(r"\b(?:asset quality|bad loans?|npas?)\b", re.I), GROUPS[2], "lender", F.BAD_LOANS, "{who} has the smallest share of bad loans", "{who} has the smaller share of bad loans", True),
    (re.compile(r"\b(?:debt|borrow\w*|leverage)\b", re.I), GROUPS[2], "company", ("debt_to_equity",), "{who} owes the least for each rupee of its owners' money", "{who} owes less for each rupee of its owners' money", True),
    (re.compile(r"\b(?:valuations?|p/?e|expensive|cheap\w*)\b", re.I), GROUPS[3], "", ("pe",), "{who} costs the most against a year's profit", "{who} costs more against a year's profit", False),
)
_NIM = re.compile(r"\b(?:margins?|nims?)\b", re.I)
_LOANS = re.compile(r"\b(?:asset quality|bad loans?|npas?)\b", re.I)


def _asked_line(sides: Sequence[_Side], kind: str, rows: Sequence[Dict[str, Any]], question: str) -> str:
    """Line one for a question that names two measures or more ("on growth, margins and valuation"): one clause for each, in its own order, the
    leader with its figure; what isn't held or couldn't be read is named with it. "" when it names fewer, or the businesses differ, or a measure is there but can't be ranked."""
    if not _alike(sides) or kind == "mixed":
        return ""
    by, two, lender = {r["key"]: r for r in rows}, len(sides) == 2, kind != "company"
    found: List[Tuple[int, str]] = []
    gone: List[Tuple[int, str]] = []
    unread = any(s.unread for s in sides)
    told: List[Any] = []
    for rx, g, of, keys, most, more, low in _ASKS:
        m = rx.search(question)
        if not m or (of == "lender") != lender and of:
            continue
        r = next((by[k] for k in keys if k in by), None)
        if any(r is t for t in told):                      # "profitability and return on equity": one clause for one row
            continue
        hit = _far(sides, [_value(s, c) for s, c in zip(sides, r["cells"])]) if r else None
        if not hit and keys[0] == "revenue_cagr_5y" and "rev.chg" in by:          # five years that can't be set side by side: the newest quarter's growth is
            r, most, more = by["rev.chg"], "{whose} sales grew the fastest in the latest quarter", "{whose} sales grew faster in the latest quarter"
            hit = _far(sides, [_value(s, c) for s, c in zip(sides, r["cells"])])
        told.append(r)
        if r and hit and not (r["key"] == "opm.y" and _duty(sides)):
            w = hit[1 if low else 0]
            if g == GROUPS[0] and (_value(w, next(c for s, c in zip(sides, r["cells"]) if s is w)) or 0) <= 0:
                return ""                                  # none of them grew: "grew faster" would be untrue
            if r["key"] == "rev.chg":
                found.append((m.start(), f"{(more if two else most).format(whose=F.whose(w.short))} ({w.by('rev')})"))
                continue
            cid = next((c.get("cell") for s, c in zip(sides, r["cells"]) if s is w), None)
            found.append((m.start(), (more if two else most).format(who=w.short, whose=F.whose(w.short)) + (f" ({{{cid}}})" if cid else "")))
        elif rx.pattern == _LOANS.pattern and not r:
            gone.append((m.start(), "bad loans"))
        else:
            return ""
    m = _NIM.search(question) if lender else None
    if m:                                                  # each bank works its margin out on its own base: told, never ranked
        r = by.get("nim")
        if r and all("cell" in c for c in r["cells"]):
            found.append((m.start(), "their net interest margins are " + _and([f"{{{c['cell']}}} ({s.short})" for s, c in zip(sides, r["cells"])])))
        else:
            gone.append((m.start(), "net interest margins"))
    if len(found) + len(gone) < 2 or not found:
        return ""
    m = re.search(r"\bbusiness(?:es)?\b", question, re.I)
    if m and sides[0].industry and sides[0].industry == sides[-1].industry:
        found.append((m.start(), f"{'both' if two else 'all three'} are listed under {sides[0].industry}"))
    names = [s.short for s in sides]
    parts: List[str] = []
    for t in (t for _, t in sorted(found)):                # one company twice running is named once
        same = next((n for n in names if t.startswith(n + " ") and parts and parts[-1].startswith(n + " ")), "")
        if same and " and " not in parts[-1].removeprefix(same):
            parts[-1] += " and" + t.removeprefix(same)
        else:
            parts.append(t)
    said = "; ".join(parts)
    lost = _and([t for _, t in sorted(gone)])
    return said[:1].upper() + said[1:] + "." + ("" if not gone else f" FinLit couldn't read their {lost} just now." if unread else f" FinLit doesn't hold {'both' if two else 'all three'} companies' {lost} for this quarter.")


def _and(items: Sequence[str]) -> str:
    return ", ".join(items[:-1]) + " and " + items[-1] if len(items) > 1 else "".join(items)


def _verdict(sides: Sequence[_Side], kind: str, rows: Sequence[Dict[str, Any]], cells: Dict[str, Any], question: str = "") -> str:
    """The answer over the groups (who is larger, who keeps more, who grew faster, what costs more against its profit), then the quarter in
    half a sentence; different kinds of business say so instead of being ranked. Facts with their names, never which is better."""
    two, by = len(sides) == 2, {r["key"]: r for r in rows}
    said: List[Tuple[_Side, str]] = []

    def add(key: str, text: str, figures: bool = False, low: bool = False) -> None:
        r = by.get(key)
        hit = _far(sides, [_value(s, c) for s, c in zip(sides, r["cells"])]) if r else None
        if r and hit:
            at = {s.letter: c["cell"] for s, c in zip(sides, r["cells"])}
            a, b = hit[::-1] if low else hit
            said.append((a, text + (f" ({{{at[a.letter]}}}, against {{{at[b.letter]}}})" if figures and two else "")))
    if _alike(sides):
        more, er = ("more", "er") if two else ("the most", "est")
        add("rev.y" if kind == "company" else "nii.y", f"{'is larger' if two else 'is the largest'} by {'sales' if kind == 'company' else 'income from lending'}")
        if not _duty(sides):
            add("opm.y", f"keeps {more} of each rupee of sales", True)
        add("roe", f"earns {more} on its shareholders' money", True)
        add("profit_cagr_5y", f"grew its profit fast{er} over five years")
        add("pe", f"costs {more} against a year's profit", True)
    names: Dict[str, List[str]] = {}
    for s, t in said:
        names.setdefault(s.short, []).append(t)

    def lead(n: int) -> str:
        """The first n findings, each company's together."""
        kept: Dict[str, List[str]] = {}
        for s, t in said[:n]:
            kept.setdefault(s.short, []).append(t)
        parts = [f"{who} {', '.join(ts[:-1]) + ' and ' + ts[-1] if len(ts) > 1 else ts[0]}" for who, ts in kept.items()]
        return "; ".join(parts) + ". " if parts else ""

    def one(s: _Side, why: bool = False) -> str:
        now, was = s.x.v("np"), s.x.v("np", "then")
        if now is None:
            return f"{F.whose(s.short)} net profit is not held"
        if now < 0:
            return f"{s.short} made a loss" + (" after a one-off charge" if (s.x.v("exc") or 0) < 0 and s.x.held("now") else "")
        if s.pct("np") is not None:
            return f"{F.whose(s.short)} net profit {F._moved(s.pct('np') or 0)} {s.by('np')}" + (f", {s.why}" if why and s.why else "")
        if not two and was is not None and was < 0:
            return f"{s.short} swung to a profit"
        return f"{s.short} made a net profit" + (", after a loss a year earlier" if was is not None and was < 0 else "")
    def told(why: Sequence[_Side]) -> str:
        parts = [one(s, s in why) for s in sides]
        return f"In the {sides[0].x.period('now')} quarter, " + (" and ".join(parts) if two and not why else "; ".join(parts)) + "."
    quarter = told([])
    direct = _asked_line(sides, kind, rows, question or "")      # before the sides close: it reads their figures
    unlike = "" if _alike(sides) else ("These are not all one kind of business, so " if len({s.industry for s in sides}) < len(sides) else
                                           f"These are {F.NUMBERS[len(sides)]} different businesses, so ") + ("only their profits can be set side by side. " if kind == "mixed" else "their margins can't be compared. ")
    for s in sides:
        s.close()
    if direct and D.words_in(direct, cells) <= F.VERDICT_WORDS:          # each measure asked, answered; the quarter is in the table
        return direct
    # with the reason held for each one's quarter where they fit beside at least one finding; they stand under the table either way
    held = sorted((s for s in sides if s.why), key=lambda s: D.words_in(s.why, cells))          # where not all of them fit, the longest is left to the list
    reasons = [unlike + lead(n) + told(held[:k]) for k in range(len(held), 0, -1) for n in range(len(said), 0 if said else -1, -1)]
    tries = reasons + [unlike + lead(n) + quarter for n in range(len(said), -1, -1)]
    return next((t for t in tries if D.words_in(t, cells) <= F.VERDICT_WORDS), quarter)


def _kinds(sides: Sequence[_Side]) -> str:
    """What each one does, by its industry on FinLit: why the figures differ."""
    if any(not s.industry for s in sides):
        return ""
    if len({s.industry for s in sides}) == 1:
        return f"{'Both' if len(sides) == 2 else 'All'} are in one industry: {sides[0].industry}. "
    return "Industries: " + ", ".join(f"{s.short} ({s.industry})" for s in sides) + ". "


def _picture(sides: Sequence[_Side], kind: str, doc: F._Doc) -> Optional[Dict[str, Any]]:
    """Two or three lines over the quarters all of them hold: the operating margin, or for lenders and mixed kinds the net profit with the first
    quarter as 100, so size is never compared on one axis."""
    q0 = sides[0].q or {}
    left: List[str] = []                               # one-off quarters left out of an indexed line: "ITC's Mar 2025"
    lines: List[List[Optional[float]]] = []
    back: List[int] = []
    for s in sides:
        q = s.q or {}
        idx, back, np = F._series(q, "net_profit")
        if kind == "company":
            pairs = [(F._at(q["rows"], "operating_profit", k), F._at(q["rows"], "revenue", k)) for k in idx]
            vals = [round(a / b * 100, 1) if a is not None and b is not None and b > 0 else None for a, b in pairs]
        else:
            # a quarter bent by a large one-off flattens every other point: it is left out, with a gap and a note
            odd = [i for i, (k, v) in enumerate(zip(idx, np)) if k is not None and v and max(abs(F._at(q["rows"], f, k) or 0) for f in ("exceptional_items", "discontinued_profit")) >= F.MATERIAL * abs(v)]
            if 0 in odd or len(np) - 1 in odd or len(np) - len(odd) < 4:
                odd = []
            np = [None if i in odd else v for i, v in enumerate(np)]
            left += [f"{F.whose(s.short)} {q['periods'][idx[i]]}" for i in odd]                                      # type: ignore[index]
            if any((v is None and i not in odd) or (v is not None and v <= 0) for i, v in enumerate(np)) or F._lonely(np) is not None:
                return None
            vals = [round(v / np[0] * 100, 1) if v is not None else None for v in np]                                 # type: ignore[operator]
        lines.append(vals)
    cut = [s for s, v in zip(sides, lines) if len(v) < max(map(len, lines))]
    if cut and kind == "company" and all((s.q or {}).get("own") for s in cut):          # one's quarters begin at its split: all are drawn from there
        n = min(map(len, lines))
        lines, back = [v[-n:] for v in lines], back[-n:]
    if len({len(v) for v in lines}) != 1 or any(v[-1] is None or v[0] is None or sum(x is not None for x in v) < 3 for v in lines):
        return None
    x = [F._back(q0["ends"][q0["i"]], b) for b in back]
    ends = [(s, v[0], v[-1]) for s, v in zip(sides, lines)]
    ways = ["rose" if b > a else "fell" if b < a else "held steady" for _, a, b in ends]                             # type: ignore[operator]
    what = "operating margin" if kind == "company" else "net profit"
    size = sorted(((abs((b or 0) - (a or 0)), s) for s, a, b in ends), key=lambda t: -t[0])
    far = size[0][1] if len(set(ways)) == 1 and ways[0] != "held steady" and size[0][0] >= 1.5 * size[1][0] else None          # the largest change is the title
    title = f"{F.whose(far.short)} {what} {ways[0]} the most from {x[0]} to {x[-1]}" if far else f"{'Both' if len(sides) == 2 else 'All three'} companies' {what} {ways[0]} from {x[0]} to {x[-1]}" if len(set(ways)) == 1 else \
        f"{what[0].upper()}{what[1:]} since {x[0]}: " + ", ".join(f"{F.whose(s.short)} {w}" for s, w in zip(sides[:-1], ways)) + f" and {F.whose(sides[-1].short)} {ways[-1]}"
    note = "Percent of sales left after running costs, each quarter; below zero is an operating loss." if kind == "company" and any((v or 0) < 0 for vs in lines for v in vs) else \
        "Percent of sales left after running costs, each quarter." if kind == "company" else f"Each company's net profit in {x[0]} is set at a hundred, so the lines show growth, not size."
    if cut and len(lines[0]) == len(x):
        note += f" The lines begin at {x[0]}, {' and '.join(F.whose(s.short) for s in cut)} first quarter without the business that was separated from it."
    paper = _duty(sides) if kind == "company" else []
    if paper:                                          # a line that a duty bends can't be the one that moved the most, nor set the title
        title, note = f"Operating margin each quarter, {x[0]} to {x[-1]}", f"{note} {_on_paper(paper)}"
    if kind != "company":                              # a gain or charge inside a drawn quarter is named, or its spike would read as growth
        for s in sides:
            q = s.q or {}
            idx, _, np = F._series(q, "net_profit")
            odd = [q["periods"][k] for k, v in zip(idx, np) if k is not None and v and
                   max(abs(F._at(q["rows"], f, k) or 0) for f in ("exceptional_items", "discontinued_profit")) >= F.MATERIAL * abs(v) and f"{F.whose(s.short)} {q['periods'][k]}" not in left]
            if odd:
                note += f" {F.whose(s.short)} {' and '.join(', '.join(odd).rsplit(', ', 1))} holds a large one-off gain or charge."
    if left:
        note += f" {' and '.join(', '.join(left).rsplit(', ', 1))} holds a large one-off gain or charge. It is left out, as a gap."
    src = doc.source("FinLit company report, quarterly results, " + ", ".join(s.short for s in sides), link=f"/stocks/{sides[0].sym}#financials")
    return {"kind": "chart", "title": title, "form": "line", "unit": "pct" if kind == "company" else "count", "x": x,
            "series": [{"name": s.short, "values": v} for s, v in zip(sides, lines)], "source": src, "marks": [0, len(x) - 1], "note": note}


def _next(sides: Sequence[_Side], rows: Sequence[Dict[str, Any]], kind: str) -> List[str]:
    """Follow-ups that go deeper on what was found."""
    out = []
    drops = sorted(((s.x.v("opm") or 0) - (s.x.v("opm", "then") or 0), s.short) for s in sides if s.x.v("opm") is not None and s.x.v("opm", "then") is not None and s not in _duty(sides)) if kind == "company" else []
    if drops and drops[0][0] <= -1:
        out.append(f"Why did {F.whose(drops[0][1])} operating margin fall over the year?")
    out += [f"What was {F.whose(s.short)} one-off charge in the latest quarter?" for s in sides if (s.x.v("exc") or 0) < 0 and s.x.held("now")][:1]
    pe = next((r for r in rows if r["key"] == "pe"), None)
    top = _far(sides, [_value(s, c) for s, c in zip(sides, pe["cells"])]) if pe and _alike(sides) else None
    out.append(f"Why does {top[0].short} trade at a higher P/E than {top[1].short}?" if top else f"How is {sides[0].short} valued against its own history?")
    if len(out) < 2:
        slow = min(sides, key=lambda s: s.pct("np") if s.pct("np") is not None else 0)
        out.append(f"What held back {F.whose(slow.short)} profit in the latest quarter?")
    return out[:3]


def compare(who: Sequence[Dict[str, Any]], question: str = "", next_dates: Optional[Dict[str, str]] = None, note: str = "",
            aside: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    """The document for two or three companies side by side. `who`: [{symbol, name, short?, fin, registry?, ratios?, lender}] in the question's
    order. None when they do not share a held quarter (the answer then takes another road). `aside`: one more company, told in one point under
    the table (the other half of a name that split in two)."""
    topics = asked_topics(question)
    if not 2 <= len(who) <= MOST or len({w["symbol"] for w in who}) != len(who):
        return None
    asked = F.asked_quarter(question)
    doc = F._Doc()
    sides = [_Side(doc, LETTERS[i], w, asked) for i, w in enumerate(who)]
    if any(s.q is None for s in sides):
        return None
    ends = [str(s.q["ends"][s.q["i"]])[:7] for s in sides]                                                            # type: ignore[index]
    if len(set(ends)) > 1:                             # one has not filed the newest quarter yet: the newest that all hold
        y, m = min(ends).split("-")
        sides = [_Side(doc, LETTERS[i], w, (int(m), int(y))) for i, w in enumerate(who)]
        if any(s.q is None or str(s.q["ends"][s.q["i"]])[:7] != min(ends) for s in sides):
            return None
    for s in sides:
        s.open()
    kinds = {s.kind for s in sides}
    kind = kinds.pop() if len(kinds) == 1 else "nbfc" if kinds == {"bank", "nbfc"} else "mixed"
    if kind == "nbfc":                                 # a bank beside a finance company: one name for what both keep after interest
        for s in sides:
            s.x.names["nii"] = "Income after interest paid"
    keep = [k for rx, _, of, keys, *_ in _ASKS if (of != "lender") == (kind == "company") or not of for k in keys[:1] if rx.search(question or "")] if kind != "mixed" else []
    rows = _headed(_table(sides, kind, doc, topics, keep), question)
    if len(rows) < 2:
        return None
    points = _points(sides, rows)
    extra = _aside(aside, asked, doc) if aside else None
    if extra:
        points = points[:3] + [extra] + [p for p in points[3:] if p.get("detail")][:1]
    watch: List[Dict[str, Any]] = []
    for s in sides:
        found = sorted(F.findings(s.x, s.x.main), key=lambda f: (f.good, -f.effect)) if s.x.main else []
        w = next((f.watch for f in found if f.watch and not f.watch.startswith("Why the margin")), "")
        if w:
            when = (next_dates or {}).get(s.sym)
            watch.append({"measure": f"{s.short}: {s.words(_low(w))}", **({"date": when} if D.day(when) else {})})
    for r in rows:
        r["best"] = _best(sides, r)
    follow, picture = _next(sides, rows, kind), _picture(sides, kind, doc)
    verdict = _verdict(sides, kind, rows, doc.cells, question)         # closes each side: its cells are in the shared document from here on
    for cid, c in list(doc.cells.items()):
        if "_times" in c:
            doc.cells[cid] = D.derive("times", "the larger figure divided by the smaller", list(c["_times"]), doc.cells, "x", c["period"])
    basis = {s.x.basis or s.q["basis"] for s in sides}                                                                # type: ignore[index]
    full = "; ".join(f"{s.short} is {s.name}" for s in sides if s.name not in (s.short, f"{s.short} India"))
    scope = (note + " " if note else _kinds(sides)) + (full + ". " if full and not note else "") + f"Quarter ended {D.day(sides[0].q['ends'][sides[0].q['i']])}, changes on a year earlier; " + \
        (next(iter(basis)) if len(basis) == 1 else ", ".join(f"{s.name} {s.q['basis']}" for s in sides)) + "."        # type: ignore[index]
    title, term, term_name, text = METHOD[kind]
    if len(sides) > 2:
        title = title.replace("two ", "")
    how = {"kind": "howtoread", "title": title, "text": text, "source": doc.source(f"FinLit Glossary: {term_name}", link=f"/glossary/{term}")}
    unit, short = {"unit": "\u20b9 crore"}, _short(rows, topics, () if " quarter, " in verdict else keep)          # a line one that tells the quarter keeps the quarter's row in the short view
    columns = [{"key": "name", "label": "Measure", "type": "text", "priority": 1}] + \
        [{"key": s.letter, "label": s.short, "type": "number", "priority": 1 if i < 2 else 2, **unit} for i, s in enumerate(sides)] + \
        [{"key": "means", "label": "What it means", "type": "text", "priority": 3}]
    blocks: Dict[str, Any] = {
        "table": {"kind": "table", "title": f"{' and '.join(s.short for s in sides) if len(sides) == 2 else 'The three'} side by side", "columns": columns,
                  "rows": [{"group": r["group"], **({"solo": True} if r.get("solo") else {}), **({"when": r["when"]} if r.get("when") else {}), **({"best": r["best"]} if r["best"] else {}), "good": r["good"], **({} if r["key"] in short else {"detail": True}), "cells": {"name": {"text": r["label"]}, **{s.letter: c for s, c in zip(sides, r["cells"])}, "means": {"text": r["means"]}}} for r in rows]},
        "howtoread": how}
    if len(points) >= 2:
        blocks["points"] = {"kind": "points", "title": "What stands out", "items": points}
    if picture:
        blocks["chart"] = picture
    behind = [(s, w) for s in sides for w in W.behind(s.told, (s.q or {})["ends"][(s.q or {})["i"]], ("profit",), 1)][:3]
    if behind:                                            # what FinLit's own reports say lies behind each one's quarter
        blocks["told"] = W.told(doc, "What lies behind the quarter", [(s.short, w) for s, w in behind])          # our own report: told, not quoted
        _one_name(blocks["told"], sides)
        for i in blocks["told"].get("items") or [] if blocks["told"] else []:          # with the short name a long sentence may part after all
            if i["claim"].endswith(", in FinLit's report."):
                i.update(D.claimed(i["meaning"], doc.cells, i["claim"].rstrip(".")))
        for i in points:
            if any(i["claim"].startswith(s.short + ":") for s, _ in behind) and F.UNKNOWN in i.get("meaning", ""):
                i["meaning"] = i["meaning"].replace("; " + F.UNKNOWN, "")
    reasoned = [s for s in sides if s.why and s not in [b[0] for b in behind]]
    silent = [s.short for s in sides if not s.why and s not in [b[0] for b in behind]]
    if behind or reasoned:                                # a reason for every company that has one, and the others named
        got = blocks.get("told") or {}
        held = got.get("items") or ([{**D.claimed(got["text"], doc.cells, f"{behind[0][0].short}, in FinLit's report"), "about": "report", "source": got["source"]}] if got.get("text") else [])
        held = held + [s.because() for s in reasoned]
        if silent:
            shut = any(s.more for s in sides if s.short in silent)          # a report may give it on another plan: only what is true of the figures is said
            held.append({"claim": f"{' and '.join(silent)}: {'no reason is held' if not shut else 'the figures don' + chr(39) + 't show the reason'}.", "meaning": f"{'' if shut else 'FinLit' + chr(39) + 's reports don' + chr(39) + 't say what lies behind ' + ('its' if len(silent) == 1 else 'their') + ' quarter. '}The parts that moved {'it' if len(silent) == 1 else 'them'} are in the points below."})
        if len(held) >= 2:
            blocks["told"] = {"kind": "points", "title": "What lies behind the quarter", "items": held[:5]}
    if watch:
        blocks["watch"] = {"kind": "watch", "title": "What to watch next", "items": watch[:3]}
    names = " and ".join(s.name for s in sides[:2])
    return {"v": D.VERSION, "type": "comparison", "private": False, "subject": {"kind": "companies", "id": ",".join(s.sym for s in sides), "name": names if len(sides) == 2 else
                                                                               ", ".join(s.name for s in sides)}, "cells": doc.cells,
            "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": scope}, *[blocks[k] for kind_ in BLOCKS["comparison"] for k in (("told", kind_) if kind_ == "points" else (kind_,)) if blocks.get(k)],
                       {"kind": "sources", "items": doc.sources}, {"kind": "followups", "items": [{"text": t} for t in follow]}]}
