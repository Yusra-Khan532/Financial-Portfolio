"""The analogs' and event studies' read routes (Global Desk Part 14b, docs/WORLD.md D85-D88, task #639), for the parts that show them later (17 and
18). Gated exactly like /api/world/betas (Part 14a): behind the world_desk switch (members get 403 desk_closed until the owner turns it on;
administrators always), cached in Redis for 10 minutes under the newest snapshot's id.

    GET /api/world/analogs                              the newest complete snapshot: each trigger's rule, series (source, publication lag),
                                                        episodes (start, end, size, cooling-off), the method, horizons and the N needed
        ?trigger=<key> and/or ?sector=<code>            plus the figures: each sector's return against the Nifty 500 over 1, 5 and 20
                                                        sessions after the episodes (and the Nifty 500's own), optional &horizon=1|5|20
    GET /api/world/events                               the event kinds: how each is found, events found and used, the windows and the method
        ?kind=<key> [&sector=<code>]                    plus the figures (CAR over [0,+1], [0,+5], [-1,+5]: N, mean, median, share positive, sign
                                                        test, placebo share with its draws and seed) and the events (day 0, the item, its source)
Every figure carries N, its sample period, the snapshot and its as-of date and the method; below 8 episodes or events it is "N too small" with
N and the sample, never a number. The words describe what happened after past episodes and around past events: never a forecast, never a cause.

Part 17 (task #642), for its analog explorer on /world/sectors: each analog row carries `order` (its sector's place in sector_master, so the table
follows the taxonomy, never a figure), and ?trigger= adds `coverage`: GDELT's daily article counts for the trigger's world driver (Part 5,
world_coverage_daily) over each episode's dates where FinLit holds those days, or why not.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Any, Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.routes import fail
from . import flags
from .betas_api import CACHE_SECONDS, HELD, HEADERS, _fmt_day, _gate
from .offload import analogs as A

router = APIRouter(prefix="/api/world")

CAPTION = "Past co-movement, not a forecast. Computed by FinLit."
SECTOR = re.compile(r"^[a-z0-9_]{1,40}$")
NEWEST = "SELECT * FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1"
ANALOG_DISCLAIMER = ("These figures describe what each sector did against the Nifty 500 in the sessions after past episodes of a sharp move in a "
                     "world series. They are not a forecast and do not say that the episode moved the sector; few episodes make a wide range, and "
                     "the pattern can change. Information only, not investment advice.")
EVENT_DISCLAIMER = ("These figures describe how a sector's or a company's return differed from what its usual co-movement with the Nifty 500 "
                    "would give, around past events of one kind. They are not a forecast and do not say that the event moved the price; other "
                    "news on the same days is in the same figures. Information only, not investment advice.")
ANALOG_METHOD = (
    "An episode: the series' move over a week (7 calendar days) or a month (30) passed the threshold, measured from the last observation on or "
    "before that many days earlier. It starts on the first observation of a new crossing and ends on the last observation of that unbroken run.",
    f"Cooling-off: after an episode ends, the next one of the same trigger may start only after {A.COOL_DAYS} calendar days and after the "
    f"{A.COOL_SESSIONS}th Indian session that follows the end, so the sessions measured after one episode never reach the next.",
    "Only what was published by the snapshot's as-of date is used: each series counts from the day its publisher had released it.",
    "The sessions measured start after the episode's end: from the close of the last Indian session on or before the end date to the close of the "
    "1st, 5th and 20th session after it. A sector's figure is its return over those sessions less the Nifty 500's over the same sessions.",
    f"Per trigger, sector and horizon: N (episodes), the median, the middle half (the 25th to the 75th percentile) and how many were above the "
    f"Nifty 500. Below {A.MIN_N} episodes no figure is given.",
    "Sectors are FinLit's 35 sectors, each the equal-weighted average of its companies among the 1,000 largest by market value; the Nifty 500 "
    "is its daily close from FinLit's index store.",
)
EVENT_METHOD = (
    "Day 0 is the first Indian session whose close (15:30 IST) came at or after the item's time; an item with a date only counts from the "
    "session on or after that date. Only items published and stored by the snapshot's as-of date are used.",
    f"Abnormal return on a session: the return less beta times the Nifty 500's return, beta from the {A.EST_LEN} sessions ending {A.EST_GAP} "
    f"sessions before day 0 (at least {A.EST_MIN} of them). The CAR is the sum over the window: [0,+1], [0,+5] or [-1,+5] sessions.",
    f"Events of one kind on one company or sector within {A.EVENT_GAP} sessions of each other count once.",
    f"Sign test: how likely a split of positive and negative CARs at least this uneven would be if either were equally likely. Placebo: "
    f"{A.PLACEBO_DRAWS} draws (100 in the server's reduced run) of one random non-event session per event, more than {A.PLACEBO_EXCLUDE} "
    f"sessions from any event (so no window overlaps an event's), seeded from the snapshot's inputs so the same inputs draw the same dates; the "
    f"placebo share is how often the draws' average was at least as far from zero as the events'. Where fewer than {A.PLACEBO_MIN_POOL} sessions "
    f"lie away from the events, no placebo share is given.",
    f"Below {A.MIN_N} events no figure is given.",
)
WINDOW_TEXT = {"0_1": "day 0 and the session after it ([0,+1])", "0_5": "day 0 and the 5 sessions after it ([0,+5])",
               "m1_5": "the session before day 0 to the 5th after it ([-1,+5])"}
UNVERIFIED = ("How these events are found has not yet been checked against a hand-read set of headlines, so some may be missed or misread; "
              "read the figures with that in mind.")


def _pct(x: float) -> str:
    return f"{x:+.2f}%"


def _own(name: str) -> str:
    """The possessive: "Automobiles'", "the named companies'", "Pharma's"."""
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def _hs(h: int) -> str:
    return "the session" if h == 1 else f"the {h} sessions"


def analog_line(r: Dict[str, Any], name: str) -> str:
    t = A.TRIGGERS[r["trigger"]]
    span = (f"from {_fmt_day(r['sample_start'])} to {_fmt_day(r['sample_end'])}" if r["sample_start"] else "")
    if r["status"] != "ok":
        got = f"{r['n']} episode{'s' if r['n'] != 1 else ''} {span}".strip() if r["n"] else "no episode with those sessions held"
        return f"N too small: {got} when {t.phrase}; at least {A.MIN_N} needed."
    k = round(r["hit_rate"] * r["n"])
    if r["entity_type"] == "index":
        return (f"In {r['n']} episodes {span} (their end dates) when {t.phrase}, the Nifty 500's own return over {_hs(r['horizon'])} after each "
                f"episode had a median of {_pct(r['median'])} (middle half {_pct(r['q1'])} to {_pct(r['q3'])}); it was positive in {k} of {r['n']}.")
    return (f"In {r['n']} episodes {span} (their end dates) when {t.phrase}, {_own(name)} return over {_hs(r['horizon'])} after each episode, less "
            f"the Nifty 500's, had a median of {_pct(r['median'])} (middle half {_pct(r['q1'])} to {_pct(r['q3'])}); it was above the Nifty "
            f"500's in {k} of {r['n']}.")


def event_line(r: Dict[str, Any], name: str) -> str:
    kind = A.EVENT_KINDS[r["event_kind"]]
    span = f"from {_fmt_day(r['sample_start'])} to {_fmt_day(r['sample_end'])}" if r["sample_start"] else ""
    if r["status"] != "ok":
        got = f"{r['n']} {kind.label} {span}".strip() if r["n"] else f"no {kind.singular} with those sessions held"
        return f"N too small: {got}; at least {A.MIN_N} needed."
    k = round(r["pos_share"] * r["n"])
    plac = (f"; on {r['placebo_draws']} draws of random non-event dates (seed {r['placebo_seed']}) the average was at least this far from zero "
            f"in a share of {r['placebo_p']:.2f}" if r["placebo_p"] is not None
            else f"; no placebo share: fewer than {A.PLACEBO_MIN_POOL} sessions lie away from these events")
    return (f"Over {r['n']} {kind.label} {span} (day 0), {_own(name)} return less beta times the Nifty 500's, summed over {WINDOW_TEXT[r['win']]}, "
            f"averaged {_pct(r['mean_car'])} (median {_pct(r['median_car'])}); it was positive in {k} of {r['n']} (sign test p {r['sign_p']:.2f})"
            f"{plac}.")


def _d(x: Optional[date]) -> Optional[str]:
    return x.isoformat() if x else None


def _snap(s: Dict[str, Any]) -> Dict[str, Any]:
    meta = s["meta"] if isinstance(s["meta"], dict) else jsonx.loads(s["meta"])
    return {"snapshotId": s["snapshot_id"], "asOf": s["as_of"].isoformat(), "scope": s["scope"], "methodVersion": s["method_version"],
            "computedAt": s["completed_at"].isoformat() if s["completed_at"] else None, "episodes": s["episodes"], "events": s["events"],
            "sectors": s["sectors"], "benchmark": meta.get("benchmark"), "placeboDraws": meta.get("placeboDraws"),
            "ruleVersion": meta.get("ruleVersion"), "series": meta.get("factors") or {}}


async def _names(conn) -> Dict[str, str]:
    return {r["sector_code"]: r["name"] for r in await conn.fetch("SELECT sector_code, name FROM sector_master")}


async def _order(conn) -> Dict[str, int]:
    """Part 17 (task #642): each FinLit sector's place in sector_master, so the analog explorer lists sectors in the taxonomy's order, never by a figure."""
    return {r["sector_code"]: int(r["sort_order"]) for r in await conn.fetch("SELECT sector_code, sort_order FROM sector_master")}


# Part 17 (task #642, D96): the world driver whose GDELT coverage (Part 5, world_coverage_daily) is shown beside a trigger's episodes.
TRIGGER_DRIVER = {"brent": "crude-oil", "us10y": "us-yields", "usdinr": "rupee", "dxy": "broad-dollar"}


async def coverage_beside(conn, trigger: str, episodes: List[Dict[str, Any]]) -> Dict[str, Any]:
    """GDELT's daily article counts (Part 5) for the trigger's driver over each episode's dates, where FinLit holds those days; else why not."""
    driver = TRIGGER_DRIVER.get(A.TRIGGERS[trigger].factor)
    if not driver:
        return {"driver": None, "episodes": [], "why": "No world driver's coverage is counted for this series."}
    span = await conn.fetchrow("SELECT min(day) AS first, max(day) AS last FROM world_coverage_daily WHERE kind = 'driver' AND key = $1", driver)
    first, last = (span["first"], span["last"]) if span else (None, None)
    out = []
    for e in episodes:
        if not e.get("start") or not e.get("end"):
            continue
        s, t = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
        r = await conn.fetchrow("SELECT count(*) AS days, COALESCE(sum(articles), 0) AS articles FROM world_coverage_daily "
                                "WHERE kind = 'driver' AND key = $1 AND day BETWEEN $2 AND $3", driver, s, t)
        days = int(r["days"] or 0)
        out.append({"episode": e["episode"], "start": e["start"], "end": e["end"], "days": days, "articles": int(r["articles"] or 0),
                    "perDay": round(int(r["articles"]) / days, 1) if days else None,
                    "why": None if days else (f"GDELT coverage is held from {_fmt_day(first)}; this episode is earlier." if first and s < first
                                              else "No GDELT coverage counted on these days.")})
    why = None if first else "No GDELT coverage of this driver is stored yet (Part 5 counts it every 15 minutes from the day it started)."
    return {"driver": driver, "first": _d(first), "last": _d(last), "episodes": out, "why": why,
            "line": ("Articles a day in GDELT's English and translated files that FinLit linked to this driver over each episode's dates "
                     "(Part 5's coverage counts), where FinLit holds those days.")}


async def analogs_view(conn, trigger: Optional[str], sector: Optional[str], horizon: Optional[int]) -> Dict[str, Any]:
    s = await conn.fetchrow(NEWEST)
    base = {"caption": CAPTION, "disclaimer": ANALOG_DISCLAIMER, "method": list(ANALOG_METHOD), "horizons": list(A.HORIZONS), "minN": A.MIN_N,
            "coolingOff": {"days": A.COOL_DAYS, "sessions": A.COOL_SESSIONS}}
    if s is None:
        return {**base, "snapshot": None, "triggers": [], "rows": [],
                "why": "No analogs yet: the first snapshot is computed on a weekday night (the impact-stats job)."}
    snap = _snap(dict(s))
    eps: Dict[str, List[Dict[str, Any]]] = {}
    for r in await conn.fetch("SELECT * FROM analog_triggers WHERE snapshot_id = $1 ORDER BY trigger, episode", s["snapshot_id"]):
        eps.setdefault(r["trigger"], []).append({"episode": r["episode"], "status": r["status"], "start": _d(r["start_date"]), "end": _d(r["end_date"]),
                                                 "base": _d(r["base_date"]), "peak": _d(r["peak_date"]), "size": r["size"], "startMove": r["start_move"],
                                                 "coolUntil": _d(r["cool_until"]), "sessionsAfter": r["sessions_after"]})
    series = snap["series"]
    trigs = []
    for k, t in A.TRIGGERS.items():
        f = A.FACTORS[t.factor]
        sm = series.get(t.factor) or {}
        trigs.append({"key": k, "label": t.label, "rule": t.phrase, "series": f.label, "source": sm.get("source"), "publicationLagDays": f.pub_lag,
                      "seriesFirst": sm.get("first"), "seriesLast": sm.get("last"), "unit": "basis points" if t.measure == "bp" else "per cent",
                      "spanDays": t.span_days, "threshold": t.threshold, "episodes": eps.get(k, []),
                      "closed": sum(1 for e in eps.get(k, []) if e["status"] == "closed"), "open": sum(1 for e in eps.get(k, []) if e["status"] == "open")})
    rows: List[Dict[str, Any]] = []
    extra: Dict[str, Any] = {}
    if trigger:
        try:
            extra["coverage"] = await coverage_beside(conn, trigger, eps.get(trigger, []))
        except Exception:   # the coverage beside the episodes is an addition: the figures stand without it
            extra["coverage"] = {"driver": None, "episodes": [], "why": "GDELT coverage could not be read just now."}
    if trigger or sector:
        names = await _names(conn)
        order = await _order(conn)
        for r in await conn.fetch(
                "SELECT * FROM analog_stats WHERE snapshot_id = $1 AND ($2::text IS NULL OR trigger = $2) AND ($3::text IS NULL OR "
                "(entity_type = 'sector' AND entity = $3) OR entity_type = 'index') AND ($4::int IS NULL OR horizon = $4) "
                "ORDER BY trigger, entity_type DESC, entity, horizon", s["snapshot_id"], trigger, sector, horizon):
            r = dict(r)
            name = "the Nifty 500" if r["entity_type"] == "index" else names.get(r["entity"], r["entity"])
            rows.append({"trigger": r["trigger"], "entityType": r["entity_type"], "entity": r["entity"], "name": name, "horizon": r["horizon"],
                         "measure": r["measure"], "status": r["status"], "n": r["n"], "nNeeded": A.MIN_N, "median": r["median"], "q1": r["q1"],
                         "q3": r["q3"], "iqr": round(r["q3"] - r["q1"], 4) if r["status"] == "ok" else None, "hitRate": r["hit_rate"],
                         "mean": r["mean"], "sampleStart": _d(r["sample_start"]), "sampleEnd": _d(r["sample_end"]),
                         "snapshotId": s["snapshot_id"], "asOf": snap["asOf"], "line": analog_line(r, name),
                         "order": order.get(r["entity"], 9999) if r["entity_type"] == "sector" else 0})
    return {**base, "snapshot": snap, "triggers": trigs, "rows": rows, **extra}


async def events_view(conn, kind: Optional[str], sector: Optional[str], companies: bool = True) -> Dict[str, Any]:
    """companies: False while the world_company_stats switch is off for this caller (Part 16, D106): the pooled "named companies" rows are left
    out and each company's own event keeps its date, item and source but not its figures (beta, CARs)."""
    s = await conn.fetchrow(NEWEST)
    base = {"caption": CAPTION, "disclaimer": EVENT_DISCLAIMER, "method": list(EVENT_METHOD), "windows": list(A.WINDOWS), "minN": A.MIN_N,
            "estimation": {"sessions": A.EST_LEN, "gap": A.EST_GAP, "min": A.EST_MIN}}
    kinds = [{"key": k, "label": e.label, "how": e.what, "measured": e.targets, "identification": e.identification,
              "note": UNVERIFIED if e.identification != "checked" else None} for k, e in A.EVENT_KINDS.items()]
    if s is None:
        return {**base, "snapshot": None, "kinds": kinds, "rows": [], "events": [],
                "why": "No event studies yet: the first snapshot is computed on a weekday night (the impact-stats job)."}
    snap = _snap(dict(s))
    counts = {r["event_kind"]: dict(r) for r in await conn.fetch(
        "SELECT event_kind, count(*) AS found, count(*) FILTER (WHERE status = 'used') AS used, min(published_on) AS first, max(published_on) AS last "
        "FROM event_study_events WHERE snapshot_id = $1 GROUP BY event_kind", s["snapshot_id"])}
    for k in kinds:
        c = counts.get(k["key"]) or {}
        k.update(found=int(c.get("found") or 0), used=int(c.get("used") or 0), first=_d(c.get("first")), last=_d(c.get("last")))
    rows: List[Dict[str, Any]] = []
    events: List[Dict[str, Any]] = []
    if kind:
        names = await _names(conn)
        for r in await conn.fetch("SELECT * FROM event_study_stats WHERE snapshot_id = $1 AND event_kind = $2 AND ($3::text IS NULL OR entity = $3) "
                                  "ORDER BY entity_type DESC, entity, win", s["snapshot_id"], kind, sector):
            r = dict(r)
            if r["entity_type"] == "stocks" and not companies:
                continue
            name = "the named companies" if r["entity_type"] == "stocks" else names.get(r["entity"], r["entity"])
            rows.append({"kind": r["event_kind"], "entityType": r["entity_type"], "entity": r["entity"], "name": name, "window": r["win"],
                         "status": r["status"], "n": r["n"], "nNeeded": A.MIN_N, "meanCar": r["mean_car"], "medianCar": r["median_car"],
                         "positiveShare": r["pos_share"], "signP": r["sign_p"], "placeboP": r["placebo_p"], "placeboDraws": r["placebo_draws"],
                         "placeboSeed": r["placebo_seed"], "betaMedian": r["beta_median"], "sampleStart": _d(r["sample_start"]),
                         "sampleEnd": _d(r["sample_end"]), "snapshotId": s["snapshot_id"], "asOf": snap["asOf"], "line": event_line(r, name),
                         "note": UNVERIFIED if A.EVENT_KINDS[kind].identification != "checked" else None})
        for r in await conn.fetch(
                "SELECT e.*, l.title, l.url, ws.name AS source_name, ws.attribution FROM event_study_events e "
                "LEFT JOIN world_event_log l ON l.event_kind = e.event_kind AND l.entity_type = e.entity_type AND l.entity = e.entity AND l.item_id = e.item_id "
                "LEFT JOIN world_sources ws ON ws.id = e.source_id WHERE e.snapshot_id = $1 AND e.event_kind = $2 "
                "AND ($3::text IS NULL OR e.entity = $3 OR e.entity_type <> 'sector') ORDER BY e.event_no", s["snapshot_id"], kind, sector):
            events.append({"event": r["event_no"], "day0": _d(r["day0"]), "published": _d(r["published_on"]), "entityType": r["entity_type"],
                           "entity": r["entity"], "name": names.get(r["entity"], r["entity"]) if r["entity_type"] == "sector" else r["entity"],
                           "status": r["status"], "merged": r["merged"], "beta": r["beta"], "estimationSessions": r["est_n"],
                           "car": {"0_1": r["car_0_1"], "0_5": r["car_0_5"], "m1_5": r["car_m1_5"]},
                           "title": r["title"], "url": r["url"], "source": r["source_id"], "sourceName": r["source_name"], "credit": r["attribution"]})
            if r["entity_type"] == "stock" and not companies:
                events[-1].update(beta=None, estimationSessions=None, car={"0_1": None, "0_5": None, "m1_5": None}, held=HELD)
    out = {**base, "snapshot": snap, "kinds": kinds, "rows": rows, "events": events}
    if not companies:
        out["companyStats"] = {"shown": False, "why": HELD}
    return out


async def _cached(request: Request, key_tail: str, build) -> Response:
    store = request.app.state.store
    async with store.pool.acquire() as conn:
        newest = await conn.fetchval("SELECT snapshot_id FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
        key = f"world:analogs:v2:{newest or 'none'}:{key_tail}"     # v2 (Part 17): rows carry their taxonomy order; a trigger its coverage
        try:
            raw = await store.redis.get(key)
        except Exception:
            raw = None
        if raw:
            return Response(content=raw, media_type="application/json", headers=HEADERS)
        body = await build(conn)
    raw = jsonx.dumps(body)
    try:
        await store.redis.set(key, raw, ex=CACHE_SECONDS)
    except Exception:   # nosec B110 - the cache is a convenience
        pass
    return Response(content=raw, media_type="application/json", headers=HEADERS)


@router.get("/analogs")
async def analogs(request: Request, trigger: str = "", sector: str = "", horizon: int = 0) -> Response:
    await _gate(request)
    if trigger and trigger not in A.TRIGGERS:
        raise fail(400, "bad_trigger", "No such trigger.")
    if sector and not SECTOR.match(sector):
        raise fail(400, "bad_sector", "sector is a FinLit sector code.")
    if horizon and horizon not in A.HORIZONS:
        raise fail(400, "bad_horizon", "horizon is 1, 5 or 20.")
    return await _cached(request, f"a:{trigger}:{sector}:{horizon}", lambda conn: analogs_view(conn, trigger or None, sector or None, horizon or None))


@router.get("/events")
async def events(request: Request, kind: str = "", sector: str = "") -> Response:
    await _gate(request)
    if kind and kind not in A.EVENT_KINDS:
        raise fail(400, "bad_kind", "No such event kind.")
    if sector and not SECTOR.match(sector):
        raise fail(400, "bad_sector", "sector is a FinLit sector code.")
    companies = await flags.company_stats_shown(request)   # Part 16: company figures only once world_company_stats is on (administrators always)
    return await _cached(request, f"e:{kind}:{sector}:c{int(companies)}", lambda conn: events_view(conn, kind or None, sector or None, companies))
