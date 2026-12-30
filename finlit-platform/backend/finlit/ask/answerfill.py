"""Fills an answer document's figures from what FinLit read (ANSWER-PRESENTATION.md, 5.3), with a plain line from code in every place for words
(ask/answerwords.py replaces them). First type: the results of a quarter.

Inputs are the company block's own reads (ask/companyblock.ROUTES): the financials and the KPI registry. Nothing is estimated: a figure not
held is left out or says so, and a figure worked out here carries its formula and its inputs.

The analysis is findings, not rows said again (the coordinator, 27 Dec 2026). findings() sets every held line beside another (costs against
income, tax against profit, interest against operating profit, the year against the quarter, the result without its one-off), against a year
earlier and, where that shows little, against the quarter before; each finding is ranked by its effect on profit in rupees. The two sides, the
verdict, what to watch and the next questions all come from them. They say what the figures show, never why. Pure: tested on real companies' figures (tests/test_answer_fill.py)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

from . import answerdoc as D
from . import answersplit
from . import companyblock as B
from .answerplan import BLOCKS
from . import companywords
from .reasons import agrees

RESULTS_SRC = "FinLit company report, quarterly results"
MATERIAL = 0.15                 # a one-off this large against the profit it sits in is named (normalize/statements.MATERIAL_DISCONTINUED)
CHART_QUARTERS = 8
MOST_ROWS = 10
NET_WATCH = "Net revenue, after the duty the company collects and pays on."
BAD_LOANS = ("gnpa", "nnpa")
# a loss is named as one and shows its size, so a larger figure is the weaker one ("good" is "down")
LOSSES = {"np": "Net loss", "pbt": "Loss before tax", "pbx": "Loss before tax, without one-off items", "npc": "Net loss without discontinued operations"}
BAD_LOAN_WATCH = "Bad loans (gross NPA) in the results filing."
LENDER_FIRST = (*BAD_LOANS, "nim", "casa")          # the ratios a lender's results are read by
MOST_POINTS = 3
VERDICT_WORDS = 45
UNKNOWN = "FinLit's figures don't show why"
JUMP = 25.0                     # revenue and operating profit this many points apart: one point, and a note to check in the filing
OUTLIER = 5                     # one quarter this many times the next largest flattens a chart
UP_IS_WEAKER = frozenset({"gnpa", "nnpa", "credit_cost", "stage2_pct", "ecl_pct", "expense_ratio", "combined_ratio", "attrition", "churn",
                          "cost_per_tonne", "material_cost_pct", "employee_cost_pct"})
UP_IS_STRONGER = frozenset({"casa", "nim", "pcr", "car", "cet1", "roa", "roe", "solvency", "persistency_13m", "persistency_61m", "vnb", "vnb_margin",
                            "ebitda_margin", "gross_margin", "volume", "volume_growth", "arpu", "subscribers", "order_book", "order_inflow", "presales",
                            "utilisation", "occupancy", "load_factor", "plf", "deal_wins", "cc_growth", "ebitda_per_tonne", "vol_total"})
NUMBERS = ("none", "one", "two", "three", "four", "five", "six", "seven", "eight")


# ------------------------------------------------------------------------------------------------ the quarter and what it is set against
def _at(rows: Dict[str, Any], key: str, i: Optional[int]) -> Optional[float]:
    vals = rows.get(key) or []
    return B._num(vals[i]) if i is not None and 0 <= i < len(vals) else None


def large(rows: Dict[str, Any], i: Optional[int]) -> List[Tuple[str, float]]:
    """The one-off items large in one period, one rule everywhere: a one-off item is held before tax, so it is set against the profit before tax;
    the profit of a business sold or separated is held after tax, so against the net profit."""
    out = []
    np = _at(rows, "net_profit", i)
    for key, base in (("exceptional_items", _at(rows, "profit_before_tax", i)), ("discontinued_profit", np)):
        v, b = _at(rows, key, i), base if base is not None else np
        if v and b is not None and abs(v) >= MATERIAL * abs(b):
            out.append((key, v))
    return out


_QTR = re.compile(r"\bq([1-4])(?:\s*[-,]?\s*(?:of\s+)?fy\s*'?(\d{4}|\d{2}))?\b", re.I)
_MONTH = re.compile(r"\b(mar(?:ch)?|june?|sept?(?:ember)?|dec(?:ember)?)\b(?:[ -]*(?:quarter\s*)?(?:of\s*)?((?:19|20)\d{2}))?", re.I)
_YEARLY = re.compile(r"\b(?:annual|yearly|full[- ]year|half[- ]year\w*|h[12]\b|nine months|9m\b|fy\s*'?\d{2,4}|last year's|previous quarter|quarter before last)", re.I)
_MONTH_NO = {"mar": 3, "jun": 6, "sep": 9, "dec": 12}


def asked_quarter(question: str) -> Any:
    """The quarter a question names: None (it names none: the newest), (month, year or None), or "other" for a period that is no single
    quarter this filler can answer (a full year, a half year). Pure."""
    q = question or ""
    m = max(_QTR.finditer(q), key=lambda g: (int(g[2] or 0) % 2000, int(g[1])), default=None)          # two quarters named: the later one is the answer's
    if m:
        month = {1: 6, 2: 9, 3: 12, 4: 3}[int(m.group(1))]
        fy = int(m.group(2)) if m.group(2) else None
        fy = fy + 2000 if fy is not None and fy < 100 else fy
        return month, (None if fy is None else fy if month == 3 else fy - 1)
    m = _MONTH.search(q)
    if m and not _YEARLY.search(q):
        return _MONTH_NO[m.group(1)[:3].lower()], int(m.group(2)) if m.group(2) else None
    return "other" if _YEARLY.search(q) else None


def quarter_of(fin: Any, asked: Any = None, symbol: str = "") -> Optional[Dict[str, Any]]:
    """The newest quarter with a revenue or a net profit, and the quarter it is set against: the same one a year earlier, else the one just
    before, else none. `symbol`: the company, for the quarters before a split (answersplit). `asked` (asked_quarter) picks the quarter the question names. None when that quarter is not held."""
    q = ((fin or {}).get("quarterly") or {}).get("pl") if isinstance(fin, dict) else None
    if not isinstance(q, dict):
        return None
    periods, ends, rows = q.get("periods") or [], q.get("periodEnds") or [], q.get("rows") or {}
    held = [i for i in range(min(len(periods), len(ends))) if ends[i] and (_at(rows, "revenue", i) is not None or _at(rows, "net_profit", i) is not None)]
    if asked == "other":
        return None
    if asked is not None:
        month, year = asked
        held = held[:next((n + 1 for n in range(len(held) - 1, -1, -1) if int(str(ends[held[n]])[5:7]) == month
                           and year in (None, int(str(ends[held[n]])[:4]))), 0)]
    if not held:
        return None
    i = held[-1]
    own = answersplit.own_from(symbol or (fin.get("meta") or {}).get("symbol"))
    whole = next((k for k in range(len(ends)) if str(ends[k])[:10] >= own), 0) if own and str(ends[i])[:10] >= own else 0
    if whole:                                              # the quarters before the split still hold what left: none of them is a base, or a bar
        periods, ends, rows = periods[whole:], ends[whole:], {k: v[whole:] if isinstance(v, list) else v for k, v in rows.items()}
        i, held = i - whole, [k - whole for k in held if k >= whole]
    gaps = {B._gap(ends[i], ends[k]): k for k in held[:-1]}
    against = "year" if 12 in gaps else "quarter" if 3 in gaps else None
    return {"periods": periods, "ends": ends, "rows": rows, "i": i, "j": gaps[12] if against == "year" else gaps.get(3), "against": against, "before": gaps.get(3), "cut": bool(whole) and against != "year", "own": bool(whole),
            "basis": str((fin.get("meta") or {}).get("statement") or "consolidated")}


class _Doc:
    """The cells and sources of a document as they are gathered; a source is listed once and only when a figure uses it."""

    def __init__(self, symbol: str = "") -> None:
        self.symbol = symbol
        self.cells: Dict[str, Any] = {}
        self.sources: List[Dict[str, Any]] = []
        self.told = ""                                     # the source of the report's sentence carried last

    def source(self, name: str, words: str = "", **more: Any) -> str:
        """The source's id. `words`: what was read there, so that a block that tells it is given this source though it holds none of its figures."""
        item = {"name": name, **{k: v for k, v in more.items() if v}}
        for s in self.sources:
            if {k: v for k, v in s.items() if k != "id"} == item:
                s.words += (words,) if words and words not in s.words else ()                                        # type: ignore[attr-defined]
                return s["id"]
        self.sources.append(D.Source({"id": f"s{len(self.sources) + 1}", **item}))
        self.sources[-1].words = (words,) if words else ()                                                          # type: ignore[attr-defined]
        return self.sources[-1]["id"]

    def put(self, cid: str, c: Optional[Dict[str, Any]]) -> Optional[str]:
        if c is None:
            return None
        self.cells[cid] = c
        return cid


# ------------------------------------------------------------------------------------------------ the lines of the quarter
FIELDS = (("rev", "revenue"), ("oi", "other_income"), ("inc", "total_income"), ("exp", "expenses"), ("op", "operating_profit"), ("fin", "finance_costs"),
          ("dep", "depreciation"), ("exc", "exceptional_items"), ("disc", "discontinued_profit"), ("pbt", "profit_before_tax"), ("tax", "tax"),
          ("np", "net_profit"), ("npc", "net_profit_continuing"), ("eps", "eps"), ("debt", "borrowings"), ("fcf", "free_cash_flow"))
PROFITS = frozenset({"op", "nii", "pbt", "pbx", "np", "npc", "eps"})        # below zero these read as a loss
WIDE = 0.1                      # from this share of the net profit up, what stands between it and profit less tax is shown and named
SHARE = " (shareholders' share)"
SHARES = "Net profit is the shareholders' share"
WHEN = {"then": "a year earlier", "prev": "in the quarter before"}


class _Lines:
    """The figures of the quarter and of the two it is set against, made into cells only when something names them."""

    def __init__(self, d: _Doc, q: Dict[str, Any], kind: str, src: str) -> None:
        self.insures = False                               # a bank whose group holds an insurer: its costs then hold payouts to policyholders too
        self.d, self.q, self.kind, self.src = d, q, kind, src
        self.basis = q["basis"] if q["basis"] in D.BASES else None
        self.at = {"now": q["i"], "then": q["j"] if q["against"] == "year" else None, "prev": q["before"]}
        self.main = "then" if q["against"] == "year" else "prev" if q["before"] is not None else None
        self.vs = WHEN.get(self.main or "", "")
        self.duty = companywords.counted(d.symbol)         # a duty that came into its reported sales, and since when
        self.wide = False                                  # the net profit is far from profit less tax (share)
        self.span = "quarter"                                                     # or "year": answerabout.py reads years with the same lines
        lender = kind in ("bank", "nbfc")
        self.names = {"rev": "Interest earned" if kind == "bank" else "Revenue", "oi": "Other income", "inc": "Total income", "exp": "Total expenses",
                      "op": "Operating profit (after interest)" if lender else "Operating profit", "opm": "Operating margin", "npm": "Net profit margin", "fin": "Interest paid",
                      "nii": "Net interest income" if kind == "bank" else "Revenue less interest paid", "dep": "Depreciation", "oth": "All other costs", "exc": "Exceptional items, before tax",
                      "disc": "Discontinued operations, after tax", "pbt": "Profit before tax", "pbx": "Profit before tax, without one-off items", "tax": "Tax",
                      "min": "Minority holders' share and associates", "np": "Net profit", "npc": "Net profit without discontinued operations", "eps": "Earnings per share", "debt": "Borrowings", "fcf": "Free cash flow"}

    def share(self) -> bool:
        """Names the net profit as the shareholders' share, and says whether it is far from profit less tax: consolidated accounts take out what
        other owners of group companies earned and add the group's part of its associates' profit (the coordinator, 27 Dec 2026)."""
        ends = [w for w in ("now", self.main or "then") if self.at.get(w) is not None]
        self.wide = self.basis == "consolidated" and bool(ends) and all(self.v("min", w) is not None for w in ends) and \
            any(abs(self.v("min", w) or 0) >= WIDE * abs(self.v("np", w) or 0) and abs(self.v("min", w) or 0) >= 1 for w in ends)
        if self.wide:
            self.names["np"] = f"Net profit{SHARE}"
        return self.wide

    def period(self, when: str) -> str:
        i = self.at[when]
        return self.q["periods"][i] if i is not None else ""

    def line(self, key: str, i: int) -> Optional[float]:
        """A line at one position of the series."""
        a, b = (_at(self.q["rows"], f, i) for f in ("revenue", "finance_costs"))
        return (a - b if a is not None and b is not None else None) if key == "nii" else _at(self.q["rows"], dict(FIELDS)[key], i)

    def v(self, key: str, when: str = "now") -> Optional[float]:
        i = self.at[when]
        if key == "nii":
            a, b = self.v("rev", when), self.v("fin", when)
            return round(a - b, 2) if a is not None and b is not None else None
        if key == "oth":
            a, b = self.v("exp", when), self.v("fin", when)
            return round(a - b, 2) if a is not None and b is not None else None
        if key == "below":
            a, b = self.v("fin", when), self.v("dep", when)
            return round(a + b, 2) if a is not None and b is not None else None
        if key == "pat":
            a, b = self.v("pbt", when), self.v("tax", when)
            return round(a - b, 2) if a is not None and b is not None else None
        if key == "min":                                   # what stands between profit less tax and the net profit
            a, b = self.v("np", when), self.v("pat", when)
            return round(a - b - (self.v("disc", when) or 0), 2) if a is not None and b is not None else None
        if key == "pbx":
            a, b = self.v("pbt", when), self.v("exc", when)
            return round(a - (b or 0), 2) if a is not None else None
        if key in ("opm", "npm", "taxs", "ois", "fins", "cov"):
            top, bottom = {"cov": ("op", "below"), "opm": ("op", "rev"), "npm": ("np", "rev"), "taxs": ("tax", "pbt"), "ois": ("oi", "pbt"), "fins": ("fin", "op")}[key]
            a, b = self.v(top, when), self.v(bottom, when)
            return round(a / b * 100, 1) if a is not None and b is not None and a > 0 and b > 0 else None
        return _at(self.q["rows"], dict(FIELDS)[key], i)

    def c(self, key: str, when: str = "now") -> str:
        """The reference "{key.when}", its cell (and the cells it is worked out from) made on the way."""
        cid = f"{key}.{when}"
        if cid not in self.d.cells:
            ways = {"nii": ("difference", "interest earned less interest paid" if self.kind == "bank" else "revenue less interest paid", ("rev", "fin"), "inr_cr"),
                    "pbx": ("difference", "profit before tax less the exceptional items", ("pbt", "exc"), "inr_cr"),
                    "pat": ("difference", "profit before tax less tax", ("pbt", "tax"), "inr_cr"),
                    "min": ("rest", "net profit less the profit after tax" + (" and the discontinued operations" if self.v("disc", when) else ""), ("np", "pat", *(("disc",) if self.v("disc", when) else ())), "inr_cr"),
                    "oth": ("difference", "total expenses less interest paid", ("exp", "fin"), "inr_cr"),
                    "below": ("sum", "interest plus depreciation", ("fin", "dep"), "inr_cr"),
                    "cov": ("share", "operating profit as a share of interest plus depreciation", ("op", "below"), "pct"),
                    "opm": ("share", "operating profit as a share of revenue", ("op", "rev"), "pct"),
                    "npm": ("share", "net profit as a share of revenue", ("np", "rev"), "pct"),
                    "taxs": ("share", "tax as a share of profit before tax", ("tax", "pbt"), "pct"),
                    "ois": ("share", "other income as a share of profit before tax", ("oi", "pbt"), "pct"),
                    "fins": ("share", "interest as a share of operating profit", ("fin", "op"), "pct")}
            if key in ways:
                op, formula, parts, unit = ways[key]
                for p in parts:
                    self.c(p, when)
                self.d.cells[cid] = D.derive(op, formula, [f"{p}.{when}" for p in parts], self.d.cells, unit, self.period(when), loss=key in PROFITS)
            else:
                v = self.v(key, when)
                self.d.cells[cid] = D.cell(v if v is not None else 0.0, "inr" if key == "eps" else "inr_cr", self.period(when), self.src, self.basis, loss=key in PROFITS)
        return "{" + cid + "}"

    def pct(self, key: str, when: Optional[str] = None) -> Optional[float]:
        """The change in percent, only between two positive figures."""
        when = when or self.main or "then"
        a, b = self.v(key), self.v(key, when)
        if a is None or b is None or a <= 0 or b <= 0 or (self.span == "quarter" and a / b >= D.FAR):          # from next to nothing, a percent says nothing
            return None
        return (a / b - 1) * 100

    def more(self, key: str) -> str:
        """The cell id of a line's change as an amount, where the percent says little."""
        cid = f"{key}.more"
        now, then = self.c(key)[1:-1], self.c(key, "then")[1:-1]
        self.d.cells.setdefault(cid, D.derive("difference", "the later amount less the earlier one", [now, then], self.d.cells, "inr_cr", f"{self.period('now')} against {self.period('then')}", signed=True))
        return cid

    def chg(self, key: str, when: Optional[str] = None) -> Optional[str]:
        """The cell id of a line's signed change, or None when there is nothing to set it against."""
        when = when or self.main
        if when is None or self.v(key) is None or self.v(key, when) is None:
            return None
        cid = f"{key}.chg" if when == self.main else f"{key}.qchg"
        if cid not in self.d.cells:
            now, then = self.c(key)[1:-1], self.c(key, when)[1:-1]
            span = f"{self.period('now')} against {self.period(when)}"
            if key in ("opm", "npm", "taxs", "ois", "fins"):
                self.d.cells[cid] = D.derive("difference", f"this {self.span}'s share less the other {self.span}'s", [now, then], self.d.cells, "pp", span, signed=True)
            elif self.pct(key, when) is not None:
                self.d.cells[cid] = D.derive("growth", "the change in percent", [now, then], self.d.cells, "pct", span, signed=True)
            elif key == "eps":
                a, b = self.v(key) or 0.0, self.v(key, when) or 0.0
                self.d.cells[cid] = D.cell("loss wider" if a < b < 0 else "loss narrower" if b < a < 0 else "loss, from a profit" if a < 0 < b else
                                           "profit, from a loss" if b < 0 < a else "no change", "text", span, self.src, self.basis)
            else:
                self.d.cells[cid] = D.derive("change", f"the change between the two {self.span}s", [now, then], self.d.cells, "text", span)
        return cid

    def by(self, key: str, when: Optional[str] = None) -> str:
        """The size of a line's change, for a sentence: "rose {rev.by}" reads "rose 5.6%"."""
        cid = str(self.chg(key, when))
        size = cid.replace("qchg", "qby").replace("chg", "by")
        if size not in self.d.cells:
            c = self.d.cells[cid]
            self.d.cells[size] = D.derive("size", "the size of the change", [cid], self.d.cells, c["unit"], c["period"])
        return "{" + size + "}"

    def size(self, key: str, when: str = "now") -> str:
        """An amount without its sign, where the words beside it already say loss or charge."""
        cid = f"{key}.size{when}"
        if cid not in self.d.cells:
            self.d.cells[cid] = D.derive("size", "the size of the amount", [self.c(key, when)[1:-1]], self.d.cells, "inr_cr", self.period(when))
        return "{" + cid + "}"

    def held(self, when: str) -> str:
        """", which held a one-off gain of Rs x": said beside a quarter whose result a one-off item bent, or ''."""
        v = self.v("exc", when)
        if not v or abs(v) < MATERIAL * abs(self.v("pbt", when) or 1):
            return ""
        return f", which held a one-off {'gain' if v > 0 else 'charge'} of {self.size('exc', when)}"

    def know(self, doc: "_Doc", words: Any) -> None:
        """What FinLit's reports say was inside other income in a quarter: a gain on an investment, which the results lines do not name."""
        self.reports, self.gains = doc, companywords.gains(words)

    def after_duty(self, words: Any) -> None:
        """Puts what the company gave as its sales after the duty, for the results answer's own row and watch line."""
        got = companywords.net_revenue(words, self.q["ends"][self.q["i"]]) if self.duty[0] else None
        if got:                                            # sales after the duty, as the company gave them: the line that is like for like
            src, p = companywords.sourced(self.d, got[2]), self.period("now")
            self.d.put("net.now", D.cell(got[0], "inr_cr", p, src))
            if got[1] is not None:
                self.d.put("net.chg", D.cell(got[1], "pct", f"{p} against a year earlier", src, signed=True))
                self.d.put("net.by", D.derive("size", "the size of the change", ["net.chg"], self.d.cells, "pct", f"{p} against a year earlier"))

    def taxed(self, when: Optional[str] = None) -> str:
        """"1 Feb 2026", when a duty came into the reported sales between that quarter and this one: sales and margin are then not like for like."""
        when = when or self.main
        i = self.at.get(when or "")
        return self.duty[1] if self.duty[0] and i is not None and str(self.q["ends"][i])[:10] < self.duty[0] <= str(self.q["ends"][self.q["i"]])[:10] else ""

    def gain(self, when: str) -> str:
        """"a fair-value gain", held in that quarter's other income by a report of FinLit's, or ''."""
        i = self.at.get(when)
        got = getattr(self, "gains", {}).get(companywords.quarter_name(self.q["ends"][i])) if i is not None and self.span == "quarter" else None
        if not got:
            return ""
        companywords.sourced(self.reports, {**got[1], "text": f"which held {got[0]}"})
        return got[0]

    def low(self, key: str) -> str:
        """The line's name inside a sentence."""
        n = self.names[key].split(" (")[0].split(",")[0]
        return n[0].lower() + n[1:]


# ------------------------------------------------------------------------------------------------ findings
@dataclass
class Finding:
    good: bool                  # which side it belongs to
    effect: float               # its size against profit, in Rs crore: the order in which findings are told
    text: str                   # the point: what was found, then its two figures
    short: str                  # the same in a clause, for the verdict
    watch: str = ""             # what the next results will show about it
    ask: str = ""               # a next question the Glossary answers
    first: bool = False         # always told
    about: str = ""             # what it compares
    flips: bool = False         # a one-off turned the direction of the result
    late: bool = False          # against the quarter before, when the main comparison is a year earlier
    why: str = ""               # why that matters, with this quarter's figure
    row: str = ""               # the industry measure it is about ("gnpa")


def _moved(p: float) -> str:
    return "rose" if p > 0 else "fell"


def _pair(x: _Lines, a: str, b: str, when: str) -> str:
    """"Total expenses rose 9.6% and total income rose 9.1%": two lines' changes side by side."""
    pa, pb = x.pct(a, when) or 0.0, x.pct(b, when) or 0.0
    name = x.names[a].split(" (")[0]
    return f"{name} {_moved(pa)} {x.by(a, when)}, while {x.low(b)} {_moved(pb)} {x.by(b, when)}"


def findings(x: _Lines, when: str) -> List[Finding]:
    """Every comparison of two held lines that says something, against one earlier quarter (`when`: "then" a year earlier, "prev" the quarter
    before). The thresholds only keep out differences that round to nothing."""
    out: List[Finding] = []
    tail = f" {WHEN[when]}"
    since = "" if when == x.main else " on the quarter before"
    v, pct = x.v, lambda k: x.pct(k, when)               # noqa: E731
    pbt, then = v("pbt"), lambda k: v(k, when)           # noqa: E731
    lender = x.kind in ("bank", "nbfc")
    rev, op, inc, exp = pct("rev"), pct("op"), pct("inc"), pct("exp")

    since_ = x.taxed(when) if not lender else ""
    jump = not since_ and not lender and rev is not None and op is not None and abs(rev - op) >= JUMP
    if since_ and op is not None and rev is not None and round(op, 1):          # what is counted in the sales changed: the margin says nothing about the business
        out.append(Finding(op > 0, abs((v("op") or 0) - (then("op") or 0)), f"{f'Sales {_moved(rev)} but operating' if rev * op < 0 else 'Operating'} profit {_moved(op)}. It {_moved(op)} {x.by('op', when)}{since}; sales, {'up' if rev > 0 else 'down'} {x.by('rev', when)}, "
                           f"count a duty from {since_}; {UNKNOWN}.", f"operating profit {_moved(op)} {x.by('op', when)}",
                           NET_WATCH, "What is operating margin?", about="margin"))
    elif jump:
        up = (op or 0) > (rev or 0)
        turned = (rev or 0) * (op or 0) < 0
        head = f"Sales {_moved(rev or 0)} but operating profit {_moved(op or 0)}" if turned else (f"Operating profit grew far {'faster' if up else 'more slowly'} than sales" if min(rev or 0, op or 0) > 0 else f"Operating profit {'held up better' if up else 'fell far more'} than sales")
        size = lambda k, p: f"{x.by(k, when)} {'higher' if (p or 0) > 0 else 'lower'}"          # noqa: E731
        out.append(Finding(up, abs((v("op") or 0) - (then("op") or 0)), f"{head}. Sales were {size('rev', rev)} and operating profit {size('op', op)}{since}; " + UNKNOWN + ".",
                           f"sales {_moved(rev or 0)} {x.by('rev', when)} {'but' if turned else 'and'} operating profit {_moved(op or 0)} {x.by('op', when)}",
                           f"Whether the operating margin stays at the {x.period('now')} quarter's {x.c('opm')}." if up and v("opm") is not None else "Whether the operating margin stays this high." if up else "Whether the operating margin recovers.", "What is operating margin?", about="margin"))
    elif not lender and rev is not None and op is not None and abs(op - rev) >= 0.5:
        up = op > rev
        out.append(Finding(up, abs(op - rev) / 100 * abs(then("op") or 0),
                           f"{'More' if up else 'Less'} of each rupee of sales was kept. {_pair(x, 'op', 'rev', when)}{since}.",
                           f"{'more' if up else 'less'} of each rupee of sales was kept: {x.c('opm')}, against {x.c('opm', when)}{tail if when != "then" else ''}" if v("opm") is not None and v("opm", when) is not None
                           else f"{'more' if up else 'less'} of each rupee of sales was kept",
                           "Whether operating profit keeps growing faster than sales." if up else "Whether operating profit catches up with sales.", "What is operating margin?", about="margin"))
    elif not lender and rev is not None and op is not None and min(rev, op) > 0:
        out.append(Finding(True, abs((v("op") or 0) - (then("op") or 0)), f"Sales and operating profit grew together. {_pair(x, 'rev', 'op', when)}{since}.",
                           "sales and operating profit both grew", "Whether operating profit keeps pace with sales.", "What is operating margin?", about="margin"))
    if not jump and inc is not None and exp is not None and abs(exp - inc) >= 0.3 and (lender or op is None or rev is None):
        up = inc > exp
        out.append(Finding(up, abs(exp - inc) / 100 * abs(then("exp") or 0),
                           f"{'Income outran costs' if up else 'Costs outran income'}. {_pair(x, 'exp', 'inc', when)}{since}.",
                           f"{'income grew faster than costs' if up else 'costs grew faster than income'}" if min(inc, exp) > 0 else
                           ("income held up better than costs" if up else "costs held up more than income"),
                           "Whether income keeps growing faster than expenses." if up else "Whether expenses keep growing faster than income.", about="costs"))
    nii, oi = pct("nii"), pct("oi")
    if lender and nii is not None and (x.kind == "nbfc" or oi is not None):
        other = "oi" if x.kind == "bank" else "fin"
        p = pct(other)
        if p is not None and abs(nii - p) >= 0.5:
            up = nii > 0                                   # against the bank's profit, not its other income: more of either is no fault of the other
            if x.kind == "bank":
                out.append(Finding(up, abs((v("nii") or 0) - (then("nii") or 0)),
                                   (f"The bank's core income grew{', faster than its profit' if (pct('np') or 0) > 0 and nii > (pct('np') or 0) else ''}. " if up else "The bank's core income fell. ")
                                   + (_pair(x, "nii", "np", when) if pct("np") is not None else f"Net interest income {_moved(nii)} {x.by('nii', when)}") + since + ".",
                                   "net interest income grew" if up else "net interest income fell",
                                   "Whether net interest income keeps growing faster than expenses.", "What is net interest income?"))
            elif rev is not None and abs(p - rev) >= 0.3:
                up = rev > p
                out.append(Finding(up, abs(p - rev) / 100 * abs(then("fin") or 0), f"{'Revenue outran interest' if up else 'Interest outran revenue'}. "
                                   f"{_pair(x, 'fin', 'rev', when)}{since}.", f"{'revenue grew faster than the interest paid' if up else 'the interest paid grew faster than revenue'}",
                                   "Whether revenue keeps growing faster than interest paid." if up else "Whether interest paid keeps growing faster than revenue.",
                                   "What is net interest income?", about="interest cost"))
    a, b = v("taxs"), v("taxs", when)
    if a is not None and b is not None and abs(a - b) >= 0.5 and pbt:
        out.append(Finding(a < b, abs(a - b) / 100 * pbt, f"Tax took {'less' if a < b else 'more'}. It was {x.c('taxs')} of profit before tax, against {x.c('taxs', when)}{tail}{x.held(when)}.",
                           f"tax took a {'smaller' if a < b else 'larger'} share of profit", "Tax as a share of profit before tax.", "What is the effective tax rate?", about="tax"))
    a, b = v("ois"), v("ois", when)
    drop = (then("oi") or 0) - (v("oi") or 0)
    fell = (then("pbt") or 0) - (pbt or 0)
    if not lender and oi is not None and op is not None and drop > 0 and fell > 0 and drop >= 0.2 * fell and oi < op:
        out.append(Finding(False, drop, f"Less came from other income. It was {x.c('oi')}, {x.by('oi', when)} less than {'a year earlier' if when == 'then' else 'the quarter before'}{f', which held {x.gain(when)}' if x.gain(when) else ''}.", "other income fell",
                           f"How much other income is left without {x.gain(when).split(' ', 1)[1]}s." if x.gain(when) else "How much of the profit comes from other income.", "What is other income?", about="other income"))
    elif not lender and a is not None and b is not None and max(a, b) >= 20 and abs(a - b) >= 3 and pbt:
        out.append(Finding(False, abs(a - b) / 100 * pbt, f"Without other income it would have made a loss before tax. That income was {x.c('oi')}, more than the whole {x.c('pbt')} of profit before tax{x.held(when)}.",
                           "without other income it would have made a loss", "How much of the profit comes from other income.", "What is other income?", about="other income") if a > 100 else
                   Finding(a < b, abs(a - b) / 100 * pbt, f"Profit leaned {'less' if a < b else 'more'} on other income. That income was {x.c('ois')} of profit before tax, "
                           f"against {x.c('ois', when)}{tail}{x.held(when)}{f'. It includes {x.gain(chr(110) + "ow")}' if x.gain('now') else ''}.", f"profit leaned {'less' if a < b else 'more'} on other income",
                           f"How much other income is left without {x.gain('now').split(' ', 1)[1]}s." if x.gain("now") else "How much of the profit comes from other income.",
                           "What is other income?", about="other income"))
    opn, below = v("op"), (v("fin") or 0) + (v("dep") or 0)
    if not lender and opn is not None and 0 < opn < below and v("fin") is not None and v("dep") is not None:
        out.append(Finding(False, below - opn, f"Operating profit did not cover interest and depreciation. It was {x.c('op')}, against {x.c('fin')} of interest and {x.c('dep')} of depreciation.",
                           "operating profit did not cover interest and depreciation", "Whether operating profit gets closer to covering interest and depreciation.",
                           "What is the interest coverage ratio?", about="cover"))
    else:
        a, b = v("fins"), v("fins", when)
        if not lender and a is not None and b is not None and a >= 10 and abs(a - b) >= 1:
            out.append(Finding(a < b, abs(a - b) / 100 * (opn or 0), f"Interest took {'less' if a < b else 'more'} of operating profit. It was {x.c('fins')}, against {x.c('fins', when)}{tail}.",
                               f"interest took {'less' if a < b else 'more'} of operating profit", "Interest as a share of operating profit.", "What is the interest coverage ratio?", about="interest"))
        dep = pct("dep")
        if not lender and dep is not None and op is not None and dep - op >= 5 and abs((v("dep") or 0) - (then("dep") or 0)) >= 0.02 * abs(pbt or 1):
            out.append(Finding(False, abs((v("dep") or 0) - (then("dep") or 0)), f"Depreciation grew faster than operating profit. {_pair(x, 'dep', 'op', when)}{since}." if op > 0 else
                               f"Depreciation, the yearly cost of plants and machines, rose. It was {x.c('dep')}, {x.by('dep', when)} more than {'a year earlier' if when == 'then' else 'the quarter before'}.",
                               "depreciation grew faster than operating profit" if op > 0 else "depreciation rose", "Whether depreciation keeps growing faster than operating profit." if op > 0 else "Whether depreciation keeps rising.", about="depreciation"))
    if v("exc") or then("exc"):
        a, b, c = v("pbx"), then("pbx"), then("pbt")
        if None not in (a, b, c, pbt) and a != b:
            good = a > b                                                                         # type: ignore[operator]
            flips = (a > b) != (pbt > c)                                                          # type: ignore[operator]
            if pbt > 0 and c > 0 and a > 0 and b > 0:                                             # type: ignore[operator]
                body = f"Profit before tax {_moved(pct('pbx') or 0)} {x.by('pbx', when)} without them and {_moved(pct('pbt') or 0)} {x.by('pbt', when)} with them"
                short = f"before one-off items, profit before tax {_moved(pct('pbx') or 0)} {x.by('pbx', when)}"
                head = f"profit before tax {_moved(pct('pbx') or 0)}"
            else:
                def was(k: str, w: str) -> str:
                    return f"{'a ' if (v(k, w) or 0) < 0 else 'a profit of '}{x.c(k, w)}"
                head = (f"there was a {'profit' if a > 0 else 'loss'}" if (a > 0) != (b > 0) else                                                   # type: ignore[operator]
                        f"the {'loss' if a < 0 else 'profit'} {'narrowed' if good and a < 0 else 'widened' if a < 0 else 'rose' if good else 'fell'}")    # type: ignore[operator]
                body = f"Before tax it was {was('pbx', 'now')}, against {was('pbx', when)}{tail}; with them it was {was('pbt', 'now')}"
                short = f"before one-off items {head}" + (" before tax" if "there was" in head else "")
            text = f"Before one-off items, {head}. {body}."
            size = abs((v("exc") or 0) - (then("exc") or 0))
            out.append(Finding(good, size, text, short, "Whether the next results bring another one-off item.", "What are exceptional items?", first=size >= MATERIAL * abs(a or 1), about="one-off", flips=flips))
    e, n = pct("eps"), pct("npc") if v("npc") is not None else pct("np")
    if e is not None and n is not None and abs(e - n) >= 2 and not v("disc") and not then("disc"):
        out.append(Finding(e > n, abs(e - n) / 100 * abs(v("np") or 0), f"Profit for each share {'outran' if e > n else 'lagged'} the total. "
                           f"{_pair(x, 'eps', 'npc' if v('npc') is not None else 'np', when)}{since}.",
                           f"profit for each share {'outran' if e > n else 'lagged'} the total", "Whether the number of shares keeps changing, since profit for each share turns on it.", "What is earnings per share?"))
    if any(f.about == "costs" and not f.good for f in out):           # expenses outran income: whether net interest income outruns them is the same question
        for f in out:
            if f.watch.startswith("Whether net interest income keeps"):
                f.watch = ""
    for f in out:
        f.why = _why(x, f, when)
    if when != x.main:              # the same comparison against another quarter says so, in the point and in the clause
        for f in out:
            head, _, rest = f.text.partition(". ")
            than = " than in the quarter before" if re.search(r"\b(?:more|less)\b", head, re.I) else " on the quarter before"
            f.text, f.late = f"{head}{than}. {rest.replace(since, '')}", True
            f.short += "" if f.short.endswith("the quarter before") else than
    return out


def _why(x: _Lines, f: Finding, when: str) -> str:
    """Why a thing to watch matters, in a few words with this quarter's own figure; '' when there is none to give."""
    if f.watch == NET_WATCH:
        if "net.now" not in x.d.cells:
            return ""
        chg = x.d.cells.get("net.chg")
        return "It was {net.now} this quarter" + (f", {'up' if chg['value'] > 0 else 'down'} {{net.by}} on a year earlier" if chg and chg["value"] else "") + "."
    vs = WHEN[when]
    if f.about == "margin" and x.v("opm") is not None and x.v("opm", when) is not None:
        if round(x.v("opm") or 0, 1) == round(x.v("opm", when) or 0, 1):
            return f"The operating margin was {x.c('opm')}, the same as {vs}."
        return f"The operating margin was {x.c('opm')}, against {x.c('opm', when)} {vs}."
    if f.about == "costs":
        return f"Expenses {_moved(x.pct('exp', when) or 0)} {x.by('exp', when)} and income {_moved(x.pct('inc', when) or 0)} {x.by('inc', when)}."
    if f.about == "tax":
        return f"Tax took {x.c('taxs')} of the profit this quarter."
    if f.about == "other income" and x.v("ois") is not None:
        return f"It made up {x.c('ois')} of profit before tax this quarter."
    if f.about == "interest cost":
        return f"It {_moved(x.pct('fin', when) or 0)} {x.by('fin', when)} and revenue {_moved(x.pct('rev', when) or 0)} {x.by('rev', when)}."
    if f.about == "cover":
        return f"It covered {x.c('cov')} of them this quarter."
    if f.about == "interest" and x.v("fins") is not None:
        return f"Interest took {x.c('fins')} of operating profit this quarter."
    if f.about == "one-off" and x.v("exc"):
        return f"This quarter's came to {x.size('exc')}, before tax."
    if f.about == "depreciation":
        return f"It {_moved(x.pct('dep', when) or 0)} {x.by('dep', when)}."
    return ""


def _both_counts(x: _Lines) -> List[Finding]:
    """The profit against both earlier quarters at once."""
    k = "npc" if x.v("npc") is not None and any(x.v("npc", w) != x.v("np", w) for w in ("now", "then", "prev")) else "np"
    now, year, before = x.v(k), x.v(k, "then"), x.v(k, "prev")
    if now is None or year is None or before is None or now in (year, before):
        return []
    up_y, up_q = now > year, now > before
    q = x.period("prev")
    word = "profit"
    if now > 0 and year > 0 and before > 0:
        body = f"It was {x.by(k)} {'higher' if up_y else 'lower'} than a year earlier and {x.by(k, 'prev')} {'higher' if up_q else 'lower'} than in the {q} quarter{x.held('prev') if k != 'npc' else ''}"
    else:
        word = "loss" if now < 0 else "profit"
        body = f"It was {'a ' if now < 0 else ''}{x.c(k)}, against {'a ' if year < 0 else 'a profit of ' if now < 0 else ''}{x.c(k, 'then')} a year earlier{x.held('then')}{',' if x.held('then') else ''} and {'a ' if before < 0 else 'a profit of ' if now < 0 else ''}{x.c(k, 'prev')} in the {q} quarter{x.held('prev')}"
    if up_y == up_q:
        head = ("Profit rose on the year and on the quarter" if up_y else "Profit fell on the year and on the quarter") if word == "profit" else ("The loss narrowed on the year and on the quarter" if up_y else "The loss widened on the year and on the quarter")
        if word == "loss" and (year > 0 or before > 0):
            head = "The result was weaker than in both earlier quarters"
        good = up_y
        short = head[0].lower() + head[1:]
    else:
        good = up_q
        head = f"Better than a year earlier, weaker than the {q} quarter" if up_y else f"Weaker than a year earlier, better than the {q} quarter"
        short = f"{'without discontinued operations ' if k == 'npc' else ''}it was {'better' if up_q else 'weaker'} than in the {q} quarter"
    if k == "npc":
        body = "Without discontinued operations, " + body[0].lower() + body[1:]
    return [Finding(good, 0.0, f"{head}. {body}.", short, "Whether profit grows on the quarter as well as on the year." if up_y != up_q else "", "")]


# what a lender's ratio going up, or down, means for it
MEASURE_SO = {"gnpa": ("a larger share of its loans has stopped being repaid", "a smaller share of its loans is not being repaid"),
              "nnpa": ("more of its bad loans is not yet provided for", "less of its bad loans is not yet provided for"),
              "nim": ("it kept more of each rupee it lent", "it kept less of each rupee it lent"),
              "casa": ("more of its deposits are the low-cost kind", "fewer of its deposits are the low-cost kind")}
VOLUME = re.compile(r"\b(?:volumes?|units?|sold|vehicles|subscribers|customers|passengers|arpu|same[- ]store|stores|tonnes|orders?)\b", re.I)


def _measure_findings(x: _Lines, rows: Sequence[Dict[str, Any]]) -> List[Finding]:
    """An industry measure that moved, beside the income it bears on."""
    out: List[Finding] = []
    base = "nii" if x.v("nii") is not None and x.kind in ("bank", "nbfc") else "rev"
    p = x.pct(base)
    for r in rows:
        c = x.d.cells.get(f"{r['key']}.chg")
        if r["better"] is None or c is None or p is None or c["unit"] not in ("pp2", "pct"):
            continue
        size = f"{r['key']}.by"
        x.d.cells[size] = D.derive("size", "the size of the change", [f"{r['key']}.chg"], x.d.cells, c["unit"], c["period"])
        name, up = r["label"], c["value"] > 0
        low = name if name[:2].isupper() else name[0].lower() + name[1:]
        so = MEASURE_SO.get(r["key"], ("", ""))[0 if up else 1]
        verb = "rose" if up else "fell"
        by = f"by {{{size}}}" if c["unit"] == "pct2" or c["unit"] == "pp2" else f"{{{size}}}"
        out.append(Finding(r["better"], (4 if r["key"] in BAD_LOANS else 0.04) * abs(x.v("pbt") or x.v("np") or 0),
                           f"{name} {verb}{f': {so}' if so else ''}. It {verb} {by} to {{{r['key']}.now}}, while {x.low(base)} {_moved(p)} {x.by(base)}.",
                           f"{low} {verb} {by} to {{{r['key']}.now}}" + (f": {so}" if so else ""), f"{name} in the next results.", "", why=f"It stood at {{{r['key']}.now}} this quarter.", about="measure", row=r["key"]))
    return out


# ------------------------------------------------------------------------------------------------ what moved the profit
REST_MOST = 0.1                 # the most of a lender's change that may stay unsplit
PARTS = {"company": (("op", 1), ("oi", 1), ("fin", -1), ("dep", -1), ("exc", 1)), "bank": (("nii", 1), ("oi", 1), ("oth", -1), ("exc", 1)),
         "nbfc": (("nii", 1), ("oi", 1), ("oth", -1), ("exc", 1))}


def bridge(x: _Lines) -> Optional[Tuple[Dict[str, Any], str]]:
    """How many rupees each line added to the change in profit before tax or took from it, and the sentence on the largest. Arithmetic, not a
    cause. None when a part is not held or the parts do not add up to the change as filed. Where the net profit is far from profit less tax
    (_Lines.share) the parts go on to it, through the tax and the minority holders' share, each its own bar."""
    main = x.main
    end, line_ = ("np", "net profit") if x.wide else ("pbt", "profit before tax")
    if main is None or x.v("pbt") is None or x.v("pbt", main) is None:
        return None
    parts = []
    for k, sign in (*PARTS[x.kind], *((("tax", -1), ("disc", 1), ("min", 1)) if x.wide else ())):
        a, b = x.v(k), x.v(k, main)
        if a is None and b is None and k in ("exc", "dep", "oi", "disc"):
            continue
        if (a is None or b is None) and k not in ("exc", "disc"):
            return None
        parts.append((k, sign, round(sign * ((a or 0) - (b or 0)), 2)))
    total = round((x.v(end) or 0) - (x.v(end, main) or 0), 2)
    if not total or len(parts) < 2:
        return None
    rest = round(total - sum(p for *_, p in parts), 2)
    if abs(rest) > D.BRIDGE_GAP and (x.kind == "company" or abs(rest) > REST_MOST * abs(total)):
        return None                        # a lender's filed lines can leave a little over (items it puts after its expenses): shown as its own part
    parts = sorted((p for p in parts if D.show(p[2], "inr_cr") != "nil"), key=lambda p: -abs(p[2]))
    span = f"{x.period('now')} against {x.period(main)}"

    def cell(k: str, sign: int) -> str:
        ends = [x.c(k)[1:-1], x.c(k, main)[1:-1]]
        x.d.cells[f"{k}.eff"] = D.derive("difference", "this quarter less the other quarter" if sign > 0 else "the other quarter less this quarter: a rise in a cost takes from profit",
                                         ends if sign > 0 else ends[::-1], x.d.cells, "inr_cr", span, signed=True)
        x.d.cells[f"{k}.effby"] = D.derive("size", "the size of the amount", [f"{k}.eff"], x.d.cells, "inr_cr", span)
        return f"{k}.eff"
    def named(k: str, higher: bool) -> str:
        """The part's name with its direction, "Higher interest cost": the sign beside it is its effect on profit."""
        if k == "exc":                                    # the change, not this quarter's own item, which the table gives
            return f"One-off items: {'better' if higher else 'worse'} than {'a year earlier' if main == 'then' else 'the quarter before'}"
        if k in ("min", "disc"):                           # neither a cost nor an income of the group's own: named as it is, its sign beside it
            return x.names["min"] if k == "min" else "Discontinued operations"
        what = {"fin": "interest cost", "oth": "other costs", "nii": "net interest income" if x.kind == "bank" else "income after interest"}.get(k, x.low(k))
        return f"{'Higher' if higher else 'Lower'} {what}"
    items = [{"name": named(k, p * sign > 0), "cell": cell(k, sign)} for k, sign, p in parts]
    block = {"kind": "bridge", "title": f"What moved the {line_}", "items": items, "total": {"name": f"Change in {line_}{SHARE if x.wide else ''}", "cell": cell(end, 1)}}
    if abs(rest) > D.BRIDGE_GAP:
        x.d.cells["rest.eff"] = D.derive("rest", f"the change in {line_} less the parts above", [f"{end}.eff", *(i["cell"] for i in items)], x.d.cells, "inr_cr", span, signed=True)
        items.append({"name": "Items FinLit's figures don't split", "cell": "rest.eff"})
    if len(items) < 2:
        return None
    now, was = x.v(end) or 0, x.v(end, main) or 0
    loss = "net loss" if x.wide else "loss before tax"
    k, sign, most = next(p for p in parts if (p[2] > 0) == (total > 0))
    what = named(k, most * sign > 0) if k != "exc" else "One-off items"
    whole = (f"{'rise' if total > 0 else 'fall'} in {line_}" if now > 0 and was > 0 else f"{'cut' if total > 0 else 'rise'} in the {loss}" if now < 0 and was < 0 else
             "swing in the net result" if x.wide else "swing in the result before tax")
    size = f"{{{k}.effby}}"
    said = f"{what} {'added' if total > 0 else 'took away'} the most: {size}" + \
        (f" of the {{{end}.effby}} {whole}" if abs(most) <= abs(total) else f", more than the whole {{{end}.effby}} {whole}")
    if (parts[0][2] > 0) != (total > 0):   # the largest part went the other way from the profit: both sides are told
        k2, sign2, p2 = parts[0]
        other = named(k2, p2 * sign2 > 0) if k2 != "exc" else "One-off items"
        said = f"{what} {'added' if total > 0 else 'took away'} {size}, but {other[0].lower()}{other[1:]} {'took away' if total > 0 else 'added'} {{{k2}.effby}}"
    return block, said


# ------------------------------------------------------------------------------------------------ the company's own words
REASON_TOPICS = ("operating profit", "sales", "costs", "other income", "bad loans")     # ask/reasons.TOPICS, what a results answer may quote on
TOPIC_OF = {"margin": ("operating profit", "sales", "costs"), "costs": ("costs",), "other income": ("other income",)}


LINE_OF = {"operating profit": "op", "sales": "rev", "costs": "exp", "other income": "oi", "bad loans": "gnpa"}      # a topic, and FinLit's own line for it


def _went(x: _Lines, topic: Any, against: Any) -> Optional[str]:
    """"up" or "down": which way FinLit's own figure for a topic went against that quarter; None when it is not held or did not move."""
    key, when = LINE_OF.get(str(topic), ""), {"year": "then", "quarter": "prev"}.get(str(against), "")
    if not key or not when:
        return None
    if key == "gnpa":                              # a filed ratio, not a line of the results: its own change, against the year only
        c = x.d.cells.get("gnpa.chg") if when == "then" else None
        d = c.get("value") if c else None
        return None if not isinstance(d, (int, float)) or not d else "up" if d > 0 else "down"
    if x.at[when] is None:
        return None
    a, b = x.v(key), x.v(key, when)
    return None if a is None or b is None or a == b else "up" if a > b else "down"


def own_words(reasons: Any, found: Sequence[Finding], x: _Lines, symbol: str = "") -> List[Dict[str, Any]]:
    """At most two of the company's own stated reasons for this quarter (ask/reasons.reasons: word for word, dated, with page and link), those on
    the largest finding first. One that does not say which way, is set against another quarter than the answer, or that FinLit's own figure does not agree with, is never
    shown."""
    held = [w for w in reasons or [] if isinstance(w, dict) and w.get("text") and str(w.get("link") or "").startswith("https://") and D.day(w.get("filed")) and w.get("scope") and w.get("against") == {"then": "year", "prev": "quarter"}.get(x.main or "")          # the comparison the answer itself makes
            and agrees(w, _went(x, w.get("topic"), w.get("against")), w.get("against"), symbol)]
    order = [t for f in found for t in TOPIC_OF.get(f.about, ())]
    return sorted(held, key=lambda w: (order.index(w.get("topic")) if w.get("topic") in order else len(order), w["scope"] != "company"))[:2]


# ------------------------------------------------------------------------------------------------ the table
MEANS = {
    "bank": {"nii": "What the bank earns on loans after paying for its deposits and borrowings: the core of a bank.", "rev": "Interest from loans and investments, before paying depositors.",
             "oi": "Fees, insurance and gains on investments; it can swing from quarter to quarter.", "exp": "Mostly interest paid, running costs and money set aside for bad loans, not split in FinLit's figures."},
    "nbfc": {"nii": "What is left of the income from lending after paying lenders for the money.", "rev": "Mostly interest on the loans it has given.",
             "fin": "What it pays for the money it lends on.", "exp": "Interest paid, running costs and money set aside for bad loans, not split in FinLit's figures."},
    "company": {"rev": "What the company sold in the quarter, before any cost.", "op": "What is left after running costs, before interest, depreciation and tax.",
                "opm": "How much of each rupee of sales is left after running costs."},
}
MEANS_ALL = {"pbt": "What is left before the tax bill.", "tax": "What goes to the government out of the profit.", "np": "What is left for shareholders.",
             "pbx": "What the result before tax would be with the one-off items left out.", "npc": "What the businesses that stay earned.",
             "eps": "The profit or loss for each share.",
             "min": "What other owners of group companies earned is taken out, and the group's part of its associates' profit is added."}
ROWS = {"bank": ("nii", "rev", "oi", "exp", "exc", "pbt", "pbx", "tax", "disc", "min", "np", "npc"), "nbfc": ("rev", "fin", "nii", "exp", "exc", "pbt", "pbx", "tax", "disc", "min", "np", "npc"),
        "company": ("rev", "op", "opm", "exc", "pbt", "pbx", "tax", "disc", "min", "np", "npc")}


SHORT_ROWS = 6                      # what the short answer's table shows at most; the rest stands in the detailed one
_LAST = ("npc", "rev", "tax", "fin", "oi", "disc", "exc", "pbx", "min")          # the first to go on a lender's table
_LAST_COMPANY = ("npc", "tax", "opm", "pbx", "disc", "pbt", "min")


def short_table(rows: List[Dict[str, Any]], named: Sequence[str], values: Mapping[str, Optional[float]], mid: float) -> List[Dict[str, Any]]:
    """A table of companies cut to six rows for the short answer; the others are marked `detail` and stand in the detailed one. A company without
    the figure goes first, then the nearest to the middle. `values`: the peers by name; those in `named` (the ones the words speak of) stay."""
    free = [r for r in rows if r["cells"]["name"].get("text") in values and r["cells"]["name"]["text"] not in named]
    gap = lambda r: -1.0 if values[r["cells"]["name"]["text"]] is None else abs(float(values[r["cells"]["name"]["text"]] or 0) - mid)          # noqa: E731
    for r in sorted(free, key=gap)[:max(0, len(rows) - SHORT_ROWS)]:
        r["detail"] = True
    return rows


def _more(x: _Lines, keys: Sequence[str], carded: Sequence[str] = ()) -> set:
    """The rows for the detailed answer only: tax always, those whose figure stands in the three cards above, then the least telling ones until six
    are left; a margin goes only when it stood still. A short table keeps two rows at least, or it would be no table."""
    still = x.v("opm") is not None and x.main and x.v("opm", x.main) is not None and abs((x.v("opm") or 0) - (x.v("opm", x.main) or 0)) < 0.3
    out = ({"tax"} | set(carded)) & set(keys)
    for k in ("tax", *carded[::-1]):
        if len(keys) - len(out) < 2:
            out.discard(k)
    for k in _LAST if x.kind != "company" else _LAST_COMPANY:
        if len(keys) - len(out) <= SHORT_ROWS:
            break
        if k in keys and (k != "opm" or still):
            out.add(k)
    return out


def _good(k: str) -> str:
    """Which way is good for a line: profits and margins up, bad loans down; sales, costs and tax are neither by themselves."""
    return "up" if k in PROFITS or k == "opm" or k in UP_IS_STRONGER else "down" if k in UP_IS_WEAKER else "none"


def _means(x: _Lines, k: str) -> str:
    one, was = x.v(k), x.v(k, x.main) if x.main else None
    if k in ("exc", "disc"):
        what = "one-off {} is" if k == "exc" else "{} from a business being sold or closed is"
        if one:
            return f"A {what.format('gain' if one > 0 else 'charge' if k == 'exc' else 'loss')} inside this quarter's result."
        return f"None this quarter; {x.vs} there was one, so the two are not like for like."
    if k in ("rev", "opm") and x.main and x.taxed():
        return f"It counts a duty the company collects and pays on, from {x.taxed()}: not like for like." if k == "rev" else f"Not like for like: sales count a duty from {x.taxed()}, which lowers the margin on paper."
    p, inc, pbt = x.pct(k) if x.main else None, x.pct("inc") if x.main else None, x.pct("pbt") if x.main else None
    base = MEANS[x.kind].get(k) or MEANS_ALL.get(k, "")
    if k == "exp" and x.insures:
        base = "Interest paid, running costs, money set aside for bad loans and the payouts of its insurance business, not split in FinLit's figures."
    if k == "exp" and p is not None and inc is not None and abs(p - inc) >= 0.3:
        return base.rstrip(".") + f"; they grew {'faster' if p > inc else 'more slowly'} than total income." if min(p, inc) > 0 else base
    if k == "tax" and p is not None and pbt is not None and abs(p - pbt) >= 2 and min(p, pbt) > 0:
        return f"It grew {'faster' if p > pbt else 'more slowly'} than the profit it is taken from."
    if k == "tax" and one is not None and one < 0:
        return "A tax credit: tax gave back money instead of taking it."
    if k == "npc" and one is not None and one < 0:
        return "What the businesses that stay lost."
    if k == "np" and one is not None and one < 0:
        return "What shareholders lost in the quarter." if was is None or was < 0 else "The quarter ended in a loss, after a profit in the quarter it is set against."
    pbt_, tax = x.v("pbt"), x.v("tax")
    if k == "np" and one is not None and None not in (pbt_, tax) and x.v("npc") is None and not x.v("disc") and (pbt_ or 0) - (tax or 0) - one >= 0.03 * one:
        return "What is left for shareholders. It is less than the profit after tax: usually a part belongs to other owners of group companies."
    if k == "np" and x.wide and (x.v("min") or 0) > 0:
        return "What is left for shareholders. It is more than the profit after tax: usually the group's part of its associates' profit is added."
    return base


def _rows(x: _Lines) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    one_off = bool(x.v("exc") or (x.main and x.v("exc", x.main)))
    split = x.v("npc") is not None and any(x.v("npc", w) != x.v("np", w) for w in ("now", x.main or "now"))
    for k in ROWS[x.kind]:
        if x.v(k) is None and not (k in ("exc", "disc") and x.main and x.v(k, x.main)):
            continue
        if k == "min" and not x.wide:
            continue
        if (k in ("exc", "disc") and not (x.v(k) or (x.main and x.v(k, x.main)))) or (k == "pbx" and not one_off) or (k == "npc" and not split):
            continue
        cells: Dict[str, Any] = {"name": {"text": x.names[k]}, "now": {"cell": x.c(k)[1:-1]}, "means": {"text": _means(x, k)}}
        if x.main:
            held = x.v(k, x.main) is not None or k in ("exc", "disc")
            cells["then"] = {"cell": x.c(k, x.main)[1:-1]} if held else {"blank": "not held"}
            if k == "opm" and not held and (x.v("op", x.main) or 0) < 0:
                cells["then"] = {"blank": "none, a loss"}
            odd = k == "tax" and min(x.v(k) or 0, x.v(k, x.main) or 0) < 0             # a tax credit: "profit" and "loss" are not its words
            chg = None if k in ("exc", "disc", "min") or odd else x.chg(k)
            cells["chg"] = {"cell": chg} if chg else {"blank": "one-off" if k in ("exc", "disc") else "not comparable"}
        if k in LOSSES and all((x.v(k, w) or 0) < 0 for w in ("now", x.main or "now")):          # a loss in both: the name says it, the figure is its size
            cells["name"] = {"text": LOSSES[k] + (SHARE if k == "np" and x.wide else "")}
            for col, w in (("now", "now"), ("then", x.main)):
                if col in cells and w:
                    cells[col] = {"cell": x.size(k, w)[1:-1]}
        out.append({"key": k, "label": x.names[k], "cells": cells})
    return out


def _measure_rows(x: _Lines, registry: Any, question: str, room: int) -> List[Dict[str, Any]]:
    """The industry's headline measures filed for this very quarter, at most `room`; a measure of another quarter would sit under a wrong
    column, so it is left out."""
    d, q = x.d, x.q
    if x.kind != "company" and isinstance(registry, dict):
        rank = {k: n for n, k in enumerate(LENDER_FIRST)}
        registry = {**registry, "kpis": sorted((k for k in registry.get("kpis") or [] if isinstance(k, dict)), key=lambda k: rank.get(str(k.get("id")), len(rank)))}
    measures, _ = B.measures_of(registry, question)
    filed = ((registry or {}).get("company") or {}).get("kpis") or {} if isinstance(registry, dict) else {}
    units = {k.get("id"): k.get("unit") for k in (registry or {}).get("kpis") or []} if isinstance(registry, dict) else {}
    end = str(q["ends"][q["i"]])[:10]
    j = x.at[x.main] if x.main else None
    then_end = str(q["ends"][j])[:10] if j is not None else None
    out: List[Dict[str, Any]] = []
    for m in measures:
        mid = m["id"]
        if len(out) >= room or m["latest"]["periodEnd"][:10] < end:
            continue
        held = {str(c.get("periodEnd") or "")[:10]: c for c in reversed(B._filed(filed.get(mid), str(registry.get("symbol") or ""), mid))}
        now, then = held.get(end), held.get(then_end) if then_end else None
        if now is None:
            continue
        unit = "pct2" if str(now["valueText"]).rstrip().endswith("%") else "inr_cr" if units.get(mid) == "cr" else "text"

        def basis_of(c: Dict[str, Any]) -> Optional[str]:
            return next((b for b in D.BASES if str(c.get("basis") or "").lower().startswith(b)), None)
        if then and basis_of(then) != basis_of(now):                   # a standalone ratio is not set against a consolidated one
            then = None

        def one(c: Dict[str, Any], period: str) -> Dict[str, Any]:
            doc = c.get("document") or {}
            s = d.source(str(doc.get("title") or doc.get("kind") or "Company filing"), date=str(doc.get("filed") or "")[:10], page=doc.get("page"),
                         link=doc.get("link") or f"/stocks/{d.symbol}#financials")
            return D.cell(c["valueText"] if unit == "text" else float(c["value"]), unit, period, s, basis_of(c))
        d.put(f"{mid}.now", one(now, x.period("now")))
        a, b = float(now["value"]), float(then["value"]) if then else None
        own = basis_of(now)
        label = m["name"] + (f", {own}" if own and x.basis and own != x.basis else "")            # a ratio of the bank alone beside group figures says so
        cells: Dict[str, Any] = {"name": {"text": label}, "now": {"cell": f"{mid}.now"}}
        if x.main:
            cells.update({"then": {"blank": "not held"}, "chg": {"blank": "not held"}})
        if then and b is not None:
            d.put(f"{mid}.then", one(then, x.period(str(x.main))))
            cells["then"] = {"cell": f"{mid}.then"}
            span, ins = f"{x.period('now')} against {x.period(str(x.main))}", [f"{mid}.now", f"{mid}.then"]
            if unit == "pct2":
                d.put(f"{mid}.chg", D.derive("difference", "this quarter's figure less the other quarter's", ins, d.cells, "pp2", span, signed=True))
            elif unit == "inr_cr" and a > 0 and b > 0:
                d.put(f"{mid}.chg", D.derive("growth", "the change in percent", ins, d.cells, "pct", span, signed=True))
            elif a > 0 and b > 0:
                d.put(f"{mid}.chg", D.cell(round((a / b - 1) * 100, 1), "pct", span, d.cells[f"{mid}.now"]["source"], signed=True))
            if f"{mid}.chg" in d.cells:
                cells["chg"] = {"cell": f"{mid}.chg"}
        up = None if b is None or a == b else a > b
        better = None if up is None else (not up) if mid in UP_IS_WEAKER else up if mid in UP_IS_STRONGER else None
        first = (m.get("definition") or "").split(". ")[0].rstrip(".")
        cells["means"] = {"text": first + "." if first and not D.typed_figure(first) and len(first.split()) <= 22 else f"As filed for the {x.period('now')} quarter."}
        out.append({"key": mid, "label": m["name"], "cells": cells, "better": better})
    return out


# ------------------------------------------------------------------------------------------------ the words that stand until a writer's do
def cell_key(sym: str) -> str:
    """A symbol as part of a cell's name: M&M, BAJAJ-AUTO and 360ONE are no names of cells as they stand, and a document that held one was not sent."""
    key = re.sub(r"[^a-z0-9]", "_", str(sym).lower())
    return key if key[:1].isalpha() else f"c{key}"


def whose(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def _article(display: str) -> str:
    return "a " if display.startswith("loss") else ""


def _without(d: _Doc, words: Any, end: Any) -> str:
    """What the company said its profit did without a one-time gain or charge, from a report: the sentence, or ''."""
    for w in companywords.behind(words, end, ("profit",), 3):
        if re.search(r"\bsaid\b.*\bprofit\b.*\b(?:excluding|without|before)\b.*\b(?:gain|loss|one.off|one.time|charge)", w["text"], re.I) and len(w["text"].split()) <= 24:
            return companywords.carried(d, w, "less.")
    return ""


def _reason(d: _Doc, kind: str, text: str) -> Optional[Dict[str, Any]]:
    """What line one gives beside the result, kept apart for the word writer (never sent to the page): "cause" (what a report says it came after),
    "beside" (what grew with it, no cause) or "without" (the company's own figure with no one-time gain in it). None when no report holds one."""
    return {"kind": kind, "text": text, "measure": "np", "source": d.told} if text and d.told else None


def plain(table: Optional[Dict[str, Any]], apart: str) -> None:
    """The net profit row says what it did without a one-time gain, as line one does."""
    for r in (table or {}).get("rows") or []:
        if r["cells"]["name"].get("text") == "Net profit" and "means" in r["cells"]:
            r["cells"]["means"] = {"text": f"What is left for shareholders. The change is {apart[3:]}."}


def went(x: _Lines) -> str:
    """How the quarter's net profit stands: "loss", "up" or "down"."""
    return "loss" if (x.v("np") or 0) < 0 else "up" if (x.pct("np") or 0) > 0 else "down"


def ran(name: str, first: float, last: float, a: str, b: str, when: str = "") -> str:
    """A line's finding, for its picture's title: where it began and where it stands (`a`, `b`: their cells). Within two in a hundred of its start it is "about the same"."""
    if abs(last - first) < 0.02 * abs(first):
        return f"{name} ended about where it began, at {b}{when}"
    return f"{name} went {'up' if last > first else 'down'} from {a} to {b}{when}"


def both_ran(one: str, a: float, two: str, b: float, when: str) -> str:
    """Two lines from one start: which way each went. `a`, `b`: their changes in percent."""
    way = lambda v: "rose" if v > 0 else "fell" if v < 0 else "held steady"          # noqa: E731
    if way(a) != way(b):
        return f"{one} {way(a)} and {two} {way(b)} {when}"
    if abs(a - b) < 0.5 or a == 0:
        return f"{one} and {two} {way(a)} by about the same {when}"
    return f"{one} {way(a)} {'more' if abs(a) > abs(b) else 'less'} than {two} {when}"


def lies(d: Any, words: Any, end: Any, x: _Lines, mark: Callable[[str], str] = str, stem: str = "lies") -> Tuple[str, bool]:
    """(words that follow the result: "on sales up 77.6%: Blinkit's net order value rose 79%", whether they are about its sales), or ('', False)."""
    np = x.v("np")
    if np is None or x.main != "then":
        return "", False
    kind, told = companywords.lies(d, words, end, went(x), re.sub(r"[^\d,]", "", D.show(round(abs(np)), "inr_cr")), stem)
    if kind == "sales":
        return (f"on {x.low('rev')} up {mark(x.by('rev'))}: {told}", True) if (x.pct("rev") or 0) > 0 else ("", False)
    return (told, False) if kind != "against" else ("", False)


def also(d: Any, words: Any, x: _Lines) -> str:
    """"It also reported lower treasury income": what a report says of the quarter that points the other way from its result; '' without one."""
    np = x.v("np")
    if np is None or x.main != "then":
        return ""
    kind, told = companywords.lies(d, words, x.q["ends"][x.q["i"]], went(x), re.sub(r"[^\d,]", "", D.show(round(abs(np)), "inr_cr")), "also")
    if kind != "against" or not told:
        return ""
    if "treasury income" in told and (x.pct("oi") or 0) > 0:          # the table under it shows other income higher: never one without the other
        both = "Other income rose, though treasury income fell"
        for w in d.sources:                                # said in our own words: the report it was read in still stands among the sources
            if w["id"] == d.told:
                w.words += (both,)
        return both
    return told[0].upper() + told[1:]


def turned(x: _Lines) -> str:
    """"without one-off items, the loss before tax narrowed to Rs 5,499 crore, from Rs 5,565 crore": said wherever the result is, when leaving the
    one-off items out turns the way it went; '' when it goes the same way, or no one-off item is held."""
    if x.main is None or not (x.v("exc") or x.v("exc", x.main)):
        return ""
    a, b, p, q = x.v("pbx"), x.v("pbx", x.main), x.v("pbt"), x.v("pbt", x.main)
    if a is None or b is None or p is None or q is None or a == b or p == q or (a > b) == (p > q) or abs(a - b) < 0.001 * abs(b):
        return ""
    if a < 0 and b < 0:
        return f"without one-off items, the loss before tax {'narrowed' if a > b else 'widened'} to {x.size('pbx')}, from {x.size('pbx', x.main)}"
    if a >= 0 and b > 0:
        return f"without one-off items, profit before tax {_moved(x.pct('pbx') or 0)} {x.by('pbx')}"
    return f"without one-off items, the result before tax was {x.c('pbx')}, against {x.c('pbx', x.main)}"


def _verdict(name: str, x: _Lines, found: Sequence[Finding], moved: str = "", cause: str = "", without: str = "", beside: bool = False, turn: str = "", more: str = "", asked: str = "") -> str:
    """The result, then its main finding with the other side in the same breath."""
    period, now = x.period("now"), x.v("np")
    if now is None:
        return f"{whose(name)} {x.low('rev')} was {x.c('rev')} in the {period} quarter."
    was = x.v("np", x.main) if x.main else None
    if now < 0:
        lead = f"{name} made a {x.c('np')} in the {period} quarter"
        if was is not None:
            lead += f", against {_article(x.d.cells[x.c('np', str(x.main))[1:-1]]['display']) or 'a profit of '}{x.c('np', str(x.main))} {x.vs}"
            if x.v("disc", str(x.main)) and abs(x.v("disc", str(x.main)) or 0) >= MATERIAL * abs(was):
                left = answersplit.left_at(x.d.symbol, x.q["ends"][x.at[str(x.main)]]) if (x.v("disc", str(x.main)) or 0) > 0 else ""
                lead += f", which held {'a one-off gain of ' if left else ''}{x.c('disc', str(x.main))} from {left or 'discontinued operations'}"
    elif was is not None and x.pct("np") is not None and round(x.pct("np") or 0, 1):
        lead = f"{whose(name)} net profit {_moved(x.pct('np') or 0)} {x.by('np')} to {x.c('np')} in the {period} quarter" + ("" if x.main == "then" else ", against the quarter before")
        if abs(x.v("disc", str(x.main)) or 0) >= MATERIAL * abs(was) and not x.v("disc") and x.pct("npc") is not None:          # what left was inside the other quarter's profit
            whole = f"{lead}{' on a year earlier' if x.main == 'then' else ''}, which held {x.c('disc', str(x.main))} from discontinued operations; without them it {_moved(x.pct('npc') or 0)} {x.by('npc')}"
            return next(t for t in (f"{whole}. {moved}.", f"{whole}.") if ". ." not in t and D.words_in(t, x.d.cells) <= VERDICT_WORDS)
    elif was is not None and was > 0 and x.pct("np") is None:
        lead = f"{name} made a net profit of {x.c('np')} in the {period} quarter, against {x.c('np', str(x.main))} {x.vs}"
    elif was is not None and was < 0:
        lead = f"{name} made a net profit of {x.c('np')} in the {period} quarter, after a {x.c('np', str(x.main))} {x.vs}"
    else:
        lead = f"{name} made a net profit of {x.c('np')} in the {period} quarter"
    if x.main is None:
        return lead + ". FinLit holds no earlier quarter to compare it with."
    if asked == "sales" and x.v("rev") is not None and x.v("rev", str(x.main)) is not None and x.pct("rev") is not None:          # "why did its sales fall": the sales, what the company named for them, then the profit
        p = round(x.pct("rev") or 0, 1)
        first = f"{whose(name)} {x.low('rev')} " + (f"stayed at {x.c('rev')} in the {period} quarter, about the same as" if not p else f"{_moved(p)} {x.by('rev')} to {x.c('rev')} in the {period} quarter, from {x.c('rev', str(x.main))}") + f" {x.vs.removeprefix('against ').removeprefix('in ')}."
        named = " For the quarter, " + cause.removeprefix("and ") + "." if cause.startswith("and the company ") else f" {beside_[0].upper()}{beside_[1:]}." if (beside_ := cause.partition(": ")[2]) else " FinLit's figures don't show why."
        then_ = f" Its net profit {_moved(x.pct('np') or 0)} {x.by('np')}." if x.pct("np") is not None and round(x.pct("np") or 0, 1) else ""
        return next(t for t in (first + named + then_, first + named, first) if D.words_in(t, x.d.cells) <= VERDICT_WORDS)
    if asked == "margin" and x.kind == "company" and x.v("opm") is not None and x.v("opm", str(x.main)) is not None:          # "why did its margins fall": the margin, what it is made of, then what the company named
        a, b = round(x.v("opm") or 0, 1), round(x.v("opm", str(x.main)) or 0, 1)
        first = f"{whose(name)} operating margin " + (f"stayed at {x.c('opm')} in the {period} quarter, the same as" if a == b else f"{'rose' if a > b else 'fell'} to {x.c('opm')} in the {period} quarter, from {x.c('opm', str(x.main))}") + f" {x.vs.removeprefix('against ').removeprefix('in ')}."
        rev, op = x.pct("rev"), x.pct("op")
        parts = f" Sales {_moved(rev)} {x.by('rev')} and operating profit {_moved(op)} {x.by('op')}." if rev is not None and op is not None and round(rev, 1) and round(op, 1) else ""
        named = " For the quarter, " + cause.removeprefix("and ") + "." if cause.startswith("and the company ") else ""
        return next(t for t in (first + parts + named, first + parts, first) if D.words_in(t, x.d.cells) <= VERDICT_WORDS)
    if turn:                                               # leaving the one-offs out turns the story: that is said before anything else
        one = x.v("exc") or 0
        with_ = f"{lead}, with a one-off {'gain' if one > 0 else 'charge'} of {x.size('exc')} in it" if one else lead
        whole = turn[0].upper() + turn[1:]
        rest = "" if re.match(r"One-off", moved) else moved.split(", but ")[0]
        return next(t for t in (f"{with_}. {whole}. {rest}.", f"{with_}. {whole}.", f"{lead}. {whole}.", f"{lead}.") if ". ." not in t and D.words_in(t, x.d.cells) <= VERDICT_WORDS)
    if without and D.words_in(f"{lead}. {without}", x.d.cells) <= VERDICT_WORDS:          # the result with a one-time gain in it is never left standing alone
        return f"{lead}. {without}"
    shorter = re.sub(r" but higher other costs took away (\{[\w.]+\})\. Those are .*", r" but running costs, bad loans and insurance payouts took \1 more" if x.insures else r" but running costs and money set aside for bad loans took \1 more", moved)
    if more and moved and not cause:                       # what moved it, both ways, and only then what a report adds that points the other way
        for t in (f"{lead}. {shorter}. {more}.", f"{lead}. {shorter}."):
            if D.words_in(t, x.d.cells) <= VERDICT_WORDS:
                return t
    if cause and D.words_in(f"{lead}, {cause}", x.d.cells) <= VERDICT_WORDS:               # the reason a report holds stands with the result; the parts of the change after it, where they fit
        head, vs, rest = lead.partition(", against ")
        lead = f"{head}, {cause}{vs}{rest}"
        return next((f"{lead}. {t}." for t in ((moved, shorter, shorter.split(", more than the whole ")[0]) if beside else (moved,)) if t and D.words_in(f"{lead}. {t}.", x.d.cells) <= VERDICT_WORDS), f"{lead}.")
    good, bad = next((f for f in found if f.good), None), next((f for f in found if not f.good), None)
    up = was is None or now >= was
    a, b = (good, bad) if up else (bad, good)
    said = [f.short for f in (a, b) if f]
    if ", but " in moved:           # both sides are in it already
        return f"{lead}. {moved}."
    if moved:                       # two sentences: what happened, and the largest part of it; the other side opens the points
        return f"{lead}. {moved}."
    if not said:
        return lead + "."
    if len(said) > 1 and D.words_in(f"{lead} {said[0]} but {said[1]}", x.d.cells) > VERDICT_WORDS:        # the side the result itself does not tell
        said = said[1:]
    rest = f". {said[0][0].upper()}{said[0][1:]}" + (f", but {said[1]}" if len(said) > 1 else "") + "."
    return next((t for t in (lead + rest, lead.removesuffix(" business") + rest) if D.words_in(t, x.d.cells) <= VERDICT_WORDS), lead + ".")


def _sides(x: _Lines, found: Sequence[Finding], titles: Tuple[str, str]) -> Optional[Dict[str, Any]]:
    out: Dict[str, Any] = {"kind": "twosides"}
    for side, good, title in (("left", True, titles[0]), ("right", False, titles[1])):
        mine = [f for f in found if f.good is good]
        mine.sort(key=lambda f: not (f.about == "margin" and UNKNOWN in f.text or f.short.startswith("sales ") and " but " in f.short))        # sales up and profit down opens its side
        pts = [f.text for f in mine][:MOST_POINTS]
        out[side] = {"title": title, "points": pts}
        if not pts:
            out[side]["emptyWhy"] = f"Nothing stood out as {'better' if good else 'worse'} than {'a year earlier' if x.main == 'then' else 'the quarter before'}."
    return out if out["left"]["points"] or out["right"]["points"] else None


def _back(end: Any, months: int) -> str:
    """'Dec 2025' for the quarter `months` before a quarter's end."""
    e = date.fromisoformat(str(end)[:10])
    n = e.year * 12 + e.month - 1 - months
    return f"{D.MONTHS[n % 12]} {n // 12}"


def _series(q: Dict[str, Any], field: str) -> Tuple[List[Optional[int]], List[int], List[Optional[float]]]:
    """The last 8 quarters of a line: positions, months back and values; None where a quarter is not held."""
    at = {B._gap(q["ends"][q["i"]], q["ends"][k]): k for k in range(q["i"] + 1) if q["ends"][k]}
    back = [n for n in range(3 * (CHART_QUARTERS - 1), -1, -3) if n <= max(at)]
    idx = [at.get(n) for n in back]
    return idx, back, [_at(q["rows"], field, k) for k in idx]


def _lonely(vals: Sequence[Optional[float]]) -> Optional[int]:
    """The position of the one value so large that it flattens the rest, or None."""
    size = sorted((abs(v), i) for i, v in enumerate(vals) if v is not None)
    return size[-1][1] if len(size) >= 3 and size[-1][0] > OUTLIER * max(size[-2][0], 1e-9) else None


def _chart(x: _Lines) -> Optional[Dict[str, Any]]:
    """Net profit over the last 8 quarters, one-offs named; operating profit instead when one quarter would flatten the others."""
    q, name, note = x.q, "Net profit", ""
    idx, back, vals = _series(q, "net_profit")
    odd = _lonely(vals)
    if odd is not None:
        big = f"Net profit is not drawn: {q['periods'][idx[odd]]} was more than five times any other quarter"     # type: ignore[index]
        one = _at(q["rows"], "exceptional_items", idx[odd]) or _at(q["rows"], "discontinued_profit", idx[odd])
        note = big + (", with a one-off gain or loss inside it." if one else ".")
        idx, back, vals = _series(q, "operating_profit")
        name = x.names["op"]
        if _lonely(vals) is not None:
            return None
    held = [v for v in vals if v is not None]
    if len(held) < 3 or vals[-1] is None:
        return None
    last, losses, n = vals[-1], sum(v < 0 for v in held), NUMBERS[len(held)]
    cid = "np" if name == "Net profit" else "op"

    def at_end(which: str, v: float) -> str:
        k = idx[vals.index(v)]
        x.d.cells[f"{cid}.{which}"] = D.cell(v, "inr_cr", q["periods"][k], x.src, x.basis, loss=True)         # type: ignore[index]
        return f"{{{cid}.{which}}}"
    if losses:
        title = f"{name}: a loss in {NUMBERS[losses]} of the {n} quarters shown"
    elif last in (max(held), min(held)) and max(held) != min(held):
        title = f"{name} was the {'highest' if last == max(held) else 'lowest'} of the {n} quarters shown"
    else:
        was = next((v for v, k in zip(vals, back) if k == 12), None)
        if was is not None:                                # the two bars that carry a figure, so that the title can be found in the picture
            title = f"{name} is about the same as a year earlier, {at_end('last', last)} against {at_end('was', was)}" if abs(last - was) < 0.02 * abs(was) else \
                f"{name} was {at_end('last', last)}, against {at_end('was', was)} a year earlier"
        else:                                              # no year-earlier bar: only the last one carries a figure
            how = "about the same as" if abs(last - held[0]) < 0.02 * abs(held[0]) else "higher than" if last > held[0] else "lower than"
            title = f"{name} was {at_end('last', last)}, {how} in {q['periods'][idx[vals.index(held[0])]]}"          # type: ignore[index]
    more: List[str] = []
    if not note:
        ones: Dict[str, List[str]] = {}
        for k, v in zip(idx, vals):
            for f, o in large(q["rows"], k) if v is not None else ():
                word = "one-off" if f == "exceptional_items" else "discontinued-operations"
                ones.setdefault(f"{word} {'gain' if o > 0 else 'charge' if f == 'exceptional_items' else 'loss'}", []).append(q["periods"][k])          # type: ignore[index]
        for k, v in zip(idx, vals):                       # a gain inside other income, which a report of FinLit's names
            got = getattr(x, "gains", {}).get(companywords.quarter_name(q["ends"][k])) if k is not None and v is not None else None
            if got:
                ones.setdefault(got[0].removeprefix("a "), []).append(q["periods"][k])
                more.append(companywords.sourced(x.reports, got[1]))
        note = "Not like for like: " + "; ".join(f"a {'' if what.endswith('value gain') else 'large '}{what} is inside {' and '.join(', '.join(ps).rsplit(', ', 1))}" for what, ps in ones.items()) + "." if ones else ""
        told_ = {p for ps in ones.values() for p in ps}
        oi = {k: _at(q["rows"], "other_income", k) or 0 for k in idx if k is not None}
        usual = sorted(abs(v) for v in oi.values())[len(oi) // 2] if oi else 0
        far = [q["periods"][k] for k, v in oi.items() if x.kind == "company" and v >= 3 * usual > 0 and v >= 0.25 * abs(_at(q["rows"], "profit_before_tax", k) or 0) and q["periods"][k] not in told_]
        if far:
            note = f"{note} Other income was also far above its usual size in {' and '.join(', '.join(far).rsplit(', ', 1))}; FinLit doesn't hold what it was.".strip().replace(" also", " also" if ones else "")
    return {"kind": "chart", "title": title, "form": "bar", "unit": "inr_cr", "x": [q["periods"][k] if k is not None else _back(q["ends"][q["i"]], b) for k, b in zip(idx, back)],
            "series": [{"name": name, "values": vals, "loss": True}], "source": x.src, **({"sources": list(dict.fromkeys([x.src, *more]))} if more else {}), "marks": [i for i, b in enumerate(back) if b in (0, 12) and vals[i] is not None], **({"note": note} if note else {})}


# how to read a quarter of this kind of company: the method in plain words, with the Glossary entry it rests on
METHOD = {
    "bank": ("How to read a bank's results", "net-interest-income-and-nim", "Net interest income",
             "A bank pays for money and lends it out at a higher rate, so read net interest income first. Then look at bad loans, and only then at profit. "
             "Profit can look good for a while even when loans are going bad."),
    "nbfc": ("How to read a lender's results", "net-interest-income-and-nim", "Net interest income",
             "A finance company borrows money and lends it on, so first see what is left after the interest it pays. Then look at bad loans. "
             "Fast growth in lending shows its bad loans only later."),
    "loss": ("How to read a loss-making quarter", "interest-coverage-ratio", "Interest coverage ratio",
             "Start with operating profit: it shows whether the business itself earns money. Then see how much interest and depreciation take out of it. "
             "A one-off item can make a single quarter look much better or worse than that."),
    "company": ("How to read a quarter", "operating-profit", "Operating profit",
                "Sales show size, not strength, so see how much of them is kept as operating profit. Interest, depreciation and tax come out after that. "
                "Before trusting the last line, check whether a one-off item has bent it."),
}


_INSURES = re.compile(r"\binsurance\b[^.;]{0,60}\b(?:arms?|subsidiar\w+)\b|\bsubsidiaries in insurance\b", re.I)          # a report's sentence on a bank whose group holds an insurer


def results(sym: str, name: str, fin: Any, registry: Any = None, question: str = "", lender: Any = False,
            sides: Tuple[str, str] = ("What went well", "What did not"), next_results: Optional[str] = None, reasons: Any = None, words: Any = None, inside: bool = False) -> Optional[Dict[str, Any]]:
    """`inside`: with `reason`, what line one gives beside the result, for the word writer (answersend takes it off before the page gets the document).
    The document for a quarter's results, whole; None when the quarter is not held (the answer then takes another road). `lender`: "bank",
    "nbfc" or False."""
    q = quarter_of(fin, asked_quarter(question), sym)
    if q is None:
        return None
    kind = lender if lender in ("bank", "nbfc") else "company"
    d = _Doc(sym)
    ended = D.day(q["ends"][q["i"]])
    x = _Lines(d, q, kind, d.source(f"{RESULTS_SRC}, quarter ended {ended}", link=f"/stocks/{sym}#financials"))
    x.insures = kind == "bank" and any(_INSURES.search(w["text"]) for w in [*((words or {}).get("said") or []), *((words or {}).get("beside") or [])])
    x.know(d, words)
    x.after_duty(words)
    x.share()
    rows = _rows(x)
    measures = _measure_rows(x, registry, question, 4 if kind != "company" else max(0, min(3, MOST_ROWS - len(rows))))
    if len(rows) + len(measures) > MOST_ROWS:
        rows = [r for r in rows if r["key"] != "rev"]
    rows = (rows + measures)[:MOST_ROWS]
    at = next((n for n, r in enumerate(rows) if r["key"] == "rev"), None)
    if "net.now" in d.cells and at is not None and len(rows) < MOST_ROWS:
        chg = {"cell": "net.chg"} if "net.chg" in d.cells else {"blank": "given only roughly"}
        rows.insert(at + 1, {"key": "net", "label": "Net revenue, after the duty", "cells": {"name": {"text": "Net revenue, after the duty"}, "now": {"cell": "net.now"}, **({"then": {"blank": "not given"}, "chg": chg if x.main == "then" else {"blank": "not given"}} if x.main else {}),
                                                                                             "means": {"text": "What is left of sales once the duty is taken out: the line to set against last year's sales, as the company gave it."}}})
    found: List[Finding] = []
    if x.main:
        found = findings(x, x.main) + _both_counts(x) + _measure_findings(x, measures)
        if x.main == "then" and x.at["prev"] is not None:        # a side with little on it: the same lines against the quarter before
            told = {(f.about, f.good) for f in found if f.about}
            topics = {t for t, _ in told}
            for good in (True, False):
                if sum(f.good is good for f in found) < 2:
                    found += [f for f in findings(x, "prev") if f.good is good and not f.first and (f.about, good) not in told]
            for f in found:                             # the same thing better on one base and worse on the other: both name their base
                if not f.late and f.about and any(g.late and g.about == f.about and g.good != f.good for g in found):
                    head, _, rest = f.text.partition(". ")
                    f.text = f"{head}{' than' if re.search(r'\b(?:more|less)\b', head, re.I) else ' on'} a year earlier. {rest}"
                if f.late and f.about in topics:
                    f.watch = ""                        # the year's finding already says what to watch
        ones = [f for f in found if f.about == "one-off"] + ([f for f in findings(x, "prev") if f.about == "one-off"] if x.main == "then" and x.at["prev"] is not None else [])
        keep = next((f for f in ones if f.flips), ones[0] if ones else None)            # one side only: where a one-off turned the result, else the year's
        found = [f for f in found if f.about != "one-off"] + ([keep] if keep else [])
        found.sort(key=lambda f: (not f.first, f.late, -f.effect))
        if not any(f.good for f in found) and x.main == "then" and min(x.pct("rev") or 0, x.pct("op") or 0) > 0:          # growth is never passed over, slow as it was
            x.c("op"), x.c("op", "then")
            span = f"{x.period('now')} against {x.period('then')}"          # the very cells the bars use, so one amount is never shown two ways
            d.cells["op.eff"] = D.derive("difference", "this quarter less the other quarter", ["op.now", "op.then"], d.cells, "inr_cr", span, signed=True)
            d.cells["op.effby"] = D.derive("size", "the size of the amount", ["op.eff"], d.cells, "inr_cr", span)
            found.append(Finding(True, 0, "Sales and operating profit both grew. Operating profit was {op.effby} more than a year earlier.", "sales and operating profit both grew"))
    now_p, main = x.period("now"), x.main
    blocks: Dict[str, Optional[Dict[str, Any]]] = {}

    def tile(k: str, says: str = "") -> Dict[str, Any]:
        lost = k in ("np", "pbt") and (x.v(k) or 0) < 0
        return {"name": f"{'Net loss' + (SHARE if x.wide else '') if lost and k == 'np' else 'Loss before tax' if lost else x.names[k]}, {now_p}", "cell": (x.size(k) if lost else x.c(k))[1:-1], "good": "down" if lost else _good(k), **({"change": x.chg(k)} if main and x.chg(k) else {}), **({"says": says} if says else {})}
    _, _, seen = _series(q, "net_profit")
    held = [v for v in seen if v is not None]
    word = ("largest loss" if held[-1] == min(held) else "") if held and held[-1] < 0 else "highest" if held and held[-1] == max(held) else "lowest"          # "the lowest" of a loss would read as the smallest
    alone = [(_at(q["rows"], "net_profit", k) or 0) - (_at(q["rows"], "discontinued_profit", k) or 0) for k in range(max(0, q["i"] - 7), q["i"] + 1) if _at(q["rows"], "net_profit", k) is not None]
    if word and held and alone[-1] != (max(alone) if word == "highest" else min(alone)):
        word = ""                                          # the place is only the work of a business since gone in the other quarters
    place = f"the {word} in {NUMBERS[len(held)]} quarters" if word and len(held) >= 4 and seen[-1] is not None \
        and held[-1] in (max(held), min(held)) and max(held) != min(held) else ""
    keys = [k for k in (("np", "nii", "pbt") if kind == "bank" else ("np", "nii", "rev") if kind == "nbfc" else ("np", "rev", "op")) if x.v(k) is not None]
    if len(keys) >= 2:
        extra = {"np": place, "op": f"{x.c('opm')} of sales" if x.v("opm") is not None else ""}
        blocks["keyfigures"] = {"kind": "keyfigures", "items": [tile(k, extra.get(k, "")) for k in keys]}
        lead = next((m for k in LENDER_FIRST[:3] for m in measures if m["key"] == k), None) if kind != "company" else None
        if lead and len(keys) == 3:        # a lender's third tile is its bad loans, else its margin, when they are filed for the quarter
            chg = f"{lead['key']}.chg"
            blocks["keyfigures"]["items"][2] = {"name": f"{lead['label']}, {now_p}", "cell": f"{lead['key']}.now", "good": _good(lead["key"]), **({"change": chg} if chg in d.cells else {})}
    if len(rows) >= 2:
        # a phone keeps the name, the figure, the change and what it means; the earlier quarter's figure is the first to go
        columns = [{"key": "name", "label": "Measure", "type": "text", "priority": 1}, {"key": "now", "label": now_p, "type": "number", "priority": 1, "unit": "\u20b9 crore"}]
        if main:
            columns += [{"key": "then", "label": x.period(main), "type": "number", "priority": 4, "unit": "\u20b9 crore"}, {"key": "chg", "label": "Change", "type": "number", "priority": 2}]
        columns.append({"key": "means", "label": "What it means", "type": "text", "priority": 3})
        title = {"then": "against a year earlier", "prev": "against the quarter before"}.get(main or "", "")
        shown = {i["cell"].split(".")[0] for i in (blocks.get("keyfigures") or {}).get("items") or []}
        more = _more(x, [r["key"] for r in rows], [r["key"] for r in rows if r["key"] in shown])
        blocks["table"] = {"kind": "table", "title": f"The {now_p} quarter {title}".strip(), "columns": columns, "rows": [{"good": "down" if r["cells"]["name"].get("text") in LOSSES.values() else _good(r["key"]), **({"detail": True} if r["key"] in more else {}), "cells": {c["key"]: r["cells"][c["key"]] for c in columns}} for r in rows]}
    moved = bridge(x)
    if moved and "other costs" in moved[1]:                # the main part of the change is never left as a riddle
        moved = (moved[0], moved[1] + f". Those are {'running costs, money set aside for bad loans and insurance payouts' if x.insures else 'mostly running costs and money set aside for bad loans'}")
    if moved:
        blocks["bridge"] = moved[0]
    quotes = own_words(reasons, found, x, sym)
    if quotes:
        blocks["quote"] = {"kind": "quote", "title": "What the company said about the quarter", "items": [
            {"text": w["text"], "speaker": w.get("speaker") or f"{name}'s own document", **({"about": w["scope"]} if w["scope"] != "company" else {}), "source": d.source(str(w.get("kind") or "Company filing"), date=str(w["filed"])[:10], page=w.get("page"), link=w["link"])}
            for w in quotes]}
    # what FinLit's own industry report says lies behind this quarter, whole and dated, beside the company's own words
    behind = companywords.behind(words, q["ends"][q["i"]], most=2 if len(quotes) < 2 else 1)
    if behind:
        blocks["told"] = companywords.told(d, "What lies behind the quarter", [("", w) for w in behind])          # our own report: told, not quoted
    # the reason: the company's own words, else a volume it files, else plainly that the figures do not show it
    volume = next((m for m in measures if VOLUME.search(m["label"]) and (x.d.cells.get(f"{m['key']}.chg") or {}).get("unit") == "pct"), None)
    for f in found:
        if not f.late and any(w["scope"] == "company" and w.get("topic") in TOPIC_OF.get(f.about, ()) for w in quotes):
            f.text = f.text.replace(UNKNOWN, "the company's own words are below")
        elif not f.late and UNKNOWN in f.text and any("profit" in companywords.topics_of(w) for w in behind):
            f.text = f.text.replace("; " + UNKNOWN, "")
        elif volume and UNKNOWN in f.text:
            vid = f"{volume['key']}.by"
            c = x.d.cells[f"{volume['key']}.chg"]
            x.d.cells.setdefault(vid, D.derive("size", "the size of the change", [f"{volume['key']}.chg"], x.d.cells, "pct", c["period"]))
            f.text = f.text.replace(UNKNOWN, f"{volume['label'][0].lower()}{volume['label'][1:]} {_moved(c['value'])} {{{vid}}}, and FinLit's figures don't show the rest")
    blocks["twosides"] = _sides(x, found, sides)
    blocks["chart"] = _chart(x)
    title, term, term_name, text = METHOD["loss" if kind == "company" and (x.v("np") or 0) < 0 else kind]
    if kind == "company" and x.v("op") is None:            # no margin to read: an insurer, or a kind of business FinLit cannot name
        title, term, term_name, text = "How to read this quarter", "net-profit", "Net profit", "Set the profit beside the same quarter a year earlier, then look at tax and at one-off items before trusting the change."
    blocks["howtoread"] = {"kind": "howtoread", "title": title, "text": text, "source": d.source(f"FinLit Glossary: {term_name}", link=f"/glossary/{term}")}
    look = {f.watch: f.why for f in reversed(found) if f.watch}                       # the strongest finding's reason stands
    order = list(dict.fromkeys([f.watch for f in found if f.watch and not f.good] + [f.watch for f in found if f.watch and f.good]))
    if kind != "company" and not any("gnpa" in r["key"] for r in measures):
        order.insert(min(2, len(order)), BAD_LOAN_WATCH)
    if order:
        when = {"date": next_results} if D.day(next_results) else {}
        blocks["watch"] = {"kind": "watch", "title": "What to watch next", "items": [{"measure": w, **({"why": look[w]} if look.get(w) else {}), **when} for w in order[:3]]}
    text = f"{name}, quarter ended {ended}" + (f", against the quarter ended {D.day(q['ends'][x.at[main]])} ({'a year earlier' if main == 'then' else 'the quarter before'})" if main else "") + f"; {q['basis']}"
    if main == "prev":
        said = answersplit.scope_line(sym, q["periods"][0]) if q.get("cut") else ""
        text += f". {said}" if said else ". FinLit does not hold the same quarter a year earlier"
    left = answersplit.left_between(q["ends"], q["rows"], x.at[main], q["i"], MATERIAL) if main else None
    if left is not None and not q.get("cut"):
        text += f". A business was sold or separated in the {q['periods'][left]} quarter, so the two may not be fully like for like"
    if x.wide and D.words_in(f"{text}. {SHARES}", {}) <= VERDICT_WORDS:
        text += f". {SHARES}"
    asks = [f.ask for f in found if f.ask and not f.good] + [f.ask for f in found if f.ask]
    follow = list(dict.fromkeys(asks))[:1] + [f"How has {whose(name)} net profit changed over five years?", f"How is {name} valued against its own history?"]
    ask_of = "" if not main or not re.search(r"\bwhy\b", question, re.I) else "margin" if re.search(r"\bwhy\b.*\bmargins?\b", question, re.I) and not re.search(r"\b(?:net|gross|interest) (?:profit )?margins?\b", question, re.I) \
        else "sales" if re.search(r"\bwhy\b.*\b(?:sales|revenues?)\b", question, re.I) and not re.search(r"\bprofits?\b|\bloss", question, re.I) else ""
    way = went(x) if ask_of != "sales" else "up" if (x.pct("rev") or 0) > 0 else "down"
    cause = companywords.cause(d, words, q["ends"][q["i"]], way, measure=ask_of or "profit") if main == "then" and x.v("np") is not None else ""
    if ask_of and not cause:                               # a reason for the profit is none for the measure asked of, and the word writer isn't given it
        d.told = ""
    reason = _reason(d, "cause", cause)
    without = _without(d, words, q["ends"][q["i"]]) if main == "then" else ""
    beside = main == "then" and not cause and not without          # no report gives the reason itself: what stands beside it, and still what moved the profit
    if beside:
        cause, sales = lies(d, words, q["ends"][q["i"]], x)
        for f in found if sales else ():                   # what grew with the sales is held; why the profit grew faster is not
            f.text = f.text.replace(UNKNOWN, "FinLit's reports on its industry don't say why")
        reason = _reason(d, "beside", cause)
    apart = companywords.apart(d, words, q["ends"][q["i"]], went(x)) if main == "then" and x.v("np") is not None else ""
    if apart:
        reason = _reason(d, "without", apart)
        plain(blocks.get("table"), apart)
    verdict = _verdict(name, x, found, moved[1] if moved and (x.d.cells[moved[0]["total"]["cell"]]["value"] > 0) == ((x.v("np") or 0) > (x.v("np", str(x.main)) or 0)) else "",
                       cause, without, beside, turned(x), also(d, words, x) if beside else "", ask_of)
    # what line one already gives is not told again under the bars
    given = [D.said(t, d.cells).rstrip(".") for t in (cause, without) if t and t.rstrip(".") in verdict]
    rest = [w for w in behind if not any(g in re.sub(r"\bCr\b", "crore", w["text"]) for g in given)]
    if given and len(rest) < len(behind):
        blocks["told"] = companywords.told(d, "What lies behind the quarter", [("", w) for w in rest]) if rest else None
    body = [blocks[k] for kind_ in BLOCKS["results"] for k in (("told", "quote", kind_) if kind_ == "twosides" else () if kind_ == "quote" else (kind_,)) if blocks.get(k)]          # the why stands straight after the bars
    return {"v": D.VERSION, "type": "results", "subject": {"kind": "company", "id": sym, "name": name}, "private": False, "cells": d.cells,
            **({"reason": reason} if inside else {}),
            "blocks": [{"kind": "verdict", "text": verdict}, {"kind": "scope", "text": text + "."}, *body, {"kind": "sources", "items": d.sources},
                       {"kind": "followups", "items": [{"text": t} for t in follow[:3]]}]}


def sound(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The document if it may be sent, else None: a document with a fault is never shown."""
    doc = D.fitted(doc)
    return doc if doc is not None and not D.validate(doc) else None
