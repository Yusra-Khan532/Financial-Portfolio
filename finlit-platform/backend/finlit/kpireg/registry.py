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
            "NIM is not in " + BANK_FORMAT + "; banks print it in the investor presentation, each on its own base.", sources=("nim",)),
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
            sources=("pcr",)),
        Kpi("credit_cost", "Credit cost", "Provisions for loan losses in the period as a % of average advances, annualised.", "%", (DECK, CALL),
            "What bad loans cost the bank in the period, against the size of its loan book.",
            "Credit cost is not in " + BANK_FORMAT + "; banks that print it do so in the presentation or the call, each on its own base, and "
            "FinLit does not work it out for a bank that does not.", sources=("credit_cost",)),
        Kpi("crar", "Capital adequacy ratio (CRAR)", "Total capital as a % of risk-weighted assets under Basel III, at the end of the quarter.", "%",
            (RESULTS, DECK), "The bank's capital cushion against its risk-weighted loans and investments; RBI sets the minimum.",
            "Every listed bank must print it in its results filing (" + BANK_FORMAT + "); a blank here is FinLit's, never the bank's.",
            sources=("car", "crar"), required=True),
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

INDUSTRIES: Tuple[Industry, ...] = (BANKS,)

# the order of the industries still to come (UPGRADE-PLAN.md L1a); each joins INDUSTRIES with its own pull request and measured coverage
PLANNED = ("IT - Software", "Pharmaceuticals & Biotechnology", "Cement & Cement Products", "Automobiles", "Insurance", "Finance (NBFC and housing "
           "finance)", "Power", "Telecommunication", "Metals & Mining", "Fast Moving Consumer Goods", "Chemicals", "Realty", "Capital Goods",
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
                      "whenNotFiled": k.not_filed, "requiredByFormat": k.required} for k in ind.kpis]}


def every() -> List[Dict[str, object]]:
    return [public(i) for i in INDUSTRIES]
