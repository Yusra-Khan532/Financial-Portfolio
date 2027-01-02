"""Database and Redis side of the screens: building the nightly frame, storing the derived tables, the result cache (Postgres + Redis) and usage counts."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .. import jsonx
from .. import prism_screen
from ..looplag import off_loop
from ..prism_candles import expected_session
from ..screener.data import get_table
from . import derive, engine, freshfields, history as hist_mod, industry as ind_mod, listday, modellists, patterns as pat_mod, sectorread, theme_map, themes
from .registry import ALL, LOW_VOL_CUT, REGISTRY_VERSION, WORDS, Preset

log = logging.getLogger("finlit.presets")
REDIS_TTL = 36 * 3600
LOCK_TTL = 60
COMPUTE_TIMEOUT = 45
WAIT_S = 10


_NSE: Optional[Dict[str, str]] = None


def nse_industries() -> Dict[str, str]:
    """symbol -> NSE industry (58 names, one level each: the list Sector Pulse uses, finlit_technicals/data/nse_industries.json). A company not in it has no industry."""
    global _NSE
    if _NSE is None:
        path = Path(__file__).resolve().parents[2] / "finlit_technicals" / "data" / "nse_industries.json"
        raw = json.loads(path.read_text(encoding="utf-8")).get("stocks") or {}
        _NSE = {str(k).upper(): v[0] for k, v in raw.items() if v and v[0]}
    return _NSE


async def _record_labels(store, reading) -> Optional[Dict[str, Optional[str]]]:
    """symbol -> the weekly record's label in words, for the companies of the sector reading; None when the record has no rows yet (the sector
    build's labels then stay) or cannot be read. Read after the weekly run has committed: the record only ever holds whole runs."""
    if not reading or not reading.get("by"):
        return None
    try:
        from .. import peerlabels
        async with store.pool.acquire() as conn:
            if not await peerlabels.has_rows(conn):
                return None
            return await peerlabels.label_words(conn, list(reading["by"]))
    except Exception:
        log.warning("the weekly peer-label record was not read for the sector screens; the sector build's labels are used tonight", exc_info=True)
        return None


async def build_frame(store, persist: bool = False, now: Optional[datetime] = None) -> engine.Frame:
    now = now or datetime.now(timezone.utc)
    expected = expected_session(now)
    table = await get_table(store)
    # Task #394 (developer file 37, F3): the lists are dated by the last trading session in the exchange candles they are built on, never by the
    # weekday rule alone (24 Nov 2026, Guru Nanak Jayanti, an NSE holiday, was the date of every list); each company's close of that day comes with it
    market = await listday.load(store, table.symbols, expected)
    as_of = market.day or expected
    # task #659, faults 1 and 2 (17 Dec 2026): the price figures every list reads, from the candles of the list's day, never the report's older ones
    why_day: List[str] = [market.failed] if market.failed else []
    why_year: List[str] = []
    fresh = await _fresh_fields(store, table.symbols, as_of, persist, why_day)
    table = freshfields.overlay(table, fresh)
    prism = await asyncio.to_thread(prism_screen.cards, await store.prism_cards(None))
    async with store.pool.acquire() as conn:
        overrides = {r["symbol"]: r["industry"] for r in await conn.fetch("SELECT symbol, industry FROM industry_override")}
        cls_rows = await _classification_rows(conn)
        listed = {r["symbol"]: ("NSE" if r["nse_code"] else "BSE") for r in await conn.fetch("SELECT symbol, nse_code FROM companies WHERE nse_code <> '' OR bse_code <> ''")}
        hist_rows = [dict(r) for r in await conn.fetch(
            "SELECT as_of, industry, b50, b200, rs3, in_play FROM industry_breadth_daily WHERE as_of < $1 AND as_of IN "
            "(SELECT DISTINCT as_of FROM industry_breadth_daily WHERE as_of < $1 ORDER BY as_of DESC LIMIT $2)", as_of, themes.KEEP_SESSIONS)]
    history_days = await _rating_changes(store, prism, as_of)
    await _score_moves(store, prism, as_of)
    for sym, f in (await _recent_results(store, as_of, market.sessions)).items():
        prism.setdefault(sym, {}).update(f)
    for sym, sec, ind in cls_rows:      # task #659: NSE's sector and industry (the Low-risk leaders' financial companies, the All-rounders' Industry column)
        prism.setdefault(sym, {}).update(cls_sector=sec, cls_industry=ind)
    reading = await asyncio.to_thread(sectorread.load)          # task #243 (pack v4): the Sector reading, from the live Sector Pulse and Rotation release (the job runs on weekend nights)
    labels = await _record_labels(store, reading)
    await asyncio.to_thread(_apply_reading, prism, reading, labels)   # task #409: the peer label from the weekly record, as on every page
    # task #555 (pack v6, part B): the readings of Strong stocks in healthy sectors and the broad market line, from the exchange candles and the same sector reading
    # task #659: and every company with a Prism score, whatever its exchange: the All-rounders screens read the same candle readings (counts, averages,
    # value traded, daily range) for every rated company; the NSE-only rules of Strong stocks in healthy sectors are unchanged (sh_counted asks for NSE)
    nse_syms = [s for s in table.symbols if listed.get(s) == "NSE" or (prism.get(s) or {}).get("prism_status") in engine.SCORED]
    model = await _model_fields(store, nse_syms, as_of, (reading or {}).get("by") or {}, (reading or {}).get("date"), persist, why_year)
    for sym, f in model.items():
        prism.setdefault(sym, {}).update(f)
    # 11 Dec 2026 (website-wide stalls): the frame's Python work (every company's industry, themes, tags and derived scores) runs in a worker thread;
    # a list a visitor opens that has no saved copy used to build it on the website's one event loop, holding every page while it ran
    fr, clean, ev, pos = await asyncio.to_thread(_assemble, table, prism, as_of, overrides, listed, hist_rows, market, history_days, reading, model)
    fr.patterns = await pat_mod.load(store)          # the nightly chart-pattern run (None until the first one has been made)
    await set_index_return(store, fr)                # task #659: the Nifty 500's 6-month return on the list's day (None until its close is in)
    fr.setup_hist = await setup_history(store, fr)   # task #659: the Setups and Chart patterns lists of the 4 sessions before
    fr.fresh_note = freshfields.summary(fresh)
    on_day = {s for s, c in market.closes.items() if market.day is not None and c.day == as_of.isoformat()}
    fr.prices_failed = "; ".join(why_day) or thin("price figures", {s for s, f in (fresh or {}).items() if f.get("fresh_day") is not None or f.get("unadjusted")}, on_day)
    fr.year_failed = "; ".join(why_year) or thin("a year of daily prices", set(model), on_day & set(nse_syms))
    fr.trend_day = trend_day(fr.pz)                  # task #659, fault 8: the day of the trend scores the lists read (shown beside the price date when older)
    if persist and not fr.prices_failed:      # the nightly scores and the industries' breadth are never written from older prices
        await _persist(store, fr, clean, ev, pos)
    return fr


READ_SHARE = 0.5        # thin(): under half of the companies with a close of the list's day have their figures: the read failed, it is not the market


def thin(what: str, have: set, due: set) -> Optional[str]:
    """Task #659 (28 Dec 2026): why a read that ended without an error still cannot carry a list, or None. `due`: the companies with a close of the
    list's day; `have`: those the read gave figures for. Nothing is judged when no company has a close of that day."""
    got = len(due & have)
    return f"{what} read for only {got} of {len(due)} companies" if due and got < READ_SHARE * len(due) else None


def kept_text(last: dict) -> str:
    """The line on a list kept because the daily prices could not be read, with the close it is from (as Weekly base says it)."""
    d = date.fromisoformat(str(last["asOf"])[:10])
    return (f"Kept from the {d.day} {d.strftime('%b')} close: the daily prices this list reads could not be read at the last run. "
            "It is worked out again at the next run.")


NOT_READ_TEXT = "The daily prices this list reads could not be read just now, so it is not worked out. It is worked out again at the next run."


async def _fresh_fields(store, symbols: List[str], as_of: date, persist: bool, why: Optional[list] = None) -> Optional[Dict[str, dict]]:
    """Task #659 (faults 1, 2): symbol -> the price figures of the list's day (presets/freshfields.py). The nightly build (persist) works them out from the
    candles and keeps them (preset_meta 'fresh_fields'); a list built on demand reads the kept ones of the same day (it never reads three years of every
    company's candles on the website), else works them out again."""
    if not persist:
        try:
            kept = await read_kept(store, "fresh_fields")
            if isinstance(kept, dict) and kept.get("asOf") == as_of.isoformat() and kept.get("v") == FRESH_VERSION and isinstance(kept.get("by"), dict):
                return {s: {k: f.get(k) for k in freshfields.FIELDS} | {kk: f[kk] for kk in ("why", "unadjusted") if kk in f} for s, f in kept["by"].items()}
        except Exception:
            log.warning("the kept price figures of the list's day were not read; working them out again", exc_info=True)
    fresh = await freshfields.load(store, symbols, as_of, why)
    if persist and fresh is not None:
        try:      # only the figures that are there: a blank one is read back as blank
            await _keep(store, "fresh_fields", {"asOf": as_of.isoformat(), "v": FRESH_VERSION,
                                                "by": {s: {k: v for k, v in f.items() if v is not None} for s, f in fresh.items()}})
        except Exception:
            log.warning("the price figures of the list's day were not kept", exc_info=True)
    return fresh


FRESH_VERSION = 1


def _apply_reading(prism: Dict[str, dict], reading: Optional[dict], labels: Any) -> None:
    sectorread.apply_labels(reading, labels)
    sectorread.mark(prism, reading)


def _assemble(table, prism, as_of, overrides, listed, hist_rows, market, history_days, reading, model):
    """The frame from what build_frame read (runs in a worker thread)."""
    off_loop("presets frame")
    clean = ind_mod.derive(zip(table.symbols, table.industry), overrides)
    nse = nse_industries()
    industry = {s: nse[s] for s in table.symbols if s in nse}      # NSE industry, one level (task 64, fix 6); the site's own cleaned label is still stored in industry_clean
    tags = theme_map.tags_for(table.symbols, table.sector_label)      # found from the Sector LABEL (not the broad macro sector) and the research team's named lists, shown as a column
    pos = table.pos
    ev = themes.evaluate(table, themes.by_nse_industry(table, industry), themes.history_from_rows(hist_rows))      # grouped by the 58 NSE industries (fix 6)
    fr = engine.Frame(table, prism, as_of, tags, industry, ev, listed=listed)
    fr.market = market
    fr.history_days = history_days
    fr.sector_dates = {"sectors": (reading or {}).get("date"), "rotation": (reading or {}).get("rotationDate")}
    fr.market_line = modellists.market_line(model, as_of.isoformat())      # task #555: the broad market line (None when no counted stock has a 3-month return)
    return fr, clean, ev, pos


async def _model_fields(store, symbols: List[str], as_of: date, sector: Dict[str, dict], sectors_day: Optional[str], persist: bool,
                        why: Optional[list] = None) -> Dict[str, dict]:
    """Task #555: symbol -> the readings of presets/modellists.py. The nightly build (persist) works them out from the candles and keeps them (preset_meta
    'model_fields'); a list built on demand reads the kept ones when they are of the same close and sector reading, else works them out again."""
    if not persist:
        try:
            async with store.pool.acquire() as conn:
                v = await conn.fetchval("SELECT value FROM preset_meta WHERE key = 'model_fields'")
            kept = (json.loads(v) if isinstance(v, str) else v) if v is not None else None
            if (isinstance(kept, dict) and kept.get("asOf") == as_of.isoformat() and kept.get("sectors") == sectors_day and isinstance(kept.get("by"), dict)
                    and kept.get("v") == modellists.VERSION and kept.get("n") == len(set(symbols))):
                return kept["by"]
        except Exception:
            log.warning("the kept readings of Strong stocks in healthy sectors were not read; working them out again", exc_info=True)
    by = await modellists.load(store, symbols, as_of, sector, why)
    if persist and by:
        try:
            async with store.pool.acquire() as conn:
                await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('model_fields', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value=$1::jsonb, updated_at=now()",
                                   json.dumps({"asOf": as_of.isoformat(), "sectors": sectors_day, "by": by, "v": modellists.VERSION, "n": len(set(symbols))}))
        except Exception:
            log.warning("the readings of Strong stocks in healthy sectors were not kept", exc_info=True)
    return by


BANDS = ((80, 4), (65, 3), (50, 2), (35, 1))     # Strong, Healthy, Average, Weak; under 35 is Poor (0)


def band_of(score: float) -> int:
    """The band of the score as the page shows it, one decimal (task #659 fault 11, the #748 rule: 79.96 shows 80.0 and is Strong; 79.6 is Healthy)."""
    shown = round(float(score), 1)
    return next((b for lo, b in BANDS if shown >= lo), 0)


async def _rating_changes(store, prism: Dict[str, dict], as_of: date) -> int:
    """Puts prism_rise_30d (score change) and prism_band_up (1 or 0) on each company's Prism fields: today's score (the card's, else the newest daily row)
    against the earliest daily Prism history row of the last 30 days made by the SAME scoring version as the newest row (consolidated first). A company
    with no earlier row of that version keeps both blank. Returns how many days the history used spans (0 when none).
    Task #659, fault 3 (the team's check of 17 Dec 2026): the rows were compared whatever version made them, so a new version's rescoring read as an
    upgrade: 53 of the 82 companies on Rating upgrades had not risen (TAJGVK read +26.2 while it was 79.7 on 28 Nov and 79.7 now). The score-change
    figure (_score_moves) already compared one version only; both now do."""
    try:
        async with store.pool.acquire() as conn:
            rows = await conn.fetch(
                """WITH d AS (SELECT DISTINCT ON (symbol, day) symbol, day, final, model_version FROM prism_history WHERE final IS NOT NULL AND day >= $1::date - 30
                              ORDER BY symbol, day, (statement = 'consolidated') DESC),
                        b AS (SELECT DISTINCT ON (symbol) symbol, day, final, model_version FROM d ORDER BY symbol, day DESC),
                        a AS (SELECT DISTINCT ON (d.symbol) d.symbol, d.day, d.final FROM d JOIN b ON b.symbol = d.symbol AND d.model_version IS NOT DISTINCT FROM b.model_version
                              ORDER BY d.symbol, d.day ASC)
                   SELECT a.symbol, a.final AS f0, b.final AS f1, (b.day - a.day) AS span FROM a JOIN b USING (symbol) WHERE b.day > a.day""", as_of)
    except Exception:
        log.warning("prism history not read: the rating-change fields stay blank", exc_info=True)
        return 0
    span, rises = 0, []
    for r in rows:
        z = prism.get(r["symbol"])
        if z is None:
            continue
        now = z.get("prism_final") if isinstance(z.get("prism_final"), (int, float)) else r["f1"]
        z.update(rise_fields(now, r["f0"]))
        rises.append(z["prism_rise_30d"])
        span = max(span, int(r["span"]))
    # a list of 0 can be told from a history that did not move (1 Jan 2027: 0 on 28 to 31 December, and nothing on file said which)
    log.info("rating changes: %d companies compared over up to %d days, %d with another score, largest rise %s", len(rises), span, sum(1 for x in rises if x), max(rises, default=None))
    return span


def rise_fields(now: Optional[float], before: Optional[float]) -> Dict[str, object]:
    """Task #659 (fault 3): the Rating upgrades fields of one company from two scores of the same scoring version; {} when either is missing."""
    if now is None or before is None:
        return {}
    return {"prism_rise_30d": round(float(now) - float(before), 1), "prism_band_up": 1 if band_of(float(now)) > band_of(float(before)) else 0}


# ---- task #243 (pack R5): the score-history screens. Each company's score today against its earliest score on file in the last MOVE_DAYS days, of the SAME scoring
# model (a new model can move many scores at once; pack R5 "Model changes"). Change = today's score - the score before, on every row.
MOVE_DAYS = 30
BAND_NAMES = {4: "Strong", 3: "Healthy", 2: "Average", 1: "Weak", 0: "Poor"}           # Prism ratings (BANDS above)
# Task #283: FinLit Prism is the only company score; the retired score's moves (the Basic tab's upgrade and downgrade screens) are no longer worked out.


def move_fields(prefix: str, now: Optional[float], before: Optional[float], day, band, names) -> Dict[str, object]:
    """The before / change fields of one company. None when either score is missing: the company then fails the screen's rule, it is never guessed."""
    if now is None or before is None or now != now or before != before:
        return {}
    b0, b1 = band(float(before)), band(float(now))
    return {f"{prefix}_before": round(float(before), 1), f"{prefix}_before_{'rating' if prefix == 'prism' else 'band'}": names[b0],
            f"{prefix}_before_day": day.isoformat() if hasattr(day, "isoformat") else str(day), f"{prefix}_change": round(round(float(now), 1) - round(float(before), 1), 1),     # the change of the two scores as shown (#748 rule)
            f"{prefix}_band_up": 1.0 if b1 > b0 else 0.0, f"{prefix}_band_down": 1.0 if b1 < b0 else 0.0}


async def _score_moves(store, prism: Dict[str, dict], as_of: date) -> None:
    """Prism: today's score is the card's; the score before is the earliest daily row of the same model_version as the newest row, looking back MOVE_DAYS days."""
    try:
        async with store.pool.acquire() as conn:
            prows = await conn.fetch(
                """WITH d AS (SELECT DISTINCT ON (symbol, day) symbol, day, final, model_version FROM prism_history WHERE final IS NOT NULL AND day >= $1::date - $2::int
                              ORDER BY symbol, day, (statement = 'consolidated') DESC),
                        b AS (SELECT DISTINCT ON (symbol) symbol, day, model_version FROM d ORDER BY symbol, day DESC),
                        a AS (SELECT DISTINCT ON (d.symbol) d.symbol, d.day, d.final FROM d JOIN b ON b.symbol = d.symbol AND d.model_version IS NOT DISTINCT FROM b.model_version
                              ORDER BY d.symbol, d.day ASC)
                   SELECT a.symbol, a.day, a.final FROM a JOIN b USING (symbol) WHERE b.day > a.day""", as_of, MOVE_DAYS)
    except Exception:
        log.warning("the Prism history was not read: the before / change fields stay blank", exc_info=True)
        return
    for r in prows:
        z = prism.get(r["symbol"])
        if z is not None:
            z.update(move_fields("prism", z.get("prism_final"), r["final"], r["day"], band_of, BAND_NAMES))


# ---- task #243 (pack v4): the results screens read the Latest results page (finlit/results.py): the companies that declared, with numbers, in the RESULTS_DAYS days
# up to the list's date, with that page's verdict (Strong, Good, In line, Weak, Poor, Loss).
RESULTS_DAYS = 7
VERDICT_RANK = {"Strong": 5, "Good": 4, "In line": 3, "Weak": 2, "Poor": 1, "Loss": 0}


def fresh2_from(as_of: date, sessions: Optional[List[str]] = None) -> date:
    """Task #659 (RULE-CHANGES 2): "results in the last 2 sessions" = declared on or after the session before the list's day (so a declaration after
    that session's close, or on the holiday between, counts). The market's sessions (newest first) come from the candles; without them, the weekday before."""
    before = sorted({x[:10] for x in (sessions or []) if x[:10] < as_of.isoformat()}, reverse=True)
    if before:
        return date.fromisoformat(before[0])
    d = as_of - timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def results_fields(rows: List[dict], as_of: date, days: int = RESULTS_DAYS, sessions: Optional[List[str]] = None) -> Dict[str, Dict[str, object]]:
    """symbol -> res_* fields for the companies that declared from as_of - days to as_of with numbers loaded. A company with no verdict keeps res_rank blank.
    res_fresh2 (task #659): 1 when declared in the last 2 sessions (fresh2_from), else 0."""
    lo = as_of.toordinal() - days
    lo2 = fresh2_from(as_of, sessions).isoformat()
    out: Dict[str, Dict[str, object]] = {}
    for r in rows:
        try:
            d = date.fromisoformat(str(r.get("date"))[:10])
        except ValueError:
            continue
        if not r.get("hasNumbers") or not (lo <= d.toordinal() <= as_of.toordinal()):
            continue
        prev = out.get(r["symbol"])
        if prev is not None and str(prev["res_declared"]) >= d.isoformat():
            continue
        v = r.get("verdict")
        out[r["symbol"]] = {"res_fresh": 1.0, "res_fresh2": 1.0 if d.isoformat() >= lo2 else 0.0, "res_declared": d.isoformat(), "res_declared_n": float(d.toordinal()),
                            "res_verdict": v, "res_rank": VERDICT_RANK.get(v or ""), "res_sales_yoy": r.get("revenueYoY"), "res_profit_yoy": r.get("profitYoY"),
                            "res_npm_change": r.get("npmChange")}
    return out


def verdict_fields(by_quarter: List[List[dict]], as_of: date) -> Dict[str, Dict[str, object]]:
    """Task #659 (RULE-CHANGES, the result verdict): symbol -> the Results page's own verdict of the company's latest quarter, as that page shows it
    (finlit/result_verdicts.add_verdicts put `verdict` on every row with figures): `verdict`, `verdict_rank` (Strong 5 ... Poor 1, Loss 0) and
    `verdict_declared_n`. `by_quarter`: the Latest results rows of each quarter, newest quarter first. The newest quarter whose results the company declared
    (on or before the list's day) with figures decides; with no such row the company has no verdict (and fails a rule that reads it)."""
    out: Dict[str, Dict[str, object]] = {}
    day = as_of.isoformat()
    for rows in by_quarter:
        for r in rows:
            sym = r.get("symbol")
            if not sym or sym in out or not r.get("hasNumbers") or str(r.get("date") or "")[:10] > day:
                continue
            try:
                d = date.fromisoformat(str(r.get("date"))[:10])
            except ValueError:
                continue
            v = r.get("verdict")
            out[sym] = {"verdict": v, "verdict_rank": VERDICT_RANK.get(v or ""), "verdict_declared_n": float(d.toordinal())}
    return out


async def _recent_results(store, as_of: date, sessions: Optional[List[str]] = None) -> Dict[str, Dict[str, object]]:
    try:
        from .. import results as res_mod
        decls = await res_mod.get_declarations(store)
        keys = [q["key"] for q in res_mod.list_quarters(decls, as_of) if q["declared"] > 0][:2]      # a season can close one quarter while the next starts
        by_quarter: List[List[dict]] = [(await res_mod.get_entry(store, k)).rows for k in keys]
        out = results_fields([r for rows in by_quarter for r in rows], as_of, sessions=sessions)
        for sym, f in verdict_fields(by_quarter, as_of).items():
            out.setdefault(sym, {}).update(f)
        return out
    except Exception:
        log.warning("latest results not read: the results screens stay empty tonight", exc_info=True)
        return {}


async def _classification_rows(conn) -> List[tuple]:
    """(symbol, NSE sector, NSE industry) of every classified company; [] when the table cannot be read (the rules that need it then fail)."""
    try:
        return [(r["symbol"], r["sector"] or None, r["industry"] or None) for r in await conn.fetch("SELECT symbol, sector, industry FROM company_classification")]
    except Exception:
        log.warning("NSE classification not read for the screens", exc_info=True)
        return []


# ---- task #659: the Nifty 500's 6-month return and the Setups and Chart patterns lists of the last sessions
def index_return_6m(closes: Dict[str, float], day: date) -> Optional[float]:
    """The 6-month price return of an index on `day`, worked out as the site works out ret_6m (finlit/analytics/returns.py): the close of that day against
    the last close on or before the same date six calendar months earlier, which must lie within a week of it. None when the day's own close is not in,
    or there is no close near enough six months back (never an older close, never a guess)."""
    from ..analytics.returns import _months_back
    end = closes.get(day.isoformat())
    if not end:
        return None
    target = _months_back(day, 6).isoformat()
    before = [d for d in closes if d <= target]
    if not before:
        return None
    start_day = max(before)
    start = closes[start_day]
    if not start or (date.fromisoformat(target) - date.fromisoformat(start_day)).days > 7:
        return None
    return round((end / start - 1.0) * 100.0, 2)


async def nifty500_closes(store) -> Dict[str, float]:
    """{ISO day: close} of the Nifty 500 from the index store the site keeps (the saved index copy, and the closes the screens' history keeps night by night)."""
    out: Dict[str, float] = {}
    try:
        async with store.pool.acquire() as conn:
            v = await conn.fetchval("SELECT value FROM preset_meta WHERE key = 'bench'")
        kept = (json.loads(v) if isinstance(v, str) else v) or {}
        out.update({str(k)[:10]: float(c) for k, c in kept.items() if c})
    except Exception:
        log.warning("the kept Nifty 500 closes were not read", exc_info=True)
    out.update(await pat_mod._bench_map(store, "NIF500") or {})
    return out


TREND_SHARE = 0.9       # task #659, fault 7: the trend scores count as of a day once nine in ten rated companies have a bar of that day


def trend_day(pz) -> Optional[str]:
    """Task #659, fault 8: the newest day at least TREND_SHARE of the scored companies' trend scores (prism_tech_at, the technical bar date) have
    reached, or None when no company has one. 17 Dec 2026: the lists said 17 Dec while 269 of 271 trend scores were of 16 Dec."""
    days = sorted((str(z.get("prism_tech_at"))[:10] for z in pz if z.get("prism_tech_at") and z.get("prism_status") in engine.SCORED), reverse=True)
    if not days:
        return None
    need = TREND_SHARE * len(days)
    for i, d in enumerate(days):
        if i + 1 >= need:
            return d
    return days[-1]


async def set_index_return(store, fr) -> None:
    """The Nifty 500's 6-month return for the All-rounders on the list's day. Task #659, fault 8 (the team's check of 17 Dec 2026): when the index's
    own close of that day is not out yet (17 Dec: still not at 23:37 IST), the return to its close of the session before is used, dated, and the list
    says so (`nifty500Late`), instead of keeping the whole list on the day before. The presets job builds again once the index's close is in."""
    closes = await nifty500_closes(store)
    fr.nifty500_6m = index_return_6m(closes, fr.as_of)
    fr.nifty500_day = fr.as_of.isoformat() if fr.nifty500_6m is not None else None
    fr.nifty500_late = False
    if fr.nifty500_6m is None:
        prev = [d for d in (getattr(fr.market, "sessions", None) or []) if d < fr.as_of.isoformat()]
        day = max(prev) if prev else None
        if day and closes.get(day):
            v = index_return_6m(closes, date.fromisoformat(day))
            if v is not None:
                fr.nifty500_6m, fr.nifty500_day, fr.nifty500_late = v, day, True


SETUP_GROUP_IDS = ("setups", "chart-patterns")
SETUP_SESSIONS_BEFORE = 4       # SPEC-all-rounders 3: today and the 4 sessions before it


def stored_setup_member(pid: str, registry: int, row: dict) -> bool:
    """A company on a Setups or Chart patterns list saved for an earlier session. A Tight range or Big reversal list saved under the rules before task
    #659 is read under the new ones (RULE-CHANGES 9, 10) from the figures saved with the row: the long-term view (+20 or more is an uptrend) and, for Big
    reversal, the fallback of RULE-CHANGES (the % below the high before the move from today's % below it and the day's move). A missing figure fails."""
    if registry >= REGISTRY_VERSION:
        return True

    def num(k):
        try:
            v = float(row.get(k))
        except (TypeError, ValueError):
            return None
        return v if v == v else None
    if pid == "pattern-tight_range":
        lt = num("prism_lt_score")
        return lt is not None and lt >= 20
    if pid == "pattern-big_reversal":
        pfh, move = num("pct_from_high"), num("pf2")
        return pfh is not None and move is not None and move > -100 and below_high_before_move(pfh, move) >= 15
    return True


def below_high_before_move(pct_from_high: float, day_move: float) -> float:
    """RULE-CHANGES (Big reversal, fallback): % below the 52-week high on the close before the big day, from today's figures."""
    return (1 - (1 - pct_from_high / 100) / (1 + day_move / 100)) * 100


async def setup_history(store, fr) -> Dict[str, set]:
    """symbol -> the Setups and Chart patterns lists it was on in the SETUP_SESSIONS_BEFORE sessions before the list's day, from the stored daily lists
    (screen_snapshots). The sessions are the market's own (the candles); with none known, the saved sessions. {} when nothing can be read."""
    ids = [p.id for p in ALL if p.group in SETUP_GROUP_IDS]
    day = fr.as_of.isoformat()
    sessions = sorted({x[:10] for x in (getattr(getattr(fr, "market", None), "sessions", None) or []) if x[:10] < day}, reverse=True)[:SETUP_SESSIONS_BEFORE]
    out: Dict[str, set] = {}
    try:
        async with store.pool.acquire() as conn:
            if not sessions:
                sessions = [r["session"].isoformat() for r in await conn.fetch(
                    "SELECT DISTINCT session FROM screen_runs WHERE session < $1 ORDER BY session DESC LIMIT $2", fr.as_of, SETUP_SESSIONS_BEFORE)]
            if not sessions:
                return {}
            rows = await conn.fetch(
                "SELECT s.preset_id, s.symbol, s.row, r.registry FROM screen_snapshots s JOIN screen_runs r ON r.preset_id = s.preset_id AND r.chips = s.chips "
                "AND r.session = s.session WHERE s.preset_id = ANY($1::text[]) AND s.chips = $2 AND s.session = ANY($3::date[])",
                ids, engine.NO_CHIPS, [date.fromisoformat(x) for x in sessions])
    except Exception:
        log.warning("the saved Setups and Chart patterns lists were not read: the All-rounders read today's lists alone", exc_info=True)
        return {}
    for r in rows:
        row = r["row"]
        row = json.loads(row) if isinstance(row, str) else (row or {})
        if stored_setup_member(r["preset_id"], int(r["registry"] or 0), row):
            out.setdefault(r["symbol"], set()).add(r["preset_id"])
    return out


async def _persist(store, fr, clean, ev, pos) -> None:
    as_of = fr.as_of
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.executemany("INSERT INTO industry_clean (symbol, raw, clean, rule, updated_at) VALUES ($1,$2,$3,$4,now()) ON CONFLICT (symbol) DO UPDATE SET raw=$2, clean=$3, rule=$4, updated_at=now()",
                                   [(s, v[0], v[1], v[2]) for s, v in clean.items()])
            syms = sorted(set(fr.momentum) | set(fr.growth))
            await conn.executemany("INSERT INTO preset_scores (symbol, as_of, momentum_score, growth_score, updated_at) VALUES ($1,$2,$3,$4,now()) "
                                   "ON CONFLICT (symbol) DO UPDATE SET as_of=$2, momentum_score=$3, growth_score=$4, updated_at=now()",
                                   [(s, as_of, fr.momentum.get(s), fr.growth.get(s)) for s in syms])
            await conn.execute("DELETE FROM preset_scores WHERE as_of < $1", as_of)
            await conn.execute("DELETE FROM industry_breadth_daily WHERE as_of = $1", as_of)
            await conn.executemany("INSERT INTO industry_breadth_daily (as_of, industry, members, b50, b200, r3, nh, rs3, in_play, state) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)",
                                   themes.stored_rows(as_of, ev))
            await conn.execute("DELETE FROM industry_breadth_daily WHERE as_of NOT IN (SELECT DISTINCT as_of FROM industry_breadth_daily ORDER BY as_of DESC LIMIT $1)", themes.KEEP_SESSIONS)
            await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('caps', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value=$1::jsonb, updated_at=now()",
                               json.dumps({"as_of": as_of.isoformat(), "caps": fr.caps}))


# ------------------------------------------------------------------------------------------------------------------------------ cache
def _rkey(pid: str, ckey: str) -> str:
    return f"presets:v{REGISTRY_VERSION}:{pid}:{ckey}"


async def store_result(store, preset: Preset, body: dict) -> None:
    ckey = engine.chip_key(body["chips"])
    raw = jsonx.dumps(body, default=str)
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO preset_results (preset_id, chips, registry, as_of, body, computed_at) VALUES ($1,$2,$3,$4,$5::jsonb,now()) "
                           "ON CONFLICT (preset_id, chips, registry) DO UPDATE SET as_of=$4, body=$5::jsonb, computed_at=now()",
                           preset.id, ckey, REGISTRY_VERSION, date.fromisoformat(body["asOf"]), raw.decode())
    try:
        await store.redis.set(_rkey(preset.id, ckey), raw, ex=REDIS_TTL)
    except Exception:
        log.warning("preset result not cached in Redis")


async def read_cached(store, pid: str, ckey: str) -> Optional[dict]:
    try:
        hit = await store.redis.get(_rkey(pid, ckey))
        if hit:
            return jsonx.loads(hit)
    except Exception:
        pass
    async with store.pool.acquire() as conn:
        v = await conn.fetchval("SELECT body FROM preset_results WHERE preset_id=$1 AND chips=$2 AND registry=$3", pid, ckey, REGISTRY_VERSION)
    if v is None:
        return None
    body = json.loads(v) if isinstance(v, str) else v
    try:
        await store.redis.set(_rkey(pid, ckey), jsonx.dumps(body), ex=REDIS_TTL)
    except Exception:
        pass
    return body


def same_snapshot(body: dict, snapshot: str) -> bool:
    """A saved list answers only when it was built from the table the universe is serving now; an older one is rebuilt first (a list saved before this stamp existed counts as the same)."""
    have = body.get("snapshot")
    return have is None or have == snapshot


# 11 Dec 2026 (website-wide stalls): a list with no saved copy (Redis lost it, or a new chip set) is worked out on demand. Each such list used to build
# its own frame (every company, half a second to seconds of Python) on the website's event loop; a cold check of the screens (/api/screener/selfcheck)
# built it once per screen, 13 s of held loop on a fast machine. Now the frame is built once and shared for FRAME_REUSE_S by every list worked out
# meanwhile (the nightly job does the same: one frame for every screen), and the lists themselves are worked out in a worker thread, one at a time.
FRAME_REUSE_S = 120
_frame: Dict[str, Any] = {"at": 0.0, "fr": None, "flight": None, "db": None}
_run_lock = __import__("threading").Lock()


async def shared_frame(store) -> engine.Frame:
    """The frame for on-demand lists: reused for FRAME_REUSE_S, and built by one caller at a time (the others wait for that build)."""
    import time as _time
    tag = id(getattr(store, "pool", store))
    if _frame["fr"] is not None and _frame["db"] == tag and _time.monotonic() - _frame["at"] < FRAME_REUSE_S:
        return _frame["fr"]
    flight = _frame["flight"]
    if flight is None or flight.done() or _frame.get("flight_db") != tag:
        async def build() -> engine.Frame:
            fr = await build_frame(store)
            _frame.update(at=_time.monotonic(), fr=fr, db=tag)
            return fr
        flight = asyncio.ensure_future(build())
        _frame.update(flight=flight, flight_db=tag)
    return await asyncio.shield(flight)


def reset_frame() -> None:
    _frame.update(at=0.0, fr=None, flight=None, db=None)


def run_off_loop(fr: engine.Frame, preset: Preset, active: List[str]) -> dict:
    """engine.run in a worker thread; one at a time, because the frame is shared and engine.run fills its caches (ensure_setups)."""
    off_loop("presets engine.run")
    with _run_lock:
        return engine.run(fr, preset, active)


async def get_result(store, preset: Preset, active: List[str]) -> Optional[dict]:
    """The cached answer; on a miss compute it once (a Redis lock keeps concurrent first requests to one computation, bounded by COMPUTE_TIMEOUT).
    None when another worker is computing and did not finish within WAIT_S (the API answers 503 'computing')."""
    ckey = engine.chip_key(active)
    body = await read_cached(store, preset.id, ckey)
    if body is not None:
        return body           # the list built after the close and written to the screen history: served as stored, so the card count, the rows and Added always agree
    lock = f"presets:lock:{preset.id}:{ckey}"
    got = False
    try:
        got = bool(await store.redis.set(lock, "1", nx=True, ex=LOCK_TTL))
    except Exception:
        got = True
    if got:
        try:
            fr = await asyncio.wait_for(shared_frame(store), COMPUTE_TIMEOUT)
            body = await asyncio.to_thread(run_off_loop, fr, preset, active or [engine.NO_CHIPS])
            missing = engine.prices_missing(fr, preset)
            if missing:         # task #659 (28 Dec 2026): answered with the reason, never saved and never written to the history as an empty list
                log.error("%s: not saved, its daily prices were not read: %s", preset.id, missing)
                reset_frame()       # the next request reads them again
                return {**body, "count": 0, "shown": 0, "rows": [], "exportRows": [], "closestMisses": [], "waiting": NOT_READ_TEXT, "emptyText": NOT_READ_TEXT}
            await store_result(store, preset, body)
            # A list built here (no saved one: a new chip set, or the rules changed with a release) is written to the screen history too, so every company it serves has
            # its "Added" day; before, such a list was served without them until the next night (task #64, C3). Its own guard: the history never stops the list.
            try:
                await hist_mod.record(store, fr, [(preset, active or [engine.NO_CHIPS], body)])
            except Exception:
                log.exception("screen history not written for the on-demand list %s", preset.id)
            return body
        finally:
            try:
                await store.redis.delete(lock)
            except Exception:
                pass
    for _ in range(WAIT_S * 2):
        await asyncio.sleep(0.5)
        body = await read_cached(store, preset.id, ckey)
        if body is not None:
            return body
    return None


def nightly_combos(p: Preset) -> List[List[str]]:
    """Chip sets computed every night: the defaults and each single chip on its own (the rest are computed on first use and cached)."""
    base = [c.id for c in p.chips if c.default]
    out = [base]
    for c in p.chips:
        one = sorted(set(base) | {c.id}) if not c.default else [x for x in base if x != c.id]
        if one not in out:
            out.append(one)
    from .registry import SIZE_IDS      # task #659: all four sizes of the merged Uptrend on both views (the old All caps list) is kept every night too
    if set(SIZE_IDS) <= {c.id for c in p.chips}:
        out.append(sorted(set(base) | set(SIZE_IDS)))
    return out


async def log_usage(store, preset_id: str, event: str, plan: str = "gold") -> None:
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO preset_usage (day, preset_id, event, plan, n) VALUES (CURRENT_DATE,$1,$2,$3,1) ON CONFLICT (day, preset_id, event, plan) DO UPDATE SET n = preset_usage.n + 1",
                               preset_id, event, plan)
    except Exception:
        log.warning("preset usage not logged")


def also_on_map(lists) -> Dict[str, List[str]]:
    """Task #555 (pack v6, A8 "Also on"): symbol -> the ids of tonight's lists the company is on, in registry order, from each list's default answer
    [(preset, body)]: every company that passes (exportRows). Theme views, Top gainers and the page's own quick views are not lists of this kind."""
    order = {p.id: n for n, p in enumerate(ALL)}
    out: Dict[str, List[str]] = {}
    for p, body in sorted(lists, key=lambda x: order.get(x[0].id, 0)):
        if p.kind in ("themes", "gainers", "quickview", "blocked"):
            continue
        for r in body.get("exportRows") or body.get("rows") or []:
            sym = r.get("symbol") if isinstance(r, dict) else None
            if sym and (not out.get(sym) or out[sym][-1] != p.id):
                out.setdefault(sym, []).append(p.id)
    return out


async def _keep(store, key: str, value) -> None:
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO preset_meta (key, value) VALUES ($1, $2::jsonb) ON CONFLICT (key) DO UPDATE SET value=$2::jsonb, updated_at=now()",
                           key, json.dumps(value, default=str))


async def read_kept(store, key: str):
    """A value the nightly job kept in preset_meta (also_on, market_line), or None."""
    async with store.pool.acquire() as conn:
        v = await conn.fetchval("SELECT value FROM preset_meta WHERE key = $1", key)
    return (json.loads(v) if isinstance(v, str) else v) if v is not None else None


def low_vol_note(fr) -> dict:
    """Task #659 (RULE-CHANGES 12): the share of rated companies the Low-volatility cut keeps tonight, and the whole-number cut that would keep about 15%,
    for the self-check page (the cut is set in registry.LOW_VOL_CUT and named in the card text)."""
    xs = sorted(v for i in range(fr.t.n) for v in [fr.get(i, "volatility")] if v is not None and fr.pz[i].get("prism_status") == "RATED")
    if not xs:
        return {}
    k = max(0, int(round(0.15 * len(xs))) - 1)
    return {"lowVolCut": LOW_VOL_CUT, "lowVolShare": round(sum(1 for v in xs if v <= LOW_VOL_CUT) / len(xs), 3), "lowVolCutFor15": int(round(xs[k]))}


def live_presets() -> List[Preset]:
    return [p for p in ALL if p.status == "live"]


async def candle_day(store, as_of):
    """The close the chart-pattern scans can be built on: the newest completed session Dhan has, as the technicals job found it (it fetches these candles), never
    later than the screens' own date. 13 Nov 2026: in the evening Dhan's newest session was still 12 Nov, so a scan that demanded the 13 Nov candle found it for
    only 232 of 1275 companies, held every run back and the presets job failed four times in a row; the technicals job was already working to 12 Nov."""
    days = []
    try:
        from ..prism_technical import current_target
        days.append(await current_target(store.redis))
    except Exception:
        log.warning("the technicals job's session is not readable; the pattern scans use the screens' date", exc_info=True)
    # 3 Dec 2026: the scans read the exchange's official closes first (daily_candles, loaded by eod-candles within minutes of NSE's and BSE's end-of-day
    # files), so the newest day those closes cover for (nearly) every company counts too. On 3 Dec the closes were in at 16:42 IST and the lists were built
    # on 3 Dec at 17:40, but Dhan's newest session was still 2 Dec, so the 12 chart-pattern screens said 2 Dec beside every other list's 3 Dec.
    try:
        closes = await closes_day(store, as_of)
        if closes is not None:
            days.append(closes)
    except Exception:
        log.warning("the exchange closes' day is not readable; the pattern scans use Dhan's session", exc_info=True)
    return min(max(days), as_of) if days else as_of


CLOSES_SHARE = 0.9      # closes_day: a day counts once this share of the busiest day of the last three weeks has its official close (the scans need 98%)


async def closes_day(store, upto: date) -> Optional[date]:
    """The newest weekday on or before `upto` whose official closes are in daily_candles for at least CLOSES_SHARE of the busiest recent day, or None."""
    pool = getattr(store, "pool", None)
    if pool is None:
        return None
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT day, count(*) AS n FROM daily_candles WHERE day > $1 AND day <= $2 GROUP BY day", upto - timedelta(days=21), upto)
    counts = {r["day"]: r["n"] for r in rows}
    if not counts:
        return None
    top = max(counts.values())
    full = [d for d, n in counts.items() if d.weekday() < 5 and n >= CLOSES_SHARE * top and n >= listday.MIN_COMPANIES]
    return max(full) if full else None


def ema9_counts(fr) -> Dict[str, Any]:
    """Task #659 (the owner's decision of 18 Dec 2026): the companies that pass Consolidating above the 9 EMA with its earlier rules and with the three
    added (near the 52-week high, six-month return above zero, a four-session range within twice the usual daily range), and the names that dropped out."""
    import dataclasses
    from .registry import E9_TIGHTER
    p = next(x for x in ALL if x.id == "setup-ema9-consolidation")
    loose = dataclasses.replace(p, derived=tuple(r for r in p.derived if r not in E9_TIGHTER), limit=10000)
    full = dataclasses.replace(p, limit=10000)
    before = engine.run(fr, loose, [engine.NO_CHIPS])
    after = engine.run(fr, full, [engine.NO_CHIPS])
    kept = {r["symbol"] for r in after.get("rows") or []}
    return {"before": before["count"], "after": after["count"], "dropped": sorted(r["symbol"] for r in before.get("rows") or [] if r["symbol"] not in kept)[:60]}


async def refresh_presets(store, settings=None) -> dict:
    """The nightly job: seed top-up, derived tables, every live screen for its common chip sets into the cache."""
    fr = await build_frame(store, persist=True)
    bench_ready = await hist_mod.ensure_bench(store, settings, fr.as_of)
    if fr.nifty500_6m is None or fr.nifty500_late:          # task #659: the index copy was made (or brought up to the list's day) just now
        await set_index_return(store, fr)
    pattern_note: dict = {}
    pattern_failed = ""
    try:       # its own guard: a scan problem never stops the screens below (the founder's rule: one step stopping never stops another)
        previous = fr.patterns
        day = await candle_day(store, fr.as_of)
        topped: dict = {}
        try:        # companies without a Prism report get their latest candle from Dhan here, not only when ingest reloads them
            topped = await pat_mod.top_up_candles(store, settings, fr.t, day)
        except Exception:
            log.exception("the missing candles were not fetched; the scans wait for them as before")
        cov = await pat_mod.wait_for_candles(store, fr.t, day)
        if cov["ratio"] < pat_mod.MIN_COVERAGE:       # thin candles would publish thin lists: stop, keep the last saved run, and raise the alarm (the job reports failed)
            log.error("chart-pattern scans NOT published: only %s of %s companies have the %s candle (%.1f%%, needs 98%%)", cov["fresh"], cov["universe"], day, 100 * cov["ratio"])
            pattern_failed = f"patterns:candles {cov['fresh']}/{cov['universe']} below 98%"
            pattern_note = {"patternsHeld": True, "patternCoverage": round(cov["ratio"], 4), "patternsSuspended": cov["suspended"], **topped}
        else:
            found = pat_mod.keep_held(await pat_mod.scan_all(store, fr.t, day), previous)      # labelled with that close's date; a held list keeps the last good one (fault 4)
            await pat_mod.save(store, found, previous)
            fr.patterns = found
            pattern_note = {"patternsHeld": found.get("held") or None, "patternsHeldAsOf": found.get("heldAsOf") or None, "longRead": found.get("longRead"), "patternsAsOf": day.isoformat(), "patternsChecked": found["checked"], "patternHits": {k: len(v) for k, v in found["scans"].items()}, "patternsLeftOut": len(found["left_out"]),
                            "patternsRuleOff": len(found.get("rule_off") or []),
                            "patternsSuspended": found.get("suspended", 0), "patternCoverage": round(cov["ratio"], 4), **topped}
    except Exception as exc:
        log.exception("chart-pattern scans failed; the last saved run stays in use")
        pattern_note = {"patternsError": type(exc).__name__}
    done, failed = 0, ([pattern_failed] if pattern_failed else [])
    kept: list = []
    on_lists: list = []         # task #555: each list's default answer tonight, for the "Also on" of every row
    held: List[str] = []        # task #555 (SPEC B3): lists kept as they were, their sector reading older than tonight's prices
    unread: List[str] = []      # task #659 (28 Dec 2026): lists kept, or not made, because their daily prices could not be read
    not_read = fr.prices_failed or fr.year_failed
    if not_read:
        log.error("daily prices of %s not read: %s. The lists that read them are not published; the last good ones stay", fr.as_of, not_read)
        failed.append(f"prices not read: {not_read}"[:200])      # the run ends as failed, so it is tried again and the alarm shows it
    sectors_stale = modellists.stale(fr.sector_dates.get("sectors"), fr.as_of)
    for p in live_presets():
        if p.kind == "gainers":
            continue            # read from the gainers table the history step fills
        for combo in nightly_combos(p):
            try:
                if engine.prices_missing(fr, p):
                    unread.append(p.id)
                    last = await read_cached(store, p.id, engine.chip_key(combo or [engine.NO_CHIPS]))
                    if last is not None and last.get("asOf"):       # nothing is written to its history: nobody joined or left tonight
                        last = {**last, "waiting": kept_text(last)}
                        await store_result(store, p, last)
                        if combo == nightly_combos(p)[0]:
                            on_lists.append((p, last))
                    continue
                waiting = p.needs_index and fr.nifty500_6m is None       # task #659 (SPEC-all-rounders 7): no Nifty 500 close of the list's day yet
                if (p.fresh_sectors and sectors_stale) or waiting:
                    last = await read_cached(store, p.id, engine.chip_key(combo or [engine.NO_CHIPS]))
                    if last is not None:            # the last list stays, with its own date ("List as on"); nothing is written to its history tonight
                        if waiting and last.get("waiting") != WORDS["waitingForIndex"]:
                            last = {**last, "waiting": WORDS["waitingForIndex"]}
                            await store_result(store, p, last)
                        held.append(p.id)
                        if combo == nightly_combos(p)[0]:
                            on_lists.append((p, last))
                        continue
                    log.warning("%s: the sector reading (%s) or the Nifty 500 close (%s) is not of the %s prices and no earlier list is kept: built on what there is",
                                p.id, fr.sector_dates.get("sectors"), fr.nifty500_day, fr.as_of)
                body = engine.run(fr, p, combo or [engine.NO_CHIPS])
                await store_result(store, p, body)
                kept.append((p, combo or [engine.NO_CHIPS], body))
                if combo == nightly_combos(p)[0]:
                    on_lists.append((p, body))
                done += 1
            except Exception as exc:
                log.exception("preset %s %s failed", p.id, combo)
                failed.append(f"{p.id}:{type(exc).__name__}")
    chart_note: dict = {}
    try:        # task #659, fault 5: the companies on tonight's lists with no chart series get one; never stops the lists
        listed = sorted({str(r.get("symbol")) for _, b in on_lists for r in ((b or {}).get("exportRows") or (b or {}).get("rows") or []) if r.get("symbol")})
        chart_note = await pat_mod.fill_charts(store, settings, listed)
    except Exception as exc:
        log.exception("chart series of the listed companies not filled")
        chart_note = {"chartsError": type(exc).__name__}
    ema9_note: dict = {}
    try:        # task #659 (owner's decision, 18 Dec): how many pass the 9 EMA list before and after its three new rules, in the run's record
        ema9_note = {"ema9Rule": ema9_counts(fr)}
        log.info("9 EMA list: %s pass the earlier rules, %s with the three added", ema9_note["ema9Rule"]["before"], ema9_note["ema9Rule"]["after"])
    except Exception:
        log.warning("the 9 EMA rule counts were not worked out", exc_info=True)
    try:        # task #555: which lists each company is on tonight ("Also on") and the broad market line, kept for the API; never stops the lists
        await _keep(store, "also_on", {"asOf": fr.as_of.isoformat(), "by": also_on_map(on_lists)})
        if fr.market_line is not None:
            await _keep(store, "market_line", fr.market_line)
    except Exception:
        log.exception("the lists each company is on, or the broad market line, were not kept tonight")
    history_note: dict = {}
    try:        # its own guard again: the history of the lists never stops the lists
        dropped = await hist_mod.drop_off_session_lists(store, getattr(fr, "market", None))   # task #394: a list saved for a holiday is never the "Latest"
        history_note = await hist_mod.record(store, fr, kept)
        history_note.update(dropped)
        history_note.update(await hist_mod.join_split_spells(store))       # task #659: what left and joined again on one close never left
        history_note.update(await hist_mod.repair_closes(store))
        bench = await hist_mod._bench(store, fr.as_of)
        if not fr.prices_failed:        # Top gainers are never worked out on older prices
            history_note.update(await hist_mod.gainers(store, fr, bench))
    except Exception as exc:
        log.exception("screen history failed; tonight's lists are still served")
        history_note = {"historyError": type(exc).__name__}
    async with store.pool.acquire() as conn:
        await conn.execute("DELETE FROM preset_results WHERE registry <> $1", REGISTRY_VERSION)
    if fr.not_traded_off:        # F8: the companies left off a list for no trade in the last five sessions, counted here and named in the log
        log.info("ready-made lists: %d companies left off for no trade in the last %d sessions: %s", len(fr.not_traded_off), listday.NO_TRADE_SESSIONS, sorted(fr.not_traded_off)[:50])
    summary = {"asOf": fr.as_of.isoformat(), "listDayFromCandles": fr.market.day is not None, "coverage": fr.market.loaded, "closesSig": fr.market.sig, "busiest": fr.market.busiest, "notTradedLeftOff": len(fr.not_traded_off), "results": done, "failed": failed, "themeTagged": len(fr.tags), "themeLabelsUnmatched": theme_map.unmatched_labels(fr.t.sector_label),
            "benchReady": bench_ready, "sectorsAsOf": fr.sector_dates.get("sectors"), "heldStale": sorted(set(held)), "pricesNotRead": not_read, "keptForPrices": sorted(set(unread)), "marketLine": fr.market_line,
            "nifty500_6m": fr.nifty500_6m, "nifty500Day": fr.nifty500_day, "nifty500Late": getattr(fr, "nifty500_late", False), "trendDay": fr.trend_day, **low_vol_note(fr), **fr.fresh_note,
               "momentum": len(fr.momentum), "growth": len(fr.growth), "inPlay": len(fr.theme_eval.in_play) if fr.theme_eval else 0, **pattern_note, **chart_note, **ema9_note, **history_note}
    try:        # the night's summary (counts and notes only) for the self-check page: why a pattern run was held, how many companies were left out, ...
        async with store.pool.acquire() as conn:
            await conn.execute("INSERT INTO preset_meta (key, value) VALUES ('last_run', $1::jsonb) ON CONFLICT (key) DO UPDATE SET value=$1::jsonb, updated_at=now()",
                               json.dumps({**summary, "finishedAt": datetime.now(timezone.utc).isoformat()}, default=str))
    except Exception:
        log.warning("preset job summary not saved")
    try:        # task #659 (fault 15): the kept menu of screens is built again from tonight's lists (another process waits for its MENU_TTL)
        from .api import forget_menu
        forget_menu()
    except Exception:
        pass
    return summary
