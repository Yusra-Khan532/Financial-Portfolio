"""The checked per-industry files of unlisted companies (docs/learn-deep/unlisted/<doc_id>.json; written by the A3 session, step A12a), loaded into
the tables like a reader. In the image the folder is copied to finlit/unlisted/files/ (Dockerfile); in a checkout it is read from docs/ directly.

Shape (agreed with the A3 session, 18 Dec 2026):
    {"doc_id": "A-I-...", "checked_on": "2026-12-18",
     "companies": [{"key", "name", "cin", "basic_industry", "ownership": [...], "parent", "what", "aliases", "site" (or "website")}],
     "figures": [{"company", "measure", "label", "period", "period_end", "value", "unit", "source_kind", "link", "page", "quote", "source"}],
     "totals": [{"measure", "label", "period", "period_end", "value", "unit", "source_kind", "link", "page", "quote"}]}
"site" is the company's own domain or address (a bare domain is read as https://); only there may an annual_report link point. "totals" are the
industry's official counts and totals (unlisted_industry_total), official hosts only; a "totals" row that carries "symbol" is a listed company's
official figure, which the report traces but which is not stored here (counted as listed_company_rows). Units are kept as filed ("rupees thousand", "rupees lakh").

A file's companies replace the editor's register rows of the same key (the file has sources); each figure goes through the same refusal rules as a
reader's (store.refusal): a figure without link, quote, period, value or unit is refused and counted, never stored. A file that does not parse is
skipped whole and named in the result.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import jsonx
from . import store as S
from .readers import sha

HERE = Path(__file__).resolve().parent
SHIPPED = HERE / "files"
CHECKOUT = HERE.parents[2] / "docs" / "learn-deep" / "unlisted"


def folder() -> Optional[Path]:
    for p in (SHIPPED, CHECKOUT):
        if p.is_dir():
            return p
    return None


def _figure(doc_id: str, f: Dict[str, Any], digest: str) -> S.Figure:
    pe = f.get("period_end")
    return S.Figure(company=str(f.get("company") or ""), measure=str(f.get("measure") or ""), label=str(f.get("label") or f.get("measure") or ""),
                    period=str(f.get("period") or ""), period_end=date.fromisoformat(pe) if isinstance(pe, str) and pe else None,  # type: ignore[arg-type]
                    value=f.get("value"), unit=str(f.get("unit") or ""), source_kind=str(f.get("source_kind") or ""),
                    source_name=str(f.get("source") or f.get("source_kind") or ""), link=str(f.get("link") or ""),
                    page=f.get("page") if isinstance(f.get("page"), int) else None, quote=str(f.get("quote") or ""), reader=f"file:{doc_id}",
                    source_sha=digest)


async def load(pool, where: Optional[Path] = None) -> Dict[str, Any]:
    where = where or folder()
    out: Dict[str, Any] = {"files": 0, "companies": 0, "stored": 0, "same": 0, "changed": 0, "refused": [], "skipped": []}
    if where is None:
        out["note"] = "no folder of per-industry files yet"
        return out
    for path in sorted(where.glob("*.json")):
        raw = path.read_bytes()
        try:
            data = jsonx.loads(raw)
            doc_id = str(data["doc_id"])
            companies: List[Dict[str, Any]] = list(data.get("companies") or [])
            figures = [_figure(doc_id, f, sha(raw)) for f in data.get("figures") or []]
            rows = list(data.get("totals") or [])
            # A row with "symbol" is a listed company's official figure (PPAC's refinery capacity of IOC, A12a batch 2): the report traces it, but
            # it is not an industry total and not an unlisted company's figure, so it is not stored here (its own filings and pages hold it).
            listed_rows = [t for t in rows if isinstance(t, dict) and t.get("symbol")]
            totals = [_figure(doc_id, {**t, "company": "industry-total"}, sha(raw)) for t in rows if not (isinstance(t, dict) and t.get("symbol"))]
            for c in companies:
                S.place(c["basic_industry"])
                if not c.get("ownership") or any(o not in S.OWNERSHIP for o in c["ownership"]):
                    raise ValueError(f"{c.get('key')}: ownership {c.get('ownership')}")
        except (ValueError, KeyError, TypeError) as e:
            out["skipped"].append(f"{path.name}: {e}")
            continue
        out["files"] += 1
        out["companies"] += await S.sync_companies(pool, companies, f"file:{doc_id} (checked {data.get('checked_on') or 'date not given'})")
        r = await S.put_figures(pool, figures)
        for k in ("stored", "same", "changed"):
            out[k] += r[k]
        out["refused"] += [f"{path.name}: {w}" for w in r["refused"]]
        out["listed_company_rows"] = out.get("listed_company_rows", 0) + len(listed_rows)
        t = await S.put_totals(pool, doc_id, totals)
        out["totals"] = out.get("totals", 0) + t["stored"] + t["changed"]
        out["refused"] += [f"{path.name}: total {w}" for w in t["refused"]]
    return out
