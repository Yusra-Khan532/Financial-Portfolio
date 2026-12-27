"""Task #887 (the coordinator, 24 Dec 2026: L1a, the Banks pattern for the other industries): KPIs worked out by FinLit from the lines of a
company's own results filing, as RESULTS-READER's reader keeps them (filing_statement_rows: Schedule III Division II, FinEdge's field names, in
rupees, every column tied to the filing's own totals before it is kept; docs/finlit-ai/RESULTS-READER.md).

Each KPI here is one formula over named lines of ONE filing's ONE column (a quarter):
- gross margin (FMCG; pharma, third batch): 100 x (revenue from operations - cost of materials consumed - purchases of stock-in-trade - changes in inventories)
  / revenue from operations;
- employee cost share (IT): 100 x employee benefits expense / revenue from operations;
- material cost share (Autos): 100 x (cost of materials consumed + purchases of stock-in-trade + changes in inventories) / revenue from
  operations;
- EBITDA margin (capital goods, construction, cement, steel, non-ferrous metals; pharma, power, telecom; 24 Dec 2026): 100 x (revenue from operations - total
  expenses + finance costs + depreciation and amortisation) / revenue from operations (other income and exceptional items left out).
Rules (each tested, tests/test_kpi_registry_887_results_derived.py):
- every line the formula uses must be in the filing's column: a line printed as zero counts as zero (the basis names it); a line not in the
  column gives a gap with its reason, never a nil (the coordinator, 24 Dec 2026: a guess would understate EBITDA for capital-heavy
  companies). RESULTS-READER keeps a line printed "-" or "NIL" out of the row, so that is a gap too;
- the column is the consolidated one when the filing prints it, else the standalone; the filing's own quarter (role current) before the same
  quarter printed as a comparative in a later filing; a restated column is never used;
- the figure is worked out from the lines as quoted (in Rs crore, to two decimals), so it recomputes from its own quote; a value outside the
  KPI's plausible range is dropped and counted;
- each value keeps the filing's link, page and date, and says it was worked out by FinLit, with the formula; a figure the company prints itself
  for the same quarter always wins (service.pick).
Pure functions: no database, no network.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .bank_results import _label_of

CRORE = 10_000_000
RESULTS = "Results filing"
REVENUE = ("revenueFromOperations", "revenue from operations")
MATERIALS = ("costOfMaterialsConsumed", "cost of materials consumed")
PURCHASES = ("purchasesOfStockInTrade", "purchases of stock-in-trade")
INVENTORIES = ("changesInInventories", "changes in inventories")
EMPLOYEES = ("employeeBenefitExpense", "employee benefits expense")
EXPENSES = ("expenses", "total expenses")
FINANCE = ("financeCosts", "finance costs")
DEPRECIATION = ("depreciationAndAmortisation", "depreciation and amortisation")


@dataclass(frozen=True)
class Formula:
    """A KPI worked out from one column: `share` = 100 x sum(lines) / revenue; `margin` = 100 x (revenue - sum(lines)) / revenue. `needed`
    lines must be printed; `nil_ok` lines count as nil when not printed (Schedule III leaves them out when nil)."""
    industry: str
    kpi: str
    kind: str
    needed: Tuple[Tuple[str, str], ...]
    nil_ok: Tuple[Tuple[str, str], ...]
    lo: float
    hi: float
    text: str
    plus: Tuple[Tuple[str, str], ...] = ()     # lines added back to a margin (finance costs, depreciation); nil when not printed

    def compute(self, parts: Dict[str, float]) -> float:
        """The KPI from the lines in Rs crore, by label. Pure."""
        rev = parts[REVENUE[1]]
        total = sum(parts.get(label, 0.0) for _, label in self.needed + self.nil_ok)
        back = sum(parts.get(label, 0.0) for _, label in self.plus)
        return 100.0 * (rev - total + back) / rev if self.kind == "margin" else 100.0 * total / rev


_MAT_TEXT = "cost of materials consumed + purchases of stock-in-trade + changes in inventories"
_EBITDA_TEXT = "100 x (revenue from operations - total expenses + finance costs + depreciation and amortisation) / revenue from operations"


def _ebitda(industry: str) -> "Formula":
    # A13 (24 Dec 2026, the second batch): the operating margin before interest, depreciation and other income, the same for every company
    return Formula(industry, "ebitda_margin", "margin", (EXPENSES,), (), -60.0, 80.0, _EBITDA_TEXT, plus=(FINANCE, DEPRECIATION))
FORMULAS: Dict[Tuple[str, str], Formula] = {(f.industry, f.kpi): f for f in (
    Formula("fmcg", "gross_margin", "margin", (MATERIALS,), (PURCHASES, INVENTORIES), 0.0, 95.0,
            f"100 x (revenue from operations - ({_MAT_TEXT})) / revenue from operations"),
    Formula("it", "employee_cost_pct", "share", (EMPLOYEES,), (), 5.0, 90.0,
            "100 x employee benefits expense / revenue from operations"),
    Formula("autos", "material_cost_pct", "share", (MATERIALS,), (PURCHASES, INVENTORIES), 5.0, 95.0,
            f"100 x ({_MAT_TEXT}) / revenue from operations"),
    *(_ebitda(k) for k in ("capgoods", "construction", "cement", "steel", "nonferrous")),
    # the third batch (24 Dec 2026): pharma's gross margin, and the EBITDA margin for pharma, power and telecom
    Formula("pharma", "gross_margin", "margin", (MATERIALS, PURCHASES, INVENTORIES), (), 0.0, 95.0,
            f"100 x (revenue from operations - ({_MAT_TEXT})) / revenue from operations"),
    *(_ebitda(k) for k in ("pharma", "power", "telecom")),
)}
KEYS = {k for k, _ in FORMULAS}
_ROLE = {"current": 0, "comparative": 1}


def _cr(v: float) -> float:
    return round(float(v) / CRORE, 2)


def _fmt(v: float) -> str:
    return f"({abs(v):,.2f})" if v < 0 else f"{v:,.2f}"


def parts_of(quote: str) -> Dict[str, float]:
    """The lines of a derived value's quote, label -> Rs crore ("revenue from operations Rs 4,000.00 cr; ..."). Pure: tested."""
    out: Dict[str, float] = {}
    for label, num in re.findall(r"([a-z][a-z \-]+?) Rs (\(?[\d,]+\.\d+\)?) cr", quote or "", re.I):
        neg = num.startswith("(")
        out[label.strip().lower()] = (-1 if neg else 1) * float(num.strip("()").replace(",", ""))
    return out


def _choose(rows: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """One column a company and quarter: consolidated before standalone, the filing's own quarter before a comparative, then the newest filing;
    restated columns and other statements are never used. Pure."""
    best: Dict[Tuple[str, date], Dict[str, Any]] = {}

    def rank(r: Dict[str, Any]) -> Tuple[int, int, int]:
        return (0 if r["basis"] == "consolidated" else 1, _ROLE[r["role"]], -((r.get("filed") or date.min).toordinal()))

    for r in rows:
        if (r.get("statement") or "pl_quarterly") != "pl_quarterly" or r.get("role") not in _ROLE:
            continue
        k = (r["symbol"], r["period_end"])
        if k not in best or rank(r) < rank(best[k]):
            best[k] = r
    return list(best.values())


def derive(industry: str, rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
    """The industry's derived KPIs from filing_statement_rows: (values in kpi_rule_values' shape with source "derived", gaps counted by reason).
    Pure: tested."""
    formulas = [f for (ind, _), f in FORMULAS.items() if ind == industry]
    if not formulas:
        return [], {}
    vals: List[Dict[str, Any]] = []
    gaps: Dict[str, int] = {}

    def gap(why: str) -> None:
        gaps[why] = gaps.get(why, 0) + 1

    for r in _choose(rows):
        row = r.get("row") or {}
        if isinstance(row, str):                          # jsonb as text, as asyncpg gives it without a codec
            row = json.loads(row)
        for f in formulas:
            # every line the formula uses must be in the column: a line printed as zero is there (0); a line not there gives a gap, never a
            # nil (the coordinator, 24 Dec 2026). The row holds only what the reader kept: a line it left out (not printed, printed "-" or
            # "NIL" outside the lines kept as nil, or not borne out by a tie) is absent alike, so the gap says only that it is not in the
            # row read, never that the filing did not print it (the coordinator, 27 Dec 2026).
            missing = [label for field, label in (REVENUE,) + f.needed + f.nil_ok + f.plus if row.get(field) is None]
            if missing:
                gap(f"{f.kpi}: {missing[0]} not in the row read")
                continue
            parts = {label: _cr(row[field]) for field, label in (REVENUE,) + f.needed + f.nil_ok + f.plus}
            nil = [label for field, label in f.nil_ok + f.plus if float(row[field]) == 0.0]
            if parts[REVENUE[1]] <= 0:
                gap(f"{f.kpi}: revenue from operations not above zero")
                continue
            value = round(f.compute(parts), 2)
            if not f.lo <= value <= f.hi:
                gap(f"{f.kpi}: outside the plausible range")
                continue
            quote = "; ".join(f"{label} Rs {_fmt(v)} cr" for label, v in parts.items())
            basis = (f"worked out by FinLit from the results filing's {r['basis']} column: {f.text}"
                     + (f"; {', '.join(nil)}: printed as zero" if nil else ""))
            vals.append({"id": None, "symbol": r["symbol"], "kpi": f.kpi, "period": _label_of(r["period_end"]), "period_end": r["period_end"],
                         "value": value, "unit": "%", "basis": basis, "link": r["source_link"], "kind": RESULTS, "filed": r.get("filed"),
                         "page": r.get("page"), "quote": quote, "made_at": r.get("read_at"), "source": "derived"})
    return vals, gaps


def formula_text(industry: str, kpi: str) -> Optional[str]:
    f = FORMULAS.get((industry, kpi))
    return f.text if f else None
