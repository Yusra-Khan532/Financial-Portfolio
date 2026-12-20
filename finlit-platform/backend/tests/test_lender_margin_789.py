"""Task #789 (found by the odd A3 session, 18 Dec 2026): NBFC and financial-institution operating margins read 85-100%, because their operating
profit added the interest cost back, the way a factory's adds back what it pays its lenders. For a lender the interest is the cost of its
business: measured on the stored FY26 results, Power Finance Corporation's margin was 97.2% and Bajaj Finance's 68.0%; after interest they are
37.1% and 33.0%. A bank's operating profit was already after interest; a company that is not a lender is unchanged."""
from finlit import snapshot
from finlit.normalize import statements

OP = statements.PL_FIELDS["operating_profit"]
CR = 1e7


def _row(revenue, interest, expenses, finance, dep, income=None):
    return {"revenueFromOperations": revenue * CR, "interestEarned": interest * CR, "expenses": expenses * CR, "financeCosts": finance * CR,
            "depreciationAndAmortisation": dep * CR, "income": (income or revenue) * CR}


def test_an_nbfc_operating_profit_is_after_interest():
    pfc = _row(115444, 112000, 72659, 69415, 63, income=115527)            # Power Finance Corporation, FY26 (Rs Cr)
    bajaj = _row(81982, 72000, 55924, 28666, 1009, income=81990)           # Bajaj Finance, FY26
    assert statements.lender_row(pfc) and statements.lender_row(bajaj)
    assert round(100 * OP(pfc) / 115444, 1) == 37.1 and round(100 * OP(bajaj) / 81982, 1) == 33.0


def test_a_company_that_is_not_a_lender_keeps_its_margin_before_interest():
    factory = _row(1000, 0, 800, 50, 30)
    assert not statements.lender_row(factory) and OP(factory) == 1000 - (800 - 50 - 30)


def test_a_bank_stays_as_it_was():
    bank = {"interestEarned": 348615 * CR, "income": 495463 * CR, "expenditureExcludingProvisions": 366665 * CR}
    assert OP(bank) == 495463 - 366665


def test_the_providers_before_interest_margin_is_not_shown_for_a_lender():
    assert "operating_margin" in snapshot.NOT_FOR_LENDERS
