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
2. A NEGATIVE REVENUE (yearly or quarterly): revenue below zero is shown blank, with its reason, which names the figure received (Rrp
   Semiconductor's -6.82 Cr is what its own results filing printed, by the reports read on 21 Dec 2026: the reason says what it is, and only the
   margins and growth rates that cannot be worked out from a negative revenue are kept from it). Total income is blanked too when it is below zero,
   and operating profit, which FinLit works out from that revenue. Every other line (expenses, profit before tax, tax, net profit, EPS) is the
   company's own reported line and stays.
3. A STALE NEWEST QUARTER: the newest stored quarter ends STALE_MONTHS (9) months or more before the latest quarter end whose results were due by
   today (listed companies file within 45 days of a quarter's end, 60 for the January-March quarter: SEBI LODR regulation 33), i.e. three or more
   quarters' results are missing. Nothing is blanked: the payload says so (`stale` on the quarterly table, dataQuality.staleQuarters in the
   summary), with the quarter's date, so no "latest quarter" line calls it current. Half-yearly filers (SME boards) are at most about six months
   behind when on time and are never flagged.

Applied where the profit and loss tables are built (statements.profit_and_loss: the stored financials section, the quarter results light path and
every rebuild) and where a stored financials section is read (store.get_section), so reports stored before this change are guarded too until their
nightly rebuild. Kept apart from the duplicate-period check of #907 (normalize/duplicates.py, its own `blanked` list) on purpose."""
from __future__ import annotations

import hashlib
import logging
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
NEGATIVE_REASON = "Revenue below zero ({value} Cr as received), so no margin or growth can be worked out from it; being checked"   # the figure is named, never hidden
NEGATIVE_ROWS = ("revenue", "total_income", "operating_profit")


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


def _in_band(r: Optional[float]) -> bool:
    return r is not None and SLIP_LOW <= r <= SLIP_HIGH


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
    """The indexes of the columns of a profit and loss table that rule 1 calls a likely unit slip (oldest first)."""
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    if n < 3:
        return []
    cols = {k: _col(rows, k, n) for k in MONEY}
    eps, shares = _col(rows, "eps", n), _col(rows, "diluted_shares_cr", n)
    scale = "revenue" if any(cols["revenue"]) else "total_income"
    out: List[int] = []
    for i in range(n):
        s = cols[scale]
        left, right = _side(s, i, -1), _side(s, i, 1)
        both = left + right
        if len(both) < 2 or s[i] is None:
            continue
        if max(abs(b) for b in both) > NEIGHBOUR_SPREAD * min(abs(b) for b in both):
            continue     # the neighbours themselves swing (or one of them is a slip): no steady size to judge against
        if not _in_band(_ratio(s[i], both)) or not _in_band(_ratio(cols["expenses"][i], _around(cols["expenses"], i))):
            continue
        compared = agree = 0
        for k in MONEY:
            r = _ratio(cols[k][i], _around(cols[k], i))
            if r is None:
                continue
            compared += 1
            agree += _in_band(r)
        if compared < 3 or agree < SLIP_SHARE * compared:
            continue
        if left and right:       # isolated: in the band against each side on its own, so the period after it is back at the old size
            ok = _in_band(_ratio(s[i], left)) and _in_band(_ratio(s[i], right))
        else:                    # the newest (or oldest) period: its own EPS must contradict its money lines
            np_, e, sh = cols["net_profit"][i], eps[i], shares[i]
            ok = bool(np_ and e and sh) and _in_band(abs(np_) / abs(e * sh))
        if ok:
            out.append(i)
    return out


def negative_revenue_columns(table: Dict[str, Any]) -> List[int]:
    rows = (table or {}).get("rows") or {}
    n = len((table or {}).get("periods") or [])
    return [i for i, v in enumerate(_col(rows, "revenue", n)) if v is not None and v < 0]


def _entry(table: Dict[str, Any], i: int, rule: str, reason: str, rows: Any) -> Dict[str, Any]:
    periods, ends = table.get("periods") or [], table.get("periodEnds") or []
    return {"period": periods[i] if i < len(periods) else None, "periodEnd": ends[i] if i < len(ends) else None, "rule": rule,
            "rows": rows, "reason": reason}


def guard_pl(table: Any) -> Tuple[Any, List[Dict[str, Any]]]:
    """A built (or stored) profit and loss table with rules 1 and 2 applied: (table, the newly withheld entries). The same object comes back,
    untouched, when nothing is found, so a clean table keeps its bytes. Running it twice changes nothing more (a blank is never judged again)."""
    if not isinstance(table, dict) or not table.get("periods") or not isinstance(table.get("rows"), dict):
        return table, []
    kind = "quarters" if table.get("period") == "quarterly" else "years"
    slips = slip_columns(table)
    negs = [i for i in negative_revenue_columns(table) if i not in slips]
    if not slips and not negs:
        return table, []
    rows = {k: (list(v) if isinstance(v, list) else v) for k, v in table["rows"].items()}
    added: List[Dict[str, Any]] = []
    for i in slips:
        for v in rows.values():
            if isinstance(v, list) and i < len(v):
                v[i] = None
        added.append(_entry(table, i, "unit_slip", SLIP_REASON.format(kind=kind), "all"))
    for i in negs:
        value = _num(rows["revenue"][i])
        gone = []
        for k in NEGATIVE_ROWS:
            v = rows.get(k)
            if isinstance(v, list) and i < len(v) and v[i] is not None and (k == "operating_profit" or v[i] < 0):
                v[i] = None
                gone.append(k)
        added.append(_entry(table, i, "negative_revenue", NEGATIVE_REASON.format(value=f"\u2212{abs(value or 0):,.2f}"), gone))
    added.sort(key=lambda e: str(e.get("periodEnd") or ""))
    out = {**table, "rows": rows, "withheld": list(table.get("withheld") or []) + added}
    log.warning("%s profit and loss: %s", table.get("period"), "; ".join(describe(added)))
    return out, added


def describe(entries: Sequence[Dict[str, Any]]) -> List[str]:
    """One line per withheld period: 'Sep 2025 (revenue, total_income, operating_profit): Revenue below zero ...; being checked'."""
    out = []
    for e in entries:
        rows = e.get("rows")
        which = f" ({', '.join(rows)})" if isinstance(rows, list) else ""
        out.append(f"{e.get('period') or e.get('periodEnd')}{which}: {e.get('reason')}")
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
    return out, changed


def withheld_of(section: Any) -> List[Dict[str, Any]]:
    """Every withheld period of a financials section, flat, with its table named ('quarterly' or 'yearly')."""
    out: List[Dict[str, Any]] = []
    for part in ("yearly", "quarterly"):
        t = ((section or {}).get(part) or {}).get("pl") if isinstance(section, dict) and isinstance(section.get(part), dict) else None
        for e in (t or {}).get("withheld") or [] if isinstance(t, dict) else []:
            if isinstance(e, dict):
                out.append({"table": part, **e})
    return out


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
