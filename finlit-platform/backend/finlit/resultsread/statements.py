"""Task #923 step 5: the balance sheets and cash flows read from results filings (bs.py, cf.py), kept and merged into the yearly tables
(docs/finlit-ai/RESULTS-READER.md, "Balance sheet and cash flow in the store").

- plan(): what one filing's balance sheet and cash flow tables keep (pure): every column as a row of statement "bs" or "cf", its role
  (current: the filing's own period; comparative: an earlier one; restated: a comparative the filing's notes say was restated).
- merge() (pure): a year (31 March) the provider's yearly table lacks, or shows blank as a copy of another year (#907), is filled whole from
  the filing; a year it holds is never changed. A restated column never fills a year: it is kept, not shown as the year as first reported.
- One basis per series (the coordinator, 22 Dec 2026): before a filed year joins the provider's years, the provider's borrowings are matched
  against the filing's own borrowings and against borrowings with lease liabilities, on a year both hold. The filled years then use the
  series' basis, so net debt and debt to equity never move because a definition changed; the definition is recorded and shown. When no year
  settles the basis and the filing has lease liabilities, the filled years' borrowings are left blank with the reason, never shown on a basis
  that could read as a fall or a rise.
- supplement(): at every build of a company's report (worker._build_sections), after the quarters (store.supplement).
"""
from __future__ import annotations

import json
import logging
from datetime import date, datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from ..normalize import statements as ST
from . import bs as BS
from . import cf as CF
from . import store as Q

log = logging.getLogger("finlit.resultsread")

READER = f"{BS.READER}+{CF.READER}"
PARTS = {"bs": "bs_annual", "cf": "cf_annual"}
_BORROW = ("borrowingsCurrent", "borrowingsNoncurrent")
_LEASE = ("leaseLiabilitiesCurrent", "leaseLiabilitiesNoncurrent")
DEFINITION = {
    "filing": "borrowings as the filing prints them; lease liabilities shown separately",
    "inclLeases": "borrowings with lease liabilities added, the basis of the earlier years; the filing's own borrowings are shown beside",
    "unknown": "borrowings left blank for the years from filings: no year settles whether the earlier years counted lease liabilities",
}


def plan(bs_tables: Sequence[Dict[str, Any]], cf_tables: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The rows one filing keeps: every column of its balance sheets and cash flows that carries figures. Pure."""
    rows: List[Dict[str, Any]] = []
    for statement, tables in (("bs", bs_tables), ("cf", cf_tables)):
        for tab in tables:
            for j, col in enumerate(tab.get("columns") or []):
                if not col.get("row"):
                    continue
                row = dict(col["row"])
                if col.get("borrowingsInclLeases") is not None:
                    row["borrowingsInclLeases"] = col["borrowingsInclLeases"]
                role = "current" if j == 0 else ("restated" if col.get("restated") else "comparative")
                rows.append({"statement": statement, "basis": tab["basis"], "period_end": date.fromisoformat(col["periodEnd"]), "row": row,
                             "role": role, "kind": col.get("kind") or "", "page": tab.get("page"), "overrides": []})
    return rows


def _yearly(r: Dict[str, Any]) -> bool:
    pe = r["period_end"]
    return pe.month == 3 and pe.day == 31 and r["role"] != "restated" and (r["statement"] == "bs" or r.get("kind") in ("FY", ""))


def _pe(v: Any) -> str:
    t = str(v or "").replace("-", "")[:8]
    return t if len(t) == 8 and t.isdigit() else ""


def _provider_debt(row: Dict[str, Any]) -> Optional[float]:
    return ST._debt(row)


def _close(a: float, b: float) -> bool:
    return abs(a - b) <= max(1e6, abs(b) * 0.002)       # within 0.2% or 10 lakh: the provider rounds to its own unit


def borrowings_basis(provider_rows: Sequence[Dict[str, Any]], filing_rows: Sequence[Dict[str, Any]]) -> str:
    """The basis of the provider's borrowings, settled on the years both hold (newest first): "filing" when they match the filing's own
    borrowings, "inclLeases" when they match borrowings with lease liabilities, "unknown" when no year settles it. A filing without lease
    liabilities gives the same figure either way: "filing". Pure."""
    has_leases = any(fr["row"].get(k) for fr in filing_rows for k in _LEASE)
    if not has_leases:
        return "filing"
    held = {_pe(r.get("period_end")): r for r in provider_rows}
    for fr in sorted(filing_rows, key=lambda x: x["period_end"], reverse=True):
        if fr["statement"] != "bs" or fr["role"] == "restated":
            continue
        pr = held.get(fr["period_end"].strftime("%Y%m%d"))
        if pr is None:
            continue
        theirs = _provider_debt(pr)
        own = sum(fr["row"].get(k) or 0.0 for k in _BORROW)
        incl = own + sum(fr["row"].get(k) or 0.0 for k in _LEASE)
        if theirs is None or abs(incl - own) < 1e6:
            continue
        if _close(theirs, own):
            return "filing"
        if _close(theirs, incl):
            return "inclLeases"
    return "unknown"


def merge(statement: str, provider_rows: Sequence[Dict[str, Any]], filing_rows: Sequence[Dict[str, Any]],
          blanked_ends: Sequence[str] = ()) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    """The provider's yearly rows of one statement with the filed years merged (pure). Returns (rows, {"filled": [period ends],
    "replaced": [period ends of copies replaced], "borrowingsBasis", "definition"})."""
    out = [dict(r) for r in provider_rows]
    at = {_pe(r.get("period_end")): r for r in out}
    blank = {_pe(e) for e in blanked_ends}
    done: Dict[str, Any] = {"filled": [], "replaced": []}
    years = [fr for fr in filing_rows if fr["statement"] == statement and _yearly(fr)]
    basis = borrowings_basis(provider_rows, years) if statement == "bs" else None
    for fr in sorted(years, key=lambda x: x["period_end"]):
        pe = fr["period_end"].strftime("%Y%m%d")
        cur = at.get(pe)
        if cur is not None and pe not in blank:
            continue                                      # a year the provider holds is never changed here
        new = {k: v for k, v in fr["row"].items() if k != "borrowingsInclLeases"}
        if basis == "inclLeases":
            for b, lease in zip(_BORROW, _LEASE):
                if b in new or lease in new:
                    new[b] = round((new.get(b) or 0.0) + (new.get(lease) or 0.0), 2)
            new["borrowingsFiling"] = round(sum(fr["row"].get(k) or 0.0 for k in _BORROW), 2)
        elif basis == "unknown":
            for b in _BORROW:
                new.pop(b, None)
        new["period_end"] = int(pe)
        if cur is None:
            out.append(new)
            at[pe] = new
            done["filled"].append(fr["period_end"].isoformat())
        else:
            cur.clear()
            cur.update(new)
            done["replaced"].append(fr["period_end"].isoformat())
    if basis and (done["filled"] or done["replaced"]):
        done["borrowingsBasis"] = basis
        done["definition"] = DEFINITION[basis]
    out.sort(key=lambda r: str(r.get("period_end")))
    return out, done


def blanked(statement: str, provider_rows: Sequence[Dict[str, Any]]) -> List[str]:
    """The period ends of the provider's years the site shows blank as copies of another year (#907). Pure."""
    fn = ST.balance_sheet if statement == "bs" else ST.cash_flow
    tab = fn(list(provider_rows), "yearly", limit=50)
    ends = dict(zip(tab.get("periods") or [], tab.get("periodEnds") or []))
    return [ends[b["period"]] for b in tab.get("blanked") or [] if isinstance(b, dict) and ends.get(b.get("period"))]


async def rows_for(conn: Any, symbol: str, basis: str, statement: str) -> List[Dict[str, Any]]:
    got = await conn.fetch("SELECT period_end, row, role FROM filing_statement_rows WHERE symbol = $1 AND basis = $2 AND statement = $3 "
                           "AND superseded_at IS NULL ORDER BY period_end", symbol, basis, statement)
    return [{"statement": statement, "period_end": r["period_end"], "role": r["role"], "kind": "",
             "row": json.loads(r["row"]) if isinstance(r["row"], str) else dict(r["row"])} for r in got]


def newest_sheet(filing_rows: Sequence[Dict[str, Any]], yearly_rows: Sequence[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """The newest balance sheet a results filing printed (the half-year statement of assets and liabilities: 30 Sep, or any date) when it is
    newer than every yearly balance sheet held and carries both total assets and current liabilities, else None. Rupees, as stored. Pure."""
    held = [_pe(r.get("period_end")) for r in yearly_rows if r.get("period_end") is not None]
    newest_year = max(held) if held else ""
    rows = [fr for fr in filing_rows if fr.get("statement") == "bs" and fr["row"].get("currentLiabilities") is not None
            and (fr["row"].get("assets") or fr["row"].get("equityAndLiabilities")) is not None and fr["period_end"].strftime("%Y%m%d") > newest_year]
    if not rows:
        return None
    fr = max(rows, key=lambda x: x["period_end"])
    return {"period_end": fr["period_end"].isoformat(), "assets": fr["row"].get("assets") or fr["row"].get("equityAndLiabilities"),
            "currentLiabilities": fr["row"]["currentLiabilities"], "role": fr.get("role")}


async def supplement(store: Any, symbol: str, bundle: Dict[str, Any], today: Optional[date] = None) -> None:
    """At a report build: the company's filed years merged into the bundle's yearly balance sheet and cash flow, and the years still from
    the provider marked once its feed has ended (never raises)."""
    try:
        today = today or datetime.now(Q.IST).date()
        basis = bundle.get("statement") or "consolidated"
        notes: Dict[str, Any] = {}
        for statement, part_key in PARTS.items():
            part = bundle.get(part_key)
            provider = list(part.get("financials") or []) if isinstance(part, dict) else []
            async with store.pool.acquire() as conn:
                frows = await rows_for(conn, symbol, basis, statement)
            merged, done = merge(statement, provider, frows, blanked(statement, provider)) if frows else (provider, {"filled": [], "replaced": []})
            if statement == "bs":
                newest = newest_sheet(frows, merged)
                if newest:
                    bundle["bs_newest_filed"] = newest   # 27 Dec 2026: the capital of FinLit's own ROCE (snapshot.finlit_roce) moves to it
            if done["filled"] or done["replaced"]:
                bundle[part_key] = dict(part or {}, financials=merged) if isinstance(part, dict) else {"financials": merged}
                if (bundle.get("errors") or {}).get(part_key):
                    bundle["errors"] = {k: v for k, v in bundle["errors"].items() if k != part_key}
            if today > Q.PROVIDER_ENDED:
                ends = sorted({Q._iso(r.get("period_end")) for r in provider if r.get("period_end") is not None}
                              - set(done["filled"]) - set(done["replaced"]) - {""})
                if ends:
                    done = dict(done, providerAsOf=Q.PROVIDER_ENDED.isoformat(), providerNote=Q.PROVIDER_NOTE, providerYears=ends)
            if any(done.get(k) for k in ("filled", "replaced", "providerYears")):
                notes[statement] = done
        if notes:
            bundle["_filingYears"] = notes
    except Exception:
        log.exception("filed years not merged for %s", symbol)


async def keep(conn: Any, symbol: str, link: str, filed: Optional[date], rows: Sequence[Dict[str, Any]]) -> int:
    """Store one filing's balance sheet and cash flow rows, by the quarters' rules (store.keep): never updated in place; a held current row
    is never replaced by a comparative or restated one, nor a comparative by an older filing's. Returns rows added."""
    added = 0
    rank = {"current": 2, "comparative": 1, "restated": 0}
    for r in rows:
        held = await conn.fetchrow("SELECT id, row, role, filed FROM filing_statement_rows WHERE symbol = $1 AND basis = $2 AND statement = $3 "
                                   "AND period_end = $4 AND superseded_at IS NULL", symbol, r["basis"], r["statement"], r["period_end"])
        if held is not None:
            hrow = json.loads(held["row"]) if isinstance(held["row"], str) else dict(held["row"])
            if hrow == r["row"] and held["role"] == r["role"]:
                continue
            if rank[held["role"]] > rank[r["role"]]:
                continue
            if held["role"] == r["role"] != "current" and held["filed"] and filed and filed < held["filed"]:
                continue
            await conn.execute("UPDATE filing_statement_rows SET superseded_at = now() WHERE id = $1", held["id"])
        await conn.execute(
            "INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, overrides, role, source_link, filed, page, reader) "
            "VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8, $9, $10, $11)",
            symbol, r["basis"], r["statement"], r["period_end"], json.dumps(r["row"]), [], r["role"], link, filed, r.get("page"), READER)
        added += 1
    return added
