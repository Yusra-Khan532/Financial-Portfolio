"""Screen history and Top gainers (task #64, screen-history-spec.md).

Every night, after the screens are built, each screen's list is written down: the session's list, the spells (when a company joined and when it left, and why, in words
without numbers) and, for each page, the Top gainers of Today, This week and This month. The page reads these stored rows; it never works them out. A stored day is
never edited: a run for a session is replaced only by the same night's own re-run."""
from __future__ import annotations

import hashlib
import json
import logging
from datetime import date, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import engine, footing

log = logging.getLogger("finlit.history")
WINDOWS = {"day": 1, "week": 5, "month": 21}
SHOW_DAYS = 62                  # about two months: what the page can reach
KEEP_DAYS = 400                 # what the database keeps (the page shows two months; the rest costs little and lets the picker reach further later)
GAINERS_MAX = 20
MIN_RISE = 0.1
SPLIT_DOWN, SPLIT_UP = -40.0, 60.0     # a one-session move beyond this is not trusted unless it is an adjusted split: that company's figures stop and are logged

# the reason a company left a screen, in the screen's own words; never a number. The first rule (in the screen's order) the company no longer meets decides.
REASONS: Tuple[Tuple[str, str], ...] = (
    ("market cap", "its market cap fell below the screen's size"), ("full year", "it no longer has a full year of prices"), ("1-year return", "its one-year run went past the screen's limit"),
    ("prism fundamental", "its Prism Fundamental score weakened"), ("technical", "its trend weakened"), ("trend", "its trend weakened"),
    ("quality", "its Quality score weakened"), ("growth", "its Growth score weakened"), ("profitab", "its Profitability score weakened"), ("balance", "its Balance sheet score weakened"),
    ("safety index", "its Safety index weakened"), ("valuation", "its Valuation score moved out of range"), ("52-week high", "it fell further below its 52-week high"),
    ("below the high", "it fell further below its 52-week high"), ("breakout", "its close above the range is no longer recent"), ("above its range", "its close above the range is no longer recent"), ("range top", "it moved away from the range top it closed above"), ("since then", "it moved away from its highest close since then"), ("9-day", "it moved away from its 9-day average"),
    ("20-day", "it moved away from its 20-day average"), ("rsi", "its momentum moved out of range"), ("uptrend", "its uptrend ended"), ("rating", "its rating changed"),
)
RULES_UPDATED = "screen rules updated"
GENERIC = "it no longer meets the screen's rules"


# Task #930: reasons stored before the two names changed (the page reaches back two months), read with today's names.
OLD_REASONS = {"its Prism score weakened": "its Prism Fundamental score weakened", "its Risk score weakened": "its Safety index weakened"}


def reason_now(stored: Optional[str]) -> Optional[str]:
    return OLD_REASONS.get(stored, stored) if stored else stored


def reason_words(label: str) -> str:
    low = label.lower()
    return next((w for k, w in REASONS if k in low), GENERIC)


def list_hash(symbols: Sequence[str]) -> str:
    return hashlib.sha256("|".join(symbols).encode()).hexdigest()[:16]


def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return None if not a or not b else round((b / a - 1.0) * 100.0, 2)


async def ensure_bench(store, settings, need_day: Optional[date] = None) -> bool:
    """NIFTY 500 levels in the saved index copy the site keeps (`idx:px:NIF500`). That copy is only made while a visitor looks at the index, so the night's job makes it when it is
    missing; without it the NIFTY 500 columns were blank on every row. True when the copy is there. Task #659: with `need_day` (the lists' day) a copy that
    does not reach that day yet is made again once, so the All-rounders read the Nifty 500's own close of the day when the index source has it."""
    from .. import indices
    had = False
    try:
        raw = await store.redis.get("idx:px:NIF500")
        had = bool(raw)
        if raw:
            if need_day is None:
                return True
            rows = bench_rows((indices.read_saved(raw) or {}).get("v") or {})
            if rows and rows[-1][0] >= need_day.isoformat():
                return True
    except Exception:
        return False
    if settings is None:
        return had
    try:
        from types import SimpleNamespace
        app = SimpleNamespace(state=SimpleNamespace(settings=settings))
        raw = await indices._fetch_levels(app, "NIF500")
        if raw is None:
            return had          # the copy there (older than the lists' day) stays in use
        await store.redis.set("idx:px:NIF500", indices.pack_saved(raw), ex=indices.KEEP)
        return True
    except Exception:
        log.warning("NIFTY 500 history could not be fetched for the screen history", exc_info=True)
        return had


async def baseline_session(store) -> Optional[date]:
    """The first session any screen was stored for (11 Nov 2026): the companies already on a list that day were not seen joining it, so they are marked as the start of the history."""
    async with store.pool.acquire() as conn:
        return await conn.fetchval("SELECT min(session) FROM screen_runs")


async def _bench(store, as_of: date) -> Dict[str, float]:
    """NIFTY 500 closes kept night by night in preset_meta('bench'), topped up from the saved index history when it is there."""
    from .. import indices
    try:
        async with store.pool.acquire() as conn:
            row = await conn.fetchval("SELECT value FROM preset_meta WHERE key = 'bench'")
        have: Dict[str, float] = (json.loads(row) if isinstance(row, str) else row) or {}
    except Exception:
        have = {}
    try:
        raw = await store.redis.get("idx:px:NIF500")
        # The provider's rows are not in date order (the index page sorts them too, indices.shape_levels): sort first, then keep the last 90 sessions. Taking the last 90
        # rows as sent kept the OLDEST closes, so no NIFTY 500 close reached the day a company joined and the NIFTY 500 change was blank on almost every row (task #64, C4).
        for r in bench_rows((indices.read_saved(raw)["v"] if raw else None) or {})[-90:]:
            have[r[0]] = r[1]
    except Exception:
        log.warning("NIFTY 500 history not read for the screen history", exc_info=True)
    cut = (as_of - timedelta(days=KEEP_DAYS)).isoformat()
    have = {d: c for d, c in have.items() if d >= cut}
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('bench', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value=$1::jsonb, updated_at=now()", json.dumps(have))
    except Exception:
        pass
    return have


def bench_rows(raw: Any) -> List[Tuple[str, float]]:
    """(day, close) of the saved NIFTY 500 history, oldest first, whatever order the provider sent; rows without a day or a close are left out."""
    rows = raw.get("rows") if isinstance(raw, dict) else raw
    out: Dict[str, float] = {}
    for r in rows or []:
        d, c = str((r or {}).get("quote_date") or "")[:10], (r or {}).get("close_price")
        try:
            if len(d) == 10 and c not in (None, "") and date.fromisoformat(d):
                out[d] = float(c)
        except (TypeError, ValueError):
            continue
    return sorted(out.items())


def _bench_at(bench: Dict[str, float], day: str) -> Optional[float]:
    """The closest close on or before the day (a holiday uses the last close)."""
    ds = [d for d in bench if d <= day]
    return bench[max(ds)] if ds else None


async def day_closes(store, symbols: Sequence[str], section: str = "price-6M") -> Dict[str, Dict[str, float]]:
    """The real closing price of each session, per company (date -> close), from the company's stored daily prices. This is the price "since added" starts from: the close of the
    day the company joined, not whatever the quote said when the nightly job happened to run (task 102)."""
    out: Dict[str, Dict[str, float]] = {}
    for sym in dict.fromkeys(symbols):
        try:
            hit = await store.get_section(sym, "consolidated", section)
            s = ((json.loads(hit[0]) if hit else None) or {}).get("series") or {}
            t, c = s.get("t") or [], s.get("c") or []
            if t and len(t) == len(c):
                out[sym] = {str(d)[:10]: float(v) for d, v in zip(t, c) if v is not None}
        except Exception:
            log.warning("daily closes not read for %s", sym, exc_info=True)
    return out


async def repair_closes(store) -> dict:
    """Makes every stored 'close when it joined' (and 'close when it left') the real close of that session. Spells written before this fix took the quote of the moment, so Since added
    was measured from the wrong price (most rows read 0.0% and a few a small wrong figure). Only what differs is rewritten."""
    cut = date.today() - timedelta(days=KEEP_DAYS)
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT id, symbol, added_on, close_added, left_on, close_left FROM screen_spells WHERE added_on >= $1", cut)
    if not rows:
        return {"closesRepaired": 0}
    closes = await day_closes(store, [r["symbol"] for r in rows])
    fixed = 0
    async with store.pool.acquire() as conn:
        for r in rows:
            byday = closes.get(r["symbol"]) or {}
            a = byday.get(_iso(r["added_on"]) or "")
            l = byday.get(_iso(r["left_on"]) or "") if r["left_on"] else None
            upd_a = a is not None and (r["close_added"] is None or abs(a / float(r["close_added"]) - 1) > 1e-4)
            upd_l = l is not None and (r["close_left"] is None or abs(l / float(r["close_left"]) - 1) > 1e-4)
            if upd_a or upd_l:
                await conn.execute("UPDATE screen_spells SET close_added = $1, close_left = $2 WHERE id = $3", a if upd_a else r["close_added"], l if upd_l else r["close_left"], r["id"])
                fixed += 1
    return {"closesRepaired": fixed}


async def undo_session(conn, preset_id: str, chips: str, session: date) -> None:
    """Task #659, point 1: a list built again for a close it was already saved for starts from where it stood before that close. Without this, the companies the
    first run wrote down as having left stayed "left", and came back as if they had joined that same day (28 Dec 2026: five lists saved with 0 companies, then
    built again). Same transaction as the new list: what is undone here is written again from it."""
    if not await conn.fetchval("SELECT EXISTS(SELECT 1 FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session=$3)", preset_id, chips, session):
        return
    if await conn.fetchval("SELECT EXISTS(SELECT 1 FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session>$3)", preset_id, chips, session):
        return      # an older close than the newest saved one: later lists already stand on it
    await conn.execute("DELETE FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND added_on=$3", preset_id, chips, session)
    await conn.execute("UPDATE screen_spells SET left_on=NULL, left_reason=NULL, close_left=NULL, sessions_on=NULL, registry_left=NULL WHERE preset_id=$1 AND chips=$2 AND left_on=$3",
                       preset_id, chips, session)


JOINED_COPY = "spells_joined"      # preset_meta: the rows join_split_spells changed or took out, as they were


async def join_split_spells(store) -> dict:
    """Task #659, point 1: the repair of what undo_session now prevents. A company written down as having left a list and joined it again on one and the same
    close never left it: the two entries become one, with the first day it joined. The rows as they were are kept in preset_meta before anything is changed, and
    nothing is changed unless that copy reads back whole. Runs in the nightly job; with nothing to join it is one query."""
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            pairs = await conn.fetch(
                "SELECT a.id AS a_id, b.id AS b_id FROM screen_spells a JOIN screen_spells b ON b.preset_id=a.preset_id AND b.chips=a.chips AND b.symbol=a.symbol "
                "AND b.added_on=a.left_on AND b.id<>a.id AND a.added_on<a.left_on "
                "WHERE EXISTS (SELECT 1 FROM screen_snapshots s WHERE s.preset_id=a.preset_id AND s.chips=a.chips AND s.session=a.left_on AND s.symbol=a.symbol) "
                "ORDER BY b.added_on DESC, a.id FOR UPDATE OF a, b")
            if not pairs:
                return {"spellsJoined": 0}
            ids = sorted({x for p in pairs for x in (p["a_id"], p["b_id"])})
            rows = [json.loads(x["r"]) for x in await conn.fetch("SELECT to_jsonb(s)::text AS r FROM screen_spells s WHERE id = ANY($1::bigint[]) ORDER BY id", ids)]
            await conn.execute("INSERT INTO preset_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value = preset_meta.value || $2::jsonb, updated_at = now()",
                               JOINED_COPY, json.dumps([{"at": date.today().isoformat(), "rows": rows}]))
            kept = await conn.fetchval("SELECT value->-1->'rows' FROM preset_meta WHERE key = $1", JOINED_COPY)
            if (json.loads(kept) if isinstance(kept, str) else kept) != rows:
                raise RuntimeError("the copy of the entries to join did not read back whole; nothing was changed")
            used, n = set(), 0
            for p in pairs:          # the newest pair first, so a chain of several closes folds into its first entry
                if p["a_id"] in used or p["b_id"] in used:
                    continue
                used.add(p["b_id"])
                await conn.execute(
                    "UPDATE screen_spells a SET left_on=b.left_on, left_reason=b.left_reason, close_left=b.close_left, registry_left=b.registry_left, sessions_on=CASE WHEN b.left_on IS NULL THEN NULL "
                    "ELSE (SELECT count(*) FROM screen_runs r WHERE r.preset_id=a.preset_id AND r.chips=a.chips AND r.session>=a.added_on AND r.session<b.left_on) END "
                    "FROM screen_spells b WHERE a.id=$1 AND b.id=$2", p["a_id"], p["b_id"])
                await conn.execute("DELETE FROM screen_spells WHERE id=$1", p["b_id"])
                n += 1
    log.warning("saved lists: %d companies written down as having left and joined again on one close are one entry again (the rows as they were: preset_meta %s)", n, JOINED_COPY)
    return {"spellsJoined": n}


def off_session_days(market: Any, saved: Sequence[date]) -> List[date]:
    """Task #394 (QA of 26 Nov 2026): the saved-list days that were not market sessions. A list was saved for 24 Nov 2026 (an NSE holiday) by
    the run before the lists were dated from the candles, and as the newest saved list it showed as "Latest · 24 Nov" beside a 23 Nov header.
    A day counts as off-session when it is after the list day, or between the oldest session the candles show and the list day without
    being one of those sessions. Nothing is judged when the candles did not give a list day."""
    day = getattr(market, "day", None)
    sessions = {date.fromisoformat(x) for x in (getattr(market, "sessions", None) or [])}
    if day is None or not sessions:
        return []
    first = min(sessions)
    return sorted(d for d in set(saved) if d > day or (first <= d <= day and d not in sessions))


async def drop_off_session_lists(store, market: Any) -> dict:
    """Remove the saved lists (and Top gainers) dated on a day that was not a market session (off_session_days), before tonight's lists are
    saved. A company's spell that began or ended on such a day is moved to the session before it, so Added, Left and Since added keep reading
    from real closes."""
    async with store.pool.acquire() as conn:
        saved = [r["session"] for r in await conn.fetch("SELECT DISTINCT session FROM screen_runs UNION SELECT DISTINCT session FROM gainers")]
        bad = off_session_days(market, saved)
        if not bad:
            return {"offSessionListsDropped": []}
        sessions = sorted(date.fromisoformat(x) for x in market.sessions)

        def before(d: date) -> date:
            earlier = [s for s in sessions if s < d]
            return earlier[-1] if earlier else d

        async with conn.transaction():
            for d in bad:
                to = before(d)
                await conn.execute("DELETE FROM screen_snapshots WHERE session = $1", d)
                await conn.execute("DELETE FROM screen_runs WHERE session = $1", d)
                await conn.execute("DELETE FROM gainers WHERE session = $1", d)
                await conn.execute("UPDATE screen_spells SET added_on = $2 WHERE added_on = $1", d, to)
                await conn.execute("UPDATE screen_spells SET left_on = GREATEST($2, added_on) WHERE left_on = $1", d, to)
    log.warning("ready-made lists: removed the lists saved for days that were not market sessions: %s", [d.isoformat() for d in bad])
    return {"offSessionListsDropped": [d.isoformat() for d in bad]}


async def record(store, fr, results: Sequence[Tuple[Any, List[str], dict]]) -> dict:
    """Write tonight's lists and spells for every screen (`results`: preset, active chips, the engine's answer). Returns counts for the job's summary."""
    sessions_done = spells_opened = spells_closed = 0
    table_price = {s: fr.get(i, "price") for i, s in enumerate(fr.symbols)}
    real = await day_closes(store, [r["symbol"] for _, _, b in results for r in (b.get("exportRows") or b.get("rows") or [])])
    market = getattr(fr, "market", None)

    def close_on(sym: str, day: date, row: Optional[dict] = None) -> Optional[float]:
        """The close saved with a list (task #394, developer file 37, F3 and F9): the row's own close of the list day (price_on, from the exchange
        candles the chart is drawn from) when the row carries one, even None (no trade that day: nothing is guessed); else the exchange candle of
        that day; else the stored daily prices of that day; else, for a company with no daily prices at all, the table's price as before."""
        if row is not None and "price_on" in row:
            return row["price_on"]
        dc = market.closes.get(sym) if market is not None else None
        if dc is not None:
            return dc.close if dc.day == day.isoformat() else None
        c = (real.get(sym) or {}).get(day.isoformat())
        return c if c else table_price.get(sym)

    for preset, active, body in results:
        rows = body.get("exportRows") or body.get("rows") or []
        if not rows and preset.kind in ("blocked", "quickview"):
            continue
        # the list's own day (a chart-pattern list is dated by the close its scan ran on, which can be before the frame's when that scan was held)
        session = _list_session(body, fr.as_of)
        price = {r["symbol"]: close_on(r["symbol"], session, r) for r in rows}
        ckey = engine.chip_key(active)
        syms = [r["symbol"] for r in rows]
        async with store.pool.acquire() as conn:
            async with conn.transaction():
                prev = await conn.fetchrow("SELECT session, registry FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session < $3 ORDER BY session DESC LIMIT 1", preset.id, ckey, session)
                await undo_session(conn, preset.id, ckey, session)
                await conn.execute("DELETE FROM screen_snapshots WHERE preset_id=$1 AND chips=$2 AND session=$3", preset.id, ckey, session)
                await conn.execute("DELETE FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session=$3", preset.id, ckey, session)
                await conn.execute("INSERT INTO screen_runs (preset_id, chips, session, registry, n, list_hash) VALUES ($1,$2,$3,$4,$5,$6)", preset.id, ckey, session, body.get("version") or 0, len(rows), list_hash(syms))
                await conn.executemany("INSERT INTO screen_snapshots (preset_id, chips, session, symbol, rank, close, row) VALUES ($1,$2,$3,$4,$5,$6,$7::jsonb)",
                                       [(preset.id, ckey, session, r["symbol"], int(r.get("rank") or r.get("position") or i), price.get(r["symbol"]), json.dumps(r, default=str)) for i, r in enumerate(rows, 1)])
                open_rows = await conn.fetch("SELECT id, symbol, added_on FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on IS NULL", preset.id, ckey)
                is_open = {r["symbol"]: r for r in open_rows}
                now = set(syms)
                new = [s for s in syms if s not in is_open]
                gone = [r for r in open_rows if r["symbol"] not in now]
                if new:
                    await conn.executemany("INSERT INTO screen_spells (preset_id, chips, symbol, added_on, close_added, registry_added) VALUES ($1,$2,$3,$4,$5,$6)",
                                           [(preset.id, ckey, s, session, price.get(s), body.get("version") or 0) for s in new])
                    spells_opened += len(new)
                if gone:
                    changed = prev is not None and int(prev["registry"]) != int(body.get("version") or 0)
                    why = await _reasons(fr, preset, active, [g["symbol"] for g in gone]) if not changed else {}
                    for g in gone:
                        n_on = await conn.fetchval("SELECT count(*) FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session >= $3 AND session < $4", preset.id, ckey, g["added_on"], session)
                        await conn.execute("UPDATE screen_spells SET left_on=$1, left_reason=$2, close_left=$3, sessions_on=$4, registry_left=$5 WHERE id=$6",
                                           session, RULES_UPDATED if changed else why.get(g["symbol"], GENERIC), close_on(g["symbol"], session), int(n_on or 0), body.get("version") or 0, g["id"])
                    spells_closed += len(gone)
        sessions_done += 1
    async with store.pool.acquire() as conn:
        cut = fr.as_of - timedelta(days=KEEP_DAYS)
        await conn.execute("DELETE FROM screen_snapshots WHERE session < $1", cut)
        await conn.execute("DELETE FROM screen_runs WHERE session < $1", cut)
        await conn.execute("DELETE FROM gainers WHERE session < $1", cut)
    if sessions_done:   # task #659 (fault 15): a list saved outside the nightly run (an on-demand run) is in the next menu, not after the kept copy's time runs out
        try:
            from .api import forget_menu
            forget_menu()
        except Exception:
            pass
    return {"historyScreens": sessions_done, "spellsOpened": spells_opened, "spellsClosed": spells_closed}


def _list_session(body: dict, default: date) -> date:
    try:
        return date.fromisoformat(str(body.get("asOf"))[:10]) if body.get("asOf") else default
    except ValueError:
        return default


async def _reasons(fr, preset, active, symbols: Sequence[str]) -> Dict[str, str]:
    """For each company that left: the first rule of the screen, in the screen's own order, that it no longer meets, in words."""
    out: Dict[str, str] = {}
    try:
        if preset.kind == "pattern":
            return {s: "the pattern ended" for s in symbols}
        if preset.kind == "themes":
            return {s: "its group is no longer in play" for s in symbols}
        cfg = engine.Config(preset, active)
        rules = engine.build_rules(fr, cfg)
        pos = fr.t.pos
        for s in symbols:
            i = pos.get(s)
            if i is None:
                out[s] = "it is no longer listed in the screener universe"
                continue
            miss = next((r for r in rules if not r.ok[i]), None)
            out[s] = reason_words(miss.label) if miss else "it dropped out of the ranked list"
    except Exception:
        log.warning("leave reasons not worked out for %s", preset.id, exc_info=True)
    return out


async def gainers(store, fr, bench: Dict[str, float]) -> dict:
    """Top gainers for the three windows at tonight's session, stored in `gainers` (one page since task #283: the Basic page, on the retired FinLit IQ, is gone)."""
    from .registry import ALL as PRESETS      # every screen, the Prism basics too
    session = fr.as_of
    price = {s: fr.get(i, "price") for i, s in enumerate(fr.symbols)}
    closes = getattr(getattr(fr, "market", None), "closes", None) or {}
    for sym, dc in closes.items():          # task #394 (F3): the close of the list day from the exchange candles, the price the lists show
        if dc.day == session.isoformat():
            price[sym] = dc.close
    order = {p.id: n for n, p in enumerate(PRESETS)}
    names = {p.id: p.name for p in PRESETS}
    stored = 0
    async with store.pool.acquire() as conn:
        for page in ("advanced",):
            ids = [p.id for p in PRESETS if p.tab == page and p.kind not in ("blocked", "quickview", "gainers")]
            days = [r["session"] for r in await conn.fetch("SELECT DISTINCT session FROM screen_runs WHERE preset_id = ANY($1::text[]) AND session < $2 ORDER BY session DESC LIMIT 21", ids, session)]
            base = await conn.fetchval("SELECT min(session) FROM screen_runs")
            days = [d for d in days if base is None or d > base]          # the baseline session's companies were already on a list: only companies that joined after it count
            for win, k in WINDOWS.items():
                take = days[:k]
                await conn.execute("DELETE FROM gainers WHERE page=$1 AND win=$2 AND session=$3", page, win, session)
                if not take:
                    continue
                spells = await conn.fetch("SELECT preset_id, chips, symbol, added_on, close_added, left_on FROM screen_spells WHERE preset_id = ANY($1::text[]) AND added_on = ANY($2::date[]) ORDER BY added_on, symbol", ids, take)
                first: Dict[str, dict] = {}
                for sp in sorted(spells, key=lambda r: (r["added_on"], order.get(r["preset_id"], 9999))):
                    sym = sp["symbol"]
                    if sym not in first:
                        first[sym] = {"sp": sp, "other": []}
                    elif names.get(sp["preset_id"]) not in [names.get(first[sym]["sp"]["preset_id"])] + first[sym]["other"]:
                        first[sym]["other"].append(names.get(sp["preset_id"]))
                rows = []
                seen = await conn.fetch("SELECT symbol, session, max(close) AS close FROM screen_snapshots WHERE symbol = ANY($1::text[]) AND session >= $2 AND session <= $3 AND close > 0 "
                                        "GROUP BY symbol, session", list(first), min(take), session) if first else []
                fixed, breaks = await footing.read(conn, [(x["symbol"], x["session"], x["close"]) for x in seen] + [(s, d["sp"]["added_on"], d["sp"]["close_added"]) for s, d in first.items()]
                                                   + [(s, session, price.get(s)) for s in first])
                for sym, d in first.items():
                    sp = d["sp"]
                    on = await conn.fetchval("SELECT count(*) FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND symbol=$3 AND left_on IS NULL", sp["preset_id"], sp["chips"], sym)
                    gone = await conn.fetchrow("SELECT left_on, close_left FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND symbol=$3 AND added_on=$4 AND left_on IS NOT NULL "
                                               "ORDER BY left_on DESC LIMIT 1", sp["preset_id"], sp["chips"], sym, sp["added_on"])
                    left = gone["left_on"] if gone else None
                    # Task #659 (the owner's decision of 18 Dec 2026): a company that has left its list counts only up to the close of the day it left, marked with
                    # that date; it no longer runs on with the price after it left. A company back on the list runs on as before.
                    stop = left if (not on and left is not None and left <= session) else None
                    c0 = fixed.get((sym, sp["added_on"]), sp["close_added"])          # task #659, points 3 and 4: every price on today's footing
                    c1 = (float(gone["close_left"]) if gone["close_left"] is not None else None) if stop else price.get(sym)
                    if stop and c1:
                        c1 = (await footing.read(conn, [(sym, stop, c1)]))[0].get((sym, stop), c1)
                    if footing.crossed(breaks, sym, sp["added_on"], stop or session):
                        continue        # an unchecked one-day fall lies between: no gain is worked out across it
                    since = _pct(c0, c1)
                    if since is None or since < MIN_RISE or since > SPLIT_UP * 10:
                        continue
                    best = max((fixed.get((sym, x["session"]), x["close"]) for x in seen if x["symbol"] == sym and sp["added_on"] < x["session"] <= (stop or session)), default=None)
                    i = fr.t.pos.get(sym)
                    b0, b1 = _bench_at(bench, sp["added_on"].isoformat()), _bench_at(bench, (stop or session).isoformat())
                    rows.append({"symbol": sym, "name": fr.t.name[i] if i is not None else sym, "joined": sp["added_on"].isoformat(), "screen": names.get(sp["preset_id"]), "screenId": sp["preset_id"],
                                 "others": d["other"], "closeJoined": round(c0, 2) if c0 else None, "since": since, "bench": _pct(b0, b1),
                                 "highest": _pct(c0, max(best, c1) if best else c1), "stillOn": bool(on), "leftOn": None if on else (left.isoformat() if left else None),
                                 "gainTo": stop.isoformat() if stop else session.isoformat(), "stopped": bool(stop),
                                 "sector": fr.t.sector_label[i] if i is not None else None, "market_cap": fr.get(i, "market_cap") if i is not None else None})
                rows.sort(key=lambda r: (-r["since"], r["symbol"]))
                rows = rows[:GAINERS_MAX]
                await conn.executemany("INSERT INTO gainers (page, win, session, rank, row) VALUES ($1,$2,$3,$4,$5::jsonb)", [(page, win, session, n, json.dumps(r, default=str)) for n, r in enumerate(rows, 1)])
                stored += len(rows)
    return {"gainersStored": stored}


# ---------------------------------------------------------------------------------------------------------------- reading
def _iso(d: Any) -> Optional[str]:
    return d.isoformat() if hasattr(d, "isoformat") else (str(d) if d else None)


async def sessions(store, preset_id: str, chips: str) -> List[dict]:
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT session, n, registry FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session >= CURRENT_DATE - $3::int ORDER BY session DESC", preset_id, chips, SHOW_DAYS)
    out, prev = [], None
    for r in reversed(rows):
        out.append({"date": _iso(r["session"]), "count": r["n"], "rulesUpdated": prev is not None and prev != r["registry"]})
        prev = r["registry"]
    return list(reversed(out))


async def gainer_sessions(store, page: str, win: str) -> List[dict]:
    """The closes Top gainers can be shown as of (the last 2 months, latest first), for the As on picker."""
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT session, count(*) AS n FROM gainers WHERE page=$1 AND win=$2 AND session >= CURRENT_DATE - $3::int GROUP BY session ORDER BY session DESC", page, win, SHOW_DAYS)
    return [{"date": _iso(r["session"]), "count": r["n"], "rulesUpdated": False} for r in rows]


async def enrich(store, preset_id: str, chips: str, rows: List[dict], latest: Dict[str, float], bench: Dict[str, float], session: date) -> None:
    """Added and Since added on every row (in place)."""
    if not rows:
        return
    base = await baseline_session(store)
    async with store.pool.acquire() as conn:
        sp = {r["symbol"]: r for r in await conn.fetch("SELECT symbol, added_on, close_added FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on IS NULL", preset_id, chips)}
    b1 = _bench_at(bench, session.isoformat())
    for r in rows:
        s = sp.get(r["symbol"])
        if not s:
            continue
        r["added_on"] = _iso(s["added_on"])
        if base is not None and s["added_on"] == base:
            r["added_baseline"] = True      # "11 Nov (start)": already on the list when FinLit began storing lists
        r["since_added_pct"] = _pct(s["close_added"], latest.get(r["symbol"]))
        r["bench_since_added_pct"] = _pct(_bench_at(bench, s["added_on"].isoformat()), b1)


async def snapshot(store, preset_id: str, chips: str, as_on: date) -> Optional[dict]:
    async with store.pool.acquire() as conn:
        run = await conn.fetchrow("SELECT session, n, registry FROM screen_runs WHERE preset_id=$1 AND chips=$2 AND session=$3", preset_id, chips, as_on)
        if not run:
            return None
        rows = await conn.fetch("SELECT symbol, rank, close, row FROM screen_snapshots WHERE preset_id=$1 AND chips=$2 AND session=$3 ORDER BY rank", preset_id, chips, as_on)
        left = {r["symbol"]: r["left_on"] for r in await conn.fetch("SELECT symbol, max(left_on) AS left_on FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on > $3 GROUP BY symbol", preset_id, chips, as_on)}
    out = []
    for r in rows:
        d = json.loads(r["row"]) if isinstance(r["row"], str) else dict(r["row"])
        d["_close"] = r["close"]
        if r["symbol"] in left:
            d["left_on"] = _iso(left[r["symbol"]])
        out.append(d)
    return {"session": _iso(run["session"]), "count": run["n"], "rows": out}


async def left_list(store, preset_id: str, chips: str) -> List[dict]:
    async with store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT symbol, added_on, left_on, left_reason, close_added, close_left, sessions_on FROM screen_spells WHERE preset_id=$1 AND chips=$2 AND left_on IS NOT NULL AND left_on >= CURRENT_DATE - $3::int ORDER BY left_on DESC, symbol", preset_id, chips, SHOW_DAYS)
    return [{"symbol": r["symbol"], "added_on": _iso(r["added_on"]), "left_on": _iso(r["left_on"]), "sessions": r["sessions_on"], "change_pct": _pct(r["close_added"], r["close_left"]), "reason": reason_now(r["left_reason"])} for r in rows]


async def gainers_for(store, page: str, win: str, as_on: Optional[date]) -> Optional[dict]:
    async with store.pool.acquire() as conn:
        day = as_on or await conn.fetchval("SELECT max(session) FROM gainers WHERE page=$1 AND win=$2", page, win)
        if day is None:
            return None
        rows = await conn.fetch("SELECT rank, row FROM gainers WHERE page=$1 AND win=$2 AND session=$3 ORDER BY rank", page, win, day)
        out = [dict(json.loads(r["row"]) if isinstance(r["row"], str) else r["row"], rank=r["rank"]) for r in rows]
        await highest_now(conn, out, day)
    if not rows and as_on is not None:
        return None
    return {"session": _iso(day), "rows": out}


async def highest_now(conn, rows: List[dict], day: date) -> None:
    """Task #659, point 4: Top gainers saved before a bonus or split was known held a "Highest since" from the old share (Sobhagya, 28 Dec 2026: +1,054.9%). For a
    company whose saved closes are not on today's footing the figure is worked out again from them, in place; every other row is as saved."""
    joined = {r["symbol"]: date.fromisoformat(r["joined"]) for r in rows if r.get("symbol") and r.get("joined")}
    if not joined:
        return
    seen = [(x["symbol"], x["session"], x["close"]) for x in await conn.fetch(
        "SELECT symbol, session, max(close) AS close FROM screen_snapshots WHERE symbol = ANY($1::text[]) AND session >= $2 AND session <= $3 AND close > 0 GROUP BY symbol, session",
        list(joined), min(joined.values()), day)]
    fixed, _ = await footing.read(conn, seen + [(r["symbol"], joined[r["symbol"]], r.get("closeJoined")) for r in rows if r.get("symbol") in joined])
    for r in rows:
        sym = r.get("symbol")
        if sym not in joined or not any(k[0] == sym for k in fixed):
            continue
        to = date.fromisoformat(r["gainTo"]) if r.get("gainTo") else day
        c0 = fixed.get((sym, joined[sym]), r.get("closeJoined"))
        best = max((fixed.get((s, d), c) for s, d, c in seen if s == sym and joined[sym] < d <= to), default=None)
        high = _pct(c0, best)
        r["highest"] = None if high is None else max(high, r["since"]) if isinstance(r.get("since"), (int, float)) else high
