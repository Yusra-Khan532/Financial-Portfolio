"""Concall Monitor (task #278): the `concalls` job and the list of calls the page shows (docs/CONCALLS.md).

The job (`refresh-concalls`): every call filing the site already stores (`feed_items`, filled whenever a company's announcements are loaded) becomes a
row of `concall_docs`; each schedule, recording and transcript letter is then downloaded once from the exchange archive (the same fetcher and relay as
FinLit AI and the company brief) and read by parse.py. A transcript's text is also kept in `document_pages`, so the Transcript button and the AI summary
open at once; each company's newest presentation of the last two weeks has its text kept there too (task #432 rework), so its AI summary does not
depend on the exchange giving the file at that moment. Bounded per run and resumable: what is not read this run is read on the next one; a file the exchange does not give is tried again
(three tries), with the reason kept.

The page (`calls`): the rows grouped into one card per call (a company and a call date): the schedule gives the date and time of an upcoming call;
the recording, the transcript and the presentation filed around that date join it. Nothing is guessed: a date or time the filings do not state is
shown as not stated."""

from __future__ import annotations

import asyncio
import json
import re
import logging
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

from . import parse as P

log = logging.getLogger("finlit.concall")
IST = ZoneInfo("Asia/Kolkata")
LOOKBACK_DAYS = 120          # calls shown: the last four months (a full results season and the one before)
READ_PER_RUN = 160           # letters downloaded and read in one run at most
MAX_TRIES = 3
LETTER_PAGES = 3             # a schedule or recording letter is one or two pages; the call's date is on the first
PPT_DAYS = 14                # task #432 rework: each company's newest presentation filed in the last two weeks has its text kept ahead of a summary
RELABEL_PER_RUN = 30         # task #938: stored letters whose quarter label does not fit their date, read again per run at most
PPT_PER_RUN = 25             # presentations downloaded and kept in one run at most (about 4 s each)
SOURCE = "The company's own filings with NSE (Analysts / Institutional Investor Meet / Con. Call Updates, Investor Presentation)"

# Candidate filings: the stored announcements the exchange lists as call updates or presentations, or whose title names a call document.
FEED_SQL = """
SELECT f.link, f.symbol, f.title, f.category, f.item_date FROM feed_items f
WHERE f.link LIKE 'https://%' AND f.symbol IS NOT NULL AND f.item_date >= current_date - $1::int
  AND ((coalesce(f.category, '') ~* 'analyst|investor meet|con\\.? ?call|investor presentation')
       OR f.title ~* 'con\\.? ?call|earnings? call|transcript|recording|investor presentation')
  AND NOT EXISTS (SELECT 1 FROM concall_docs c WHERE c.link = f.link)
"""


def today_ist() -> date:
    return datetime.now(IST).date()


# Each company's newest presentation of the window, when its text is not kept yet (pages is set once it is) and the exchange has not refused it
# three times; newest first. Only the newest per company: document_pages keeps one presentation per company (docstore.put_pages).
PPT_SQL = """
SELECT link, symbol, title, filed FROM (
  SELECT DISTINCT ON (symbol) link, symbol, title, filed, pages, tries FROM concall_docs
  WHERE kind = 'presentation' AND filed >= current_date - $2::int {only}
  ORDER BY symbol, filed DESC, link) d
WHERE pages IS NULL AND tries < $1 ORDER BY filed DESC LIMIT $3
"""


async def sync_feed(conn, days: int = LOOKBACK_DAYS) -> int:
    """New call filings from the stored announcements into concall_docs (a presentation needs no reading: it is 'read' at once)."""
    rows = await conn.fetch(FEED_SQL, days)
    new = []
    for r in rows:
        k = P.kind_of(r["category"], r["title"] or "")
        if k is None:
            continue
        new.append((r["link"], r["symbol"].upper(), k, (r["title"] or "")[:300], r["item_date"], "read" if k == "presentation" else "pending"))
    if new:
        await conn.executemany("INSERT INTO concall_docs (link, symbol, kind, title, filed, status) VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (link) DO NOTHING", new)
    return len(new)


async def _pages(link: str) -> List[str]:
    from ..ask.pages import _pages_of
    return await asyncio.wait_for(_pages_of(link), timeout=90)


async def read_one(store, row: Dict[str, Any], pages_of=_pages) -> Dict[str, Any]:
    """Download and read one letter; returns the values written to its row."""
    from ..ask import docstore
    from ..ask.pages import DamagedFile, ToolError
    try:
        pages = await pages_of(row["link"])
    except (DamagedFile, ToolError, asyncio.TimeoutError) as e:
        return {"status": "failed", "why": (str(e) or e.__class__.__name__)[:300]}
    except Exception as e:  # noqa: BLE001 - one file never stops the run
        log.info("concall: %s not read: %s", row["link"][-60:], e)
        return {"status": "failed", "why": f"{e.__class__.__name__}: {str(e)[:200]}"}
    text = " ".join(p for p in pages[:LETTER_PAGES] if p)
    if not text.strip():
        return {"status": "no_text", "why": "The file is a scan (no text on its first pages); the date and links cannot be read from it.", "pages": len(pages)}
    L = P.read_letter(text, row["kind"], row["filed"])
    if row["kind"] == "transcript":
        await docstore.put_pages(store, row["link"], row["symbol"], "Call transcript", row.get("title"), row["filed"], pages)
    earnings = P.is_earnings_schedule(L, row.get("title") or "") if row["kind"] == "schedule" else (L.earnings or bool(L.quarter))
    return {"status": "read", "why": None, "pages": len(pages), "call_date": L.call_date, "call_time": L.call_time, "earnings": earnings,
            "quarter": L.quarter, "letter_earnings": L.letter_earnings, "audio": L.audio, "links": L.links}


async def keep_presentation(store, row: Dict[str, Any], pages_of=_pages) -> Dict[str, Any]:
    """Task #432 rework: a presentation's text downloaded and kept in document_pages before anyone asks for its AI summary, so the summary opens
    from FinLit's copy and does not depend on the exchange giving the file at that moment (on 29 Nov 2026 it refused DHARARAIL's and HRHNEXT's
    presentations when the founder pressed AI Summary). Returns the values written to its row: pages (None when the file was not given) and why."""
    from ..ask import docstore
    from ..ask.pages import DamagedFile, ToolError
    kept = await docstore.get_pages(store, row["link"])
    if kept:                                   # read already (FinLit AI, Discovery or a summary)
        return {"pages": len(kept), "why": None}
    try:
        pages = await pages_of(row["link"])
    except (DamagedFile, ToolError, asyncio.TimeoutError) as e:
        return {"pages": None, "why": (str(e) or e.__class__.__name__)[:300]}
    except Exception as e:  # noqa: BLE001 - one file never stops the run
        log.info("concall: presentation %s not kept: %s", row["link"][-60:], e)
        return {"pages": None, "why": f"{e.__class__.__name__}: {str(e)[:200]}"}
    if not any(p.strip() for p in pages):     # a scan: nothing to keep, and not downloaded again by the job
        return {"pages": len(pages), "why": "The file is a scan with no text."}
    await docstore.put_pages(store, row["link"], row["symbol"], "Investor presentation", row.get("title"), row["filed"], pages)
    return {"pages": len(pages), "why": None}


JUDGE_PER_RUN = 300          # task #938: stored filings whose own words are judged for letter_earnings per run (database reads only, no fetch)
NO_STORED_TEXT = "letter words: FinLit keeps no text of this filing"
GENERIC_SUBJECT = "letter words: FinLit holds only the exchange's subject line, which does not say"
# the coordinator (27 Dec 2026): (a) a schedule or recording letter, whose text FinLit does not keep, is judged from the exchange's subject line it
# stores (feed_items), (b) left NULL where that line is generic; no file is fetched again
JUDGED_KINDS = ("transcript", "schedule", "recording")
JUDGE_SQL = ("SELECT c.link, c.kind, c.why, f.title, f.summary FROM concall_docs c LEFT JOIN LATERAL (SELECT title, summary FROM feed_items "  # nosec B608
             "WHERE link = c.link ORDER BY id LIMIT 1) f ON true WHERE c.status = 'read' AND c.letter_earnings IS NULL "
             "AND c.kind = ANY($3::text[]) AND coalesce(c.why, '') NOT IN ($2, $4) {only}ORDER BY c.filed DESC LIMIT $1")
_EXCHANGE_LABEL = re.compile(r"analysts?\s*/\s*institutional investors?\s*meet\s*/\s*con\.?\s*call updates?\s*:?", re.I)
_EXCHANGE_LEAD = re.compile(r"^.{0,120}?has informed the exchange about\s*", re.I)


def subject_words(title: Optional[str], summary: Optional[str]) -> str:
    """The company's own words in the exchange's subject line for a filing: the exchange's category label and its "X has informed the Exchange
    about" lead taken out ("Schedule of meet" is then all that is left of a generic one). Pure."""
    return " ".join(_EXCHANGE_LEAD.sub("", _EXCHANGE_LABEL.sub(" ", x or "").strip()).strip() for x in (title, summary)).strip()


async def _judge_stored(store, t0: float, max_minutes: float, symbols: Optional[Sequence[str]]) -> Tuple[int, int]:
    """Task #938 (the coordinator): fills concall_docs.letter_earnings for filings read before the column, from what FinLit keeps: a
    transcript's pages (document_pages); for a schedule or recording letter, whose text is not kept, the exchange's subject line (true only
    when its own words say so). JUDGE_PER_RUN a run, newest first; no file is fetched. Where nothing kept says either way, `why` is marked and
    the column stays NULL (never judged on nothing). Returns (judged this run, still to judge)."""
    from ..ask import docstore
    only = "AND c.symbol = ANY($5::text[]) " if symbols else ""
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(JUDGE_SQL.format(only=only), JUDGE_PER_RUN, NO_STORED_TEXT, list(JUDGED_KINDS), GENERIC_SUBJECT,
                                                  *([list(symbols)] if symbols else []))]
    n = 0
    for row in rows:
        if time.monotonic() - t0 > max_minutes * 60:
            break
        pages = await docstore.get_pages(store, row["link"]) if row["kind"] == "transcript" else None
        subject = subject_words(row.get("title"), row.get("summary"))
        async with store.pool.acquire() as conn:
            if pages:
                await conn.execute("UPDATE concall_docs SET letter_earnings = $2 WHERE link = $1", row["link"],
                                   P.letter_earnings(" ".join(p for p in pages[:LETTER_PAGES] if p)))
                n += 1
            elif P.letter_earnings(subject):          # (a) the subject line carries the company's own words: they say so
                await conn.execute("UPDATE concall_docs SET letter_earnings = true WHERE link = $1", row["link"])
                n += 1
            elif not (row.get("why") or "").startswith("relabel:"):   # (b) nothing kept says either way: left NULL, never judged on nothing
                await conn.execute("UPDATE concall_docs SET why = $2 WHERE link = $1", row["link"],
                                   GENERIC_SUBJECT if row["kind"] != "transcript" else NO_STORED_TEXT)
    async with store.pool.acquire() as conn:
        left = await conn.fetchval("SELECT count(*) FROM concall_docs c WHERE c.status = 'read' AND c.letter_earnings IS NULL "  # nosec B608 - fixed
                                   "AND c.kind = ANY($2::text[]) AND coalesce(c.why, '') NOT IN ($1, $3) " + only.replace("$5", "$4"),
                                   NO_STORED_TEXT, list(JUDGED_KINDS), GENERIC_SUBJECT, *([list(symbols)] if symbols else []))
    return n, int(left or 0)


RELABEL_SQL = ("SELECT link, symbol, kind, title, filed, call_date, quarter, why FROM concall_docs "   # nosec B608 - fixed fragments; values bound
               "WHERE status = 'read' AND quarter IS NOT NULL AND kind <> 'presentation' {only}ORDER BY filed DESC")


async def _relabel(store, t0: float, max_minutes: float, symbols: Optional[Sequence[str]], pages_of) -> Tuple[int, int]:
    """Task #938: the letters read before the quarter-fit rule whose stored label does not fit their date (`parse.fits`) are read again, a few
    each run, newest first, and only their quarter is written: the one the rule now reads, or none. A letter the exchange does not give again
    is tried on the next runs, up to MAX_TRIES, before its label is emptied (the page hides it meanwhile; the coordinator, 27 Dec 2026). Nothing else on the row changes; each change is logged with the old label, so it can be
    undone. Returns (labels that do not fit, found before this run's reads; how many were written)."""
    async with store.pool.acquire() as conn:
        rows = [dict(r) for r in await conn.fetch(RELABEL_SQL.format(only="AND symbol = ANY($1::text[]) " if symbols else ""),
                                                  *([list(symbols)] if symbols else []))]
    misfits = [r for r in rows if not P.fits(r["quarter"], r["call_date"] or r["filed"], r["call_date"] is not None)]
    if misfits:
        log.info("concall: %d stored quarter labels do not fit their call's date; reading up to %d again", len(misfits), RELABEL_PER_RUN)
    todo = misfits[:RELABEL_PER_RUN]
    n = 0
    for row in todo:
        if time.monotonic() - t0 > max_minutes * 60:
            break
        v = await read_one(store, row, pages_of)
        if v["status"] == "failed":          # the letter not given this time: the page already hides the label; try again next run
            m = re.match(r"relabel: .*\((\d+) of", row.get("why") or "")
            tries = (int(m.group(1)) if m else 0) + 1
            if tries < MAX_TRIES:
                async with store.pool.acquire() as conn:
                    await conn.execute("UPDATE concall_docs SET why = $2 WHERE link = $1", row["link"],
                                       f"relabel: the letter was not given again ({tries} of {MAX_TRIES})")
                log.info("concall: relabel %s %s: letter not given (%d of %d); label kept for the next run", row["symbol"], row["link"], tries, MAX_TRIES)
                continue
        q = v.get("quarter") if v["status"] == "read" else None
        if not P.fits(q, row["call_date"] or row["filed"], row["call_date"] is not None):
            q = None
        async with store.pool.acquire() as conn:
            await conn.execute("UPDATE concall_docs SET quarter = $2, why = NULL, letter_earnings = COALESCE($3, letter_earnings) WHERE link = $1",
                               row["link"], q, v.get("letter_earnings") if v["status"] == "read" else None)
        log.info("concall: relabel %s %s call %s filed %s: quarter %s -> %s (%s)", row["symbol"], row["link"], row["call_date"], row["filed"],
                 row["quarter"], q, v["status"])
        n += 1
    return len(misfits), n


async def run(store, limit: int = READ_PER_RUN, max_minutes: float = 20.0, symbols: Optional[Sequence[str]] = None, pages_of=_pages) -> Dict[str, Any]:
    """The `concalls` job: new filings in, then the unread letters read (newest first), within the run's limits."""
    t0 = time.monotonic()
    async with store.pool.acquire() as conn:
        added = await sync_feed(conn)
        q = ("SELECT link, symbol, kind, title, filed FROM concall_docs WHERE status IN ('pending', 'failed') AND tries < $1 "  # nosec B608 - fixed fragments; every value is a bound parameter
             + ("AND symbol = ANY($3::text[]) " if symbols else "") + "ORDER BY (kind = 'schedule' AND filed >= current_date - 3) DESC, filed DESC LIMIT $2")
        todo = [dict(r) for r in await conn.fetch(q, MAX_TRIES, limit, *([list(symbols)] if symbols else []))]
    done = failed = 0
    for row in todo:
        if time.monotonic() - t0 > max_minutes * 60:
            break
        v = await read_one(store, row, pages_of)
        async with store.pool.acquire() as conn:
            await conn.execute(
                "UPDATE concall_docs SET status=$2, why=$3, pages=COALESCE($4, pages), call_date=$5, call_time=$6, earnings=COALESCE($7, earnings), "
                "quarter=$8, audio=$9::jsonb, links=$10::jsonb, letter_earnings=$11, tries=tries+1, read_at=now() WHERE link=$1",
                row["link"], v["status"], v.get("why"), v.get("pages"), v.get("call_date"), v.get("call_time"), v.get("earnings"), v.get("quarter"),
                json.dumps(v.get("audio") or []), json.dumps(v.get("links") or []), v.get("letter_earnings"))
        done += v["status"] == "read"
        failed += v["status"] != "read"
    misfits, relabelled = await _relabel(store, t0, max_minutes, symbols, pages_of)
    judged, to_judge = await _judge_stored(store, t0, max_minutes, symbols)
    kept = not_kept = 0
    if time.monotonic() - t0 <= max_minutes * 60:
        async with store.pool.acquire() as conn:
            q = PPT_SQL.format(only="AND symbol = ANY($4::text[])" if symbols else "")  # nosec B608 - a fixed fragment; every value is bound
            decks = [dict(r) for r in await conn.fetch(q, MAX_TRIES, PPT_DAYS, PPT_PER_RUN, *([list(symbols)] if symbols else []))]
        for row in decks:
            if time.monotonic() - t0 > max_minutes * 60:
                break
            v = await keep_presentation(store, row, pages_of)
            async with store.pool.acquire() as conn:   # status stays 'read' (a presentation has no letter to read); a refusal counts a try
                await conn.execute("UPDATE concall_docs SET pages = COALESCE($2, pages), why = $3, tries = tries + ($2::int IS NULL)::int, read_at = now() "
                                   "WHERE link = $1", row["link"], v["pages"], v["why"])
            kept += v["pages"] is not None
            not_kept += v["pages"] is None
    async with store.pool.acquire() as conn:
        left = await conn.fetchval("SELECT count(*) FROM concall_docs WHERE status IN ('pending', 'failed') AND tries < $1", MAX_TRIES)
    return {"status": "ok", "added": added, "read": done, "quarterMisfits": misfits, "relabelled": relabelled, "letterWordsJudged": judged,
            "letterWordsToJudge": to_judge, "notRead": failed, "left": int(left or 0), "presentationsKept": kept,
            "presentationsNotKept": not_kept, "minutes": round((time.monotonic() - t0) / 60, 1)}


# ------------------------------------------------------------------------------------------------ calls for the page
@dataclass
class Call:
    symbol: str
    day: Optional[date]                 # the call's date as a filing states it
    anchor: date                        # the date it sorts by: the call's date, else the first filing's date
    time: Optional[str] = None
    quarter: Optional[str] = None
    earnings: bool = False
    letter_earnings: Optional[bool] = None   # task #938: true when any of the call's filings says in its own words it is the results call
    docs: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    def add(self, d: Dict[str, Any]) -> None:
        k = d["kind"]
        cur = self.docs.get(k)
        if cur is None or d["filed"] > cur["filed"]:
            self.docs[k] = d
        self.time = self.time or d.get("call_time")
        ref = self.day or d.get("call_date")
        if not self.quarter and P.fits(d.get("quarter"), ref or d["filed"], ref is not None):   # task #938: a label that does not fit is never shown
            self.quarter = d.get("quarter")
        self.earnings = self.earnings or bool(d.get("earnings"))
        said = d.get("letter_earnings")
        if said is True or (said is False and self.letter_earnings is None):
            self.letter_earnings = said


def _join_split(calls: List[Call]) -> List[Call]:
    """Task #938 (the coordinator): one call split into two cards by a recording or transcript letter whose date was read a few days off is
    joined, only when the two cards share the company (one list per company here), the quarter, and the recording's or transcript's own link
    names the other card's date (parse.link_dates: the audio file or the filing's file name). Never on nearness alone."""
    out = list(calls)
    for c in list(out):
        if c.day is None or not c.quarter:
            continue
        own = [u for k in ("recording", "transcript") if (d := c.docs.get(k)) for u in [d.get("link") or "", *(d.get("audio") or [])]]
        named = {x for u in own for x in P.link_dates(u)}
        if not named or c.day in named:
            continue
        to = next((o for o in out if o is not c and o.day in named and o.quarter == c.quarter), None)
        if to is not None:
            for d in c.docs.values():
                to.add(d)
            out.remove(c)
    return out


def group(rows: Iterable[Dict[str, Any]]) -> List[Call]:
    """One Call per company and call date. Schedules that are not about an earnings call are left out (broker conferences, one-on-ones)."""
    by: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        if r["kind"] == "schedule" and not (r.get("earnings") and r.get("call_date")):
            continue
        by.setdefault(r["symbol"], []).append(r)
    out: List[Call] = []
    for sym, docs in by.items():
        calls: List[Call] = []
        dated = sorted([d for d in docs if d.get("call_date") and d["kind"] != "presentation"], key=lambda d: d["call_date"])
        for d in dated:
            c = next((c for c in calls if c.day and abs((c.day - d["call_date"]).days) <= 1), None)
            if c is None:
                c = Call(sym, d["call_date"], d["call_date"])
                calls.append(c)
            c.add(d)
        for d in sorted([d for d in docs if not d.get("call_date") and d["kind"] in ("recording", "transcript")], key=lambda d: d["filed"]):
            near = [c for c in calls if c.day and c.day <= d["filed"] <= c.day + timedelta(days=14)]
            c = min(near, key=lambda c: (d["filed"] - c.day).days) if near else None
            if c is None:     # a recording or transcript whose letter does not state the call's date: its own card, dated by the filing
                c = next((c for c in calls if c.day is None and abs((c.anchor - d["filed"]).days) <= 7), None)
                if c is None:
                    c = Call(sym, None, d["filed"])
                    calls.append(c)
            c.add(d)
        calls = _join_split(calls)
        for d in sorted([d for d in docs if d["kind"] == "presentation"], key=lambda d: d["filed"]):
            near = [c for c in calls if c.anchor - timedelta(days=10) <= d["filed"] <= c.anchor + timedelta(days=3)]
            if near:
                min(near, key=lambda c: abs((c.anchor - d["filed"]).days)).add(d)
        out.extend(calls)
    return out


def _doc(d: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not d:
        return None
    return {"link": d["link"], "title": d.get("title"), "filed": d["filed"].isoformat(), "pages": d.get("pages")}


WORKING_DAYS_TRANSCRIPT = 5


def _working_days_after(day: date, n: int) -> date:
    d = day
    while n > 0:
        d += timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def card(c: Call, names: Dict[str, str], today: date) -> Dict[str, Any]:
    """One call as the page shows it, with the reason for every button that has nothing to open."""
    upcoming = bool(c.day and c.day >= today and "recording" not in c.docs and "transcript" not in c.docs)
    rec, tr, ppt = c.docs.get("recording"), c.docs.get("transcript"), c.docs.get("presentation")
    when = c.day.strftime("%d %b %Y").lstrip("0") if c.day else None
    # Listen: the audio file the recording letter links (played on the page); else the page it names (opened in a new tab); else the letter itself.
    audio = [u for u in ((rec or {}).get("audio") or []) + ((tr or {}).get("audio") or []) if u.lower().startswith("https://")]
    page_links = [u for u in ((rec or {}).get("links") or []) if u.lower().startswith("http")]
    listen: Dict[str, Any]
    if audio:
        listen = {"audio": audio[0], "letter": _doc(rec or tr)}
    elif page_links:
        listen = {"page": page_links[0], "letter": _doc(rec), "pageNote": "The company's letter gives a web page for the recording, not an audio file: it opens in a new tab."}
    elif rec:
        listen = {"letter": _doc(rec), "pageNote": "The company's letter does not give a link FinLit can read; open the letter to see where the recording is."}
    elif upcoming:
        listen = {"why": f"The call is on {when}. Companies file the recording link within 24 hours of the call (SEBI LODR)."}
    elif c.day and (today - c.day).days <= 1:
        listen = {"why": "Not filed yet. Companies file the recording link within 24 hours of the call (SEBI LODR)."}
    else:
        listen = {"why": "No recording link filed with the exchange for this call."}
    transcript: Dict[str, Any]
    if tr:
        transcript = {"doc": _doc(tr)}
    elif upcoming:
        transcript = {"why": f"The call is on {when}. Companies file the transcript within 5 working days of the call (SEBI LODR)."}
    elif c.day and today <= _working_days_after(c.day, WORKING_DAYS_TRANSCRIPT):
        transcript = {"why": "Not filed yet. Companies file the transcript within 5 working days of the call (SEBI LODR)."}
    else:
        transcript = {"why": "No transcript filed with the exchange for this call."}
    deck = {"doc": _doc(ppt)} if ppt else {"why": "No investor presentation filed with this call."}
    src = tr or ppt
    summary = ({"source": "transcript" if tr else "presentation", "link": src["link"]} if src else
               {"why": "An AI summary is written from the call's transcript or presentation; neither is filed yet."})
    sched = c.docs.get("schedule")
    return {"id": f"{c.symbol}|{c.day.isoformat() if c.day else 'f' + c.anchor.isoformat()}", "symbol": c.symbol, "name": names.get(c.symbol) or c.symbol,
            "date": c.day.isoformat() if c.day else None, "time": c.time, "timeLabel": P.time_label(c.time),
            "dateNote": None if c.day else f"The filings do not state the call's date; first filed {c.anchor.strftime('%d %b %Y').lstrip('0')}.",
            "timeNote": None if c.time else "Time not stated in the filings",
            "kind": "Earnings call" if c.earnings else "Investor call", "quarter": c.quarter, "letterEarnings": c.letter_earnings, "upcoming": upcoming,
            "schedule": _doc(sched), "listen": listen, "transcript": transcript, "ppt": deck, "summary": summary,
            "sortKey": f"{c.anchor.isoformat()} {c.time or '00:00'}"}


# ------------------------------------------------------------------------------------------------ which call is the quarter's results call
RESULTS_CALL_DAYS = 10       # task #938 (the coordinator, 27 Dec 2026): a call on the results filing's day or up to 10 days after it
# the feed's kind 'result' also holds exchange clarifications, reasons for a delay, insolvency and general updates: only these give a results day
RESULT_CATEGORIES = ("Results date", "Outcome of Board Meeting", "Integrated Filing- Financial")


def quarter_reported(day: date) -> date:
    """The quarter a results filing of `day` reports on: the newest quarter end strictly before it."""
    ends = [date(y, m, d) for y in (day.year, day.year - 1) for m, d in ((12, 31), (9, 30), (6, 30), (3, 31))]
    return max(e for e in ends if e < day)


def quarter_name(end: date) -> str:
    q = {6: 1, 9: 2, 12: 3, 3: 4}[end.month]
    return f"Q{q} FY{(end.year + 1 if end.month >= 4 else end.year) % 100:02d}"


def _pairs(cards: Sequence[Dict[str, Any]], pick) -> Dict[str, int]:
    by: Dict[Tuple[str, str], int] = {}
    for c in cards:
        if c.get("quarter"):
            by.setdefault((c["symbol"], c["quarter"]), 0)
            by[(c["symbol"], c["quarter"])] += bool(pick(c))
    return {"companyQuarters": len(by), "withTwoOrMore": sum(1 for n in by.values() if n >= 2), "withNone": sum(1 for n in by.values() if n == 0)}


LATER_DAY_CATEGORIES = ("Results date", "Integrated Filing- Financial")   # a later results day: the calendar or a second results filing only
BOARD_OUTCOME = "Outcome of Board Meeting"
NAMED_CALL_DAYS = 30         # the coordinator's rule 1: one call named in its own letter within 30 days, when the 10-day window is empty
NO_RESULTS_NOTE = "FinLit holds no results filing for that quarter, so it can't say which call is the results call."


def _day(d: date) -> str:
    return f"{d.day} {d.strftime('%b')} {d.year}"


def _results_days(items: Sequence[Any]) -> Dict[date, List[date]]:
    """A company's results days by the quarter they report on, in order. An item is a date (read as the results calendar) or (date, category).
    The quarter's first day may be any results category, a board meeting's outcome only within SEBI's limit (45 days after the quarter's end,
    60 for March); a later day only the calendar or a second results filing, never another board meeting (a dividend, a fund raise)."""
    by: Dict[date, List[Tuple[date, str]]] = {}
    for it in items or ():
        d, cat = (it, "Results date") if isinstance(it, date) else (it[0], it[1])
        by.setdefault(quarter_reported(d), []).append((d, cat))
    out: Dict[date, List[date]] = {}
    for qend, lst in by.items():
        days: List[date] = []
        for d, cat in sorted(set(lst)):
            if cat == BOARD_OUTCOME:
                limit = 60 if qend.month == 3 else 45
                if days or (d - qend).days > limit:
                    continue
            elif days and cat not in LATER_DAY_CATEGORIES:
                continue
            if d not in days:
                days.append(d)
        if days:
            out[qend] = days
    return out


def results_calls(cards: List[Dict[str, Any]], results: Dict[str, Sequence[Any]]) -> Dict[str, Any]:
    """Task #938: the one function the Concall Monitor and FinLit AI's call tool both read for "the Q2 FY27 call". For each company and each
    quarter it holds a results day for (`_results_days`):
      * the earliest call on the first results day or up to RESULTS_CALL_DAYS after it is the results call; failing that, the same for a
        later results day (the calendar or a second results filing);
      * failing that (the coordinator's rule 1), exactly one call of that quarter within NAMED_CALL_DAYS after the first day whose own
        filing's words say it is the results call (`letterEarnings` true; not judged yet or false never picks); two or more such: none, and
        the quarter's calls carry a `resultsNote` saying why none was picked.
    The results call gets `resultsCall` true, `resultsDay`, `resultsHow`, kind "Earnings call" and the filing's quarter. Every other call of a
    quarter with a results day held is an investor call; where no results day is held for its quarter (a gap in FinLit's feed), the letter's
    own kind stays and `resultsNote` says so. Cards are changed in place. Returns the counts of company-quarters with two or more results
    calls and with none, before (by the letters' own kind) and after. Pure: tested."""
    before = _pairs(cards, lambda c: c.get("kind") == "Earnings call")
    chosen: Dict[int, Tuple[date, date, str]] = {}
    unpicked: Dict[Tuple[str, date], str] = {}
    held: Dict[str, set] = {}
    by: Dict[str, List[Dict[str, Any]]] = {}
    for c in cards:
        if c.get("date"):
            by.setdefault(c["symbol"], []).append(c)
    for sym in set(by) | set(results):
        cs = by.get(sym, [])
        days_of = _results_days(results.get(sym) or ())
        held[sym] = set(days_of)
        for qend, rs in days_of.items():
            hit = None
            for k, r in enumerate(rs):
                win = [c for c in cs if id(c) not in chosen and r <= date.fromisoformat(c["date"]) <= r + timedelta(days=RESULTS_CALL_DAYS)]
                if win:
                    hit = (min(win, key=lambda c: c["date"]), r, "within 10 days of the results" if k == 0 else "a later results filing")
                    break
            if hit is None:
                r0, name = rs[0], quarter_name(qend)
                near = [c for c in cs if id(c) not in chosen and c.get("quarter") == name
                        and r0 <= date.fromisoformat(c["date"]) <= r0 + timedelta(days=NAMED_CALL_DAYS)]
                named = [c for c in near if c.get("letterEarnings") is True]
                if len(named) == 1:
                    hit = (named[0], r0, "named in its letter, within 30 days")
                else:
                    unread = sum(1 for c in near if c.get("letterEarnings") is None)
                    if named:
                        why = "two or more later calls' letters say they are the results call, so FinLit doesn't call any of them so."
                    elif unread:
                        why = "FinLit can't tell from the letter it holds which call was about the results."
                    elif near:
                        why = "no later call's own letter says it is the results call, so FinLit doesn't call any of them so."
                    else:
                        why = "no call within 30 days after, so FinLit doesn't call any call the results call."
                    unpicked[(sym, qend)] = f"No call within 10 days of the results filing of {_day(r0)}; {why}"
            if hit:
                chosen[id(hit[0])] = (qend, hit[1], hit[2])
    for c in cards:
        hit = chosen.get(id(c))
        if hit:
            c.update({"resultsCall": True, "resultsDay": hit[1].isoformat(), "resultsHow": hit[2], "resultsNote": None, "kind": "Earnings call",
                      "quarter": quarter_name(hit[0])})
            continue
        end = P._label_end(c.get("quarter")) or (quarter_reported(date.fromisoformat(c["date"])) if c.get("date") else None)
        c.update({"resultsCall": False, "resultsDay": None, "resultsHow": None})
        if end is not None and end in held.get(c["symbol"], ()):
            c.update({"kind": "Investor call", "resultsNote": unpicked.get((c["symbol"], end))})
        else:
            c["resultsNote"] = NO_RESULTS_NOTE
    return {"windowDays": RESULTS_CALL_DAYS, "namedWithinDays": NAMED_CALL_DAYS, "before": before,
            "after": _pairs(cards, lambda c: c.get("resultsCall"))}


async def calls(conn, today: Optional[date] = None, days: int = LOOKBACK_DAYS, stats: Optional[Dict[str, Any]] = None
                ) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Every call card of the last `days` days and every upcoming one, newest first, and when the filings were last read. Each card says whether
    it is its quarter's results call (`results_calls`); `stats`, when given, receives that function's counts."""
    today = today or today_ist()
    rows = [dict(r) for r in await conn.fetch(
        "SELECT link, symbol, kind, title, filed, call_date, call_time, earnings, letter_earnings, quarter, audio, links, pages FROM concall_docs "
        "WHERE status = 'read' AND (filed >= current_date - $1::int OR call_date >= current_date)", days)]
    for r in rows:
        for k in ("audio", "links"):
            v = r.get(k)
            r[k] = json.loads(v) if isinstance(v, str) else (v or [])
    syms = sorted({r["symbol"] for r in rows})
    names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)} if syms else {}
    cards = [card(c, names, today) for c in group(rows)]
    res: Dict[str, List[Tuple[date, str]]] = {}
    if syms:
        for r in await conn.fetch("SELECT DISTINCT symbol, item_date, category FROM feed_items WHERE kind = 'result' AND symbol = ANY($1::text[]) "
                                  "AND category = ANY($3::text[]) AND item_date >= current_date - $2::int", syms, days + 130, list(RESULT_CATEGORIES)):
            res.setdefault(r["symbol"], []).append((r["item_date"], r["category"]))
    counts = results_calls(cards, res)
    if stats is not None:
        stats.update(counts)
    cards.sort(key=lambda x: x["sortKey"], reverse=True)
    last = await conn.fetchval("SELECT max(read_at) FROM concall_docs")
    return cards, (last.isoformat() if last else None)
