"""The server side of Part 14b's offloaded task analog-stats (docs/WORLD.md D85-D88): the export of its inputs, the schema its results must pass,
the atomic snapshot writer and the Console summary. The arithmetic is analogs.py (standard library only; the runner and the fallback run it).

The export reads only FinLit's own stores:
  * the Indian sessions and the 35 sectors' equal-weighted daily returns from daily_candles (Part 14a's tasks.sector_returns), over the last
    AN_HISTORY_DAYS calendar days (daily_candles keeps 1,200);
  * Brent, the US 10-year yield, the FBIL rupee and the broad dollar as known on the as-of date (Part 14a's tasks.known_series, D67);
  * the Nifty 500's daily closes from FinLit's index store (the FinEdge index history the site keeps in Redis, `idx:px:NIF500`, else the long
    copy `idx:long:NIF500`; when neither is there, presets.history.ensure_bench makes the copy as the screens' night job does);
  * the events: the rules below applied to news_items (Part 3's wire, Part 4's media lane) and the names Part 2's matcher linked
    (news_item_entities); each event found is added to world_event_log, which keeps it after the item itself is pruned (180 days), and the
    export reads every logged event published and fetched by the end of the as-of date (IST), so a later item never changes a past snapshot.
"""
from __future__ import annotations

import gzip
import io
import json
import re
from datetime import date, datetime, time as dtime, timedelta
from typing import Any, Dict, List, Optional, Sequence, Tuple

from . import analogs as A
from . import tasks as T
from .tasks import SECTOR_CODE, SYMBOL, Rejected, _HASH, _day, _num, known_series, p_min, sector_returns

AN_HISTORY_DAYS = 1200                # calendar days of sessions read back (all that daily_candles keeps)
KEEP_SNAPSHOTS = 15                   # snapshots kept (about three weeks of weekday nights); the newest full one is always kept
MAX_ROWS = 20_000
MAX_EVENTS = 20_000
EVENT_LOOKBACK_DAYS = 200             # news_items scanned for new events on each export (they are kept 180 days)
RULE_VERSION = "2026-12-10.1"
REDUCED_DRAWS = 100                   # the server's reduced run: sectors only (no single companies) and 100 placebo draws
BENCH_KEYS = ("idx:px:NIF500", "idx:long:NIF500")
BENCH_LABEL = "Nifty 500 daily closes (FinEdge index history, FinLit's index store)"
PHARMA_SECTORS = ("pharma",)
IST = A.IST

_SNAP = re.compile(r"^an-[0-9]{8}-[0-9a-f]{12}$")
_KEY = re.compile(r"^[a-z0-9_]{1,40}$")
_SOURCE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,59}$")
_WORD = re.compile(r"[a-z0-9]+")


# ------------------------------------------------------------------------------------------------ the event rules (token checks, no regex search)
def words(title: str) -> List[str]:
    return _WORD.findall((title or "").lower())


def _has(ws: Sequence[str], phrase: Sequence[str]) -> bool:
    n = len(phrase)
    return any(list(ws[i:i + n]) == list(phrase) for i in range(len(ws) - n + 1))


FDA_HITS = (("warning", "letter"), ("warning", "letters"), ("import", "alert"), ("import", "alerts"))
FDA_UNDONE = {"lift", "lifts", "lifted", "revoke", "revokes", "revoked", "resolve", "resolves", "resolved", "remove", "removes", "removed", "clear",
              "clears", "cleared", "closeout", "withdraw", "withdraws", "withdrawn", "rescind", "rescinds", "rescinded"}
TARIFF_WORDS = {"tariff", "tariffs"}
TARIFF_HITS = (("section", "232"), ("section", "301"))
TARIFF_ROUTINE = {"antidumping", "countervailing"}
TARIFF_FEDREG_AGENCIES = {"The White House", "USTR"}       # Federal Register items: the proclamations and USTR's own notices only
TARIFF_SKIP_SOURCES = {"ofac-recent", "sec-8k"}
CUT_VERBS = {"cut", "cuts", "lowers", "lowered", "lower", "trims", "trimmed", "trim", "slashes", "slashed", "slash", "reduces", "reduced",
             "downgrades", "downgraded"}
GUIDANCE_NOUNS = {"guidance", "forecast", "forecasts", "outlook", "outlooks"}
# the words that may stand between the cut verb and the noun ("cuts its full-year revenue forecast"); any other word ends the look
GUIDANCE_FILLERS = {"its", "their", "the", "annual", "full", "year", "fy", "fiscal", "revenue", "revenues", "sales", "profit", "earnings", "eps",
                    "margin", "margins", "growth", "quarterly", "quarter", "q1", "q2", "q3", "q4", "h1", "h2", "organic", "operating", "adjusted",
                    "core", "net", "income", "volume", "demand", "financial", "first", "second", "half"}


def is_fda_alert(title: str) -> bool:
    """A US FDA warning letter or import alert, not one lifted, resolved or closed out."""
    ws = words(title)
    if not any(_has(ws, p) for p in FDA_HITS):
        return False
    return not (FDA_UNDONE & set(ws) or _has(ws, ("close", "out")))


def is_tariff(title: str, source: str, agency: Optional[str]) -> bool:
    if source in TARIFF_SKIP_SOURCES:
        return False
    if source.startswith("fedreg-") and agency not in TARIFF_FEDREG_AGENCIES:
        return False
    ws = words(title)
    if TARIFF_ROUTINE & set(ws) or _has(ws, ("anti", "dumping")):
        return False
    return bool(TARIFF_WORDS & set(ws)) or any(_has(ws, p) for p in TARIFF_HITS)


def is_guidance_cut(title: str) -> bool:
    """A cut verb followed by guidance, forecast or outlook, with at most four words between them and only words that describe the guidance
    ("cuts its annual revenue forecast"; GUIDANCE_FILLERS and years), or the noun followed by "cut" ("guidance cut")."""
    ws = words(title)
    for i, w in enumerate(ws):
        if w in CUT_VERBS:
            for x in ws[i + 1:i + 6]:
                if x in GUIDANCE_NOUNS:
                    return True
                if x not in GUIDANCE_FILLERS and not x.isdigit():
                    break
        if w in GUIDANCE_NOUNS and i + 1 < len(ws) and ws[i + 1] in ("cut", "cuts"):
            return True
    return False


_LOG = ("INSERT INTO world_event_log (event_kind, entity_type, entity, sector, item_id, source_id, title, url, published_at, time_precision, "
        "fetched_at, rule_version) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12) ON CONFLICT (event_kind, entity_type, entity, item_id) DO NOTHING")


async def harvest_events(conn: Any, since: datetime) -> int:
    """Applies the three rules to the items published since `since` and logs each event found (once). Returns the rows added."""
    found: List[tuple] = []
    for r in await conn.fetch(
            "SELECT i.id, i.source_id, i.title, i.url, i.published_at, i.time_precision, i.fetched_at, substr(e.entity_id, 4) AS symbol, "
            "sm.sector_code FROM news_items i JOIN news_item_entities e ON e.item_id = i.id "
            "JOIN company_sector_mapping csm ON csm.symbol = substr(e.entity_id, 4) AND csm.is_primary AND csm.effective_to IS NULL "
            "JOIN sector_master sm ON sm.id = csm.sector_id "
            "WHERE e.entity_id LIKE 'co:%' AND sm.sector_code = ANY($2) AND i.published_at >= $1 AND NOT i.tip_flag "
            "AND (i.title ILIKE '%warning letter%' OR i.title ILIKE '%import alert%')", since, list(PHARMA_SECTORS)):
        if is_fda_alert(r["title"]) and SYMBOL.match(r["symbol"] or ""):
            found.append(("usfda", "stock", r["symbol"], r["sector_code"], r))
    for r in await conn.fetch(
            "SELECT i.id, i.source_id, i.title, i.url, i.published_at, i.time_precision, i.fetched_at, i.extra->>'agency' AS agency "
            "FROM news_items i JOIN world_sources s ON s.id = i.source_id WHERE i.kind = 'official' AND s.grp LIKE 'wire-%' "
            "AND i.published_at >= $1 AND (i.title ILIKE '%tariff%' OR i.title ILIKE '%section 232%' OR i.title ILIKE '%section 301%')", since):
        if is_tariff(r["title"], r["source_id"], r["agency"]):
            found.append(("tariff", "market", "market", None, r))
    peers = sorted(A.PEER_SECTORS)
    for r in await conn.fetch(
            "SELECT i.id, i.source_id, i.title, i.url, i.published_at, i.time_precision, i.fetched_at, e.entity_id "
            "FROM news_items i JOIN news_item_entities e ON e.item_id = i.id WHERE e.entity_id = ANY($2) AND i.published_at >= $1 "
            "AND NOT i.tip_flag AND (i.title ILIKE '%guidance%' OR i.title ILIKE '%forecast%' OR i.title ILIKE '%outlook%')", since, peers):
        if is_guidance_cut(r["title"]):
            for sec in A.PEER_SECTORS.get(r["entity_id"], ()):
                found.append(("peer_guidance_cut", "sector", sec, sec, r))
    added = 0
    for kind, et, ent, sec, r in found:
        st = await conn.execute(_LOG, kind, et, ent, sec, r["id"], r["source_id"], r["title"][:600], r["url"], r["published_at"],
                                r["time_precision"], r["fetched_at"], RULE_VERSION)
        added += int(st.split()[-1]) if st and st.split()[-1].isdigit() else 0
    return added


def _end_of(d: date) -> datetime:
    """The end of an IST day (exclusive), as an aware datetime."""
    return datetime.combine(d + timedelta(days=1), dtime(0, 0), IST)


async def read_events(conn: Any, as_of: date) -> List[Dict[str, Any]]:
    """Every logged event published and fetched by the end of the as-of date (IST): the look-ahead rule for events."""
    end = _end_of(as_of)
    out = []
    for r in await conn.fetch("SELECT event_kind, entity_type, entity, sector, item_id, source_id, published_at, time_precision FROM world_event_log "
                              "WHERE published_at < $1 AND fetched_at < $1 ORDER BY event_kind, published_at, entity, item_id", end):
        out.append({"kind": r["event_kind"], "entityType": r["entity_type"], "entity": r["entity"], "sector": r["sector"],
                    "at": r["published_at"].astimezone(IST).isoformat(timespec="minutes") if r["time_precision"] == "minute"
                    else r["published_at"].astimezone(IST).date().isoformat(),
                    "precision": r["time_precision"], "source": r["source_id"], "item": int(r["item_id"])})
    return out


# ------------------------------------------------------------------------------------------------ the Nifty 500 from the index store
async def _ensure_bench(store: Any) -> bool:
    from ...config import get_settings
    from ...presets.history import ensure_bench
    return await ensure_bench(store, get_settings())


async def bench_series(store: Any, days: Sequence[date]) -> Dict[str, Any]:
    """The Nifty 500's close on each session (None where the store has none), from FinLit's index store, with the copy it came from."""
    from ...indices import read_saved, shape_levels
    redis = getattr(store, "redis", None)
    payload, used = None, None
    for attempt in (0, 1):
        for key in BENCH_KEYS:
            try:
                got = await redis.get(key) if redis is not None else None
            except Exception:   # the index store unreadable: no benchmark this run, said in the snapshot
                got = None
            if got:
                obj = read_saved(got)   # compressed since 11 Dec 2026; a plain copy still reads
                payload = obj["v"] if isinstance(obj, dict) and "v" in obj and "t" in obj else obj
                used = key
                break
        if payload is not None or attempt or store is None:
            break
        try:
            if not await _ensure_bench(store):
                break
        except Exception:   # nosec B110 - no copy could be made: the snapshot says the benchmark is missing
            break
    rows = shape_levels(payload, 25)["rows"] if payload else []
    by = {r["d"]: float(r["c"]) for r in rows if r.get("c")}
    closes = [by.get(d.isoformat()) for d in days]
    held = [d.isoformat() for d, c in zip(days, closes) if c]
    return {"source": f"{BENCH_LABEL} [{used}]" if used else None, "closes": closes, "first": held[0] if held else None,
            "last": held[-1] if held else None, "why": None if held else "the Nifty 500 history was not in FinLit's index store"}


# ------------------------------------------------------------------------------------------------ the export
async def export_analog_stats(conn: Any, limit: Optional[int] = None, meta: Optional[Dict[str, Any]] = None, as_of: Optional[date] = None,
                              store: Any = None, now: Optional[datetime] = None) -> Tuple[bytes, Dict[str, Any]]:
    """The inputs of analog-stats as one gzip JSON file: the Indian sessions of the last AN_HISTORY_DAYS up to `as_of` (default today, IST), the
    four trigger series as known on the last session, the 35 sectors' daily returns, the Nifty 500's closes, the events published and fetched by
    then and (full scope) the closes of the companies named in US FDA events. `limit` set: the server's reduced run (sectors only, fewer placebo
    draws)."""
    cap = as_of or T.ist_today(now)
    since = cap - timedelta(days=AN_HISTORY_DAYS)
    rows = await conn.fetch("WITH c AS (SELECT day, count(*) AS n FROM daily_candles WHERE day >= $1 AND day <= $2 AND close > 0 GROUP BY day) "
                            "SELECT day FROM c WHERE n >= 0.5 * (SELECT max(n) FROM c) ORDER BY day", since, cap)
    days = [r["day"] for r in rows]
    fseries = await known_series(conn, days[-1], days[0] - timedelta(days=45)) if days else {}
    fseries = {k: {**f, "points": [[str(d), v] for d, v in f["points"]]} for k, f in fseries.items() if k in A.TRIGGER_FACTORS}
    sectors = await sector_returns(conn, days)
    bench = await bench_series(store, days)
    await harvest_events(conn, (datetime.combine(cap, dtime(0, 0), IST) - timedelta(days=EVENT_LOOKBACK_DAYS)))
    events = await read_events(conn, days[-1]) if days else []
    reduced = bool(limit)
    closes: Dict[str, List[Optional[float]]] = {}
    if days and not reduced:
        syms = sorted({e["entity"] for e in events if e["kind"] == "usfda" and SYMBOL.match(e["entity"])})
        index = {d: i for i, d in enumerate(days)}
        closes = {s: [None] * len(days) for s in syms}
        if syms:
            for r in await conn.fetch("SELECT symbol, day, close FROM daily_candles WHERE symbol = ANY($1) AND day >= $2 AND day <= $3",
                                      syms, days[0], days[-1]):
                j = index.get(r["day"])
                if j is not None and r["close"] is not None and r["close"] > 0:
                    closes[r["symbol"]][j] = round(float(r["close"]), 4)
    dstr = [d.isoformat() for d in days]
    out = {"task": A.TASK, "version": A.VERSION, "scope": "reduced" if reduced else "full", "asOf": dstr[-1] if dstr else None,
           "generatedAt": datetime.now(IST).isoformat(timespec="seconds"), "days": dstr, "factors": fseries, "sectors": sectors,
           "bench": bench, "events": events, "closes": closes, "placeboDraws": REDUCED_DRAWS if reduced else A.PLACEBO_DRAWS,
           "ruleVersion": RULE_VERSION, "symbols": len(sectors), **(meta or {})}
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode="wb", compresslevel=6, mtime=0) as gz:
        gz.write(json.dumps(out, separators=(",", ":"), default=str).encode())
    return buf.getvalue(), {"symbols": len(sectors), "days": len(days), "sectors": len(sectors), "stocks": len(closes), "events": len(events)}


# ------------------------------------------------------------------------------------------------ the results
class AnalogSnapshot(list):
    """The validated analog statistics of one snapshot, with its episodes, event statistics, events, id, inputs hash and notes (what
    write_analog_stats stores beside them)."""
    snapshot_id: str = ""
    inputs_hash: str = ""
    triggers: List[tuple] = []
    event_stats: List[tuple] = []
    events: List[tuple] = []
    meta: Dict[str, Any] = {}
    sectors: int = 0


def _int(x: Any, lo: int = 0, hi: int = 10 ** 9) -> bool:
    return isinstance(x, int) and not isinstance(x, bool) and lo <= x <= hi


def _fnum(x: Any, lo: float = -1e6, hi: float = 1e6) -> bool:
    return _num(x) and lo <= x <= hi


def _rows(p: Dict[str, Any], key: str, cols_key: str, cols: Sequence[str], cap: int) -> list:
    if list(p.get(cols_key) or []) != list(cols):
        raise Rejected(f"{cols_key} must be {', '.join(cols)}")
    rows = p.get(key)
    if not isinstance(rows, list):
        raise Rejected(f"{key} must be a list")
    if len(rows) > cap:
        raise Rejected(f"more than {cap} {key}")
    for i, r in enumerate(rows):
        if not (isinstance(r, list) and len(r) == len(cols)):
            raise Rejected(f"{key} {i}: {len(cols)} values expected")
    return rows


def _check_dates(i: int, what: str, start: Any, end: Any, as_of: date, n: int) -> Tuple[Optional[date], Optional[date]]:
    d0, d1 = _day(start, i, f"{what} sample start"), _day(end, i, f"{what} sample end")
    if (d0 is None) != (d1 is None) or (d0 and (d0 > d1 or d1 > as_of)) or (n > 0 and d0 is None):
        raise Rejected(f"{what} {i}: the sample period must run from start to end, on or before asOf")
    return d0, d1


def validate_analog_stats(p: Dict[str, Any], inputs_n: Optional[int]) -> Tuple[list, Optional[date], str]:
    if p.get("task") != A.TASK or p.get("version") != A.VERSION:
        raise Rejected("task or version does not match")
    scope = p.get("scope")
    if scope not in ("full", "reduced"):
        raise Rejected("scope must be full or reduced")
    try:
        as_of = date.fromisoformat(str(p.get("asOf")))
    except ValueError:
        raise Rejected("asOf must be a date") from None
    if as_of > T.ist_today() + timedelta(days=1):
        raise Rejected("asOf is in the future")
    sid, digest = p.get("snapshotId"), p.get("inputsHash")
    if not (isinstance(digest, str) and _HASH.match(digest)):
        raise Rejected("inputsHash must be a SHA-256 in hex")
    if not (isinstance(sid, str) and _SNAP.match(sid) and sid == A.snapshot_id(as_of.isoformat(), digest)):
        raise Rejected("snapshotId must be an-<as of>-<the first 12 of inputsHash>")
    out = AnalogSnapshot()
    # the episodes
    trig: List[tuple] = []
    seen: set = set()
    for i, r in enumerate(_rows(p, "triggers", "triggerColumns", A.TRIGGER_COLUMNS, MAX_ROWS)):
        key, no, st, start, end, base, peak, size, smove, cool, after = r
        if key not in A.TRIGGERS:
            raise Rejected(f"triggers {i}: unknown trigger")
        if not _int(no, 1, 32000) or (key, no) in seen:
            raise Rejected(f"triggers {i}: bad or repeated episode number")
        seen.add((key, no))
        if st not in ("closed", "open"):
            raise Rejected(f"triggers {i}: status must be closed or open")
        ds = [_day(x, i, "episode date") for x in (base, start, peak, end)]
        if any(d is None for d in ds) or not (ds[0] < ds[1] <= ds[2] <= ds[3] <= as_of):
            raise Rejected(f"triggers {i}: the episode's dates must run base < start <= peak <= end <= asOf")
        cu = _day(cool, i, "cool_until")
        if cu is not None and cu <= ds[3]:
            raise Rejected(f"triggers {i}: the cooling-off must end after the episode")
        t = A.TRIGGERS[key]
        if not (_fnum(size, -1e4, 1e4) and _fnum(smove, -1e4, 1e4)) or (size > 0) != (t.threshold > 0) or (smove > 0) != (t.threshold > 0):
            raise Rejected(f"triggers {i}: the move must be a finite number on the trigger's side")
        if abs(smove) < abs(t.threshold) - 1e-6 or abs(size) < abs(smove) - 1e-6:
            raise Rejected(f"triggers {i}: the move must pass the trigger's threshold")
        if not _int(after, 0, 100000):
            raise Rejected(f"triggers {i}: sessions after out of range")
        trig.append((key, no, st, ds[1], ds[3], ds[0], ds[2], float(size), float(smove), cu, after))
    # episodes of one trigger never overlap and keep the cooling-off
    by: Dict[str, List[tuple]] = {}
    for t in trig:
        by.setdefault(t[0], []).append(t)
    for key, eps in by.items():
        eps.sort(key=lambda t: t[1])
        for a, b in zip(eps, eps[1:]):
            if a[2] == "open" or a[9] is None or b[3] <= a[9]:
                raise Rejected(f"triggers: episodes of {key} overlap or break the cooling-off")
    # the analog statistics
    seen = set()
    sectors: set = set()
    for i, r in enumerate(_rows(p, "rows", "columns", A.STAT_COLUMNS, MAX_ROWS)):
        key, et, ent, h, measure, st, n, med, q1, q3, hit, mean, start, end = r
        if key not in A.TRIGGERS:
            raise Rejected(f"row {i}: unknown trigger")
        if et == "sector":
            if not (isinstance(ent, str) and SECTOR_CODE.match(ent)) or measure != "excess":
                raise Rejected(f"row {i}: bad sector row")
            sectors.add(ent)
        elif et == "index":
            if ent != "nifty500" or measure != "return":
                raise Rejected(f"row {i}: bad index row")
        else:
            raise Rejected(f"row {i}: entity type must be sector or index")
        if isinstance(h, bool) or h not in A.HORIZONS:
            raise Rejected(f"row {i}: unknown horizon")
        if not _int(n, 0, 100000):
            raise Rejected(f"row {i}: n out of range")
        d0, d1 = _check_dates(i, "row", start, end, as_of, n)
        if st == "ok":
            if n < A.MIN_N:
                raise Rejected(f"row {i}: n below {A.MIN_N} must be n_too_small")
            if not all(_fnum(x, -1000, 10000) for x in (med, q1, q3, mean)) or not q1 <= med <= q3:
                raise Rejected(f"row {i}: the median and quartiles must be finite, q1 <= median <= q3")
            if not _fnum(hit, 0, 1):
                raise Rejected(f"row {i}: hit rate must be between 0 and 1")
        elif st == "n_too_small":
            if n >= A.MIN_N:
                raise Rejected(f"row {i}: n_too_small with n of {n}")
            if any(v is not None for v in (med, q1, q3, hit, mean)):
                raise Rejected(f"row {i}: an n_too_small row carries no figure")
        else:
            raise Rejected(f"row {i}: status must be ok or n_too_small")
        k = (key, et, ent, h)
        if k in seen:
            raise Rejected(f"row {i}: duplicate trigger, entity and horizon")
        seen.add(k)
        out.append((key, et, ent, int(h), measure, st, int(n), med, q1, q3, hit, mean, d0, d1))
    if scope == "full" and inputs_n and len(sectors) < p_min(inputs_n, A.TASK):
        raise Rejected(f"partial: {len(sectors)} of {inputs_n} sectors (at least {p_min(inputs_n, A.TASK)} expected)")
    # the event statistics
    evs: List[tuple] = []
    seen = set()
    for i, r in enumerate(_rows(p, "eventStats", "eventStatColumns", A.EVENT_STAT_COLUMNS, MAX_ROWS)):
        kind, et, ent, w, st, n, mean, med, pos, sp, pp, draws, seed, bmed, start, end = r
        if kind not in A.EVENT_KINDS:
            raise Rejected(f"eventStats {i}: unknown event kind")
        if et == "stocks":
            if ent != "named":
                raise Rejected(f"eventStats {i}: the stock pool is 'named'")
        elif et == "sector":
            if not (isinstance(ent, str) and SECTOR_CODE.match(ent)):
                raise Rejected(f"eventStats {i}: bad sector code")
        else:
            raise Rejected(f"eventStats {i}: entity type must be stocks or sector")
        if w not in A.WINDOWS:
            raise Rejected(f"eventStats {i}: unknown window")
        if not _int(n, 0, 100000):
            raise Rejected(f"eventStats {i}: n out of range")
        d0, d1 = _check_dates(i, "eventStats", start, end, as_of, n)
        if st == "ok":
            if n < A.MIN_N:
                raise Rejected(f"eventStats {i}: n below {A.MIN_N} must be n_too_small")
            if not (_fnum(mean, -1000, 1000) and _fnum(med, -1000, 1000) and _fnum(pos, 0, 1) and _fnum(sp, 0, 1)):
                raise Rejected(f"eventStats {i}: the mean, median, share positive and sign test must be finite and in range")
            if pp is not None and not (_fnum(pp, 0, 1) and _int(draws, 1, 100000) and _int(seed, 0, 2 ** 63 - 1)):
                raise Rejected(f"eventStats {i}: the placebo share needs its draws and seed")
            if bmed is not None and not _fnum(bmed, -100, 100):
                raise Rejected(f"eventStats {i}: beta out of range")
        elif st == "n_too_small":
            if n >= A.MIN_N:
                raise Rejected(f"eventStats {i}: n_too_small with n of {n}")
            if any(v is not None for v in (mean, med, pos, sp, pp, draws, seed, bmed)):
                raise Rejected(f"eventStats {i}: an n_too_small row carries no figure")
        else:
            raise Rejected(f"eventStats {i}: status must be ok or n_too_small")
        k = (kind, et, ent, w)
        if k in seen:
            raise Rejected(f"eventStats {i}: duplicate kind, entity and window")
        seen.add(k)
        evs.append((kind, et, ent, w, st, int(n), mean, med, pos, sp, pp, draws, seed, bmed, d0, d1))
    # the events
    ev_rows: List[tuple] = []
    seen = set()
    for i, r in enumerate(_rows(p, "events", "eventColumns", A.EVENT_COLUMNS, MAX_EVENTS)):
        kind, no, day0, pub, et, ent, src, item, merged, st, beta, est_n, c01, c05, cm15 = r
        if kind not in A.EVENT_KINDS:
            raise Rejected(f"events {i}: unknown event kind")
        if not _int(no, 1, 10 ** 7) or (kind, no) in seen:
            raise Rejected(f"events {i}: bad or repeated event number")
        seen.add((kind, no))
        d0, dp = _day(day0, i, "day 0"), _day(pub, i, "published")
        if dp is None or dp > as_of or (d0 is not None and (d0 > as_of or d0 < dp)):
            raise Rejected(f"events {i}: an event must be dated on or before asOf (and day 0 not before it was published)")
        if et == "stock":
            ok_ent = isinstance(ent, str) and SYMBOL.match(ent)
        elif et == "sector":
            ok_ent = isinstance(ent, str) and SECTOR_CODE.match(ent)
        else:
            ok_ent = et == "market" and ent == "market"
        if not ok_ent:
            raise Rejected(f"events {i}: bad entity")
        if not (isinstance(src, str) and _SOURCE.match(src)) or not _int(item, 0, 2 ** 62) or not _int(merged, 0, 100000):
            raise Rejected(f"events {i}: bad source, item or merged count")
        if st not in ("used", "pending", "short_history", "no_prices") or (st == "pending") != (d0 is None):
            raise Rejected(f"events {i}: bad status")
        if any(v is not None and not _fnum(v, -1000, 1000) for v in (beta, c01, c05, cm15)) or (est_n is not None and not _int(est_n, 0, 1000)):
            raise Rejected(f"events {i}: figures out of range")
        ev_rows.append((kind, int(no), d0, dp, et, ent, src, int(item), int(merged), st, beta, est_n, c01, c05, cm15))
    fm = p.get("factors") if isinstance(p.get("factors"), dict) else {}
    bm = p.get("benchmark") if isinstance(p.get("benchmark"), dict) else {}
    txt = lambda x, n=120: x[:n] if isinstance(x, str) else None   # noqa: E731
    out.meta = {"factors": {k: {"label": A.FACTORS[k].label, "source": txt((fm.get(k) or {}).get("source"), 60) if isinstance(fm.get(k), dict) else None,
                                "pubLag": A.FACTORS[k].pub_lag,
                                "observations": (fm.get(k) or {}).get("observations") if isinstance(fm.get(k), dict) and _int((fm.get(k) or {}).get("observations")) else None,
                                "first": txt((fm.get(k) or {}).get("first"), 10) if isinstance(fm.get(k), dict) else None,
                                "last": txt((fm.get(k) or {}).get("last"), 10) if isinstance(fm.get(k), dict) else None}
                            for k in A.TRIGGER_FACTORS},
                "benchmark": {"source": txt(bm.get("source"), 120), "first": txt(bm.get("first"), 10), "last": txt(bm.get("last"), 10),
                              "sessions": bm.get("sessions") if _int(bm.get("sessions")) else None},
                "placeboDraws": p.get("placeboDraws") if _int(p.get("placeboDraws"), 0, 100000) else None,
                "ruleVersion": txt(p.get("ruleVersion"), 40)}
    out.snapshot_id, out.inputs_hash = sid, digest
    out.triggers, out.event_stats, out.events = trig, evs, ev_rows
    out.sectors = len(sectors)
    return out, as_of, scope


async def write_analog_stats(conn: Any, rows: Sequence[tuple], as_of: date, run_id: str, scope: str) -> int:
    """Called inside the results transaction. A new snapshot, never a change to an old one: its rows, then the snapshot marked complete. The same
    inputs give the same snapshot id, so a second run on the same inputs writes nothing new. Then the oldest snapshots beyond KEEP_SNAPSHOTS are
    removed whole, never the newest full one. Returns the figures stored (analog and event statistics)."""
    sid = getattr(rows, "snapshot_id", "")
    held = await conn.fetchrow("SELECT status, rows FROM analog_snapshots WHERE snapshot_id = $1", sid)
    if held and held["status"] == "complete":
        return int(held["rows"])
    if held:   # a snapshot left half-written (cannot happen inside one transaction; removed rather than trusted)
        await conn.execute("DELETE FROM analog_snapshots WHERE snapshot_id = $1", sid)
    trig, evs, events = getattr(rows, "triggers", []), getattr(rows, "event_stats", []), getattr(rows, "events", [])
    await conn.execute("INSERT INTO analog_snapshots (snapshot_id, as_of, method_version, scope, status, run_id, inputs_hash, meta) "
                       "VALUES ($1, $2, $3, $4, 'writing', $5, $6, $7::jsonb)", sid, as_of, A.VERSION, scope, run_id,
                       getattr(rows, "inputs_hash", ""), json.dumps(getattr(rows, "meta", {})))
    await conn.copy_records_to_table("analog_triggers", columns=["snapshot_id", "trigger", "episode", "status", "start_date", "end_date", "base_date",
                                                                 "peak_date", "size", "start_move", "cool_until", "sessions_after", "as_of"],
                                     records=[(sid, *t, as_of) for t in trig])
    await conn.copy_records_to_table("analog_stats", columns=["snapshot_id", "trigger", "entity_type", "entity", "horizon", "measure", "status", "n",
                                                              "median", "q1", "q3", "hit_rate", "mean", "sample_start", "sample_end", "as_of"],
                                     records=[(sid, *r, as_of) for r in rows])
    await conn.copy_records_to_table("event_study_stats", columns=["snapshot_id", "event_kind", "entity_type", "entity", "win", "status", "n", "mean_car",
                                                                   "median_car", "pos_share", "sign_p", "placebo_p", "placebo_draws", "placebo_seed",
                                                                   "beta_median", "sample_start", "sample_end", "as_of"],
                                     records=[(sid, *r, as_of) for r in evs])
    await conn.copy_records_to_table("event_study_events", columns=["snapshot_id", "event_kind", "event_no", "day0", "published_on", "entity_type", "entity",
                                                                    "source_id", "item_id", "merged", "status", "beta", "est_n", "car_0_1", "car_0_5",
                                                                    "car_m1_5", "as_of"],
                                     records=[(sid, *r, as_of) for r in events])
    n = len(rows) + len(evs)
    await conn.execute("UPDATE analog_snapshots SET status = 'complete', completed_at = clock_timestamp(), rows = $2, episodes = $3, sectors = $4, "
                       "events = $5 WHERE snapshot_id = $1", sid, n, len(trig), getattr(rows, "sectors", 0), len(events))
    await conn.execute("DELETE FROM analog_snapshots WHERE status = 'complete' AND snapshot_id IN ("
                       "SELECT snapshot_id FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC OFFSET $1) "
                       "AND snapshot_id <> COALESCE((SELECT snapshot_id FROM analog_snapshots WHERE status = 'complete' AND scope = 'full' "
                       "ORDER BY as_of DESC, completed_at DESC LIMIT 1), '')", KEEP_SNAPSHOTS)
    return n


async def summary_analog_stats(conn: Any) -> Dict[str, Any]:
    """What Console > Data health > Offloaded work shows: the newest complete snapshot, its episodes per trigger and its events per kind, with
    how many figures have enough episodes or events (N of at least 8). Keeps the shape of the other tasks' summaries."""
    s = await conn.fetchrow("SELECT * FROM analog_snapshots WHERE status = 'complete' ORDER BY as_of DESC, completed_at DESC LIMIT 1")
    base = {"factors": {k: t.label for k, t in A.TRIGGERS.items()}, "windows": list(A.HORIZONS), "note": A.NOTE, "examples": [],
            "fullCompanies": 0, "reducedCompanies": 0, "companies": 0}
    if s is None:
        return {"rows": 0, "asOf": None, "computedAt": None, **base, "analogs": {"triggers": [], "events": [], "sectors": 0}}
    sid = s["snapshot_id"]
    eps = {r["trigger"]: dict(r) for r in await conn.fetch(
        "SELECT trigger, count(*) FILTER (WHERE status = 'closed') AS closed, count(*) FILTER (WHERE status = 'open') AS open, min(start_date) AS first, "
        "max(end_date) AS last FROM analog_triggers WHERE snapshot_id = $1 GROUP BY trigger", sid)}
    ok = {r["trigger"]: r["n"] for r in await conn.fetch(
        "SELECT trigger, count(*) FILTER (WHERE status = 'ok') AS n FROM analog_stats WHERE snapshot_id = $1 AND entity_type = 'sector' AND horizon = 5 "
        "GROUP BY trigger", sid)}
    trig = [{"key": k, "label": t.label, "episodes": int((eps.get(k) or {}).get("closed") or 0), "open": int((eps.get(k) or {}).get("open") or 0),
             "first": (eps.get(k) or {}).get("first").isoformat() if (eps.get(k) or {}).get("first") else None,
             "last": (eps.get(k) or {}).get("last").isoformat() if (eps.get(k) or {}).get("last") else None,
             "figures": int(ok.get(k) or 0)} for k, t in A.TRIGGERS.items()]
    evn = {r["event_kind"]: dict(r) for r in await conn.fetch(
        "SELECT event_kind, count(*) AS n, count(*) FILTER (WHERE status = 'used') AS used, min(published_on) AS first, max(published_on) AS last "
        "FROM event_study_events WHERE snapshot_id = $1 GROUP BY event_kind", sid)}
    eok = {r["event_kind"]: r["n"] for r in await conn.fetch(
        "SELECT event_kind, count(*) FILTER (WHERE status = 'ok') AS n FROM event_study_stats WHERE snapshot_id = $1 AND win = '0_5' GROUP BY event_kind", sid)}
    kinds = [{"key": k, "label": e.label, "events": int((evn.get(k) or {}).get("n") or 0), "used": int((evn.get(k) or {}).get("used") or 0),
              "first": (evn.get(k) or {}).get("first").isoformat() if (evn.get(k) or {}).get("first") else None,
              "last": (evn.get(k) or {}).get("last").isoformat() if (evn.get(k) or {}).get("last") else None,
              "figures": int(eok.get(k) or 0), "identification": e.identification} for k, e in A.EVENT_KINDS.items()]
    small = await conn.fetchval("SELECT (SELECT count(*) FROM analog_stats WHERE snapshot_id = $1 AND status = 'n_too_small') + "
                                "(SELECT count(*) FROM event_study_stats WHERE snapshot_id = $1 AND status = 'n_too_small')", sid)
    return {**base, "rows": s["rows"], "asOf": s["as_of"].isoformat(), "computedAt": s["completed_at"].isoformat() if s["completed_at"] else None,
            "snapshotId": sid, "scope": s["scope"], "nTooSmall": small,
            "analogs": {"triggers": trig, "events": kinds, "sectors": s["sectors"], "episodes": s["episodes"], "eventCount": s["events"]},
            "note": A.NOTE + f" Snapshot {sid}: {s['episodes']} episodes, {s['events']} events, {s['sectors']} sectors; {small} figures show N too "
                             f"small (fewer than {A.MIN_N} episodes or events)."}


# ------------------------------------------------------------------------------------------------ the task (added to tasks.TASKS, after factor-betas)
T.register(T.OffloadTask(
    name=A.TASK, title="Analogs and event studies of sectors",
    what="what the 35 FinLit sectors did against the Nifty 500 in the 1, 5 and 20 sessions after past episodes of a sharp move in Brent, the US "
         "10-year yield, the rupee and the broad dollar (N, median, interquartile range, share above), and their cumulative abnormal returns "
         "around US FDA alerts, tariff announcements and global peers' guidance cuts (sign test, placebo dates), as immutable snapshots",
    runner="github", workflow="offload-analog-stats.yml",
    export=export_analog_stats, validate=validate_analog_stats, write=write_analog_stats, summary=summary_analog_stats,
    compute=A.compute, deadline_min=150, fresh_h=30.0, stale_h=54.0, fallback_limit=35,
    fallback_text="the 35 sectors' analogs and event studies (no single companies, 100 placebo draws)", part=14, job="impact-stats",
    sla_kind="session", sla_h=16.0, weekday_age=True, needs_store=True, precompute=True,
    when="Sent on weekday nights (Monday to Friday, from 23:00 IST; the sector job has the mornings and the weekend nights) by the impact-stats "
         "job, after the factor statistics"))
