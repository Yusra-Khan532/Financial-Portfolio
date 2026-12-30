"""Every listed data fault of one stored report, in one place (22 Dec 2026, for #899; the coordinator: A3-odd-2's audit fails any deep report that
quotes a listed fault without its handling, and reads the faults from this code, not from a copy of the lists).

faults_of(financials, ratios=None) runs the SAME functions that serve each fault blank or noted, and lists what they found:

    copy               a period with every line equal to an earlier one's (normalize/duplicates.py, task #907)
    near_copy          an earlier period with one line patched (duplicates.near_copies)
    unit_slip          a profit-and-loss period about 100 times, or one hundredth of, its neighbours (normalize/sanity.py rule 1)
    negative_revenue   a revenue below zero, shown as reported, its ratios not meaningful (sanity rule 2)
    no_sales           a period without revenue from operations: 0 or blank, never the other income; its ratios not meaningful (sanity rule 2b)
    total_only         a period of the second source: its total income is known, its revenue from operations is not (sanity rule 2c)
    stale_quarters     a newest stored quarter three or more quarters behind the results due (sanity rule 3)
    unit_slip_bs       a balance-sheet year in the wrong unit (sanity rule 4)
    missing_year       one year the provider does not hold, kept blank in its place (statements.with_missing_years, when present)
    days_over_bound    receivable or inventory days over snapshot.DAYS_MAX worked out from the statements, or a provider days figure
                       taken out for it (snapshot._days_bound)
    de_not_shown       debt / equity not shown, with its reason (snapshot._de_checks: insurers, negative equity)
    de_two_periods     debt / equity kept with a note naming the provider's later balance sheet and the year's own figure
    de_vs_statements   the provider's debt / equity (0.00 counted) against the latest year's own (borrowings over equity), 0.05 or more apart
                       and more than twice the other or one of them 0 (23 Dec 2026, for A3-odd-2's stored_faults check "own_de")
    borrowings_negative  a balance-sheet year whose borrowings are below zero as the provider sends them (snapshot._de_checks: not shown)

Each entry: {"fault", "table", "period", "periodEnd", "reason"} (table: "yearly pl", "quarterly pl", "yearly bs", "yearly cf", "ratios").
Pure: reads the sections it is given (stored or served bytes, already guarded or not), changes nothing.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from . import duplicates, sanity
from .ratios import RULE_PROVIDER

TABLES = (("yearly", "pl"), ("quarterly", "pl"), ("yearly", "bs"), ("yearly", "cf"))


def _entry(fault: str, table: str, period: Any, end: Any, reason: Any) -> Dict[str, Any]:
    return {"fault": fault, "table": table, "period": period, "periodEnd": end, "reason": reason}


def faults_of(financials: Any, ratios: Any = None, today: Optional[date] = None) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    if isinstance(financials, dict):
        f = duplicates.guard_financials(financials)[0]
        f = sanity.guard_financials(f, today or sanity.today_ist())[0]
        for part, name in TABLES:
            t = (f.get(part) or {}).get(name) if isinstance(f.get(part), dict) else None
            if not isinstance(t, dict):
                continue
            label = f"{part} {name}"
            for b in t.get("blanked") or []:
                kind = "near_copy" if str(b.get("reason") or "").startswith("Nearly") else "copy"
                out.append(_entry(kind, label, b.get("period"), b.get("periodEnd"), b.get("reason")))
            for w in t.get("withheld") or []:
                out.append(_entry(w.get("rule") or "withheld", label, w.get("period"), w.get("periodEnd"), w.get("reason")))
            for g in t.get("flagged") or []:
                out.append(_entry(g.get("rule") or "flagged", label, g.get("period"), g.get("periodEnd"), g.get("note")))
            for m in t.get("missing") or []:
                out.append(_entry("missing_year", label, m.get("period"), m.get("periodEnd"), m.get("reason")))
            if t.get("stale"):
                s = t["stale"]
                out.append(_entry("stale_quarters", label, s.get("newestQuarter"), s.get("newestQuarterEnd"), s.get("reason")))
        out.extend(_statement_days(f))
        out.extend(_negative_borrowings(f))
    if isinstance(ratios, dict):
        out.extend(_ratio_faults(ratios))
        if isinstance(financials, dict):
            out.extend(_de_vs_statements(f, ratios))
    return out


DE_APART = 0.05    # 23 Dec 2026: the least gap listed (MPS 0.00 against 0.07); DE_TIMES (snapshot) is the factor
DE_VS_REASON = "Debt / equity {v} (the data provider's latest) against {own} from the {year} balance sheet (borrowings {b} against equity {e})"
BORROWINGS_REASON = "Borrowings below zero ({b}) as the data provider sends them; debt / equity is not shown"


def _yearly_bs(f: Dict[str, Any]) -> Dict[str, Any]:
    y = f.get("yearly") if isinstance(f.get("yearly"), dict) else {}
    return (y or {}).get("bs") if isinstance((y or {}).get("bs"), dict) else {}


def _negative_borrowings(f: Dict[str, Any]) -> List[Dict[str, Any]]:
    from ..snapshot import _cr
    bs = _yearly_bs(f)
    br = (bs.get("rows") or {}).get("borrowings") or []
    return [_entry("borrowings_negative", "yearly bs", p, end, BORROWINGS_REASON.format(b=_cr(b)))
            for p, end, b in zip(bs.get("periods") or [], bs.get("periodEnds") or [None] * len(br), br) if b is not None and b < 0]


def _de_vs_statements(f: Dict[str, Any], r: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The provider's latest debt / equity (shown or not yet blanked; 0.00 counts) against the latest year's own figure from the (guarded) tables.
    Nothing when either is unknown (no borrowings line, equity not above zero) or borrowings are below zero (listed on their own)."""
    from ..snapshot import DE_TIMES, _cr, _own_de
    e = (r.get("latest") or {}).get("debt_to_equity") or {}
    if e.get("value") is None or e.get("rule") != RULE_PROVIDER:
        return []
    own = _own_de(_yearly_bs(f))
    if own is None or own[3] < 0:
        return []
    v = float(e["value"])
    lo, hi = min(v, own[2]), max(v, own[2])
    if abs(v - own[2]) < DE_APART or not (lo <= 0 or hi > DE_TIMES * lo):
        return []
    return [_entry("de_vs_statements", "ratios", "debt_to_equity", own[1],
                   DE_VS_REASON.format(v=f"{v:,.2f}", own=f"{own[2]:,.2f}", year=own[0], b=_cr(own[3]), e=_cr(own[4])))]


def _statement_days(f: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Receivable and inventory days worked out from the (guarded) statements, over snapshot.DAYS_MAX: what a reader working them out itself
    (the deep-report fact files) must not show."""
    from ..snapshot import DAYS_MAX
    y = f.get("yearly") if isinstance(f.get("yearly"), dict) else {}
    pl, bs = (y or {}).get("pl") or {}, (y or {}).get("bs") or {}
    revenue = dict(zip(pl.get("periods") or [], (pl.get("rows") or {}).get("revenue") or []))
    out = []
    for key, what in (("receivables", "Receivable days"), ("inventories", "Inventory days")):
        for p, end, x in zip(bs.get("periods") or [], bs.get("periodEnds") or [], (bs.get("rows") or {}).get(key) or []):
            r = revenue.get(p)
            if x and r and r > 0 and 365 * x / r > DAYS_MAX:
                out.append(_entry("days_over_bound", "yearly bs", p, end,
                                  f"{what} {365 * x / r:,.0f}: over ten years of revenue (revenue {r:,.2f} Cr), not meaningful"))
    return out


def _ratio_faults(r: Dict[str, Any]) -> List[Dict[str, Any]]:
    from ..snapshot import DAYS_KEYS
    out = []
    blanks = r.get("blanks") or {}
    for k in DAYS_KEYS:
        if k in blanks:
            out.append(_entry("days_over_bound", "ratios", k, None, blanks[k]))
    for k, nm in (r.get("notMeaningful") or {}).items():
        if k in DAYS_KEYS:
            for p in nm.get("periods") or []:
                out.append(_entry("days_over_bound", "ratios", f"{k} {p}", None, nm.get("reason")))
    if "debt_to_equity" in blanks:
        out.append(_entry("de_not_shown", "ratios", "debt_to_equity", None, blanks["debt_to_equity"]))
    note = ((r.get("latest") or {}).get("debt_to_equity") or {}).get("note")
    if note and str(note).startswith("Debt / equity") and "latest balance sheet the data provider holds" in str(note):
        out.append(_entry("de_two_periods", "ratios", "debt_to_equity", None, note))
    return out


async def faults_for(store: Any, symbol: str, statement: str = "consolidated", today: Optional[date] = None) -> Dict[str, Any]:
    """faults_of for one company as FinLit stores it now: {"symbol", "statement", "faults": [...], "classes": {fault: [period, ...]}}. Reads the
    stored financials and ratios sections (Store.get_section; the financials as served), changes nothing. No stored report: faults [] and
    "stored": False."""
    from .. import jsonx
    fin = await store.get_section(symbol.upper(), statement, "financials")
    rat = await store.get_section(symbol.upper(), statement, "ratios")
    got = faults_of(jsonx.loads(fin[0]) if fin else None, jsonx.loads(rat[0]) if rat else None, today)
    classes: Dict[str, List[Any]] = {}
    for g in got:
        classes.setdefault(g["fault"], []).append(g["period"])
    return {"symbol": symbol.upper(), "statement": statement, "stored": fin is not None, "faults": got, "classes": classes}
