"""Task #896: the reported EPS made comparable across years, and the provider's EPS basis said only where FinLit can show it. Pure functions.

Adjustment for later bonuses and splits (for growth comparisons): a reported EPS already reflects every bonus and split made before its filing was
approved (Ind AS 33 restates the periods shown), so only the bonuses and splits FinLit's corporate actions date AFTER the filing are applied, each
named ("÷2 for the 1:1 bonus, ex-date 28 Oct 2024"). The factor comes from the stored ratio only (normalize/events._ratio_factor: a split's larger
side over its smaller; a bonus a:b makes b shares a+b, and a ratio that reads two ways, 1:2 as 1.5 or 3, is not used). When a ratio is not stored
or reads two ways, when the filing's date is not known, or when the corporate actions were not loaded with the report, the adjusted figure is
left blank with the reason: never guessed. A later rights issue is named and not applied (its adjustment depends on the issue price).

The provider's basis: profit / EPS gives the share count the provider's EPS is struck on. When it is the same (within 1%) in three or more years
running to the latest, and FinLit's corporate actions include a bonus, split, rights issue or buyback dated inside those years, the
provider's figures are on a later share count, not each year's weighted average (Reliance: about 1,352 crore shares in every year from FY20). When the count differs year to year
(HDFC Bank, Infosys, ITC), that is said instead. Never a blanket label.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, Iterable, Optional, Sequence

from ..normalize.common import parse_date
from ..normalize.events import _ratio_factor

CHANGES = ("bonus", "split")
SHARE_EVENTS = ("bonus", "split", "rights", "buyback")
FLAT = 0.01


def _day(d: date) -> str:
    return f"{d.day} {d:%b %Y}"


def _fmt_factor(f: float) -> str:
    return f"{f:g}" if abs(f - round(f)) < 1e-9 else f"{f:.4g}"


def _name(a: Dict[str, Any]) -> str:
    kind, ratio = a.get("type"), a.get("ratio")
    word = {"bonus": "bonus", "split": "split", "rights": "rights issue", "buyback": "buyback"}.get(str(kind), str(kind))
    return f"the {ratio} {word}" if ratio else f"the {word}"


def adjust(eps: Optional[float], filed: Optional[date], actions: Optional[Sequence[Dict[str, Any]]]) -> Dict[str, Any]:
    """The EPS adjusted for the bonuses and splits dated after the filing: {"eps", "factor", "actions": [step text], "status", "note"}. status:
    none_needed | adjusted | not_possible | not_checked. Pure: tested."""
    if eps is None:
        return {"eps": None, "factor": None, "actions": [], "status": "not_possible", "note": "no EPS to adjust"}
    if actions is None:
        return {"eps": None, "factor": None, "actions": [], "status": "not_checked",
                "note": "FinLit's corporate actions for this company were not loaded with this report, so the adjustment is not shown yet"}
    if filed is None:
        return {"eps": None, "factor": None, "actions": [], "status": "not_possible",
                "note": "the filing's date is not known, so FinLit cannot tell which bonuses and splits it already reflects"}
    later = []
    for a in actions or []:
        d = parse_date(a.get("date")) if isinstance(a, dict) else None
        if d and d > filed and a.get("type") in SHARE_EVENTS:
            later.append((d, a))
    later.sort(key=lambda x: x[0])
    factor, steps, notes = 1.0, [], []
    for d, a in later:
        if a["type"] not in CHANGES:
            if a["type"] == "rights":
                notes.append(f"not adjusted for {_name(a)}, ex-date {_day(d)}: its adjustment depends on the issue price, which FinLit does not store")
            continue
        f = _ratio_factor(a.get("ratio"), a["type"])
        if not f or f <= 0:
            why = "is not stored" if not a.get("ratio") else "can be read two ways"
            return {"eps": None, "factor": None, "actions": steps, "status": "not_possible",
                    "note": f"the ratio of the {a['type']} of {_day(d)} {why}, so the adjustment can't be made"}
        factor *= f
        steps.append(f"÷{_fmt_factor(f)} for {_name(a)}, ex-date {_day(d)}")
    if not steps:
        note = "no bonus or split after this filing in FinLit's corporate actions"
        return {"eps": round(eps, 2), "factor": 1, "actions": [], "status": "none_needed", "note": "; ".join([note, *notes])}
    return {"eps": round(eps / factor, 2), "factor": round(factor, 6), "actions": steps, "status": "adjusted",
            "note": "; ".join(["adjusted for each later bonus and split named", *notes])}


def _fy_end(label: str) -> Optional[date]:
    try:
        return date(2000 + int(str(label).upper().replace("FY", "")[-2:]), 3, 31)
    except ValueError:
        return None


def share_counts(pl: Dict[str, Any]) -> Dict[str, float]:
    """Profit / EPS for each year of the provider's yearly P&L table (crore shares: net_profit is in crore rupees). Pure."""
    periods = pl.get("periods") or []
    rows = pl.get("rows") or {}
    out: Dict[str, float] = {}
    for p, profit, eps in zip(periods, rows.get("net_profit") or [], rows.get("eps") or []):
        if isinstance(profit, (int, float)) and isinstance(eps, (int, float)) and profit and eps and (profit > 0) == (eps > 0):
            out[str(p)] = profit / eps
    return out


def _cr(x: float) -> str:
    return f"{x:,.0f}" if x >= 100 else f"{x:,.1f}"


def provider_basis(pl: Dict[str, Any], actions: Optional[Iterable[Dict[str, Any]]]) -> Dict[str, Any]:
    """{"kind", "text", "shareCountsCr"} for the provider's yearly EPS. kind: later_share_count | same_count | year_specific | unknown. Pure."""
    counts = share_counts(pl)
    years = list(counts)
    shown = {y: round(c, 2) for y, c in counts.items()}
    if len(years) < 2:
        return {"kind": "unknown", "shareCountsCr": shown,
                "text": ("The provider's figure. FinLit can't show its basis: the provider's profit and EPS are not both given for two or more years.")}
    last = counts[years[-1]]
    run = [years[-1]]
    for y in reversed(years[:-1]):
        if abs(counts[y] / last - 1) <= FLAT:
            run.insert(0, y)
        else:
            break
    if len(run) >= 3:
        start, end = _fy_end(run[0]), _fy_end(run[-1])
        inside = []
        for a in actions or []:
            d = parse_date(a.get("date")) if isinstance(a, dict) else None
            if d and start and end and date(start.year - 1, 4, 1) <= d <= end and a.get("type") in SHARE_EVENTS:
                inside.append((d, a))
        inside.sort(key=lambda x: x[0])
        span = f"{run[0]} to {run[-1]}"
        if inside:
            named = ", ".join(f"{_name(a)} of {_day(d)}" for d, a in inside[:4])
            return {"kind": "later_share_count", "shareCountsCr": shown, "flatFrom": run[0],
                    "text": (f"The provider's figure; profit ÷ EPS gives a share count of about {_cr(last)} crore in every year from {span}, a later "
                             f"share count, not each year's weighted average (FinLit's corporate actions include {named} in that span).")}
        return {"kind": "same_count", "shareCountsCr": shown, "flatFrom": run[0],
                "text": (f"The provider's figure; profit ÷ EPS gives about {_cr(last)} crore shares in every year from {span}, and FinLit's corporate "
                         f"actions include no bonus, split, rights issue or buyback in that span, so the share count may simply not have changed.")}
    lo_y, hi_y = years[0], years[-1]
    return {"kind": "year_specific", "shareCountsCr": shown,
            "text": (f"The provider's figure; profit ÷ EPS gives a different share count in each year ({_cr(counts[lo_y])} crore in {lo_y}, "
                     f"{_cr(counts[hi_y])} crore in {hi_y}), so each year's EPS is on a share count of its own; FinLit can't tell from this alone "
                     f"whether earlier years were adjusted for later bonuses or splits.")}


REPORTED_NOTE = ("The EPS the company printed in its own results filing or annual report, read by FinLit's rules and kept only when the filing's "
                 "own profit and share figures bear it out; each with its document, page and basis. The adjusted figure divides it by each bonus "
                 "and split dated after that filing, as named, so years compare on today's share count.")


def year_entry(row: Dict[str, Any], actions: Optional[Sequence[Dict[str, Any]]], provider: Optional[float]) -> Dict[str, Any]:
    """One year of epsReported from a stored reported_eps row (a dict). Pure."""
    filed = row.get("filed")
    filed = filed if isinstance(filed, date) else parse_date(filed)
    basic = float(row["eps_basic"]) if row.get("eps_basic") is not None else None
    dil = float(row["eps_diluted"]) if row.get("eps_diluted") is not None else None
    adj = adjust(basic, filed, actions)
    adj_d = adjust(dil, filed, actions) if dil is not None else None
    end = row.get("period_end")
    return {
        "fiscalYear": row["fiscal_year"], "periodEnd": end.isoformat() if isinstance(end, date) else end, "basis": row["basis"],
        "epsBasic": basic, "epsDiluted": dil,
        "adjusted": {"epsBasic": adj["eps"], "epsDiluted": adj_d["eps"] if adj_d else None, "factor": adj["factor"], "actions": adj["actions"],
                     "status": adj["status"], "note": adj["note"]},
        "provider": provider,
        "source": {"link": row["source_link"], "kind": row.get("source_kind"), "title": row.get("title"),
                   "filed": filed.isoformat() if filed else None, "page": row.get("page")},
        "quote": row.get("quote"), "checked": row.get("checked"),
        "readAt": row["read_at"].isoformat() if hasattr(row.get("read_at"), "isoformat") else row.get("read_at"),
    }


def pick(rows: Sequence[Dict[str, Any]], statement: str) -> Dict[str, Dict[str, Any]]:
    """One stored reading per fiscal year: the report's own basis first (else the other, named), then a reading of the filing's own year (role
    current: the year's annual results or annual report) over one printed beside a later year, then the newest filing. Pure."""
    def rank(r: Dict[str, Any]):
        f = r.get("filed")
        f = f if isinstance(f, date) else (parse_date(f) or date.min)
        return (r["basis"] == statement, r.get("role") == "current", f)
    best: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        if r.get("period_kind") != "year":
            continue
        cur = best.get(r["fiscal_year"])
        if cur is None or rank(r) > rank(cur):
            best[r["fiscal_year"]] = r
    return best


def block(pl: Dict[str, Any], rows: Sequence[Dict[str, Any]], actions: Optional[Sequence[Dict[str, Any]]], statement: str,
          missing: Dict[str, Any]) -> Dict[str, Any]:
    """(the financials section's epsReported, epsBasis). `missing`: the reason for each provider year with no reported EPS (a string, or for a
    results filing FinLit lists but has not read, {"reason", "link", "filed"}: its gap then carries the link and date too). Pure."""
    periods = [str(p) for p in pl.get("periods") or []]
    prov = dict(zip(periods, (pl.get("rows") or {}).get("eps") or []))
    chosen = pick(rows, statement)
    years = [year_entry(chosen[fy], actions, prov.get(fy)) for fy in sorted(chosen, key=lambda y: _fy_end(y) or date.min)]
    have = {y["fiscalYear"] for y in years}
    gaps = []
    for p in periods:
        if p in have:
            continue
        m = missing.get(p)
        gaps.append({"fiscalYear": p, **m} if isinstance(m, dict) else {"fiscalYear": p, "reason": m or "no reported EPS is held for this year"})
    eps_reported = {"basisAsked": statement, "years": years, "missing": gaps, "note": REPORTED_NOTE}
    basis = provider_basis(pl, actions)
    eps_basis = {"provider": basis["text"], "providerKind": basis["kind"], "shareCountsCr": basis["shareCountsCr"],
                 "reported": REPORTED_NOTE,
                 "use": ("For EPS history and growth, epsReported comes first (each year with its document, page and basis); the yearly eps row is the "
                         "provider's figure on the basis said in 'provider'.")}
    return eps_reported, eps_basis
