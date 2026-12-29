"""22 Dec 2026 (for #899, A3-odd-2 on live cd3b24f): IRFC served with operating profit BEFORE interest (Sep 2026: 7,819.58 on revenue 7,866.41,
a 98.7% margin against 24.0% after interest), though #2179 restates lenders at read time. Not the date condition: IRFC failed the lender test.
statements.lender_row asks for "interest earned" at least half of revenue, and IRFC's income is lease income, so its rows were not a lender's,
its summary said iqInputs.lender false, and lender_basis.stale skipped it.

Now a company the provider files as a lender kind (statements.LENDER_SECTORS: NBFC, Financial Institution, Housing Finance Company, Microfinance)
whose interest is at least FINANCIER_SHARE of its expenses is a lender at build time (its rows marked), and its report stored before this rule is
restated after interest when served, then rebuilt once by the normal job. Authum (AIIL) and Bengal & Assam (BENGALASM) are filed as generic
"Financial Services" (investment and holding companies; Bengal & Assam consolidates manufacturers), so their interest stays financing."""
from finlit.normalize import lender_basis as LB
from finlit.normalize import statements as S
from finlit import snapshot
from finlit.store import Store

# the stored quarter of each (crore), as live on 22 Dec 2026 (batch financials, standalone)
IRFC_Q = {"period_end": "2026-09-30", "revenueFromOperations": 78664100000.0, "expenses": 59659800000.0, "financeCosts": 59170800000.0,
          "depreciationAndAmortisation": 20700000.0, "otherIncome": 580500000.0}
AIIL_Q = {"period_end": "2026-09-30", "revenueFromOperations": 6808600000.0, "expenses": 1852500000.0, "financeCosts": 618800000.0,
          "depreciationAndAmortisation": 96800000.0}
BENGAL_Q = {"period_end": "2026-09-30", "revenueFromOperations": 7378400000.0, "expenses": 5851500000.0, "financeCosts": 122400000.0,
            "depreciationAndAmortisation": 166300000.0}


def test_irfc_is_a_lender_by_its_kind_and_its_operating_profit_is_after_interest():
    assert not S.lender_row(IRFC_Q)                                                     # the interest test alone misses it (lease income)
    assert S.financier("Financial Institution", [IRFC_Q])
    marked = {**IRFC_Q, "_lender": True}
    assert S.lender_row(marked)
    assert round(S._operating_profit(IRFC_Q), 2) == 7819.58                            # before: interest added back
    assert round(S._operating_profit(marked), 2) == 1902.5                             # after interest: 7,866.41 - (5,965.98 - 2.07)


def test_generic_financial_services_and_a_small_interest_share_are_not_lenders_by_kind():
    assert not S.financier("Financial Services", [AIIL_Q])                              # Authum: an investment company
    assert not S.financier("Financial Services", [BENGAL_Q])                            # Bengal & Assam: a holding company with manufacturers
    assert not S.financier("Non Banking Financial Company (NBFC)", [{**BENGAL_Q}])      # an NBFC whose interest is 2% of its expenses
    assert S.financier("Housing Finance Company", [{**AIIL_Q}])                         # 33% of expenses: qualifies for a lender kind
    card = {"period_end": "2026-09-30", "revenueFromOperations": 1.0e10, "expenses": 8.0e9, "financeCosts": 1.48e9}   # SBICARD-like: 18.5%
    hold = {"period_end": "2026-09-30", "revenueFromOperations": 1.0e9, "expenses": 8.0e8, "financeCosts": 2.9e7}     # AVONMORE-like: 3.6%
    assert S.financier("Non Banking Financial Company (NBFC)", [card]) and not S.financier("Non Banking Financial Company (NBFC)", [hold])


def test_the_build_marks_irfcs_rows(reliance_bundle):
    b = {**reliance_bundle, "profile": {**(reliance_bundle.get("profile") or {}), "sector": "Financial Institution"},
         "pl_quarterly": {"financials": [IRFC_Q]}, "pl_annual": {"financials": [{**IRFC_Q, "period_end": "2026-03-31"}]}}
    s = snapshot.build(b)
    assert s["summary"]["iqInputs"]["lender"] is True and s["summary"]["meta"]["lenderRule"] == snapshot.LENDER_RULE
    assert s["financials"]["quarterly"]["pl"]["rows"]["operating_profit"][-1] == 1902.5


def _stored(sector, lender=False, rule=None, fin=5917.08):
    summary = {"meta": {"generatedAt": "2026-12-20T11:25:00+00:00", **({"lenderRule": rule} if rule else {})}, "profile": {"sector": sector},
               "iqInputs": {"lender": lender}, "keyMetrics": [{"key": "operating_margin", "value": 98.7}]}
    pl = {"periods": ["Sep 2026"], "rows": {"revenue": [7866.41], "expenses": [5965.98], "finance_costs": [fin], "depreciation": [2.07],
                                           "operating_profit": [round(7866.41 - (5965.98 - fin - 2.07), 2)]}}
    return summary, {"quarterly": {"pl": pl}, "yearly": {"pl": pl}}


def test_a_stored_irfc_report_is_restated_after_interest_when_served():
    summary, fin = _stored("Financial Institution")
    assert LB.stale(summary) and LB.by_kind(summary) and LB.needs(summary, fin)
    out = LB.restate_sections({"summary": summary, "financials": fin})
    assert out["financials"]["quarterly"]["pl"]["rows"]["operating_profit"] == [1902.5]
    assert [m["key"] for m in out["summary"]["keyMetrics"]] == []                       # the provider's before-interest margin taken out


def test_no_restatement_for_a_generic_kind_a_small_share_or_a_report_built_under_the_rule():
    for summary, fin in (_stored("Financial Services"), _stored("Non Banking Financial Company (NBFC)", fin=50.0),
                         _stored("Financial Institution", rule=LB.LENDER_RULE)):
        out = LB.restate_sections({"summary": summary, "financials": fin})
        assert out["financials"] is fin


def test_the_rule_numbers_agree_and_the_rebuild_asks_each_once():
    assert LB.LENDER_RULE == snapshot.LENDER_RULE
    assert "lenderRule" in Store.LENDER_STALE and "'Financial Institution'" in Store.LENDER_STALE


# The six lender kinds measured live on 22 Dec 2026 that were served before interest (finance costs over expenses, latest quarter). The bar,
# FINANCIER_SHARE (10%), splits them as decided: the four lenders move after interest, the two investment companies stay before it. A change of
# the bar that moves any of them fails here.
SIX = {"IRFC": ("Financial Institution", 0.992, True), "IFCI": ("Financial Institution", 0.295, True),
       "SBICARD": ("Non Banking Financial Company (NBFC)", 0.185, True), "VIJIFIN": ("Non Banking Financial Company (NBFC)", 0.133, True),
       "AVONMORE": ("Non Banking Financial Company (NBFC)", 0.036, False), "DHUNINV": ("Non Banking Financial Company (NBFC)", 0.060, False)}


def test_the_six_measured_cases_against_the_bar():
    assert S.FINANCIER_SHARE == 0.1
    got = {sym: S.financier(sector, [{"period_end": "2026-09-30", "revenueFromOperations": 2.0e9, "expenses": 1.0e9, "financeCosts": share * 1.0e9}])
           for sym, (sector, share, _) in SIX.items()}
    assert got == {sym: want for sym, (_, _, want) in SIX.items()}


# A3-odd-2's guard: a stored operating profit that is NOT revenue - (expenses - finance costs - depreciation) is not restated, so a period
# already after interest never loses its interest twice. The stored tables of IFCI (consolidated) and SBI Card (standalone), as live on
# 22 Dec 2026 (cd3b24f). IFCI's quarters are exactly the old formula (Sep 2026: 733.04 - (327.22 - 96.46 - 19.59) = 521.87, a 71.2% margin
# before interest, 58.0% after); SBI Card's FY25 was built after interest (2,162.57 = 18,072.22 - (16,056.47 - 146.82)) and stays as it is.
IFCI_PL = {"periods": ["Mar 2026", "Jun 2026", "Sep 2026"],
           "rows": {"revenue": [470.43, 327.06, 733.04], "expenses": [439.04, 262.44, 327.22], "finance_costs": [102.15, 103.75, 96.46],
                    "depreciation": [22.63, 20.22, 19.59], "operating_profit": [156.17, 188.59, 521.87]}}
SBICARD_PL = {"periods": ["FY24", "FY25", "FY26"],
              "rows": {"revenue": [16968.42, 18072.22, 19899.63], "expenses": [14251.7, 16056.47, 17794.43], "finance_costs": [2595.22, 3178.4, 3071.58],
                       "depreciation": [196.75, 146.82, 136.25], "operating_profit": [5508.7, 2162.57, 5313.03]}}


def test_ifci_shaped_periods_lose_their_interest_once():
    out, done = LB.restate_table(IFCI_PL)
    assert done == ["Mar 2026", "Jun 2026", "Sep 2026"]
    assert out["rows"]["operating_profit"] == [54.02, 84.84, 425.41]                   # Sep 2026: 58.0% of revenue, after interest
    again, done2 = LB.restate_table(out)                                                # a restated table no longer matches the old formula
    assert done2 == [] and again is out


def test_sbicard_shaped_a_year_already_after_interest_is_left_alone():
    out, done = LB.restate_table(SBICARD_PL)
    assert done == ["FY24", "FY26"]                                                     # FY24 within the 2-decimal tolerance (5,508.69)
    assert out["rows"]["operating_profit"] == [2913.48, 2162.57, 2241.45]              # FY25 untouched: never 2,162.57 - 3,178.40


def test_the_build_subtracts_interest_once_for_a_marked_row():
    raw = {"period_end": "2026-09-30", "revenueFromOperations": 7330400000.0, "expenses": 3272200000.0, "financeCosts": 964600000.0,
           "depreciationAndAmortisation": 195900000.0}                                  # IFCI's Sep 2026, in rupees
    assert round(S._operating_profit(raw), 2) == 5218.7 / 10                           # unmarked: before interest, 521.87
    assert round(S._operating_profit({**raw, "_lender": True}), 2) == 425.41           # marked: revenue - (expenses - depreciation), once


def test_a_stored_ifci_and_sbicard_report_restated_when_served_never_twice():
    for sector, pl, want in (("Financial Institution", IFCI_PL, [54.02, 84.84, 425.41]),
                             ("Non Banking Financial Company (NBFC)", SBICARD_PL, [2913.48, 2162.57, 2241.45])):
        summary = {"meta": {"generatedAt": "2026-12-21T16:11:47+00:00", "lenderOp": 1}, "profile": {"sector": sector}, "iqInputs": {"lender": False},
                   "keyMetrics": [{"key": "operating_margin", "value": 71.2}]}
        fin = {"quarterly": {"pl": pl}, "yearly": {"pl": pl}}
        assert LB.needs(summary, fin)
        out = LB.restate_sections({"summary": summary, "financials": fin})
        assert out["financials"]["quarterly"]["pl"]["rows"]["operating_profit"] == want
        assert LB.restate_sections({"summary": summary, "financials": out["financials"]})["financials"]["quarterly"]["pl"]["rows"]["operating_profit"] == want
