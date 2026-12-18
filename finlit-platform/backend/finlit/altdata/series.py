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
}


# Task #842 (A9 part 2): the economy documents (Learn family B) each figure belongs to: the document on its subject, and the economy hub.
ECONOMY_DOCS: Dict[str, Tuple[str, ...]] = {
    "B11": ("gst_gross", "gst_gross_domestic", "gst_gross_imports", "gst_refunds", "gst_net"),          # GST collections
    "B19": ("veh_total", "veh_2w", "veh_pv", "veh_cv", "veh_3w", "veh_tractor", "veh_ce"),             # Auto sales and vehicle registrations
    "B21": ("upi_volume", "upi_value"),                                                                # Digital payments
    "B25": ("mf_net_flow", "mf_equity_net_flow", "mf_aum"),                                            # Mutual fund and SIP flows
    "B01": ("gst_gross", "veh_total", "mf_net_flow", "upi_volume"),                                    # Indian economy hub
}


def for_doc(doc_id: str) -> Tuple[Series, ...]:
    """The series that describe one Learn document. An industry gets every series naming it; a sub-industry gets the series naming it, and the
    industry-wide series of its parent (those naming the parent and none of the parent's other sub-industries)."""
    if doc_id in ECONOMY_DOCS:
        return tuple(BY_KEY[k] for k in ECONOMY_DOCS[doc_id])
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
