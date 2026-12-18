"""Filing-day updates (task #768, FinLit AI plan C2, docs/finlit-ai/PLAN.md): a new results filing, investor presentation or call transcript updates
what FinLit holds about its company, its industry's "What changed" lines and the search index the same evening; the target is under 1 hour from
filing.

Before this job (measured from the schedules, 18 Dec 2026): a filing stored at 16:00 IST waited for `doc-history`, which starts only at 21:30, so its
pages, passages and article came 5.5 hours or more later; the Learn docs' "What changed" lines came only from the Learn pack, so a filing never
reached them at all.

The evening job `filing-day` (command filing-day-updates; light; probe-driven, every 10 minutes while there is work, only outside market hours and
never in the sector job's hours: FILING_HOURS in jobs/registry.py) does, for the 500 largest companies (doc-history's list, DOC_HISTORY_TOP):
  1. Find: the filings FinLit stored since the last run (feed_items, by id), sorted with doc-history's own rules (dochistory.candidate: kind and
     quarter) into results filings, investor presentations and call transcripts; each gets a `filing_day` row (migration 257) and its doc-history
     row (so the night job never reads it twice; doc-history's cap of two of a kind per company and quarter is kept).
  2. Read: each new filing once from the exchange archive with the same polite fetcher and reader as doc-history (dochistory.read_one: robots.txt, one
     request at a time with a pause, kept text first). Keeping the pages makes the passages searchable by keyword in the same step (docstore.put_pages).
  3. Search index: the new passages' meaning (Perplexity's embeddings, passages.embed_pending, newest documents first) when the key is set; FinLit's
     own vectors stay with the night job `own-embed` (bulk, 312 MB at its peak: not run in the evening on the 2 GB server), which takes new passages
     first among those already embedded.
  4. Company: its checked, page-cited article (ask/articles.run for these filings only, within the same daily caps). There is no per-company Learn
     document yet (plan step A4); its article, its kept pages and passages are what the company has today, and the company brief stays with its
     own nightly job (drafts a person publishes).
  5. Industry: one "What changed" line per company and quarter in its industry's Learn doc (and its sub-industry's when that is a page), naming each
     filing with its exchange link, and FinLit's own results figures for that quarter (scores.metrics, only when q_period_end is that quarter: never
     an older quarter's figures). The line is written again when the figures arrive or another filing of the quarter is kept; checked with the
     Learn checks (call words, sample values, links) and held when one fails. Describe only.
Each step's time is kept per filing (filing_day), so GET /api/jobs/filing-day shows, measured, how long each filing took from its exchange stamp
(and from FinLit first storing it) to each update."""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

from fastapi import Request    # at module level: with "from __future__ import annotations" the route's annotation is looked up here

log = logging.getLogger("finlit.filingday")

JOB = "filing-day"
COMMAND = "filing-day-updates"
META_CURSOR = "filing-day:cursor"      # flows_meta: the newest feed_items id read
META_LAST = "filing-day:last"          # flows_meta: the last run's summary
KINDS = ("Results filing", "Investor presentation", "Call transcript")
START_HOURS = 48                       # the first run (no cursor) looks back this far
LINE_DAYS = 10                         # a company's quarter line is rebuilt while its newest filing is this recent (figures arrive, a transcript follows)
MAX_TRIES = 3                          # a filing not given by the archive is tried again on later runs, then left with its reason
RETRY_MIN = 30                         # ... at least this long after the last try
GAP_S = 1.0                            # a pause between two documents, beside the fetcher's own pause between requests
IST = timezone(timedelta(hours=5, minutes=30))
NSE_STAMP = re.compile(r"_(\d{2})(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})(?=[_.])")
LINE_KEY = "filing:{symbol}:{fy}Q{q}"
WORD = {"Results filing": "results", "Investor presentation": "investor presentation", "Call transcript": "call transcript"}
MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


# ------------------------------------------------------------------------------------------------ pure helpers (tested)
def filed_at(link: str, filed: Optional[date] = None) -> Optional[datetime]:
    """The exchange's own filing time in an NSE archive file name (..._30102026194557_..., IST), as UTC; None when the link has none, or the stamp is
    not a real time within 3 days of the filing date."""
    host = urlsplit(link or "").hostname or ""
    if "nseindia" not in host:
        return None
    for m in NSE_STAMP.finditer(urlsplit(link).path):
        d, mo, y, h, mi, s = (int(x) for x in m.groups())
        try:
            t = datetime(y, mo, d, h, mi, s, tzinfo=IST)
        except ValueError:
            continue
        if filed is None or abs((t.date() - filed).days) <= 3:
            return t.astimezone(timezone.utc)
    return None


def source_name(link: str) -> str:
    host = urlsplit(link or "").hostname or ""
    return "NSE" if "nseindia" in host else ("BSE" if "bseindia" in host else "exchange")


def _num(v: Any) -> Optional[float]:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f == f else None


def money(v: float) -> str:
    """₹ crore as the results page writes it: thousands separators, no decimals from 100 up, one below."""
    a = abs(v)
    s = f"{a:,.0f}" if a >= 100 else f"{a:,.1f}"
    return f"₹{s} Cr"


def change(p: Optional[float]) -> str:
    if p is None:
        return ""
    return "unchanged on the year" if round(p, 1) == 0 else f"{'up' if p > 0 else 'down'} {abs(p):.1f}% on the year"


def figures_for(metrics: Optional[Dict[str, Any]], quarter_end: date) -> Optional[Dict[str, Optional[float]]]:
    """FinLit's results figures of the quarter ending `quarter_end`, or None when the stored figures are of another quarter (or missing): the
    figures are never shown for the wrong quarter (results.py's rule)."""
    m = metrics or {}
    end = _num(m.get("q_period_end"))
    if end is None or int(end) != quarter_end.year * 10000 + quarter_end.month * 100 + quarter_end.day:
        return None
    rev, np_ = _num(m.get("q_revenue")), _num(m.get("q_net_profit"))
    if rev is None and np_ is None:
        return None
    return {"revenue": rev, "revenue_yoy": _num(m.get("q_sales_yoy")), "profit": np_, "profit_yoy": _num(m.get("q_profit_yoy"))}


def _day(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def line_html(symbol: str, name: str, period: str, filings: Sequence[Dict[str, Any]], figs: Optional[Dict[str, Optional[float]]]) -> str:
    """The quarter's line: the company (its page), the quarter, FinLit's figures when it holds them for that quarter, and each filing with its
    exchange link and date. Describes only; every figure is FinLit's stored figure of that quarter."""
    from html import escape
    parts: List[str] = []
    if figs:
        if figs.get("revenue") is not None:
            r = f"revenue {money(figs['revenue'])}"
            c = change(figs.get("revenue_yoy"))
            parts.append(f"{r} ({c})" if c else r)
        p = figs.get("profit")
        if p is not None:
            label = "net loss" if p < 0 else "net profit"
            c = change(figs.get("profit_yoy")) if p >= 0 else ""
            parts.append(f"{label} {money(p)}" + (f" ({c})" if c else ""))
    elif any(f["kind"] == "Results filing" for f in filings):
        parts.append("FinLit's figures for the quarter are not in its results data yet")
    docs = []
    for f in sorted(filings, key=lambda x: (KINDS.index(x["kind"]), str(x["filed"] or ""))):
        when = f" ({_day(f['filed'])})" if f.get("filed") else ""
        docs.append(f'<a class="kd-lk2" href="{escape(f["link"], quote=True)}" target="_blank" rel="noopener noreferrer">'
                    f'{WORD[f["kind"]]}</a>{when}')
    head = f'<a class="kd-lk2" href="/stocks/{escape(symbol, quote=True)}">{escape(name)}</a> {escape(period)}: '
    body = ", ".join(parts)
    filed = f"filed with the {source_name(filings[0]['link'])}: " + ", ".join(docs) if docs else ""
    return head + (f"{body}; {filed}." if body and filed else f"{body or filed}.")


def line_issues(html: str) -> List[Any]:
    """The Learn checks a pack line passes (loader.change_rows): call words, sample values, links; only errors hold a line."""
    from .learn import checks
    return [i for i in checks.check_words("change", html) + checks.check_samples("change", html) + checks.check_links("change", html)
            if i.level == "error"]


def quantile(xs: Sequence[float], q: float) -> Optional[float]:
    s = sorted(xs)
    if not s:
        return None
    i = (len(s) - 1) * q
    lo = int(i)
    hi = min(lo + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (i - lo), 1)


# ------------------------------------------------------------------------------------------------ database
async def _meta(conn: Any, key: str) -> Dict[str, Any]:
    v = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", key)
    return (json.loads(v) if isinstance(v, str) else dict(v)) if v else {}


async def _set_meta(conn: Any, key: str, body: Dict[str, Any]) -> None:
    await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) "
                       "ON CONFLICT (key) DO UPDATE SET body = EXCLUDED.body, updated_at = now()", key, json.dumps(body, default=str))


async def find(conn: Any, universe: Sequence[str], today: date) -> Dict[str, Any]:
    """Step 1: the filings stored since the last run, sorted into the three kinds, each with a filing_day row and its doc-history row."""
    from . import dochistory as DH
    cur = await _meta(conn, META_CURSOR)
    top = int(await conn.fetchval("SELECT coalesce(max(id), 0) FROM feed_items") or 0)
    if cur.get("feedId") is None:
        last = int(await conn.fetchval("SELECT coalesce(min(id) - 1, $1) FROM feed_items WHERE created_at >= now() - make_interval(hours => $2)",
                                       top, START_HOURS) or 0)
    else:
        last = int(cur["feedId"])
    rows = await conn.fetch("SELECT id, kind, symbol, title, category, link, item_date, created_at FROM feed_items WHERE id > $1 AND id <= $2 "
                            "AND kind IN ('document', 'result') AND symbol = ANY($3::text[]) AND link LIKE 'https://%' ORDER BY id", last, top, list(universe))
    found: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        c = DH.candidate(r["symbol"], r["category"], r["title"] or "", r["link"], r["item_date"], "filing-day", today, feed_kind=r["kind"])
        if c and c["kind"] in KINDS and c["link"] not in found:
            c["seen_at"] = r["created_at"]
            found[c["link"]] = c
    added = 0
    if found:
        await DH.save_rows(conn, list(found.values()))
        for c in found.values():
            res = await conn.execute(
                "INSERT INTO filing_day (link, symbol, kind, title, filed, fy, quarter, filed_at, seen_at) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,"
                "(SELECT coalesce(min(created_at), $9) FROM feed_items WHERE link = $1)) ON CONFLICT (link) DO NOTHING",
                c["link"], c["symbol"], c["kind"], c["title"], c["filed"], c["fy"], c["quarter"], filed_at(c["link"], c["filed"]), c["seen_at"])
            added += res.endswith("1")
        # doc-history keeps at most two of a kind per company and quarter: a filing it did not take is left, with the reason, never read twice
        await conn.execute("UPDATE filing_day f SET state = 'skipped', reason = 'doc-history already holds two of this kind for the quarter' "
                           "WHERE f.state = 'new' AND f.link = ANY($1::text[]) AND NOT EXISTS (SELECT 1 FROM doc_history h WHERE h.link = f.link)",
                           list(found))
    await _set_meta(conn, META_CURSOR, {"feedId": top, "at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    return {"feedRows": len(rows), "found": len(found), "added": added}


TODO_SQL = """
SELECT f.link, f.symbol, f.kind, f.title, f.filed FROM filing_day f
WHERE f.state = 'new' OR (f.state = 'failed' AND f.tries < $1 AND f.updated_at < now() - make_interval(mins => $2))
ORDER BY f.seen_at DESC LIMIT $3
"""


async def _set(store: Any, link: str, state: str, reason: Optional[str] = None, tried: bool = True) -> None:
    async with store.pool.acquire() as conn:
        await conn.execute(
            "UPDATE filing_day SET state = $2, reason = $3, tries = tries + $4, updated_at = now(), "
            "kept_at = CASE WHEN $2 IN ('kept', 'letter', 'scan') THEN coalesce(kept_at, (SELECT coalesce(passages_at, read_at) FROM document_pages "
            "WHERE link = $1), now()) ELSE kept_at END WHERE link = $1", link, state, reason, 1 if tried else 0)


async def read(store: Any, todo: List[Dict[str, Any]], deadline: float, fetcher: Any, rep: Dict[str, Any], gap_s: float = GAP_S) -> List[str]:
    """Step 2: each filing read once (doc-history's reader); the links kept with text."""
    from . import dochistory as DH
    from .earnings.transcripts import Blocked, BudgetSpent
    kept: List[str] = []
    left: Dict[str, str] = {}
    for row in todo:
        if time.monotonic() >= deadline:
            rep["stoppedBecause"] = "reached its time; the next run continues"
            break
        host = urlsplit(row["link"]).hostname or ""
        if host in left:
            continue
        try:
            state = await DH.read_one(store, fetcher, row)
            reason = None
        except Blocked as e:
            msg = str(e)[:200]
            if "robots.txt" in msg:
                left[host] = msg              # the host's word for the run: the filing stays new for the next run
                continue
            state, reason = "failed", msg
        except BudgetSpent:
            rep["stoppedBecause"] = "the run's request budget is spent; the next run continues"
            break
        except Exception as e:                # one broken file never stops the run
            log.warning("filing-day: %s %s: %s", row["symbol"], row["kind"], type(e).__name__)
            state, reason = "failed", f"could not be read ({type(e).__name__})"
        if state == "failed" and reason is None:
            async with store.pool.acquire() as conn:
                reason = await conn.fetchval("SELECT reason FROM doc_history WHERE link = $1", row["link"]) or "the archive did not give the file"
        await _set(store, row["link"], state, reason)
        rep[state] = rep.get(state, 0) + 1
        if state == "kept":
            kept.append(row["link"])
        if gap_s:
            await asyncio.sleep(gap_s)
    if left:
        rep["hostsLeft"] = left
    return kept


async def mark_done(conn: Any) -> Dict[str, int]:
    """The later steps' times, whichever job did them (this one, or the hourly doc-index and doc-articles): the meaning of every passage, the
    checked article. Database only."""
    a = await conn.execute(
        "UPDATE filing_day f SET meaning_at = now() WHERE f.meaning_at IS NULL AND f.kept_at IS NOT NULL AND EXISTS (SELECT 1 FROM doc_passages p "
        "WHERE p.link = f.link) AND NOT EXISTS (SELECT 1 FROM doc_passages p WHERE p.link = f.link AND p.emb IS NULL AND p.emb_model IS NULL)")
    b = await conn.execute(
        "UPDATE filing_day f SET article_at = a.made_at FROM doc_articles a WHERE a.link = f.link AND a.status = 'ok' AND f.article_at IS NULL")
    return {"meaning": int(a.split()[-1]), "articles": int(b.split()[-1])}


def industry_docs(row: Dict[str, Any], live: Iterable[str]) -> List[str]:
    """The Learn docs whose What changed takes a company's line: its industry's doc and its sub-industry's, those that are pages (status live)."""
    from .learn import api as learn_api, tree
    sub = learn_api._sub_id(row)
    if not sub:
        return []
    live = set(live)
    by_id = {d["doc_id"]: d for d in tree.chain(sub)}
    out = [d for d in by_id if by_id[d]["level"] in ("industry", "sub") and d in live]
    return sorted(out, key=lambda d: by_id[d]["level"] != "industry")


async def write_lines(store: Any, rep: Dict[str, Any]) -> int:
    """Step 5: the quarter lines of every company with a filing kept in the last LINE_DAYS days, written or rewritten when their text changed."""
    from .dochistory import period_label
    from .earnings.transcripts import quarter_end
    written = 0
    async with store.pool.acquire() as conn:
        groups = await conn.fetch(
            "SELECT symbol, fy, quarter FROM filing_day WHERE state IN ('kept', 'scan') AND fy IS NOT NULL GROUP BY 1, 2, 3 "
            "HAVING max(coalesce(filed, seen_at::date)) >= current_date - $1::int", LINE_DAYS)
        if not groups:
            return 0
        syms = sorted({g["symbol"] for g in groups})
        live = [r["doc_id"] for r in await conn.fetch("SELECT doc_id FROM doc WHERE status = 'live' AND family = 'A'")]
        cls = {r["symbol"]: dict(r) for r in await conn.fetch(
            "SELECT symbol, sector, industry, basic_industry FROM company_classification WHERE symbol = ANY($1::text[])", syms)}
        names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)}
        metrics = {r["symbol"]: (json.loads(r["metrics"]) if isinstance(r["metrics"], str) else r["metrics"]) for r in await conn.fetch(
            "SELECT DISTINCT ON (symbol) symbol, metrics FROM scores WHERE symbol = ANY($1::text[]) AND model = 'v1' ORDER BY symbol, updated_at DESC", syms)}
        for g in groups:
            sym, fy, q = g["symbol"], g["fy"], g["quarter"]
            if sym not in cls:
                rep.setdefault("noIndustry", []).append(sym)
                continue
            docs = industry_docs(cls[sym], live)
            if not docs:
                rep.setdefault("noIndustry", []).append(sym)
                continue
            filings = [dict(r) for r in await conn.fetch(
                "SELECT link, kind, filed FROM filing_day WHERE symbol = $1 AND fy = $2 AND quarter = $3 AND state IN ('kept', 'scan') ORDER BY filed, link",
                sym, fy, q)]
            figs = figures_for(metrics.get(sym), quarter_end(fy, q)) if any(f["kind"] == "Results filing" for f in filings) else None
            html = line_html(sym, names.get(sym) or sym, period_label(fy, q) or "", filings, figs)
            from . import hindi     # plan D8 part 2: the Hindi line from the same facts, kept only when its figures match the English
            html_hi = hindi.checked(html, hindi.filing_line_hi(sym, names.get(sym) or sym, period_label(fy, q) or "", filings, figs))
            held = bool(line_issues(html))
            when = max(f["filed"] for f in filings if f["filed"]) if any(f["filed"] for f in filings) else date.today()
            key = LINE_KEY.format(symbol=sym, fy=fy, q=q)
            src = json.dumps({"symbol": sym, "period": period_label(fy, q), "filings": [f["link"] for f in filings],
                              "figures": "scores.metrics (FinLit's results data)" if figs else None})
            n = 0
            for doc_id in docs:
                res = await conn.execute(
                    "INSERT INTO doc_change (doc_id, happened_on, text_html, kind, importance, source, held, line_key, published_at, text_hi) "
                    "VALUES ($1, $2, $3, 'filing', 2, $4::jsonb, $5, $6, CASE WHEN $5 THEN NULL ELSE now() END, $7) "
                    "ON CONFLICT (doc_id, line_key) DO UPDATE SET happened_on = EXCLUDED.happened_on, text_html = EXCLUDED.text_html, "
                    "source = EXCLUDED.source, held = EXCLUDED.held, published_at = coalesce(doc_change.published_at, EXCLUDED.published_at), "
                    "text_hi = EXCLUDED.text_hi "
                    "WHERE doc_change.text_html IS DISTINCT FROM EXCLUDED.text_html OR doc_change.held IS DISTINCT FROM EXCLUDED.held "
                    "OR doc_change.happened_on IS DISTINCT FROM EXCLUDED.happened_on OR doc_change.text_hi IS DISTINCT FROM EXCLUDED.text_hi",
                    doc_id, when, html, src, held, key, html_hi)
                n += res.endswith("1")
            if held:
                rep["held"] = rep.get("held", 0) + 1
            await conn.execute(
                "UPDATE filing_day SET changed_at = coalesce(changed_at, now()), changed_docs = $4, figures = $5, updated_at = now() "
                "WHERE symbol = $1 AND fy = $2 AND quarter = $3 AND state IN ('kept', 'scan') AND (changed_at IS NULL OR figures IS DISTINCT FROM $5 "
                "OR changed_docs IS DISTINCT FROM $4)", sym, fy, q, docs, figs is not None)
            written += bool(n)
    return written


# ------------------------------------------------------------------------------------------------ the job
async def run(store: Any, limit: int = 60, max_minutes: float = 12.0, anthropic_key: str = "", perplexity_key: str = "", fetcher: Any = None,
              today: Optional[date] = None, gap_s: float = GAP_S, article_client: Any = None, embed_client: Any = None) -> Dict[str, Any]:
    from . import dochistory as DH
    started = time.monotonic()
    deadline = started + max_minutes * 60
    today = today or datetime.now(IST).date()
    rep: Dict[str, Any] = {"read": 0, "stoppedBecause": None}
    async with store.pool.acquire() as conn:
        uni = await DH.universe(conn, env_int("DOC_HISTORY_TOP", DH.TOP))
        rep["companies"] = len(uni)
        rep["find"] = await find(conn, uni, today)
        todo = [dict(r) for r in await conn.fetch(TODO_SQL, MAX_TRIES, RETRY_MIN, limit)]
    rep["todo"] = len(todo)
    stop = DH.disk_full()
    if stop:
        rep["stoppedBecause"] = stop
        todo = []
    kept: List[str] = []
    if todo:
        from .earnings.transcripts import Fetcher
        own = fetcher is None
        f = fetcher or Fetcher(budget=limit * 3 + 20)
        try:
            # the read takes at most 60% of the run, so the article, the meaning and the lines are always reached
            kept = await read(store, todo, started + max_minutes * 60 * 0.6, f, rep, gap_s if own else 0)
        finally:
            if own:
                await f.aclose()
        rep["read"] = sum(rep.get(k, 0) for k in ("kept", "letter", "scan", "failed"))
    if kept and perplexity_key and time.monotonic() < deadline:
        from .ask import passages
        try:
            emb = await passages.embed_pending(store, perplexity_key, max_minutes=max(0.5, min(4.0, (deadline - time.monotonic()) / 60 / 3)),
                                               max_docs=len(kept) + 5, client=embed_client)
            rep["meaning"] = {k: emb.get(k) for k in ("embedded", "documents", "error", "skipped") if emb.get(k) is not None}
        except Exception as e:                # the hourly doc-index job does it then; never stops the run
            rep["meaning"] = {"error": type(e).__name__}
    elif kept and not perplexity_key:
        rep["meaning"] = {"skipped": "PERPLEXITY_API_KEY is not set: keywords alone until the key is set; FinLit's own vectors at night"}
    async with store.pool.acquire() as conn:
        due = [r["link"] for r in await conn.fetch(
            "SELECT link FROM filing_day WHERE state = 'kept' AND article_at IS NULL AND seen_at >= now() - make_interval(days => $1) "
            "ORDER BY seen_at DESC LIMIT $2", LINE_DAYS, limit)]
    if due and anthropic_key and time.monotonic() < deadline - 30:
        from .ask import articles
        try:
            art = await articles.run(store, anthropic_key, max_minutes=max(0.5, (deadline - time.monotonic()) / 60 - 1.5), limit=len(due), links=due,
                                     client=article_client)
            rep["articles"] = {k: art.get(k) for k in ("written", "failed", "empty", "costUsd", "stopped", "status") if art.get(k) is not None}
        except Exception as e:                # the hourly doc-articles job writes it then
            rep["articles"] = {"error": type(e).__name__}
    elif due and not anthropic_key:
        rep["articles"] = {"skipped": "ANTHROPIC_API_KEY is not set"}
    async with store.pool.acquire() as conn:
        rep["marked"] = await mark_done(conn)
    try:
        rep["lines"] = await write_lines(store, rep)
    except Exception as e:                    # a Learn fault never stops the rest; said in the summary
        log.exception("filing-day: What changed lines not written")
        rep["linesError"] = type(e).__name__
        rep["lines"] = 0
    if rep["lines"]:
        from .hotcache import bump_version   # the Learn pages and hub built again on the next visit
        await bump_version(store, "learn")
    rep["seconds"] = round(time.monotonic() - started, 1)
    rep["at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if rep.get("noIndustry"):
        rep["noIndustry"] = sorted(set(rep["noIndustry"]))[:20]
    try:
        async with store.pool.acquire() as conn:
            await _set_meta(conn, META_LAST, rep)
    except Exception:
        log.warning("filing-day: the run summary was not kept", exc_info=True)
    return rep


async def has_work(store: Any) -> Optional[bool]:
    """The probe: the feed holds filings newer than the last run read, a filing waits to be read (or is due again), or a kept filing still waits
    for its line or for its quarter's figures that FinLit has since stored. Database only, milliseconds."""
    try:
        async with store.pool.acquire() as conn:
            cur = await _meta(conn, META_CURSOR)
            if cur.get("feedId") is None:
                return True
            if await conn.fetchval("SELECT EXISTS (SELECT 1 FROM feed_items WHERE id > $1 AND kind IN ('document', 'result') AND link LIKE 'https://%')",
                                   int(cur["feedId"])):
                return True
            return bool(await conn.fetchval(
                "SELECT EXISTS (SELECT 1 FROM filing_day f WHERE f.state = 'new' "
                "OR (f.state = 'failed' AND f.tries < $1 AND f.updated_at < now() - make_interval(mins => $2)) "
                "OR (f.state IN ('kept', 'scan') AND f.changed_at IS NULL AND f.seen_at >= now() - make_interval(days => $3)) "
                "OR (f.kind = 'Results filing' AND f.state IN ('kept', 'scan') AND NOT f.figures AND f.seen_at >= now() - make_interval(days => $3) "
                "    AND EXISTS (SELECT 1 FROM scores s WHERE s.symbol = f.symbol AND s.model = 'v1' AND s.updated_at > f.updated_at)))",
                MAX_TRIES, RETRY_MIN, LINE_DAYS))
    except Exception:
        log.exception("filing-day probe")
        return None


# ------------------------------------------------------------------------------------------------ GET /api/jobs/filing-day (public counts)
STATUS_TTL_S = 60.0
STATUS_DAYS = 7
_status_cache: Dict[str, Any] = {}
STEPS = (("kept", "kept_at", "pages kept and searchable by keyword"), ("meaning", "meaning_at", "passages given their meaning"),
         ("article", "article_at", "checked article written"), ("changed", "changed_at", "industry's What changed line written"))


async def status(store: Any) -> Dict[str, Any]:
    """Counts and measured minutes only (never a document's text): the last STATUS_DAYS days' filings by kind and state, and for each step the
    minutes from the exchange's stamp (NSE links) and from FinLit first storing the filing, half within / 9 in 10 within / within an hour."""
    hit = _status_cache.get("v")
    if hit and time.monotonic() - hit[0] < STATUS_TTL_S:
        return hit[1]
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT kind, state, filed_at, seen_at, kept_at, meaning_at, article_at, changed_at, figures FROM filing_day "
                                "WHERE seen_at >= now() - make_interval(days => $1)", STATUS_DAYS)
        last = await _meta(conn, META_LAST)
    by: Dict[str, Dict[str, int]] = {}
    for r in rows:
        by.setdefault(r["kind"], {})[r["state"]] = by.setdefault(r["kind"], {}).get(r["state"], 0) + 1
    steps = {}
    for key, col, what in STEPS:
        out = {"what": what}
        for frm, label in (("filed_at", "fromExchangeStamp"), ("seen_at", "fromFinLitFeed")):
            mins = [(r[col] - r[frm]).total_seconds() / 60 for r in rows if r[col] and r[frm] and r[col] >= r[frm]]
            out[label] = {"n": len(mins), "medianMin": quantile(mins, 0.5), "p90Min": quantile(mins, 0.9),
                          "withinHour": sum(1 for m in mins if m <= 60)} if mins else {"n": 0}
        out["waiting"] = sum(1 for r in rows if r["state"] in ("kept", "scan") and not r[col]) if key != "kept" else sum(1 for r in rows if r["state"] == "new")
        steps[key] = out
    lag = [(r["seen_at"] - r["filed_at"]).total_seconds() / 60 for r in rows if r["filed_at"] and r["seen_at"] >= r["filed_at"]]
    body = {
        "job": JOB, "asOf": datetime.now(timezone.utc).isoformat(timespec="seconds"), "days": STATUS_DAYS, "filings": len(rows), "byKind": by,
        "steps": steps,
        "feedLag": {"what": "minutes from the exchange's stamp to FinLit first storing the filing (NSE links)", "n": len(lag),
                    "medianMin": quantile(lag, 0.5), "p90Min": quantile(lag, 0.9)},
        "linesWithFigures": sum(1 for r in rows if r["kind"] == "Results filing" and r["figures"]),
        "target": "under 60 minutes from filing to each update (docs/finlit-ai/PLAN.md, C2)",
        "lastRun": {k: last.get(k) for k in ("at", "seconds", "todo", "read", "kept", "letter", "scan", "failed", "find", "meaning", "articles", "lines",
                                             "marked", "stoppedBecause", "hostsLeft", "held", "noIndustry", "linesError")} if last else None,
        "rules": {"hours": "outside market hours (Monday to Friday 09:15 to 15:30 IST) and outside the sector job's hours (03:30 to 07:30, and its "
                  "weekend nights)", "companies": "the 500 largest (DOC_HISTORY_TOP), as doc-history", "pace": "one request at a time with a pause, robots.txt obeyed",
                  "ownVectors": "made by the night job own-embed (23:00 to 05:00 IST)"},
    }
    _status_cache["v"] = (time.monotonic(), body)
    return body


def _router() -> Any:
    from fastapi import APIRouter
    from fastapi.responses import Response

    from .auth.routes import NO_STORE
    r = APIRouter(prefix="/api")

    @r.get("/jobs/filing-day")
    async def public_status(request: Request) -> Response:
        """Counts and measured minutes only, like /api/jobs/doc-history."""
        try:
            body = await status(request.app.state.store)
        except Exception as e:                  # a missing table before the migration, a database fault: said plainly, never a 500 page
            log.warning("filing-day status not read: %s", type(e).__name__)
            body = {"job": JOB, "error": f"the filing-day status could not be read just now ({type(e).__name__})"}
        return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)

    return r


router = _router()
