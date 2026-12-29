"""Everything covered (FinLit AI plan A8; the owner, 18 Dec 2026: "data could cover everything in very best way").

Every data family FinLit holds, checked three ways:
  1. can FinLit AI read it? - the tools named here must be in FinLit AI's tool list (ask/tools.BY_NAME, and the world desk's tools); a family with
     no tool is a gap;
  2. is it in a document? - the Learn sections that carry it (template + section key) must be live with text in at least one document, or the
     "What changed" lines of a kind must exist; a family no document carries is a gap;
  3. is it fresh? - each job that fills it must have finished well inside the family's window (job_runs); a job that never ran or ran too long
     ago is a gap.
The member's own data (portfolio, funds, watchlists) is private: it is never put in a shared document, so check 2 is "not applicable by design".
Rows (how much is held) are Postgres's own estimate (pg_class.reltuples): free to read, never a full count of a big table.

The table is shown on the AI scorecard (Console > AI scorecard) and stored once a month by the job `ai-coverage` (ai_coverage_runs), so the
month-to-month change is visible. Each gap becomes its own task on the workspace until none is left. Nothing here writes anywhere else."""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

log = logging.getLogger("finlit.ask.coverage")

PRIVATE = "private"     # the member's own data: never in a shared document


@dataclass(frozen=True)
class Family:
    key: str
    name: str
    tables: Tuple[str, ...]
    tools: Tuple[str, ...]
    jobs: Tuple[str, ...]
    sections: Tuple[Tuple[str, str], ...] = ()          # (template, section key) in the Learn documents
    changes: Tuple[str, ...] = ()                      # doc_change kinds ("What changed" lines)
    fresh_hours: float = 36.0                           # how long after a job's last good run the family still counts as fresh
    doc: str = ""                                       # PRIVATE: no shared document by design
    note: str = ""


FAMILIES: Tuple[Family, ...] = (
    Family("companies", "Companies (profile, statements, ratios)", ("companies", "snapshots"),
           ("get_company_profile", "get_company_card", "get_financials", "get_ratios", "search_stocks"), ("ingest", "listing"),
           sections=(("T1", "cos"),), fresh_hours=8 * 24),
    Family("results", "Quarterly results", ("quarter_light",), ("get_quarter_results", "get_financials"), ("results", "results-light"),
           sections=(("T1", "res"),)),
    Family("filings", "Exchange filings and their documents", ("feed_items", "document_pages", "doc_passages"),
           ("get_news_and_filings", "search_company_filings", "search_documents", "read_company_document"), ("doc-history", "doc-index", "filing-day"),
           changes=("filing",)),
    Family("kpis", "Industry KPIs from filings", ("company_kpis",), ("search_documents",), ("doc-kpis",), sections=(("T1-D", "num"),),
           note="FinLit AI reads a company's KPIs with its document search (ask/passages.py)."),
    Family("articles", "Document articles", ("doc_articles",), ("search_documents",), ("doc-articles",)),
    Family("concalls", "Earnings calls and concall summaries", ("concall_summaries", "earnings_calls"), ("get_earnings_calls",), ("concalls", "earnings-calls"),
           fresh_hours=8 * 24, note="Task #882: get_earnings_calls (ask/concalls.py) reads the calls, their filings and the stored summaries as the member."),
    Family("brief", "Company briefs (the About section)", ("company_briefs",), ("get_company_brief",), ("company-brief",), fresh_hours=8 * 24,
           note="FinLit AI reads the published brief only, each line with its sources (ask/briefs.py, task #883)."),
    Family("shareholding", "Shareholding and ownership", ("ownership_insights",), ("get_shareholding", "screen_shareholding", "get_superinvestors"),
           ("ownership-insights",), sections=(("T1-D", "own"),), fresh_hours=8 * 24),
    Family("deals", "Bulk, block and short-selling deals", ("market_deals",), ("get_bulk_block_deals",), ("deals",)),
    Family("calendar", "Results and IPO calendars", ("calendar_feeds",), ("get_results_calendar",), ("calendars",), sections=(("T1-D", "cal"),)),
    Family("prices", "Prices and candles", ("price_daily", "daily_candles"), ("get_stock_quote", "get_price_history", "get_batch_quotes"),
           ("eod-candles", "candles"), sections=(("T1-D", "px"),)),
    Family("scores", "FinLit Prism and screens", ("prism_reports", "preset_results"), ("get_finlit_prism", "get_finlit_score", "screen_by_finlit_score",
           "screen_stocks"), ("prism", "presets"), fresh_hours=8 * 24),
    Family("sectors", "Sector Pulse, Rotation and breadth", ("industry_breadth_daily", "rotation_set_stocks"),
           ("get_sector_pulse", "get_sector_rotation", "get_sector_history"), ("sectors", "rotation-sets", "breadth"),
           sections=(("T8", "pulse"), ("T8", "rot"), ("T8", "breadth"))),
    Family("flows", "FII and DII flows", ("flows_daily", "fpi_sector_flows"), ("get_fii_dii_flows",), ("flows", "fpi-sectors"), sections=(("T8", "flows"),)),
    Family("indices", "Market indices", ("index_members",), ("get_market_overview",), ("indices",), sections=(("T9", "top"),), fresh_hours=8 * 24),
    Family("economy", "India's economy (MoSPI, RBI)", ("macro_indicators", "macro_points"), ("get_india_economy", "get_market_series"), ("macro",),
           sections=(("T6", "tiles"), ("T2", "glance")), fresh_hours=8 * 24),
    Family("rbi", "RBI policy", ("macro_points",), ("get_india_economy",), ("macro",), sections=(("T3", "hist"),), fresh_hours=8 * 24),
    Family("schemes", "Government schemes and policy", ("gov_schemes", "gov_scheme_releases"), ("get_government_schemes",), ("gov-schemes",),
           sections=(("T1", "pol"),), note="Plan step A6 (task #825): the schemes from official sources, each PIB release linked to its scheme."),
    Family("trade", "Trade policy and tariffs", ("trade_notice",), ("get_trade_policy",), ("trade-policy",), sections=(("T11", "us"),),
           fresh_hours=50, note="Task #884: DGFT's notifications, public notices and trade notices (trade_notice, the nightly trade-policy job, "
                                "get_trade_policy); CBIC's customs notifications refused (its certificate chain does not verify)."),
    Family("orders", "Order books and order wins", (), (), (), sections=(("T12", "wins"), ("T1", "ob")), note="A Learn hub only: no store or tool yet."),
    Family("world", "World updates (Global Desk)", ("news_stories", "world_briefs", "world_quotes_daily"),
           ("get_world_stories", "get_world_story", "get_world_driver", "get_world_brief", "get_global_links"), ("world-cluster", "world-brief", "world-markets"),
           note="Plan step A7 puts the desk's stories into the Learn documents."),
    Family("commodities", "Commodities", ("commodity_daily",), ("get_market_series",), ("commodity-history",)),
    Family("funds", "Mutual funds", ("mf_schemes", "mf_history", "mf_holdings"), ("search_funds", "get_fund_details"), ("mf", "portfolios", "score-mf")),
    Family("etfs", "ETFs", ("etf_funds", "etf_history"), ("list_etfs", "get_etf"), ("etf",)),
    Family("ipos", "IPOs", ("ipos", "ipo_gmp"), ("get_ipo_calendar",), ("ipo-gmp", "ipo-prices")),
    Family("member", "The member's own data (portfolio, funds, watchlists, past FinLit AI questions)", ("user_companies", "mf_holding_lots", "ai_question_memory"),
           ("get_my_portfolio", "get_my_funds", "get_my_watchlists", "get_my_past_chats"), (), doc=PRIVATE,
           note="Private: never in a shared document; changed by the member, not by a job."),
)

YES, NO, NA = "yes", "no", "n/a"


def tool_names() -> set:
    from . import tools as T, world as W
    return set(T.BY_NAME) | {t.name for t in W.TOOLS}


def check_family(f: Family, tools: Iterable[str], docs: Mapping[Tuple[str, str], int], changes: Mapping[str, int],
                 runs: Mapping[str, Optional[datetime]], rows: Mapping[str, Optional[int]], now: datetime) -> Dict[str, Any]:
    """One family's three checks and its gaps. Pure: tested."""
    have = set(tools)
    missing_tools = [t for t in f.tools if t not in have]
    read = YES if f.tools and not missing_tools else NO
    if f.doc == PRIVATE:
        in_doc, n_docs = NA, None
    else:
        n_docs = sum(docs.get(s, 0) for s in f.sections) + sum(changes.get(k, 0) for k in f.changes)
        in_doc = YES if n_docs else NO
    stale, never = [], []
    for j in f.jobs:
        at = runs.get(j)
        if at is None:
            never.append(j)
        elif now - at > timedelta(hours=f.fresh_hours):
            stale.append(j)
    fresh = NA if not f.jobs and f.doc == PRIVATE else (YES if f.jobs and not stale and not never else NO)
    newest = max((runs[j] for j in f.jobs if runs.get(j)), default=None)
    gaps: List[str] = []
    if not f.tools:
        gaps.append("FinLit AI has no tool that reads it.")
    elif missing_tools:
        gaps.append("Tools missing from FinLit AI: " + ", ".join(missing_tools) + ".")
    if in_doc == NO:
        gaps.append("No Learn document carries it" + (" (sections " + ", ".join(f"{t}/{k}" for t, k in f.sections) + " are empty or not live)." if f.sections else "."))
    if not f.jobs and f.doc != PRIVATE:
        gaps.append("No job keeps it up to date.")
    if never:
        gaps.append("Never finished a run: " + ", ".join(never) + ".")
    if stale:
        gaps.append(f"Older than {fmt_hours(f.fresh_hours)}: " + ", ".join(stale) + ".")
    held = [rows.get(t) for t in f.tables]
    return {"key": f.key, "name": f.name, "read": read, "inDoc": in_doc, "fresh": fresh, "tools": list(f.tools), "jobs": list(f.jobs),
            "docs": n_docs, "lastRun": newest.isoformat(timespec="minutes") if newest else None, "freshWindow": fmt_hours(f.fresh_hours),
            "rows": sum(r for r in held if r) if any(r is not None for r in held) else None, "tables": list(f.tables), "gaps": gaps, "note": f.note,
            "covered": not gaps}


def fmt_hours(h: float) -> str:
    return f"{round(h / 24)} days" if h >= 48 else f"{round(h)} h"


def summary(rows: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    n = len(rows)
    return {"families": n, "covered": sum(1 for r in rows if r["covered"]), "gaps": sum(len(r["gaps"]) for r in rows),
            "read": sum(1 for r in rows if r["read"] == YES), "inDoc": sum(1 for r in rows if r["inDoc"] == YES),
            "fresh": sum(1 for r in rows if r["fresh"] == YES)}


async def _docs(conn) -> Dict[Tuple[str, str], int]:
    out = await conn.fetch("SELECT d.template, s.section_key, count(DISTINCT d.doc_id) AS n FROM doc d JOIN doc_section s USING (doc_id) "
                           "WHERE d.status = 'live' AND (length(s.body_html) > 0 OR length(s.answer_line) > 0) GROUP BY 1, 2")
    return {(r["template"], r["section_key"]): int(r["n"]) for r in out}


async def _changes(conn, kinds: Sequence[str]) -> Dict[str, int]:
    out = await conn.fetch("SELECT kind, count(*) AS n FROM doc_change WHERE kind = ANY($1::text[]) AND NOT held GROUP BY kind", list(kinds))
    return {r["kind"]: int(r["n"]) for r in out}


async def _runs(conn, jobs: Sequence[str]) -> Dict[str, Optional[datetime]]:
    out = await conn.fetch("SELECT job, max(finished_at) AS at FROM job_runs WHERE job = ANY($1::text[]) AND status = 'ok' GROUP BY job", list(jobs))
    return {r["job"]: r["at"] for r in out}


async def _rows(conn, tables: Sequence[str]) -> Dict[str, Optional[int]]:
    out = await conn.fetch("SELECT c.relname, c.reltuples::bigint AS n FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                           "WHERE n.nspname = current_schema() AND c.relkind IN ('r', 'p') AND c.relname = ANY($1::text[])", list(tables))
    return {r["relname"]: max(int(r["n"]), 0) for r in out}


async def build(conn, now: Optional[datetime] = None, families: Sequence[Family] = FAMILIES) -> Dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    jobs = sorted({j for f in families for j in f.jobs})
    kinds = sorted({k for f in families for k in f.changes})
    tables = sorted({t for f in families for t in f.tables})
    docs, changes, runs, rows = await _docs(conn), await _changes(conn, kinds), await _runs(conn, jobs), await _rows(conn, tables)
    have = tool_names()
    out = [check_family(f, have, docs, changes, runs, rows, now) for f in families]
    return {"families": out, "summary": summary(out), "builtAt": now.isoformat(timespec="seconds"), "plan": "docs/finlit-ai/PLAN.md A8"}


def scorecard_row(table: Dict[str, Any]) -> Dict[str, Any]:
    """The scorecard's tenth row: how many data families pass all three checks. Pure: tested."""
    from .scorecard import row
    s = table["summary"]
    gaps = [f"{r['name']}: {' '.join(r['gaps'])}" for r in table["families"] if r["gaps"]]
    lines = [f"Data families FinLit holds: {s['families']}. FinLit AI reads {s['read']}, a Learn document carries {s['inDoc']}, "
             f"{s['fresh']} are fresh.", *gaps[:12], *([f"And {len(gaps) - 12} more in the table below."] if len(gaps) > 12 else [])]
    status = "met" if s["covered"] == s["families"] else "short"
    return row("families", status, f"{s['covered']} of {s['families']} data families fully covered", lines, table["builtAt"][:10],
               "The jobs registry, FinLit AI's tools and the Learn documents (ask/coverage.py)", {"table": table["families"], "summary": s})


async def run(store, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The monthly job: store the table (ai_coverage_runs) so the change from month to month is visible. One row a run; nothing is deleted."""
    async with store.pool.acquire() as conn:
        table = await build(conn, now)
        await conn.execute("INSERT INTO ai_coverage_runs (built_at, summary, families) VALUES ($1, $2::jsonb, $3::jsonb)",
                           datetime.fromisoformat(table["builtAt"]), json.dumps(table["summary"]), json.dumps(table["families"], default=str))
    return {"status": "ok", **table["summary"]}


async def previous(conn) -> Optional[Dict[str, Any]]:
    r = await conn.fetchrow("SELECT built_at, summary FROM ai_coverage_runs ORDER BY built_at DESC LIMIT 1")
    if not r:
        return None
    s = r["summary"]
    return {"builtAt": r["built_at"].isoformat(timespec="minutes"), **(json.loads(s) if isinstance(s, str) else s)}
