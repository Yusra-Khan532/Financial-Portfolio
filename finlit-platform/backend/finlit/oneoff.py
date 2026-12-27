"""One-off items inside a company's P/E and ROCE (coordinator, 27 Dec 2026; found by ANSWER-FORMAT on Vodafone Idea).

A P/E or ROCE is worked out from a profit that may hold exceptional items: Vodafone Idea's P/E of 3.2 and ROCE of 38% rest on a one-off gain of
Rs 57,491 Cr in the Jan-Mar 2026 quarter; without it the company made a loss. The figure is never changed or hidden: this module only says, for
each of the two, whether one-off items are inside it, so the page (and FinLit AI) can add one line beside it.

    one_off(pl, pl_q, bs, latest, market_cap) -> {"pe": entry or None, "roce": entry or None}
    entry = {"kind": "gain" | "charge", "level": "some" | "most", "basis": B, "exceptionalCr": X, "period": "...", "pbtWithoutCr": Y}
          B, the profit or capital that gives the figure shown: P/E "reported" or "continuing" (without profit from discontinued operations,
          as the page puts it when that is material); ROCE "assets_less_current_liabilities" or "equity_plus_borrowings". Profit before tax
          is the continuing operations' in the statements, so "without it" holds on either P/E basis.
          | {"kind": "gain" | "charge", "level": "unproven"}   one-off items at or over 15% on the figure's own period, but our inputs don't give
                                                               the figure shown: no amounts and no line; an answer never leads with it
          | {"level": "unknown"}                               the test can't be made (a missing exceptional row or quarter): no line; an
                                                               answer may use the figure but never says it is free of one-off items
    None has one meaning: checked, nothing at or over 15% (or no figure shown).
    one_off also gives "peLeftOut": {"kind": "profit" | "loss", "amountCr", "period"} where the P/E shown is on the continuing basis (profit
    from a business sold or closed left out of it, snapshot._adjust_for_discontinued), else None; its line is left_out_line().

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

from typing import Any, Dict, List, Optional, Tuple

from .normalize.common import parse_date

SOME = 0.15          # one-off items of at least 15% of the profit the figure uses: a line
MOST = 0.5           # ... at least half of it (or a loss without them): "mostly one-off items" in answers
REPRODUCE = 0.01     # the figure is ours only if our inputs give it within 1%
ROUNDING = 0.01      # ... or within the rounding step of the figure as shown (two decimals)
CRORE = 10_000_000   # rupees in a crore (the provider's raw rows are in rupees)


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


def _disc(pl_q: Optional[dict]) -> float:
    """The last four quarters' profit from discontinued operations (a blank quarter counts as none, as snapshot._adjust_for_discontinued does)."""
    return sum(x or 0 for x in _rows(pl_q, "discontinued_profit")[-4:])


def _pe_basis(pl_q: Optional[dict], pe: float, market_cap: Optional[float]) -> Optional[str]:
    """Which profit gives the P/E shown: "reported" (market value / the four quarters' net profit) or "continuing" (the same without profit
    from discontinued operations, as the page puts it when that profit is material), or None (another basis or date)."""
    np_ = _rows(pl_q, "net_profit")[-4:]
    if not market_cap or len(np_) < 4 or None in np_:
        return None
    d = _disc(pl_q)
    for name, profit in (("reported", sum(np_)), ("continuing", sum(np_) - d)):
        if (name == "reported" or d) and profit > 0 and _close(market_cap / profit, pe):
            return name
    return None


def left_out(pl_q: Optional[dict], pe: Optional[float], market_cap: Optional[float]) -> Optional[Dict[str, Any]]:
    """Profit (or a loss) from a business sold or closed that the P/E shown leaves out, or None: given only where the figure is on the
    continuing basis (the page's own rule, snapshot._adjust_for_discontinued), so the line never says "left out" of a figure that holds it.
    {"kind": "profit" | "loss", "amountCr", "period"}. Pure."""
    if pe is None or pe <= 0 or _pe_basis(pl_q, pe, market_cap) != "continuing":
        return None
    d = _disc(pl_q)
    periods = list((pl_q or {}).get("periods") or [])[-4:]
    return {"kind": "profit" if d > 0 else "loss", "amountCr": round(abs(d), 2),
            "period": f"the four quarters to {periods[-1]}" if periods else "the last four quarters"}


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
    basis = _pe_basis(pl_q, pe, market_cap)
    if not basis:
        return {"kind": found[0], "level": "unproven"}
    return {"kind": found[0], "level": found[1], "basis": basis, "exceptionalCr": round(abs(e), 2), "period": f"the four quarters to {periods[-1]}" if periods else "the last four quarters",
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
        caps.append(("assets_less_current_liabilities", assets[-1] - cl[-1]))   # FinLit's own (snapshot._fill_profitability)
    if eq and eq[-1] is not None:
        caps.append(("equity_plus_borrowings", eq[-1] + ((debt[-1] if debt else None) or 0.0)))   # the glossary's worked example
    found = _kind(exc[-1], ebit)
    if not found:
        return None
    basis = next((name for name, c in caps if c > 0 and _close(ebit / c * 100, roce)), None)
    if not basis:
        return {"kind": found[0], "level": "unproven"}    # the provider's own ROCE (another basis or period): no amounts
    return {"kind": found[0], "level": found[1], "basis": basis, "exceptionalCr": round(abs(exc[-1]), 2), "period": periods[-1], "pbtWithoutCr": round(pbt[-1] - exc[-1], 2)}


def _num(v: Any) -> Optional[float]:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _raw_checked(table: Optional[dict], raw_rows: Optional[list], n: int) -> Tuple[Optional[dict], bool]:
    """(the table to test, unknown): the table's exceptional items read against the provider's raw rows for the last n periods.

    - The normaliser drops a row that is entirely zero or empty, so a missing row is either "reported as nil" or "not reported". It is nil
      only where each of the last n raw periods carries exceptionalItemsBeforeTax as 0 and exceptionalItems as 0 or not at all; then the
      table gets a row of zeros. Otherwise the row stays missing (the test reads "unknown").
    - Banks' exceptional items come under another field, exceptionalItems, which the statements don't read (task #941; Kotak FY25's gain of
      Rs 3,803.40 Cr is missing from our table). Where it is a non-zero number that the table's row doesn't hold for that period, the test
      can't be made: unknown, never "checked, nothing".
    Without raw rows the table is tested as it is. Pure."""
    if not table or not raw_rows:
        return table, False
    keyed = {}
    for r in raw_rows:
        end = parse_date(r.get("period_end")) if isinstance(r, dict) else None
        if end:
            keyed[end] = r
    last = [keyed[k] for k in sorted(keyed)][-n:]
    rows = table.get("rows") or {}
    held_row = rows.get("exceptional_items")
    held = {}
    if held_row:
        for end, v in zip(table.get("periodEnds") or [], held_row):
            if parse_date(end):
                held[parse_date(end)] = v
    for r in last:
        ex = _num(r.get("exceptionalItems"))
        if ex:
            mine, theirs = held.get(parse_date(r.get("period_end"))), ex / CRORE
            if mine is None or abs(mine - theirs) > max(ROUNDING, REPRODUCE * abs(theirs)):
                return table, True
    if held_row or len(last) < n:
        return table, False
    if all(_num(r.get("exceptionalItemsBeforeTax")) == 0 and ("exceptionalItems" not in r or _num(r.get("exceptionalItems")) == 0) for r in last):
        return {**table, "rows": {**rows, "exceptional_items": [0.0] * len(table.get("periods") or [])}}, False
    return table, False


def roce_ttm_entry(pl_q: Optional[dict], bs: Optional[dict], roce: Optional[float], newer_capital: Optional[float] = None) -> Optional[Dict[str, Any]]:
    """The one-off items inside FinLit's own ROCE (snapshot.finlit_roce, 27 Dec 2026): the last four quarters' exceptional items against their
    profit before tax + finance costs, the capital at the newest balance sheet. Same levels as roce_entry. Pure."""
    if roce is None:
        return None
    exc, pbt, fc = _rows(pl_q, "exceptional_items")[-4:], _rows(pl_q, "profit_before_tax")[-4:], _rows(pl_q, "finance_costs")[-4:]
    if len(exc) < 4 or len(pbt) < 4 or None in exc + pbt:
        return {"level": "unknown"}
    ebit, e = sum(pbt) + sum(x or 0 for x in fc), sum(exc)
    assets, cl = _rows(bs, "total_assets"), _rows(bs, "current_liabilities")
    found = _kind(e, ebit)
    if not found:
        return None
    caps = [c for c in (newer_capital, (assets[-1] - cl[-1]) if assets and cl and assets[-1] is not None and cl[-1] is not None else None) if c]
    if not any(c > 0 and _close(ebit / c * 100, roce) for c in caps):
        return {"kind": found[0], "level": "unproven"}
    periods = list((pl_q or {}).get("periods") or [])[-4:]
    return {"kind": found[0], "level": found[1], "basis": "four_quarters_over_latest_capital", "exceptionalCr": round(abs(e), 2),
            "period": f"the four quarters to {periods[-1]}" if periods else "the last four quarters", "pbtWithoutCr": round(sum(pbt) - e, 2)}


def one_off(pl: Optional[dict], pl_q: Optional[dict], bs: Optional[dict], latest: Dict[str, Any], market_cap: Optional[float],
            pl_rows: Optional[list] = None, pl_q_rows: Optional[list] = None, newer_capital: Optional[float] = None) -> Dict[str, Any]:
    """{"pe": entry or None, "roce": entry or None} for the ratios shown in `latest` (the page's ratio entries); pl_rows and pl_q_rows are
    the provider's raw rows, read only to tell exceptional items reported as nil from items not reported. Pure."""
    out = {}
    served = (latest or {}).get("roce")   # FinLit's own ROCE (rule C: four quarters over the newest capital) is checked on its quarters; the
    ttm_roce = isinstance(served, dict) and served.get("rule") == "finlit" and served.get("period") == "TTM"   # provider's on the year, as before
    for key, table, raw, n in (("pe", pl_q, pl_q_rows, 4), ("roce", pl_q if ttm_roce else pl, pl_q_rows if ttm_roce else pl_rows, 4 if ttm_roce else 1)):
        table, unknown = _raw_checked(table, raw, n)
        shown = _value(latest, key)
        if unknown and shown is not None and (key != "pe" or shown > 0):
            out[key] = {"level": "unknown"}
        elif key == "pe":
            out[key] = pe_entry(table, shown, market_cap)
        else:
            out[key] = roce_ttm_entry(table, bs, shown, newer_capital) if ttm_roce else roce_entry(table, bs, shown)
    out["peLeftOut"] = left_out(pl_q, _value(latest, "pe"), market_cap)
    return out


def _cr(v: float) -> str:
    if abs(v) < 1:                                         # under a crore, in lakh: Rs 0.09 crore is "₹9 lakh"
        lakh = f"{abs(v) * 100:.1f}".rstrip("0").rstrip(".")
        return "₹" + lakh + " lakh"
    s = f"{abs(v):,.0f}" if abs(v) >= 100 else f"{abs(v):,.2f}".rstrip("0").rstrip(".")
    whole, _, frac = s.partition(".")
    digits = whole.replace(",", "")
    if len(digits) > 3:                                    # Indian grouping: 1,23,456
        head, tail = digits[:-3], digits[-3:]
        head = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1])
        whole = f"{head},{tail}"
    return "₹" + whole + (f".{frac}" if frac else "") + " crore"


def crore_text(v: float) -> str:
    """An amount as the page's lines write it: "₹1,435 crore", "₹50.54 crore", "₹9 lakh" (no sign). Pure."""
    return _cr(v)


def line(entry: Optional[Dict[str, Any]]) -> Optional[str]:
    """The one line beside the ratio, the same neutral opening for every case (coordinator's wording). Pure."""
    if not entry or entry.get("level") not in ("some", "most"):
        return None                                        # nothing, "unproven" or "unknown": no line
    what = "a gain" if entry["kind"] == "gain" else "a charge"
    y = entry["pbtWithoutCr"]
    without = f"a loss of {_cr(y)}" if y < 0 else _cr(y)
    return (f"One-off items are inside this figure: {what} of {_cr(entry['exceptionalCr'])} in {entry['period']}. "
            f"Without it, profit before tax would have been {without}.")


def left_out_line(entry: Optional[Dict[str, Any]]) -> Optional[str]:
    """The line for profit from a business sold or closed that the P/E leaves out (coordinator's wording). Pure."""
    if not entry:
        return None
    what = "Profit" if entry["kind"] == "profit" else "A loss"
    return f"{what} from a business it has sold or closed ({_cr(entry['amountCr'])} in {entry['period']}) is left out of this figure."


def with_lines(one: Dict[str, Any]) -> Dict[str, Any]:
    """The entries with their page line added ("line"), for "some" and "most" only: the page shows the text as given, so the wording lives here
    once, for the page and for FinLit AI. Pure."""
    say = {"peLeftOut": left_out_line}
    return {k: ({**v, "line": say.get(k, line)(v)} if say.get(k, line)(v) else v) for k, v in (one or {}).items()}
