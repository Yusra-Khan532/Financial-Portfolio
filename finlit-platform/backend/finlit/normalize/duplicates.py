"""Task #907 (launch-critical; found by the data-even session, 21 Dec 2026): two different periods of one company with every line equal.

In 88 of 3,666 companies checked, a later period carried exactly the figures of an earlier one (131 pairs): Timken's Jan-Mar 2026 quarter was its
Jan-Mar 2025 quarter (1,089.83 / 158.31), Dalmia Bharat Sugar's, Dhanuka's and Shree Ganesh's FY26 was their FY25, Aarti Drugs', MMTC's and Suraj
Estate's Apr-Jun 2025 quarter was Apr-Jun 2024, Krishna Ventures' Jul-Sep 2026 was Jul-Sep 2025. Read on the live site on 21 Dec 2026
(docs/DUPLICATE-PERIODS.md). The pattern is an exchange results filing's year-ago column stored as the current period: a Jan-Mar 2026 results
filing prints the Jan-Mar 2025 quarter and FY25 beside the current figures. Every growth rate, TTM sum and ratio built on such a period is wrong.

THE RULE (one function for every reader, so the company page, the screener, FinLit AI and the deep reports agree):
  * Two periods of the same table (one company, one statement basis, one period kind: yearly or quarterly; profit and loss, balance sheet or
    cash flow) are the same figures when every money line either holds is equal (to the paisa crore, as stored: two decimals) and at least
    MIN_LINES of them are non-zero, so a sparse or empty period is never flagged by accident.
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
MIN_LINES = 4          # non-zero money lines a period needs before it can be called a copy
RULE = "later period"  # which of an equal pair is blanked (recorded with every blank)
REASON = "Same figures as {orig}; being checked"
# The four tables of a stored financials section: (path, statement kind)
SECTION_TABLES: Tuple[Tuple[str, str, str], ...] = (("yearly", "pl", "pl"), ("yearly", "bs", "bs"), ("yearly", "cf", "cf"), ("quarterly", "pl", "pl"))


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None
    return float(v)


def signature(values: Dict[str, Any], kind: str) -> Optional[Tuple[Tuple[str, float], ...]]:
    """One period's money lines as a comparable key: ((line, value to two decimals), ...) over the lines it holds, or None when fewer than
    MIN_LINES of them are non-zero (a sparse or empty period is never compared)."""
    pairs = []
    for k in LINES[kind]:
        v = _num(values.get(k))
        if v is not None:
            pairs.append((k, round(v, 2) + 0.0))   # + 0.0: -0.0 and 0.0 are the same figure
    if sum(1 for _, v in pairs if v) < MIN_LINES:
        return None
    return tuple(pairs)


def copies(signatures: Sequence[Optional[tuple]]) -> Dict[int, int]:
    """{index of a copy: index of the first period with the same figures}, the periods oldest first. The later period of an equal pair is the copy."""
    first: Dict[tuple, int] = {}
    out: Dict[int, int] = {}
    for j, s in enumerate(signatures):
        if s is None:
            continue
        if s in first:
            out[j] = first[s]
        else:
            first[s] = j
    return out


def entry(period: Optional[str], end: Optional[str], same_as: Optional[str], same_end: Optional[str]) -> Dict[str, Any]:
    """One blanked period, as stored in a table's `blanked` list (and listed by scripts/duplicate_periods.py)."""
    return {"period": period, "periodEnd": end, "sameAs": same_as, "sameAsEnd": same_end, "rule": RULE,
            "reason": REASON.format(orig=same_as or same_end or "an earlier period")}


def column_signatures(table: Dict[str, Any], kind: str) -> List[Optional[tuple]]:
    rows = table.get("rows") or {}
    n = len(table.get("periods") or [])

    def at(k: str, i: int) -> Any:
        v = rows.get(k)
        return v[i] if isinstance(v, list) and i < len(v) else None
    return [signature({k: at(k, i) for k in LINES[kind]}, kind) for i in range(n)]


def blank_columns(table: Dict[str, Any], found: Dict[int, Tuple[Optional[str], Optional[str]]]) -> Dict[str, Any]:
    """The table with the columns in `found` ({index: (same-as label, same-as end)}) made null and named in `blanked`. A new dict; `table` is
    left as it is."""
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
    found = copies(column_signatures(table, kind))
    if not found:
        return table, []
    periods, ends = table.get("periods") or [], table.get("periodEnds") or []
    out = blank_columns(table, {j: (periods[i] if i < len(periods) else None, ends[i] if i < len(ends) else None) for j, i in found.items()})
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
    """The quarterly profit and loss table alone (the readers that slice only it: the results page, the Learn figures)."""
    return guard_table(table, "pl")[0]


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
