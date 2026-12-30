"""Task #946: up to which day FinLit holds the filings of companies listed only on BSE.

Measured 27 Dec 2026: those filings reach FinLit in patches (none from 1 Oct to 30 Nov on the days checked, about 110 to 170 a day from 4 to 10 Dec, none after),
while NSE's arrive every day. Nothing said so: the filing check compares FinLit with its source only, and a source's own hole cannot show there.

  - The filing-feed-check job counts the stored filings once a run, per day: the ones with an NSE link, and the BSE-only companies' with a BSE link
    (`refresh`), and keeps the result as one row, flows_meta `bse-filings:held`. No page counts anything: every reader takes that row (`held`).
  - A trading day counts as held when the BSE-only filings are at least FLOOR_SHARE of that day's NSE filings (a usual day has a fifth or more).
  - ALARM_DAYS trading days in a row not held, while NSE filings arrive, is an alarm: /api/jobs/filing-feed no longer says "complete" and the
    freshness check calls the dataset stale (freshness.py), which alerts the team.
  - The company page, News & filings and FinLit AI say up to which day a BSE-only company's filings are held (`public`), so a quiet list is never
    read as "the company filed nothing"."""

from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

log = logging.getLogger("finlit.bsefilings")

IST = timezone(timedelta(hours=5, minutes=30))
META = "bse-filings:held"
LOOKBACK_DAYS = 200
MIN_NSE = 100          # a day with fewer NSE filings is not judged (a holiday, or the feed itself is behind: another check's matter)
FLOOR_SHARE = 0.10     # BSE-only filings against NSE's of the same day: 0.2 to 1.6 on days that arrived, at most 0.03 on days that did not
ALARM_DAYS = 2         # trading days in a row
KEPT_S = 300           # a process reads the kept row at most once in this time
# Listed on BSE and not on NSE: every NSE symbol has a letter, and the company list keeps '', '-' or nothing where there is none
BSE_ONLY = "coalesce({0}.bse_code, '') ~ '^[0-9]+$' AND coalesce({0}.nse_code, '') !~ '[A-Za-z]'"


# ------------------------------------------------------------------------------------------------ pure (tested)
def trading_day(d: date) -> bool:
    from .finedge_capture import exchange_holidays
    return d.weekday() < 5 and d not in exchange_holidays()


def today_ist() -> date:
    return datetime.now(IST).date()


def say(d: Any) -> str:
    d = d if isinstance(d, date) else date.fromisoformat(str(d)[:10])
    return f"{d.day} {d:%b %Y}"


def measure(counts: Iterable[Tuple[date, int, int]], today: date) -> Dict[str, Any]:
    """(day, NSE filings, BSE-only filings) -> the newest trading day held, how many trading days since are not, and the earlier holes of
    ALARM_DAYS trading days or more between held days. Today is still filling and is not judged."""
    days = [(d, n, b) for d, n, b in sorted(counts) if d < today and trading_day(d) and n >= MIN_NSE]
    if not days:
        return {"state": "not_measured"}
    ok = [b >= max(1, FLOOR_SHARE * n) for _, n, b in days]
    last = max((i for i, x in enumerate(ok) if x), default=None)
    gaps, run = [], []
    for i in range(ok.index(True), last) if last is not None else ():
        if not ok[i]:
            run.append(days[i][0])
        elif run:
            gaps.append(run)
            run = []
    if run:
        gaps.append(run)
    missing = len(days) - 1 - last if last is not None else len(days)
    return {"state": "missing" if missing >= ALARM_DAYS else "arriving", "heldUntil": days[last][0].isoformat() if last is not None else None,
            "missingDays": missing, "checkedTo": days[-1][0].isoformat(),
            "gaps": [{"from": g[0].isoformat(), "to": g[-1].isoformat()} for g in gaps if len(g) >= ALARM_DAYS],
            "lastDays": [{"day": d.isoformat(), "nse": n, "bseOnly": b} for d, n, b in reversed(days[-5:])]}


def text_of(m: Optional[Dict[str, Any]]) -> Optional[str]:
    """What a reader is told on a BSE-only company; None when nothing was measured."""
    if not m or m.get("state") not in ("missing", "arriving"):
        return None
    if not m.get("heldUntil"):
        return "This company's filings go to BSE, not NSE, and FinLit does not hold its recent BSE filings. A filing missing here does not mean the company filed nothing."
    out = f"This company's filings go to BSE, not NSE. FinLit holds BSE filings up to {say(m['heldUntil'])}"
    gaps = [f"{say(g['from'])} to {say(g['to'])}" for g in m.get("gaps") or []]
    if m["state"] == "missing":
        out += ", and newer ones are not here yet"
    out += "."
    if gaps:
        out += f" Most of those from {' and from '.join(gaps)} are missing."
    if m["state"] == "missing" or gaps:
        out += " A filing missing here does not mean the company filed nothing."
    return out


def alarm_text(m: Optional[Dict[str, Any]]) -> Optional[str]:
    """The team's line when the alarm is on, else None."""
    if not m or m.get("state") != "missing":
        return None
    d = m["lastDays"][0]
    held = f"the last day held is {m['heldUntil']}" if m.get("heldUntil") else f"no day held in the last {LOOKBACK_DAYS} days"
    return (f"Filings of BSE-only companies have not arrived for {m['missingDays']} trading days in a row, while NSE's did ({d['day']}: {d['bseOnly']:,} against "
            f"{d['nse']:,}); {held} (task #946).")


def with_bse(verdict: Dict[str, Any], m: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """The filing check's verdict, never "complete" while BSE-only filings do not arrive. The measured share of the source's list stays."""
    line = alarm_text(m)
    if not line:
        return verdict
    return {**verdict, "state": "short", "bseOnlyMissing": True, "text": f"{line} {verdict.get('text') or ''}".strip()}


# ------------------------------------------------------------------------------------------------ the row
COUNT_SQL = ("SELECT f.item_date AS day, count(*) FILTER (WHERE f.link ILIKE '%nseindia.%') AS nse, "
             f"count(*) FILTER (WHERE f.link ILIKE '%bseindia.com/%' AND {BSE_ONLY.format('c')}) AS bse "
             "FROM feed_items f JOIN companies c ON c.symbol = f.symbol WHERE f.source = $1 AND f.item_date BETWEEN $2 AND $3 GROUP BY 1")     # nosec B608 - BSE_ONLY is a constant of this module; every value is a parameter


async def refresh(conn: Any, today: date) -> Dict[str, Any]:
    """One count of the stored filings (the filing-feed-check job, never a page), kept as one row."""
    from .feed import FILING_SOURCE
    rows = await conn.fetch(COUNT_SQL, FILING_SOURCE, today - timedelta(days=LOOKBACK_DAYS), today)     # nosec B608 - constants only
    m = {**measure([(r["day"], r["nse"], r["bse"]) for r in rows], today), "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    await conn.execute("INSERT INTO flows_meta (key, body, updated_at) VALUES ($1, $2::jsonb, now()) ON CONFLICT (key) DO UPDATE SET "
                       "body = EXCLUDED.body, updated_at = now()", META, json.dumps(m))
    _kept.clear()
    return m


async def read(conn: Any) -> Optional[Dict[str, Any]]:
    raw = await conn.fetchval("SELECT body FROM flows_meta WHERE key = $1", META)
    return json.loads(raw) if isinstance(raw, str) else raw


_kept: Dict[int, Tuple[float, Optional[Dict[str, Any]]]] = {}


async def held(pool: Any) -> Optional[Dict[str, Any]]:
    hit = _kept.get(id(pool))
    if hit and time.monotonic() - hit[0] < KEPT_S:
        return hit[1]
    async with pool.acquire() as conn:
        m = await read(conn)
    _kept[id(pool)] = (time.monotonic(), m)
    return m


async def for_symbols(pool: Any, symbols: Sequence[str]) -> Dict[str, Dict[str, Any]]:
    """{symbol: {heldUntil, missing, text}} for the BSE-only companies among `symbols`. Empty when nothing was measured, or on a fault (logged): a
    page never fails for this line."""
    try:
        m = await held(pool)
        text = text_of(m)
        if not text or not symbols:
            return {}
        async with pool.acquire() as conn:
            rows = await conn.fetch(f"SELECT c.symbol FROM companies c WHERE c.symbol = ANY($1::text[]) AND {BSE_ONLY.format('c')}", list(symbols))   # nosec B608
        return {r["symbol"]: {"heldUntil": m.get("heldUntil"), "missing": m["state"] == "missing", "text": text} for r in rows}
    except Exception:
        log.warning("the held-until day of BSE filings was not read", exc_info=True)
        return {}


# ------------------------------------------------------------------------------------------------ FinLit AI
AI_RULE = ("Say this when the answer rests on the company's filings. Never say or imply that it has filed or announced nothing since then: say FinLit does not "
           "hold its newer BSE filings.")
AI_TOOLS = ("get_news_and_filings", "search_company_filings", "read_company_document", "search_documents", "get_insider_trades", "get_earnings_calls",
            "get_company_section", "get_company_card")


async def ai_note(gw: Any, symbol: Any) -> Optional[str]:
    """The note for one company's filings, from the kept row (no request of its own); None for a company on NSE, or when it was not read."""
    from .ask.docstore import store_of
    sym, store = str(symbol or "").strip().upper(), store_of(gw)
    if not sym or store is None or getattr(store, "pool", None) is None:
        return None
    b = (await for_symbols(store.pool, [sym])).get(sym)
    return f"{b['text']} {AI_RULE}" if b else None


def noted(handler: Any) -> Any:
    """A company-filings tool whose answer, or whose "nothing found", carries the note."""
    from .mcp.gateway import ToolError

    async def run(gw: Any, a: Dict[str, Any]) -> Any:
        try:
            out = await handler(gw, a)
        except ToolError as e:
            note = await ai_note(gw, a.get("symbol"))
            if note:
                raise ToolError(f"{e} {note}") from None
            raise
        note = await ai_note(gw, a.get("symbol"))
        if note:
            out.notes = [*(out.notes or []), note]
        return out
    run.__wrapped__ = handler
    return run


# ------------------------------------------------------------------------------------------------ the look-only command (by hand)
LOOK_AT = ("526433", "544310", "544467", "544937", "541358")     # BSE-only companies whose September-quarter results were out by 7 Nov 2026
LOOK_FROM = date(2026, 7, 1)


def seen(payload: Any, gaps: Sequence[Dict[str, str]]) -> Dict[str, Any]:
    """What one source's answer holds: how many, the newest day, per month, and how many inside each hole FinLit has."""
    from .finedge_capture import _longest_list
    from .normalize.events import announcement
    days = sorted(a["date"] for x in _longest_list(payload) or [] if (a := announcement(x)))
    months: Dict[str, int] = {}
    for d in days:
        months[d[:7]] = months.get(d[:7], 0) + 1
    return {"count": len(days), "newest": days[-1] if days else None, "perMonth": months,
            "inHoles": {f"{g['from']} to {g['to']}": sum(1 for d in days if g["from"] <= d <= g["to"]) for g in gaps}}


async def look(settings: Any, m: Optional[Dict[str, Any]], today: date, symbols: Sequence[str] = LOOK_AT, ask: Any = None) -> Dict[str, Any]:
    """Asks each of the two sources once per company for its announcements since LOOK_FROM (ten requests for five companies) and says what they hold.
    Writes nothing; prints counts and days, never a filing's text or a key."""
    from .filingfeed import ask_finedge, ask_platform
    sources = ask or {"finedge": ask_finedge, "platform": ask_platform}
    gaps = list((m or {}).get("gaps") or [])
    until = (m or {}).get("heldUntil")
    if until and until < today.isoformat():
        gaps.append({"from": (date.fromisoformat(until) + timedelta(days=1)).isoformat(), "to": today.isoformat()})
    out: Dict[str, Any] = {"from": LOOK_FROM.isoformat(), "to": today.isoformat(), "holesInFinLit": gaps, "companies": {}}
    for sym in list(symbols)[:5]:
        row = out["companies"][sym] = {}
        for name, fn in sources.items():
            status, payload = await fn(settings, today, params={"symbol": sym, "from_date": LOOK_FROM.isoformat(), "to_date": today.isoformat()})
            row[name] = {"status": status, **(seen(payload, gaps) if status == "ok" else {})}
    return out
