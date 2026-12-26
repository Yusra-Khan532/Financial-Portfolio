"""Task #923 step 1b (A13): a bank's quarterly profit and loss read by rules (no model) from its own results filing, every figure tied to the
filing's own totals.

SEBI's results format for banks fixes the rows of the profit and loss: 1 interest earned (a advances, b investments, c balances with RBI,
d others), 2 other income, 3 total income (1+2), 4 interest expended, 5 operating expenses (i employees, ii other), 6 total expenditure (4+5),
7 operating profit before provisions (3-6), 8 provisions and contingencies, 9 exceptional items, 10 profit before tax (7-8-9), 11 tax, 12 net
profit from ordinary activities (10-11), 13 extraordinary items, 14 net profit for the period (12-13); and its columns: the quarter, the
previous quarter, the same quarter a year ago, the half year or nine months of this year and last, the last full year (a March quarter: the
quarter, the previous, a year ago, this year, last year).

How a figure is kept (each step tested, tests/test_bank_pl_923.py):
- the column dates come from the table's head (the shared reader of kpireg/bank_results.py), on the page or an earlier one, and must make
  the format's shape; the unit is read from the page ("Rs in crore", "Rs lakh", "Rs thousand"), else nothing is read;
- each line is found by its label and must hold exactly one figure per column ("-" or "NIL" is a column with no figure, read as 0 where the
  format allows a blank: exceptional and extraordinary items);
- per column, the format's own sums must tie: total income = interest earned + other income; total expenditure = interest expended +
  operating expenses; operating profit = total income - total expenditure; profit before tax = operating profit - provisions - exceptional;
  net profit from ordinary activities = profit before tax - tax; net profit = that - extraordinary; and, when its parts are printed, interest
  earned = (a)+(b)+(c)+(d) and operating expenses = (i)+(ii). A column where any printed tie fails is dropped whole (counted with the tie
  that failed); a tie with a line not printed is not checked and not claimed;
- the tolerance is the rounding of the printed figures (half a unit of the last printed decimal for each figure in the sum), or 0.05% of the
  total, the larger;
- values are kept in Rs crore; net interest income is derived (interest earned - interest expended) and marked derived;
- standalone and consolidated tables are kept apart, each with its basis.
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Pattern, Sequence, Tuple

from .bank_results import _FIGURE_TOKEN, _label_of, columns, figures_only, header_dates, tokens

READER = "bank-pl-1"

_N = r"^\s*(?:\(?\d{1,2}\s*[.)]?\s*)?(?:\(?[a-z]{1,4}\)\s*|[ivxlc]{1,5}[.)]\s+)?"     # an optional row number ("10.", "(1)", "(a)", "(ii)", "IV.")


def _p(rx: str) -> Pattern[str]:
    return re.compile(_N + rx, re.I)


# (line, label); the first label that matches a line names it. Order matters: the specific before the general.
LINES: Tuple[Tuple[str, Pattern[str]], ...] = (
    ("ie_advances", _p(r"interest\s*/\s*discount\s+on\s+advances(?:\s*/\s*bills)?")),
    ("ie_investments", _p(r"income\s+on\s+investments")),
    ("ie_rbi", _p(r"interest\s+on\s+balances\s+with\s+(?:the\s+)?(?:reserve\s+bank|rbi\b)")),
    ("ie_others", _p(r"others\b(?!\s+operating)")),
    ("interest_earned", _p(r"interest\s+earned")),
    ("other_income", _p(r"other\s+income")),
    ("total_income", _p(r"total\s+income")),
    ("interest_expended", _p(r"interest\s+expended")),
    ("employee_cost", _p(r"(?:payments\s+to\s+and\s+provisions\s+for\s+)?employees?(?:\s+cost|\s+costs)?\b(?!\s+benefit)")),
    ("other_opex", _p(r"other\s+operating\s+expenses")),
    ("opex", _p(r"operating\s+expenses")),
    ("total_expenditure", _p(r"total\s+expenditure")),
    ("operating_profit", _p(r"operating\s+profit")),
    ("provisions", _p(r"provisions\s*\(?\s*other\s+than\s+tax")),
    ("exceptional", _p(r"exceptional\s+items")),
    ("pbt", _p(r"(?:net\s+)?profit\s*/?\s*\(?\s*loss\s*\)?\s+from\s+ordinary\s+activities\s+before\s+tax|profit\s*/?\s*\(?\s*loss\s*\)?\s+before\s+tax")),
    ("tax", _p(r"tax\s+expenses?\b")),
    ("pat", _p(r"net\s+profit\s*/?\s*\(?\s*loss\s*\)?\s+from\s+ordinary\s+activities\s+after\s+tax")),
    ("extraordinary", _p(r"extraordinary\s+items")),
    ("net_profit", _p(r"net\s+profit\s*/?\s*\(?\s*loss\s*\)?\s+for\s+the\s+(?:period|quarter|year)")),
)
BLANK_IS_ZERO = ("exceptional", "extraordinary")
PARTS = ("ie_advances", "ie_investments", "ie_rbi", "ie_others", "employee_cost", "other_opex")   # read for the ties, not kept as lines
# (name, result, terms): result = sum of terms, a term with "-" subtracted
TIES: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("total_income = interest_earned + other_income", "total_income", ("interest_earned", "other_income")),
    ("total_expenditure = interest_expended + opex", "total_expenditure", ("interest_expended", "opex")),
    ("operating_profit = total_income - total_expenditure", "operating_profit", ("total_income", "-total_expenditure")),
    ("pbt = operating_profit - provisions - exceptional", "pbt", ("operating_profit", "-provisions", "-exceptional")),
    ("pat = pbt - tax", "pat", ("pbt", "-tax")),
    ("net_profit = pat - extraordinary", "net_profit", ("pat", "-extraordinary")),
    ("interest_earned = (a)+(b)+(c)+(d)", "interest_earned", ("ie_advances", "ie_investments", "ie_rbi", "ie_others")),
    ("opex = (i)+(ii)", "opex", ("employee_cost", "other_opex")),
)
UNITS = (("crore", re.compile(r"\bcrores?\b|\bcr\b\.?", re.I), 1.0), ("lakh", re.compile(r"\blakhs?\b|\blacs?\b", re.I), 0.01),
         ("thousand", re.compile(r"\bthousands?\b|'000|’000", re.I), 0.0001), ("million", re.compile(r"\bmillions?\b|\bmn\b", re.I), 0.1))
_MAX_LINE = 1500


@dataclass(frozen=True)
class Format:
    """A results format: its lines (in label order), the line that opens the table and the one that closes it, the lines a table must hold,
    the lines a blank means 0 for, the lines read only for the ties, its ties, and the lines derived from others."""
    name: str
    lines: Tuple[Tuple[str, Pattern[str]], ...]
    first: Pattern[str]
    last: str
    required: Tuple[str, ...]
    blank_zero: Tuple[str, ...]
    parts: Tuple[str, ...]
    ties: Tuple[Tuple[str, str, Tuple[str, ...]], ...]
    derived: Tuple[Tuple[str, str, str], ...] = field(default=())     # (line, plus, minus): line = plus - minus, marked derived
    sums: Tuple[Tuple[str, Tuple[str, ...]], ...] = field(default=())  # (line, parts): when the line is not printed, the sum of its printed parts


BANK = Format("bank", LINES, re.compile(_N + r"interest\s+earned", re.I), "net_profit", ("interest_earned", "total_income", "pbt", "pat"),
              BLANK_IS_ZERO, (), TIES, (("nii", "interest_earned", "interest_expended"),))   # every line kept: FinEdge stores the parts too


def unit_of(text: str) -> Tuple[Optional[str], Optional[float]]:
    """The unit of a table's figures from its head ("(Rs in crore)"), and its factor to crore; (None, None) when none or two are named. Pure."""
    found = {(n, f) for n, pat, f in UNITS if pat.search(text or "")}
    return next(iter(found)) if len(found) == 1 else (None, None)


def _basis(text: str) -> str:
    low = (text or "").lower()
    c, s = low.rfind("consolidated"), low.rfind("standalone")
    return "consolidated" if c > s else "standalone"


def _lines(page: str, labels: Sequence[Tuple[str, Pattern[str]]] = LINES) -> List[str]:
    """The page's lines; a label without figures joined to the next line when that holds the rest of its label or its figures (at most four
    figure-only lines: cells the PDF put on lines of their own). Pure."""
    raw = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (page or "").splitlines()]
    raw = [ln for ln in raw if ln]
    out: List[str] = []
    i = 0
    while i < len(raw):
        ln = raw[i]
        has_fig = bool(ln.split()) and bool(_FIGURE_TOKEN.fullmatch(ln.split()[-1]))
        if not has_fig and any(p.search(ln) for _, p in labels):
            if i + 1 < len(raw) and not figures_only(raw[i + 1]) and not any(p.search(raw[i + 1]) for _, p in labels):
                ln = f"{ln} {raw[i + 1]}"
                i += 1
            k = 0
            while k < 4 and i + 1 < len(raw) and figures_only(raw[i + 1]):
                ln = f"{ln} {raw[i + 1]}"
                i += 1
                k += 1
        out.append(ln)
        i += 1
    return out


def _figures(after: str, ncols: int) -> Tuple[Optional[List[Optional[float]]], int]:
    """A row's figures after its label: the trailing figure pieces (split on whitespace, each matched whole: linear), formula brackets such
    as "(1+2)" or "(7-8-9)" removed first; exactly `ncols`, else (None, how many). Also the number of decimals printed. Pure."""
    plain = re.sub(r"\((?:\s*(?:\d{1,2}|[a-z]{1,4})\s*[-+]\s*)+(?:\d{1,2}|[a-z]{1,4})\s*\)", " ", after, flags=re.I)
    plain = re.sub(r"\((?:[^()\d]){0,80}\)", " ", plain)       # words in brackets ("(excluding provisions and contingencies)")
    parts = plain.split()
    k = len(parts)
    while k > 0 and _FIGURE_TOKEN.fullmatch(parts[k - 1]):
        k -= 1
    figs = parts[k:]
    vals = tokens(" ".join(figs))
    decimals = max((len(p.split(".")[1].rstrip(")%")) for p in figs if "." in p), default=0)
    return (vals, decimals) if len(vals) == ncols else (None, len(vals))


def _annual(cols: Sequence[date], i: int) -> bool:
    if cols[0].month == 3:
        return i in (3, 4) and len(cols) >= 5
    return i >= 3 and i == len(cols) - 1 and cols[i].month == 3 and len(cols) in (4, 6)


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """A bank results filing's profit and loss: (rows, checks). A row: {line, period, period_end, period_kind, value (Rs crore), unit_printed,
    basis, page, quote, ties, derived}. Pure: tested."""
    return read_format(pages, filed, BANK)


def read_format(pages: Sequence[Any], filed: Optional[date], fmt: Format) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """A results filing's profit and loss in format `fmt`: (rows, checks), as `read` describes. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str) -> None:
        checks[why] = checks.get(why, 0) + 1

    texts = [str(p or "") for p in pages]
    out: List[Dict[str, Any]] = []
    n = 0
    while n < len(texts):
        page = texts[n]
        lines = _lines(page, fmt.lines)
        start = next((i for i, ln in enumerate(lines) if fmt.first.search(ln)), None)
        if start is None:
            n += 1
            continue
        at = page.find(lines[start][:30])
        head = page[:at if at >= 0 else 0]
        cols = columns([d for _, d in header_dates(head)])
        back = n - 1
        while cols is None and back >= 0:
            head = texts[back] + "\n" + head
            cols = columns([d for _, d in header_dates(texts[back])])
            back -= 1
        if cols is None:
            drop("no column dates")
            n += 1
            continue
        unit, factor = unit_of(head[-3000:])
        if factor is None:
            drop("unit not clear")
            n += 1
            continue
        basis = _basis(head[-3000:])
        # the table's lines: from "interest earned" to "net profit for the period", over this page and, when it runs over, the next
        got: Dict[str, Tuple[List[Optional[float]], int, str, int]] = {}
        bad = False
        pi, li, block = n, start, lines
        while True:
            if li >= len(block):
                if fmt.last in got or pi + 1 >= len(texts) or fmt.first.search(texts[pi + 1] or ""):
                    break
                pi += 1
                block, li = _lines(texts[pi], fmt.lines), 0
                continue
            ln = block[li]
            li += 1
            if len(ln) > _MAX_LINE:
                continue
            hit = next(((key, m) for key, pat in fmt.lines for m in [pat.search(ln)] if m), None)
            if not hit:
                continue
            key, m = hit
            if key in got:
                continue
            vals, dec = _figures(ln[m.end():], len(cols))
            if vals is None:
                if dec == 0 and not any(_FIGURE_TOKEN.fullmatch(x) for x in ln[m.end():].split()):
                    continue                                    # a heading line ("Interest earned" before its parts)
                drop(f"{key}: {dec} figures for {len(cols)} columns")
                bad = True
                break
            got[key] = (vals, dec, ln, pi + 1)
            if key == fmt.last:
                break
        n = pi + 1
        if bad:
            continue
        if not set(fmt.required) <= set(got):
            drop(f"not a {fmt.name} profit and loss table")
            continue
        for i, end in enumerate(cols):
            annual = _annual(cols, i)
            if i >= 3 and not annual:
                continue
            if filed and end > filed:
                drop("a period after the filing")
                continue
            period = f"FY{end.year % 100:02d}" if annual else _label_of(end)

            def val(key: str) -> Optional[float]:
                if key not in got:
                    for line, parts_ in fmt.sums:
                        if line == key and any(p in got for p in parts_):
                            vs_ = [val(p) for p in parts_]
                            return None if any(x is None for x in vs_) else sum(vs_)
                    return 0.0 if key in fmt.blank_zero else None      # a line the format lets a company leave out: 0
                v = got[key][0][i]
                return 0.0 if v is None and key in fmt.blank_zero else v

            def dec(key: str) -> int:
                if key in got:
                    return got[key][1]
                return max([got[p][1] for line, ps in fmt.sums if line == key for p in ps if p in got], default=0)

            passed: Dict[str, List[str]] = {}
            failed = ""
            for name, res, terms in fmt.ties:
                if res not in got and any(line == res for line, _ in fmt.sums) and all(t.lstrip("-") in dict(fmt.sums)[res] for t in terms):
                    continue                                    # a total worked out from these very parts: no tie to claim
                r = val(res)
                parts = [(t.lstrip("-"), t.startswith("-")) for t in terms]
                vs = [val(k) for k, _ in parts]
                if r is None or any(v is None for v in vs):
                    continue
                total = sum(-v if neg else v for v, (_, neg) in zip(vs, parts))
                step = 10 ** -max([dec(res)] + [dec(k) for k, _ in parts])
                tol = max(0.5 * step * (len(parts) + 1), 0.0005 * abs(r))
                if abs(total - r) > tol + 1e-9:
                    failed = name
                    break
                passed.setdefault(res, []).append(name)
            if failed:
                drop(f"{period} {basis}: {failed} does not tie")
                continue
            for key, (vals, _, quote, pg) in got.items():
                if key in fmt.parts:
                    continue
                v = val(key)
                if v is None:
                    continue
                out.append({"line": key, "period": period, "period_end": end, "period_kind": "year" if annual else "quarter",
                            "value": round(v * factor, 4), "unit_printed": unit, "basis": basis, "page": pg, "quote": quote[:300],
                            "ties": passed.get(key, []), "derived": False})
            for line, ps in fmt.sums:
                v = val(line)
                if line not in got and v is not None:
                    out.append({"line": line, "period": period, "period_end": end, "period_kind": "year" if annual else "quarter",
                                "value": round(v * factor, 4), "unit_printed": unit, "basis": basis, "page": got[next(p for p in ps if p in got)][3],
                                "quote": " + ".join(p.replace("_", " ") for p in ps if p in got), "ties": passed.get(line, []), "derived": True})
            for line, plus, minus in fmt.derived:
                a_, b_ = val(plus), val(minus)
                if a_ is not None and b_ is not None:
                    out.append({"line": line, "period": period, "period_end": end, "period_kind": "year" if annual else "quarter",
                                "value": round((a_ - b_) * factor, 4), "unit_printed": unit, "basis": basis, "page": got[plus][3],
                                "quote": f"{plus.replace('_', ' ')} - {minus.replace('_', ' ')}", "ties": [], "derived": True})
    return out, checks


# ---------------------------------------------------------------------------------------------------- RESULTS-READER's table shape (#2156)
# Each reader's lines as FinEdge names them (the provider's bank and Division III rows), so the tables go through normalize/statements and its
# guards unchanged, as RESULTS-READER's resultsread/pl.py tables do. A line with no FinEdge field (operating expenses, operating profit, the
# profit from ordinary activities) is checked in the ties and listed under "lines", never put in the FinEdge row.
BANK_FIELDS = {"interest_earned": "interestEarned", "ie_advances": "interestOrDiscountOnAdvancesOrBills", "ie_investments": "revenueOnInvestments",
               "ie_rbi": "interestOnBalancesWithRBIAndOthers", "ie_others": "otherInterest", "other_income": "otherIncome", "total_income": "income",
               "interest_expended": "interestExpended", "employee_cost": "employeesCost", "other_opex": "otherOperatingExpenses",
               "total_expenditure": "expenditureExcludingProvisions", "provisions": "provisionsForLoanLoss", "exceptional": "exceptionalItems",
               "pbt": "profitLossBeforeTax", "tax": "taxExpense", "extraordinary": "extraordinaryItems", "net_profit": "profitLossForThePeriod"}
CRORE = 10_000_000


def _kind(cols_end: date, first: date, annual: bool) -> str:
    return "FY" if annual else "Q"


def tables(pages: Sequence[Any], filed: Optional[date], fmt: Format, reader: str, fields: Dict[str, str],
           owners_from: str, known: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
    """The filing's tables in RESULTS-READER's shape (resultsread/pl.py: read): one per basis, {reader, basis, unit, faceValue, columns:
    [{periodEnd, kind, ties, row, lines}], dropped, counts {kept, dropped, labelInferred}, notRead, page}. A row holds FinEdge's fields in
    rupees; a standalone table's owners' profit is its profit for the period, as RESULTS-READER does. This reader names no row by its place,
    so labelInferred is always 0. Pure: tested."""
    rows, checks = read_format(pages, filed, fmt)
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        tab = out.setdefault(r["basis"], {"reader": reader, "basis": r["basis"], "unit": r["unit_printed"], "faceValue": None, "columns": [],
                                          "dropped": [], "counts": {"kept": 0, "dropped": 0, "labelInferred": 0,
                                                                    "labelInferredBy": {"layout": 0, "ties": 0}},
                                          "notRead": [], "page": r["page"], "labelled": []})
        tab["page"] = min(tab["page"], r["page"])
        col = next((c for c in tab["columns"] if c["periodEnd"] == r["period_end"].isoformat() and c["kind"] == ("FY" if r["period_kind"] == "year" else "Q")), None)
        if col is None:
            col = {"periodEnd": r["period_end"].isoformat(), "kind": "FY" if r["period_kind"] == "year" else "Q", "ties": {}, "row": {}, "lines": {}}
            tab["columns"].append(col)
        for t in r["ties"]:
            col["ties"][t] = True
        if r["derived"]:
            col["lines"][r["line"]] = {"value": r["value"], "derived": True, "from": r["quote"]}
            if r["line"] in dict(fmt.sums) and fields.get(r["line"]):   # a total summed from its printed parts (tax = current + deferred), as
                col["row"][fields[r["line"]]] = round(r["value"] * CRORE, 2)   # RESULTS-READER fills taxExpense; never a difference (NII)
                tab["counts"]["kept"] += 1
            continue
        fe = fields.get(r["line"])
        if fe and fe not in tab["labelled"]:
            tab["labelled"].append(fe)                     # every kept row here was found by its own label (`known` is never needed)
        if fe:
            col["row"][fe] = round(r["value"] * CRORE, 2)
            tab["counts"]["kept"] += 1
        else:
            col["lines"][r["line"]] = {"value": r["value"], "derived": False}
    for tab in out.values():
        for col in tab["columns"]:
            if tab["basis"] == "standalone" and owners_from in col["row"]:
                col["row"].setdefault("profitOrLossAttributableToOwners", col["row"][owners_from])
        tab["columns"].sort(key=lambda c: (c["kind"] != "Q", c["periodEnd"]), reverse=False)
    for why, n in checks.items():
        basis = "consolidated" if "consolidated" in why else "standalone"
        tab = out.get(basis)
        if tab is not None:
            tab["dropped"].append({"column": None, "field": None, "reason": why, "count": n})
            tab["counts"]["dropped"] += n
    return list(out.values())


def bank_tables(pages: Sequence[Any], known: Optional[Sequence[str]] = None, filed: Optional[date] = None) -> List[Dict[str, Any]]:
    """A bank's results filing in RESULTS-READER's table shape (their contract: read(pages, known=None) -> [table]). `known` (the previous
    filing's labelled rows) is accepted and not needed: this reader names no row by its place. Pure: tested."""
    return tables(pages, filed, BANK, READER, BANK_FIELDS, "profitLossForThePeriod", known)
