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
                                   # past, never ranked and never charted against another company's; a table may still show it side by side
                                   # for companies the member names, each with its own definition and basis (B3's card, 23 Dec)
                                   # (the coordinator, 21 Dec; with data-even's #1954 bases)
    segment: Tuple[str, str] = ()  # (segment kind, pattern): also kept from the Reg 33 segment table the company-mix job reads (#889,
                                   # company_segment_values), as that segment's share; the pattern must match the whole printed segment name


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
# marked comparable=False: read against the company's own past, never ranked and never charted across companies (charts.kpi_pick, the
# report writer); a card may show it side by side for companies the member names, each with its own definition and basis, never ranked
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
        # the coordinator, 23 Dec 2026 (M6-11): TCS and Infosys report their Reg 33 segments by industry vertical, so the BFSI share is the
        # segment's share in the results filing's segment table (company-mix, #889); each company names and bounds its vertical itself
        Kpi("vertical_bfsi", "Revenue share: BFSI", "Share of revenue from banking, financial services and insurance clients, as the segment the "
            "company reports them in (its share of the segments' total).", "%", (RESULTS, DECK),
            "How much of the revenue comes from banks, insurers and other financial firms; each company draws the vertical its own way.",
            "Read from the results filing's segment table only when the company's reportable segments are its industry verticals (as TCS and "
            "Infosys report them), else from the investor presentation's revenue-by-vertical block (kpireg/deck_results.py); a company that "
            "prints neither has no figure.",
            sources=("vertical_bfsi",), comparable=False,
            segment=("business", r"(?:banking,? financial services,? (?:and|&) insurance|bfsi|financial services(?: (?:and|&) insurance)?)"
                                 r"(?: \(bfsi\))?")),
        # A13 (24 Dec 2026, the coordinator: L1a, the Banks pattern): worked out from the results filing's lines, the same formula for every company
        Kpi("employee_cost_pct", "Employee cost, % of revenue", "Worked out by FinLit from the results filing's own lines "
            "(kpireg/results_derived.py): 100 x employee benefits expense / revenue from operations.", "%",
            (RESULTS,), "How much of the revenue goes to the people who deliver the work.",
            "Only when the results filing prints both lines (RESULTS-READER's reader, tied to the filing's totals); a line not printed leaves "
            "no figure, never a guess. A figure the company prints itself for the quarter is shown first.",
            sources=("employee_cost_pct",)),
    ),
)

# A13 (24 Dec 2026, the coordinator: L1a, the Banks pattern, second batch): the EBITDA margin worked out from the results filing's own lines,
# the same formula for every company (kpireg/results_derived.py); in capital goods, construction, cement, steel and non-ferrous metals
EBITDA_MARGIN = Kpi("ebitda_margin", "EBITDA margin", "Worked out by FinLit from the results filing's own lines (kpireg/results_derived.py): "
                    "100 x (revenue from operations - total expenses + finance costs + depreciation and amortisation) / revenue from operations.",
                    "%", (RESULTS,), "What the business earns from operations before interest, depreciation and other income, as a % of revenue.",
                    "Only when the results filing prints every line of the formula (RESULTS-READER's reader, tied to the filing's totals): a line "
                    "printed as zero counts as zero, a line not printed (finance costs or depreciation included) leaves no figure, never a guess. "
                    "A figure the company prints itself for the quarter is shown first.",
                    sources=("ebitda_margin",))

# A13 (24 Dec 2026, the third batch): pharma's gross margin, worked out from the results filing's own lines, the same formula for every company
PHARMA_GROSS_MARGIN = Kpi("gross_margin", "Gross margin", "Worked out by FinLit from the results filing's own lines (kpireg/results_derived.py): "
                          "100 x (revenue from operations - (cost of materials consumed + purchases of stock-in-trade + changes in inventories)) / "
                          "revenue from operations.", "%", (RESULTS,), "What is left of revenue after the cost of materials and bought-in goods.",
                          "Only when the results filing prints every line of the formula (RESULTS-READER's reader, tied to the filing's totals): a "
                          "line printed as zero counts as zero, a line not printed leaves no figure, never a guess.", sources=("gross_margin",))

PHARMA = Industry(
    key="pharma", name="Pharmaceuticals & Biotechnology",
    levels=(("industry", "Pharmaceuticals & Biotechnology"), ("basic_industry", "Pharmaceuticals"), ("basic_industry", "Biotechnology")),
    note=("Pharma companies print their market split and research figures in the presentation; the US filings (ANDAs) are counted by the "
          "company, cumulatively or in the period, as it says."),
    kpis=(
        Kpi("us_revenue", "US revenue", "Revenue from the US formulations in the quarter: the US alone, never North America; the label's own "
            "words are kept as the basis.", "cr", (DECK, CALL),
            "The size of the US generics business.", _OWN + " A company with no US business has none.", sources=("us_revenue",), comparable=False),
        Kpi("na_revenue", "North America revenue", "Revenue from North America (the US with Canada, and any other country the company counts "
            "in it) in the quarter, as the company prints it; never compared with another company's US revenue.", "cr", (DECK, CALL),
            "The size of the North American business.", _OWN + " A company that prints only a US figure has none here.",
            sources=("na_revenue",), comparable=False),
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
        PHARMA_GROSS_MARGIN,
        EBITDA_MARGIN,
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
        # the coordinator, 23 Dec 2026 (M6-04): as the company prints it, or its realisation less its EBITDA per tonne when both are printed in
        # one document for one quarter on one basis (service.derive_cost), said so; never ranked across companies (tonnes with or without
        # clinker, freight in or out, grey cement or the whole group)
        Kpi("cost_per_tonne", "Cost per tonne", "Total operating cost per tonne sold, as the company prints it; otherwise its realisation per "
            "tonne less its EBITDA per tonne, both printed in the same document for the same quarter.", "rs_t", (DECK, CALL),
            "What making and selling each tonne cost; companies differ on what is in it (freight, other operating income).",
            _OWN + " When the company prints neither its cost per tonne nor both its realisation and EBITDA per tonne, there is no figure.",
            sources=("cost_per_tonne",), comparable=False),
        EBITDA_MARGIN,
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
            "The average price per vehicle; it moves with the mix of models.", _OWN, sources=("asp",), comparable=False),
        Kpi("ev_share", "Electric vehicles, share of volume", "Electric vehicles as a % of vehicles sold.", "%", (DECK, CALL),
            "How much of the volume is electric.", _OWN, sources=("ev_share",), comparable=False),
        # A13 (24 Dec 2026, the coordinator: L1a, the Banks pattern): worked out from the results filing's lines, the same formula for every company
        Kpi("material_cost_pct", "Material cost, % of revenue", "Worked out by FinLit from the results filing's own lines (kpireg/results_derived.py): "
            "100 x (cost of materials consumed + purchases of stock-in-trade + changes in inventories) / revenue from operations.", "%",
            (RESULTS,), "How much of the revenue goes on materials and bought-in goods; it moves with commodity prices and the mix.",
            "Only when the results filing prints every line of the formula (RESULTS-READER's reader, tied to the filing's totals): a line printed "
            "as zero counts as zero, a line not printed leaves no figure, never a guess. A figure the company prints itself for the quarter is "
            "shown first.",
            sources=("material_cost_pct",)),
    ),
)

# ---------------------------------------------------------------------------------------------------- Insurance (task #887, group 3)
IRDAI_FORMAT = "IRDAI's format for a listed insurer's quarterly results (its analytical ratios)"
LIFE, GENERAL = ("Life Insurance",), ("General Insurance",)
_LIFE_NB = ("Not in IRDAI's results format: a life insurer prints its new business (APE, VNB and the VNB margin), if at all, in its investor "
            "presentation or call; general insurers have no such figures.")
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
        # the run 6 gap S3 (the coordinator, 23 Dec 2026): a life insurer's new business, printed in its presentation (kpireg/life_deck.py)
        Kpi("ape", "Annualised premium equivalent (APE)", "New business premium in the quarter: regular premium plus a tenth of single premium.",
            "cr", (DECK, CALL), "How much new business the life insurer wrote, single and regular premium put on one footing.", _LIFE_NB,
            sources=("ape",), applies=LIFE),
        Kpi("vnb", "Value of new business (VNB)", "The present value of the profit the insurer expects from the quarter's new policies, on its "
            "own embedded-value assumptions.", "cr", (DECK, CALL), "What the quarter's new business is worth to the shareholders.", _LIFE_NB,
            sources=("vnb",), applies=LIFE, comparable=False),
        Kpi("vnb_margin", "VNB margin", "Value of new business as a % of APE, on the insurer's own embedded-value assumptions.", "%", (DECK, CALL),
            "How profitable each rupee of new business is; it depends on the product mix and on each insurer's assumptions.", _LIFE_NB,
            sources=("vnb_margin",), applies=LIFE, comparable=False),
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

_STAGES = ("Not in the results format: a lender under Ind AS prints its loans by stage and its expected credit loss, if at all, in its "
           "investor presentation; lenders that do not report under Ind AS have no stages.")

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
        # the run 6 gap S10 (the coordinator, 23 Dec 2026): the Ind AS staging a lender prints in its presentation (kpireg/nbfc_deck.py)
        Kpi("stage1_pct", "Stage 1 loans", "Stage 1 (performing) loans as a % of gross loans (or of AUM, as the lender prints it), at the end "
            "of the quarter.", "%", (DECK, CALL), "The share of the loan book with no significant rise in credit risk.", _STAGES,
            sources=("stage1_pct",), applies=LENDERS),
        Kpi("stage2_pct", "Stage 2 loans", "Stage 2 loans (a significant rise in credit risk, not yet impaired) as a % of gross loans (or of "
            "AUM, as the lender prints it), at the end of the quarter.", "%", (DECK, CALL),
            "The loans the lender watches most closely: they may slip into Stage 3.", _STAGES, sources=("stage2_pct",), applies=LENDERS),
        Kpi("ecl_pct", "Expected credit loss", "The total expected credit loss (ECL) provision held against all stages, as a % of gross loans "
            "or AUM, as the lender prints it, at the end of the quarter.", "%", (DECK, CALL),
            "How much of the book the lender has set aside for losses it expects; each lender states its own base.", _STAGES,
            sources=("ecl_pct",), applies=LENDERS, comparable=False),
        Kpi("debt_equity", "Debt to equity", "Borrowings as a multiple of net worth, at the end of the quarter.", "x", (RESULTS,),
            "How much of the lending is funded by borrowing rather than the shareholders' money.", _R52, sources=("debt_equity",),
            applies=LENDERS),
    ),
)

# ---------------------------------------------------------------------------------------------------- the other ten (task #887, group 5)
# No regulator's format holds these: each company prints its operating figures in its presentation, press release or call, on its own
# definitions. A KPI the company defines for itself (a per-unit figure on its own mix, a growth or share on its own base, a ratio on its own
# capacity or portfolio) is comparable=False: read against the company's own past, never ranked or charted across companies (the coordinator,
# 22 Dec 2026, as A14 did for IT, Pharma and Cement). The ids are the measure keys of ask/kpis.py (read by task #805's local rules first, the capped model only as the fallback).


def _k(id_: str, name: str, definition: str, unit: str, read: str, extra: str = "", filed: Tuple[str, ...] = (DECK, CALL),
       comparable: bool = True, applies: Tuple[str, ...] = ()) -> Kpi:
    return Kpi(id_, name, definition, unit, filed, read, _OWN + (" " + extra if extra else ""), sources=(id_,), comparable=comparable,
               applies=applies)


POWER = Industry(
    key="power", name="Power", note="Power companies print capacity, generation and plant load factor in the presentation; each says which plants it counts.",
    levels=(("industry", "Power"), ("basic_industry", "Power Generation"), ("basic_industry", "Integrated Power Utilities"),
            ("basic_industry", "Power - Transmission"), ("basic_industry", "Power Distribution"), ("basic_industry", "Power Trading")),
    kpis=(_k("capacity_mw", "Installed capacity", "Generation capacity installed at the end of the quarter, MW.", "mw", "How much power the plants can make.",
             "A transmission, distribution or trading company owns little or no generation."),
          _k("plf", "Plant load factor", "Power generated as a % of what the plants could make running all the time.", "%",
             "How hard the plants ran; thermal and renewable plants are read apart.", "A company without thermal plants often prints none."),
          _k("generation_mu", "Electricity generated", "Electricity generated in the quarter, million units (MU).", "mu", "The power actually produced.",
             "A company without generation has none."),
          _k("renewable_share", "Renewable share of capacity", "Solar, wind and hydro capacity as a % of total capacity.", "%",
             "How much of the capacity is renewable."),
          EBITDA_MARGIN),
)
TELECOM = Industry(
    key="telecom", name="Telecom - Services", note="Telecom companies print customers and revenue per user in the quarterly fact sheet; tower companies print towers.",
    levels=(("industry", "Telecom - Services"), ("basic_industry", "Telecom - Cellular & Fixed line services"), ("basic_industry", "Telecom - Infrastructure")),
    kpis=(_k("subscribers", "Subscribers", "Customers at the end of the quarter.", "count", "The size of the customer base.", "A tower company has none."),
          _k("arpu", "ARPU", "Average revenue per user per month, in rupees.", "rs", "What each customer pays a month on average.", "A tower company has none.", comparable=False),
          _k("churn", "Monthly churn", "Customers leaving in a month, as a % of customers.", "%", "How many customers leave.", "Several operators do not print it.", comparable=False),
          _k("towers", "Towers", "Towers (sites) at the end of the quarter.", "count",
             "The size of a tower company's network.", "Only tower companies print it."),
          EBITDA_MARGIN),
)
STEEL = Industry(
    key="steel", name="Ferrous Metals", note="Steel makers print production, sales and EBITDA per tonne in the quarterly presentation or production update.",
    levels=(("industry", "Ferrous Metals"), ("basic_industry", "Iron & Steel")),
    kpis=(_k("steel_sales", "Steel sales volume", "Steel sold in the quarter, million tonnes.", "mt", "How much steel the company sold."),
          _k("steel_production", "Crude steel production", "Crude steel produced in the quarter, million tonnes.", "mt", "How much steel the plants made."),
          _k("steel_ebitda_t", "EBITDA per tonne", "Operating profit (EBITDA) per tonne of steel sold.", "rs_t", "Profit on each tonne sold.", comparable=False),
          _k("steel_capacity", "Steel capacity", "Installed crude steel capacity, million tonnes a year.", "mtpa",
             "How much steel the plants can make in a year."),
          EBITDA_MARGIN),
)
NONFERROUS = Industry(
    key="nonferrous", name="Non - Ferrous Metals", note="Aluminium, copper and zinc producers print production and sales volumes in the quarterly presentation.",
    levels=(("industry", "Non - Ferrous Metals"), ("basic_industry", "Aluminium"), ("basic_industry", "Copper"), ("basic_industry", "Zinc")),
    kpis=(_k("metal_production", "Metal production", "Metal produced in the quarter, thousand tonnes.", "kt", "How much metal the plants made."),
          _k("metal_sales", "Metal sales volume", "Metal sold in the quarter, thousand tonnes.", "kt", "How much metal the company sold."),
          _k("nf_ebitda_t", "EBITDA per tonne", "Operating profit (EBITDA) per tonne of metal sold.", "rs_t", "Profit on each tonne sold.",
             "Few producers print it.", comparable=False),
          EBITDA_MARGIN),
)
FMCG = Industry(
    key="fmcg", name="Fast Moving Consumer Goods", note="Consumer goods companies print volume growth and margins in the presentation or the call, each on its own basis.",
    levels=(("sector", "Fast Moving Consumer Goods"), ("industry", "Diversified FMCG"), ("industry", "Personal Products"), ("industry", "Food Products"),
            ("industry", "Household Products"), ("industry", "Beverages")),
    kpis=(_k("volume_growth", "Underlying volume growth", "Growth in the quantity sold over the same quarter a year ago, as the company prints it.", "%",
             "Growth from selling more, not from prices.", "Many companies say it only in words.", comparable=False),
          _k("gross_margin", "Gross margin", "Revenue less the cost of materials, as a % of revenue, as the company prints it; where it does "
             "not, worked out from the results filing: 100 x (revenue from operations - (cost of materials consumed + purchases of "
             "stock-in-trade + changes in inventories)) / revenue from operations.", "%", "What is left after the cost of materials.",
             "A line printed as zero counts as zero; a line not printed leaves no figure, never a guess. A figure the company prints itself "
             "for the quarter is shown first.", filed=(RESULTS, DECK, CALL), comparable=False),
          _k("ad_spend_pct", "Advertising and promotion, % of revenue", "Advertising and promotion spend as a % of revenue.", "%",
             "How much the company spends on its brands.", comparable=False)),
)
CHEMICALS = Industry(
    key="chemicals", name="Chemicals & Petrochemicals", note="Chemical makers print plant utilisation and export share in the presentation, when they print them.",
    levels=(("industry", "Chemicals & Petrochemicals"), ("basic_industry", "Specialty Chemicals"), ("basic_industry", "Commodity Chemicals")),
    kpis=(_k("capacity_utilisation", "Capacity utilisation", "Production as a % of the plants' capacity.", "%", "How full the plants ran.", comparable=False),
          _k("export_share", "Export share of revenue", "Exports as a % of revenue.", "%", "How much of the business is sold abroad.")),
)
REALTY = Industry(
    key="realty", name="Realty", note="Developers print bookings, collections and area sold in the quarterly presentation or business update.",
    levels=(("industry", "Realty"), ("basic_industry", "Residential, Commercial Projects")),
    kpis=(_k("presales", "Pre-sales (bookings)", "Value of homes and offices booked by customers in the quarter.", "cr", "New sales signed in the quarter.",
             "A REIT or a services company has none."),
          _k("collections", "Collections", "Money collected from customers in the quarter.", "cr", "Cash coming in from earlier and new sales."),
          _k("area_sold", "Area sold", "Area booked by customers in the quarter, million square feet.", "msf", "The size of what was sold.")),
)
CAPGOODS = Industry(
    key="capgoods", name="Capital Goods", note="Engineering and equipment makers print orders in hand and new orders in the presentation or the press release.",
    levels=(("sector", "Capital Goods"), ("industry", "Electrical Equipment"), ("industry", "Industrial Manufacturing"),
            ("industry", "Industrial Products"), ("industry", "Aerospace & Defense")),
    kpis=(_k("order_book", "Order book", "Orders in hand at the end of the quarter.", "cr", "Work already won and still to be delivered.",
             "A company selling from stock has none."),
          _k("order_inflow", "Order inflow", "New orders received in the quarter.", "cr", "New work won in the quarter."),
          _k("book_to_bill", "Book-to-bill", "Order book as a multiple of the last twelve months' revenue, as printed.", "x",
             "How many years of revenue the orders in hand cover.", comparable=False),
          EBITDA_MARGIN),
)
AIRLINES = Industry(
    key="airlines", name="Airline", note="Airlines print passengers, load factor and fleet in the quarterly presentation.",
    levels=(("basic_industry", "Airline"),),
    kpis=(_k("passengers", "Passengers flown", "Passengers carried in the quarter.", "count", "How many people flew."),
          _k("load_factor", "Load factor", "Seats filled as a % of seats flown.", "%", "How full the flights were."),
          _k("fleet", "Fleet", "Aircraft in the fleet at the end of the quarter.", "count", "The size of the airline.")),
)
HOTELS = Industry(
    key="hotels", name="Hotels & Resorts", note="Hotel companies print occupancy, room rates and RevPAR in the quarterly presentation, for the hotels they count.",
    levels=(("basic_industry", "Hotels & Resorts"),),
    kpis=(_k("occupancy", "Occupancy", "Rooms sold as a % of rooms available.", "%", "How full the hotels were.", comparable=False),
          _k("arr", "Average room rate", "Average price of a room sold, in rupees.", "rs", "The price per room night.", comparable=False),
          _k("revpar", "RevPAR", "Room revenue per available room, in rupees.", "rs", "Occupancy and price together.", comparable=False),
          _k("rooms", "Rooms", "Rooms operated (owned, leased and managed) at the end of the quarter.", "count", "The size of the hotel portfolio.")),
)
RETAIL = Industry(
    key="retail", name="Retailing", note="Retailers print stores, area and like-for-like growth in the quarterly presentation or business update.",
    levels=(("industry", "Retailing"), ("basic_industry", "Speciality Retail"), ("basic_industry", "Diversified Retail")),
    kpis=(_k("stores", "Stores", "Stores at the end of the quarter.", "count", "The size of the store network.", "An online retailer has none."),
          _k("retail_area", "Retail area", "Retail area at the end of the quarter, million square feet.", "msf", "The size of the stores together.",
             "An online retailer has none."),
          _k("ssg", "Same-store sales growth", "Sales growth of stores open a year ago and now, over the same quarter a year ago.", "%",
             "Growth from existing stores, not new ones.", comparable=False)),
)

# ---------------------------------------------------------------------------------------------------- six more (A13, 23 Dec 2026)
# The coordinator, 23 Dec 2026 (UPGRADE-PLAN layer 1): the next NSE industries whose companies print quarterly operating figures in their
# presentation, each KPI limited to the basic industries that print it (a diagnostics lab has no beds, a lubricant maker no refinery).
_EP, _REF = ("Oil Exploration & Production",), ("Refineries & Marketing",)
_GAS_SELLERS = ("Gas Transmission/Marketing", "LPG/CNG/PNG/LN G Supplier", "Trading - Gas")    # NSE's own spelling of the city-gas class
OIL = Industry(
    key="oil", name="Oil", note="Oil producers print crude oil and gas production and the price realised in the quarterly presentation or press release.",
    levels=(("industry", "Oil"), ("basic_industry", "Oil Exploration & Production"), ("basic_industry", "Oil Equipment & Services"),
            ("basic_industry", "Offshore Support Solution Drilling"), ("basic_industry", "Oil Storage & Transportation")),
    kpis=(_k("crude_mt", "Crude oil production", "Crude oil (with condensate when printed together) produced in the quarter, million tonnes, with "
             "the share of joint ventures when the company counts it.", "mt", "How much oil the company produced.", applies=_EP),
          _k("gas_bcm", "Natural gas production", "Natural gas produced in the quarter, billion cubic metres.", "bcm", "How much gas the company "
             "produced.", applies=_EP),
          _k("oil_realisation", "Crude oil price realised", "The average price the company received for its crude oil in the quarter, US$ per "
             "barrel.", "usd_bbl", "What each barrel fetched; it follows world prices and the company's own crude grades and discounts.",
             comparable=False, applies=_EP)),
)
PETROLEUM = Industry(
    key="petroleum", name="Petroleum Products", note="Refiners print crude throughput, the refining margin and product sales in the quarterly presentation.",
    levels=(("industry", "Petroleum Products"), ("basic_industry", "Refineries & Marketing"), ("basic_industry", "Lubricants")),
    kpis=(_k("throughput_mt", "Crude throughput", "Crude oil processed by the company's refineries in the quarter, million tonnes.", "mt",
             "How much crude the refineries ran.", applies=_REF),
          _k("grm", "Gross refining margin", "The margin earned on each barrel of crude refined in the quarter, US$ per barrel, as the company "
             "computes it.", "usd_bbl", "What refining earned per barrel; each refiner computes it on its own crude and product slate.",
             comparable=False, applies=_REF),
          _k("sales_mt", "Product sales volume", "Petroleum products sold in the quarter, million tonnes.", "mt", "How much fuel the company sold.",
             applies=_REF)),
)
GAS = Industry(
    key="gas", name="Gas", note="Gas companies print transmission and sales volumes in the quarterly presentation, in million standard cubic metres a day.",
    levels=(("industry", "Gas"), ("basic_industry", "Gas Transmission/Marketing"), ("basic_industry", "LPG/CNG/PNG/LN G Supplier"),
            ("basic_industry", "Trading - Gas")),
    kpis=(_k("transmission_mmscmd", "Gas transmission volume", "Gas carried through the company's pipelines, million standard cubic metres a day, "
             "averaged over the quarter.", "mmscmd", "How much gas the pipelines carried.", "Only pipeline owners print it.",
             applies=("Gas Transmission/Marketing",)),
          _k("gas_sales_mmscmd", "Gas sales volume", "Gas the company sold, million standard cubic metres a day, averaged over the quarter.",
             "mmscmd", "How much gas the company sold.", applies=_GAS_SELLERS)),
)
COAL = Industry(
    key="coal", name="Consumable Fuels", note="Coal miners print production and offtake in the quarterly presentation and their monthly production updates.",
    levels=(("industry", "Consumable Fuels"), ("basic_industry", "Coal")),
    kpis=(_k("coal_mt", "Coal production", "Coal produced in the quarter, million tonnes.", "mt", "How much coal the mines produced.",
             applies=("Coal",)),
          _k("coal_offtake_mt", "Coal offtake", "Coal dispatched to customers in the quarter, million tonnes.", "mt", "How much coal customers took.",
             applies=("Coal",))),
)
HOSPITALS = Industry(
    key="hospitals", name="Healthcare Services", note="Hospital chains print revenue per occupied bed, occupancy and beds in the quarterly presentation.",
    levels=(("industry", "Healthcare Services"), ("basic_industry", "Hospital"), ("basic_industry", "Healthcare Service Provider"),
            ("basic_industry", "Healthcare Research, Analytics & Technology")),
    kpis=(_k("arpob", "ARPOB", "Average revenue per occupied bed per day, in rupees, as the company computes it.", "rs",
             "What a bed earns a day on average; chains differ on whether outpatient revenue is in.", comparable=False, applies=("Hospital",)),
          _k("occupancy_beds", "Bed occupancy", "Occupied beds as a % of operational beds, averaged over the quarter.", "%",
             "How full the hospitals were; chains count operational or census beds.", comparable=False, applies=("Hospital",)),
          _k("beds", "Operational beds", "Operational beds at the end of the quarter.", "count", "The size of the hospital network.",
             applies=("Hospital",))),
)
TRANSPORT_INFRA = Industry(
    key="transport_infra", name="Transport Infrastructure",
    note="Port operators print cargo handled and airport operators passengers handled, in the quarterly presentation or monthly updates.",
    levels=(("industry", "Transport Infrastructure"), ("basic_industry", "Port & Port services"), ("basic_industry", "Airport & Airport services"),
            ("basic_industry", "Road Assets–Toll, Annuity, Hybrid- Annuity")),
    kpis=(_k("cargo_mt", "Cargo handled", "Cargo handled at the company's ports in the quarter, million tonnes.", "mt",
             "How much cargo moved through the ports.", applies=("Port & Port services",)),
          _k("airport_pax", "Airport passengers", "Passengers handled at the company's airports in the quarter.", "count",
             "How many passengers used the airports.", applies=("Airport & Airport services",))),
)

# ---------------------------------------------------------------------------------------------------- and six more (A13, 23 Dec 2026)
# Logistics, cinemas and restaurants are read at their NSE basic industry: their industries (Transport Services, Entertainment, Leisure
# Services) also hold the airlines and the hotels the registry already reads, and a company is read by one reader only (kpi_rule_reads is
# keyed by the document).
CONSTRUCTION = Industry(
    key="construction", name="Construction", note="Builders and engineering contractors print the order book and the quarter's order inflow in the presentation.",
    levels=(("industry", "Construction"), ("basic_industry", "Civil Construction")),
    kpis=(_k("order_book", "Order book", "Orders in hand at the end of the quarter, Rs crore.", "cr", "How much work is booked and not yet done."),
          _k("order_inflow", "Order inflow", "New orders won in the quarter, Rs crore.", "cr", "How much new work came in."),
          _k("book_to_bill", "Book-to-bill", "The order book as a multiple of the last twelve months' revenue, as the company prints it.", "x",
             "How many years of revenue the order book covers.", comparable=False),
          EBITDA_MARGIN),
)
_AMC, _BROKER, _DEPOSITORY = ("Asset Management Company",), ("Stockbroking & Allied",), ("Depositories, Clearing Houses and Other Intermediaries",)
CAPMARKETS = Industry(
    key="capmarkets", name="Capital Markets",
    note="Asset managers print their average assets under management, brokers their active clients and depositories their demat accounts.",
    levels=(("industry", "Capital Markets"), ("basic_industry", "Asset Management Company"), ("basic_industry", "Stockbroking & Allied"),
            ("basic_industry", "Depositories, Clearing Houses and Other Intermediaries"), ("basic_industry", "Exchange and Data Platform"),
            ("basic_industry", "Financial Products Distributor"), ("basic_industry", "Other Capital Market related Services")),
    kpis=(_k("amc_aum", "Assets under management", "An asset manager's quarterly average assets under management (QAAUM), Rs crore.", "cr",
             "How much money the asset manager runs.", applies=_AMC),
          _k("active_clients", "Active clients", "A broker's active clients at the end of the quarter, on the exchange's count when printed.", "count",
             "How many clients traded with the broker.", applies=_BROKER),
          _k("demat_accounts", "Demat accounts", "Demat accounts held with the depository at the end of the quarter.", "count",
             "How many investors hold shares in electronic form there.", applies=_DEPOSITORY)),
)
FERTILIZERS = Industry(
    key="fertilizers", name="Fertilizers & Agrochemicals", note="Fertiliser makers print the tonnes they sold and produced in the presentation.",
    levels=(("industry", "Fertilizers & Agrochemicals"), ("basic_industry", "Fertilizers"), ("basic_industry", "Pesticides & Agrochemicals")),
    kpis=(_k("fert_sales_mt", "Fertiliser sales volume", "Fertiliser sold in the quarter, million tonnes.", "mt", "How much fertiliser the company "
             "sold.", "A crop-protection company sells no fertiliser.", applies=("Fertilizers",)),
          _k("fert_production_mt", "Fertiliser production", "Fertiliser produced in the quarter, million tonnes.", "mt",
             "How much the plants made.", "A company that trades fertiliser makes none.", applies=("Fertilizers",))),
)
LOGISTICS = Industry(
    key="logistics", name="Logistics", note="Logistics companies print containers handled (TEUs) or shipments in the presentation.",
    levels=(("basic_industry", "Logistics Solution Provider"),),
    kpis=(_k("teu", "Container volume (TEUs)", "Containers handled in the quarter, in twenty-foot equivalent units.", "count",
             "How many containers the company moved.", "Only container carriers and terminals print it."),
          _k("shipments", "Shipments", "Shipments or parcels handled in the quarter.", "count", "How many shipments the company carried.",
             "Only express and parcel carriers print it.")),
)
CINEMAS = Industry(
    key="cinemas", name="Cinemas", note="Cinema chains print screens, footfalls, the average ticket price and spend per head in the presentation.",
    levels=(("basic_industry", "Film Production, Distribution & Exhibition"),),
    kpis=(_k("screens", "Screens", "Cinema screens at the end of the quarter.", "count", "The size of the cinema network.",
             "A film producer or distributor owns no screens."),
          _k("footfalls", "Footfalls", "Cinema admissions in the quarter.", "count", "How many people came to the cinemas."),
          _k("atp", "Average ticket price", "Box office revenue per admission, in rupees.", "rs", "What a ticket cost on average."),
          _k("sph", "Spend per head", "Food and beverage revenue per admission, in rupees.", "rs", "What each visitor spent on food and drink.")),
)
RESTAURANTS = Industry(
    key="restaurants", name="Restaurants", note="Restaurant chains print their store count and same-store sales growth in the presentation.",
    levels=(("basic_industry", "Restaurants"),),
    kpis=(_k("stores", "Stores", "Restaurants at the end of the quarter.", "count", "The size of the restaurant network."),
          _k("ssg", "Same-store sales growth", "Sales growth of restaurants open a year or more, over a year ago, as the company defines it.", "%",
             "Growth from existing restaurants, without new openings.", comparable=False)),
)

MINERALS = Industry(
    key="minerals", name="Minerals & Mining", note="Miners print ore production and sales in the quarterly presentation or their monthly production updates.",
    levels=(("industry", "Minerals & Mining"), ("basic_industry", "Industrial Minerals")),
    kpis=(_k("ore_production_mt", "Ore production", "Iron, manganese or other ore produced in the quarter, million tonnes.", "mt",
             "How much ore the mines produced."),
          _k("ore_sales_mt", "Ore sales", "Ore sold in the quarter, million tonnes.", "mt", "How much ore customers took.")),
)

# ---------------------------------------------------------------------------------------------------- and five more (A13, 23 Dec 2026)
# The NSE industries with no registry entry that print an operating figure. Shipping, paper and IT-enabled services are read at their NSE basic
# industry: their industries also hold the airline and the logistics companies (Transport Services), forest and jute products, and nothing
# printed alike; a company is read by one reader only (kpi_rule_reads is keyed by the document).
_JEWELLERY_FOOTWEAR, _PAINTS = ("Gems, Jewellery And Watches", "Footwear"), ("Paints",)
DURABLES = Industry(
    key="durables", name="Consumer Durables",
    note="Jewellers and footwear chains print their store count, and paint makers their volume growth, in the presentation.",
    levels=(("industry", "Consumer Durables"), ("basic_industry", "Paints"), ("basic_industry", "Gems, Jewellery And Watches"),
            ("basic_industry", "Footwear"), ("basic_industry", "Consumer Electronics"), ("basic_industry", "Household Appliances")),
    kpis=(_k("stores", "Stores", "Stores at the end of the quarter.", "count", "The size of the store network.",
             "Only jewellers and footwear chains that run their own stores print it.", applies=_JEWELLERY_FOOTWEAR),
          _k("volume_growth", "Volume growth", "Growth in volume sold over a year ago, as the company defines it (decorative paints, often).", "%",
             "Growth from selling more, not from price.", "Only paint makers print it.", comparable=False, applies=_PAINTS)),
)
SHIPPING = Industry(
    key="shipping", name="Shipping", note="Shipping companies print their fleet in the presentation.",
    levels=(("basic_industry", "Shipping"),),
    kpis=(_k("vessels", "Vessels in the fleet", "Vessels the company owns or operates at the end of the quarter, as it counts them.", "count",
             "The size of the fleet."),),
)
PAPER = Industry(
    key="paper", name="Paper & Paper Products", note="Paper makers print the tonnes they sold and produced in the presentation.",
    levels=(("basic_industry", "Paper & Paper Products"),),
    kpis=(_k("paper_sales_mt", "Paper sales volume", "Paper and board sold in the quarter, million tonnes.", "mt", "How much paper customers took."),
          _k("paper_production_mt", "Paper production", "Paper and board produced in the quarter, million tonnes.", "mt",
             "How much the mills made.")),
)
FINTECH = Industry(
    key="fintech", name="Financial Technology (Fintech)",
    note="Payment platforms print the value of payments processed (GMV) and their monthly transacting users in the presentation.",
    levels=(("industry", "Financial Technology (Fintech)"),),
    kpis=(_k("gmv", "Gross merchandise value", "Value of payments processed in the quarter, Rs crore, as the company defines it.", "cr",
             "How much money moved through the platform.", "Only payment platforms print it.", comparable=False),
          _k("mtu", "Monthly transacting users", "Users who made at least one payment in a month, averaged over the quarter as the company "
             "defines it.", "count", "How many people use the platform to pay.", "Only payment platforms print it.", comparable=False)),
)
ITES = Industry(
    key="ites", name="IT Enabled Services", note="Business process and knowledge services companies print their headcount in the presentation.",
    levels=(("basic_industry", "IT Enabled Services"),),
    kpis=(_k("headcount", "Employees", "Employees at the end of the quarter.", "count", "How many people the company employs."),),
)

INDUSTRIES: Tuple[Industry, ...] = (BANKS, IT, PHARMA, CEMENT, AUTOS, INSURANCE, FINANCE, POWER, TELECOM, STEEL, NONFERROUS, FMCG, CHEMICALS,
                                    REALTY, CAPGOODS, AIRLINES, HOTELS, RETAIL, OIL, PETROLEUM, GAS, COAL, HOSPITALS, TRANSPORT_INFRA,
                                    CONSTRUCTION, CAPMARKETS, FERTILIZERS, LOGISTICS, CINEMAS, RESTAURANTS, MINERALS,
                                    DURABLES, SHIPPING, PAPER, FINTECH, ITES)

# the order of the industries still to come (UPGRADE-PLAN.md L1a); each joins INDUSTRIES with its own pull request and measured coverage
PLANNED: Tuple[str, ...] = ()        # every industry of UPGRADE-PLAN.md L1a is in the registry


def slug(name: str) -> str:
    """ "Private Sector Bank" -> "private-sector-bank". Pure."""
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")


def find(name_or_slug: str) -> Optional[Tuple[Industry, str, str]]:
    """The registry industry, the NSE level and the NSE name a report or page asks for, by name or slug ("Banks", "private-sector-bank",
    "banks"). None when the registry does not cover it yet. Pure."""
    want = slug(name_or_slug)
    for ind in INDUSTRIES:
        if want in (ind.key, slug(ind.key)):              # "transport_infra" and "transport-infra" alike
            return ind, ind.levels[0][0], ind.levels[0][1]
        for level, nse in ind.levels:
            if want == slug(nse):
                return ind, level, nse
    return None


def for_classification(industry: Optional[str], basic_industry: Optional[str], sector: Optional[str] = None) -> Optional[Industry]:
    """The registry industry a company belongs to, from its NSE basic industry first, then its industry, then its sector. Pure."""
    for level, value in (("basic_industry", basic_industry), ("industry", industry), ("sector", sector)):
        for ind in INDUSTRIES:
            if value and (level, value) in ind.levels:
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
