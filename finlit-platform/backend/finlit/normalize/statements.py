"""Profit & loss, balance sheet and cash flow -> compact column-oriented tables in ₹ crore.

Output shape (oldest period first, so charts can draw left to right):

    {"unit": "Cr", "periods": ["FY21", ..., "FY26"], "periodEnds": [...],
     "rows": {"revenue": [..], "net_profit": [..], ...}}
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Dict, List, Optional, Tuple

from . import duplicates
from .common import crore, fiscal_year_label, parse_date, quarter_label, rnd, sum_present, to_number, year_end_label

Row = Dict[str, Any]
log = logging.getLogger("finlit.statements")

# ONE set of definitions for the whole site (stock page, quarter results, screener, ratios, exports, FinLit IQ). They follow the
# Indian convention (the one Screener.in and company filings use), and the stock page explains them next to the numbers:
#   Revenue          = revenue from operations (a lender: interest earned plus fees; an insurer: premiums and investment income)
#   Total expenses   = every cost the company reports, INCLUDING interest and depreciation (as the provider and the filing give it)
#   Operating profit = Revenue - (Total expenses - Interest - Depreciation). Before interest, depreciation and other income: the EBITDA.
#                      Other income is NOT in it. A lender's: total income - operating expenses, before provisions.
#   Profit before tax = Total income - Total expenses + Exceptional items          (so Operating profit + Other income - Interest
#                       - Depreciation + Exceptional items)
#   Net profit       = the profit that belongs to the company's shareholders (after minorities); EPS is on the same basis.
# Signs: costs (expenses, interest, depreciation, tax) are stored as positive amounts; a tax CREDIT is negative; profits are signed
# (a loss is negative, shown with a true minus); exceptional items are signed (a loss is negative); EPS carries the sign of net profit.


def _ordered(rows: List[Row]) -> List[Row]:
    """Sort by period end ascending and keep the last row per period (FinEdge can repeat restated periods)."""
    keyed = {}
    for row in rows or []:
        if not isinstance(row, dict):
            continue
        end = parse_date(row.get("period_end")) or (parse_date(f"{row.get('year')}-03-31") if row.get("year") else None)
        if end:
            keyed[end] = row
    return [keyed[k] for k in sorted(keyed)]


YEAR_GAP_DAYS = 548    # about 18 months: a moved year end (Siemens: six months; Gillette: nine) is not a gap; a missing year is
# 22 Dec 2026 (for #899, the coordinator: NMDC's FY19-FY24, then FY26, the provider holding no FY25): ONE missing year (two year ends about two
# years apart: more than YEAR_GAP_DAYS, at most ONE_MISSING_MAX_DAYS) is kept as a gap shown blank in its place (with_missing_years), so the run
# breaks only at two or more missing years in a row.
ONE_MISSING_MAX_DAYS = 913   # about two and a half years
MISSING_REASON = "{label} not in the data"


def unbroken(ordered: List[Row]) -> List[Row]:
    """Task #789 (found by the odd A3 session, 18 Dec 2026: SG Mart's years run FY19, then FY24 to FY26, the four years between missing): only the
    latest unbroken run of years, so a table and every growth rate worked out from it (counted back by position: "five years back") never reach
    across missing years. A run without a gap is unchanged."""
    ends = [parse_date(r.get("period_end")) or (parse_date(f"{r.get('year')}-03-31") if r.get("year") else None) for r in ordered]
    start = 0
    for i in range(1, len(ends)):
        if ends[i] and ends[i - 1] and (ends[i] - ends[i - 1]).days > ONE_MISSING_MAX_DAYS:   # two or more missing years (one: with_missing_years)
            start = i
    return ordered[start:]


def with_missing_years(table: dict) -> dict:
    """A yearly table with each single missing year put back in its place as a blank column (every row null) and listed in `missing`
    [{"period", "periodEnd", "reason"}], so a growth rate counted back by position lands on the right year and says nothing across the gap. Two
    year ends in the same month, more than YEAR_GAP_DAYS and at most ONE_MISSING_MAX_DAYS apart, have exactly one year missing between them; a
    changed year end (another month) is no gap. The same table, as it is,
    when nothing is missing."""
    ends = [parse_date(e) if e else None for e in table.get("periodEnds") or []]
    # the same year-end month on both sides: Cockerill's March 2023 then December 2024 is a changed year end (21 months), no year missing
    at = [i for i in range(1, len(ends)) if ends[i] and ends[i - 1] and ends[i].month == ends[i - 1].month
          and YEAR_GAP_DAYS < (ends[i] - ends[i - 1]).days <= ONE_MISSING_MAX_DAYS]
    if not at:
        return table
    periods, period_ends = list(table.get("periods") or []), list(table.get("periodEnds") or [])
    rows = {k: (list(v) if isinstance(v, list) else v) for k, v in (table.get("rows") or {}).items()}
    missing = list(table.get("missing") or [])
    for i in reversed(at):
        prev = ends[i - 1]
        gap_end = _year_after(prev)
        label = fiscal_year_label(gap_end)
        periods.insert(i, label)
        period_ends.insert(i, str(gap_end))
        for v in rows.values():
            if isinstance(v, list):
                v.insert(i, None)
        missing.append({"period": label, "periodEnd": str(gap_end), "reason": MISSING_REASON.format(label=label)})
    return {**table, "periods": periods, "periodEnds": period_ends, "rows": rows, "missing": sorted(missing, key=lambda m: m["periodEnd"])}


def _year_after(d):
    """The same year end one year later (29 Feb becomes 28 Feb)."""
    import calendar
    last = calendar.monthrange(d.year + 1, d.month)[1]
    return d.replace(year=d.year + 1, day=min(d.day, last)) if d.day <= last else d.replace(year=d.year + 1, day=last)


def unique_years(labels: List[Optional[str]], ends: List[Any]) -> List[Optional[str]]:
    """Task #789 (point 2): a year label names the April-March year the period ends in, so a company that moved its year end has two periods with
    one label (Siemens: the year to 30 Sep 2025 and the period to 31 Mar 2026 were both "FY26") and anything keyed by the label kept only one.
    Only then, each year under the old year end is named by the year it ended in, as the company names it (Sep 2025 -> FY25); the latest year end
    keeps the usual label. A table without a repeated label is unchanged. The ratio history takes the same names (year_label_map)."""
    named = [x for x in labels if x]
    if len(set(named)) == len(named) or not ends or not ends[-1]:
        return labels
    month = ends[-1].month
    out = [f"FY{e.year % 100:02d}" if (e and e.month != month and e.month > 3) else lab for lab, e in zip(labels, ends)]
    named = [x for x in out if x]
    return out if len(set(named)) == len(named) else labels


def year_labels(rows: List[Row]) -> List[Optional[str]]:
    """#899 (22 Dec 2026): each yearly period named by the calendar year it ends in (year_end_label: Sep 2026 -> FY26), as the company names
    it. When two periods of one table would share a name that way, the FY name goes to the period on the company's current year end (the month
    of the latest period) and the other, off-cycle one is named by its month (Siemens Energy India's period to 28 Feb 2025 beside its year to
    30 Sep 2025: "Feb 2025", "FY25"; a year end moved from March to September in 2025: "Mar 2025", "FY25"), so no name repeats and every
    statement of the company names the same period alike. Only if a name would still repeat does the table keep the April-March names (the
    rule before, fiscal_year_label + unique_years)."""
    named = [year_end_label(r.get("period_end"), r.get("year")) for r in rows]
    present = [x for x in named if x]
    if len(set(present)) == len(present):
        return named
    ends = [parse_date(r.get("period_end")) for r in rows]
    month = next((e.month for e in reversed(ends) if e), None)
    counts: Dict[str, int] = {}
    for x in present:
        counts[x] = counts.get(x, 0) + 1
    out = [quarter_label(r.get("period_end")) if (lab and counts[lab] > 1 and e and e.month != month) else lab
           for lab, e, r in zip(named, ends, rows)]
    present = [x for x in out if x]
    if len(set(present)) == len(present):
        return out
    return unique_years([fiscal_year_label(r.get("period_end"), r.get("year")) for r in rows], ends)


def year_label_map(table: dict) -> Dict[str, str]:
    """{'2025-09': 'FY25', ...}: each yearly period's end month and its label, so a yearly ratio row of the same year end gets the same name."""
    out: Dict[str, str] = {}
    for lab, end in zip(table.get("periods") or [], table.get("periodEnds") or []):
        d = parse_date(end) if end else None
        if d and lab:
            out[f"{d.year:04d}-{d.month:02d}"] = lab
    return out


def _copied_rows(every: List[Row], fields: Dict[str, Callable[[Row], Optional[float]]], kind: Optional[str]) -> Dict[int, Row]:
    """Task #907: {id(row): the earlier row it copies} over ALL the company's periods of this table (not only the ones shown, so a copy of a period
    just outside the window is still found). The rule and its reasons are in normalize/duplicates.py: the later period of an equal pair is the copy."""
    if not kind:
        return {}
    lines = [k for k in duplicates.LINES[kind] if k in fields]
    from .common import CRORE_DIGITS
    token = CRORE_DIGITS.set(7)   # 22 Dec 2026: judged on the provider's full-rupee figures (one rupee = 1e-7 crore), not two-decimal crore
    try:
        sigs = [duplicates.signature({k: fields[k](r) for k in lines}, kind, digits=7) for r in every]
    finally:
        CRORE_DIGITS.reset(token)
    return {id(every[j]): every[i] for j, i in duplicates.copies(sigs, min_equal=duplicates.COPY_MIN_EQUAL_RUPEES).items()}


def _table(rows: List[Row], period: str, fields: Dict[str, Callable[[Row], Optional[float]]], limit: int, kind: Optional[str] = None) -> dict:
    every = _ordered(rows)
    copied = _copied_rows(every, fields, kind)
    ordered = every[-limit:]
    if period != "quarterly":
        ordered = unbroken(ordered)
    label = (lambda r: quarter_label(r.get("period_end"))) if period == "quarterly" else (lambda r: year_end_label(r.get("period_end"), r.get("year")))
    labels = [label(r) for r in ordered] if period == "quarterly" else year_labels(ordered)   # #899: a year named by the year it ends in
    table = {
        "unit": "Cr",
        **({"copiesBy": "rupees"} if kind else {}),   # copies judged at full precision (_copied_rows); the read-time guard leaves them as judged
        "period": period,
        "periods": labels,
        "periodEnds": [str(parse_date(r.get("period_end")) or "") or None for r in ordered],
        "rows": {key: [fn(r) for r in ordered] for key, fn in fields.items()},
    }
    if any(id(r) in copied for r in ordered):   # task #907: each copied period shown blank, with its reason; the raw rows are left as they are
        shown = {id(r): lab for r, lab in zip(ordered, labels)}
        found = {}
        for i, r in enumerate(ordered):
            orig = copied.get(id(r))
            if orig is not None:
                found[i] = (shown.get(id(orig)) or label(orig), str(parse_date(orig.get("period_end")) or "") or None)
        table = duplicates.blank_columns(table, found)
        log.warning("%s %s: %s", period, kind, "; ".join(duplicates.describe(table["blanked"])))
    if kind:   # 22 Dec 2026: a near copy (one line patched onto an earlier period's figures) is blanked too, within the periods shown
        table, near = duplicates.guard_table(table, kind)
        if near:
            log.warning("%s %s: %s", period, kind, "; ".join(duplicates.describe(near)))
    # the near-copy guard reads the periods FinEdge sent; the missing year is inserted blank after it
    if period != "quarterly":
        table = with_missing_years(table)   # 22 Dec 2026 (#899): one missing year shown blank in its place ("FY25 not in the data")
    # Drop rows that are entirely empty or zero (FinEdge sends many structural zeros).
    table["rows"] = {k: v for k, v in table["rows"].items() if any(x not in (None, 0) for x in v)}
    return table


# ---------------------------------------------------------------- profit & loss

TOTAL_ONLY, NO_COSTS = "_totalOnly", "_noCostLines"    # upstox's marks (kept equal by a test; upstox imports this package)


def _revenue(r: Row) -> Optional[float]:
    if r.get(TOTAL_ONLY):   # task #944: the second source's row states total income only, which is never taken for revenue
        return None
    value = to_number(r.get("revenueFromOperations"))
    if not value:  # banks/NBFCs report interest earned instead
        value = sum_present(r.get("interestEarned"), r.get("feesAndCommissionIncome"), r.get("otherRevenueFromOperations"))
    if not value and no_sales_row(r):   # task #940: other income is never Revenue: 0 when the results state it as zero, blank when they state none
        return 0.0 if to_number(r.get("revenueFromOperations")) is not None else None
    if not value:  # insurers report their operating income (premiums earned plus investment income)
        value = to_number(r.get("operatingIncome")) or to_number(r.get("income")) or to_number(r.get("premiumEarned")) or to_number(r.get("netPremiumIncome")) or None   # life insurers: total income
    return crore(value)


# the lines only an insurer's or a bank's results have: their income goes by other names than "revenue from operations"
OTHER_FORMATS = ("operatingProfitOrLoss", "operatingIncome", "premiumEarned", "netPremiumIncome", "expenditureExcludingProvisions")


def insurer_row(r: Row) -> bool:
    """An insurer's results: premiums or its own operating result, and no revenue from operations."""
    return not to_number(r.get("revenueFromOperations")) and any(to_number(r.get(k)) for k in OTHER_FORMATS[:-1]) and not to_number(r.get("interestEarned"))


def no_sales_row(r: Row) -> bool:
    """Task #940 (normalize/sanity.py rule 2b): one year's or quarter's results that hold no revenue from operations: stated as zero, or not stated
    while the whole income is the other income. Never an insurer's or a bank's, nor a row with no figures at all."""
    stated = to_number(r.get("revenueFromOperations"))
    if stated or sum_present(r.get("interestEarned"), r.get("feesAndCommissionIncome"), r.get("otherRevenueFromOperations")):
        return False
    if any(to_number(r.get(k)) for k in OTHER_FORMATS):
        return False
    income, other = to_number(r.get("income")), to_number(r.get("otherIncome"))
    if stated is None:
        return bool(income and income > 0 and other is not None and abs(income - other) <= 0.001 * income)
    return bool(income or to_number(r.get("expenses")))


def _first(r: Row, *keys: str):
    """The first field the provider filled in: banks and companies name the same line differently."""
    for k in keys:
        v = r.get(k)
        if v not in (None, ""):
            return v
    return None


def _bank_expenses(r: Row) -> Optional[float]:
    # banks: interest paid + operating costs (+ provisions), reported as separate lines
    return crore(sum_present(r.get("expenditureExcludingProvisions"), r.get("provisionsForLoanLoss"))) if r.get("expenditureExcludingProvisions") is not None else None


EXCEPTIONAL_OPEN = "the bank's published lines do not add up in FinLit's data; not filled in"
EXCEPTIONAL_TIE = 1e7      # rupees: a bank states its lines in crore or lakh, so four rounded lines agree within a crore


def bank_exceptional(r: Row) -> Tuple[Optional[float], str]:
    """Task #941: (a bank's exceptional items in rupees, a gain above zero; how they were settled). A bank's row names them `exceptionalItems`, not
    `exceptionalItemsBeforeTax`. Banks print the line in two ways: Kotak adds it (a gain of 3,803.40 crore, "7-8+9"), others take it away (Axis
    12,489.82 and State Bank 7,100, both costs, as plain figures), so the sign is never taken from the figure: it is the one with which the bank's own
    lines make its own profit before tax (total income - expenses and provisions + exceptional items, with or without the share of associates).
    "none": not a bank's row, or no figure; "zero"; "tied"; "untied": neither sign fits, or both do, or a line is missing, and the row stays blank."""
    v = to_number(r.get("exceptionalItems"))
    if v is None or r.get("exceptionalItemsBeforeTax") not in (None, "") or r.get("expenditureExcludingProvisions") in (None, ""):
        return None, "none"
    if v == 0:
        return 0.0, "zero"
    income, cost = to_number(r.get("income")), sum_present(r.get("expenditureExcludingProvisions"), r.get("provisionsForLoanLoss"))
    pbt = to_number(_first(r, "profitBeforeTax", "profitLossBeforeTax", "profitOrLossBeforeTax"))
    if income is None or cost is None or pbt is None:
        return None, "untied"
    gap, associates = pbt - (income - cost), to_number(r.get("profitOrLossOfAssociates")) or 0.0
    fits = [x for x in (v, -v) if any(abs(g - x) <= EXCEPTIONAL_TIE for g in (gap, gap - associates))]
    return (fits[0], "tied") if len(fits) == 1 else (None, "untied")      # a very small figure can fit with both signs: then neither is proven


def _exceptional(r: Row) -> Optional[float]:
    v = to_number(r.get("exceptionalItemsBeforeTax"))
    return v if v is not None else bank_exceptional(r)[0]


def _net_profit(r: Row) -> Optional[float]:
    """Net profit attributable to the company's shareholders, in rupees (the same basis EPS is quoted on)."""
    for key in ("profitOrLossAttributableToOwners", "profitLossForPeriod", "profitLossForThePeriod", "profitLossAfterTax",
                "profitLossAfterTaxAndExtraordinaryItems", "profitLossAfterTaxBeforeExtraordinaryItems"):
        v = r.get(key)
        if v not in (None, ""):
            return to_number(v)
    return None


EPS_TOLERANCE = 0.25   # on 805 recorded company-years the provider's EPS x shares was within 25% of attributable profit every time


def eps_checked(r: Row) -> tuple:
    """(EPS, repaired). EPS must carry the sign of the profit it is earned on. If the provider's sign contradicts the profit (never seen on
    805 sampled company-years, but a wrong sign is the worst kind of wrong) the sign is taken from the profit, and only when the magnitude
    agrees with profit / shares, so a figure is never guessed: no share count or no agreement means the provider's figure stays as sent."""
    eps, profit, shares = to_number(r.get("eps")), _net_profit(r), to_number(r.get("dilutedOutstandingShares"))
    if eps is None:
        return None, False
    if not eps or not profit or (eps > 0) == (profit > 0):
        return round(eps, 2), False
    if shares and shares > 0:
        implied = abs(profit) / shares
        if abs(abs(eps) - implied) <= EPS_TOLERANCE * implied:
            return round(-eps, 2), True
    return round(eps, 2), False


def _operating_profit(r: Row) -> Optional[float]:
    """Revenue - operating expenses, where operating expenses exclude finance costs and depreciation
    (the Screener.in convention FinLit users already know). For banks: operating profit before provisions."""
    if r.get(NO_COSTS):   # task #944: expenses known, their interest and depreciation not
        return None
    revenue = to_number(r.get("revenueFromOperations"))
    expenses = to_number(r.get("expenses"))
    if revenue is None and r.get("operatingProfitOrLoss") is not None:   # insurers state their operating result directly
        return crore(r.get("operatingProfitOrLoss"))
    if (revenue is None or expenses is None) and r.get("expenditureExcludingProvisions") is not None:
        income, cost = to_number(r.get("income")), to_number(r.get("expenditureExcludingProvisions"))
        return crore(income - cost) if income is not None and cost is not None else None
    if revenue is None or expenses is None:
        return None
    # task #789 (found by the odd A3 session, 18 Dec 2026): a lender's interest cost is the cost of its business, not a financing choice, so an
    # NBFC's operating profit is struck after it, as a bank's already is (expenditureExcludingProvisions above). Adding it back made Power Finance
    # Corporation's operating margin 97% and Bajaj Finance's 68%; after interest they are 37% and 33% (FY26, measured on their stored results).
    finance = 0 if lender_row(r) else (to_number(r.get("financeCosts")) or 0)
    operating_expenses = expenses - finance - (to_number(r.get("depreciationAndAmortisation")) or 0)
    return crore(revenue - operating_expenses)


# 22 Dec 2026 (for #899, A3-odd-2 on live cd3b24f: IRFC served with operating profit before interest, a 98.7% margin against 24.0% after it):
# a lender whose income is lease or other finance income, not "interest earned", failed the interest test below. A company the provider files
# as one of these lender kinds (its profile's sector), whose interest is at least FINANCIER_SHARE of its expenses, is a lender too. A generic
# "Financial Services" (investment and holding companies, whose subsidiaries may be manufacturers) is not: their interest is financing.
LENDER_SECTORS = frozenset({"Non Banking Financial Company (NBFC)", "Financial Institution", "Housing Finance Company", "Microfinance Institutions"})
FINANCIER_SHARE = 0.1   # measured 22 Dec 2026 on the 55 lender kinds in the top 2,500: SBICARD 18.5%, VIJIFIN 13.3%, IFCI 29.5%, IRFC 99.2% are lenders; AVONMORE 3.6% and DHUNINV 6.0% are investment companies


def financier(sector: Any, rows: List[Row]) -> bool:
    """A lender by its kind (LENDER_SECTORS) whose finance costs are at least FINANCIER_SHARE of its expenses in either of its two latest periods
    (raw provider rows). Pure: tested."""
    if str(sector or "").strip() not in LENDER_SECTORS:
        return False
    for r in _ordered(rows)[-2:]:
        fin, exp = to_number(r.get("financeCosts")), to_number(r.get("expenses"))
        if fin and exp and exp > 0 and fin / exp >= FINANCIER_SHARE:
            return True
    return False


def lender_row(r: Row) -> bool:
    """One year's or quarter's results of a lender (a bank or an NBFC): its income is mostly interest earned (the test is_bank applies), or the
    row was marked a lender by its kind (financier, snapshot)."""
    if r.get("_lender") is True:
        return True
    interest = to_number(r.get("interestEarned")) or 0
    base = max(to_number(r.get("revenueFromOperations")) or 0, to_number(r.get("income")) or 0)
    return interest > 0 and (not to_number(r.get("revenueFromOperations")) or interest >= 0.5 * base)


PL_FIELDS = {
    "revenue": _revenue,
    "other_income": lambda r: crore(r.get("otherIncome")),
    "total_income": lambda r: crore(r.get("income")),
    "expenses": lambda r: crore(_first(r, "expenses", "operatingExpenses")) if _first(r, "expenses", "operatingExpenses") is not None else _bank_expenses(r),
    "operating_profit": _operating_profit,
    "finance_costs": lambda r: crore(_first(r, "financeCosts", "interestExpended")),
    "depreciation": lambda r: crore(r.get("depreciationAndAmortisation")),
    "exceptional_items": lambda r: crore(_exceptional(r)),
    "discontinued_profit": lambda r: crore(r.get("profitLossFromDiscontinuedOperationsAfterTax")),   # e.g. ITC FY25 (hotels demerger): profit that will not repeat
    "profit_before_tax": lambda r: crore(_first(r, "profitBeforeTax", "profitLossBeforeTax", "profitOrLossBeforeTax")),
    "tax": lambda r: crore(_first(r, "taxExpense", "provisionForTax")),
    "net_profit": lambda r: crore(_net_profit(r)),   # attributable to the company's shareholders, as EPS is
    "eps": lambda r: eps_checked(r)[0],
    "diluted_shares_cr": lambda r: crore(r.get("dilutedOutstandingShares")),
}


def profit_and_loss(rows: List[Row], period: str = "yearly", limit: Optional[int] = None) -> dict:
    table = with_continuing(_table(rows, period, PL_FIELDS, limit or (10 if period == "yearly" else 12), "pl"))
    ordered = _ordered(rows)[-(limit or (10 if period == "yearly" else 12)):]
    # each repaired year named by its own period end (the table can hold fewer years, or a blank missing one, so positions differ)
    named = dict(zip(table.get("periodEnds") or [], table.get("periods") or []))
    fixed = [named[str(parse_date(r.get("period_end")))] for r in ordered
             if eps_checked(r)[1] and str(parse_date(r.get("period_end"))) in named]
    open_ = [end for end in (str(parse_date(r.get("period_end"))) for r in ordered if bank_exceptional(r)[1] == "untied") if end in named]
    if open_:   # task #941: the page and FinLit AI's answer say why the line is blank
        table["notFilled"] = [{"row": "exceptional_items", "period": named[e], "periodEnd": e, "reason": EXCEPTIONAL_OPEN} for e in open_]
    if fixed:   # shown nowhere to users; the quality report and the log carry it
        table["epsSignRepaired"] = fixed
        log.warning("EPS sign taken from net profit for %s", ", ".join(fixed))
    from . import sanity
    none = {str(parse_date(r.get("period_end"))): to_number(r.get("revenueFromOperations")) is not None for r in ordered if no_sales_row(r)}
    gone = {str(b.get("periodEnd")) for b in table.get("blanked") or []}
    table = sanity.set_no_sales(table, [(i, none[e]) for i, e in enumerate(table["periodEnds"]) if e in none and e not in gone])[0]   # task #940
    only = {str(parse_date(r.get("period_end"))) for r in ordered if r.get(TOTAL_ONLY)}   # task #944, rule 2c
    if only:
        full = [r for r in ordered if not r.get(TOTAL_ONLY)]
        cols = [i for i, e in enumerate(table["periodEnds"]) if e in only and e not in gone]
        if full and all(insurer_row(r) for r in full):     # for an insurer revenue and total income are one line
            table["rows"]["revenue"] = [(table["rows"].get("total_income") or [None] * len(table["periods"]))[i] if i in cols else v
                                        for i, v in enumerate(table["rows"].get("revenue") or [None] * len(table["periods"]))]
        else:
            table = sanity.set_total_only(table, cols, table["rows"].get("total_income") or [None] * len(table["periods"]))[0]
    if sanity.total_only_columns(table):     # the rows themselves say what they state; the shape is judged only for reports stored before
        table[sanity.REVENUE_STATED] = True
    table = sanity.guard_pl(table)[0]   # task #789: a likely unit slip or a revenue below zero is shown blank with its reason (normalize/sanity.py)
    return table


# ---------------------------------------------------------------- cross-checks (used by the tests, the audit and the ingest log)

def reconcile_row(r: Row, tolerance: float = 0.02) -> Dict[str, Any]:
    """Recompute operating profit, profit before tax, profit after tax and EPS from the company's own components and compare them with
    what the provider states. Returns {check: {"computed", "reported", "ok"}} in rupees (EPS in rupees per share), only for the checks the
    row has the data for. Lenders (no revenue from operations / total expenses) are skipped."""
    def f(key):
        return to_number(r.get(key)) or 0.0
    out: Dict[str, Any] = {}
    revenue, expenses, income = to_number(r.get("revenueFromOperations")), to_number(r.get("expenses")), to_number(r.get("income"))
    if revenue is None or expenses is None or r.get(NO_COSTS):
        return out

    def close(a, b, floor=2e5):
        return abs(a - b) <= max(tolerance * abs(b), floor)
    # Operating profit is a FinLit-defined line (no provider figure to compare with): it must tie to PBT through the stated identity.
    op = revenue - (expenses - f("financeCosts") - f("depreciationAndAmortisation"))
    pbt_reported = to_number(r.get("profitBeforeTax"))
    if pbt_reported is not None:
        via_op = op + f("otherIncome") - f("financeCosts") - f("depreciationAndAmortisation") + f("exceptionalItemsBeforeTax")
        out["operating_profit"] = {"computed": op, "reported": None, "ok": close(via_op, pbt_reported)}
        computed_pbt = (income if income is not None else revenue + f("otherIncome")) - expenses + f("exceptionalItemsBeforeTax")
        out["profit_before_tax"] = {"computed": computed_pbt, "reported": pbt_reported, "ok": close(computed_pbt, pbt_reported)}
        tax, pat = to_number(r.get("taxExpense")), to_number(r.get("profitLossForPeriod"))
        if tax is not None and pat is not None:
            computed_pat = pbt_reported - tax + f("profitOrLossOfAssociates") + f("profitLossFromDiscontinuedOperationsAfterTax")
            # some filers show the share of associates' profit above the "profit for the period" line, some only in the owners' line
            without_associates = pbt_reported - tax + f("profitLossFromDiscontinuedOperationsAfterTax")
            out["profit_after_tax"] = {"computed": computed_pat, "reported": pat, "ok": close(computed_pat, pat) or close(without_associates, pat) or close(pbt_reported - tax, pat)}
    profit, shares, eps = _net_profit(r), to_number(r.get("dilutedOutstandingShares")), to_number(r.get("eps"))
    if profit is not None and shares and eps is not None:
        computed_eps = profit / shares
        out["eps"] = {"computed": round(computed_eps, 2), "reported": eps,
                      "ok": ((eps > 0) == (computed_eps > 0) or not eps or abs(computed_eps) < 0.005) and abs(abs(eps) - abs(computed_eps)) <= EPS_TOLERANCE * abs(computed_eps) + 0.01}
    return out


def reconcile(rows: List[Row], tolerance: float = 0.02) -> List[dict]:
    """Every period whose statements do not tie out: [{"period": "FY25", "check": "eps", "computed": .., "reported": ..}]."""
    problems: List[dict] = []
    for r in _ordered(rows):
        for check, v in reconcile_row(r, tolerance).items():
            if not v["ok"]:
                problems.append({"period": year_end_label(r.get("period_end"), r.get("year")), "check": check, "computed": v["computed"], "reported": v["reported"]})
    return problems


REVENUE_BASIS_GAP = 0.01   # consolidated and standalone revenue further apart than this is flagged


def basis_gaps(consolidated: List[Row], standalone: List[Row], tolerance: float = REVENUE_BASIS_GAP) -> List[dict]:
    """Years where consolidated and standalone revenue differ by more than `tolerance` (1%). A parent with subsidiaries legitimately differs:
    this is not an error, but a screen that mixes the two bases (one year consolidated, the next standalone) is wrong, so every such year is
    reported and the ingest logs it. [{"period": "FY24", "consolidated": 247.82, "standalone": 189.61, "gapPct": 30.7}], oldest first."""
    stand = {parse_date(r.get("period_end")) or None: r for r in _ordered(standalone)}
    gaps: List[dict] = []
    for r in _ordered(consolidated):
        end = parse_date(r.get("period_end"))
        other = stand.get(end)
        if other is None:
            continue
        a, b = _revenue(r), _revenue(other)
        if a is None or b is None or not a or not b:
            continue
        gap = abs(a - b) / max(abs(a), abs(b))
        if gap > tolerance:
            gaps.append({"period": year_end_label(r.get("period_end"), r.get("year")), "consolidated": a, "standalone": b, "gapPct": round(gap * 100, 1)})
    return gaps


MATERIAL_DISCONTINUED = 0.15   # profit from discontinued operations this large against net profit changes what the year's profit means


def with_continuing(table: dict) -> dict:
    """Adds `net_profit_continuing` (net profit without profit from discontinued operations, such as the gain when Tata Motors split off its
    commercial-vehicle business) when a period's discontinued profit is material. Reported net profit is left untouched: it is what the company
    announced. Ratios that judge the business (P/E, return on equity, margins, growth, score) use the continuing figure."""
    rows = table.get("rows") or {}
    np_, disc = rows.get("net_profit"), rows.get("discontinued_profit")
    if not np_ or not disc:
        return table
    cont, material = [], False
    for n, d in zip(np_, disc):
        if n is not None and d not in (None, 0) and abs(d) >= MATERIAL_DISCONTINUED * abs(n):
            cont.append(round(n - d, 2)); material = True
        else:
            cont.append(n)
    if material:
        rows["net_profit_continuing"] = cont
    return table


def calc_view(table: dict) -> dict:
    """The same table with net profit replaced by the continuing figure, for the calculations that judge the business."""
    rows = table.get("rows") or {}
    if "net_profit_continuing" not in rows:
        return table
    return {**table, "rows": {**rows, "net_profit": rows["net_profit_continuing"]}}


# ---------------------------------------------------------------- balance sheet

def _equity(r: Row) -> Optional[float]:
    """Equity that belongs to the company's own shareholders. Banks report share capital plus reserves instead."""
    owners = to_number(r.get("equityAttributableToOwnersOfParent"))
    if owners:   # the provider sends 0 for "not reported" on many small companies: that must not hide the total
        return crore(owners)
    total = to_number(r.get("totalEquity"))
    if total:
        return crore(total - (to_number(r.get("nonControllingInterest")) or 0))
    capital = _first(r, "capital", "equityCapital")      # banks say `capital`, other companies `equityCapital`; the older years often have only these two
    banked = sum_present(capital, r.get("reserves")) if capital is not None and r.get("reserves") is not None else None
    return crore(banked)


def _debt(r: Row) -> Optional[float]:
    """Everything the company has borrowed: bank loans, bonds and debentures, subordinated debt and (for a lender such as an NBFC,
    which funds itself that way) deposits. A bank's deposits are its raw material, not debt, so they are left out for banks."""
    parts = [r.get("borrowingsCurrent"), r.get("borrowingsNoncurrent"), r.get("borrowings"), r.get("debtSecurities"), r.get("subordinatedLiabilities")]
    if r.get("advances") in (None, 0):
        parts.append(r.get("deposits"))
    return sum_present(*parts)


def _borrowings(r: Row) -> Optional[float]:
    return crore(_debt(r))


def _liabilities(r: Row) -> Optional[float]:
    value = to_number(r.get("liabilities"))
    if value is None:   # banks give total assets and equity, not liabilities
        assets, equity = to_number(r.get("assets") or r.get("capitalAndLiabilities")), _equity(r)
        return crore(assets - equity * 1e7) if assets is not None and equity is not None else None
    return crore(value)


def _other_liabilities(r: Row) -> Optional[float]:
    """Liabilities other than borrowings. FinEdge's `liabilities` already includes borrowings,
    so subtract them to avoid double counting when the funding stack is drawn."""
    liabilities = to_number(r.get("liabilities"))
    borrowings = _debt(r) or 0
    return None if liabilities is None else crore(liabilities - borrowings)


BS_FIELDS = {
    "equity_capital": lambda r: crore(_first(r, "equityCapital", "capital")),
    "reserves": lambda r: crore(r.get("reserves")),
    "total_equity": _equity,
    "minority_interest": lambda r: crore(r.get("nonControllingInterest")),
    "borrowings": _borrowings,
    "other_liabilities": _other_liabilities,
    "total_liabilities": _liabilities,
    "total_assets": lambda r: crore(r.get("assets") or r.get("equityAndLiabilities") or r.get("capitalAndLiabilities")),
    "fixed_assets": lambda r: crore(r.get("propertyPlantAndEquipment") or r.get("fixedAssets")),
    "cwip": lambda r: crore(r.get("capitalWorkInProgress")),
    "investments": lambda r: crore(sum_present(r.get("currentInvestments"), r.get("noncurrentInvestments"))),
    "inventories": lambda r: crore(r.get("inventories")),
    "receivables": lambda r: crore(sum_present(r.get("tradeReceivablesCurrent"), r.get("tradeReceivablesNoncurrent"))),
    "cash": lambda r: crore(r.get("cashAndCashEquivalents")),
    "current_assets": lambda r: crore(r.get("currentAssets")),
    "current_liabilities": lambda r: crore(r.get("currentLiabilities")),
}


def balance_sheet(rows: List[Row], period: str = "yearly", limit: Optional[int] = None) -> dict:
    return _table(rows, period, BS_FIELDS, limit or 10, "bs")


# ---------------------------------------------------------------- cash flow

def _capex(r: Row) -> Optional[float]:
    values = [abs(v) for v in (to_number(r.get("purchaseOfPPEClassifiedAsInvesting")), to_number(r.get("purchaseOfFixed&IntangibleAssets"))) if v]
    if not values:
        return None if to_number(r.get("purchaseOfPPEClassifiedAsInvesting")) is None and to_number(r.get("purchaseOfFixed&IntangibleAssets")) is None else 0.0
    return crore(-max(values))


def _free_cash_flow(r: Row) -> Optional[float]:
    operating = to_number(r.get("cashFlowsFromOperatingActivities"))
    capex = _capex(r)
    if operating is None or capex is None:
        return None
    return round(operating / 1e7 + capex, 2)


CF_FIELDS = {
    "operating": lambda r: crore(r.get("cashFlowsFromOperatingActivities")),
    "investing": lambda r: crore(r.get("cashFlowsFromInvestingActivities")),
    "financing": lambda r: crore(r.get("cashFlowsFromFinancingActivities")),
    "net_cash_flow": lambda r: crore(r.get("netCashFlow")),
    "capex": _capex,
    "free_cash_flow": _free_cash_flow,
    "dividends_paid": lambda r: crore(r.get("dividendsPaidClassifiedAsFinancing")),
}


def cash_flow(rows: List[Row], period: str = "yearly", limit: Optional[int] = None) -> dict:
    return _table(rows, period, CF_FIELDS, limit or 10, "cf")


# ---------------------------------------------------------------- helpers for analytics

def series(table: dict, key: str) -> List[Optional[float]]:
    return list((table or {}).get("rows", {}).get(key) or [])


def last_filled_period(table: dict) -> Optional[str]:
    """Task #907: the newest period label that is not blanked as a copy of an earlier one (its figures are what 'the latest year' means)."""
    out = {b.get("period") for b in (table or {}).get("blanked") or [] if isinstance(b, dict)}
    shown = [p for p in (table or {}).get("periods") or [] if p not in out]
    return shown[-1] if shown else None


def latest(table: dict, key: str) -> Optional[float]:
    values = [v for v in series(table, key) if v is not None]
    return values[-1] if values else None


def is_bank(pl_rows: List[Row]) -> bool:
    """A lender: a bank, or an NBFC such as Bajaj Finance. Their income is mostly interest earned, their 'debt' is their raw material
    and their working capital, gross margin and asset turnover mean nothing, so those are not shown or scored for them."""
    return any(lender_row(row) for row in _ordered(pl_rows)[-2:])


def fiscal_year_end_month(table: dict) -> int:
    """The month the company's financial year ends, from its yearly statement dates (the most common month of the last five years). March when unknown."""
    months = []
    for end in (table.get("periodEnds") or [])[-5:]:
        d = parse_date(end) if end else None
        if d:
            months.append(d.month)
    return max(set(months), key=months.count) if months else 3
