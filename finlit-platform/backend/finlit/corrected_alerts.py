"""Tasks #940 and #944: no member is alerted because FinLit corrected a figure.

Other income (rule 2b) and the second source's total income (rule 2c) once stood as revenue. When the figure is blanked, and again when the company's
report is rebuilt with its true revenue, nothing happened at the company, so no alert may follow from it:
  * a member's own alert (alertengine.evaluate): when the value kept from the last check is what those lines gave, the side of the target is learned
    again without an alert (`wrong_values`, `was_wrong`). A new quarter still alerts, because the value kept is then another quarter's true revenue;
  * the built-in watchlist alerts: a finding on a quarter that was out before the correction (up to KNOWN_UNTIL) is marked as told and not sent
    (`corrected`). Later quarters alert as always."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from .normalize.common import months_apart
from .normalize.sanity import unsold_of

KNOWN_UNTIL = "2026-09-30"      # the last quarter whose results were due before the correction went live (SEBI: by 29 November)
NEAR = 0.02                     # crore, or points of growth: two rounded figures
FILING_NOTE = "total income only"   # resultsread/store.merge's words for a quarter taken whole from the filing in place of the second source's


def _at(xs: Any, i: int) -> Optional[float]:
    return float(xs[i]) if isinstance(xs, list) and len(xs) >= -i and isinstance(xs[i], (int, float)) and not isinstance(xs[i], bool) else None


def wrong_values(table: Dict[str, Any], gap_of: Any) -> Dict[str, List[float]]:
    """What q_revenue and rev_profit_gap read before the correction, from a corrected quarterly table: total income in the place of revenue, in the
    newest quarter, the one a year earlier, or both. `gap_of` is alertengine.quarter_gap."""
    ends = table.get("periodEnds") or []
    if not ends or not ends[-1] or str(ends[-1])[:10] > KNOWN_UNTIL:
        return {}       # a later quarter was never read the old way
    rows = table.get("rows") or {}
    rev, tot = list(rows.get("revenue") or []), rows.get("total_income")
    now, ago = _at(tot, -1), _at(tot, -5)
    shown = next((i for i in range(-1, -len(rev) - 1, -1) if _at(rev, i) is not None), -1)      # the alert reads the last quarter that has a figure
    was = [t for t in {now, _at(tot, shown)} if t is not None and t != _at(rev, shown)]
    out: Dict[str, List[float]] = {"q_revenue": was, "rev_profit_gap": []}
    if len(ends) >= 5 and not months_apart(ends[-5], ends[-1], 12):      # the fifth column back was read as "a year earlier" although a quarter is missing
        g = gap_of(rows)
        if g:
            out["rev_profit_gap"].append(g["gap"])
    for places in ((-1,), (-5,), (-1, -5)):
        r = list(rev)
        if len(r) < 5 or any({-1: now, -5: ago}[p] is None for p in places):
            continue
        for p in places:
            r[p] = {-1: now, -5: ago}[p]
        g = gap_of({**rows, "revenue": r})
        if g:
            out["rev_profit_gap"].append(g["gap"])
    return out


def was_wrong(last: Any, value: Optional[float], wrong: Sequence[float]) -> bool:
    """Was the value kept from the last check one of those, and not today's?"""
    if last is None or not wrong:
        return False
    last = float(last)
    return (value is None or abs(last - value) > NEAR) and any(abs(last - w) <= NEAR for w in wrong)


def corrected(table: Optional[Dict[str, Any]], filing_notes: Any = None) -> bool:
    """Is the newest period of this table one that was out before the correction, with its own figure or the one it is compared with corrected?"""
    ends = [str(e or "")[:10] for e in (table or {}).get("periodEnds") or []]
    if not ends or not ends[-1] or ends[-1] > KNOWN_UNTIL:
        return False
    yearly = (table or {}).get("period") != "quarterly"
    at = [i for i in ((-1, -2) if yearly else (-1, -2, -5)) if len(ends) >= -i]
    marked = {str(e.get("periodEnd"))[:10] for e in unsold_of(table).values()}
    marked |= {str(n)[:10] for n in filing_notes or [] if FILING_NOTE in str(n)}
    if any(ends[i] in marked for i in at):
        return True
    rows = (table or {}).get("rows") or {}      # a year rebuilt from the second source's full statement: expenses without interest and depreciation
    return yearly and any(_at(rows.get("expenses"), i) is not None and all(_at(rows.get(k), i) is None for k in ("finance_costs", "depreciation", "operating_profit"))
                          for i in at)


FILING_SQL = ("SELECT DISTINCT ON (symbol) symbol, (body::jsonb #> '{dataQuality,filingQuarters,changed}')::text AS notes FROM snapshots "
              "WHERE symbol = ANY($1::text[]) AND section = 'summary' ORDER BY symbol, (statement = 'consolidated') DESC")


async def filing_notes(conn: Any, symbols: Sequence[str]) -> Dict[str, List[str]]:
    """{symbol: the quarters its last build took from the filings}, for the companies a built-in alert is about to name."""
    import json
    if not symbols:
        return {}
    return {r["symbol"]: json.loads(r["notes"] or "[]") or [] for r in await conn.fetch(FILING_SQL, sorted(set(symbols)))}
