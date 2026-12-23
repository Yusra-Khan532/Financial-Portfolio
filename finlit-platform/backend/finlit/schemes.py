"""Government schemes and policy (FinLit AI plan A6, task #825; the owner, 18 Dec 2026).

A table of central government schemes from official sources only, kept current every day from the Press Information Bureau's releases that
the Global Desk's official wire already reads (news_items, source pib-rss):

- The schemes (gov_schemes, migration 304) start from a short list written here: each scheme's name, ministry, what it pays for in a plain
  sentence, the industries it touches and the words that name it in a release. No figure is written here: the outlay and the period of a
  scheme come only from an official release that states them, with that release as the source (date, title, link).
- Every day the job `gov-schemes` reads the PIB releases it has not read, links each one that names a scheme to it (gov_scheme_releases, with
  the amount and the period the release states), takes a scheme's outlay and period from the newest release that states them, and keeps a
  release that announces a scheme not yet in the table ("Cabinet approves ... scheme") as a candidate for a person to add
  (gov_scheme_candidates). Nothing is ever deleted; the wire's own 180-day prune never removes a release linked here (its title, date and
  link are copied).
- FinLit AI reads the table with the tool get_government_schemes (public route GET /api/schemes).

Describe, never advise: what the scheme is, what it pays for and whom it touches; never what to buy."""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from fastapi import Request

log = logging.getLogger("finlit.schemes")

PIB = "pib-rss"
SOURCE = "Press Information Bureau (pib.gov.in), the ministries' releases; FinLit's scheme list"
BATCH = 2000


@dataclass(frozen=True)
class Scheme:
    key: str
    name: str
    ministry: str
    what: str
    industries: Tuple[str, ...]
    names: Tuple[str, ...]          # how a release names it: each entry is word groups joined by "+", each group alternatives joined by "|";
                                    # every group must appear ("pli|production linked incentive + automobile|auto component")


PLI = "pli|production linked incentive|production-linked incentive"
SEED: Tuple[Scheme, ...] = (
    Scheme("pli-mobiles", "PLI scheme for large scale electronics manufacturing", "Ministry of Electronics and Information Technology",
           "A production-linked incentive on the extra sales of mobile phones and specified electronic components made in India.",
           ("Consumer Electronics", "Other Electrical Equipment", "Telecom - Equipment & Accessories"), (f"{PLI} + mobile|large scale electronics",)),
    Scheme("pli-it-hardware", "PLI scheme for IT hardware", "Ministry of Electronics and Information Technology",
           "A production-linked incentive for laptops, tablets, all-in-one PCs and servers made in India.",
           ("Computers Hardware & Equipments", "Other Electrical Equipment"), (f"{PLI} + it hardware",)),
    Scheme("pli-pharma", "PLI scheme for pharmaceuticals", "Department of Pharmaceuticals",
           "A production-linked incentive for pharmaceutical products made in India.", ("Pharmaceuticals",), (f"{PLI} + pharmaceutical|pharma",)),
    Scheme("pli-bulk-drugs", "PLI scheme for critical key starting materials, drug intermediates and APIs", "Department of Pharmaceuticals",
           "A production-linked incentive for key starting materials, drug intermediates and active pharmaceutical ingredients made in India.",
           ("Pharmaceuticals",), (f"{PLI} + bulk drug|api|key starting material|ksm",)),
    Scheme("pli-medical-devices", "PLI scheme for medical devices", "Department of Pharmaceuticals",
           "A production-linked incentive for medical devices made in India.", ("Medical Equipment & Supplies",),
           (f"{PLI} + medical device",)),
    Scheme("pli-telecom", "PLI scheme for telecom and networking products", "Department of Telecommunications",
           "A production-linked incentive for telecom and networking products made in India.", ("Telecom - Equipment & Accessories",),
           (f"{PLI} + telecom|networking",)),
    Scheme("pli-food", "PLI scheme for the food processing industry", "Ministry of Food Processing Industries",
           "A production-linked incentive for processed food products made in India and for Indian brands abroad.",
           ("Packaged Foods", "Edible Oil", "Dairy Products"), (f"{PLI} + food",)),
    Scheme("pli-white-goods", "PLI scheme for white goods (air conditioners and LED lights)", "Department for Promotion of Industry and Internal Trade",
           "A production-linked incentive for components of air conditioners and LED lights made in India.", ("Household Appliances", "Consumer Electronics"),
           (f"{PLI} + white goods|air conditioner|led",)),
    Scheme("pli-solar", "PLI scheme for high efficiency solar PV modules", "Ministry of New and Renewable Energy",
           "A production-linked incentive for integrated manufacturing of high efficiency solar photovoltaic modules in India.",
           ("Heavy Electrical Equipment", "Power Generation"), (f"{PLI} + solar",)),
    Scheme("pli-auto", "PLI scheme for automobiles and auto components", "Ministry of Heavy Industries",
           "A production-linked incentive for advanced automotive technology vehicles and components made in India.",
           ("Passenger Cars & Utility Vehicles", "Auto Components & Equipments", "2/3 Wheelers", "Commercial Vehicles"),
           (f"{PLI} + automobile|auto component|automotive",)),
    Scheme("pli-acc", "PLI scheme for advanced chemistry cell (ACC) battery storage", "Ministry of Heavy Industries",
           "A production-linked incentive for advanced chemistry cell battery manufacturing in India.", ("Auto Components & Equipments", "Other Electrical Equipment"),
           (f"{PLI} + advanced chemistry cell|acc battery", "advanced chemistry cell")),
    Scheme("pli-textiles", "PLI scheme for textiles (MMF apparel, MMF fabrics and technical textiles)", "Ministry of Textiles",
           "A production-linked incentive for man-made fibre apparel and fabrics and technical textiles made in India.",
           ("Other Textile Products", "Garments & Apparels"), (f"{PLI} + textile",)),
    Scheme("pli-steel", "PLI scheme for specialty steel", "Ministry of Steel",
           "A production-linked incentive for specialty steel made in India.", ("Iron & Steel", "Iron & Steel Products"), (f"{PLI} + specialty steel|speciality steel",)),
    Scheme("pli-drones", "PLI scheme for drones and drone components", "Ministry of Civil Aviation",
           "A production-linked incentive for drones and drone components made in India.", ("Aerospace & Defense",), (f"{PLI} + drone",)),
    Scheme("semicon-india", "Semicon India programme", "Ministry of Electronics and Information Technology",
           "Fiscal support for semiconductor fabs, display fabs, compound semiconductors and assembly, testing and packaging units in India.",
           ("Other Electrical Equipment", "Computers Hardware & Equipments"), ("semicon india", "semiconductor + fab|osat|atmp|mission|programme")),
    Scheme("rare-earth-magnets", "Scheme to promote rare earth permanent magnet manufacturing", "Ministry of Heavy Industries",
           "Support for making sintered rare earth permanent magnets in India.", ("Other Electrical Equipment", "Auto Components & Equipments"),
           ("rare earth + magnet",)),
    Scheme("pm-e-drive", "PM E-DRIVE (electric vehicles)", "Ministry of Heavy Industries",
           "Demand incentives for electric two- and three-wheelers, e-buses, e-trucks and e-ambulances, and public charging stations.",
           ("2/3 Wheelers", "Commercial Vehicles", "Auto Components & Equipments"), ("pm e-drive|pm e drive|pm electric drive",)),
    Scheme("green-hydrogen", "National Green Hydrogen Mission", "Ministry of New and Renewable Energy",
           "Support for making green hydrogen and electrolysers in India, and for their use in industry.", ("Power Generation", "Heavy Electrical Equipment", "Fertilizers"),
           ("green hydrogen + mission|sight",)),
    Scheme("pm-surya-ghar", "PM Surya Ghar: Muft Bijli Yojana (rooftop solar)", "Ministry of New and Renewable Energy",
           "Subsidy for rooftop solar on homes.", ("Power Generation", "Heavy Electrical Equipment"), ("surya ghar",)),
    Scheme("pm-kusum", "PM-KUSUM (solar pumps for farmers)", "Ministry of New and Renewable Energy",
           "Support for solar pumps and small solar plants on farms.", ("Power Generation", "Industrial Products"), ("kusum",)),
    Scheme("pm-kisan", "PM-KISAN (income support for farmers)", "Ministry of Agriculture and Farmers Welfare",
           "Direct income support paid to farmer families in instalments.", ("Fertilizers", "Pesticides & Agrochemicals", "Tractors"), ("pm-kisan|pm kisan",)),
    Scheme("pmay", "Pradhan Mantri Awas Yojana (housing)", "Ministry of Housing and Urban Affairs / Ministry of Rural Development",
           "Support for building affordable homes in towns and villages.", ("Cement & Cement Products", "Residential, Commercial Projects", "Housing Finance Company"),
           ("awas yojana|pmay",)),
    Scheme("jal-jeevan", "Jal Jeevan Mission (tap water)", "Ministry of Jal Shakti",
           "Tap water connections for rural homes.", ("Plastic Products - Industrial", "Iron & Steel Products", "Civil Construction"), ("jal jeevan",)),
    Scheme("bharatmala", "Bharatmala Pariyojana (highways)", "Ministry of Road Transport and Highways",
           "National highway corridors and roads built by the central government.", ("Civil Construction", "Cement & Cement Products"), ("bharatmala",)),
    Scheme("sagarmala", "Sagarmala (ports and coastal shipping)", "Ministry of Ports, Shipping and Waterways",
           "Port building, port connectivity and coastal shipping.", ("Port & Port services", "Shipping", "Civil Construction"), ("sagarmala",)),
    Scheme("gati-shakti", "PM Gati Shakti (infrastructure planning)", "Department for Promotion of Industry and Internal Trade",
           "A national master plan that brings together the planning of rail, road, port, airport and other infrastructure projects.",
           ("Civil Construction", "Railway Wagons", "Logistics Solution Provider"), ("gati shakti",)),
    Scheme("udan", "UDAN (regional air connectivity)", "Ministry of Civil Aviation",
           "Support for flights on regional routes at capped fares.", ("Airline", "Airport & Airport services"), ("udan|ude desh ka aam nagrik",)),
    Scheme("ayushman-bharat", "Ayushman Bharat PM-JAY (health cover)", "Ministry of Health and Family Welfare",
           "Health cover for hospital care of eligible families.", ("Hospital", "Pharmaceuticals", "General Insurance"), ("ayushman bharat|pm-jay|pmjay",)),
    Scheme("mudra", "Pradhan Mantri MUDRA Yojana (small business loans)", "Department of Financial Services",
           "Collateral-free loans to micro and small businesses through banks and lenders.", ("Public Sector Bank", "Private Sector Bank", "Microfinance Institutions"),
           ("mudra",)),
    Scheme("ethanol-blending", "Ethanol blended petrol programme", "Ministry of Petroleum and Natural Gas",
           "Ethanol blended into petrol, with ethanol bought from sugar mills and distilleries.", ("Sugar", "Breweries & Distilleries", "Refineries & Marketing"),
           ("ethanol + blend|blending",)),
    Scheme("rodtep", "RoDTEP (remission of duties and taxes on exported products)", "Department of Commerce / Department of Revenue",
           "A refund to exporters of duties and taxes paid on the inputs of exported goods that are not refunded otherwise.", ("Garments & Apparels", "Other Textile Products", "Specialty Chemicals", "Auto Components & Equipments"), ("rodtep",)),
    Scheme("smart-cities", "Smart Cities Mission", "Ministry of Housing and Urban Affairs",
           "Urban projects in the cities chosen for the mission.", ("Civil Construction", "IT Enabled Services"), ("smart cities mission|smart city mission",)),
)
BY_KEY = {s.key: s for s in SEED}

AMOUNT = re.compile(r"(?:₹|rs\.?|inr)\s?([\d,]+(?:\.\d+)?)\s*(lakh crore|crore)", re.I)
OUTLAY = re.compile(r"(?:outlay|allocation|budget(?:ary)? support|financial support|total cost)\D{0,40}?(?:₹|rs\.?|inr)\s?([\d,]+(?:\.\d+)?)\s*(lakh crore|crore)"
                    r"|(?:₹|rs\.?|inr)\s?([\d,]+(?:\.\d+)?)\s*(lakh crore|crore)\s+(?:scheme|mission|programme|yojana|outlay)", re.I)
PERIOD = re.compile(r"\b(?:from\s+)?((?:fy\s?)?20\d\d-\d\d)\s+(?:to|till|until)\s+((?:fy\s?)?20\d\d-\d\d)\b|\bfor\s+(?:a\s+period\s+of\s+)?(\w+)\s+years\b", re.I)
NEW_SCHEME = re.compile(r"\b(?:cabinet approves|approves|launches|notifies|unveils)\b.*\b(scheme|mission|yojana|programme|abhiyan)\b", re.I)
WORDS = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}


def _norm(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9₹.,\- ]+", " ", (text or "").lower().replace("–", "-")) + " "


def _has(text: str, alt: str) -> bool:
    return any(re.search(r"(?<![a-z0-9])" + re.escape(a.strip()) + r"(?![a-z0-9])", text) for a in alt.split("|") if a.strip())


def names_scheme(text: str, scheme: Scheme) -> bool:
    """Does the text name the scheme? Every word group of one of its names must appear. Pure: tested."""
    t = _norm(text)
    return any(all(_has(t, g) for g in name.split("+")) for name in scheme.names)


def match(text: str, schemes: Iterable[Scheme] = SEED) -> List[str]:
    return [s.key for s in schemes if names_scheme(text, s)]


def crore(num: str, unit: str) -> Decimal:
    v = Decimal(num.replace(",", ""))
    return v * 100000 if unit.lower().startswith("lakh") else v


def outlay(text: str) -> Optional[Decimal]:
    """The scheme's outlay when the release states it ("with an outlay of ₹X crore", "a ₹X crore scheme"); never any other amount. Pure: tested."""
    m = OUTLAY.search(text or "")
    if not m:
        return None
    num, unit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
    return crore(num, unit)


def period(text: str) -> Optional[str]:
    """"2021-22 to 2025-26" or "5 years" when the release states it. Pure: tested."""
    m = PERIOD.search(text or "")
    if not m:
        return None
    if m.group(1):
        return f"{m.group(1).upper().replace('FY ', 'FY')} to {m.group(2).upper().replace('FY ', 'FY')}"
    n = m.group(3).lower()
    n = WORDS.get(n, int(n) if n.isdigit() else None)
    return f"{n} years" if n else None


def is_new_scheme(title: str) -> bool:
    return bool(NEW_SCHEME.search(title or ""))


def read_release(item: Dict[str, Any], schemes: Sequence[Scheme] = SEED) -> Dict[str, Any]:
    """What one PIB release says about the schemes: which it names, the outlay and period it states, or whether it announces a new one. Pure: tested."""
    text = f"{item.get('title') or ''}. {item.get('summary') or ''}"
    keys = match(text, schemes)
    return {"schemes": keys, "outlay": outlay(text), "period": period(text), "candidate": not keys and is_new_scheme(item.get("title") or "")}


# ------------------------------------------------------------------------------------------------------------------------------------ the job
async def seed(conn) -> int:
    """The scheme list into gov_schemes: new schemes added, the written fields of existing ones brought up to date; the outlay and period taken
    from releases are never touched here."""
    n = 0
    for s in SEED:
        r = await conn.execute(
            "INSERT INTO gov_schemes (key, name, ministry, what, industries, origin) VALUES ($1, $2, $3, $4, $5, 'list') "
            "ON CONFLICT (key) DO UPDATE SET name = EXCLUDED.name, ministry = EXCLUDED.ministry, what = EXCLUDED.what, industries = EXCLUDED.industries "
            "WHERE (gov_schemes.name, gov_schemes.ministry, gov_schemes.what, gov_schemes.industries) IS DISTINCT FROM "
            "(EXCLUDED.name, EXCLUDED.ministry, EXCLUDED.what, EXCLUDED.industries)", s.key, s.name, s.ministry, s.what, list(s.industries))
        n += r.endswith(" 1")
    return n


NOT_STATED = "not stated"   # an outlay or period no official release FinLit has read states (22 Dec 2026)


async def sync_seed(pool) -> int:
    """22 Dec 2026 (A3-auto: /api/schemes answered 0 schemes; the job had never run, and the seed went in only inside its run): the scheme list into
    gov_schemes once per release, from Store.migrate's seed syncs, whether or not the job runs. Outlay and period stay blank (null) until an
    official release states them. Never raises."""
    try:
        async with pool.acquire() as conn:
            return await seed(conn)
    except Exception:
        log.exception("schemes: the scheme list was not synced (the job seeds it again at its run)")
        return 0


async def has_work(store) -> bool:
    async with store.pool.acquire() as conn:
        last = await conn.fetchval("SELECT COALESCE(max(value::bigint), 0) FROM gov_scheme_state WHERE key = 'last_item'") or 0
        return bool(await conn.fetchval("SELECT EXISTS (SELECT 1 FROM news_items WHERE source_id = $1 AND id > $2)", PIB, last))


async def run(store, limit: int = BATCH * 10) -> Dict[str, Any]:
    """Read the PIB releases not read yet (oldest first, at most `limit`), link them, update outlays and periods, keep candidates."""
    report = {"status": "ok", "read": 0, "linked": 0, "outlays": 0, "periods": 0, "candidates": 0}
    async with store.pool.acquire() as conn:
        report["seeded"] = await seed(conn)
        last = int(await conn.fetchval("SELECT COALESCE(max(value::bigint), 0) FROM gov_scheme_state WHERE key = 'last_item'") or 0)
        while report["read"] < limit:
            rows = await conn.fetch("SELECT id, title, summary, url, published_at FROM news_items WHERE source_id = $1 AND id > $2 ORDER BY id LIMIT $3",
                                    PIB, last, BATCH)
            if not rows:
                break
            async with conn.transaction():
                for r in rows:
                    got = read_release(dict(r))
                    for key in got["schemes"]:
                        ins = await conn.execute(
                            "INSERT INTO gov_scheme_releases (scheme_key, news_item_id, published_at, title, url, outlay_cr, period) "
                            "VALUES ($1, $2, $3, $4, $5, $6, $7) ON CONFLICT DO NOTHING", key, r["id"], r["published_at"], r["title"], r["url"],
                            got["outlay"], got["period"])
                        report["linked"] += ins.endswith(" 1")
                        src = json.dumps({"title": r["title"], "url": r["url"], "date": r["published_at"].date().isoformat(), "by": "Press Information Bureau"})
                        if got["outlay"] is not None and len(got["schemes"]) == 1:      # an amount is the scheme's only when the release names one scheme
                            u = await conn.execute("UPDATE gov_schemes SET outlay_cr = $2, outlay_source = $3::jsonb, updated_at = now() WHERE key = $1 "
                                                   "AND (outlay_source IS NULL OR (outlay_source->>'date')::date <= $4)", key, got["outlay"], src, r["published_at"].date())
                            report["outlays"] += u.endswith(" 1")
                        if got["period"] and len(got["schemes"]) == 1:
                            u = await conn.execute("UPDATE gov_schemes SET period = $2, period_source = $3::jsonb, updated_at = now() WHERE key = $1 "
                                                   "AND (period_source IS NULL OR (period_source->>'date')::date <= $4)", key, got["period"], src, r["published_at"].date())
                            report["periods"] += u.endswith(" 1")
                    if got["candidate"]:
                        c = await conn.execute("INSERT INTO gov_scheme_candidates (news_item_id, published_at, title, url, outlay_cr) VALUES ($1, $2, $3, $4, $5) "
                                               "ON CONFLICT DO NOTHING", r["id"], r["published_at"], r["title"], r["url"], got["outlay"])
                        report["candidates"] += c.endswith(" 1")
                last = rows[-1]["id"]
                await conn.execute("INSERT INTO gov_scheme_state (key, value, at) VALUES ('last_item', $1, now()) ON CONFLICT (key) DO UPDATE SET value = $1, at = now()",
                                   str(last))
            report["read"] += len(rows)
    return report


# ------------------------------------------------------------------------------------------------------------------------------------ reading
async def listing(conn, industry: str = "", q: str = "", recent: int = 3) -> List[Dict[str, Any]]:
    """The schemes, each with its outlay and period (with their release), the industries it touches and its newest releases."""
    rows = await conn.fetch("SELECT * FROM gov_schemes ORDER BY name")
    out = []
    ind, qq = (industry or "").strip().lower(), (q or "").strip().lower()
    for r in rows:
        if ind and not any(ind in i.lower() or i.lower() in ind for i in r["industries"]):
            continue
        if qq and qq not in f"{r['name']} {r['ministry']} {r['what']}".lower():
            continue
        rel = await conn.fetch("SELECT published_at, title, url, outlay_cr, period FROM gov_scheme_releases WHERE scheme_key = $1 ORDER BY published_at DESC LIMIT $2",
                               r["key"], recent)
        js = lambda v: (json.loads(v) if isinstance(v, str) else v) if v else None  # noqa: E731
        out.append({"key": r["key"], "name": r["name"], "ministry": r["ministry"], "what": r["what"], "industries": list(r["industries"]),
                    "outlayCrore": float(r["outlay_cr"]) if r["outlay_cr"] is not None else None, "outlaySource": js(r["outlay_source"]),
                    "outlayText": None if r["outlay_cr"] is not None else NOT_STATED,
                    "period": r["period"], "periodSource": js(r["period_source"]), "periodText": r["period"] or NOT_STATED,
                    "releases": [{"date": x["published_at"].date().isoformat(), "title": x["title"], "url": x["url"]} for x in rel]})
    return out


async def status(conn) -> Dict[str, Any]:
    return {"schemes": await conn.fetchval("SELECT count(*) FROM gov_schemes"),
            "withOutlay": await conn.fetchval("SELECT count(*) FROM gov_schemes WHERE outlay_cr IS NOT NULL"),
            "releases": await conn.fetchval("SELECT count(*) FROM gov_scheme_releases"),
            "newCandidates": await conn.fetchval("SELECT count(*) FROM gov_scheme_candidates WHERE status = 'new'"),
            "lastRead": await conn.fetchval("SELECT at FROM gov_scheme_state WHERE key = 'last_item'")}


def _router() -> Any:
    from fastapi import APIRouter
    from fastapi.responses import Response

    r = APIRouter(prefix="/api")

    @r.get("/schemes")
    async def get_schemes(request: Request, industry: str = "", q: str = "") -> Response:
        """The schemes for everyone alike (no member data): each with its ministry, what it pays for, the industries it touches, its outlay and
        period with the release that states them, and its newest releases."""
        try:
            async with request.app.state.store.pool.acquire() as conn:
                body = {"schemes": await listing(conn, industry[:80], q[:80]), "source": SOURCE, "status": await status(conn),
                        "note": "Describes the schemes from official releases; not a recommendation. Information only, not investment advice."}
            headers = {"Cache-Control": "public, max-age=300"}
        except Exception as e:                  # before the migration, or a database fault: said plainly, never a 500 page
            log.warning("schemes not read: %s", type(e).__name__)
            body, headers = {"schemes": [], "error": f"the schemes could not be read just now ({type(e).__name__})"}, {"Cache-Control": "no-store"}
        return Response(content=json.dumps(body, default=str), media_type="application/json", headers=headers)

    return r


router = _router()


def tool() -> Any:
    """get_government_schemes for FinLit AI (ask/tools.py)."""
    from .mcp.tools import Out, Tool

    async def handler(gw, args: Dict[str, Any]) -> Any:
        params = {k: str(args.get(k) or "")[:80] for k in ("industry", "q") if args.get(k)}
        body = await gw.json("/api/schemes", params, subject="The government schemes")
        return Out(data=body, as_of=(body.get("status") or {}).get("lastRead"), source=SOURCE, routes=["/api/schemes"],
                   notes=["Outlays and periods are only those an official release states, with that release; describe the scheme, never advise.",
                          f"A blank outlay or period (outlayText or periodText '{NOT_STATED}') means no official release FinLit has read states it: "
                          f"say '{NOT_STATED}', never an amount or a period from elsewhere."])

    return Tool("get_government_schemes", "Government schemes",
                "Central government schemes and policy from official releases (PIB): each scheme's ministry, what it pays for, the industries it "
                "touches, its outlay and period with the release that states them, and its newest releases. Filter by an industry (an NSE basic "
                "industry such as 'Auto Components & Equipments') or by words of its name ('PLI', 'solar', 'semiconductor').",
                {"industry": {"type": "string", "maxLength": 80, "description": "Optional: an industry the scheme touches"},
                 "q": {"type": "string", "maxLength": 80, "description": "Optional: words of the scheme's name, ministry or purpose"}}, handler)
