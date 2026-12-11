"""The Global Desk's feed (docs/WORLD.md, Part 6, task #591; decisions D69-D72): what each story is about, how important it is for a reader in
India, and the filters of /world.

Every story of the last 72 hours (world/cluster.py, Part 4) is read once into a shared copy (Redis, a minute, under the clusterer's and the wire's
generations) with what the desk needs to sort and filter it:

  countries   the places it is about: the countries of the names in it (a company's, a central bank's, a named country); only when it names
              none, the home country of the outlet that leads it
  tabs        the region tabs it belongs to (World always; US, Europe, China, Japan, Middle East, Emerging markets, India by its countries, TABS)
  drivers     Part 2's world drivers it touches: through a name that belongs to a driver (a company, central bank, body or factor: the same
              kinds Part 5 counts), or a phrase of the driver's rule (world/coverage.py DRIVER_RULES) in one of its English headlines, with the
              rule's places where the rule asks for them. The first is its driver tag
  sectors     the NSE sectors of the Indian companies and sectors it names (NSE's own industry code, read up to its sector)
  markets     shares, currencies, commodities, rates and bonds, economy: from the kinds of names and the drivers
  corporate   results, deals and stakes, IPOs and listings, dividends and buybacks, orders and contracts, management changes: from the words of
              its headlines, only for a story that names a company
  market      the market gate's decision (world/market_gate.py, task #646, D109): kept or dropped, the reason in plain words, the Indian
              sectors and listed shares it reaches and how, the market event it reports. A dropped story is in the copy (the Console's list
              "Not market-moving" counts them) but never in the feed, its counts or its facets
  scope       "domestic" when India is the only place it is about, else "global" (D112)
  importance  v2 (D111): India reach + market move + coverage + recency + an official weight only for an official release that reports a
              market event, out of 100, worked out when it is read (recency moves with the clock), with its parts, so the page can say why a
              story sits where it does

  tagged      Part 10's world drivers for it (story_drivers at the card's SHOW_MIN; world/impact.py), strongest first
  reach       the NSE sectors those drivers reach through Part 9's active channel rules (world/channels.py)

select() keeps only the stories the market gate keeps, applies the filters (each a list: any value of one filter, every filter at once) and
ranks them: importance level (High, Medium, Low), then on the World tab a global story before a domestic one of the same level (D112), then the
score, the latest report and the newest story. facets() counts the same stories for the filter chips. Part 17 (task #642, D95) adds two filters read from the
address, `tagged` (a Part 10 driver) and `reach` (an NSE sector reached through Part 9's rules), so a cell of the sector heat map
(/world/sectors) opens the desk on exactly the stories behind it. Describes; never advises.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

from .. import jsonx
from .coverage import DRIVER_RULES, FIPS_ISO
from .entities import norm, phrase_in
from .media import LANG_NAMES
from .wire_view import IST

WINDOW_H = 72
BASE_CAP = 1500                 # the newest stories read into the shared copy; a busy 72 hours has a few hundred
BASE_KEY = "world:desk:base:v3:"     # v2 (Part 17): Part 10 drivers (tagged) and their sectors; v3 (task #646): the market gate's decision
BASE_S = 60

# ------------------------------------------------------------------------------------------------ importance v2 (task #646, D111)
# v1 (D69) gave any official release 25 of 100 for being official and counted India by names alone, so a ministry's routine notice sat at Medium.
# v2 scores how a story reaches Indian markets, from the market gate's decision (world/market_gate.py):
W_REACH = 35.0                  # India reach: the Indian sectors it reaches, each by its link (direct 1, clear 0.75, indirect 0.5), and each named
REACH_K = 2.75                  #   listed share half a sector (at most SHARES_MAX); 35 x (1 - exp(-sum / REACH_K)): one direct sector 10.7,
SHARE_W, SHARES_MAX = 0.5, 3    #   three 23.2, six 31.1
W_MOVE = 20.0                   # market move: the kind of market event it reports (gate_data.MOVE_POWER), more when a headline sizes the move
W_COVERAGE = 25.0               # outlets carrying it, on a log scale: 1 outlet 6.8, 3 outlets 13.5, 6 outlets 19.0, 12 or more 25
COVERAGE_FULL = 12
W_RECENCY = 10.0                # its latest report: 10 now, halving every RECENCY_HALF_H hours
RECENCY_HALF_H = 6.0
W_OFFICIAL = 10.0               # an official release that itself reports a market event (a rate decision, data, a tariff, a rule): never for
                                # being official alone
# High is the top 10-15% of the stories the gate keeps (task #646, calibrated on the real 48 hours of 10 Dec 2026: 55 put 36% of them at High,
# 59 puts 13%), and a story only one outlet carries reaches High only when it reports a market move or reaches a sector through a direct link
# (strong_single). Part 15's top tier keeps its own line of 55 (classify_data.TOP_IMPORTANCE), so no fewer cards go to human review.
HIGH, MEDIUM = 59.0, 30.0
MOVE_EVENTS = frozenset(("market-move", "commodity-move", "sector-move", "sector-rotation", "fx-intervention"))
LEVEL_LABEL = {"high": "High", "medium": "Medium", "low": "Low"}
LEVEL_RANK = {"high": 0, "medium": 1, "low": 2}


def reach_sum(market: Optional[Dict[str, Any]]) -> float:
    """The sum the reach part reads: each sector's weight, plus SHARE_W for each named share (at most SHARES_MAX)."""
    m = market or {}
    return sum(float(x.get("weight") or 0.0) for x in m.get("sectors") or ()) + SHARE_W * min(SHARES_MAX, len(m.get("shares") or ()))


def strong_single(market: Optional[Dict[str, Any]]) -> bool:
    """A one-outlet story may reach High: it reports a market move (a sized move, or a market, commodity, sector or currency move) or reaches
    a sector through a direct link (weight 1: Part 9's strong rule, a named Indian company's sector) or names an Indian listed share."""
    m = market or {}
    ev = (m.get("event") or {}).get("code")
    return bool(m.get("sized")) or ev in MOVE_EVENTS or bool(m.get("shares")) or any(float(x.get("weight") or 0) >= 1.0 for x in m.get("sectors") or ())


def importance(reach: float, move: float, outlets: int, official_event: bool, last_seen: datetime, now: datetime,
               single_ok: bool = True) -> Dict[str, Any]:
    """The score out of 100 and its five parts (rounded to one decimal), and its level (high from 59, medium from 30; a one-outlet story
    reaches High only when single_ok, see strong_single)."""
    rch = W_REACH * (1.0 - math.exp(-max(0.0, reach) / REACH_K))
    mv = W_MOVE * min(1.0, max(0.0, move))
    cov = W_COVERAGE * min(1.0, math.log(1 + max(0, outlets)) / math.log(1 + COVERAGE_FULL))
    age_h = max(0.0, (now - last_seen).total_seconds() / 3600)
    rec = W_RECENCY * 0.5 ** (age_h / RECENCY_HALF_H)
    off = W_OFFICIAL if official_event else 0.0
    score = rch + mv + cov + rec + off
    level = "high" if score >= HIGH and (outlets > 1 or single_ok) else "medium" if score >= MEDIUM else "low"
    return {"score": round(score, 1), "level": level, "label": LEVEL_LABEL[level],
            "parts": {"reach": round(rch, 1), "move": round(mv, 1), "coverage": round(cov, 1), "recency": round(rec, 1), "official": round(off, 1)}}


# ------------------------------------------------------------------------------------------------ regions (D70)
EUROPE = frozenset("EU GB UK DE FR IT ES NL BE CH SE NO DK FI IE PT AT PL CZ GR HU RO LU".split())
MIDDLE_EAST = frozenset("SA AE IR IQ IL QA KW OM BH YE JO LB SY EG".split())
# MSCI's emerging-market countries (China and India have their own tabs) and the frontier markets Indian readers follow most
EMERGING = frozenset("BR CL CO CZ EG GR HU ID KR KW MY MX PE PH PL QA SA ZA TW TH TR AE VN PK BD LK NG KE AR".split())
TABS: Tuple[Tuple[str, str, Optional[frozenset]], ...] = (
    ("world", "World", None), ("us", "US", frozenset(("US",))), ("europe", "Europe", EUROPE), ("china", "China", frozenset(("CN", "HK"))),
    ("japan", "Japan", frozenset(("JP",))), ("middle-east", "Middle East", MIDDLE_EAST), ("em", "Emerging markets", EMERGING),
    ("india", "India", frozenset(("IN",))),
)
TAB_IDS = tuple(t[0] for t in TABS)
# The 20 largest economies by GDP in US dollars (IMF World Economic Outlook, April 2025): the Country filter's "Top 20 economies"
TOP20 = ("US", "CN", "DE", "IN", "JP", "GB", "FR", "IT", "CA", "BR", "RU", "ES", "KR", "AU", "MX", "TR", "ID", "NL", "SA", "PL")
_COUNTRY_FIX = {"UK": "GB"}

# ------------------------------------------------------------------------------------------------ markets and corporate activity
MARKETS: Tuple[Tuple[str, str], ...] = (("shares", "Shares"), ("currencies", "Currencies"), ("commodities", "Commodities"),
                                        ("rates", "Rates and bonds"), ("economy", "Economy"))
_MARKET_KIND = {"company": "shares", "index": "shares", "sector": "shares", "currency": "currencies", "commodity": "commodities",
                "central_bank": "rates"}
_MARKET_DRIVER = {"earnings-season": "shares", "it-peers": "shares", "fpi-flows": "shares", "ai-capex": "shares", "rupee": "currencies",
                  "broad-dollar": "currencies", "crude-oil": "commodities", "gas-lng": "commodities", "gold": "commodities", "palm-oil": "commodities",
                  "base-metals": "commodities", "opec": "commodities", "china-steel": "commodities", "rbi-policy": "rates", "us-fed": "rates",
                  "us-yields": "rates", "india-cpi": "economy", "india-gdp": "economy", "union-budget": "economy", "monsoon": "economy",
                  "us-tariffs": "economy", "eu-cbam": "economy"}
CORPORATE: Tuple[Tuple[str, str, Tuple[str, ...]], ...] = (
    ("results", "Results", ("results", "earnings", "net profit", "quarterly profit", "q1", "q2", "q3", "q4", "revenue", "profit rises",
                            "profit falls", "profit jumps", "profit drops")),
    ("deals", "Deals and stakes", ("acquire", "acquires", "acquired", "acquisition", "merger", "merge", "merges", "takeover", "buyout",
                                   "joint venture", "jv", "stake", "stake sale", "divest", "divests", "demerger")),
    ("listings", "IPOs and listings", ("ipo", "ipos", "listing", "lists", "debut", "public offer", "public issue", "delisting")),
    ("payouts", "Dividends and buybacks", ("dividend", "dividends", "buyback", "share buyback", "bonus issue")),
    ("orders", "Orders and contracts", ("order", "orders", "contract", "contracts", "order win", "bags", "secures")),
    ("people", "Management changes", ("ceo", "cfo", "chairman", "chairperson", "managing director", "appoints", "appointed", "resigns",
                                      "steps down", "names new")),
)
CORP_IDS = tuple(c[0] for c in CORPORATE)
_WORD = re.compile(r"[^\W_]+", re.U)


def padded_words(texts: Iterable[str]) -> str:
    """The headlines' words, lower case, one space apart and padded, so a phrase is found only as whole words (no pattern can run away)."""
    return " " + " ".join(" ".join(_WORD.findall((t or "").lower())) for t in texts) + " "


def corporate_of(titles: Sequence[str], has_company: bool) -> List[str]:
    if not has_company:
        return []
    padded = padded_words(titles)
    return [cid for cid, _label, words in CORPORATE if any(f" {w} " in padded for w in words)]


# ------------------------------------------------------------------------------------------------ context read once per build
@dataclass
class Context:
    drivers: Dict[str, Dict[str, Any]] = field(default_factory=dict)        # code -> {name, family, sort, entities}
    entity_drivers: Dict[str, Set[str]] = field(default_factory=dict)       # entity id -> driver codes (world_drivers.entities)
    country_names: Dict[str, str] = field(default_factory=dict)             # ISO -> name


@lru_cache(maxsize=1)
def sectors_map() -> Tuple[Dict[str, Tuple[str, str]], Dict[str, str]]:
    """(NSE industry code -> (sector code, sector name), sector code -> sector name), from NSE's classification (finlit/taxonomy.py)."""
    from .. import taxonomy
    ind: Dict[str, Tuple[str, str]] = {}
    sec: Dict[str, str] = {}
    for r in taxonomy.tree()["rows"]:
        ind[r["industry_code"]] = (r["sector_code"], r["sector"])
        ind[r["basic_industry_code"]] = (r["sector_code"], r["sector"])
        sec[r["sector_code"]] = r["sector"]
    return ind, sec


@lru_cache(maxsize=1)
def _rules() -> Tuple[Tuple[str, Tuple[str, ...], frozenset, bool], ...]:
    out = []
    for code, r in DRIVER_RULES.items():
        phrases = tuple(dict.fromkeys(p for p in (norm(x) for x in r["phrases"]) if p))
        where = frozenset(FIPS_ISO.get(f, f) for f in (r.get("where") or ()))
        out.append((code, phrases, where, bool(r.get("strict"))))
    return tuple(out)


DRIVER_KINDS = frozenset(("company", "central_bank", "body", "factor"))      # as Part 5 (D38): the kinds that carry a driver to a headline


async def load_context(conn) -> Context:
    ctx = Context()
    try:
        for r in await conn.fetch("SELECT code, name, family, sort, entities FROM world_drivers WHERE status = 'active'"):
            ctx.drivers[r["code"]] = {"name": r["name"], "family": r["family"], "sort": r["sort"]}
            for e in r["entities"] or ():
                ctx.entity_drivers.setdefault(e, set()).add(r["code"])
        ctx.country_names = {r["country"]: r["name"] for r in await conn.fetch("SELECT country, name FROM entities WHERE kind = 'country' AND country IS NOT NULL")}
    except Exception:       # nosec B110 - the tables are written at start-up; until then the curated file stands in below
        pass
    if not ctx.drivers:
        from .entity_data import DRIVERS
        for i, d in enumerate(DRIVERS):
            ctx.drivers[d["code"]] = {"name": d["name"], "family": d["family"], "sort": i}
            for e in d["entities"]:
                ctx.entity_drivers.setdefault(e, set()).add(d["code"])
    return ctx


# ------------------------------------------------------------------------------------------------ what one story is about
def _iso(c: Any) -> Optional[str]:
    c = str(c or "").upper()
    c = _COUNTRY_FIX.get(c, c)
    return c if len(c) == 2 and c.isalpha() else None


def countries_of(ents: Sequence[Dict[str, Any]], lead_country: Any, lead_region: Any) -> List[str]:
    """The places a story is about: its names' countries ("EU" stands for the euro area), else the leading outlet's home country."""
    out: List[str] = []
    for e in ents:
        c = _iso(e.get("country"))
        if c and c not in out:
            out.append(c)
    if not out:
        for c in (lead_country, lead_region):
            c = _iso(c)
            if c:
                out.append(c)
                break
    return out


def tabs_of(countries: Sequence[str]) -> List[str]:
    cs = set(countries)
    return [tid for tid, _label, members in TABS if members is None or cs & members]


def drivers_of(ents: Sequence[Dict[str, Any]], titles: Sequence[str], countries: Sequence[str], ctx: Context) -> List[str]:
    """Driver codes, the driver tag first: those reached through a name, then those whose rule phrase is in an English headline."""
    known = ctx.drivers
    named: Set[str] = set()
    for e in ents:
        if e.get("kind") in DRIVER_KINDS:
            named.update(c for c in (e.get("drivers") or ()) if c in known)
            named.update(c for c in ctx.entity_drivers.get(e["id"], ()) if c in known)
    padded = " " + " ".join(norm(t) for t in titles if t) + " "
    worded: Set[str] = set()
    places = set(countries)
    if padded.strip():
        for code, phrases, where, strict in _rules():
            if code in named or code not in known:
                continue
            placed = not where or bool(places & where)
            if (placed or not strict) and any(phrase_in(p, padded) for p in phrases):
                worded.add(code)
    order = lambda c: (known[c].get("sort", 100), c)    # noqa: E731
    return sorted(named, key=order) + sorted(worded, key=order)


def sectors_of(ents: Sequence[Dict[str, Any]]) -> List[str]:
    """NSE sector codes of the Indian companies and sectors named: a company through its NSE industry, a sector or industry entity itself."""
    ind, sec = sectors_map()
    out: List[str] = []
    for e in ents:
        code = None
        if e.get("kind") == "company" and e.get("industry"):
            code = (ind.get(str(e["industry"])) or (None, None))[0]
        elif e.get("kind") == "sector":
            nse, level = str(e.get("nse") or ""), e.get("level")
            code = nse if level == "sector" else (str(e.get("parent") or "") if level == "industry" else None)
            code = code if code in sec else None
        if code and code not in out:
            out.append(code)
    return out


def markets_of(ents: Sequence[Dict[str, Any]], drivers: Sequence[str]) -> List[str]:
    found = {_MARKET_KIND[e["kind"]] for e in ents if e.get("kind") in _MARKET_KIND}
    found |= {_MARKET_DRIVER[d] for d in drivers if d in _MARKET_DRIVER}
    return [m for m, _ in MARKETS if m in found]


def enrich(s: Dict[str, Any], ents: Sequence[Dict[str, Any]], titles: Sequence[str], outlets: Sequence[str], lead_country: Any,
           lead_region: Any, ctx: Context) -> Dict[str, Any]:
    """The desk's fields of one story (story_json's output plus these): countries, tabs, drivers and the tag, sectors, markets, corporate
    activity, outlets, and the inputs of importance (worked out at read time)."""
    countries = countries_of(ents, lead_country, lead_region)
    drivers = drivers_of(ents, titles, countries, ctx)
    _ind, sec = sectors_map()
    sectors = sectors_of(ents)
    india_names = sum(1 for e in ents if _iso(e.get("country")) == "IN" and e.get("kind") not in ("country", "place"))
    india_country = any(e["id"] == "cty:IN" for e in ents) or (not ents and _iso(lead_country) == "IN")
    has_company = any(e.get("kind") == "company" for e in ents)
    s.update({
        "countries": countries, "tabs": tabs_of(countries),
        "driver": {"code": drivers[0], "name": ctx.drivers[drivers[0]]["name"]} if drivers else None,
        "drivers": [{"code": d, "name": ctx.drivers[d]["name"]} for d in drivers],
        "sectors": [{"code": c, "name": sec[c]} for c in sectors],
        "markets": markets_of(ents, drivers), "corporate": corporate_of(titles, has_company),
        "outletNames": list(dict.fromkeys(o for o in outlets if o)), "entityIds": [e["id"] for e in ents],
        "india": {"names": india_names, "country": india_country},
    })
    return s


def score(s: Dict[str, Any], now: datetime) -> Dict[str, Any]:
    last = datetime.fromisoformat(s["lastSeen"])
    m = s.get("market") or {}
    return importance(reach_sum(m), float(m.get("move") or 0.0), int(s["outlets"]), bool(m.get("officialEvent")), last, now, strong_single(m))


def scope_of(countries: Sequence[str]) -> str:
    """D112: "domestic" when India is the only place a story is about, else "global"."""
    return "domestic" if set(countries) == {"IN"} else "global"


def reach_codes(s: Dict[str, Any]) -> Set[str]:
    """The NSE sectors a story reaches: through its Part 10 drivers (Part 17's reach) and through the market gate's paths (a company, an event,
    a peer: task #646), so a sector chip of a story (/world?reach=CODE) always finds the story."""
    return {x["code"] for x in s.get("reach") or ()} | {x["code"] for x in (s.get("market") or {}).get("sectors") or ()}


def kept(s: Dict[str, Any]) -> bool:
    """The market gate kept it (a story read before the gate existed has no decision and counts as kept)."""
    m = s.get("market")
    return m is None or bool(m.get("kept"))


# ------------------------------------------------------------------------------------------------ filters
@dataclass
class Filters:
    tab: str = "world"
    region: str = ""                    # Part 4's bands (in, us, eu, asia, global) on the lead's region, kept for /world/sources
    hours: int = 48
    min_outlets: int = 1
    market: Tuple[str, ...] = ()
    corporate: Tuple[str, ...] = ()
    country: Tuple[str, ...] = ()       # ISO codes; "top20" stands for TOP20
    outlet: Tuple[str, ...] = ()
    driver: Tuple[str, ...] = ()
    sector: Tuple[str, ...] = ()
    importance: str = ""                # high (high only), medium (medium and high)
    official: bool = False
    lang: Tuple[str, ...] = ()
    symbols: Tuple[str, ...] = ()       # NSE symbols: a member's watchlist, or one instrument
    q: str = ""
    tagged: Tuple[str, ...] = ()        # Part 17 (D95): Part 10's drivers (story_drivers at the card's SHOW_MIN)
    reach: Tuple[str, ...] = ()         # Part 17 (D95): NSE sector codes those drivers reach through Part 9's active rules

    def key(self) -> str:
        return jsonx.dumps(self.__dict__, option=jsonx.OPT_SORT_KEYS).decode()

    @property
    def personal(self) -> bool:
        """A member's own list (watchlist) is in the filter: the answer is not cached for others."""
        return len(self.symbols) > 1


_CODE = re.compile(r"[a-z0-9][a-z0-9-]{0,40}")
_SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9&_.-]{0,19}")
_SEC = re.compile(r"IN[0-9]{2,10}")


def _list(raw: Optional[str], ok, limit: int = 12, upper: bool = False) -> Tuple[str, ...]:
    out: List[str] = []
    for part in (raw or "").split(","):
        v = part.strip()
        v = v.upper() if upper else v
        if v and ok(v) and v not in out:
            out.append(v)
        if len(out) >= limit:
            break
    return tuple(out)


def parse(tab: str = "", region: str = "", hours: int = 48, min_outlets: int = 1, market: str = "", corporate: str = "", country: str = "",
          outlet: str = "", driver: str = "", sector: str = "", importance: str = "", official: Any = "", lang: str = "", symbols: str = "",
          q: str = "", bands: Sequence[str] = (), tagged: str = "", reach: str = "") -> Filters:
    """Query parameters to a Filters, every value checked against what the desk knows; anything else is dropped."""
    return Filters(
        tab=tab if tab in TAB_IDS else "world", region=region if region in bands else "",
        hours=max(1, min(WINDOW_H, int(hours))), min_outlets=max(1, min(20, int(min_outlets))),
        market=_list(market, lambda v: v in dict(MARKETS)), corporate=_list(corporate, lambda v: v in CORP_IDS),
        country=_list(country, lambda v: v == "TOP20" or bool(_iso(v)), upper=True),
        outlet=_list(outlet, lambda v: 0 < len(v) <= 120, limit=8), driver=_list(driver, lambda v: bool(_CODE.fullmatch(v))),
        sector=_list(sector, lambda v: bool(_SEC.fullmatch(v)), upper=True), importance=importance if importance in ("high", "medium") else "",
        official=str(official).lower() in ("1", "true", "yes", "on"), lang=_list(lang, lambda v: len(v) in (2, 3) and v.isalpha()),
        symbols=_list(symbols, lambda v: bool(_SYMBOL.fullmatch(v)), limit=60, upper=True), q=" ".join((q or "").split())[:80],
        tagged=_list(tagged, lambda v: bool(_CODE.fullmatch(v))), reach=_list(reach, lambda v: bool(_SEC.fullmatch(v)), upper=True),
    )


def _countries_wanted(f: Filters) -> Set[str]:
    out: Set[str] = set()
    for c in f.country:
        out.update(TOP20 if c == "TOP20" else (c,))
    return out


def matches(s: Dict[str, Any], f: Filters, now: datetime, bands: Dict[str, List[str]], skip: str = "") -> bool:
    """Does a story pass the filters? skip leaves one filter out (the chips count each value against the others). A story the market gate drops
    never passes (task #646, D109)."""
    if not kept(s):
        return False
    if f.tab != "world" and skip != "tab" and f.tab not in s["tabs"]:
        return False
    if f.region and (s.get("region") or "") not in bands.get(f.region, ()):
        return False
    if datetime.fromisoformat(s["lastSeen"]) < now - timedelta(hours=f.hours) or s["outlets"] < f.min_outlets:
        return False
    if f.market and skip != "market" and not set(f.market) & set(s["markets"]):
        return False
    if f.corporate and skip != "corporate" and not set(f.corporate) & set(s["corporate"]):
        return False
    if f.country and skip != "country" and not _countries_wanted(f) & set(s["countries"]):
        return False
    if f.outlet and skip != "outlet" and not {o.lower() for o in f.outlet} & {o.lower() for o in s["outletNames"]}:
        return False
    if f.driver and skip != "driver" and not set(f.driver) & {d["code"] for d in s["drivers"]}:
        return False
    if f.sector and skip != "sector" and not set(f.sector) & {x["code"] for x in s["sectors"]}:
        return False
    if f.tagged and skip != "tagged" and not set(f.tagged) & {d["code"] for d in s.get("tagged") or ()}:
        return False
    if f.reach and skip != "reach" and not set(f.reach) & reach_codes(s):
        return False
    if f.importance and skip != "importance":
        level = s["importance"]["level"]
        if level == "low" or (f.importance == "high" and level != "high"):
            return False
    if f.official and skip != "official" and not s["official"]:
        return False
    if f.lang and skip != "lang" and not set(f.lang) & set(s["languages"]):
        return False
    if f.symbols and not {f"co:{x}" for x in f.symbols} & set(s.get("entityIds") or ()):
        return False
    if f.q:
        hay = " ".join([s["title"], (s.get("summary") or {}).get("text", ""), " ".join(e["name"] for e in s["entities"]), " ".join(s["outletNames"]),
                        " ".join(d["name"] for d in s["drivers"])]).lower()
        if not all(w in hay for w in f.q.lower().split()):
            return False
    return True


def rank_key(s: Dict[str, Any], global_first: bool = False) -> Tuple[int, int, float, str, int]:
    """The level first (High, Medium, Low), then, with global_first (the World tab, D112), a global story before a domestic one of the same
    level, then the score, the latest report and the newest story."""
    imp = s["importance"]
    domestic = 1 if global_first and s.get("scope") == "domestic" else 0
    return (LEVEL_RANK.get(imp.get("level"), 2), domestic, -imp["score"], _neg(s["lastSeen"]), -int(s["id"]))


def _neg(iso: str) -> str:
    """A sort key that puts the later of two ISO times first (they are all UTC, the same length)."""
    return "".join(chr(0x10FFFF - ord(ch)) for ch in iso)


def scored(base: List[Dict[str, Any]], now: datetime) -> List[Dict[str, Any]]:
    out = []
    for s in base:
        x = dict(s)
        x["importance"] = score(x, now)
        out.append(x)
    return out


def select(base: List[Dict[str, Any]], f: Filters, now: datetime, bands: Dict[str, List[str]]) -> List[Dict[str, Any]]:
    """The stories the market gate keeps that pass the filters, ranked by level, global first on the World tab (D112), then score."""
    gf = f.tab == "world"
    return sorted((s for s in scored(base, now) if matches(s, f, now, bands)), key=lambda s: rank_key(s, gf))


def facets(base: List[Dict[str, Any]], f: Filters, now: datetime, bands: Dict[str, List[str]], ctx_names: Dict[str, str]) -> Dict[str, Any]:
    """Counts for the filter chips. A chip's number is how many stories it would show with the other filters as they are."""
    ss = scored(base, now)
    _ind, sec_names = sectors_map()

    def count(skip: str, values) -> Dict[str, int]:
        c: Dict[str, int] = {}
        for s in ss:
            if matches(s, f, now, bands, skip=skip):
                for v in values(s):
                    c[v] = c.get(v, 0) + 1
        return c

    tabs = count("tab", lambda s: s["tabs"])
    markets = count("market", lambda s: s["markets"])
    corp = count("corporate", lambda s: s["corporate"])
    countries = count("country", lambda s: s["countries"])
    outlets = count("outlet", lambda s: s["outletNames"])
    drivers = count("driver", lambda s: [d["code"] for d in s["drivers"]])
    dnames = {d["code"]: d["name"] for s in ss for d in s["drivers"]}
    sectors = count("sector", lambda s: [x["code"] for x in s["sectors"]])
    tagged = count("tagged", lambda s: [d["code"] for d in s.get("tagged") or ()])
    tnames = {d["code"]: d["name"] for s in ss for d in s.get("tagged") or ()}
    reach = count("reach", lambda s: sorted(reach_codes(s)))
    levels = count("importance", lambda s: [s["importance"]["level"]])
    official = count("official", lambda s: ["yes"] if s["official"] else [])
    langs = count("lang", lambda s: s["languages"])
    top = sum(1 for s in ss if matches(s, f, now, bands, skip="country") and set(TOP20) & set(s["countries"]))
    shown = sum(1 for s in ss if matches(s, f, now, bands))

    def ranked(d: Dict[str, int], n: int = 60) -> List[Tuple[str, int]]:
        return sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))[:n]

    return {
        "total": shown,
        "tabs": [{"id": t, "label": label, "n": tabs.get(t, 0)} for t, label, _ in TABS],
        "markets": [{"id": m, "label": label, "n": markets.get(m, 0)} for m, label in MARKETS],
        "corporate": [{"id": c, "label": label, "n": corp.get(c, 0)} for c, label, _ in CORPORATE],
        "countries": [{"code": c, "name": ctx_names.get(c, c), "n": n} for c, n in ranked(countries, 40)], "top20": top,
        "outlets": [{"name": o, "n": n} for o, n in ranked(outlets, 40)],
        "drivers": [{"code": d, "name": dnames.get(d, d), "n": n} for d, n in ranked(drivers)],
        "sectors": [{"code": c, "name": sec_names.get(c, c), "n": n} for c, n in ranked(sectors)],
        "tagged": [{"code": d, "name": tnames.get(d, d), "n": n} for d, n in ranked(tagged)],
        "reach": [{"code": c, "name": sec_names.get(c, c), "n": n} for c, n in sorted(reach.items())],
        "importance": [{"id": lv, "label": f"{LEVEL_LABEL[lv]} and above" if lv == "medium" else LEVEL_LABEL[lv],
                        "n": levels.get("high", 0) + (levels.get("medium", 0) if lv == "medium" else 0)} for lv in ("high", "medium")],
        "official": official.get("yes", 0),
        "languages": [{"code": c, "name": LANG_NAMES.get(c, c), "n": n} for c, n in ranked(langs, 20)],
    }


# ------------------------------------------------------------------------------------------------ the timeline and an official item's details
def hhmm_day(at: datetime, ref: Optional[datetime] = None) -> str:
    """"10:01 IST", with the day ("6 Dec, 22:40 IST") when it is not the reference's IST day."""
    t = at.astimezone(IST)
    if ref is not None and ref.astimezone(IST).date() != t.date():
        return f"{t.day} {t.strftime('%b, %H:%M')} IST"
    return t.strftime("%H:%M") + " IST"


def timeline(reports: Sequence[Dict[str, Any]], limit: int = 12) -> Dict[str, Any]:
    """The story's timeline: in time order, its first report, every official release, and each outlet's first report with the running count
    of outlets. At most `limit` steps; the rest are counted."""
    rows = sorted(reports, key=lambda r: (r["publishedAt"], r["id"]))
    steps: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    first_at = datetime.fromisoformat(rows[0]["publishedAt"]) if rows else None
    for r in rows:
        outlet = r["outlet"] or "An outlet"
        official = r["kind"] in ("official", "filing", "press-release")
        new = outlet.lower() not in seen
        if not (new or official):
            continue
        seen.add(outlet.lower())
        at = datetime.fromisoformat(r["publishedAt"])
        if not steps:
            text = f"First reported by {outlet}" + (f" ({r['kindLabel'].lower()})" if official else "")
        elif official:
            text = f"{r['kindLabel']} from {outlet}"
        else:
            text = f"{outlet} reports it ({len(seen)} outlets)"
        steps.append({"at": r["publishedAt"], "when": hhmm_day(at, first_at), "text": text, "outlet": outlet, "kind": r["kind"],
                      "outlets": len(seen), "reportId": r["id"]})
    more = max(0, len(steps) - limit)
    return {"steps": steps[:limit], "more": more, "moreText": f"{more} more step{'s' if more != 1 else ''} after these" if more else None}


def official_detail(extra: Any) -> List[str]:
    """What FinLit holds about an official item beyond its headline: the agency of a Federal Register document, an SEC filing's form and items.
    FinLit keeps the headline, address and time of each release, never its text (Part 3)."""
    x = jsonx.loads(extra) if isinstance(extra, (str, bytes)) else (extra or {})
    out: List[str] = []
    if x.get("agency"):
        out.append(f"Agency: {x['agency']}")
    if x.get("form"):
        out.append(f"Form: {x['form']}")
    if x.get("items"):
        from .adapters.official import ITEM_NAMES
        out.append("Items: " + "; ".join(ITEM_NAMES.get(str(i), f"Item {i}") for i in list(x["items"])[:4]))
    if x.get("early"):
        out.append("On public inspection: published in the Federal Register on the date shown")
    return out


__all__ = ["importance", "reach_sum", "scope_of", "kept", "enrich", "select", "facets", "parse", "Filters", "timeline", "official_detail", "TABS", "TOP20", "load_context"]
