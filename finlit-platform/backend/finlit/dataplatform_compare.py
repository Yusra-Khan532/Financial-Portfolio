"""FinEdge's answer next to the platform's, figure by figure, with FinLit's 0.5% rule (provider_compare.TOLERANCE_PCT). Pure functions: plain JSON in,
a result out, so the tests need neither the network nor a database.

Rows are matched by their date or period (or symbol / code) where they have one, else by position; every number found in both is compared.
A field FinEdge has and the platform lacks counts as a difference too (the platform would show a blank where FinEdge showed a figure)."""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from .provider_compare import TOLERANCE_PCT

# 1 Dec 2026 (Part 13R): period_end and header first. Quarterly rows share a year (Reliance's 33 quarterly P&L rows were 9 keys, later quarters
# overwriting earlier ones) and the TTM and "Mar 2026" ratio rows did too.
ROW_KEYS = ("period_end", "header", "date", "period", "year", "fiscal_year", "quarter", "record_date", "ex_date", "announcement_date", "symbol", "code", "index_symbol",
            "isin", "name", "category", "type")
LIST_KEYS = ("data", "results", "items", "financials", "rows", "records", "values", "list")
MAX_FIELDS = 4000


def _num(v: Any) -> Optional[float]:
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = v.strip().replace(",", "")
        if not s or len(s) > 40:
            return None
        try:
            return float(s)
        except ValueError:
            return None
    return None


def _row_id(row: Any, i: int) -> str:
    if isinstance(row, dict):
        ids = [f"{k}={row[k]}" for k in ROW_KEYS if k in row and row[k] not in (None, "") and not isinstance(row[k], (dict, list))]
        if ids:
            return "[" + ",".join(ids[:3]) + "]"
    return f"[{i}]"


def flatten(payload: Any, prefix: str = "", out: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Every leaf value, keyed by its path; list items keyed by their own date/period/symbol so a reordered list still lines up."""
    out = {} if out is None else out
    if len(out) >= MAX_FIELDS:
        return out
    if isinstance(payload, dict):
        for k, v in payload.items():
            flatten(v, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(payload, list):
        for i, v in enumerate(payload):
            flatten(v, prefix + _row_id(v, i), out)
    else:
        out[prefix] = payload
    return out


def diff_pct(a: float, b: float) -> float:
    if a == b:
        return 0.0
    base = max(abs(a), abs(b))
    return abs(a - b) / base * 100.0 if base else 0.0


def compare_payloads(finedge: Any, platform: Any, limit: int = 50) -> Dict[str, Any]:
    """{'status': 'match' | 'mismatch' | 'missing', 'fields', 'off', 'diffs': [{'field', 'finedge', 'platform', 'diffPct'}]} (worst first, at most
    `limit`). 'missing': the platform had no answer. Text fields are compared as text; numbers with the 0.5% rule."""
    if platform is None:
        return {"status": "missing", "fields": 0, "off": 0, "diffs": []}
    fe, pf = flatten(finedge), flatten(platform)
    diffs: List[Dict[str, Any]] = []
    fields = 0
    for k, a in fe.items():
        if a is None or a == "":
            continue
        fields += 1
        b = pf.get(k)
        na, nb = _num(a), _num(b)
        if na is not None:
            if nb is None:
                diffs.append({"field": k, "finedge": a, "platform": b, "diffPct": None})
            else:
                d = diff_pct(na, nb)
                if d > TOLERANCE_PCT:
                    diffs.append({"field": k, "finedge": a, "platform": b, "diffPct": round(d, 3)})
        elif isinstance(a, str) and (b is None or str(b).strip() != a.strip()):
            diffs.append({"field": k, "finedge": a, "platform": b, "diffPct": None})
    diffs.sort(key=lambda d: (d["diffPct"] is not None, d["diffPct"] or 0), reverse=True)
    return {"status": "match" if not diffs else "mismatch", "fields": fields, "off": len(diffs), "diffs": diffs[:limit]}


def side_by_side(finedge: Any, platform: Any) -> List[Dict[str, Any]]:
    """For the Console compare view: every field either side has, both values, the difference and whether it is over 0.5%."""
    fe, pf = flatten(finedge) if finedge is not None else {}, flatten(platform) if platform is not None else {}
    rows = []
    for k in list(fe) + [k for k in pf if k not in fe]:
        a, b = fe.get(k), pf.get(k)
        na, nb = _num(a), _num(b)
        d = diff_pct(na, nb) if na is not None and nb is not None else None
        off = (d is not None and d > TOLERANCE_PCT) or (a not in (None, "") and b in (None, "")) or (
            na is None and nb is None and a not in (None, "") and b not in (None, "") and str(a).strip() != str(b).strip())
        rows.append({"field": k, "finedge": a, "platform": b, "diffPct": None if d is None else round(d, 3), "off": bool(off)})
    return rows


def first_list(payload: Any) -> Tuple[Optional[str], Optional[list]]:
    if isinstance(payload, list):
        return None, payload
    if isinstance(payload, dict):
        for k in LIST_KEYS:
            if isinstance(payload.get(k), list):
                return k, payload[k]
    return None, None
