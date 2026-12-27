"""Task #887 (UPGRADE-PLAN.md L1a, Banks part 2): the registry's per-company KPI table as a deep report's fact file holds it, and as report tables.

- `fact_block(body)`: the fact file's `kpis` from `GET /api/kpi-registry/industry/<slug>`. It keeps the shape the report templates already read
  (`status`, `companies[].values[<kpi>]` with `source`, `label`, `asPrinted`, `period`, `document`: the newest quarter's figure of each KPI), and
  adds the whole table (`table`: every company, five quarters, each blank with its reason), the quarters, the registry's KPI definitions and the
  coverage, so a report quotes a figure only from here and says why a cell is blank.
- `wide_table(kpis, names)` and `trend_table(kpis, kpi_id, names)`: the per-company tables a bank report shows (one row a bank, one column a KPI
  for the newest quarter; one row a bank, five quarters of one KPI), each figure with its document, page and date in its title, linked to the
  filing on the exchange's site, and each blank a dash that says why. Cells are HTML, escaped. Pure: tested.
"""
from __future__ import annotations

import html
from typing import Any, Dict, List, Optional, Sequence, Tuple
from urllib.parse import urlparse

EXCHANGES = ("nseindia.com", "bseindia.com")


def _printed(v: Dict[str, Any]) -> str:
    x = v["value"]
    txt = f"{x:.2f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)
    return f"{txt}%" if v.get("unit") == "%" else f"{txt} {v.get('unit') or ''}".strip()


def _slim(c: Dict[str, Any], newest: bool) -> Dict[str, Any]:
    if c.get("value") is None:
        out = {"quarter": c["quarter"], "value": None, "reason": c["reason"]}
        if newest:
            out["why"] = c.get("why")
        if (c.get("document") or {}).get("link"):
            out["document"] = {k: c["document"].get(k) for k in ("kind", "filed", "link")}
        return out
    d = c.get("document") or {}
    return {"quarter": c["quarter"], "value": c["value"], "unit": c["unit"], "asPrinted": _printed(c), "basis": c.get("basis"),
            "reader": c.get("source"), "document": {k: d.get(k) for k in ("kind", "filed", "page", "link")}, "quote": (c.get("quote") or "")[:160],
            **({"src": c["src"]} if c.get("src") else {})}


def fact_block(body: Dict[str, Any], source: str, symbols: Optional[Sequence[str]] = None) -> Dict[str, Any]:
    """The fact file's `kpis` from the registry's industry table. Pure: tested."""
    labels = {k["id"]: k["name"] for k in body.get("kpis") or []}
    rows = [c for c in body.get("companies") or [] if symbols is None or c["symbol"] in symbols]
    compat, table = [], []
    for c in rows:
        vals = {}
        for kid, lst in (c.get("kpis") or {}).items():
            v = next((x for x in lst if x.get("value") is not None), None)
            if v is not None:
                d = v.get("document") or {}
                vals[kid] = {"measure": kid, "label": labels.get(kid, kid), "value": v["value"], "unit": v["unit"], "asPrinted": _printed(v),
                             "period": v["quarter"], "basis": v.get("basis"), "source": "filing", "reader": v.get("source"),
                             "document": {"kind": d.get("kind"), "filed": d.get("filed"), "page": d.get("page"), "link": d.get("link")},
                             **({"src": v["src"]} if v.get("src") else {})}
        if vals:
            compat.append({"symbol": c["symbol"], "values": vals})
        table.append({"symbol": c["symbol"], "name": c.get("name"), "basicIndustry": c.get("basicIndustry"),
                      "kpis": {kid: [_slim(x, i == 0) for i, x in enumerate(lst)] for kid, lst in (c.get("kpis") or {}).items()}})
    filled = sum(1 for t in table for lst in t["kpis"].values() for x in lst if x.get("value") is not None)
    cells = sum(len(lst) for t in table for lst in t["kpis"].values())
    return {"status": "ok" if compat else "no values read yet", "source": source, "registry": body.get("kpis") or [], "note": body.get("note"),
            "quarters": body.get("quarters") or [], "measures": [{"measure": k["id"], "label": k["name"], "unit": k["unit"]} for k in body.get("kpis") or []],
            "companies": compat, "table": table,
            "coverage": {"companies": len(table), "cells": cells, "filled": filled, "notFilled": cells - filled,
                         "companiesWithAValue": len(compat), "asOf": body.get("asOf")},
            "rule": ("Each figure is the company's own, from the document, page and line given with it; quote it with its quarter and source. A "
                     "blank keeps its reason (never 0.00, never worked out). Describes the companies' filings; not a recommendation.")}


def _esc(t: Any) -> str:
    return html.escape(str(t), quote=False)


def _cell(v: Optional[Dict[str, Any]]) -> str:
    if v is None:
        return '<span title="Not in the table">–</span>'
    if v.get("value") is None:
        why = v.get("why") or {"due": "not due yet", "no_document": "no filing kept for this quarter", "not_kept": "printed in a document not kept",
                               "not_read": "filing kept, not read yet", "not_printed": "not found by FinLit in the filings read",
                               "not_found": "not found by FinLit in the filings read"}.get(v.get("reason"), "not filed")   # never "not printed" (#2771)
        return f'<span title="{html.escape(why, quote=True)}">–</span>'
    d = v.get("document") or {}
    where = f"{d.get('kind') or 'filing'}, {d.get('filed') or ''}{', page ' + str(d['page']) if d.get('page') else ''}"
    if v.get("basis"):
        where += f" ({v['basis']})"
    host = urlparse(d.get("link") or "").hostname or ""
    txt = _esc(v.get("asPrinted") or v.get("value"))
    if host and any(host == e or host.endswith("." + e) for e in EXCHANGES):
        return f'<a href="{html.escape(d["link"], quote=True)}" rel="noopener" title="{html.escape(where, quote=True)}">{txt}</a>'
    return f'<span title="{html.escape(where, quote=True)}">{txt}</span>'


def _name(sym: str, names: Dict[str, str], fallback: Optional[str]) -> str:
    return f'<a class="kd-lk2" href="/stocks/{html.escape(sym, quote=True)}">{_esc(names.get(sym) or fallback or sym)}</a>'


def wide_table(kpis: Dict[str, Any], names: Optional[Dict[str, str]] = None, ids: Optional[Sequence[str]] = None,
               order: Optional[Sequence[str]] = None) -> Optional[Tuple[str, List[str], List[List[str]]]]:
    """(caption, head, rows): one row a company (in `order`, else as the table has them), one column a KPI, the newest quarter. None when the
    table is empty. Pure: tested."""
    names = names or {}
    table = kpis.get("table") or []
    qs = kpis.get("quarters") or []
    if not table or not qs:
        return None
    reg = {k["id"]: k for k in kpis.get("registry") or []}
    ids = list(ids or reg)
    pos = {s: i for i, s in enumerate(order or [])}
    rows = sorted(table, key=lambda t: pos.get(t["symbol"], len(pos)))
    head = ["Company"] + [reg[i]["name"] if i in reg else i for i in ids]
    body = [[_name(t["symbol"], names, t.get("name"))] + [_cell((t["kpis"].get(i) or [None])[0]) for i in ids] for t in rows]
    cap = f"Each company's own KPIs, {qs[0]['quarter']}, from its filings (document, page and date on each figure; a dash says why)"
    return cap, head, body


def trend_table(kpis: Dict[str, Any], kpi_id: str, names: Optional[Dict[str, str]] = None,
                order: Optional[Sequence[str]] = None) -> Optional[Tuple[str, List[str], List[List[str]]]]:
    """(caption, head, rows): one row a company, the five quarters of one KPI, newest first. Pure: tested."""
    names = names or {}
    table = kpis.get("table") or []
    qs = kpis.get("quarters") or []
    reg = {k["id"]: k for k in kpis.get("registry") or []}
    if not table or not qs or kpi_id not in reg:
        return None
    pos = {s: i for i, s in enumerate(order or [])}
    rows = sorted(table, key=lambda t: pos.get(t["symbol"], len(pos)))
    head = ["Company"] + [q["quarter"] for q in qs]
    body = []
    for t in rows:
        lst = {x["quarter"]: x for x in t["kpis"].get(kpi_id) or []}
        body.append([_name(t["symbol"], names, t.get("name"))] + [_cell(lst.get(q["quarter"])) for q in qs])
    return f"{reg[kpi_id]['name']} by company, last five quarters, from the companies' filings", head, body
