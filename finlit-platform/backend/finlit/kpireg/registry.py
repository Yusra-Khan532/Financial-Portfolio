"""Task #887 (docs/finlit-ai/UPGRADE-PLAN.md L1a): the Industry KPI registry, the KPIs each NSE industry is judged by.

For each industry: the NSE levels it covers (the industry and its basic industries, finlit/data/nse_classification.json) and its KPIs, each with
its name, definition, unit, where it is filed (results filing, investor presentation, call transcript), how it is read (described, never advised),
and the reason shown when a company does not file it. The same registry feeds the per-company KPI table of the deep reports (the fact file,
scripts/deep_report_facts.py), the KPI block of the company pages, FinLit AI's answer cards (task #868) and the alerts (D10).

Where the figures come from (never worked out by FinLit, never 0.00 for a value not filed):
- `rules`: a rule reader of a table the industry must print (kpireg/bank_results.py: the analytical ratios of a bank's results filing);
- `filing`: the KPI reader of task #763 (ask/kpis.py, table company_kpis), from the filings, presentations and call transcripts FinLit keeps.
Pure data and pure functions: tested (tests/test_kpi_registry_887.py).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

RESULTS = "Results filing"
DECK = "Investor presentation"
CALL = "Call transcript"


@dataclass(frozen=True)
class Kpi:
    id: str
    name: str
    definition: str
    unit: str                      # "%" | "cr" | ...
    filed: Tuple[str, ...]         # the documents it is printed in, the most reliable first
    read: str                      # how it is read: described, never advised
    not_filed: str                 # the reason shown when a company does not print it
    sources: Tuple[str, ...] = ()  # the measure keys it is kept under: company_kpis.measure (task #763) and kpi_rule_values.kpi
    required: bool = False         # every company of the industry must print it (a regulator's format), so a blank is FinLit's, never the company's
    applies: Tuple[str, ...] = ()  # the NSE basic industries it applies to (empty: every company of the industry); others show "not applicable"
    comparable: bool = True        # False: each company prints it on its own base (NIM, PCR, credit cost), so it is read against the company's own
                                   # past and never ranked or compared across companies (the coordinator, 21 Dec; with data-even's #1954 bases)


@dataclass(frozen=True)
class Industry:
    key: str
    name: str
    levels: Tuple[Tuple[str, str], ...]     # (level, NSE name): ("industry", "Banks"), ("basic_industry", "Private Sector Bank")
    kpis: Tuple[Kpi, ...]
    note: str = ""
    kpi_ids: Tuple[str, ...] = field(init=False, default=())

    def __post_init__(self) -> None:
        object.__setattr__(self, "kpi_ids", tuple(k.id for k in self.kpis))


BANK_FORMAT = "SEBI's format for a bank's quarterly results (its analytical ratios)"

BANKS = Industry(
    key="banks",
    name="Banks",
    levels=(("industry", "Banks"), ("basic_industry", "Private Sector Bank"), ("basic_industry", "Public Sector Bank"),
            ("basic_industry", "Other Bank")),
    note=("Five of the ten KPIs are in " + BANK_FORMAT + ", which every listed bank must file each quarter: capital adequacy, CET1, gross and "
          "net NPA and return on assets. The other five (CASA, NIM, PCR, credit cost, RoE) are the bank's own disclosures, in its investor "
          "presentation or press release, and each bank states its own base."),
    kpis=(
        Kpi("casa", "CASA ratio", "Current and savings account deposits as a share of total deposits, at the end of the quarter.", "%",
            (DECK, CALL), "The share of deposits on which the bank pays little or no interest; a change shows a shift in the bank's cost of funds.",
            "CASA is not in " + BANK_FORMAT + "; banks print it in the investor presentation or press release, and some smaller banks print it "
            "in neither.", sources=("casa",)),
        Kpi("nim", "Net interest margin", "Net interest income as a share of average interest-earning assets (or of average total assets, as the "
            "bank states), annualised.", "%", (DECK, CALL),
            "What the bank earns on its loans and investments above what it pays on deposits and borrowings; each bank states its own base, so a "
            "bank is first read against its own past.",
            "NIM is not in " + BANK_FORMAT + "; banks print it in the investor presentation, each on its own base.", sources=("nim",), comparable=False),
        Kpi("gnpa", "Gross NPA", "Gross non-performing assets as a % of gross advances, at the end of the quarter.", "%", (RESULTS, DECK),
            "The share of the loan book on which interest or principal is overdue for more than 90 days, before provisions.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's (the filing not kept or not "
            "read yet), never the bank's.", sources=("gnpa",), required=True),
        Kpi("nnpa", "Net NPA", "Net non-performing assets (after provisions) as a % of net advances, at the end of the quarter.", "%",
            (RESULTS, DECK), "Bad loans still on the books after the provisions set aside for them.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's, never the bank's.",
            sources=("nnpa",), required=True),
        Kpi("pcr", "Provision coverage ratio", "Provisions held against NPAs as a % of gross NPAs, at the end of the quarter (with or without "
            "technical write-offs, as the bank states).", "%", (DECK, CALL),
            "How much of the bad loans is already covered by provisions; banks differ on whether written-off loans are counted.",
            "PCR is not in " + BANK_FORMAT + "; banks print it in the investor presentation, stating whether it includes technical write-offs.",
            sources=("pcr",), comparable=False),
        Kpi("credit_cost", "Credit cost", "Provisions for loan losses in the period as a % of average advances, annualised.", "%", (DECK, CALL),
            "What bad loans cost the bank in the period, against the size of its loan book.",
            "Credit cost is not in " + BANK_FORMAT + "; banks that print it do so in the presentation or the call, each on its own base, and "
            "FinLit does not work it out for a bank that does not.", sources=("credit_cost",), comparable=False),
        Kpi("car", "Capital adequacy ratio (CRAR)", "Total capital as a % of risk-weighted assets under Basel III, at the end of the quarter.", "%",
            (RESULTS, DECK), "The bank's capital cushion against its risk-weighted loans and investments; RBI sets the minimum.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's, never the bank's.",
            sources=("car",), required=True),
        Kpi("cet1", "CET1 ratio", "Common equity tier 1 capital as a % of risk-weighted assets under Basel III, at the end of the quarter.", "%",
            (RESULTS, DECK), "The core part of the capital cushion: equity and reserves, without bonds counted as capital.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's, never the bank's.",
            sources=("cet1",), required=True),
        Kpi("roa", "Return on assets", "Net profit as a % of average total assets; the results filing says whether the quarter's figure is "
            "annualised.", "%", (RESULTS, DECK),
            "Profit earned on everything the bank holds; the basis (annualised or for the quarter alone) is shown with each figure.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's, never the bank's.",
            sources=("roa",), required=True),
        Kpi("roe", "Return on equity", "Net profit as a % of average net worth, annualised.", "%", (DECK, CALL),
            "Profit earned on the shareholders' money in the bank.",
            "RoE is not in " + BANK_FORMAT + "; banks print it in the investor presentation, and FinLit does not work it out for a bank that does "
            "not.", sources=("roe",)),
    ),
)

# ---------------------------------------------------------------------------------------------------- the next four (task #887, group 2)
# Their KPIs are the measures task #763 already reads from presentations and calls (ask/kpis.py MEASURES), so the ids are those keys. None is in
# a regulator's results format: each company chooses what it prints, so a blank is often the company's choice, and the reason says so.
_OWN = "Not in the results format: the company prints it, if at all, in its investor presentation, press release or call."

# IT, pharma and cement (task #887, A14): a KPI the registry's own words say each company prints on its own basis (constant-currency growth over
# the quarter or the year; deal value counted with or without renewals; voluntary or total attrition; utilisation with or without trainees;
# "North America" or "the Americas" or "the US"; US or North America formulations; branded or all domestic sales; R&D on its own revenue base;
# ANDAs cumulative or in the period; volume with or without clinker; EBITDA and realisation per tonne with or without other operating income) is
# marked comparable=False: read against the company's own past, never ranked or put side by side (charts.kpi_pick, the report writer, the cards)
IT = Industry(
    key="it", name="IT - Software",
    levels=(("industry", "IT - Software"), ("basic_industry", "Computers - Software & Consulting"), ("basic_industry", "Software Products")),
    note=("IT companies print their operating figures in the quarterly presentation, fact sheet or press release, each on its own definitions "
          "(constant-currency growth over the quarter or the year; attrition over twelve months; utilisation with or without trainees)."),
    kpis=(
        Kpi("cc_growth", "Revenue growth in constant currency", "Revenue growth with currency moves taken out, over the quarter or the year, as "
            "the company prints it.", "%", (DECK, CALL), "Growth from the business itself, not from the rupee or other currencies; the "
            "company says whether it is over the quarter or the year.", _OWN + " Smaller companies that bill mostly in rupees often do not print it.",
            sources=("cc_growth",), comparable=False),
        Kpi("deal_wins", "Deal wins (total contract value)", "Total contract value of the deals signed in the quarter.", "usd_mn", (DECK, CALL),
            "Work signed for the coming years; companies count it differently (new deals only, or renewals too).",
            _OWN + " Several companies print no deal value at all.", sources=("deal_wins",), comparable=False),
        Kpi("headcount", "Employees", "Total employees at the end of the quarter.", "count", (DECK, CALL, RESULTS),
            "The size of the workforce; changes show hiring or cuts.", _OWN, sources=("headcount",)),
        Kpi("attrition", "Attrition", "Employees who left over the last twelve months, as a % of employees.", "%", (DECK, CALL),
            "How many people leave; companies print voluntary or total attrition, so the basis is read with the figure.", _OWN,
            sources=("attrition",), comparable=False),
        Kpi("utilisation", "Utilisation", "Billed effort as a % of available effort, excluding trainees when both are printed.", "%", (DECK, CALL),
            "How much of the workforce is on paid work.", _OWN + " Many companies stopped printing it.", sources=("utilisation",), comparable=False),
        Kpi("geo_north_america", "Revenue share: North America", "Share of revenue from North America (or the Americas, or the US).", "%",
            (DECK,), "Where the revenue comes from.", _OWN, sources=("geo_north_america",), comparable=False),
        Kpi("geo_europe", "Revenue share: Europe", "Share of revenue from Europe, with the UK when printed together.", "%", (DECK,),
            "Where the revenue comes from.", _OWN, sources=("geo_europe",), comparable=False),
        Kpi("geo_india", "Revenue share: India", "Share of revenue from India.", "%", (DECK,), "Where the revenue comes from.", _OWN,
            sources=("geo_india",)),
    ),
)

PHARMA = Industry(
    key="pharma", name="Pharmaceuticals & Biotechnology",
    levels=(("industry", "Pharmaceuticals & Biotechnology"), ("basic_industry", "Pharmaceuticals"), ("basic_industry", "Biotechnology")),
    note=("Pharma companies print their market split and research figures in the presentation; the US filings (ANDAs) are counted by the "
          "company, cumulatively or in the period, as it says."),
    kpis=(
        Kpi("us_revenue", "US revenue", "Revenue from the US (or North America) formulations in the quarter.", "cr", (DECK, CALL),
            "The size of the US generics business.", _OWN + " A company with no US business has none.", sources=("us_revenue",), comparable=False),
        Kpi("india_revenue", "India revenue", "Revenue from India (branded generics or domestic formulations) in the quarter.", "cr", (DECK, CALL),
            "The size of the India business.", _OWN, sources=("india_revenue",), comparable=False),
        Kpi("rnd_spend", "R&D spend", "Research and development expense in the quarter.", "cr", (DECK, CALL, RESULTS),
            "Money spent on new products.", _OWN, sources=("rnd_spend",)),
        Kpi("rnd_pct", "R&D spend, % of revenue", "Research and development expense as a % of revenue, as the company prints it.", "%",
            (DECK, CALL), "Research spending against the size of the company.", _OWN, sources=("rnd_pct",), comparable=False),
        Kpi("anda_filed", "ANDAs filed", "Abbreviated new drug applications filed with the US FDA, cumulative or in the period as printed.", "count",
            (DECK,), "The pipeline of US generic products.", _OWN + " Only companies selling generics in the US file ANDAs.",
            sources=("anda_filed",), comparable=False),
        Kpi("anda_pending", "ANDAs pending approval", "ANDAs awaiting US FDA approval at the end of the quarter.", "count", (DECK,),
            "US products still to be approved.", _OWN + " Only companies selling generics in the US file ANDAs.", sources=("anda_pending",)),
    ),
)

CEMENT = Industry(
    key="cement", name="Cement & Cement Products",
    levels=(("industry", "Cement & Cement Products"), ("basic_industry", "Cement & Cement Products")),
    note="Cement companies print volume, capacity and per-tonne figures in the presentation or press release, on their own basis (with or without clinker).",
    kpis=(
        Kpi("volume", "Sales volume", "Cement (and clinker, when printed together) sold in the quarter.", "mt", (DECK, CALL, RESULTS),
            "How much the company sold.", _OWN, sources=("volume",), comparable=False),
        Kpi("capacity", "Installed capacity", "Installed cement grinding capacity at the end of the quarter.", "mtpa", (DECK, CALL),
            "How much the plants can make in a year.", _OWN, sources=("capacity",)),
        Kpi("ebitda_per_tonne", "EBITDA per tonne", "Operating profit (EBITDA) per tonne sold.", "rs_t", (DECK, CALL),
            "Profit on each tonne; companies differ on whether other operating income is in.", _OWN, sources=("ebitda_per_tonne",), comparable=False),
        Kpi("realisation", "Realisation per tonne", "Net sales revenue per tonne sold.", "rs_t", (DECK, CALL),
            "The price received for each tonne, after discounts.", _OWN, sources=("realisation",), comparable=False),
    ),
)

AUTOS = Industry(
    key="autos", name="Automobiles",
    levels=(("industry", "Automobiles"), ("basic_industry", "Passenger Cars & Utility Vehicles"), ("basic_industry", "2/3 Wheelers"),
            ("basic_industry", "Auto Dealer")),
    note=("Vehicle makers print quarterly volumes by segment in the presentation or press release (monthly sales reports are not in this "
          "table); a segment the company does not make has no figure."),
    kpis=(
        Kpi("vol_total", "Vehicles sold", "Total vehicles sold in the quarter.", "units", (DECK, RESULTS, CALL), "How many vehicles the company sold.",
            _OWN, sources=("vol_total",)),
        Kpi("vol_pv", "Passenger vehicles sold", "Cars and utility vehicles sold in the quarter.", "units", (DECK, CALL), "Passenger vehicle sales.",
            _OWN + " A company that makes no passenger vehicles has none.", sources=("vol_pv",)),
        Kpi("vol_cv", "Commercial vehicles sold", "Commercial vehicles sold in the quarter.", "units", (DECK, CALL), "Commercial vehicle sales.",
            _OWN + " A company that makes no commercial vehicles has none.", sources=("vol_cv",)),
        Kpi("vol_2w", "Two-wheelers sold", "Motorcycles and scooters sold in the quarter.", "units", (DECK, CALL), "Two-wheeler sales.",
            _OWN + " A company that makes no two-wheelers has none.", sources=("vol_2w",)),
        Kpi("vol_3w", "Three-wheelers sold", "Three-wheelers sold in the quarter.", "units", (DECK, CALL), "Three-wheeler sales.",
            _OWN + " A company that makes no three-wheelers has none.", sources=("vol_3w",)),
        Kpi("vol_tractor", "Tractors sold", "Tractors sold in the quarter.", "units", (DECK, CALL), "Tractor sales.",
            _OWN + " A company that makes no tractors has none.", sources=("vol_tractor",)),
        Kpi("vol_export", "Vehicles exported", "Vehicles exported in the quarter.", "units", (DECK, CALL), "Sales outside India.", _OWN,
            sources=("vol_export",)),
        Kpi("asp", "Average selling price", "Revenue per vehicle, as the company prints it.", "rs", (DECK, CALL),
            "The average price per vehicle; it moves with the mix of models.", _OWN, sources=("asp",)),
        Kpi("ev_share", "Electric vehicles, share of volume", "Electric vehicles as a % of vehicles sold.", "%", (DECK, CALL),
            "How much of the volume is electric.", _OWN, sources=("ev_share",)),
    ),
)

# ---------------------------------------------------------------------------------------------------- Insurance (task #887, group 3)
IRDAI_FORMAT = "IRDAI's format for a listed insurer's quarterly results (its analytical ratios)"
LIFE, GENERAL = ("Life Insurance",), ("General Insurance",)
_IRDAI = "Every listed insurer must print it in its results filing (" + IRDAI_FORMAT + "); a blank here is FinLit's, never the insurer's."

INSURANCE = Industry(
    key="insurance", name="Insurance",
    levels=(("industry", "Insurance"), ("basic_industry", "Life Insurance"), ("basic_industry", "General Insurance")),
    note=("Life and general insurers print different ratios in " + IRDAI_FORMAT + "; each KPI says which kind of insurer it is for, and an "
          "insurance distributor (a broker or an aggregator) files none of them."),
    kpis=(
        Kpi("solvency", "Solvency ratio", "Available solvency margin as a multiple of the required margin, at the end of the quarter.", "x",
            (RESULTS, DECK), "The insurer's capital cushion against its obligations; IRDAI's minimum is 1.5 times.", _IRDAI,
            sources=("solvency",), required=True, applies=LIFE + GENERAL),
        Kpi("expense_ratio", "Expense of management ratio", "Operating expenses and commission as a % of premium, as IRDAI defines it for the "
            "insurer's kind.", "%", (RESULTS,), "What it costs the insurer to run its business, against the premium it writes.", _IRDAI,
            sources=("expense_ratio",), required=True, applies=LIFE + GENERAL),
        Kpi("persistency_13m", "13th month persistency", "Share of premium (regular and limited pay, individual) still being paid in the 13th "
            "month after the policy was sold, premium basis.", "%", (RESULTS, DECK),
            "How many policies customers keep paying for after the first year.", _IRDAI, sources=("persistency_13m",), required=True,
            applies=LIFE),
        Kpi("persistency_61m", "61st month persistency", "Share of premium still being paid in the 61st month after the policy was sold, premium "
            "basis.", "%", (RESULTS, DECK), "How many policies customers keep paying for after five years.", _IRDAI,
            sources=("persistency_61m",), required=True, applies=LIFE),
        Kpi("conservation", "Conservation ratio", "Renewal premium of the period as a % of the first-year and renewal premium of the year "
            "before.", "%", (RESULTS,), "How much of last year's premium keeps coming back.", _IRDAI, sources=("conservation",),
            required=True, applies=LIFE),
        Kpi("combined_ratio", "Combined ratio", "Claims plus expenses and commission as a % of premium earned.", "%", (RESULTS, DECK),
            "Above 100% the insurance business itself paid out more than it earned in premium, before investment income.", _IRDAI,
            sources=("combined_ratio",), required=True, applies=GENERAL),
        Kpi("net_retention", "Net retention ratio", "Net written premium as a % of gross direct premium.", "%", (RESULTS,),
            "How much of the risk the insurer keeps rather than passing to reinsurers.", _IRDAI, sources=("net_retention",), required=True,
            applies=GENERAL),
        Kpi("net_commission", "Net commission ratio", "Commission paid, net of commission received from reinsurers, as a % of net written "
            "premium.", "%", (RESULTS,), "What the insurer pays its distributors, against the premium it keeps.", _IRDAI,
            sources=("net_commission",), required=True, applies=GENERAL),
        Kpi("ronw", "Return on net worth", "Profit as a % of average net worth; the filing says whether the quarter's figure is annualised.",
            "%", (RESULTS, DECK), "Profit earned on the shareholders' money in the insurer.", _IRDAI, sources=("ronw",), required=True,
            applies=GENERAL),
    ),
)

# ---------------------------------------------------------------------------------------------------- NBFC and housing finance (task #887, group 4)
REG52 = "the ratios SEBI's listing rules (Regulation 52(4)) make a company with listed debt print with its results"
LENDERS = ("Non Banking Financial Company (NBFC)", "Housing Finance Company", "Microfinance Institutions", "Financial Institution")
_R52 = ("Printed with the results by every lender with listed debt (" + REG52 + "); a lender with no listed debt may print it only in its "
        "presentation, and a blank says which.")

FINANCE = Industry(
    key="nbfc", name="Finance (NBFC and housing finance)",
    levels=(("industry", "Finance"), ("basic_industry", "Non Banking Financial Company (NBFC)"), ("basic_industry", "Housing Finance Company"),
            ("basic_industry", "Microfinance Institutions")),
    note=("Lenders outside banking print their asset quality and capital with their results as " + REG52 + "; holding and investment companies "
          "in the same NSE industry lend little, so these KPIs do not apply to them."),
    kpis=(
        Kpi("gnpa", "Gross Stage 3 (gross NPA)", "Gross Stage 3 (non-performing) loans as a % of gross loans, at the end of the quarter.", "%",
            (RESULTS, DECK), "The share of the loan book overdue for more than 90 days, before provisions.", _R52, sources=("gnpa",),
            applies=LENDERS),
        Kpi("nnpa", "Net Stage 3 (net NPA)", "Net Stage 3 loans (after provisions) as a % of net loans, at the end of the quarter.", "%",
            (RESULTS, DECK), "Bad loans still on the books after the provisions set aside for them.", _R52, sources=("nnpa",), applies=LENDERS),
        Kpi("car", "Capital adequacy ratio (CRAR)", "Capital as a % of risk-weighted assets, at the end of the quarter, as RBI defines it for the "
            "lender.", "%", (RESULTS, DECK), "The lender's capital cushion; RBI sets the minimum for each kind of lender.", _R52,
            sources=("car",), applies=LENDERS),
        Kpi("pcr", "Provision coverage ratio", "Provisions on Stage 3 loans as a % of gross Stage 3 loans, at the end of the quarter.", "%",
            (RESULTS, DECK), "How much of the bad loans is already covered by provisions.", _R52, sources=("pcr",), applies=LENDERS,
            comparable=False),
        Kpi("lcr", "Liquidity coverage ratio", "High-quality liquid assets as a % of the net cash outflow of the next 30 days of stress.", "%",
            (RESULTS, DECK), "Whether the lender holds enough cash and liquid securities for a month of stress; RBI sets the minimum.", _R52,
            sources=("lcr",), applies=LENDERS),
        Kpi("debt_equity", "Debt to equity", "Borrowings as a multiple of net worth, at the end of the quarter.", "x", (RESULTS,),
            "How much of the lending is funded by borrowing rather than the shareholders' money.", _R52, sources=("debt_equity",),
            applies=LENDERS),
    ),
)

INDUSTRIES: Tuple[Industry, ...] = (BANKS, IT, PHARMA, CEMENT, AUTOS, INSURANCE, FINANCE)

# the order of the industries still to come (UPGRADE-PLAN.md L1a); each joins INDUSTRIES with its own pull request and measured coverage
PLANNED = ("Power", "Telecommunication", "Metals & Mining", "Fast Moving Consumer Goods", "Chemicals", "Realty", "Capital Goods",
           "Airlines", "Hotels", "Retail")


def slug(name: str) -> str:
    """ "Private Sector Bank" -> "private-sector-bank". Pure."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def find(name_or_slug: str) -> Optional[Tuple[Industry, str, str]]:
    """The registry industry, the NSE level and the NSE name a report or page asks for, by name or slug ("Banks", "private-sector-bank",
    "banks"). None when the registry does not cover it yet. Pure."""
    want = slug(name_or_slug)
    for ind in INDUSTRIES:
        if want == ind.key:
            return ind, ind.levels[0][0], ind.levels[0][1]
        for level, nse in ind.levels:
            if want == slug(nse):
                return ind, level, nse
    return None


def for_classification(industry: Optional[str], basic_industry: Optional[str]) -> Optional[Industry]:
    """The registry industry a company belongs to, from its NSE industry or basic industry. Pure."""
    for ind in INDUSTRIES:
        for level, nse in ind.levels:
            if (level == "industry" and industry == nse) or (level == "basic_industry" and basic_industry == nse):
                return ind
    return None


def public(ind: Industry) -> Dict[str, object]:
    """The registry entry as the API and the fact file give it."""
    return {"key": ind.key, "name": ind.name, "levels": [{"level": lv, "name": n, "slug": slug(n)} for lv, n in ind.levels], "note": ind.note,
            "kpis": [{"id": k.id, "name": k.name, "definition": k.definition, "unit": k.unit, "filedIn": list(k.filed), "howRead": k.read,
                      "whenNotFiled": k.not_filed, "requiredByFormat": k.required, "appliesTo": list(k.applies),
                      "comparableAcrossCompanies": k.comparable} for k in ind.kpis]}


def every() -> List[Dict[str, object]]:
    return [public(i) for i in INDUSTRIES]
