"""Saved feeds, alerts and exposure digests (Global Desk Part 19, docs/WORLD.md D117-D120, task #648). The pure part: no database here; the job is
world/alerts_job.py and the routes world/alerts_api.py.

    Saved feeds   a member names the desk's current filters (the desk's own address parameters, Part 6: drivers, regions, sectors, markets ...,
                  plus "my holdings" and "my watchlists", which the server reads from the member's own lists when it matches). normalize_feed()
                  keeps only what world/desk.py parse() accepts. How many a member keeps follows the plan placement table (D4, D117).
    Reach         how a story reaches what a member follows, in Part 18's three labelled ways (links.py): the story's reports name the company
                  ("direct"), the story's driver touches a figure the company disclosed in its own report ("filing", Part 13), or a Part 9
                  channel rule takes the story's driver to the company's basic industry, industry or sector ("rule"); a fund through its latest
                  monthly portfolio (Part 18's roll-up); a saved feed when the story passes the feed's filters.
    Alerts        only a NEW story (first reported in the last NEW_H hours) that the market gate keeps (story_is_market_moving, task #646),
                  only while flags.alerts_released() is true, and only when its words pass flags.alert_problems() (the "alert" profile).
                  One alert per story per member; quiet hours (IST); a daily cap. Saved feeds alert on every plan that keeps feeds; a holding or
                  watchlist stock alerts during the day on Gold and Platinum (the placement table's "Intraday"), through a direct, filing or
                  direct-strength channel rule link (D118).
    Digests       daily after the evening wrap and weekly on Sunday: the period's market-moving stories that reached the member's holdings,
                  watchlists, funds and saved feeds, grouped by holding and by driver, each with how it reaches India (D119).

Describes, never advises. Exposure, not a forecast.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple
from urllib.parse import urlencode

from ..auth import entitlements as ent
from . import desk
from . import flags
from . import links as L
from .wire_view import BANDS, IST

TITLE = "Saved feeds, alerts and digests"
LABEL = "Exposure, not a forecast"
NEW_H = 6                   # a story first reported in the last 6 hours is new; older ones never alert (switching alerts on sends no backlog)
QUEUE_H = 12                # an alert held in quiet hours is sent when they end, if the story is at most this old; else it waits in the digest
CAP_DEFAULT = 5
CAP_CHOICES = (3, 5, 10)
QUIET_DEFAULT = (22, 7)     # 22:00 to 07:00 IST
DIGEST_AT = (21, 0)         # the daily digest is built from 21:00 IST, after the evening wrap (Part 11, from 20:30)
DIGEST_LATEST_WAIT = (21, 45)   # it waits for the evening wrap until then, then is built anyway
WEEKLY_DAY = 6              # Sunday (Monday is 0)
GROUP_STORIES = 6
DIGEST_STORIES = 40
TITLE_MAX = 160
NAMES_SHOWN = 3
HELD_OFF = "held: world_alerts off"
HELD_DESK = "held: world_desk off"

KIND_LABEL = dict(L.KIND_LABEL)                       # Part 18's labels, word for word
FUND_LABEL = "Linked through the fund's holdings"
WHERE_LABEL = {"feed": "Saved feed", "holding": "Your holdings", "watchlist": "Your watchlists", "fund": "Your funds"}

PERIOD_LABEL = {"daily": "Daily exposure digest", "weekly": "Weekly exposure digest"}
DIGEST_LINE = ("The world stories of this period that reached your holdings, your watchlists, your funds and your saved feeds, and how each "
               "one reaches them. Only stories FinLit counts as market-moving are listed.")
EMPTY_DIGEST = "No market-moving world story reached your holdings, watchlists, funds or saved feeds in this period."
NOTHING_FOLLOWED = ("You follow nothing the digest can link yet: add shares to your portfolio or a watchlist, a fund to your fund portfolio, or "
                    "save a feed on the Global Desk.")
METHOD = (
    "A story is listed when the market gate keeps it as market-moving and it reaches something you follow.",
    "A holding or watchlist stock is reached in one of three ways, each labelled: the story's reports name the company; the story's driver "
    "touches a figure the company states in its own report; or one of FinLit's channel rules takes the driver to the company's basic "
    "industry, industry or sector.",
    "A fund is reached through its latest monthly portfolio: the share of its weight in holdings that a channel rule reaches.",
    "A saved feed is reached when the story passes the feed's filters.",
)
DISCLAIMER = ("Describes how world stories reach what you follow, from FinLit's channel rules and the companies' own reports; exposure, not a "
              "forecast. Information only, not investment advice.")
ALERT_FOOT = "Exposure, not a forecast."
LOCK_SHARES = "Holdings and watchlist stocks in the digest are part of " + ent.part_of("equity") + "."
LOCK_FUNDS = "Funds in the digest are part of " + ent.part_of("mfetf") + "."
LOCK_INSTANT = ("Alerts during the day on your holdings and watchlist stocks are part of " + ent.part_of("gold") + "; on your plan they "
                "come in the daily digest.")
FEEDS_FULL = "Your plan keeps {n} saved {feeds}. Delete one to save another, or see the plans."


# ------------------------------------------------------------------------------------------------ the hook for task #646
def story_is_market_moving(story: Mapping[str, Any]) -> bool:
    """Does the market gate keep this story (task #646, world/market_gate.py)? The gate stores its decision on each story the desk reads as
    `market` ({kept, reason, sectors, shares ...}); that decision is final. On a base without the gate, the desk's own measure stands in: a
    story of medium or high importance (Part 6, D69) that reaches an Indian sector or listed company through Part 10's drivers, an NSE sector
    or a company it names."""
    gate = story.get("market")
    if isinstance(gate, Mapping) and "kept" in gate:
        return bool(gate.get("kept"))
    level = (story.get("importance") or {}).get("level")
    if level not in ("high", "medium"):
        return False
    return bool(story.get("tagged") or story.get("reach") or story.get("sectors") or named_symbols(story))


def named_symbols(story: Mapping[str, Any]) -> Set[str]:
    """The NSE symbols the story names: Part 2's company links, and the shares the market gate found (task #646) when it ran."""
    out = {str(e)[3:] for e in story.get("entityIds") or () if str(e).startswith("co:")}
    gate = story.get("market")
    if isinstance(gate, Mapping):
        out |= {str(x.get("symbol")) for x in gate.get("shares") or () if x.get("symbol")}
    return out


# ------------------------------------------------------------------------------------------------ plans (the placement table, D4)
def plan_parts(plan: Optional[str], admin: bool = False) -> Dict[str, bool]:
    """What a plan opens of Part 19: saved feeds and their alerts (every plan), holdings and watchlists in the digest (the shares area), funds in
    the digest (the funds area), alerts during the day on holdings and watchlists (the Gold tier). An administrator sees every part."""
    if admin:
        return {"feeds": True, "shares": True, "funds": True, "instant": True}
    key = ent.plan_key(plan)
    areas = ent.AREAS.get(key, frozenset())
    return {"feeds": True, "shares": "eq" in areas, "funds": "mf" in areas, "instant": ent.tier_of(key) == "gold"}


def feed_limit(plan: Optional[str], admin: bool = False) -> int:
    return ent.WORLD_FEEDS_BY_PLAN["platinum" if admin else ent.plan_key(plan)]


def feeds_full_text(n: int) -> str:
    return FEEDS_FULL.format(n=n, feeds="feed" if n == 1 else "feeds")


# ------------------------------------------------------------------------------------------------ saved feeds
FEED_LISTS = ("market", "corporate", "country", "outlet", "driver", "sector", "lang", "tagged", "reach")
FEED_ORDER = ("tab",) + FEED_LISTS + ("importance", "official", "q", "hours", "sym", "wl", "hold")
_NAME = re.compile(r"^[^\x00-\x1f<>]{1,60}$")


def clean_name(name: Any) -> Optional[str]:
    n = " ".join(str(name or "").split())
    return n if _NAME.match(n) else None


def _hours(v: Any) -> int:
    try:
        return int(str(v))
    except (TypeError, ValueError):
        return 48


def normalize_feed(params: Mapping[str, Any]) -> Dict[str, str]:
    """The desk's address parameters, kept only as world/desk.py parse() accepts them, in one fixed order; "wl" and "hold" (my watchlists, my
    holdings) and "sym" (one NSE symbol) as the desk's own Watchlist and Instrument filters. Anything else is dropped."""
    p = {k: str(v) for k, v in params.items() if v is not None}
    f = desk.parse(tab=p.get("tab", ""), hours=_hours(p.get("hours", 48)), market=p.get("market", ""), corporate=p.get("corporate", ""),
                   country=p.get("country", ""), outlet=p.get("outlet", ""), driver=p.get("driver", ""), sector=p.get("sector", ""),
                   importance=p.get("importance", ""), official=p.get("official", ""), lang=p.get("lang", ""), symbols=p.get("sym", ""),
                   q=p.get("q", ""), tagged=p.get("tagged", ""), reach=p.get("reach", ""))
    out: Dict[str, str] = {}
    if f.tab != "world":
        out["tab"] = f.tab
    for k in FEED_LISTS:
        v = getattr(f, k)
        if v:
            out[k] = ",".join(v)
    if f.importance:
        out["importance"] = f.importance
    if f.official:
        out["official"] = "1"
    if f.q:
        out["q"] = f.q
    if f.hours != 48:
        out["hours"] = str(f.hours)
    if f.symbols:
        out["sym"] = f.symbols[0]
    for k in ("wl", "hold"):
        if str(p.get(k, "")).lower() in ("1", "true", "yes", "on"):
            out[k] = "1"
    return {k: out[k] for k in FEED_ORDER if k in out}


def feed_query(params: Mapping[str, str]) -> str:
    return urlencode([(k, params[k]) for k in FEED_ORDER if params.get(k)], safe=",")


def feed_href(params: Mapping[str, str], feed_id: Optional[int] = None) -> str:
    q = feed_query(params)
    extra = f"feed={feed_id}" if feed_id else ""
    return "/world" + ("?" + "&".join(x for x in (q, extra) if x) if (q or extra) else "")


def feed_parts(params: Mapping[str, str], names: Mapping[str, Mapping[str, str]]) -> List[str]:
    """The feed in plain words, one part per filter ("Driver: Crude oil, Rupee"), for the list and the alert."""
    lab = {"tab": "Region", "market": "Market", "corporate": "Corporate activity", "country": "Country", "outlet": "Provider", "driver": "Driver",
           "sector": "Indian sector", "lang": "Language", "tagged": "Matched driver", "reach": "Sector reached"}
    out: List[str] = []
    for k in FEED_ORDER:
        v = params.get(k)
        if not v:
            continue
        if k in lab:
            vals = [names.get(k, {}).get(x, x) for x in v.split(",")]
            out.append(f"{lab[k]}: {', '.join(vals)}")
        elif k == "importance":
            out.append("High importance" if v == "high" else "Medium importance and above")
        elif k == "official":
            out.append("Official releases only")
        elif k == "q":
            out.append(f"Words: {v}")
        elif k == "hours":
            out.append(f"Last {v} hours")
        elif k == "sym":
            out.append(f"Instrument: {v}")
        elif k == "wl":
            out.append("My watchlists")
        elif k == "hold":
            out.append("My holdings")
    return out or ["Every story on the desk"]


def feed_filters(params: Mapping[str, str], watchlist: Sequence[str] = (), holdings: Sequence[str] = ()) -> desk.Filters:
    """The desk's Filters for a saved feed, the member's own symbols read in for "my watchlists" and "my holdings" (at most 60, as the desk)."""
    f = desk.parse(tab=params.get("tab", ""), hours=desk.WINDOW_H, market=params.get("market", ""), corporate=params.get("corporate", ""),
                   country=params.get("country", ""), outlet=params.get("outlet", ""), driver=params.get("driver", ""),
                   sector=params.get("sector", ""), importance=params.get("importance", ""), official=params.get("official", ""),
                   lang=params.get("lang", ""), q=params.get("q", ""), tagged=params.get("tagged", ""), reach=params.get("reach", ""))
    syms: List[str] = []
    if params.get("sym"):
        syms.append(params["sym"])
    if params.get("wl"):
        syms += list(watchlist)
    if params.get("hold"):
        syms += list(holdings)
    if params.get("sym") or params.get("wl") or params.get("hold"):
        syms = list(dict.fromkeys(syms))[:60] or ["-"]        # the member follows none: the feed matches no story, as the desk would
    return replace(f, symbols=tuple(syms))


def feed_matches(story: Mapping[str, Any], f: desk.Filters) -> bool:
    """The desk's own match (world/desk.py matches), with the time window read from the story itself: a saved feed alerts on a new story and the
    digest reads its own period, so the feed's hours never hide a story the job is looking at."""
    return desk.matches(dict(story), f, datetime.fromisoformat(story["lastSeen"]), BANDS)


# ------------------------------------------------------------------------------------------------ what a member follows
@dataclass
class Place:
    """One NSE symbol a member follows: its name, the NSE nodes a rule on which reaches it, and its accepted filing figures by driver."""
    symbol: str
    name: str
    codes: Set[str] = field(default_factory=set)
    facts: Dict[str, Mapping[str, Any]] = field(default_factory=dict)     # driver code -> the newest public fact of a kind it touches


@dataclass
class Fund:
    code: str
    name: str
    holdings: List[Dict[str, Any]] = field(default_factory=list)          # {name, symbol, pct, codes}
    as_of: Optional[str] = None


@dataclass
class Member:
    id: Any
    email: str = ""
    plan: str = "free"
    admin: bool = False
    feeds: List[Dict[str, Any]] = field(default_factory=list)              # {id, name, params, alert}
    holdings: List[str] = field(default_factory=list)
    watchlist: List[str] = field(default_factory=list)
    places: Dict[str, Place] = field(default_factory=dict)
    funds: List[Fund] = field(default_factory=list)
    prefs: Dict[str, Any] = field(default_factory=dict)

    @property
    def parts(self) -> Dict[str, bool]:
        return plan_parts(self.plan, self.admin)


PREFS_DEFAULT: Dict[str, Any] = {"holdings": True, "watchlists": True, "emailAlerts": False, "quietStart": QUIET_DEFAULT[0], "quietEnd": QUIET_DEFAULT[1],
                                 "dailyCap": CAP_DEFAULT, "digestDaily": False, "digestWeekly": False, "digestEmail": False}
PREFS_COLUMNS = {"holdings": "holdings", "watchlists": "watchlists", "emailAlerts": "email_alerts", "quietStart": "quiet_start", "quietEnd": "quiet_end",
                 "dailyCap": "daily_cap", "digestDaily": "digest_daily", "digestWeekly": "digest_weekly", "digestEmail": "digest_email"}


def prefs_from_row(row: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if not row:
        return dict(PREFS_DEFAULT)
    return {k: (row[c] if row.get(c) is not None else PREFS_DEFAULT[k]) for k, c in PREFS_COLUMNS.items()}


def clean_prefs(body: Mapping[str, Any], current: Mapping[str, Any]) -> Dict[str, Any]:
    """A member's changes, each checked: booleans as booleans, hours 0-23, the cap one of CAP_CHOICES. Anything else keeps its current value."""
    out = dict(current)
    for k in ("holdings", "watchlists", "emailAlerts", "digestDaily", "digestWeekly", "digestEmail"):
        if isinstance(body.get(k), bool):
            out[k] = body[k]
    for k in ("quietStart", "quietEnd"):
        v = body.get(k)
        if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= 23:
            out[k] = v
    v = body.get("dailyCap")
    if isinstance(v, int) and not isinstance(v, bool) and v in CAP_CHOICES:
        out["dailyCap"] = v
    return out


def place_of(symbol: str, name: str, cls: Mapping[str, str], facts: Sequence[Mapping[str, Any]]) -> Place:
    """A followed symbol's NSE nodes (Part 18's company_nodes and up_codes) and its accepted figures by the drivers they touch."""
    codes: Set[str] = set()
    for n in L.company_nodes(cls):
        codes |= L.up_codes(n)
    by: Dict[str, Mapping[str, Any]] = {}
    for d, fs in L.fact_drivers(facts).items():
        by.setdefault(d, fs[0])
    return Place(symbol, name or symbol, codes, by)


def fund_of(code: str, name: str, port: Optional[Mapping[str, Any]], basics: Mapping[str, str]) -> Fund:
    """A held fund's placed Indian shares (Part 18's holding_codes), from its latest monthly portfolio."""
    held = []
    for h in (port or {}).get("holdings") or ():
        if h.get("assetClass") != "equity" or h.get("sector") == L.ABROAD:
            continue
        codes = L.holding_codes(h, basics.get(h.get("stockSymbol") or ""))
        if codes:
            held.append({"name": h.get("name") or "", "symbol": h.get("stockSymbol"), "pct": float(h.get("pct") or 0), "codes": codes})
    return Fund(str(code), name, held, (port or {}).get("asOf"))


# ------------------------------------------------------------------------------------------------ how a story reaches them
RouteFn = Callable[[Set[str]], Dict[str, Dict[str, Any]]]


def library_routes(library: Mapping[str, Any]) -> RouteFn:
    """Part 18's routes(), remembered per set of NSE nodes for one run."""
    seen: Dict[frozenset, Dict[str, Dict[str, Any]]] = {}

    def fn(codes: Set[str]) -> Dict[str, Dict[str, Any]]:
        k = frozenset(codes)
        if k not in seen:
            seen[k] = L.routes(library, set(codes))
        return seen[k]
    return fn


def _tagged(story: Mapping[str, Any]) -> List[Tuple[str, str]]:
    return [(t["code"], t.get("name") or t["code"]) for t in story.get("tagged") or ()]


def symbol_link(story: Mapping[str, Any], place: Place, routes_of: RouteFn, named: Optional[Set[str]] = None) -> Optional[Dict[str, Any]]:
    """How the story reaches one followed company, the most direct way first (Part 18's order): it names the company, its driver touches a
    figure the company disclosed, or a channel rule takes its driver to the company's place. None when it does not reach it."""
    named = named if named is not None else named_symbols(story)
    if place.symbol in named:
        return {"how": "direct", "kindLabel": KIND_LABEL["direct"], "line": f"The story's reports name {place.name}.", "driver": None, "strength": None}
    tags = _tagged(story)
    for code, dname in tags:
        f = place.facts.get(code)
        if f:
            via = L.fact_via(f)
            return {"how": "filing", "kindLabel": KIND_LABEL["filing"], "line": f"{dname}: {via[:1].lower()}{via[1:]}", "driver": code, "strength": None}
    if place.codes:
        reach = routes_of(place.codes)
        for code, dname in tags:
            r = reach.get(code)
            if r and r["routes"]:
                best = r["routes"][0]
                return {"how": "rule", "kindLabel": KIND_LABEL["rule"], "line": L.route_via(dname, best), "driver": code, "strength": best["strength"]}
    return None


def fund_link(story: Mapping[str, Any], fund: Fund, library: Mapping[str, Any], named: Optional[Set[str]] = None) -> Optional[Dict[str, Any]]:
    """How the story reaches a held fund: it names a company the fund holds, or a channel rule takes its driver to holdings worth a share of
    the fund's weight (Part 18's roll-up)."""
    named = named if named is not None else named_symbols(story)
    hit = [h for h in fund.holdings if h.get("symbol") and h["symbol"] in named]
    if hit:
        pct = sum(h["pct"] for h in hit)
        who = ", ".join(h["name"] for h in hit[:NAMES_SHOWN])
        return {"how": "direct", "kindLabel": FUND_LABEL, "driver": None, "share": round(pct, 2),
                "line": f"The story's reports name {who}, {L._pct(pct)}% of the fund's weight."}
    by = {d["code"]: d for d in library.get("drivers") or ()}
    for code, dname in _tagged(story):
        d = by.get(code)
        if not d:
            continue
        rules = [x for c in d.get("channels") or () for x in c.get("rules") or ()]
        reached = [h for h in fund.holdings if any(str(x.get("code") or "") in h["codes"] for x in rules)]
        if reached:
            pct = sum(h["pct"] for h in reached)
            n = len(reached)
            return {"how": "rule", "kindLabel": FUND_LABEL, "driver": code, "share": round(pct, 2),
                    "line": (f"{L._pct(pct)}% of the fund's weight is in {n} holding{'s' if n != 1 else ''} that {dname} reaches through FinLit's "
                             "channel rules.")}
    return None


def reaches(story: Mapping[str, Any], m: Member, routes_of: RouteFn, library: Mapping[str, Any], for_alert: bool) -> List[Dict[str, Any]]:
    """Everything of the member's the story reaches, each with where and how. For an alert: only the saved feeds that alert, and holdings and
    watchlist stocks only on a plan with alerts during the day, through a direct, filing or direct-strength rule link, and only where the member
    left them on (D118). For the digest: every feed, every link, and funds, as the plan opens them (D119)."""
    parts = m.parts
    named = named_symbols(story)
    out: List[Dict[str, Any]] = []
    for fd in m.feeds:
        if for_alert and not fd.get("alert", True):
            continue
        if feed_matches(story, feed_filters(fd["params"], m.watchlist, m.holdings)):
            out.append({"where": "feed", "id": fd["id"], "name": fd["name"], "how": "feed", "line": f"Matches your saved feed “{fd['name']}”."})
    lists = []
    if parts["shares"] and (parts["instant"] or not for_alert):
        if not for_alert or m.prefs.get("holdings", True):
            lists.append(("holding", m.holdings))
        if not for_alert or m.prefs.get("watchlists", True):
            lists.append(("watchlist", [s for s in m.watchlist if s not in m.holdings]))
    for where, syms in lists:
        for sym in syms:
            p = m.places.get(sym)
            if not p:
                continue
            link = symbol_link(story, p, routes_of, named)
            if not link:
                continue
            if for_alert and not instant_ok(link):
                continue
            out.append({"where": where, "symbol": sym, "name": p.name, **link})
    if parts["funds"] and not for_alert:
        for fu in m.funds:
            link = fund_link(story, fu, library, named)
            if link:
                out.append({"where": "fund", "code": fu.code, "name": fu.name, **link})
    return out


def instant_ok(link: Mapping[str, Any]) -> bool:
    """A holding or watchlist link strong enough for an alert during the day: the story names the company, its driver touches a figure the
    company disclosed, or a channel rule of direct strength (Part 9's "Direct link") reaches it. Weaker rule links wait for the digest."""
    return link.get("how") in ("direct", "filing") or (link.get("how") == "rule" and link.get("strength") == "strong")


# ------------------------------------------------------------------------------------------------ the words of an alert
def _names(xs: Sequence[str]) -> str:
    xs = list(dict.fromkeys(xs))
    if len(xs) <= NAMES_SHOWN:
        return ", ".join(xs[:-1]) + (" and " if len(xs) > 1 else "") + xs[-1] if xs else ""
    return ", ".join(xs[:NAMES_SHOWN]) + f" and {len(xs) - NAMES_SHOWN} more"


def topic_of(story: Mapping[str, Any]) -> Optional[str]:
    tags = _tagged(story)
    if tags:
        return tags[0][1]
    d = story.get("driver")
    return d.get("name") if isinstance(d, Mapping) else None


def lead_line(story: Mapping[str, Any], reasons: Sequence[Mapping[str, Any]]) -> str:
    """'A high-importance story about Crude oil touches 2 of your holdings and 1 stock on your watchlists, and matches your saved feed “Energy”.'"""
    level = ((story.get("importance") or {}).get("label") or "").lower()
    topic = topic_of(story)
    hold = [r for r in reasons if r["where"] == "holding"]
    watch = [r for r in reasons if r["where"] == "watchlist"]
    feeds = [r["name"] for r in reasons if r["where"] == "feed"]
    bits = []
    if hold:
        bits.append(f"{len(hold)} of your holdings" if len(hold) != 1 else "1 of your holdings")
    if watch:
        bits.append(f"{len(watch)} {'stock' if len(watch) == 1 else 'stocks'} on your watchlists")
    s = (f"A {level}-importance story" if level else "A world story") + (f" about {topic}" if topic else "")
    if bits:
        s += " touches " + " and ".join(bits)
    if feeds:
        s += (", and" if bits else "") + f" matches your saved feed{'s' if len(feeds) > 1 else ''} " + _names([f"“{x}”" for x in feeds])
    return s + "."


def symbol_line(r: Mapping[str, Any]) -> str:
    """One followed company in an alert: 'Asian Paints, crude oil: linked through ... (Annual report 2025-26, FY26, p. 112).'"""
    if r.get("how") == "direct":
        return f"{r['name']}: named in the story's reports."
    line = str(r.get("line") or "").rstrip(".")
    return f"{r['name']}, {L._lower_first(line)}."


def alert_text(story: Mapping[str, Any], reasons: Sequence[Mapping[str, Any]], with_headline: bool = True) -> Tuple[str, str]:
    """(title, body) of one alert. The title is the story's lead headline; without it (a headline that fails the alert wording check) FinLit's
    own words name the story. The body: the lead line, then how it reaches each company, then "Exposure, not a forecast."."""
    lead = lead_line(story, reasons)
    if with_headline:
        title = " ".join(str(story.get("title") or "").split())
        title = title if len(title) <= TITLE_MAX else title[:TITLE_MAX - 1].rstrip() + "…"
    else:
        topic = topic_of(story)
        title = f"A world story about {topic} reaches what you follow" if topic else "A world story reaches what you follow"
    lines = [lead]
    for r in reasons:
        if r["where"] in ("holding", "watchlist"):
            lines.append(symbol_line(r))
        if len(lines) > 1 + NAMES_SHOWN:
            break
    more = sum(1 for r in reasons if r["where"] in ("holding", "watchlist")) - (len(lines) - 1)
    if more > 0:
        lines.append(f"And {more} more on the story's page.")
    lines.append(ALERT_FOOT)
    return title, " ".join(lines)


def words_for(story: Mapping[str, Any], reasons: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """The alert's words after the alert wording check (flags.alert_problems, the "alert" profile). The headline is tried first; when it fails
    the check, FinLit's own words name the story instead (the headline stays on the story page); when those fail too, the alert is withheld
    with the phrases that failed."""
    title, body = alert_text(story, reasons, True)
    problems = flags.alert_problems(f"{title} {body}")
    if not problems:
        return {"title": title, "body": body, "status": "ok", "reason": None}
    head = flags.alert_problems(title)
    title2, body2 = alert_text(story, reasons, False)
    again = flags.alert_problems(f"{title2} {body2}")
    if not again:
        return {"title": title2, "body": body2, "status": "ok", "reason": f"headline not shown in the alert: {', '.join(head or problems)}"}
    return {"title": title2, "body": body2, "status": "withheld", "reason": "alert wording: " + ", ".join(dict.fromkeys(problems + again))}


# ------------------------------------------------------------------------------------------------ quiet hours, the cap, the clock
def ist(now: datetime) -> datetime:
    return now.astimezone(IST)


def in_quiet(now: datetime, start: int, end: int) -> bool:
    """Inside the member's quiet hours (IST, from start:00 to end:00; across midnight when start > end; none when they are equal)."""
    h = ist(now).hour
    if start == end:
        return False
    return start <= h < end if start < end else (h >= start or h < end)


def day_start(now: datetime) -> datetime:
    """The start of the IST day of `now`, in UTC (the daily cap counts from it)."""
    t = ist(now)
    return datetime(t.year, t.month, t.day, tzinfo=IST).astimezone(timezone.utc)


def is_new(story: Mapping[str, Any], now: datetime) -> bool:
    return datetime.fromisoformat(story["firstSeen"]) >= now - timedelta(hours=NEW_H)


def digest_due(now: datetime, wrap_built: bool) -> bool:
    """The daily digest is built from 21:00 IST once the evening wrap of the day is stored (Part 11, from 20:30), or from 21:45 without it."""
    hm = (ist(now).hour, ist(now).minute)
    return hm >= DIGEST_AT and (wrap_built or hm >= DIGEST_LATEST_WAIT)


def periods_due(now: datetime) -> List[Tuple[str, datetime, datetime]]:
    """(period, start, end) of the editions owed today: the day's (the 24 hours to 21:00 IST) and, on Sunday, the week's (7 days to it)."""
    t = ist(now)
    end = datetime(t.year, t.month, t.day, DIGEST_AT[0], DIGEST_AT[1], tzinfo=IST).astimezone(timezone.utc)
    out = [("daily", end - timedelta(days=1), end)]
    if t.weekday() == WEEKLY_DAY:
        out.append(("weekly", end - timedelta(days=7), end))
    return out


def period_text(start: datetime, end: datetime) -> str:
    a, b = ist(start), ist(end)
    return f"{a.day} {a.strftime('%b, %H:%M')} to {b.day} {b.strftime('%b %Y, %H:%M')} IST"


# ------------------------------------------------------------------------------------------------ the digest
def _display_title(story: Mapping[str, Any]) -> Tuple[str, bool]:
    """The headline, or FinLit's line of facts when the headline itself fails the alert wording check (it stays on the story page)."""
    t = " ".join(str(story.get("title") or "").split())
    if flags.alert_problems(t):
        return str(story.get("facts") or "A world story"), True
    return t, False


def _entry(story: Mapping[str, Any], link: Mapping[str, Any], now: datetime) -> Dict[str, Any]:
    title, held = _display_title(story)
    last = datetime.fromisoformat(story["lastSeen"])
    return {"id": int(story["id"]), "title": title, "headlineHeld": held, "href": f"/world/story/{int(story['id'])}",
            "outlet": (story.get("lead") or {}).get("outlet") or "", "outlets": int(story.get("outlets") or 0),
            "when": desk.hhmm_day(last, now), "lastSeen": story["lastSeen"],
            "importance": (story.get("importance") or {}).get("label"), "how": link.get("how"), "kindLabel": link.get("kindLabel"),
            "line": link.get("line"), "driver": link.get("driver")}


def _newest(xs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Newest first (the latest report), then the newest story: never by a figure."""
    return sorted(xs, key=lambda e: (e["lastSeen"], e["id"]), reverse=True)


def channel_line(library: Mapping[str, Any], code: str, used: Sequence[Mapping[str, Any]]) -> str:
    """'How this reaches India: through the input cost and realisation channels.' The channels the driver's rules use for what the member
    follows, else every channel of the driver in the library."""
    d = next((x for x in library.get("drivers") or () if x["code"] == code), None)
    names: List[str] = []
    for r in used:
        line = str(r.get("line") or "")
        m = re.search(r"through the (.+?) channel", line)
        if m:
            names.append(m.group(1))
    if not names and d:
        names = [str(c.get("name") or "").lower() for c in d.get("channels") or () if c.get("name")]
    names = list(dict.fromkeys(n for n in names if n))
    if not names:
        return "How this reaches India: the stories name companies you follow."
    return f"How this reaches India: through the {_names(names)} channel{'s' if len(names) > 1 else ''}."


def assemble_digest(m: Member, stories: Sequence[Mapping[str, Any]], period: str, start: datetime, end: datetime, library: Mapping[str, Any],
                    routes_of: RouteFn, now: datetime) -> Dict[str, Any]:
    """One member's digest of a period: the market-moving stories of the period that reached what the member follows, grouped by holding (and
    watchlist stock, and fund, and saved feed) and by driver, each story with how it reaches it and the driver's channel line. Pure."""
    parts = m.parts
    lib_by = {d["code"]: d for d in library.get("drivers") or ()}
    picked = []
    for s in stories:
        last = datetime.fromisoformat(s["lastSeen"])
        if not (start <= last < end) or not story_is_market_moving(s):
            continue
        rs = reaches(s, m, routes_of, library, for_alert=False)
        if rs:
            picked.append((s, rs))
    picked.sort(key=lambda x: (x[0]["lastSeen"], int(x[0]["id"])), reverse=True)
    picked = picked[:DIGEST_STORIES]
    groups: Dict[str, Dict[str, Dict[str, Any]]] = {"holding": {}, "watchlist": {}, "fund": {}, "feed": {}}
    drivers: Dict[str, Dict[str, Any]] = {}
    for s, rs in picked:
        for r in rs:
            where = r["where"]
            key = str(r.get("symbol") or r.get("code") or r.get("id"))
            g = groups[where].setdefault(key, {"key": key, "name": r["name"], "stories": [],
                                               "href": (f"/stocks/{r['symbol']}" if r.get("symbol") else f"/funds/{r['code']}" if where == "fund"
                                                        else feed_href(next((f["params"] for f in m.feeds if f["id"] == r.get("id")), {}), r.get("id")))})
            if where in ("holding", "watchlist"):
                g["symbol"] = r["symbol"]
            g["stories"].append(_entry(s, r if where != "feed" else {"how": "feed", "kindLabel": "Matches the feed", "line": r["line"]}, now))
            code = r.get("driver")
            if code and code in lib_by:
                dg = drivers.setdefault(code, {"code": code, "name": lib_by[code]["name"], "href": f"/world/drivers/{code}", "stories": [], "reaches": [],
                                               "_used": []})
                if int(s["id"]) not in {x["id"] for x in dg["stories"]}:
                    dg["stories"].append(_entry(s, r, now))
                dg["reaches"].append(r["name"])
                dg["_used"].append(r)
    out_groups = {}
    for where, gs in groups.items():
        rows = []
        for g in gs.values():
            g["more"] = max(0, len(g["stories"]) - GROUP_STORIES)
            g["stories"] = _newest(g["stories"])[:GROUP_STORIES]
            rows.append(g)
        rows.sort(key=lambda g: g["name"].lower())          # alphabetical: never by a figure
        out_groups[where] = rows
    drv = []
    for code in [d["code"] for d in library.get("drivers") or ()]:          # the driver library's own order
        dg = drivers.get(code)
        if not dg:
            continue
        dg["channel"] = channel_line(library, code, dg.pop("_used"))
        dg["reaches"] = list(dict.fromkeys(dg["reaches"]))
        dg["stories"] = _newest(dg["stories"])[:GROUP_STORIES]
        drv.append(dg)
    follows = bool(m.feeds or (parts["shares"] and (m.holdings or m.watchlist)) or (parts["funds"] and m.funds))
    locked = {}
    if not parts["shares"]:
        locked["shares"] = LOCK_SHARES
    if not parts["funds"]:
        locked["funds"] = LOCK_FUNDS
    return {"period": period, "label": PERIOD_LABEL[period], "line": DIGEST_LINE, "from": start.isoformat(), "to": end.isoformat(),
            "periodText": period_text(start, end), "builtAt": now.isoformat(), "stories": len(picked),
            "holdings": out_groups["holding"], "watchlist": out_groups["watchlist"], "funds": out_groups["fund"], "feeds": out_groups["feed"],
            "drivers": drv, "empty": None if picked else (EMPTY_DIGEST if follows else NOTHING_FOLLOWED), "locked": locked,
            "method": list(METHOD), "label2": LABEL, "disclaimer": DISCLAIMER}


def digest_lines(d: Mapping[str, Any]) -> List[str]:
    """Every line of FinLit's own words in a digest (the tests run them through the alert profile; headlines are third-party words)."""
    out = [d["label"], d["line"], d["periodText"], d.get("empty") or "", *(d.get("method") or ()), d["disclaimer"], *(d.get("locked") or {}).values()]
    for where in ("holdings", "watchlist", "funds", "feeds"):
        for g in d.get(where) or ():
            out += [x["line"] or "" for x in g["stories"]]
    for g in d.get("drivers") or ():
        out.append(g["channel"])
        out += [x["line"] or "" for x in g["stories"]]
    return [x for x in out if x]


def digest_text(d: Mapping[str, Any], site_url: str) -> Tuple[str, str]:
    """(subject, body) of the digest e-mail: plain paragraphs (the designed mail makes the links clickable)."""
    subject = f"{d['label']}: {d['stories']} world {'story' if d['stories'] == 1 else 'stories'} reached what you follow"
    paras = [f"{d['label']}, {d['periodText']}.", d["line"]]
    if d.get("empty"):
        paras.append(d["empty"])

    def block(head: str, gs: Sequence[Mapping[str, Any]]) -> None:
        if not gs:
            return
        lines = [head.upper()]
        for g in gs:
            lines.append(f"{g['name']}")
            for x in g["stories"]:
                lines.append(f"  {x['title']} ({x['outlet']}, {x['when']}): {site_url}{x['href']}")
                if x.get("line"):
                    lines.append(f"  {x['kindLabel']}. {x['line']}")
        paras.append("\n".join(lines))
    block("By holding", d.get("holdings") or ())
    block("Watchlist stocks", d.get("watchlist") or ())
    block("Funds", d.get("funds") or ())
    block("Saved feeds", d.get("feeds") or ())
    if d.get("drivers"):
        lines = ["BY DRIVER"]
        for g in d["drivers"]:
            lines.append(f"{g['name']}. {g['channel']}")
            for x in g["stories"]:
                lines.append(f"  {x['title']}: {site_url}{x['href']}")
        paras.append("\n".join(lines))
    paras.append(f"Read it in the app: {site_url}/world/digest")
    paras.append(LABEL + ". " + d["disclaimer"])
    return subject, "\n\n".join(paras)


def alerts_mail_text(rows: Sequence[Mapping[str, Any]], site_url: str) -> Tuple[str, str]:
    """(subject, body) of the e-mail that carries one run's alerts for one member."""
    n = len(rows)
    subject = f"Global Desk: {n} world {'story' if n == 1 else 'stories'} reached what you follow"
    paras = []
    for r in rows:
        paras.append(f"{r['title']}\n{r['body']}\n{site_url}{r['link']}")
    paras.append(f"Every alert: {site_url}/world/alerts")
    paras.append(DISCLAIMER)
    return subject, "\n\n".join(paras)


WHY_ALERTS = "You get this because you switched on Global Desk alerts by e-mail. Turn them off in Global Desk alerts, Preferences."
WHY_DIGEST = "You get this because you switched on the Global Desk digest by e-mail. Turn it off in Global Desk alerts, Preferences."


def lines(*texts: Iterable[str]) -> List[str]:
    return [t for ts in texts for t in ts]


def day_key(now: datetime) -> date:
    return ist(now).date()
