"""Trading Lab > Global > Market mood > World news tone (docs/GLOBAL-MARKETS.md step 5; HANDOVER-GLOBAL-MARKETS.md "Market mood: GDELT world tone").

The GDELT Project's free DOC 2.0 API (api.gdeltproject.org/api/v2/doc/doc; no key; GDELT asks for at most one request every five seconds)
measures the "tone" of every news article it monitors: a machine score of the article's wording, from -100 (extremely negative) to +100
(extremely positive), in practice mostly between -10 and +10. This module reads that tone for fourteen topics: the world economy, nine market
topics (inflation, interest rates and central banks, oil, trade and tariffs, China's economy, the US economy, recession, AI and semiconductors,
geopolitics and conflict) and four Indian ones (India's economy, the RBI, the rupee, Indian markets). English-language articles only, so the
headlines can be read and every figure counts the same articles.

Per topic, the `global-tone` job asks six things, one call at a time, `PACE` seconds apart:
  * every hourly run: the hourly average tone and the hourly article count of the last 7 days (timelinetone, timelinevolraw, timespan 7d),
    the tone histogram of the last 24 hours with the most relevant articles in each tone step (tonechart, 24h), and the most relevant
    articles of the last 24 hours with their domain and time (artlist, 24h);
  * once a UTC day (at most HISTORY_PER_RUN topics a run, so the work is spread): the daily average tone and the daily article count of the
    last 3 months, GDELT's whole search window (timelinetone, timelinevolraw, timespan 3m).
What it stores in Redis (`KEY`) is GDELT's own numbers; what the page shows is worked out on each request (view()):
  * the average tone over the last 24 hours and the last 7 days = the article-weighted mean of the hourly tones;
  * where that sits in the topic's own last 90 days: the percentile among the topic's complete daily averages (days with at least MIN_N
    articles), and for 7 days among every 7-day stretch of those days;
  * article volume: the last 24 hours' count against the median complete day of the 90;
  * the 90-day daily tone line, and the last day's headlines with each article's tone step from the histogram.

It describes the measured tone of what was published. It never says where markets go next (the describe-only rule).
The founder's decision of 27 Nov 2026 (internal, invite-only Lab, free sources only) covers the data; FinLit names itself in the User-Agent.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from statistics import median
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlsplit

import httpx
import orjson
from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from ..auth.service import Ctx
from ..dhan import IST
from .access import lab_ctx

log = logging.getLogger("finlit.lab.gtone")
router = APIRouter()

DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
UA = {"User-Agent": "FinLit (finlitventures.com) world news tone", "Accept": "application/json"}
KEY = "lab:gtone"
TTL = 14 * 86400                 # kept two weeks: a page always has the last good load, with its own time
PACE = 7.0                       # seconds between calls (GDELT asks for one every 5 s)
BACKOFF = 30.0                   # after GDELT's "please limit requests" answer (HTTP 429) or a dropped connection, wait this long, then once more
LIMITED_STOP = 3                 # three refusals in a row: stop the run, the rest keep their last load and go first next time
HISTORY_PER_RUN = 7              # at most this many topics' 3-month history a run (each needs it once a UTC day)
MIN_N = 3                        # a day counts in the 90-day comparison only with at least this many articles
WINDOW_DAYS = 90
HEADS = 20
LANG = " sourcelang:english"
SOURCE = "The GDELT Project, DOC 2.0 API (api.gdeltproject.org): English-language online news, machine-scored tone"

# key -> (name, group, GDELT query); the groups: the world economy, market topics, India
TOPICS: List[Tuple[str, str, str, str]] = [
    ("world", "World economy", "world", '("world economy" OR "global economy" OR "global growth" OR "global markets")'),
    ("inflation", "Inflation", "markets", '(inflation OR "consumer prices")'),
    ("rates", "Interest rates and central banks", "markets", '("interest rates" OR "central bank" OR "Federal Reserve" OR "rate cut" OR "rate hike")'),
    ("oil", "Oil", "markets", '("oil prices" OR "crude oil" OR OPEC OR Brent)'),
    ("trade", "Trade and tariffs", "markets", '(tariff OR tariffs OR "trade war" OR "trade deal")'),
    ("china", "China's economy", "markets", '("China economy" OR "Chinese economy" OR yuan)'),
    ("us", "US economy", "markets", '("US economy" OR "U.S. economy" OR "American economy")'),
    ("recession", "Recession", "markets", '(recession OR "economic slowdown")'),
    ("ai", "AI and semiconductors", "markets", '("artificial intelligence" OR semiconductor OR semiconductors OR chipmaker OR Nvidia)'),
    ("geo", "Geopolitics and conflict", "markets", '(geopolitical OR sanctions OR ceasefire OR airstrike OR invasion)'),
    ("india", "India's economy", "india", '("Indian economy" OR "India economy" OR "India GDP")'),
    ("rbi", "RBI", "india", '("Reserve Bank of India" OR RBI)'),
    ("rupee", "Rupee", "india", 'rupee (India OR Indian OR RBI OR dollar)'),
    ("in_markets", "Indian markets", "india", '(Sensex OR Nifty OR "Dalal Street" OR "Indian shares" OR "Indian stocks")'),
]
ABOUT = {"world": "the world economy", "inflation": "inflation", "rates": "interest rates and central banks", "oil": "oil",
         "trade": "trade and tariffs", "china": "China's economy", "us": "the US economy", "recession": "recession", "ai": "AI and semiconductors",
         "geo": "geopolitics and conflict", "india": "India's economy", "rbi": "the RBI", "rupee": "the rupee", "in_markets": "Indian markets"}
GROUPS = [("world", "World economy"), ("markets", "Market topics"), ("india", "India")]
PARTS = {   # part -> GDELT parameters
    "tone7d": {"mode": "timelinetone", "timespan": "7d"},
    "vol7d": {"mode": "timelinevolraw", "timespan": "7d"},
    "chart": {"mode": "tonechart", "timespan": "24h"},
    "arts": {"mode": "artlist", "timespan": "24h", "maxrecords": "50", "sort": "hybridrel"},
    "tone3m": {"mode": "timelinetone", "timespan": "3m"},
    "vol3m": {"mode": "timelinevolraw", "timespan": "3m"},
}


# ------------------------------------------------------------------------------------------------------------------ parsing GDELT's answers
GAP = re.compile(r"\s+([,.;:!?%)])")         # GDELT's titles carry a space before punctuation ("strikes , refinery")

def parse_json(text: str) -> Optional[dict]:
    """GDELT answers JSON, or a plain-text message (a query it cannot run, the rate-limit note). Titles can contain raw control characters, so
    the parse is not strict."""
    t = (text or "").strip()
    if not t.startswith("{"):
        return None
    try:
        v = json.loads(t, strict=False)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def gdate(s: str) -> Optional[datetime]:
    """'20261120T030000Z' -> an aware UTC datetime."""
    try:
        return datetime.strptime(s, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def timeline(body: Optional[dict]) -> Dict[datetime, Tuple[float, Optional[int]]]:
    """A timeline answer -> {step start: (value, norm)}. GDELT leaves out most steps with no articles."""
    out: Dict[datetime, Tuple[float, Optional[int]]] = {}
    for series in (body or {}).get("timeline") or []:
        for p in series.get("data") or []:
            at = gdate(p.get("date"))
            if at is None or not isinstance(p.get("value"), (int, float)):
                continue
            out[at] = (float(p["value"]), p.get("norm"))
        break                                                       # one series per answer for these modes
    return out


def join(tone: Optional[dict], vol: Optional[dict], daily: bool) -> List[list]:
    """The tone and the article count of each step, oldest first: [step, tone or None, articles]. A step with articles but no tone keeps None;
    a step GDELT left out had no articles."""
    t, v = timeline(tone), timeline(vol)
    out = []
    for at in sorted(set(t) | set(v)):
        n = int(v[at][0]) if at in v else None
        if n == 0 and at not in t:
            continue
        key = at.date().isoformat() if daily else at.strftime("%Y-%m-%dT%H:%MZ")
        out.append([key, round(t[at][0], 4) if at in t else None, n])
    return out


def parse_chart(body: Optional[dict]) -> Tuple[List[list], Dict[str, int]]:
    """Tone chart -> ([[tone step, articles]...], {article url: tone step}). GDELT lists the most relevant articles of each step (up to 10)."""
    bins, tones = [], {}
    for b in (body or {}).get("tonechart") or []:
        if not isinstance(b.get("bin"), int):
            continue
        bins.append([b["bin"], int(b.get("count") or 0)])
        for a in b.get("toparts") or []:
            if a.get("url"):
                tones[a["url"]] = b["bin"]
    return sorted(bins), tones


def parse_arts(body: Optional[dict], tones: Dict[str, int], limit: int = HEADS) -> List[dict]:
    """The most relevant articles of the last day (GDELT's order), each with its title, domain, time seen, country, link and tone step."""
    out, seen = [], set()
    for a in (body or {}).get("articles") or []:
        url, title = (a.get("url") or "").strip(), GAP.sub(r"\1", " ".join((a.get("title") or "").split())).replace("( ", "(")
        if not url.startswith(("https://", "http://")) or not title or title.lower() in seen:
            continue
        seen.add(title.lower())
        at = gdate(a.get("seendate"))
        out.append({"title": title[:300], "url": url[:600], "domain": (a.get("domain") or urlsplit(url).hostname or "")[:80],
                    "seen": at.isoformat(timespec="minutes") if at else None, "country": (a.get("sourcecountry") or None),
                    "tone": tones.get(url)})
        if len(out) >= limit:
            break
    return out


# ------------------------------------------------------------------------------------------------------------------ the numbers shown
def weighted(steps: List[list]) -> Tuple[Optional[float], int]:
    """(article-weighted mean tone, articles) of [step, tone, n] rows."""
    num = den = total = 0
    for _k, tone, n in steps:
        total += n or 0
        if tone is not None and n:
            num += tone * n
            den += n
    return (round(num / den, 2) if den else None), total


def percentile(value: Optional[float], sample: List[float]) -> Optional[int]:
    """The share of the sample below the value, ties counted half, 0 to 100."""
    if value is None or not sample:
        return None
    below = sum(1 for s in sample if s < value)
    same = sum(1 for s in sample if s == value)
    return round((below + same / 2) / len(sample) * 100)


def week_stretches(days: List[list]) -> List[float]:
    """The article-weighted tone of every 7-day stretch of complete days (at least 4 of the 7 with articles)."""
    by = {date.fromisoformat(d): (t, n) for d, t, n in days}
    if not by:
        return []
    first, last = min(by), max(by)
    out, d = [], first + timedelta(days=6)
    while d <= last:
        rows = [[None, *by[d - timedelta(days=k)]] for k in range(7) if d - timedelta(days=k) in by]
        if len(rows) >= 4:
            w, _n = weighted(rows)
            if w is not None:
                out.append(w)
        d += timedelta(days=1)
    return out


def topic_view(rec: Optional[dict], now: datetime) -> dict:
    """One topic's figures from what the job stored; every figure that cannot be worked out is None with the reason in `missing`."""
    rec = rec or {}
    missing: List[str] = []
    # a day is complete when it ended before the history was read (and before today, UTC); a day read on its own date is partial
    read_on = date.fromisoformat(rec["daysAt"][:10]) if rec.get("daysAt") else now.astimezone(timezone.utc).date()
    end = min(now.astimezone(timezone.utc).date(), read_on)
    start = end - timedelta(days=WINDOW_DAYS)
    days = [r for r in rec.get("days") or [] if start <= date.fromisoformat(r[0]) < end]
    complete = [r for r in days if r[1] is not None and (r[2] or 0) >= MIN_N]
    hours = rec.get("hours") or []
    cut24, cut7 = now - timedelta(hours=24), now - timedelta(days=7)

    def step(r) -> datetime:
        return datetime.strptime(r[0], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)

    def after(cut):                                                 # the hourly steps that end after the cut
        return [r for r in hours if step(r) + timedelta(hours=1) > cut]

    def until(rows):                                                # the end of the last step, never later than now
        return min(step(rows[-1]) + timedelta(hours=1), now).strftime("%Y-%m-%dT%H:%MZ") if rows else None
    h24, h7 = after(cut24), after(cut7)
    tone24, n24 = weighted(h24) if hours else (None, None)
    tone7, n7 = weighted(h7) if hours else (None, None)
    if not hours:
        missing.append("the hourly series of the last 7 days has not loaded yet")
    elif tone24 is None:
        missing.append("no article in the last 24 hours")
    tones = [r[1] for r in complete]
    if not rec.get("days"):
        missing.append("the 90-day history has not loaded yet")
    elif len(complete) < 20:
        missing.append(f"only {len(complete)} days of the 90 have {MIN_N} or more articles, too few to compare")
    usable = len(complete) >= 20
    weeks = week_stretches(complete) if usable else []
    counts = [r[2] for r in complete]
    med = median(counts) if usable else None
    return {
        "day": {"tone": tone24, "articles": n24, "from": h24[0][0] if h24 else None, "to": until(h24),
                "pct": percentile(tone24, tones) if usable else None},
        "week": {"tone": tone7, "articles": n7, "from": h7[0][0] if h7 else None, "to": until(h7),
                 "pct": percentile(tone7, weeks) if weeks else None, "stretches": len(weeks)},
        "range": {"days": len(complete), "from": complete[0][0] if complete else None, "to": complete[-1][0] if complete else None,
                  "low": round(min(tones), 2) if usable else None, "high": round(max(tones), 2) if usable else None,
                  "median": round(median(tones), 2) if usable else None},
        "volume": {"day": n24, "medianDay": med, "ratio": round(n24 / med, 2) if med and n24 is not None else None,
                   "pct": percentile(float(n24), [float(c) for c in counts]) if usable and n24 is not None else None},
        "spark": [[d, t, n] for d, t, n in days if t is not None],
        "chart": rec.get("chart") or [],
        "headlines": rec.get("heads") or [],
        "at": {"hours": rec.get("hoursAt"), "days": rec.get("daysAt"), "headlines": rec.get("headsAt")},
        "errors": rec.get("errors") or {},
        "missing": missing,
    }


def view(kept: Optional[dict], now: datetime) -> dict:
    topics = (kept or {}).get("topics") or {}
    out = []
    for key, name, group, query in TOPICS:
        out.append({"key": key, "name": name, "about": ABOUT[key], "group": group, "query": query + LANG, **topic_view(topics.get(key), now)})
    ready = any(t["at"]["hours"] for t in out)
    notes = [] if ready else ["World news tone loads every hour from GDELT; nothing is stored yet."]
    stale = [t["name"] for t in out if t["at"]["hours"] and now - datetime.fromisoformat(t["at"]["hours"]) > timedelta(hours=3)]
    if stale:
        notes.append(f"Not refreshed in the last 3 hours (GDELT did not answer): {', '.join(stale)}. Their figures are from the time shown on each card.")
    return {"ready": ready, "at": (kept or {}).get("at"), "groups": [{"key": k, "name": n} for k, n in GROUPS], "topics": out,
            "source": SOURCE, "minArticles": MIN_N, "windowDays": WINDOW_DAYS, "notes": notes}


# ------------------------------------------------------------------------------------------------------------------ the job
class Pacer:
    """One GDELT call at a time, at least `pace` seconds after the previous one ended; a refusal (429), a dropped connection or a gateway
    error (502 to 504) is retried once after BACKOFF. Counts refusals in a row so the run can stop politely."""

    def __init__(self, client: httpx.AsyncClient, pace: float, backoff: float, stop_at: Optional[float]):
        self.client, self.pace, self.backoff, self.stop_at = client, pace, backoff, stop_at
        self.calls = self.refused = self.refused_row = 0
        self.last = 0.0

    def out_of_time(self) -> bool:
        return self.stop_at is not None and time.monotonic() >= self.stop_at

    async def ask(self, query: str, params: dict) -> Tuple[Optional[dict], Optional[str]]:
        for attempt in (0, 1):
            wait = self.last + self.pace - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            self.calls += 1
            try:
                r = await self.client.get(DOC_URL, params={"query": query, "format": "json", **params})
                status, text = r.status_code, r.text
            except httpx.HTTPError as e:
                status, text = None, type(e).__name__
            self.last = time.monotonic()
            if status == 429:
                self.refused += 1
                self.refused_row += 1
                if attempt == 0 and self.refused_row < LIMITED_STOP and not self.out_of_time():
                    await asyncio.sleep(self.backoff)
                    continue
                return None, "GDELT asked for fewer requests (HTTP 429)"
            self.refused_row = 0
            if status is None or status in (502, 503, 504):              # dropped, or a gateway in between gave up: once more after a pause
                if attempt == 0 and not self.out_of_time():
                    await asyncio.sleep(self.backoff)
                    continue
                return None, f"no answer from GDELT ({text if status is None else f'HTTP {status}'})"
            if status != 200:
                return None, f"GDELT answered HTTP {status}"
            body = parse_json(text)
            if body is None:
                return None, "GDELT answered: " + " ".join(text.split())[:160]
            return body, None
        return None, "no answer from GDELT"


def _iso(now: datetime) -> str:
    return now.astimezone(timezone.utc).isoformat(timespec="minutes")


async def load(redis) -> Optional[dict]:
    raw = await redis.get(KEY)
    return orjson.loads(raw) if raw else None


async def refresh(store, client: Optional[httpx.AsyncClient] = None, pace: float = PACE, backoff: float = BACKOFF,
                  max_minutes: Optional[float] = None, only: Optional[List[str]] = None, now: Optional[datetime] = None) -> dict:
    """The `global-tone` job. Topics refreshed longest ago go first. Every topic: the 7-day hourly tone and count, the 24-hour tone chart and
    articles; the 3-month daily history when it was last read on an earlier UTC day (at most HISTORY_PER_RUN topics a run). No new call after
    `max_minutes`, and three refusals in a row stop the run: the rest keep their last load and go first next run. Saved after every topic."""
    redis = store.redis
    clock = (lambda: now) if now else (lambda: datetime.now(timezone.utc))
    kept = (await load(redis)) or {"topics": {}}
    kept.setdefault("topics", {})
    own = client is None
    client = client or httpx.AsyncClient(timeout=30, headers=UA)
    pacer = Pacer(client, pace, backoff, time.monotonic() + max_minutes * 60 if max_minutes else None)
    todo = [t for t in TOPICS if not only or t[0] in only]
    todo.sort(key=lambda t: (kept["topics"].get(t[0]) or {}).get("hoursAt") or "")
    history_due = sorted((t[0] for t in todo if ((kept["topics"].get(t[0]) or {}).get("daysAt") or "")[:10] < clock().date().isoformat()),
                         key=lambda k: (kept["topics"].get(k) or {}).get("daysAt") or "")[:HISTORY_PER_RUN]
    done, left, failed = [], [], []
    stopped = None
    try:
        for key, name, _group, query in todo:
            if stopped or pacer.out_of_time():
                left.append(key)
                continue
            q = query + LANG
            rec = kept["topics"].setdefault(key, {})
            rec["name"] = name
            errors: Dict[str, str] = {}
            got: Dict[str, Optional[dict]] = {}
            parts = ["tone7d", "vol7d", "chart", "arts"] + (["tone3m", "vol3m"] if key in history_due else [])
            for part in parts:
                if pacer.out_of_time() or pacer.refused_row >= LIMITED_STOP:
                    errors[part] = "not read: the run stopped first (its own deadline, or GDELT asked for fewer requests)"
                    continue
                body, err = await pacer.ask(q, PARTS[part])
                got[part] = body
                if err:
                    errors[part] = err
            if got.get("tone7d") is not None and got.get("vol7d") is not None:
                rec["hours"], rec["hoursAt"] = join(got["tone7d"], got["vol7d"], daily=False), _iso(clock())
            if got.get("chart") is not None and got.get("arts") is not None:
                bins, tones = parse_chart(got["chart"])
                rec["chart"], rec["heads"], rec["headsAt"] = bins, parse_arts(got["arts"], tones), _iso(clock())
            if got.get("tone3m") is not None and got.get("vol3m") is not None:
                rec["days"], rec["daysAt"] = join(got["tone3m"], got["vol3m"], daily=True), _iso(clock())
            rec["errors"] = errors
            asked = [p for p in parts if not (errors.get(p) or "").startswith("not read")]
            (left if not asked else failed if all(p in errors for p in asked) else done).append(key)
            if pacer.refused_row >= LIMITED_STOP:
                stopped = "GDELT asked for fewer requests three times in a row"
            kept["at"] = _iso(clock())
            await redis.set(KEY, orjson.dumps(kept), ex=TTL)
    finally:
        if own:
            await client.aclose()
    out = {"status": "ok" if done else "failed", "topics": len(done), "failed": failed, "left": left, "calls": pacer.calls,
           "refused": pacer.refused, "history": [k for k in history_due if k in done]}
    if stopped:
        out["why"] = stopped
    if not done:
        out["error"] = "GDELT answered for no topic"
    return out


# ------------------------------------------------------------------------------------------------------------------ the route
@router.get("/api/lab/mood/tone")
async def world_tone(request: Request, _ctx: Ctx = Depends(lab_ctx)):
    """World news tone for the Global Market mood: each topic's tone over 24 hours and 7 days against its own 90 days, its article volume, the
    90-day daily tone line and the last day's headlines. Served from what the hourly job stored; nothing is fetched here."""
    now = datetime.now(timezone.utc)
    body = {**view(await load(request.app.state.store.redis), now), "asOf": now.astimezone(IST).isoformat(timespec="seconds")}
    return Response(content=orjson.dumps(body), media_type="application/json", headers={"Cache-Control": "no-store"})
