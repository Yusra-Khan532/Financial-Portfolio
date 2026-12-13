"""Task #663 (search pipeline S3): every company page's crawler HTML carries the company's own figures, not only the companies whose full report is stored.

The company page's crawler HTML (seo.render_company) reads a compact facts record (seo.company_facts, about 2 KB) built from five stored report sections.
Those sections exist only while a company's full report is stored: the bulk scoring keeps just a score row (Store.save_score_only), and the nightly
prune drops the reports of companies outside the top that nobody opened lately. So, before this, most company pages showed only the name and sector
(7 of 40 sampled on 13 Dec 2026).

Now the facts record is also kept on its own, in table `seo_facts` (migration 245), one row per company and basis:
  * written whenever a company's report is built, full or slim (worker.ingest_one, worker.ingest_rest), so the nightly scoring fills every listed
    company within a few nights and keeps each one at most a week old;
  * written for each company just before the prune drops its report, so a company never loses the figures it had;
  * read by the company page only when the company has no stored report (the stored report stays first: its price follows the market through the day).

The record is built exactly as the page built it before: the same sections, trimmed to what a visitor who is not signed in is sent (redact_section at
ANON's plan), then seo.company_facts. Every figure keeps its own date, so a record from an earlier day says which day it is. No member data is in it.
"""
from __future__ import annotations

import copy
import json
import logging
from typing import Any, Dict, Iterable, List, Optional, Tuple

from . import seo

log = logging.getLogger(__name__)

SECTIONS = ("summary", "financials", "ownership", "peers", "events")   # the stored report sections the company page's crawler HTML reads


def build(sections: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The facts record from a report's sections, as a visitor who is not signed in may see them. `sections` is not changed (copies are trimmed).
    None when the summary is missing."""
    from .auth.entitlements import redact_section
    from .auth.service import ANON
    picked = {k: redact_section(k, copy.deepcopy(sections[k]), ANON.plan) for k in SECTIONS if isinstance(sections.get(k), dict)}
    return seo.company_facts(picked)


def pick(statements: Iterable[str], consolidated: bool) -> Optional[str]:
    """The basis the page shows: the company's own (consolidated when it has consolidated accounts), else whichever is there."""
    got = set(statements)
    want = "consolidated" if consolidated else "standalone"
    return want if want in got else next(iter(sorted(got)), None)


async def stored(conn: Any, symbol: str, consolidated: bool) -> Optional[Dict[str, Any]]:
    """The kept facts record of a company that has no stored report, or None."""
    rows = await conn.fetch("SELECT statement, facts FROM seo_facts WHERE symbol = $1", symbol)
    by = {r["statement"]: r["facts"] for r in rows}
    statement = pick(by, consolidated)
    if statement is None:
        return None
    facts = by[statement]
    return json.loads(facts) if isinstance(facts, (str, bytes)) else facts


UPSERT = ("INSERT INTO seo_facts(symbol, statement, facts, built_at) VALUES ($1, $2, $3::jsonb, now()) "
          "ON CONFLICT (symbol, statement) DO UPDATE SET facts = EXCLUDED.facts, built_at = EXCLUDED.built_at")


async def keep(store: Any, symbol: str, statement: str, sections: Dict[str, Any]) -> bool:
    """Keep a company's facts record after its report was built. Never raises: a failure is logged and the load it follows still counts."""
    try:
        if isinstance(sections.get("peers"), dict) and "items" not in sections["peers"] and sections["peers"].get("symbols"):
            # a slim build has the peers' symbols but not their names (those come from the database when the full report is stored)
            sections = {**sections, "peers": {**sections["peers"], "items": await store.peer_rows(list(sections["peers"]["symbols"]))}}
        facts = build(sections)
        if facts is None:
            return False
        async with store.pool.acquire() as conn:
            await conn.execute(UPSERT, symbol.upper(), statement, json.dumps(facts, ensure_ascii=False, default=str))
        return True
    except Exception:
        log.exception("seo facts not kept for %s", symbol)
        return False


async def keep_before_drop(conn: Any, symbols: List[str], timeout: Optional[float] = None) -> Tuple[int, int]:
    """Keep the facts record of each company whose stored report is about to be dropped (Store.prune), from that report. Runs on the prune's own
    connection, inside its transaction, so the record is written in the same commit that drops the report, or neither happens.
    Returns (kept, without a summary)."""
    rows = await conn.fetch("SELECT symbol, statement, section, body FROM snapshots WHERE symbol = ANY($1::text[]) AND section = ANY($2::text[])",
                            symbols, list(SECTIONS), timeout=timeout)
    reports: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for r in rows:
        reports.setdefault((r["symbol"], r["statement"]), {})[r["section"]] = r["body"]
    kept = missing = 0
    for (symbol, statement), raw in reports.items():
        try:   # one company's unreadable report never holds up the prune: it is logged, and its next build keeps its record
            facts = build({k: json.loads(v if isinstance(v, str) else bytes(v)) for k, v in raw.items()})
        except Exception:
            log.exception("seo facts not kept for %s before its report was dropped", symbol)
            facts = None
        if facts is None:
            missing += 1
            continue
        await conn.execute(UPSERT, symbol, statement, json.dumps(facts, ensure_ascii=False, default=str), timeout=timeout)
        kept += 1
    return kept, missing
