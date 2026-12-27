"""Task #887 (UPGRADE-PLAN.md L1a), group 4: NBFC and housing finance in the Industry KPI registry, read by rules from the ratios SEBI's
Regulation 52(4) makes a lender with listed debt print with its results.

1. The registry: six KPIs in FinLit's one vocabulary (gnpa, nnpa, car, pcr as for banks), for lenders only. 2. The reader: three quarters of
each ratio; a Stage 3 amount in crore is never taken; debt-equity in times; net not above gross. 3. A holding company sees "not applicable".
"""
from __future__ import annotations

import re
from datetime import date

from finlit.ask import kpis as K
from finlit.kpireg import nbfc_results as NR
from finlit.kpireg import registry as R
from finlit.kpireg import service as S

HEAD = """ABC FINANCE LIMITED
STATEMENT OF STANDALONE UNAUDITED FINANCIAL RESULTS FOR THE QUARTER AND HALF YEAR ENDED 30 SEPTEMBER 2026
Particulars Quarter ended Half year ended Year ended
30.09.2026 30.06.2026 30.09.2025 30.09.2026 30.09.2025 31.03.2026
"""
RATIOS = HEAD + """Disclosures under Regulation 52(4)
(a) Debt-equity ratio 4.12 4.05 3.98 4.12 3.98 4.01
(b) Gross Stage 3 assets 3,456.20 3,401.10 3,102.00 3,456.20 3,102.00 3,250.75
(c) Gross Stage 3 (%) 2.15% 2.21% 2.40% 2.15% 2.40% 2.30%
(d) Net Stage 3 (%) 0.98% 1.01% 1.10% 0.98% 1.10% 1.05%
(e) Capital to risk-weighted assets ratio (CRAR) 19.8% 20.1% 21.3% 19.8% 21.3% 20.6%
(f) Provision coverage ratio 55.0% 54.6% 54.1% 55.0% 54.1% 54.4%
(g) Liquidity coverage ratio 142% 150% 131% 142% 131% 138%
"""


def _by(vals):
    return {(v["kpi"], v["period"]): v for v in vals}


def test_the_lender_kpis_share_the_bank_vocabulary_and_apply_to_lenders_only():
    f = R.FINANCE
    # the results filing's six, and the Ind AS staging of the presentation (the run 6 gap S10, kpireg/nbfc_deck.py)
    assert set(f.kpi_ids) == {"gnpa", "nnpa", "car", "pcr", "lcr", "debt_equity", "stage1_pct", "stage2_pct", "ecl_pct"}
    assert {"gnpa", "nnpa", "car", "pcr"} <= {m.key for m in K.MEASURES["banks"]}             # the same keys as a bank's
    assert {k.id for k in f.kpis if R.RESULTS in k.filed} <= {k for k, _, _, _ in NR.LABELS}
    assert {k.id for k in f.kpis if R.RESULTS not in k.filed} <= {k for k, _, _, _ in __import__("finlit.kpireg.nbfc_deck",
                                                                                               fromlist=["LABELS"]).LABELS}
    assert all(k.applies == R.LENDERS and k.read and k.not_filed for k in f.kpis)
    assert R.find("housing-finance-company")[0] is f and R.for_classification("Finance", "Holding Company") is f
    words = " ".join(f"{k.name} {k.definition} {k.read} {k.not_filed}" for k in f.kpis) + f.note
    assert not re.findall(r"\b(buy|sell|hold|reduce|avoid|accumulate|target|best|multibagger|top pick|overvalued|undervalued)\b", words, re.I)
    assert "Insurance" not in R.PLANNED and not any(p.startswith("Finance") for p in R.PLANNED)


def test_an_nbfcs_ratios_three_quarters_and_never_the_stage_3_amount():
    vals, checks = NR.read([RATIOS], date(2026, 10, 25))
    got = _by(vals)
    assert got[("gnpa", "Q2 FY27")]["value"] == 2.15 and got[("gnpa", "Q2 FY26")]["value"] == 2.40   # the % line, not 3,456.20 crore
    assert got[("nnpa", "Q1 FY27")]["value"] == 1.01 and got[("car", "Q2 FY27")]["value"] == 19.8
    assert got[("pcr", "Q2 FY27")]["value"] == 55.0 and got[("lcr", "Q2 FY27")]["value"] == 142.0
    de = got[("debt_equity", "Q2 FY27")]
    assert de["value"] == 4.12 and de["unit"] == "x" and got[("gnpa", "Q2 FY27")]["unit"] == "%"
    assert checks == {} and len(vals) == 18


def test_net_stage_3_above_gross_drops_both():
    # the half-year columns repeat the quarter's end ratio, as a filing prints them (27 Dec: columns of one date must agree)
    page = HEAD + "Gross Stage 3 (%) 0.50% 2.21% 2.40% 0.50% 2.40% 2.30%\nNet Stage 3 (%) 0.98% 1.01% 1.10% 0.98% 1.10% 1.05%\n"
    vals, checks = NR.read([page], date(2026, 10, 25))
    got = _by(vals)
    assert ("gnpa", "Q2 FY27") not in got and ("nnpa", "Q2 FY27") not in got and checks == {"nnpa above gnpa": 1}


def test_a_holding_company_sees_not_applicable():
    t = S.table(R.FINANCE, [{"symbol": "ZZHOLD", "name": "ZZ Holdings", "basic_industry": "Holding Company"}], [], [], {}, date(2026, 12, 20))
    cells = [c for lst in t["companies"][0]["kpis"].values() for c in lst]
    assert len(cells) == 45 and all(c["reason"] == "not_applicable" for c in cells)          # 9 lender KPIs × 5 quarters
    assert "holding company" in cells[0]["why"].lower()
    assert S.value_text(4.12, "x") == "4.12x"


def test_a_kpi_on_each_companys_own_base_is_never_compared_across_companies():
    # NIM, PCR and credit cost: each lender prints them on its own base (with or without write-offs, average assets or earning assets), so
    # they are read against the company's own past (the coordinator, 21 Dec; data-even's #1954 put lender margins on one basis)
    off = {(i.key, k.id) for i in R.INDUSTRIES for k in i.kpis if not k.comparable}
    assert off == {("banks", "nim"), ("banks", "pcr"), ("banks", "credit_cost"), ("nbfc", "pcr"), ("nbfc", "ecl_pct"),
                   ("insurance", "vnb"), ("insurance", "vnb_margin"),
                   # IT, pharma and cement (A14, #887): the KPIs the registry's own words say each company prints on its own basis
                   ("it", "cc_growth"), ("it", "deal_wins"), ("it", "attrition"), ("it", "utilisation"), ("it", "geo_north_america"),
                   ("it", "geo_europe"), ("pharma", "us_revenue"), ("pharma", "na_revenue"), ("pharma", "india_revenue"), ("pharma", "rnd_pct"), ("pharma", "anda_filed"),
                   ("cement", "volume"), ("cement", "ebitda_per_tonne"), ("cement", "realisation"),
                   # the M6 gaps (the coordinator, 23 Dec): cost per tonne and the BFSI share, each company on its own basis
                   ("cement", "cost_per_tonne"), ("it", "vertical_bfsi"),
                   # Autos and the ten group-5 industries (A13, #887): the KPIs each company defines for itself (test_kpi_registry_887_own_basis_ten)
                   ("autos", "asp"), ("autos", "ev_share"), ("telecom", "arpu"), ("telecom", "churn"), ("steel", "steel_ebitda_t"),
                   ("nonferrous", "nf_ebitda_t"), ("fmcg", "volume_growth"), ("fmcg", "gross_margin"), ("fmcg", "ad_spend_pct"),
                   ("chemicals", "capacity_utilisation"), ("capgoods", "book_to_bill"), ("hotels", "occupancy"), ("hotels", "arr"),
                   ("hotels", "revpar"), ("retail", "ssg"),
                   # six more industries (A13, 23 Dec): each company computes these its own way
                   ("oil", "oil_realisation"), ("petroleum", "grm"), ("hospitals", "arpob"), ("hospitals", "occupancy_beds"),
                   ("construction", "book_to_bill"), ("restaurants", "ssg"),
                   # five more (A13, 23 Dec): a paint maker's volume growth, a payment platform's GMV and users, each on its own definition
                   ("durables", "volume_growth"), ("fintech", "gmv"), ("fintech", "mtu")}
    pub = {k["id"]: k["comparableAcrossCompanies"] for k in R.public(R.BANKS)["kpis"]}
    assert pub["nim"] is False and pub["gnpa"] is True
    assert not any("margin" in k.id for k in R.FINANCE.kpis)            # no lender margin KPI here: #1954's basis does not mix in
