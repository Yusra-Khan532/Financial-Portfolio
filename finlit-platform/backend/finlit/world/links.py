"""Global links (Global Desk Part 18, docs/WORLD.md D113-D116, task #647): the world drivers and the recent Global Desk stories that reach one
company, one Sector Pulse group or one fund, and HOW each reaches it. The owner's goal: "by which we can understand that which sector can be
affected, and which shares could be affected".

Built only from what the desk already holds, never from a new estimate:
    Part 9    the channel rules (driver -> channel -> NSE sector, industry or basic industry), and its company notes;
    Part 13   the company's own disclosed figures (status 'verified' only, quoted, with the filing's link and page) and labelled industry defaults;
    Part 14   sector co-movement (14a) and analogs (14b) for the FinLit sector; company statistics only behind flags.company_stats_shown();
    Part 15   the v2 impact cards (published or approved only), their sector lines and their company lines;
    Part 17   the 7-day sector heat: which drivers are active, their stories, and each cell's intensity (Gold tier).

A link is one of three kinds, and every story says which:
    direct    the story's reports name the company (Part 2's entity co:SYMBOL);
    filing    the story's driver touches a kind of exposure the company itself disclosed (impact_v2.DRIVER_EXPOSURE), quoted with its report and page;
    rule      a Part 9 rule takes the story's driver to the company's sector, industry or basic industry (or to the group, or to a fund's holdings).

Pure functions here; the routes and the database reads are in links_api.py. Describes; never advises. Exposure, not a forecast.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from .. import taxonomy as tx
from ..auth import entitlements as ent
from . import channels as C
from . import exposure as X
from . import sector_heat as H
from .impact_v2 import DRIVER_EXPOSURE
from .wire_view import IST


def desk_kept(s: Mapping[str, Any]) -> bool:
    """desk.kept, without importing the desk here: the market gate kept it, or the story was read before the gate existed."""
    m = s.get("market")
    return m is None or bool(m.get("kept"))

TITLE = "Global links"
LABEL = "Exposure, not a forecast"
WINDOW = "7d"
WINDOW_LABEL = "Last 7 days"
DESK_HOURS = 72                     # the desk's longest window: a driver's desk link opens its stories there
MAX_STORIES = 12
MAX_ROUTES = 6
MAX_FACTS = 12
MAX_HOLDINGS = 8
NO_STORY = "No world story linked in the last 7 days"
NO_CLASS = ("FinLit holds no NSE sector, industry or basic industry for this company yet, so no channel rule can be matched to it. Stories that "
            "name the company are still listed.")
NO_RULE = "No channel rule in FinLit's driver library reaches this company's sector, industry or basic industry."
NO_RULE_GROUP = "No channel rule in FinLit's driver library reaches this group's sectors, industries or basic industries."
NO_FACT = "No figure from this company's own reports has been checked and accepted by the FinLit team yet."
NO_FACT_GROUP = "No company in this group has a figure from its own reports checked and accepted by the FinLit team yet."
QUIET = "No story matched to this driver in the last 7 days, and its market series made no large move."
LINE_STOCK = ("The world drivers that reach {name} through FinLit's channel rules and the company's own reports, and the Global Desk stories of the "
              "last 7 days linked to it. Each link says how it reaches the company.")
LINE_SECTOR = ("The world drivers that reach {name} through FinLit's channel rules, the Global Desk stories of the last 7 days linked to it, and the "
               "figures its companies disclose in their own reports.")
LINE_FUND = ("The world drivers that reach this fund's shares through FinLit's channel rules, as a share of the fund's weight, from its latest "
             "monthly portfolio; and the Global Desk stories of the last 7 days linked to them.")
METHOD = (
    "A channel rule (the driver library) says how a driver tends to reach a sector, an industry or a basic industry; a rule on a sector covers "
    "every industry in it.",
    "A filing link is a figure the company states in its own report, read on the page quoted and accepted by the FinLit team, of the kind the "
    "driver touches (imported inputs, export revenue, foreign-currency debt, US FDA sites and others).",
    "Stories come from the Global Desk's last 7 days: those whose reports name the company, and those matched to a driver that reaches it.",
    "Links describe exposure only: they say nothing about where a price goes next, and they never explain a price move.",
)
KIND_LABEL = {"direct": "Names the company", "filing": "Linked through a filing", "rule": "Linked through a channel rule"}
FUND_KIND_LABEL = {"rule": "Linked through the fund's holdings"}
HEAT_LINE = "Sector heat, last 7 days (Part 17): how much the driver is in the news and how far its series moved, for this sector, out of 100."
STATS_CAPTION = "Past co-movement, not a forecast. Computed by FinLit."
LOCK_COMPANY = ("Stories that name the company, links through its own reports and its disclosed figures are part of "
                + ent.part_of("equity") + ".")
LOCK_GOLD = "Sector heat and FinLit's sector statistics are part of " + ent.part_of("gold") + ", like Sector Pulse and Sector Rotation."
LOCK_PLATINUM = "Company-level statistics are part of " + ent.part_of("platinum") + "."
FUND_PLAN = "Fund exposure to world drivers is part of " + ent.part_of("mfetf") + "."
SECTOR_PLAN = "Global links on sector pages are part of " + ent.part_of("gold") + ", like Sector Pulse and Sector Rotation."
COVER_LINE = ("{placed}% of the fund's weight is in Indian shares FinLit can place in NSE's sectors; the links below cover that part only. "
              "{abroad}% is in shares listed abroad, {unplaced}% in shares FinLit cannot place yet, and {other}% in bonds, cash and other "
              "assets, which channel rules do not cover.")
NO_PORTFOLIO = "No monthly portfolio is stored for this fund yet, so its holdings cannot be linked to world drivers."
NO_EQUITY = "The fund's latest portfolio holds no Indian shares FinLit can place in NSE's sectors, so no channel rule reaches it."
DISCLAIMER = ("Describes how world drivers reach Indian sectors, companies and funds, from FinLit's channel rules and the companies' own reports; "
              "not a recommendation. Information only, not investment advice.")
LEVELS = ("free", "equity", "gold", "platinum", "admin")
_RANK = {k: i for i, k in enumerate(LEVELS)}


# ------------------------------------------------------------------------------------------------ who sees what (D114)
def link_level(ctx: Any) -> str:
    """free | equity | gold | platinum | admin, read the way every plan check reads it (auth/entitlements.py). Free and the Mutual Fund + ETF
    plan see the sector part; the Equity plans (Equity Portfolio, Combined) add the company part; Gold adds sector heat and sector statistics;
    Platinum adds company statistics (behind the world_company_stats switch)."""
    if ctx is None or getattr(ctx, "user_id", None) is None:
        return "free"
    try:
        if ent.sees_all(ctx):
            return "admin"
    except Exception:   # nosec B110 - an unreadable context reads as the member's own plan
        pass
    key = str(getattr(ctx, "plan_key", "") or "")
    rank = ent.KEY_RANK.get(key, 0) if key else ent.RANK.get(str(getattr(ctx, "plan", "basic")), 0)
    if rank >= ent.KEY_RANK["platinum"]:
        return "platinum"
    if rank >= ent.KEY_RANK["gold"]:
        return "gold"
    try:
        return "equity" if ent.in_area(ctx, "eq") else "free"
    except Exception:
        return "free"


def at_least(level: str, floor: str) -> bool:
    return _RANK.get(level, 0) >= _RANK[floor]


def fund_open(ctx: Any) -> bool:
    """D115: the Mutual Fund + ETF, Combined, Gold and Platinum plans, and administrators."""
    if ctx is None or not getattr(ctx, "authed", getattr(ctx, "user_id", None) is not None):
        return False
    try:
        return bool(ent.sees_all(ctx) or ent.in_area(ctx, "mf"))
    except Exception:
        return False


def sector_open(ctx: Any) -> bool:
    """D116: the Gold tier and administrators, exactly as Sector Pulse (sector_api._locked)."""
    if ctx is None:
        return False
    return bool(ent.sees_all(ctx) or (getattr(ctx, "authed", False) and ent.has(getattr(ctx, "plan", "basic"), "gold")))


# ------------------------------------------------------------------------------------------------ the NSE places a link can reach
def company_nodes(cls: Mapping[str, str]) -> List[Dict[str, Any]]:
    """The company's NSE basic industry, industry and sector nodes that exist (most specific first)."""
    out = []
    for level, field in (("basic_industry", "basic_industry"), ("industry", "industry"), ("sector", "sector")):
        n = C.find(level, cls.get(field) or "") if cls.get(field) else None
        if n:
            out.append(n)
    return out


def up_codes(n: Mapping[str, Any]) -> Set[str]:
    """A node and the nodes above it: a rule on any of them reaches it."""
    out = {n["code"], n["sectorCode"]}
    if n.get("industryCode"):
        out.add(n["industryCode"])
    return out


def down_codes(n: Mapping[str, Any]) -> Set[str]:
    """A node and every node under it (a group page: a rule on a basic industry of the group reaches the group)."""
    out = {n["code"]}
    for c, m in C.nodes().items():
        if n["level"] == "sector" and m["sectorCode"] == n["code"]:
            out.add(c)
        elif n["level"] == "industry" and m.get("industryCode") == n["code"]:
            out.add(c)
    return out


def _route(c: Mapping[str, Any], x: Mapping[str, Any]) -> Dict[str, Any]:
    return {"channel": c.get("name") or "", "mechanism": c.get("mechanismLabel") or "", "channelLine": c.get("line") or "",
            "code": x.get("code") or "", "level": x.get("levelLabel") or "", "target": x.get("name") or "", "sector": x.get("sector") or "",
            "effect": x.get("effect") or "", "effectLabel": x.get("effectLabel") or "", "strength": x.get("strength") or "weak",
            "strengthLabel": x.get("strengthLabel") or "", "line": x.get("line") or "", "why": x.get("why") or "", "caveat": x.get("caveat") or "",
            "pulse": x.get("pulse")}


def routes(library: Mapping[str, Any], codes: Set[str]) -> Dict[str, Dict[str, Any]]:
    """driver code -> {driver, routes}: every active rule whose NSE node is in `codes`, in the library's own order (never by a figure)."""
    out: Dict[str, Dict[str, Any]] = {}
    for d in library.get("drivers") or ():
        rs = [_route(c, x) for c in d.get("channels") or () for x in c.get("rules") or () if str(x.get("code") or "") in codes]
        if rs:
            rs.sort(key=lambda r: (-H.STRENGTH_W.get(r["strength"], 0.5), r["channel"], r["target"]))
            out[d["code"]] = {"driver": d, "routes": rs}
    return out


def company_notes(library: Mapping[str, Any], symbol: str) -> Dict[str, List[Dict[str, Any]]]:
    """Part 9's notes on one company, by driver: the channel, the line, its basis and its sources."""
    out: Dict[str, List[Dict[str, Any]]] = {}
    for d in library.get("drivers") or ():
        for c in d.get("channels") or ():
            for x in c.get("companies") or ():
                if x.get("symbol") == symbol:
                    out.setdefault(d["code"], []).append({"channel": c.get("name") or "", "line": x.get("line") or "", "why": x.get("why") or "",
                                                          "basisLabel": x.get("basisLabel") or "", "effectLabel": x.get("effectLabel") or "",
                                                          "strengthLabel": x.get("strengthLabel") or "", "caveat": x.get("caveat") or "",
                                                          "sources": x.get("sources") or []})
    return out


def drivers_of_type(type_: str) -> List[str]:
    return [d for d, ts in DRIVER_EXPOSURE.items() if type_ in ts]


def fact_drivers(facts: Sequence[Mapping[str, Any]]) -> Dict[str, List[Mapping[str, Any]]]:
    """driver code -> the company's disclosed figures of a kind the driver touches (impact_v2.DRIVER_EXPOSURE), newest year first."""
    out: Dict[str, List[Mapping[str, Any]]] = {}
    for f in facts:
        for d in drivers_of_type(f["type"]):
            out.setdefault(d, []).append(f)
    return out


def _lower_first(s: str) -> str:
    return s[:1].lower() + s[1:] if s[:2] != s[:2].upper() else s


def fact_via(f: Mapping[str, Any]) -> str:
    """'Linked through raw materials priced off crude oil, share of raw materials: 38% (Annual report 2025-26, FY26, p. 112)'."""
    src = f.get("source") or {}
    title = X.clean(src.get("title") or "") or "the company's report"
    page = f" p. {src['page']}" if src.get("page") else ""
    return f"Linked through {_lower_first(f['label'])}: {f['shown']} ({title}, {f['fyLabel']},{page})".replace(",)", ")")


def route_via(driver_name: str, r: Mapping[str, Any]) -> str:
    """'Crude oil reaches Paints (basic industry) through the input cost channel (direct link)'."""
    lvl = (r.get("level") or "").lower()
    where = f"{r['target']} ({lvl})" if lvl else r["target"]
    return f"{driver_name} reaches {where} through the {(r.get('channel') or '').lower()} channel ({(r.get('strengthLabel') or '').lower()})"


def _pct(x: float) -> str:
    """One decimal; a holding too small to show at one decimal reads "under 0.1", never a misleading 0.0."""
    return "under 0.1" if 0 < x < 0.05 else f"{x:.1f}"


# ------------------------------------------------------------------------------------------------ the 7-day heat (Part 17)
def heat_parts(heat: Optional[Mapping[str, Any]]) -> Tuple[Dict[str, Mapping[str, Any]], Dict[str, Mapping[str, Any]]]:
    """(active driver code -> its column, NSE sector code -> its row) from Part 17's 7-day map."""
    if not heat:
        return {}, {}
    return ({c["code"]: c for c in heat.get("columns") or ()}, {r["code"]: r for r in heat.get("rows") or ()})


def heat_cell(heat: Mapping[str, Any], row: Optional[Mapping[str, Any]], driver: str) -> Optional[Dict[str, Any]]:
    if not row:
        return None
    codes = [c["code"] for c in heat.get("columns") or ()]
    if driver not in codes:
        return None
    cell = row["cells"][codes.index(driver)]
    if not cell.get("linked"):
        return None
    return {"sector": row["name"], "sectorCode": row["code"], "intensity": cell["intensity"], "step": cell["step"], "deskHref": cell["deskHref"],
            "label": H.LABEL}


def _story(s: Mapping[str, Any]) -> Dict[str, Any]:
    return {k: s.get(k) for k in ("id", "title", "outlet", "outlets", "lastSeen", "lastSeenText", "href")} | {"links": []}


def _add(stories: Dict[int, Dict[str, Any]], s: Mapping[str, Any], kind: str, line: str, driver: Optional[str] = None) -> None:
    st = stories.setdefault(int(s["id"]), _story(s))
    link = {"kind": kind, "kindLabel": KIND_LABEL.get(kind, kind), "line": line, "driver": driver}
    if link not in st["links"]:
        st["links"].append(link)


def _order(stories: Dict[int, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Newest first (the latest report), then the newest story: never by a figure."""
    out = list(stories.values())
    for s in out:
        s["links"].sort(key=lambda x: ("direct", "filing", "rule").index(x["kind"]))
        s["how"] = s["links"][0]["kind"] if s["links"] else "rule"
    out.sort(key=lambda s: (str(s.get("lastSeen") or ""), int(s["id"])), reverse=True)
    return out


def _driver_json(d: Mapping[str, Any], col: Optional[Mapping[str, Any]], desk_reach: str) -> Dict[str, Any]:
    return {"code": d["code"], "name": d["name"], "family": d.get("familyLabel") or "", "move": d.get("moveLine") or "",
            "href": f"/world/drivers/{d['code']}", "active": col is not None, "stories": int(col["stories"]) if col else 0,
            "activeText": (f"{int(col['stories'])} {'story' if int(col['stories']) == 1 else 'stories'} in the last 7 days" if col and col["stories"]
                           else ("Its market series made a large move in the last 7 days" if col else QUIET)),
            "deskHref": f"/world?tagged={d['code']}{desk_reach}&hours={DESK_HOURS}" if col else None,
            "routes": [], "moreRoutes": 0, "facts": [], "notes": [], "heat": [], "via": []}


def _lib_by(library: Mapping[str, Any]) -> Dict[str, Mapping[str, Any]]:
    return {d["code"]: d for d in library.get("drivers") or ()}


def _when(now: datetime) -> Dict[str, str]:
    return {"asOf": now.isoformat(), "asOfIst": now.astimezone(IST).strftime("%d %b %Y, %H:%M")}


# ------------------------------------------------------------------------------------------------ a company (D114)
def assemble_stock(symbol: str, name: str, cls: Mapping[str, str], library: Mapping[str, Any], heat: Optional[Mapping[str, Any]],
                   direct: Sequence[Mapping[str, Any]], facts: Sequence[Mapping[str, Any]], defaults: Sequence[Mapping[str, Any]],
                   now: datetime) -> Dict[str, Any]:
    """The full view of one company (every part, as an administrator sees it); trim() cuts it to a reader's plan. `direct`: the desk's stories
    of the last 7 days that name the company (stories_view.collect with lastSeenText and href); `facts`: X.public_fact rows; `defaults`:
    X.public_default rows of the company's industry."""
    nodes = company_nodes(cls)
    codes: Set[str] = set()
    for n in nodes:
        codes |= up_codes(n)
    reach = routes(library, codes)
    notes = company_notes(library, symbol)
    by_fact = fact_drivers(facts)
    cols, rows = heat_parts(heat)
    sec_code = nodes[-1]["sectorCode"] if nodes else None
    row = rows.get(sec_code) if sec_code else None
    lib_by = _lib_by(library)
    drivers: List[Dict[str, Any]] = []
    stories: Dict[int, Dict[str, Any]] = {}
    for s in direct:
        if not desk_kept(s):        # task #646 (D109): a story the market gate left out is not listed (the heat's stories are already kept)
            continue
        _add(stories, s, "direct", f"The story's reports name {name}.")
    for code, d in lib_by.items():
        r = reach.get(code)
        fs = by_fact.get(code) or []
        ns = notes.get(code) or []
        if not (r or fs or ns):
            continue
        col = cols.get(code)
        dj = _driver_json(d, col, f"&reach={sec_code}" if sec_code and r else "")
        if r:
            dj["routes"] = r["routes"][:MAX_ROUTES]
            dj["moreRoutes"] = max(0, len(r["routes"]) - MAX_ROUTES)
            dj["via"].append("rule")
            cell = heat_cell(heat or {}, row, code)
            if cell:
                dj["heat"] = [cell]
        if fs:
            dj["facts"] = [{**f, "via": fact_via(f)} for f in fs[:4]]
            dj["via"].append("filing")
        if ns:
            dj["notes"] = ns
            dj["via"].append("note")
        drivers.append(dj)
        for s in (col or {}).get("topStories") or ():
            if r:
                _add(stories, s, "rule", route_via(d["name"], r["routes"][0]), code)
            if fs:
                _add(stories, s, "filing", f"{d['name']}: " + fact_via(fs[0])[0].lower() + fact_via(fs[0])[1:], code)
    listed = _order(stories)
    return {
        "kind": "stock", "key": symbol, "name": name, "title": TITLE, "label": LABEL, "line": LINE_STOCK.format(name=name),
        "window": WINDOW, "windowLabel": WINDOW_LABEL, **_when(now),
        "place": ({"sector": cls.get("sector") or None, "industry": cls.get("industry") or None, "basicIndustry": cls.get("basic_industry") or None}
                  if nodes else None),
        "placeWhy": None if nodes else NO_CLASS,
        "drivers": drivers, "driversWhy": None if any("rule" in d["via"] for d in drivers) else (NO_RULE if nodes else NO_CLASS),
        "stories": listed[:MAX_STORIES], "moreStories": max(0, len(listed) - MAX_STORIES), "storiesEmpty": None if listed else NO_STORY,
        "facts": [dict(f) for f in facts][:MAX_FACTS], "factsWhy": None if facts else NO_FACT,
        "defaults": [dict(x) for x in defaults if not x.get("companyFigure")][:MAX_FACTS],
        "labels": {"fact": X.FACT_LINE, "default": X.DEFAULT_LINE, "kinds": KIND_LABEL, "heat": HEAT_LINE},
        "stats": None, "method": list(METHOD), "reverseNote": library.get("reverseNote") or "", "disclaimer": DISCLAIMER,
        "deskHref": f"/world?symbols={symbol}", "exposureHref": f"/world/exposure/{symbol}", "locked": {},
    }


def trim(view: Mapping[str, Any], level: str, company_stats: bool, held: str = "") -> Dict[str, Any]:
    """The stock view as a reader of this plan level sees it (D114). Nothing is computed per reader: parts are only taken out, and what is
    taken out is said, with the plans that open it."""
    out = dict(view)
    locked: Dict[str, Any] = {}
    see_co = at_least(level, "equity")
    see_gold = at_least(level, "gold")
    see_plat = at_least(level, "platinum")
    if not see_co:
        kept, hidden = [], 0
        for s in view.get("stories") or ():
            links = [x for x in s["links"] if x["kind"] == "rule"]
            if links:
                kept.append({**s, "links": links, "how": "rule", "cards": [{**c, "companies": []} for c in s.get("cards") or ()]})
            else:
                hidden += 1
        out["stories"] = kept
        out["storiesEmpty"] = None if kept else NO_STORY
        drivers = []
        for d in view.get("drivers") or ():
            if "rule" not in d["via"]:
                continue
            drivers.append({**d, "facts": [], "notes": [], "via": ["rule"]})
        out["drivers"] = drivers
        n_facts = len(view.get("facts") or ())
        out["facts"], out["defaults"], out["factsWhy"] = [], [], None
        locked["company"] = {"plans": "equity", "detail": LOCK_COMPANY, "stories": hidden, "facts": n_facts}
    if not see_gold:
        out["drivers"] = [{**d, "heat": []} for d in out.get("drivers") or ()]
        stats = view.get("stats") or {}
        out["stats"] = None
        locked["gold"] = {"plans": "gold", "detail": LOCK_GOLD, "sectorStats": bool((stats.get("sector") or {}).get("rows"))}
    if view.get("kind") == "stock":
        stats = dict(out.get("stats") or {}) if out.get("stats") is not None else None
        if not see_plat:
            if stats is not None:
                stats.pop("company", None)
            locked["platinum"] = {"plans": "platinum", "detail": LOCK_PLATINUM}
        elif not company_stats and stats is not None:
            stats["company"] = {"rows": [], "events": [], "why": held, "held": True}
        out["stats"] = stats
    out["locked"] = locked
    out["level"] = level
    return out


# ------------------------------------------------------------------------------------------------ a Sector Pulse group (D116)
def group_nodes(row: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """The NSE nodes of a Sector Pulse board row: its NSE sector (a sector-kind row) or its industries."""
    if row.get("kind") == "sector":
        n = C.find("sector", str(row.get("name") or ""))
        return [n] if n else []
    out = []
    for ind in row.get("industries") or ():
        n = C.find("industry", str(ind))
        if n and n not in out:
            out.append(n)
    return out


def assemble_sector(slug: str, row: Mapping[str, Any], library: Mapping[str, Any], heat: Optional[Mapping[str, Any]],
                    facts: Sequence[Mapping[str, Any]], now: datetime) -> Dict[str, Any]:
    """One Sector Pulse group (an industry group, or one of NSE's 22 sectors in the Sectors view). `facts`: X.public_fact rows with symbol and
    company added, largest companies first."""
    name = str(row.get("name") or slug)
    nodes = group_nodes(row)
    codes: Set[str] = set()
    for n in nodes:
        codes |= up_codes(n) | down_codes(n)
    reach = routes(library, codes)
    cols, rows = heat_parts(heat)
    secs = list(dict.fromkeys(n["sectorCode"] for n in nodes))
    lib_by = _lib_by(library)
    drivers: List[Dict[str, Any]] = []
    stories: Dict[int, Dict[str, Any]] = {}
    for code, d in lib_by.items():
        r = reach.get(code)
        fs = [f for f in facts if f["type"] in DRIVER_EXPOSURE.get(code, ())]
        if not r:
            continue
        col = cols.get(code)
        dj = _driver_json(d, col, f"&reach={','.join(secs)}" if secs else "")
        dj["routes"] = r["routes"][:MAX_ROUTES]
        dj["moreRoutes"] = max(0, len(r["routes"]) - MAX_ROUTES)
        dj["via"] = ["rule"] + (["filing"] if fs else [])
        dj["heat"] = [c for c in (heat_cell(heat or {}, rows.get(sc), code) for sc in secs) if c]
        dj["facts"] = [{**f, "via": f"{f['company']}: " + _lower_first(fact_via(f))} for f in fs[:4]]
        drivers.append(dj)
        for s in (col or {}).get("topStories") or ():
            _add(stories, s, "rule", route_via(d["name"], r["routes"][0]), code)
    listed = _order(stories)
    return {
        "kind": "sector", "key": slug, "name": name, "title": TITLE, "label": LABEL, "line": LINE_SECTOR.format(name=name),
        "window": WINDOW, "windowLabel": WINDOW_LABEL, **_when(now),
        "place": {"nodes": [{"code": n["code"], "level": C.LEVEL_LABEL[n["level"]], "name": n["name"], "sector": n["sector"]} for n in nodes]},
        "placeWhy": None if nodes else "This group's NSE industries could not be read, so no channel rule can be matched to it.",
        "drivers": drivers, "driversWhy": None if drivers else NO_RULE_GROUP,
        "stories": listed[:MAX_STORIES], "moreStories": max(0, len(listed) - MAX_STORIES), "storiesEmpty": None if listed else NO_STORY,
        "facts": [dict(f) for f in facts][:MAX_FACTS], "factsWhy": None if facts else NO_FACT_GROUP, "defaults": [],
        "labels": {"fact": X.FACT_LINE, "default": X.DEFAULT_LINE, "kinds": KIND_LABEL, "heat": HEAT_LINE},
        "stats": None, "method": list(METHOD), "reverseNote": library.get("reverseNote") or "", "disclaimer": DISCLAIMER,
        "deskHref": f"/world?reach={','.join(secs)}" if secs else "/world", "locked": {}, "level": "gold",
    }


# ------------------------------------------------------------------------------------------------ a fund (D115)
def holding_codes(h: Mapping[str, Any], basic: Optional[str]) -> Set[str]:
    """The NSE nodes a fund's equity holding sits in (and those above them), from the portfolio's own NSE placing and the company's basic
    industry; empty when FinLit cannot place it (listed abroad, not classified)."""
    codes: Set[str] = set()
    for level, nm in (("basic_industry", basic), ("industry", h.get("industry")), ("sector", h.get("sector"))):
        n = C.find(level, nm) if nm else None
        if n:
            codes |= up_codes(n)
    return codes


ABROAD = "Listed abroad"


def assemble_fund(kind: str, key: str, name: str, port: Optional[Mapping[str, Any]], basics: Mapping[str, str],
                  fact_types: Mapping[str, Set[str]], library: Mapping[str, Any], heat: Optional[Mapping[str, Any]], now: datetime) -> Dict[str, Any]:
    """A fund rolled up through its latest monthly portfolio (disclosure_portfolios via portfolios.get_portfolio). `basics`: symbol -> NSE basic
    industry; `fact_types`: symbol -> the exposure kinds the company disclosed (verified only)."""
    base = {"kind": kind, "key": key, "name": name, "title": TITLE, "label": LABEL, "line": LINE_FUND, "window": WINDOW, "windowLabel": WINDOW_LABEL,
            **_when(now), "method": list(METHOD), "reverseNote": library.get("reverseNote") or "", "disclaimer": DISCLAIMER, "locked": {},
            "labels": {"kinds": FUND_KIND_LABEL}}
    if not port or not port.get("holdings"):
        return {**base, "portfolio": None, "coverage": None, "drivers": [], "driversWhy": NO_PORTFOLIO, "stories": [], "moreStories": 0,
                "storiesEmpty": NO_STORY}
    split = (port.get("summary") or {}).get("assetSplit") or {}
    held = []
    placed = abroad = equity = 0.0
    for h in port["holdings"]:
        if h.get("assetClass") != "equity":
            continue
        pct = float(h.get("pct") or 0)
        equity += pct
        if h.get("sector") == ABROAD:
            abroad += pct
            continue
        codes = holding_codes(h, basics.get(h.get("stockSymbol") or ""))
        if not codes:
            continue
        placed += pct
        held.append({"name": h.get("name") or "", "symbol": h.get("stockSymbol"), "pct": pct, "codes": codes,
                     "sector": h.get("sector"), "industry": h.get("industry"),
                     "types": fact_types.get(h.get("stockSymbol") or "", set())})
    other = sum(float(split.get(c) or 0) for c in ("debt", "cash", "other"))
    unplaced = max(0.0, equity - placed - abroad)
    coverage = {"equity": round(equity, 2), "placed": round(placed, 2), "abroad": round(abroad, 2), "unplaced": round(unplaced, 2),
                "other": round(other, 2), "line": COVER_LINE.format(placed=_pct(placed), abroad=_pct(abroad), unplaced=_pct(unplaced), other=_pct(other))}
    cols, _rows = heat_parts(heat)
    order = {s["name"]: i for i, s in enumerate(H.nse_sectors())}
    drivers: List[Dict[str, Any]] = []
    stories: Dict[int, Dict[str, Any]] = {}
    for d in library.get("drivers") or ():
        code = d["code"]
        rules = [(c, x) for c in d.get("channels") or () for x in c.get("rules") or ()]
        reached = []
        for h in held:
            hit = [(c, x) for c, x in rules if str(x.get("code") or "") in h["codes"]]
            if hit:
                hit.sort(key=lambda cx: -H.STRENGTH_W.get(cx[1].get("strength") or "weak", 0.5))
                c, x = hit[0]
                reached.append({**h, "route": _route(c, x)})
        if not reached:
            continue
        pct = sum(h["pct"] for h in reached)
        sectors: Dict[str, float] = {}
        for h in reached:
            sectors[h["sector"] or ""] = sectors.get(h["sector"] or "", 0.0) + h["pct"]
        types = set(DRIVER_EXPOSURE.get(code, ()))
        disclosed = sum(h["pct"] for h in held if h["types"] & types)
        col = cols.get(code)
        dj = _driver_json(d, col, "")
        line = (f"{_pct(pct)}% of the fund's weight is in {len(reached)} holding{'s' if len(reached) != 1 else ''} that {d['name']} reaches "
                f"through FinLit's channel rules")
        dj.update({"via": ["rule"], "share": round(pct, 2), "holdingsCount": len(reached), "shareLine": line + ".",
                   "sectors": [{"name": k, "share": round(v, 2)} for k, v in sorted(sectors.items(), key=lambda kv: order.get(kv[0], 99))],
                   "holdings": [{"name": h["name"], "symbol": h["symbol"], "share": round(h["pct"], 2), "href": f"/stocks/{h['symbol']}" if h["symbol"] else None,
                                 "via": f"{h['route']['target']} ({h['route']['level'].lower()}), {h['route']['channel'].lower()}"} for h in reached[:MAX_HOLDINGS]],
                   "moreHoldings": max(0, len(reached) - MAX_HOLDINGS),
                   "disclosed": round(disclosed, 2) if types else None,
                   "disclosedLine": (f"{_pct(disclosed)}% of the fund's weight is in companies that disclose a figure of the kind {d['name']} touches "
                                     "in their own reports." if types else None)})
        drivers.append(dj)
        for s in (col or {}).get("topStories") or ():
            _add(stories, s, "rule", line, code)
    listed = _order(stories)
    for s in listed:
        for x in s["links"]:
            x["kindLabel"] = FUND_KIND_LABEL["rule"]
    return {**base, "portfolio": {"asOf": port.get("asOf"), "source": port.get("source"), "sourceUrl": port.get("sourceUrl"),
                                  "holdings": len(port["holdings"])},
            "coverage": coverage, "drivers": drivers, "driversWhy": None if drivers else (NO_EQUITY if not held else NO_RULE_GROUP),
            "stories": listed[:MAX_STORIES], "moreStories": max(0, len(listed) - MAX_STORIES), "storiesEmpty": None if listed else NO_STORY}


# ------------------------------------------------------------------------------------------------ Part 15's cards on the listed stories
def card_lines(card: Mapping[str, Any], names: Set[Tuple[str, str]], symbol: Optional[str]) -> Optional[Dict[str, Any]]:
    """The parts of a published or approved v2 card (impact_v2.reader_view) that reach this page: its sector lines on one of the page's NSE
    places (level, taxonomy key of the name), and its company lines on this company. None when nothing on the card reaches it."""
    if not card or card.get("state") != "card":
        return None
    secs = [{"text": s.get("text") or "", "driverName": s.get("driverName") or "", "target": s.get("target") or "",
             "level": s.get("levelLabel") or "", "effectLabel": s.get("effectLabel") or "", "tierLabel": s.get("tierLabel") or ""}
            for s in card.get("sectors") or () if (s.get("level"), tx.key(s.get("target") or "")) in names]
    cos = [{"text": c.get("text") or "", "fact": c.get("fact") or ""} for c in card.get("companies") or () if symbol and c.get("symbol") == symbol]
    if not secs and not cos:
        return None
    return {"label": card.get("label") or "", "reviewed": bool(card.get("reviewed")), "tierLabel": card.get("tierLabel") or "",
            "href": f"/world/story/{int(card['storyId'])}", "sectors": secs, "companies": cos}


def node_names(codes: Iterable[str]) -> Set[Tuple[str, str]]:
    ns = C.nodes()
    return {(ns[c]["level"], tx.key(ns[c]["name"])) for c in codes if c in ns}


def attach_cards(view: Dict[str, Any], cards: Mapping[int, Mapping[str, Any]], names: Set[Tuple[str, str]], symbol: Optional[str]) -> None:
    for s in view.get("stories") or ():
        got = card_lines(cards.get(int(s["id"])) or {}, names, symbol)
        s["cards"] = [got] if got else []


def view_codes(view: Mapping[str, Any]) -> Set[str]:
    """The NSE node codes a stock's or group's view covers (for the card lines)."""
    if view.get("kind") == "stock" and view.get("place"):
        cls = {"sector": view["place"].get("sector") or "", "industry": view["place"].get("industry") or "",
               "basic_industry": view["place"].get("basicIndustry") or ""}
        out: Set[str] = set()
        for n in company_nodes(cls):
            out |= up_codes(n)
        return out
    if view.get("kind") == "sector":
        out = set()
        for p in (view.get("place") or {}).get("nodes") or ():
            n = C.nodes().get(p["code"])
            if n:
                out |= up_codes(n) | down_codes(n)
        return out
    return set()


# ------------------------------------------------------------------------------------------------ FinLit's own lines (the wording check)
def lines(view: Mapping[str, Any]) -> List[str]:
    """Every line FinLit writes in a view (not Part 9's rule lines, the companies' quoted text or a card's checked sentences, which each part
    checks itself)."""
    out = [view.get("line") or "", view.get("placeWhy") or "", view.get("driversWhy") or "", view.get("storiesEmpty") or "",
           view.get("factsWhy") or "", *(view.get("method") or ())]
    for d in view.get("drivers") or ():
        out += [d.get("activeText") or "", d.get("shareLine") or "", d.get("disclosedLine") or ""]
        out += [f.get("via") or "" for f in d.get("facts") or ()]
    for s in view.get("stories") or ():
        out += [x["line"] for x in s.get("links") or ()]
    if view.get("coverage"):
        out.append(view["coverage"]["line"])
    for v in (view.get("locked") or {}).values():
        out.append(v.get("detail") or "")
    return [s for s in out if s]
