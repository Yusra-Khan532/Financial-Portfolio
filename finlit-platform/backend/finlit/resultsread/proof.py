"""Task #923 step 2: the proof. The reader's quarterly profit and loss against the figures FinLit stores (the FinEdge copy), line by line, each
difference with its cause where one is known (the same causes the platform's compare check names, compare_classify.REASONS).

A line is one figure of one company, one quarter, one measure of the site's own table (normalize/statements.PL_FIELDS): revenue, other income,
total income, expenses, operating profit, finance costs, depreciation, exceptional items, profit before tax, tax, net profit (the owners'
share) and EPS. The share count is not compared: FinLit's comes from the shareholding filing (compare_classify, "diluted_shares").

Within rounding: an amount within ₹0.01 crore or 0.05% of the stored figure, whichever is larger (a filing printed in crore with no
decimals, or in lakh, is rounded differently from the stored rupee figure); EPS within ₹0.01.

Which filing gives a quarter: the filing whose own quarter it is (its first column) first; else a later filing's comparative column, and then a
difference may be a restatement (the cause says so). Pure functions: rows in, lines out (tests/test_results_reader_923.py).
"""
from __future__ import annotations

from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..compare_classify import _usual_factors
from ..normalize import statements
from ..normalize.common import to_number

KEYS = ("revenue", "other_income", "total_income", "expenses", "operating_profit", "finance_costs", "depreciation", "exceptional_items",
        "profit_before_tax", "tax", "net_profit", "eps")
ABS_CR, REL = 0.0101, 0.0005
EPS_ABS = 0.0101


# the reader's own fields behind each line: a line the site's normalisation works out from others (revenue from total income, operating
# profit from four lines) is compared only when the reader kept the figures it comes from
SOURCE = {"revenue": ("revenueFromOperations",), "other_income": ("otherIncome",), "total_income": ("income",), "expenses": ("expenses",),
          "operating_profit": ("revenueFromOperations", "expenses", "financeCosts", "depreciationAndAmortisation"),
          "finance_costs": ("financeCosts",), "depreciation": ("depreciationAndAmortisation",), "exceptional_items": ("exceptionalItemsBeforeTax",),
          "profit_before_tax": ("profitBeforeTax",), "tax": ("taxExpense",), "eps": ("eps",)}


def same(key: str, ours: float, stored: float) -> bool:
    if key == "eps":
        return abs(ours - stored) <= EPS_ABS
    return abs(ours - stored) <= max(ABS_CR, REL * abs(stored))


def our_table(rows: Sequence[Dict[str, Any]]) -> Dict[str, Dict[str, Optional[float]]]:
    """The reader's FinEdge-shaped quarter rows through the site's own normalisation: {period end: {key: value in crore}}. Pure."""
    if not rows:
        return {}
    table = statements.profit_and_loss(list(rows), period="quarterly", limit=len(rows))
    ends = table.get("periodEnds") or []
    out: Dict[str, Dict[str, Optional[float]]] = {}
    for i, end in enumerate(ends):
        out[end] = {k: (table["rows"].get(k) or [None] * len(ends))[i] for k in KEYS}
    return out


def stored_table(section: Dict[str, Any]) -> Tuple[str, Dict[str, Dict[str, Optional[float]]], Dict[str, str]]:
    """(basis, {period end: {key: value}}, {period end: why blank}) of a stored financials section's quarterly table. Pure."""
    basis = ((section or {}).get("meta") or {}).get("statement") or "consolidated"
    pl = (((section or {}).get("quarterly") or {}).get("pl")) or {}
    ends = pl.get("periodEnds") or []
    rows = pl.get("rows") or {}
    out = {end: {k: (rows.get(k) or [None] * len(ends))[i] if i < len(rows.get(k) or []) else None for k in KEYS} for i, end in enumerate(ends)}
    blanked: Dict[str, str] = {}
    for b in pl.get("blanked") or []:
        if isinstance(b, dict) and b.get("periodEnd"):
            blanked[str(b["periodEnd"])] = str(b.get("reason") or "blank")
    return basis, out, blanked


def _cause(key: str, ours: Optional[float], stored: Optional[float], comparative: bool, row: Dict[str, Optional[float]],
           srow: Dict[str, Optional[float]]) -> str:
    if ours is None:
        return "not read: the reader kept no figure for this line (dropped or not printed)"
    if stored is None:
        return "not stored"
    if stored == 0 and ours != 0:
        return "zero_fill_figure: FinEdge shows 0; the filing prints a figure"
    if ours == 0 and stored != 0:
        return "zero_fill: the filing prints no figure; FinEdge has one"
    if key == "eps" and ours and stored:
        r = ours / stored
        for f in _usual_factors():
            if abs(r - f) <= 0.02 * f:
                return f"eps_adjusted: the stored EPS is the filing's adjusted for a later bonus or split (factor {f:g})"
    if comparative:
        return "restated: read from a later filing's comparative column, which may restate the quarter"
    if key == "expenses" and row.get("exceptional_items") and stored is not None and ours is not None \
            and abs((ours - stored) + (row.get("exceptional_items") or 0)) <= max(ABS_CR, REL * abs(stored)):
        return "basis: the stored expenses include the exceptional items"
    if key == "operating_profit":
        return "derived: operating profit is worked out from revenue, expenses, finance costs and depreciation (see those lines)"
    return "unexplained"


def compare(symbol: str, readings: Iterable[Dict[str, Any]], section: Dict[str, Any], quarters: int = 4) -> Dict[str, Any]:
    """Every line of the last `quarters` stored quarters of one company against the reader. `readings`: one per filing read, each
    {"link", "filed", "tables": pl.read(...)}. The stored basis (consolidated or standalone) is the one compared. Pure."""
    from . import pl as PL
    basis, stored, blanked = stored_table(section)
    own: Dict[str, Tuple[Dict[str, Any], str]] = {}        # period end -> (FinEdge-shaped row, link), from the filing whose quarter it is
    comp: Dict[str, Tuple[Dict[str, Any], str]] = {}       # ... or from a later filing's comparative column
    for rd in sorted(readings, key=lambda r: str(r.get("filed") or ""), reverse=True):
        for tab in rd.get("tables") or []:
            if tab.get("basis") != basis:
                continue
            for j, col in enumerate(tab.get("columns") or []):
                if col.get("kind") != "Q" or not col.get("row"):
                    continue
                row = dict(col["row"])
                row["period_end"] = int(col["periodEnd"].replace("-", ""))
                target = own if j == 0 else comp
                target.setdefault(col["periodEnd"], (row, rd.get("link") or ""))
    del PL
    ends = sorted(stored)[-quarters:]
    lines: List[Dict[str, Any]] = []
    for end in ends:
        src, comparative = (own.get(end), False) if end in own else (comp.get(end), True)
        ours = our_table([src[0]]).get(end, {}) if src else {}
        if src:
            ours = {k: (None if any(f not in src[0] for f in SOURCE.get(k, ())) else v) for k, v in ours.items()}
            if "profitOrLossAttributableToOwners" not in src[0] and "profitLossForPeriod" not in src[0]:
                ours["net_profit"] = None
        for key in KEYS:
            o, s = ours.get(key), stored[end].get(key)
            if s is None and o is None:
                continue
            if s is None:
                status, cause = "only_ours", (f"stored period blank: {blanked[end]}" if end in blanked else "not stored")
            elif o is None and src and abs(s) < 0.005:
                status, cause = "same", None      # a dash in the filing, 0 in the store: the normalisation drops an all-zero row from our table
            elif o is None:
                status, cause = "missing_ours", ("no filing of this quarter read" if not src else _cause(key, o, s, comparative, ours, stored[end]))
            elif same(key, o, s):
                status, cause = "same", None
            else:
                status, cause = "differs", _cause(key, o, s, comparative, ours, stored[end])
                issued = to_number(src[0].get("shares")) if src else None
                prof = to_number(src[0].get("profitOrLossAttributableToOwners") or src[0].get("profitLossForPeriod")) if src else None
                np_o, np_s = ours.get("net_profit"), stored[end].get("net_profit")
                same_profit = np_o is not None and np_s is not None and same("net_profit", np_o, np_s)
                if key == "eps" and issued and prof is not None and abs(prof / issued - s) <= 0.005 * abs(s) + 0.011:
                    cause = ("eps_issued_shares: the store's EPS is the profit over every issued share; the filing prints it over the weighted "
                             "shares, net of treasury shares")
                elif key == "eps" and same_profit and o and s and 0.85 <= s / o < 1.0:
                    cause = ("eps_more_shares: the same profit, divided by more shares in the store (issued shares with the treasury shares an "
                             "employee trust holds); the filing's EPS is over the weighted shares net of them")
            lines.append({"symbol": symbol, "periodEnd": end, "key": key, "ours": o, "stored": s, "status": status, "cause": cause,
                          "comparative": comparative, "link": src[1] if src else None})
    counted = [ln for ln in lines if ln["status"] in ("same", "differs")]
    return {"symbol": symbol, "basis": basis, "quarters": ends, "lines": lines,
            "counts": {"compared": len(counted), "same": sum(ln["status"] == "same" for ln in counted),
                       "differs": sum(ln["status"] == "differs" for ln in counted),
                       "missing_ours": sum(ln["status"] == "missing_ours" for ln in lines),
                       "only_ours": sum(ln["status"] == "only_ours" for ln in lines)}}


def summary(results: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """The proof's totals: lines compared, the share within rounding, every difference grouped by cause. Pure."""
    res = list(results)
    compared = sum(r["counts"]["compared"] for r in res)
    same_n = sum(r["counts"]["same"] for r in res)
    causes: Dict[str, int] = {}
    for r in res:
        for ln in r["lines"]:
            if ln["status"] == "differs":
                c = (ln["cause"] or "").split(":")[0]
                causes[c] = causes.get(c, 0) + 1
    return {"companies": len(res), "compared": compared, "same": same_n, "sharePct": round(100.0 * same_n / compared, 2) if compared else None,
            "differsByCause": dict(sorted(causes.items(), key=lambda kv: -kv[1])),
            "missingOurs": sum(r["counts"]["missing_ours"] for r in res), "onlyOurs": sum(r["counts"]["only_ours"] for r in res)}
