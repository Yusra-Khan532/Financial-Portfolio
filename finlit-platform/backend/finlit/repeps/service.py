"""Task #896: the reported-EPS job, its store and the epsReported block of the stored financials section (docs/finlit-ai/REPORTED-EPS.md).

The job (`reported-eps`, docs/JOBS.md): each results filing and annual report FinLit already keeps (document_pages) not read yet by this reader
version, newest first, small batches, one document's pages in memory at a time; database only, no network, no model. Each value that checks out is
kept in reported_eps (migration 327; a new reading supersedes, nothing is updated in place); each document's outcome and the reasons for every value
not kept go to reported_eps_reads. Then the stored financials section of each company read (both statements, where stored) gets its epsReported and
epsBasis afresh (store.save_sections), so the single route, the section batch and the Dashboard's batch serve the same bytes.

Every report build adds the same two blocks (worker._build_sections -> attach), so a report rebuilt from the provider keeps them.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import adjust as A
from . import reader as RD

log = logging.getLogger("finlit.repeps")

KINDS = ("Results filing", "Annual report")
KEEP_DAYS = 400            # document_pages rows older than this are pruned by the discovery job
PENDING = ("FROM document_pages d LEFT JOIN reported_eps_reads r ON r.link = d.link "
           "WHERE d.kind = ANY($1::text[]) AND (r.link IS NULL OR r.reader IS DISTINCT FROM $2)")
ROW_COLS = ("symbol, fiscal_year, period_kind, period, period_end, basis, eps_basic, eps_diluted, source_link, source_kind, title, filed, page, "
            "quote, role, checked, reader, read_at")


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING})", list(KINDS), RD.READER))   # nosec B608 - a constant fragment


async def keep(conn: Any, symbol: str, link: str, kind: str, title: Optional[str], filed: Optional[date], values: Sequence[Dict[str, Any]]) -> int:
    """Store one document's values: a value already held unchanged stays; a changed one supersedes the held row (never updated in place); a held
    row of this document the new reading no longer gives is superseded too. Returns the rows added."""
    added = 0
    held = {(r["period_kind"], r["period_end"], r["basis"]): r for r in await conn.fetch(
        "SELECT id, period_kind, period_end, basis, eps_basic, eps_diluted, page FROM reported_eps WHERE source_link = $1 AND superseded_at IS NULL", link)}
    seen = set()
    for v in values:
        key = (v["period_kind"], v["period_end"], v["basis"])
        seen.add(key)
        cur = held.get(key)
        same = cur is not None and float(cur["eps_basic"]) == float(v["eps_basic"]) and \
            (None if cur["eps_diluted"] is None else float(cur["eps_diluted"])) == v["eps_diluted"] and cur["page"] == v["page"]
        if same:
            continue
        if cur is not None:
            await conn.execute("UPDATE reported_eps SET superseded_at = now() WHERE id = $1", cur["id"])
        await conn.execute(
            f"INSERT INTO reported_eps ({ROW_COLS}) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14, $15, $16, $17, now())",  # nosec B608
            symbol, v["fiscal_year"], v["period_kind"], v["period"], v["period_end"], v["basis"], v["eps_basic"], v["eps_diluted"], link, kind,
            title, filed, v["page"], v["quote"], v["role"], v["checked"], RD.READER)
        added += 1
    for key, cur in held.items():
        if key not in seen:
            await conn.execute("UPDATE reported_eps SET superseded_at = now() WHERE id = $1", cur["id"])
    return added


async def run(store: Any, max_minutes: float = 8.0, limit: int = 120, batch: int = 20) -> Dict[str, Any]:
    """Read the kept results filings and annual reports not read by this reader version, newest first, `batch` at a time, until `limit` or the
    time budget; then refresh the epsReported block of each company read. Resumable: a document read is recorded and never read twice."""
    started = time.monotonic()
    res: Dict[str, Any] = {"status": "ok", "reader": RD.READER, "read": 0, "withValues": 0, "values": 0, "added": 0, "notRead": {}, "byKind": {},
                           "companies": 0, "sectionsRefreshed": 0}
    touched: set = set()
    done = 0
    while done < limit:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            todo = await conn.fetch(f"SELECT d.link, d.symbol, d.kind, d.title, d.filed {PENDING} "   # nosec B608 - a constant fragment
                                    "ORDER BY d.filed DESC NULLS LAST, d.link LIMIT $3", list(KINDS), RD.READER, min(batch, limit - done))
        if not todo:
            break
        for t in todo:
            if time.monotonic() - started > max_minutes * 60:
                res["status"] = "partial (time)"
                break
            async with store.pool.acquire() as conn:
                pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", t["link"])
                if isinstance(pages, str):
                    pages = json.loads(pages)
                try:
                    vals, checks = RD.read(pages or [], t["filed"])
                    status = "ok" if vals else "none"
                except Exception as exc:   # noqa: BLE001 - one bad file never stops the run; recorded
                    vals, checks, status = [], {"error": type(exc).__name__}, "failed"
                pages = None
                async with conn.transaction():
                    added = await keep(conn, t["symbol"], t["link"], t["kind"], t["title"], t["filed"], vals)
                    await conn.execute(
                        "INSERT INTO reported_eps_reads (link, symbol, kind, reader, status, kept, not_read, read_at) "
                        "VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, now()) ON CONFLICT (link) DO UPDATE SET symbol = $2, kind = $3, reader = $4, "
                        "status = $5, kept = $6, not_read = $7::jsonb, read_at = now()",
                        t["link"], t["symbol"], t["kind"], RD.READER, status, len(vals), json.dumps(checks))
            done += 1
            res["read"] += 1
            res["withValues"] += 1 if vals else 0
            res["values"] += len(vals)
            res["added"] += added
            k = res["byKind"].setdefault(t["kind"], {"read": 0, "withValues": 0})
            k["read"] += 1
            k["withValues"] += 1 if vals else 0
            for why, n in checks.items():
                if isinstance(n, int):
                    res["notRead"][why] = res["notRead"].get(why, 0) + n
            if added or vals:
                touched.add(t["symbol"])
        else:
            continue
        break
    res["companies"] = len(touched)
    for sym in sorted(touched):
        res["sectionsRefreshed"] += await refresh_section(store, sym)
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


# ---------------------------------------------------------------------------------------------------- the financials section's blocks
async def rows_for(conn: Any, symbol: str) -> List[Dict[str, Any]]:
    return [dict(r) for r in await conn.fetch(
        f"SELECT {ROW_COLS} FROM reported_eps WHERE symbol = $1 AND superseded_at IS NULL ORDER BY period_end", symbol)]   # nosec B608 - constant


def missing_reasons(years: Sequence[str], docs: Sequence[Dict[str, Any]], reads: Dict[str, Dict[str, Any]], today: date,
                    listed: Sequence[Dict[str, Any]] = ()) -> Dict[str, Any]:
    """The reason each year has no reported EPS, from the documents FinLit holds for the company and what reading them gave. Pure.
    Task #899 (27 Dec 2026): when no document's text is held for the year but FinLit LISTS a results filing from the months after it
    (`listed`, filing_listed.listed_results; the year's own results filing first, filing_for_period), the reason says that filing has not been read
    yet, with its date and link
    ({"reason", "link", "filed"}); "holds no results filing" only when none is listed either."""
    from ..filing_listed import ALSO_DAYS, YEAR_OWN_DAYS, filing_for_period, not_read_text
    out: Dict[str, Any] = {}
    for fy in years:
        end = A._fy_end(fy)
        if end is None:
            continue
        near = [d for d in docs if d.get("filed") and end < d["filed"] <= end + timedelta(days=480)]
        if not near:
            seen = filing_for_period(listed, end, YEAR_OWN_DAYS, ALSO_DAYS)   # the year's own results first, else a later filing printing its column
            if end + timedelta(days=60) > today:
                out[fy] = "the year's results are not due yet"
            elif seen is not None:
                out[fy] = {"reason": not_read_text(seen) + ", so the company's own figure for this year is not held yet", "link": seen["link"],
                           "filed": seen["filed"].isoformat()}
            elif end + timedelta(days=KEEP_DAYS + 480) < today:
                out[fy] = (f"FinLit holds no results filing or annual report from after {fy} (it keeps filings for about {KEEP_DAYS} days), so the "
                           "company's own figure for this year is not held")
            else:
                out[fy] = f"FinLit holds no results filing or annual report of the company from the months after {fy}"
            continue
        unread = [d for d in near if d["link"] not in reads or reads[d["link"]].get("reader") != RD.READER]
        if unread:
            out[fy] = f"{len(unread)} of the company's filings from after {fy} are held but not read for EPS yet"
            continue
        why: Dict[str, int] = {}
        for d in near:
            for k, n in (reads[d["link"]].get("not_read") or {}).items():
                if isinstance(n, int):
                    why[k] = why.get(k, 0) + n
        top = "; ".join(k for k, _ in sorted(why.items(), key=lambda x: -x[1])[:2])
        out[fy] = (f"the company's filings from after {fy} were read but no EPS for this year checked out" + (f" ({top})" if top else ""))
    return out


async def blocks(conn: Any, symbol: str, financials: Dict[str, Any], actions: Optional[Sequence[Dict[str, Any]]], statement: str,
                 today: Optional[date] = None) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    pl = ((financials.get("yearly") or {}).get("pl")) or {}
    rows = await rows_for(conn, symbol)
    docs = [dict(r) for r in await conn.fetch("SELECT link, kind, filed FROM document_pages WHERE symbol = $1 AND kind = ANY($2::text[])",
                                              symbol, list(KINDS))]
    reads = {r["link"]: {"reader": r["reader"], "not_read": json.loads(r["not_read"]) if isinstance(r["not_read"], str) else r["not_read"]}
             for r in await conn.fetch("SELECT link, reader, not_read FROM reported_eps_reads WHERE symbol = $1", symbol)}
    years = [str(p) for p in pl.get("periods") or []]
    have = {r["fiscal_year"] for r in rows if r["period_kind"] == "year"}
    gap_years = [y for y in years if y not in have]
    ends = [e for e in (A._fy_end(y) for y in gap_years) if e is not None]
    from ..filing_listed import listed_results
    listed = await listed_results(conn, symbol, min(ends)) if ends else []   # task #899: a filing FinLit lists but has not read is said so
    missing = missing_reasons(gap_years, docs, reads, today or date.today(), listed)
    return A.block(pl, rows, actions, statement, missing)


def _actions_or_none(sections: Dict[str, Any], bundle: Optional[Dict[str, Any]]) -> Optional[List[Dict[str, Any]]]:
    """The corporate actions the report was built with, or None when they were not loaded with it (a first paint, a provider gap): then the
    adjustment says it is not shown yet, never 'no later bonus'."""
    if bundle is not None:
        errs = bundle.get("errors") or {}
        if "corporate_actions" not in bundle and "corporate_actions" not in errs:
            return None                                                   # not asked for in this build (the first paint)
        if errs.get("corporate_actions") not in (None, "404"):
            return None                                                   # asked for, not answered ("404" is the provider's "none")
    ev = sections.get("events")
    acts = ev.get("actions") if isinstance(ev, dict) else None
    return acts if isinstance(acts, list) else None


async def attach(store: Any, symbol: str, sections: Dict[str, Any], bundle: Optional[Dict[str, Any]] = None) -> None:
    """Add epsReported and epsBasis to a report's financials section before it is stored. Never raises: a failure leaves a block saying why."""
    fin = sections.get("financials")
    if not isinstance(fin, dict):
        return
    statement = ((fin.get("meta") or {}).get("statement")) or (bundle or {}).get("statement") or "consolidated"
    actions = _actions_or_none(sections, bundle)
    try:
        async with store.pool.acquire() as conn:
            fin["epsReported"], fin["epsBasis"] = await blocks(conn, symbol.upper(), fin, actions, statement)
    except Exception as exc:   # noqa: BLE001 - the report is stored all the same; the block says the reported EPS could not be read
        log.warning("reported EPS not attached for %s: %s", symbol, type(exc).__name__)
        pl = ((fin.get("yearly") or {}).get("pl")) or {}
        basis = A.provider_basis(pl, actions)
        fin["epsReported"] = {"basisAsked": statement, "years": [], "missing": [], "note": A.REPORTED_NOTE,
                              "error": "FinLit's store of reported EPS could not be read for this build; it is added at the next refresh"}
        fin["epsBasis"] = {"provider": basis["text"], "providerKind": basis["kind"], "shareCountsCr": basis["shareCountsCr"], "reported": A.REPORTED_NOTE}


async def refresh_section(store: Any, symbol: str) -> int:
    """Re-make the epsReported block of a company's stored financials section(s) from the store, without a provider call. Returns the number of
    sections rewritten. Reads Postgres directly (not the cache), so a company nobody opens is not loaded into Redis."""
    n = 0
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT statement, section, body FROM snapshots WHERE symbol = $1 AND section IN ('financials', 'events')", symbol)
    by: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        try:
            by.setdefault(r["statement"], {})[r["section"]] = json.loads(r["body"]) if isinstance(r["body"], str) else r["body"]
        except ValueError:
            continue
    for statement, secs in by.items():
        fin = secs.get("financials")
        if not isinstance(fin, dict):
            continue
        await attach(store, symbol, {"financials": fin, "events": secs.get("events")}, None)
        await store.save_sections(symbol, statement, {"financials": fin})
        n += 1
    return n


async def coverage(store: Any) -> Dict[str, Any]:
    """How much of the held text gave a reported EPS: documents read and with values by kind, companies and company-years with a yearly value."""
    async with store.pool.acquire() as conn:
        kinds = [dict(r) for r in await conn.fetch(
            "SELECT d.kind, count(*) AS held, count(r.link) AS read, count(*) FILTER (WHERE r.status = 'ok') AS with_values "
            "FROM document_pages d LEFT JOIN reported_eps_reads r ON r.link = d.link AND r.reader = $2 WHERE d.kind = ANY($1::text[]) GROUP BY d.kind",
            list(KINDS), RD.READER)]
        held = await conn.fetchval("SELECT count(DISTINCT symbol) FROM document_pages WHERE kind = ANY($1::text[])", list(KINDS))
        got = await conn.fetchrow("SELECT count(DISTINCT symbol) AS companies, count(DISTINCT (symbol, fiscal_year)) AS company_years "
                                  "FROM reported_eps WHERE superseded_at IS NULL AND period_kind = 'year'")
    return {"byKind": kinds, "companiesWithDocuments": held, "companiesWithReportedEps": got["companies"], "companyYears": got["company_years"]}
