"""The `unlisted` job (worker refresh-unlisted; docs/JOBS.md): keeps the unlisted companies and their reported figures current. Weekday nights, light.

Each run, each step on its own (one failing never stops the next):
  1. the editor's register (register.json) and the checked per-industry files (files.py) into unlisted_company; the per-industry files' figures;
  2. every company compared with FinLit's listed universe (store.mark_listed): one listed now is never shown as unlisted;
  3. each built source family, only when it is due on its own publication rhythm (FAMILIES: AMFI's quarter is checked weekly, TRAI's monthly
     release every 3 days; a family whose last read failed is asked again the next night), at most one family started after --max-minutes;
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
from .readers import Reading, amfi, trai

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
)
# The plan's other families (A12 list), each with why it has no reader in this step. Recorded every run as not_built; a later task builds them.
NOT_BUILT = {
    "listed_debt_results": ("quarterly", "results of companies with listed debt only: BSE's API refused an automated request (HTTP 403, 18 Dec 2026) and NSE "
                            "refuses the AWS server; needs the relay's /fetch with per-company result parsing (follow-up task)"),
    "offer_documents": ("on filing", "SEBI lists DRHP and RHP filings, but each offer document is a 300 to 600 page PDF whose financial tables need "
                        "per-layout rules to quote reliably (follow-up task)"),
    "rbi_bank_tables": ("yearly and quarterly", "RBI's bank-wise tables (Statistical Tables Relating to Banks) are yearly workbooks; DBIE gave no answer "
                        "from a test machine (18 Dec 2026); follow-up task"),
    "irdai": ("monthly", "IRDAI's insurer-wise monthly premium workbooks: layout to be measured over several months before figures are stored "
              "(follow-up task)"),
    "siam": ("monthly", "SIAM's maker-wise detail is sold by subscription; FinLit pays for no data (zero budget), so it is never read"),
    "fada": ("monthly", "FADA's monthly retail release gives maker-wise registrations in PDF tables; parser and checks to be built (follow-up task)"),
    "ppac_pngrb": ("monthly", "company-wise fuel and gas tables: sources to be measured (follow-up task)"),
    "cea_grid_india": ("monthly", "company-wise power tables: sources to be measured (follow-up task)"),
    "mca_master": ("yearly", "MCA's master data answered HTTP 403 to an automated request (18 Dec 2026) and its search asks for a captcha; FinLit never "
                   "buys MCA documents; CINs come from the per-industry files until a free route is found"),
    "annual_reports": ("yearly", "each company's own site: one rule set per report layout; follow-up task after the per-industry files name the sites"),
    "rating_rationales": ("yearly", "CRISIL, ICRA, CARE, India Ratings, Acuité, Infomerics and Brickwork rationales: per-agency parsers (follow-up task)"),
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
        r = await S.put_figures(pool, rd.figures)
        for k in ("stored", "same", "changed"):
            res[k] += r[k]
        res["refused"] += r["refused"]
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


async def _one(coro: Awaitable[Reading]) -> List[Reading]:
    return [await coro]
