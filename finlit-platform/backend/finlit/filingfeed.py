"""The filing feed after FinEdge (task #773, FinLit AI plan C0, docs/finlit-ai/PLAN.md "Never behind"). FinEdge's access ends (finedge_end.py), and FinLit's
filings (the News & filings feed, the results calendar's filings, the Concall Monitor, doc-history and the filing-day job of task #768) come from
its /corp-announcements answers. The FinLit Data platform answers the same request (dataset "announcements", Console > Data source), but how
complete and how fast its answers are was not measured.

The job `filing-feed-check` (light, every hour from 16:00 to 02:00 IST and once at 08:00, never in market hours or the sector job's hours) asks,
for today and yesterday (IST), the market-wide announcement list of that day:
  - from FinEdge itself (routed=False: never the platform), while FinEdge answers; its refusal is recorded as such, never as zero filings;
  - from the platform (the same path and window, its own client and key);
and reads FinLit's own stored filings of that day (feed_items, source "Exchange filing"). Each announcement is kept once per source with the
time this job (or the store) first saw it (`filing_feed_seen`, migration 272), so the sources are compared filing by filing:
  - count, companies, with an exchange link, per day and source (`filing_feed_daily`);
  - the delay from the exchange's own time (the source's announcement time, else the NSE file-name stamp) to first seen;
  - FinEdge's filings the platform does not have (and the other way), by link;
  - a verdict: the platform is "as complete" when, over the last full days both answered, it holds at least COMPLETE_SHARE of FinEdge's
    announcements and its median delay is at most DELAY_SLACK_MIN behind FinEdge's.
It changes no setting: the switch is the team's, in Console > Data source (docs/ops/DATA-SOURCE-CUTOVER.md); the verdict says which.
Public counts at GET /api/jobs/filing-feed; the daily count on the FinLit AI scorecard (Console > FinLit AI)."""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from urllib.parse import urlsplit

from fastapi import Request    # at module level: with "from __future__ import annotations" the route's annotation is looked up here

from . import bsefilings
from .finedge_end import LAST_DAY_TEXT

log = logging.getLogger("finlit.filingfeed")

JOB = "filing-feed-check"
PATH = "/corp-announcements"
IST = timezone(timedelta(hours=5, minutes=30))
SOURCES = ("finedge", "platform", "stored", "exchange")
FILL_FLAG = "filing_feed_fill"     # feature_flags (migration 272): the gap fill from NSE's own list, off until the team switches it on
FILL_BUDGET = 12                   # exchange requests a run at most (robots.txt, the relay's pause; two day lists and their retries)
COMPLETE_SHARE = 0.99          # the platform holds at least this share of FinEdge's announcements of a day
DELAY_SLACK_MIN = 30.0         # ... and is at most this much slower (median minutes from the exchange's time)
VERDICT_DAYS = 3               # the last full days both sources answered
META_LAST = "filing-feed:last"


# ------------------------------------------------------------------------------------------------ pure helpers (tested)
def akey(link: Any, symbol: Any, day: Any, text: Any) -> str:
    """One announcement's key across sources: its exchange link (lower case, no query or fragment); without a link, symbol|date|text."""
    s = str(link or "").strip()
    if s.startswith("http"):
        u = urlsplit(s)
        host = (u.hostname or "").lower()
        host = host.replace("nsearchives.nseindia.in", "nsearchives.nseindia.com")     # the same archive under two names (seen in the stored feed)
        return f"{host}{u.path}".lower()
    return f"{str(symbol or '').upper()}|{day}|{' '.join(str(text or '').split())[:80].lower()}"


NSE_STAMP = re.compile(r"_(\d{2})(\d{2})(\d{4})(\d{2})(\d{2})(\d{2})(?=[_.])")


def nse_stamp(link: str, day: Optional[date] = None) -> Optional[datetime]:
    """The exchange's filing time in an NSE archive file name (..._30102026194557_..., IST), as UTC; None without one or far from `day`."""
    if "nseindia" not in (urlsplit(link or "").hostname or ""):
        return None
    for m in NSE_STAMP.finditer(urlsplit(link).path):
        d, mo, y, h, mi, s = (int(x) for x in m.groups())
        try:
            t = datetime(y, mo, d, h, mi, s, tzinfo=IST)
        except ValueError:
            continue
        if day is None or abs((t.date() - day).days) <= 3:
            return t.astimezone(timezone.utc)
    return None


def exchange_time(item: Dict[str, Any]) -> Optional[datetime]:
    """The exchange's own time of a provider item: its announcement time (IST, with seconds), else the NSE file-name stamp."""
    from .earnings.transcripts import _parse_ts
    raw = str(item.get("announcement_date") or item.get("date") or "").strip()
    if len(raw) > 10:
        t = _parse_ts(raw)
        if t is not None:
            return t.astimezone(timezone.utc)
    return nse_stamp(str(item.get("pdf_file_link") or item.get("link") or ""))


def rows_of(payload: Any, day: date) -> List[Dict[str, Any]]:
    """The announcements of `day` in a provider answer (FinEdge's /corp-announcements shape, which the platform copies)."""
    from .finedge_capture import _longest_list
    from .normalize.events import announcement
    out = []
    for a in _longest_list(payload) or []:
        if not isinstance(a, dict):
            continue
        sym = str(a.get("nse_code") or a.get("stock_symbol") or a.get("symbol") or "").strip().upper()
        link = a.get("pdf_file_link") or a.get("pdf_file_link_hist") or ""
        t = exchange_time(a)
        item = announcement(a)                     # as the per-company loader reads it: the same date, words, category and link
        d = date.fromisoformat(item["date"]) if item else t.astimezone(IST).date() if t else None
        if d != day:
            continue
        codes = [str(a.get(k) or "").strip().upper() for k in ("nse_code", "stock_symbol", "symbol", "bse_code")]
        out.append({"akey": akey(link, sym, d, a.get("description") or a.get("category")), "symbol": sym or None, "exchange_at": t,
                    "link": bool(str(link).startswith("http")), "company": str(a.get("company_name") or a.get("stock_name") or sym)[:200],
                    "codes": [c for c in dict.fromkeys(codes) if c and c != "-"], "feed": item})
    return out


def quantile(xs: Sequence[float], q: float) -> Optional[float]:
    s = sorted(xs)
    if not s:
        return None
    i = (len(s) - 1) * q
    lo, hi = int(i), min(int(i) + 1, len(s) - 1)
    return round(s[lo] + (s[hi] - s[lo]) * (i - lo), 1)


def verdict(days: List[Dict[str, Any]]) -> Dict[str, Any]:
    """From the per-day comparison (newest first): is the platform as complete and as fast as FinEdge? Pure: tested."""
    both = [d for d in days if d.get("finedge", {}).get("status") == "ok" and d.get("platform", {}).get("status") == "ok"
            and d["finedge"].get("announcements")][:VERDICT_DAYS]
    if not both:
        return {"state": "not_measured", "text": "No day yet with answers from both FinEdge and the platform; the switch waits for the measurement."}
    share = sum(d["platformHasOfFinedge"] for d in both) / max(1, sum(d["finedge"]["announcements"] for d in both))
    slow = [d["platform"]["delayMedianMin"] - d["finedge"]["delayMedianMin"] for d in both
            if d["platform"].get("delayMedianMin") is not None and d["finedge"].get("delayMedianMin") is not None]
    behind = max(slow) if slow else None
    ok = share >= COMPLETE_SHARE and (behind is None or behind <= DELAY_SLACK_MIN)
    pct = round(share * 100, 1)
    n = len(both)
    basis = (f"on {n} day(s) measured" + (f" (fewer than {VERDICT_DAYS}: FinEdge ends on {LAST_DAY_TEXT}, so the decision is made on the days there are)"
                                          if n < VERDICT_DAYS else ""))
    if ok:
        text = (f"The platform held {pct}% of FinEdge's announcements {basis}"
                + (f", at most {behind:.0f} min slower" if behind is not None else "") + ": the team can switch Announcements to FinLit Data in Console > Data source.")
    else:
        why = [f"it held {pct}% of FinEdge's announcements (needs {COMPLETE_SHARE * 100:.0f}%)"] if share < COMPLETE_SHARE else []
        if behind is not None and behind > DELAY_SLACK_MIN:
            why.append(f"it was up to {behind:.0f} min slower (allowed {DELAY_SLACK_MIN:.0f})")
        text = (f"Not as complete yet, {basis}: " + "; ".join(why) + ". The gap is listed by day; the gap fill from NSE's own list (switch "
                f"{FILL_FLAG}) adds what FinLit has not stored.")
    return {"state": "complete" if ok else "short", "text": text, "sharePct": pct, "slowerMin": behind, "days": [d["day"] for d in both], "basisDays": n}


def store_verdict(days: List[Dict[str, Any]], today: Optional[date] = None) -> Dict[str, Any]:
    """For #899 (the coordinator's decision of 21 Dec 2026): is what members can see the same as what the platform answered? Over the last
    VERDICT_DAYS full days (before `today`) the platform answered, the share of its announcements of companies FinLit lists that the store holds
    (by exchange link). "complete" needs at least COMPLETE_SHARE. Pure: tested."""
    full = [d for d in days if (today is None or d["day"] < today.isoformat()) and d.get("platform", {}).get("status") == "ok"
            and d.get("platformListed")][:VERDICT_DAYS]
    if not full:
        return {"state": "not_measured", "text": "No full day yet with the platform's answer and the store compared; the next check measures it."}
    listed = sum(d["platformListed"] for d in full)
    held = sum(d.get("storedHasOfPlatform", 0) for d in full)
    share = held / max(1, listed)
    pct = round(share * 100, 1)
    n = len(full)
    lacks = listed - held
    if share >= COMPLETE_SHARE:
        text = f"FinLit's feed held {pct}% of the platform's announcements of listed companies on the last {n} full day(s): members see what the platform answered."
    else:
        text = (f"FinLit's feed held {pct}% of the platform's announcements of listed companies on the last {n} full day(s) ({lacks:,} missing; "
                f"needs {COMPLETE_SHARE * 100:.0f}%). The intraday intake (filing-intake) adds them; the missing ones are listed by day.")
    return {"state": "complete" if share >= COMPLETE_SHARE else "short", "text": text, "sharePct": pct, "missing": lacks,
            "days": [d["day"] for d in full], "basisDays": n}


# ------------------------------------------------------------------------------------------------ the sources
async def ask_finedge(settings: Any, day: date, params: Optional[Dict[str, Any]] = None) -> Tuple[str, Any]:
    """('ok', payload) | ('refused: ...', None) | ('no answer: ...', None) | ('not configured', None). FinEdge itself, never the platform. `params`
    asks something other than the whole market's list of `day` (bsefilings.look: one company over a window)."""
    if not getattr(settings, "finedge_api_key", "") or getattr(settings, "finedge_mode", "live") != "live":
        return "not configured", None
    from .finedge import FinEdgeClient
    try:
        async with FinEdgeClient(settings, routed=False) as c:
            return "ok", await c.get(PATH, params or {"from_date": day.isoformat(), "to_date": day.isoformat()}, timeout=30, retries=2, low=True, max_wait=30)
    except Exception as e:
        msg = str(e)[:160]
        status = getattr(getattr(e, "response", None), "status_code", None) or getattr(e, "status", None)
        if status in (401, 403) or "401" in msg or "403" in msg:
            return f"refused: {type(e).__name__} {status or ''}".strip(), None
        return f"no answer: {type(e).__name__}", None


async def ask_platform(settings: Any, day: date, client: Any = None, params: Optional[Dict[str, Any]] = None) -> Tuple[str, Any]:
    from . import dataplatform as dp
    if client is None and not dp.platform_configured(settings):
        return "not configured", None
    own = client is None
    c = client or dp.platform_client(settings)
    try:
        status, payload, _src = await dp.ask_platform_full(c, PATH, params or {"from_date": day.isoformat(), "to_date": day.isoformat()})
    finally:
        if own:
            await c.aclose()
    if status is None:
        return "no answer", None
    if status in (401, 403):
        return f"refused: HTTP {status}", None
    if status >= 400:
        return f"no answer: HTTP {status}", None
    return "ok", payload


def stored_key(r: Any, day: date) -> str:
    """The akey of a stored filing. With no link the key is the filing's words, and the feed's title of a long (or very short) description starts
    with its category (feed.rows_from_announcements): that start is taken off, so the key is the one the source's own row has. Pure: tested."""
    title, cat = str(r["title"] or ""), f"{r['category'] or ''}: "
    rest = title[len(cat):] if len(cat) > 2 and title.startswith(cat) else ""
    return akey(r["link"], r["symbol"], day, rest if rest and not 10 <= len(rest) < 130 else title)


async def stored_rows(conn: Any, day: date) -> List[Dict[str, Any]]:
    from .feed import FILING_SOURCE
    rows = await conn.fetch("SELECT symbol, link, title, category, item_date, min(created_at) AS first FROM feed_items WHERE source = $1 AND item_date = $2 "
                            "GROUP BY symbol, link, title, category, item_date", FILING_SOURCE, day)
    out: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        k = stored_key(r, day)
        if k not in out or r["first"] < out[k]["first_seen"]:
            out[k] = {"akey": k, "symbol": r["symbol"], "exchange_at": nse_stamp(r["link"] or "", day), "first_seen": r["first"],
                      "link": bool(str(r["link"] or "").startswith("http"))}
    return list(out.values())


# ------------------------------------------------------------------------------------------------ the gap fill (switch filing_feed_fill)
def nse_rows(items: Iterable[dict], day: date) -> List[Dict[str, Any]]:
    """NSE's announcement list shape (symbol, sm_name, desc, attchmntText, attchmntFile, an_dt "18-Dec-2026 17:02:11") -> the day's rows, each
    with what the feed stores. Pure: tested."""
    from .earnings.transcripts import _parse_ts
    out = []
    for a in items or []:
        if not isinstance(a, dict):
            continue
        sym = str(a.get("symbol") or "").strip().upper()
        t = _parse_ts(a.get("an_dt") or a.get("sort_date"))
        if not sym or t is None or t.date() != day:
            continue
        link = str(a.get("attchmntFile") or "").strip()
        text = " ".join(str(a.get("attchmntText") or "").split()) or str(a.get("desc") or "")
        out.append({"akey": akey(link, sym, day, text), "symbol": sym, "company": str(a.get("sm_name") or sym)[:200],
                    "exchange_at": t.astimezone(timezone.utc), "link": link.startswith("http"),
                    "feed": {"date": day.isoformat(), "category": str(a.get("desc") or "General")[:80], "description": text[:1000],
                             "link": link if link.startswith("https://") else None}})
    return out


async def fill_on(store: Any) -> bool:
    try:
        async with store.pool.acquire() as conn:
            return bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", FILL_FLAG))
    except Exception:
        return False


async def fill(store: Any, days: Sequence[date], fetcher: Any = None) -> Dict[str, Any]:
    """While the switch is on: NSE's own list of each day (through the server's exchange relay when NSE refuses the server; robots.txt obeyed),
    counted as the source `exchange`, and each filing of a listed company FinLit has not stored (by its exchange link, else symbol, date and
    text) added to the feed as an exchange filing. Never raises; a refusal is kept with its reason."""
    if not await fill_on(store):
        return {"state": "off", "note": f"switch {FILL_FLAG} is off (Console > Data health > Feature switches)"}
    from .earnings.transcripts import Blocked, BudgetSpent, FetchFailed, Fetcher
    from .feed import FILING_SOURCE, save_announcements
    own = fetcher is None
    f = fetcher or Fetcher(budget=FILL_BUDGET)
    rep: Dict[str, Any] = {"state": "on", "days": {}}
    now = datetime.now(timezone.utc)
    try:
        for day in days:
            try:
                items = await f.nse_announcements(None, day, day)
            except (Blocked, BudgetSpent, FetchFailed) as e:
                rep["days"][day.isoformat()] = {"status": f"refused: {str(e)[:120] or type(e).__name__}"}
                continue
            rows = nse_rows(items, day)
            async with store.pool.acquire() as conn:
                await _keep(conn, "exchange", day, rows, now)
                await _daily(conn, day, "exchange", "ok")
                have = {akey(r["link"], r["symbol"], day, r["title"]) for r in await conn.fetch(
                    "SELECT symbol, link, title FROM feed_items WHERE source = $1 AND item_date = $2", FILING_SOURCE, day)}
                listed = {r["symbol"] for r in await conn.fetch("SELECT symbol FROM companies WHERE symbol = ANY($1::text[])",
                                                                sorted({r["symbol"] for r in rows}))}
                missing = [r for r in rows if r["akey"] not in have and r["symbol"] in listed]
                by: Dict[str, List[Dict[str, Any]]] = {}
                for r in missing:
                    by.setdefault(r["symbol"], []).append(r)
                added = 0
                for sym, rs in by.items():
                    added += await save_announcements(conn, sym, rs[0]["company"], [r["feed"] for r in rs])
            rep["days"][day.isoformat()] = {"status": "ok", "listed": len(rows), "missingFromStore": len(missing), "added": added,
                                            "notListedHere": sum(1 for r in rows if r["symbol"] not in listed)}
    finally:
        if own:
            await f.aclose()
    return rep


# ------------------------------------------------------------------------------------------------ BSE-only companies (switch filing_feed_bse)
BSE_FLAG = "filing_feed_bse"       # feature_flags (migration 321): BSE's own list for the companies listed only on BSE, off until the team turns it on
BSE_PAGES = 30                     # pages of BSE's day list a run at most (50 rows a page: about 1,500 announcements)
SAME_FILING_MIN = 10               # one company's filings this close in time with the same words count as the same filing (NSE and BSE copies)


def bse_rows(items: Iterable[dict], day: date) -> List[Dict[str, Any]]:
    """BSE's announcement list shape -> the day's rows with what the feed stores. Pure: tested. UNVERIFIED shape: unknown keys give no rows."""
    from .earnings.transcripts import BSE_ATTACH
    out = []
    for a in items or []:
        if not isinstance(a, dict):
            continue
        code = str(a.get("SCRIP_CD") or "").strip()
        raw = str(a.get("DT_TM") or a.get("NEWS_DT") or "").strip()
        try:
            t = datetime.fromisoformat(raw[:19]).replace(tzinfo=IST)
        except ValueError:
            continue
        if not code or t.date() != day:
            continue
        att = str(a.get("ATTACHMENTNAME") or "").strip()
        link = BSE_ATTACH + att if att and "/" not in att and att.lower().endswith(".pdf") else ""
        text = " ".join(str(a.get("HEADLINE") or a.get("NEWSSUB") or "").split())
        out.append({"code": code, "company": str(a.get("SLONGNAME") or code)[:200], "exchange_at": t.astimezone(timezone.utc),
                    "akey": akey(link, code, day, text), "words": text.lower()[:80],
                    "feed": {"date": day.isoformat(), "category": str(a.get("CATEGORYNAME") or a.get("SUBCATNAME") or "General")[:80],
                             "description": text[:1000], "link": link or None}})
    return out


async def bse_fill(store: Any, days: Sequence[date], fetcher: Any = None) -> Dict[str, Any]:
    """While the switch is on: BSE's own list of each day, and each filing of a company FinLit lists only on BSE (companies.bse_code with no NSE
    code) that the store lacks added to the feed under that company's FinLit symbol, de-duplicated by link and by company, time (SAME_FILING_MIN)
    and words. Never raises; a refusal (robots.txt, 403 also through the relay) is kept with its reason."""
    try:
        async with store.pool.acquire() as conn:
            on = bool(await conn.fetchval("SELECT enabled FROM feature_flags WHERE name = $1", BSE_FLAG))
    except Exception:
        on = False
    if not on:
        return {"state": "off", "note": f"switch {BSE_FLAG} is off (Console > Data health > Feature switches)"}
    from .earnings.transcripts import Blocked, BudgetSpent, FetchFailed, Fetcher
    from .feed import FILING_SOURCE, save_announcements
    own = fetcher is None
    f = fetcher or Fetcher(budget=BSE_PAGES * 2 + 6)
    rep: Dict[str, Any] = {"state": "on", "days": {}}
    try:
        for day in days:
            rows: List[Dict[str, Any]] = []
            status = "ok"
            for page in range(1, BSE_PAGES + 1):
                try:
                    items, total = await f.bse_announcements(day, page)
                except (Blocked, BudgetSpent, FetchFailed) as e:
                    status = f"refused: {str(e)[:120] or type(e).__name__}"
                    break
                rows += bse_rows(items, day)
                if not items or (total is not None and page * 50 >= total):
                    break
            async with store.pool.acquire() as conn:
                only = {r["bse_code"]: (r["symbol"], r["name"]) for r in await conn.fetch(
                    "SELECT symbol, name, bse_code FROM companies WHERE bse_code = ANY($1::text[]) AND coalesce(nse_code, '') = ''",
                    sorted({r["code"] for r in rows}))}
                mine = [r for r in rows if r["code"] in only]
                have = await conn.fetch("SELECT symbol, link, title, created_at FROM feed_items WHERE source = $1 AND item_date = $2 AND symbol = ANY($3::text[])",
                                        FILING_SOURCE, day, sorted({only[r["code"]][0] for r in mine}))
                links = {akey(h["link"], h["symbol"], day, h["title"]) for h in have}
                added = 0
                for r in mine:
                    sym, name = only[r["code"]]
                    if r["akey"] in links or any(h["symbol"] == sym and r["words"][:40] in (h["title"] or "").lower() for h in have):
                        continue
                    added += await save_announcements(conn, sym, name or r["company"], [r["feed"]])
            rep["days"][day.isoformat()] = {"status": status, "listed": len(rows), "bseOnlyCompanies": len({r["code"] for r in mine}),
                                            "bseOnlyFilings": len(mine), "added": added}
    finally:
        if own:
            await f.aclose()
    return rep


# ------------------------------------------------------------------------------------------------ the job
async def _keep(conn: Any, source: str, day: date, rows: Iterable[Dict[str, Any]], now: datetime) -> int:
    rows = list(rows)
    if not rows:
        return 0
    await conn.executemany(
        "INSERT INTO filing_feed_seen (source, akey, symbol, day, exchange_at, first_seen) VALUES ($1, $2, $3, $4, $5, $6) "
        "ON CONFLICT (source, akey) DO UPDATE SET first_seen = least(filing_feed_seen.first_seen, EXCLUDED.first_seen), "
        "exchange_at = coalesce(filing_feed_seen.exchange_at, EXCLUDED.exchange_at)",
        [(source, r["akey"], r["symbol"], day, r["exchange_at"], r.get("first_seen") or now) for r in rows])
    return len(rows)


async def _daily(conn: Any, day: date, source: str, status: str) -> Dict[str, Any]:
    r = await conn.fetchrow(
        "SELECT count(*) AS n, count(DISTINCT symbol) AS c, count(*) FILTER (WHERE akey LIKE '%/%') AS l, "
        "percentile_cont(0.5) WITHIN GROUP (ORDER BY extract(epoch FROM first_seen - exchange_at) / 60) "
        "    FILTER (WHERE exchange_at IS NOT NULL AND first_seen >= exchange_at) AS med, "
        "percentile_cont(0.9) WITHIN GROUP (ORDER BY extract(epoch FROM first_seen - exchange_at) / 60) "
        "    FILTER (WHERE exchange_at IS NOT NULL AND first_seen >= exchange_at) AS p90 "
        "FROM filing_feed_seen WHERE source = $1 AND day = $2", source, day)
    row = {"announcements": int(r["n"]), "companies": int(r["c"]), "withLink": int(r["l"]),
           "delayMedianMin": round(float(r["med"]), 1) if r["med"] is not None else None,
           "delayP90Min": round(float(r["p90"]), 1) if r["p90"] is not None else None, "status": status}
    await conn.execute(
        "INSERT INTO filing_feed_daily (day, source, announcements, companies, with_link, delay_median_min, delay_p90_min, status, checked_at) "
        "VALUES ($1,$2,$3,$4,$5,$6,$7,$8, now()) ON CONFLICT (day, source) DO UPDATE SET announcements = EXCLUDED.announcements, "
        "companies = EXCLUDED.companies, with_link = EXCLUDED.with_link, delay_median_min = EXCLUDED.delay_median_min, "
        "delay_p90_min = EXCLUDED.delay_p90_min, status = CASE WHEN EXCLUDED.status = 'ok' OR filing_feed_daily.status IS DISTINCT FROM 'ok' "
        "THEN EXCLUDED.status ELSE filing_feed_daily.status END, checked_at = now()",
        day, source, row["announcements"], row["companies"], row["withLink"], row["delayMedianMin"], row["delayP90Min"], status)
    return row


async def run(store: Any, settings: Any, today: Optional[date] = None, platform_client: Any = None, finedge: Any = None,
              fill_fetcher: Any = None) -> Dict[str, Any]:
    """One check: today and yesterday (IST), each source asked once. Never raises for a source: its status says what happened."""
    started = time.monotonic()
    today = today or datetime.now(IST).date()
    now = datetime.now(timezone.utc)
    ask_fe = finedge or ask_finedge
    rep: Dict[str, Any] = {"days": {}}
    for day in (today, today - timedelta(days=1)):
        got: Dict[str, Any] = {}
        st_fe, p_fe = await ask_fe(settings, day)
        st_pl, p_pl = await ask_platform(settings, day, platform_client)
        async with store.pool.acquire() as conn:
            got["finedge"] = await _keep(conn, "finedge", day, rows_of(p_fe, day), now) if st_fe == "ok" else None
            pl_rows = rows_of(p_pl, day) if st_pl == "ok" else []
            got["platform"] = len(pl_rows) if st_pl == "ok" else None
            if pl_rows:
                # 24 Dec 2026 (for #899): the evening's filings are stored the same evening, from the list just asked for (no extra request).
                # Before, this check only counted them: on 23 Dec the platform had 627 and the feed 49.
                try:
                    async with conn.transaction():
                        got["added"] = (await _intake_day(conn, day, pl_rows, now))["added"]
                except Exception as e:            # the counts are kept whatever the storing does
                    log.exception("filing-feed: the day's filings were not stored")
                    got["addError"] = type(e).__name__
                    await _keep(conn, "platform", day, pl_rows, now)
            got["stored"] = await _keep(conn, "stored", day, await stored_rows(conn, day), now)
            for src, st in (("finedge", st_fe), ("platform", st_pl), ("stored", "ok")):
                await _daily(conn, day, src, st)
        rep["days"][day.isoformat()] = {"finedge": st_fe, "platform": st_pl, "seen": got}
    try:
        rep["fill"] = await fill(store, [today, today - timedelta(days=1)], fill_fetcher)
    except Exception as e:                    # the measurement above is kept whatever the fill does
        log.exception("filing-feed: the gap fill failed")
        rep["fill"] = {"state": "error", "error": type(e).__name__}
    try:
        rep["bse"] = await bse_fill(store, [today, today - timedelta(days=1)], fill_fetcher)
    except Exception as e:                    # task #793: BSE-only companies; never stops the rest
        log.exception("filing-feed: the BSE fill failed")
        rep["bse"] = {"state": "error", "error": type(e).__name__}
    async with store.pool.acquire() as conn:
        try:
            rep["bseHeld"] = await bsefilings.refresh(conn, today)     # task #946: once a run; every page reads the kept row
        except Exception as e:
            log.exception("filing-feed: the BSE-only count failed")
            rep["bseHeld"] = {"state": "error", "error": type(e).__name__}
        rep["summary"] = await summary(conn, today)
    rep["seconds"] = round(time.monotonic() - started, 1)
    rep["at"] = now.isoformat(timespec="seconds")
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET "
                               "body = EXCLUDED.body, updated_at = now()", META_LAST, json.dumps(rep, default=str))
    except Exception:
        log.warning("filing-feed: the run summary was not kept", exc_info=True)
    return rep


# ------------------------------------------------------------------------------------------------ the intraday intake (for #899)
INTAKE_JOB = "filing-intake"
INTAKE_META = "filing-intake:last"
INTAKE_EVERY_MIN = 30
CATCHUP_DAYS = 3                   # the first run of a day also asks the days before it: the evening's and the weekend's filings
# the days the store missed, once each: 19 Dec held 87 of 218; 21, 22 and 23 Dec held 124 of 454, 141 of 536 and 49 of 627 (24 Dec 2026, for #899)
BACKFILL_DAYS = tuple(date(2026, 12, d) for d in range(19, 25))


async def _listed(conn: Any, rows: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, str]]:
    """The rows under FinLit's own company symbol, and those companies' names. A row's codes are tried in order (its NSE code, its symbol, its BSE
    code) against companies.symbol first, then the companies' NSE and BSE codes. A row of no listed company keeps its own symbol."""
    codes = sorted({c for r in rows for c in r["codes"]})
    found = await conn.fetch("SELECT symbol, name, nse_code, bse_code FROM companies WHERE symbol = ANY($1::text[]) OR nse_code = ANY($1::text[]) "
                             "OR bse_code = ANY($1::text[]) ORDER BY symbol", codes)
    names = {c["symbol"]: c["name"] for c in found}
    other: Dict[str, str] = {}
    for c in found:
        for code in (c["nse_code"], c["bse_code"]):
            if code:
                other.setdefault(code.strip().upper(), c["symbol"])
    out = []
    for r in rows:
        sym = next((c for c in r["codes"] if c in names), None) or next((other[c] for c in r["codes"] if c in other), None)
        if sym and sym != r["symbol"]:
            f = r["feed"] or {}
            r = {**r, "symbol": sym, "akey": r["akey"] if r["link"] else akey("", sym, f.get("date"), f.get("description") or f.get("category"))}
        out.append(r)
    return out, names


async def _intake_day(conn: Any, day: date, rows: List[Dict[str, Any]], now: datetime) -> Dict[str, Any]:
    """The platform's rows of one day into the feed: every filing of a company FinLit lists that the store lacks, with no limit per company. A
    filing with a link is matched by its link, one without by the feed's own key (feed.dedupe_key), which the per-company loader makes too."""
    from .feed import FILING_SOURCE, dedupe_key, save_announcements
    rows, names = await _listed(conn, rows)
    await _keep(conn, "platform", day, rows, now)
    stored = await conn.fetch("SELECT symbol, link, title, category, dedupe FROM feed_items WHERE source = $1 AND item_date = $2", FILING_SOURCE, day)
    seen = {stored_key(r, day) for r in stored if str(r["link"] or "").startswith("http")} | {r["dedupe"] for r in stored}
    by: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        f = r["feed"]
        if r["symbol"] not in names or not f:
            continue
        keys = {dedupe_key(r["symbol"], f["date"], " ".join(f["description"].split()), f["link"])} | ({r["akey"]} if f["link"] else set())
        if not keys & seen:
            by.setdefault(r["symbol"], []).append(r)
        seen |= keys
    added = 0
    for sym, rs in by.items():
        await save_announcements(conn, sym, names[sym] or rs[0]["company"], [r["feed"] for r in rs])
        added += len(rs)
    await _keep(conn, "stored", day, await stored_rows(conn, day), now)
    await _daily(conn, day, "platform", "ok")
    await _daily(conn, day, "stored", "ok")
    return {"status": "ok", "platform": len(rows), "added": added, "notListedHere": sum(1 for r in rows if r["symbol"] not in names),
            "noLink": sum(1 for r in rows if r["symbol"] in names and not r["link"])}


async def intake(store: Any, settings: Any, today: Optional[date] = None, platform_client: Any = None) -> Dict[str, Any]:
    """One intake run: the platform's announcement list of today (and, on the day's first run, of the CATCHUP_DAYS before it; and of each
    BACKFILL_DAYS day not done yet), each filing of a listed company the store lacks written to the feed with its metadata and exchange link
    if it has one (no file is read: the words and the passages stay with filing-text and filing-day after hours). Never raises for the platform: a day it
    does not answer is kept with its status and asked again at the next run."""
    started = time.monotonic()
    today = today or datetime.now(IST).date()
    now = datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        raw = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", INTAKE_META)
    meta = (json.loads(raw) if isinstance(raw, str) else raw) or {}
    done = set(meta.get("backfilled") or [])
    days = [today]
    if meta.get("caughtUp") != today.isoformat():
        days += [today - timedelta(days=i) for i in range(1, CATCHUP_DAYS + 1)]
    days += [d for d in BACKFILL_DAYS if d < today and d.isoformat() not in done and d not in days]
    rep: Dict[str, Any] = {"days": {}}
    for day in days:
        st, payload = await ask_platform(settings, day, platform_client)
        if st != "ok":
            rep["days"][day.isoformat()] = {"status": st}
            continue
        async with store.pool.acquire() as conn:
            rep["days"][day.isoformat()] = await _intake_day(conn, day, rows_of(payload, day), now)
        if day in BACKFILL_DAYS:
            done.add(day.isoformat())
    caught = all(rep["days"].get((today - timedelta(days=i)).isoformat(), {}).get("status") == "ok" for i in range(1, CATCHUP_DAYS + 1))
    rep["caughtUp"] = today.isoformat() if caught or meta.get("caughtUp") == today.isoformat() else meta.get("caughtUp")
    rep["backfilled"] = sorted(done)
    rep["added"] = sum(d.get("added", 0) for d in rep["days"].values())
    rep["seconds"] = round(time.monotonic() - started, 1)
    rep["at"] = now.isoformat(timespec="seconds")
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET "
                           "body = EXCLUDED.body, updated_at = now()", INTAKE_META, json.dumps(rep, default=str))
    _cache.clear()
    return rep


async def summary(conn: Any, today: date, days: int = 7) -> Dict[str, Any]:
    """Per day (newest first): each source's counts and delays, what FinEdge had that the platform did not (and the other way), and how much of
    the exchange's filings FinLit stored; then the verdict."""
    daily = await conn.fetch("SELECT * FROM filing_feed_daily WHERE day >= $1 ORDER BY day DESC", today - timedelta(days=days - 1))
    by: Dict[date, Dict[str, Any]] = {}
    for r in daily:
        by.setdefault(r["day"], {})[r["source"]] = {"announcements": r["announcements"], "companies": r["companies"], "withLink": r["with_link"],
                                                    "delayMedianMin": r["delay_median_min"], "delayP90Min": r["delay_p90_min"], "status": r["status"],
                                                    "checkedAt": r["checked_at"].isoformat(timespec="minutes")}
    out = []
    for day in sorted(by, reverse=True):
        x = await conn.fetchrow(
            "SELECT count(*) FILTER (WHERE f.akey IS NOT NULL AND p.akey IS NOT NULL) AS both, "
            "count(*) FILTER (WHERE f.akey IS NOT NULL AND p.akey IS NULL) AS fe_only, count(*) FILTER (WHERE f.akey IS NULL AND p.akey IS NOT NULL) AS pl_only "
            "FROM (SELECT akey FROM filing_feed_seen WHERE source = 'finedge' AND day = $1) f "
            "FULL JOIN (SELECT akey FROM filing_feed_seen WHERE source = 'platform' AND day = $1) p USING (akey)", day)
        miss = [r["symbol"] for r in await conn.fetch(
            "SELECT DISTINCT f.symbol FROM filing_feed_seen f WHERE f.source = 'finedge' AND f.day = $1 AND f.symbol IS NOT NULL AND NOT EXISTS "
            "(SELECT 1 FROM filing_feed_seen p WHERE p.source = 'platform' AND p.akey = f.akey) ORDER BY 1 LIMIT 15", day)]
        # for #899: the platform's announcements of companies FinLit lists, and how many of them the store holds (what members can see)
        y = await conn.fetchrow(
            "SELECT count(*) AS listed, count(s.akey) AS held FROM filing_feed_seen p JOIN companies c ON c.symbol = p.symbol "
            "LEFT JOIN filing_feed_seen s ON s.source = 'stored' AND s.akey = p.akey WHERE p.source = 'platform' AND p.day = $1", day)
        lack = [r["symbol"] for r in await conn.fetch(
            "SELECT DISTINCT p.symbol FROM filing_feed_seen p JOIN companies c ON c.symbol = p.symbol WHERE p.source = 'platform' AND p.day = $1 "
            "AND NOT EXISTS (SELECT 1 FROM filing_feed_seen s WHERE s.source = 'stored' AND s.akey = p.akey) ORDER BY 1 LIMIT 15", day)]
        out.append({"day": day.isoformat(), **{s: by[day].get(s, {}) for s in SOURCES},
                    "platformHasOfFinedge": int(x["both"] or 0), "finedgeOnly": int(x["fe_only"] or 0), "platformOnly": int(x["pl_only"] or 0),
                    "finedgeOnlyCompanies": miss, "platformListed": int(y["listed"] or 0), "storedHasOfPlatform": int(y["held"] or 0),
                    "storeLacks": int((y["listed"] or 0) - (y["held"] or 0)), "storeLacksCompanies": lack})
    # for #899: "complete" means members see what the platform answered (the store against the platform); the platform against FinEdge is kept
    # task #946: ... and never "complete" while the filings of BSE-only companies do not arrive (the source's own hole cannot show in the store
    # against the source)
    bse = await bsefilings.read(conn)
    return {"days": out, "verdict": bsefilings.with_bse(store_verdict(out, today), bse), "platformVsFinedge": verdict(out), "bseOnly": bse or {"state": "not_measured"}}


async def has_work(store: Any) -> Optional[bool]:
    """The probe: today's check is older than an hour (the job's hours are kept by its time rule)."""
    try:
        async with store.pool.acquire() as conn:
            last = await conn.fetchval("SELECT max(checked_at) FROM filing_feed_daily WHERE day = $1", datetime.now(IST).date())
        return last is None or (datetime.now(timezone.utc) - last) > timedelta(minutes=55)
    except Exception:
        log.exception("filing-feed probe")
        return None


# ------------------------------------------------------------------------------------------------ GET /api/jobs/filing-feed (public counts)
_cache: Dict[str, Any] = {}


async def status(store: Any) -> Dict[str, Any]:
    hit = _cache.get("v")
    if hit and time.monotonic() - hit[0] < 60:
        return hit[1]
    async with store.pool.acquire() as conn:
        body = {"job": JOB, "asOf": datetime.now(timezone.utc).isoformat(timespec="seconds"), **await summary(conn, datetime.now(IST).date()),
                "rules": {"sources": "FinEdge itself (while it answers), the FinLit Data platform (the same request), and FinLit's own stored filings",
                          "complete": f"FinLit's feed (what members see) holds at least {COMPLETE_SHARE * 100:.0f}% of the platform's announcements of "
                                      f"companies FinLit lists, by exchange link, over the last {VERDICT_DAYS} full days the platform answered (for #899)",
                          "bseOnly": f"filings of companies listed only on BSE, counted per trading day: a day is held when they are at least {bsefilings.FLOOR_SHARE * 100:.0f}% of "
                                     f"that day's NSE filings; {bsefilings.ALARM_DAYS} trading days in a row not held and the feed is not complete (task #946)",
                          "platformVsFinedge": f"the platform held at least {COMPLETE_SHARE * 100:.0f}% of FinEdge's announcements over the last "
                                               f"{VERDICT_DAYS} full days both answered, and was at most {DELAY_SLACK_MIN:.0f} min slower (median from the exchange's time)",
                          "intake": f"filing-intake: every {INTAKE_EVERY_MIN} minutes in market hours, the platform's list of the day (each announcement's "
                                    "company, time, category, words and exchange link; no file is read) and each filing of a listed company the store "
                                    "lacks added to the feed; its first run of a day also asks the days before (evening and weekend filings)",
                          "switch": "Console > Data source, by the team (docs/ops/DATA-SOURCE-CUTOVER.md); this job changes no setting",
                          "gapFill": f"switch {FILL_FLAG} (Console > Data health > Feature switches), off until the team turns it on: NSE's own list "
                                     "of the day (through the server's exchange relay when NSE refuses the server), counted as `exchange`, and each "
                                     "filing of a listed company FinLit has not stored added to the feed",
                          "hours": "the check: every hour from 16:00 to 02:00 IST and at 08:00, never in market hours or the sector job's hours; it stores what the feed lacks too; "
                                   f"the intake: every {INTAKE_EVERY_MIN} minutes in market hours"}}
    _cache["v"] = (time.monotonic(), body)
    return body


def _router() -> Any:
    from fastapi import APIRouter
    from fastapi.responses import Response

    from .auth.routes import NO_STORE
    r = APIRouter(prefix="/api")

    @r.get("/jobs/filing-feed")
    async def public_status(request: Request) -> Response:
        """Counts and measured minutes only: never an announcement's text or a key."""
        try:
            body = await status(request.app.state.store)
        except Exception as e:
            log.warning("filing-feed status not read: %s", type(e).__name__)
            body = {"job": JOB, "error": f"the filing feed's status could not be read just now ({type(e).__name__})"}
        return Response(content=json.dumps(body, default=str), media_type="application/json", headers=NO_STORE)

    return r


router = _router()
