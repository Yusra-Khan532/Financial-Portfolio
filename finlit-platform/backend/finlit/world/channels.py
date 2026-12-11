"""The driver library and the channel rule base (Global Desk Part 9, docs/WORLD.md, task #580).

How a world driver (Part 2's `world_drivers`) reaches Indian sectors and companies: through which channel (input cost, import bill, export earnings,
borrowing cost, investor flows ...), in which direction, and why, in one plain line. Tables (migration 190): `world_channels`, `driver_library` (one
card per driver: its move, the world_quotes_daily series that shows it, a caveat, dated sources, the last review), `driver_sector_rules` (driver ->
channel -> NSE sector, industry or basic industry), `driver_company_rules` (company notes) and `driver_rule_versions` (every version, immutable).

    validate()         the seed in world/channel_data.py: every driver has a card and at least one channel, every target is one of NSE's names at
                       its level, every line passes finlit.wording.problems, every source is a dated https address (CI runs it)
    sync_seed(pool)    on every start (store.migrate): channels, cards and seeded rules written; a rule or card an editor changed is left alone
    library(pool)      the whole library as the public routes serve it (world/channels_api.py), with company counts from company_classification,
                       Sector Pulse links from the live board and each driver's latest reading from world_quotes_daily
    problems(...)      the publish check an editor's rule must pass before it is shown (a draft may be saved with problems)
    alerts(pool, now)  the admin bell: a driver card not reviewed for REVIEW_DAYS

Every sentence is a tendency, never advice (`finlit.wording.problems`); nothing here is written by a model.
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Mapping, Optional, Tuple
from urllib.parse import urlparse

from .. import jsonx
from .. import taxonomy as tx
from . import channel_data as D
from .entity_data import DRIVERS
from .wording import check as _check   # Part 16: the desk's one wording module


def wording_problems(text: str) -> List[str]:
    """The desk profile of world/wording.py (Part 0's advice words, opening calls and forecasts, ranking words)."""
    return _check(text, "desk")


log = logging.getLogger("finlit.world.channels")

LEVELS = ("sector", "industry", "basic_industry")
LEVEL_LABEL = {"sector": "Sector", "industry": "Industry", "basic_industry": "Basic industry"}
EFFECTS = ("tailwind", "headwind", "mixed")
EFFECT_LABEL = {"tailwind": "Tailwind", "headwind": "Headwind", "mixed": "Mixed"}
EFFECT_LINE = {"tailwind": "Tends to help the business through this channel", "headwind": "Tends to weigh on the business through this channel",
               "mixed": "Pulls both ways; the net effect depends on the company"}
STRENGTHS = ("strong", "moderate", "weak")
STRENGTH_LABEL = {"strong": "Direct link", "moderate": "Clear link", "weak": "Indirect link"}
BASES = ("exporter", "importer", "overseas", "business")
BASIS_LABEL = {"exporter": "Exporter", "importer": "Importer", "overseas": "Overseas business", "business": "Business model"}
STATUSES = ("active", "draft", "retired")
FAMILY_LABEL = {"india-policy": "India policy", "india-macro": "India economy", "global-rates": "World rates", "energy": "Energy",
                "fx-flows": "Currency and flows", "corporate": "Companies", "geopolitics": "Geopolitics", "regulation": "Regulators",
                "metals": "Metals", "agri": "Farm goods", "trade": "Trade", "shipping": "Shipping", "sector-global": "Global industries"}
MECHANISM_LABEL = {code: name for code, name, _ in D.MECHANISMS}
REVIEW_DAYS = 180          # a driver card not reviewed for this long rings the admin bell (Part 9's "review reminder")
SEED_META = "channels_seed"
TENDS_CHARS = (6, 140)
WHY_CHARS = (15, 240)
NOTE_CHARS = 300
MOVE_CHARS = (8, 120)
SOURCES_MAX = 8
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
READING_DAYS = 45
DISCLAIMER = ("Each line describes how a driver has tended to reach a business through one channel, from the sources listed. It is not a forecast and not "
              "a recommendation; the effect on any one company depends on its own costs, prices, hedges and debt. Information only, not investment advice.")
REVERSE_NOTE = "The same channels tend to work the other way when the driver moves the other way, though not always by the same amount."


# ------------------------------------------------------------------------------------------------ the NSE taxonomy, by code
@lru_cache(maxsize=1)
def nodes() -> Dict[str, Dict[str, Any]]:
    """Every NSE sector, industry and basic industry by its code: level, name and the names above it (read-only; NSE's lists ship with the code)."""
    out: Dict[str, Dict[str, Any]] = {}
    for r in tx.tree()["rows"]:
        out.setdefault(r["sector_code"], {"code": r["sector_code"], "level": "sector", "name": r["sector"], "sector": r["sector"],
                                          "sectorCode": r["sector_code"], "industry": None, "macroSector": r["macro_sector"]})
        out.setdefault(r["industry_code"], {"code": r["industry_code"], "level": "industry", "name": r["industry"], "sector": r["sector"],
                                            "sectorCode": r["sector_code"], "industry": r["industry"], "macroSector": r["macro_sector"]})
        out[r["basic_industry_code"]] = {"code": r["basic_industry_code"], "level": "basic_industry", "name": r["basic_industry"], "sector": r["sector"],
                                         "sectorCode": r["sector_code"], "industry": r["industry"], "industryCode": r["industry_code"],
                                         "macroSector": r["macro_sector"]}
    return out


def ns_get(code: Any) -> Optional[Dict[str, Any]]:
    return nodes().get(str(code or ""))


def find(level: str, name_or_code: str) -> Optional[Dict[str, Any]]:
    """An NSE node by its code, or by its name at a level (NSE's spelling, matched ignoring case, commas and "and")."""
    ns = nodes()
    n = ns.get(str(name_or_code or "").strip())
    if n:
        return n if n["level"] == level else None
    entry = tx.tree()["by"].get(level, {}).get(tx.key(name_or_code))
    if not entry:
        return None
    return ns.get(entry[f"{level}_code"])


# ------------------------------------------------------------------------------------------------ the sentences
def clean(s: Any) -> str:
    return " ".join(str(s or "").split())


def rule_line(move: str, target: str, tends: str) -> str:
    """"When crude oil prices rise, companies in Paints tend to face higher raw-material costs." """
    return f"When {clean(move)}, companies in {clean(target)} tend to {clean(tends).rstrip('.')}."


def company_line(move: str, company: str, tends: str) -> str:
    """The same for one company: "When the rupee weakens against the dollar, Tata Motors tends to report ..."."""
    return f"When {clean(move)}, {clean(company)} tends to {clean(tends).rstrip('.')}."


def source_problems(sources: Iterable[Mapping[str, Any]]) -> List[str]:
    """Each source needs a title, a full https address and the date it was read (YYYY-MM-DD)."""
    out = []
    for i, s in enumerate(sources, 1):
        url = str(s.get("url") or "").strip()
        p = urlparse(url)
        if p.scheme != "https" or not p.hostname or "." not in p.hostname or " " in url:
            out.append(f"Source {i}: the address must be a full https:// address.")
        if not clean(s.get("title")):
            out.append(f"Source {i}: add its title.")
        d = str(s.get("date") or "").strip()
        ok = bool(DATE_RE.match(d))
        if ok:
            try:
                date.fromisoformat(d)
            except ValueError:
                ok = False
        if not ok:
            out.append(f"Source {i}: add the date it was read, as YYYY-MM-DD.")
    return out


def _len(label: str, s: str, lo: int, hi: int) -> Optional[str]:
    n = len(clean(s))
    return None if lo <= n <= hi else f"{label} is {n} characters; it needs {lo} to {hi}."


def problems(r: Mapping[str, Any], move: Optional[str], channels: Iterable[str], company: Optional[str] = None,
             need_sources: bool = False) -> List[str]:
    """Why a rule cannot be shown (empty: it can). `move`: its driver's move (None: no such driver); `company`: the company's name for a company
    note (the symbol must be known), otherwise the rule names an NSE level and code. A draft may be saved with problems; an active rule needs none."""
    out: List[str] = []
    if move is None:
        out.append("Choose one of the world drivers.")
    if r.get("channel") not in set(channels):
        out.append("Choose one of the channels.")
    if r.get("effect") not in EFFECTS:
        out.append("Choose the direction: tailwind, headwind or mixed.")
    if r.get("strength") not in STRENGTHS:
        out.append("Choose how direct the link is: strong, moderate or weak.")
    target = None
    if company is None and "symbol" in r:
        out.append("No listed company has this symbol in FinLit's classification.")
    elif company is None:
        node = find(str(r.get("level") or ""), str(r.get("nse_code") or ""))
        if not node:
            out.append("Choose an NSE sector, industry or basic industry that exists at that level.")
        else:
            target = node["name"]
    else:
        target = company
    if "basis" in r and r.get("basis") not in BASES:
        out.append("Choose why this company differs: exporter, importer, overseas business or business model.")
    for p in (_len("What tends to happen", r.get("tends") or "", *TENDS_CHARS), _len("The reason", r.get("why") or "", *WHY_CHARS)):
        if p:
            out.append(p)
    if len(clean(r.get("caveat"))) > NOTE_CHARS:
        out.append(f"The caveat is longer than {NOTE_CHARS} characters.")
    sources = list(r.get("sources") or [])
    if len(sources) > SOURCES_MAX:
        out.append(f"At most {SOURCES_MAX} sources.")
    out += source_problems(sources)
    if need_sources and not sources:
        out.append("A company note needs its own source: a dated https page (annual report, investor page) that shows the fact.")
    if move is not None and target is not None:
        sentence = company_line(move, target, r.get("tends") or "") if company is not None else rule_line(move, target, r.get("tends") or "")
        for text in (sentence, clean(r.get("why")), clean(r.get("caveat"))):
            hit = wording_problems(text)
            if hit:
                out.append(f"\"{hit[0]}\" reads as advice; a rule describes a tendency, never what to do.")
    return out


def card_problems(c: Mapping[str, Any]) -> List[str]:
    out = []
    p = _len("The move", c.get("move") or "", *MOVE_CHARS)
    if p:
        out.append(p)
    if len(clean(c.get("note"))) > NOTE_CHARS:
        out.append(f"The note is longer than {NOTE_CHARS} characters.")
    sources = list(c.get("sources") or [])
    if len(sources) < 2:
        out.append("A driver card needs at least two dated https sources.")
    out += source_problems(sources)
    for text in (clean(c.get("move")), clean(c.get("note"))):
        hit = wording_problems(text)
        if hit:
            out.append(f"\"{hit[0]}\" reads as advice; the library describes, never advises.")
    return out


# ------------------------------------------------------------------------------------------------ the seed
def _nse_industries() -> Dict[str, Tuple[str, str]]:
    from ..sector_api import _nse_classes
    try:
        return _nse_classes()
    except Exception:   # the file ships with the code; a test without it sees no companies
        return {}


def seed_rules() -> List[Dict[str, Any]]:
    """The seeded rules with their NSE codes (a target that does not resolve has nse_code None; validate() reports it)."""
    out = []
    for r in D.RULES:
        node = find(r["level"], r["name"])
        code = node["code"] if node else None
        out.append({**r, "nse_code": code, "seed_key": f"{r['driver']}|{r['channel']}|{r['level']}|{code or r['name']}", "sources": []})
    return out


def seed_company_rules() -> List[Dict[str, Any]]:
    return [{**c, "sources": list(c["sources"]), "seed_key": f"{c['driver']}|{c['channel']}|{c['symbol']}"} for c in D.COMPANY_RULES]


def validate() -> List[str]:
    """Problems with the seed (empty: none). CI runs this; sync_seed refuses a seed with problems."""
    out: List[str] = []
    drivers = {d["code"]: d for d in DRIVERS}
    channels = {c["code"] for c in D.CHANNELS}
    mechs = {m[0] for m in D.MECHANISMS}
    if len(channels) != len(D.CHANNELS):
        out.append("a channel code is used twice")
    for c in D.CHANNELS:
        if c["mechanism"] not in mechs:
            out.append(f"channel {c['code']}: mechanism {c['mechanism']!r}")
        if wording_problems(c["line"]):
            out.append(f"channel {c['code']}: wording {wording_problems(c['line'])}")
    for code in drivers:
        if code not in D.DRIVER_NOTES:
            out.append(f"driver {code}: no library card")
    for code, n in D.DRIVER_NOTES.items():
        if code not in drivers:
            out.append(f"library card {code}: no such driver")
        for p in card_problems(n):
            out.append(f"driver {code}: {p}")
    used = {r["driver"] for r in D.RULES}
    for code in drivers:
        if code not in used:
            out.append(f"driver {code}: no channel")
    seen = set()
    for r in seed_rules():
        if r["nse_code"] is None:
            out.append(f"rule {r['seed_key']}: {r['name']!r} is not an NSE {r['level']}")
            continue
        if r["seed_key"] in seen:
            out.append(f"rule {r['seed_key']}: twice")
        seen.add(r["seed_key"])
        move = (D.DRIVER_NOTES.get(r["driver"]) or {}).get("move")
        for p in problems(r, move, channels):
            out.append(f"rule {r['seed_key']}: {p}")
    known = _nse_industries()
    for c in seed_company_rules():
        if c["symbol"] not in known:
            out.append(f"company note {c['seed_key']}: {c['symbol']} is not in NSE's industry list")
        move = (D.DRIVER_NOTES.get(c["driver"]) or {}).get("move")
        for p in problems(c, move, channels, company=c["symbol"], need_sources=True):
            out.append(f"company note {c['seed_key']}: {p}")
    return out


_RULE_FIELDS = ("driver", "channel", "level", "nse_code", "effect", "tends", "why", "strength", "caveat", "sources")
_CO_FIELDS = ("driver", "channel", "symbol", "effect", "tends", "why", "basis", "strength", "caveat", "sources")


def snapshot(row: Mapping[str, Any], fields: Iterable[str]) -> Dict[str, Any]:
    out = {}
    for f in (*fields, "status", "version"):
        v = row.get(f)
        if f == "sources" and isinstance(v, (str, bytes)):
            v = jsonx.loads(v)
        out[f] = list(v) if f == "sources" and v is not None else v
    return out


def _j(v: Any) -> str:
    return jsonx.dumps(v).decode()


async def write_version(conn, kind: str, ref: str, version: int, action: str, snap: Dict[str, Any], actor: str, reason: str = "") -> None:
    await conn.execute("INSERT INTO driver_rule_versions (kind, ref, version, action, snapshot, reason, actor) VALUES ($1, $2, $3, $4, $5::jsonb, $6, $7)",
                       kind, ref, version, action, _j(snap), reason[:300], actor)


def _stamp() -> str:
    body = jsonx.dumps([D.VERSION, D.CHANNELS, D.DRIVER_NOTES, D.RULES, D.COMPANY_RULES], default=list)
    return D.VERSION + ":" + hashlib.sha1(body, usedforsecurity=False).hexdigest()[:16]     # a change stamp, not security


async def _sync_rules(conn, kind: str, table: str, fields: Tuple[str, ...], seeds: List[Dict[str, Any]]) -> int:
    old = {r["seed_key"]: dict(r) for r in await conn.fetch(f"SELECT * FROM {table} WHERE seed_key IS NOT NULL")}   # nosec B608 - fixed table name
    n = 0
    cols = ", ".join(fields)
    for s in seeds:
        vals = [(_j(s[f]) if f == "sources" else s[f]) for f in fields]
        o = old.get(s["seed_key"])
        if o is None:
            ph = ", ".join(f"${i}::jsonb" if f == "sources" else f"${i}" for i, f in enumerate(fields, 2))
            row = await conn.fetchrow(
                f"INSERT INTO {table} (seed_key, {cols}, origin, created_by, updated_by) VALUES ($1, {ph}, 'seed', 'seed', 'seed') "   # nosec B608
                f"ON CONFLICT DO NOTHING RETURNING *", s["seed_key"], *vals)
            if row:
                await write_version(conn, kind, str(row["id"]), 1, "seed", snapshot(dict(row), fields), "seed")
                n += 1
            continue
        if o["edited"]:
            continue                       # an editor's version stands
        want = snapshot({**s, "status": "active", "version": o["version"]}, fields)
        if want == snapshot(o, fields):
            continue
        sets = ", ".join(f"{f} = ${i}::jsonb" if f == "sources" else f"{f} = ${i}" for i, f in enumerate(fields, 2))
        row = await conn.fetchrow(f"UPDATE {table} SET {sets}, status = 'active', version = version + 1, updated_by = 'seed', updated_at = now() "   # nosec B608
                                  f"WHERE id = $1 RETURNING *", o["id"], *vals)
        await write_version(conn, kind, str(row["id"]), row["version"], "seed", snapshot(dict(row), fields), "seed")
        n += 1
    keys = [s["seed_key"] for s in seeds]
    for o in old.values():                  # dropped from the seed and never edited: retired, kept
        if o["seed_key"] not in keys and not o["edited"] and o["status"] != "retired":
            row = await conn.fetchrow(f"UPDATE {table} SET status = 'retired', version = version + 1, updated_at = now() WHERE id = $1 RETURNING *", o["id"])  # nosec B608
            await write_version(conn, kind, str(row["id"]), row["version"], "seed-retire", snapshot(dict(row), fields), "seed")
            n += 1
    return n


async def sync_seed(pool) -> int:
    """On every start: the channels, the driver cards and the seeded rules. A card or rule an editor changed keeps the editor's version. Returns the
    number of rows written (0 when the seed has not changed since the last start). Never raises."""
    try:
        bad = validate()
        if bad:
            log.error("world channels seed not synced, %d problem(s): %s", len(bad), "; ".join(bad[:5]))
            return 0
        stamp = _stamp()
        async with pool.acquire() as conn:
            same = await conn.fetchval("SELECT value FROM world_meta WHERE key = $1", SEED_META) == stamp
            if same and await conn.fetchval("SELECT count(*) FROM driver_sector_rules WHERE seed_key IS NOT NULL"):
                return 0
            n = 0
            async with conn.transaction():
                await conn.executemany(
                    """INSERT INTO world_channels (code, name, mechanism, line, sort, status, updated_at) VALUES ($1, $2, $3, $4, $5, 'active', now())
                       ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, mechanism = EXCLUDED.mechanism, line = EXCLUDED.line, sort = EXCLUDED.sort,
                       status = 'active', updated_at = now()""",
                    [(c["code"], c["name"], c["mechanism"], c["line"], i) for i, c in enumerate(D.CHANNELS)])
                await conn.execute("UPDATE world_channels SET status = 'retired' WHERE NOT (code = ANY($1::text[]))", [c["code"] for c in D.CHANNELS])
                cards = {r["driver"]: dict(r) for r in await conn.fetch("SELECT * FROM driver_library")}
                for code, c in D.DRIVER_NOTES.items():
                    o = cards.get(code)
                    want = {"move": c["move"], "series": c["series"], "note": c["note"], "sources": list(c["sources"])}
                    if o and (o["edited"] or {k: (_sources(o[k]) if k == "sources" else o[k]) for k in want} == {**want, "sources": _sources(want["sources"])}):
                        continue           # an editor's card stands; an unchanged card is not written again
                    row = await conn.fetchrow(
                        """INSERT INTO driver_library (driver, move, series, note, sources, reviewed_at, updated_by) VALUES ($1, $2, $3, $4, $5::jsonb, $6, 'seed')
                           ON CONFLICT (driver) DO UPDATE SET move = EXCLUDED.move, series = EXCLUDED.series, note = EXCLUDED.note, sources = EXCLUDED.sources,
                           version = driver_library.version + 1, updated_by = 'seed', updated_at = now() RETURNING *""",
                        code, c["move"], c["series"], c["note"], _j(list(c["sources"])), datetime.fromisoformat(D.SEEN + "T12:00:00+05:30"))
                    await write_version(conn, "driver", code, row["version"], "seed", snapshot(dict(row), ("move", "series", "note", "sources")), "seed")
                    n += 1
                n += await _sync_rules(conn, "sector", "driver_sector_rules", _RULE_FIELDS, seed_rules())
                n += await _sync_rules(conn, "company", "driver_company_rules", _CO_FIELDS, seed_company_rules())
                await conn.execute("INSERT INTO world_meta (key, value, updated_at) VALUES ($1, $2, now()) "
                                   "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value, updated_at = now()", SEED_META, stamp)
        return n
    except Exception:
        log.exception("world channels: seed sync failed; the tables keep their last rows")
        return 0


# ------------------------------------------------------------------------------------------------ the library as the routes serve it
def _sources(v: Any) -> List[Dict[str, Any]]:
    v = jsonx.loads(v) if isinstance(v, (str, bytes)) else (v or [])
    return [{"title": s.get("title"), "url": s.get("url"), "publisher": s.get("publisher") or "", "date": s.get("date")} for s in v]


def _iso(v: Optional[datetime]) -> Optional[str]:
    return v.astimezone(timezone.utc).isoformat() if v else None


async def company_counts(conn) -> Dict[str, Dict[str, int]]:
    """Listed companies per NSE name at each level, from company_classification (keys: taxonomy.key of the name)."""
    out: Dict[str, Dict[str, int]] = {lv: {} for lv in LEVELS}
    try:
        rows = await conn.fetch("SELECT sector, industry, basic_industry, count(*) AS n FROM company_classification GROUP BY 1, 2, 3")
    except Exception:   # the classification is a convenience here: the counts then read as unknown
        return out
    for r in rows:
        for lv in LEVELS:
            if r[lv]:
                k = tx.key(r[lv])
                out[lv][k] = out[lv].get(k, 0) + int(r["n"])
    return out


def pulse_groups() -> Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]:
    """Sector Pulse's groups from the live board: NSE industry -> group, NSE sector -> group (keys: taxonomy.key). Empty when no board is loaded."""
    try:
        from .. import sector_data as sd
        from ..sector_api import _group_maps
        rel = sd.live_release()
        board = sd.read_json(rel / "sectors" / "_board.json") if rel else None
        if not board:
            return {}, {}
        by_ind, by_sec = _group_maps(board)
        return {tx.key(k): v for k, v in by_ind.items()}, {tx.key(k): v for k, v in by_sec.items()}
    except Exception:   # the link is a convenience: the rule shows without it
        return {}, {}


def pulse_link(node: Mapping[str, Any], groups: Tuple[Dict[str, Dict[str, str]], Dict[str, Dict[str, str]]]) -> Optional[Dict[str, str]]:
    by_ind, by_sec = groups
    if node["level"] == "sector":
        g = by_sec.get(tx.key(node["name"]))
        return {**g, "show": "sectors"} if g else None
    g = by_ind.get(tx.key(node["industry"])) or by_sec.get(tx.key(node["sector"]))
    return {**g, "show": ""} if g else None


async def reading(conn, series: Optional[str], now: datetime) -> Optional[Dict[str, Any]]:
    """The driver's latest figure from the world data store (Part 1): the tracker row of the same key, picked through its source chain, with the
    change over about a month. None when the driver has no series; {"why": ...} when the row has no figure."""
    if not series:
        return None
    from .. import global_markets as gm
    from . import markets as store_
    row = next((s for s in gm.SERIES if s["key"] == series), None)
    if not row:
        return None
    stored = await store_.load(conn, {sym for _, sym in row["chain"]}, now.date() - timedelta(days=READING_DAYS))
    reg = await store_.register(conn)
    p = store_.pick(row["chain"], stored, reg, fred_of=gm.FRED_OF.get(series), now=now)
    base = {"key": series, "label": row["label"], "unit": row["unit"]}
    if not p["points"]:
        return {**base, "value": None, "why": p["why"]}
    last_d, last_v = p["points"][-1]
    month_ago = last_d - timedelta(days=30)
    earlier = [pt for pt in p["points"] if pt[0] <= month_ago]
    ref = earlier[-1] if earlier else p["points"][0]
    change = None if ref[0] == last_d else (round(last_v - ref[1], 3) if row["unit"] == "%" else round((last_v / ref[1] - 1) * 100, 2) if ref[1] else None)
    return {**base, "value": round(last_v, 4), "asOf": last_d.isoformat(), "since": ref[0].isoformat() if ref[0] != last_d else None,
            "change": change, "changeUnit": "points" if row["unit"] == "%" else "%", "source": p["source"], "delay": p["delay"], "why": None}


def _rule_json(r: Mapping[str, Any], node: Mapping[str, Any], move: str, counts, groups) -> Dict[str, Any]:
    lv = node["level"]
    return {"id": r["id"], "channel": r["channel"], "level": lv, "levelLabel": LEVEL_LABEL[lv], "code": node["code"], "name": node["name"],
            "sector": node["sector"], "industry": node.get("industry"), "macroSector": node["macroSector"], "effect": r["effect"],
            "effectLabel": EFFECT_LABEL[r["effect"]], "tends": clean(r["tends"]), "why": clean(r["why"]), "line": rule_line(move, node["name"], r["tends"]),
            "strength": r["strength"], "strengthLabel": STRENGTH_LABEL[r["strength"]], "caveat": clean(r["caveat"]), "sources": _sources(r["sources"]),
            "companies": counts.get(lv, {}).get(tx.key(node["name"])), "pulse": pulse_link(node, groups), "version": r["version"],
            "updatedAt": _iso(r["updated_at"])}


def _company_json(r: Mapping[str, Any], name: str, industry: Optional[str], move: str) -> Dict[str, Any]:
    return {"id": r["id"], "channel": r["channel"], "symbol": r["symbol"], "name": name, "industry": industry, "effect": r["effect"],
            "effectLabel": EFFECT_LABEL[r["effect"]], "tends": clean(r["tends"]), "why": clean(r["why"]), "line": company_line(move, name, r["tends"]),
            "basis": r["basis"], "basisLabel": BASIS_LABEL[r["basis"]], "strength": r["strength"], "strengthLabel": STRENGTH_LABEL[r["strength"]],
            "caveat": clean(r["caveat"]), "sources": _sources(r["sources"]), "version": r["version"], "updatedAt": _iso(r["updated_at"])}


async def library(pool, now: Optional[datetime] = None) -> Dict[str, Any]:
    """The whole library: drivers (each with its card, reading, channels and the rules under them, company notes and related event types), the
    channels, and the reverse index by NSE sector. Only active rules whose driver, channel and target exist are shown."""
    now = now or datetime.now(timezone.utc)
    ns = nodes()
    groups = pulse_groups()
    async with pool.acquire() as conn:
        drivers = [dict(r) for r in await conn.fetch("SELECT * FROM world_drivers WHERE status = 'active' ORDER BY sort, code")]
        cards = {r["driver"]: dict(r) for r in await conn.fetch("SELECT * FROM driver_library")}
        chans = [dict(r) for r in await conn.fetch("SELECT * FROM world_channels WHERE status = 'active' ORDER BY sort, code")]
        rules = [dict(r) for r in await conn.fetch("SELECT * FROM driver_sector_rules WHERE status = 'active' ORDER BY id")]
        cos = [dict(r) for r in await conn.fetch("SELECT * FROM driver_company_rules WHERE status = 'active' ORDER BY id")]
        events = [dict(r) for r in await conn.fetch("SELECT code, name, family, drivers FROM event_types WHERE status = 'active' ORDER BY sort")]
        counts = await company_counts(conn)
        syms = sorted({c["symbol"] for c in cos})
        names = {r["symbol"]: r["name"] for r in await conn.fetch("SELECT symbol, name FROM companies WHERE symbol = ANY($1::text[])", syms)} if syms else {}
        cls = {r["symbol"]: r["industry"] for r in await conn.fetch("SELECT symbol, industry FROM company_classification WHERE symbol = ANY($1::text[])", syms)} if syms else {}
        readings = {}
        for d in drivers:
            series = (cards.get(d["code"]) or {}).get("series")
            try:
                readings[d["code"]] = await reading(conn, series, now)
            except Exception:   # a reading is a convenience: the card shows without it
                log.warning("world channels: reading for %s failed", d["code"], exc_info=True)
                readings[d["code"]] = None
    chan_by = {c["code"]: c for c in chans}
    nse_file = _nse_industries()
    out_drivers = []
    by_sector: Dict[str, Dict[str, Any]] = {}
    for d in drivers:
        card = cards.get(d["code"])
        if not card:
            continue
        move = card["move"]
        mine = [r for r in rules if r["driver"] == d["code"] and r["channel"] in chan_by and ns.get(r["nse_code"], {}).get("level") == r["level"]]
        mine_cos = [c for c in cos if c["driver"] == d["code"] and c["channel"] in chan_by]
        ch_out = []
        for c in chans:
            rs = [_rule_json(r, ns[r["nse_code"]], move, counts, groups) for r in mine if r["channel"] == c["code"]]
            cs = []
            for x in mine_cos:
                if x["channel"] != c["code"]:
                    continue
                ind = cls.get(x["symbol"]) or (nse_file.get(x["symbol"]) or (None,))[0]
                cs.append(_company_json(x, names.get(x["symbol"]) or x["symbol"], ind, move))
            if not rs and not cs:
                continue
            rs.sort(key=lambda r: (EFFECTS.index(r["effect"]), STRENGTHS.index(r["strength"]), r["name"]))
            ch_out.append({"code": c["code"], "name": c["name"], "line": c["line"], "mechanism": c["mechanism"],
                           "mechanismLabel": MECHANISM_LABEL.get(c["mechanism"], c["mechanism"]), "rules": rs, "companies": cs})
        flat = [r for c in ch_out for r in c["rules"]]
        sectors = sorted({r["sector"] for r in flat})
        for r in flat:
            s = by_sector.setdefault(r["sector"], {"sector": r["sector"], "macroSector": r["macroSector"], "rules": []})
            s["rules"].append({"driver": d["code"], "driverName": d["name"], "channel": r["channel"], "channelName": chan_by[r["channel"]]["name"],
                               "level": r["level"], "name": r["name"], "effect": r["effect"], "strength": r["strength"], "line": r["line"]})
        out_drivers.append({
            "code": d["code"], "name": d["name"], "family": d["family"], "familyLabel": FAMILY_LABEL.get(d["family"], d["family"]),
            "cadence": d["cadence"], "what": d["what"], "move": move, "moveLine": f"When {move}", "note": clean(card["note"]),
            "sources": _sources(card["sources"]), "reviewedBy": "FinLit team",   # who reviewed it is kept in the versions and the audit log, never shown to readers
            "reviewedAt": _iso(card["reviewed_at"]),
            "version": card["version"], "reading": readings.get(d["code"]), "channels": ch_out,
            "counts": {"channels": len(ch_out), "targets": len(flat), "sectors": len(sectors), "companies": sum(len(c["companies"]) for c in ch_out),
                       **{e: sum(1 for r in flat if r["effect"] == e) for e in EFFECTS}},
            "sectors": sectors,
            "events": [{"code": e["code"], "name": e["name"]} for e in events if d["code"] in (e["drivers"] or [])],
        })
    for s in by_sector.values():
        s["rules"].sort(key=lambda r: (r["driverName"], EFFECTS.index(r["effect"])))
        s["counts"] = {"drivers": len({r["driver"] for r in s["rules"]}), **{e: sum(1 for r in s["rules"] if r["effect"] == e) for e in EFFECTS}}
    return {"drivers": out_drivers,
            "channels": [{"code": c["code"], "name": c["name"], "line": c["line"], "mechanism": c["mechanism"],
                          "mechanismLabel": MECHANISM_LABEL.get(c["mechanism"], c["mechanism"]),
                          "rules": sum(1 for d in out_drivers for ch in d["channels"] if ch["code"] == c["code"] for _ in ch["rules"])} for c in chans],
            "mechanisms": [{"code": m, "name": n, "line": line} for m, n, line in D.MECHANISMS],
            "sectors": sorted(by_sector.values(), key=lambda s: s["sector"]),
            "labels": {"effect": EFFECT_LABEL, "effectLine": EFFECT_LINE, "strength": STRENGTH_LABEL, "level": LEVEL_LABEL, "basis": BASIS_LABEL},
            "counts": {"drivers": len(out_drivers), "rules": sum(d["counts"]["targets"] for d in out_drivers),
                       "companies": sum(d["counts"]["companies"] for d in out_drivers), "sectors": len(by_sector)},
            "reverseNote": REVERSE_NOTE, "disclaimer": DISCLAIMER, "asOf": now.isoformat()}


# ------------------------------------------------------------------------------------------------ the admin bell
async def alerts(pool, now: datetime) -> List[tuple]:
    """A driver card whose last review is older than REVIEW_DAYS (the plan's review reminder for stale rules)."""
    cut = now - timedelta(days=REVIEW_DAYS)
    async with pool.acquire() as conn:
        rows = await conn.fetch("SELECT l.driver, l.reviewed_at, d.name FROM driver_library l JOIN world_drivers d ON d.code = l.driver "
                                "WHERE d.status = 'active' AND l.reviewed_at < $1 ORDER BY l.reviewed_at", cut)
    if not rows:
        return []
    names = ", ".join(f"{r['name']} ({r['reviewed_at'].date().isoformat()})" for r in rows[:6]) + (f" and {len(rows) - 6} more" if len(rows) > 6 else "")
    return [("world-drivers-review", f"Driver library: {len(rows)} driver card(s) not reviewed for {REVIEW_DAYS} days",
             f"These driver cards were last reviewed more than {REVIEW_DAYS} days ago: {names}. Read each card's rules and sources again in Console > "
             f"Driver rules and press \"Mark reviewed\" (docs/WORLD.md, Part 9).")]
