"""Task #789, the data-faults points (found by another session, 21 Dec 2026): shapes in the stored profit and loss that no reader should pass
on as figures. Read on the live site on 21 Dec 2026 (docs/DATA-MISMATCHES.md): Rrp Semiconductor's Jul-Sep 2025 quarter and FY26 carry a revenue
below zero (-6.82 Cr); Dhani Services' newest stored quarter is Apr-Jun 2025 while results to Jul-Sep 2026 were due; NDL Ventures' Jul-Sep 2026
quarter is about 1,400 times its earlier quarters, but its EPS agrees with its profit, so by rule 1 below it is NOT a unit slip (see the docs).

THE RULES (one function for every reader, so the company page, the screener, FinLit AI and the deep reports agree). Nothing is ever "corrected":
no factor is guessed, a doubtful figure is served blank with its reason, and the raw and stored rows are never changed.

1. A LIKELY UNIT SLIP (a filing in rupees lakh read as crore): one period of a profit and loss table whose money lines are about 100 times the
   periods beside it, while those periods agree with each other. All of these must hold:
     * the period's revenue (a lender without revenue: its total income) and expenses are each SLIP_LOW to SLIP_HIGH times (40 to 250: a factor
       of 100 with room for a real swing of 2.5 times either way) the median of up to two periods on each side, and those neighbours are within
       NEIGHBOUR_SPREAD (5 times) of one another, so a company whose periods already swing wildly is never judged;
     * most money lines agree: at least SLIP_SHARE (two thirds) of the money lines the period and its neighbours hold are in that band (a slip
       multiplies every line; an acquisition or a big order moves revenue and costs, rarely interest, depreciation, tax and profit together);
     * AND the jump is not a lasting change of size: EITHER it is isolated and reverses (neighbours on both sides, and in the band against each
       side on its own: the period after it is back at the old size, which an acquisition does not do), OR, for the newest or oldest period (no
       neighbour on one side), its own per-share figure contradicts its money lines: net profit is in the band against EPS x diluted shares. A slip
       multiplies the crore lines but not EPS, which is in rupees per share; a real acquisition or merger moves profit and EPS together. Without EPS
       and shares for that period an edge period is never flagged.
   Such a period is shown blank (every row of the column, EPS included) with its reason, in the table's `withheld` list.
   THE SAME SLIP THE OTHER WAY (22 Dec 2026, found by A3-odd-2): a period about ONE HUNDREDTH of the periods beside it (1/250 to 1/40, the same
   band turned over), judged by exactly the same tests. IMPAL's Apr-Jun 2026 quarter was served at 2.34 Cr of revenue and 0.22 Cr of profit
   between 210.72 Cr and 221.70 Cr, every line (and its EPS, 0.17 against 26.81 and 22.17) about 1/100, while the company's own results filing
   shows a full quarter. Its reason says "about one hundredth"; nothing is multiplied back.
2. A NEGATIVE REVENUE (yearly or quarterly; the coordinator's decision on the PR, 21 Dec 2026): the revenue is SHOWN as reported (Rrp
   Semiconductor's -6.82 Cr is what its own results filing printed, by the reports read on 21 Dec 2026), and so are total income and operating
   profit. The period carries a note, NEGATIVE_NOTE ("negative revenue as reported by the company"), in the table's `flagged` list (never in
   `withheld`) and in dataQuality.flaggedFigures. What is blank is every RATIO built on that revenue, with the reason NOT_MEANINGFUL ("not
   meaningful with negative revenue"): each margin worked out from it (operating, net, pre-tax, EBIT, EBITDA, gross; asset turnover and the other
   ratios over sales) and each growth rate whose current value or base is that revenue (YoY, QoQ, CAGR). Every reader that works these out
   reads the revenue through ratio_revenue() / negative() below: screener/compute.py, analytics/derived.py and the ratio view (snapshot,
   blank_ratio_view), results.py, advanced/derive.py ("neg_revenue" for this year; a negative earlier year keeps its "base_le0"), the company page's latest-quarter card and Trends, and FinLit AI's notes.
   A positive revenue is never touched.
2b. NO REVENUE FROM OPERATIONS (task #940, 27 Dec 2026): a company whose results state revenue from operations as zero was served its OTHER
   INCOME as Revenue (STCINDIA FY26: filed revenue 0.00, other income 96.22 Cr, shown as Revenue 96.22). The revenue is 0 when the results state
   it as zero, and blank when they state none (never for an insurer or a bank, whose income has other names: statements._revenue). The period
   carries a note in `flagged` (rule "no_sales", with its total income); every margin, price to sales and growth rate that revenue would be part
   of is blank with NO_SALES_RATIOS. Total income and other income are never touched. A table stored before this rule is judged by its own lines
   (no_sales_columns): revenue, other income and total income equal, and the operating profit (which was always worked out from the stated
   revenue) equal to minus the operating costs, so the stated revenue was zero.
2c. TOTAL INCOME ONLY (task #944, 27 Dec 2026): the second source gives two figures for a period, total income and net profit. The total income was
   stored as Revenue (Lenskart FY25: 7,009.28 Cr, of which 356.76 is other income), so growth to the first year of the main provider compared two
   different figures. The figure is now the period's TOTAL INCOME, and its revenue is blank with TOTAL_ONLY_NOTE, unless the company's own results
   filing gives it (resultsread/store.py). Nothing is worked out from the blank revenue (TOTAL_ONLY_RATIOS). It never means "no revenue". A table
   stored before is recognised by its shape (total_only_columns): revenue and net profit held, every other line absent. An insurer whose other
   years show revenue equal to total income keeps it: for insurers the two are one line.
3. A STALE NEWEST QUARTER: the newest stored quarter ends STALE_MONTHS (9) months or more before the latest quarter end whose results were due by
   today (listed companies file within 45 days of a quarter's end, 60 for the January-March quarter: SEBI LODR regulation 33), i.e. three or more
   quarters' results are missing. Nothing is blanked: the payload says so (`stale` on the quarterly table, dataQuality.staleQuarters in the
   summary), with the quarter's date, so no "latest quarter" line calls it current. Half-yearly filers (SME boards) are at most about six months
   behind when on time and are never flagged.

Applied where the profit and loss tables are built (statements.profit_and_loss: the stored financials section, the quarter results light path and
every rebuild) and where a stored financials section is read (store.get_section), so reports stored before this change are guarded too until their
nightly rebuild. Kept apart from the duplicate-period check of #907 (normalize/duplicates.py, its own `blanked` list) on purpose."""
from __future__ import annotations

import copy
import hashlib
import logging
import math
from collections import OrderedDict
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .common import parse_date

log = logging.getLogger("finlit.sanity")

# Money lines compared for a unit slip (EPS and the share count are not crore figures; they are the slip's witness instead)
MONEY = ("revenue", "other_income", "total_income", "expenses", "operating_profit", "finance_costs", "depreciation", "exceptional_items",
         "profit_before_tax", "tax", "net_profit")
SLIP_LOW, SLIP_HIGH = 40.0, 250.0    # "about 100 times": 100 / 2.5 to 100 x 2.5
NEIGHBOUR_SPREAD = 5.0               # the neighbours' own revenue must agree within this factor
SLIP_SHARE = 2 / 3                   # money lines in the band, of those compared
NEIGHBOURS = 2                       # periods looked at on each side
STALE_MONTHS = 9                     # three quarters or more behind the latest quarter with results due

SLIP_REASON = "Figures about 100 times the {kind} beside it; being checked"
SLIP_REASON_LOW = "Figures about one hundredth of the {kind} beside it; being checked"   # the same slip the other way (IMPAL, Apr-Jun 2026)
NEGATIVE_NOTE = "negative revenue as reported by the company"
NOT_MEANINGFUL = "not meaningful with negative revenue"
NO_SALES = "no_sales"                                                       # rule 2b (task #940)
NO_SALES_NOTE = "no revenue from operations in the company's results"       # stated as zero: shown as 0
NO_SALES_ABSENT = "the filing states no revenue from operations"            # not stated at all: shown blank
NO_SALES_RATIOS = "not meaningful without revenue from operations"
TOTAL_ONLY = "total_only"                                                   # rule 2c (task #944)
REVENUE_STATED = "revenueStated"     # on a table built from rows that state a revenue and little else: its shape is not to be guessed from
TOTAL_ONLY_NOTE = "the second source gives total income only; revenue from operations is not known"
TOTAL_ONLY_RATIOS = "not worked out, because revenue from operations is not known"
TINY_NOTE = "revenue below ₹0.01 crore"                                    # a real revenue under about 50,000 rupees is stored as 0.00: never "none"
TINY_RATIOS = "not meaningful on a revenue below ₹0.01 crore"
# Ratio-view keys built on revenue (or on total income, which a negative revenue drags with it): blanked for a negative-revenue year
MARGIN_KEYS = ("opm", "npm", "operating_margin", "net_margin", "pretax_margin", "ebit_margin", "ebitda_margin", "gross_margin", "asset_turnover")
SALES_DAYS = ("debtor_days", "cash_conversion_cycle")      # days counted on sales: for a year without revenue from operations, not a negative one
GROWTH_KEYS = {"sales_growth_latest": 1, "revenue_cagr_3y": 3, "revenue_cagr_5y": 5}   # key -> years back to its base


def negative(v: Any) -> bool:
    """Is this a revenue below zero (the shape rule 2 is about)?"""
    x = _num(v)
    return x is not None and x < 0


def no_ratio(v: Any) -> bool:
    """A revenue no margin or growth rate can be built on: below zero (rule 2) or zero (rule 2b)."""
    x = _num(v)
    return x is not None and x <= 0


def ratio_revenue(series: Any) -> List[Optional[float]]:
    """A revenue row as a ratio may use it: a negative or zero revenue becomes None (no margin, no growth), every other value as it is."""
    return [None if no_ratio(v) else v for v in (series or [])]


def ratios_why(v: Any, none: Any = False) -> Tuple[str, str]:
    """(the note, the reason its ratios are blank) of a revenue no ratio can be built on. `none`: the period carries rule 2b's flag; a zero without
    it is a real revenue too small for two decimals, and is never called "no revenue"."""
    if negative(v):
        return NEGATIVE_NOTE, NOT_MEANINGFUL
    return (NO_SALES_NOTE, NO_SALES_RATIOS) if none else (TINY_NOTE, TINY_RATIOS)


def no_sales_of(table: Any) -> Dict[str, Dict[str, Any]]:
    """{period: its rule 2b note} of a profit and loss table."""
    return {str(e.get("period")): e for e in (table or {}).get("flagged") or [] if isinstance(e, dict) and e.get("rule") == NO_SALES}


def total_only_of(table: Any) -> Dict[str, Dict[str, Any]]:
    """{period: its rule 2c note} of a profit and loss table."""
    return {str(e.get("period")): e for e in (table or {}).get("flagged") or [] if isinstance(e, dict) and e.get("rule") == TOTAL_ONLY}


def size_line(table: Any) -> List[Optional[float]]:
    """The line rules 1, 4, 4b and 5 judge a period's size by: its revenue, or its total income where rule 2c knows no more than that (a year in the
    wrong unit is about 100 times off on either line). Never shown."""
    rows, periods = (table or {}).get("rows") or {}, (table or {}).get("periods") or []
    only, total = total_only_of(table), _col(rows, "total_income", len(periods))
    return [total[i] if v is None and str(periods[i]) in only else v for i, v in enumerate(_col(rows, "revenue", len(periods)))]


def _drop_notes(table: Dict[str, Any], withheld: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """The table without the notes of rules 2b and 2c on a period withheld whole: such a note states the very total income that is in doubt."""
    gone = [(e.get("period"), e.get("periodEnd")) for e in withheld]
    kept = [e for e in table.get("flagged") or []
            if not (isinstance(e, dict) and e.get("rule") in (NO_SALES, TOTAL_ONLY) and (e.get("period"), e.get("periodEnd")) in gone)]
    if len(kept) == len(table.get("flagged") or []):
        return table
    out = {k: v for k, v in table.items() if k != "flagged"}
    return {**out, "flagged": kept} if kept else out


def unsold_of(table: Any) -> Dict[str, Dict[str, Any]]:
    """{period: note}: every period with no revenue to build a ratio on (rules 2b and 2c)."""
    return {**no_sales_of(table), **total_only_of(table)}


def total_only_text(e: Dict[str, Any]) -> str:
    """"total income was ₹7,009.28 crore; the second source gives total income only; ...": rule 2c's note in plain words."""
    t = _num(e.get("totalIncome"))
    return (f"total income was ₹{indian(t)} crore; " if t is not None else "") + TOTAL_ONLY_NOTE


def no_sales_text(e: Dict[str, Any]) -> str:
    """"no revenue from operations in the company's results; total income was ₹96.22 crore": rule 2b's note in plain words."""
    t = _num(e.get("totalIncome"))
    return str(e.get("note") or NO_SALES_NOTE) + (f"; total income was ₹{indian(t)} crore" if t is not None and t > 0 else "")


def indian(v: float) -> str:
    """12345.6 -> 12,345.60 with Indian grouping (12,34,567.80)."""
    whole, dec = f"{abs(v):.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    while len(head) > 2:
        tail, head = head[-2:] + "," + tail, head[:-2]
    return ("-" if v < 0 else "") + (head + "," if head else "") + tail + "." + dec


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def _col(rows: Dict[str, Any], key: str, n: int) -> List[Optional[float]]:
    v = rows.get(key)
    return [_num(v[i]) if isinstance(v, list) and i < len(v) else None for i in range(n)]


def _ratio(x: Optional[float], base: List[float]) -> Optional[float]:
    """|x| over the median of |base|, or None when there is nothing to compare (no figure, no neighbour, or a zero base)."""
    if x is None or not x or not base:
        return None
    m = median(abs(b) for b in base)
    return abs(x) / m if m > 0 else None


def _in_band(r: Optional[float], down: bool = False) -> bool:
    """Is the ratio "about 100 times" (or, with `down`, "about one hundredth": 1/250 to 1/40, the same band turned over)?"""
    if r is None:
        return False
    return 1 / SLIP_HIGH <= r <= 1 / SLIP_LOW if down else SLIP_LOW <= r <= SLIP_HIGH


def _side(series: List[Optional[float]], i: int, step: int) -> List[float]:
    out, j = [], i + step
    while 0 <= j < len(series) and len(out) < NEIGHBOURS:
        if series[j] is not None and series[j] != 0:
            out.append(series[j])
        j += step
    return out


def _around(series: List[Optional[float]], i: int) -> List[float]:
    return _side(series, i, -1) + _side(series, i, 1)


def slip_columns(table: Dict[str, Any]) -> List[int]:
    """The indexes of the columns of a profit and loss table that rule 1 calls a likely unit slip (oldest first), either way."""
    return [i for i, _ in slip_directions(table)]


def slip_directions(table: Dict[str, Any]) -> List[Tuple[int, bool]]:
    """[(index, down)] for each column rule 1 calls a likely unit slip, oldest first: down is True for a column about one hundredth of the periods
    beside it (22 Dec 2026, A3-odd-2: IMPAL's Apr-Jun 2026 quarter was stored at 2.34 Cr of revenue between 210.72 and 221.70, every line and its
    EPS about 1/100), False for one about 100 times them (a lakh filing read as crore). Both ways are judged by the same tests: the neighbours
    agree, revenue and expenses and most money lines are in the band, and the period reverses (or, at an edge, its EPS contradicts it)."""
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    if n < 3:
        return []
    cols = {**{k: _col(rows, k, n) for k in MONEY}, "revenue": size_line(table)}
    eps, shares = _col(rows, "eps", n), _col(rows, "diluted_shares_cr", n)
    scale = "revenue" if any(cols["revenue"]) else "total_income"
    out: List[Tuple[int, bool]] = []
    for i in range(n):
        s = cols[scale]
        left, right = _side(s, i, -1), _side(s, i, 1)
        both = left + right
        if len(both) < 2 or s[i] is None:
            continue
        if max(abs(b) for b in both) > NEIGHBOUR_SPREAD * min(abs(b) for b in both):
            continue     # the neighbours themselves swing (or one of them is a slip): no steady size to judge against
        r0 = _ratio(s[i], both)
        down = _in_band(r0, True)
        if not _in_band(r0, down) or not _in_band(_ratio(cols["expenses"][i], _around(cols["expenses"], i)), down):
            continue
        compared = agree = 0
        for k in MONEY:
            r = _ratio(cols[k][i], _around(cols[k], i))
            if r is None:
                continue
            compared += 1
            agree += _in_band(r, down)
        if compared < 3 or agree < SLIP_SHARE * compared:
            continue
        if left and right:       # isolated: in the band against each side on its own, so the period after it is back at the old size
            ok = _in_band(_ratio(s[i], left), down) and _in_band(_ratio(s[i], right), down)
        else:                    # the newest (or oldest) period: its own EPS must contradict its money lines
            np_, e, sh = cols["net_profit"][i], eps[i], shares[i]
            ok = bool(np_ and e and sh) and _in_band(abs(np_) / abs(e * sh), down)
        if ok:
            out.append((i, down))
    return out


def negative_revenue_columns(table: Dict[str, Any]) -> List[int]:
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    return [i for i, v in enumerate(_col(rows, "revenue", n)) if v is not None and v < 0]


def no_sales_columns(table: Dict[str, Any]) -> List[Tuple[int, bool]]:
    """[(index, stated)] of the columns of a table STORED BEFORE rule 2b whose results held no revenue from operations; stated: as zero (else the
    line was absent). Two proofs, both from the table's own lines: the operating profit equals minus the operating costs (it is worked out from the
    stated revenue, never from other income), and the Revenue shown is either blank or the very other income that is also the total income.
    An insurer or a bank never fits: its operating profit is not that figure."""
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    rev, oth, tot, exp, op, fin, dep = (_col(rows, k, n) for k in ("revenue", "other_income", "total_income", "expenses", "operating_profit",
                                                                 "finance_costs", "depreciation"))
    out: List[Tuple[int, bool]] = []
    for i in range(n):
        if exp[i] is None or tot[i] is None and rev[i] is not None or not (exp[i] or tot[i]):
            continue
        same = (rev[i] is not None and oth[i] is not None and tot[i] > NO_SALES_LEAST and abs(rev[i] - tot[i]) <= NO_SALES_ROUND
                and abs(oth[i] - tot[i]) <= NO_SALES_ROUND)
        if not same and rev[i] is not None:
            continue
        if op[i] is None:
            if same:
                out.append((i, False))
        elif abs(op[i] + exp[i] - (fin[i] or 0.0) - (dep[i] or 0.0)) <= 2 * NO_SALES_ROUND:
            out.append((i, True))
    return out


NO_SALES_ROUND = 0.011    # two figures of two decimals
NO_SALES_LEAST = 0.015    # at 0.01 crore rounding alone can make the three lines equal


def set_no_sales(table: Dict[str, Any], cols: List[Tuple[int, bool]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Rule 2b on these columns: the revenue 0 (stated as zero) or blank (not stated), and the note. (table, new notes); columns already noted are left."""
    ends, periods = table.get("periodEnds") or [], table.get("periods") or []
    have = {str(e.get("periodEnd")) for e in table.get("flagged") or [] if isinstance(e, dict) and e.get("rule") == NO_SALES}
    cols = [(i, stated) for i, stated in cols if str(ends[i] if i < len(ends) else None) not in have]
    if not cols:
        return table, []
    n = len(periods)
    rows = dict(table["rows"])
    rev = list(rows.get("revenue") or [None] * n)
    total = _col(rows, "total_income", n)
    flags = []
    for i, stated in cols:
        rev[i] = 0.0 if stated else None
        flags.append({"period": periods[i], "periodEnd": ends[i] if i < len(ends) else None, "rule": NO_SALES,
                      "note": NO_SALES_NOTE if stated else NO_SALES_ABSENT, "ratios": NO_SALES_RATIOS, "totalIncome": total[i]})
    rows = {"revenue": rev, **{k: v for k, v in rows.items() if k != "revenue"}}
    return {**table, "rows": rows, "flagged": list(table.get("flagged") or []) + flags}, flags


ONLY_LINES = ("other_income", "total_income", "expenses", "operating_profit", "finance_costs", "depreciation", "exceptional_items", "profit_before_tax",
              "tax", "eps", "diluted_shares_cr")


def total_only_columns(table: Dict[str, Any]) -> List[int]:
    """The columns of a table STORED BEFORE rule 2c that came from the second source: revenue and net profit held, every other line absent (the main
    provider and the filings hardly ever send so few; a table built since says so with REVENUE_STATED). None for an insurer: at least one full year, each with revenue equal to total income."""
    if (table or {}).get(REVENUE_STATED):
        return []
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    rev, np_, tot = _col(rows, "revenue", n), _col(rows, "net_profit", n), _col(rows, "total_income", n)
    others = [_col(rows, k, n) for k in ONLY_LINES if k in rows]
    full = [i for i in range(n) if rev[i] is not None and tot[i] is not None]
    if full and all(abs(rev[i] - tot[i]) <= NO_SALES_ROUND for i in full) and not any((_col(rows, "other_income", n)[i] or 0) for i in full):
        return []
    return [i for i in range(n) if rev[i] is not None and np_[i] is not None and all(o[i] is None for o in others)]


def set_total_only(table: Dict[str, Any], cols: List[int], values: Optional[List[Optional[float]]] = None) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Rule 2c on these columns: the figure moves to total income (`values`, else what stood as revenue), the revenue is blank, with the note."""
    ends, periods = table.get("periodEnds") or [], table.get("periods") or []
    have = {str(e.get("periodEnd")) for e in table.get("flagged") or [] if isinstance(e, dict) and e.get("rule") == TOTAL_ONLY}
    cols = [i for i in cols if str(ends[i] if i < len(ends) else None) not in have]
    if not cols:
        return table, []
    n = len(periods)
    rows = dict(table["rows"])
    rev, tot = list(rows.get("revenue") or [None] * n), list(rows.get("total_income") or [None] * n)
    flags = []
    for i in cols:
        tot[i] = values[i] if values is not None else rev[i]
        rev[i] = None
        flags.append({"period": periods[i], "periodEnd": ends[i] if i < len(ends) else None, "rule": TOTAL_ONLY, "note": TOTAL_ONLY_NOTE,
                      "ratios": TOTAL_ONLY_RATIOS, "totalIncome": tot[i]})
    rows = {"revenue": rev, **{k: v for k, v in rows.items() if k not in ("revenue", "total_income")}, "total_income": tot}
    return {**table, "rows": rows, "flagged": list(table.get("flagged") or []) + flags}, flags


def with_no_sales(table: Any) -> Any:
    """A stored profit and loss table with rules 2b and 2c alone applied (the readers that take the stored bytes as they are); the same object when it holds."""
    if not isinstance(table, dict) or not table.get("periods") or not isinstance(table.get("rows"), dict):
        return table
    table = set_total_only(table, total_only_columns(table))[0]
    return set_no_sales(table, no_sales_columns(table))[0]


def no_sales_section(fin: Dict[str, Any]) -> Dict[str, Any]:
    """A stored financials section with rules 2b and 2c alone on its yearly and quarterly profit and loss: for every reader that takes the stored
    bytes from the table itself and not through store.get_section (tests/test_total_only_944.py lists them)."""
    return {**fin, **{k: {**fin[k], "pl": with_no_sales(fin[k]["pl"])} for k in ("yearly", "quarterly") if isinstance(fin.get(k), dict) and fin[k].get("pl")}}


def _entry(table: Dict[str, Any], i: int, rule: str, reason: str, rows: Any) -> Dict[str, Any]:
    periods, ends = table.get("periods") or [], table.get("periodEnds") or []
    return {"period": periods[i] if i < len(periods) else None, "periodEnd": ends[i] if i < len(ends) else None, "rule": rule,
            "rows": rows, "reason": reason}


def guard_pl(table: Any) -> Tuple[Any, List[Dict[str, Any]]]:
    """A built (or stored) profit and loss table with rules 1 and 2 applied: (table, the newly withheld or flagged entries). The same object comes back,
    untouched, when nothing is found, so a clean table keeps its bytes. Running it twice changes nothing more (a blank is never judged again)."""
    if not isinstance(table, dict) or not table.get("periods") or not isinstance(table.get("rows"), dict):
        return table, []
    kind = "quarters" if table.get("period") == "quarterly" else "years"
    table, only = set_total_only(table, total_only_columns(table))   # rule 2c: total income is no revenue
    table, none = set_no_sales(table, no_sales_columns(table))   # rule 2b first: other income is no revenue to compare a period's size by
    found = slip_directions(table)
    slips = [i for i, _ in found]
    have = {str(e.get("periodEnd")) for e in table.get("flagged") or [] if isinstance(e, dict) and e.get("rule") == "negative_revenue"}
    ends = table.get("periodEnds") or []
    negs = [i for i in negative_revenue_columns(table) if i not in slips and str(ends[i] if i < len(ends) else None) not in have]
    none = only + none
    if not slips and not negs:
        return table, none
    rows = {k: (list(v) if isinstance(v, list) else v) for k, v in table["rows"].items()}
    added: List[Dict[str, Any]] = []
    for i, down in found:
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append(_entry(table, i, "unit_slip", (SLIP_REASON_LOW if down else SLIP_REASON).format(kind=kind), "all"))
    flags = [{"period": (table.get("periods") or [None] * (i + 1))[i], "periodEnd": ends[i] if i < len(ends) else None, "rule": "negative_revenue",
              "note": NEGATIVE_NOTE, "ratios": NOT_MEANINGFUL} for i in negs]
    out = {**table, "rows": rows}
    if slips:
        out = _drop_notes({**out, "withheld": list(table.get("withheld") or []) + added}, added)
        gone = [(e["period"], e["periodEnd"]) for e in added]
        none = [e for e in none if (e.get("period"), e.get("periodEnd")) not in gone]
    if flags:
        out["flagged"] = list(out.get("flagged") or []) + flags
    log.warning("%s profit and loss: %s", table.get("period"), "; ".join(describe(added + flags)))
    return out, none + added + flags


# ------------------------------------------------------------------------------------------------ rule 4: a balance-sheet year in the wrong unit
# 22 Dec 2026 (a read of every stored report: 52 balance-sheet years of 24 companies, every line of the year scaled up together, so nothing inside
# the year disagrees): Everest Organics' FY19-FY21 total assets 1.07 to 1.35 crore crore against 178-240 Cr since, Lotus Chocolate's FY19-FY22
# 21-27 lakh Cr against 15-276 Cr, Tamilnadu Telecommunication's FY20-FY24 about 18,000 Cr between 20.63 and 16.71. A lakh or rupee filing read
# as crore. THE RULE: the latest year and every year within BS_AGREE times its total assets are the anchor (at least two years, the latest among
# them, so the latest year is never itself the one judged); a year whose total assets are BS_OFF times the anchor's or more is withheld, unless
# that year's revenue grew with it (its revenue to total assets within BS_TURN times the anchor's), which is a real change of size. Only a year
# far ABOVE the anchor: tiny early years of a shell that later grew can be real (a year far below is never judged).
BS_AGREE = 5.0
BS_OFF = 300.0
BS_TURN = 100.0
BS_REASON = "Balance sheet about {times} times the years beside it; being checked"


def bs_slip_columns(bs: Dict[str, Any], pl: Optional[Dict[str, Any]] = None) -> List[Tuple[int, int]]:
    """[(index, times)] of the yearly balance-sheet columns rule 4 withholds, oldest first; `times` rounded for the reason."""
    rows = (bs or {}).get("rows") or {}
    periods = (bs or {}).get("periods") or []
    ta = _col(rows, "total_assets", len(periods))
    idx = [i for i, v in enumerate(ta) if v is not None and v > 0]
    if len(idx) < 3:
        return []
    last = idx[-1]
    anchor = [i for i in idx if max(ta[i], ta[last]) <= BS_AGREE * min(ta[i], ta[last])]
    if len(anchor) < 2:
        return []
    base = sorted(ta[i] for i in anchor)[len(anchor) // 2]
    revenue = dict(zip((pl or {}).get("periods") or [], size_line(pl)))
    rev = [revenue.get(p) for p in periods]
    turns = sorted(rev[i] / ta[i] for i in anchor if rev[i] and rev[i] > 0)
    out: List[Tuple[int, int]] = []
    for i in idx:
        if i in anchor or ta[i] < BS_OFF * base:
            continue
        if rev[i] and rev[i] > 0 and turns:
            t0, t = turns[len(turns) // 2], rev[i] / ta[i]
            if max(t, t0) / min(t, t0) < BS_TURN:
                continue
        times = ta[i] / base
        out.append((i, int(float(f"{times:.1g}"))))
    return out


# ------------------------------------------------------------------------------------------------ rule 4b: the LATEST balance-sheet year in the wrong unit
# 23 Dec 2026 (for #899; A3-odd-2's check of the live batch, then a read of every stored report): rule 4 never judges the latest year (it is the
# anchor). Navneet Education's FY26 was stored at about one hundredth of FY25 (share capital 0.44 against 44.24 Cr, total assets 25.66 against
# 2,353.87, its profit and loss too: revenue 17.21 against 1,785.72) while its quarters are in crore; East Coast Steel's, Hittco Tools' and Team24
# Consumer's FY26 about 100 times (capital 539.65 against 5.40 for a company worth 9 Cr). THE RULE: the latest year is withheld when its share
# capital, its total assets and (both years above zero) its equity are each SLIP_LOW to SLIP_HIGH times the year before's, or each 1/SLIP_HIGH to
# 1/SLIP_LOW of it, all the same way. Share capital is the witness: a real merger or share issue that moves the balance sheet 100 times does not
# move the paid-up capital, the assets and the equity by the same factor together. The read found exactly those 4 years (each checked against
# its market value). The same year's profit and loss is withheld too when its revenue is in the same band against the year before's
# (guard_latest_pl): Navneet and East Coast Steel; Hittco's revenue (8.10 against 6.95) and Team24's (from 0.23) stay.
BS_LATEST_REASON = "Balance sheet about 100 times the year before, share capital too; being checked"
BS_LATEST_REASON_LOW = "Balance sheet about one hundredth of the year before, share capital too; being checked"
PL_LATEST_REASON = "Figures about 100 times the year before, as is that year's balance sheet; being checked"
PL_LATEST_REASON_LOW = "Figures about one hundredth of the year before, as is that year's balance sheet; being checked"


def _band(r: Optional[float]) -> Optional[bool]:
    """True for about 100 times, False for about one hundredth, None for neither."""
    if r is None:
        return None
    if SLIP_LOW <= r <= SLIP_HIGH:
        return True
    if 1 / SLIP_HIGH <= r <= 1 / SLIP_LOW:
        return False
    return None


def bs_latest_slip(bs: Dict[str, Any]) -> Optional[Tuple[int, bool]]:
    """(index, up) of the latest yearly balance-sheet column rule 4b withholds, or None. `up` is True for about 100 times the year before."""
    rows = (bs or {}).get("rows") or {}
    n = len((bs or {}).get("periods") or [])
    cap, ta, eq = _col(rows, "equity_capital", n), _col(rows, "total_assets", n), _col(rows, "total_equity", n)
    idx = [i for i in range(n) if ta[i] is not None and ta[i] > 0]
    if len(idx) < 2:
        return None
    last, prev = idx[-1], idx[-2]
    if not (cap[last] and cap[prev] and cap[last] > 0 and cap[prev] > 0):
        return None
    ways = [_band(cap[last] / cap[prev]), _band(ta[last] / ta[prev])]
    if eq[last] is not None and eq[prev] is not None and eq[last] > 0 and eq[prev] > 0:
        ways.append(_band(eq[last] / eq[prev]))
    if ways[0] is None or any(w is not ways[0] for w in ways):
        return None
    return last, ways[0]


# ------------------------------------------------------------------------------------------------ rule 5: a run of years in a FAR unit
# 23 Dec 2026 (for #899; C2's measure of A3-odd's #2434 data notes, the coordinator's yes): Glittek Granites' (513528) FY19-FY21 are about
# 100,000 times FY22-FY26 in every yearly table (share capital 1,329,085 "Cr" against 13.29, total assets 3,791,453 against 33.38, revenue
# 2,101,057 against 9.17) while its share count stays 2.6 crore. Rules 1, 4 and 4b judge "about 100 times" only, and rule 4's "revenue grew with
# it" lets such a year through when its profit and loss is in the same wrong unit. THE RULE, the same shape as 4b with share capital the witness:
# the anchor is the latest year and every year whose share capital is within BS_AGREE times the latest's (at least two). A year outside it is
# withheld when its share capital, its total assets and (both above zero) its equity are each FAR_BAND of the same power of ten 10^k, |k| from
# FAR_MIN to FAR_MAX, against the nearest anchor years (up to NEIGHBOURS), all the same way, and its share count (diluted_shares_cr in the
# profit and loss) is within NEIGHBOUR_SPREAD of theirs: a real capital reduction or issue moves the share count with the capital. A year far
# BELOW is judged only with that share count (a tiny early shell may be real). The profit and loss year is withheld too when its revenue (a
# lender: total income) and its expenses agree on the same factor; the cash-flow year follows the balance sheet. About 100 times (|k| = 2) stays
# with rules 1, 4 and 4b, unchanged. Nothing is multiplied back.
FAR_MIN, FAR_MAX = 3, 7
FAR_BAND = (0.4, 2.5)                 # a factor of 10^k with room for a real swing of 2.5 times either way
FAR_NAMES = {3: "one thousandth", 4: "one ten-thousandth", 5: "one hundred-thousandth", 6: "one millionth", 7: "one ten-millionth"}
FAR_RULE = "unit_slip_far"


def far_reason(k: int) -> str:
    size = f"{10 ** k:,} times" if k > 0 else f"{FAR_NAMES[-k]} of"
    return f"Figures about {size} the years beside them, share capital too; being checked"


def _power(r: Optional[float]) -> Optional[int]:
    """k when r is 10^k within FAR_BAND, |k| from FAR_MIN to FAR_MAX; None otherwise."""
    if r is None or r <= 0:
        return None
    k = round(math.log10(r))
    if not FAR_MIN <= abs(k) <= FAR_MAX:
        return None
    return k if FAR_BAND[0] <= r / 10 ** k <= FAR_BAND[1] else None


def _nearest(vals: List[Optional[float]], anchor: List[int], i: int) -> List[float]:
    near = sorted(anchor, key=lambda j: (abs(j - i), j))[:NEIGHBOURS]
    return [vals[j] for j in near if vals[j] is not None and vals[j] > 0]


def _rel(x: Optional[float], base: List[float]) -> Optional[float]:
    if x is None or x <= 0 or not base:
        return None
    m = median(base)
    return x / m if m > 0 else None


def far_slip_years(bs: Dict[str, Any], pl: Optional[Dict[str, Any]] = None) -> List[Tuple[int, int]]:
    """[(index, k)] of the yearly balance-sheet columns rule 5 withholds, oldest first: k is the power of ten (5 for about 100,000 times)."""
    rows = (bs or {}).get("rows") or {}
    periods = (bs or {}).get("periods") or []
    n = len(periods)
    cap, ta, eq = _col(rows, "equity_capital", n), _col(rows, "total_assets", n), _col(rows, "total_equity", n)
    idx = [i for i in range(n) if cap[i] is not None and cap[i] > 0]
    if len(idx) < 3:
        return []
    last = idx[-1]
    anchor = [i for i in idx if max(cap[i], cap[last]) <= BS_AGREE * min(cap[i], cap[last])]
    if len(anchor) < 2:
        return []
    by_period = dict(zip((pl or {}).get("periods") or [], _col((pl or {}).get("rows") or {}, "diluted_shares_cr", len((pl or {}).get("periods") or []))))
    shares = [by_period.get(p) for p in periods]
    out: List[Tuple[int, int]] = []
    for i in idx:
        if i in anchor:
            continue
        k = _power(_rel(cap[i], _nearest(cap, anchor, i)))
        if k is None or _power(_rel(ta[i], _nearest(ta, anchor, i))) != k:
            continue
        if eq[i] is not None and eq[i] > 0 and _nearest(eq, anchor, i) and _power(_rel(eq[i], _nearest(eq, anchor, i))) != k:
            continue
        near_sh = _nearest(shares, anchor, i)
        if shares[i] and near_sh:
            r = _rel(shares[i], near_sh)
            if r is None or max(r, 1 / r) > NEIGHBOUR_SPREAD:
                continue     # the share count moved with the capital: a real reduction or issue
        elif k < 0:
            continue         # far below with no share count to witness it: never judged
        out.append((i, k))
    return out


def guard_far_years(table: Any, bs: Any) -> Tuple[Any, List[Dict[str, Any]]]:
    """Rule 5 on a yearly profit and loss or cash flow: the years whose balance sheet rule 5 withheld (entries with rule FAR_RULE) are withheld
    too; a profit and loss year only when its revenue (or total income) and expenses agree on the same factor against the nearest years not
    withheld. (table, the newly withheld entries); the same object when nothing is found."""
    if not isinstance(table, dict) or not table.get("periods") or not isinstance(table.get("rows"), dict) or not isinstance(bs, dict):
        return table, []
    marks = [e for e in bs.get("withheld") or [] if isinstance(e, dict) and e.get("rule") == FAR_RULE and isinstance(e.get("far"), int)]
    if not marks:
        return table, []
    ends = list(table.get("periodEnds") or [])
    n = len(table.get("periods") or [])
    done = {e.get("periodEnd") for e in table.get("withheld") or [] if isinstance(e, dict)}
    far_ends = {m.get("periodEnd") for m in marks}
    rows_in = table["rows"]
    is_pl = "expenses" in rows_in or "revenue" in rows_in or "total_income" in rows_in
    size = size_line(table)
    scale = "revenue" if any(size) else "total_income"
    keep = [j for j in range(n) if (ends[j] if j < len(ends) else None) not in far_ends]
    rows, added = None, []
    for m in marks:
        end = m.get("periodEnd")
        if end not in ends or end in done:
            continue
        i = ends.index(end)
        if is_pl:
            ok = True
            for key in (scale, "expenses"):
                col = size if key == "revenue" else _col(rows_in, key, n)
                if _power(_rel(abs(col[i]) if col[i] else None, [abs(v) for v in _nearest(col, keep, i)] or [])) != m["far"]:
                    ok = False
            if not ok:
                continue
        rows = rows or {k: (list(v) if isinstance(v, list) else v) for k, v in rows_in.items()}
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append({**_entry(table, i, FAR_RULE, far_reason(m["far"]), "all"), "far": m["far"]})
    if not added:
        return table, []
    log.warning("yearly %s: %s", "profit and loss" if is_pl else "cash flow", "; ".join(describe(added)))
    return _drop_notes({**table, "rows": rows, "withheld": list(table.get("withheld") or []) + added}, added), added


def guard_bs(bs: Any, pl: Any = None) -> Tuple[Any, List[Dict[str, Any]]]:
    """A yearly balance-sheet table with rules 4 and 4b applied: (table, the newly withheld entries); the same object when nothing is found."""
    if not isinstance(bs, dict) or not bs.get("periods") or not isinstance(bs.get("rows"), dict):
        return bs, []
    plx = pl if isinstance(pl, dict) else None
    far = far_slip_years(bs, plx)                                       # rule 5 first: a far unit also withholds the profit and loss and cash flow
    far_idx = {i for i, _ in far}
    found = [(i, t) for i, t in bs_slip_columns(bs, plx) if i not in far_idx]
    done = any(isinstance(e, dict) and e.get("latest") for e in bs.get("withheld") or [])   # judged once: never the year before it next
    latest = None if done else bs_latest_slip(bs)
    if latest and (latest[0] in far_idx or any(i == latest[0] for i, _ in found)):
        latest = None
    if not found and not latest and not far:
        return bs, []
    rows = {k: (list(v) if isinstance(v, list) else v) for k, v in bs["rows"].items()}
    added: List[Dict[str, Any]] = []
    for i, k in far:
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append({**_entry(bs, i, FAR_RULE, far_reason(k), "all"), "far": k})
    for i, times in found:
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append(_entry(bs, i, "unit_slip_bs", BS_REASON.format(times=f"{times:,}"), "all"))
    if latest:
        i, up = latest
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append({**_entry(bs, i, "unit_slip_bs", BS_LATEST_REASON if up else BS_LATEST_REASON_LOW, "all"), "latest": "up" if up else "down"})
    log.warning("yearly balance sheet: %s", "; ".join(describe(added)))
    return {**bs, "rows": rows, "withheld": list(bs.get("withheld") or []) + added}, added


def guard_latest_pl(pl: Any, bs: Any) -> Tuple[Any, List[Dict[str, Any]]]:
    """Rule 4b on the yearly profit and loss: the year whose balance sheet rule 4b withheld (its entry carries "latest") is withheld too when its
    revenue is in the same band against the year before's. (table, the newly withheld entries); the same object when nothing is found."""
    if not isinstance(pl, dict) or not pl.get("periods") or not isinstance(pl.get("rows"), dict) or not isinstance(bs, dict):
        return pl, []
    marks = [e for e in bs.get("withheld") or [] if isinstance(e, dict) and e.get("latest") in ("up", "down")]
    if not marks:
        return pl, []
    ends = list(pl.get("periodEnds") or [])
    n = len(pl.get("periods") or [])
    rev = size_line(pl)
    rows, added = None, []
    for m in marks:
        if m.get("periodEnd") not in ends:
            continue
        i = ends.index(m["periodEnd"])
        before = [j for j in range(i) if rev[j] is not None and rev[j] > 0]
        if rev[i] is None or rev[i] <= 0 or not before:
            continue
        up = m["latest"] == "up"
        if _band(rev[i] / rev[before[-1]]) is not up:
            continue
        rows = rows or {k: (list(v) if isinstance(v, list) else v) for k, v in pl["rows"].items()}
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append(_entry(pl, i, "unit_slip", PL_LATEST_REASON if up else PL_LATEST_REASON_LOW, "all"))
    if not added:
        return pl, []
    log.warning("yearly profit and loss: %s", "; ".join(describe(added)))
    return _drop_notes({**pl, "rows": rows, "withheld": list(pl.get("withheld") or []) + added}, added), added


def describe(entries: Sequence[Dict[str, Any]]) -> List[str]:
    """One line per withheld period: 'Sep 2025 (revenue, total_income, operating_profit): Revenue below zero ...; being checked'."""
    out = []
    for e in entries:
        rows = e.get("rows")
        which = f" ({', '.join(rows)})" if isinstance(rows, list) else ""
        out.append(f"{e.get('period') or e.get('periodEnd')}{which}: {e.get('reason') or e.get('note')}")
    return out


# ------------------------------------------------------------------------------------------------ rule 3: a stale newest quarter
def _quarter_ends_before(d: date, n: int = 8) -> List[date]:
    """The n latest quarter ends on or before d, newest first."""
    out, y = [], d.year
    while len(out) < n:
        for m, day in ((12, 31), (9, 30), (6, 30), (3, 31)):
            q = date(y, m, day)
            if q <= d and len(out) < n:
                out.append(q)
        y -= 1
    return out


def due_quarter_end(today: date) -> date:
    """The latest quarter end whose results were due by `today`: 45 days after the quarter's end, 60 after the January-March quarter."""
    ends = _quarter_ends_before(today)
    for q in ends:
        if q + timedelta(days=60 if q.month == 3 else 45) <= today:
            return q
    return ends[-1]


def months_between(a: date, b: date) -> int:
    return (b.year * 12 + b.month) - (a.year * 12 + a.month)


def _day(d: date) -> str:
    return f"{d.day} {d.strftime('%b %Y')}"


def stale_quarters(table: Any, today: date) -> Optional[Dict[str, Any]]:
    """Rule 3 on a quarterly table: None when the newest stored quarter is recent enough, else what the payload says about it."""
    if not isinstance(table, dict):
        return None
    pairs = [(p, parse_date(e)) for p, e in zip(table.get("periods") or [], table.get("periodEnds") or []) if e]
    pairs = [(p, e) for p, e in pairs if e]
    if not pairs:
        return None
    label, newest = max(pairs, key=lambda x: x[1])
    due = due_quarter_end(today)
    behind = months_between(newest, due)
    if behind < STALE_MONTHS:
        return None
    return {"newestQuarter": label or newest.strftime("%b %Y"), "newestQuarterEnd": newest.isoformat(), "resultsDueTo": due.isoformat(),
            "monthsBehind": behind,
            "reason": f"The newest quarter FinLit holds ended {_day(newest)}; results for later quarters, up to the one ended {_day(due)}, were due "
                      f"by now and are not in FinLit's data, so it is not the current quarter."}


def today_ist() -> date:
    return (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).date()


# ------------------------------------------------------------------------------------------------ a stored financials section (store.get_section)
def guard_financials(section: Any, today: date) -> Tuple[Any, bool]:
    """A stored financials section with rules 1 and 2 on its yearly and quarterly profit and loss, and rule 3's `stale` on the quarterly one:
    (section, changed). The same object comes back when nothing changed."""
    if not isinstance(section, dict):
        return section, False
    out, changed = section, False
    for part in ("yearly", "quarterly"):
        block = out.get(part)
        if not isinstance(block, dict) or not isinstance(block.get("pl"), dict):
            continue
        table, added = guard_pl(block["pl"])
        touched = bool(added)
        if part == "quarterly":
            stale = stale_quarters(table, today)
            if stale and table.get("stale") != stale:
                table, touched = {**table, "stale": stale}, True
            elif not stale and "stale" in table:
                table, touched = {k: v for k, v in table.items() if k != "stale"}, True
        if touched:
            if not changed:
                out, changed = {**out}, True
            out[part] = {**out[part], "pl": table}
    year = out.get("yearly")
    if isinstance(year, dict) and isinstance(year.get("bs"), dict):   # rule 4: a balance-sheet year in the wrong unit
        bs, added = guard_bs(year["bs"], year.get("pl"))
        if added:
            if not changed:
                out, changed = {**out}, True
            out["yearly"] = {**out["yearly"], "bs": bs}
        pl, more = guard_latest_pl(out["yearly"].get("pl"), bs)   # rule 4b: the same year's profit and loss
        if more:
            if not changed:
                out, changed = {**out}, True
            out["yearly"] = {**out["yearly"], "pl": pl}
        for name in ("pl", "cf"):                                   # rule 5: the same far-unit years of the profit and loss and cash flow
            t, far_more = guard_far_years(out["yearly"].get(name), bs)
            if far_more:
                if not changed:
                    out, changed = {**out}, True
                out["yearly"] = {**out["yearly"], name: t}
    return out, changed


def withheld_of(section: Any, key: str = "withheld") -> List[Dict[str, Any]]:
    """Every withheld (or, with key="flagged", noted) period of a financials section, flat, with its table named ('quarterly' or 'yearly')."""
    out: List[Dict[str, Any]] = []
    for part in ("yearly", "quarterly"):
        t = ((section or {}).get(part) or {}).get("pl") if isinstance(section, dict) and isinstance(section.get(part), dict) else None
        for e in (t or {}).get(key) or [] if isinstance(t, dict) else []:
            if isinstance(e, dict):
                out.append({"table": part, **e})
    bs = ((section or {}).get("yearly") or {}).get("bs") if isinstance(section, dict) and isinstance(section.get("yearly"), dict) else None
    for e in (bs or {}).get(key) or [] if isinstance(bs, dict) else []:   # rule 4
        if isinstance(e, dict):
            out.append({"table": "yearly balance sheet", **e})
    cf = ((section or {}).get("yearly") or {}).get("cf") if isinstance(section, dict) and isinstance(section.get("yearly"), dict) else None
    for e in (cf or {}).get(key) or [] if isinstance(cf, dict) else []:   # rule 5
        if isinstance(e, dict):
            out.append({"table": "yearly cash flow", **e})
    return out


def _quarters_unsold(pl_q: Any) -> Optional[bool]:
    """Do the last four quarters hold no revenue from operations? None when one of the four has no figure."""
    q = list(((pl_q or {}).get("rows") or {}).get("revenue") or [])[-4:]
    return sum(q) <= 0 and bool(no_sales_of(pl_q)) if len(q) == 4 and None not in q else None


def _of_quarters(value: Any, pl_q: Any) -> bool:
    """Is a sales growth labelled "Latest quarter vs year ago" really that of the quarters? The build gives both growth rates this label when either
    is from the quarters, so a yearly one can carry it (IBULLSLTD: 163,307.84%, FY26 on the 0.51 crore of other income of FY25). True when the
    quarters cannot tell."""
    q = list(((pl_q or {}).get("rows") or {}).get("revenue") or [])
    v = _num(value)
    if v is None or len(q) < 5 or _num(q[-1]) is None or not _num(q[-5]):
        return True
    return abs((q[-1] / q[-5] - 1) * 100 - v) <= max(1.0, abs(v) * 0.01)


def no_sales_multiple(pl: Any, pl_q: Any) -> bool:
    """Rule 2b: is there no price to sales? True when the four quarters it is measured on (without four quarters: the latest year) hold no
    revenue from operations."""
    q = _quarters_unsold(pl_q)
    if q is not None:
        return q
    periods = list((pl or {}).get("periods") or [])
    return bool(periods) and periods[-1] in unsold_of(pl)


def _unsold_why(pl: Any) -> str:
    """The reason for a blank ratio over the latest of these periods."""
    e = list(unsold_of(pl).values())
    return str(max(e, key=lambda x: str(x.get("periodEnd"))).get("ratios")) if e else NO_SALES_RATIOS


def _blank_ps(ratio_view: Dict[str, Any], pl: Dict[str, Any], pl_q: Optional[Dict[str, Any]]) -> None:
    """Rule 2b on the ratio view's price to sales: the latest one, and a year without revenue in the history."""
    bad = unsold_of(pl)
    for view in ("history", "valuationHistory"):
        h = ratio_view.get(view) or {}
        row = (h.get("rows") or {}).get("ps") if isinstance(h, dict) else None
        if isinstance(row, list):
            for j, p in enumerate(h.get("periods") or []):
                if p in bad and j < len(row):
                    row[j] = None
    if no_sales_multiple(pl, pl_q):
        (ratio_view.get("latest") or {}).pop("ps", None)
        ratio_view.setdefault("blanks", {})["ps"] = f"P/S is {_unsold_why(pl)}."


def blank_ratio_view(ratio_view: Dict[str, Any], pl: Dict[str, Any], pl_q: Optional[Dict[str, Any]] = None) -> List[str]:
    """Rule 2 on the report's ratio view (latest and history): every margin of a negative-revenue year, and every revenue growth rate whose
    current year or base year is one, is taken out with NOT_MEANINGFUL (in ratio_view["notMeaningful"] {key: {"periods", "reason"}} and, for a
    latest figure, in ratio_view["blanks"]). Returns the keys touched; nothing changes for a company without a negative revenue. Rule 2b the same
    way for a year without revenue from operations, with NO_SALES_RATIOS, and its price to sales (_blank_ps)."""
    _blank_ps(ratio_view, pl, pl_q)
    periods = list((pl or {}).get("periods") or [])
    rev = list(((pl or {}).get("rows") or {}).get("revenue") or [])
    none = unsold_of(pl)
    only = set(total_only_of(pl))
    bad = {p for p, v in zip(periods, rev) if negative(v)} | (set(none) - only)   # margins of the history: a total-only year keeps its net margin,
    off = [p in bad or p in only for p in periods]                                # which the ratio table measures on total income anyway
    unsold_now = bool(_quarters_unsold(pl_q))       # the last four quarters: what a TTM figure is measured on
    if not any(off) and not unsold_now:
        return []
    touched: Dict[str, set] = {}
    hist = ratio_view.get("history") or {}
    hp, hrows = list(hist.get("periods") or []), hist.get("rows") or {}
    without = set(none) - only
    for key in (*MARGIN_KEYS, *SALES_DAYS):
        row = hrows.get(key)
        if isinstance(row, list):
            for j, p in enumerate(hp):
                if p in (without if key in SALES_DAYS else bad) and j < len(row) and row[j] is not None:
                    row[j] = None
                    touched.setdefault(key, set()).add(p)
    latest = ratio_view.get("latest") or {}
    last = periods[-1] if periods else None
    for key in (*MARGIN_KEYS, *SALES_DAYS):
        e, years = latest.get(key), without if key in SALES_DAYS else bad
        if isinstance(e, dict) and (e.get("period") in years or (e.get("period") in (None, "Latest", "TTM") and (last in years or unsold_now))):
            latest.pop(key)
            touched.setdefault(key, set()).add(e.get("period") or last)
    if last in bad or last in only:   # FinLit's own margins of the latest year (analytics/derived.py leaves them out): say why, present or not
        for key in ("opm", "npm"):
            latest.pop(key, None)
            touched.setdefault(key, set()).add(last)
    n = len(periods)
    for key, back in list(GROWTH_KEYS.items()) + [("sales_cagr", 5)]:
        e = latest.get(key)
        span = back
        if isinstance(e, dict) and key == "sales_cagr" and isinstance(e.get("period"), str) and e["period"].endswith("Y") and e["period"][:-1].isdigit():
            span = int(e["period"][:-1])
        if n <= span or (isinstance(e, dict) and str(e.get("period") or "").startswith("Latest quarter") and _of_quarters(e.get("value"), pl_q)):
            continue     # too short a history, or a growth measured on quarters (derived.py's fallback), which this year's revenue is not part of
        if off and (off[-1] or off[-1 - span]):   # the current value or the base of this growth rate is a negative revenue, or none at all
            latest.pop(key, None)
            touched.setdefault(key, set()).add(last)
    if not touched:
        return []
    nm = ratio_view.setdefault("notMeaningful", {})
    blanks = ratio_view.setdefault("blanks", {})
    for key, ps in touched.items():
        why = _unsold_why(pl) if none and not any(negative(v) for v in rev) else NOT_MEANINGFUL
        nm[key] = {"periods": sorted(p for p in ps if p), "reason": why}
        if key not in latest:
            blanks.setdefault(key, why)
    return sorted(touched)


def has_unsold(fin: Any) -> bool:
    """Does a (guarded) financials section hold a year, or four last quarters, without a known revenue from operations?"""
    pl, pl_q = (((fin or {}).get(k) or {}).get("pl") or {} for k in ("yearly", "quarterly"))
    return bool(unsold_of(pl)) or no_sales_multiple(pl, pl_q)


def on_ratios(view: Any, fin: Any) -> Any:
    """A stored ratios section as served: a report built before rules 2b and 2c follows them at once (live check of 29 Dec 2026: State Trading, with "no
    revenue from operations" in every year, still showed a net margin of 670.91%, "about 670.9 of every 100 of sales as profit"). The build's own
    rule (blank_ratio_view) on a copy; the very same object for every other company, and for a report already built with them. `fin`: its guarded
    financials."""
    if not isinstance(view, dict) or not has_unsold(fin):
        return view
    new = copy.deepcopy(view)
    blank_ratio_view(new, fin["yearly"].get("pl") or {}, (fin.get("quarterly") or {}).get("pl"))
    latest = new.get("latest") or {}
    for g in new.get("groups") or []:
        if isinstance(g, dict) and isinstance(g.get("keys"), list):
            g["keys"] = [k for k in g["keys"] if k in latest]
    return view if new == view else new


NOTE_NEEDS = {"npm": ("npm",), "sales_cagr": ("sales_cagr",), "profit_cagr": ("sales_cagr",)}      # a written finding -> the figures it quotes


def on_summary(summary: Any, fin: Any) -> Any:
    """The same for a stored summary: its headline figures and the written findings that rest on sales. The very same object when nothing changes."""
    if not isinstance(summary, dict) or not has_unsold(fin):
        return summary
    metrics = [m for m in summary.get("keyMetrics") or [] if isinstance(m, dict)]
    view = {"latest": {str(m.get("key")): dict(m) for m in metrics}}
    gone = set(blank_ratio_view(view, fin["yearly"].get("pl") or {}, (fin.get("quarterly") or {}).get("pl"))) | set(view["blanks"] if "blanks" in view else ())
    new = {**summary}
    if metrics:
        new["keyMetrics"] = [m for m in metrics if m.get("key") not in gone]
    for part in ("strengths", "watchouts"):
        if isinstance(summary.get(part), list):
            new[part] = [n for n in summary[part] if not (isinstance(n, dict) and gone & set(NOTE_NEEDS.get(str(n.get("key")), ())))]
    return summary if new == summary else new


_SEEN: "OrderedDict[Tuple[str, str], Optional[Tuple[bytes, str]]]" = OrderedDict()   # (etag, day) -> None (nothing to change) or (body, etag)
SEEN_MAX = 20000


def guard_body(body: bytes, etag: str, today: Optional[date] = None) -> Tuple[bytes, str]:
    """A stored financials section's bytes with the rules applied, and a new etag ("-s" and a short digest of the new bytes, so a stale flag that
    comes or goes with the date changes it too) when anything changed; the same bytes and etag otherwise. Each stored version is looked at once per
    process and day (remembered by its etag), so a read costs a dictionary lookup."""
    from .. import jsonx
    day = today or today_ist()
    key = (etag, day.isoformat())
    if key in _SEEN:
        _SEEN.move_to_end(key)
        hit = _SEEN[key]
        return hit if hit is not None else (body, etag)
    try:
        new, changed = guard_financials(jsonx.loads(body), day)
        result = None
        if changed:
            fresh = jsonx.dumps(new)
            tag = hashlib.sha1(fresh).hexdigest()[:8]  # nosec B324 - cache validator, not security
            result = (fresh, (etag[:-1] + f'-s{tag}"') if etag.endswith('"') else f"{etag}-s{tag}")
    except Exception:   # never fail a read over this check; the stored bytes are served as before
        log.exception("sanity check skipped for a stored financials section")
        return body, etag
    _SEEN[key] = result
    if len(_SEEN) > SEEN_MAX:
        _SEEN.popitem(last=False)
    return result if result is not None else (body, etag)
