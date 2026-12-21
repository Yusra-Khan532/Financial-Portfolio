"""The catalog of official alternate data series (task #826, A9). Each series is a monthly figure from one family (source); `industries` are the
Learn documents it describes (doc ids of finlit/learn/tree.py); an empty tuple means the whole economy."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

AUTOS = "A-I-automobile-and-auto-components--automobiles"
AUTO_COMP = "A-I-automobile-and-auto-components--auto-components"
CARS = "A-B-automobile-and-auto-components--automobiles--passenger-cars-utility-vehicles"
TWO_THREE = "A-B-automobile-and-auto-components--automobiles--2-3-wheelers"
DEALERS = "A-B-automobile-and-auto-components--automobiles--auto-dealer"
CV_IND = "A-I-capital-goods--agricultural-commercial-construction-vehicles"
TRACTORS = "A-B-capital-goods--agricultural-commercial-construction-vehicles--tractors"
CVS = "A-B-capital-goods--agricultural-commercial-construction-vehicles--commercial-vehicles"
CE = "A-B-capital-goods--agricultural-commercial-construction-vehicles--construction-vehicles"
BANKS = "A-I-financial-services--banks"
FINTECH = "A-I-financial-services--financial-technology"
AMC = "A-B-financial-services--capital-markets--asset-management-company"
CAP_MKTS = "A-I-financial-services--capital-markets"
# task #894: power (CEA). Doc ids of finlit/learn/tree.py, ranked in docs/learn-deep/A3-RANKING.md: the Utilities macro sector (34), the Power
# industry (35) and sector (36), the Power Generation (63) and Integrated Power Utilities (80) sub-industries.
UTILITIES = "A-M-utilities"
POWER_SEC = "A-S-power"
POWER = "A-I-power--power"
POWER_GEN = "A-B-power--power--power-generation"
POWER_INT = "A-B-power--power--integrated-power-utilities"
# The all India totals describe the whole power industry (every power sub-industry gets them through its parent: generation, transmission,
# distribution, trading); the breakdowns by fuel and by owner describe the generators.
POWER_ALL = (UTILITIES, POWER_SEC, POWER)
POWER_GENS = (UTILITIES, POWER_SEC, POWER, POWER_GEN, POWER_INT)
_GEN = "CEA's monthly generation report (thermal, nuclear and large hydro stations above 25 MW, and imports from Bhutan; other renewables excluded)"


@dataclass(frozen=True)
class Series:
    key: str
    label: str
    unit: str
    family: str
    industries: Tuple[str, ...]
    what: str


SERIES: Tuple[Series, ...] = (
    Series("gst_gross", "GST collections, gross", "Rs crore", "gst", (), "Gross GST revenue of the month: domestic plus imports (CGST, SGST, IGST)"),
    Series("gst_gross_domestic", "GST collections, gross domestic", "Rs crore", "gst", (), "Gross GST revenue from domestic transactions"),
    Series("gst_gross_imports", "GST collections, gross on imports", "Rs crore", "gst", (), "IGST collected on imports"),
    Series("gst_refunds", "GST refunds", "Rs crore", "gst", (), "Domestic refunds plus IGST refunds on exports"),
    Series("gst_net", "GST collections, net", "Rs crore", "gst", (), "Gross GST revenue less refunds"),
    Series("veh_total", "Vehicle registrations, all", "units", "vehicles", (AUTOS, AUTO_COMP, CV_IND), "Vehicles registered in the month (retail), all categories"),
    Series("veh_2w", "Vehicle registrations, two-wheelers", "units", "vehicles", (AUTOS, TWO_THREE), "Two-wheelers registered in the month"),
    Series("veh_3w", "Vehicle registrations, three-wheelers", "units", "vehicles", (AUTOS, TWO_THREE), "Three-wheelers registered in the month"),
    Series("veh_pv", "Vehicle registrations, passenger vehicles", "units", "vehicles", (AUTOS, CARS), "Passenger vehicles registered in the month"),
    Series("veh_cv", "Vehicle registrations, commercial vehicles", "units", "vehicles", (CV_IND, CVS), "Commercial vehicles registered in the month"),
    Series("veh_tractor", "Vehicle registrations, tractors", "units", "vehicles", (CV_IND, TRACTORS), "Tractors registered in the month"),
    Series("veh_ce", "Vehicle registrations, construction equipment", "units", "vehicles", (CV_IND, CE), "Wheeled construction equipment registered in the month"),
    Series("mf_net_flow", "Mutual fund net inflow, all schemes", "Rs crore", "amfi", (AMC, CAP_MKTS), "Funds mobilised less redemptions, all open- and close-ended schemes"),
    Series("mf_equity_net_flow", "Mutual fund net inflow, equity schemes", "Rs crore", "amfi", (AMC, CAP_MKTS), "Net inflow of the equity-oriented schemes"),
    Series("mf_aum", "Mutual fund assets under management", "Rs crore", "amfi", (AMC, CAP_MKTS), "Net assets under management at the month's end"),
    Series("upi_volume", "UPI transactions", "million", "upi", (FINTECH, BANKS), "UPI transactions in the month (not read: see the family's state)"),
    Series("upi_value", "UPI value", "Rs crore", "upi", (FINTECH, BANKS), "Value of UPI transactions in the month (not read: see the family's state)"),
    Series("cea_gen_total", "Power generation, all India", "BU", "cea", POWER_ALL, f"Electricity generated in the month: {_GEN}"),
    Series("cea_gen_thermal", "Power generation, thermal", "BU", "cea", POWER_GENS, "Thermal (coal, lignite, gas, diesel) stations' generation in the month"),
    Series("cea_gen_nuclear", "Power generation, nuclear", "BU", "cea", POWER_GENS, "Nuclear stations' generation in the month"),
    Series("cea_gen_hydro", "Power generation, large hydro", "BU", "cea", POWER_GENS, "Hydro stations above 25 MW: generation in the month"),
    Series("cea_gen_bhutan", "Power imports from Bhutan", "BU", "cea", POWER_GENS, "Electricity imported from Bhutan's hydro stations in the month"),
    Series("cea_gen_total_growth", "Power generation, growth on last year", "%", "cea", POWER_ALL,
           "The month's all India generation against the same month last year, as CEA's report states it"),
    Series("cea_gen_ytd", "Power generation, April to date", "BU", "cea", POWER_ALL, f"Electricity generated from April to the month: {_GEN}"),
    Series("cea_gen_ytd_growth", "Power generation April to date, growth on last year", "%", "cea", POWER_ALL,
           "April-to-date generation against the same period last year, as CEA's report states it"),
    Series("cea_cap_total", "Installed power capacity, all India", "MW", "cea", POWER_ALL, "All India installed capacity at the month's end, every mode and owner"),
    Series("cea_cap_thermal", "Installed capacity, thermal", "MW", "cea", POWER_GENS, "Coal, lignite, gas and diesel capacity at the month's end"),
    Series("cea_cap_coal", "Installed capacity, coal", "MW", "cea", POWER_GENS, "Coal-fired capacity at the month's end"),
    Series("cea_cap_lignite", "Installed capacity, lignite", "MW", "cea", POWER_GENS, "Lignite-fired capacity at the month's end"),
    Series("cea_cap_gas", "Installed capacity, gas", "MW", "cea", POWER_GENS, "Gas-fired capacity at the month's end"),
    Series("cea_cap_hydro", "Installed capacity, large hydro", "MW", "cea", POWER_GENS, "Hydro capacity at the month's end (small hydro is with the renewables)"),
    Series("cea_cap_nuclear", "Installed capacity, nuclear", "MW", "cea", POWER_GENS, "Nuclear capacity at the month's end"),
    Series("cea_cap_res", "Installed capacity, renewable sources", "MW", "cea", POWER_GENS, "Solar, wind, small hydro and bio-power capacity at the month's end"),
    Series("cea_cap_solar", "Installed capacity, solar", "MW", "cea", POWER_GENS, "Solar capacity at the month's end"),
    Series("cea_cap_wind", "Installed capacity, wind", "MW", "cea", POWER_GENS, "Wind capacity at the month's end"),
    Series("cea_cap_small_hydro", "Installed capacity, small hydro", "MW", "cea", POWER_GENS, "Small hydro capacity at the month's end"),
    Series("cea_cap_bio", "Installed capacity, bio-power", "MW", "cea", POWER_GENS, "Biomass, cogeneration and waste-to-energy capacity at the month's end"),
    Series("cea_cap_central", "Installed capacity, central sector", "MW", "cea", POWER_GENS, "Capacity owned by central government companies at the month's end"),
    Series("cea_cap_state", "Installed capacity, state sector", "MW", "cea", POWER_GENS, "Capacity owned by state utilities at the month's end"),
    Series("cea_cap_private", "Installed capacity, private sector", "MW", "cea", POWER_GENS, "Privately owned capacity at the month's end"),
    Series("cea_peak_demand", "Peak power demand, all India", "MW", "cea", POWER_ALL, "The month's highest all India demand (CEA's power supply position)"),
    Series("cea_peak_met", "Peak power demand met, all India", "MW", "cea", POWER_ALL, "The month's highest all India demand met"),
    Series("cea_peak_not_met", "Peak demand not met, all India", "MW", "cea", POWER_ALL, "Peak demand less peak met in the month"),
    Series("cea_peak_demand_ytd", "Peak power demand, April to date", "MW", "cea", POWER_ALL, "The highest all India demand from April to the month"),
    Series("cea_peak_met_ytd", "Peak power demand met, April to date", "MW", "cea", POWER_ALL, "The highest all India demand met from April to the month"),
)
BY_KEY: Dict[str, Series] = {s.key: s for s in SERIES}

FAMILIES: Dict[str, Dict[str, str]] = {
    "gst": {"name": "GST Network, monthly GST revenue release", "home": "https://www.gst.gov.in/newsandupdates",
            "routes": "1. the GST portal's own news list, which links each month's release; 2. links.json, a fallback flagged when stale"},
    "vehicles": {"name": "FADA, monthly vehicle retail data (registrations from VAHAN)", "home": "https://www.fada.in/press-release-list.php",
                 "routes": "1. VAHAN's dashboard (vahan.parivahan.gov.in); 2. FADA's monthly release, compiled from VAHAN's registrations"},
    "amfi": {"name": "AMFI, monthly industry report", "home": "https://www.amfiindia.com/research-information/amfi-monthly",
             "routes": "1. FinLit's own copy of AMFI's monthly report (the mf-industry job); 2. AMFI's site through the server's relay (the same job)"},
    "upi": {"name": "NPCI, UPI product statistics", "home": "https://www.npci.org.in/what-we-do/upi/product-statistics",
            "routes": "1. NPCI's product statistics page; 2. PIB's and the Department of Financial Services' press releases; 3. RBI's payment system indicators"},
    "cea": {"name": "Central Electricity Authority: monthly generation, installed capacity and peak power supply position",
            "home": "https://cea.nic.in/?lang=en",
            "routes": "1. each report at its own monthly address (npp.gov.in for generation and capacity, cea.nic.in for peak demand), the newest "
                      "complete month first; 2. links.json, a fallback for an address CEA moves"},
}


def for_doc(doc_id: str) -> Tuple[Series, ...]:
    """The series that describe one Learn document. An industry gets every series naming it; a sub-industry gets the series naming it, and the
    industry-wide series of its parent (those naming the parent and none of the parent's other sub-industries)."""
    parent = None
    if doc_id.startswith("A-B-"):
        parts = doc_id[4:].split("--")
        if len(parts) == 3:
            parent = f"A-I-{parts[0]}--{parts[1]}"
    out = []
    for s in SERIES:
        if doc_id in s.industries:
            out.append(s)
        elif parent and parent in s.industries and not any(i.startswith("A-B-" + parent[4:] + "--") for i in s.industries):
            out.append(s)
    return tuple(out)
