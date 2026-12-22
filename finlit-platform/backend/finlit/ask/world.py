"""Global Desk Part 20 (task #649, docs/WORLD.md D121-D124): FinLit AI and FinLit's MCP server read the Global Desk.

Seven read-only tools over the desk's own data: today's stories, one story with its impact card ("how this reaches India"), a driver with its
channel rules, sector heat, analogs and event studies, the pre-open brief or evening wrap, and the global links of a stock, a Sector Pulse group,
a fund or an ETF. Each asks the desk's own routes through the gateway (as the member for FinLit AI, ask/gateway.py; as an anonymous visitor for
MCP, mcp/gateway.py), so everything the website applies applies here too: the world_desk switch (403 desk_closed), the plan cuts (D103, D114), the
company-statistics switch (D106), the public-metrics switch (D107) and the market gate of task #646 once it is in the stories route. The routes
read FinLit's own stores: no tool makes a live web call.

While the desk is closed to the caller the tools are not offered at all (FinLit AI: `OPEN` is false, so tools.definitions() leaves them out; MCP:
the listing leaves them out), and a call that still reaches one answers with the desk's own closed line. A written answer that read the desk is
checked with the desk's wording checker (world/wording.py, profile "desk") and withheld when it fails; one that passes carries D5's fixed label
"AI-assisted · not reviewed". The plan's questions allowance (D4: Combined 60, Gold 500, Platinum 1000 a month since 22 Dec 2026; entitlements.AI_QUESTIONS_BY_PLAN) is the ask route's own
(ask/quota.py): nothing here counts anything. Pre-answered story questions (every plan, never counted) are world/questions.py."""
from __future__ import annotations

import re
from contextvars import ContextVar
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from ..mcp.gateway import Gateway, ToolError
from ..mcp.schema import ArgError, clean_symbol
from ..mcp.tools import Out, Tool
from ..world.offload.analogs import EVENT_KINDS, TRIGGERS


def _ww():
    """The desk's one wording module (world/wording.py), imported when first used: it reads ask/service.py's advice list, and ask/service.py
    imports this module through ask/tools.py."""
    from ..world import wording
    return wording

# Whether the desk is open to the member being answered. Set by the ask route for the task that writes the answer (api.py prepare()); read by
# tools.definitions(). A context variable, so two members answered at once never see each other's list.
OPEN: ContextVar[bool] = ContextVar("finlit_world_open", default=False)

# The desk's own closed line (world/api.py CLOSED, word for word; a test holds them equal).
CLOSED = "The Global Desk is being prepared and is not open to members yet."
LABEL = "AI-assisted · not reviewed"          # D5's fixed label (world/wording.py LABEL_AI_NOT_REVIEWED; a test holds them equal)
SOURCE = "FinLit's Global Desk: world stories, drivers and how they reach India, from FinLit's own stores (finlitventures.com/world)"
LABEL_NOTE = ("Lines FinLit's AI wrote are marked \"AI-assisted · not reviewed\"; everything else is FinLit's stored data or rules. "
              "Exposure, not a forecast: describe how an event reaches India, never what anyone should do or where a price goes.")
WITHHELD = ("This answer was withheld because its words did not pass the Global Desk's no-advice check. The desk's own pages describe the "
            "story, its drivers and the sectors it reaches; open them from the links below.")
HOURS = (6, 24, 48, 72)
TABS = ("world", "us", "europe", "china", "japan", "middle-east", "em", "india")
_DRIVER = re.compile(r"^[a-z0-9][a-z0-9-]{0,39}$")
_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,79}$")
_SECTOR = re.compile(r"^[A-Za-z0-9 &,.()'/-]{1,80}$")
KEEP = 20                   # list rows kept from a desk answer (the envelope halves the biggest list further when it is still too large)


# ------------------------------------------------------------------------------------------------ helpers
def _cite(title: str, link: str) -> str:
    return f"Cite this FinLit page in the answer: {title} ({link})."


def _slim(obj: Any, keep: int = KEEP, depth: int = 0) -> Any:
    """Long lists cut to their first `keep` rows (the desk's own order: importance, the library's order, NSE's order), labels made D5's."""
    if isinstance(obj, dict):
        out = {k: _slim(v, keep, depth + 1) for k, v in obj.items() if k not in ("disclaimer",)}
        if isinstance(out.get("label"), str):
            out["label"] = _ww().fixed_label(out["label"])
        return out
    if isinstance(obj, list):
        return [_slim(x, keep, depth + 1) for x in obj[:keep]]
    return obj


def _closed(e: ToolError) -> ToolError:
    """A 403 desk_closed from a desk route, said as the desk says it (not as a plan the caller lacks)."""
    return ToolError(CLOSED) if str(e).startswith(CLOSED) else e


async def _get(gw: Gateway, path: str, params: Optional[Dict[str, Any]] = None, subject: str = "The Global Desk") -> Any:
    try:
        return await gw.json(path, {k: v for k, v in (params or {}).items() if v not in (None, "")} or None, subject=subject)
    except ToolError as e:
        raise _closed(e) from None


async def _try(gw: Gateway, path: str, params: Optional[Dict[str, Any]] = None, subject: str = "The Global Desk") -> Any:
    """One part of an answer: its data, or {"unavailable": reason} (a plan the caller does not have, a card not made yet ...). A closed desk
    still ends the whole answer."""
    try:
        return await _get(gw, path, params, subject)
    except ToolError as e:
        if str(e) == CLOSED:
            raise
        return {"unavailable": str(e)}


def _named(xs: Any) -> List[str]:
    return [x.get("name") for x in xs or [] if isinstance(x, dict) and x.get("name")]


def _summary(s: Any) -> Any:
    if not isinstance(s, dict) or not s.get("text"):
        return None
    return {"text": s["text"], "label": _ww().fixed_label(s.get("label")) or LABEL}


def story_row(s: Dict[str, Any]) -> Dict[str, Any]:
    """One desk story in the words the desk shows it with, and its page."""
    imp = s.get("importance") or {}
    lead = s.get("lead") or {}
    return {"id": s.get("id"), "title": s.get("title"), "summary": _summary(s.get("summary")), "facts": s.get("facts"),
            "outlets": s.get("outletsText"), "firstReported": s.get("firstSeenText"), "latest": s.get("lastSeenText"),
            "leadOutlet": lead.get("outlet"), "leadUrl": lead.get("url"), "official": bool(s.get("official")), "officialSource": s.get("officialSource"),
            "importance": {"level": imp.get("level"), "label": imp.get("label"), "score": imp.get("score")} if imp else None,
            "drivers": _named(s.get("drivers")), "sectors": _named(s.get("sectors")), "countries": s.get("countries") or [],
            "heldBack": s.get("hiddenText"), "page": f"/world/story/{s.get('id')}"}


def impact_view(c: Any) -> Any:
    """The impact card (v1 rules and, where made, v2's evidenced card) as the route gave it for this caller's plan, slimmed for a chat."""
    if not isinstance(c, dict) or c.get("unavailable"):
        return c
    drivers = []
    for d in c.get("drivers") or []:
        drivers.append({"driver": d.get("name"), "code": d.get("code"), "family": d.get("familyLabel"), "move": d.get("moveLine"), "match": d.get("matchLabel"),
                        "because": [b.get("line") for b in d.get("because") or [] if b.get("line")],
                        "channels": [{"channel": ch.get("name"), "mechanism": ch.get("mechanismLabel"), "line": ch.get("line"),
                                      "sectors": [{"sector": r.get("name"), "level": r.get("levelLabel"), "effect": r.get("effectLabel"),
                                                   "strength": r.get("strengthLabel"), "line": r.get("line"), "why": r.get("why"), "caveat": r.get("caveat") or None}
                                                  for r in ch.get("rules") or []]} for ch in d.get("channels") or []],
                        "page": d.get("href") or (f"/world/drivers/{d.get('code')}" if d.get("code") else None)})
    out: Dict[str, Any] = {"state": c.get("state"), "title": c.get("title"), "drivers": drivers, "noLink": c.get("noLink"),
                           "companiesNote": c.get("companiesNote"), "caveats": c.get("caveats") or [], "asOf": c.get("asOf"),
                           "computedBy": "FinLit's channel rules (Part 9) and its tagger (Part 10)"}
    v2 = c.get("v2")
    if isinstance(v2, dict):
        out["v2"] = _slim({k: v for k, v in v2.items() if k not in ("cardId", "engine")}, 12)
        if v2.get("state") == "card":
            out["v2"]["label"] = _ww().fixed_label(v2.get("label")) or LABEL
    return out


def _out(data: Any, title: str, link: str, routes: List[str], notes: Sequence[str] = ()) -> Out:
    as_of = data.get("asOf") if isinstance(data, dict) else None
    body = {"page": {"title": title, "link": link}, **(data if isinstance(data, dict) else {"data": data})}
    return Out(body, as_of=as_of if isinstance(as_of, str) else None, source=SOURCE, routes=routes, notes=[_cite(title, link), LABEL_NOTE, *notes])


# ------------------------------------------------------------------------------------------------ the tools
async def get_world_stories(gw: Gateway, a: Dict[str, Any]) -> Out:
    hours = a.get("hours") or 24
    if hours not in HOURS:
        raise ArgError("hours is 6, 24, 48 or 72.")
    limit = a.get("limit") or 10
    params = {"hours": hours, "limit": limit, "tab": a.get("region"), "driver": a.get("driver"), "sector": a.get("sector"),
              "importance": a.get("importance"), "q": a.get("words")}
    d = await _get(gw, "/api/world/stories", params, "The Global Desk's stories")
    rows = [story_row(s) for s in (d or {}).get("stories") or []]
    data = {"stories": rows, "count": len(rows), "total": (d or {}).get("total", len(rows)), "updated": ((d or {}).get("totals") or {}).get("updatedText"),
            "asOf": (d or {}).get("asOf"), "order": "The desk's own order: importance for India (an official release, how widely it is covered, how it "
                                                    "touches India, how recent), a measure of attention, not a call on any market."}
    notes = [] if rows else ["No story on the desk matches this in the window asked; say so plainly."]
    return _out(data, "Global Desk", "/world", ["/api/world/stories"], notes)


async def get_world_story(gw: Gateway, a: Dict[str, Any]) -> Out:
    sid = int(a["story_id"])
    d = await _get(gw, f"/api/world/stories/{sid}", subject=f"Story {sid}")
    stories = (d or {}).get("stories") or []
    if not stories:
        raise ToolError(f"Story {sid} is not on the Global Desk.")
    s = stories[0]
    row = story_row(s)
    row["reports"] = [{"outlet": r.get("outlet"), "headline": r.get("title"), "url": r.get("url"), "at": r.get("publishedAt")}
                      for r in (s.get("reports") or [])[:12]]
    row["timeline"] = [t.get("text") for t in ((s.get("timeline") or {}).get("steps") or [])[:8] if t.get("text")]
    impact = await _try(gw, f"/api/world/stories/{sid}/impact", subject=f"The impact card of story {sid}")
    data = {"story": row, "howItReachesIndia": impact_view(impact), "asOf": (d or {}).get("asOf")}
    return _out(data, "Global Desk story", f"/world/story/{sid}", [f"/api/world/stories/{sid}", f"/api/world/stories/{sid}/impact"])


async def get_world_driver(gw: Gateway, a: Dict[str, Any]) -> Out:
    code = a.get("code")
    if not code:
        d = await _get(gw, "/api/world/drivers", subject="The driver library")
        rows = [{"code": x.get("code"), "name": x.get("name"), "family": x.get("familyLabel"), "move": x.get("moveLine"),
                 "channels": [c.get("name") for c in x.get("channels") or []]} for x in (d or {}).get("drivers") or []]
        return _out({"drivers": rows, "count": len(rows), "reverseNote": (d or {}).get("reverseNote"), "asOf": (d or {}).get("asOf")},
                    "World drivers", "/world/drivers", ["/api/world/drivers"], ["Ask again with a driver's code for its channel rules."])
    d = await _get(gw, f"/api/world/drivers/{code}", subject=f"The driver {code}")
    return _out(_slim(d, 30), "World driver", f"/world/drivers/{code}", [f"/api/world/drivers/{code}"])


async def get_sector_heat(gw: Gateway, a: Dict[str, Any]) -> Out:
    window = a.get("window") or "24h"
    d = await _get(gw, "/api/world/sector-heat", {"window": window}, "Sector heat from world events")
    link = "/world/sectors" + ("?window=7d" if window == "7d" else "")
    return _out(_slim(d, 22), "Sector heat from world events", link, ["/api/world/sector-heat"],
                ["Sectors stay in NSE's order and drivers in the library's order; never rank them by a figure."])


async def get_world_analogs(gw: Gateway, a: Dict[str, Any]) -> Out:
    trigger, kind = a.get("trigger"), a.get("event_kind")
    if a.get("horizon") not in (None, 1, 5, 20):
        raise ArgError("horizon is 1, 5 or 20 sessions.")
    routes, data = [], {}
    if trigger or not kind:
        data["analogs"] = _slim(await _get(gw, "/api/world/analogs", {"trigger": trigger, "horizon": a.get("horizon")}, "The analog explorer"), 20)
        routes.append("/api/world/analogs")
    if kind:
        data["eventStudies"] = _slim(await _get(gw, "/api/world/events", {"kind": kind}, "The event studies"), 20)
        routes.append("/api/world/events")
    data["asOf"] = next((v.get("asOf") for v in data.values() if isinstance(v, dict) and isinstance(v.get("asOf"), str)), None)
    return _out(data, "Analogs and event studies", "/world/sectors?tab=analogs", routes,
                ["Past co-movement, not a forecast: quote N and the sample with every figure, and say 'N too small' where the page does."])


async def get_world_brief(gw: Gateway, a: Dict[str, Any]) -> Out:
    d = await _get(gw, "/api/world/brief", {"edition": a.get("edition"), "date": a.get("date")}, "The India pre-open brief")
    return _out(_slim(d, 20), "India pre-open brief and evening wrap", "/world/brief", ["/api/world/brief"],
                ["The brief describes what happened overnight; it is not a call on how India opens."])


LINK_KINDS = {   # kind -> (route, the page's address, the page's name)
    "stock": ("/api/world/links/stock/{id}", "/stocks/{id}", "company report"),
    "sector": ("/api/world/links/sector/{id}", "/sectors/{id}", "Sector Pulse group"),
    "fund": ("/api/world/links/fund/{id}", "/funds/{id}", "fund page"),
    "etf": ("/api/world/links/etf/{id}", "/etfs/{id}", "ETF page"),
}


def _link_id(kind: str, raw: Any) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise ArgError("id is needed: an NSE symbol for a stock or an ETF, a Sector Pulse slug for a sector, a scheme code for a fund.")
    raw = raw.strip()
    if kind in ("stock", "etf"):
        return clean_symbol(raw, "id")
    if kind == "fund":
        if not raw.isdigit() or len(raw) > 9:
            raise ArgError("A fund's id is its scheme code (digits only).")
        return raw
    if not _SLUG.match(raw.lower()):
        raise ArgError("A sector's id is its Sector Pulse slug, for example banks or it-software.")
    return raw.lower()


async def get_global_links(gw: Gateway, a: Dict[str, Any]) -> Out:
    kind = a["kind"]
    ident = _link_id(kind, a.get("id"))
    route, page, name = LINK_KINDS[kind]
    params = {"show": "sectors"} if kind == "sector" and a.get("show") == "sectors" else None
    d = await _get(gw, route.format(id=ident), params, f"The global links of {ident}")
    return _out(_slim(d, 12), f"Global links on the {name} ({ident})", page.format(id=ident), [route.format(id=ident)],
                ["Exposure, not a forecast: a link says how a driver reaches the place, never which way a price goes."])


STORY_ID = {"type": "integer", "minimum": 1, "maximum": 2_000_000_000, "description": "The story's number on the Global Desk (the address /world/story/<number>)."}
TOOLS: List[Tool] = [
    Tool("get_world_stories", "Global Desk stories", "Today's world stories on FinLit's Global Desk that reach the Indian market, in the desk's own "
         "order (importance for India): each with its headline, FinLit's one-line summary where one was made (labelled) or its line of facts, how "
         "many outlets and since when, the official release behind it, the world drivers it was matched to, the NSE sectors it names, and its page. "
         "Filters: hours (6, 24, 48 or 72), region, driver code, sector, importance, words in the headlines.",
         {"hours": {"type": "integer", "enum": list(HOURS), "description": "The window in hours (default 24)."},
          "limit": {"type": "integer", "minimum": 1, "maximum": 15, "description": "At most this many stories (default 10)."},
          "region": {"type": "string", "enum": list(TABS), "description": "Only stories of this region tab."},
          "driver": {"type": "string", "pattern": _DRIVER.pattern, "description": "Only stories matched to this world driver (its code, such as crude-oil, us-fed, rupee)."},
          "sector": {"type": "string", "pattern": _SECTOR.pattern, "description": "Only stories naming this NSE sector."},
          "importance": {"type": "string", "enum": ["high", "medium"], "description": "Only high (or high and medium) importance."},
          "words": {"type": "string", "maxLength": 80, "description": "Words in the headlines and names."}}, get_world_stories),
    Tool("get_world_story", "Global Desk story", "One Global Desk story in full: its outlets and their headlines, its timeline, FinLit's summary "
         "(labelled) and its impact card, how it reaches India: the world drivers it was matched to and why, each driver's channels (input cost, "
         "export demand, flows and rates ...) and the NSE sectors FinLit's channel rules link it to (direction words, strength, caveat), and "
         "where made the evidenced card (event type, tier and criteria, the evidence and its labels, as this plan shows it).",
         {"story_id": STORY_ID}, get_world_story, ["story_id"]),
    Tool("get_world_driver", "World driver", "FinLit's driver library: without code, every world driver (oil, US rates, the dollar, the rupee, "
         "China, tariffs, the monsoon ...) with its family and channels; with code, one driver's card: what it is, its latest market reading with "
         "its source, and every channel rule (\"When <driver> rises, companies in <sector> tend to ...\") with its why, strength and sources.",
         {"code": {"type": "string", "pattern": _DRIVER.pattern, "description": "The driver's code, such as crude-oil, us-yields, broad-dollar, rupee, gold."}},
         get_world_driver),
    Tool("get_sector_heat", "Sector heat from world events", "Which NSE sectors today's world drivers touch: each linked cell's intensity "
         "(coverage of matched stories and the size of the driver's market move, never a direction), the channel rules behind it, its stories and "
         "each sector's breadth. An exposure map, not a forecast. Gold and Platinum; other plans get a message saying so.",
         {"window": {"type": "string", "enum": ["24h", "7d"], "description": "The last 24 hours (default) or 7 days."}}, get_sector_heat),
    Tool("get_world_analogs", "Analogs and event studies", "What FinLit's sectors did against the Nifty 500 after past episodes of a market "
         "trigger (N, median, middle half, share above the Nifty 500, the sample), and the event studies of a kind of event (US FDA letters, "
         "tariff announcements, guidance cuts by global peers). Past co-movement, not a forecast.",
         {"trigger": {"type": "string", "enum": list(TRIGGERS), "description": "The trigger, such as brent_up_5pct_week."},
          "horizon": {"type": "integer", "enum": [1, 5, 20], "description": "Sessions after the episode (default: the page's)."},
          "event_kind": {"type": "string", "enum": list(EVENT_KINDS), "description": "The kind of event for the event studies."}}, get_world_analogs),
    Tool("get_world_brief", "India pre-open brief", "FinLit's India pre-open brief (from 07:50 IST) or evening wrap (from 20:30 IST), built from "
         "FinLit's own figures: GIFT Nifty or the overnight India signal, the US close, Asia, Brent, the rupee, the US 10-year, flows, the night's "
         "top stories with how each reaches India, the day's calendar; the evening: the Nifty 50 close, breadth and sector medians.",
         {"edition": {"type": "string", "enum": ["morning", "evening"], "description": "The morning brief or the evening wrap (default: the latest)."},
          "date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$", "description": "A past day (YYYY-MM-DD)."}}, get_world_brief),
    Tool("get_global_links", "Global links", "The world drivers and Global Desk stories of the last 7 days that reach one company, Sector Pulse "
         "group, fund or ETF, and how each reaches it: \"Names the company\", \"Linked through a filing\" (a figure the company disclosed, with its "
         "source and page) or \"Linked through a channel rule\"; the drivers active and quiet, and the statistics this plan shows. Exposure, not a forecast.",
         {"kind": {"type": "string", "enum": list(LINK_KINDS), "description": "What the page is about."},
          "id": {"type": "string", "maxLength": 80, "description": "An NSE symbol (stock, ETF), a Sector Pulse slug (sector) or a scheme code (fund)."},
          "show": {"type": "string", "enum": ["sectors", "industries"], "description": "For a sector: the Sectors view's group or the industry view's."}},
         get_global_links, ["kind", "id"]),
]
BY_NAME: Dict[str, Tool] = {t.name: t for t in TOOLS}
NAMES = frozenset(BY_NAME)
DOING = {"get_world_stories": "Reading the Global Desk", "get_world_story": "Reading the story and how it reaches India",
         "get_world_driver": "Reading the driver library", "get_sector_heat": "Reading sector heat", "get_world_analogs": "Reading the analog explorer",
         "get_world_brief": "Reading the pre-open brief", "get_global_links": "Reading the global links"}


def used(names: Iterable[str]) -> bool:
    return any(n in NAMES for n in names)


def links(name: str, args: Dict[str, Any]) -> Optional[Tuple[str, str]]:
    """The desk page an answer read with this tool (the panel's "Read on FinLit" links): (address, label), or None."""
    if name == "get_world_stories":
        return "/world", "Global Desk"
    if name == "get_world_story" and isinstance(args.get("story_id"), int):
        return f"/world/story/{args['story_id']}", "Global Desk story"
    if name == "get_world_driver":
        code = args.get("code")
        return (f"/world/drivers/{code}", "World driver") if isinstance(code, str) and _DRIVER.match(code) else ("/world/drivers", "World drivers")
    if name == "get_sector_heat":
        return "/world/sectors", "Sector heat from world events"
    if name == "get_world_analogs":
        return "/world/sectors?tab=analogs", "Analogs and event studies"
    if name == "get_world_brief":
        return "/world/brief", "India pre-open brief"
    if name == "get_global_links" and args.get("kind") in LINK_KINDS:
        try:
            ident = _link_id(args["kind"], args.get("id"))
        except ArgError:
            return None
        _, page, label = LINK_KINDS[args["kind"]]
        return page.format(id=ident), f"Global links: {ident}"
    return None


# ------------------------------------------------------------------------------------------------ what is read before the model starts
# A question about the desk reads its page first (like ask/site_pages.page_note): the story, driver, heat map, brief or links block the member
# asked from (the panel sends that page with the question), or the tool the question's words point to. At most two reads.
_STORY_PAGE = re.compile(r"^/world/story/(\d{1,10})/?$")
_DRIVER_PAGE = re.compile(r"^/world/drivers/([a-z0-9-]{1,40})/?$")
_LINK_PAGES = (("stock", re.compile(r"^/stocks/([A-Za-z0-9&.\-]{1,20})/?$")), ("etf", re.compile(r"^/etfs/([A-Za-z0-9&.\-]{1,20})/?$")),
               ("fund", re.compile(r"^/funds/(\d{1,9})/?$")), ("sector", re.compile(r"^/sectors/([a-z0-9-]{1,80})/?$")))
_ANALOG = re.compile(r"\b(analogs?|past episodes?|similar (?:episodes?|events?)|last time|in the past|event stud(?:y|ies)|history (?:shows?|of)|after (?:past|earlier))\b", re.I)
_HEAT = re.compile(r"\b(sector heat|heat ?map|which (?:indian )?sectors? (?:are|is|do|does|get|could)|sectors? (?:touched|exposed|reached|affected))\b", re.I)
_BRIEF = re.compile(r"\b(pre[- ]?open|morning brief|brief(?:ing)?|evening wrap|market wrap|overnight)\b", re.I)
_EVENING = re.compile(r"\b(evening|wrap|close|today'?s session)\b", re.I)
_STORIES = re.compile(r"\b(world news|global news|world stories|global (?:desk|events?|stories)|market[- ]moving|top (?:world )?stories|"
                      r"what(?:'s| is) happening (?:in the world|globally|abroad)|(?:today'?s|latest) (?:world|global) (?:news|events?|stories))\b", re.I)
_GLOBAL = re.compile(r"\b(global links?|world drivers?|global (?:events?|news|factors?|drivers?)|world (?:events?|news)|abroad|overseas|"
                     r"(?:crude|oil|the dollar|the rupee|us rates?|tariffs?|china|the fed)\b.*\b(?:affect|reach|hit|touch|link|expos)\w*|"
                     r"(?:affect|reach|hit|touch|link|expos)\w*\b.*\b(?:crude|oil|the dollar|the rupee|us rates?|tariffs?|china|the fed|world|global))", re.I)
_ABOUT_PAGE = re.compile(r"\b(this|it|its|the story|this story|here|reach(?:es)? india|channels?|sectors?|drivers?|evidence|why|how|who|when|impact)\b", re.I)
DRIVER_WORDS: Tuple[Tuple[str, str], ...] = (
    ("crude-oil", r"\b(crude|brent|oil prices?|wti)\b"), ("opec", r"\bopec\+?\b"), ("us-fed", r"\b(the fed|federal reserve|fomc|fed (?:rate|meeting|policy))\b"),
    ("us-yields", r"\b(us (?:10[- ]year|treasury|bond) yields?|treasury yields?)\b"), ("broad-dollar", r"\b(dollar index|dxy|the dollar|us dollar)\b"),
    ("rupee", r"\b(rupee|inr|usd/?inr)\b"), ("gold", r"\bgold\b"), ("us-tariffs", r"\btariffs?\b"), ("monsoon", r"\bmonsoon\b"),
    ("rbi-policy", r"\b(rbi (?:policy|rate|mpc)|repo rate)\b"), ("fpi-flows", r"\b(fpi|fii) (?:flows?|selling|buying)\b"),
    ("shipping-chokepoints", r"\b(red sea|suez|hormuz|shipping (?:lanes?|routes?))\b"), ("usfda", r"\b(us ?fda|warning letter|import alert)\b"),
)
TRIGGER_WORDS: Tuple[Tuple[str, str], ...] = (
    ("brent_up_5pct_week", r"\b(brent|crude|oil)\b[^.?]*\b(rose|rises?|up|jump\w*|spike\w*|surge\w*)\b"),
    ("brent_down_5pct_week", r"\b(brent|crude|oil)\b[^.?]*\b(fell|falls?|down|drop\w*|slump\w*)\b"),
    ("us10y_up_25bp_week", r"\b(us )?(10[- ]year|treasury|bond) yields?\b[^.?]*\b(rose|rises?|up|jump\w*|spike\w*)\b"),
    ("us10y_down_25bp_week", r"\b(us )?(10[- ]year|treasury|bond) yields?\b[^.?]*\b(fell|falls?|down|drop\w*)\b"),
    ("rupee_down_2pct_month", r"\brupee\b[^.?]*\b(weak\w*|fell|falls?|down|slid\w*|slump\w*)\b"),
    ("rupee_up_2pct_month", r"\brupee\b[^.?]*\b(strong\w*|rose|rises?|up|gain\w*)\b"),
    ("dollar_up_2pct_month", r"\bdollar\b[^.?]*\b(rose|rises?|up|strong\w*|jump\w*)\b"),
    ("dollar_down_2pct_month", r"\bdollar\b[^.?]*\b(fell|falls?|down|weak\w*)\b"),
)
KIND_WORDS: Tuple[Tuple[str, str], ...] = (("usfda", r"\b(us ?fda|warning letters?|import alerts?)\b"), ("tariff", r"\btariffs?\b"),
                                           ("peer_guidance_cut", r"\bguidance cuts?\b"))


def driver_of(question: str) -> Optional[str]:
    return next((code for code, rx in DRIVER_WORDS if re.search(rx, question, re.I)), None)


def trigger_of(question: str) -> Optional[str]:
    return next((key for key, rx in TRIGGER_WORDS if re.search(rx, question, re.I)), None)


def kind_of(question: str) -> Optional[str]:
    return next((key for key, rx in KIND_WORDS if re.search(rx, question, re.I)), None)


def preread(question: str, page: Optional[str], named: Sequence[str] = ()) -> List[Tuple[str, Dict[str, Any]]]:
    """The desk tools a question reads before the model starts, with their arguments: at most two, the page's own first."""
    q = question or ""
    out: List[Tuple[str, Dict[str, Any]]] = []

    def add(name: str, args: Dict[str, Any]) -> None:
        if (name, args) not in out and len(out) < 2:
            out.append((name, args))
    p = (page or "").split("?")[0]
    m = _STORY_PAGE.match(p)
    if m and _ABOUT_PAGE.search(q):
        add("get_world_story", {"story_id": int(m.group(1))})
    m = _DRIVER_PAGE.match(p)
    if m and _ABOUT_PAGE.search(q):
        add("get_world_driver", {"code": m.group(1)})
    if re.match(r"^/world/sectors/?$", p):
        if _ANALOG.search(q):
            add("get_world_analogs", {k: v for k, v in (("trigger", trigger_of(q)), ("event_kind", kind_of(q))) if v})
        else:
            add("get_sector_heat", {"window": "7d" if re.search(r"\b(7 days|week|7d)\b", q, re.I) else "24h"})
    if re.match(r"^/world/brief/?$", p):
        add("get_world_brief", {"edition": "evening"} if _EVENING.search(q) else {})
    for kind, rx in _LINK_PAGES:
        m = rx.match(p)
        if m and _GLOBAL.search(q):
            ident = m.group(1).upper() if kind in ("stock", "etf") else m.group(1)
            add("get_global_links", {"kind": kind, "id": ident})
    if out:                                    # the page the member asked from answers it; its words do not add other reads
        return out
    # the words of the question, wherever it was asked
    if _BRIEF.search(q) and not any(n == "get_world_brief" for n, _ in out):
        add("get_world_brief", {"edition": "evening"} if _EVENING.search(q) else {})
    if _ANALOG.search(q) and (trigger_of(q) or kind_of(q)) and not any(n == "get_world_analogs" for n, _ in out):
        add("get_world_analogs", {k: v for k, v in (("trigger", trigger_of(q)), ("event_kind", kind_of(q))) if v})
    if _HEAT.search(q) and not any(n == "get_sector_heat" for n, _ in out):
        add("get_sector_heat", {"window": "7d" if re.search(r"\b(7 days|week|7d)\b", q, re.I) else "24h"})
    if named and _GLOBAL.search(q) and not any(n == "get_global_links" for n, _ in out):
        add("get_global_links", {"kind": "stock", "id": str(named[0]).upper()})
    if _STORIES.search(q) and not out:
        drv = driver_of(q)
        add("get_world_stories", {"hours": 24, **({"driver": drv} if drv else {})})
    if not out and re.search(r"\b(channel rules?|how does|how do|what happens when)\b", q, re.I) and driver_of(q) and re.search(r"\b(india|indian|sectors?|companies)\b", q, re.I):
        add("get_world_driver", {"code": driver_of(q)})
    return out


NOTE = ("Global Desk (FinLit's own world data; the tools get_world_stories, get_world_story, get_world_driver, get_sector_heat, get_world_analogs, "
        "get_world_brief, get_global_links): use them before the web for any world story, driver, sector heat, analog, the brief or a page's global "
        "links. Cite the desk page each fact came from. Describe how an event reaches India through its channels; never say what to do, never "
        "forecast a price or how a market opens, never rank sectors or companies by how much they gain or lose. FinLit marks your answer "
        "\"AI-assisted · not reviewed\" itself: do not add the label.")


def note(question: str, page: Optional[str]) -> str:
    """The line in the note with the question (after the cached prefix) when the desk is open and the question or its page is about the desk."""
    p = (page or "").split("?")[0]
    if p.startswith("/world") or preread(question, page) or _STORIES.search(question or "") or _GLOBAL.search(question or ""):
        return NOTE
    return ""


# ------------------------------------------------------------------------------------------------ the answer's check
def check(text: str) -> List[str]:
    """The phrases of a written answer that break the desk's wording rules (profile "desk"), and any AI label written in another form."""
    return _ww().check(text or "", "desk") + _ww().label_problems(text or "")


_NUM = re.compile(r"(?<![\w.])[-+]?\d[\d,]*(?:\.\d+)?")


def ungrounded(text: str, read: Iterable[str]) -> List[str]:
    """Figures in the answer that appear in none of the tool results it read (the question set's grounding check; years and small counts aside)."""
    pool = " ".join(read)
    seen = {n.replace(",", "") for n in _NUM.findall(pool)}
    out = []
    for n in _NUM.findall(text or ""):
        v = n.replace(",", "").lstrip("+")
        if v in seen or v.lstrip("-") in seen or (v.isdigit() and (int(v) <= 12 or 1990 <= int(v) <= 2100)):
            continue
        out.append(n)
    return out
