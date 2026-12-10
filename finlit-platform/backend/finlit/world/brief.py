"""The India pre-open brief and the evening wrap (Global Desk Part 11, docs/WORLD.md D89-D92, task #641).

Two editions a day, built by the `world-brief` job from FinLit's own tables, never fetched again:

  * the morning brief (from 07:50 IST, after the sector job's last start at 07:30 and before NSE's 09:00 pre-open): GIFT Nifty as a market-implied
    level when NSE IX's last trade is fresh, else FinLit's overnight India signal said plainly in its place (D3, D59); how India's shares traded in
    New York overnight (the overnight India gauge, INDA, EPI, SMIN and the five ADRs, Part 26) beside the US close; Asia this morning (Part 7's
    screen); Brent, the rupee (FBIL's reference rate, series `usdinr_fbil`) and the US 10-year yield; the prior session's FPI and DII flows; the top
    stories of the night with their "how it reaches India" lines (Part 10); today's calendar with its India angles (Part 8); shipping-lane stress
    and the Fed path odds where stored (Part 26);
  * the evening wrap (from 20:30 IST, after the flows job's evening run from 19:10): what India's market did today from FinLit's own stores (the
    Nifty 50 close in the index store, the advance-decline count and each NSE sector's median move from the day's candles), the same day's flows,
    what the world did (Europe, Asia, the US session so far), the day's stories and the calendar up to the next trading day.

Every figure comes from SQL with its source, delay and as-of time or day; a figure FinLit does not hold, or holds too old, is a dash with the reason,
never a guess (D90). The text is FinLit's template (labelled "Automated brief"); optional prose comes from the AI router's "brief" task (Part 23),
checked by the router and again by `problems` below; when no provider answers, or the text fails a check, the brief is complete without it (D92).
`problems` is Part 0's advice-word check (finlit.wording) plus the brief's own: no opening calls ("Nifty set to open higher") and no forecasts.
Weekends and NSE holidays get an edition too, marked as such (D91). Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import logging
import re
import statistics
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple
from zoneinfo import ZoneInfo

import orjson

from .. import wording

log = logging.getLogger("finlit.world.brief")

IST = ZoneInfo("Asia/Kolkata")
NY = ZoneInfo("America/New_York")
TEMPLATE = "2026-12-10.1"
LABEL = "Automated brief"
LABEL_NOTE = ("Built by FinLit's template from FinLit's own stored figures and stories, every figure with its source and time. Not written or "
              "reviewed by a person.")
AI_LABEL = "AI-assisted · Not reviewed"
EDITIONS = ("morning", "evening")
EDITION_NAME = {"morning": "Pre-open brief", "evening": "Evening wrap"}
MORNING_AT = (7, 50)              # after the sector job's last start (07:30) and before NSE's pre-open (09:00); D89
EVENING_AT = (20, 30)             # after the flows job's evening run (from 19:10) and the day's candles; D89
MORNING_UNTIL = (15, 30)          # a morning edition still owed (a busy or restarted server) is built until the close, marked late; then it waits for tomorrow
DEADLINE_MIN = 3.0
STORIES_MAX, STORIES_MIN = 5, 3
STORY_HOURS = {"morning": 12, "evening": 13}     # since the other edition: 20:30 to 07:50 is 11 h 20, 07:50 to 20:30 is 12 h 40
CAL_MIN_IMPORTANCE = 2
CAL_MAX = 12
SECTOR_MIN = 5                    # a sector's median move needs at least this many companies with both closes
FLOWS_MAX_AGE_D = 5
FBIL_MAX_AGE_D = 7
GEN_KEY = "world:brief:gen"
META = "world.brief"

US_KEYS = ("sp500", "nasdaq", "dow")
US_FUTURES = ("esf", "nqf")
INDIA_NY = ("inda", "epi", "smin", "adr_hdb", "adr_ibn", "adr_infy", "adr_wit", "adr_rdy")
ASIA_KEYS = ("nikkei", "hangseng", "shanghai", "kospi", "taiex", "asx200", "sti")
EUROPE_KEYS = ("ftse", "dax", "cac", "stoxx50")
FLOW_SOURCE = {"nsdl": "NSDL", "nse": "NSE (same-day report)", "manual": "Entered by FinLit's team from the exchange's report"}

DISCLAIMER = ("The brief describes figures and news already published, each with its source and time. It does not say how any market opens or "
              "moves next, and it is not a recommendation. Information only, not investment advice.")
GIFT_LINE = "A market-implied level for the Nifty 50 from futures traded in GIFT City; not a forecast of the open."
CARRY = "A futures price includes the cost of carrying the position to expiry, so it differs from the index even on a quiet day."
PROXY_LINE = ("GIFT Nifty has no current trade from NSE IX (its last trade is more than 15 minutes old, or NSE IX is shut), so FinLit's overnight "
              "India signal is shown in its place: how India's shares traded in New York, in rupees, weighted like the Nifty 50.")
FED_ODDS_WHY = ("Not stored in FinLit yet: the Fed path odds have no reader (Part 26's policy path); the Atlanta Fed's Market Probability Tracker "
                "shows them.")

# The brief's own check, beside Part 0's advice words: no opening call and no forecast in FinLit's text or the AI's.
NOT_FORECAST = re.compile(r"\b(?:not|never|no|nor) (?:a |an )?(?:forecasts?|predictions?)\b|\bdoes not say how\b", re.I)
OPENING = re.compile(
    r"\b(?:set|poised|likely|expected|seen|tipped|headed|heading|indicated|indicating|signall?(?:ing|s)|points?|pointing|looks?|looking) "
    r"(?:for|to) (?:an? )?(?:open|start|opening)\w*\b"
    r"|\bopen(?:s|ing|ed)? (?:higher|lower|flat|strong|weak|positive|negative|up|down|in the (?:green|red))\b"
    r"|\bgap[- ]?(?:up|down)\b"
    r"|\b(?:positive|negative|higher|lower|strong|weak|firm|soft|muted|flat|subdued|cautious|bullish|bearish) (?:open|opening|start)\b"
    r"|\b(?:will|would|could|may|might|shall|is going to|are going to|likely to|expected to|set to) "
    r"(?:rise|fall|gain|drop|climb|slide|slip|rally|decline|surge|plunge|jump|tumble|open|rebound|recover|extend|move|trade|stay|remain)\b"
    r"|\b(?:forecasts?|forecasting|predicts?|predicted|predictions?|projections?)\b"
    r"|\boutlook for (?:today|tomorrow|the (?:day|session|week))\b",
    re.I)


def problems(text: str) -> List[str]:
    """Why a line of FinLit's (or the AI's) text cannot be shown in the brief: Part 0's advice words, an opening call or a forecast; [] when it
    only describes."""
    out = list(wording.problems(text or ""))
    masked = NOT_FORECAST.sub(" ", text or "")
    for m in OPENING.finditer(masked):
        h = " ".join(m.group(0).lower().split())
        if h not in out:
            out.append(h)
    return out


# ------------------------------------------------------------------------------------------------ numbers in words
MINUS = "−"


def _num(v: float, d: int = 2) -> str:
    s = f"{abs(v):,.{d}f}"
    return (MINUS if v < 0 else "") + s


def value_text(v: Optional[float], unit: str) -> str:
    if v is None:
        return "—"
    if unit == "%":
        return f"{_num(v, 2)}%"
    if unit == "₹":
        return f"₹{_num(v, 2)}"
    if unit.startswith("US$"):
        return f"US${_num(v, 2)}{unit[3:]}"
    if unit in ("pts", "index", "points"):
        return _num(v, 2)
    return f"{_num(v, 2)} {unit}".strip()


def change_text(c: Optional[float], unit: str) -> Optional[str]:
    """A move: percentage points for a yield or rate, per cent for anything else; signed."""
    if c is None:
        return None
    sign = "+" if c > 0 else MINUS if c < 0 else "±"
    return f"{sign}{abs(c):.2f} pts" if unit == "%" else f"{sign}{abs(c):.2f}%"


def day_text(d: date) -> str:
    return f"{d.day} {d:%b}"


def when_text(as_of: Optional[str], kind: Optional[str]) -> Optional[str]:
    """'09:45 IST, 10 Dec' for a time, '9 Dec' for a day, 'Nov 2026' for a month."""
    if not as_of:
        return None
    if kind == "time":
        t = datetime.fromisoformat(as_of).astimezone(IST)
        return f"{t:%H:%M} IST, {day_text(t.date())}"
    d = date.fromisoformat(as_of[:10])
    return f"{d:%b %Y}" if kind == "month" else day_text(d)


def crore_text(v: Optional[float]) -> str:
    if v is None:
        return "—"
    return f"{'+' if v > 0 else MINUS if v < 0 else ''}₹{abs(v):,.2f} crore"


# ------------------------------------------------------------------------------------------------ one figure
def figure(key: str, label: str, value: Optional[float], unit: str, *, change: Optional[float] = None, as_of: Optional[str] = None,
           as_of_kind: str = "day", source: Optional[str] = None, delay: Optional[str] = None, why: Optional[str] = None,
           state: Optional[str] = None, note: Optional[str] = None, href: Optional[str] = None) -> Dict[str, Any]:
    """A figure as the brief stores it: the value with its unit, its change, the source, delay and as-of; or no value and the reason."""
    if value is None:
        return {"key": key, "label": label, "value": None, "unit": unit, "why": why or "No figure stored.", "href": href}
    return {"key": key, "label": label, "value": value, "unit": unit, "valueText": value_text(value, unit), "change": change,
            "changeText": change_text(change, unit), "asOf": as_of, "asOfKind": as_of_kind, "when": when_text(as_of, as_of_kind),
            "source": source, "delay": delay, "state": state, "note": note, "href": href}


def from_tile(t: Optional[Mapping[str, Any]], label: Optional[str] = None) -> Dict[str, Any]:
    """A tile of Part 7's screen (world/screen.serve) as a brief figure, with its source, delay and as-of, or its reason."""
    if not t:
        return figure("?", label or "?", None, "", why="Not on the world markets screen.")
    if t.get("value") is None:
        out = figure(t["key"], label or t["label"], None, t.get("unit") or "", why=t.get("why"))
        if t.get("last"):
            out["last"] = t["last"]
        return out
    return figure(t["key"], label or t["label"], t["value"], t.get("unit") or "", change=t.get("d1"), as_of=t.get("asOf"),
                  as_of_kind=t.get("asOfKind") or "day", source=t.get("source"), delay=t.get("delay"), state=t.get("state"))


def from_gauge(g: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not g:
        return figure("?", "?", None, "", why="No such gauge.")
    if g.get("value") is None:
        return figure(g["id"], g["label"], None, g.get("unit") or "", why=g.get("why"), href=g.get("methodUrl"))
    f = figure(g["id"], g["label"], g["value"], g.get("unit") or "", change=g.get("change"), as_of=g.get("asOf"), source=g.get("credit"),
               delay="Computed by FinLit", note=g.get("line"), href=g.get("methodUrl"))
    if f["changeText"] and g.get("unit") == "%":
        f["changeText"] = change_text(g.get("change"), "%")
    if g["id"] in ("overnight_india", "shipping_stress"):
        f["valueText"] = f"{'+' if g['value'] > 0 else ''}{_num(g['value'], 2)}%"
    return f


def short(f: Mapping[str, Any]) -> str:
    """'S&P 500 7,297.07 (−1.47%)' or 'S&P 500 — (why)'."""
    if f.get("value") is None:
        return f"{f['label']}: no figure"
    ch = f" ({f['changeText']})" if f.get("changeText") else ""
    return f"{f['label']} {f['valueText']}{ch}"


def source_line(figs: Iterable[Mapping[str, Any]]) -> Optional[str]:
    """One line naming each source, its delay and the as-of of the figures it gave, in order."""
    parts: List[str] = []
    for f in figs:
        if f.get("value") is None or not f.get("source"):
            continue
        p = " · ".join(x for x in (f["source"], f.get("delay"), f"as of {f['when']}" if f.get("when") else None) if x)
        if p not in parts:
            parts.append(p)
    return "; ".join(parts) or None


# ------------------------------------------------------------------------------------------------ the day
def ist_now(now: datetime) -> datetime:
    return now.astimezone(IST)


def due_edition(now: datetime) -> Optional[Tuple[date, str]]:
    """The edition owed at this moment (IST): the evening wrap from 20:30, the morning brief from 07:50 until the close; none in between."""
    t = ist_now(now)
    hm = (t.hour, t.minute)
    if hm >= EVENING_AT:
        return t.date(), "evening"
    if MORNING_AT <= hm < MORNING_UNTIL:
        return t.date(), "morning"
    return None


def _ist_bounds(a: date, b: date) -> Tuple[datetime, datetime]:
    return (datetime(a.year, a.month, a.day, tzinfo=IST).astimezone(timezone.utc),
            datetime(b.year, b.month, b.day, tzinfo=IST).astimezone(timezone.utc) + timedelta(days=1))


HOLIDAY_SQL = ("SELECT title, source_id, country FROM econ_events WHERE country = $1 AND title ~* 'holiday' AND status <> 'cancelled' "
               "AND scheduled_at >= $2 AND scheduled_at < $3 ORDER BY importance DESC, id LIMIT 1")


async def day_kind(conn, d: date) -> Dict[str, Any]:
    """What kind of day `d` is for India's market (D91): a weekend; an NSE holiday when the economic calendar holds an India row that day that
    names a holiday (entered by FinLit's editors from NSE's circular, or listed by Nasdaq); otherwise a trading day. Never guessed."""
    if d.weekday() >= 5:
        return {"kind": "weekend", "line": f"{d:%A}: India's market is closed."}
    lo, hi = _ist_bounds(d, d)
    row = await conn.fetchrow(HOLIDAY_SQL, "IN", lo, hi)
    if row:
        return {"kind": "holiday", "line": f"NSE holiday: India's market is closed today ({row['title']}, from the economic calendar).",
                "holiday": row["title"]}
    return {"kind": "trading", "line": "A trading day on the NSE: pre-open 09:00 to 09:08 IST, the session 09:15 to 15:30 IST.",
            "note": "Holidays are read from the economic calendar's India rows; none is listed for today."}


def next_trading_day(d: date) -> date:
    n = d + timedelta(days=1)
    while n.weekday() >= 5:
        n += timedelta(days=1)
    return n


def expected_us_session(now: datetime) -> date:
    """The newest US session that has closed by `now` (New York weekdays; holidays are read from the data, not guessed)."""
    t = now.astimezone(NY)
    d = t.date() if (t.hour, t.minute) >= (16, 0) else t.date() - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def _as_of_day(f: Mapping[str, Any], zone: ZoneInfo = NY) -> Optional[date]:
    if f.get("value") is None or not f.get("asOf"):
        return None
    if f.get("asOfKind") == "time":
        return datetime.fromisoformat(f["asOf"]).astimezone(zone).date()
    return date.fromisoformat(f["asOf"][:10])


async def us_session_note(conn, sp: Mapping[str, Any], now: datetime) -> Optional[str]:
    """When the newest US close is older than the session that should have closed: a US holiday named in the calendar, or the plain fact."""
    want = expected_us_session(now)
    have = _as_of_day(sp)
    if have is None or have >= want or sp.get("state") == "open":
        return None
    lo, hi = _ist_bounds(want, want + timedelta(days=1))
    row = await conn.fetchrow(HOLIDAY_SQL, "US", lo, hi)
    if row:
        return f"US markets were shut on {want:%A} {day_text(want)} ({row['title']}, from the economic calendar); the US figures are from {day_text(have)}."
    return (f"No US close is stored for {want:%A} {day_text(want)}: a US market holiday, or the close is not stored yet. The US figures are "
            f"from {day_text(have)}.")


# ------------------------------------------------------------------------------------------------ sections
async def rupee_fbil(conn, reg: Mapping[str, Mapping[str, Any]], day: date) -> Dict[str, Any]:
    """USD/INR from FBIL's reference rate (13:30 IST): the macro job's series `usdinr_fbil`, else the world store's FBIL rows."""
    src = (reg.get("fbil-ref-rate") or {})
    name = "FBIL reference rate"
    rows = await conn.fetch("SELECT d, v FROM macro_points WHERE series = 'usdinr_fbil' AND d <= $1 ORDER BY d DESC LIMIT 2", day)
    via = "the RBI's reference-rate archive (macro job)"
    if not rows:
        rows = await conn.fetch("SELECT date AS d, close AS v FROM world_quotes_daily WHERE symbol = 'usdinr' AND source = 'fbil-ref-rate' "
                                "AND date <= $1 ORDER BY date DESC LIMIT 2", day)
        via = "the world-markets job"
    if not rows:
        return figure("usdinr", "Rupee per US dollar", None, "₹", why="No FBIL reference rate is stored yet; the macro job reads it after 19:10 IST.")
    d0, v0 = rows[0]["d"], float(rows[0]["v"])
    if (day - d0).days > FBIL_MAX_AGE_D:
        return figure("usdinr", "Rupee per US dollar", None, "₹",
                      why=f"FBIL's newest stored rate is from {day_text(d0)}, more than {FBIL_MAX_AGE_D} days old.")
    prev = float(rows[1]["v"]) if len(rows) > 1 else None
    ch = round((v0 / prev - 1) * 100, 2) if prev else None
    f = figure("usdinr", "Rupee per US dollar", round(v0, 4), "₹", change=ch, as_of=d0.isoformat(), source=name,
               delay="Daily reference rate, 13:30 IST", note=f"Read through {via}. {src.get('attribution') or ''}".strip())
    return f


async def flows(conn, day: date, edition: str) -> Dict[str, Any]:
    """FPI (FII) and DII net flows in the cash market, ₹ crore: the prior session for the morning, today's (when stored) for the evening."""
    op = "<" if edition == "morning" else "<="
    row = await conn.fetchrow(f"SELECT d, fii_net, fii_source, dii_net, dii_source FROM flows_daily WHERE d {op} $1 AND fii_net IS NOT NULL "   # nosec B608 - op is one of two fixed strings
                              "ORDER BY d DESC LIMIT 1", day)
    if row is None:
        return {"fpi": figure("fpi", "FPI net", None, "₹ crore", why="No FII/FPI figure is stored yet; the flows job reads NSDL after each session."),
                "dii": figure("dii", "DII net", None, "₹ crore", why="No DII figure is stored yet."), "line": None, "href": "/fii-dii"}
    d = row["d"]
    if (day - d).days > FLOWS_MAX_AGE_D:
        why = f"The newest stored figure is for {day_text(d)}, more than {FLOWS_MAX_AGE_D} days old."
        return {"fpi": figure("fpi", "FPI net", None, "₹ crore", why=why), "dii": figure("dii", "DII net", None, "₹ crore", why=why), "line": None,
                "href": "/fii-dii"}
    fpi = figure("fpi", "FPI net", float(row["fii_net"]), "₹ crore", as_of=d.isoformat(), source=FLOW_SOURCE.get(row["fii_source"] or "", row["fii_source"]),
                 delay="After the session")
    fpi["valueText"] = crore_text(float(row["fii_net"]))
    if row["dii_net"] is None:
        dii = figure("dii", "DII net", None, "₹ crore", why=f"No DII figure is stored for {day_text(d)}.")
    else:
        dii = figure("dii", "DII net", float(row["dii_net"]), "₹ crore", as_of=d.isoformat(),
                     source=FLOW_SOURCE.get(row["dii_source"] or "", row["dii_source"]), delay="After the session")
        dii["valueText"] = crore_text(float(row["dii_net"]))
    late = edition == "evening" and d < day
    line = (f"Net flows in the cash market for {day_text(d)}: FPI {fpi['valueText']}, DII {dii.get('valueText') or 'no figure'}."
            + (f" Today's figures are not stored yet; these are the newest." if late else ""))
    return {"fpi": fpi, "dii": dii, "session": d.isoformat(), "line": line, "href": "/fii-dii"}


def _story_how(card: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """The impact card (Part 10) cut to the brief: the matched drivers and, for each, at most three sector lines."""
    if not card:
        return {"state": "none", "drivers": [], "why": "The impact card could not be read."}
    out = []
    for d in card.get("drivers") or []:
        lines = []
        for c in d.get("channels") or []:
            for x in c.get("rules") or []:
                lines.append({"name": x["name"], "sector": x.get("sector"), "level": x.get("levelLabel"), "effect": x.get("effectLabel"), "line": x["line"],
                              "channel": c["name"], "pulse": x.get("pulse")})
                if len(lines) >= 3:
                    break
            if len(lines) >= 3:
                break
        out.append({"code": d["code"], "name": d["name"], "match": d.get("matchLabel"), "move": d.get("moveLine"), "href": d.get("href"),
                    "lines": lines})
    state = card.get("state") or ("linked" if out else "none")
    no = card.get("noLink") or {}
    return {"state": state, "drivers": out[:2], "why": None if out else (no.get("why") or None), "title": card.get("title")}


async def stories(store, now: datetime, edition: str) -> Dict[str, Any]:
    """The desk's top stories seen in the hours since the other edition: only those the market gate keeps (task #646, D109), ranked as the
    desk's World tab ranks them (importance v2, global first, D111-D112), each with the Indian sectors and shares it reaches and its "how it
    reaches India" lines from the impact card (Part 10)."""
    from . import channels, desk, impact_api, stories_view, wire_view
    hours = STORY_HOURS[edition]
    f = desk.parse(hours=hours, bands=tuple(wire_view.BANDS))
    base = await stories_view.build_base(store, now)
    picked = desk.select(base["stories"], f, now, wire_view.BANDS)[:STORIES_MAX]
    library = await channels.library(store.pool) if picked else {}
    items = []
    for s in picked:
        try:
            card = await impact_api.card(store, int(s["id"]), library, signed_in=False)
        except Exception:   # the card is a convenience here; the story still shows
            log.warning("world brief: impact card %s could not be read", s["id"], exc_info=True)
            card = None
        summary = (s.get("summary") or {}).get("text")
        if summary and problems(summary):
            summary = None
        items.append({"id": s["id"], "headline": s["title"], "outlet": (s.get("lead") or {}).get("outlet"), "url": (s.get("lead") or {}).get("url"),
                      "href": f"/world/story/{s['id']}", "lastSeen": s.get("lastSeen"), "when": s.get("lastSeenFull") or s.get("lastSeenText"),
                      "outlets": s.get("outlets"), "official": s.get("official"), "officialSource": s.get("officialSource"),
                      "importance": {"score": s["importance"]["score"], "level": s["importance"].get("level")},
                      "summary": summary, "summaryLabel": (s.get("summary") or {}).get("label") if summary else None,
                      "facts": s.get("facts"), "how": _story_how(card), "reaches": _reaches(s.get("market"))})
    why = None
    if not items:
        why = f"No market-moving story was seen on the Global Desk in the last {hours} hours."
    elif len(items) < STORIES_MIN:
        why = (f"Only {len(items)} market-moving {'story was' if len(items) == 1 else 'stories were'} seen on the Global Desk in the last "
               f"{hours} hours.")
    return {"items": items, "hours": hours, "why": why, "href": "/world", "note": STORIES_NOTE}


STORIES_NOTE = ("Only world news that moves a market and reaches an Indian sector or listed share. Ranked by FinLit's importance for India "
                "(the sectors and shares it reaches, the market move, coverage, recency); headlines are the outlets' own.")


def _reaches(market: Any) -> Optional[Dict[str, Any]]:
    """The Indian sectors (with their Sector Pulse pages) and listed shares a story reaches, from the market gate's decision."""
    m = market or {}
    if not m.get("kept"):
        return None
    return {"sectors": [{"code": x["code"], "name": x["name"], "href": x.get("href") or f"/world?reach={x['code']}"} for x in (m.get("sectors") or ())[:4]],
            "shares": [{"symbol": x["symbol"], "name": x["name"], "href": x.get("href") or f"/stocks/{x['symbol']}"} for x in (m.get("shares") or ())[:4]]}


async def calendar(conn, a: date, b: date, now: datetime) -> Dict[str, Any]:
    """The calendar's events between two IST days (Part 8), medium and high importance for India, each with its India angle."""
    from . import calendar_api as CA
    evs = [e for e in await CA.events(conn, a, b, now) if e["importance"] >= CAL_MIN_IMPORTANCE and e["status"] != "cancelled"]
    evs.sort(key=lambda e: (-(e["importance"] >= 3), e["at"]))
    keep = sorted(evs[:CAL_MAX], key=lambda e: e["at"])
    items = [{"id": e["id"], "day": e["day"], "ist": e["ist"], "time": e["time"], "allDay": e["allDay"], "country": e["country"],
              "countryName": e["countryName"], "title": e["title"], "importance": e["importance"], "importanceLabel": e["importanceLabel"],
              "category": e["categoryLabel"], "angle": e["angle"], "angleWhy": e["angleWhy"], "driverHref": e["driverHref"],
              "driverName": e["driverName"], "actual": e["actual"], "actualWhy": e["actualWhy"], "prior": e["prior"], "priorWhy": e["priorWhy"],
              "expected": ({k: e["forecast"].get(k) for k in ("value", "label", "source")} if e.get("forecast") else None),
              "source": e["source"]["name"], "sourceUrl": e["source"].get("url")} for e in keep]
    span = day_text(a) if a == b else f"{day_text(a)} to {day_text(b)}"
    return {"from": a.isoformat(), "to": b.isoformat(), "span": span, "items": items, "count": len(evs), "href": "/world/calendar",
            "why": None if items else f"No medium- or high-importance release or decision is in the calendar for {span}.",
            "note": "Times in IST. Importance for India and the India angle are FinLit's own; the figures are the sources'."}


async def india_today(conn, day: date) -> Dict[str, Any]:
    """The evening wrap's India section, from FinLit's own stores: the Nifty 50 close (index store), the advance-decline count of NSE shares and
    each NSE sector's median move (the day's candles and FinLit's NSE classification)."""
    rows = await conn.fetch("SELECT d, close FROM flows_index WHERE code = 'NIF50' AND close > 0 AND d <= $1 ORDER BY d DESC LIMIT 2", day)
    if not rows:
        nifty = figure("nifty50", "Nifty 50", None, "pts", why="No Nifty 50 close is stored in FinLit's index store yet.")
    else:
        d0, c0 = rows[0]["d"], float(rows[0]["close"])
        ch = round((c0 / float(rows[1]["close"]) - 1) * 100, 2) if len(rows) > 1 else None
        nifty = figure("nifty50", "Nifty 50", c0, "pts", change=ch, as_of=d0.isoformat(), source="FinLit's index store", delay="Session close",
                       href="/indices/NIF50")
    session = await conn.fetchval("SELECT max(day) FROM daily_candles WHERE day <= $1 AND day >= $2", day, day - timedelta(days=10))
    out: Dict[str, Any] = {"nifty": nifty, "session": session.isoformat() if session else None, "href": "/markets"}
    if session is None:
        out.update(breadth=None, sectors=[], why="No session's candles are stored for the last 10 days.")
        return out
    moves = await conn.fetch(
        "WITH t AS (SELECT symbol, close FROM daily_candles WHERE day = $1 AND exch = 'NSE' AND close > 0), "
        "p AS (SELECT DISTINCT ON (d.symbol) d.symbol, d.close FROM daily_candles d JOIN t USING (symbol) WHERE d.day < $1 AND d.day >= $2 AND d.close > 0 "
        "ORDER BY d.symbol, d.day DESC) "
        "SELECT t.symbol, t.close / p.close - 1 AS r, c.sector FROM t JOIN p USING (symbol) LEFT JOIN company_classification c ON c.symbol = t.symbol",
        session, session - timedelta(days=10))
    up = sum(1 for m in moves if m["r"] > 0)
    down = sum(1 for m in moves if m["r"] < 0)
    flat = len(moves) - up - down
    out["breadth"] = {"up": up, "down": down, "flat": flat, "total": len(moves), "asOf": session.isoformat(), "when": day_text(session),
                      "source": "FinLit's price store (NSE end-of-day candles)", "line":
                      f"{up:,} NSE shares rose, {down:,} fell and {flat:,} were unchanged on {day_text(session)} (shares with both closes stored)."}
    by: Dict[str, List[float]] = {}
    for m in moves:
        if m["sector"]:
            by.setdefault(m["sector"], []).append(float(m["r"]))
    secs = sorted(({"sector": s, "median": round(statistics.median(v) * 100, 2), "n": len(v), "up": sum(1 for x in v if x > 0)}
                   for s, v in by.items() if len(v) >= SECTOR_MIN), key=lambda x: (-x["median"], x["sector"]))
    for s in secs:
        s["changeText"] = change_text(s["median"], "pct")
    out["sectors"] = secs
    out["sectorNote"] = (f"The median move of the companies FinLit classifies in each NSE sector (at least {SECTOR_MIN} with both closes), from the "
                         "day's candles; a sector index can differ, as it weights companies by size.")
    if session != day:
        out["why"] = (f"No candles are stored for {day_text(day)} yet (an NSE holiday, or the day's file is not stored yet); the figures are for "
                      f"{day_text(session)}.")
    return out


# ------------------------------------------------------------------------------------------------ the edition
async def gather(store, conn, day: date, edition: str, now: datetime) -> Tuple[Dict[str, Any], List[str]]:
    """Every section of one edition from the stored tables, and the reasons of any section that could not be read."""
    from . import calendar_api as CA
    from . import gauges as G
    from . import screen
    from .markets import register
    errors: List[str] = []
    reg = await register(conn)
    kind = await day_kind(conn, day)
    body: Dict[str, Any] = {"day": {"date": day.isoformat(), "weekday": f"{day:%A}", **kind}}
    try:
        board = await screen.board(conn, reg, now)
    except Exception as e:   # the screen's store could not be read: every market figure says so
        log.warning("world brief: the screen could not be read", exc_info=True)
        errors.append(f"world markets screen: {type(e).__name__}")
        board = {"tiles": [], "gauges": [], "gift": {}}
    tiles = {t["key"]: t for t in board["tiles"]}
    gauges = {g["id"]: g for g in board["gauges"]}
    blank = "The world markets screen could not be read for this edition."
    tile = lambda k: from_tile(tiles.get(k)) if k in tiles else figure(k, screen.BY_KEY[k]["label"] if k in screen.BY_KEY else k, None, "", why=blank)   # noqa: E731

    rupee = await rupee_fbil(conn, reg, day)
    body["markets"] = {"items": [tile("brent"), rupee, tile("us10y")], "title": "Oil, the rupee and US yields",
                       "href": "/world/markets?tab=commodities"}
    if edition == "morning":
        g = board.get("gift") or {}
        on = gauges.get("overnight_india")
        if g.get("value") is not None and not g.get("stale"):
            gift = from_tile(g, "GIFT Nifty")
            gift["note"] = GIFT_LINE
            vs = g.get("vsNifty")
            body["india_open"] = {"kind": "gift", "gift": gift, "line": GIFT_LINE,
                                  "gap": ({"niftyClose": vs["niftyClose"], "niftyDate": vs["niftyDate"], "gap": vs["gap"], "gapPct": vs["gapPct"],
                                           "line": (f"{_num(abs(vs['gap']), 2)} points ({abs(vs['gapPct']):.2f}%) {'above' if vs['gap'] > 0 else 'below' if vs['gap'] < 0 else 'level with'} "
                                                    f"the Nifty 50's close of {day_text(date.fromisoformat(vs['niftyDate']))} in FinLit's index store. {CARRY}")}
                                          if vs else None),
                                  "gapWhy": g.get("vsNiftyWhy"), "contract": (g.get("extra") or {}).get("contract"), "href": "/world/markets"}
        else:
            last = from_tile(g, "GIFT Nifty") if g else figure("giftnifty", "GIFT Nifty", None, "pts", why=blank)
            body["india_open"] = {"kind": "proxy", "gift": last, "line": PROXY_LINE, "signal": from_gauge(on) if on else
                                  figure("overnight_india", "Overnight India signal", None, "%", why=blank), "href": "/world/markets"}
        sp = tile("sp500")
        body["overnight"] = {"title": "Overnight in New York", "signal": from_gauge(on) if on else figure("overnight_india", "Overnight India signal", None, "%", why=blank),
                             "us": [tile(k) for k in US_KEYS], "india": [tile(k) for k in INDIA_NY], "futures": [tile(k) for k in US_FUTURES],
                             "usNote": await us_session_note(conn, sp, now), "href": "/world/markets?tab=funds"}
        body["asia"] = {"title": "Asia this morning", "items": [tile(k) for k in ASIA_KEYS], "href": "/world/markets",
                        "note": "Asian markets open before India; a figure marked trading is the latest price (delayed 15 min), otherwise the last close."}
        body["gauges"] = {"title": "Rates and shipping", "items": [
            {**figure("fed_odds", "Fed path odds", None, "%", why=FED_ODDS_WHY), "link": CA.FED_ODDS["url"], "linkLabel": CA.FED_ODDS["source"]},
            from_gauge(gauges.get("shipping_stress")) if gauges.get("shipping_stress") else figure("shipping_stress", "Shipping-lane stress", None, "%", why=blank),
            from_gauge(gauges.get("dollar")) if gauges.get("dollar") else figure("dollar", "Dollar gauge", None, "points", why=blank)],
            "href": "/world/gauges"}
        cal_from = cal_to = day
    else:
        try:
            body["india_today"] = await india_today(conn, day)
        except Exception as e:
            log.warning("world brief: India today could not be read", exc_info=True)
            errors.append(f"India today: {type(e).__name__}")
            body["india_today"] = {"nifty": figure("nifty50", "Nifty 50", None, "pts", why="This part could not be read for this edition."),
                                   "breadth": None, "sectors": [], "why": "FinLit's price store could not be read for this edition."}
        if kind["kind"] != "trading":
            body["india_today"]["closed"] = kind["line"]
        body["world_today"] = {"title": "What the world did", "europe": [tile(k) for k in EUROPE_KEYS], "asia": [tile(k) for k in ASIA_KEYS],
                               "us": [tile(k) for k in US_KEYS], "futures": [tile(k) for k in US_FUTURES], "href": "/world/markets",
                               "note": "Europe and the US trade while India is shut: a figure marked trading is the latest price (delayed 15 min)."}
        cal_from, cal_to = day + timedelta(days=1), next_trading_day(day)
    try:
        body["flows"] = await flows(conn, day, edition)
    except Exception as e:
        errors.append(f"flows: {type(e).__name__}")
        body["flows"] = {"fpi": figure("fpi", "FPI net", None, "₹ crore", why="The flows table could not be read."),
                         "dii": figure("dii", "DII net", None, "₹ crore", why="The flows table could not be read."), "line": None, "href": "/fii-dii"}
    try:
        body["calendar"] = await calendar(conn, cal_from, cal_to, now)
    except Exception as e:
        errors.append(f"calendar: {type(e).__name__}")
        body["calendar"] = {"items": [], "why": "The economic calendar could not be read for this edition.", "href": "/world/calendar"}
    body["calendar"]["title"] = "Today's calendar" if edition == "morning" else ("Tomorrow's calendar" if cal_from == cal_to else "The calendar to the next trading day")
    try:
        body["stories"] = await stories(store, now, edition)
    except Exception as e:
        log.warning("world brief: stories could not be read", exc_info=True)
        errors.append(f"stories: {type(e).__name__}")
        body["stories"] = {"items": [], "why": "The Global Desk's stories could not be read for this edition.", "href": "/world"}
    body["stories"]["title"] = "Overnight stories and how they reach India" if edition == "morning" else "The day's stories and how they reach India"
    return body, errors


def headlines(body: Mapping[str, Any], edition: str) -> List[Dict[str, Any]]:
    """The free headline version: one line per part, each with its sources and as-of. Every figure is the body's; a blank says why."""
    out: List[Dict[str, Any]] = []

    def add(hid: str, title: str, text: str, figs: Sequence[Mapping[str, Any]] = (), source: Optional[str] = None, href: Optional[str] = None):
        out.append({"id": hid, "title": title, "text": text, "source": source if source is not None else source_line(figs), "href": href})

    day = body["day"]
    if day["kind"] != "trading":
        add("day", "Today", day["line"])
    if edition == "morning":
        io = body["india_open"]
        if io["kind"] == "gift":
            g = io["gift"]
            gap = f" {io['gap']['line'].split('. ')[0]}." if io.get("gap") else ""
            add("gift", "GIFT Nifty", f"GIFT Nifty {g['valueText']} at {g['when']}: a market-implied level, not a forecast of the open.{gap}", [g], href=io["href"])
        else:
            s = io["signal"]
            text = (f"GIFT Nifty has no current trade; FinLit's overnight India signal stands in: {s['valueText']} for the US session of {s['when']}."
                    if s.get("value") is not None else f"GIFT Nifty has no current trade, and the overnight India signal has no figure: {s['why']}")
            add("gift", "Before the open", text, [s], href=io["href"])
        ov = body["overnight"]
        us = [f for f in ov["us"] if f.get("value") is not None]
        if us:
            when = us[0].get("when")
            add("us", "US close", f"{', '.join(short(f) for f in us)}{f' ({when})' if when else ''}." + (f" {ov['usNote']}" if ov.get("usNote") else ""), us, href=ov["href"])
        else:
            add("us", "US close", f"No US index figure: {ov['us'][0]['why']}", [], "")
        india = [f for f in ov["india"] if f.get("value") is not None and f["key"] in ("inda", "adr_infy", "adr_hdb")]
        if india:
            add("india-ny", "India in New York", f"{', '.join(short(f) for f in india)}.", india, href=ov["href"])
        asia = [f for f in body["asia"]["items"] if f.get("value") is not None][:4]
        if asia:
            add("asia", "Asia", f"{', '.join(short(f) for f in asia)}.", asia, href=body["asia"]["href"])
        else:
            add("asia", "Asia", f"No Asian index figure: {body['asia']['items'][0]['why']}", [], "")
    else:
        it = body["india_today"]
        n = it["nifty"]
        if it.get("closed"):
            add("india", "India today", it["closed"])
        elif n.get("value") is not None:
            b = it.get("breadth")
            tail = f" {b['line']}" if b else ""
            ch = f" ({n['changeText']})" if n.get("changeText") else ""
            add("india", "India today", f"Nifty 50 closed at {n['valueText']}{ch} on {n['when']}.{tail}", [n], href=it.get("href"))
        else:
            add("india", "India today", f"No Nifty 50 close: {n['why']}", [], "")
        secs = it.get("sectors") or []
        if len(secs) >= 2 and not it.get("closed"):
            top, low = secs[0], secs[-1]
            add("sectors", "Sectors", f"Widest rise: {top['sector']} ({top['changeText']} median, {top['n']} companies); widest fall: {low['sector']} "
                f"({low['changeText']} median, {low['n']} companies).", [], f"FinLit's price store · {it['breadth']['when']}" if it.get("breadth") else "",
                "/sectors")
        w = body["world_today"]
        eu = [f for f in w["europe"] if f.get("value") is not None][:3]
        us = [f for f in w["us"] if f.get("value") is not None][:2]
        if eu or us:
            add("world", "The world", f"{', '.join(short(f) for f in eu + us)}.", eu + us, href=w["href"])
    mk = [f for f in body["markets"]["items"] if f.get("value") is not None]
    if mk:
        add("markets", "Oil, rupee, yields", f"{', '.join(short(f) for f in mk)}.", mk, href=body["markets"]["href"])
    fl = body["flows"]
    if fl.get("line"):
        add("flows", "FPI and DII", fl["line"], [fl["fpi"], fl["dii"]], href=fl["href"])
    else:
        add("flows", "FPI and DII", f"No flows figure: {fl['fpi']['why']}", [], "", fl["href"])
    st = body["stories"]
    shown = [x for x in st.get("items") or [] if not problems(x["headline"])]     # an outlet's headline FinLit could not repeat is left out of the line
    if shown:
        first = shown[0]
        links = [d["name"] for d in first["how"]["drivers"]]
        add("stories", "Top story", f"{first['headline']} ({first['outlet']})" + (f"; reaches India through {', '.join(links)}." if links else "."),
            [], f"{len(st['items'])} stories in the last {st['hours']} hours on the Global Desk", "/world")
    else:
        add("stories", "Stories", st.get("why") or "No story.", [], "", "/world")
    cal = body["calendar"]
    if cal.get("items"):
        hi = [e for e in cal["items"] if e["importance"] >= 3] or cal["items"]
        nxt = hi[0]
        add("calendar", cal["title"], f"{len(cal['items'])} events with an India angle; {'first' if len(hi) == len(cal['items']) else 'first of high importance'}: "
            f"{nxt['title']} ({nxt['countryName']}, {nxt['ist']}).", [], f"{nxt['source']} · FinLit's economic calendar", "/world/calendar")
    else:
        add("calendar", cal.get("title") or "Calendar", cal.get("why") or "No event.", [], "", "/world/calendar")
    return out


OWN_KEYS = ("text", "line", "note", "why", "usNote", "sectorNote", "closed", "gapWhy", "title")


def own_lines(x: Any, key: str = "") -> List[str]:
    """Every string of FinLit's own text in an edition (the keys above); headlines, outlets and calendar titles are the sources' own."""
    if isinstance(x, dict):
        out: List[str] = []
        for k, v in x.items():
            if k in ("headline", "items") and isinstance(v, str):
                continue
            out += own_lines(v, k)
        return out
    if isinstance(x, list):
        return [s for v in x for s in own_lines(v, key)]
    if isinstance(x, str) and key in OWN_KEYS:
        return [x]
    return []


def _strip_refused(x: Any, bad: set, key: str = "") -> Any:
    if isinstance(x, dict):
        return {k: _strip_refused(v, bad, k) for k, v in x.items()}
    if isinstance(x, list):
        return [_strip_refused(v, bad, key) for v in x]
    if isinstance(x, str) and key in OWN_KEYS and x in bad:
        return None
    return x


def checked(body: Dict[str, Any], heads: List[Dict[str, Any]]) -> Tuple[Dict[str, Any], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Runs the brief's check over every line of FinLit's own text; a refused line is left out (and listed), never shown."""
    found = []
    bad = set()
    for s in own_lines(body) + own_lines(heads):
        p = problems(s)
        if p and s not in bad:
            bad.add(s)
            found.append({"line": s[:300], "problems": p})
    if not bad:
        return body, heads, []
    return _strip_refused(body, bad), [h for h in heads if h["text"] not in bad], found


def sources_of(body: Mapping[str, Any]) -> List[str]:
    out: List[str] = []

    def walk(x: Any) -> None:
        if isinstance(x, dict):
            if x.get("value") is not None and x.get("source") and x["source"] not in out:
                out.append(x["source"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(body)
    return out


# ------------------------------------------------------------------------------------------------ the optional AI prose (D92)
SYSTEM = ("You write two or three plain sentences, at most 70 words, that sum up FinLit's {name} for India from the lines given and nothing else. "
          "Describe what the figures and stories show. Never advise, never rate, never say how any market will open or move, never forecast, and "
          "state no figure that is not in the lines, written exactly as given. Answer only JSON: {{\"summary\": \"...\"}}.")
SCHEMA = {"type": "object", "required": ["summary"], "additionalProperties": False,
          "properties": {"summary": {"type": "string", "minLength": 40, "maxLength": 600}}}


async def ai_ready(store, env: Optional[Mapping[str, str]] = None) -> bool:
    """Whether any provider could serve the brief task now (on, client built, key set, model chosen); quota is the router's to judge."""
    from ..ai import providers
    try:
        rows = await providers.load(store.pool)
    except Exception:
        return False
    env = env if env is not None else providers.env_now()
    return any(providers.readiness(r, env)[0] == "ready" for r in providers.order(rows, "brief"))


async def prose(store, heads: Sequence[Mapping[str, Any]], edition: str, router: Any = None, deadline_s: float = 60.0) -> Tuple[Optional[Dict[str, Any]], str, Dict[str, Any]]:
    """(the AI text with its label, or None; the note saying what happened; the attempt for the run record). The template is the floor: any
    failure leaves the brief complete without prose."""
    from ..ai.clients import Prompt
    from ..ai.validators import Spec
    lines = [h["text"] for h in heads if h.get("text")]
    if not lines:
        return None, "No line to sum up.", {}
    own = router is None
    if own:
        if not await ai_ready(store):
            return None, "No AI provider is set up, so the brief is FinLit's template only.", {"asked": False}
        from ..ai.router import Router
        router = Router(store, deadline_s=deadline_s)
    try:
        facts = {"lines": " | ".join(lines)}
        prompt = Prompt(system=SYSTEM.format(name=EDITION_NAME[edition].lower()), user=orjson.dumps({"lines": lines}).decode(), max_tokens=300,
                        temperature=0.2)
        res = await router.call("brief", prompt, Spec(schema=SCHEMA, facts=facts), facts=facts)
    except Exception as e:   # the router never raises for a provider; this is the database or Redis
        log.warning("world brief: the AI router could not be asked", exc_info=True)
        return None, "The AI router could not be asked, so the brief is FinLit's template only.", {"asked": True, "error": type(e).__name__}
    finally:
        if own:
            await router.close()
    tried = [{"provider": t.get("provider"), "outcome": t.get("outcome")} for t in (res.tried or [])]
    text = (res.data or {}).get("summary") if res.ok and isinstance(res.data, dict) else None
    if not text:
        return None, "No AI provider gave a text that passed the checks, so the brief is FinLit's template only.", {"asked": True, "tried": tried}
    bad = problems(text)
    if bad:
        return None, ("The AI text was refused by the brief's wording check (" + ", ".join(bad) + "), so the brief is FinLit's template only."), \
            {"asked": True, "tried": tried, "refused": bad}
    return {"text": " ".join(text.split()), "label": res.label}, "AI-assisted summary of the lines below; every figure in it is from them.", \
        {"asked": True, "tried": tried, "provider": res.provider}


# ------------------------------------------------------------------------------------------------ the job
async def stored(conn, day: date, edition: str) -> bool:
    return bool(await conn.fetchval("SELECT 1 FROM world_briefs WHERE day = $1 AND edition = $2", day, edition))


async def has_work(store, now: Optional[datetime] = None) -> bool:
    """The probe: an edition is owed now and not stored yet."""
    owed = due_edition(now or datetime.now(timezone.utc))
    if owed is None:
        return False
    async with store.pool.acquire() as conn:
        return not await stored(conn, *owed)


async def forget(store) -> None:
    try:
        await store.redis.incr(GEN_KEY)
    except Exception:   # nosec B110 - the cached copies expire on their own
        pass


async def build(store, day: date, edition: str, now: datetime, router: Any = None, ai: bool = True, deadline_s: float = 60.0) -> Dict[str, Any]:
    """Builds one edition and stores it (a rebuild of the same day and edition replaces it)."""
    started = time.monotonic()
    async with store.pool.acquire() as conn:
        body, errors = await gather(store, conn, day, edition, now)
    heads = headlines(body, edition)
    body, heads, found = checked(body, heads)
    ai_text, ai_note, attempt = (await prose(store, heads, edition, router=router, deadline_s=deadline_s)) if ai else (None, "AI prose not asked for this run.", {})
    late = edition == "morning" and (ist_now(now).hour, ist_now(now).minute) >= (9, 0)
    run = {"seconds": round(time.monotonic() - started, 2), "errors": errors, "ai": attempt, "late": late}
    srcs = sources_of(body)
    async with store.pool.acquire() as conn:
        await conn.execute(
            "INSERT INTO world_briefs (day, edition, day_kind, built_at, template_version, headlines, body, ai, ai_note, problems, sources, run) "
            "VALUES ($1, $2, $3, $4, $5, $6::jsonb, $7::jsonb, $8::jsonb, $9, $10::jsonb, $11::jsonb, $12::jsonb) "
            "ON CONFLICT (day, edition) DO UPDATE SET day_kind = EXCLUDED.day_kind, built_at = EXCLUDED.built_at, template_version = EXCLUDED.template_version, "
            "headlines = EXCLUDED.headlines, body = EXCLUDED.body, ai = EXCLUDED.ai, ai_note = EXCLUDED.ai_note, problems = EXCLUDED.problems, "
            "sources = EXCLUDED.sources, run = EXCLUDED.run",
            day, edition, body["day"]["kind"], now, TEMPLATE, orjson.dumps(heads).decode(), orjson.dumps(body).decode(),
            orjson.dumps(ai_text).decode() if ai_text else None, ai_note, orjson.dumps(found).decode(), orjson.dumps(srcs).decode(),
            orjson.dumps(run).decode())
    await forget(store)
    blanks = sum(1 for _ in _blank_figures(body))
    return {"day": day.isoformat(), "edition": edition, "dayKind": body["day"]["kind"], "headlines": len(heads), "blanks": blanks,
            "refused": len(found), "errors": errors, "ai": bool(ai_text), "aiNote": ai_note, "late": late, "seconds": run["seconds"]}


def _blank_figures(x: Any):
    if isinstance(x, dict):
        if "valueText" in x or ("value" in x and x.get("value") is None and "why" in x and "label" in x):
            if x.get("value") is None:
                yield x
        for v in x.values():
            yield from _blank_figures(v)
    elif isinstance(x, list):
        for v in x:
            yield from _blank_figures(v)


async def refresh(store, now: Optional[datetime] = None, edition: str = "auto", day: Optional[date] = None, force: bool = False,
                  max_minutes: float = DEADLINE_MIN, router: Any = None, ai: bool = True) -> Dict[str, Any]:
    """The world-brief job. Builds the edition owed now (or the one asked for); an edition already stored is kept unless `force`. ok: built (or
    nothing owed); partial: built, with a part that could not be read (its reason is on the page); failed: the database could not be written."""
    now = now or datetime.now(timezone.utc)
    started = time.monotonic()
    if edition == "auto":
        owed = due_edition(now)
        if owed is None:
            return {"status": "ok", "note": "No edition is owed now (the morning brief from 07:50 IST, the evening wrap from 20:30 IST)."}
        day, edition = (day or owed[0]), owed[1]
    elif edition not in EDITIONS:
        return {"status": "failed", "error": f"unknown edition {edition!r}"}
    day = day or ist_now(now).date()
    if not force:
        async with store.pool.acquire() as conn:
            if await stored(conn, day, edition):
                return {"status": "ok", "day": day.isoformat(), "edition": edition, "note": "Already built; kept as it was (use --force to build it again)."}
    out = await build(store, day, edition, now, router=router, ai=ai, deadline_s=max(10.0, max_minutes * 60 - 30))
    if edition == "morning":
        try:      # Part 23 (D26): the morning brief has run, so the AI router's reserve is released for the rest of each provider's day
            from ..ai.router import brief_done
            await brief_done(store, now)
            out["reserveReleased"] = True
        except Exception:   # nosec B110 - without Redis the reserve is released at 09:00 IST anyway
            out["reserveReleased"] = False
    out["status"] = "partial" if out["errors"] else "ok"
    out["took"] = round(time.monotonic() - started, 2)
    return out
