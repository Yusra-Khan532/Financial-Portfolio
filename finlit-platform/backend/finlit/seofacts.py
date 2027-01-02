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

22 Dec 2026: 32 of 40 sampled pages had figures. The rest were companies last scored before this table existed: the nightly scoring reaches a few dozen
companies a run, biggest first, so the smallest ones wait. Their figures are already in the `scores` row the screener lists, so a company with neither
a report nor a kept record now shows those (from_score), each with the day it was worked out, and a page still without figures says why (why_none).

The record is built exactly as the page built it before: the same sections, trimmed to what a visitor who is not signed in is sent (redact_section at
ANON's plan), then seo.company_facts. Every figure keeps its own date, so a record from an earlier day says which day it is. No member data is in it.
"""
from __future__ import annotations

import copy
import hashlib
import json
import logging
import math
from datetime import date, datetime
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

from . import seo, settled_shares, share_classes

log = logging.getLogger(__name__)
IST = ZoneInfo("Asia/Kolkata")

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


def has_figures(f: Optional[Dict[str, Any]]) -> bool:
    """Is there one real figure of the company in these facts? Task #953: a report can be stored and hold none (every statement empty, no price: the
    provider had nothing for it); its page then showed no figure and no reason. The name, the industry and the peers are no figures of its own."""
    f = f or {}
    if any(f.get(k) for k in ("price", "high52", "low52", "metrics", "owners", "dividend")):
        return True
    return any(v is not None for part in ("quarter", "years") for key in ("revenue", "profit") for v in ((f.get(part) or {}).get(key) or []))


def has_statements(financials: Any) -> bool:
    """Does the stored report hold one figure in any statement? A young company's two or three years are too few for this page's tables, and yet
    its report is not empty."""
    f = financials if isinstance(financials, dict) else {}
    tables = [t for part in ("yearly", "quarterly") for t in (f.get(part) or {}).values() if isinstance(t, dict)]
    return any(v is not None for t in tables for row in (t.get("rows") or {}).values() if isinstance(row, list) for v in row)


async def stored(conn: Any, symbol: str, consolidated: bool) -> Optional[Dict[str, Any]]:
    """The kept facts record of a company that has no stored report, or None."""
    rows = await conn.fetch("SELECT statement, facts FROM seo_facts WHERE symbol = $1", symbol)
    by = {r["statement"]: r["facts"] for r in rows}
    while by:       # a record without a figure is no record (task #953): the other basis is asked before the page is left without
        facts = by.pop(pick(by, consolidated))
        facts = json.loads(facts) if isinstance(facts, (str, bytes)) else facts
        if has_figures(facts):
            return facts
    return None


# Task #664 (S4): what in a facts record moves with the price, so it is no change of the page's own figures: the price itself, its day, the 52-week
# range, the day the report was built, and the ratios that divide by the price. Everything else (the latest quarter, five years, owners, peers,
# dividend, identity, the statement-based ratios) changes only when the company files or its listing changes.
DAILY = ("price", "priceDay", "high52", "low52", "built", "priceAsOf")
PRICE_METRICS = ("market_cap", "pe", "pb", "dividend_yield", "ev_ebitda")


def _steady(v: Any) -> Any:
    """Floats to 6 significant digits (a figure recomputed from the same filing reads the same), dicts and lists walked."""
    if isinstance(v, float):
        return float(f"{v:.6g}")
    if isinstance(v, dict):
        return {k: _steady(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_steady(x) for x in v]
    return v


def digest(facts: Dict[str, Any]) -> str:
    """A digest of the facts that do not move with the price. Two records of the same filings on different days give the same digest."""
    stable = {k: v for k, v in facts.items() if k not in DAILY}
    stable["metrics"] = {k: v for k, v in (facts.get("metrics") or {}).items() if k not in PRICE_METRICS}
    stable["peers"] = sorted(str(p.get("symbol")) for p in (facts.get("peers") or []) if isinstance(p, dict))   # which peers, not their order
    return hashlib.sha256(json.dumps(_steady(stable), sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()


# changed_at is the moment the digest was seen to change (task #664), and only that: a new row, or a row kept before the digest existed, starts
# empty (when its figures last changed is not known; the sitemap then dates the page by its latest results) and is set the first time a later build
# brings different figures. A never-sent address goes to IndexNow anyway, so a new company needs no date to be sent.
UPSERT = ("INSERT INTO seo_facts(symbol, statement, facts, built_at, facts_hash, changed_at) VALUES ($1, $2, $3::jsonb, now(), $4, NULL) "
          "ON CONFLICT (symbol, statement) DO UPDATE SET facts = EXCLUDED.facts, built_at = EXCLUDED.built_at, facts_hash = EXCLUDED.facts_hash, "
          "changed_at = CASE WHEN seo_facts.facts_hash IS NULL OR seo_facts.facts_hash = EXCLUDED.facts_hash THEN seo_facts.changed_at ELSE now() END")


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
            await conn.execute(UPSERT, symbol.upper(), statement, json.dumps(facts, ensure_ascii=False, default=str), digest(facts))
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
        await conn.execute(UPSERT, symbol, statement, json.dumps(facts, ensure_ascii=False, default=str), digest(facts), timeout=timeout)
        kept += 1
    return kept, missing


# ---------------------------------------------------------------- no report and no kept record: the score row's figures, or the reason there are none
SCORE_SQL = ("SELECT s.statement, s.pe, s.pb, s.roe, s.roce, s.debt_to_equity, s.dividend_yield, s.operating_margin, s.market_cap, s.sector, s.industry, "
             "s.macro_sector, s.metrics, GREATEST(s.updated_at, s.live_at) AS worked_at, l.price AS l_price, l.market_cap AS l_market_cap, "
             "l.high52 AS l_high52, l.low52 AS l_low52, l.traded_at AS l_traded_at "
             "FROM scores s LEFT JOIN listing_quotes l ON l.symbol = s.symbol WHERE s.symbol = $1 AND s.model = 'v1' "
             "ORDER BY (s.statement = $2) DESC, s.updated_at DESC LIMIT 1")
LAST_LOAD_SQL = "SELECT status, started_at FROM ingest_runs WHERE symbol = $1 ORDER BY started_at DESC LIMIT 1"


def _float(v: Any) -> Optional[float]:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _ist_day(at: Any) -> Optional[date]:
    return at.astimezone(IST).date() if isinstance(at, datetime) else None


def from_score(row: Any) -> Optional[Dict[str, Any]]:
    """The facts a company's score row holds (the figures the public screener lists), with the nightly listing's price. Only what the row dates: the
    ratios carry the day they were worked out, the price the day it traded, the quarter its own month. The shareholding (its quarter is not in the
    row), the peers and the five-year amounts are left out. None when the row holds no ratio."""
    raw = row["metrics"]
    try:
        more = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except ValueError:
        more = None
    more = more if isinstance(more, dict) else {}
    worked = _ist_day(row["worked_at"])
    if worked is None:
        return None
    bank, on = bool(more.get("is_bank")), f"As of {seo.say_day(worked)}"
    metrics: Dict[str, Dict[str, Any]] = {}
    for k in ("pe", "pb", "roe", "roce", "debt_to_equity", "dividend_yield", "operating_margin"):
        v = _float(row[k])
        if v is None or (k in ("pe", "pb") and v <= 0) or (k == "debt_to_equity" and bank):   # a loss-maker has no P/E; a lender's debt is its business
            continue
        metrics[k] = {"v": v, "p": on}
    for k, key in (("sales_cagr", "sales_cagr_5y"), ("profit_cagr", "profit_cagr_5y")):   # the row's own sales_cagr does not say how many years it covers
        v = _float(more.get(key))
        if v is not None:
            metrics[k] = {"v": v, "p": "5Y"}
    if not metrics:
        return None
    out: Dict[str, Any] = {"industry": row["industry"], "basic": row["sector"], "macro": row["macro_sector"], "statement": row["statement"],
                           "built": worked.isoformat(), "priceAsOf": worked.isoformat(), "ratiosAsOf": worked.isoformat(), "isBank": bank, "metrics": metrics}
    fy = _float(more.get("p2_fy"))
    if fy:
        out["fundamentalsAsOf"] = f"FY{int(fy) % 100:02d}"
    price, traded = _float(row["l_price"]), _ist_day(row["l_traded_at"])
    if price and price > 0 and traded:
        out["price"], out["priceDay"] = price, traded.isoformat()
        out["priceAsOf"] = max(worked, traded).isoformat()
        high, low = _float(row["l_high52"]), _float(row["l_low52"])
        if high and low:
            out["high52"], out["low52"] = high, low
    cap = _float(row["l_market_cap"]) if out.get("price") else None
    if cap and cap > 0:
        metrics["market_cap"] = {"v": cap, "p": "Today"}   # "Today" is said as the price's own day (seo, task #631 DC1)
    elif (_float(row["market_cap"]) or 0) > 0:
        metrics["market_cap"] = {"v": _float(row["market_cap"]), "p": on}
    end = _float(more.get("q_period_end"))
    revenue, profit = _float(more.get("q_revenue")), _float(more.get("q_net_profit"))
    if end and (revenue is not None or profit is not None):
        year, month = divmod(int(end) // 100, 100)
        if 1 <= month <= 12:
            out["quarter"] = {"now": f"{seo.MONTHS[month - 1]} {year}", "before": None, "revenue": [revenue, None], "profit": [profit, None]}
    return out


async def why_none(conn: Any, sym: str) -> str:
    """Why a listed company's page has no figures, in one plain sentence, from its last load (ingest_runs keeps 30 days)."""
    row = await conn.fetchrow(LAST_LOAD_SQL, sym)
    day = seo.say_day(_ist_day(row["started_at"])) if row else ""
    if row and row["status"] == "rejected":
        return f"its last load, on {day}, did not pass FinLit's accuracy checks, so its figures are held back."
    if row and row["status"] == "failed":
        return f"its last load, on {day}, did not complete. It is tried again."
    if row and row["status"] in ("ok", "warnings"):     # task #953: loaded, and nothing in it
        return f"its last load, on {day}, brought no figures that this page can show."
    return "its statements have not been loaded yet."


# ---------------------------------------------------------------- the company page's facts, as the crawler page and the report's answers read them
async def page(app: Any, symbol: str) -> Optional[tuple]:
    """A company page's (name, sector, facts, group), or None for an unknown symbol: the stored report first, else the kept record, else its score row's
    figures, with the next results date, the ISIN and the full name; with none of them the facts are only {"missing": why}. Kept ten minutes per process (seo.remember). The crawler page (web.py) and GET /api/stocks/{symbol}/answers read it."""
    sym = symbol.upper()
    if not seo.SYMBOL.match(sym):
        return None
    hit, value = seo.recall(sym)
    if hit:
        return value
    async with app.state.store.pool.acquire() as conn:
        row = await conn.fetchrow("SELECT name, sector, has_consolidated, provider_codes ? 'added' AS added FROM companies WHERE symbol = $1", sym)
        facts, group = None, None
        if row:
            try:    # search growth, Phase 1: the company's own stored figures; any failure here leaves the page with its name and sector, never an error
                facts, group = await company_facts(conn, sym, row.get("has_consolidated") is not False)
            except Exception:
                log.warning("seo company facts failed for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)   # SYMBOL already allows no line break; stripped for the log anyway
        if facts:
            facts = await with_next_results(conn, sym, facts)
        if row and not facts:
            try:
                facts = {"missing": await why_none(conn, sym)}
            except Exception:
                log.warning("seo reason not read for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
    if facts and not facts.get("missing"):
        facts = await with_identity(app, sym, facts)
    if row and row.get("added") and not (facts or {}).get("fundamentalsAsOf") and not (facts or {}).get("quarter"):
        facts = {**(facts or {}), "waiting": True}       # task #955: not offered to search engines yet (exchange_shares.NO_STATEMENTS)
    value = (row["name"], row["sector"], facts, group) if row else None
    seo.remember(sym, value)    # type: ignore[arg-type]
    return value


async def with_next_results(conn, sym: str, facts: dict) -> dict:
    """Task #663: the company's next results date, from FinLit's results calendar (feed_items rows the `refresh-calendars` job stores from the
    provider's results calendar, docs/RESULTS-REFRESH.md): its next board meeting for results, today or later (India time). Left out when none is
    announced; never guessed."""
    from .calendars import SOURCE_RESULTS
    try:
        nxt = await conn.fetchval("SELECT min(item_date) FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 AND item_date >= $3",
                                  sym, SOURCE_RESULTS, datetime.now(IST).date())
    except Exception:
        log.warning("seo next results date not read for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
        return facts
    return {**facts, "nextResults": nxt.isoformat()} if nxt else facts


async def with_identity(app, sym: str, facts: dict) -> dict:
    """Task #663: the company's ISIN and full name, added the way the API adds them to the summary it serves (api.with_isin): stored reports and
    kept facts carry neither the ISIN nor a name the provider cut at 35 characters (task #657). Each list is read once an hour per process."""
    from . import company_names, isin as isin_mod, renames
    out = dict(facts)
    try:
        olds = renames.formerly(await renames.held(app), sym)        # task #932: the symbols it had before
        if olds:
            out["formerly"] = olds
        if not out.get("isin"):
            code = (await isin_mod.symbol_isins(app)).get(sym)
            if code:
                out["isin"] = code
        full = (await company_names.completed(app)).get(sym)
        if full and len(out.get("legal") or "") == company_names.CUT and len(full) > company_names.CUT:
            out["legal"] = full
    except Exception:
        log.warning("seo company identity not added for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
    return out


async def company_facts(conn, sym: str, consolidated: bool) -> tuple:
    """The facts the crawler HTML shows, from the same stored sections the report reads, trimmed to what a visitor who is not signed in is sent
    (redact_section at the visitor's plan), so the page never says more than the app shows that visitor. One query, a second for the kept record
    when no report is stored, a third for the score row when neither is; the parsed facts are small (about 2 KB). A stored report without one figure
    counts as none stored (task #953)."""
    from .auth.entitlements import redact_section
    from .auth.service import ANON
    rows = await conn.fetch("SELECT statement, section, body FROM snapshots WHERE symbol = $1 AND section = ANY($2::text[])", sym, list(SECTIONS))
    facts, left = None, {r["statement"] for r in rows if r["section"] == "summary"}
    while left and facts is None:
        statement = pick(left, consolidated)
        left.discard(statement)
        sections = {}
        for r in rows:
            if r["statement"] == statement:
                body = r["body"] if isinstance(r["body"], (bytes, bytearray)) else str(r["body"]).encode()
                body, _ = settled_shares.guard_body(r["section"], bytes(body), "", sym)      # task #935: read past store.get_section, so its guard is laid here
                body, _ = share_classes.guard_body(r["section"], bytes(body), "", sym)                    # and task #956's
                sections[r["section"]] = redact_section(r["section"], json.loads(body), ANON.plan)
        facts = seo.company_facts(sections)
        facts = facts if has_figures(facts) or has_statements(sections.get("financials")) else None
    if facts is None:
        # task #663: no stored report (the bulk scoring keeps only a score row, the prune drops reports nobody opened): the facts kept on their own
        facts = await stored(conn, sym, consolidated)
        if facts is None:
            row = await conn.fetchrow(SCORE_SQL, sym, "consolidated" if consolidated else "standalone")
            facts = from_score(row) if row else None
        if facts is None:
            return None, None
        facts = share_classes.on_facts(settled_shares.on_facts(facts, sym), sym)
    try:
        from . import sector_api
        group = sector_api.group_of(sym)
    except Exception:
        group = None
    return facts, group
