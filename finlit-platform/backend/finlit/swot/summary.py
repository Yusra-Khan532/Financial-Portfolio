"""One portfolio summary from its inputs (task #551): metrics -> rules engine -> the card's full content (headline, snapshot line, the four quadrants,
worth reviewing first, data notes, checks not run, data dates, the disclaimer). Pure; swot/api.py reads the inputs and adds the model's wording.

Information only, not investment advice.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from . import engine as E
from . import metrics as M
from . import words as w
from .etf import etf_metrics

VERSION = 1


def _today(inp: Optional[Dict[str, Any]]) -> date:
    try:
        return date.fromisoformat(str((inp or {}).get("today"))[:10])
    except ValueError:
        return date.today()


def holdings_for_model(kind: str, mf_in: Optional[Dict[str, Any]], eq_in: Optional[Dict[str, Any]],
                       etf_in: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """The holdings the prompt's INPUT lists: names, values, plan/option or quantity/average price, dates. No folio or account numbers (ground rule 10)."""
    out: List[Dict[str, Any]] = []
    if kind in ("mf", "combined") and mf_in:
        for f in mf_in.get("funds") or []:
            dates = sorted(l["date"] for l in f.get("lots") or [] if l.get("date"))
            out.append({"name": f["name"], "type": "fund", "value": round(f["value"]) if f.get("value") else None, "plan": f.get("plan"),
                        "option": f.get("option"), "category": f.get("category"), "first_bought": dates[0] if dates else None})
    if kind in ("eq", "combined") and eq_in:
        for s in eq_in.get("stocks") or []:
            lots = [l for l in s.get("lots") or [] if l.get("qty")]
            qty = sum(l["qty"] for l in lots)
            avg = sum(l["qty"] * l["price"] for l in lots if l.get("price")) / qty if qty and all(l.get("price") for l in lots) else None
            out.append({"name": s["name"], "type": "stock", "value": round(s["value"]) if s.get("value") else None, "qty": round(qty, 4) if qty else None,
                        "avg_price": round(avg, 2) if avg else None, "sector": s.get("sector")})
    if kind == "etf" and etf_in:
        for e in etf_in.get("etfs") or []:
            out.append({"name": e["name"], "type": "ETF", "value": round(e["value"]) if e.get("value") else None, "follows": (e.get("tracks") or {}).get("label")})
    return out


def slim_metrics(metrics: Dict[str, Any]) -> Dict[str, Any]:
    """The metrics the card shows under "How we got this" and the assistant answers follow-ups from (value, unit, source, date, or why missing)."""
    out = {}
    for k, m in metrics.items():
        if k.startswith("_") or not isinstance(m, dict) or "scope" not in m:
            continue
        r = {"label": m["label"], "unit": m["unit"], "source": m.get("source"), "asOf": m.get("asOf")}
        if m["scope"] == "portfolio":
            r["value"] = m.get("value")
            r["text"] = E.fmt(k, m["unit"], m.get("value"))
            if m.get("value") is None:
                r["why"] = m.get("why")
        else:
            r["items"] = [{"name": i["name"], "value": i["value"], "text": E.fmt(k, m["unit"], i["value"])} for i in (m.get("items") or [])[:10]]
            if not m.get("items"):
                r["why"] = m.get("why")
        out[k] = r
    return out


def empty(kind: str, why: str) -> Dict[str, Any]:
    return {"version": VERSION, "kind": kind, "status": "empty", "headline": None, "message": why, "points": {q: [] for q in "SWOT"}, "review": [],
            "skipped": [], "notes": [], "dates": [], "snapshot": None, "disclaimer": w.DISCLAIMER, "goalNote": None, "note": None, "metrics": {}}


def build(kind: str, mf_in: Optional[Dict[str, Any]] = None, eq_in: Optional[Dict[str, Any]] = None, goal: Optional[Dict[str, Any]] = None,
          etf_in: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    cfg = E.load_rules()
    goal = goal or {}
    if mf_in is not None:
        mf_in = {**mf_in, "goal": goal}
    if eq_in is not None:
        eq_in = {**eq_in, "goal": goal}
    nf = len((mf_in or {}).get("funds") or [])
    ns = len((eq_in or {}).get("stocks") or [])
    if kind == "mf":
        if not nf:
            return empty(kind, "Add your mutual fund holdings to get a summary.")
        metrics = M.mf_metrics(mf_in, cfg)
        count, as_of, today = nf, mf_in.get("asOf") or {}, _today(mf_in)
    elif kind == "eq":
        if not ns:
            return empty(kind, "Add your stock holdings to get a summary.")
        metrics = M.eq_metrics(eq_in, cfg)
        count, as_of, today = ns, eq_in.get("asOf") or {}, _today(eq_in)
    elif kind == "etf":
        n = len((etf_in or {}).get("etfs") or [])
        if not n:
            return empty(kind, "Add your ETFs, with units, to get a summary.")
        metrics = etf_metrics(etf_in, cfg)
        count, as_of, today = n, etf_in.get("asOf") or {}, _today(etf_in)
    else:
        if not nf or not ns:
            return empty(kind, "The overall view needs both funds and stocks; add the other side to see how they work together.")
        mfm, eqm = M.mf_metrics(mf_in, cfg), M.eq_metrics(eq_in, cfg)
        metrics = M.combined_metrics(mf_in, eq_in, mfm, eqm, cfg)
        count, today = nf + ns, _today(eq_in)
        as_of = {**(mf_in.get("asOf") or {}), **(eq_in.get("asOf") or {})}
    if not (metrics.get("portfolio_value") or {}).get("value"):
        return empty(kind, "Your holdings have no value yet: FinLit needs a NAV or price for at least one of them.")
    s = E.run(kind, metrics, goal, count)
    out = {
        "version": VERSION, "kind": kind, "status": "few" if s["few"] else "ok", "headline": s["headline"], "snapshot": E.snapshot(kind, metrics, count),
        "points": {q: [_public(p) for p in s["points"][q]] for q in "SWOT"}, "review": s["review"], "skipped": s["skipped"],
        "notes": E.data_notes(metrics), "dates": E.data_dates(kind, as_of, today), "goalNote": s["goalNote"], "note": s["note"],
        "disclaimer": w.DISCLAIMER, "nothing": w.NOTHING, "metrics": slim_metrics(metrics), "fired": len(s["fired"]),
        "goal": {"years": goal.get("years"), "risk": goal.get("risk"), "band": {k: s["band"][k] for k in ("label", "equity_min", "equity_max", "smallmid_max")}},
        "wording": "rules", "rulesVersion": cfg["version"],
    }
    out["_model"] = {"summary": s, "metrics": metrics, "holdings": holdings_for_model(kind, mf_in, eq_in, etf_in)}
    return out


def _public(p: Dict[str, Any]) -> Dict[str, Any]:
    keep = ("id", "quadrant", "focus", "severity", "holding", "ref", "valueText", "yard", "share", "score", "text", "page", "tax", "metric", "source", "asOf",
            "how", "also")
    return {k: p.get(k) for k in keep}


def texts(summary: Dict[str, Any]) -> List[str]:
    """Every sentence a summary shows (the guard tests read this)."""
    out = [summary.get("headline") or "", summary.get("goalNote") or "", summary.get("note") or ""]
    for q in "SWOT":
        out += [p["text"] for p in summary["points"][q]]
    out += [r["text"] for r in summary.get("review") or []]
    out += [n["text"] for n in summary.get("notes") or []]
    return [t for t in out if t]
