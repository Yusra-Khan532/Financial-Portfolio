"""The reviewed table of LISTED makers in FADA's maker-wise retail tables (task #893, FinLit AI plan A9; reviewed 21 Dec 2026).

FADA's monthly release ends with one maker-wise table per vehicle class, "<class> OEM <Mon'YY>" (two-wheeler, three-wheeler, commercial vehicle,
wheeled construction equipment, passenger vehicle, tractor): each maker's retail registrations for the month and its market share, as FADA prints
them. Alt-data keeps those figures for the listed makers below, each mapped to its NSE symbol here and nowhere else (no guessing from names).

The rule for a row: it is mapped when FADA prints it under the listed company's own name, or as a named unit or division of it ("ROYAL-ENFIELD
(UNIT OF EICHER LTD)", "MAHINDRA & MAHINDRA LIMITED (SWARAJ DIVISION)"). When FADA prints a listed company's name twice in one table, the first row
is FADA's group line (the company and the companies FADA puts under it; the rows after it add up to it) and that row is read, as A12b reads it. A
company FADA prints under its own name is not mapped, even when a listed company owns part or all of it (Mahindra Last Mile Mobility, VE Commercial
Vehicles, Greaves Electric Mobility, Ola Electric Technologies): unlisted companies stay with the unlisted job (A12b, finlit/unlisted/register.json).

The RTO maker names predate Tata Motors' demerger (October 2025): FADA prints "TATA MOTORS LTD" in both tables, so the passenger-vehicle row is
Tata Motors Passenger Vehicles (TMPV) and the commercial-vehicle row Tata Motors (TMCV), the symbols FinLit uses (finlit/aliases.py)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

# class code -> how FADA names the class (the same codes as finlit/unlisted/readers/fada.py CLASSES)
CLASS_WORDS: Dict[str, str] = {"2w": "two-wheeler", "3w": "three-wheeler", "cv": "commercial vehicle", "ce": "wheeled construction equipment",
                               "pv": "passenger vehicle", "tractor": "tractor"}
# class code -> the category series of the release's snapshot whose total the class's maker table must equal
CLASS_TOTAL: Dict[str, str] = {"2w": "veh_2w", "3w": "veh_3w", "cv": "veh_cv", "ce": "veh_ce", "pv": "veh_pv", "tractor": "veh_tractor"}


@dataclass(frozen=True)
class Maker:
    cls: str          # the table: 2w, 3w, cv, ce, pv, tractor
    fada: str         # the row's name exactly as FADA prints it
    symbol: str       # NSE symbol
    slug: str         # the series key part
    name: str         # what FinLit calls the row

    @property
    def units_key(self) -> str:
        return f"veh_{self.cls}_{self.slug}_units"

    @property
    def share_key(self) -> str:
        return f"veh_{self.cls}_{self.slug}_share"


MAKERS: Tuple[Maker, ...] = (
    Maker("2w", "HERO MOTOCORP LTD", "HEROMOTOCO", "hero", "Hero MotoCorp"),
    Maker("2w", "TVS MOTOR COMPANY LTD", "TVSMOTOR", "tvs", "TVS Motor Company"),
    Maker("2w", "BAJAJ AUTO LTD", "BAJAJ-AUTO", "bajaj", "Bajaj Auto"),
    Maker("2w", "ROYAL-ENFIELD (UNIT OF EICHER LTD)", "EICHERMOT", "royal_enfield", "Royal Enfield (a unit of Eicher Motors)"),
    Maker("2w", "ATHER ENERGY LTD", "ATHERENERG", "ather", "Ather Energy"),
    Maker("3w", "BAJAJ AUTO LTD", "BAJAJ-AUTO", "bajaj", "Bajaj Auto"),
    Maker("3w", "MAHINDRA & MAHINDRA LIMITED", "M&M", "mm", "Mahindra & Mahindra"),
    Maker("3w", "TVS MOTOR COMPANY LTD", "TVSMOTOR", "tvs", "TVS Motor Company"),
    Maker("3w", "ATUL AUTO LTD", "ATULAUTO", "atul", "Atul Auto"),
    Maker("cv", "TATA MOTORS LTD", "TMCV", "tata", "Tata Motors (commercial vehicles)"),
    Maker("cv", "MAHINDRA & MAHINDRA LIMITED", "M&M", "mm", "Mahindra & Mahindra"),
    Maker("cv", "ASHOK LEYLAND LTD", "ASHOKLEY", "ashok_leyland", "Ashok Leyland"),
    Maker("cv", "MARUTI SUZUKI INDIA LTD", "MARUTI", "maruti", "Maruti Suzuki India"),
    Maker("cv", "FORCE MOTORS LIMITED", "FORCEMOT", "force", "Force Motors"),
    Maker("cv", "SML MAHINDRA LTD", "SMLMAH", "sml", "SML Mahindra"),
    Maker("ce", "ACTION CONSTRUCTION EQUIPMENT LTD.", "ACE", "ace", "Action Construction Equipment"),
    Maker("ce", "AJAX ENGINEERING LTD", "AJAXENGG", "ajax", "Ajax Engineering"),
    Maker("ce", "ESCORTS KUBOTA LIMITED (CONSTRUCTION EQUIPMENT)", "ESCORTS", "escorts", "Escorts Kubota (construction equipment)"),
    Maker("ce", "INDO FARM EQUIPMENT LIMITED", "INDOFARM", "indo_farm", "Indo Farm Equipment"),
    Maker("pv", "MARUTI SUZUKI INDIA LTD", "MARUTI", "maruti", "Maruti Suzuki India"),
    Maker("pv", "TATA MOTORS LTD", "TMPV", "tata", "Tata Motors Passenger Vehicles"),
    Maker("pv", "MAHINDRA & MAHINDRA LIMITED", "M&M", "mm", "Mahindra & Mahindra"),
    Maker("pv", "HYUNDAI MOTOR INDIA LTD", "HYUNDAI", "hyundai", "Hyundai Motor India"),
    Maker("pv", "FORCE MOTORS LIMITED", "FORCEMOT", "force", "Force Motors"),
    # Mahindra & Mahindra's two tractor divisions are two rows in FADA's table, with no line for both: each is kept as printed, never added up.
    Maker("tractor", "MAHINDRA & MAHINDRA LIMITED (TRACTOR)", "M&M", "mm_tractor", "Mahindra & Mahindra, tractor division"),
    Maker("tractor", "MAHINDRA & MAHINDRA LIMITED (SWARAJ DIVISION)", "M&M", "mm_swaraj", "Mahindra & Mahindra, Swaraj division"),
    Maker("tractor", "ESCORTS KUBOTA LIMITED (AGRI MACHINERY GROUP)", "ESCORTS", "escorts", "Escorts Kubota (agri machinery)"),
)

# Rows of the October and November 2026 tables that are neither mapped above nor in the unlisted register's FADA names, each with the reason it
# is not mapped. A name in no list at all is reported by the reader as new, for the editor to review.
NOT_MAPPED: Dict[str, str] = {
    "EICHER TRACTORS": "a TAFE brand (TAFE is unlisted), not Eicher Motors",
    "MAHINDRA LAST MILE MOBILITY LTD": "a Mahindra & Mahindra subsidiary printed under its own name; inside FADA's Mahindra & Mahindra group line",
    "VE COMMERCIAL VEHICLES LTD (VOLVO BUSES DIVISION)": "a division of VE Commercial Vehicles (unlisted, in the unlisted register)",
    "BGAUSS AUTO PRIVATE LIMITED": "not listed",
    "YC ELECTRIC VEHICLE": "not listed",
    "SAERA ELECTRIC AUTO PVT LTD": "not listed",
    "DILLI ELECTRIC AUTO PVT LTD": "not listed",
    "MINI METRO EV L.L.P": "not listed (a limited liability partnership)",
    "J. S. AUTO (P) LTD": "not listed",
    "BULL MACHINES PVT LTD": "not listed",
    "ALL TERRAIN CRANE": "not listed",
    "SKODA AUTO VOLKSWAGEN GROUP": "FADA's group line of unlisted makers",
    "VOLKSWAGEN AG/INDIA PVT. LTD.": "imports of an unlisted group",
    "AUDI AG": "imports of an unlisted group",
    "SKODA AUTO INDIA/AS PVT LTD": "imports of an unlisted group",
    "MERCEDES -BENZ GROUP": "FADA's group line of unlisted makers",
    "MERCEDES -BENZ AG": "imports of an unlisted group",
    "MERCEDES BENZ": "imports of an unlisted group",
    "DAIMLER AG": "imports of an unlisted group",
    "STELLANTIS GROUP": "FADA's group line of unlisted makers",
    "STELLANTIS INDIA PVT LTD": "an unlisted maker",
}


def by_row() -> Dict[Tuple[str, str], Maker]:
    """(class, the row's name in matching form) -> Maker."""
    from ..unlisted.store import norm
    return {(m.cls, norm(m.fada)): m for m in MAKERS}
