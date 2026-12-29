"""Task #923 step 4: the quarters read from results filings, kept and merged into the financials section (docs/finlit-ai/RESULTS-READER.md).

- plan(): what one filing's reading keeps (pure): per basis and quarter, the row in FinEdge's field names, its role (current: the filing's own
  quarter; comparative: an earlier quarter printed beside it) and, for a quarter the stored provider copy already holds, the fields the filing's
  own column gives differently (overrides, each also a change logged). EPS is never an override: the company's reported EPS is shown beside the
  provider's by task #896 (the store divides the same profit by its own share count, see the proof).
- keep(): the rows into filing_statement_rows (migration 333): never updated in place; a current reading is never replaced by a comparative one.
  An SME filing's half years are kept as statement pl_halfyear (migration 342), never pl_quarterly, so the quarterly merge never takes one.
- merge() (pure) and supplement(): at every build of a company's report (worker._build_sections), a quarter the provider copy lacks is filled
  whole from the filing; a quarter it holds changes only in its logged overrides. The summary's dataQuality.filingQuarters names them.
- run(): the job `results-reader`: the kept results filings not read by this reader version, newest first, a few at a time, one filing's pages in
  memory at a time; database only, no network, no model.
"""
from __future__ import annotations

import json
import logging
import re
import resource
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .. import finedge_end as FE, share_classes
from ..kpireg import bank_pl as BPL
from ..kpireg import insurer_pl as IPL
from ..kpireg import nbfc_pl as NPL
from ..normalize.statements import TOTAL_ONLY
from . import bs as BS
from . import cf as CF
from . import pl as PL
from . import proof

log = logging.getLogger("finlit.resultsread")

JOB = "results-reader"
# the version a document is read by: the three readers together, so a new version of any one reads the kept filings again
JOB_READER = f"{PL.READER}+{BS.READER}+{CF.READER}"
KIND = "Results filing"
STATEMENT = "pl_quarterly"
HALF_STATEMENT = "pl_halfyear"        # an SME filing's H1 / H2 columns (migration 342); never read as a quarter
# task #923 step 1b (A13): a bank's and a lender's results filing print RBI's bank format or Schedule III Division III, not the
# Division II statement pl.read reads, so their profit and loss is read by kpireg/bank_pl.py and kpireg/nbfc_pl.py (the same table shape).
# Their documents carry their own reader version, so a lender reader's new version reads only the lenders' filings again.
JOB_READER_BANK = f"{JOB_READER}+{BPL.READER}"
JOB_READER_NBFC = f"{JOB_READER}+{NPL.READER}"
# an insurer's results filing prints IRDAI's life or general insurer format (kpireg/insurer_pl.py). Its version is written into the query as a
# constant (letters, digits, "-", "+" and "." only, checked below), so the query keeps its five parameters and every caller stays as it is.
JOB_READER_INS = f"{JOB_READER}+{IPL.READER}"
if not re.fullmatch(r"[A-Za-z0-9.+-]+", JOB_READER_INS):
    raise ValueError(f"reader version not safe as a query constant: {JOB_READER_INS!r}")
PENDING = ("FROM document_pages d LEFT JOIN filing_statement_reads r ON r.link = d.link "
           "LEFT JOIN company_classification c ON c.symbol = d.symbol "
           "WHERE d.kind = $1 AND (r.link IS NULL OR r.reader IS DISTINCT FROM "
           "(CASE c.industry WHEN 'Banks' THEN $4 WHEN 'Finance' THEN $5 "
           f"WHEN 'Insurance' THEN '{JOB_READER_INS}' ELSE $2 END))")   # $3: the batch size (LIMIT)


def reader_for(industry: Optional[str]) -> str:
    """The reader version a company's results filing is read by, from its NSE industry. Pure."""
    return {"Banks": JOB_READER_BANK, "Finance": JOB_READER_NBFC, "Insurance": JOB_READER_INS}.get(industry or "", JOB_READER)


def tables_for(industry: Optional[str], pages: Sequence[Any], filed: Optional[date] = None) -> List[Dict[str, Any]]:
    """The profit and loss tables of one filing: a bank's by the bank format, a lender's by Division III, any other's by pl.read. A Finance
    company whose filing holds no Division III table (a holding company that files Division II) is read by pl.read; an insurer's by IRDAI's
    formats, and an Insurance company without them by pl.read. Pure."""
    if industry == "Banks":
        return BPL.bank_tables(pages, filed=filed) or PL.read(pages)
    if industry == "Finance":
        return NPL.nbfc_tables(pages, filed=filed) or PL.read(pages)
    if industry == "Insurance":
        return IPL.insurer_tables(pages, filed=filed) or PL.read(pages)     # a broker or a claims administrator files Division II
    return PL.read(pages)
# the fields behind each line of the quarterly table that an override may change (never EPS; never a line worked out from others)
OVERRIDABLE = {"revenue": ("revenueFromOperations",), "other_income": ("otherIncome",), "total_income": ("income",), "expenses": ("expenses",),
               "finance_costs": ("financeCosts",), "depreciation": ("depreciationAndAmortisation",),
               "exceptional_items": ("exceptionalItemsBeforeTax",), "profit_before_tax": ("profitBeforeTax",), "tax": ("taxExpense",),
               "net_profit": ("profitOrLossAttributableToOwners", "profitLossForPeriod")}


def _end(iso: str) -> date:
    return date.fromisoformat(iso)


def _half_table(tab: Dict[str, Any]) -> bool:
    """A half-year table (an SME filing, pl.half_columns): its first column is a half year. A quarterly filing's six-month column (kind H1
    after three quarters) is not one. Pure."""
    cols = tab.get("columns") or []
    return bool(cols) and cols[0].get("kind") in ("H1", "H2")


def plan(tables: Sequence[Dict[str, Any]], sections: Dict[str, Optional[Dict[str, Any]]]) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    """(rows, changes) from one filing's tables (pl.read) against the stored financials sections by basis ({"consolidated": section or None,
    ...}). Pure."""
    rows: List[Dict[str, Any]] = []
    changes: List[Dict[str, Any]] = []
    for tab in tables:
        basis = tab["basis"]
        sec = sections.get(basis)
        stored: Dict[str, Dict[str, Optional[float]]] = {}
        blanked: Dict[str, str] = {}
        if sec and proof.stored_table(sec)[0] == basis:
            _b, stored, blanked = proof.stored_table(sec)
        half = _half_table(tab)
        for j, col in enumerate(tab.get("columns") or []):
            if half and col.get("kind") in ("H1", "H2") and col.get("row"):
                # an SME filing's half years: kept as they are, with no override of a provider quarter (there is none to compare)
                rows.append({"statement": HALF_STATEMENT, "basis": basis, "period_end": _end(col["periodEnd"]), "row": dict(col["row"]),
                             "overrides": [], "role": "current" if j == 0 else "comparative", "page": tab.get("page")})
                continue
            if col.get("kind") != "Q" or not col.get("row"):
                continue
            row = dict(col["row"])
            role = "current" if j == 0 else "comparative"
            overrides: List[str] = []
            held = stored.get(col["periodEnd"])
            if role == "current" and col["periodEnd"] in blanked:
                # a quarter the store shows blank because its figures copy another quarter's (#907): the filing's own column replaces the
                # copied row whole ("*"), logged with the reason
                overrides = ["*"]
                changes.append({"basis": basis, "period_end": _end(col["periodEnd"]), "field": "*", "stored": None,
                                "filing": row.get("revenueFromOperations") or row.get("income") or 0.0})
            elif held is not None and role == "current":
                ours = proof.our_table([dict(row, period_end=int(col["periodEnd"].replace("-", "")))]).get(col["periodEnd"], {})
                for key, fields in OVERRIDABLE.items():
                    have = [f for f in fields if f in row]
                    o, s = ours.get(key), held.get(key)
                    if not have or o is None or s is None or proof.same(key, o, s):
                        continue
                    if key == "net_profit":
                        have = have[:1]          # the line the site's net profit reads: owners' share first
                    overrides.extend(have)
                    changes.append({"basis": basis, "period_end": _end(col["periodEnd"]), "field": have[0], "stored": s, "filing": o})
            rows.append({"statement": STATEMENT, "basis": basis, "period_end": _end(col["periodEnd"]), "row": row, "overrides": overrides, "role": role,
                         "page": tab.get("page")})
    return rows, changes


SAME_CR = 0.02     # crore: two figures of two decimals


def same_quarter(second: Dict[str, Any], filing: Dict[str, Any]) -> bool:
    """Is the filing's quarter the one the second source gives? Its total income and its net profit equal (for the owners, or the whole profit), and it
    states a revenue from operations. Pure."""
    def f(row: Dict[str, Any], *keys: str) -> List[float]:
        return [float(row[k]) / 1e7 for k in keys if isinstance(row.get(k), (int, float)) and not isinstance(row.get(k), bool)]

    def near(xs: List[float], ys: List[float]) -> bool:
        return any(abs(x - y) <= SAME_CR + 1e-9 for x in xs for y in ys)
    return (bool(f(filing, "revenueFromOperations")) and near(f(second, "income"), f(filing, "income"))
            and near(f(second, "profitLossForPeriod"), f(filing, "profitOrLossAttributableToOwners", "profitLossForPeriod")))


def merge(provider_rows: Sequence[Dict[str, Any]], filing_rows: Sequence[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, List[str]]]:
    """The provider's quarterly rows with the filing rows merged (pure): a quarter the provider lacks is added whole; a quarter it has changes
    only in the filing row's overrides. Returns (rows, {"filled": [period ends], "changed": [period end: fields]})."""
    out = [dict(r) for r in provider_rows]
    at = {str(r.get("period_end"))[:10].replace("-", ""): r for r in out}
    done: Dict[str, List[str]] = {"filled": [], "changed": []}
    for fr in filing_rows:
        pe = fr["period_end"].strftime("%Y%m%d")
        cur = at.get(pe)
        if cur is None:
            new = dict(fr["row"])
            new["period_end"] = int(pe)
            out.append(new)
            at[pe] = new
            done["filled"].append(fr["period_end"].isoformat())
        elif cur.get(TOTAL_ONLY):
            # task #944: the second source's quarter states total income only. The filing's own quarter takes its place whole when it is proved to be
            # the same one: total income and net profit both equal, and its revenue is there. Otherwise the quarter stays as it is.
            if same_quarter(cur, fr["row"]):
                cur.clear()
                cur.update(fr["row"])
                cur["period_end"] = int(pe)
                done["changed"].append(f"{fr['period_end'].isoformat()}: the whole quarter (the second source gave total income only)"
                                       + (f", {fr['link']}" if fr.get("link") else ""))
        elif fr.get("overrides") == ["*"]:
            cur.clear()
            cur.update(fr["row"])
            cur["period_end"] = int(pe)
            done["changed"].append(f"{fr['period_end'].isoformat()}: the whole quarter (the copy replaced)")
        elif fr.get("overrides"):
            for f in fr["overrides"]:
                if f in fr["row"]:
                    cur[f] = fr["row"][f]
            done["changed"].append(f"{fr['period_end'].isoformat()}: {', '.join(fr['overrides'])}")
    out.sort(key=lambda r: str(r.get("period_end")))
    return out, done


async def rows_for(conn: Any, symbol: str, basis: str) -> List[Dict[str, Any]]:
    got = await conn.fetch("SELECT period_end, row, overrides, source_link FROM filing_statement_rows WHERE symbol = $1 AND basis = $2 AND statement = $3 "
                           "AND superseded_at IS NULL ORDER BY period_end", symbol, basis, STATEMENT)
    return [{"period_end": r["period_end"], "row": json.loads(r["row"]) if isinstance(r["row"], str) else dict(r["row"]),
             "overrides": list(r["overrides"] or []), "link": r["source_link"]} for r in got]


IST = timezone(timedelta(hours=5, minutes=30))
# FinEdge's last day (task #923): after it, a quarter not read from a filing is the provider's copy as of then. Read from finlit/finedge_end.py, the
# one place that says when the access ends (it moved from 26 Dec 2026 to 22 Jan 2027, provisional), so the mark moves with it
PROVIDER_ENDED = FE.LAST_DAY
PROVIDER_NOTE = f"provider figures as of {FE.LAST_DAY_TEXT}"


def provider_mark(provider_rows: Sequence[Dict[str, Any]], done: Dict[str, Any], today: date) -> Dict[str, Any]:
    """The honest label for the quarters still from the provider once its feed has ended (the coordinator's floor, 22 Dec 2026): every quarter
    of the provider's copy a filing did not fill or replace whole, named with the date the copy stops. Before the end: nothing. Pure."""
    if today <= PROVIDER_ENDED:
        return {}
    from_filing = {e for e in done.get("filled") or []} | {c.split(":")[0] for c in done.get("changed") or [] if "whole quarter" in c}
    ends = sorted({_iso(r.get("period_end")) for r in provider_rows if r.get("period_end") is not None} - from_filing - {""})
    return {"providerAsOf": PROVIDER_ENDED.isoformat(), "providerNote": PROVIDER_NOTE, "providerQuarters": ends} if ends else {}


def _iso(v: Any) -> str:
    t = str(v or "").replace("-", "")[:8]
    return f"{t[:4]}-{t[4:6]}-{t[6:8]}" if len(t) == 8 and t.isdigit() else ""


async def supplement(store: Any, symbol: str, bundle: Dict[str, Any], today: Optional[date] = None) -> None:
    """At a report build: the company's filing quarters merged into the bundle's quarterly profit and loss, and the quarters still from the
    provider marked once its feed has ended (never raises)."""
    try:
        today = today or datetime.now(IST).date()
        basis = bundle.get("statement") or "consolidated"
        part = bundle.get(STATEMENT)
        provider = list(part.get("financials") or []) if isinstance(part, dict) else []
        async with store.pool.acquire() as conn:
            for sym in share_classes.same_company(symbol):       # task #956: a company with two share classes may have filed under either
                frows = await rows_for(conn, sym, basis)
                if frows:
                    break
        merged, done = merge(provider, frows) if frows else (provider, {"filled": [], "changed": []})
        mark = provider_mark(provider, done, today)
        if mark:
            bundle["_filing"] = dict(done, **mark)
        if not done["filled"] and not done["changed"]:
            return
        bundle[STATEMENT] = dict(part or {}, financials=merged) if isinstance(part, dict) else {"financials": merged}
        if (bundle.get("errors") or {}).get(STATEMENT):
            bundle["errors"] = {k: v for k, v in bundle["errors"].items() if k != STATEMENT}
        bundle["_filing"] = dict(done, **mark)
    except Exception:
        log.exception("filing quarters not merged for %s", symbol)


async def keep(conn: Any, symbol: str, link: str, filed: Optional[date], rows: Sequence[Dict[str, Any]],
               changes: Sequence[Dict[str, Any]]) -> int:
    """Store one filing's rows: an unchanged held row stays; a changed one supersedes the held row; a held current row is never replaced by a
    comparative one, nor a comparative one by an older filing's. Every change against the provider copy is logged once. Returns rows added."""
    added = 0
    for r in rows:
        statement = r.get("statement") or STATEMENT
        held = await conn.fetchrow("SELECT id, row, overrides, role, filed FROM filing_statement_rows WHERE symbol = $1 AND basis = $2 "
                                   "AND statement = $3 AND period_end = $4 AND superseded_at IS NULL", symbol, r["basis"], statement, r["period_end"])
        if held is not None:
            hrow = json.loads(held["row"]) if isinstance(held["row"], str) else dict(held["row"])
            if hrow == r["row"]:
                # the same figures: the overrides only grow (a section built after the merge shows the filing's figure, so a re-read finds no
                # difference there; dropping the override would flip the figure back at the next build)
                grown = list(held["overrides"] or []) + [f for f in r["overrides"] if f not in (held["overrides"] or [])]
                if grown == list(held["overrides"] or []):
                    continue
                r = dict(r, overrides=grown)
            if held["role"] == "current" and r["role"] == "comparative":
                continue
            if held["role"] == r["role"] == "comparative" and held["filed"] and filed and filed < held["filed"]:
                continue
            await conn.execute("UPDATE filing_statement_rows SET superseded_at = now() WHERE id = $1", held["id"])
        await conn.execute(
            "INSERT INTO filing_statement_rows (symbol, basis, statement, period_end, row, overrides, role, source_link, filed, page, reader) "
            "VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7, $8, $9, $10, $11)",
            symbol, r["basis"], statement, r["period_end"], json.dumps(r["row"]), list(r["overrides"]), r["role"], link, filed, r.get("page"),
            PL.READER)
        added += 1
    for c in changes:
        await conn.execute(
            "INSERT INTO filing_statement_changes (symbol, basis, statement, period_end, field, stored, filing, source_link, reader) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9) ON CONFLICT DO NOTHING",
            symbol, c["basis"], STATEMENT, c["period_end"], c["field"], c["stored"], c["filing"], link, PL.READER)
    return added


def _not_read(tables: Sequence[Dict[str, Any]]) -> Dict[str, int]:
    why: Dict[str, int] = {}
    for t in tables:
        for d in t.get("dropped") or []:
            k = d.get("reason", "")[:120]
            why[k] = why.get(k, 0) + 1
    return why


async def _sections(store: Any, symbol: str) -> Dict[str, Optional[Dict[str, Any]]]:
    out: Dict[str, Optional[Dict[str, Any]]] = {}
    for basis in ("consolidated", "standalone"):
        hit = await store.get_section(symbol, basis, "financials")
        try:
            out[basis] = json.loads(bytes(hit[0])) if hit else None
        except ValueError:
            out[basis] = None
    return out


async def has_work(store: Any) -> bool:
    async with store.pool.acquire() as conn:
        return bool(await conn.fetchval(f"SELECT EXISTS (SELECT 1 {PENDING} LIMIT $3)", KIND, JOB_READER, 1,   # nosec B608 - a constant fragment
                                        JOB_READER_BANK, JOB_READER_NBFC))


async def run(store: Any, max_minutes: float = 8.0, limit: int = 120, batch: int = 10) -> Dict[str, Any]:
    """Read the kept results filings not read by this reader version, newest first, `batch` at a time, until `limit` or the time budget.
    Resumable: a document read is recorded and not read again by the same reader version."""
    started = time.monotonic()
    from . import statements as YS           # here, not at the top: statements imports this module
    res: Dict[str, Any] = {"status": "ok", "reader": JOB_READER, "yearRows": 0, "read": 0, "withRows": 0, "noTable": 0, "none": 0, "rows": 0, "added": 0,
                           "changes": 0, "kept": 0, "dropped": 0, "failed": 0, "companies": 0}
    dropped_why: Dict[str, int] = {}
    touched: set = set()
    done = 0
    while done < limit:
        if time.monotonic() - started > max_minutes * 60:
            res["status"] = "partial (time)"
            break
        async with store.pool.acquire() as conn:
            todo = await conn.fetch(f"SELECT d.link, d.symbol, d.filed, c.industry {PENDING} "   # nosec B608 - a constant fragment
                                    "ORDER BY d.filed DESC NULLS LAST, d.link LIMIT $3", KIND, JOB_READER, min(batch, limit - done),
                                    JOB_READER_BANK, JOB_READER_NBFC)
        if not todo:
            break
        for t in todo:
            done += 1
            res["read"] += 1
            sym = (t["symbol"] or "").upper()
            status, kept, dropped, why = "none", 0, 0, {}
            try:
                async with store.pool.acquire() as conn:
                    pages = await conn.fetchval("SELECT pages FROM document_pages WHERE link = $1", t["link"])
                if isinstance(pages, str):
                    pages = json.loads(pages)
                tables = tables_for(t.get("industry"), pages or [], t.get("filed"))
                bst, cft = BS.read(pages or []), CF.read(pages or [])
                pages = None
                kept = sum(x["counts"]["kept"] for x in tables + bst + cft)
                dropped = sum(x["counts"]["dropped"] for x in tables + bst + cft)
                why = _not_read(tables + bst + cft)
                if not tables:
                    res["noTable"] += 1        # no profit and loss table found in the filing's text (a layout not read yet, or a scan)
                for k, n in why.items():
                    dropped_why[k] = dropped_why.get(k, 0) + n
                rows, changes = plan(tables, await _sections(store, sym)) if tables and sym else ([], [])
                yrows = YS.plan(bst, cft) if sym else []
                if yrows:
                    async with store.pool.acquire() as conn:
                        async with conn.transaction():
                            res["yearRows"] += await YS.keep(conn, sym, t["link"], t["filed"], yrows)
                    status = "ok"
                    touched.add(sym)
                if rows:
                    async with store.pool.acquire() as conn:
                        async with conn.transaction():
                            added = await keep(conn, sym, t["link"], t["filed"], rows, changes)
                    status = "ok"
                    res["withRows"] += 1
                    res["rows"] += len(rows)
                    res["added"] += added
                    res["changes"] += len(changes)
                    touched.add(sym)
            except Exception as e:      # one filing's fault is recorded and never ends the run
                status = "failed"
                why = {f"{type(e).__name__}: {str(e)[:160]}": 1}
                res["failed"] += 1
                log.exception("results reader failed on %s", t["link"])
            if status == "none":
                res["none"] += 1
            res["kept"] += kept
            res["dropped"] += dropped
            async with store.pool.acquire() as conn:
                await conn.execute(
                    "INSERT INTO filing_statement_reads (link, symbol, reader, status, kept, dropped, not_read, read_at) "
                    "VALUES ($1, $2, $3, $4, $5, $6, $7::jsonb, now()) ON CONFLICT (link) DO UPDATE SET symbol = EXCLUDED.symbol, "
                    "reader = EXCLUDED.reader, status = EXCLUDED.status, kept = EXCLUDED.kept, dropped = EXCLUDED.dropped, "
                    "not_read = EXCLUDED.not_read, read_at = now()", t["link"], sym, reader_for(t.get("industry")), status, kept, dropped, json.dumps(why))
    res["companies"] = len(touched)
    res["touched"] = sorted(touched)[:200]
    # the reasons figures were dropped in this run, the most frequent first: fixed wording from the readers, counts only (no company, no figure)
    res["droppedWhy"] = [{"reason": k, "n": n} for k, n in sorted(dropped_why.items(), key=lambda kv: (-kv[1], kv[0]))[:WHY_TOP]]
    res.update(await progress(store))
    res["peakMb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


WHY_TOP = 8
PROGRESS_FIELDS = ("at", "status", "reader", "read", "withRows", "noTable", "none", "failed", "kept", "dropped", "rows", "added", "changes", "yearRows",
                   "companies", "seconds", "peakMb", "filings", "readOnVersion", "toRead", "droppedWhy")


async def progress(store: Any) -> Dict[str, Optional[int]]:
    """How far the current reader versions have got through the kept results filings: filings (all kept), readOnVersion and toRead. Counts only;
    never raises (None when the database could not be read), so a run's result is recorded even then."""
    try:
        async with store.pool.acquire() as conn:
            filings = await conn.fetchval("SELECT count(*) FROM document_pages WHERE kind = $1", KIND)
            to_read = await conn.fetchval(f"SELECT count(*) FROM (SELECT 1 {PENDING} LIMIT $3) x", KIND, JOB_READER, PROGRESS_CAP,   # nosec B608 - a constant fragment
                                          JOB_READER_BANK, JOB_READER_NBFC)
    except Exception:
        log.warning("results reader progress not counted", exc_info=True)
        return {"filings": None, "readOnVersion": None, "toRead": None}
    return {"filings": int(filings), "readOnVersion": int(filings) - int(to_read), "toRead": int(to_read)}


PROGRESS_CAP = 10_000_000       # the LIMIT the shared PENDING fragment needs as $3; far above any number of kept filings


def public_progress(last: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The last run's record (mf_meta "run:results-reader", written by worker.record_run) as the public job status shows it: numbers and the readers'
    fixed wording only, never the companies a run touched. Pure."""
    if not last:
        return {"at": None, "note": "the results reader has not recorded a run yet"}
    out = {k: last.get(k) for k in PROGRESS_FIELDS if k in last}
    out["note"] = ("the last run of the job results-reader (task #923): read = filings read in that run; withRows = filings that gave quarterly rows; "
                   "noTable = filings with no profit and loss table found; readOnVersion and toRead = all kept results filings, read or not yet read by "
                   "the current reader versions")
    return out
