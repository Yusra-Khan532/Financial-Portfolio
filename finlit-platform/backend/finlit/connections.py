"""Task #811 (FinLit AI plan D4, "the connection map"): which companies and industries are linked to which raw materials, customer groups, policies
and indicators, for second-order questions ("which companies depend on crude oil", "who sells to the railways", "what does a repo rate cut touch").

Built every night by rules, with no model (the owner's zero budget):
  - company -> industry             from FinLit's NSE classification (company_classification)
  - company -> raw material, customer group, policy, indicator
                                     from the company's own filing pages (doc_passages): a fixed lexicon (TERMS) of each, matched as whole words;
                                     a link is kept when at least MIN_PAGES pages name it, with up to two exact sentences, each with its document,
                                     date and page (the evidence: a reader can open the page)
  - industry -> each of those       summed over the industry's companies (weight = how many of its companies' filings name it, at least
                                     MIN_COMPANIES)
Stored in `connections` (migration 296), one row per link, rebuilt in place. Served at
  GET /api/connections/company/{symbol}         a company's links, by kind, each with its evidence
  GET /api/connections/term/{kind}/{term}       the companies and industries linked to one raw material, customer group, policy or indicator
  GET /api/connections/terms                    the lexicon
A link says the filings name it, never how much a company depends on it: describe, never advise.
"""
from __future__ import annotations

import json
import logging
import re
import resource
import time
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

log = logging.getLogger("finlit.connections")
router = APIRouter(prefix="/api/connections", tags=["connections"])
PUBLIC = {"Cache-Control": "public, max-age=3600"}
JOB = "connection-map"
MIN_PAGES = 2
MIN_COMPANIES = 2
EVIDENCE = 2
SENTENCE_CHARS = 300
BATCH = 500

# kind -> term id -> (label, the words that name it in a filing; whole words, case-insensitive)
TERMS: Dict[str, Dict[str, Tuple[str, Tuple[str, ...]]]] = {
    "raw_material": {
        "crude_oil": ("Crude oil", ("crude oil", "brent crude", "crude prices")),
        "natural_gas": ("Natural gas", ("natural gas", "lng", "regasified liquefied natural gas")),
        "coal": ("Coal", ("coal", "coking coal", "thermal coal")),
        "iron_ore": ("Iron ore", ("iron ore",)),
        "steel": ("Steel", ("steel prices", "steel costs", "hr coil", "hot rolled coil")),
        "aluminium": ("Aluminium", ("aluminium", "aluminum")),
        "copper": ("Copper", ("copper",)),
        "zinc": ("Zinc", ("zinc",)),
        "cotton": ("Cotton", ("cotton prices", "raw cotton", "cotton yarn")),
        "palm_oil": ("Palm oil", ("palm oil", "crude palm oil")),
        "rubber": ("Natural rubber", ("natural rubber", "rubber prices")),
        "polymers": ("Polymers and resins", ("polymer prices", "pvc resin", "polypropylene", "polyethylene")),
        "lithium": ("Lithium and battery cells", ("lithium", "battery cells")),
        "semiconductors": ("Semiconductors", ("semiconductor", "semiconductors", "chip shortage")),
        "api": ("Pharmaceutical ingredients (APIs)", ("key starting materials", "active pharmaceutical ingredients")),
        "pet_coke": ("Pet coke and fuel", ("pet coke", "petcoke")),
        "gold": ("Gold", ("gold prices", "gold loan", "gold jewellery")),
        "sugarcane": ("Sugarcane", ("sugarcane", "frp for cane")),
    },
    "customer": {
        "railways": ("Indian Railways", ("indian railways", "railway board", "rail coaches")),
        "defence": ("Defence", ("ministry of defence", "indian army", "indian navy", "indian air force", "defence orders")),
        "government": ("Government and public sector", ("government orders", "public sector undertakings", "central government projects")),
        "utilities": ("Power utilities", ("state electricity boards", "discoms", "power utilities")),
        "roads": ("Road authorities", ("nhai", "national highways authority")),
        "us_market": ("US customers", ("us market", "north america", "united states market")),
        "europe": ("European customers", ("european market", "europe revenue", "uk and europe")),
        "oems": ("Vehicle makers (OEMs)", ("oems", "original equipment manufacturers")),
    },
    "policy": {
        "repo_rate": ("RBI repo rate", ("repo rate", "policy rate", "rate cuts", "monetary policy")),
        "gst": ("GST", ("gst", "goods and services tax")),
        "pli": ("PLI scheme", ("production linked incentive", "pli scheme")),
        "import_duty": ("Import and customs duties", ("import duty", "customs duty", "basic customs duty")),
        "anti_dumping": ("Anti-dumping duty", ("anti-dumping", "antidumping", "safeguard duty")),
        "msp": ("Minimum support price", ("minimum support price", "msp")),
        "export_incentives": ("Export incentives", ("rodtep", "export incentives")),
        "us_tariffs": ("US tariffs", ("us tariffs", "tariffs imposed by the us", "reciprocal tariff")),
    },
    "indicator": {
        "rupee": ("The rupee (USD/INR)", ("rupee depreciation", "rupee appreciation", "usd/inr", "currency movement", "exchange rate")),
        "monsoon": ("Monsoon", ("monsoon", "rainfall")),
        "inflation": ("Inflation", ("inflation", "inflationary")),
        "interest_rates": ("Interest rates", ("interest rates", "cost of funds", "borrowing costs")),
        "freight": ("Freight and shipping costs", ("freight costs", "freight rates", "container rates", "red sea")),
        "power_demand": ("Power demand", ("power demand", "electricity demand", "peak demand")),
        "rural_demand": ("Rural demand", ("rural demand", "rural consumption")),
        "us_fed": ("US interest rates", ("federal reserve", "us fed", "fed rate")),
    },
}
KINDS = tuple(TERMS)
REL = {"raw_material": "uses", "customer": "sells_to", "policy": "affected_by", "indicator": "affected_by"}
_SENT = re.compile(r"(?<=[.!?])\s+")


def _pattern() -> Tuple[re.Pattern, Dict[str, Tuple[str, str]]]:
    words: Dict[str, Tuple[str, str]] = {}
    for kind, terms in TERMS.items():
        for tid, (_, ws) in terms.items():
            for w in ws:
                words[w.lower()] = (kind, tid)
    alts = sorted(words, key=len, reverse=True)
    return re.compile(r"(?<![A-Za-z0-9])(" + "|".join(re.escape(w) for w in alts) + r")(?![A-Za-z0-9])", re.I), words


PATTERN, WORDS = _pattern()


def found_in(text: str) -> Dict[Tuple[str, str], str]:
    """The lexicon's terms a page names, each with the first sentence that names it (at most SENTENCE_CHARS). Pure: tested."""
    out: Dict[Tuple[str, str], str] = {}
    for m in PATTERN.finditer(text or ""):
        key = WORDS[m.group(1).lower()]
        if key in out:
            continue
        start = max((text.rfind(c, 0, m.start()) for c in ".!?\n"), default=-1) + 1
        ends = [i for i in (text.find(c, m.end()) for c in ".!?\n") if i != -1]
        end = (min(ends) + 1) if ends else len(text)
        out[key] = " ".join(text[start:end].split())[:SENTENCE_CHARS]
    return out


class Builder:
    """Collects the links of passages read in order of company. Pure (no database): tested."""

    def __init__(self) -> None:
        self.pages: Dict[Tuple[str, str, str], Set[Tuple[str, int]]] = {}
        self.evidence: Dict[Tuple[str, str, str], List[Dict[str, Any]]] = {}

    def add(self, symbol: str, link: str, kind: str, filed: Any, page: int, text: str) -> None:
        for (k, tid), sentence in found_in(text).items():
            key = (symbol, k, tid)
            seen = self.pages.setdefault(key, set())
            if (link, page) in seen:
                continue
            seen.add((link, page))
            ev = self.evidence.setdefault(key, [])
            if len(ev) < EVIDENCE:
                ev.append({"document": kind, "filed": filed.isoformat() if hasattr(filed, "isoformat") else filed, "page": page, "link": link,
                           "quote": sentence})

    def links(self) -> List[Tuple[str, str, str, int, List[Dict[str, Any]]]]:
        """(symbol, kind, term, pages, evidence) for the links named on at least MIN_PAGES pages."""
        return [(s, k, t, len(p), self.evidence.get((s, k, t), [])) for (s, k, t), p in sorted(self.pages.items()) if len(p) >= MIN_PAGES]


def industry_links(company_links: Iterable[Tuple[str, str, str]], industry_of: Dict[str, str]) -> List[Tuple[str, str, str, int, List[str]]]:
    """(industry, kind, term, companies, the companies) for the links at least MIN_COMPANIES of an industry's companies have. Pure: tested."""
    by: Dict[Tuple[str, str, str], List[str]] = {}
    for sym, kind, term in company_links:
        ind = industry_of.get(sym)
        if ind:
            by.setdefault((ind, kind, term), []).append(sym)
    return [(i, k, t, len(ss), sorted(ss)) for (i, k, t), ss in sorted(by.items()) if len(ss) >= MIN_COMPANIES]


async def run(store: Any, max_minutes: float = 20.0) -> Dict[str, Any]:
    """One rebuild: the classification links, then every filing passage read once in order of company. A run cut short by its deadline keeps
    the links of the companies it finished and leaves the rest as they were (the next night starts again)."""
    started = time.monotonic()
    deadline = started + max_minutes * 60
    b = Builder()
    read = 0
    done: List[str] = []
    stopped = None
    async with store.pool.acquire() as conn:
        cls = {r["symbol"]: r["industry"] for r in await conn.fetch("SELECT symbol, industry FROM company_classification WHERE industry IS NOT NULL")}
        async with conn.transaction():
            current = None
            async for r in conn.cursor("SELECT symbol, link, kind, filed, page, text FROM doc_passages ORDER BY symbol, link, page, part", prefetch=BATCH):
                if r["symbol"] != current:
                    if current is not None:
                        done.append(current)
                    current = r["symbol"]
                    if time.monotonic() > deadline:
                        stopped = f"time: {len(done)} companies read"
                        break
                b.add(r["symbol"], r["link"], r["kind"], r["filed"], int(r["page"]), r["text"])
                read += 1
            else:
                if current is not None:
                    done.append(current)
    finished = set(done)
    links = [x for x in b.links() if x[0] in finished]
    inds = industry_links([(s, k, t) for s, k, t, _, _ in links], cls) if not stopped else []
    async with store.pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM connections WHERE a_kind = 'company' AND rel = 'in_industry'")
            await conn.executemany("INSERT INTO connections (a_kind, a_id, rel, b_kind, b_id, weight, source) VALUES ('company', $1, 'in_industry', "
                                   "'industry', $2, 1, 'classification')", list(cls.items()))
            await conn.execute("DELETE FROM connections WHERE a_kind = 'company' AND source = 'filings' AND a_id = ANY($1::text[])", list(finished))
            await conn.executemany("INSERT INTO connections (a_kind, a_id, rel, b_kind, b_id, weight, evidence, source) VALUES ('company', $1, $2, $3, $4, "
                                   "$5, $6::jsonb, 'filings')",
                                   [(s, REL[k], k, t, n, json.dumps(ev, default=str)) for s, k, t, n, ev in links])
            if not stopped:
                await conn.execute("DELETE FROM connections WHERE a_kind = 'industry'")
                await conn.executemany("INSERT INTO connections (a_kind, a_id, rel, b_kind, b_id, weight, evidence, source) VALUES ('industry', $1, $2, "
                                       "$3, $4, $5, $6::jsonb, 'companies')",
                                       [(i, REL[k], k, t, n, json.dumps([{"companies": ss[:20]}])) for i, k, t, n, ss in inds])
    return {"status": "ok" if not stopped else "partial", **({"stopped": stopped} if stopped else {}), "passages": read, "companies": len(finished),
            "companyLinks": len(links), "industryLinks": len(inds), "classified": len(cls), "seconds": round(time.monotonic() - started, 1),
            "peakMb": round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0, 1)}


async def has_work(store: Any) -> bool:
    """The probe: no connection built in the last 20 hours."""
    async with store.pool.acquire() as conn:
        newest = await conn.fetchval("SELECT max(updated_at) FROM connections WHERE source = 'filings'")
        passages = await conn.fetchval("SELECT EXISTS (SELECT 1 FROM doc_passages)")
    if not passages:
        return False
    import datetime as _dt
    return newest is None or newest < _dt.datetime.now(_dt.timezone.utc) - _dt.timedelta(hours=20)


# ---------------------------------------------------------------------------------------------------- the routes (public: filings and FinLit's
# classification, the same for everyone)
def label_of(kind: str, term: str) -> str:
    return (TERMS.get(kind) or {}).get(term, (term, ()))[0]


@router.get("/terms")
async def terms() -> JSONResponse:
    return JSONResponse({k: [{"term": t, "label": l, "words": list(ws)} for t, (l, ws) in v.items()] for k, v in TERMS.items()}, headers=PUBLIC)


@router.get("/company/{symbol}")
async def company(request: Request, symbol: str) -> JSONResponse:
    sym = symbol.strip().upper()[:20]
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT rel, b_kind, b_id, weight, evidence, source FROM connections WHERE a_kind = 'company' AND a_id = $1 "
                                "ORDER BY b_kind, weight DESC, b_id", sym)
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in rows:
        ev = r["evidence"] if isinstance(r["evidence"], list) else json.loads(r["evidence"] or "[]")
        out.setdefault(r["b_kind"], []).append({"term": r["b_id"], "label": label_of(r["b_kind"], r["b_id"]) if r["b_kind"] != "industry" else r["b_id"],
                                                "rel": r["rel"], "pages": r["weight"] if r["source"] == "filings" else None, "evidence": ev,
                                                "source": r["source"]})
    return JSONResponse({"symbol": sym, "links": out, "note": "A link means the company's own filings name it on these pages; it does not say how "
                         "much the company depends on it. Information only, not investment advice."}, headers=PUBLIC)


@router.get("/term/{kind}/{term}")
async def term(request: Request, kind: str, term: str) -> JSONResponse:
    if kind not in TERMS or term not in TERMS[kind]:
        return JSONResponse({"status": "unknown_term", "detail": "See /api/connections/terms."}, status_code=404, headers=PUBLIC)
    async with request.app.state.store.pool.acquire() as conn:
        rows = await conn.fetch("SELECT a_kind, a_id, weight, evidence FROM connections WHERE b_kind = $1 AND b_id = $2 ORDER BY a_kind, weight DESC, a_id "
                                "LIMIT 400", kind, term)
    comps = [{"symbol": r["a_id"], "pages": r["weight"], "evidence": (r["evidence"] if isinstance(r["evidence"], list) else json.loads(r["evidence"] or "[]"))[:1]}
             for r in rows if r["a_kind"] == "company"]
    inds = [{"industry": r["a_id"], "companies": r["weight"]} for r in rows if r["a_kind"] == "industry"]
    return JSONResponse({"kind": kind, "term": term, "label": label_of(kind, term), "companies": comps, "industries": inds,
                         "note": "Companies whose own filings name it on at least two pages, with one sentence each; industries where at least two "
                                 "companies' filings do. It does not say how much each depends on it. Information only, not investment advice."},
                        headers=PUBLIC)
