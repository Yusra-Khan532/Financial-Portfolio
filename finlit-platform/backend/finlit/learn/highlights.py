"""Task #890 (FinLit AI A14, UPGRADE-PLAN.md layer L4, step b): the Key highlights box at the top of a deep report, built by code from the figures
FinLit keeps for the report. No model writes it and nothing is estimated.

Five to seven figures (eight in a bank box, with its net interest income), each with its period and source, from two stores the nightly learn-docs run already fills:
  - `doc_figures` (learn/figures.py): how many listed companies, their market value together, the five largest's share, the median P/E on the
    report's own basis (last four quarters' profit attributable to shareholders), how many rose over a year, and, for lenders, how many trade
    below book value. Prices of the figures' date.
  - `doc_facts` (learn/nightfacts.py): the latest quarter's summed revenue (a bank's: interest earned) and net profit of the largest companies with
    five quarters, each against the same quarter a year earlier; for banks, also their combined net interest income (interest earned less
    interest expended) over the same banks and quarters, with any bank left out named (M6-07, 23 Dec 2026: a bank box may then hold eight).
A figure a store does not hold is left out; while the night's facts are missing, the median 1-year return fills the fifth place; the box needs at least five, else it is not shown (the written Key highlights section stays the
report's summary). A group of 1 to 4 listed companies (the coordinator, 23 Dec 2026) gets a box of 3 figures or more, with only what such a group
really has: no five-largest share, no "how many rose" count (its median return instead), and for one company its own P/E and return. Describes, never advises.
"""
from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

from ..normalize.common import quarter_back
from . import figures, measures, pack

log = logging.getLogger(__name__)

MIN_ITEMS, MAX_ITEMS = 5, 7
SMALL_GROUP, SMALL_MIN_ITEMS = 4, 3   # a group of 1 to 4 listed companies: a box of 3 figures or more (the coordinator, 23 Dec 2026)
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
SRC_VALUE = figures.SOURCE
SRC_RESULTS = "FinLit data: each company's quarterly results as filed with the exchanges (consolidated where filed)"


def _n(v: Any) -> Optional[float]:
    try:
        return None if v is None or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def quarter_words(q: str) -> str:
    """'Sep 2026' (the quarter's last month) as 'Jul–Sep 2026'; anything else as it is."""
    parts = (q or "").split()
    if len(parts) != 2 or parts[0] not in MONTHS:
        return q or ""
    i = MONTHS.index(parts[0])
    first = MONTHS[(i - 2) % 12]
    year = int(parts[1]) - (1 if i < 2 else 0) if parts[1].isdigit() else parts[1]
    return f"{first}–{parts[0]} {parts[1]}" if i >= 2 else f"{first} {year}–{parts[0]} {parts[1]}"


def day_words(iso: Optional[str]) -> str:
    """'17 Dec 2026' from '2026-12-17'."""
    if not iso or len(iso) < 10:
        return iso or ""
    y, m, d = iso[:10].split("-")
    return f"{int(d)} {MONTHS[int(m) - 1]} {y}"


def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round(100 * (a / b - 1), 1) if a is not None and b and b > 0 else None


def _signed(p: float) -> str:
    return f"+{p:.1f}%" if p >= 0 else f"−{abs(p):.1f}%"


def build(figs: Optional[Dict[str, Any]], facts: Optional[Dict[str, Any]], lender: str = "") -> List[Dict[str, Any]]:
    """The box's items in reading order: {key, label, value, period, source}. `lender`: "all" (every company reports as a lender), "some" (a
    mixed group) or ""."""
    g = (figs or {}).get("group") or {}
    on = day_words((figs or {}).get("as_of"))
    prices = f"Prices of {on}" if on else "Latest prices"
    items: List[Dict[str, Any]] = []

    def add(key: str, label: str, value: str, period: str, source: str) -> None:
        items.append({"key": key, "label": label, "value": value, "period": period, "source": source})

    n, total = g.get("companies"), _n(g.get("total_value_cr"))
    small = bool(n) and n <= SMALL_GROUP          # 1 to 4 companies: only the figures such a group really has
    one = n == 1
    if n and total:
        add("size", "Listed company and its market value" if one else "Listed companies and their market value",
            f"{n} {'company' if one else 'companies'}, ₹{figures.inr(total)} Cr", prices, SRC_VALUE)
    if _n(g.get("top5_share_pct")) is not None and not small:      # with five or fewer, the five largest hold it all: says nothing
        add("top5", "Share of that value with the five largest", f"{_n(g['top5_share_pct']):.1f}%", prices, SRC_VALUE)

    qs = (facts or {}).get("quarter_sums") or {}
    qp = qs.get("quarters") or []
    if len(qp) == 5:
        first = "Interest earned" if lender == "all" else "Revenue"
        k = qs.get("companies")
        for key, label, series in (("revenue", f"{first} in the latest quarter", qs.get("revenue")), ("profit", "Net profit in the latest quarter", qs.get("net_profit"))):
            v = series or []
            if len(v) == 5 and _n(v[-1]) is not None:
                yoy = _pct(_n(v[-1]), _n(v[0])) if quarter_back(None, qp, 4) == 0 else None      # the first of the five is a year earlier only when none is skipped
                value = f"₹{figures.inr(_n(v[-1]))} Cr" + (f", {_signed(yoy)} on a year earlier" if yoy is not None else "")
                who = ("its results" if k == 1 else f"the {k} companies with five quarters of results") if small else f"the {k} largest with five quarters of results"
                add(key, label, value, f"{quarter_words(qp[-1])}, {who}", SRC_RESULTS)
            if key == "revenue" and lender == "all":
                nii_line(qs, qp, k, add)

    pe, with_pe = _n(g.get("median_pe_ttm")), g.get("with_pe_ttm")
    if pe is not None and with_pe:
        if with_pe == 1 and one:
            add("pe", "P/E (last four quarters' profit attributable to shareholders)", f"{pe:.1f}×", f"{prices}, its last four quarters", SRC_VALUE)
        else:
            add("pe", "Median P/E (last four quarters' profit attributable to shareholders)", f"{pe:.1f}×", f"{prices}, {with_pe} companies with four quarters and a profit", SRC_VALUE)
    rose, of = g.get("rose_1y"), g.get("with_return_1y")
    if rose is not None and of and not small:      # "1 of 3 rose" says little of so few: their median return below instead
        add("rose", "Companies whose share price rose over the past year", f"{rose} of {of}", f"Year to {on}, companies worth ₹100 Cr or more" if on else "Past year", SRC_VALUE)
    below, with_pb = g.get("below_book"), g.get("with_pb")
    if lender and below is not None and with_pb:
        add("book", "Companies trading below their book value", f"{below} of {with_pb}", prices, SRC_VALUE)
    # launch check, 21 Dec 2026: a report whose nightly facts are not worked out yet has no quarter lines, so a non-lender had 4 figures and no
    # box; the group's median 1-year share-price return (the same night's figures) fills the fifth place only then
    med = _n(g.get("median_return_1y"))
    if (small or len(items) < MIN_ITEMS) and med is not None and of:
        if one:
            add("median_ret", "Share-price return over the past year", _signed(med), f"Year to {on}" if on else "Past year", SRC_VALUE)
        else:
            add("median_ret", "Median share-price return over the past year", _signed(med),
                f"Year to {on}, the {of} companies worth ₹100 Cr or more with a year of prices" if on else "Past year", SRC_VALUE)
    cap = MAX_ITEMS + 1 if any(i["key"] == "nii" for i in items) else MAX_ITEMS   # a bank box keeps its below-book line beside its NII
    return items[:cap] if len(items) >= (SMALL_MIN_ITEMS if small else MIN_ITEMS) else []


def nii_line(qs: Dict[str, Any], qp: List[str], k: Any, add) -> None:
    """M6-07 (run 6, 23 Dec 2026): the banks' combined net interest income (interest earned less interest expended) in the latest quarter, over
    the same banks and quarters as the interest earned line, against the same quarter a year earlier; a bank left out is named."""
    v, n, out = qs.get("net_interest_income") or [], qs.get("nii_companies") or 0, qs.get("nii_left_out") or []
    if len(v) != 5 or not n or _n(v[-1]) is None:
        return
    yoy = _pct(_n(v[-1]), _n(v[0])) if quarter_back(None, qp, 4) == 0 else None      # the first of the five is a year earlier only when none is skipped
    value = f"₹{figures.inr(_n(v[-1]))} Cr" + (f", {_signed(yoy)} on a year earlier" if yoy is not None else "")
    period = (f"{quarter_words(qp[-1])}, the same {n} banks as the interest earned line" if not out else
              f"{quarter_words(qp[-1])}, {n} of the {k} banks in the interest earned line (left out, interest expended not filed: {', '.join(out)})")
    add("nii", "Net interest income in the latest quarter (interest earned less interest expended)", value, period, SRC_RESULTS)


async def for_doc(conn, d: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """{"items": [...], "as_of": date of the figures} for a deep report, else None. Never raises."""
    doc_id = d.get("doc_id") or ""
    if doc_id not in pack.deep_ids():
        return None
    from .. import jsonx
    try:
        figs = await figures.read(conn, doc_id)
        raw = await conn.fetchval("SELECT facts FROM doc_facts WHERE doc_id = $1", doc_id)
        facts = (jsonx.loads(raw) if isinstance(raw, (str, bytes)) else raw) if raw is not None else None
    except Exception:
        log.exception("key highlights: %s not read", doc_id)
        return None
    m = (facts or {}).get("measures") or {}
    industry = d.get("industry") or d.get("name") or ""
    lender = "all" if (measures.is_lender(industry) or str(m.get("revenue", "")).startswith("interest earned")) else "some" if "lender" in m else ""
    items = build(figs, facts, lender)
    return {"items": items, "as_of": (figs or {}).get("as_of")} if items else None
