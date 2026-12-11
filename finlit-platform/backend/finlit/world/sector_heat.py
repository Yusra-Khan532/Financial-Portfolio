"""Sector heat from world events (Global Desk Part 17, docs/WORLD.md D93-D96, task #642): which Indian sectors today's world drivers touch, and
how much attention and market movement reaches each one. An exposure map, not a forecast.

The grid (D93): NSE's 22 sectors (rows, in NSE's own order: macro sector, then sector code) against the world drivers active in the window
(columns, in the driver library's order: Part 2's taxonomy), never ordered by any figure. NSE's sectors because every input of a cell already
speaks them: Part 9's channel rules are written on NSE sectors, industries and basic industries; Part 6's desk filters stories by NSE sector;
Sector Pulse's Sectors view keeps one group per NSE sector. Part 14a's factor statistics are on FinLit's 35 sectors; each NSE sector reads them
through the FinLit sector that holds most of its listed companies (the crosswalk, worked out from company_classification and the open primary
company_sector_mapping), named in the cell.

A cell exists where Part 9 has at least one active rule from the driver to the sector (an industry's or basic industry's rule counts for the
sector above it); its intensity, 0 to 100 (D94), has two parts, each shown:
  coverage  up to COVERAGE_MAX: the stories Part 10's tagger matched to the driver in the window (story_drivers at the card's SHOW_MIN), each
            weighted by its importance on the desk (importance v2 since task #646, out of 100) times its match score times the strongest rule's link
            (direct 1, clear 0.75, indirect 0.5), times NAMED_BONUS when the story itself names a company or sector of that NSE sector;
            COVERAGE_MAX x (1 - exp(-sum / K)), K per window, so a few strong stories fill it and more add less
  factor    up to FACTOR_MAX: the size of the driver's market move in the window (Part 14a's series for it, the latest observation against the
            one before (24 h) or the last on or before 7 days earlier (7 d)) against its usual move over the same span in the past year (the
            median absolute move), FACTOR_MAX x min(1, size / 2), times 1 when Part 14a holds a 250-session figure for the sector's FinLit
            sector and that series with |t| of 2 or more, 0.5 below that, 0 without a figure. A series whose newest figure is older than the
            window gives no factor part, and the cell says why.
Intensity is attention and movement, never direction: the same channels tend to work the other way when the driver moves the other way.

Task #646 (D109): only stories the market gate keeps count (world/market_gate.py); a routine notice Part 10 matched to a driver adds nothing.

Active drivers: a driver with at least one matched story in the window, or a factor move at least ACTIVE_SIZE times its usual move.
Cached by the route (sector_heat_api.py) under the tag job's and the clusterer's generations, the library and the hour. Describes; never advises.
"""
from __future__ import annotations

import math
import statistics
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from .. import taxonomy as tx
from .wire_view import IST

WINDOWS: Dict[str, Dict[str, Any]] = {
    "24h": {"hours": 24, "label": "Last 24 hours", "span": 1, "k": 1.0, "fresh_days": 4, "desk_hours": 24},
    "7d": {"hours": 168, "label": "Last 7 days", "span": 7, "k": 3.0, "fresh_days": 7, "desk_hours": 72},
}
COVERAGE_MAX = 70.0
FACTOR_MAX = 30.0
NAMED_BONUS = 1.5
STRENGTH_W = {"strong": 1.0, "moderate": 0.75, "weak": 0.5}
T_CLEAR = 2.0
ACTIVE_SIZE = 1.5
TYPICAL_DAYS = 365
TYPICAL_MIN = 20          # moves needed for a usual move
MAX_STORIES = 2000
TOP_STORIES = 5           # stories listed per cell (the desk link shows them all)
COLUMN_STORIES = 8
BETA_WINDOW = 250
STEPS = 5                 # the legend's five steps of 20

# The driver library's drivers that have a market series in Part 14a's factors (the card's series where it has one; shipping through the
# chokepoints reads FinLit's shipping-lane stress gauge, a 14a factor).
DRIVER_FACTOR: Dict[str, str] = {
    "crude-oil": "brent", "opec": "brent", "gold": "gold", "us-yields": "us10y", "us-fed": "us2y", "broad-dollar": "dxy", "rupee": "usdinr",
    "shipping-chokepoints": "shipping_stress",
}

TITLE = "Sector heat from world events"
LABEL = "Exposure map, not a forecast"
LINE = ("How much each driver is in the news and how far its market series moved, for the sectors FinLit's channel rules link it to. "
        "It describes attention and movement, not which way a sector goes.")
LEGEND = (
    "Intensity runs from 0 to 100. Up to 70 is coverage: the stories matched to the driver in the window, each weighted by its importance on the "
    "Global Desk, how clearly it matched and how direct the channel is, with more weight when the story names a company in the sector.",
    "Up to 30 is the size of the driver's market move in the window against its usual move, counted in full where the sector's companies have "
    "moved together with that series in FinLit's factor statistics.",
    "A darker cell means more coverage and a larger move, not good or bad news: intensity has no direction. The same channels tend to work the "
    "other way when the driver moves the other way.",
    "A blank cell: no channel rule in the driver library links that driver to that sector.",
)
METHOD = (
    "Rows: NSE's 22 sectors in NSE's own order. Columns: the world drivers matched to at least one story in the window, or whose market series "
    "moved at least 1.5 times its usual move, in the driver library's order. Neither is ever sorted by a figure.",
    "Stories: those FinLit's rules matched to a driver (the story card's matches, at a score of 0.6 or more), each weighted by its importance on "
    "the Global Desk (out of 100). A story counts once for each driver it is matched to.",
    "Channels: a cell exists where the driver library has an active rule from the driver to the sector, or to an industry or basic industry "
    "within it. Its link weight: direct 1, clear 0.75, indirect 0.5.",
    "Market move: the latest figure against the one before it (24 hours) or the last one on or before 7 days earlier (7 days), in per cent (or "
    "percentage points for a yield), against the median size of such moves over the past year. A figure older than the window adds nothing.",
    "Factor statistics: the 250-session figure of the FinLit sector that holds most of the NSE sector's listed companies, with that series; a t of "
    "2 or more counts in full, a smaller one half, none adds nothing.",
)
DISCLAIMER = ("FinLit's Global Desk describes world events, markets and the routes by which they reach Indian sectors, from the sources listed here. "
              "It is not a recommendation. Information only, not investment advice.")
NO_DRIVERS = {"24h": "No world driver was matched to a story in the last 24 hours, and no driver's market series moved far from its usual move.",
              "7d": "No world driver was matched to a story in the last 7 days, and no driver's market series moved far from its usual move."}
NO_RULE = "No channel rule in the driver library links this driver to this sector."
BREADTH_LABEL = "Stocks rising (Sector Pulse)"
BREADTH_LINE = "Of every 100 counted stocks in the sector, how many are above their 20-day average (Sector Pulse's breadth)."


def _day(v: Any) -> Optional[date]:
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except (TypeError, ValueError):
        return None


def _fmt(d: Optional[date]) -> str:
    return f"{d.day} {d:%b %Y}" if d else "—"


# ------------------------------------------------------------------------------------------------ the rows: NSE's sectors in NSE's order
def nse_sectors() -> List[Dict[str, str]]:
    seen: Dict[str, Dict[str, str]] = {}
    for r in tx.tree()["rows"]:
        seen.setdefault(r["sector_code"], {"code": r["sector_code"], "name": r["sector"], "macroCode": r["macro_sector_code"], "macro": r["macro_sector"]})
    return [seen[k] for k in sorted(seen)]


# ------------------------------------------------------------------------------------------------ the factor part
def _move(v0: float, v1: float, kind: str) -> Optional[float]:
    if kind == "logret":
        return 100.0 * math.log(v1 / v0) if v0 > 0 and v1 > 0 else None
    return v1 - v0


def _back(points: Sequence[Tuple[date, float]], i: int, span: int) -> Optional[int]:
    """The index of the observation the move at i is measured from: the one before (span 1, within 5 days) or the last on or before span days
    earlier (at most 4 days older, so a gap is never read as one move)."""
    d = points[i][0]
    if span == 1:
        return i - 1 if i > 0 and (d - points[i - 1][0]).days <= 5 else None
    target = d - timedelta(days=span)
    j = i - 1
    while j >= 0 and points[j][0] > target:
        j -= 1
    return j if j >= 0 and (target - points[j][0]).days <= 4 else None


def factor_move(points: Sequence[Sequence[Any]], kind: str, window: str, today: date, label: str = "", unit: str = "",
                source: str = "") -> Dict[str, Any]:
    """The driver's market move in the window and its size against its usual move over the same span in the past year."""
    w = WINDOWS[window]
    pts = sorted(((_day(p[0]), float(p[1])) for p in points if _day(p[0]) is not None and p[1] is not None), key=lambda x: x[0])
    pts = [p for p in pts if p[0] <= today]
    base = {"label": label, "unit": "percentage points" if kind == "diff" else "per cent", "source": source or None, "move": None, "usual": None,
            "size": None, "from": None, "to": None, "fresh": False, "why": None}
    if len(pts) < 2:
        return {**base, "why": "FinLit holds too few figures of this series yet."}
    last = len(pts) - 1
    j = _back(pts, last, w["span"])
    if j is None:
        return {**base, "to": pts[last][0].isoformat(), "why": "No earlier figure close enough to measure the move from."}
    mv = _move(pts[j][1], pts[last][1], kind)
    since = pts[last][0] - timedelta(days=TYPICAL_DAYS)
    hist = []
    for i in range(1, last + 1):
        if pts[i][0] <= since:
            continue
        k = _back(pts, i, w["span"])
        if k is not None:
            m = _move(pts[k][1], pts[i][1], kind)
            if m is not None:
                hist.append(abs(m))
    usual = statistics.median(hist) if len(hist) >= TYPICAL_MIN else None
    fresh = (today - pts[last][0]).days <= w["fresh_days"]
    out = {**base, "move": round(mv, 3) if mv is not None else None, "usual": round(usual, 3) if usual else None,
           "from": pts[j][0].isoformat(), "to": pts[last][0].isoformat(), "fresh": fresh}
    if mv is None:
        return {**out, "why": "The move could not be measured from these figures."}
    if not usual:
        return {**out, "why": f"Fewer than {TYPICAL_MIN} moves of this span in the past year, so there is no usual move to compare with."}
    out["size"] = round(abs(mv) / usual, 2)
    if not fresh:
        out["why"] = f"The newest figure is from {_fmt(pts[last][0])}, older than the window, so the move adds nothing here."
    return out


def beta_weight(b: Optional[Mapping[str, Any]]) -> Tuple[float, str]:
    """How much of the factor part counts for a sector, from Part 14a's 250-session figure, and the plain line that says why."""
    if not b:
        return 0.0, "No 250-session figure in FinLit's factor statistics for this sector and series."
    if b.get("status") != "ok" or b.get("t") is None:
        return 0.0, f"N too small in FinLit's factor statistics ({b.get('n') or 0} sessions), so the move adds nothing here."
    if abs(float(b["t"])) >= T_CLEAR:
        return 1.0, f"Moved together with this series over {b.get('n')} sessions in FinLit's factor statistics (t {abs(float(b['t'])):.1f}): counted in full."
    return 0.5, f"Moved together with this series only loosely over {b.get('n')} sessions in FinLit's factor statistics (t {abs(float(b['t'])):.1f}): counted at half."


# ------------------------------------------------------------------------------------------------ the rules: which driver reaches which sector
def links(library: Mapping[str, Any]) -> Dict[Tuple[str, str], List[Dict[str, Any]]]:
    """(driver, NSE sector code) -> the active rules from the driver to the sector or to an industry or basic industry within it."""
    from .channels import nodes
    ns = nodes()
    out: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    for d in library.get("drivers") or ():
        for c in d.get("channels") or ():
            for x in c.get("rules") or ():
                n = ns.get(str(x.get("code") or ""))
                if not n:
                    continue
                out.setdefault((d["code"], n["sectorCode"]), []).append({
                    "channel": c["name"], "mechanism": c.get("mechanismLabel") or "", "channelLine": c.get("line") or "",
                    "level": x.get("levelLabel") or "", "target": x.get("name") or "", "line": x.get("line") or "",
                    "strength": x.get("strength") or "weak", "strengthLabel": x.get("strengthLabel") or "", "pulse": x.get("pulse")})
    for v in out.values():
        v.sort(key=lambda r: (-STRENGTH_W.get(r["strength"], 0.5), r["channel"], r["target"]))
    return out


def step_of(intensity: float) -> int:
    return 0 if intensity <= 0 else min(STEPS, int(math.ceil(intensity / (100 / STEPS))))


# ------------------------------------------------------------------------------------------------ the grid
def compute(window: str, now: datetime, sectors: Sequence[Mapping[str, Any]], library: Mapping[str, Any], stories: Sequence[Mapping[str, Any]],
            moves: Mapping[str, Mapping[str, Any]], betas: Mapping[Tuple[str, str], Mapping[str, Any]], crosswalk: Mapping[str, Mapping[str, Any]],
            breadth: Mapping[str, Any]) -> Dict[str, Any]:
    """The heat map of one window. Pure: every input is passed in (the route reads them, the tests plant them)."""
    w = WINDOWS[window]
    since = now - timedelta(hours=w["hours"])
    lk = links(library)
    by_driver: Dict[str, List[Tuple[Mapping[str, Any], float]]] = {}
    for s in stories:
        if datetime.fromisoformat(s["lastSeen"]) < since:
            continue
        for t in s.get("tagged") or ():
            by_driver.setdefault(t["code"], []).append((s, float(t["score"])))
    from .desk import _neg
    for v in by_driver.values():     # the desk's own order: importance, then the latest report, then the newest story
        v.sort(key=lambda st: (-float(st[0]["importance"]["score"]), _neg(st[0]["lastSeen"]), -int(st[0]["id"])))

    columns = []
    for d in library.get("drivers") or ():
        code = d["code"]
        fk = DRIVER_FACTOR.get(code)
        mv = dict(moves[fk]) if fk and moves.get(fk) else None
        if mv is not None:
            mv["factor"] = fk
        sts = by_driver.get(code) or []
        moved = bool(mv and mv.get("fresh") and (mv.get("size") or 0) >= ACTIVE_SIZE)
        if not sts and not moved:
            continue
        reached = sorted({sec for (dc, sec) in lk if dc == code})
        columns.append({"code": code, "name": d["name"], "family": d.get("familyLabel") or "", "move": d.get("moveLine") or "",
                        "href": f"/world/drivers/{code}", "stories": len(sts), "sectorsReached": len(reached), "factor": mv,
                        "topStories": [_story(s, sc) for s, sc in sts[:COLUMN_STORIES]],
                        "active": "stories" if sts else "move"})
    story_index: Dict[str, Dict[str, Any]] = {}     # keyed by the story id as text (JSON keys)
    for col in columns:
        for s, sc in by_driver.get(col["code"]) or []:
            story_index.setdefault(str(int(s["id"])), _story(s, sc))

    rows = []
    for sec in sectors:
        cw = crosswalk.get(sec["code"])
        cells = []
        for col in columns:
            rules = lk.get((col["code"], sec["code"]))
            if not rules:
                cells.append({"driver": col["code"], "linked": False, "intensity": None, "step": None, "why": NO_RULE})
                continue
            sw = max(STRENGTH_W.get(r["strength"], 0.5) for r in rules)
            total = 0.0
            named = 0
            picked = []
            for s, sc in by_driver.get(col["code"]) or []:
                names_it = sec["code"] in {x["code"] for x in s.get("sectors") or ()}
                named += int(names_it)
                total += float(s["importance"]["score"]) / 100.0 * sc * sw * (NAMED_BONUS if names_it else 1.0)
                picked.append(int(s["id"]))
            cov = COVERAGE_MAX * (1.0 - math.exp(-total / w["k"])) if total > 0 else 0.0
            mv = col["factor"]
            fpart, fwhy, bw, beta = 0.0, None, 0.0, None
            if mv is None and not DRIVER_FACTOR.get(col["code"]):
                fwhy = "This driver has no market series in FinLit's factor statistics; only its coverage counts."
            elif mv is None:
                fwhy = "FinLit holds no figures of this driver's market series yet; only its coverage counts."
            elif mv.get("size") is None or not mv.get("fresh"):
                fwhy = mv.get("why") or "No market move to count in this window."
            else:
                b = betas.get((cw["code"], mv["factor"])) if cw else None
                bw, bline = beta_weight(b)
                if not cw:
                    bline = "No FinLit sector holds this NSE sector's companies yet, so FinLit's factor statistics cannot be read for it."
                fpart = FACTOR_MAX * min(1.0, float(mv["size"]) / 2.0) * bw
                fwhy = bline
                if b:
                    beta = {"t": b.get("t"), "n": b.get("n"), "status": b.get("status"), "sampleStart": b.get("sampleStart"), "sampleEnd": b.get("sampleEnd")}
            intensity = round(cov + fpart)
            cells.append({
                "driver": col["code"], "linked": True, "intensity": intensity, "step": step_of(intensity),
                "coverage": {"part": round(cov, 1), "stories": len(picked), "named": named, "weight": round(total, 3), "link": sw},
                "factor": {"part": round(fpart, 1), "weight": bw, "why": fwhy, "beta": beta},
                "rules": rules[:6], "moreRules": max(0, len(rules) - 6), "storyIds": picked[:TOP_STORIES],
                "deskHref": f"/world?tagged={col['code']}&reach={sec['code']}&hours={w['desk_hours']}",
            })
        rows.append({"code": sec["code"], "name": sec["name"], "macro": sec["macro"], "macroCode": sec["macroCode"],
                     "factorSector": ({"code": cw["code"], "name": cw["name"], "share": cw.get("share")} if cw else None),
                     "breadth": breadth_of(sec, breadth), "cells": cells})
    linked = [c for r in rows for c in r["cells"] if c["linked"]]
    return {
        "window": window, "windowLabel": w["label"], "windows": [{"id": k, "label": v["label"]} for k, v in WINDOWS.items()],
        "asOf": now.astimezone(timezone.utc).isoformat(), "asOfIst": now.astimezone(IST).strftime("%d %b %Y, %H:%M"),
        "title": TITLE, "label": LABEL, "line": LINE, "legend": list(LEGEND), "method": list(METHOD), "disclaimer": DISCLAIMER,
        "reverseNote": library.get("reverseNote") or "", "breadthLabel": BREADTH_LABEL, "breadthLine": BREADTH_LINE,
        "steps": [{"step": i, "from": (i - 1) * 100 // STEPS, "to": i * 100 // STEPS} for i in range(1, STEPS + 1)],
        "columns": columns, "rows": rows, "stories": story_index,
        "counts": {"drivers": len(columns), "sectors": len(rows), "cells": len(linked), "stories": len(story_index)},
        "empty": None if columns else NO_DRIVERS[window],
        "breadthWhy": breadth.get("why"), "breadthDate": breadth.get("date"),
        "library": library.get("asOf"),
    }


def _story(s: Mapping[str, Any], score: float) -> Dict[str, Any]:
    lead = s.get("lead") or {}
    imp = s.get("importance") or {}
    return {"id": int(s["id"]), "title": s.get("title") or "", "outlet": lead.get("outlet") or "", "outlets": s.get("outlets"),
            "lastSeen": s["lastSeen"], "lastSeenText": s.get("lastSeenText") or "", "importance": imp.get("score"), "level": imp.get("label"),
            "match": round(score, 2), "href": f"/world/story/{int(s['id'])}"}


# ------------------------------------------------------------------------------------------------ Sector Pulse's breadth beside each row
def breadth_of(sec: Mapping[str, Any], breadth: Mapping[str, Any]) -> Dict[str, Any]:
    """The figure, or None with the full reason (`why`) and a few words of it (`note`) that the page prints beside the dash."""
    if breadth.get("why"):
        return {"value": None, "why": breadth["why"], "note": "Not loaded yet"}
    row = (breadth.get("rows") or {}).get(tx.key(sec["name"]))
    if row is None:
        few = (breadth.get("tooFew") or {}).get(tx.key(sec["name"]))
        if few is not None:
            return {"value": None, "why": f"Sector Pulse gives no reading for this sector: only {few} stocks are counted in it, too few for one.",
                    "note": f"Only {few} stocks"}
        return {"value": None, "why": "Sector Pulse has no group for this sector in its current data set.", "note": "No Pulse group"}
    b = (row.get("breadth") or {}).get("above_20")
    if b is None:
        return {"value": None, "why": "Sector Pulse's reading for this sector has no breadth figure today.", "note": "No figure today"}
    return {"value": round(float(b), 1), "counted": row.get("stocks_counted"), "state": row.get("state"), "date": row.get("date"),
            "href": f"/sectors/{row['slug']}?show=sectors" if row.get("slug") else None, "why": None}


def breadth_board() -> Dict[str, Any]:
    """Sector Pulse's Sectors view (one group per NSE sector), read from the live release as the Sector Pulse routes read it; or why there is none."""
    from .. import sector_data as sd
    rel = sd.live_release()
    if rel is None:
        return {"why": sd.not_loaded_reason()}
    board = sd.read_json(rel / sd.LEVELS_DIR / "sectors" / "_board.json")
    if not board:
        return {"why": ("Sector Pulse's Sectors view is not loaded yet: the current data set was built before NSE's sectors were read as groups. "
                        "The sector job adds it on its next run.")}
    rows: Dict[str, Dict[str, Any]] = {}
    for r in board.get("rows") or ():
        if isinstance(r, dict) and r.get("name"):
            rows[tx.key(r["name"])] = r
    few = {tx.key(r.get("name")): r.get("stocks_counted") for r in board.get("too_few_stocks") or () if isinstance(r, dict) and r.get("name")}
    return {"rows": rows, "tooFew": few, "date": board.get("date"), "why": None}


# ------------------------------------------------------------------------------------------------ reading the stores
_STORY_IDS = """
SELECT DISTINCT sd.story_id FROM story_drivers sd JOIN news_stories s ON s.id = sd.story_id
WHERE sd.score >= $1 AND s.last_seen >= $2 AND s.status IN ('open', 'closed')
"""
_CROSSWALK = """
SELECT cc.sector AS nse, sm.sector_code AS code, sm.name, count(*) AS n
FROM company_classification cc
JOIN company_sector_mapping csm ON csm.symbol = cc.symbol AND csm.is_primary AND csm.effective_to IS NULL
JOIN sector_master sm ON sm.id = csm.sector_id AND sm.active
WHERE cc.sector IS NOT NULL
GROUP BY cc.sector, sm.sector_code, sm.name
"""
_BETAS = """
SELECT b.entity, b.factor, b.status, b.beta, b.t_stat, b.n, b.sample_start, b.sample_end
FROM factor_betas b WHERE b.snapshot_id = $1 AND b.entity_type = 'sector' AND b.win = $2
"""


def crosswalk_of(rows: Sequence[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """NSE sector code -> the FinLit sector holding most of its classified companies (ties: the lower code), with its share."""
    by: Dict[str, List[Mapping[str, Any]]] = {}
    for r in rows:
        e = tx.tree()["by"]["sector"].get(tx.key(r["nse"]))
        if e:
            by.setdefault(e["sector_code"], []).append(r)
    out = {}
    for code, rs in by.items():
        total = sum(int(r["n"]) for r in rs)
        top = sorted(rs, key=lambda r: (-int(r["n"]), r["code"]))[0]
        out[code] = {"code": top["code"], "name": top["name"], "n": int(top["n"]), "total": total, "share": round(int(top["n"]) / total, 2) if total else None}
    return out


async def load(conn, window: str, now: datetime) -> Dict[str, Any]:
    """Every input of compute() except the library and Sector Pulse's board, from the database."""
    from . import stories_view
    from .offload import factors as F
    from .offload.tasks import known_series
    from .tag_data import SHOW_MIN
    w = WINDOWS[window]
    since = now - timedelta(hours=w["hours"])
    ids = [int(r["story_id"]) for r in await conn.fetch(_STORY_IDS, SHOW_MIN, since)]
    stories = await stories_view.collect(conn, now, cap=MAX_STORIES, hours=w["hours"], ids=ids) if ids else []
    from . import desk
    stories = [s for s in stories if desk.kept(s)]      # task #646 (D109): only the stories the market gate keeps count towards a cell
    for s in stories:
        s["importance"] = desk.score(s, now)
    today = now.astimezone(IST).date()
    # Every stored figure up to today: the map describes the latest move (14a's look-ahead rule is for past as-of dates, D67), so the as-of date
    # is set past every publication lag and known_series keeps 14a's one-source-per-series choice.
    lag = max(f.pub_lag for f in F.FACTORS.values())
    series = await known_series(conn, today + timedelta(days=lag), today - timedelta(days=TYPICAL_DAYS + 40))
    moves = {}
    for fk in sorted(set(DRIVER_FACTOR.values())):
        sr = series.get(fk) or {}
        f = F.FACTORS[fk]
        moves[fk] = factor_move(sr.get("points") or [], f.kind, window, today, label=f.label, source=sr.get("source") or "")
    snap = await conn.fetchrow("SELECT snapshot_id, as_of FROM factor_beta_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    betas: Dict[Tuple[str, str], Dict[str, Any]] = {}
    if snap:
        for r in await conn.fetch(_BETAS, snap["snapshot_id"], BETA_WINDOW):
            betas[(r["entity"], r["factor"])] = {"status": r["status"], "beta": r["beta"], "t": r["t_stat"], "n": r["n"],
                                                 "sampleStart": r["sample_start"].isoformat() if r["sample_start"] else None,
                                                 "sampleEnd": r["sample_end"].isoformat() if r["sample_end"] else None}
    try:
        cw = crosswalk_of([dict(r) for r in await conn.fetch(_CROSSWALK)])
    except Exception:   # the classification is a convenience here: without it no factor part is counted, and each cell says so
        cw = {}
    return {"stories": stories, "moves": moves, "betas": betas, "crosswalk": cw,
            "betaSnapshot": {"id": snap["snapshot_id"], "asOf": snap["as_of"].isoformat()} if snap else None}


def lines(out: Mapping[str, Any]) -> List[str]:
    """Every line FinLit writes on the map (for the wording check)."""
    xs = [out["title"], out["label"], out["line"], out["disclaimer"], out["breadthLabel"], out["breadthLine"], *out["legend"], *out["method"]]
    if out.get("empty"):
        xs.append(out["empty"])
    for c in out["columns"]:
        if c.get("factor") and c["factor"].get("why"):
            xs.append(c["factor"]["why"])
    for r in out["rows"]:
        if r["breadth"].get("why"):
            xs.append(r["breadth"]["why"])
        for c in r["cells"]:
            xs.append(c.get("why") or "")
            if c.get("factor") and c["factor"].get("why"):
                xs.append(c["factor"]["why"])
    return [x for x in xs if x]
