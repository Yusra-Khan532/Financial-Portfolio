"""FinLit AI plan D2 part 2 (task #835): cost and rate sensitivity, checked by hand; the cost lines kept from the filing."""
import pytest

from finlit.ask import sensitivity as S
from finlit.mcp.schema import ArgError
from finlit.mcp.gateway import ToolError
from finlit.normalize import statements as ST


def test_the_cost_lines_are_kept_from_the_filing():
    row = {"costOfMaterialsConsumed": 4e9, "purchasesOfStockInTrade": 1e9, "changesInInventories": -5e8, "employeeBenefitExpense": 1e9,
           "otherExpenses": 2e9, "interestEarned": None}
    assert ST.PL_FIELDS["materials_cost"](row) == 450.0 and ST.PL_FIELDS["employee_cost"](row) == 100.0 and ST.PL_FIELDS["other_expenses"](row) == 200.0
    assert ST.PL_FIELDS["interest_earned"](row) is None and ST.PL_FIELDS["materials_cost"]({}) is None
    assert ST.BS_FIELDS["advances"]({"advances": 1e11}) == 10000.0


def test_cost_sums_by_hand():
    # revenue 1,000, operating profit 200 (20%), materials 500; crude +10%, 40% linked, none passed on
    r = S.cost_sums(1000, 200, 500, 10, 40, 0)
    assert r["costSharePct"] == 50.0 and r["costChangeCr"] == 20.0 and r["newOperatingProfitCr"] == 180.0
    assert r["operatingProfitChangePct"] == -10.0 and r["marginAfterPct"] == 18.0 and r["marginChangeBps"] == -200
    half = S.cost_sums(1000, 200, 500, 10, 40, 50)            # half passed on: revenue +10, profit 190 of 1,010
    assert half["pricePassedOnCr"] == 10.0 and half["newOperatingProfitCr"] == 190.0 and half["marginAfterPct"] == round(190 / 1010 * 100, 2)


def test_rate_sums_by_hand():
    # loans 10,000 (interest 900: 9%), funds 12,000 (interest 600: 5%); -25 bp, 40% of loans and 20% of funds reprice
    r = S.rate_sums(10000, 12000, 900, 600, -25, 40, 20)
    assert r["interestEarnedChangeCr"] == -10.0 and r["interestPaidChangeCr"] == -6.0 and r["netInterestIncomeChangeCr"] == -4.0
    assert r["netInterestIncomeCr"] == 300 and r["netInterestIncomeChangePct"] == round(-4 / 300 * 100, 2)
    assert r["impliedYieldPct"] == 9.0 and r["impliedCostOfFundsPct"] == 5.0


def test_latest_takes_the_newest_year_with_every_figure():
    t = {"periods": ["FY24", "FY25", "FY26"], "rows": {"revenue": [1, 2, 3], "materials_cost": [1, 2, None]}}
    assert S.latest(t, ["revenue", "materials_cost"]) == ("FY25", {"revenue": 2, "materials_cost": 2})
    assert S.latest({"periods": ["FY26"], "rows": {"revenue": [3]}}, ["revenue", "materials_cost"])[0] is None


class Gw:
    def __init__(self, yearly):
        self.yearly = yearly

    async def json(self, path, params=None, **k):
        return {"yearly": self.yearly}


async def test_the_tools_show_every_step_and_ask_for_what_the_filing_does_not_state():
    gw = Gw({"pl": {"periods": ["FY26"], "rows": {"revenue": [1000], "operating_profit": [200], "materials_cost": [500]}}})
    out = await S.cost_sensitivity(gw, {"symbol": "ASIANPAINT", "change_pct": 10, "linked_share_pct": 40})
    assert out.data["result"]["marginChangeBps"] == -200 and len(out.data["steps"]) == 5 and "not a forecast" in out.notes[0]
    assert out.data["steps"][2] == "Cost change = ₹500.00 cr x 40% x +10% = ₹20.00 cr."
    with pytest.raises(ArgError, match="assumption"):
        await S.cost_sensitivity(gw, {"symbol": "ASIANPAINT", "change_pct": 10})
    with pytest.raises(ToolError):
        await S.cost_sensitivity(Gw({"pl": {"periods": ["FY26"], "rows": {"revenue": [1000]}}}), {"symbol": "X", "change_pct": 10, "linked_share_pct": 40})
    bank = Gw({"pl": {"periods": ["FY26"], "rows": {"interest_earned": [900], "finance_costs": [600]}},
               "bs": {"periods": ["FY26"], "rows": {"advances": [10000], "deposits": [11000], "borrowings": [1000]}}})
    r = await S.rate_sensitivity(bank, {"symbol": "HDFCBANK", "change_bps": -25, "loans_repricing_pct": 40, "funds_repricing_pct": 20})
    assert r.data["measured"]["fundsCr"] == 12000 and r.data["result"]["netInterestIncomeChangeCr"] == -4.0 and len(r.data["steps"]) == 5
    with pytest.raises(ArgError):
        await S.rate_sensitivity(bank, {"symbol": "HDFCBANK", "change_bps": -25, "loans_repricing_pct": 40})
