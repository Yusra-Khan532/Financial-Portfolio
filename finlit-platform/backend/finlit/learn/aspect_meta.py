"""Task #871 (FinLit AI UPGRADE-PLAN, layer L2): the aspect list as data.

For every aspect of `aspects.py` (the 43 shared aspects, the level-only ones and the new ones below) one record says:
  * levels    - the document levels it applies to (macro, sector, industry, sub);
  * families  - the industry families it applies to (None = every family; a family's own not-applicable list still wins);
  * facts     - the fact-file keys (docs/learn-deep/facts/<doc>.json, scripts/deep_report_facts.py) or outside records its figures come from;
  * questions - the members' questions it answers, as they ask them (FinLit AI routes them with ask/qbank.py; the tests check each is
                answerable, never a refusal);
  * buckets   - the question bank's buckets those questions fall in (ask/qbank.json);
  * rule      - how the audit holds it (scripts/deep_report_audit.py and aspects.check).

NEW (standard 2): the aspects the owner's member run of 20 Dec 2026 found missing in FinLit's reports (parts M2 and M3, task #871). A report
that declares `"standard": 2` must account for them, like every other aspect (covered with its evidence, or no_data / not_applicable with the
reason in the method); a report on standard 1 is not failed for them, and the audit's stats line counts what it still owes, so each report
picks them up when it is next rebuilt. Nothing here is a forecast or advice: describe, never advise.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

ALL_LEVELS = ("macro", "sector", "industry", "sub")
LOWER = ("industry", "sub")
LENDERS = ("banks", "nbfc")
FINANCIALS = ("banks", "nbfc", "insurance", "capital_markets", "fintech")

STANDARD = 2          # the current standard; a report declares the one it was built to ("standard" at the top of its JSON; absent = 1)

# id: (group, title, what it means, where its figures come from, the section that normally holds it): the same shape as aspects.ASPECTS
NEW_ASPECTS: Dict[str, Tuple[str, str, str, str, str]] = {
    "product_split": ("shape", "Product split within the industry", "the industry's revenue or volume by product (for cement: grey, white, "
                      "ready-mix), from filings or official data, with its period", "filings, official data, kpis", "overview"),
    "entry_barriers": ("supply", "Entry barriers", "what keeps new players out or lets them in (licences, capital needed, scale, brands, "
                       "distribution, approvals), each with the figure or rule that shows it", "filings, official sources, companies", "profit"),
    "esg_metrics": ("changing", "ESG operating measures", "the companies' own reported operating measures (emissions intensity, green power share, "
                    "water, waste, safety, and the industry's own: clinker factor for cement, TSR for metals) from their BRSR, each with its year",
                    "SEBI BRSR filings", "risk"),
    "kpi_table": ("level", "Industry KPI table per company", "every listed company's industry KPIs for five quarters from the Industry KPI "
                  "registry, a missing value with its reason, never 0.00", "the Industry KPI registry rows (task #887)", "bs"),
    "reg_transition": ("outside", "Regulatory transition per company", "a dated rule change and what each company has said it means for it (for "
                       "lenders: expected-credit-loss provisioning against today's provisions), from filings", "filings, RBI, IRDAI, SEBI", "policy"),
    "rate_linked": ("money", "Rate-linked book", "the share of loans linked to an external benchmark, MCLR or fixed rates, and of deposits repricing "
                    "within a year, from the lenders' filings and the RBI", "filings, RBI", "bs"),
    "highlights": ("results", "Key highlights", "a box at the top with the report's five to seven main facts, each a figure from the report with its "
                   "period, built from the facts and never a call", "the report's own facts", "key"),
    "named_midsize": ("players", "Named mid-size companies", "snapshots of the next companies by value beyond the top 15, each with its figures "
                      "and period", "companies, results_top", "cos"),
}

# where each NEW aspect applies (levels, families); every other aspect applies at every level (or its LEVEL_ASPECTS level) to every family
_NEW_SCOPE: Dict[str, Tuple[Tuple[str, ...], Optional[Tuple[str, ...]]]] = {
    "product_split": (LOWER, None),
    "entry_barriers": (LOWER, None),
    "esg_metrics": (ALL_LEVELS, None),
    "kpi_table": (LOWER, None),
    "reg_transition": (LOWER, FINANCIALS),
    "rate_linked": (LOWER, LENDERS),
    "highlights": (ALL_LEVELS, None),
    "named_midsize": (ALL_LEVELS, None),
}

# id: (facts, questions, buckets, rule)
_R_FIG = "covered: its evidence phrase is in its section and that sentence has a figure (aspects.check); figures as marks or dated sources"
_R_DATED = "covered: evidence in its section with a figure; every rule or event dated, with its official source (audit: dated sources)"
_R_TEXT = "covered: its evidence phrase is in its section (no figure needed for a description) (aspects.check)"
_R_HIST = "covered: evidence with a figure; history only, never a forecast (checks.CALLS, audit wording)"
_R_RATIO = "covered: evidence with a figure; ratios on their stated basis (audit bases(), bases_rest())"
_R_SUMS = "covered: evidence with a figure; sums and parts add up, overlaps left out (audit: totals, aggregate checks)"

META: Dict[str, Tuple[List[str], List[str], List[str], str]] = {
    # 1. shape
    "business": (["pack text", "companies"], ["What do companies in this industry actually do?", "Who are the customers of this industry?"],
                 ["COM", "EDU"], _R_TEXT),
    "value_chain": (["pack text", "filings"], ["How does the value chain of this industry work?", "Who supplies this industry and who does it sell to?"],
                    ["COM", "EDU"], _R_TEXT),
    "sub_split": (["aggregate.split"], ["Which parts make up this sector and how big is each?", "What share of the sector's value is each industry?"],
                  ["MKT", "COM"], _R_SUMS),
    "organised": (["official data", "pack text"], ["How much of this market is organised?", "What share of the market do listed companies have?"],
                  ["ECO", "COM"], _R_FIG),
    "concentration": (["aggregate.top5_share", "companies"], ["How concentrated is this industry?", "What share do the top five companies have?"],
                      ["COM", "MKT"], _R_SUMS),
    # 2. demand
    "end_markets": (["official data", "pack text"], ["Where does demand for this industry come from?", "Which segments buy the most?"],
                    ["ECO", "COM"], _R_FIG),
    "market_size": (["official data"], ["How big is this market in India?", "How fast is the market growing?"], ["ECO"], _R_FIG),
    "trade": (["official trade data"], ["How much does India export and import in this industry?", "Do imports compete with Indian makers?"],
              ["XIM"], _R_FIG),
    "seasonality": (["results_top"], ["Which quarter is usually strongest for this industry?", "Is this business seasonal?"], ["COM"], _R_HIST),
    "cycles": (["results_top.yearly", "pack text"], ["Is this a cyclical industry?", "How did these companies do in the last downturn?"],
               ["COM", "MAC"], _R_HIST),
    # 3. supply and costs
    "capacity": (["filings", "official data", "kpis"], ["How much capacity does this industry have?", "How much of the capacity is being used?"],
                 ["COM", "ECO"], _R_FIG),
    "inputs": (["official price series"], ["What are the main raw materials and what do they cost?", "How do input costs affect margins here?"],
               ["CMD", "COM"], _R_FIG),
    "energy_labour": (["filings", "official data"], ["How much do power, fuel and staff cost these companies?", "Do freight costs matter here?"],
                      ["COM"], _R_FIG),
    "pricing_power": (["results_top", "pack text"], ["Do these companies have pricing power?", "Did margins hold when costs rose?"],
                      ["COM"], _R_HIST),
    # 4. money
    "model": (["results_top"], ["How do companies in this industry make money?", "What does one quarter's revenue turn into as profit?"],
              ["COM", "EDU"], _R_FIG),
    "unit_economics": (["kpis", "filings"], ["What is the revenue or profit per tonne, unit or customer?", "How do unit economics compare?"],
                       ["COM"], _R_FIG),
    "margins_5y": (["results_top.yearly"], ["How have margins changed over five years?", "What is the industry's net margin?"], ["COM"], _R_RATIO),
    "working_capital": (["filings (cash flow)"], ["How much of their profit turns into cash?", "How long are receivables in this industry?"],
                        ["COM"], _R_FIG),
    "capex": (["filings (cash flow)", "kpis"], ["How much are these companies spending on new capacity?", "Who is expanding fastest?"],
              ["COM"], _R_FIG),
    "debt": (["companies", "kpis"], ["How much debt does this industry carry?", "Which companies have the most debt?"], ["COM", "BNK"], _R_RATIO),
    # 5. the latest results
    "quarter": (["aggregate.quarter_sums"], ["How did the industry do in the latest quarter?", "What was revenue and profit growth last quarter?"],
                ["COM", "NEW"], _R_SUMS),
    "five_quarters": (["results_top"], ["How have the leaders done over the last five quarters?", "Is profit rising quarter after quarter?"],
                      ["COM"], _R_FIG),
    "spread": (["aggregate"], ["How many companies grew last quarter?", "Who grew fastest and who fell most?"], ["COM"], _R_FIG),
    "mgmt_words": (["filings", "pack text"], ["What did management say about demand?", "What did the companies say in their results?"],
                   ["COM", "NEW"], _R_DATED),
    # 6. players
    "leaders": (["companies"], ["Who are the biggest companies in this industry?", "How do the leaders compare?"], ["COM"], _R_RATIO),
    "mid_new": (["companies"], ["Which mid-size companies are in this industry?", "Which companies listed recently?"], ["COM", "DEA"], _R_FIG),
    "share_moves": (["results_top", "companies"], ["Who is gaining market share?", "Who lost share of revenue?"], ["COM"], _R_FIG),
    "deals": (["filings", "pack text"], ["Were there mergers or demergers in this industry?", "Which IPOs came in this industry?"],
              ["DEA"], _R_DATED),
    "ownership": (["shareholding"], ["Who owns these companies?", "How much do foreign investors and mutual funds hold?"], ["COM", "MFD"], _R_FIG),
    "unlisted": (["docs/learn-deep/unlisted"], ["Which big companies in this industry are not listed?", "How big are the unlisted players?"],
                 ["COM", "PEQ"], "covered: every unlisted figure with its source and period, never a price figure (audit unlisted_rules)"),
    "insider": (["exchange disclosures"], ["Have promoters been buying or selling?", "Were there big insider trades?"], ["COM", "REG"], _R_DATED),
    # 7. outside forces
    "policy": (["official sources"], ["What rules affect this industry?", "Did any regulation change recently?"], ["REG"], _R_DATED),
    "schemes": (["PIB", "ministries", "Budget"], ["Which government schemes help this industry?", "How much PLI money went to this industry?"],
                ["FIS", "REG"], _R_DATED),
    "taxes": (["GST Council", "CBIC", "Budget"], ["What GST rate applies to this industry?", "What import duties apply?"], ["FIS", "PFT", "XIM"], _R_DATED),
    "world": (["official data", "pack text"], ["How do global prices affect this industry?", "How do Indian companies compare with global peers?"],
              ["MAC", "CMD", "COM"], _R_FIG),
    "currency_rates": (["RBI", "FBIL"], ["How does the rupee affect these companies?", "How do interest rates affect this industry?"],
                       ["CUR", "CBK"], _R_FIG),
    # 8. valuation and market
    "val_history": (["companies", "aggregate"], ["What is the industry's P/E?", "How does its valuation compare with its history and peers?"],
                    ["COM", "MKT"], _R_RATIO + "; never a valuation verdict (audit faults(): valuation labels)"),
    "index_breadth": (["aggregate"], ["How many stocks in this industry rose this year?", "What did the industry return over a year?"],
                      ["MKT"], _R_FIG),
    "flows": (["NSDL", "AMFI", "pack text"], ["Are foreign investors buying this sector?", "How much did mutual funds put into it?"],
              ["MKT", "MFD"], _R_FIG),
    # 9. what is changing
    "technology": (["filings", "pack text"], ["What new technology is changing this industry?", "Is anything disrupting this business?"],
                   ["COM", "VCS"], _R_TEXT),
    "esg": (["SEBI BRSR", "filings"], ["What ESG rules apply to these companies?", "Do they publish a BRSR?"], ["ESG"], _R_DATED),
    "risks": (["all"], ["What are the main risks for this industry?", "Which companies are most exposed to each risk?"], ["COM", "PRT"], _R_FIG),
    "watch": (["official calendars"], ["What should I track for this industry next?", "When is the next data release or results date?"],
              ["NEW", "ECO"], _R_DATED + "; indicators and dates, never a forecast"),
    # level-only
    "sector_standing": (["aggregate.split"], ["How does each sector in this group compare?", "Which sector grew fastest?"], ["MKT"], _R_SUMS),
    "industry_compare": (["aggregate.split"], ["Which industry in this sector is largest?", "How do the industries compare on margins?"],
                         ["MKT", "COM"], _R_SUMS),
    "kpis": (["kpis"], ["What numbers is this industry judged by?", "What are the main KPIs for these companies?"], ["COM", "EDU"], _R_FIG),
    "links_up": (["groups", "the parent's split"], ["Where does this sub-industry sit in its industry?", "How big is it inside its industry?"],
                 ["COM"], _R_SUMS),
    # NEW (standard 2)
    "product_split": (["filings", "official data", "kpis"], ["What is the split between products in this industry?",
                                                             "How much of cement sales is white cement or ready-mix?"], ["COM", "ECO"], _R_FIG),
    "entry_barriers": (["filings", "official sources", "companies"], ["How hard is it to enter this industry?",
                                                                      "What licences or capital does a new company need?"], ["COM", "REG"], _R_FIG),
    "esg_metrics": (["SEBI BRSR filings"], ["What are the emissions of these companies?", "How much green power do they use?"],
                    ["ESG"], _R_DATED + "; each measure with its year and company, from its BRSR"),
    "kpi_table": (["Industry KPI registry (task #887): company_kpis rows, keyed by kpi_keys(industry)"], ["What is each bank's CASA ratio, NIM and gross NPA?",
                                                          "Which IT company has the highest attrition?"], ["COM", "BNK"],
                  "covered: every listed company's row for five quarters; a missing value with its reason, never 0.00 (audit faults(): bank KPI 0.0%)"),
    "reg_transition": (["filings", "RBI", "IRDAI", "SEBI"], ["How will the new expected credit loss rules affect banks?",
                                                             "Which lenders need the most extra provisions?"], ["BNK", "REG"], _R_DATED),
    "rate_linked": (["filings", "RBI"], ["How much of a bank's loan book is linked to the repo rate?",
                                         "How fast do lenders' loan rates change when the RBI cuts rates?"], ["BNK", "CBK"], _R_FIG),
    "highlights": (["the report's own facts"], ["What are the key points about this industry?", "Give me the main facts in short."],
                   ["COM", "EDU"], "covered: five to seven facts at the top, each a figure from the report with its period; never a call"),
    "named_midsize": (["companies", "results_top"], ["Tell me about the smaller companies in this industry.",
                                                     "Which companies come after the top 15?"], ["COM"], _R_FIG),
}


def scope(aid: str) -> Tuple[Tuple[str, ...], Optional[Tuple[str, ...]]]:
    """The levels and families an aspect applies to (a shared aspect: every level and family)."""
    return _NEW_SCOPE.get(aid, (ALL_LEVELS, None))


def record(aid: str) -> Dict[str, Any]:
    """One aspect as data: what FinLit AI, the writers and the audit read."""
    from .aspects import ASPECTS, LEVEL_ASPECTS
    base = ASPECTS.get(aid) or NEW_ASPECTS.get(aid) or next((lv[aid] for lv in LEVEL_ASPECTS.values() if aid in lv), None)
    if base is None:
        raise KeyError(aid)
    facts, questions, buckets, rule = META[aid]
    levels, families = scope(aid)
    if aid not in ASPECTS and aid not in NEW_ASPECTS:
        levels = tuple(lv for lv, a in LEVEL_ASPECTS.items() if aid in a)
    grp, title, what, source, section = base
    return {"id": aid, "group": grp, "title": title, "what": what, "source": source, "section": section, "levels": list(levels),
            "families": list(families) if families else None, "facts": facts, "questions": questions, "buckets": buckets, "rule": rule,
            "standard": 2 if aid in NEW_ASPECTS else 1,
            **({"kpi_keys": "kpi_keys(industry): the company_kpis measure keys (finlit/ask/kpis.py MEASURES; CRAR is car)"} if aid == "kpi_table" else {})}


def kpi_keys(industry: Optional[str]) -> List[str]:
    """The per-company KPI table's measure keys for an NSE industry: the company_kpis vocabulary (finlit/ask/kpis.py MEASURES, shared with the
    Industry KPI registry of task #887; capital adequacy (CRAR) is `car`), the industry's own set and then the measures every industry has.
    An industry the registry does not cover yet gives only the common ones."""
    from finlit.ask import kpis
    fam = kpis.INDUSTRY.get(industry or "")
    return [m.key for m in (kpis.MEASURES.get(fam, ()) if fam else ())] + [m.key for m in kpis.MEASURES["all"]]


def all_records() -> List[Dict[str, Any]]:
    from .aspects import ASPECTS, LEVEL_ASPECTS
    ids = list(ASPECTS) + [a for lv in LEVEL_ASPECTS.values() for a in lv] + list(NEW_ASPECTS)
    seen, out = set(), []
    for a in ids:
        if a not in seen:
            seen.add(a)
            out.append(record(a))
    return out


def for_question(question: str) -> List[str]:
    """The aspects whose listed questions share the most words with a member's question (FinLit AI uses it to name the report section that
    answers it, plan B7: never a dead end). Plain word overlap; no model."""
    import re
    stop = {"the", "a", "an", "of", "in", "is", "are", "this", "these", "what", "how", "do", "does", "which", "who", "for", "and", "to", "it",
            "its", "their", "they", "me", "about", "with", "much", "many", "most"}
    w = {t for t in re.findall(r"[a-z0-9]+", question.lower()) if t not in stop}
    scored = []
    for aid, (_, qs, _, _) in META.items():
        best = max(len(w & {t for t in re.findall(r"[a-z0-9]+", q.lower()) if t not in stop}) for q in qs)
        if best:
            scored.append((-best, aid))
    return [a for _, a in sorted(scored)[:3]]
