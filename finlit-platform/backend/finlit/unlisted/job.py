"""The `unlisted` job (worker refresh-unlisted; docs/JOBS.md): keeps the unlisted companies and their reported figures current. Weekday nights, light.

Each run, each step on its own (one failing never stops the next):
  1. the editor's register (register.json) and the checked per-industry files (files.py) into unlisted_company; the per-industry files' figures;
  2. every company compared with FinLit's listed universe (store.mark_listed): one listed now is never shown as unlisted;
  3. each built source family, only when it is due on its own publication rhythm (BUILT: AMFI's quarter is checked weekly; TRAI's, GI Council's
     and FADA's monthly releases every 3 days; a family whose last read failed is asked again the next night), none started after --max-minutes;
  4. the families not built yet are recorded with the reason (state not_built), so the Console and the scorecard never count them as covered.

A changed or new figure flags its sub-industry and industry documents (unlisted_flag), as C1 flags a document whose figures moved.
"ok" when every due family read; "partial" when a source did not answer or a family was refused (recorded on its unlisted_source row); "failed"
only when the database fails.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional

from ..world.adapters.base import SourceError
from ..world.adapters.http import Http
from . import files as F
from . import store as S
from .readers import Reading, amfi, fada, gic, sebi, trai

log = logging.getLogger("finlit.unlisted.job")
GAP_S = 2.0
PER_RUN = 10
RETRY_H = 20.0


@dataclass(frozen=True)
class Family:
    name: str
    rhythm: str
    every_days: float


BUILT = (
    Family("amfi", "quarterly: AMFI fills a quarter about a month after it ends; checked weekly (4 small JSON answers)", 7),
    Family("trai", "monthly: TRAI's subscription release, about 6 weeks after the month; checked every 3 days (one list page; the PDF only when new)", 3),
    Family("gic", "monthly: the General Insurance Council's flash report, about 2 weeks after the month; checked every 3 days (one list page; the "
                  "one-page PDF only when new)", 3),
    Family("sebi", "on filing: SEBI's list of draft offer documents checked every 2 days; at most 3 new abridged prospectuses read a run, each "
                   "once", 2),
    Family("fada", "monthly: FADA's vehicle retail release, about a week after the month; checked every 3 days (the home page; the PDF only "
                   "when new)", 3),
)
# The plan's other families (A12 list), each with why it has no reader in this step. Recorded every run as not_built; a later task builds them.
NOT_BUILT = {
    "listed_debt_results": ("quarterly", "results of companies with listed debt only: BSE's API answered HTTP 403 to an automated request (18 Dec "
                            "2026) and NSE refuses the AWS server. Free routes: (1) BSE and NSE through FinLit's relay (its /fetch already allows "
                            "both exchanges); (2) the company's own site, where SEBI's LODR rules make a company with listed debt publish its "
                            "results; (3) the rating agencies' rationales, which quote the latest results (family rating_rationales). Next task"),
    "rbi_bank_tables": ("yearly and quarterly", "RBI's site answered FinLit's user agent with HTTP 418 for robots.txt (18 Dec 2026), so FinLit "
                        "does not read it; DBIE gave no answer. Free routes for bank-wise figures: (1) each bank's own Basel III and quarterly "
                        "disclosures on its own site (family annual_reports); (2) banks with listed debt (family listed_debt_results); "
                        "(3) the rating agencies' rationales"),
    "irdai": ("monthly", "IRDAI's robots.txt asks every automated reader to stay off the whole site (measured 18 Dec 2026), so FinLit never "
              "reads it. Routes: the General Insurance Council's flash report (family gic, read) for non-life insurers; the Life Insurance "
              "Council's new business figures for life insurers (its page loads them by script: to be measured)"),
    "siam": ("monthly", "SIAM's maker-wise detail is sold by subscription; FinLit pays for no data (zero budget), so it is never read. "
             "Route in use: FADA's maker-wise retail release (family fada, read)"),
    "ppac_pngrb": ("monthly", "company-wise fuel and gas tables: sources to be measured (next task)"),
    "cea_grid_india": ("monthly", "company-wise power tables: sources to be measured (next task)"),
    "mca_master": ("yearly", "MCA's site answered HTTP 403 to an automated request (18 Dec 2026) and its search asks for a captcha; FinLit never "
                   "buys MCA documents. Free routes for CIN and status: (1) the per-industry files (A12a), each from the company's own site or "
                   "annual report, where the Companies Act makes every company print its CIN; (2) the company's annual report "
                   "(family annual_reports); (3) the open government data portal's company master data, to be measured"),
    "annual_reports": ("yearly", "each company's own site: one rule set per report layout; next task, after the per-industry files name the sites"),
    "rating_rationales": ("yearly", "CRISIL, ICRA, CARE, India Ratings, Acuite, Infomerics and Brickwork rationales: per-agency parsers (next task)"),
}


def due(fam: Family, row: Optional[Dict[str, Any]], now: datetime, force: bool = False) -> bool:
    if force or row is None or row.get("last_try") is None:
        return True
    gap = timedelta(days=fam.every_days) if row.get("state") in ("ok", "not_due") else timedelta(hours=RETRY_H)
    return now - row["last_try"] >= gap


async def _listed_names(pool) -> Dict[str, str]:
    async with pool.acquire() as conn:
        return {S.norm(r["name"]): r["symbol"] for r in await conn.fetch("SELECT symbol, name FROM companies")}


async def _store(pool, fam: Family, readings: List[Reading]) -> Dict[str, Any]:
    res: Dict[str, Any] = {"periods": [], "stored": 0, "same": 0, "changed": 0, "refused": [], "unmatched": [], "listed": []}
    for rd in readings:
        if rd.cins:
            res["cins"] = res.get("cins", 0) + await S.set_cins(pool, rd.cins)
        r = await S.put_figures(pool, rd.figures)
        for k in ("stored", "same", "changed"):
            res[k] += r[k]
        res["refused"] += r["refused"]
        for doc in dict.fromkeys(d for d, _ in rd.totals):
            t = await S.put_totals(pool, doc, [x for d, x in rd.totals if d == doc])
            res["totals"] = res.get("totals", 0) + t["stored"] + t["changed"]
            res["refused"] += [f"total {w}" for w in t["refused"]]
        res["unmatched"] += [u for u in rd.unmatched if u not in res["unmatched"]]
        res["listed"] += [u for u in rd.listed if u not in res["listed"]]
        res["periods"].append(rd.period)
    head = readings[0]
    notes = [n for n in (head.note, "; ".join(res["refused"][:5])) if n]
    state = "partial" if res["refused"] or any(rd.partial for rd in readings) else "ok"
    companies = len({f.company for rd in readings for f in rd.figures})
    await S.record_family(pool, fam.name, fam.rhythm, state, "; ".join(notes)[:900] or None, ok=True, period=head.period, link=head.link,
                          sha=head.sha, figures=None if head.unchanged else sum(len(rd.figures) for rd in readings),
                          companies=None if head.unchanged else companies, unmatched=None if head.unchanged else res["unmatched"])
    res["state"] = "unchanged" if head.unchanged else state
    return res


async def run(store, max_minutes: float = 5.0, force: bool = False, families: Optional[List[str]] = None,
              http: Optional[Http] = None, clock: Callable[[], float] = time.monotonic) -> Dict[str, Any]:
    pool = store.pool
    start = clock()
    out: Dict[str, Any] = {"status": "ok", "families": {}}
    reg = S.load_register()
    out["register"] = await S.sync_companies(pool, reg["companies"], reg["basis"])
    try:
        out["files"] = await F.load(pool)
    except Exception as e:                      # a bad file never stops the readers
        log.exception("unlisted: per-industry files")
        out["files"] = {"error": str(e)[:200]}
        out["status"] = "partial"
    out["listed_check"] = await S.mark_listed(pool)
    listed = await _listed_names(pool)
    for name, (rhythm, why) in NOT_BUILT.items():
        await S.record_family(pool, name, rhythm, "not_built", why)
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None), gap_s=GAP_S, per_run=PER_RUN)
    now = datetime.now(timezone.utc)
    readers: Dict[str, Callable[[Optional[Dict[str, Any]]], Awaitable[List[Reading]]]] = {
        "amfi": lambda row: amfi.read(http, S.source_names(reg, "amfi"), S.listed_for(reg, "amfi", listed)),
        "gic": lambda row: _one(gic.read(http, S.source_names(reg, "gic"), S.listed_for(reg, "gic", listed),
                                         last_link=None if force else (row or {}).get("last_link"))),
        "sebi": lambda row: _sebi(pool, http, reg, listed),
        "fada": lambda row: _one(fada.read(http, S.source_names(reg, "fada"), S.listed_for(reg, "fada", listed),
                                           last_link=None if force else (row or {}).get("last_link"))),
        "trai": lambda row: _one(trai.read(http, S.source_names(reg, "trai"), S.listed_for(reg, "trai", listed),
                                           last_link=None if force else (row or {}).get("last_link"))),
    }
    try:
        for fam in BUILT:
            if families and fam.name not in families:
                continue
            row = await S.family_state(pool, fam.name)
            if not due(fam, row, now, force):
                out["families"][fam.name] = {"state": "not_due", "last_try": row["last_try"].isoformat() if row and row.get("last_try") else None}
                continue
            if clock() - start > max_minutes * 60:
                out["families"][fam.name] = {"state": "waits for the next run (time limit)"}
                out["status"] = "partial"
                continue
            try:
                readings = await readers[fam.name](row)
            except SourceError as e:
                await S.record_family(pool, fam.name, fam.rhythm, "failed", str(e)[:900])
                out["families"][fam.name] = {"state": "failed", "why": str(e)[:300]}
                out["status"] = "partial"
                continue
            res = await _store(pool, fam, readings)
            out["families"][fam.name] = res
            if res["state"] == "partial":
                out["status"] = "partial"
    finally:
        if own:
            await http.close()
    out["coverage"] = await S.coverage(pool)
    return out


async def _sebi(pool, http, reg, listed) -> List[Reading]:
    async with pool.acquire() as conn:
        known = {r["link"] for r in await conn.fetch("SELECT DISTINCT link FROM unlisted_figure WHERE reader = 'sebi'")}
        known |= set(await conn.fetchval("SELECT seen_links FROM unlisted_source WHERE family = 'sebi'") or [])
    rd = await sebi.read(http, S.source_names(reg, "sebi"), S.listed_for(reg, "sebi", listed), known)
    if rd.seen:
        async with pool.acquire() as conn:
            await conn.execute("INSERT INTO unlisted_source (family, rhythm, seen_links) VALUES ('sebi', 'on filing', $1) ON CONFLICT (family) DO UPDATE "
                               "SET seen_links = (SELECT array_agg(DISTINCT x) FROM unnest(unlisted_source.seen_links || $1) AS x)", rd.seen)
    return [rd]


async def _one(coro: Awaitable[Reading]) -> List[Reading]:
    return [await coro]
