"""Task #896: the EPS a company reported, read by rules (no model) from the text of its own results filing or annual report that FinLit already
keeps (document_pages, migration 115).

Seen 20 Dec 2026 (M5 Q5): FinLit's FY21 EPS for Reliance was Rs 36.33, the provider's figure, restated onto a later share count; the company's own
annual report printed Rs 76.4 (Rs 38.20 after the 1:1 bonus of Oct 2024), so a growth rate from the provider's figure read 10.4% where the company's
own figures give 9.3%. This reader keeps what the company printed, beside the provider's figure, never in its place.

What is read, page by page:
- an EPS block: a line naming earnings per (equity) share, then its "Basic" and "Diluted" lines (or one "Basic and diluted" line), each with one
  figure per column of the table; a block for continuing or discontinued operations only is left alone;
- the table's columns: SEBI's results shape (the quarter, the quarter before, the same quarter a year ago, then the half year or nine months, then
  the year; a fourth-quarter filing has the year and the year before), or two or more year columns (31 March 2021 and 31 March 2020, 2020-21
  and 2019-20, as an annual report's statement of profit and loss and its multi-year highlights print them);
- the basis: consolidated or standalone, from the page's head (or the page before); a filing that never says "consolidated" is standalone.

A value is kept only when it checks out against the same page (each check tested, tests/test_reported_eps_896.py):
1. weighted shares: the page states the weighted average number of shares and the profit; profit / weighted shares is the EPS (to its rounding,
   in any unit: the two must differ by a power of ten only);
2. share capital: the page states the paid-up equity share capital and the face value; profit / EPS gives a share count within 80% to 110% of
   capital / face value (a weighted count is a little under the year-end count: shares issued in the year, shares held in trusts);
3. the table itself: profit / EPS gives the same share count, within 5%, in three or more columns of the same table.
Otherwise the value is not kept and the reason is counted ("not read"). Diluted EPS is kept only when it is not above basic EPS (for a profit).
Pure functions: no database, no network.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..kpireg import bank_results as BR

READER = "reported-eps-1"

EPS_HEAD = re.compile(r"earnings?\s+per\s+(?:equity\s+)?share|\bE\.?P\.?S\.?\b", re.I)
BASIC = re.compile(r"\bbasic\b", re.I)
DILUTED = re.compile(r"\bdiluted\b", re.I)
PART_OPS = re.compile(r"\b(?:continuing|discontinued)\b", re.I)
BOTH_OPS = re.compile(r"continuing\s+(?:and|&)\s+discontinued", re.I)
OWNERS = re.compile(r"(?:owners|equity\s+(?:share)?holders|shareholders)\s+of\s+the\s+(?:company|parent|holding\s+company)", re.I)
ATTRIB = re.compile(r"attributable\s+to", re.I)
PROFIT = re.compile(r"^(?:net\s+)?profit\s*(?:/\s*\(?loss\)?\s*)?(?:after\s+tax(?:es)?\s*)?(?:for\s+the\s+(?:period|year|quarter)|after\s+tax)|"
                    r"^net\s+profit\b", re.I)
NOT_PROFIT = re.compile(r"comprehensive|before\s+tax|continuing|discontinued|exceptional|share\s+of|margin|%|ratio", re.I)
CAPITAL = re.compile(r"(?:paid[\s-]*up\s+)?equity\s+share\s+capital", re.I)
WEIGHTED = re.compile(r"weighted\s+average\s+(?:number\s+of\s+)?(?:equity\s+)?shares", re.I)
FACE = (re.compile(r"face\s+value\s*(?:of|:|-)?\s*(?:rs\.?|₹|inr|re\.?)?\s*(\d+(?:\.\d+)?)", re.I),
        re.compile(r"(?:rs\.?|₹|re\.?|inr)\s*(\d+(?:\.\d+)?)\s*(?:/-\s*)?each", re.I))
PAREN_WORDS = re.compile(r"\((?=[^)]*[A-Za-z₹+])[^)]*\)")         # "(in ₹)", "(Face value of ₹ 10 each)", "(not annualised)": not figures
YEAR_SPAN = re.compile(r"\b(?:FY\s?)?(20\d{2})\s*[-–/]\s*(\d{2}|20\d{2})\b")
HEAD_CHARS = 700
LO, HI = 0.80, 1.10        # profit / EPS against capital / face value
SAME = 0.05                # the share count of three columns of one table


def _clean(line: str) -> str:
    return PAREN_WORDS.sub(" ", line)


def figures(text: str, cols: int) -> Optional[List[Optional[float]]]:
    """The figures of a line after its label, one per column (None for "-", "NIL"), or None when they do not make one per column. A leading note
    number (a statement's "Note" column: "Basic (in ₹) 30 76.40 63.49") is dropped. Pure."""
    raw = [(m.group(0).strip()) for m in BR._TOKEN.finditer(_clean(text))]
    vals = BR.tokens(_clean(text))
    if len(vals) == cols + 1 and raw and re.fullmatch(r"\d{1,3}", raw[0]) and any(t and "." in t for t in raw[1:]):
        vals = vals[1:]
    return vals if len(vals) == cols else None


def _lines(page: str) -> List[str]:
    out: List[str] = []
    for ln in (page or "").splitlines():
        ln = re.sub(r"[ \t]+", " ", ln).strip()
        if ln:
            out.append(BR._ROMAN.sub("", ln))
    return out


def _fy_of(end: date) -> str:
    return f"FY{(end.year + (1 if end.month > 3 else 0)) % 100:02d}"


def _year_cols(text: str) -> Optional[List[date]]:
    """Two or more year columns from the text before the EPS line: 31 March dates a year apart, or year spans (2020-21). The run nearest the EPS
    line wins (a page title's date is not a column). Pure."""
    marches = [d for _, d in BR.dates_in(text) if (d.month, d.day) == (3, 31)]
    best: Optional[List[date]] = None
    run: List[date] = []
    for d in marches:
        if run and abs(d.year - run[-1].year) == 1 and (len(run) < 2 or (d.year - run[-1].year) == (run[-1].year - run[-2].year)):
            run.append(d)
        else:
            run = [d]
        if len(run) >= 2:
            best = list(run)
    spans: List[date] = []
    for m in YEAR_SPAN.finditer(text):
        a, b = int(m.group(1)), int(m.group(2))
        end = b if b > 100 else (a // 100) * 100 + b
        if end == a + 1:
            spans.append(date(end, 3, 31))
    run = []
    for d in spans:
        if run and abs(d.year - run[-1].year) == 1 and (len(run) < 2 or (d.year - run[-1].year) == (run[-1].year - run[-2].year)):
            run.append(d)
        else:
            run = [d]
        if len(run) >= 2 and (best is None or len(run) >= len(best)):
            best = list(run)
    return best


def columns(text: str) -> Optional[Tuple[List[date], List[str]]]:
    """(column dates, column kinds) for the table whose head is in `text`: kinds are quarter, ytd (half year or nine months) and year. Pure."""
    found = [d for _, d in BR.dates_in(text)]
    cols = BR.columns(found)
    if cols:
        d0 = cols[0]
        kinds = ["quarter"] * 3
        rest = cols[3:]
        if d0.month == 3 and len(rest) == 2:
            kinds += ["year", "year"]
        else:
            if len(rest) >= 2 and rest[0] == d0:
                kinds += ["ytd", "ytd"]
                rest = rest[2:]
            if rest:
                kinds += ["year"]
        return cols, kinds
    years = _year_cols(text)
    if years:
        return years, ["year"] * len(years)
    return None


def _basis(head: str, whole: str) -> Optional[str]:
    h = head.lower()
    if "consolidated" in h and "standalone" not in h:
        return "consolidated"
    if "standalone" in h and "consolidated" not in h:
        return "standalone"
    if "consolidated" not in whole.lower():
        return "standalone"            # a filing that never names consolidated results has only its own (standalone) figures
    return None


def face_value(text: str) -> Optional[float]:
    for rx in FACE:
        m = rx.search(text or "")
        if m:
            v = float(m.group(1))
            if 0 < v <= 1000:
                return v
    return None


def _eps_block(lines: Sequence[str], cols: int) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """The first EPS block of a page: {"basic": [...], "diluted": [...] or None, "quote": str, "at": index}, or (None, why). Pure."""
    why = None
    i = 0
    while i < len(lines):
        ln = lines[i]
        head = EPS_HEAD.search(ln)
        if not head:
            i += 1
            continue
        if PART_OPS.search(ln) and not BOTH_OPS.search(ln):
            why = why or "EPS printed for continuing or discontinued operations only"
            i += 1
            continue
        basic = diluted = None
        quote: List[str] = []
        for j in range(i, min(i + 5, len(lines))):
            cur = lines[j]
            if j > i and EPS_HEAD.search(cur) and not (BASIC.search(cur) or DILUTED.search(cur)):
                break
            b, d = BASIC.search(cur), DILUTED.search(cur)
            if not (b or d):
                continue
            label_end = max(m.end() for m in (b, d, head if j == i else None) if m)
            vals = figures(cur[label_end:], cols)
            if vals is None:
                why = why or f"the EPS line does not hold one figure for each of the {cols} columns"
                continue
            quote.append(cur[:300])
            if b and d:
                basic = basic or vals
                diluted = diluted or vals
            elif b and basic is None:
                basic = vals
            elif d and diluted is None:
                diluted = vals
            if basic is not None and diluted is not None:
                break
        label = None
        if basic is None and not (BASIC.search(ln) or DILUTED.search(ln)):
            vals = figures(ln[head.end():], cols)
            if vals is not None and any(v is not None for v in vals):
                # one EPS line that does not say basic or diluted (a multi-year highlights table): kept as basic, and said so with the value
                basic, quote, label = vals, [ln[:300]], "printed as one EPS line, without saying basic or diluted; kept as basic"
        if basic is None:
            i += 1
            continue
        return {"basic": basic, "diluted": diluted, "quote": " | ".join(quote), "at": i, "label": label}, None
    return None, why or "no EPS line"


def _line_values(lines: Sequence[str], rx: "re.Pattern[str]", cols: int, start_only: bool = False,
                 skip: Optional["re.Pattern[str]"] = None) -> Optional[List[Optional[float]]]:
    for ln in lines:
        m = rx.search(ln)
        if not m or (start_only and m.start() > 12) or (skip and skip.search(ln)):
            continue
        vals = figures(ln[m.end():], cols)
        if vals is not None:
            return vals
    return None


def profit_line(lines: Sequence[str], cols: int) -> Tuple[Optional[List[Optional[float]]], str]:
    """The profit the EPS is earned on: the owners' share of profit (not of other or total comprehensive income) when the page gives it, else the
    profit for the period. (figures, which). Pure."""
    context = ""
    for ln in lines:
        if ATTRIB.search(ln):
            context = ln
        m = OWNERS.search(ln)
        if not m:
            continue
        if re.search(r"comprehensive", ln, re.I) or (re.search(r"comprehensive", context, re.I) and not ATTRIB.search(ln)):
            continue
        if not (ATTRIB.search(ln) or ATTRIB.search(context) or re.search(r"profit", ln, re.I)):
            continue
        vals = figures(ln[m.end():], cols)
        if vals is not None:
            return vals, "owners"
    return _line_values(lines, PROFIT, cols, start_only=True, skip=NOT_PROFIT), "profit"


def _close_power_of_ten(ratio: float, slack: float) -> bool:
    if ratio <= 0:
        return False
    import math
    k = round(math.log10(ratio))
    return abs(ratio / (10 ** k) - 1) <= slack


def check(eps: float, i: int, ctx: Dict[str, Any]) -> Tuple[Optional[str], Optional[str]]:
    """(how it checked out, None) or (None, why not) for the EPS of column i. ctx: profit, which, weighted, capital, face, counts. Pure."""
    if eps == 0:
        return None, "EPS of 0.00: nothing to check it against"
    slack = 0.005 / abs(eps) + 0.001                                   # the EPS is printed to two decimals
    profit = (ctx.get("profit") or [None] * (i + 1))[i]
    if profit is None:
        return None, "no profit line in the same table to check it against"
    if profit == 0 or (profit > 0) != (eps > 0):
        return None, "the EPS and the profit it is earned on do not have the same sign"
    w = (ctx.get("weighted") or [None] * (i + 1))[i]
    if w:
        if _close_power_of_ten(eps / (profit / w), slack):
            return f"profit ÷ the weighted average shares stated gives this EPS ({ctx['which']} profit {profit:,.2f}; shares {w:,.0f})", None
        return None, "profit ÷ the weighted average shares stated does not give this EPS"
    cap, face = (ctx.get("capital") or [None] * (i + 1))[i], ctx.get("face")
    implied = profit / eps
    if cap and face:
        ratio = implied / (cap / face)
        if LO - slack <= ratio <= HI + slack:
            return (f"profit ÷ EPS = {implied:,.2f} (in the table's unit) against share capital ÷ face value = {cap / face:,.2f} "
                    f"({abs(ratio - 1) * 100:.1f}% apart)"), None
        return None, f"profit ÷ EPS is not within {LO:.0%} to {HI:.0%} of the share count from capital ÷ face value"
    counts = [c for c in (ctx.get("counts") or []) if c]
    if len(counts) >= 3:
        mid = sorted(counts)[len(counts) // 2]
        if abs(implied / mid - 1) <= SAME + slack and sum(1 for c in counts if abs(c / mid - 1) <= SAME) >= 3:
            return f"profit ÷ EPS gives the same share count in {len(counts)} columns of the table (within {SAME:.0%})", None
        return None, "profit ÷ EPS does not give the same share count across the table's columns"
    return None, "no share capital, face value or weighted shares on the page, and too few columns to compare"


def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The reported EPS of one results filing or annual report: (values, checks). Each value: period_kind (year | quarter), period ("FY21",
    "Q4 FY21"), fiscal_year, period_end, basis, eps_basic, eps_diluted (or None), page, quote, checked (how it checked out), role (current: the
    filing's own period; comparative: an earlier period printed beside it). `checks` counts each value not kept, by reason. Pure: tested."""
    checks: Dict[str, int] = {}

    def drop(why: str, n: int = 1) -> None:
        checks[why] = checks.get(why, 0) + n

    texts = [str(p or "") for p in pages]
    whole_has_cons = any("consolidated" in t.lower() for t in texts)
    got: Dict[Tuple[str, date, str], Dict[str, Any]] = {}
    for n, page in enumerate(texts, 1):
        low = page.lower()
        if "per share" not in low and "per equity share" not in low and "eps" not in low:
            continue
        lines = _lines(page)
        if not any(EPS_HEAD.search(ln) for ln in lines):
            continue
        prev = texts[n - 2] if n > 1 else ""
        own_head = page[:HEAD_CHARS].lower()
        block = shape = None
        why: Optional[str] = None
        for at, ln in enumerate(lines):                   # each EPS line in turn: the table head above it, then its block
            if not EPS_HEAD.search(ln):
                continue
            shape = columns("\n".join(lines[:at])) or (columns(prev) if prev else None)
            if shape is None:
                why = why or "no column dates for the EPS table"
                continue
            block, w = _eps_block(lines[at:], len(shape[0]))
            if block is not None:
                break
            why = why or w
        if block is None or shape is None:
            drop(why or "no EPS line")
            continue
        cols, kinds = shape
        if filed and cols and max(cols) > filed:
            drop("a column dated after the filing")
            continue
        head = page[:HEAD_CHARS] if ("standalone" in own_head or "consolidated" in own_head or not prev) else prev[:HEAD_CHARS]
        basis = _basis(head, "consolidated" if whole_has_cons else "")
        if basis is None:
            drop("the page does not say consolidated or standalone")
            continue
        both = lines if n == 1 else _lines(prev) + lines
        profit, which = profit_line(both, len(cols))
        ctx = {"profit": profit, "which": which,
               "weighted": _line_values(both, WEIGHTED, len(cols)),
               "capital": _line_values(both, CAPITAL, len(cols), skip=re.compile(r"other\s+equity|reserves", re.I)),
               "face": face_value(page) or face_value(prev) or face_value("\n".join(texts))}
        if profit:
            ctx["counts"] = [p / e if (p is not None and e) else None for p, e in zip(profit, block["basic"])]
        for i, (end, kind) in enumerate(zip(cols, kinds)):
            if kind == "ytd":
                continue
            eps = block["basic"][i]
            if eps is None:
                continue
            how, why = check(eps, i, ctx)
            if how is None:
                drop(why or "did not check out")
                continue
            dil = (block["diluted"] or [None] * len(cols))[i]
            if dil is not None and eps > 0 and dil > eps + 0.005:
                drop("diluted EPS above basic EPS: diluted not kept")
                dil = None
            role = "current" if end == max(cols) else "comparative"       # the filing's own period; else one printed beside it
            period = _fy_of(end) if kind == "year" else BR._label_of(end)
            row = {"period_kind": kind, "period": period, "fiscal_year": _fy_of(end), "period_end": end, "basis": basis,
                   "eps_basic": round(eps, 4), "eps_diluted": None if dil is None else round(dil, 4), "page": n,
                   "quote": block["quote"][:300], "checked": (how + ("; " + block["label"] if block.get("label") else ""))[:500], "role": role}
            key = (kind, end, basis)
            if key not in got:
                got[key] = row
            elif abs(got[key]["eps_basic"] - row["eps_basic"]) > 0.005:
                drop("two different EPS for the same period and basis in one document: neither kept")
                got[key] = {**got[key], "conflict": True}
    out = [r for r in got.values() if not r.get("conflict")]
    return sorted(out, key=lambda r: (r["basis"], r["period_kind"], r["period_end"])), checks
