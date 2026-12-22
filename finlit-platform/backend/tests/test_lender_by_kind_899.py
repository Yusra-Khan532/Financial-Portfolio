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
