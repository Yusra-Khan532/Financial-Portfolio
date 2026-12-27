"""Task #887 (UPGRADE-PLAN.md L1a, A13): the operating KPIs of Autos and the ten industries added in group 5, read by rules (no model) with
A14's presentation reader (kpireg/deck_results.py: read_deck and its Spec). Each industry gets its labels here; the reader's rules are A14's
and unchanged: a row under a head of periods with one figure per head, or a single figure for the quarter the document reports on; the unit
converted explicitly (a value whose unit is not clear is dropped); a plausible range per KPI; consolidated before standalone; every drop
counted.

The labels are written so a line about another figure is never read as the KPI: growth rates, shares, guidance and targets are skipped where
they would be mistaken for an amount, and a count is never taken from a line naming a money unit. KPI ids are the registry's (kpireg/registry.py)
and ask/kpis.py's measure keys: one vocabulary. Pure: no database, no network.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .deck_results import IT_SPECS, Spec, _p, labels, read_deck

_GUIDE = r"guidance|outlook|target|expect|plan(?:ned|s)?\b|aspir"
_MOVE = r"growth|grew|declin|\bup\b|\bdown\b|y\s*-?o\s*-?y|q\s*-?o\s*-?q|change|market\s+share|share\s+of\s+industry"
# a % LABEL ("(%)", "(% of revenue)", "% share"), never a % FIGURE: a YoY column printed after the quarters ("... 5,10,000 13%") is read past
_PCT_LABEL = r"\(\s*%|%\s*\)|%\s*(?:of|share|mix)"

AUTOS_SPECS: Tuple[Spec, ...] = (
    Spec("vol_total", _p(r"total\s+(?:sales|volumes?|vehicles?\s+sold|units\s+sold|dispatch(?:es)?|wholesales?)|(?:vehicle|unit)\s+sales\b|"
                         r"sales\s+volumes?|total\s+\(\s*domestic\s*\+\s*exports?\s*\)"), "units", 100.0, 20_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|revenue|₹|rs\.?\s|crore|value"), implied="units"),
    Spec("vol_pv", _p(r"passenger\s+vehicles?|\bpvs?\b|cars?\s+(?:and|&)\s+(?:utility\s+vehicles|u\.?vs?)"), "units", 100.0, 10_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|industry"), implied="units"),
    Spec("vol_cv", _p(r"commercial\s+vehicles?|\bcvs?\b(?!\s*[&+]\s*pv)"), "units", 50.0, 5_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|industry|\blcv\b|m\s*&\s*hcv"), implied="units"),
    Spec("vol_2w", _p(r"two[-\s]?wheelers?|\b2\s*w(?:heelers?)?\b"), "units", 100.0, 15_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|industry|electric|\bev\b"), implied="units"),
    Spec("vol_3w", _p(r"three[-\s]?wheelers?|\b3\s*w(?:heelers?)?\b"), "units", 10.0, 3_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|industry|electric|\bev\b"), implied="units"),
    Spec("vol_tractor", _p(r"\btractors?\b"), "units", 10.0, 1_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|industry|implements?"), implied="units"),
    Spec("vol_export", _p(r"\bexports?\b(?:\s+(?:volumes?|sales|units|dispatch(?:es)?))?"), "units", 10.0, 5_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|crore|earnings|incentive|\bmix\b|%"), implied="units"),
    Spec("asp", _p(r"average\s+selling\s+price|\basp\b|(?:average\s+)?realisation\s+per\s+(?:vehicle|unit)|revenue\s+per\s+(?:vehicle|unit)"),
         "rs", 20_000.0, 20_000_000.0, skip=_p(_MOVE + r"|" + _GUIDE), implied="rs"),
    Spec("ev_share", _p(r"\bevs?\b[^.%\n]{0,30}(?:share|penetration|mix|contribution)|electric\s+vehicles?[^.%\n]{0,30}(?:share|penetration|mix)"),
         "%", 0.0, 100.0, skip=_p(_GUIDE + r"|market\s+share|industry")),
)

POWER_SPECS: Tuple[Spec, ...] = (
    Spec("capacity_mw", _p(r"(?:installed|operational|operating|commissioned|total|generation|gross)\s+capacity"), "mw", 10.0, 400_000.0,
         skip=_p(r"under\s+(?:construction|development|implementation)|pipeline|addition|added|planned|utili[sz]|\bplf\b|" + _GUIDE)),
    Spec("plf", _p(r"\bplf\b|plant\s+load\s+factor"), "%", 3.0, 100.0, skip=_p(_GUIDE + r"|national|all[-\s]india|industry")),
    Spec("generation_mu", _p(r"(?:gross\s+|net\s+|power\s+|total\s+)?generation\b|energy\s+generated|units\s+generated"), "mu", 10.0, 500_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|cost|revenue")),
    Spec("renewable_share", _p(r"(?:(?:renewable|green|clean|non[-\s]fossil)\s+(?:energy\s+)?(?:share|capacity\s+share|portfolio\s+share)|"
                               r"share\s+of\s+(?:renewables?|green|clean|non[-\s]fossil))"
                               r"(?:\s+(?:of|in)\s+(?:total\s+|installed\s+)?(?:capacity|portfolio))?"), "%", 0.0, 100.0, skip=_p(_GUIDE)),
)

TELECOM_SPECS: Tuple[Spec, ...] = (
    Spec("subscribers", _p(r"(?:total\s+)?(?:subscribers?|customer\s+base)\b|total\s+customers|^customers\b"), "count", 10_000.0, 2_000_000_000.0,
         skip=_p(r"net\s+add|addition|added|\barpu\b|churn|per\s+|data\s+|postpaid|prepaid|4g|5g|broadband|fibre|fiber|homes?|enterprise|"
                 + _MOVE)),
    Spec("arpu", _p(r"\barpu\b|average\s+revenue\s+per\s+user"), "rs", 20.0, 3_000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|postpaid|prepaid|"
                                                                                               r"enterprise|broadband|home"), implied="rs"),
    Spec("churn", _p(r"\bchurn\b"), "%", 0.0, 20.0, skip=_p(_GUIDE + r"|postpaid|enterprise")),
    Spec("towers", _p(r"(?:total\s+|number\s+of\s+)?towers\b|tower\s+count|(?:macro\s+)?sites\b"), "count", 100.0, 2_000_000.0,
         skip=_p(r"tenanc|ratio|per\s+|added|addition|net\s+add|" + _MOVE)),
)

STEEL_SPECS: Tuple[Spec, ...] = (
    Spec("steel_sales", _p(r"(?:steel\s+|saleable\s+steel\s+)?sales\s+volumes?|(?:steel\s+)?deliveries|(?:steel\s+)?sales\s+\(\s*(?:mt|mnt|million)"),
         "mt", 0.01, 40.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|production|realis|ebitda|revenue|₹|crore|value")),
    Spec("steel_production", _p(r"crude\s+steel\s+production|(?:steel|hot\s+metal|crude\s+steel)\s+(?:production|output)|production\s+\(\s*(?:mt|mnt)"),
         "mt", 0.01, 40.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|sales|deliver|cost")),
    Spec("steel_ebitda_t", _p(r"ebitda\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b"), "rs_t", -10_000.0, 40_000.0, skip=_p(_GUIDE), implied="rs/t"),
    Spec("steel_capacity", _p(r"(?:installed|crude\s+steel|steel[-\s]?making|total)\s+capacity"), "mtpa", 0.1, 100.0,
         skip=_p(r"utili[sz]|expansion|addition|planned|under\s+construction|brownfield|greenfield|" + _GUIDE)),
)

NONFERROUS_SPECS: Tuple[Spec, ...] = (
    Spec("metal_production", _p(r"(?:metal|aluminium|aluminum|copper|cathode|refined\s+zinc|zinc|lead|mined\s+metal)\s+(?:production|output)"),
         "kt", 0.1, 10_000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|cost|silver|power|alumina")),
    Spec("metal_sales", _p(r"(?:metal|aluminium|aluminum|copper|zinc|lead)\s+sales\s+(?:volumes?)?|sales\s+volumes?"), "kt", 0.1, 10_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|₹|crore|value|silver|alumina")),
    Spec("nf_ebitda_t", _p(r"ebitda\s*(?:/|per)\s*(?:tonne|ton|t|mt)\b"), "rs_t", -50_000.0, 300_000.0, skip=_p(_GUIDE), implied="rs/t"),
)

FMCG_SPECS: Tuple[Spec, ...] = (
    Spec("volume_growth", _p(r"(?:underlying\s+|domestic\s+)?volume\s+growth|\buvg\b|volumes?\s+grew"), "%", -50.0, 60.0, skip=_p(_GUIDE + r"|industry|market")),
    Spec("gross_margin", _p(r"gross\s+(?:profit\s+)?margins?"), "%", 5.0, 90.0, skip=_p(_GUIDE + r"|expan|contract|change|bps|basis\s+points")),
    Spec("ad_spend_pct", _p(r"(?:a\s*&\s*p|a\s*&\s*sp|advertising(?:\s+(?:and|&)\s+(?:sales\s+)?promotion)?|ad(?:vertisement)?\s+spends?)"
                            r"[^.\n]{0,30}?(?:%|percentage|per\s*cent)\s+(?:of|to)\s+(?:sales|revenue|turnover)"), "%", 0.3, 40.0, skip=_p(_GUIDE)),
)

CHEMICALS_SPECS: Tuple[Spec, ...] = (
    Spec("capacity_utilisation", _p(r"capacity\s+utili[sz]ation|(?:plant|asset)\s+utili[sz]ation"), "%", 5.0, 100.0, skip=_p(_GUIDE + r"|industry")),
    Spec("export_share", _p(r"exports?\s+(?:share|contribution)|exports?\s+(?:as\s+(?:a\s+)?)?(?:%|percentage)\s+of|share\s+of\s+exports|"
                            r"export\s+revenue\s+share"), "%", 0.0, 100.0, skip=_p(_GUIDE)),
)

REALTY_SPECS: Tuple[Spec, ...] = (
    Spec("presales", _p(r"pre[-\s]?sales|sales\s+bookings?|bookings?\s+value|value\s+of\s+(?:sales|bookings)|new\s+sales\s+value"), "cr", 1.0, 100_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|area|msf|sq\.?\s*ft|units|%")),
    Spec("collections", _p(r"(?:customer\s+|total\s+)?collections?\b"), "cr", 1.0, 100_000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|efficiency|%|ratio")),
    Spec("area_sold", _p(r"area\s+(?:sold|booked)|(?:sales|booking)s?\s+(?:volume|area)|volume\s+(?:sold|booked)"), "msf", 0.01, 50.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|value|₹|crore|%")),
)

CAPGOODS_SPECS: Tuple[Spec, ...] = (
    Spec("order_book", _p(r"order\s+(?:book|backlog)|unexecuted\s+orders?|orders?\s+in\s+hand|outstanding\s+orders?"), "cr", 1.0, 1_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|to\s+bill|inflow|intake|ratio|\btimes\b|cover|" + _PCT_LABEL), mid_row=True),
    Spec("order_inflow", _p(r"order\s+(?:inflows?|intake|wins?|bookings?)|new\s+orders?(?:\s+(?:received|won))?"), "cr", 1.0, 500_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|pipeline|prospect|" + _PCT_LABEL), mid_row=True),
    Spec("book_to_bill", _p(r"book[-\s]to[-\s]bill|order\s+book\s*(?:/|to)\s*(?:revenue|sales)|order\s+book\s+cover"), "x", 0.1, 20.0,
         skip=_p(_GUIDE), implied="x"),
)

AIRLINE_SPECS: Tuple[Spec, ...] = (
    Spec("passengers", _p(r"passengers?\s+(?:carried|flown|numbers?)|(?:total\s+)?passengers\b|\bpax\b"), "count", 10_000.0, 1_000_000_000.0,
         skip=_p(r"yield|revenue|per\s+|\bkm\b|rpk|ask\b|load|ancillary|" + _MOVE)),
    Spec("load_factor", _p(r"(?:passenger\s+)?load\s+factor|\bplf\b"), "%", 30.0, 100.0, skip=_p(_GUIDE + r"|industry|cargo")),
    Spec("fleet", _p(r"(?:total\s+)?fleet(?:\s+(?:size|count|strength))?|aircraft\s+(?:in\s+(?:the\s+)?fleet|count)|number\s+of\s+aircraft"),
         "count", 1.0, 3_000.0, skip=_p(r"\bage\b|utili[sz]|orders?|delivery|deliveries|induct|lease|grounded|" + _MOVE)),
)

HOTEL_SPECS: Tuple[Spec, ...] = (
    Spec("occupancy", _p(r"occupancy"), "%", 5.0, 100.0, skip=_p(_GUIDE + r"|industry|change|bps|basis\s+points")),
    Spec("arr", _p(r"\barr\b|average\s+(?:room|daily)\s+rate|\badr\b"), "rs", 500.0, 200_000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|us\$|usd"), implied="rs"),
    Spec("revpar", _p(r"revpar|revenue\s+per\s+available\s+room"), "rs", 200.0, 200_000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|us\$|usd"), implied="rs"),
    Spec("rooms", _p(r"(?:total\s+|operational\s+|operating\s+)?(?:rooms|keys|room\s+inventory)\b"), "count", 10.0, 200_000.0,
         skip=_p(r"nights|revenue|rate|per\s+|sold|occupancy|pipeline|signed|under\s+development|added|addition|" + _MOVE)),
)

RETAIL_SPECS: Tuple[Spec, ...] = (
    Spec("stores", _p(r"(?:total\s+|number\s+of\s+)?stores\b|store\s+count|store\s+network"), "count", 1.0, 100_000.0,
         skip=_p(r"added|addition|new|opened|closed|clos(?:ure|ing)|per\s+|sq\.?\s*ft|area|sales|revenue|" + _MOVE)),
    Spec("retail_area", _p(r"(?:retail|total|trading)\s+(?:area|space)|area\s+under\s+operation"), "msf", 0.01, 200.0,
         skip=_p(r"added|addition|" + _MOVE + r"|" + _GUIDE)),
    Spec("ssg", _p(r"same[-\s]store\s+sales(?:\s+growth)?|like[-\s]for[-\s]like(?:\s+(?:sales|growth))?|\blfl\b|\bsssg\b|\bssg\b"), "%", -60.0, 100.0,
         skip=_p(_GUIDE)),
)

# ---------------------------------------------------------------------------------------------------- six more (23 Dec 2026)
_NOT_RS = r"|₹|\brs\.?\b|\binr\b|crore|\bcr\b"
OIL_SPECS: Tuple[Spec, ...] = (
    Spec("crude_mt", _p(r"crude\s+(?:oil\s+)?production|oil\s+production"), "mt", 0.01, 60.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|reserves?|price|realis"), implied="mt"),
    Spec("gas_bcm", _p(r"(?:natural\s+)?gas\s+production"), "bcm", 0.01, 60.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|reserves?|price"),
         implied="bcm"),
    Spec("oil_realisation", _p(r"(?:crude\s+(?:oil\s+)?)?price\s+realis(?:ed|ation)|(?:crude\s+(?:oil\s+)?)?realis(?:ed\s+price|ation)"),
         "usd_bbl", 10.0, 200.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|\bgas\b|mmbtu" + _NOT_RS), implied="usd_bbl"),
)
PETROLEUM_SPECS: Tuple[Spec, ...] = (
    Spec("throughput_mt", _p(r"(?:crude|refinery)\s+throughput|crude\s+(?:oil\s+)?processed|\bthroughput\b"), "mt", 0.1, 100.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|utili[sz]ation|pipeline"), implied="mt"),
    Spec("grm", _p(r"gross\s+refining\s+margins?|refining\s+margins?|\bgrms?\b"), "usd_bbl", -10.0, 30.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|benchmark|singapore|marketing\s+margin" + _NOT_RS), implied="usd_bbl"),
    Spec("sales_mt", _p(r"(?:domestic|total|product)\s+sales(?:\s+volumes?)?|sales\s+volumes?"), "mt", 0.1, 120.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|value" + _NOT_RS), implied="mt"),
)
GAS_SPECS: Tuple[Spec, ...] = (
    Spec("transmission_mmscmd", _p(r"(?:gas\s+)?transmission\s+(?:volumes?|throughput)|volumes?\s+transmitted"), "mmscmd", 0.1, 500.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|tariff|lpg|tmt" + _NOT_RS), implied="mmscmd"),
    Spec("gas_sales_mmscmd", _p(r"(?:gas|total)\s+sales(?:\s+volumes?)?|gas\s+marketing\s+volumes?|\bsales\s+volumes?"), "mmscmd", 0.1, 500.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|transmission|lpg|tmt|tonnes|revenue" + _NOT_RS), implied="mmscmd"),
)
COAL_SPECS: Tuple[Spec, ...] = (
    Spec("coal_mt", _p(r"(?:raw\s+)?coal\s+production|\bproduction\b"), "mt", 1.0, 1000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|value|cost|per\s+tonne|\bobr\b|overburden" + _NOT_RS), implied="mt"),
    Spec("coal_offtake_mt", _p(r"(?:raw\s+)?coal\s+off-?take|\boff-?take\b|coal\s+(?:despatch|dispatch)(?:es)?"), "mt", 1.0, 1000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|value|rakes?|per\s+tonne" + _NOT_RS), implied="mt"),
)
HOSPITAL_SPECS: Tuple[Spec, ...] = (
    Spec("arpob", _p(r"\barpob\b|average\s+revenue\s+per\s+occupied\s+bed(?:\s+(?:per\s+)?day)?"), "rs", 5_000.0, 300_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|us\$|usd"), implied="rs"),
    Spec("occupancy_beds", _p(r"(?:bed\s+)?occupancy(?:\s+rate)?"), "%", 10.0, 100.0, skip=_p(_GUIDE + r"|change|bps|basis\s+points|\balos\b")),
    Spec("beds", _p(r"(?:operational|operating|total|census|installed)\s+beds|bed\s+capacity|\bbeds\b"), "count", 10.0, 100_000.0,
         skip=_p(r"addition|added|planned|pipeline|upcoming|under\s+construction|occupan|revenue|per\s+|days?\b|" + _MOVE + r"|" + _GUIDE)),
)
TRANSPORT_INFRA_SPECS: Tuple[Spec, ...] = (
    Spec("cargo_mt", _p(r"cargo\s+(?:handled|volumes?|throughput)|total\s+cargo|\bcargo\b"), "mt", 0.1, 1000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|container|\bteus?\b|capacity|revenue|air\s+cargo|realis" + _NOT_RS), implied="mt"),
    Spec("airport_pax", _p(r"(?:airport\s+)?passengers?(?:\s+(?:traffic|handled|footfall))?|\bpax\b(?:\s+traffic)?"), "count", 1000.0, 500_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|per\s+|load\s+factor|capacity|yield|aircraft" + _NOT_RS)),
)

CAPMARKET_SPECS: Tuple[Spec, ...] = (
    Spec("amc_aum", _p(r"\bqaaum\b|(?:quarterly\s+)?average\s+(?:assets\s+under\s+management|aum)|\baaum\b|\baum\b"), "cr", 100.0, 5_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|equity\s+share|mix|yield|bps|basis\s+points|revenue|" + _PCT_LABEL), implied="cr"),
    Spec("active_clients", _p(r"(?:nse\s+)?active\s+(?:clients|customers|users)"), "count", 1000.0, 100_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|per\s+|" + _PCT_LABEL)),
    Spec("demat_accounts", _p(r"demat\s+accounts?|(?:total\s+)?(?:bo|beneficial\s+owner)\s+accounts?"), "count", 10_000.0, 500_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|opened|added|new|revenue|per\s+|" + _PCT_LABEL)),
)
FERTILIZER_SPECS: Tuple[Spec, ...] = (
    Spec("fert_sales_mt", _p(r"(?:fertili[sz]er|total|nutrient|product)\s+sales(?:\s+volumes?)?|sales\s+volumes?"), "mt", 0.001, 40.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|value|subsidy|crop\s+protection|pesticide" + _NOT_RS), implied="mt"),
    Spec("fert_production_mt", _p(r"(?:fertili[sz]er|total)\s+production|\bproduction\b"), "mt", 0.001, 40.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|cost|value|utili[sz]ation" + _NOT_RS), implied="mt"),
)
LOGISTICS_SPECS: Tuple[Spec, ...] = (
    Spec("teu", _p(r"\bteus?\b(?:\s+handled)?|container\s+(?:volumes?|throughput)"), "count", 100.0, 50_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|per\s+teu|realis|capacity|" + _PCT_LABEL + _NOT_RS)),
    Spec("shipments", _p(r"shipments?(?:\s+(?:volumes?|delivered|handled))?|parcels?\s+(?:shipped|delivered|handled)"), "count", 1000.0, 5_000_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|per\s+|" + _PCT_LABEL + r"|weight|tonnes?" + _NOT_RS)),
)
CINEMA_SPECS: Tuple[Spec, ...] = (
    Spec("screens", _p(r"(?:total\s+|operational\s+|operating\s+)?screens?\b"), "count", 1.0, 20_000.0,
         skip=_p(r"added|addition|new|pipeline|opened|clos(?:ed|ure|ing)|signed|per\s+|revenue|occupancy|" + _MOVE + r"|" + _GUIDE)),
    Spec("footfalls", _p(r"footfalls?|admits|admissions|tickets\s+sold"), "count", 1000.0, 1_000_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|occupancy|per\s+|revenue|" + _PCT_LABEL)),
    Spec("atp", _p(r"\batp\b|average\s+ticket\s+price"), "rs", 30.0, 1000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|us\$|usd"), implied="rs"),
    Spec("sph", _p(r"\bsph\b|spends?\s+per\s+head"), "rs", 10.0, 1000.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|us\$|usd"), implied="rs"),
)
RESTAURANT_SPECS: Tuple[Spec, ...] = (
    Spec("stores", _p(r"(?:total\s+|number\s+of\s+)?(?:stores|restaurants|outlets)\b|store\s+count|network\s+size"), "count", 1.0, 50_000.0,
         skip=_p(r"added|addition|new|opened|clos(?:ed|ure|ing)|per\s+|sq\.?\s*ft|area|sales|revenue|" + _MOVE)),
    Spec("ssg", _p(r"same[-\s]store\s+sales(?:\s+growth)?|like[-\s]for[-\s]like(?:\s+(?:sales|growth))?|\blfl\b|\bsssg\b|\bssg\b"), "%", -60.0, 100.0,
         skip=_p(_GUIDE)),
)

MINERAL_SPECS: Tuple[Spec, ...] = (
    Spec("ore_production_mt", _p(r"(?:(?:iron|manganese|chrome|bauxite)\s+)?ore\s+production|production\s+of\s+(?:iron\s+)?ore|\bproduction\b"),
         "mt", 0.01, 100.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|cost|value|pellet|steel|per\s+tonne" + _NOT_RS), implied="mt"),
    Spec("ore_sales_mt", _p(r"(?:(?:iron|manganese|chrome|bauxite)\s+)?ore\s+sales|sales\s+of\s+(?:iron\s+)?ore|\bsales\s+volumes?|\bsales\b"),
         "mt", 0.01, 100.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|value|price|realis|per\s+tonne" + _NOT_RS), implied="mt"),
)

# ---------------------------------------------------------------------------------------------------- and five more (23 Dec 2026)
# Consumer durables: a jeweller's or footwear chain's stores are the retailers' (RETAIL_SPECS) and a paint maker's volume growth is the
# consumer goods makers' (FMCG_SPECS); an IT-enabled services company's headcount is the IT companies' (deck_results.IT_SPECS).
DURABLE_SPECS: Tuple[Spec, ...] = (RETAIL_SPECS[0], FMCG_SPECS[0])
SHIPPING_SPECS: Tuple[Spec, ...] = (
    Spec("vessels", _p(r"(?:owned\s+|operated\s+|total\s+|current\s+)?fleet(?:\s+(?:size|strength|count))?(?:\s*\(\s*(?:vessels|ships|nos?\.?)\s*\))?|"
                        r"(?:number\s+of\s+)?(?:vessels|ships)(?:\s+(?:owned|operated|in\s+(?:the\s+)?fleet))?"), "count", 1.0, 500.0,
         skip=_p(r"impairment|market\s+values?|on\s+order|order\s*book|ordered|addition|added|acqui|sold|sale|deliver|induct|\bage\b|utili[sz]|dwt|deadweight|\bgt\b|"
                 r"tonnage|revenue|per\s+|days?\b|" + _MOVE + r"|" + _GUIDE)),
)
PAPER_SPECS: Tuple[Spec, ...] = (
    Spec("paper_sales_mt", _p(r"(?:paper(?:\s+(?:and|&)\s+board)?\s+|board\s+|total\s+)?sales\s+volumes?|(?:paper|board)\s+sales|volumes?\s+sold"),
         "mt", 0.001, 5.0, skip=_p(_MOVE + r"|" + _GUIDE + r"|revenue|value|realis|price|per\s+tonne|exports?\s+share" + _NOT_RS), implied="mt"),
    Spec("paper_production_mt", _p(r"(?:paper(?:\s+(?:and|&)\s+board)?\s+|board\s+|total\s+)?production\b"), "mt", 0.001, 5.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|capacity|cost|value|utili[sz]ation|pulp|per\s+tonne" + _NOT_RS), implied="mt"),
)
FINTECH_SPECS: Tuple[Spec, ...] = (
    Spec("gmv", _p(r"\bgmv\b|gross\s+merchandi[sz]e\s+value|(?:total\s+)?payment\s+(?:volumes?|value)\s+processed"), "cr", 1_000.0, 10_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|take\s+rate|per\s+|bps|basis\s+points|margin|share|" + _PCT_LABEL)),
    Spec("mtu", _p(r"monthly\s+transacting\s+users|\bmtus?\b|average\s+mtu"), "count", 100_000.0, 1_000_000_000.0,
         skip=_p(_MOVE + r"|" + _GUIDE + r"|per\s+|share|revenue|" + _PCT_LABEL)),
)
ITES_SPECS: Tuple[Spec, ...] = tuple(s for s in IT_SPECS if s.kpi == "headcount")

# (registry key, reader version, specs)
SETS: Tuple[Tuple[str, str, Tuple[Spec, ...]], ...] = (
    ("autos", "autos-deck-2", AUTOS_SPECS), ("power", "power-deck-1", POWER_SPECS), ("telecom", "telecom-deck-2", TELECOM_SPECS),
    ("steel", "steel-deck-1", STEEL_SPECS), ("nonferrous", "nonferrous-deck-1", NONFERROUS_SPECS), ("fmcg", "fmcg-deck-1", FMCG_SPECS),
    ("chemicals", "chemicals-deck-1", CHEMICALS_SPECS), ("realty", "realty-deck-1", REALTY_SPECS), ("capgoods", "capgoods-deck-3", CAPGOODS_SPECS),
    ("airlines", "airlines-deck-2", AIRLINE_SPECS), ("hotels", "hotels-deck-2", HOTEL_SPECS), ("retail", "retail-deck-2", RETAIL_SPECS),
    ("oil", "oil-deck-1", OIL_SPECS), ("petroleum", "petroleum-deck-1", PETROLEUM_SPECS), ("gas", "gas-deck-1", GAS_SPECS),
    ("coal", "coal-deck-2", COAL_SPECS), ("hospitals", "hospitals-deck-1", HOSPITAL_SPECS),
    ("transport_infra", "transport-infra-deck-2", TRANSPORT_INFRA_SPECS),
    ("construction", "construction-deck-2", CAPGOODS_SPECS), ("capmarkets", "capmarkets-deck-1", CAPMARKET_SPECS),
    ("fertilizers", "fertilizers-deck-1", FERTILIZER_SPECS), ("logistics", "logistics-deck-1", LOGISTICS_SPECS),
    ("cinemas", "cinemas-deck-2", CINEMA_SPECS), ("restaurants", "restaurants-deck-2", RESTAURANT_SPECS),
    ("minerals", "minerals-deck-2", MINERAL_SPECS),
    ("durables", "durables-deck-1", DURABLE_SPECS), ("shipping", "shipping-deck-2", SHIPPING_SPECS), ("paper", "paper-deck-1", PAPER_SPECS),
    ("fintech", "fintech-deck-1", FINTECH_SPECS), ("ites", "ites-deck-1", ITES_SPECS),
)
SPECS = {key: specs for key, _, specs in SETS}
READER = {key: rid for key, rid, _ in SETS}
LABELS = {key: labels(specs) for key, _, specs in SETS}


def reader_for(key: str):
    """The read(pages, filed) function of an industry's specs. Pure."""
    specs = SPECS[key]

    def read(pages: Sequence[Any], filed: Optional[date] = None) -> Tuple[List[Dict[str, Any]], Dict[str, int]]:
        return read_deck(pages, filed, specs)
    read.__name__ = f"read_{key}"
    return read
