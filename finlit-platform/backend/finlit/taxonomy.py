"""NSE's four classification levels for every listed company (task #192, 15 Nov sector pack, TAXONOMY.md).

The site used "sector" for several different groupings (FinEdge's mixed `sector` field holds an NSE sector for some companies and a basic industry
for others; its `macro_sector` is sometimes an industry). This module gives each company the four NSE levels, each from NSE's own lists:

    Macro sector (12)  >  Sector (22)  >  Industry (59)  >  Basic industry (197)

The lists come from NSE Indices' Industry Classification Structure (data/nse_classification.json, built by scripts/build_nse_classification.py),
never typed by hand. A company is placed by the first rule that applies, and the rule is recorded with it:

1. `basic_industry`: its basic industry (FinEdge's `sub_industry`) is one of NSE's 197, so all four levels follow; when NSE's own quote page
   puts the company in a different industry, NSE's quote page wins (rule 2) and the basic industry is left out with the reason.
2. `nse_quote_page`: NSE's quote page names its industry (finlit_technicals/data/nse_industries.json, 29 Oct 2026); three levels follow.
3. `industry`: the industry FinEdge gives is one of NSE's 59; three levels follow.
4. `sector` / `macro_sector`: only a higher level is known (FinEdge's sector or macro sector field holds one of NSE's 22 or 12 names).
5. none: "Not classified", with the reason.

Every level left blank carries a note that says why. Names keep NSE's spelling with its commas; matching ignores case, spaces, commas and
"and" / "&", so the screener's and NSE's quote pages' spellings ("Oil Gas & Consumable Fuels") find the same name.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA = Path(__file__).resolve().parent / "data" / "nse_classification.json"
QUOTE_PAGES = Path(__file__).resolve().parents[1] / "finlit_technicals" / "data" / "nse_industries.json"
LEVELS = ("macro_sector", "sector", "industry", "basic_industry")
LABELS = {"macro_sector": "Macro sector", "sector": "Sector", "industry": "Industry", "basic_industry": "Basic industry"}
VERSION = 3   # bump when the rules or the lists change: every company is placed again at the next start (2: 22 Dec 2026, the only basic industry of an industry; 3: 23 Dec 2026, a basic industry named in the industry or sector field)


def key(name: Any) -> str:
    """One spelling for matching: lower case, "and" as "&", only letters, digits and "&"."""
    s = str(name or "").lower().replace(" and ", " & ")
    return re.sub(r"[^a-z0-9&]", "", s)


@lru_cache(maxsize=1)
def tree() -> dict:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    rows: List[dict] = data["basic_industries"]
    by: Dict[str, Dict[str, dict]] = {level: {} for level in LEVELS}
    for r in rows:
        by["basic_industry"][key(r["basic_industry"])] = r
        by["industry"].setdefault(key(r["industry"]), {k: r[k] for k in ("industry", "industry_code", "sector", "sector_code", "macro_sector", "macro_sector_code")})
        by["sector"].setdefault(key(r["sector"]), {k: r[k] for k in ("sector", "sector_code", "macro_sector", "macro_sector_code")})
        by["macro_sector"].setdefault(key(r["macro_sector"]), {k: r[k] for k in ("macro_sector", "macro_sector_code")})
    return {"source": data["source"], "edition": data["edition"], "rows": rows, "by": by}


@lru_cache(maxsize=1)
def quote_pages() -> Dict[str, str]:
    """symbol -> NSE industry, from NSE's quote pages (29 Oct 2026)."""
    try:
        stocks = json.loads(QUOTE_PAGES.read_text(encoding="utf-8")).get("stocks") or {}
    except (OSError, ValueError):
        return {}
    return {s.upper(): v[0] for s, v in stocks.items() if isinstance(v, list) and v and v[0]}


def _levels(entry: Optional[dict], down_to: str) -> Dict[str, Optional[str]]:
    out = {level: None for level in LEVELS}
    if entry:
        for level in LEVELS[: LEVELS.index(down_to) + 1]:
            out[level] = entry.get(level)
    return out


def classify(symbol: str, basic: Any = None, industry: Any = None, sector: Any = None, macro: Any = None) -> dict:
    """The four NSE levels of one company (_classify), with one addition (22 Dec 2026, A3-odd-2's gap notes: 141 companies were placed down to their
    industry only, so they sat in no sub-industry group): when NSE's tree lists exactly ONE basic industry under the company's industry, that basic
    industry follows from it and is shown, with a note saying so. Nothing is guessed: an industry with two or more basic industries (Jeena Sikho's
    Leisure Services has five) keeps its blank and its reason."""
    c = _classify(symbol, basic, industry, sector, macro)
    if c.get("industry") and not c.get("basic_industry"):
        only = only_basic(c["industry"])
        if only:
            c = {**c, "basic_industry": only,
                 "note": f"Basic industry {only} follows from the industry: NSE lists only that one under {c['industry']}."}
    return c


def only_basic(industry: Any) -> Optional[str]:
    """The basic industry of NSE's tree under `industry` when there is exactly one, else None."""
    k = key(industry)
    names = {b["basic_industry"] for b in tree()["by"]["basic_industry"].values() if key(b["industry"]) == k}
    return next(iter(names)) if len(names) == 1 else None


def _classify(symbol: str, basic: Any = None, industry: Any = None, sector: Any = None, macro: Any = None) -> dict:
    """The four NSE levels of one company, from what FinEdge sends (`basic` = its sub_industry, and its industry, sector and macro sector
    fields, any of them possibly at the wrong level) and NSE's quote page. Returns the levels, the rule used (`source`) and, when a level is
    blank, a `note` saying why."""
    t = tree()["by"]
    sym = (symbol or "").upper()
    nse_industry = t["industry"].get(key(quote_pages().get(sym)))
    b = t["basic_industry"].get(key(basic))
    if b and (not nse_industry or key(b["industry"]) == key(nse_industry["industry"])):
        return {**_levels(b, "basic_industry"), "source": "basic_industry", "note": None}
    # 23 Dec 2026 (for #899; CARE Ratings left out of the "Ratings" group): the industry or sector field often names a basic industry itself
    # ("Ratings"); with no usable sub-industry it is used when it sits inside the company's NSE industry, the same check the sub-industry gets
    for field, raw in (("industry", industry), ("sector", sector)):
        f = None if t["industry"].get(key(raw)) else t["basic_industry"].get(key(raw))   # a field naming an industry is at that level (only_basic)
        if f and (not nse_industry or key(f["industry"]) == key(nse_industry["industry"])):
            return {**_levels(f, "basic_industry"), "source": "basic_industry_field",
                    "note": f"Basic industry {f['basic_industry']} from the provider's {field} field, inside NSE's industry {f['industry']}."}
    if nse_industry:
        why = (f"FinEdge's basic industry \"{basic}\" sits in {b['industry']}, but NSE's quote page puts the company in {nse_industry['industry']}"
               if b else f"\"{basic}\" is not one of NSE's 197 basic industries" if basic else "no basic industry is given for this company")
        return {**_levels(nse_industry, "industry"), "source": "nse_quote_page", "note": f"Basic industry not shown: {why}."}
    for raw in (industry, sector, basic):   # FinEdge's mixed fields: whichever holds one of NSE's 59 industries
        i = t["industry"].get(key(raw))
        if i:
            why = f"\"{basic}\" is not one of NSE's 197 basic industries" if basic and key(basic) != key(raw) else "no basic industry is given for this company"
            return {**_levels(i, "industry"), "source": "industry", "note": f"Basic industry not shown: {why}."}
    for raw in (sector, industry, macro):
        s = t["sector"].get(key(raw))
        if s:
            return {**_levels(s, "sector"), "source": "sector", "note": "Industry and basic industry not shown: only the sector is known for this company."}
    m = t["macro_sector"].get(key(macro))
    if m:
        return {**_levels(m, "macro_sector"), "source": "macro_sector", "note": "Only the macro sector is known for this company."}
    given = ", ".join(f'"{v}"' for v in (basic, industry, sector, macro) if v)
    why = f"its classification ({given}) is not one of NSE's names" if given else "no classification is given for this company"
    return {**_levels(None, "macro_sector"), "source": None, "note": f"Not classified: {why}."}


# Task #750 (search pack 05, D-01): older provider names that are not one of NSE's names at any level, each with the macro sector it belongs to
# (the search pack's cleanSector map). Keys are `key()` spellings.
MACRO_ALIAS: Dict[str, str] = {
    key("Industries"): "Industrials", key("Capital Goods-Non Electrical Equipment"): "Industrials", key("FMCG"): "Fast Moving Consumer Goods",
    key("Hotels & Restaurants"): "Consumer Discretionary", key("Mining & Mineral products"): "Commodities", key("Miscellaneous"): "Diversified",
    key("Real Estate Investment Trusts"): "Financial Services", key("Telecom Equipment & Infra Services"): "Telecommunication",
}


def macro_of(name: Any) -> Optional[str]:
    """One of NSE's 12 macro sectors for a name given at any level (macro sector, sector, industry or basic industry, any case or stray spacing:
    " Industrials", "SERVICES", "Banks", "Sugar"), else for a known older provider name (MACRO_ALIAS); None when it cannot be placed, never a made-up name."""
    k = key(name)
    if not k:
        return None
    by = tree()["by"]
    for level in LEVELS:
        hit = by[level].get(k)
        if hit:
            return hit["macro_sector"]
    return MACRO_ALIAS.get(k)


def industry_name(name: Any) -> Optional[str]:
    """NSE's own spelling of one of its 59 industries ("Paper Forest and Jute Products" -> "Paper, Forest & Jute Products"), or the name as given when it
    is not one of them (NSE's quote pages use the same names; None for a blank)."""
    k = key(name)
    if not k:
        return None
    hit = tree()["by"]["industry"].get(k)
    return hit["industry"] if hit else str(name).strip()


def levels_index() -> dict:
    """The four lists with their parents and NSE codes, for /api/taxonomy (counts are added from the database)."""
    t = tree()
    rows = t["rows"]
    uniq = lambda level, keys: list({r[level]: {k: r[k] for k in keys} for r in rows}.values())   # noqa: E731 - first seen order
    return {
        "source": t["source"], "edition": t["edition"],
        "macro_sectors": uniq("macro_sector", ("macro_sector", "macro_sector_code")),
        "sectors": uniq("sector", ("sector", "sector_code", "macro_sector")),
        "industries": uniq("industry", ("industry", "industry_code", "sector", "macro_sector")),
        "basic_industries": [{k: r[k] for k in ("basic_industry", "basic_industry_code", "industry", "sector", "macro_sector")} for r in rows],
        "labels": LABELS,
    }


# ---------------------------------------------------------------------------------------------------- fund and ETF holdings (round 3)
LISTED_ABROAD = "Listed abroad"
NOT_CLASSIFIED = "Not classified"


def holding_level(amfi_name: Any, isin: Any = None, cls: Optional[dict] = None) -> dict:
    """NSE's industry and macro sector of one line of a fund's or ETF's monthly portfolio (rules T7 and F5 of the 15 Nov sector pack).

    The fund house writes an industry name per line (AMFI's list, close to NSE's 59 but spelled its own way: "It - Software", "Diversified Fmcg",
    or an older name such as "Industrial Capital Goods"). In order:
    1. a share listed outside India (its ISIN does not start with IN): "Listed abroad" (NSE's lists cover Indian companies only);
    2. the company's own place (`cls`, from company_classification by ISIN or symbol), so a fund page names the same industry as the company's page;
    3. the fund house's name, when it is one of NSE's 59 industries (any spelling) or one of its 197 basic industries (mapped up to its industry);
    4. otherwise "Not classified", with the fund house's name in the note.
    Returns {industry, sector (NSE's 22), macroSector, note}; note is None when the line is placed; sector is None when only the industry's
    macro sector is known (never for a placed industry: every NSE industry has one sector)."""
    code = str(isin or "").strip().upper()
    if code and not code.startswith("IN"):
        return {"industry": LISTED_ABROAD, "sector": LISTED_ABROAD, "macroSector": LISTED_ABROAD, "note": "Listed outside India: NSE's industry classification covers companies listed in India only."}
    if cls and cls.get("industry"):
        return {"industry": cls["industry"], "sector": cls.get("sector"), "macroSector": cls.get("macro_sector"), "note": None}
    t = tree()["by"]
    k = key(amfi_name)
    hit = t["industry"].get(k) or t["basic_industry"].get(k)
    if hit:
        return {"industry": hit["industry"], "sector": hit["sector"], "macroSector": hit["macro_sector"], "note": None}
    macro, sector = (cls or {}).get("macro_sector"), (cls or {}).get("sector")
    name = str(amfi_name or "").strip()
    why = (f"the fund house names its industry \"{name}\", which is not one of NSE's 59 industries" if name and name.lower() not in ("null", "not applicable")
           else "the fund house gives no industry for this line")
    return {"industry": NOT_CLASSIFIED, "sector": sector or NOT_CLASSIFIED, "macroSector": macro or NOT_CLASSIFIED, "note": f"Not classified: {why}."}
