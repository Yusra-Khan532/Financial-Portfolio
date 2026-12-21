"""Task #883 (FinLit AI A8 gap): the company brief, the company page's "About" section, as a FinLit AI tool.

The A8 coverage check (task #823, ask/coverage.py) found that the family "Company briefs" (table company_briefs, job company-brief) had no tool:
an answer could not read the page-cited About section written from the company's own filings (docs/COMPANY-BRIEF.md).

`get_company_brief` reads the public route the company page reads (GET /api/stocks/{symbol}/brief, company_brief/api.py). That route serves
ONLY the published copy, and only while it still passes its gates and its recorded citation checks; a draft, a brief held back by a reviewer or
one whose checks fail is never served, and the route says why instead. This tool keeps that rule and makes the brief small enough to read:
each line with its sources ("AR p.4": the document's short key and its PDF page, then the document's title, date and address), the status as the
page shows it (reviewed by a person, or auto-checked), its as-of date and its citation check counts. No model, no new data.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

ROUTE = "/api/stocks/{s}/brief"
DESCRIPTION = ("FinLit's brief of one company, the About section of its company page: what the company does, its key figures, its group "
               "companies and stakes, its business segments, its revenue and EBITDA mix and its recent events, written only from the company's own "
               "filings, every line with its source (document and PDF page). Only a published brief that passed its citation checks is returned "
               "(reviewed by a person, or auto-checked); otherwise the reason there is none.")


def _src(cites: Any, docs: Dict[str, Any]) -> List[str]:
    """'AR p.4' for each citation, in order, each once. Pure: tested."""
    out: List[str] = []
    for c in cites or []:
        if not isinstance(c, dict) or not c.get("doc"):
            continue
        s = f"{c['doc']} p.{c['page']}" if c.get("page") else str(c["doc"])
        if s not in out:
            out.append(s)
    return out


def _line(text: Any, cites: Any, docs: Dict[str, Any], **extra: Any) -> Optional[Dict[str, Any]]:
    t = " ".join(str(text or "").split())
    if not t:
        return None
    return {**{k: v for k, v in extra.items() if v not in (None, "", [])}, "text": t, "sources": _src(cites, docs)}


def compact(view: Dict[str, Any]) -> Dict[str, Any]:
    """The tool's answer from the route's answer: the published brief's lines with their sources, or the reason there is none. Pure: tested."""
    sym = view.get("symbol")
    if view.get("state") != "published" or not isinstance(view.get("brief"), dict):
        return {"symbol": sym, "name": view.get("name"), "unavailable": view.get("reason") or "No published brief for this company yet."}
    b = view["brief"]
    docs = b.get("docs") or {}
    about = [x for x in (_line(a.get("text"), a.get("cites"), docs) for a in b.get("about") or [] if isinstance(a, dict)) if x]
    figures = [x for x in (_line(f"{f.get('label')}: {f.get('value')}" + (f" ({f['note']})" if f.get("note") else ""), f.get("cites"), docs)
                           for f in b.get("key_figures") or [] if isinstance(f, dict) and f.get("value")) if x]
    group = b.get("group") or {}
    rows = [x for x in (_line(f"{r.get('name')}: {r.get('what') or ''}".rstrip(": ") + (f", stake {r['stake']}%" if r.get("stake") is not None else "")
                              + (f" ({r['note']})" if r.get("note") else ""), r.get("cites"), docs)
                        for r in group.get("rows") or [] if isinstance(r, dict) and r.get("name")) if x]
    segments = []
    for s in b.get("segments") or []:
        if not isinstance(s, dict) or not s.get("name"):
            continue
        segments.append({"name": s["name"], **({"what": _line(s.get("what"), s.get("what_cites"), docs)} if s.get("what") else {}),
                         "points": [x for x in (_line(p.get("text"), p.get("cites"), docs) for p in s.get("points") or [] if isinstance(p, dict)) if x]})
    mix = b.get("mix") or {}
    mix_out = {}
    for k in ("revenue", "ebitda"):
        m = mix.get(k) or {}
        if m.get("rows"):
            mix_out[k] = {"rows": [{kk: r.get(kk) for kk in ("name", "value_cr", "share_pct") if r.get(kk) is not None} for r in m["rows"] if isinstance(r, dict)],
                          **({"basis": m["basis"]} if m.get("basis") else {}), "sources": _src(m.get("cites"), docs)}
    if mix_out:
        mix_out["period"] = mix.get("period")
    recent = [x for x in (_line(r.get("text"), r.get("cites"), docs, date=r.get("date"), title=r.get("title"))
                          for r in b.get("recent") or [] if isinstance(r, dict)) if x]
    checks = view.get("checks") or {}
    return {"symbol": sym, "name": view.get("name") or b.get("name"), "status": b.get("status"), "asOf": view.get("asOf") or b.get("as_of"),
            **({"reviewedAt": view["reviewedAt"]} if view.get("reviewedAt") else {}), **({"stale": True} if view.get("stale") else {}),
            "about": about, "keyFigures": figures, **({"group": {"asOf": group.get("as_of"), "rows": rows}} if rows else {}),
            "segments": segments, **({"mix": mix_out} if mix_out else {}), "recent": recent,
            "documents": {k: {kk: d.get(kk) for kk in ("title", "kind", "date", "url") if d.get(kk)} for k, d in docs.items() if isinstance(d, dict)},
            "citationCheck": {"citations": checks.get("citations", 0), "passed": checks.get("passed", 0), "date": checks.get("date")},
            "rule": "Quote these lines with their sources (the document key and page, then the document's title and date); describe, never advise."}


async def get_company_brief(gw: Any, a: Dict[str, Any]) -> Any:
    from .tools import Out, SOURCE_PAGE, clean_symbol
    sym = clean_symbol(a["symbol"])
    path = ROUTE.format(s=sym)
    view = await gw.json(path, subject=f"The company brief of {sym}")
    out = compact(view if isinstance(view, dict) else {})
    return Out(out, as_of=out.get("asOf"), source=SOURCE_PAGE, routes=[path])


def tool() -> Any:
    from .tools import SYM, Tool
    return Tool("get_company_brief", "Company brief", DESCRIPTION, SYM, get_company_brief, ["symbol"])
