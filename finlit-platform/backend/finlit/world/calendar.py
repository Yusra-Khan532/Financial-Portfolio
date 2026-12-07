"""The economic calendar (Global Desk Part 8, docs/WORLD.md, task #582): what is released or decided in the world and in India, when (stored in
UTC, shown in IST), what it came in at, what was expected, and how it reaches India.

Where each part comes from (D49):
  * the official schedules, read from their own pages by the `world-calendar` job once a week: the FOMC calendar (federalreserve.gov), the ECB's
    meeting calendar (ecb.europa.eu) and the Bank of Japan's meeting schedule (boj.or.jp); and the dates FinLit's editors enter in Console > World
    calendar from an official page (RBI MPC, MoSPI, BLS, a global peer's results), one at a time or as a yearly list (calendar_api.py);
  * Nasdaq's public economic-calendar JSON: the next 14 days, each release's time, actual, consensus and previous. Its "Time" column is New York
    time (seen 6 Dec 2026: US jobless claims at 08:30, euro-area PMIs at 04:00, the RBI's decision at 23:30 the day before in New York, which is
    10:00 IST); "24H" means the day without a time. A Nasdaq row for a meeting already held from an official schedule fills that row;
  * the Cleveland Fed's inflation nowcasts (the monthly file), beside US CPI and PCE rows.
FinLit's catalogue (world/calendar_data.py, D50) sets each row's importance for India, category, driver, event type and India angle.

The forecast cell (D51): Nasdaq's consensus; else a nowcast (Cleveland Fed, US CPI and PCE); else a survey median an editor entered (the RBI's
Survey of Professional Forecasters for Indian rows, the Philadelphia Fed's for US ones); else a dash with its reason, and once the figure is out,
the surprise against the prior. Every value carries its source and when it was read; nothing is ever filled in or guessed.

The job (D52): MORNING and AFTER_CLOSE (the full read), and the release-window probe: for 35 minutes after a scheduled release that has no actual
yet, every 5 minutes, one request for that day only. Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import html as htmllib
import json
import logging
import re
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

import httpx

from . import calendar_data as D
from .adapters.base import NoAnswer
from .adapters.http import Http

log = logging.getLogger("finlit.world.calendar")

UA = "FinLit/1.0 (+https://finlitventures.com; market data)"
NY = ZoneInfo("America/New_York")
IST = ZoneInfo("Asia/Kolkata")
NASDAQ = "https://api.nasdaq.com/api/calendar/economicevents"
NASDAQ_ID = "nasdaq-econ-calendar"
FOMC_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
ECB_URL = "https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html"
BOJ_URL = "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm"
CLEVELAND_URL = "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json?sc_lang=en"
CLEVELAND_PAGE = "https://www.clevelandfed.org/indicators-and-data/inflation-nowcasting"
DAYS_AHEAD = 14            # the full read: today and the next 13 days
DAYS_BACK = 1              # and yesterday, whose late figures Nasdaq fills overnight
WINDOW_MIN = 35            # after a scheduled release, the job asks again for this long ...
POLL_GAP_MIN = 5           # ... every 5 minutes (the job's min_gap)
FULL_EVERY_H = 10.0        # a full read at most this often (MORNING and AFTER_CLOSE)
PAGES_EVERY_H = 24 * 7     # the official meeting pages: once a week
NOWCAST_EVERY_H = 20.0     # the nowcast file: once a day
DEADLINE_MIN = 3.0
PAST_MEETINGS_D = 60       # official meetings older than this are not stored (Nasdaq's figures only reach meetings in its own 15 days)
META = "world.calendar"    # macro_meta: when each step last ran and what it found
CACHE = "world:calendar:v1:"
NOWCAST_OF = {"us-cpi": "cpi", "us-core-cpi": "core-cpi", "us-pce": "pce", "us-core-pce": "core-pce"}
NOWCAST_NAME = {"cpi": "CPI", "core-cpi": "core CPI", "pce": "PCE prices", "core-pce": "core PCE prices"}
CLEVELAND_SERIES = {"CPI Inflation": "cpi", "Core CPI Inflation": "core-cpi", "PCE Inflation": "pce", "Core PCE Inflation": "core-pce"}
MONTHS = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
_TAG = re.compile(r"<[^>]*>")
_SPACE = re.compile(r"\s+")
_NUM = re.compile(r"^([-+]?)([0-9][0-9,]*(?:\.[0-9]+)?)\s?([%KMBT]?)$")


# ------------------------------------------------------------------------------------------------------------------ small pure helpers
def clean(v: Any) -> Optional[str]:
    """A cell as the source wrote it; None for a blank (Nasdaq writes " " or "&nbsp;")."""
    if v is None:
        return None
    s = htmllib.unescape(str(v)).replace("\xa0", " ").strip()
    return s or None


def parse_num(text: Optional[str]) -> Optional[Tuple[float, str]]:
    """"1,730K" -> (1730.0, "K"); "6.00%" -> (6.0, "%"); "-1.5B" -> (-1.5, "B"); anything else None."""
    if not text:
        return None
    m = _NUM.match(text.strip())
    if not m:
        return None
    v = float(m.group(2).replace(",", ""))
    return (-v if m.group(1) == "-" else v), m.group(3)


def slug(s: str) -> str:
    out, dash = [], False
    for ch in s.lower():
        if ch.isalnum():
            out.append(ch)
            dash = False
        elif not dash and out:
            out.append("-")
            dash = True
    return "".join(out).strip("-")[:60] or "event"


def text_of(fragment: str) -> str:
    return _SPACE.sub(" ", htmllib.unescape(_TAG.sub(" ", fragment))).strip()


def at_local(day: date, hhmm: Tuple[int, int], tz: ZoneInfo) -> datetime:
    """A local wall-clock time on a day, in UTC (the zone's own summer time applies)."""
    return datetime(day.year, day.month, day.day, hhmm[0], hhmm[1], tzinfo=tz).astimezone(timezone.utc)


def ist_text(at: datetime, all_day: bool = False) -> str:
    t = at.astimezone(IST)
    return t.strftime("%a %-d %b") + ("" if all_day else t.strftime(", %H:%M IST"))


def country_of(name: str) -> Tuple[str, str]:
    c = D.COUNTRIES.get((name or "").strip().lower())
    return c if c else ("OT", (name or "Other").strip() or "Other")


def classify(country: str, title: str) -> Dict[str, Any]:
    """FinLit's catalogue entry for a release (D50): code, category, importance, driver, event type, India angle and PMI tile label."""
    t = title.lower()
    for c, has, hasnt, code, cat, imp, drv, evt, angle, tile in D.EVENTS:
        if c not in ("*", country):
            continue
        if all(w in t for w in has) and not any(w in t for w in hasnt):
            return {"code": code, "category": cat, "importance": imp, "driver": drv, "event_type": evt, "india_angle": angle, "tile": tile}
    cat = "speech" if "speaks" in t or "speech" in t else "other"
    return {"code": None, "category": cat, "importance": 1, "driver": None, "event_type": None, "india_angle": None, "tile": None}


def tile_label(code: Optional[str]) -> Optional[str]:
    for e in D.EVENTS:
        if e[3] == code and e[9]:
            return e[9]
    return None


# ------------------------------------------------------------------------------------------------------------------ parsers (recorded answers in tests)
def parse_nasdaq(day: date, payload: Any) -> List[Dict[str, Any]]:
    """Nasdaq's economic-calendar answer for one New York day -> rows. Two rows with the same time, country and name (for example a figure month on
    month and year on year, which Nasdaq does not tell apart) are kept as "(1 of 2)" and "(2 of 2)" in the source's order."""
    data = (payload or {}).get("data") or {}
    rows = data.get("rows") or []
    if not isinstance(rows, list):
        raise NoAnswer("Nasdaq answered without a rows list")
    seen: Dict[Tuple[str, str, str], int] = {}
    total: Dict[Tuple[str, str, str], int] = {}
    for r in rows:
        k = ((r.get("gmt") or "").strip(), (r.get("country") or "").strip().lower(), (r.get("eventName") or "").strip().lower())
        total[k] = total.get(k, 0) + 1
    out = []
    for r in rows:
        name = clean(r.get("eventName"))
        if not name:
            continue
        hhmm = (r.get("gmt") or "").strip()
        k = (hhmm, (r.get("country") or "").strip().lower(), name.lower())
        seen[k] = seen.get(k, 0) + 1
        n, of = seen[k], total[k]
        cc, cname = country_of(r.get("country") or "")
        all_day = not (len(hhmm) == 5 and hhmm[2] == ":" and hhmm[:2].isdigit() and hhmm[3:].isdigit())
        at = at_local(day, (int(hhmm[:2]), int(hhmm[3:])) if not all_day else (0, 0), NY)
        cat = classify(cc, name)
        title = name + (f" ({n} of {of})" if of > 1 else "")
        out.append({"key": f"nasdaq:{day.isoformat()}:{hhmm if not all_day else 'day'}:{cc}:{slug(name)}:{n}", "country": cc, "country_name": cname,
                    "title": title, "scheduled_at": at, "all_day": all_day,
                    "time_note": ("Nasdaq lists this release under the day with no time." if all_day else None)
                    if of == 1 else "Nasdaq lists two series under this name without saying which is which (for example month on month and year on year).",
                    "actual": clean(r.get("actual")), "consensus": clean(r.get("consensus")), "prior": clean(r.get("previous")),
                    "source_id": NASDAQ_ID, "source_url": "https://www.nasdaq.com/market-activity/economic-calendar", **{k2: cat[k2] for k2 in (
                        "code", "category", "importance", "driver", "event_type", "india_angle")}})
    return out


def official_row(code: str, day: date, url: str, note: Optional[str] = None) -> Dict[str, Any]:
    country, title, hhmm, tz, sid = D.OFFICIAL[code]
    cat = next(e for e in D.EVENTS if e[3] == code)
    return {"key": f"{code}:{day.isoformat()}", "country": country, "country_name": D.COUNTRY_NAME[country], "title": title,
            "scheduled_at": at_local(day, hhmm, ZoneInfo(tz)), "all_day": False, "time_note": " ".join(x for x in (D.TIME_NOTES.get(code), note) if x) or None,
            "actual": None, "consensus": None, "prior": None, "source_id": sid, "source_url": url, "code": code, "category": cat[4], "importance": cat[5],
            "driver": cat[6], "event_type": cat[7], "india_angle": cat[8]}


def _month(word: str) -> Optional[int]:
    return MONTHS.get(word.strip(". ").lower()[:3])


def parse_fomc(page: str) -> List[Dict[str, Any]]:
    """The FOMC calendar page -> one row per meeting, on its second day at 14:00 New York (the statement's time)."""
    out = []
    parts = page.split(" FOMC Meetings</a>")
    for i in range(len(parts) - 1):
        year_txt = parts[i][-4:]
        if not year_txt.isdigit():
            continue
        year = int(year_txt)
        body = parts[i + 1]
        cut = body.find(" FOMC Meetings</a>")
        body = body if cut < 0 else body[:cut]
        for block in body.split('fomc-meeting__month')[1:]:
            m = re.search(r"<strong>([^<]{3,20})</strong>", block)
            d = re.search(r'fomc-meeting__date[^>]{0,200}>([^<]{1,20})<', block)
            if not m or not d:
                continue
            month_txt, days_txt = m.group(1).strip(), d.group(1).strip()
            months = [_month(x) for x in month_txt.split("/")]
            nums = [int(x) for x in re.findall(r"[0-9]{1,2}", days_txt)]
            if not nums or any(x is None for x in months):
                continue
            mon = months[-1] if (len(months) > 1 and len(nums) > 1 and nums[-1] < nums[0]) else months[0]
            try:
                day = date(year, mon, nums[-1])       # type: ignore[arg-type]
            except ValueError:
                continue
            extra = re.search(r'fomc-meeting__minutes"[^>]{0,40}>\s{0,80}<p>([^<]{1,80})</p>', block)
            note = "Meeting with a Summary of Economic Projections." if "*" in days_txt else None
            if extra:
                note = " ".join(x for x in (note, f"The Fed's page marks it: {text_of(extra.group(1)).rstrip('.')}.") if x)
            out.append(official_row("us-fomc", day, FOMC_URL, note))
    return out


def parse_ecb(page: str) -> List[Dict[str, Any]]:
    """The ECB's meeting calendar -> its monetary policy meetings, on the day of the decision (the meeting's last day) at 14:15 Frankfurt."""
    days = set()
    for m in re.finditer(r"<dt>([^<]{0,80})</dt>\s{0,40}<dd>([^<]{0,400})", page):
        when, what = m.group(1).strip(), _SPACE.sub(" ", m.group(2)).strip().lower()
        if "monetary policy meeting" not in what or "non-monetary" in what or "day 1" in what:
            continue
        try:
            dd, mm, yy = (int(x) for x in when.split("/"))
            days.add(date(yy, mm, dd))
        except ValueError:
            continue
    # a two-day meeting whose first day is not marked "Day 1" (seen for October 2028): the decision is on its last day
    return [official_row("ea-ecb", d, ECB_URL) for d in sorted(days) if d + timedelta(days=1) not in days]


def parse_boj(page: str) -> List[Dict[str, Any]]:
    """The Bank of Japan's meeting schedule -> each meeting on its last day (the statement has no fixed time)."""
    out = []
    for tbl in page.split("<table")[1:]:
        cap = re.search(r"Table\s?:\s?([0-9]{4})", tbl)
        if not cap:
            continue
        year = int(cap.group(1))
        for tr in tbl.split("<tr")[1:]:
            td = tr.split("<td")
            if len(td) < 2:
                continue
            cell = text_of("<td" + td[1].split("</td>")[0]).split("[")[0]
            mon, day_ = None, None
            for tok in re.findall(r"[A-Za-z]+\.?|[0-9]{1,2}(?= \()", cell):
                if tok[0].isdigit():
                    day_ = int(tok)
                elif _month(tok):
                    mon = _month(tok)
            if mon and day_:
                try:
                    out.append(official_row("jp-boj", date(year, mon, day_), BOJ_URL))
                except ValueError:
                    continue
    return out


def parse_cleveland(text: str, keep: int = 3) -> List[Dict[str, Any]]:
    """The Cleveland Fed's monthly nowcast file (a list of charts, oldest first; about 7.7 MB) -> the newest reading of each series for the last
    `keep` target months. Only the tail of the file is decoded, so the job's memory stays small."""
    starts, pos = [], len(text)
    while len(starts) < keep:
        key = text.rfind('"chart"', 0, pos)
        pos = text.rfind("{", 0, key) if key > 0 else -1
        if pos < 0:
            break
        starts.append(pos)
    if not starts:
        raise NoAnswer("the Cleveland Fed file has no charts")
    tail = text[starts[-1]:].rstrip()
    tail = tail[:-1] if tail.endswith("]") else tail
    charts = json.loads("[" + tail + "]")
    out = []
    for ch in charts:
        meta = ch.get("chart") or {}
        stamp = (meta.get("_comment") or "").strip()[:10]
        try:
            y, m = (int(x) for x in (meta.get("subcaption") or "").strip().split("-"))
            target = f"{y:04d}-{m:02d}"           # the file writes "2013-7"
            as_of = date.fromisoformat(stamp)
        except ValueError:
            continue
        for ds in ch.get("dataset") or []:
            sid = CLEVELAND_SERIES.get((ds.get("seriesname") or "").strip())
            if not sid:
                continue
            vals = [clean(p.get("value")) for p in ds.get("data") or []]
            vals = [v for v in vals if v]
            if vals:
                try:
                    out.append({"series": sid, "target": target, "measure": "m/m", "value": float(vals[-1]), "as_of": as_of})
                except ValueError:
                    continue
    return out


# ------------------------------------------------------------------------------------------------------------------ the forecast cell and blanks
def surprise(actual: Optional[str], consensus: Optional[str], prior: Optional[str]) -> Optional[Dict[str, Any]]:
    """The released figure against the consensus (or, with none, the prior), when both are numbers in the same unit."""
    a = parse_num(actual)
    if not a:
        return None
    for against, other in (("consensus", consensus), ("prior", prior)):
        b = parse_num(other)
        if b and b[1] == a[1]:
            diff = round(a[0] - b[0], 4)
            unit = {"%": " points", "": ""}.get(a[1], a[1])
            word = "in line with" if diff == 0 else "above" if diff > 0 else "below"
            num = f"{abs(diff):g}{unit}"
            return {"against": against, "diff": diff, "text": f"In line with the {against}" if diff == 0 else f"{num} {word} the {against}"}
    return None


def forecast_cell(ev: Dict[str, Any], nowcasts: Dict[Tuple[str, str], Dict[str, Any]], names: Dict[str, str]) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """(the forecast shown, or None with the reason) for one row (D51)."""
    if ev.get("consensus"):
        return {"value": ev["consensus"], "kind": "consensus", "label": "Consensus", "source": names.get(ev.get("values_source") or "", "Nasdaq"),
                "asOf": ev["values_at"].astimezone(IST).date().isoformat() if ev.get("values_at") else None, "url": None}, None
    series = NOWCAST_OF.get(ev.get("code") or "")
    if series:
        at = ev["scheduled_at"].astimezone(NY)
        prev = (at.replace(day=1) - timedelta(days=1))
        nc = nowcasts.get((series, f"{prev.year:04d}-{prev.month:02d}"))
        if nc:
            return {"value": f"{nc['value']:+.2f}% m/m", "kind": "nowcast", "label": f"Nowcast for {prev.strftime('%b')} {NOWCAST_NAME[series]}",
                    "source": "Cleveland Fed", "asOf": nc["as_of"].isoformat(), "url": CLEVELAND_PAGE}, None
    if ev.get("forecast"):
        kind = ev.get("forecast_kind") or "survey"
        return {"value": ev["forecast"], "kind": kind, "label": "Survey median" if kind == "survey" else "Nowcast",
                "source": names.get(ev.get("forecast_source") or "", ev.get("forecast_source") or "FinLit editors"),
                "asOf": ev["forecast_as_of"].isoformat() if ev.get("forecast_as_of") else None, "url": ev.get("forecast_url")}, None
    if ev.get("category") in ("speech", "earnings") or (ev.get("category") == "policy" and not ev.get("prior")):
        return None, "No forecast figure for this kind of event"
    if ev.get("country") == "IN":
        return None, "No consensus from Nasdaq, and no survey median entered for this release yet"
    return None, "No consensus from Nasdaq and no nowcast for this release"


def blank_reason(ev: Dict[str, Any], now: datetime, names: Dict[str, str]) -> Dict[str, Optional[str]]:
    """Why the actual and the prior are blank, when they are."""
    out: Dict[str, Optional[str]] = {"actual": None, "prior": None}
    src = names.get(ev.get("values_source") or ev.get("source_id") or "", "the source")
    if not ev.get("actual"):
        if ev.get("status") == "cancelled":
            out["actual"] = "Cancelled"
        elif ev.get("category") == "speech":
            out["actual"] = "A speech: no figure"
        elif ev["scheduled_at"] > now:
            out["actual"] = "Not released yet"
        elif not ev.get("values_source") and ev.get("source_id") != NASDAQ_ID:
            out["actual"] = "The figure is filled from Nasdaq's calendar once it lists this event"
        elif (now - ev["scheduled_at"]).total_seconds() < 6 * 3600:
            out["actual"] = f"Due at {ist_text(ev['scheduled_at'], ev.get('all_day', False))}; {src} has not shown the figure yet"
        else:
            out["actual"] = f"{src} gave no figure for this release"
    if not ev.get("prior") and ev.get("category") not in ("speech", "earnings"):
        out["prior"] = "Not given by the source" if ev.get("values_source") or ev.get("source_id") == NASDAQ_ID else "Filled from Nasdaq's calendar once it lists this event"
    return out


# ------------------------------------------------------------------------------------------------------------------ writing rows
_COLS = ("key", "country", "country_name", "code", "title", "scheduled_at", "all_day", "time_note", "importance", "category", "driver", "event_type",
         "india_angle", "source_id", "source_url", "actual", "consensus", "prior", "values_source", "values_at", "status")
_FIXED = ("country", "country_name", "code", "title", "scheduled_at", "all_day", "time_note", "importance", "category", "driver", "event_type",
          "india_angle", "source_url")
_VALUES = ("actual", "consensus", "prior")
# A row an editor touched keeps every field the editor owns (the schedule and FinLit's fields, and any value the editor wrote); a fetch only fills
# the values the editor left blank. Any other row takes the fetch's fields, and a value the fetch leaves blank keeps the one held.
_UPSERT = (f"INSERT INTO econ_events ({', '.join(_COLS)}) VALUES ({', '.join(f'${i + 1}' for i in range(len(_COLS)))}) ON CONFLICT (key) DO UPDATE SET "   # nosec B608 - fixed column names
           + ", ".join(f"{c} = CASE WHEN econ_events.edited THEN econ_events.{c} ELSE EXCLUDED.{c} END" for c in _FIXED) + ", "
           + ", ".join(f"{c} = CASE WHEN econ_events.edited THEN COALESCE(econ_events.{c}, EXCLUDED.{c}) ELSE COALESCE(EXCLUDED.{c}, econ_events.{c}) END"
                       for c in _VALUES) + ", "
           "values_source = CASE WHEN econ_events.edited AND econ_events.values_source IS NOT NULL THEN econ_events.values_source "
           "ELSE COALESCE(EXCLUDED.values_source, econ_events.values_source) END, "
           "values_at = CASE WHEN econ_events.edited AND econ_events.values_source IS NOT NULL THEN econ_events.values_at "
           "WHEN EXCLUDED.actual IS NOT NULL OR EXCLUDED.consensus IS NOT NULL OR EXCLUDED.prior IS NOT NULL THEN EXCLUDED.values_at "
           "ELSE econ_events.values_at END, "
           "status = CASE WHEN econ_events.status = 'cancelled' THEN 'cancelled' WHEN COALESCE(econ_events.actual, EXCLUDED.actual) IS NOT NULL "
           "THEN 'released' ELSE 'scheduled' END, updated_at = now()")   # nosec B608 - fixed column names


def _args(r: Dict[str, Any], now: datetime) -> tuple:
    has_values = any(r.get(k) for k in ("actual", "consensus", "prior"))
    vals = {**r, "values_source": r["source_id"] if has_values else None, "values_at": now if has_values else None,
            "status": "released" if r.get("actual") else "scheduled"}
    return tuple(vals.get(c) for c in _COLS)


async def write(conn, rows: List[Dict[str, Any]], now: datetime, days: Iterable[date] = ()) -> int:
    """Upsert rows (on a row an editor touched, only the values the editor left blank are filled); for each Nasdaq day read in full, drop that day's Nasdaq rows that left its list and never
    had a figure (a release Nasdaq moved), then fold Nasdaq's rows for official meetings into the official rows."""
    if rows:
        await conn.executemany(_UPSERT, [_args(r, now) for r in rows])
    for d in days:
        keep = [r["key"] for r in rows if r["key"].startswith(f"nasdaq:{d.isoformat()}:")]
        await conn.execute("DELETE FROM econ_events WHERE key LIKE $1 AND NOT (key = ANY($2::text[])) AND actual IS NULL AND NOT edited",
                           f"nasdaq:{d.isoformat()}:%", keep)
    await fold(conn)
    return len(rows)


async def fold(conn) -> int:
    """A Nasdaq row for a meeting that is also on an official schedule (same code, within a day) gives that row its figures and is removed."""
    pairs = await conn.fetch(
        """SELECT n.id AS nid, o.id AS oid, n.actual, n.consensus, n.prior, n.values_at FROM econ_events n
           JOIN econ_events o ON o.code = n.code AND o.key NOT LIKE 'nasdaq:%' AND abs(extract(epoch FROM o.scheduled_at - n.scheduled_at)) <= 129600
           WHERE n.key LIKE 'nasdaq:%' AND n.code = ANY($1::text[]) AND NOT n.edited""", list(D.OFFICIAL))
    for p in pairs:      # an editor's value stands; a blank cell of an editor's row is filled
        await conn.execute(
            "UPDATE econ_events SET "   # nosec B608 - fixed column names
            + ", ".join(f"{c} = CASE WHEN edited THEN COALESCE({c}, ${i}) ELSE COALESCE(${i}, {c}) END" for i, c in ((2, "actual"), (3, "consensus"), (4, "prior")))
            + ", values_source = CASE WHEN edited AND values_source IS NOT NULL THEN values_source "
            "WHEN $2::text IS NOT NULL OR $3::text IS NOT NULL OR $4::text IS NOT NULL THEN $5 ELSE values_source END, "
            "values_at = CASE WHEN edited AND values_source IS NOT NULL THEN values_at ELSE COALESCE($6, values_at) END, status = CASE WHEN status = 'cancelled' THEN status WHEN COALESCE(actual, $2) IS NOT NULL THEN 'released' ELSE status END, "
            "updated_at = now() WHERE id = $1", p["oid"], p["actual"], p["consensus"], p["prior"], NASDAQ_ID, p["values_at"])   # nosec B608 - fixed column names
        await conn.execute("DELETE FROM econ_events WHERE id = $1", p["nid"])
    return len(pairs)


async def write_nowcasts(conn, rows: List[Dict[str, Any]], source: str = "cleveland-fed-nowcast") -> int:
    if rows:
        await conn.executemany(
            "INSERT INTO econ_nowcasts (series, target, measure, value, as_of, source) VALUES ($1,$2,$3,$4,$5,$6) ON CONFLICT (series, target, measure) "
            "DO UPDATE SET value = EXCLUDED.value, as_of = EXCLUDED.as_of, source = EXCLUDED.source, fetched_at = now() WHERE econ_nowcasts.as_of <= EXCLUDED.as_of",
            [(r["series"], r["target"], r["measure"], r["value"], r["as_of"], source) for r in rows])
    return len(rows)


# ------------------------------------------------------------------------------------------------------------------ the job
def nasdaq_days(today_ny: date) -> List[date]:
    return [today_ny + timedelta(days=k) for k in range(-DAYS_BACK, DAYS_AHEAD)]


async def window_days(conn, now: datetime) -> List[date]:
    """The New York days with a scheduled release in its window: released between 1 and WINDOW_MIN minutes ago, with no actual yet (D52)."""
    rows = await conn.fetch(
        "SELECT DISTINCT scheduled_at FROM econ_events WHERE actual IS NULL AND status = 'scheduled' AND NOT all_day AND category <> 'speech' "
        "AND (values_source = $3 OR source_id = $3) AND scheduled_at BETWEEN $1 AND $2",
        now - timedelta(minutes=WINDOW_MIN), now - timedelta(minutes=1), NASDAQ_ID)
    return sorted({r["scheduled_at"].astimezone(NY).date() for r in rows})


async def has_work(store, now: Optional[datetime] = None) -> Optional[bool]:
    """The probe: is a release inside its window? (the supervisor asks at most every 5 minutes; min_gap 5 minutes)"""
    now = now or datetime.now(timezone.utc)
    async with store.pool.acquire() as conn:
        return bool(await window_days(conn, now))


async def _meta(conn) -> Dict[str, Any]:
    from ..macro import get_meta
    try:
        return dict(await get_meta(conn, META) or {})
    except Exception:
        return {}


async def _set_meta(conn, meta: Dict[str, Any]) -> None:
    from ..macro import set_meta
    await set_meta(conn, META, meta)


def _due(meta: Dict[str, Any], key: str, hours: float, now: datetime) -> bool:
    try:
        return (now - datetime.fromisoformat(meta[key])).total_seconds() >= hours * 3600
    except (KeyError, TypeError, ValueError):
        return True


async def _health(conn, sid: str, now: datetime, ok: bool, why: str = "", newest: Optional[datetime] = None, n: int = 0) -> None:
    """The register row's health, as the resolver writes it (Part 22), so the Sources page and the Console show the same truth."""
    from .resolver import _failed, _succeeded
    try:
        if ok:
            await _succeeded(conn, sid, now, newest or now, n)
        else:
            await _failed(conn, sid, now, why)
    except Exception:   # nosec B110 - health is a convenience; the run's result carries the reason
        pass


def make_http(redis: Any = None, client: Optional[httpx.AsyncClient] = None) -> Http:
    """One client naming FinLit (D49: the product/version User-Agent form of every Global Desk fetch), with the register's per-host manners."""
    client = client or httpx.AsyncClient(timeout=15.0, follow_redirects=True, headers={"User-Agent": UA, "Accept": "application/json, text/html;q=0.9"})
    h = Http(client=client, redis=redis)
    h._own = True
    return h


async def _nasdaq_day(http: Http, day: date) -> List[Dict[str, Any]]:
    a = await http.get(NASDAQ, params={"date": day.isoformat()}, conditional=False)
    try:
        payload = json.loads(a.text)
    except ValueError:
        raise NoAnswer("Nasdaq answered with something that is not JSON") from None
    return parse_nasdaq(day, payload)


async def refresh(store, now: Optional[datetime] = None, max_minutes: float = DEADLINE_MIN, http: Optional[Http] = None,
                  full: Optional[bool] = None) -> Dict[str, Any]:
    """The world-calendar job. Release windows first (one request per day in a window), then, when due, the full read: Nasdaq's 14 days, the
    official meeting pages (weekly) and the nowcast file (daily). Each source failing is recorded on its register row and leaves the run partial."""
    now = now or datetime.now(timezone.utc)
    started = time.monotonic()
    own = http is None
    http = http or make_http(getattr(store, "redis", None))
    res: Dict[str, Any] = {"status": "ok", "windows": [], "days": 0, "rows": 0, "official": {}, "nowcasts": 0, "problems": []}
    late = lambda: time.monotonic() - started > max_minutes * 60   # noqa: E731
    try:
        async with store.pool.acquire() as conn:
            meta = await _meta(conn)
            windows = await window_days(conn, now)
        do_full = _due(meta, "full", FULL_EVERY_H, now) if full is None else full
        days = list(windows)
        if do_full:
            days += [d for d in nasdaq_days(now.astimezone(NY).date()) if d not in days]
        res["windows"] = [d.isoformat() for d in windows]
        got: List[Dict[str, Any]] = []
        read: List[date] = []
        failed = None
        for d in days:
            if late():
                res["problems"].append(f"deadline: Nasdaq days from {d.isoformat()} not asked this run")
                break
            try:
                got += await _nasdaq_day(http, d)
                read.append(d)
            except Exception as e:
                failed = str(e) if isinstance(e, NoAnswer) else f"the Nasdaq reader failed ({type(e).__name__})"
                res["problems"].append(f"Nasdaq {d.isoformat()}: {failed}")
                break      # the next day would meet the same wall: stop asking this run
        async with store.pool.acquire() as conn:
            async with conn.transaction():
                res["rows"] = await write(conn, got, now, read)
            res["days"] = len(read)
            if days:
                await _health(conn, NASDAQ_ID, now, failed is None or bool(read), failed or "", now, len(got))
        pages = {"fomc-calendar": (FOMC_URL, parse_fomc), "ecb-mpm-calendar": (ECB_URL, parse_ecb), "boj-mpm-schedule": (BOJ_URL, parse_boj)}
        if do_full:
            for sid, (url, parse) in pages.items():
                if late() or not _due(meta, sid, PAGES_EVERY_H, now):
                    continue
                try:
                    rows = parse((await http.get(url, conditional=True)).text)
                    if not rows:
                        raise NoAnswer("the page answered but no meeting date could be read from it")
                    # the Fed's page lists meetings back to 2021: only the recent and the coming ones are kept
                    rows = [r for r in rows if r["scheduled_at"] >= now - timedelta(days=PAST_MEETINGS_D)]
                    async with store.pool.acquire() as conn:
                        async with conn.transaction():
                            await write(conn, rows, now)
                        await _health(conn, sid, now, True, newest=max(r["scheduled_at"] for r in rows), n=len(rows))
                    meta[sid] = now.isoformat()
                    res["official"][sid] = len(rows)
                except Exception as e:
                    why = str(e) if isinstance(e, NoAnswer) else f"the page reader failed ({type(e).__name__})"
                    res["problems"].append(f"{sid}: {why}")
                    async with store.pool.acquire() as conn:
                        await _health(conn, sid, now, False, why)
            if not late() and _due(meta, "nowcast", NOWCAST_EVERY_H, now):
                try:
                    a = await http.get(CLEVELAND_URL, conditional=False)
                    rows = parse_cleveland(a.text)
                    a = None    # the 7.7 MB answer is let go at once
                    async with store.pool.acquire() as conn:
                        res["nowcasts"] = await write_nowcasts(conn, rows)
                        newest = max((datetime.combine(r["as_of"], datetime.min.time(), timezone.utc) for r in rows), default=now)
                        await _health(conn, "cleveland-fed-nowcast", now, True, newest=newest, n=len(rows))
                    meta["nowcast"] = now.isoformat()
                except Exception as e:
                    why = str(e) if isinstance(e, NoAnswer) else f"the nowcast reader failed ({type(e).__name__})"
                    res["problems"].append(f"cleveland-fed-nowcast: {why}")
                    async with store.pool.acquire() as conn:
                        await _health(conn, "cleveland-fed-nowcast", now, False, why)
            if failed is None:
                meta["full"] = now.isoformat()
        meta["ran"] = now.isoformat()
        meta["problems"] = res["problems"][:8]
        async with store.pool.acquire() as conn:
            await _set_meta(conn, meta)
        await forget(store)
    finally:
        if own:
            await http.close()
    res["status"] = "partial" if res["problems"] else "ok"
    res["requests"] = http.calls
    res["seconds"] = round(time.monotonic() - started, 1)
    return res


async def forget(store) -> None:
    """Clear the page's cached answers (after the job or an editor writes)."""
    try:
        keys = [k async for k in store.redis.scan_iter(match=CACHE + "*", count=200)]
        if keys:
            await store.redis.delete(*keys)
    except Exception:   # nosec B110 - the cache expires by itself within two minutes
        pass
