"""One-off items inside a company's P/E and ROCE (coordinator, 27 Dec 2026; found by ANSWER-FORMAT on Vodafone Idea).

A P/E or ROCE is worked out from a profit that may hold exceptional items: Vodafone Idea's P/E of 3.2 and ROCE of 38% rest on a one-off gain of
Rs 57,491 Cr in the Jan-Mar 2026 quarter; without it the company made a loss. The figure is never changed or hidden: this module only says, for
each of the two, whether one-off items are inside it, so the page (and FinLit AI) can add one line beside it.

    one_off(pl, pl_q, bs, latest, market_cap) -> {"pe": entry or None, "roce": entry or None}
    entry = {"kind": "gain" | "charge", "level": "some" | "most", "exceptionalCr": X, "period": "...", "pbtWithoutCr": Y}
          | {"kind": "gain" | "charge", "level": "unproven"}   one-off items at or over 15% on the figure's own period, but our inputs don't give
                                                               the figure shown: no amounts and no line; an answer never leads with it
          | {"level": "unknown"}                               the test can't be made (a missing exceptional row or quarter): no line; an
                                                               answer may use the figure but never says it is free of one-off items
    None has one meaning: checked, nothing at or over 15% (or no figure shown).

The test, on the figure's own inputs (the stored statements, as the page's ratios are built from them):
  P/E  - the last four quarters: exceptional items E and profit before tax P, all four quarters present (a nil or missing exceptional row for
         any of them gives nothing, never "no one-off items");
  ROCE - the latest year: E and EBIT = profit before tax + finance costs.
  A gain: E > 0 and the profit is positive, and E is at least 15% of it, or the profit without E is not positive (a loss turned into a profit).
  A charge: E < 0, the profit without E is positive, and -E is at least 15% of the profit without E (it lowers ROCE and raises P/E).
  The level (coordinator, 27 Dec 2026), one rule for the page and for FinLit AI's answers:
    "some" - 15% up to 50%: the figure is shown with the line beside it, on the page and in answers;
    "most" - 50% or more, or a loss without them: the page still shows the figure with the line (never hidden), but an answer does not use it
             in its first line, a ranking or a comparison (the cell says "mostly one-off items" and the line gives the figure and the amounts).
  The line is given only where these inputs reproduce the figure shown within 1% (P/E: market value / the four quarters' net profit; ROCE:
  EBIT over total assets less current liabilities, FinLit's own basis, or over equity plus borrowings): where the figure rests on another
  basis (a provider's own, another period) the level is "unproven", with no amounts.
  Lenders show no ROCE, so they can have only the P/E line. Shares are pre-tax: the tax on exceptional items is not split in the statements.
Pure: tested (tests/test_oneoff.py).
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

SOME = 0.15          # one-off items of at least 15% of the profit the figure uses: a line
MOST = 0.5           # ... at least half of it (or a loss without them): "mostly one-off items" in answers
REPRODUCE = 0.01     # the figure is ours only if our inputs give it within 1%
ROUNDING = 0.01      # ... or within the rounding step of the figure as shown (two decimals)


def _rows(table: Optional[dict], key: str) -> List[Optional[float]]:
    return list(((table or {}).get("rows") or {}).get(key) or [])


def _kind(exceptional: float, profit: float) -> Optional[tuple]:
    """(kind, level) or None."""
    core = profit - exceptional
    if exceptional > 0 and profit > 0:
        if core <= 0 or exceptional >= MOST * profit:
            return "gain", "most"
        if exceptional >= SOME * profit:
            return "gain", "some"
    if exceptional < 0 and core > 0:
        if -exceptional >= MOST * core:
            return "charge", "most"
        if -exceptional >= SOME * core:
            return "charge", "some"
    return None


def _close(ours: float, shown: float) -> bool:
    """Within 1%, or within 0.01: the figure is shown to two decimals, so a P/E of 0.54 may be 0.535 (Kiri Industries)."""
    return shown != 0 and abs(ours - shown) <= max(REPRODUCE * abs(shown), ROUNDING)


def _value(latest: Dict[str, Any], key: str) -> Optional[float]:
    e = (latest or {}).get(key)
    v = e.get("value") if isinstance(e, dict) else e
    return float(v) if isinstance(v, (int, float)) else None


def pe_entry(pl_q: Optional[dict], pe: Optional[float], market_cap: Optional[float]) -> Optional[Dict[str, Any]]:
    """The P/E's one-off items over the last four quarters, or None. Pure."""
    exc, pbt, np_ = _rows(pl_q, "exceptional_items")[-4:], _rows(pl_q, "profit_before_tax")[-4:], _rows(pl_q, "net_profit")[-4:]
    periods = list((pl_q or {}).get("periods") or [])[-4:]
    if pe is None or pe <= 0:
        return None
    if len(exc) < 4 or len(pbt) < 4 or len(np_) < 4 or None in exc + pbt + np_:
        return {"level": "unknown"}
    e, p = sum(exc), sum(pbt)
    found = _kind(e, p)
    if not found:
        return None
    if not market_cap or sum(np_) <= 0 or not _close(market_cap / sum(np_), pe):
        return {"kind": found[0], "level": "unproven"}
    return {"kind": found[0], "level": found[1], "exceptionalCr": round(abs(e), 2), "period": f"the four quarters to {periods[-1]}" if periods else "the last four quarters",
            "pbtWithoutCr": round(p - e, 2)}


def roce_entry(pl: Optional[dict], bs: Optional[dict], roce: Optional[float]) -> Optional[Dict[str, Any]]:
    """The ROCE's one-off items in the latest year, or None. Pure."""
    periods = list((pl or {}).get("periods") or [])
    exc, pbt, fc = _rows(pl, "exceptional_items"), _rows(pl, "profit_before_tax"), _rows(pl, "finance_costs")
    eq, debt, assets, cl = _rows(bs, "total_equity"), _rows(bs, "borrowings"), _rows(bs, "total_assets"), _rows(bs, "current_liabilities")
    if roce is None:
        return None
    if not periods or not exc or not pbt or exc[-1] is None or pbt[-1] is None:
        return {"level": "unknown"}
    f = (fc[-1] if fc else None) or 0.0
    ebit = pbt[-1] + f
    caps = []                                              # the two capital bases a ROCE on the page is built on
    if assets and cl and assets[-1] is not None and cl[-1] is not None:
        caps.append(assets[-1] - cl[-1])                   # FinLit's own (snapshot._fill_profitability): total assets less current liabilities
    if eq and eq[-1] is not None:
        caps.append(eq[-1] + ((debt[-1] if debt else None) or 0.0))   # equity plus borrowings (the glossary's worked example)
    found = _kind(exc[-1], ebit)
    if not found:
        return None
    if not any(c > 0 and _close(ebit / c * 100, roce) for c in caps):
        return {"kind": found[0], "level": "unproven"}    # the provider's own ROCE (another basis or period): no amounts
    return {"kind": found[0], "level": found[1], "exceptionalCr": round(abs(exc[-1]), 2), "period": periods[-1], "pbtWithoutCr": round(pbt[-1] - exc[-1], 2)}


def _reported_nil(table: Optional[dict], raw_rows: Optional[list], n: int) -> Optional[dict]:
    """The table, with an exceptional-items row of zeros where the statements dropped it as all zero.

    The normaliser drops a row that is entirely zero or empty, so a missing row is either "reported as nil" or "not reported". Only the raw
    rows tell them apart: where each of the last n periods the provider sent carries exceptional items as a number, and that number is 0,
    the items were reported as nil and the test can be made; otherwise the row stays missing ("unknown"). Pure."""
    if not table or ((table.get("rows") or {}).get("exceptional_items")) or not raw_rows:
        return table
    keyed = {}
    for r in raw_rows:
        if isinstance(r, dict) and r.get("period_end"):
            keyed[str(r.get("period_end"))[:10]] = r
    last = [keyed[k] for k in sorted(keyed)][-n:]
    vals = [r.get("exceptionalItemsBeforeTax") for r in last]
    if len(last) < n or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and v == 0 for v in vals):
        return table
    periods = list(table.get("periods") or [])
    return {**table, "rows": {**(table.get("rows") or {}), "exceptional_items": [0.0] * len(periods)}}


def one_off(pl: Optional[dict], pl_q: Optional[dict], bs: Optional[dict], latest: Dict[str, Any], market_cap: Optional[float],
            pl_rows: Optional[list] = None, pl_q_rows: Optional[list] = None) -> Dict[str, Any]:
    """{"pe": entry or None, "roce": entry or None} for the ratios shown in `latest` (the page's ratio entries); pl_rows and pl_q_rows are
    the provider's raw rows, read only to tell exceptional items reported as nil from items not reported. Pure."""
    return {"pe": pe_entry(_reported_nil(pl_q, pl_q_rows, 4), _value(latest, "pe"), market_cap),
            "roce": roce_entry(_reported_nil(pl, pl_rows, 1), bs, _value(latest, "roce"))}


def _cr(v: float) -> str:
    s = f"{abs(v):,.0f}" if abs(v) >= 100 else f"{abs(v):,.2f}".rstrip("0").rstrip(".")
    whole, _, frac = s.partition(".")
    digits = whole.replace(",", "")
    if len(digits) > 3:                                    # Indian grouping: 1,23,456
        head, tail = digits[:-3], digits[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = f"{head},{tail}"
    return "₹" + whole + (f".{frac}" if frac else "") + " crore"


def line(entry: Optional[Dict[str, Any]]) -> Optional[str]:
    """The one line beside the ratio, the same neutral opening for every case (coordinator's wording). Pure."""
    if not entry or entry.get("level") not in ("some", "most"):
        return None                                        # nothing, "unproven" or "unknown": no line
    what = "a gain" if entry["kind"] == "gain" else "a charge"
    y = entry["pbtWithoutCr"]
    without = f"a loss of {_cr(y)}" if y < 0 else _cr(y)
    return (f"One-off items are inside this figure: {what} of {_cr(entry['exceptionalCr'])} in {entry['period']}. "
            f"Without it, profit before tax would have been {without}.")
