"""Task #777 (FinLit AI plan A11, the team's suggestion of 18 Dec 2026: "Try to inbuilt every aspect for each sector, industry, sub industry etc"):
one aspect map that every deep document, at every level, is built and audited against.

1. ASPECTS: 43 aspects in 9 groups. Each says what it means, where its figures come from (FinLit's data, official data, the companies' own
   filings) and the section of the deep report that normally holds it (docs/learn-deep/STANDARD.md).
2. LEVEL: three aspects that only one level has: how each sector stands (macro), the industries compared (sector), the link up to the parent
   industry (sub-industry); the KPIs from filings belong to industries and sub-industries.
3. FAMILIES: the 57 NSE industries in 28 families. A family names its KPIs (the A2 measures, extended to every family) and the aspects that do
   not apply to it, with the reason, so a bank document never asks for "capacity" and a cement document never for "CASA".
4. COVERAGE: a deep report carries `aspects`: {aspect id: {"status": "covered", "section": <key>, "evidence": <a phrase of that section>} or
   {"status": "no_data" | "not_applicable", "reason": <why>}}. Every applicable aspect must be accounted for (scripts/deep_report_audit.py);
   coverage = covered ÷ applicable, shown per document on the FinLit AI scorecard (ask/scorecard.py). Nothing here is ever a forecast: cycles
   are history, "what to watch" is dates and indicators.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Tuple

STATUSES = ("covered", "no_data", "not_applicable")

# id: (group, title, what it means, where its figures come from, the section that normally holds it)
ASPECTS: Dict[str, Tuple[str, str, str, str, str]] = {
    # 1. shape
    "business": ("shape", "What the businesses do", "the products and services, who the customers are", "pack text, filings", "overview"),
    "value_chain": ("shape", "Value chain", "from input to customer: who supplies, who makes, who sells", "pack text, filings", "overview"),
    "sub_split": ("shape", "Parts and their weights", "the group split by the next level down, counts and values adding up", "aggregate.split", "overview"),
    "organised": ("shape", "Organised against unorganised", "the listed and organised share of the market, where official data says it", "official data, pack text", "overview"),
    "concentration": ("shape", "Concentration and market shares", "top-5 and top-10 shares of value, the leaders' shares", "aggregate", "overview"),
    # 2. demand
    "end_markets": ("demand", "End markets and segments", "where demand comes from, by segment", "official data, pack text", "demand"),
    "market_size": ("demand", "Market size and growth", "the market's size and growth from official data, dated", "official data", "demand"),
    "trade": ("demand", "Exports and imports", "what is sold abroad and bought from abroad, from official trade data", "official trade data", "demand"),
    "seasonality": ("demand", "Seasonality", "the quarters that are usually strong or weak, from FinLit's quarterly results", "results_top", "quarter"),
    "cycles": ("demand", "Cyclicality and past cycles", "how revenue and margins moved in past up- and down-turns: history only", "results_top yearly, pack text", "drivers"),
    # 3. supply and costs
    "capacity": ("supply", "Capacity and its use", "installed capacity and utilisation, from filings or official data", "filings, official data", "demand"),
    "inputs": ("supply", "Raw materials and input costs", "the main inputs and their official price series", "official price series (WPI, ministries)", "profit"),
    "energy_labour": ("supply", "Energy, labour and logistics", "the other costs that move margins", "filings, official data", "profit"),
    "pricing_power": ("supply", "Pricing power", "who sets prices and how margins held when costs moved: history only", "results_top, pack text", "profit"),
    # 4. money
    "model": ("money", "Business model", "how the companies earn, with a worked example from one company's quarter", "results_top", "money"),
    "unit_economics": ("money", "Unit economics", "revenue and profit per unit (tonne, vehicle, customer, employee) where filings give it", "kpis, filings", "money"),
    "margins_5y": ("money", "Margins over five years", "operating and net margins across the last five years", "results_top yearly", "profit"),
    "working_capital": ("money", "Working capital and cash conversion", "how much cash the profit turns into", "filings (cash flow)", "bs"),
    "capex": ("money", "Capital spending", "what the companies spend on new capacity", "filings (cash flow), kpis", "bs"),
    "debt": ("money", "Debt and balance sheet", "debt to equity, net debt, and for lenders deposits, loans and bad loans", "companies, kpis", "bs"),
    # 5. the latest results
    "quarter": ("results", "The latest quarter", "the quarter's sums and growth, with their group named", "aggregate.quarter_sums", "quarter"),
    "five_quarters": ("results", "Five quarters", "the leaders' last five quarters", "results_top", "profit"),
    "spread": ("results", "Who grew and who fell", "how many grew and fell, and the companies at each end", "aggregate", "quarter"),
    "mgmt_words": ("results", "Management's own words", "what the companies said, quoted with document and date", "filings, pack text", "quarter"),
    # 6. players
    "leaders": ("players", "The leaders", "the largest companies side by side", "companies", "peer"),
    "mid_new": ("players", "Mid-size and new listings", "the next largest and the recently listed", "companies", "cos"),
    "share_moves": ("players", "Market-share moves", "who gained or lost share of revenue or value, from FinLit's figures", "results_top, companies", "peer"),
    "deals": ("players", "Deals, mergers, demergers and IPOs", "the dated corporate actions that changed the group", "filings, pack text", "drivers"),
    "ownership": ("players", "Ownership", "promoters, foreign and domestic institutions and funds", "FinLit shareholding data, pack text", "val"),
    "unlisted": ("players", "Unlisted and foreign-owned players", "the largest unlisted players (private, foreign-owned, government, "
                 "cooperative, subsidiaries of listed groups, IPO candidates) with their reported figures, period and source; never a price figure",
                 "docs/learn-deep/unlisted (regulators, industry bodies, offer documents, annual reports, rating rationales)", "peer"),
    "insider": ("players", "Insider and SAST trades", "the exchanges' insider-trading and substantial-acquisition disclosures", "exchange disclosures (plan A10)", "watch"),
    # 7. outside forces
    "policy": ("outside", "Policy and regulation", "the dated rules and who they affect", "official sources", "policy"),
    "schemes": ("outside", "Government schemes", "the central schemes that touch the group (PLI and others), from official pages", "PIB, ministries, Budget", "policy"),
    "taxes": ("outside", "Taxes and duties", "GST, customs and other duties that apply", "GST council, CBIC, Budget", "policy"),
    "world": ("outside", "The world", "global prices, demand and peers that move the group", "official data, pack text", "drivers"),
    "currency_rates": ("outside", "Currency and interest rates", "the rupee and rates, and who is exposed", "RBI, FBIL", "risk"),
    # 8. valuation and market
    "val_history": ("valuation", "Valuation against history and peers", "P/E, P/B and returns, medians named, never a call", "companies, aggregate", "val"),
    "index_breadth": ("valuation", "Index and breadth", "how many rose and fell over the year, the group's returns", "aggregate", "val"),
    "flows": ("valuation", "Fund flows", "foreign and domestic flows into the group", "NSDL, AMFI, pack text", "val"),
    # 9. what is changing
    "technology": ("changing", "Technology and disruption", "the changes in how the businesses work, from filings and official data", "filings, pack text", "drivers"),
    "esg": ("changing", "Sustainability and ESG disclosures", "what the companies disclose (BRSR) and the rules that apply", "SEBI BRSR, filings", "risk"),
    "risks": ("changing", "Risks and who is most exposed", "each risk with the companies most exposed per the data", "all", "risk"),
    "watch": ("changing", "What to watch next", "the indicators and dates ahead: never a forecast", "official calendars", "watch"),
}
GROUPS = ("shape", "demand", "supply", "money", "results", "players", "outside", "valuation", "changing")

# aspects of one level only
LEVEL_ASPECTS: Dict[str, Dict[str, Tuple[str, str, str, str, str]]] = {
    "macro": {"sector_standing": ("level", "How each sector stands", "every sector of the macro sector compared: value, growth, margins, P/E",
                                  "aggregate.split", "overview")},
    "sector": {"industry_compare": ("level", "The industries compared", "where value, growth, margins and risks sit inside the sector",
                                    "aggregate.split", "overview")},
    "industry": {"kpis": ("level", "The industry's own measures", "the family's KPIs from the companies' filings, each with its document",
                          "kpis (task #763)", "bs")},
    "sub": {"kpis": ("level", "The sub-industry's own measures", "the family's KPIs from the companies' filings, each with its document",
                     "kpis (task #763)", "bs"),
            "links_up": ("level", "The link to its industry", "where the sub-industry sits in its industry, linking the industry report, never "
                                                               "repeating it", "groups, the parent's split", "overview")},
}

# --------------------------------------------------------------------------------------------------------------------------- the families
_LENDING = {"capacity": "a lender has no production capacity; its size is its loan book (in the KPIs)",
            "inputs": "a lender buys no raw materials; its cost of funds is in the KPIs and margins",
            "energy_labour": "energy and logistics are not material costs for a lender; staff costs are in its operating costs",
            "value_chain": "a lender has no input-to-customer chain; how it earns is under the business model",
            "trade": "lending is not exported or imported; foreign borrowing is under currency and rates"}
_INSURANCE = {"capacity": "an insurer has no production capacity; its size is its premium and the solvency capital behind it (in the KPIs)",
              "inputs": "an insurer buys no raw materials; its main costs are claims and commissions, under margins and the KPIs",
              "energy_labour": "energy and logistics are not material costs for an insurer; staff costs are in its operating expenses",
              "value_chain": "an insurer's chain is its distribution, under the business model",
              "trade": "insurance is not exported or imported as goods; reinsurance placed abroad is under the business model"}
_SERVICES = {"inputs": "a services business buys no raw materials; its main cost is people (under energy, labour and logistics)",
             "capacity": "a services business has no plant capacity; its capacity is its people (headcount and utilisation in the KPIs)"}

FAMILIES: Dict[str, Dict[str, Any]] = {
    "banks": {"industries": ["Banks"], "kpis": ["deposits", "advances", "CASA ratio", "gross NPA", "net NPA", "net interest margin",
                                                  "provision coverage", "credit cost", "capital adequacy"], "na": _LENDING},
    "nbfc": {"industries": ["Finance"], "kpis": ["assets under management", "disbursements", "gross stage 3", "net interest margin",
                                                   "cost of funds", "capital adequacy"], "na": _LENDING},
    "capital_markets": {"industries": ["Capital Markets"], "kpis": ["average daily turnover", "active clients", "assets under management",
                                                                     "market share"], "na": dict(_SERVICES, trade="market services are not traded abroad as goods")},
    "insurance": {"industries": ["Insurance"], "kpis": ["gross written premium", "value of new business", "VNB margin", "persistency",
                                                         "combined ratio", "solvency ratio"], "na": _INSURANCE},
    "fintech": {"industries": ["Financial Technology (Fintech)"], "kpis": ["payment volumes", "users", "take rate"], "na": _SERVICES},
    "it_services": {"industries": ["IT - Software", "IT - Services"], "kpis": ["constant-currency growth", "deal wins (TCV)", "headcount",
                                                                                 "attrition", "utilisation", "revenue by geography"], "na": _SERVICES},
    "it_hardware": {"industries": ["IT - Hardware"], "kpis": ["volumes", "order book"], "na": {}},
    "pharma": {"industries": ["Pharmaceuticals & Biotechnology"], "kpis": ["US revenue", "India revenue", "R&D spend", "ANDA filings and approvals"],
               "na": {}},
    "healthcare_services": {"industries": ["Healthcare Services"], "kpis": ["beds", "occupancy", "ARPOB", "tests or patients served"],
                            "na": {"trade": "hospital and diagnostic services are sold in India; medical travel is under end markets"}},
    "medtech": {"industries": ["Healthcare Equipment & Supplies"], "kpis": ["volumes", "export share"], "na": {}},
    "autos": {"industries": ["Automobiles", "Agricultural, Commercial & Construction Vehicles"], "kpis": ["volumes by segment", "average selling price",
                                                                                                       "EV share", "exports"], "na": {}},
    "auto_parts": {"industries": ["Auto Components"], "kpis": ["revenue by customer segment", "export share", "content per vehicle"], "na": {}},
    "capital_goods": {"industries": ["Aerospace & Defense", "Electrical Equipment", "Industrial Manufacturing", "Industrial Products"],
                      "kpis": ["order inflow", "order book", "book-to-bill", "execution"], "na": {}},
    "chemicals": {"industries": ["Chemicals & Petrochemicals", "Fertilizers & Agrochemicals"], "kpis": ["volumes", "realisation", "capacity utilisation",
                                                                                                        "subsidy receivables"], "na": {}},
    "construction": {"industries": ["Construction"], "kpis": ["order book", "order inflow", "execution"], "na": {}},
    "building_materials": {"industries": ["Cement & Cement Products", "Other Construction Materials"], "kpis": ["volume", "capacity", "EBITDA per tonne",
                                                                                                               "realisation per tonne"],
                           "na": {"trade": "cement is mostly sold within India; the little traded is in official trade data when quoted"}},
    "consumer_durables": {"industries": ["Consumer Durables"], "kpis": ["volumes", "channel mix", "PLI production"], "na": {}},
    "consumer_services": {"industries": ["Retailing", "Leisure Services", "Other Consumer Services"], "kpis": ["stores or rooms", "same-store growth",
                                                                                                              "revenue per square foot or room",
                                                                                                              "occupancy"],
                          "na": {"trade": "retail, hotels and services are sold in India; foreign visitors are under end markets"}},
    "fmcg": {"industries": ["Diversified FMCG", "Food Products", "Personal Products", "Household Products", "Beverages",
                            "Cigarettes & Tobacco Products", "Agricultural Food & other Products"], "kpis": ["volume growth", "rural and urban growth",
                                                                                                           "gross margin", "advertising spend"], "na": {}},
    "metals": {"industries": ["Ferrous Metals", "Non - Ferrous Metals", "Diversified Metals", "Minerals & Mining", "Metals & Minerals Trading"],
               "kpis": ["production", "sales volume", "EBITDA per tonne", "realisation"], "na": {}},
    "oil_gas": {"industries": ["Oil", "Gas", "Petroleum Products", "Consumable Fuels"], "kpis": ["throughput", "gross refining margin",
                                                                                                  "marketing margin", "production", "volumes"], "na": {}},
    "power": {"industries": ["Power", "Other Utilities"], "kpis": ["capacity (MW)", "generation", "plant load factor", "receivables days"], "na": {}},
    "realty": {"industries": ["Realty"], "kpis": ["pre-sales", "collections", "area sold", "net debt"],
               "na": {"trade": "homes and offices are sold in India; foreign tenants of offices are under end markets"}},
    "transport": {"industries": ["Transport Infrastructure", "Transport Services"], "kpis": ["cargo or passenger volumes", "fleet", "yield"], "na": {}},
    "business_services": {"industries": ["Commercial Services & Supplies", "Engineering Services", "Public Services"], "kpis": ["order book", "headcount"],
                          "na": _SERVICES},
    "telecom": {"industries": ["Telecom - Services", "Telecom - Equipment & Accessories"], "kpis": ["subscribers", "ARPU", "data use per user",
                                                                                                     "tower tenancy"], "na": {}},
    "media": {"industries": ["Media", "Entertainment", "Printing & Publication"], "kpis": ["advertising revenue", "subscription revenue", "screens"],
              "na": {}},
    "textiles": {"industries": ["Textiles & Apparels"], "kpis": ["volumes", "export share", "cotton cost"], "na": {}},
    "paper": {"industries": ["Paper, Forest & Jute Products"], "kpis": ["volumes", "realisation", "pulp and wood cost"], "na": {}},
    "diversified": {"industries": ["Diversified"], "kpis": ["revenue by business"], "na": {}},
}
_FAMILY_OF = {ind: fam for fam, f in FAMILIES.items() for ind in f["industries"]}


def family_of(industry: Optional[str]) -> Optional[str]:
    return _FAMILY_OF.get(industry or "")


def _new_for(level: str, industry: Optional[str]) -> Dict[str, Tuple[str, str, str, str, str]]:
    """The standard-2 aspects (task #871, aspect_meta.NEW_ASPECTS) that apply at this level and to this industry's family."""
    from .aspect_meta import NEW_ASPECTS, scope
    fam = family_of(industry) if level in ("industry", "sub") else None
    out = {}
    for aid, spec in NEW_ASPECTS.items():
        levels, families = scope(aid)
        if level in levels and (families is None or fam in families):
            out[aid] = spec
    return out


def applicable(level: str, industry: Optional[str], standard: int = 1) -> Dict[str, Dict[str, Any]]:
    """Every aspect a document of this level (and, for an industry or sub-industry, this industry) must account for, with its definition; the
    family's not-applicable aspects are left out (they appear in `not_applicable`). Standard 2 (task #871) adds the aspects of the 20 Dec member
    run that apply here."""
    fam = FAMILIES.get(family_of(industry) or "") if level in ("industry", "sub") else None
    na = (fam or {}).get("na") or {}
    out = {}
    extra = list(_new_for(level, industry).items()) if standard >= 2 else []
    for aid, (grp, title, what, source, section) in list(ASPECTS.items()) + list((LEVEL_ASPECTS.get(level) or {}).items()) + extra:
        if aid in na:
            continue
        out[aid] = {"group": grp, "title": title, "what": what, "source": source, "section": section}
    if fam and "kpis" in out:
        out["kpis"]["what"] += ": " + ", ".join(fam["kpis"])
    return out


def not_applicable(level: str, industry: Optional[str]) -> Dict[str, str]:
    fam = FAMILIES.get(family_of(industry) or "") if level in ("industry", "sub") else None
    return dict((fam or {}).get("na") or {})


def _text(h: str) -> str:
    import html as _html
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def check(doc: Dict[str, Any], level: str, industry: Optional[str]) -> Tuple[List[str], Dict[str, Any]]:
    """The audit's aspect check and the document's coverage. Errors: an applicable aspect not accounted for; a covered aspect whose section is
    missing or does not hold its evidence phrase, or whose evidence sentence has no figure; a no-data or not-applicable aspect without a reason
    (at least 20 characters); an unknown aspect id or status."""
    standard = int(doc.get("standard") or 1)
    want = applicable(level, industry, standard)
    got = doc.get("aspects") or {}
    secs = {s["key"]: _text((s.get("lead") or "") + " " + (s.get("body_html") or "")) for s in doc.get("sections") or []}
    errors: List[str] = []
    from .aspect_meta import NEW_ASPECTS
    known = set(ASPECTS) | {a for lv in LEVEL_ASPECTS.values() for a in lv} | set(NEW_ASPECTS)
    for aid in got:
        if aid not in known:
            errors.append(f"aspects: unknown aspect {aid!r}")
    covered = []
    for aid, spec in want.items():
        a = got.get(aid)
        if not isinstance(a, dict) or a.get("status") not in STATUSES:
            errors.append(f"aspects: {aid} ({spec['title']}) is not accounted for: covered with its evidence, or no_data / not_applicable with "
                          f"the reason")
            continue
        if a["status"] == "covered":
            sec, ev = a.get("section"), _text(a.get("evidence") or "")
            t = secs.get(sec)
            if t is None:
                errors.append(f"aspects: {aid} names the section {sec!r}, which the report does not have")
            elif len(ev) < 12 or ev not in t:
                errors.append(f"aspects: {aid}: its evidence {ev[:60]!r} is not in the section {sec!r}")
            else:
                i = t.index(ev)
                start = max(t.rfind(". ", 0, i), 0)
                end = t.find(". ", i + len(ev))
                sent = t[start:end if end >= 0 else len(t)]
                if not re.search(r"\d", sent) and aid not in ("business", "value_chain", "technology"):
                    errors.append(f"aspects: {aid}: the sentence holding its evidence has no figure")
                else:
                    covered.append(aid)
        elif len((a.get("reason") or "").strip()) < 20:
            errors.append(f"aspects: {aid} is {a['status']} without its reason")
    # the coordinator's addition (18 Dec, plan B7: never a dead end): every aspect left out says why IN THE REPORT, in the method section,
    # so the page and FinLit AI can give the reason instead of going quiet: its title and its reason, word for word
    meth = secs.get("meth", "")
    titles = {**{k: v[1] for k, v in ASPECTS.items()}, **{k: v[1] for k, v in (LEVEL_ASPECTS.get(level) or {}).items()},
              **{k: v[1] for k, v in NEW_ASPECTS.items()}}   # this level's titles
    owed = {aid: (a.get("reason") or "").strip() for aid, a in got.items()
            if isinstance(a, dict) and a.get("status") in ("no_data", "not_applicable") and aid in want}
    owed.update(not_applicable(level, industry))
    for aid, why in owed.items():
        if titles.get(aid, aid) not in meth or (why and _text(why) not in meth):
            errors.append(f"meth: does not say why {titles.get(aid, aid)!r} is not covered (its title and its reason, word for word, in the "
                          f"method's list 'Not covered here, and why')")
    total = len(want)
    cov = {"applicable": total, "covered": len(covered), "accounted": total - sum(1 for e in errors if "is not accounted" in e),
           "coverage_pct": round(100 * len(covered) / total, 1) if total else None,
           "standard": standard,
           # what a standard-1 report still owes of standard 2 (task #871): picked up when it is next rebuilt
           "owes_standard_2": sorted(a for a in _new_for(level, industry) if a not in got) if standard < 2 else [],
           "no_data": sorted(k for k, v in got.items() if isinstance(v, dict) and v.get("status") == "no_data" and k in want),
           "not_applicable": sorted(set(not_applicable(level, industry)) |
                                    {k for k, v in got.items() if isinstance(v, dict) and v.get("status") == "not_applicable" and k in want})}
    return errors, cov


def of_doc(doc: Dict[str, Any]) -> Tuple[List[str], Dict[str, Any]]:
    """check() for a deep report, its level and industry read from the Learn tree."""
    from . import tree
    d = tree.by_id().get(doc.get("doc_id") or "") or {}
    level = d.get("level") if d.get("level") in ("macro", "sector", "industry", "sub") else "industry"
    return check(doc, level, d.get("industry"))
