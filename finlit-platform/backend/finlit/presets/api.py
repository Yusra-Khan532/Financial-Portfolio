"""GET /api/screener/presets, /presets/{id} and /presets/{id}/export. Gold only (as the Prism columns of the Advanced score screener); admins see everything.
The server never sends a value above the plan: below Gold the list carries names and card text only (count null, locked true) and the detail answers 403."""
from __future__ import annotations

import csv
import io
import logging
import math
import re
from typing import Dict, List, Optional

from .. import jsonx
from fastapi import APIRouter, Request, Response

from ..auth.entitlements import has, sees_all
from ..auth.routes import NO_STORE, fail
from ..auth.service import current
from datetime import date as _date, datetime, timezone
from zoneinfo import ZoneInfo

from ..screener.data import get_table
from . import engine, footing, history, savedlists, service
from .registry import AR_ADDED, AR_GROUP, AR_IDS, ALL, BY_ID, DISCLAIMER, FEATURED_GROUPS, GROUPS, MERGED_INTO, WORDS, Preset, render_card
from .registry import chip_by_id as registry_chip
from .sectorread import CORNER_NAMES

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/screener/presets")
gainers_router = APIRouter(prefix="/api/screener/gainers")
API_ONLY = ("exportRows",)


def _gold(ctx) -> bool:
    return bool(ctx.authed and (has(ctx.plan, "gold") or sees_all(ctx)))


def _allowed(ctx, tab: str = "advanced") -> bool:
    """The ready-made screens are built on FinLit Prism: Gold (task #283: the Basic tab, built on the retired FinLit IQ for Silver, is gone)."""
    return _gold(ctx)


def _tab_of(request: Request) -> str:
    """The one tab. An older request for ?tab=basic gets the same Prism screens (its own screens were retired with the Basic stock screener)."""
    return "advanced"


def _json(body, status: int = 200) -> Response:
    import json
    return Response(content=json.dumps(body, separators=(",", ":"), default=str), status_code=status, media_type="application/json", headers={**NO_STORE, "Vary": "Cookie"})


def _chips(p: Preset) -> List[dict]:
    # task #325 (file 25, section 1 row 5): a sub-theme chip is marked, so the page shows the sub-themes as one group with one i button
    return [{"id": c.id, "label": c.label, "default": c.default, "description": c.description, **({"sub": True} if (c.effect or {}).get("sub") else {})} for c in p.chips]


def _list_text(p: Preset, cached: dict | None, today: Optional[_date] = None) -> str | None:
    """What the card says about its list: "40 pass · the top 10 first" (the Top 10 screens: the ten strongest first, then every other company that passes, as
    the list shows them and as the screen's own list text says; QA 23 Nov: "Top 10 of 33 that pass" read as if only ten were listed), nothing for the others."""
    if not cached:
        return None
    if p.kind == "themes":
        return cached.get("listText")
    n = cached["count"]
    if getattr(p, "group", None) == AR_GROUP:
        # task #659: "NN pass · new list" while it is new; 29 Dec 2026 (fault 50): after that the count alone, and the page adds since when it is saved
        return WORDS["listText"].replace("{count}", str(n)) if _is_new(p, today) else f"{n} pass"
    return f"{n} pass · The top {p.limit} first" if p.top10 else None      # the other screens page through everything that passes: the count says it all


NEW_DAYS = 14      # task #243: a new screen's card carries the NEW tag ("new screen") for two weeks after its first run


def _new_since(added: Optional[str], today: Optional[_date] = None) -> bool:
    """Task #542 item 17: one rule for every NEW tag, the day added and the NEW_DAYS after it (the site's lib/nav newSince is the same)."""
    if not added:
        return False
    return 0 <= ((today or _date.today()) - _date.fromisoformat(added)).days <= NEW_DAYS


def _is_new(p: Preset, today: Optional[_date] = None) -> bool:
    return _new_since(p.added, today)


def _about(p: Preset) -> Optional[dict]:
    """The i beside the screen's name (pack v4): what it shows, and three points on how to use it."""
    return {"shows": p.about[0], "use": list(p.about[1])} if p.about else None


def _meta(p: Preset) -> dict:
    """Task #659: the pack's words and settings of a screen (number, parts, Fundamentals lines, key column, own columns, ...), {} for the others."""
    return dict(p.meta) if p.meta else {}


def _with_meta(body: dict, p: Preset) -> dict:
    """Task #243: the i beside the name, the screen's own notes (first in the notes line), and whether it is new."""
    body["about"], body["isNew"] = _about(p), _is_new(p)
    m = _meta(p)
    if m:
        body["meta"] = m
        body["keyCol"] = m.get("keyCol")
    if p.group == AR_GROUP:
        body["listText"] = _list_text(p, body)
        body["listTextInfo"] = WORDS["listTextInfo"]
    if p.notes:
        body["notes"] = list(p.notes) + [n for n in (body.get("notes") or []) if n not in p.notes]
    return body


def _card(p: Preset, gold: bool, cached: dict | None) -> dict:
    live = p.status == "live" and p.kind != "quickview"
    return {"id": p.id, "name": p.name, "group": p.group, "cardText": render_card(p, (cached or {}).get("of", {}).get("n") if cached else None), "count": cached["count"] if (gold and cached) else None, "listText": _list_text(p, cached) if gold else None,
            "asOf": cached["asOf"] if (gold and cached) else None, "status": p.status, "blockedReason": p.blocked_reason, "chips": _chips(p), "howItWorks": list(p.how_it_works),
            "locked": not gold, "tab": p.tab, "kind": p.kind, "handledBy": "frontend" if p.kind == "quickview" else "server", "computed": bool(live and cached), "disclaimer": DISCLAIMER,
            "about": _about(p), "isNew": _is_new(p), **({"meta": _meta(p), "keyCol": p.meta.get("keyCol")} if p.meta else {})}


def _stored_as(pid: str, p: Preset, active) -> tuple:
    """Task #659: (the screen id, the chip key) a list's stored history is read under. A merged screen's old id reads its own history, kept as it was
    (it was stored with no chips); every other screen reads its own."""
    return (pid, engine.chip_key([])) if pid in MERGED_INTO else (p.id, engine.chip_key(active))


async def _resolve(request: Request, pid: str):
    merged = MERGED_INTO.get(pid)        # task #659: a screen merged into another answers as that screen, with the chips that give its old list
    p = BY_ID.get(merged[0] if merged else pid)
    if p is None:
        raise fail(404, "not_found", "No such screen.")
    ctx = await current(request)
    if not _allowed(ctx, p.tab):
        raise fail(403, "plan_required", "Prebuilt screens are part of the Gold plan.", plan="gold")
    if p.kind in ("blocked", "quickview"):
        raise fail(409, "blocked" if p.kind == "blocked" else "not_a_server_screen",
                   p.blocked_reason or "This quick view is handled by the page itself.", blockedReason=p.blocked_reason)
    try:
        active = engine.resolve_chips(p, request.query_params.getlist("chip") or (list(merged[1]) if merged else None))
    except engine.UnknownChip as exc:
        raise fail(422, "unknown_chip", str(exc))
    return p, ctx, active


def _as_on(request: Request):
    raw = request.query_params.get("as_on")
    if not raw:
        return None
    try:
        d = _date.fromisoformat(raw)
    except ValueError:
        raise fail(422, "bad_as_on", "as_on must be a date like 2026-11-06.")
    if (_date.today() - d).days > history.SHOW_DAYS:
        raise fail(404, "outside_history", "That day is outside the last 2 months.")
    return d


RETIRED_KEYS = ("overall", "pillar_quality", "pillar_growth", "pillar_profitability", "pillar_balance", "pillar_technical")


def _bands_now(cols: List[dict]) -> List[dict]:
    """Task #283: a list stored before FinLit IQ was retired may still name one of its columns; it is never served (the rows keep only the columns shown)."""
    return [c for c in cols if c.get("key") not in RETIRED_KEYS]


def _history_columns(cols: List[dict], p: Preset, then: bool) -> List[dict]:
    """The On this list band (Added, Since added) after the standard columns and before This screen's own, on EVERY date; a past date adds one column, Since then,
    in its own "After this list" band, and never drops one (task #243, pack P5.1 and L3)."""
    if p.kind in ("themes", "gainers"):
        return cols
    cols = [c for c in cols if c.get("key") not in ("added_on", "since_added_pct", "since_then_pct")]
    extra = [{"key": "added_on", "label": "Added", "format": "date", "align": "left", "band": "On this list"},
             {"key": "since_added_pct", "label": "Since added", "format": "since", "align": "right", "band": "On this list"}]
    if then:
        extra.append({"key": "since_then_pct", "label": "Since then", "format": "since", "align": "right", "band": "After this list"})
    at = next((n for n, c in enumerate(cols) if c.get("band") == "This screen"), len(cols))          # after the standard columns, before this screen's own
    return cols[:at] + extra + cols[at:]


SAVED_KEYS = ("added_on", "lists_on", "added_baseline", "since_added_pct", "price_added", "price_on", "bench_since_added_pct", "since_then_pct", "price_latest", "bench_since_then_pct", "since_added_note", "since_then_note")


async def _saved_figures(store, p: Preset, active: List[str], rows: List[dict], day: _date) -> Optional[dict]:
    """Task #243 (pack L): Added, Since added (and Since then on a past date) on every row, worked out only from the screen's saved lists (savedlists.py), and the
    date bar's figures for that day. None when the screen has no saved list for the day."""
    sl = await savedlists.load(store, p.id, engine.chip_key(active))
    if day not in sl.days:
        return None
    bench = await history._bench(store, _date.today())
    latest = sl.days[-1]
    t = None
    if day != latest:
        try:
            t = await get_table(store)
        except Exception:
            t = None
    now: Dict[str, Optional[float]] = {}
    for r in rows:
        sym = r.get("symbol")
        now[sym] = sl.on(latest).get(sym)
        if now[sym] is None and t is not None and sym in t.pos and "price" in t.cols:      # no longer on the latest list: the latest close
            v = t.cols["price"][t.pos[sym]]
            now[sym] = v if v == v else None
    off = [s for s, v in now.items() if v is not None and sl.on(latest).get(s) is None]
    if off:      # task #659: a company that left before its bonus or split, its latest close beside the one saved with the list
        async with store.pool.acquire() as conn:
            _, late = await footing.read(conn, [(s, day, sl.on(day).get(s)) for s in off] + [(s, latest, now[s]) for s in off])
        for s, ds in late.items():
            sl.breaks[s] = sorted(set(sl.breaks.get(s, [])) | set(ds))
    for r in rows:
        r.update(savedlists.row_figures(sl, r.get("symbol"), day, now[r.get("symbol")], bench))
    j, l, prev = savedlists.joined_left(sl, day)
    return {"date": day.isoformat(), "latest": latest.isoformat(), "count": sl.counts.get(day, len(sl.on(day))), "joined": len(j) if prev else None,
            "left": len(l) if prev else None, "prev": prev.isoformat() if prev else None, "first": sl.days[0].isoformat(), "rulesUpdated": bool(sl.rules_changed.get(day))}


def gainers_heading(n: int, session: str, page: str = "Advanced") -> Optional[str]:
    """Task #504 (developer file 45, S14): the Top gainers note in plain words, the day as the page writes it ("2 Dec"), never the ISO date."""
    if not n:
        return None
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(session or ""))
    when = f"{int(m.group(3))} {_MONTHS[int(m.group(2)) - 1]}" if m else str(session)
    what = "The biggest rise" if n == 1 else f"The {n} biggest rises"
    return f"{what} among companies that joined an {page} screen before {when}."


_MONTHS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


async def _gainers_body(request: Request, p: Preset) -> dict:
    win = p.id.rsplit("-", 1)[-1]
    got = await history.gainers_for(request.app.state.store, p.tab, win, _as_on(request))
    if got is None:
        raise fail(404, "no_history", "No Top gainers are stored for that day yet.")
    rows = [{**r, "position": r["rank"], "badges": []} for r in got["rows"]]
    for r in rows:
        r["stillOn"] = "On the list" if r.get("stillOn") else (f"Left {r['leftOn']}" if r.get("leftOn") else "Left")
        if r.get("others"):
            r["screen"] = f"{r['screen']} (also {', '.join(r['others'])})"
    page = "Advanced"
    return {"id": p.id, "name": p.name, "asOf": got["session"], "count": len(rows), "shown": len(rows), "columns": [{"key": c.key, "label": c.label, "format": c.format, "align": c.align} for c in p.columns],
            "rows": rows, "exportRows": rows, "chips": [], "howItWorks": [], "cardText": p.card_text, "disclaimer": DISCLAIMER, "pageSize": 25,
            "heading": gainers_heading(len(rows), got["session"], page),
            "emptyText": "No company that joined a screen in this period has risen yet." if not rows else None}


async def _body(request: Request, p: Preset, active: List[str]) -> dict:
    if p.kind == "gainers":
        return await _gainers_body(request, p)
    store = request.app.state.store
    as_on = _as_on(request)
    if as_on is not None:
        snap = await history.snapshot(store, p.id, engine.chip_key(active), as_on)
        if snap is None:
            raise fail(404, "no_history", "This screen has no stored list for that day.")
        base = await service.get_result(store, p, active) or {}
        for r in snap["rows"]:
            r.pop("_close", None)
        figs = await _saved_figures(store, p, active, snap["rows"], as_on)
        bench = await history._bench(store, as_on)
        b0, b1 = history._bench_at(bench, as_on.isoformat()), history._bench_at(bench, (figs or {}).get("latest") or _date.today().isoformat())
        out = {**base, "rows": snap["rows"], "exportRows": snap["rows"], "count": snap["count"], "shown": len(snap["rows"]), "asOn": snap["session"],
               "asOf": snap["session"], "benchSincePct": history._pct(b0, b1), "list": figs}      # L1: the date picked, everywhere
        out.pop("listText", None)
        out["columns"] = price_label(_bands_now(_history_columns(out.get("columns") or [], p, then=True)), None)
        return _with_meta(out, p)
    body = await service.get_result(store, p, active)
    if body is None:
        raise fail(503, "computing", "This screen is being prepared. Try again in a few seconds.")
    try:       # Added and Since added on every row, from the saved lists (task #243, pack L); nothing is worked out on the page
        rows = body.get("exportRows") or body.get("rows") or []
        figs = await _saved_figures(store, p, active, rows, _date.fromisoformat(str(body["asOf"])[:10]))
        if figs is not None:
            body["list"] = figs
            if body.get("exportRows") is not None and body.get("rows") is not body["exportRows"]:
                by = {r["symbol"]: r for r in rows}
                for r in body.get("rows") or []:
                    if r["symbol"] in by:
                        r.update({k: v for k, v in by[r["symbol"]].items() if k in SAVED_KEYS})
        body["columns"] = _history_columns(body.get("columns") or [], p, then=False)
    except Exception:
        log.warning("saved-list figures not added for %s", p.id, exc_info=True)
    live_at = None
    try:       # task #269: during market hours, today's live price and day change, the same as the company page, the search box and the dashboard
        now = _now()
        if market_open(now):        # task #394 (developer file 37, F3): after the close the row keeps the official close of the list's day (price_on)
            latest = await latest_prices(request.app)
            seen = {id(r): r for r in (body.get("rows") or []) + (body.get("exportRows") or [])}
            if overlay_prices(list(seen.values()), latest, str(body["asOf"])):
                days = sorted({r["price_day"] for r in seen.values() if r.get("price_day") and r.get("price_live")})
                body["priceDay"] = days[-1] if days else None
                live_at = now.astimezone(IST).strftime("%H:%M")
                body["priceLive"] = live_at
    except Exception:
        log.warning("latest prices not added for %s", p.id, exc_info=True)
    body["columns"] = price_label(_bands_now(body.get("columns") or []), live_at)
    body["name"] = p.name          # a list stored under an older name is served with today's (14 Nov N-35)
    return _with_meta(body, p)


async def latest_prices(app) -> Dict[str, tuple]:
    """Task #269 (20 Nov 2026, the team: "the scores are different when we open it", APOLLOHOSP at 8,738 -0.9% on a screen and 9,141 +4.61% on its page): a
    screen's list is built from last night's frame, so its price and day change were last night's close all day while the company page showed today's.
    These are the latest prices the search box and the dashboard use (search.quote_rows: the stored report or the market-wide listing, whichever is newer,
    with the trading day it belongs to), from their saved copy (rebuilt every 2 minutes). {symbol: (price, day change %, trading day)}."""
    from .. import search
    try:
        raw = await app.state.store.redis.hget("search-quotes:silver", "body")
    except Exception:
        raw = None
    if raw is None:
        raw = (await search.build(app, "silver"))[0]
    doc = jsonx.loads(raw)
    return {r[0]: (r[1], r[2], r[3]) for r in doc.get("rows") or [] if r[1] is not None and r[3]}


IST = ZoneInfo("Asia/Kolkata")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def market_open(now: datetime) -> bool:
    """Weekday 09:15 to 15:30 IST, the exchange's session (jobs/schedule.market_open)."""
    from ..jobs.schedule import market_open as is_open
    return is_open(now)


def price_label(cols: List[dict], live_at: Optional[str]) -> List[dict]:
    """C10 (developer file 37): the table's price column says what its prices are: "Close (₹)" (the official close of the list's day) or, during market
    hours, "Live (₹) · 11:40" (the live price, with the time it was read)."""
    for c in cols:
        if c.get("key") == "price":
            c["label"] = f"Live (₹) · {live_at}" if live_at else "Close (₹)"
    return cols


def overlay_prices(rows: List[dict], latest: Dict[str, tuple], list_day: str) -> int:
    """During market hours: each row's price and day change set to the live price when it is from the list's own trading day or later (an older one is
    never put over a newer close); the row says which day its price is from (price_day) and that it is live (price_live). Its official close of the list
    day stays in price_on. Whether a company is on the screen still follows the list's rules. Returns how many changed."""
    n = 0
    for r in rows:
        q = latest.get(r.get("symbol"))
        if q is None or q[2] < list_day[:10]:
            continue
        r["price"], r["ret_1d"], r["price_day"], r["price_live"] = q[0], q[1], q[2], True
        r.pop("ret_1d_note", None)
        n += 1
    return n


FIGURE = {"setups": ("From 52-week high", "pct_from_high"), "top-gainers": ("Since it joined", "since")}


def _score_figure(tab: str = "advanced") -> tuple:
    return ("FinLit Prism", "prism_final")


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


async def _joined_counts(store, keys: List[tuple]) -> dict:
    """{(preset_id, chips, latest session): joined} for the cards, from the SAME saved lists the open screen reads (savedlists.joined_left): the companies on
    the latest list that were not on the one before. Task #325 (developer file 25, 2.1 row 5): the cards used to count open spells and disagreed with the open
    screen (Momentum leaders 17 against 16, Uptrend on both views 67 against 61). On a day the screen's rules changed the value is "rules" (row 3 and 4: the
    joined figure would mix rule changes with price moves), and a list built on the first stored close counts none."""
    if not keys:
        return {}
    base = await history.baseline_session(store)
    async with store.pool.acquire() as conn:
        rows = await conn.fetch(
            "WITH r AS (SELECT preset_id, chips, session, registry, row_number() OVER (PARTITION BY preset_id, chips ORDER BY session DESC) AS rn "
            "FROM screen_runs WHERE preset_id = ANY($1::text[])) "
            "SELECT r.preset_id, r.chips, r.session, r.rn, r.registry::text AS reg, s.symbol FROM r LEFT JOIN screen_snapshots s "
            "ON s.preset_id = r.preset_id AND s.chips = r.chips AND s.session = r.session WHERE r.rn <= 2", list({k[0] for k in keys}))
    lists: dict = {}
    for r in rows:
        k = (r["preset_id"], r["chips"])
        d = lists.setdefault(k, {})
        e = d.setdefault(r["rn"], {"session": r["session"], "reg": r["reg"], "syms": set()})
        if r["symbol"]:
            e["syms"].add(r["symbol"])
    out = {}
    for k, d in lists.items():
        now = d.get(1)
        if now is None:
            continue
        key = (k[0], k[1], now["session"].isoformat())
        before = d.get(2)
        if before is None or (base is not None and now["session"] == base):
            out[key] = 0
        elif before["reg"] != now["reg"]:
            out[key] = "rules"
        else:
            out[key] = len(now["syms"] - before["syms"])
    return out


def _first3(p: Preset, cached: dict | None, table) -> List[dict]:
    """The first three companies on the stored list, in the list's own order, each with the figure the card names (the score, the distance from the
    52-week high, or for Top gainers the change since it joined). Values come from the stored rows or the screener table; a missing one stays None."""
    rows = (cached or {}).get("rows") or (cached or {}).get("exportRows") or []
    _, key = FIGURE.get(p.group, _score_figure(p.tab))
    out = []
    for r in rows[:3]:
        v = _num(r.get(key))
        if v is None and table is not None and key in table.cols and r.get("symbol") in table.pos:
            v = _num(table.cols[key][table.pos[r["symbol"]]])
        out.append({"symbol": r.get("symbol"), "name": r.get("name") or r.get("symbol"), "value": None if v is None else round(float(v), 2)})
    return out


# Task #659 (fault 15): the menu of screens is kept ready-made. Building it reads every list's stored result, the universe table and the joins of the
# last close (11 to 20 seconds on a busy night), so one copy per tab and plan level is kept for MENU_TTL seconds; an older copy is still served at
# once while a fresh one is built in the background, so no member waits for the build after the first. The nightly refresh clears it (forget_menu).
MENU_TTL = 120.0
_MENU: Dict[tuple, tuple] = {}
_MENU_BUSY: set = set()


def forget_menu() -> None:
    """Drop the kept menus (called after the nightly lists are written, and by tests)."""
    _MENU.clear()


async def _menu(store, tab: str, gold: bool) -> dict:
    import asyncio
    import time
    key = (id(store), tab, gold)
    hit = _MENU.get(key)
    now = time.monotonic()
    if hit and now - hit[0] < MENU_TTL:
        return hit[1]
    if hit:                      # stale: serve the kept copy now, build a fresh one once in the background
        if key not in _MENU_BUSY:
            _MENU_BUSY.add(key)

            async def again():
                try:
                    _MENU[key] = (time.monotonic(), await _build_menu(store, tab, gold))
                except Exception:
                    log.warning("the menu of screens was not rebuilt", exc_info=True)
                finally:
                    _MENU_BUSY.discard(key)
            asyncio.get_running_loop().create_task(again())
        return hit[1]
    body = await _build_menu(store, tab, gold)
    _MENU[key] = (time.monotonic(), body)
    return body


@router.get("")
async def listing(request: Request):
    ctx = await current(request)
    tab = _tab_of(request)
    gold = _allowed(ctx, tab)
    return _json(await _menu(request.app.state.store, tab, gold))


async def _build_menu(store, tab: str, gold: bool) -> dict:
    by_group = {g: [] for g, _ in GROUPS}
    as_of = trend = None
    found = []
    for p in ALL:
        if p.tab != tab or p.status == "blocked":      # task #243 (pack L12): a screen that cannot run yet is not listed; its card comes back once it runs
            continue
        cached = None
        if gold and p.kind == "gainers" and p.status == "live":
            try:      # Top gainers are stored per close, not as a screen result: the card reads the latest stored list
                g = await history.gainers_for(store, p.tab, p.id.rsplit("-", 1)[-1], None)
            except Exception:
                g = None
            if g is not None:
                cached = {"count": len(g["rows"]), "asOf": g["session"], "rows": g["rows"]}
        elif gold and p.status == "live" and p.kind != "quickview":
            cached = await service.read_cached(store, p.id, engine.chip_key([c.id for c in p.chips if c.default]))
            as_of = max(filter(None, [as_of, (cached or {}).get("asOf")]), default=as_of)
            # task #659, fault 8 (29 Dec 2026): the day of the trend scores, from the newest list; the header names it when it is behind the prices
            if cached and cached.get("asOf") == as_of and (cached.get("dataDates") or {}).get("trend"):
                trend = str(cached["dataDates"]["trend"])[:10]
        card = _card(p, gold, cached)
        found.append((p, card, cached))
        by_group[p.group].append(card)
    if gold:      # the strip's cards (task #64, N-38): pass count, how many joined at the latest close, the first three with their figure
        try:
            table = await get_table(store)
        except Exception:      # the cards then show the figures the stored rows carry, and a dash with its reason for the rest
            table = None
        keys = [(p.id, engine.chip_key([c.id for c in p.chips if c.default])) for p, _, cached in found if cached and p.kind != "gainers"]
        try:
            joined = await _joined_counts(store, keys)
        except Exception:
            joined = None
        try:          # Top gainers: This month waits for 21 saved closes; until then its card says since when it counts
            async with store.pool.acquire() as conn:
                sessions_saved = await conn.fetchval("SELECT count(DISTINCT session) FROM screen_runs")
        except Exception:
            sessions_saved = None
        for p, card, cached in found:
            card["top10"] = bool(p.top10)
            card["figure"] = FIGURE.get(p.group, _score_figure(p.tab))[0]
            if not cached:
                continue
            if p.kind == "gainers":
                card["count"], card["asOf"] = cached["count"], cached["asOf"]
                if p.id == "gainers-month" and sessions_saved is not None and sessions_saved < 21:      # task #325 (file 25, 2.1 row 2)
                    card["cardText"] = (f"Companies that joined a screen of this page since 11 Nov 2026, when FinLit began storing lists ({sessions_saved} closes so far; "
                                        "a full month is 21), ranked by how far the price has risen since.")
            card["first"] = _first3(p, cached, table)
            if joined is not None and p.kind != "gainers" and cached.get("asOf"):
                j = joined.get((p.id, engine.chip_key([c.id for c in p.chips if c.default]), str(cached["asOf"])[:10]), 0)
                if j == "rules":
                    card["rulesUpdated"] = True      # the card shows "rules updated", never "+N joined", on that day
                else:
                    card["joined"] = j
    market = await _kept(store, "market_line") if gold else None      # task #555: the broad market line over the Sectors and Momentum cards (Gold, like the counts)
    return {"tab": tab, "asOf": as_of, "trendAsOf": trend, "market": market if isinstance(market, dict) else None,
            "groups": [{"id": g, "name": n, "featured": g in FEATURED_GROUPS, "presets": by_group[g], **GROUP_EXTRA.get(g, {}),
                        "isNew": _new_since(GROUP_ADDED.get(g))}
                       for g, n in GROUPS if by_group[g]]}


# Task #555 (pack v6): what the nightly job keeps in preset_meta for the page (the lists each company is on, the broad market line), read at most once a minute
_KEPT: Dict[str, tuple] = {}
KEPT_TTL = 60.0
NOT_ALSO_ON = ("gainers-day", "gainers-week", "gainers-month")      # A8: Top gainers is not counted in "Also on"


async def _kept(store, key: str):
    import time
    hit = _KEPT.get(key)
    if hit and time.monotonic() - hit[0] < KEPT_TTL:
        return hit[1]
    try:
        v = await service.read_kept(store, key)
    except Exception:
        log.warning("preset_meta %s not read", key, exc_info=True)
        return hit[1] if hit else None
    _KEPT[key] = (time.monotonic(), v)
    return v


def with_also_on(rows: List[dict], pid: str, kept) -> None:
    """Task #555 (pack v6, A8 "Also on"): each row's `also_on`, the ids of the other ready-made lists the company is on today (registry order), leaving
    out the list shown and Top gainers; [] when none. Nothing is added while no night has kept the map (the page then shows no figure)."""
    by = (kept or {}).get("by") if isinstance(kept, dict) else None
    if not isinstance(by, dict):
        return
    for r in rows:
        if isinstance(r, dict):
            r["also_on"] = [x for x in by.get(r.get("symbol"), []) if x != pid and x not in NOT_ALSO_ON]


# Task #243 (pack v4): the Sectors tab (Advanced only) has a one-line intro over its cards with an i. Task #542 item 17: its NEW tag follows the one
# rule (the day it was added and the NEW_DAYS after it), no longer for ever.
GROUP_ADDED: Dict[str, str] = {"sectors": "2026-11-19", AR_GROUP: AR_ADDED}
GROUP_EXTRA: Dict[str, dict] = {"sectors": {
    "intro": "Screens that read each company's industry: where it stands on Sector Rotation and Sector Pulse, and how the company compares with its peers.",
    "about": {"shows": "Sector Rotation places each industry against the average industry: Ahead and gaining, Ahead but slowing, Behind but gaining or Behind and slowing. "
                       "Sector Pulse reads how many of an industry's stocks are rising: Below trend, Bouncing back, Bouncing back after a deep fall, Rising together, Losing steam or No clear signal. "
                       "The peer label compares a company with the others in its industry: Leader, In line or Laggard.",
              "use": ["Pick a screen by the question it answers: leaders in strong industries, the first stocks to rise in weak ones, or setups with the industry behind them.",
                      "Columns adds any of the five readings, one at a time, to any Advanced screen.",
                      "The sector reading comes from the daily Sector Pulse and Sector Rotation run (daily since 5 Dec): the page says which date it is from."]}},
    # Task #659 (SPEC-all-rounders 1 and 4, presets.json): the All-rounders group's words, word for word; no Columns button and no Top 10 chip on its screens
    AR_GROUP: {"intro": WORDS["group"]["intro"], "commonHowItWorks": list(WORDS["commonHowItWorks"]), "footer": WORDS["footer"], "summaryStrip": WORDS["summaryStrip"],
               "listText": WORDS["listText"], "listTextInfo": WORDS["listTextInfo"], "waitingForIndex": WORDS["waitingForIndex"], "onHowManyColumn": dict(WORDS["onHowManyColumn"]),
               "groupHint": WORDS["groupHint"].replace("{group}", WORDS["group"]["name"]).replace("{n}", str(len(AR_IDS))), "verdictLabels": list(WORDS["verdictLabels"]),
               "columnsButton": False, "top10": False, "disclaimer": DISCLAIMER}}


BADGE_GROUPS = ("top-rated", "themes")      # the screens a company page names: the highest-rated lists and the themes (a value or safety screen would read as a verdict on one company)
SYMBOL = re.compile(r"^[A-Z0-9&._-]{1,24}$")


@router.get("/for/{symbol}")
async def screens_for(request: Request, symbol: str):
    """The top-rated and theme screens a company is in, from the latest nightly results (every company that passes, not only the ones shown). Gold, like the screens."""
    ctx = await current(request)
    if not _gold(ctx):
        raise fail(403, "plan_required", "Prebuilt screens are part of the Gold plan.", plan="gold")
    sym = symbol.strip().upper()
    if not SYMBOL.match(sym):
        raise fail(422, "bad_symbol", "That is not a company symbol.")
    store, screens, as_of, ready = request.app.state.store, [], None, False
    for p in ALL:
        if p.tab != "advanced" or p.group not in BADGE_GROUPS or p.status != "live" or p.kind in ("blocked", "quickview"):
            continue
        cached = await service.read_cached(store, p.id, engine.chip_key([c.id for c in p.chips if c.default]))
        if not cached:
            continue
        ready = True
        as_of = max(filter(None, [as_of, cached.get("asOf")]), default=as_of)
        if any(r.get("symbol") == sym for r in (cached.get("exportRows") or cached.get("rows") or [])):
            screens.append({"id": p.id, "name": p.name, "group": p.group, "asOf": cached.get("asOf")})
    return _json({"symbol": sym, "screens": screens, "ready": ready, "asOf": as_of})


def _int(request: Request, name: str, default: int, lo: int, hi: int) -> int:
    raw = request.query_params.get(name)
    if raw is None or raw == "":
        return default
    try:
        v = int(raw)
    except ValueError:
        raise fail(422, "bad_" + name, f"{name} must be a whole number.")
    if v < lo or v > hi:
        raise fail(422, "bad_" + name, f"{name} must be between {lo} and {hi}.")
    return v


def _size_of(r: dict) -> str | None:
    mc = r.get("market_cap")
    from ..sizes import size_of
    return size_of(mc) if isinstance(mc, (int, float)) else None


def _strong(r: dict) -> bool:
    """Prism Strong or Healthy (65 or more). Task #283: the retired FinLit IQ is never read."""
    pr = r.get("prism_final")
    return isinstance(pr, (int, float)) and not isinstance(pr, bool) and pr >= 65


def _strong_only(r: dict) -> bool:
    """Prism Strong (80 or more)."""
    pr = r.get("prism_final")
    return isinstance(pr, (int, float)) and not isinstance(pr, bool) and pr >= 80


def _bse_only(r: dict) -> bool:
    return str(r.get("exchange") or "").upper() == "BSE"


# Task #258 (20 Nov handoff, Advanced SPEC §2 and §3): an open Advanced screen filters on NSE's three levels, the Prism rating words, five score ranges and
# the two technical views in five words. NSE's classification (task #192) is read once an hour and joined onto the screen's rows.
_CLS: Dict[str, object] = {"at": 0.0, "map": {}}
CLS_TTL = 3600.0


async def _classification(store) -> Dict[str, tuple]:
    import time
    if _CLS["map"] and time.monotonic() - float(_CLS["at"]) < CLS_TTL:      # type: ignore[arg-type]
        return _CLS["map"]       # type: ignore[return-value]
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, macro_sector, sector, industry FROM company_classification")
        _CLS["map"] = {r["symbol"]: (r["macro_sector"] or None, r["sector"] or None, r["industry"] or None) for r in rows}
        _CLS["at"] = time.monotonic()
    except Exception:
        log.warning("NSE classification not read for the open screen", exc_info=True)
    return _CLS["map"]       # type: ignore[return-value]


DISC_EVENTS = ("order", "capacity", "partnership", "mna")      # the four filing kinds file 25 section 4 names; ESOPs, ESG ratings and TDS notices are not counted
DISC_SCREENS = ("emerging-tech",)
_DISC_CACHE: Dict[str, tuple] = {}


async def _discover_rows(store) -> Dict[str, dict]:
    """Discover's board (finlit/discovery/board.py) by symbol, kept for 10 minutes: the board is built nightly and read by the Discover page the same way."""
    import time
    hit = _DISC_CACHE.get("board")
    if hit and time.monotonic() - hit[0] < 600:
        return hit[1]
    from ..discovery import board as dboard
    from ..discovery import signals as dsig
    b = await dboard.board(store, per_event=0, per_theme=0)
    by = {r["s"]: {**r, "lf": None} for r in b.get("rows") or []}
    async with store.pool.acquire() as conn:      # the latest filing of the four kinds only (the board's own latest also counts ratings, legal and fund raising)
        for x in await conn.fetch(
                "SELECT DISTINCT ON (symbol) symbol, item_date, event, title, link FROM discovery_signals WHERE symbol = ANY($1::text[]) AND event = ANY($2::text[]) "
                "AND item_date >= current_date - $3::int ORDER BY symbol, item_date DESC, feed_id DESC", list(by), list(DISC_EVENTS), dboard.NEWS_DAYS):
            lf = {"d": x["item_date"].isoformat(), "e": x["event"], "el": dsig.EVENT_LABEL.get(x["event"], "Filing"), "t": dboard.clean_title(x["title"])}
            if dboard.safe_link(x["link"]):
                lf["l"] = x["link"]
            by[x["symbol"]]["lf"] = lf
    _DISC_CACHE["board"] = (time.monotonic(), by)
    return by


async def _with_discover(store, p: Preset, body: dict) -> dict:
    """Task #325 (developer file 25, section 4): on Emerging tech every row carries what Discover knows: the stage the newest investor presentation
    describes, its themes, the counts of the four filing kinds over 90 days and the latest of them. A company Discover has not placed says so
    (disc_placed False); the two broad themes are left out of the themes."""
    if p.id not in DISC_SCREENS:
        return body
    try:
        by = await _discover_rows(store)
    except Exception:      # Discover unavailable: the screen still opens, without the columns
        return body
    from ..discovery.board import BROAD
    seen = set()
    for r in (body.get("exportRows") or []) + (body.get("rows") or []):
        if id(r) in seen or not isinstance(r, dict):
            continue
        seen.add(id(r))
        x = by.get(r.get("symbol"))
        r["disc_placed"] = x is not None
        if x is None:
            r["disc_stage"] = "Not placed"      # no investor presentation on file, so Discover has not placed the company
            continue
        r["disc_stage"] = x.get("st")
        r["disc_themes"] = [t for t in [x.get("th"), *(x.get("sec") or [])] if t and t not in BROAD]
        r["disc_ev"] = {k: int((x.get("ev") or {}).get(k) or 0) for k in DISC_EVENTS}
        r["disc_latest"] = x.get("lf")
        r["disc_latest_d"] = (x.get("lf") or {}).get("d")      # the column sorts by the filing's date; the cell shows the filing
    cols = [c for c in body.get("columns") or [] if not str(c.get("key", "")).startswith("disc_")]
    cols += [{"key": "disc_stage", "label": "Stage it describes", "format": "text", "align": "left", "band": "From Discover"},
             {"key": "disc_latest_d", "label": "Latest filing", "format": "text", "align": "left", "band": "From Discover"}]
    return {**body, "discover": True, "columns": cols}


async def _with_classification(store, body: dict) -> dict:
    """Adds cls_macro / cls_sector / cls_industry to each row of a screen (None when NSE does not classify the company)."""
    cls = await _classification(store)
    seen = set()
    for r in (body.get("exportRows") or []) + (body.get("rows") or []):
        if id(r) in seen or not isinstance(r, dict):
            continue
        seen.add(id(r))
        r["cls_macro"], r["cls_sector"], r["cls_industry"] = cls.get(r.get("symbol"), (None, None, None))
    return body


def _name_key(s) -> str:
    """A level name without case, commas or spacing: NSE's file writes "Oil, Gas & Consumable Fuels", the site's taxonomy "Oil Gas & Consumable Fuels"."""
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


RATING_SLUGS = ("strong", "healthy", "average", "weak", "poor", "notrated")
TREND5 = ("su", "u", "s", "d", "sd")
_TREND_OF = {"strongpos": "su", "pos": "u", "neutral": "s", "neg": "d", "strongneg": "sd"}
SCORE_RANGES = {"z": "prism_final", "zf": "prism_fundamental", "zv": "prism_valuation", "zq": "prism_quality", "zr": "prism_risk"}
# Task #283: the Basic screen's panel on the retired FinLit IQ (its ranges o, pq ... pt and its rating groups, ?iqg=) is gone; such parameters are ignored.


def _rating_of(r: dict) -> str:
    """SHARED §4: Strong 80 and above, Healthy 65-79, Average 50-64, Weak 35-49, Poor below 35, Not rated without a Prism score."""
    v = r.get("prism_final")
    if not isinstance(v, (int, float)) or isinstance(v, bool) or v != v:
        return "notrated"
    return "strong" if v >= 80 else "healthy" if v >= 65 else "average" if v >= 50 else "weak" if v >= 35 else "poor"


def _trend_of(v) -> Optional[str]:
    from ..technical_wording import score_band
    return _TREND_OF.get(score_band(v))


def _range_of(qp, k: str) -> Optional[tuple]:
    """A from-to box pair: empty means no limit, values are held to 0-100; None when neither box is set."""
    def one(name):
        raw = (qp.get(name) or "").strip()
        try:
            v = float(raw)
        except ValueError:
            return None
        return None if v != v else min(100.0, max(0.0, v))
    lo, hi = one(k + "min"), one(k + "max")
    if lo is None and hi is None:
        return None
    if lo is not None and hi is not None and lo > hi:
        lo, hi = hi, lo
    return (lo, hi)


# Task #243 (pack P4): the open screen's filters. Each one is a test on a row; the drop-downs offer each option with the number of rows it would leave, given the
# OTHER filters that are on. "New on this list" = joined since the previous saved list; "Ahead of NIFTY 500 since added" = Since added above NIFTY 500 over the same days.
def _bar(request: Request) -> dict:
    qp = request.query_params
    rating = qp.get("rating") or ("healthy" if qp.get("strong") == "1" else "")
    return {"q": (qp.get("q") or "").strip().lower()[:60], "size": set(qp.getlist("size")), "sector": set(qp.getlist("sector")),
            "rating": rating if rating in ("healthy", "strong") else "", "new": qp.get("new") == "1", "ahead": qp.get("ahead") == "1", "nse": qp.get("nse") == "1",
            "fno": qp.get("fno") == "1", "liquid": qp.get("liquid") == "1",
            # task #243 (pack v4, Advanced): Industry ahead and gaining, Peer leaders only, and the industry board's chip (an industry's address on Sector Pulse)
            "sag": qp.get("sag") == "1", "plead": qp.get("plead") == "1", "ind": (qp.get("ind") or "").strip().lower()[:80],
            # task #258 (Advanced SPEC §2, §3): NSE's macro sector, sector and industry; the Prism rating words, score ranges and the five trend words
            "macro": {x[:80] for x in qp.getlist("macro") if x}, "nsec": {x[:80] for x in qp.getlist("nsec") if x}, "indu": {x[:80] for x in qp.getlist("indu") if x},
            "pl": {x for x in ",".join(qp.getlist("pl")).split(",") if x in RATING_SLUGS},
            "ranges": {k: rg for k in SCORE_RANGES if (rg := _range_of(qp, k)) is not None},
            "st5": {x for x in (qp.get("st5") or "").split(",") if x in TREND5}, "lt5": {x for x in (qp.get("lt5") or "").split(",") if x in TREND5},
            # task #325 (developer file 25, section 4): Emerging tech's "Filings, 90 days" filter, from Discover's exchange filings
            "filing": {x for x in ",".join(qp.getlist("filing")).split(",") if x in DISC_EVENTS}}


def _tests(f: dict, new_day: Optional[str]) -> Dict[str, object]:
    t: Dict[str, object] = {}
    if f.get("filing"):
        kinds = set(f["filing"]); t["filing"] = lambda r: any(((r.get("disc_ev") or {}).get(k) or 0) > 0 for k in kinds)
    if f["q"]:
        q = f["q"]; t["q"] = lambda r: q in str(r.get("symbol", "")).lower() or q in str(r.get("name", "")).lower() or q in str(r.get("sector", "")).lower()
    if f["size"]:
        t["size"] = lambda r: _size_of(r) in f["size"]
    if f["sector"]:
        t["sector"] = lambda r: r.get("sector") in f["sector"]
    if f["rating"]:
        t["rating"] = _strong_only if f["rating"] == "strong" else _strong
    if f["new"]:
        t["new"] = lambda r: bool(new_day) and r.get("added_on") == new_day and not r.get("added_baseline")
    if f["ahead"]:
        t["ahead"] = lambda r: isinstance(r.get("since_added_pct"), (int, float)) and isinstance(r.get("bench_since_added_pct"), (int, float)) and r["since_added_pct"] > r["bench_since_added_pct"]
    if f["nse"]:
        t["nse"] = lambda r: not _bse_only(r)
    if f.get("fno"):
        t["fno"] = _fno_on
    if f.get("liquid"):
        t["liquid"] = _liquid
    if f.get("sag"):
        t["sag"] = _sector_ahead
    if f.get("plead"):
        t["plead"] = _peer_leader
    if f.get("ind"):
        ind = f["ind"]; t["ind"] = lambda r: r.get("sr_slug") == ind
    if f.get("macro"):
        want_m = {_name_key(x) for x in f["macro"]}; t["macro"] = lambda r: _name_key(r.get("cls_macro")) in want_m
    if f.get("nsec"):
        want_s = {_name_key(x) for x in f["nsec"]}; t["nsec"] = lambda r: _name_key(r.get("cls_sector")) in want_s
    if f.get("indu"):
        want_i = {_name_key(x) for x in f["indu"]}; t["indu"] = lambda r: _name_key(r.get("cls_industry")) in want_i
    if f.get("pl"):
        t["pl"] = lambda r: _rating_of(r) in f["pl"]
    for k, (lo, hi) in (f.get("ranges") or {}).items():
        col = SCORE_RANGES[k]
        t["rg_" + k] = lambda r, col=col, lo=lo, hi=hi: isinstance(r.get(col), (int, float)) and (lo is None or r[col] >= lo) and (hi is None or r[col] <= hi)
    for k, col in (("st5", "prism_st_score"), ("lt5", "prism_lt_score")):
        if f.get(k):
            t[k] = lambda r, col=col, want=f[k]: _trend_of(r.get(col)) in want
    return t


def _sector_ahead(r: dict) -> bool:
    return r.get("sr_ag") == 1


def _peer_leader(r: dict) -> bool:
    return r.get("sr_lead") == 1


def _board(rows: List[dict], tests: Dict[str, object]) -> List[dict]:
    """The industry board of a Sectors screen: one chip per industry on the list (after the other filters), with its count, rotation corner and Pulse state.
    The counts add up to the list; a company with no sector reading is counted under "No sector reading"."""
    by: Dict[str, dict] = {}
    for r in rows:
        if not _passes(r, tests, "ind"):
            continue
        slug = r.get("sr_slug") or ""
        # task #542 (item 67): the box is named from its code (CORNER_NAMES), so a list stored before "Behind and slipping" was renamed reads "Behind and slowing"
        b = by.setdefault(slug, {"slug": slug or None, "name": r.get("sr_industry") or "No sector reading", "n": 0, "corner": r.get("sr_corner"),
                                 "rotation": CORNER_NAMES.get(r.get("sr_corner") or "") or (r.get("sr_rotation") or "").split(" · ")[0] or None, "pulse": r.get("sr_pulse"), "pulseCode": r.get("sr_pulse_code")})
        b["n"] += 1
    return sorted(by.values(), key=lambda b: (b["slug"] is None, -b["n"], str(b["name"])))


LIQUID_CR = 10.0     # pack v4: "Liquid only" = 20-session average value traded of Rs 10 Cr or more


def _fno_on(r: dict) -> bool:
    return r.get("fno") == 1


def _liquid(r: dict) -> bool:
    v = r.get("turnover20_cr")
    return isinstance(v, (int, float)) and v >= LIQUID_CR


def _passes(r: dict, tests: Dict[str, object], skip: str = "") -> bool:
    return all(fn(r) for k, fn in tests.items() if k != skip)       # type: ignore[operator]


def _facets(rows: List[dict], tests: Optional[Dict[str, object]] = None, new_day: Optional[str] = None) -> dict:
    """What the filters offer for this screen's list: each option's count is the rows it would leave with the other filters that are on."""
    tests = tests or {}
    sizes: Dict[str, int] = {}
    sectors: Dict[str, int] = {}
    for r in rows:
        if _passes(r, tests, "size"):
            z = _size_of(r)
            if z:
                sizes[z] = sizes.get(z, 0) + 1
        if _passes(r, tests, "sector") and r.get("sector"):
            sectors[r["sector"]] = sectors.get(r["sector"], 0) + 1
    probe = _tests({"q": "", "size": set(), "sector": set(), "rating": "", "new": True, "ahead": True, "nse": True, "fno": True, "liquid": True, "sag": True, "plead": True, "ind": ""}, new_day)
    n = lambda key, fn: sum(1 for r in rows if _passes(r, tests, key) and fn(r))       # noqa: E731
    # task #258 (SPEC §2, §3): each NSE level's values on this list with their counts (own level left out), and the counts of each rating and trend word
    levels: Dict[str, Dict[str, int]] = {"macros": {}, "nsecs": {}, "industries": {}}
    ratings = {s: 0 for s in RATING_SLUGS}
    trend = {"st": {s: 0 for s in TREND5}, "lt": {s: 0 for s in TREND5}}
    for r in rows:
        for key, test, col in (("macros", "macro", "cls_macro"), ("nsecs", "nsec", "cls_sector"), ("industries", "indu", "cls_industry")):
            if r.get(col) and _passes(r, tests, test):
                levels[key][r[col]] = levels[key].get(r[col], 0) + 1
        if _passes(r, tests, "pl"):
            ratings[_rating_of(r)] += 1
        for k, col in (("st", "prism_st_score"), ("lt", "prism_lt_score")):
            w = _trend_of(r.get(col))
            if w and _passes(r, tests, k + "5"):
                trend[k][w] += 1
    disc = any("disc_placed" in r for r in rows)
    filings = {k: n("filing", lambda r, k=k: ((r.get("disc_ev") or {}).get(k) or 0) > 0) for k in DISC_EVENTS} if disc else None
    return {**{k: sorted(v.items(), key=lambda kv: (-kv[1], kv[0])) for k, v in levels.items()}, "ratings": ratings, "trend": trend, **({"filings": filings} if disc else {}),
            "sizes": sizes, "sectors": sorted(sectors.items(), key=lambda kv: (-kv[1], kv[0]))[:80],
            "strong": n("rating", _strong), "strongOnly": n("rating", _strong_only), "anyRating": n("rating", lambda r: True),
            "new": n("new", probe["new"]), "ahead": n("ahead", probe["ahead"]), "nse": n("nse", probe["nse"]), "bse": sum(1 for r in rows if _bse_only(r)),
            "fno": n("fno", probe["fno"]), "liquid": n("liquid", probe["liquid"]),
            "sag": n("sag", probe["sag"]), "plead": n("plead", probe["plead"])}


def _filtered(request: Request, rows: List[dict], new_day: Optional[str] = None) -> List[dict]:
    """The open screen's filters, applied to the screen's own list. Order and ranks stay as the screen made them."""
    tests = _tests(_bar(request), new_day)
    return rows if not tests else [r for r in rows if _passes(r, tests)]


def _summary(rows: List[dict], table=None, all_rounders: bool = False) -> dict:
    """Task #325 (developer file 25, section 1 row 7): what kind of list it is, before reading the rows. Over the rows the open filters leave: how many have a
    long-term technical view of Uptrend or Strong uptrend, how many Downtrend or Strong downtrend, how many sit within 10% of the 52-week high, and how many are
    rated Healthy or Strong by Prism. `held` is the rows with a long-term view at all. A value missing on the row is read from the screener table."""
    def val(r, key):
        v = _num(r.get(key))
        if v is None and table is not None and key in table.cols and r.get("symbol") in table.pos:
            v = _num(table.cols[key][table.pos[r["symbol"]]])
        return v
    out = {"count": len(rows), "held": 0, "up": 0, "down": 0, "nearHigh": 0, "highHeld": 0, "sound": 0}
    leaders, inds = 0, set()
    for r in rows:
        w = _trend_of(val(r, "prism_lt_score"))
        if w:
            out["held"] += 1
            out["up"] += w in ("su", "u")
            out["down"] += w in ("d", "sd")
        h = val(r, "pct_from_high")
        if h is not None:
            out["highHeld"] += 1
            out["nearHigh"] += abs(h) <= 10
        out["sound"] += _rating_of({"prism_final": val(r, "prism_final")}) in ("healthy", "strong")
        leaders += r.get("sr_lead") == 1                    # task #659 (the All-rounders summary strip): leads its peers (peer label Leader)
        if r.get("cls_industry"):
            inds.add(r["cls_industry"])                     # ... and how many NSE industries the rows come from
    if all_rounders:        # task #659: the All-rounders summary strip (SPEC-all-rounders 6) adds three counts; the other lists keep theirs
        out.update(leaders=leaders, industries=len(inds), healthyOrStrong=out["sound"])
    return out


LOW_BASE_PCT = 500      # the page's own line (lib/screener659p7.ts): a profit growth this large comes from a year-ago profit close to zero


def low_base_last(rows: list, columns: list) -> list:
    """Task #659 (fault 14, and point 5 of 29 Dec 2026): in a list that shows profit growth, the growths from a very low base come after the normal figures
    and the whole list is numbered in that order, so every page, the full table and the filters agree. A list with its own top ten keeps its order. The
    stored rows are not changed."""
    def low(r):
        v = r.get("q_profit_yoy")
        return isinstance(v, (int, float)) and v >= LOW_BASE_PCT
    if not any(c.get("key") == "q_profit_yoy" for c in columns or []) or any(r.get("top") for r in rows) or not any(low(r) for r in rows):
        return rows
    return [{**r, "rank": n} for n, r in enumerate([r for r in rows if not low(r)] + [r for r in rows if low(r)], 1)]


def _page(request: Request, body: dict, table=None) -> dict:
    """A screen that is not a Top-10 list and not a theme view pages: `offset` (default 0) and `limit` (default 25, at most EXPORT_MAX) pick rows of the ranked list.
    The answer carries `offset`, `limit`, `available` (rows that can be paged to) and `hasMore`; `count` stays the number of companies that pass."""
    if "pageSize" not in body:
        return body
    avail = low_base_last(body.get("exportRows") or body["rows"], body.get("columns"))
    lst = body.get("list") or {}
    new_day = lst.get("date") if lst.get("prev") else None          # the first saved list has no "new": nothing to compare with
    tests = _tests(_bar(request), new_day)
    facets = _facets(avail, tests, new_day)
    board = _board(avail, tests) if BY_ID.get(str(body.get("id"))) is not None and BY_ID[str(body["id"])].group == "sectors" else None
    avail = _filtered(request, avail, new_day)
    body = {**body, "facets": facets, "filtered": len(avail)} if len(avail) != len(body.get("exportRows") or body["rows"]) or facets else body
    if board is not None:
        body = {**body, "industryBoard": board}
    pre = BY_ID.get(str(body.get("id")))
    body = {**body, "summary": _summary(avail, table, pre is not None and pre.group == AR_GROUP)}
    subs: Dict[str, int] = {}
    for r in avail:      # task #325 (file 25, section 1 row 5): each sub-theme chip shows how many companies of the list it holds
        if r.get("sub_theme"):
            subs[r["sub_theme"]] = subs.get(r["sub_theme"], 0) + 1
    if subs:
        body = {**body, "subCounts": subs}
    offset = _int(request, "offset", 0, 0, engine.EXPORT_MAX)
    limit = _int(request, "limit", body["pageSize"], 1, engine.EXPORT_MAX)
    rows = avail[offset:offset + limit]
    return {**body, "rows": rows, "shown": len(rows), "offset": offset, "limit": limit, "available": len(avail), "hasMore": offset + len(rows) < len(avail)}


FOLLOWED_MAX = 12      # task #616 (pack 12): the dashboard shows at most this many followed lists


@router.get("/followed")
async def followed(request: Request):
    """Task #616, pack 12 (the dashboard's Your screens and baskets): the ready-made lists the member follows, i.e. turned on "Tell me when this list
    changes" for (screen_list_alerts, task #621 pack 01), each with its latest saved list: the count, and joined / left against the saved list before
    it with that list's date. The figures are the history route's own (savedlists.sessions_view), so the two always agree. Member-only; read-only."""
    from ..auth.routes import limit
    ctx = await current(request)
    if not ctx.user_id:
        raise fail(401, "sign_in", "Sign in to see the lists you follow.")
    await limit(request, "followed", str(ctx.user_id), 60, 60)
    store = request.app.state.store
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT preset_id, chips FROM screen_list_alerts WHERE user_id = $1 ORDER BY created_at DESC LIMIT $2", ctx.user_id, FOLLOWED_MAX)
    except Exception:       # the table comes with migration 212; before it there is nothing followed
        rows = []
    gold, out, bench = _allowed(ctx), [], None
    for r in rows:
        p = BY_ID.get(r["preset_id"])
        if p is None:
            continue
        key = r["chips"]
        chips = [] if key == engine.NO_CHIPS else [c for c in key.split(",") if c]
        item = {"id": p.id, "name": p.name, "group": dict(GROUPS).get(p.group, ""), "chips": chips,
                "options": [c.label for c in (registry_chip(p, cid) for cid in chips) if c and not c.default], "locked": not gold}
        if gold:
            bench = bench if bench is not None else await history._bench(store, _date.today())
            sessions = [x for x in savedlists.sessions_view(await savedlists.load(store, p.id, key, prices=False), bench) if x["saved"]]
            last = sessions[0] if sessions else None
            item.update({"date": last and last["date"], "count": last and last["count"], "joined": last and last["joined"], "left": last and last["left"],
                         "prev": last and last["prev"]})
        out.append(item)
    return _json({"lists": out, "max": FOLLOWED_MAX})


@router.get("/{pid}")
async def detail(request: Request, pid: str):
    p, ctx, active = await _resolve(request, pid)
    body = await _body(request, p, active)
    # task #258: NSE's three levels on every row, for the open screen's Macro sector, Sector and Industry filters
    body = await _with_classification(request.app.state.store, body)
    body = await _with_discover(request.app.state.store, p, body)
    try:
        table = await get_table(request.app.state.store)
    except Exception:      # the summary then reads only the screen's own rows
        table = None
    body = _page(request, body, table)
    if p.kind not in ("themes", "gainers"):
        with_also_on(body.get("rows") or [], p.id, await _kept(request.app.state.store, "also_on"))
        body = with_figures(body, table, request.query_params.get("fig"), ctx.plan if ctx.authed else "basic")
    await service.log_usage(request.app.state.store, p.id, "open")
    return _json({k: v for k, v in body.items() if k not in API_ONLY})


# task #660 (09-s11): any figure of the Query builder's list as a column of an open screen (Columns > Any figure). Up to FIG_MAX keys, each one the reader's
# plan is shown in the Query builder (screener/catalog: offered and allowed); the value is the latest in the screener table, whatever day the list shows.
FIG_MAX = 8
FIG_BAND = "Your figures"
FIG_FORMAT = {"%": "pct", "x": "num2", "Cr": "cr", "Rs": "num2", "d": "num0", "n": "num0", "pts": "num1", "flag": "text"}


def fig_keys(raw: Optional[str], plan: str) -> List[str]:
    """The figure keys asked for (`fig=roe,pe`), in order, without repeats or unknown, retired or locked ones, at most FIG_MAX."""
    from ..screener.catalog import BY_KEY as FIG_BY_KEY, CATALOG, allowed as fig_allowed, offered as fig_offered
    known = {m.key for m in CATALOG}
    out: List[str] = []
    for k in (raw or "").split(","):
        k = k.strip()
        m = FIG_BY_KEY.get(k)
        if not k or k in out or k not in known or m is None or not fig_offered(plan, m.group) or not fig_allowed(plan, m.tier):
            continue
        out.append(k)
        if len(out) >= FIG_MAX:
            break
    return out


def fig_format(m) -> str:
    f = FIG_FORMAT.get(m.unit, "num1")
    return "num0" if f in ("num1", "num2") and m.digits == 0 else "num1" if f == "num2" and m.digits == 1 else f


def with_figures(body: dict, table, raw: Optional[str], plan: str) -> dict:
    """The answer with the figures asked for: a column each (band "Your figures", after the screen's own) and each row's value from the screener table."""
    keys = fig_keys(raw, plan)
    if not keys:
        return body
    from ..screener.catalog import BY_KEY as FIG_BY_KEY
    have = {c.get("key") for c in body.get("columns") or []}
    cols = [{"key": k, "label": FIG_BY_KEY[k].label, "format": fig_format(FIG_BY_KEY[k]), "align": "right", "band": FIG_BAND} for k in keys if k not in have]
    rows = []
    for r in body.get("rows") or []:
        r = dict(r)
        at = table.pos.get(r.get("symbol")) if table is not None else None
        for c in cols:
            k = c["key"]
            v = _num(table.cols[k][at]) if at is not None and k in table.cols else None
            r[k] = ("Yes" if v else "No") if c["format"] == "text" and v is not None else v
        rows.append(r)
    return {**body, "columns": list(body.get("columns") or []) + cols, "rows": rows, "figures": keys}


PRICE_SESSIONS = {"3M": 63, "6M": 126, "1Y": 252}
PRICES_MAX = 12


@router.get("/{pid}/prices")
async def prices_route(request: Request, pid: str):
    """Task #325 (developer file 25, section 5): the chart wall's prices in one call, for up to 12 companies of this screen, from the daily series the
    pattern job keeps (presets/candles.py), so a card never waits for a company report to be built ("Preparing this stock's report" kept 17 of 113
    cards on Loading). A company with no stored series comes back as null and the card says the chart is being prepared."""
    from . import candles as candles_mod
    await _resolve(request, pid)
    rng = request.query_params.get("range", "6M").upper()
    n = PRICE_SESSIONS.get(rng, 126)
    syms = [x.strip().upper() for x in (request.query_params.get("symbols") or "").split(",") if x.strip()][:PRICES_MAX]
    store = request.app.state.store
    out: Dict[str, Optional[dict]] = {}
    # Task #659, fault 5 (the team's check of 17 Dec 2026: 818 of 1,322 list companies showed "Chart is being prepared" while their own page had a chart):
    # the exchange candles the company page and the chart-pattern scans are drawn from come first, then the series the pattern job keeps.
    from .. import candles as exch
    try:
        chart = await exch.bulk(store, syms, 400) if syms else {}
    except Exception:
        log.warning("chart wall: exchange candles not read", exc_info=True)
        chart = {}
    for sym in syms:
        sr = chart.get(sym)
        if not sr or len(sr.get("t") or []) < 2:
            try:
                sr = await candles_mod.series(store, sym)
            except Exception:
                sr = None
        t = (sr or {}).get("t") or []
        if len(t) < 2:
            out[sym] = None
            continue
        k = max(0, len(t) - n)
        out[sym] = {f: list((sr.get(f) or [])[k:]) for f in ("t", "o", "h", "l", "c")}
    return _json({"range": rng, "series": out})


@router.get("/{pid}/history")
async def history_route(request: Request, pid: str):
    p, ctx, active = await _resolve(request, pid)
    if p.kind == "gainers":
        return _json({"id": p.id, "sessions": await history.gainer_sessions(request.app.state.store, p.tab, p.id.rsplit("-", 1)[-1])})
    store = request.app.state.store      # task #243 (pack P3, L7): every saved list with joined / left, and the trading days with no saved list
    hid, key = _stored_as(pid, p, active)
    sl = await savedlists.load(store, hid, key, prices=False)
    return _json({"id": p.id, "sessions": savedlists.sessions_view(sl, await history._bench(store, _date.today()))})


@router.get("/{pid}/left")
async def left_route(request: Request, pid: str):
    p, ctx, active = await _resolve(request, pid)
    store = request.app.state.store      # task #243 (pack P8, L9, L15): follows the date picked, only from saved lists
    hid, key = _stored_as(pid, p, active)
    sl = await savedlists.load(store, hid, key)
    if not sl.days:
        return _json({"id": p.id, "date": None, "left": [], "counts": {"on": 0, "upto": 0, "after": 0}})
    day = _as_on(request) or sl.days[-1]
    if day not in sl.days:
        raise fail(404, "no_history", "This screen has no stored list for that day.")
    mode = request.query_params.get("mode") or "on"
    if mode not in ("on", "upto", "after"):
        raise fail(422, "bad_mode", "mode must be on, upto or after.")
    reasons = await savedlists.reasons_for(store, hid, key)
    rows = savedlists.left_rows(sl, day, mode, reasons)
    for r in rows:
        r["sessions"] = r["lists_on"]       # the older name the page read
    counts = {m: len(savedlists.left_rows(sl, day, m)) for m in ("on", "upto", "after")}
    return _json({"id": p.id, "date": day.isoformat(), "first": sl.days[0].isoformat(), "mode": mode, "left": rows, "counts": counts})


async def _track_on(request: Request, ctx) -> None:
    """Task #621 (pack 01): the Track record and Changes answers exist while their switch is on (administrators see a switched-off part, as everywhere)."""
    from .. import p1_flags
    if not (await p1_flags.switched_on(request)).get("p1_track") and ctx.role != "admin":
        raise fail(404, "not_found", "Not found.")


@router.get("/{pid}/record")
async def record_route(request: Request, pid: str):
    """Task #621, pack 01: the screen's track record from its saved lists (presets/record.py): points, segments, the verdict's figures, each saved
    close's changes and today's members. ?scope=top10 cuts each saved list to its top 10, on a list that has one. Cached per close."""
    from . import record
    p, ctx, active = await _resolve(request, pid)
    await _track_on(request, ctx)
    if p.kind in ("gainers", "themes"):
        raise fail(409, "no_record", "This screen has no saved lists to keep a record of.")
    scope = request.query_params.get("scope") or "all"
    if scope not in ("all", "top10"):
        raise fail(422, "bad_scope", "scope must be all or top10.")
    if scope == "top10" and not p.top10:
        raise fail(409, "no_top10", "This list has no top 10.")
    store = request.app.state.store
    hid, key = _stored_as(pid, p, active)
    bench = await history._bench(store, _date.today())
    async with store.pool.acquire() as conn:
        last = await conn.fetchval("SELECT max(session) FROM screen_runs WHERE preset_id=$1 AND chips=$2", hid, key)
    if last is None:
        return _json({"id": p.id, "name": p.name, "scope": scope, "top10": bool(p.top10), "first": None, "latest": None, "bench_last": None, "points": [],
                      "segments": [], "summary": None, "changes": [], "members": [], "names": {}})
    bench_last = max((d for d in bench if d <= last.isoformat()), default="none")

    async def make():
        return {"id": p.id, "name": p.name, **record.build_record(await record.load(store, hid, key), bench, scope, bool(p.top10))}
    return _json(await record.cached(store, f"{hid}:{key}:{scope}:{last.isoformat()}:{bench_last}", make))


async def _list_alert(request: Request, pid: str):
    p, ctx, active = await _resolve(request, pid)
    await _track_on(request, ctx)
    if not ctx.user_id:
        raise fail(401, "sign_in", "Sign in to be told when this list changes.")
    return p, ctx, engine.chip_key(active)


async def _alert_state(conn, ctx, p, key) -> dict:
    from . import listalerts
    from .. import alertengine as eng
    from ..sector_alerts import groups_alerted
    on = bool(await conn.fetchval("SELECT EXISTS(SELECT 1 FROM screen_list_alerts WHERE user_id=$1 AND preset_id=$2 AND chips=$3)", ctx.user_id, p.id, key))
    used = int(await conn.fetchval("SELECT count(*) FROM alerts WHERE user_id = $1 AND status <> 'done'", ctx.user_id) or 0)
    used += groups_alerted(await conn.fetchval("SELECT prefs FROM user_state WHERE user_id = $1", ctx.user_id)) + await listalerts.count(conn, ctx.user_id)
    return {"id": p.id, "on": on, "used": used, "limit": eng.ALERT_LIMITS.get(ctx.plan, eng.ALERT_LIMITS["gold"])}


@router.get("/{pid}/alert")
async def list_alert_get(request: Request, pid: str):
    """Task #621, pack 01: whether the member is told when this list changes, and the plan's alert allowance in use."""
    p, ctx, key = await _list_alert(request, pid)
    async with request.app.state.store.pool.acquire() as conn:
        return _json(await _alert_state(conn, ctx, p, key))


@router.put("/{pid}/alert")
async def list_alert_on(request: Request, pid: str):
    """Turn "Tell me when this list changes" on: one alert of the plan's allowance."""
    from ..auth.routes import limit, secure_ctx
    await secure_ctx(request)
    p, ctx, key = await _list_alert(request, pid)
    await limit(request, "alertw", ctx.user_id, 60, 600)
    async with request.app.state.store.pool.acquire() as conn:
        st = await _alert_state(conn, ctx, p, key)
        if not st["on"]:
            if st["used"] >= st["limit"]:
                raise fail(403, "plan_limit", f"Your plan includes {st['limit']} alerts at a time. Remove one that has finished, or upgrade.")
            await conn.execute("INSERT INTO screen_list_alerts (user_id, preset_id, chips) VALUES ($1, $2, $3) ON CONFLICT DO NOTHING", ctx.user_id, p.id, key)
            st = await _alert_state(conn, ctx, p, key)
    return _json(st)


@router.delete("/{pid}/alert")
async def list_alert_off(request: Request, pid: str):
    from ..auth.routes import limit, secure_ctx
    await secure_ctx(request)
    p, ctx, key = await _list_alert(request, pid)
    await limit(request, "alertw", ctx.user_id, 60, 600)
    async with request.app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM screen_list_alerts WHERE user_id=$1 AND preset_id=$2 AND chips=$3", ctx.user_id, p.id, key)
        return _json(await _alert_state(conn, ctx, p, key))


@router.get("/{pid}/export")
async def export(request: Request, pid: str):
    p, ctx, active = await _resolve(request, pid)
    body = await _body(request, p, active)
    cols = body["columns"]
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Symbol"] + [c["label"] for c in cols])
    for r in low_base_last(body.get("exportRows") or [], cols):      # the file is in the page's order and numbering
        w.writerow([r["symbol"]] + ["" if r.get(c["key"]) is None else r[c["key"]] for c in cols])
    w.writerow([])
    w.writerow([DISCLAIMER + f" {p.name}, as of {body['asOf']}."])
    await service.log_usage(request.app.state.store, p.id, "export")
    return Response(content="﻿" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={**NO_STORE, "Content-Disposition": f'attachment; filename="finlit-{p.id}.csv"'})


@gainers_router.get("")
async def gainers_route(request: Request):
    """Top gainers of a window, for the latest close or any close of the last 2 months. Gold, like the screens (task #283: the Basic page is retired; an older
    ?page=basic gets the same list)."""
    page = "advanced"
    win = request.query_params.get("window", "day")
    if win not in history.WINDOWS:
        raise fail(422, "bad_window", "window must be day, week or month.")
    ctx = await current(request)
    if not _allowed(ctx, page):
        raise fail(403, "plan_required", "Top gainers are part of the Gold plan.", plan="gold")
    got = await history.gainers_for(request.app.state.store, page, win, _as_on(request))
    if got is None:
        raise fail(404, "no_history", "No Top gainers are stored for that day yet.")
    return _json(got)


# ------------------------------------------------------------------------------------------------ task #408: screens for a list of stocks
membership_router = APIRouter(prefix="/api/screener")
MEMBERSHIP_MAX = 300
GROUP_NAME = dict(GROUPS)


def _member_rows(cached: dict) -> List[dict]:
    return (cached or {}).get("exportRows") or (cached or {}).get("rows") or []


@membership_router.get("/membership")
async def membership(request: Request):
    """Task #408 (Watchlists, 03-data change 3): the Advanced screener screens each of these stocks is on today, from the same stored lists the screens
    serve (every company that passes, not only the ones shown): per symbol [{id, name, group, added_on, baseline, position, count}], the screens'
    asOf and how many screens there are. `added_on` is the first saved list of the stock's current run on the screen (savedlists.run_start), `baseline`
    true when that is the first list FinLit stored (the stock was on it from the start). Gold, like the screens."""
    ctx = await current(request)
    if not _gold(ctx):
        from ..auth.entitlements import part_of
        raise fail(403, "plan_required", f"Prebuilt screens are part of {part_of('gold')}.", plan="gold")
    syms: List[str] = []
    for s in (request.query_params.get("symbols") or "").split(","):
        s = s.strip().upper()
        if not s:
            continue
        if not SYMBOL.match(s):
            raise fail(422, "bad_symbol", "That is not a company symbol.")
        if s not in syms:
            syms.append(s)
    if len(syms) > MEMBERSHIP_MAX:
        raise fail(422, "too_many_symbols", f"Ask for at most {MEMBERSHIP_MAX} companies at a time.")
    store = request.app.state.store
    listed = [p for p in ALL if p.tab == "advanced" and p.status != "blocked"]
    out: Dict[str, List[dict]] = {s: [] for s in syms}
    as_of, found = None, []
    for p in listed:
        if p.kind in ("blocked", "quickview", "gainers") or p.status != "live" or not syms:
            continue
        ckey = engine.chip_key([c.id for c in p.chips if c.default])
        cached = await service.read_cached(store, p.id, ckey)
        if not cached:
            continue
        as_of = max(filter(None, [as_of, str(cached.get("asOf") or "")[:10] or None]), default=as_of)
        for i, r in enumerate(_member_rows(cached), 1):
            if r.get("symbol") in out:
                found.append((p, ckey, cached, r, i))
    spans: Dict[tuple, savedlists.SavedLists] = {}
    if found:      # the saved lists of just these screens and companies: two reads for the whole answer
        keys = list({(p.id, ck) for p, ck, *_ in found})
        async with store.pool.acquire() as conn:
            runs = await conn.fetch("SELECT preset_id, chips, session, n, registry FROM screen_runs WHERE preset_id = ANY($1::text[])", [k[0] for k in keys])
            snaps = await conn.fetch("SELECT preset_id, chips, session, symbol, close FROM screen_snapshots WHERE preset_id = ANY($1::text[]) AND symbol = ANY($2::text[])",
                                     [k[0] for k in keys], syms)
        for k in keys:
            spans[k] = savedlists.build([(r["session"], r["n"], r["registry"]) for r in runs if (r["preset_id"], r["chips"]) == k],
                                        [(s["session"], s["symbol"], s["close"]) for s in snaps if (s["preset_id"], s["chips"]) == k])
    for p, ck, cached, r, i in found:
        added, base = None, False
        sl = spans.get((p.id, ck))
        try:
            day = _date.fromisoformat(str(cached.get("asOf"))[:10])
        except ValueError:
            day = None
        if sl is not None and day is not None and day in sl.days:
            start, _n = savedlists.run_start(sl, r["symbol"], day)
            added, base = (start.isoformat() if start else None), bool(start and start == sl.days[0])
        out[r["symbol"]].append({"id": p.id, "name": p.name, "group": GROUP_NAME.get(p.group, p.group), "added_on": added, "baseline": base,
                                 "position": r.get("position") or r.get("rank") or i, "count": cached.get("count") or len(_member_rows(cached))})
    return _json({"symbols": out, "asOf": as_of, "screens": len(listed), "disclaimer": DISCLAIMER})
