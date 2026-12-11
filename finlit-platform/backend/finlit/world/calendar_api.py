"""The economic calendar's routes (Global Desk Part 8, docs/WORLD.md, task #582). The calendar itself: finlit/world/calendar.py.

Behind the world_desk switch (members see them once the owner turns the switch on; administrators always do), cached in Redis for 2 minutes and
cleared by the job and by every edit:
    GET /api/world/calendar?from=&to=        the events between two IST days (default yesterday to 13 days ahead; at most 62 days), each with its
                                              IST time, country, FinLit's importance for India, category, India angle, driver link, actual, the
                                              forecast cell (consensus, nowcast or survey, D51), prior, the surprise once out, and a reason beside
                                              every blank; plus the tiles: business surveys (PMI headlines with their history from launch), the
                                              policy meetings (RBI, Fed, ECB, BoJ: next date and last decision) with the Fed path odds link, and the
                                              world macro tiles (US 10-year, broad dollar, EFFR, Brent, gold, the rupee: source, delay, as of)
    GET /api/world/calendar/markers?from=&to=&min=   the high-importance events between two days, for markers on price charts

Administrators only (role, sign-in code, Origin and CSRF checked); every change is an audit event (world_calendar_*):
    GET    /api/world/admin/calendar?from=&to=   every row (fetched and entered) with who changed it, the catalogue (codes, categories, drivers,
                                                 sources, peers) and the job's last run
    POST   /api/world/admin/calendar             add one event (an official date, a peer's results date, a survey median)
    PUT    /api/world/admin/calendar/{id}        change one (the row is then the editor's: a fetch never overwrites what the editor wrote)
    DELETE /api/world/admin/calendar/{id}        remove an editor's row (a fetched row is set to cancelled instead)
    POST   /api/world/admin/calendar/import      the yearly list: CSV or JSON rows, checked all together, saved only when every row is sound
Describes; never advises. Information only, not investment advice.
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from .. import jsonx
from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field

from .. import global_markets as gm
from . import wording   # Part 16: the desk's one wording module
from ..auth.routes import Ctx, admin_ctx, fail, ip_of
from ..auth.service import audit, current
from . import calendar as C
from . import calendar_data as D
from . import markets as M
from .api import desk_on
from .entity_data import DRIVERS, EVENT_TYPES
from .register_data import SOURCES

router = APIRouter(prefix="/api/world")

CACHE_SECONDS = 120
HEADERS = {"Cache-Control": "private, max-age=60", "Vary": "Cookie"}
CLOSED = "The Global Desk is being prepared and is not open to members yet."
DISCLAIMER = ("The calendar describes when figures and decisions are due and what they came in at, from the sources named on each row, and the routes by "
              "which they can reach India. It is not a recommendation. Information only, not investment advice.")
MAX_SPAN_D = 62
MAX_IMPORT = 400
REG = {s["id"]: s for s in SOURCES}
DRIVER_NAME = {d["code"]: d["name"] for d in DRIVERS}
EVENT_TYPE_CODES = {e["code"] for e in EVENT_TYPES}
SHORT = {"nasdaq-econ-calendar": "Nasdaq", "ff-weekly-calendar": "ForexFactory", "cleveland-fed-nowcast": "Cleveland Fed", "fomc-calendar": "Federal Reserve", "ecb-mpm-calendar": "ECB",
         "boj-mpm-schedule": "Bank of Japan", "rbi-mpc-schedule": "RBI", "bls-schedule": "BLS", "bea-schedule": "BEA", "mospi-arc": "MoSPI",
         "ecb-statcal": "ECB", "peer-results-ir": "Company's investor-relations page", "rbi-spf": "RBI Survey of Professional Forecasters",
         "philly-fed-spf": "Philadelphia Fed Survey of Professional Forecasters", "nyfed-staff-nowcast": "New York Fed Staff Nowcast"}
EDITOR_SOURCES = tuple(s["id"] for s in SOURCES if s["group"] in ("calendar-official", "calendar-peers", "consensus", "consensus-india", "pmi"))
FORECAST_SOURCES = tuple(s["id"] for s in SOURCES if s["group"] in ("consensus", "consensus-india"))
ZONES = ("Asia/Kolkata", "America/New_York", "Europe/London", "Europe/Berlin", "Asia/Tokyo", "Asia/Shanghai", "UTC")
PMI_CREDIT = {"us-ism-mfg": "ism-pmi", "us-ism-svc": "ism-pmi"}     # the rest are S&P Global's (HSBC India, HCOB, RatingDog), NBS for China
NBS_CREDIT = "Source: National Bureau of Statistics of China."
FED_ODDS = {"label": "Fed path odds", "source": "Atlanta Fed Market Probability Tracker", "url": "https://www.atlantafed.org/research-and-data/data/market-probability-tracker",
            "note": "Market-implied chances for the Fed's next meetings, from options on SOFR futures, updated daily with the previous day's data. Opens the Atlanta Fed's page."}
TILE_CHAINS = {**{s["key"]: s["chain"] for s in gm.SERIES}, "fedfunds": (("nyfed-effr", "fedfunds"), ("fred-csv", "fedfunds"))}
TILE_UNIT = {**{s["key"]: s["unit"] for s in gm.SERIES}, "fedfunds": "%"}
POLICY_ORDER = ("in-rbi-policy", "us-fomc", "ea-ecb", "jp-boj")


def names() -> Dict[str, str]:
    return {sid: SHORT.get(sid, s["name"]) for sid, s in REG.items()}


def _reply(body: Any, cache: bool = True) -> Response:
    return Response(content=jsonx.dumps(body, default=str), media_type="application/json",
                    headers=HEADERS if cache else {"Cache-Control": "no-store"})


async def _gate(request: Request) -> None:
    """Members see the calendar once the world_desk switch is on; administrators always."""
    if await desk_on(request.app.state.store):
        return
    try:
        if (await current(request)).role == "admin":
            return
    except Exception:   # nosec B110 - an unreadable session is a visitor
        pass
    raise fail(403, "desk_closed", CLOSED)


def ist_today(now: datetime) -> date:
    return now.astimezone(C.IST).date()


def span(frm: str, to: str, now: datetime) -> Tuple[date, date]:
    """The IST days asked for (default: yesterday to 13 days ahead), at most MAX_SPAN_D days apart."""
    today = ist_today(now)
    try:
        a = date.fromisoformat(frm) if frm else today - timedelta(days=1)
        b = date.fromisoformat(to) if to else today + timedelta(days=13)
    except ValueError:
        raise fail(400, "bad_date", "Dates are written YYYY-MM-DD.") from None
    if b < a:
        a, b = b, a
    if (b - a).days > MAX_SPAN_D:
        b = a + timedelta(days=MAX_SPAN_D)
    return a, b


def _utc_bounds(a: date, b: date) -> Tuple[datetime, datetime]:
    return (datetime(a.year, a.month, a.day, tzinfo=C.IST).astimezone(timezone.utc),
            datetime(b.year, b.month, b.day, tzinfo=C.IST).astimezone(timezone.utc) + timedelta(days=1))


# ------------------------------------------------------------------------------------------------------------------ one row as the page shows it
def view(ev: Dict[str, Any], now: datetime, nowcasts: Dict[Tuple[str, str], Dict[str, Any]], nm: Dict[str, str]) -> Dict[str, Any]:
    at: datetime = ev["scheduled_at"]
    fc, fc_why = C.forecast_cell(ev, nowcasts, nm)
    why = C.blank_reason(ev, now, nm)
    src = REG.get(ev["source_id"]) or {}
    drv = ev.get("driver")
    return {
        "id": ev["id"], "key": ev["key"], "country": ev["country"], "countryName": ev["country_name"], "code": ev.get("code"), "title": ev["title"],
        "at": at.astimezone(timezone.utc).isoformat(), "day": at.astimezone(C.IST).date().isoformat(), "ist": C.ist_text(at, ev["all_day"]),
        "time": None if ev["all_day"] else at.astimezone(C.IST).strftime("%H:%M"), "allDay": ev["all_day"], "timeNote": ev.get("time_note"),
        "importance": ev["importance"], "importanceLabel": D.IMPORTANCE[ev["importance"]], "category": ev["category"],
        "categoryLabel": D.CATEGORIES.get(ev["category"], ev["category"]),
        "driver": drv, "driverName": DRIVER_NAME.get(drv or ""), "driverHref": f"/world/drivers/{drv}" if drv else None,
        "eventType": ev.get("event_type"), "angle": ev.get("india_angle"), "angleWhy": None if ev.get("india_angle") else D.NO_ANGLE,
        "actual": ev.get("actual"), "actualWhy": why["actual"], "prior": ev.get("prior"), "priorWhy": why["prior"],
        "forecast": fc, "forecastWhy": fc_why, "surprise": C.surprise(ev.get("actual"), ev.get("consensus"), ev.get("prior")),
        "valuesSource": nm.get(ev.get("values_source") or "") if ev.get("values_source") else None,
        "valuesAt": ev["values_at"].isoformat() if ev.get("values_at") else None,
        # task #654: a prior that came from another source than the row's other figures (the stand-in calendar filling a blank Nasdaq left)
        "priorSource": nm.get(ev["prior_source"], ev["prior_source"]) if ev.get("prior") and ev.get("prior_source")
        and ev["prior_source"] != (ev.get("values_source") or ev["source_id"]) else None,
        "source": {"id": ev["source_id"], "name": nm.get(ev["source_id"], ev["source_id"]), "url": ev.get("source_url") or src.get("homepage"),
                   "credit": src.get("attribution")},
        "status": ev["status"], "edited": ev.get("edited", False), "note": ev.get("note"),
    }


async def _nowcasts(conn) -> Dict[Tuple[str, str], Dict[str, Any]]:
    return {(r["series"], r["target"]): dict(r) for r in await conn.fetch("SELECT * FROM econ_nowcasts WHERE measure = 'm/m'")}


async def events(conn, a: date, b: date, now: datetime) -> List[Dict[str, Any]]:
    lo, hi = _utc_bounds(a, b)
    rows = [dict(r) for r in await conn.fetch("SELECT * FROM econ_events WHERE scheduled_at >= $1 AND scheduled_at < $2 ORDER BY scheduled_at, importance DESC, id",
                                              lo, hi)]
    nc, nm = await _nowcasts(conn), names()
    return [view(r, now, nc, nm) for r in rows]


# ------------------------------------------------------------------------------------------------------------------ tiles
async def pmi_tile(conn) -> Dict[str, Any]:
    codes = {e[3]: e[9] for e in D.EVENTS if e[9]}
    rows = await conn.fetch("SELECT code, title, country, actual, prior, scheduled_at, values_source FROM econ_events WHERE code = ANY($1::text[]) "
                            "AND actual IS NOT NULL ORDER BY scheduled_at DESC", list(codes))
    by: Dict[str, List[Any]] = {}
    for r in rows:
        by.setdefault(r["code"], []).append(r)
    items = []
    for code, label in codes.items():
        hist = by.get(code) or []
        if not hist:
            items.append({"code": code, "label": label, "value": None, "why": "No release read since FinLit began keeping this series"})
            continue
        last = hist[0]
        a, p = C.parse_num(last["actual"]), C.parse_num(last["prior"])
        credit = REG[PMI_CREDIT[code]]["attribution"] if code in PMI_CREDIT else NBS_CREDIT if code == "cn-pmi-nbs" else REG["spglobal-pmi"]["attribution"]
        pts = [[r["scheduled_at"].astimezone(C.IST).date().isoformat(), v[0]] for r in reversed(hist[:13]) if (v := C.parse_num(r["actual"]))]
        items.append({"code": code, "label": label, "title": last["title"], "value": last["actual"], "prior": last["prior"],
                      "change": round(a[0] - p[0], 2) if a and p and a[1] == p[1] else None, "side": "above 50" if a and a[0] > 50 else "below 50" if a and a[0] < 50 else "at 50" if a else None,
                      "released": last["scheduled_at"].astimezone(C.IST).date().isoformat(), "source": "Nasdaq economic calendar", "credit": credit,
                      "points": pts, "why": None})
    have = [i for i in items if i["value"] is not None]
    return {"items": have + [i for i in items if i["value"] is None],
            "note": "A reading above 50 means more firms reported growth than decline. History builds from the day FinLit began reading the calendar."}


async def policy_tile(conn, now: datetime) -> Dict[str, Any]:
    out = []
    for code in POLICY_ORDER:
        country, title, _hhmm, _tz, sid = D.OFFICIAL[code]
        nxt = await conn.fetchrow("SELECT * FROM econ_events WHERE code = $1 AND scheduled_at >= $2 AND status <> 'cancelled' ORDER BY scheduled_at LIMIT 1", code, now)
        last = await conn.fetchrow("SELECT * FROM econ_events WHERE code = $1 AND scheduled_at < $2 AND actual IS NOT NULL ORDER BY scheduled_at DESC LIMIT 1", code, now)
        out.append({"code": code, "country": country, "title": title, "source": SHORT.get(sid, sid),
                    "next": {"at": nxt["scheduled_at"].isoformat(), "ist": C.ist_text(nxt["scheduled_at"], nxt["all_day"]), "note": nxt["time_note"]} if nxt else None,
                    "nextWhy": None if nxt else ("No date entered yet: FinLit's editors enter the RBI's schedule from its press release" if code == "in-rbi-policy"
                                                 else "No future date read from the official page yet"),
                    "last": {"value": last["actual"], "prior": last["prior"], "ist": C.ist_text(last["scheduled_at"], last["all_day"]),
                             "source": names().get(last["values_source"] or "", "Nasdaq")} if last else None,
                    "lastWhy": None if last else "No decision figure read yet"})
    return {"items": out, "fedOdds": FED_ODDS}


async def macro_tiles(conn, now: datetime) -> List[Dict[str, Any]]:
    since = now.date() - timedelta(days=45)
    stored = await M.load(conn, {sym for k, *_ in D.TILES for _, sym in TILE_CHAINS[k]}, since)
    reg = await M.register(conn)
    why = await M.reasons(conn)
    out = []
    for key, label, drv, angle in D.TILES:
        got = M.pick(TILE_CHAINS[key], stored, reg, fred_of=gm.FRED_OF.get(key), reason=why.get(key), now=now)
        mv = gm.moves(got.get("points") or [], TILE_UNIT[key])
        out.append({"key": key, "label": label, "unit": TILE_UNIT[key], "value": mv["last"], "asOf": mv["asOf"], "d1": mv["d1"], "w1": mv["w1"],
                    "line": mv["line"], "source": got.get("source"), "delay": got.get("delay"), "credit": got.get("attribution"),
                    "why": None if mv["last"] is not None else (got.get("why") or "Nothing stored yet"), "driver": drv,
                    "driverName": DRIVER_NAME.get(drv), "driverHref": f"/world/drivers/{drv}", "angle": angle})
    return out


async def calendar_sources(conn) -> List[Dict[str, Any]]:
    ids = ["nasdaq-econ-calendar", "ff-weekly-calendar", "fomc-calendar", "ecb-mpm-calendar", "boj-mpm-schedule", "cleveland-fed-nowcast"]
    rows = {r["id"]: dict(r) for r in await conn.fetch("SELECT id, name, last_success_at, last_error_at, last_error, enabled FROM world_sources WHERE id = ANY($1::text[])", ids)}
    out = []
    for sid in ids:
        r, s = rows.get(sid) or {}, REG[sid]
        ok, err = r.get("last_success_at"), r.get("last_error_at")
        state = "off" if r.get("enabled") is False else "waiting" if not ok and not err else "failing" if err and (not ok or err > ok) else "ok"
        out.append({"id": sid, "name": s["name"], "credit": s["attribution"], "url": s["homepage"], "state": state,
                    "lastSuccess": ok.isoformat() if ok else None})
    return out


def _full_read(meta: Dict[str, Any]) -> Dict[str, Any]:
    """The last full read of the release figures: Nasdaq's (directly or through the relay) or the stand-in's, the newer (task #654)."""
    from ..jobs.freshness import calendar_facts
    f = calendar_facts(meta)
    at = f["world_calendar_full"]
    return {"fullAt": at.isoformat() if at else None, "fullBy": f["world_calendar_by"]}


async def build(store, a: date, b: date, now: datetime) -> Dict[str, Any]:
    async with store.pool.acquire() as conn:
        evs = await events(conn, a, b, now)
        pmi = await pmi_tile(conn)
        pol = await policy_tile(conn, now)
        mac = await macro_tiles(conn, now)
        srcs = await calendar_sources(conn)
        meta = await C._meta(conn)
    countries: Dict[str, Dict[str, Any]] = {}
    for e in evs:
        c = countries.setdefault(e["country"], {"code": e["country"], "name": e["countryName"], "n": 0})
        c["n"] += 1
    return {"from": a.isoformat(), "to": b.isoformat(), "today": ist_today(now).isoformat(), "events": evs,
            "countries": sorted(countries.values(), key=lambda c: (D.FOCUS.index(c["code"]) if c["code"] in D.FOCUS else 99, c["name"])),
            "focus": list(D.FOCUS), "categories": [{"id": k, "name": v} for k, v in D.CATEGORIES.items()],
            "importance": [{"id": k, "name": v} for k, v in sorted(D.IMPORTANCE.items(), reverse=True)],
            "tiles": {"pmi": pmi, "policy": pol, "macro": mac}, "sources": srcs, "ran": meta.get("ran"), **_full_read(meta),
            "problems": meta.get("problems") or [], "timeNote": "Times are in IST (India Standard Time), converted from each source's own clock.",
            "disclaimer": DISCLAIMER, "builtAt": now.isoformat(timespec="seconds")}


@router.get("/calendar")
async def calendar(request: Request) -> Response:
    await _gate(request)
    now = datetime.now(timezone.utc)
    a, b = span(request.query_params.get("from", ""), request.query_params.get("to", ""), now)
    store = request.app.state.store
    key = f"{C.CACHE}{a.isoformat()}:{b.isoformat()}"
    try:
        raw = await store.redis.get(key)
    except Exception:
        raw = None
    if raw:
        return Response(content=raw, media_type="application/json", headers=HEADERS)
    out = jsonx.dumps(await build(store, a, b, now), default=str)
    try:
        await store.redis.set(key, out, ex=CACHE_SECONDS)
    except Exception:   # nosec B110 - the cache is a convenience
        pass
    return Response(content=out, media_type="application/json", headers=HEADERS)


@router.get("/calendar/markers")
async def markers(request: Request) -> Response:
    """High-importance events between two days, one line each, for chart markers (components/world/EventMarkers.tsx)."""
    await _gate(request)
    now = datetime.now(timezone.utc)
    a, b = span(request.query_params.get("from", ""), request.query_params.get("to", ""), now)
    try:
        least = max(1, min(3, int(request.query_params.get("min", "3"))))
    except ValueError:
        least = 3
    lo, hi = _utc_bounds(a, b)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, country, code, title, scheduled_at, all_day, importance, actual, driver FROM econ_events "
                                "WHERE scheduled_at >= $1 AND scheduled_at < $2 AND importance >= $3 AND status <> 'cancelled' ORDER BY scheduled_at", lo, hi, least)
    return _reply({"from": a.isoformat(), "to": b.isoformat(), "markers": [
        {"id": r["id"], "day": r["scheduled_at"].astimezone(C.IST).date().isoformat(), "ist": C.ist_text(r["scheduled_at"], r["all_day"]),
         "country": r["country"], "title": r["title"], "importance": r["importance"], "actual": r["actual"], "driver": r["driver"]} for r in rows]})


# ------------------------------------------------------------------------------------------------------------------ the editors' side
class EventIn(BaseModel):
    country: str = Field(..., pattern=r"^[A-Z]{2}$")
    title: str = Field(..., min_length=3, max_length=160)
    date: str = Field(..., pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    time: str = Field("", pattern=r"^([0-9]{2}:[0-9]{2})?$")
    tz: str = "Asia/Kolkata"
    code: str = Field("", max_length=40)
    importance: int = Field(2, ge=1, le=3)
    category: str = "other"
    driver: str = Field("", max_length=40)
    event_type: str = Field("", max_length=40)
    india_angle: str = Field("", max_length=300)
    source_id: str
    source_url: str = Field("", max_length=400)
    note: str = Field("", max_length=300)
    actual: str = Field("", max_length=24)
    consensus: str = Field("", max_length=24)
    prior: str = Field("", max_length=24)
    forecast: str = Field("", max_length=24)
    forecast_kind: str = Field("", pattern=r"^(nowcast|survey)?$")
    forecast_source: str = Field("", max_length=60)
    forecast_as_of: str = Field("", pattern=r"^([0-9]{4}-[0-9]{2}-[0-9]{2})?$")
    forecast_url: str = Field("", max_length=400)
    status: str = Field("scheduled", pattern=r"^(scheduled|released|cancelled)$")
    reason: str = Field("", max_length=200)


def problems(e: EventIn) -> List[str]:
    """What stops an editor's row from being saved (the same check for one row and for every row of a yearly list)."""
    out: List[str] = []
    if e.tz not in ZONES:
        out.append(f"time zone {e.tz!r} is not one of {', '.join(ZONES)}")
    try:
        date.fromisoformat(e.date)
    except ValueError:
        out.append(f"date {e.date!r} is not a real day")
    if e.time:
        h, m = (int(x) for x in e.time.split(":"))
        if h > 23 or m > 59:
            out.append(f"time {e.time!r} is not a time of day")
    if e.category not in D.CATEGORIES:
        out.append(f"category {e.category!r} is not one of {', '.join(D.CATEGORIES)}")
    if e.driver and e.driver not in DRIVER_NAME:
        out.append(f"driver {e.driver!r} is not a Part 2 driver code")
    if e.event_type and e.event_type not in EVENT_TYPE_CODES:
        out.append(f"event type {e.event_type!r} is not a Part 2 event type")
    if e.source_id not in EDITOR_SOURCES:
        out.append(f"source {e.source_id!r} is not a calendar, forecast or survey source of the register")
    for f in ("source_url", "forecast_url"):
        v = getattr(e, f)
        if v and not v.startswith("https://"):
            out.append(f"{f.replace('_', ' ')} must start with https://")
    if e.forecast and not (e.forecast_kind and e.forecast_source in FORECAST_SOURCES and e.forecast_as_of):
        out.append("a forecast needs its kind (survey or nowcast), its source (a forecast row of the register) and its as-of date")
    for f in ("title", "india_angle", "note"):
        p = wording.check(getattr(e, f) or "", "desk")
        if p:
            out.append(f"{f.replace('_', ' ')} reads like advice ({', '.join(p)}); describe, never advise")
    return out


def _values(e: EventIn, who: str) -> Dict[str, Any]:
    day = date.fromisoformat(e.date)
    hhmm = tuple(int(x) for x in e.time.split(":")) if e.time else (0, 0)
    at = C.at_local(day, hhmm, ZoneInfo(e.tz))   # type: ignore[arg-type]
    cat = C.classify(e.country, e.title) if not e.code else next(({"code": x[3], "driver": x[6], "event_type": x[7], "india_angle": x[8]}
                                                                  for x in D.EVENTS if x[3] == e.code), {})
    has = bool(e.actual or e.consensus or e.prior)
    return {"country": e.country, "country_name": D.COUNTRY_NAME.get(e.country, e.country), "code": e.code or cat.get("code"), "title": e.title.strip(),
            "scheduled_at": at, "all_day": not e.time, "time_note": None if e.time else "Date only: the time is not given by the source.",
            "importance": e.importance, "category": e.category, "driver": e.driver or cat.get("driver"), "event_type": e.event_type or cat.get("event_type"),
            "india_angle": e.india_angle.strip() or cat.get("india_angle"), "source_id": e.source_id, "source_url": e.source_url or None,
            "actual": e.actual or None, "consensus": e.consensus or None, "prior": e.prior or None, "values_source": e.source_id if has else None,
            "consensus_source": None, "prior_source": None,      # the editor's figures are the row's source's (values_source)
            "values_at": datetime.now(timezone.utc) if has else None, "forecast": e.forecast or None, "forecast_kind": e.forecast_kind or None,
            "forecast_source": e.forecast_source or None, "forecast_as_of": date.fromisoformat(e.forecast_as_of) if e.forecast_as_of else None,
            "forecast_url": e.forecast_url or None, "note": e.note.strip() or None,
            "status": "released" if e.actual and e.status == "scheduled" else e.status, "edited": True, "updated_by": who}


def editor_key(e: EventIn) -> str:
    """An official meeting entered by an editor takes the official key (code:day), so Nasdaq's row folds into it; any other row is keyed by its
    source, day and title, so importing the same yearly list again updates the rows instead of doubling them."""
    if e.code in D.OFFICIAL:
        return f"{e.code}:{e.date}"
    return f"editor:{e.source_id}:{e.date}:{C.slug(e.title)}"


async def _upsert(conn, key: str, v: Dict[str, Any]) -> Dict[str, Any]:
    cols = list(v)
    sql = (f"INSERT INTO econ_events (key, {', '.join(cols)}) VALUES ($1, {', '.join(f'${i + 2}' for i in range(len(cols)))}) "
           f"ON CONFLICT (key) DO UPDATE SET {', '.join(f'{c} = EXCLUDED.{c}' for c in cols)}, updated_at = now() RETURNING *")   # nosec B608 - fixed column names
    return dict(await conn.fetchrow(sql, key, *[v[c] for c in cols]))


def _who(ctx: Ctx) -> str:
    return str(getattr(ctx, "email", None) or ctx.user_id)


@router.get("/admin/calendar")
async def admin_list(request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    now = datetime.now(timezone.utc)
    a, b = span(request.query_params.get("from", ""), request.query_params.get("to", ""), now)
    async with request.app.state.store.pool.acquire() as conn:
        evs = await events(conn, a, b, now)
        meta = await C._meta(conn)
        counts = dict(await conn.fetchrow("SELECT count(*) AS total, count(*) FILTER (WHERE edited) AS edited, count(*) FILTER (WHERE scheduled_at >= now()) AS ahead, "
                                          "max(scheduled_at) AS last FROM econ_events"))
    return _reply({"from": a.isoformat(), "to": b.isoformat(), "events": evs, "counts": counts, "ran": meta.get("ran"), "problems": meta.get("problems") or [],
                   "catalogue": {"codes": sorted({e[3] for e in D.EVENTS}), "official": list(D.OFFICIAL), "categories": D.CATEGORIES,
                                 "drivers": DRIVER_NAME, "countries": D.COUNTRY_NAME, "zones": list(ZONES),
                                 "sources": [{"id": s, "name": REG[s]["name"]} for s in EDITOR_SOURCES],
                                 "forecastSources": [{"id": s, "name": REG[s]["name"]} for s in FORECAST_SOURCES],
                                 "peers": [{"symbol": p[0], "name": p[1], "driver": p[2]} for p in D.PEERS],
                                 "csvHeader": ",".join(CSV_COLS)}}, cache=False)


@router.post("/admin/calendar")
async def admin_add(body: EventIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    bad = problems(body)
    if bad:
        raise fail(422, "calendar_problems", "; ".join(bad), problems=bad)
    store = request.app.state.store
    key = editor_key(body)
    async with store.pool.acquire() as conn:
        row = await _upsert(conn, key, _values(body, _who(ctx)))
    await audit(store.pool, ctx.user_id, "world_calendar_add", key, ip_of(request), title=body.title, date=body.date, source=body.source_id, reason=body.reason)
    await C.forget(store)
    return _reply({"event": view(row, datetime.now(timezone.utc), {}, names())}, cache=False)


@router.put("/admin/calendar/{eid}")
async def admin_edit(eid: int, body: EventIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    bad = problems(body)
    if bad:
        raise fail(422, "calendar_problems", "; ".join(bad), problems=bad)
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        old = await conn.fetchrow("SELECT * FROM econ_events WHERE id = $1", eid)
        if old is None:
            raise fail(404, "not_found", "No such calendar row.")
        row = await _upsert(conn, old["key"], _values(body, _who(ctx)))
    await audit(store.pool, ctx.user_id, "world_calendar_edit", old["key"], ip_of(request), title=body.title, date=body.date, reason=body.reason,
                before={k: (str(old[k]) if old[k] is not None else None) for k in ("title", "scheduled_at", "importance", "actual", "forecast", "status")})
    await C.forget(store)
    return _reply({"event": view(row, datetime.now(timezone.utc), {}, names())}, cache=False)


@router.delete("/admin/calendar/{eid}")
async def admin_delete(eid: int, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        old = await conn.fetchrow("SELECT key, title FROM econ_events WHERE id = $1", eid)
        if old is None:
            raise fail(404, "not_found", "No such calendar row.")
        if old["key"].startswith("editor:"):
            await conn.execute("DELETE FROM econ_events WHERE id = $1", eid)
            done = "deleted"
        else:     # a fetched or official row would come back on the next read: it is marked cancelled and kept
            await conn.execute("UPDATE econ_events SET status = 'cancelled', edited = true, updated_by = $2, updated_at = now() WHERE id = $1", eid, _who(ctx))
            done = "cancelled"
    await audit(store.pool, ctx.user_id, "world_calendar_delete", old["key"], ip_of(request), title=old["title"], outcome=done)
    await C.forget(store)
    return _reply({"ok": True, "outcome": done}, cache=False)


CSV_COLS = ("date", "time", "tz", "country", "title", "code", "importance", "category", "driver", "source_id", "source_url", "note", "india_angle")


class ImportIn(BaseModel):
    csv: str = Field("", max_length=200_000)
    rows: List[Dict[str, Any]] = Field(default_factory=list, max_length=MAX_IMPORT)
    dry_run: bool = True
    reason: str = Field("", max_length=200)


def import_rows(body: ImportIn) -> Tuple[List[EventIn], List[str]]:
    """Every row of a yearly list, checked; (rows, problems), each problem naming its line."""
    raw: List[Dict[str, Any]] = list(body.rows)
    if body.csv.strip():
        reader = csv.DictReader(io.StringIO(body.csv.strip()))
        missing = [c for c in ("date", "country", "title", "source_id") if c not in (reader.fieldnames or [])]
        if missing:
            return [], [f"the CSV header lacks {', '.join(missing)} (expected {','.join(CSV_COLS)})"]
        raw += [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
    if len(raw) > MAX_IMPORT:
        return [], [f"{len(raw)} rows: at most {MAX_IMPORT} a list"]
    out, bad = [], []
    for n, r in enumerate(raw, 1):
        try:
            r = {k: v for k, v in r.items() if v not in (None, "")}
            if "importance" in r:
                r["importance"] = int(r["importance"])
            e = EventIn(**r)
        except Exception as exc:
            bad.append(f"row {n}: {str(exc).splitlines()[0][:160]}")
            continue
        p = problems(e)
        if p:
            bad.extend(f"row {n}: {x}" for x in p)
        out.append(e)
    return out, bad


@router.post("/admin/calendar/import")
async def admin_import(body: ImportIn, request: Request, ctx: Ctx = Depends(admin_ctx)) -> Response:
    rows, bad = import_rows(body)
    if not rows and not bad:
        bad = ["no rows given"]
    if bad or body.dry_run:
        return _reply({"ok": not bad, "saved": 0, "rows": len(rows), "problems": bad,
                       "preview": [{"key": editor_key(e), "title": e.title, "date": e.date, "time": e.time, "country": e.country} for e in rows[:20]]}, cache=False)
    store = request.app.state.store
    who = _who(ctx)
    async with store.pool.acquire() as conn:
        async with conn.transaction():     # all or nothing
            for e in rows:
                await _upsert(conn, editor_key(e), _values(e, who))
    await audit(store.pool, ctx.user_id, "world_calendar_import", "econ_events", ip_of(request), rows=len(rows), reason=body.reason)
    await C.forget(store)
    return _reply({"ok": True, "saved": len(rows), "rows": len(rows), "problems": []}, cache=False)
