"""Task #616 (pack 02, Your week ahead): analyst and investor meets, record dates and AGMs of the companies a member holds and follows, from their own
exchange filings (feed_items, loaded by the filings jobs).

Meets: the "Analysts/Institutional Investor Meet/Con. Call Updates" filings of the last seven days of filings that give a schedule (not the
transcripts, recordings or outcomes), one per company, and those that re-schedule or cancel a meet, apart. When the filing's words carry the meet's
date it is given; otherwise the filing date, and the filing holds the date.
Record dates, AGMs, bonus and splits: the "Record Date", "AGM/EGM", "Bonus", "Stock split" and "Dividend" filings of the last 45 days whose words name
a date still to come; those in the next two weeks are "announced". Until one is, the most recent record dates of the member's companies are given.
"Filings to": the newest exchange filing held, so the reader knows how fresh the lists are. Results dates come from the results calendar
(/api/results/calendar), not from here. Describes dates only; never advice.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any, Dict, Iterable, List, Optional

from fastapi import Depends, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .. import jsonx
from ..auth.routes import Ctx, ip_of, secure_ctx

NO_STORE = {"Cache-Control": "private, no-store", "Vary": "Cookie"}
MEET_CATEGORY = "Analysts/Institutional Investor Meet/Con. Call Updates"
RECORD_CATEGORIES = ("Record Date", "AGM/EGM", "Bonus", "Stock split", "Dividend")
FILING_SOURCE = "Exchange filing"
MEET_DAYS = 7          # meets filed in the last seven days of filings
RECORD_BACK = 45       # record-date and AGM filings of the last 45 days
AHEAD = 14             # "announced for the next two weeks"
RECENT = 3             # "Most recent record dates"

MON = {m: i + 1 for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"))}
_D1 = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s-]+(?:of\s+)?(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?,?[\s-]+(\d{4})\b", re.I)
_D2 = re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b", re.I)
_D3 = re.compile(r"\b(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})\b")
_RESCHED = re.compile(r"re-?\s?schedul|postpone|cancell?(?:ed|ation)|revised schedule|change in (?:the )?schedule|deferr?", re.I)
_NOT_SCHEDULE = re.compile(r"transcript|recording|outcome|presentation|audio|video|newspaper", re.I)
_WINDOW = re.compile(r"\btrading\s+window\b", re.I)
_SCHEDULE = re.compile(r"schedul|intimation|meet|conference|call", re.I)
_PURPOSE = re.compile(r"for the purpose of\s+(.+?)\s+is\b", re.I)
_PURPOSE_WORDS = (("bonus", "bonus"), ("split", "split"), ("sub-division", "split"), ("subdivision", "split"), ("buyback", "buyback"),
                  ("buy-back", "buyback"), ("buy back", "buyback"), ("rights", "rights issue"), ("dividend", "dividend"), ("amalgamation", "scheme"),
                  ("scheme", "scheme"), ("interest", "interest"), ("redemption", "redemption"))


class WeekIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbols: List[str] = Field(default_factory=list, max_length=600)

    @field_validator("symbols")
    @classmethod
    def _syms(cls, v: List[str]) -> List[str]:
        from .api import SYMBOL
        out: List[str] = []
        for s in v:
            s = s.strip().upper()
            if not SYMBOL.match(s):
                raise ValueError("not a symbol")
            if s not in out:
                out.append(s)
        return out


def dates_in(text: str) -> List[date]:
    """Every calendar date written in a filing's words: 14-Dec-2026, 31st December, 2026, December 18, 2026 and 11/12/2026 (day first)."""
    out: List[date] = []

    def add(y: int, m: int, d: int) -> None:
        try:
            out.append(date(y, m, d))
        except ValueError:
            pass
    for m in _D1.finditer(text):
        add(int(m.group(3)), MON[m.group(2)[:3].lower()], int(m.group(1)))
    for m in _D2.finditer(text):
        add(int(m.group(3)), MON[m.group(1)[:3].lower()], int(m.group(2)))
    for m in _D3.finditer(text):
        add(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    return out


# the period a meeting or a record date is about, not its day: "results for the quarter ended December 31, 2026" filed on 24 Dec named 31 Dec
# as a con call's day on the Week ahead (task #923, 27 Dec 2026)
_MONTH = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_YEAR = r"(?:,?\s*(?:19|20)\d{2}(?!\d))?"
# one date FORM after "ended"/"ending", each with its year or without, never a run of words up to some year: "the quarter ended 31 December on
# January 22, 2027" kept 22 Jan only once the pattern stopped at "December" (the coordinator's eleven sentences, 27 Dec 2026)
_ENDED_ON = (r"(?:\d{1,2}(?:st|nd|rd|th)?[\s,-]*(?:of\s+)?" + _MONTH + _YEAR +              # 31 December 2026, 31st Dec, 31-Dec-2026
             r"|" + _MONTH + r"[\s,]*\d{1,2}(?!\d)(?:st|nd|rd|th)?" + _YEAR +                # December 31, 2026, December, 31 2026, Dec 31
             r"|" + _MONTH + r"[\s,]*(?:19|20)\d{2}(?!\d)" +                                  # December 2026
             r"|\d{1,2}[./-]\d{1,2}(?:[./-](?:19|20)?\d{2})?(?!\d))")                        # 31.12.2026, 31/12/26, 31.12
# a date straight after "ended"/"ending" is never the day of a coming event, whatever period it closes ("Q3FY27", "9M FY27", "quarter ended as on")
PERIOD_END = re.compile(r"\b(?:ended|ending)\s+(?:as\s+)?(?:(?:on|at)\s+)?(?:the\s+)?" + _ENDED_ON, re.I)


def after(text: str, filed: date) -> Optional[date]:
    """The first date the words name after the filing day (a board meeting "held on" the filing day is not the event), leaving out the end of
    the period the filing is about ("for the quarter ended December 31, 2026")."""
    later = sorted(d for d in dates_in(PERIOD_END.sub(" ", text)) if filed < d <= filed + timedelta(days=400))
    return later[0] if later else None


def week_of(today: date) -> tuple[date, date]:
    """The week ahead: today and the six days after it (the Dashboard pack of 16 Dec 2026: "15 to 21 Dec" on Tue 15 Dec). Task 748 rework
    (17 Dec 2026): Monday to Sunday showed "14 Dec to 20 Dec" on Thu 17 Dec, a week ahead that started with days already past."""
    return today, today + timedelta(days=6)


def meet_kind(title: str, lead: str = "") -> Optional[str]:
    """"resched" for a re-scheduled or cancelled meet, "schedule" for a schedule, None for the transcripts, recordings and outcomes."""
    text = f"{title} {lead[:400]}"
    if _RESCHED.search(text):
        return "resched"
    if _NOT_SCHEDULE.search(title):
        return None
    return "schedule" if _SCHEDULE.search(title) else None


def purpose(text: str) -> Optional[str]:
    m = _PURPOSE.search(text)
    low = (m.group(1) if m else text).lower()
    for w, p in _PURPOSE_WORDS:
        if w in low:
            return p
    return None


def record_event(category: str, title: str, lead: str, filed: date) -> Optional[Dict[str, Any]]:
    """What a record-date, AGM, bonus, split or dividend filing announces and for when: {"what", "on"}; None when it names no event of these kinds."""
    text = f"{title} {lead[:600]}"
    low = text.lower()
    if category == "AGM/EGM":
        if re.search(r"annual general meeting|\bagm\b", low):
            what = "AGM"
        elif re.search(r"extra-?\s?ordinary general meeting|\begm\b", low):
            what = "EGM"
        else:
            return None   # postal ballots and their newspaper copies carry no meeting date
        return {"what": what, "on": after(text, filed)}
    if category == "Record Date" or "record date" in low:
        p = purpose(text)
        m = re.search(r"record date", low)
        on = after(text[m.start():] if m else text, filed)
        return {"what": "Record date" + (f" · {p}" if p else ""), "on": on}
    return None   # a dividend, bonus or split decided at a board meeting, with no record date in its words yet


def pick_meets(rows: Iterable[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """One schedule per company (the newest) and the re-scheduled or cancelled meets, newest first."""
    meets: Dict[str, Dict[str, Any]] = {}
    resched: Dict[str, Dict[str, Any]] = {}
    for r in sorted(rows, key=lambda r: (r["item_date"], r.get("id") or 0), reverse=True):
        k = meet_kind(r["title"] or "", r.get("lead") or "")
        if not k or _WINDOW.search(f"{r['title'] or ''} {(r.get('lead') or '')[:400]}"):     # a trading window's dates are not a meet's
            continue
        bag = resched if k == "resched" else meets
        if r["symbol"] in bag:
            continue
        on = after(f"{r['title']} {(r.get('lead') or '')[:400]}", r["item_date"]) if k == "schedule" else None
        bag[r["symbol"]] = {"symbol": r["symbol"], "company": r["company"], "filed": r["item_date"].isoformat(), "on": on.isoformat() if on else None,
                            "link": r["link"]}
    return {"meets": list(meets.values()), "resched": list(resched.values())}


def pick_records(rows: Iterable[Dict[str, Any]], today: date) -> Dict[str, List[Dict[str, Any]]]:
    """Events from today to two weeks ahead, soonest first; and the most recent record dates that have passed (or whose date is not in the words)."""
    ahead: Dict[tuple, Dict[str, Any]] = {}
    recent: Dict[str, Dict[str, Any]] = {}
    for r in sorted(rows, key=lambda r: (r["item_date"], r.get("id") or 0), reverse=True):
        ev = record_event(r["category"] or "", r["title"] or "", r.get("lead") or "", r["item_date"])
        if not ev:
            continue
        row = {"symbol": r["symbol"], "company": r["company"], "what": ev["what"], "on": ev["on"].isoformat() if ev["on"] else None,
               "filed": r["item_date"].isoformat(), "link": r["link"]}
        if ev["on"] and today <= ev["on"] <= today + timedelta(days=AHEAD):
            ahead.setdefault((r["symbol"], ev["what"], ev["on"]), row)
        elif ev["what"].startswith("Record date") and (ev["on"] is None or ev["on"] < today) and r["symbol"] not in recent:
            recent[r["symbol"]] = row
    late = sorted(recent.values(), key=lambda x: (x["on"] or x["filed"]), reverse=True)[:RECENT]
    return {"records": sorted(ahead.values(), key=lambda x: (x["on"], x["symbol"])), "recent": late}


def today_ist() -> date:
    from ..calendars import today_ist as t
    return t()


async def week_ahead(request: Request, body: WeekIn, ctx: Ctx = Depends(secure_ctx)) -> Response:
    """POST /api/me/week-ahead: the meets and record dates of the companies sent (the member's held and followed ones). Any signed-in member:
    exchange filings are public; the list of companies is the member's own, so the answer is not cached."""
    app = request.app
    allowed, retry = await app.state.limiter.hit("week_ahead", ip_of(request), 30, 60, fail_open=False)
    if not allowed:
        return Response(jsonx.dumps({"status": "rate_limited", "detail": "Too many requests. Please wait and try again.", "retryAfter": retry}), status_code=429,
                        media_type="application/json", headers={"Retry-After": str(retry), "Cache-Control": "no-store"})
    today = today_ist()
    mon, sun = week_of(today)
    async with app.state.store.pool.acquire() as conn:
        filed_to = await conn.fetchval("SELECT max(item_date) FROM feed_items WHERE auto AND source = $1 AND item_date BETWEEN $2 AND $3",
                                       FILING_SOURCE, today - timedelta(days=30), today)
        meets: Dict[str, List[Dict[str, Any]]] = {"meets": [], "resched": []}
        recs: Dict[str, List[Dict[str, Any]]] = {"records": [], "recent": []}
        if body.symbols:
            top = filed_to or today
            m_rows = await conn.fetch("SELECT id, symbol, company, item_date, title, link, lead FROM feed_items WHERE symbol = ANY($1::text[]) AND category = $2 "
                                      "AND item_date BETWEEN $3 AND $4", body.symbols, MEET_CATEGORY, top - timedelta(days=MEET_DAYS - 1), top)
            meets = pick_meets([dict(r) for r in m_rows])
            r_rows = await conn.fetch("SELECT id, symbol, company, item_date, title, link, lead, category FROM feed_items WHERE symbol = ANY($1::text[]) "
                                      "AND category = ANY($2::text[]) AND item_date BETWEEN $3 AND $4", body.symbols, list(RECORD_CATEGORIES),
                                      today - timedelta(days=RECORD_BACK), today)
            recs = pick_records([dict(r) for r in r_rows], today)
    out = {"today": today.isoformat(), "from": mon.isoformat(), "to": sun.isoformat(), "filedTo": filed_to.isoformat() if filed_to else None,
           "companies": len(body.symbols), "meetDays": MEET_DAYS, "ahead": AHEAD, **meets, **recs}
    return Response(jsonx.dumps(out), media_type="application/json", headers=NO_STORE)
