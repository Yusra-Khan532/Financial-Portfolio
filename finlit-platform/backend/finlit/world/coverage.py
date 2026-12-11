"""GDELT coverage and tone (Global Desk Part 5, docs/WORLD.md, task #579; D37 to D40): how widely each entity and driver is covered in the
world's online news, by how many outlets, and in what tone. Ported from the Trading Lab's lab-global-tone work (lab/gtone.py on that branch,
never merged): its DOC API client (one call at a time, 7 s apart, a pause after a 429), its timeline parser and its comparisons (a day's tone
against the topic's own last 90 days, a day's volume against its usual day) now serve Part 2's drivers and entities instead of fourteen topics.

Where the counts come from (D37): GDELT 2.0's 15-minute Global Knowledge Graph files (world/gdelt.py), English and translingual, not the
rate-limited DOC API. Each article is linked (D38):
  * entities: Part 2's matcher on the page title (exact and normalised links only; English titles only), GDELT's organisation names when they are one entity's alias
    and need no context word, and the article's main country (the country most of its places are in);
  * drivers: a company, central bank, body or factor of the driver named in the title (world_drivers.entities and entities.drivers), a title
    phrase of the driver (DRIVER_RULES; English titles only), or the driver's GDELT themes mentioned at least THEME_MIN times. Where a driver is about one place (the RBI, India's
    CPI, the Fed) its themes count only in articles placed there, and so do its generic phrases ("rate cut", "earnings").
Per entity or driver and IST day (world_coverage_daily, migration 187): articles, articles from the translingual file, outlets (distinct web
domains), and tone as a sum and a sum of squares, so the average and the spread (standard deviation) are exact however many files are added.
A file is counted once (world_gdelt_slices, in the same transaction), so a day can also say how many of its 96 files were read.

The DOC API stays as the enrichment (D39): once a UTC day per driver, its search's daily article count and average tone over the last 3 months
(world_tone_doc), at most DOC_PER_RUN drivers a run, PACE seconds apart (GDELT asks for one request every 5 s). It gives a driver its 90-day
context from the first day; the two counts are never mixed.

Part 4's media lane (task #587, D53) takes its GDELT articles from this same pass: each linked row is offered to world/media.GkgPicker while
the file is counted, and once the file is stored (counted for the first time) the picked rows are written as media items (media.store_gkg).
A failure there is noted on the lane's result and never fails the count.

Tone is GDELT's machine score of an article's wording, from -100 (extremely negative) to +100, in practice mostly between -10 and +10. It
describes what was published; it says nothing about where prices go next.

    GET /api/world/tone                public: every driver's coverage and tone (the latest complete day against its last 30, today so far, a
                                       30-day line), the files read today, the credit line; cached in Redis for 5 minutes
    GET /api/world/tone?entity=co:TCS  the same for one entity
"""
from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from datetime import date, datetime, timedelta, timezone
from statistics import mean
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple

import httpx
from .. import jsonx
from fastapi import APIRouter, Request, Response

from . import entity_data as D
from . import gdelt as G
from . import matcher as M
from . import media
from .adapters.base import SourceError
from .adapters.http import Http
from .entities import norm, phrase_in, tokens
from .resolver import PUBLIC_CACHE, _failed, _succeeded

log = logging.getLogger("finlit.world.coverage")
router = APIRouter(prefix="/api/world")

IST = G.IST
LANES = ("en", "tl")
WINDOW_H = 12               # files older than this that were never read are left (the day says how many of its 96 it has)
PER_LANE = 4                # at most this many files a lane a run (newest first): a missed hour is caught up in about two runs
COMPLETE = 90               # a day with at least this many of its 96 English files counts as complete for comparisons
THEME_MIN = 3               # a driver's GDELT themes must be mentioned at least this often in an article (2 let passing mentions in; seen on 7 Dec 2026 files)
KEEP_DAYS = 400
HISTORY_DAYS = 30           # "its 30-day average"
MIN_HISTORY = 7             # fewer complete days than this: no comparison is made
CACHE_KEY = "world:tone:v1"
CACHE_S = 300
ORGS_KEY = "world:gdelt:orgs:"           # + IST day: a Redis hash of India-story organisation names -> articles (Part 2 reads it nightly)
ORGS_TTL = 4 * 86400
CREDIT = ("Computed by FinLit from the GDELT Project's 15-minute Global Knowledge Graph files (English and translingual), "
          "https://www.gdeltproject.org/.")
DOC_CREDIT = "Source: the GDELT Project's DOC 2.0 API (https://www.gdeltproject.org/), English-language articles."
ABOUT = ("Articles: news articles GDELT saw that name the driver or company. Outlets: the different web sites they came from. Tone: GDELT's "
         "machine score of each article's wording, from negative to positive (mostly between -10 and +10); the average and its spread across "
         "articles. These figures describe coverage; they say nothing about where prices go next.")
DISCLAIMER = "Describes news coverage only; not a recommendation. Information only, not investment advice."


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------------------------------------ the drivers' rules (D38)
# code -> themes (GDELT GKG theme names, from GDELT's theme lookup), title phrases, places (FIPS country codes) the themes need, and whether the
# phrases need those places too ("strict": the phrase alone is too general, as "rate cut" or "earnings"). Every driver in entity_data.DRIVERS has
# a rule (tests/test_world_coverage.py), so a new driver is never silently left uncounted.
DRIVER_RULES: Dict[str, Dict[str, Any]] = {
    "rbi-policy": dict(themes=("ECON_CENTRALBANK", "ECON_INTEREST_RATES", "EPU_CATS_MONETARY_POLICY", "WB_444_MONETARY_POLICY"),
                       phrases=("repo rate", "monetary policy committee", "rbi policy", "rate cut", "rate hike", "policy rate", "crr"), where=("IN",), strict=True),
    "india-cpi": dict(themes=("ECON_INFLATION", "WB_442_INFLATION"),
                      phrases=("retail inflation", "cpi inflation", "consumer price index", "food inflation", "inflation"), where=("IN",), strict=True),
    "india-gdp": dict(themes=("WB_1444_GROWTH_MONITORING",), phrases=("gdp", "gva", "economic growth", "gross domestic product"), where=("IN",), strict=True),
    "us-fed": dict(themes=("ECON_CENTRALBANK", "ECON_INTEREST_RATES", "EPU_CATS_MONETARY_POLICY"),
                   phrases=("federal reserve", "fomc", "fed chair", "fed rate", "fed funds", "rate cut", "rate hike"), where=("US",), strict=True),
    "crude-oil": dict(themes=("ECON_OILPRICE",), phrases=("crude", "oil price", "oil prices", "brent crude", "brent oil", "wti")),
    "rupee": dict(themes=("ECON_CURRENCY_EXCHANGE_RATE",), phrases=("rupee", "usd inr", "forex reserves", "forex reserve"), where=("IN",)),
    "fpi-flows": dict(themes=("ECON_FOREIGNINVEST",), phrases=("fpi", "fpis", "fii", "fiis", "foreign portfolio", "foreign investors"), where=("IN",), strict=True),
    "union-budget": dict(themes=("EPU_POLICY_BUDGET", "ECON_BUDGET_DEFICIT"), phrases=("union budget", "fiscal deficit", "interim budget", "budget"),
                         where=("IN",), strict=True),
    "monsoon": dict(themes=("NATURAL_DISASTER_MONSOON",), phrases=("monsoon", "imd", "rainfall", "el nino", "la nina", "kharif", "rabi"), where=("IN",)),
    "earnings-season": dict(themes=("ECON_EARNINGSREPORT",), phrases=("quarterly results", "q1 results", "q2 results", "q3 results", "q4 results",
                                                                     "net profit", "earnings", "results"), where=("IN",), strict=True),
    "geopolitical-shock": dict(themes=("SANCTIONS", "CEASEFIRE", "BLOCKADE"),       # not ARMEDCONFLICT or the word "war": both caught anniversaries and sport
                               phrases=("missile", "missiles", "airstrike", "airstrikes", "air strike", "air strikes", "sanctions", "ceasefire",
                                        "invasion", "drone attack", "drone strike", "military strike")),
    "sebi-rules": dict(themes=("EPU_CATS_FINANCIAL_REGULATION", "WB_1918_SECURITIES_MARKETS"), phrases=("sebi",), where=("IN",)),
    "us-yields": dict(themes=(), phrases=("treasury yield", "treasury yields", "bond yields", "10 year yield", "us yields", "treasuries"), where=("US",)),
    "broad-dollar": dict(themes=("ECON_WORLDCURRENCIES_US_DOLLAR", "ECON_WORLDCURRENCIES_US_DOLLARS"),
                         phrases=("dollar index", "dxy", "greenback", "us dollar", "dollar strength")),
    "gas-lng": dict(themes=(), phrases=("lng", "natural gas", "henry hub", "gas prices", "gas price", "gas supply")),
    "gold": dict(themes=("ECON_GOLDPRICE",), phrases=("gold price", "gold prices", "bullion", "gold imports", "gold rate", "gold rates")),
    "palm-oil": dict(themes=(), phrases=("palm oil", "edible oil", "edible oils", "soybean oil", "soyoil", "sunflower oil")),
    "base-metals": dict(themes=("WB_2934_COPPER", "WB_2935_NICKEL", "WB_2933_ZINC"),
                        phrases=("copper", "aluminium", "aluminum", "zinc", "nickel", "lme", "base metals")),
    "china-steel": dict(themes=(), phrases=("steel", "iron ore", "anti dumping", "safeguard duty"), where=("CH", "IN"), strict=True),
    "china-api": dict(themes=(), phrases=("active pharmaceutical ingredient", "active pharmaceutical ingredients",
                                                                    "key starting materials", "bulk drug", "bulk drugs", "drug intermediates"), where=("CH",)),
    "us-tariffs": dict(themes=("ECON_TRADE_DISPUTE", "EPU_CATS_TRADE_POLICY"),
                       phrases=("tariff", "tariffs", "trade war", "trade deal", "section 301", "section 232", "reciprocal tariff"), where=("US",)),
    "eu-cbam": dict(themes=(), phrases=("cbam", "carbon border")),
    "shipping-chokepoints": dict(themes=("MARITIME_INCIDENT", "MARITIME_PIRACY"),
                                 phrases=("red sea", "hormuz", "suez", "houthi", "houthis", "bab el mandeb", "freight rates"),
                                 where=("YM", "IR", "EG", "MU", "DJ", "SA")),
    "usfda": dict(themes=(), phrases=("usfda", "us fda", "fda", "warning letter", "import alert", "form 483", "anda"), where=("IN",), strict=True),
    "it-peers": dict(themes=("WB_2098_OUTSOURCING",), phrases=("it services", "deal wins", "client spending", "discretionary spending"), where=("IN", "US")),
    "ai-capex": dict(themes=(), phrases=("artificial intelligence", "ai", "data centre", "data centres", "data center", "data centers", "gpu", "gpus",
                                         "generative ai", "semiconductor", "semiconductors", "chipmaker")),
    "opec": dict(themes=(), phrases=("opec", "output cut", "production cut", "oil output")),
}

# the entity kinds that carry a driver to an article: a company, central bank, body or factor named in the title. A commodity, currency or
# index word ("Gold Cup", "Brent Venables") and a country or person (every Trump story is not a tariff story) do not; their drivers' phrases do.
DRIVER_KINDS = frozenset(("company", "central_bank", "body", "factor"))

# GDELT's places carry FIPS 10-4 country codes; the entities use ISO 3166 (cty:<ISO>). The countries in Part 2's list.
FIPS_ISO = {
    "IN": "IN", "US": "US", "CH": "CN", "JA": "JP", "UK": "GB", "GM": "DE", "FR": "FR", "RS": "RU", "SA": "SA", "IR": "IR", "IZ": "IQ", "IS": "IL",
    "EG": "EG", "YM": "YE", "ID": "ID", "MY": "MY", "AS": "AU", "CA": "CA", "BR": "BR", "MX": "MX", "KS": "KR", "TW": "TW", "SN": "SG", "AE": "AE",
    "PK": "PK", "BG": "BD", "CE": "LK", "NP": "NP", "SZ": "CH", "SW": "SE", "NO": "NO", "IT": "IT", "SP": "ES", "NL": "NL", "BE": "BE", "EI": "IE",
    "PO": "PT", "TU": "TR", "UP": "UA", "PL": "PL", "SF": "ZA", "NI": "NG", "KE": "KE", "VM": "VN", "TH": "TH", "RP": "PH", "QA": "QA", "KU": "KW",
    "MU": "OM", "BA": "BH", "AR": "AR", "CI": "CL", "CO": "CO", "PE": "PE", "VE": "VE", "NZ": "NZ", "HK": "HK", "AU": "AT", "DA": "DK", "EZ": "CZ",
    "GR": "GR", "HU": "HU", "RO": "RO", "FI": "FI", "KZ": "KZ", "AF": "AF", "BM": "MM", "CB": "KH", "LE": "LB", "SY": "SY", "JO": "JO", "LY": "LY",
    "AG": "DZ", "MO": "MA", "ET": "ET", "GH": "GH", "TZ": "TZ", "BX": "BN", "LA": "LA", "MV": "MV", "BT": "BT", "DJ": "DJ", "AJ": "AZ", "GG": "GE",
}


class Linker:
    """Which entities and drivers one article names (D38)."""

    def __init__(self, d: M.Dictionary, drivers: Iterable[Dict[str, Any]], entity_drivers: Dict[str, Iterable[str]]):
        self.d = d
        self.rules: List[Tuple[str, frozenset, Tuple[str, ...], frozenset, bool]] = []
        known = set()
        for dr in drivers:
            code = dr["code"]
            known.add(code)
            r = DRIVER_RULES.get(code)
            if not r:
                continue
            phrases = tuple(dict.fromkeys(p for p in (norm(x) for x in r["phrases"]) if p))
            self.rules.append((code, frozenset(r["themes"]), phrases, frozenset(r.get("where") or ()), bool(r.get("strict"))))
        kinds = {eid: e.get("kind") for eid, e in d.entities.items()}
        self.ent_drivers: Dict[str, Set[str]] = {}
        for eid, codes in entity_drivers.items():
            if kinds.get(eid) not in DRIVER_KINDS:
                continue
            self.ent_drivers.setdefault(eid, set()).update(c for c in codes if c in known)
        self.countries = {f: f"cty:{iso}" for f, iso in FIPS_ISO.items() if f"cty:{iso}" in d.entities}
        self._org: Dict[str, Optional[str]] = {}

    def org(self, name: str) -> Optional[str]:
        """GDELT's organisation name (lower case) as one entity: an active alias of exactly one entity that needs no context word."""
        if name in self._org:
            return self._org[name]
        out = None
        key = M._strip(" ".join(t.norm for t in tokens(name)))
        if len(key) >= 4 and key not in M.NOT_NAMES:
            cands = self.d.index.get(key) or []
            ids = {a.entity_id for a in cands}
            if len(ids) == 1 and not any(a.ctx or a.avoid for a in cands):
                out = next(iter(ids))
        if len(self._org) < 50_000:
            self._org[name] = out
        return out

    def link(self, r: G.Row) -> Tuple[Set[str], Set[str]]:
        """(entity ids, driver codes). A title in another language (the translingual file) is not matched: everyday words collide with names
        and phrases there ("ai" is Italian for "to the", "el niño" Spanish for "the child"); GDELT's themes, organisations and places are read
        from its English translation, so those still link it."""
        ents: Set[str] = set()
        padded = ""
        drivers: Set[str] = set()
        if r.title and r.lang == "en":
            res = self.d.match(r.title)
            ents.update(lk.entity_id for lk in res.links if lk.method != "fuzzy")
            padded = " " + norm(r.title) + " "
            for e in ents:              # a driver through its entity only when the title names it (GDELT's organisations list every mention)
                drivers.update(self.ent_drivers.get(e, ()))
        for o in r.orgs[:60]:
            eid = self.org(o)
            if eid:
                ents.add(eid)
        if r.countries:
            top = max(r.countries.values())
            ents.update(self.countries[f] for f, n in r.countries.items() if n == top and f in self.countries)
        for code, themes, phrases, where, strict in self.rules:
            if code in drivers:
                continue
            placed = not where or bool(r.where & where)
            if themes and placed and sum(r.themes.get(t, 0) for t in themes) >= THEME_MIN:
                drivers.add(code)
            elif padded and (placed or not strict) and any(phrase_in(p, padded) for p in phrases):
                drivers.add(code)
        return ents, drivers


async def load_linker(pool) -> Linker:
    d = await M.load(pool)
    async with pool.acquire() as conn:
        drivers = [dict(r) for r in await conn.fetch("SELECT code, entities FROM world_drivers WHERE status = 'active'")]
        tagged = await conn.fetch("SELECT id, drivers FROM entities WHERE status = 'active' AND cardinality(drivers) > 0")
    if not drivers:                     # the start-up sync has not written the taxonomy yet: the curated file
        drivers = [{"code": x["code"], "entities": list(x["entities"])} for x in D.DRIVERS]
    ent_drivers: Dict[str, Set[str]] = {}
    for dr in drivers:
        for e in dr.get("entities") or ():
            ent_drivers.setdefault(e, set()).add(dr["code"])
    for r in tagged:
        ent_drivers.setdefault(r["id"], set()).update(r["drivers"] or ())
    return Linker(d, drivers, ent_drivers)


# ------------------------------------------------------------------------------------------------ counting one file
class Tally:
    """One file's sums per (kind, key)."""

    def __init__(self) -> None:
        self.sums: Dict[Tuple[str, str], List[float]] = {}     # [articles, articles_tl, tone_sum, tone_sq]
        self.domains: Dict[Tuple[str, str], Set[str]] = {}
        self.rows = self.linked = 0
        self.orgs: Dict[str, list] = {}

    def add(self, r: G.Row, ents: Set[str], drivers: Set[str], lane: str) -> None:
        self.rows += 1
        if r.tone is None or not (ents or drivers):
            return
        self.linked += 1
        tl = 1 if lane == "tl" else 0
        for k in [("entity", e) for e in ents] + [("driver", c) for c in drivers]:
            s = self.sums.get(k)
            if s is None:
                s = self.sums[k] = [0, 0, 0.0, 0.0]
            s[0] += 1
            s[1] += tl
            s[2] += r.tone
            s[3] += r.tone * r.tone
            if r.domain:
                self.domains.setdefault(k, set()).add(r.domain)


def count_file(fileobj, linker: Linker, lane: str, picker: Any = None) -> Tally:
    """One file's sums. With a picker (Part 4's media lane, world/media.GkgPicker), each linked row is also offered to it, so the media lane
    takes its articles from this same pass over the file and nothing is downloaded twice."""
    t = Tally()
    for r in G.rows(fileobj):
        ents, drivers = linker.link(r)
        t.add(r, ents, drivers, lane)
        G.count_orgs((r,), into=t.orgs)
        if picker is not None and (ents or drivers):
            picker.offer(r, ents, drivers)
    return t


async def store_file(pool, lane: str, at: datetime, t: Tally, nbytes: int, ms: int) -> bool:
    """Add one file's sums, once (False when it was already counted). One transaction: the file's record, the sums and the outlets."""
    day = G.ist_day(at)
    keys = list(t.sums)
    async with pool.acquire() as conn:
        async with conn.transaction():
            fresh = await conn.fetchval(
                "INSERT INTO world_gdelt_slices (lane, slice_at, day, rows, linked, keys, bytes, ms) VALUES ($1, $2, $3, $4, $5, $6, $7, $8) "
                "ON CONFLICT (lane, slice_at) DO NOTHING RETURNING true", lane, at, day, t.rows, t.linked, len(keys), nbytes, ms)
            if not fresh:
                return False
            if not keys:
                return True
            await conn.execute(
                """INSERT INTO world_coverage_daily AS w (kind, key, day, articles, articles_tl, tone_sum, tone_sq)
                   SELECT k, key, $3::date, a, tl, s, q FROM unnest($1::text[], $2::text[], $4::int[], $5::int[], $6::float8[], $7::float8[])
                       AS u(k, key, a, tl, s, q)
                   ON CONFLICT (kind, key, day) DO UPDATE SET articles = w.articles + EXCLUDED.articles,
                       articles_tl = w.articles_tl + EXCLUDED.articles_tl, tone_sum = w.tone_sum + EXCLUDED.tone_sum,
                       tone_sq = w.tone_sq + EXCLUDED.tone_sq, updated_at = now()""",
                [k[0] for k in keys], [k[1] for k in keys], day, [int(t.sums[k][0]) for k in keys], [int(t.sums[k][1]) for k in keys],
                [float(t.sums[k][2]) for k in keys], [float(t.sums[k][3]) for k in keys])
            dk, dkey, dom = [], [], []
            for k, ds in t.domains.items():
                for x in ds:
                    dk.append(k[0])
                    dkey.append(k[1])
                    dom.append(x)
            if dom:
                await conn.execute("INSERT INTO world_coverage_domains (kind, key, day, domain) SELECT k, key, $3::date, d "
                                   "FROM unnest($1::text[], $2::text[], $4::text[]) AS u(k, key, d) ON CONFLICT DO NOTHING", dk, dkey, day, dom)
            await conn.execute(
                """UPDATE world_coverage_daily w SET sources = c.n FROM (
                       SELECT d.kind, d.key, count(*) AS n FROM world_coverage_domains d
                       JOIN unnest($1::text[], $2::text[]) AS u(k, key) ON d.kind = u.k AND d.key = u.key
                       WHERE d.day = $3::date GROUP BY d.kind, d.key) c
                   WHERE w.kind = c.kind AND w.key = c.key AND w.day = $3::date""",
                [k[0] for k in keys], [k[1] for k in keys], day)
    return True


# ------------------------------------------------------------------------------------------------ India organisation names for Part 2
async def add_day_orgs(redis, day: date, counts: Dict[str, list]) -> None:
    """Add one file's India-story organisation names to the IST day's tally in Redis (no write to the database 192 times a day)."""
    if redis is None or not counts:
        return
    try:
        key = ORGS_KEY + day.isoformat()
        pipe = redis.pipeline()
        for name, (n, url) in counts.items():
            pipe.hincrby(key, name, int(n))
            pipe.hsetnx(key + ":ex", name, url[:400])
        pipe.incr(key + ":files")
        for k in (key, key + ":ex", key + ":files"):
            pipe.expire(k, ORGS_TTL)
        await pipe.execute()
    except Exception:
        log.warning("world coverage: could not keep the day's organisation names", exc_info=True)


def _s(v: Any) -> str:
    return v.decode() if isinstance(v, (bytes, bytearray)) else str(v)


async def take_day_orgs(redis: Any, now: Optional[datetime] = None) -> Optional[Dict[str, Any]]:
    """The last complete IST day's organisation names, once (the second ask gets None, so a name is never logged twice): {day, files, counts:
    {name: [articles, example]}}. None when the coverage job has kept none (Part 2 then reads the newest file itself)."""
    r = redis
    if r is None:
        return None
    day = (G.ist_day(now or _now()) - timedelta(days=1)).isoformat()
    key = ORGS_KEY + day
    try:
        if not await r.exists(key):
            return None
        if not await r.set(key + ":read", "1", nx=True, ex=ORGS_TTL):
            return None
        counts = await r.hgetall(key)
        ex = await r.hgetall(key + ":ex")
        files = int(await r.get(key + ":files") or 0)
    except Exception:
        return None
    exs = {_s(k): _s(v) for k, v in (ex or {}).items()}
    return {"day": day, "files": files, "counts": {_s(k): [int(v), exs.get(_s(k), "")] for k, v in (counts or {}).items()}}


# ------------------------------------------------------------------------------------------------ the DOC API enrichment (D39; ported from lab-global-tone)
DOC_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
DOC_UA = {"User-Agent": "FinLit (finlitventures.com) Global Desk coverage", "Accept": "application/json"}
PACE = 7.0                  # seconds between calls (GDELT asks for at most one every 5 s)
BACKOFF = 30.0              # after a 429 or a dropped connection, wait this long, then once more
DOC_PER_RUN = 2             # drivers a run (two calls each), so a 15-minute job spends under a minute here
LANG = " sourcelang:english"
# the search each driver's 90-day context is read with (the Lab's topic searches where one fits: oil, rates, trade, the RBI, the rupee,
# geopolitics, AI; GDELT's DOC syntax: quoted phrases, OR inside brackets)
DOC_QUERIES: Dict[str, str] = {
    "rbi-policy": '("Reserve Bank of India" OR "repo rate" OR "RBI policy")',
    "india-cpi": '("India inflation" OR "retail inflation" OR "India CPI")',
    "india-gdp": '("Indian economy" OR "India economy" OR "India GDP")',
    "us-fed": '("Federal Reserve" OR FOMC OR "Fed rate")',
    "crude-oil": '("oil prices" OR "crude oil" OR Brent)',
    "rupee": 'rupee (India OR Indian OR RBI OR dollar)',
    "fpi-flows": '("foreign portfolio investors" OR "FPI outflows" OR "FPI inflows" OR "foreign investors India")',
    "union-budget": '("Union Budget" OR "India fiscal deficit")',
    "monsoon": '(monsoon India OR "India Meteorological Department")',
    "earnings-season": '(Sensex OR Nifty) (results OR earnings OR "net profit")',
    "geopolitical-shock": '(geopolitical OR sanctions OR ceasefire OR airstrike OR invasion)',
    "sebi-rules": '("Securities and Exchange Board of India" OR SEBI)',
    "us-yields": '("Treasury yields" OR "10-year yield" OR "bond yields")',
    "broad-dollar": '("dollar index" OR greenback OR "US dollar")',
    "gas-lng": '(LNG OR "natural gas prices" OR "Henry Hub")',
    "gold": '("gold prices" OR "gold price" OR bullion)',
    "palm-oil": '("palm oil" OR "edible oil" OR "soybean oil")',
    "base-metals": '(copper OR aluminium OR aluminum OR zinc OR nickel) (prices OR LME)',
    "china-steel": '("steel exports" OR "anti-dumping" OR "safeguard duty" OR "iron ore")',
    "china-api": '("active pharmaceutical ingredients" OR "bulk drugs" OR "key starting materials")',
    "us-tariffs": '(tariff OR tariffs OR "trade war" OR "trade deal")',
    "eu-cbam": '(CBAM OR "carbon border")',
    "shipping-chokepoints": '("Red Sea" OR Hormuz OR "Suez Canal" OR Houthi) shipping',
    "usfda": '(USFDA OR "US FDA") (India OR Indian)',
    "it-peers": '(Accenture OR Cognizant OR "IT services") (guidance OR "deal wins" OR demand)',
    "ai-capex": '("artificial intelligence" OR semiconductor OR semiconductors OR chipmaker OR Nvidia OR "data centre" OR "data center")',
    "opec": '(OPEC OR "OPEC+" OR "output cut")',
}


def parse_json(text: str) -> Optional[dict]:
    """GDELT answers JSON, or a plain-text message (a query it cannot run, the rate-limit note); titles can carry control characters."""
    t = (text or "").strip()
    if not t.startswith("{"):
        return None
    try:
        v = json.loads(t, strict=False)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def gdate(s: Any) -> Optional[datetime]:
    """'20261120T000000Z' -> an aware UTC datetime."""
    try:
        return datetime.strptime(str(s), "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def timeline(body: Optional[dict]) -> Dict[datetime, float]:
    """A timeline answer -> {step start: value}. GDELT leaves out most steps with no articles."""
    out: Dict[datetime, float] = {}
    for series in (body or {}).get("timeline") or []:
        for p in series.get("data") or []:
            at = gdate(p.get("date"))
            if at is not None and isinstance(p.get("value"), (int, float)):
                out[at] = float(p["value"])
        break                                                       # one series per answer for these modes
    return out


def join_days(tone: Optional[dict], vol: Optional[dict]) -> List[Tuple[date, Optional[int], Optional[float]]]:
    """(day, articles, average tone), oldest first; a day with articles but no tone keeps None; a day GDELT left out had no articles."""
    t, v = timeline(tone), timeline(vol)
    out = []
    for at in sorted(set(t) | set(v)):
        n = int(v[at]) if at in v else None
        if n == 0 and at not in t:
            continue
        out.append((at.date(), n, round(t[at], 4) if at in t else None))
    return out


class Pacer:
    """One GDELT call at a time, at least `pace` seconds after the previous one ended; a refusal (429), a dropped connection or a gateway error
    (502 to 504) is retried once after `backoff`. Counts refusals so the run can stop politely."""

    def __init__(self, client: httpx.AsyncClient, pace: float = PACE, backoff: float = BACKOFF, stop_at: Optional[float] = None,
                 sleep: Callable[[float], Any] = asyncio.sleep, clock: Callable[[], float] = time.monotonic):
        self.client, self.pace, self.backoff, self.stop_at = client, pace, backoff, stop_at
        self.sleep, self.clock = sleep, clock
        self.calls = self.refused = 0
        self.last: Optional[float] = None

    def out_of_time(self) -> bool:
        return self.stop_at is not None and self.clock() >= self.stop_at

    async def ask(self, query: str, params: dict) -> Tuple[Optional[dict], Optional[str]]:
        for attempt in (0, 1):
            if self.last is not None:
                wait = self.last + self.pace - self.clock()
                if wait > 0:
                    await self.sleep(wait)
            self.calls += 1
            try:
                r = await self.client.get(DOC_URL, params={"query": query, "format": "json", **params})
                status, text = r.status_code, r.text
            except httpx.HTTPError as e:
                status, text = None, type(e).__name__
            self.last = self.clock()
            if status == 429:
                self.refused += 1
                if attempt == 0 and not self.out_of_time():
                    await self.sleep(self.backoff)
                    continue
                return None, "GDELT asked for fewer requests (HTTP 429)"
            if status is None or status in (502, 503, 504):
                if attempt == 0 and not self.out_of_time():
                    await self.sleep(self.backoff)
                    continue
                return None, f"no answer from GDELT ({text if status is None else f'HTTP {status}'})"
            if status != 200:
                return None, f"GDELT answered HTTP {status}"
            body = parse_json(text)
            if body is None:
                return None, "GDELT answered: " + " ".join(text.split())[:160]
            return body, None
        return None, "no answer from GDELT"


async def doc_refresh(store, pacer: Pacer, now: datetime, limit: int = DOC_PER_RUN) -> Dict[str, Any]:
    """The 3-month daily count and tone of the drivers read longest ago (once a UTC day each). Stops at the first refusal that a pause did not
    clear: the rest go first next run."""
    today = now.astimezone(timezone.utc).date()
    async with store.pool.acquire() as conn:
        last = {r["driver"]: r["at"] for r in await conn.fetch("SELECT driver, max(read_at) AS at FROM world_tone_doc GROUP BY driver")}
        active = [r["code"] for r in await conn.fetch("SELECT code FROM world_drivers WHERE status = 'active' ORDER BY sort, code")]
    active = [c for c in (active or [x["code"] for x in D.DRIVERS]) if c in DOC_QUERIES]
    due = sorted((c for c in active if last.get(c) is None or last[c].astimezone(timezone.utc).date() < today),
                 key=lambda c: (last.get(c) is not None, last.get(c) or now))
    done, failed, why = [], [], None
    for code in due[:limit]:
        if pacer.out_of_time():
            break
        q = DOC_QUERIES[code] + LANG
        tone, err1 = await pacer.ask(q, {"mode": "timelinetone", "timespan": "3m"})
        vol, err2 = (None, "not asked") if err1 else await pacer.ask(q, {"mode": "timelinevolraw", "timespan": "3m"})
        if err1 or err2:
            failed.append(code)
            why = err1 or err2
            if "429" in (why or ""):
                break
            continue
        days = join_days(tone, vol)
        async with store.pool.acquire() as conn:
            async with conn.transaction():
                await conn.execute("DELETE FROM world_tone_doc WHERE driver = $1 AND day >= $2", code, today - timedelta(days=95))
                if days:
                    await conn.executemany("INSERT INTO world_tone_doc (driver, day, articles, tone, read_at) VALUES ($1, $2, $3, $4, $5)",
                                           [(code, d, n, t, now) for d, n, t in days])
                else:       # nothing found is an answer too: one row records the read, so the driver is not asked again today
                    await conn.execute("INSERT INTO world_tone_doc (driver, day, articles, tone, read_at) VALUES ($1, $2, 0, NULL, $3)",
                                       code, today, now)
        done.append(code)
    out: Dict[str, Any] = {"drivers": done, "failed": failed, "calls": pacer.calls, "refused": pacer.refused, "due": len(due)}
    if why:
        out["why"] = why
    try:
        async with store.pool.acquire() as conn:
            if done:
                await _succeeded(conn, "gdelt-doc-api", now, now, len(done))
            elif failed:
                await _failed(conn, "gdelt-doc-api", now, why or "no answer")
    except Exception:
        log.warning("world coverage: could not record the DOC API's health", exc_info=True)
    return out


# ------------------------------------------------------------------------------------------------ the job
async def _health(pool, lane: str, now: datetime, ok: bool, newest: Optional[datetime] = None, n: int = 0, why: str = "") -> None:
    try:
        async with pool.acquire() as conn:
            if ok:      # the newest file read so far, not this run's: a run that fills an older gap never makes the source look behind
                kept = await conn.fetchval("SELECT max(slice_at) FROM world_gdelt_slices WHERE lane = $1 AND slice_at <= $2", lane, now)
                await _succeeded(conn, G.SOURCE_ID[lane], now, max([x for x in (newest, kept) if x is not None], default=now), n)
            else:
                await _failed(conn, G.SOURCE_ID[lane], now, why)
    except Exception:
        log.warning("world coverage: could not record %s's health", lane, exc_info=True)


GROUP = "coverage-gdelt"


async def serve_group(pool, redis: Any, now: datetime, lanes: Dict[str, Dict[str, Any]]) -> Optional[str]:
    """Record which file lane serves the topic "How widely a story is covered" (world_groups, as Part 22's resolver does for groups with an
    adapter), so the Sources page names the source read now and when: English first, translingual when only it answered. A lane answered when
    its manifest did (a run with no new file still serves)."""
    order = [lane for lane in LANES if (lanes.get(lane) or {}).get("status") in ("ok", "partial")]
    tried = [{"id": G.SOURCE_ID[lane], "outcome": "ok" if lane in order else "failed",
              "detail": (f"{v.get('files', 0)} new file(s), {v.get('rows', 0)} article(s)" if lane in order else (v.get("error") or (v.get("errors") or ["not reached"])[0]))[:200]}
             for lane, v in lanes.items()]
    serving = G.SOURCE_ID[order[0]] if order else None
    try:
        async with pool.acquire() as conn:
            before = await conn.fetchrow("SELECT serving FROM world_groups WHERE grp = $1", GROUP)
            if serving:
                name = await conn.fetchval("SELECT name FROM world_sources WHERE id = $1", serving) or serving
                newest = await conn.fetchval("SELECT max(slice_at) FROM world_gdelt_slices WHERE lane = $1 AND slice_at <= $2", order[0], now)
                switched = bool(before and before["serving"] and before["serving"] != serving)
                note = f"{name} took over from {before['serving']}" if switched else f"served by {name}"
                await conn.execute(
                    "INSERT INTO world_groups (grp, serving, serving_since, checked_at, newest_at, tried, note) VALUES ($1, $2, $3, $3, $4, $5::jsonb, $6) "
                    "ON CONFLICT (grp) DO UPDATE SET serving = EXCLUDED.serving, serving_since = CASE WHEN world_groups.serving IS DISTINCT FROM "
                    "EXCLUDED.serving THEN EXCLUDED.serving_since ELSE COALESCE(world_groups.serving_since, EXCLUDED.serving_since) END, "
                    "checked_at = EXCLUDED.checked_at, newest_at = COALESCE(EXCLUDED.newest_at, world_groups.newest_at), tried = EXCLUDED.tried, note = EXCLUDED.note",
                    GROUP, serving, now, newest, jsonx.dumps(tried).decode(), note)
            else:
                note = "no source answered; the last figures stay" if before and before["serving"] else "no source has answered yet"
                await conn.execute(
                    "INSERT INTO world_groups (grp, checked_at, tried, note) VALUES ($1, $2, $3::jsonb, $4) ON CONFLICT (grp) DO UPDATE SET "
                    "checked_at = EXCLUDED.checked_at, tried = EXCLUDED.tried, note = EXCLUDED.note", GROUP, now, jsonx.dumps(tried).decode(), note)
        if redis is not None:
            await redis.delete(PUBLIC_CACHE)
    except Exception:
        log.warning("world coverage: could not record the group's serving source", exc_info=True)
    return serving


async def prune(pool, now: datetime) -> None:
    today = G.ist_day(now)
    async with pool.acquire() as conn:
        await conn.execute("DELETE FROM world_coverage_domains WHERE day < $1", today - timedelta(days=1))
        await conn.execute("DELETE FROM world_coverage_daily WHERE day < $1", today - timedelta(days=KEEP_DAYS))
        await conn.execute("DELETE FROM world_gdelt_slices WHERE day < $1", today - timedelta(days=KEEP_DAYS))
        await conn.execute("DELETE FROM world_tone_doc WHERE day < $1", today - timedelta(days=KEEP_DAYS))


async def run(store, max_minutes: float = 5.0, http: Optional[Http] = None, doc_client: Optional[httpx.AsyncClient] = None,
              now: Optional[datetime] = None, clock: Callable[[], float] = time.monotonic, pace: float = PACE, backoff: float = BACKOFF,
              doc: bool = True, media_lane: bool = True) -> Dict[str, Any]:
    """The `world-gdelt` job: per lane, GDELT's manifest, then the files of the last WINDOW_H hours not counted yet (newest first, at most PER_LANE
    a lane), each streamed, linked and added once; then the DOC API's 90-day context for DOC_PER_RUN drivers. No new file and no DOC call after
    max_minutes. A lane GDELT does not answer makes the run partial (its health on its register row); only the database failing fails it."""
    started = clock()
    deadline = started + max_minutes * 60
    t_now = now or _now()
    own = http is None
    http = http or Http(redis=getattr(store, "redis", None), per_run=PER_LANE * 2 + 4)
    out: Dict[str, Any] = {"lanes": {}}
    problems: List[str] = []
    try:
        linker = await load_linker(store.pool)
        kinds = {eid: str(e.get("kind") or "") for eid, e in linker.d.entities.items()}
        for lane in LANES:
            res: Dict[str, Any] = {"files": 0, "rows": 0, "linked": 0, "notYet": 0}
            out["lanes"][lane] = res
            if clock() >= deadline:
                res["status"] = "not reached"
                continue
            try:
                newest = await G.latest(http, lane)
            except SourceError as e:
                res.update(status="failed", error=f"manifest: {e}"[:200])
                problems.append(lane)
                await _health(store.pool, lane, t_now, False, why=f"manifest: {e}")
                continue
            if newest is None:
                res.update(status="failed", error="the manifest names no GKG file (GDELT leaves it empty at times)")
                problems.append(lane)
                await _health(store.pool, lane, t_now, False, why=res["error"])
                continue
            async with store.pool.acquire() as conn:
                done = [r["slice_at"] for r in await conn.fetch("SELECT slice_at FROM world_gdelt_slices WHERE lane = $1 AND slice_at > $2",
                                                                lane, t_now - timedelta(hours=WINDOW_H + 1))]
            todo = G.pending(newest.at, done, WINDOW_H, t_now)
            res["pending"] = len(todo)
            errors: List[str] = []
            newest_read: Optional[datetime] = None
            for at in todo[:PER_LANE]:
                if clock() >= deadline:
                    break
                t0 = time.monotonic()
                try:
                    sink, nbytes = await G.download(http, lane, at)
                except SourceError as e:
                    if getattr(e, "status", None) == 404:
                        res["notYet"] += 1          # named before it is up (the translingual file is often an hour behind): asked again next run
                        continue
                    errors.append(f"{G.stamp(at)}: {e}")
                    continue
                picker = media.GkgPicker(kinds, lane) if media_lane else None
                try:
                    tally = count_file(sink, linker, lane, picker)
                except Exception as e:              # a broken zip: recorded, the next file is still read
                    errors.append(f"{G.stamp(at)}: could not read the file ({type(e).__name__})")
                    continue
                finally:
                    sink.close()
                if await store_file(store.pool, lane, at, tally, nbytes, int((time.monotonic() - t0) * 1000)):
                    res["files"] += 1
                    res["rows"] += tally.rows
                    res["linked"] += tally.linked
                    newest_read = max(newest_read or at, at)
                    await add_day_orgs(getattr(store, "redis", None), G.ist_day(at), tally.orgs)
                    if picker is not None:      # Part 4: the file's media articles, once (the file is counted once); never a reason to fail
                        try:
                            got = await media.store_gkg(store.pool, picker, t_now)
                            res["media"] = res.get("media", 0) + got["new"]
                        except Exception as e:
                            res["mediaError"] = type(e).__name__
            res["status"] = "ok" if not errors else ("partial" if res["files"] else "failed")
            if errors:
                res["errors"] = errors[:4]
                problems.append(lane)
            if res["files"]:
                await _health(store.pool, lane, t_now, True, newest_read, res["rows"])
            elif errors:
                await _health(store.pool, lane, t_now, False, why=errors[0])
        out["serving"] = await serve_group(store.pool, getattr(store, "redis", None), t_now, out["lanes"])
        await prune(store.pool, t_now)
        if doc and clock() < deadline:
            own_doc = doc_client is None
            client = doc_client or httpx.AsyncClient(timeout=30, headers=DOC_UA)
            try:
                out["doc"] = await doc_refresh(store, Pacer(client, pace, backoff, deadline, clock=clock), t_now)
            finally:
                if own_doc:
                    await client.aclose()
            if out["doc"]["failed"] and not out["doc"]["drivers"]:
                problems.append("doc")
        else:
            out["doc"] = {"status": "not reached" if doc else "off"}
    finally:
        if own:
            await http.close()
    try:
        await store.redis.delete(CACHE_KEY + ":drivers")
    except Exception:
        pass
    files = sum(v.get("files", 0) for v in out["lanes"].values())
    out.update(status="partial" if problems else "ok", files=files, minutes=round((clock() - started) / 60, 2))
    if problems:
        out["note"] = "not ok: " + ", ".join(problems)
    return out


# ------------------------------------------------------------------------------------------------ the figures shown (ported comparisons)
def percentile(value: Optional[float], sample: List[float]) -> Optional[int]:
    """The share of the sample below the value, ties counted half, 0 to 100 (the Lab's comparison)."""
    if value is None or not sample:
        return None
    below = sum(1 for s in sample if s < value)
    same = sum(1 for s in sample if s == value)
    return round((below + same / 2) / len(sample) * 100)


def _fig(r: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if not r:
        return None
    sd = r.get("tone_sd")
    return {"articles": r["articles"], "sources": r["sources"], "otherLanguages": r["articles_tl"],
            "tone": round(r["tone_avg"], 2) if r.get("tone_avg") is not None else None,
            "spread": round(sd, 2) if sd is not None and not math.isnan(sd) else None}


ZERO = {"articles": 0, "sources": 0, "otherLanguages": 0, "tone": None, "spread": None}


def _point(d: date, r: Optional[Dict[str, Any]]) -> list:
    return [d.isoformat(), r["articles"] if r else 0, round(r["tone_avg"], 2) if r and r.get("tone_avg") is not None else None]


def series_view(rows: List[Dict[str, Any]], files: Dict[date, int], today: date, doc: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """One driver's or entity's figures from its daily rows: today so far, the latest complete day (at least COMPLETE of its 96 English files
    read) against its last HISTORY_DAYS complete days, the tone's percentile in its last 90 complete days, and the 30-day line. A complete day
    with no row had no article (0). When the files have fewer than MIN_HISTORY complete days before the latest and the DOC API's daily counts are
    there, the comparison and the line come from those instead (basis "doc"); the two counts are never mixed."""
    by = {r["day"]: r for r in rows}
    complete = sorted(d for d, n in files.items() if d < today and n >= COMPLETE)
    latest_day = complete[-1] if complete else None
    hist = [d for d in complete if latest_day and latest_day - timedelta(days=HISTORY_DAYS) <= d < latest_day]
    out: Dict[str, Any] = {"today": {"day": today.isoformat(), **(_fig(by.get(today)) or ZERO)},
                           "latest": {"day": latest_day.isoformat(), **(_fig(by.get(latest_day)) or ZERO)} if latest_day else None,
                           "basis": None, "avg30": None, "ratio": None, "historyDays": len(hist), "tonePct": None, "spark": []}
    start = today - timedelta(days=HISTORY_DAYS)
    if len(hist) >= MIN_HISTORY and latest_day:
        avg = mean((by[d]["articles"] if d in by else 0) for d in hist)
        now_n = by[latest_day]["articles"] if latest_day in by else 0
        tones90 = [by[d]["tone_avg"] for d in complete if latest_day - timedelta(days=90) <= d < latest_day and d in by and by[d].get("tone_avg") is not None]
        tone_now = by[latest_day].get("tone_avg") if latest_day in by else None
        out.update(basis="files", avg30=round(avg, 1), ratio=round(now_n / avg, 2) if avg else None,
                   tonePct=percentile(tone_now, tones90) if len(tones90) >= MIN_HISTORY else None)
        out["spark"] = [_point(d, by.get(d)) for d in complete if d >= start]
        return out
    if doc:
        dd = {r["day"]: r for r in doc if r["day"] < today}
        if dd:
            days = [min(dd) + timedelta(days=i) for i in range((max(dd) - min(dd)).days + 1)]     # a day GDELT left out had no article
            n = {d: (dd[d]["articles"] or 0) if d in dd else 0 for d in days}
            last = days[-1]
            prior = [d for d in days if last - timedelta(days=HISTORY_DAYS) <= d < last]
            if len(prior) >= MIN_HISTORY:
                avg = mean(n[d] for d in prior)
                tones = [dd[d]["tone"] for d in days if d < last and d in dd and dd[d]["tone"] is not None]
                lt = dd[last]["tone"] if last in dd else None
                out.update(basis="doc", avg30=round(avg, 1), ratio=round(n[last] / avg, 2) if avg else None,
                           tonePct=percentile(lt, tones) if len(tones) >= MIN_HISTORY else None,
                           doc={"day": last.isoformat(), "articles": n[last], "tone": round(lt, 2) if lt is not None else None})
                out["spark"] = [[d.isoformat(), n[d], round(dd[d]["tone"], 2) if d in dd and dd[d]["tone"] is not None else None]
                                for d in days if d >= start]
                return out
    out["spark"] = [_point(d, by.get(d)) for d in sorted(set(complete) | set(by)) if start <= d < today]
    return out


async def _files(conn, since: date) -> Tuple[Dict[date, int], Dict[str, int], Optional[datetime]]:
    rows = await conn.fetch("SELECT day, lane, count(*) AS n, max(slice_at) AS at FROM world_gdelt_slices WHERE day >= $1 GROUP BY day, lane", since)
    en = {r["day"]: int(r["n"]) for r in rows if r["lane"] == "en"}
    last = max((r["at"] for r in rows), default=None)
    return en, {r["lane"]: int(r["n"]) for r in rows}, last


def _meta(today: date, en: Dict[date, int], last: Optional[datetime], now: datetime, lanes_today: Dict[str, int]) -> Dict[str, Any]:
    return {"asOf": now.isoformat(), "lastFile": last.isoformat() if last else None,
            "files": {"day": today.isoformat(), "en": en.get(today, 0), "tl": lanes_today.get("tl", 0), "expected": 96},
            "complete": COMPLETE, "historyDays": HISTORY_DAYS, "credit": CREDIT, "docCredit": DOC_CREDIT, "about": ABOUT, "disclaimer": DISCLAIMER}


async def drivers_view(pool, now: datetime) -> Dict[str, Any]:
    today = G.ist_day(now)
    since = today - timedelta(days=95)
    async with pool.acquire() as conn:
        drivers = [dict(r) for r in await conn.fetch("SELECT code, name, family, what FROM world_drivers WHERE status = 'active' ORDER BY sort, code")]
        rows = [dict(r) for r in await conn.fetch("SELECT key, day, articles, articles_tl, sources, tone_avg, tone_sd FROM world_coverage_daily "
                                                  "WHERE kind = 'driver' AND day >= $1", since)]
        doc = [dict(r) for r in await conn.fetch("SELECT driver, day, articles, tone FROM world_tone_doc WHERE day >= $1", since)]
        en, _lanes, last = await _files(conn, since)
        lanes_today = {r["lane"]: int(r["n"]) for r in await conn.fetch("SELECT lane, count(*) AS n FROM world_gdelt_slices WHERE day = $1 GROUP BY lane", today)}
    if not drivers:
        drivers = [{"code": x["code"], "name": x["name"], "family": x["family"], "what": x["what"]} for x in D.DRIVERS]
    by: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        by.setdefault(r["key"], []).append(r)
    dby: Dict[str, List[Dict[str, Any]]] = {}
    for r in doc:
        dby.setdefault(r["driver"], []).append(r)
    items = [{"code": dr["code"], "name": dr["name"], "family": dr["family"], "what": dr["what"],
              **series_view(by.get(dr["code"], []), en, today, dby.get(dr["code"]))} for dr in drivers]
    return {"drivers": items, **_meta(today, en, last, now, lanes_today)}


async def entity_view(pool, eid: str, now: datetime) -> Optional[Dict[str, Any]]:
    today = G.ist_day(now)
    since = today - timedelta(days=95)
    async with pool.acquire() as conn:
        e = await conn.fetchrow("SELECT id, name, kind FROM entities WHERE id = $1 AND status = 'active'", eid)
        if e is None:
            return None
        rows = [dict(r) for r in await conn.fetch("SELECT key, day, articles, articles_tl, sources, tone_avg, tone_sd FROM world_coverage_daily "
                                                  "WHERE kind = 'entity' AND key = $1 AND day >= $2", eid, since)]
        en, _lanes, last = await _files(conn, since)
        lanes_today = {r["lane"]: int(r["n"]) for r in await conn.fetch("SELECT lane, count(*) AS n FROM world_gdelt_slices WHERE day = $1 GROUP BY lane", today)}
    return {"entity": {"id": e["id"], "name": e["name"], "kind": e["kind"], **series_view(rows, en, today)}, **_meta(today, en, last, now, lanes_today)}


# ------------------------------------------------------------------------------------------------ the route
def _valid_entity(v: str) -> bool:
    if not (3 <= len(v) <= 80) or ":" not in v:
        return False
    kind, _, rest = v.partition(":")
    return kind.isalpha() and kind.islower() and bool(rest) and all(c.isalnum() or c in "&._-" for c in rest)


@router.get("/tone")
async def tone(request: Request, entity: Optional[str] = None) -> Response:
    """Coverage and tone, public (Plan: Free). Every driver, or one entity with ?entity=<id>. Served from what the world-gdelt job stored; nothing
    is fetched here."""
    from ..auth.routes import fail
    store = request.app.state.store
    if entity is not None and not _valid_entity(entity):
        raise fail(400, "bad_entity", "Not an entity id.")
    key = CACHE_KEY + (":drivers" if entity is None else ":e:" + entity)
    try:
        cached = await store.redis.get(key)
    except Exception:
        cached = None
    if cached:
        body = cached if isinstance(cached, bytes) else str(cached).encode()
    else:
        now = _now()
        data = await (drivers_view(store.pool, now) if entity is None else entity_view(store.pool, entity, now))
        if data is None:
            raise fail(404, "not_found", "No such entity.")
        body = jsonx.dumps(data)
        try:
            await store.redis.set(key, body, ex=CACHE_S)
        except Exception:
            pass
    return Response(content=body, media_type="application/json", headers={"Cache-Control": "public, max-age=300, stale-while-revalidate=600"})
