"""Task #887 (UPGRADE-PLAN.md L1a), group 5: the other ten industries in the Industry KPI registry (Power, Telecom, Metals in two, FMCG,
Chemicals, Realty, Capital goods, Airlines, Hotels, Retail).

1. Every industry of the plan is in the registry and no industry is left planned. 2. Each KPI id is a measure key of ask/kpis.py, in the unit
the reader keeps it in, with the units the filings print (MW, MU, thousand tonnes, million sq ft, times). 3. FMCG and capital goods are NSE
sectors; airlines and hotels are basic industries, read on their own (a shipping company is never read for airline measures). 4. The table
works the same way at a sector level and at a basic-industry level.
"""
from __future__ import annotations

import re
from datetime import date

from finlit.ask import kpis as K
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

TEN = (R.POWER, R.TELECOM, R.STEEL, R.NONFERROUS, R.FMCG, R.CHEMICALS, R.REALTY, R.CAPGOODS, R.AIRLINES, R.HOTELS, R.RETAIL)


def test_every_industry_of_the_plan_is_in_the_registry():
    assert R.PLANNED == ()
    assert len(R.INDUSTRIES) == 36 and len({i.key for i in R.INDUSTRIES}) == 36          # 18, twice six more, minerals and five more on 23 Dec
    for i in R.INDUSTRIES:                                                      # one vocabulary across the registry and ask/kpis.py
        assert set(i.kpi_ids) <= set(K.ALL_KEYS) | {k for k in i.kpi_ids if i.key in ("banks", "insurance", "nbfc")}, i.key


def test_the_ten_use_the_measures_ask_kpis_reads_in_their_units():
    for ind in TEN:
        assert set(ind.kpi_ids) == {m.key for m in K.MEASURES[ind.key]}, ind.key
        for k in ind.kpis:
            assert k.unit == K.ALL_KEYS[k.id].unit and k.unit in K.UNITS and k.read and k.not_filed and not k.required, k.id
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for i in TEN for k in i.kpis) + " ".join(i.note for i in TEN)
    assert not re.findall(r"\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)\b", words, re.I)


def test_the_new_units_as_printed():
    assert K.unit_factor("mw", "GW") == 1000 and K.unit_factor("mu", "BU") == 1000 and K.unit_factor("kt", "lakh tonnes") == 100
    assert K.unit_factor("msf", "mn sq ft") == 1 and K.unit_factor("x", "times") == 1 and K.unit_factor("count", "mn") == 1e6
    assert S.value_text(1.35, "x") == "1.35x"


def test_sectors_and_basic_industries_route_each_company_to_one_set():
    assert R.for_classification("Personal Products", "Personal Care", "Fast Moving Consumer Goods") is R.FMCG
    assert R.for_classification("Electrical Equipment", "Heavy Electrical Equipment", "Capital Goods") is R.CAPGOODS
    assert R.for_classification("Transport Services", "Airline", "Services") is R.AIRLINES
    assert R.for_classification("Transport Services", "Shipping", "Services") is R.SHIPPING       # a shipping company: not an airline (_five)
    assert R.for_classification("Leisure Services", "Hotels & Resorts", "Consumer Services") is R.HOTELS
    assert K.key_of("Transport Services", "Airline") == "airlines" and K.key_of("Transport Services", "Shipping") == "shipping"
    assert K.key_of("Diversified FMCG", None) == "fmcg" and K.INDUSTRY_NAME["fmcg"] == "Fast Moving Consumer Goods"
    assert R.find("fast-moving-consumer-goods")[1:] == ("sector", "Fast Moving Consumer Goods") and R.find("airline")[0] is R.AIRLINES


def test_a_hotel_table_fills_from_a_presentation_and_says_why_elsewhere():
    deck = {"link": "https://x/h.pdf", "symbol": "ZZHOTEL", "kind": R.DECK, "filed": date(2026, 11, 5), "title": "Q2"}
    row = {"id": 3, "symbol": "ZZHOTEL", "kpi": "revpar", "period": "Q2 FY27", "period_end": date(2026, 9, 30), "value": 7850.0, "unit": "rs",
           "basis": None, "source": "filing", "link": deck["link"], "kind": R.DECK, "filed": deck["filed"], "page": 6, "quote": "RevPAR Rs 7,850",
           "made_at": None}
    t = S.table(R.HOTELS, [{"symbol": "ZZHOTEL", "name": "ZZ Hotels", "basic_industry": "Hotels & Resorts"}], [row], [deck], {deck["link"]: "model"},
                date(2026, 12, 20))
    k = t["companies"][0]["kpis"]
    assert k["revpar"][0]["valueText"] == "₹7,850" and k["occupancy"][0]["reason"] == "not_printed" and t["coverage"]["filled"] == 1
