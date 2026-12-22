"""Every listed data fault of one stored report, in one place (22 Dec 2026, for #899; the coordinator: A3-odd-2's audit fails any deep report that
quotes a listed fault without its handling, and reads the faults from this code, not from a copy of the lists).

faults_of(financials, ratios=None) runs the SAME functions that serve each fault blank or noted, and lists what they found:

    copy               a period with every line equal to an earlier one's (normalize/duplicates.py, task #907)
    near_copy          an earlier period with one line patched (duplicates.near_copies)
    unit_slip          a profit-and-loss period about 100 times, or one hundredth of, its neighbours (normalize/sanity.py rule 1)
    negative_revenue   a revenue below zero, shown as reported, its ratios not meaningful (sanity rule 2)
    stale_quarters     a newest stored quarter three or more quarters behind the results due (sanity rule 3)
    unit_slip_bs       a balance-sheet year in the wrong unit (sanity rule 4)
    missing_year       one year the provider does not hold, kept blank in its place (statements.with_missing_years, when present)
    days_over_bound    receivable or inventory days over snapshot.DAYS_MAX worked out from the statements, or a provider days figure
                       taken out for it (snapshot._days_bound)
    de_not_shown       debt / equity not shown, with its reason (snapshot._de_checks: insurers, negative equity)
    de_two_periods     debt / equity kept with a note naming the provider's later balance sheet and the year's own figure

Each entry: {"fault", "table", "period", "periodEnd", "reason"} (table: "yearly pl", "quarterly pl", "yearly bs", "yearly cf", "ratios").
Pure: reads the sections it is given (stored or served bytes, already guarded or not), changes nothing.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from . import duplicates, sanity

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
    if isinstance(ratios, dict):
        out.extend(_ratio_faults(ratios))
    return out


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
