"""Task #907 (launch-critical; found by the data-even session, 21 Dec 2026): two different periods of one company with every line equal.

In 88 of 3,666 companies checked, a later period carried exactly the figures of an earlier one (131 pairs): Timken's Jan-Mar 2026 quarter was its
Jan-Mar 2025 quarter (1,089.83 / 158.31), Dalmia Bharat Sugar's, Dhanuka's and Shree Ganesh's FY26 was their FY25, Aarti Drugs', MMTC's and Suraj
Estate's Apr-Jun 2025 quarter was Apr-Jun 2024, Krishna Ventures' Jul-Sep 2026 was Jul-Sep 2025. Read on the live site on 21 Dec 2026
(docs/DUPLICATE-PERIODS.md). The pattern is an exchange results filing's year-ago column stored as the current period: a Jan-Mar 2026 results
filing prints the Jan-Mar 2025 quarter and FY25 beside the current figures. Every growth rate, TTM sum and ratio built on such a period is wrong.

THE RULE (one function for every reader, so the company page, the screener, FinLit AI and the deep reports agree):
  * Two periods of the same table (one company, one statement basis, one period kind: yearly or quarterly; profit and loss, balance sheet or
    cash flow) are the same figures when at least COPY_MIN_EQUAL non-zero money lines are equal (to the paisa crore, as stored: two decimals)
    and at least COPY_SHARE of the lines non-zero in either period are (since 22 Dec 2026: zero and blank lines never count, so a sparse or
    empty period is never flagged by accident), or by the run rule: RUN_MIN or more later periods all equal to the same earlier one.
  * EPS and the share count are NOT compared: the provider works EPS out on each period's own share count, so a copied period can carry its own
    EPS (Aarti Drugs Jun 2025: every money line equal to Jun 2024, EPS 5.91 against 5.86 on 9.13 Cr shares against 9.19 Cr; Suraj Estate the same).
  * THE COPY IS THE LATER PERIOD: a results filing prints the year-ago column beside the current one, never the other way round, so the period
    that has the earlier one's figures is the one without its own. The earlier period keeps its figures; when three or more periods are equal,
    every one after the first is a copy.
  * The copy is shown blank (every row of that column null, EPS included) with its reason ("Same figures as Mar 2025; being checked"), in the
    table's `blanked` list. Nothing is worked out from a null: no YoY or QoQ growth, no TTM, no CAGR, no ratio (every consumer already skips a
    null, and tests/test_duplicate_periods_907.py proves each one).
  * The raw rows are never changed: the provider's answer stays as received (finedge_raw, the bundle); only the built tables carry the blank.

Applied where the tables are built (statements._table, so the stored financials section, the quarter results light path and every rebuild) and
where a stored section is read (store.get_section for the financials section, screener/compute.compute, the results page, the Learn readers),
so reports stored before this change are guarded too until their nightly rebuild."""
from __future__ import annotations

import logging
from collections import OrderedDict
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.duplicates")

# The money lines compared, by statement. EPS and the share count are left out on purpose (see above).
LINES: Dict[str, Tuple[str, ...]] = {
    "pl": ("revenue", "other_income", "total_income", "expenses", "operating_profit", "finance_costs", "depreciation", "exceptional_items",
           "discontinued_profit", "profit_before_tax", "tax", "net_profit"),
    "bs": ("equity_capital", "reserves", "total_equity", "minority_interest", "borrowings", "other_liabilities", "total_liabilities", "total_assets",
           "fixed_assets", "cwip", "investments", "inventories", "receivables", "cash", "current_assets", "current_liabilities"),
    "cf": ("operating", "investing", "financing", "net_cash_flow", "capex", "free_cash_flow", "dividends_paid"),
}
# 22 Dec 2026 (the owner's Console compare, through the coordinator). Rrp Semiconductor's FY23 was blanked as a copy of FY22 while the two years
# differ (revenue 0 both years; expenses and the net loss -7.23 lakh against -6.57 lakh, both -0.07 Cr at two decimals: ONE equal non-zero line).
# 512065's Apr-Jun 2026 quarter IS Apr-Jun 2024's (12 of 14 non-zero lines equal, revenue 43.38 lakh): size is not the signal, the share of
# equal non-zero lines is. Zero and blank lines never count. A later period is an EXACT COPY of an earlier one when at least COPY_MIN_EQUAL
# non-zero lines are equal (to the paisa crore, as stored) AND at least COPY_SHARE of the lines non-zero in either period are equal. THE RUN
# RULE: when RUN_MIN or more later periods have every non-zero line equal to the same earlier period's (at least RUN_MIN_LINES such lines), each
# is a copy whatever its size (526009: nine quarters all Dec 2023's), as no business reports the same figures again and again.
COPY_MIN_EQUAL = 6
# 22 Dec 2026 (the coordinator, after the owner's compare: the cause is precision, not size): where the build holds the provider's full-rupee
# figures (statements._copied_rows), four non-zero lines equal to the rupee are not chance: a copy needs COPY_MIN_EQUAL_RUPEES of them (and
# COPY_SHARE). Such a table is marked "copiesBy": "rupees", and the two-decimal rule above, kept for sections stored before their rebuild, then
# leaves its copies as the build judged them (guard_table). Two-decimal crore cannot tell thin periods apart: that is the read-time rule's limit.
COPY_MIN_EQUAL_RUPEES = 4
COPY_SHARE = 0.8
RUN_MIN = 3
RUN_MIN_LINES = 2
MIN_LINES = RUN_MIN_LINES   # non-zero money lines a period needs before it is compared at all
RULE = "later period"  # which of an equal pair is blanked (recorded with every blank)
REASON = "Same figures as {orig}; being checked"
# 22 Dec 2026 (A3-odd's depth pass: Welspun Enterprises' FY23 balance sheet is its FY22 one, 15 of 16 lines, two of them 0.01 apart; only
# receivables differ, 137.68 against 1,779.41): A NEAR COPY. A later period whose money lines all equal an earlier period's, to within 0.01
# (one paisa crore of rounding), except at most NEAR_MAX_DIFF of them, with at least NEAR_MIN_EQUAL lines of NEAR_FLOOR crore or more equal,
# is the earlier period's figures with one line patched, not a period of its own. It is blanked the same way, with its own reason. The floor
# keeps the rule off dormant micro companies, whose lines of a few lakh can repeat to the paisa crore by themselves (Alna Trading, Galada
# Finance in the read of every stored report on 22 Dec 2026; that read is in docs/DATA-MISMATCHES.md, point 3c).
NEAR_MIN_EQUAL = 10
NEAR_FLOOR = 1.0
NEAR_MAX_DIFF = 1
NEAR_TOL = 0.011
NEAR_REASON = "Nearly the same figures as {orig} ({equal} of {total} lines equal); being checked"
# The four tables of a stored financials section: (path, statement kind)
SECTION_TABLES: Tuple[Tuple[str, str, str], ...] = (("yearly", "pl", "pl"), ("yearly", "bs", "bs"), ("yearly", "cf", "cf"), ("quarterly", "pl", "pl"))


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def signature(values: Dict[str, Any], kind: str, digits: int = 2) -> Optional[Tuple[Tuple[str, float], ...]]:
    """One period's money lines as a comparable key: ((line, value to two decimals), ...) over the lines it holds, or None when fewer than
    MIN_LINES of them are non-zero (an empty period is never compared)."""
    pairs = []
    for k in LINES[kind]:
        v = _num(values.get(k))
        if v is not None:
            pairs.append((k, round(v, digits) + 0.0))   # + 0.0: -0.0 and 0.0 are the same figure
    if sum(1 for _, v in pairs if v) < MIN_LINES:
        return None
    return tuple(pairs)


def equal_lines(a: tuple, b: tuple) -> Tuple[int, int]:
    """(non-zero lines equal in both, lines non-zero in either): zero and blank lines never count. Pure."""
    A, B = dict(a), dict(b)
    keys = [k for k in set(A) | set(B) if A.get(k) or B.get(k)]
    return sum(1 for k in keys if A.get(k) and B.get(k) and A[k] == B[k]), len(keys)


def copies(signatures: Sequence[Optional[tuple]], min_equal: int = COPY_MIN_EQUAL) -> Dict[int, int]:
    """{index of a copy: index of the earlier period it copies}, the periods oldest first. The later period of an equal pair is the copy; a copy
    is never taken as an original. By the share rule (COPY_MIN_EQUAL, COPY_SHARE), then the run rule (RUN_MIN)."""
    out: Dict[int, int] = {}
    for j, b in enumerate(signatures):
        if b is None:
            continue
        for i in range(j):
            a = signatures[i]
            if a is None or i in out:
                continue
            eq, n = equal_lines(a, b)
            if eq >= min_equal and eq >= COPY_SHARE * n:
                out[j] = i
                break
    for i, a in enumerate(signatures):
        if a is None or i in out:
            continue
        run = []
        for j in range(i + 1, len(signatures)):
            b = signatures[j]
            if b is None or j in out:
                continue
            eq, n = equal_lines(a, b)
            if n >= RUN_MIN_LINES and eq == n:
                run.append(j)
        if len(run) >= RUN_MIN:
            for j in run:
                out[j] = i
    return out


def near_copies(signatures: Sequence[Optional[tuple]], skip: Iterable[int] = ()) -> Dict[int, Tuple[int, int, int]]:
    """{index of a near copy: (index of the earlier period it repeats, lines equal, lines compared)}, the periods oldest first (NEAR_MIN_EQUAL).
    Periods in `skip` (exact copies, found first) are neither flagged again nor taken as the original; nor is a near copy itself."""
    skip = set(skip)
    out: Dict[int, Tuple[int, int, int]] = {}
    for j, b in enumerate(signatures):
        if b is None or j in skip:
            continue
        bj = dict(b)
        for i in range(j):
            a = signatures[i]
            if a is None or i in skip or i in out:
                continue
            ai = dict(a)
            keys = [k for k in set(ai) | set(bj) if ai.get(k) or bj.get(k)]
            same = [k for k in keys if k in ai and k in bj and abs(ai[k] - bj[k]) <= NEAR_TOL]
            material = sum(1 for k in same if abs(ai[k]) >= NEAR_FLOOR)
            equal = len(same)
            if material >= NEAR_MIN_EQUAL and len(keys) - equal <= NEAR_MAX_DIFF:
                out[j] = (i, equal, len(keys))
                break
    return out


def entry(period: Optional[str], end: Optional[str], same_as: Optional[str], same_end: Optional[str], reason: Optional[str] = None) -> Dict[str, Any]:
    """One blanked period, as stored in a table's `blanked` list (and listed by scripts/duplicate_periods.py)."""
    return {"period": period, "periodEnd": end, "sameAs": same_as, "sameAsEnd": same_end, "rule": RULE,
            "reason": reason or REASON.format(orig=same_as or same_end or "an earlier period")}


def column_signatures(table: Dict[str, Any], kind: str) -> List[Optional[tuple]]:
    rows = table.get("rows") or {}
    n = len(table.get("periods") or [])

    def at(k: str, i: int) -> Any:
        v = rows.get(k)
        return v[i] if isinstance(v, list) and i < len(v) else None
    return [signature({k: at(k, i) for k in LINES[kind]}, kind) for i in range(n)]


def blank_columns(table: Dict[str, Any], found: Dict[int, Tuple[Any, ...]]) -> Dict[str, Any]:
    """The table with the columns in `found` ({index: (same-as label, same-as end[, reason])}) made null and named in `blanked`. A new dict;
    `table` is left as it is."""
    periods, ends = table.get("periods") or [], table.get("periodEnds") or []
    rows = {k: ([None if i in found else x for i, x in enumerate(v)] if isinstance(v, list) else v) for k, v in (table.get("rows") or {}).items()}
    have = {(b.get("periodEnd"), b.get("period")) for b in table.get("blanked") or [] if isinstance(b, dict)}
    added = [entry(periods[i] if i < len(periods) else None, ends[i] if i < len(ends) else None, *found[i]) for i in sorted(found)]
    blanked = list(table.get("blanked") or []) + [b for b in added if (b["periodEnd"], b["period"]) not in have]
    return {**table, "rows": rows, "blanked": blanked}


def guard_table(table: Any, kind: str) -> Tuple[Any, List[Dict[str, Any]]]:
    """A built (or stored) statement table with every copied period blanked: (table, the newly blanked entries). The same object comes back,
    untouched, when nothing is found, so a clean table costs one pass and keeps its bytes. Running it twice changes nothing more."""
    if not isinstance(table, dict) or kind not in LINES or not table.get("periods"):
        return table, []
    sigs = column_signatures(table, kind)
    found = copies(sigs) if table.get("copiesBy") != "rupees" else {}   # a table built at full precision keeps the build's judgement
    near = near_copies(sigs, skip=found)
    if not found and not near:
        return table, []
    periods, ends = table.get("periods") or [], table.get("periodEnds") or []

    def lab(i: int) -> Tuple[Optional[str], Optional[str]]:
        return periods[i] if i < len(periods) else None, ends[i] if i < len(ends) else None
    marks: Dict[int, Tuple[Any, ...]] = {j: lab(i) for j, i in found.items()}
    for j, (i, equal, total) in near.items():
        same, end = lab(i)
        marks[j] = (same, end, NEAR_REASON.format(orig=same or end or "an earlier period", equal=equal, total=total))
    out = blank_columns(table, marks)
    return out, out["blanked"][len(table.get("blanked") or []):]


def guard_financials(section: Any) -> Tuple[Any, bool]:
    """A stored financials section ({"yearly": {"pl", "bs", "cf"}, "quarterly": {"pl"}}) with each of its four tables guarded: (section, changed).
    The same object comes back when nothing changed."""
    if not isinstance(section, dict):
        return section, False
    changed, out = False, section
    for part, name, kind in SECTION_TABLES:
        block = out.get(part)
        if not isinstance(block, dict) or not isinstance(block.get(name), dict):
            continue
        new, added = guard_table(block[name], kind)
        if added:
            if not changed:
                out = {**out}
                changed = True
            out[part] = {**out[part], name: new}
    return out, changed


def guard_quarterly_pl(table: Any) -> Any:
    """The quarterly profit and loss table alone (the readers that slice only it: the results page, the Learn figures), with the copied periods
    blank (#907) and then the likely unit slips either way (normalize/sanity.py rule 1, 22 Dec 2026: IMPAL's Apr-Jun 2026 at 1/100), so no
    quarter sum, growth rate or four-quarter profit read from the database takes either in."""
    from . import sanity
    return sanity.guard_pl(guard_table(table, "pl")[0])[0]


def blanked_of(section: Any) -> List[Dict[str, Any]]:
    """Every blanked period of a financials section, flat: [{"table": "quarterly pl", "period", "sameAs", "reason", ...}]. For the ingest run's
    record, the report's data-quality block and FinLit AI's notes."""
    out: List[Dict[str, Any]] = []
    if not isinstance(section, dict):
        return out
    for part, name, _kind in SECTION_TABLES:
        t = (section.get(part) or {}).get(name) if isinstance(section.get(part), dict) else None
        for b in (t or {}).get("blanked") or [] if isinstance(t, dict) else []:
            if isinstance(b, dict):
                out.append({"table": f"{part} {name}", **b})
    return out


def describe(entries: Iterable[Dict[str, Any]]) -> List[str]:
    """One line per blanked period: 'quarterly pl Mar 2026: Same figures as Mar 2025; being checked'."""
    return [f"{e.get('table', '')} {e.get('period') or e.get('periodEnd')}: {e.get('reason')}".strip() for e in entries]


# ------------------------------------------------------------------------------------------------ a stored section, as bytes (store.get_section)
_SEEN: "OrderedDict[str, Optional[Tuple[bytes, str]]]" = OrderedDict()   # etag -> None (nothing to blank) or the guarded (body, etag)
SEEN_MAX = 20000      # etags remembered (a clean one costs a few dozen bytes; only the ~2% with a copy keep their guarded bytes)


def guard_body(body: bytes, etag: str) -> Tuple[bytes, str]:
    """A stored financials section's bytes with every copied period blanked, and a new etag ("-p" added) when anything changed; the same bytes
    and etag otherwise. Each stored version is looked at once per process (remembered by its etag), so a read costs a dictionary lookup."""
    from .. import jsonx
    hit = _SEEN.get(etag)
    if etag in _SEEN:
        _SEEN.move_to_end(etag)
        return hit if hit is not None else (body, etag)
    try:
        section = jsonx.loads(body)
        new, changed = guard_financials(section)
        result = None
        if changed:
            result = (jsonx.dumps(new), (etag[:-1] + '-p"') if etag.endswith('"') else etag + "-p")
    except Exception:   # never fail a read over this check; the stored bytes are served as before
        log.exception("duplicate-period check skipped for a stored financials section")
        return body, etag
    _SEEN[etag] = result
    if len(_SEEN) > SEEN_MAX:
        _SEEN.popitem(last=False)
    return result if result is not None else (body, etag)
