"""The nightly data-integrity audit (finlit/integrity.py): the pure checks, the grading, and one run over a recorded company (no live calls)."""
from datetime import date

import pytest

from finlit import integrity as ig
from test_integration import ingested, make_settings, store  # noqa: F401
from finlit.finedge import FinEdgeClient


def test_price_check_flags_missing_and_far_prices_only():
    assert ig.check_price(100, 110) is None and ig.check_price(100, None) is None
    assert "no price shown" in ig.check_price(None, 55)
    assert "shows 50" in ig.check_price(50, 100)
    assert ig.check_price(81, 100) is None and ig.check_price(79, 100) is not None


def test_basis_check_catches_a_stale_statement_set():
    assert "report stops at 2025-03-31" in ig.check_basis("2025-03-31", "2026-09-30")     # SBFC: consolidated stops Mar 2025
    assert ig.check_basis("2026-09-30", "2026-09-30") is None and ig.check_basis(None, "2026-09-30") is None


def test_identities_catch_a_broken_sum_and_a_lost_eps_sign():
    ok = {"periods": ["FY25"], "rows": {"revenue": [100.0], "expenses": [80.0], "operating_profit": [20.0], "eps": [3.0], "net_profit": [9.0]}}
    assert ig.check_identities(ok) == []
    bad = {"periods": ["FY25", "FY24"], "rows": {"revenue": [100.0, 100.0], "expenses": [80.0, 80.0], "operating_profit": [50.0, 20.0], "eps": [5.14, 2.0], "net_profit": [-17.6, 4.0]}}
    out = ig.check_identities(bad)
    assert len(out) == 2 and "operating profit" in out[0] and "opposite sign" in out[1]


def pl(**rows):
    return {"periods": ["FY26"], "rows": {k: [v] for k, v in rows.items()}}


# one made-up company in each layout a results statement can have: revenue 100, other income 4, interest 12, depreciation 18, exceptional items -3
INSIDE = dict(revenue=100.0, other_income=4.0, total_income=104.0, expenses=80.0, finance_costs=12.0, depreciation=18.0, exceptional_items=-3.0,
              operating_profit=50.0, profit_before_tax=21.0)                                      # interest and depreciation are in the expenses (Ind AS)
OUTSIDE = {**INSIDE, "expenses": 50.0}                                                          # they come off after them
LENDER = {**INSIDE, "operating_profit": 38.0}                                                   # struck after interest, the cost of a lender's business


def test_identities_accept_every_layout_of_a_right_statement():
    assert ig.check_identities(pl(**INSIDE)) == [] and ig.check_identities(pl(**OUTSIDE)) == []
    assert ig.check_identities(pl(**LENDER), lender=True) == [] and ig.check_identities(pl(**INSIDE), lender=True) == []
    # rounding: each line to 0.01
    assert ig.check_identities(pl(**{**INSIDE, "operating_profit": 50.03, "profit_before_tax": 20.98})) == []
    # no profit before tax to read the layout from: the usual one
    assert ig.check_identities(pl(revenue=100.0, expenses=80.0, finance_costs=12.0, depreciation=18.0, operating_profit=50.0)) == []


@pytest.mark.parametrize("layout,lender", [(INSIDE, False), (OUTSIDE, False), (LENDER, True), (INSIDE, True)])
@pytest.mark.parametrize("line", ["operating_profit", "profit_before_tax", "expenses", "revenue"])
@pytest.mark.parametrize("off", [0.4, -0.4, 7.0])
def test_a_made_up_wrong_company_is_caught_in_every_layout(layout, lender, line, off):
    assert ig.check_identities(pl(**{**layout, line: layout[line] + off}), lender=lender)


# a bank: interest 55 and provisions 6 are in the expenses, the provisions are not listed; 0.4 of its profit belongs to associates
BANK = dict(revenue=80.0, other_income=20.0, total_income=100.0, expenses=77.0, finance_costs=55.0, operating_profit=29.0, profit_before_tax=23.4)
INSURER = dict(revenue=900.0, total_income=900.0, expenses=850.0, profit_before_tax=46.0, net_profit=44.0, eps=5.0)      # 4 goes to the policyholders


def test_a_bank_and_an_insurer_are_read_in_their_own_layout():
    assert ig.check_identities(pl(**BANK), lender=True) == [] and ig.check_identities(pl(**INSURER)) == []
    assert ig.check_identities(pl(**{**BANK, "operating_profit": 22.0}), lender=True) == []       # provisions written back


@pytest.mark.parametrize("wrong", [{"profit_before_tax": 26.0}, {"expenses": 70.0}, {"total_income": 110.0}, {"operating_profit": 46.0}, {"operating_profit": 12.0},
                                   {"operating_profit": 0.29}])
def test_a_made_up_wrong_bank_is_caught(wrong):
    assert ig.check_identities(pl(**{**BANK, "exceptional_items": 0.0, **wrong}), lender=True)
    # without its exceptional items a wrong operating profit is still caught; a gap in the profit before tax is named, neither right nor wrong
    y = ig.read_identities(pl(**{**BANK, **wrong}), lender=True)[0]
    assert y["problems"] if "operating_profit" in wrong else (y["notChecked"].startswith("a bank's exceptional items are not stored") and not y["problems"])


def test_a_banks_gap_is_named_with_its_size():
    y = ig.read_identities(pl(**{**BANK, "profit_before_tax": 16.0}), lender=True)[0]
    assert "is 7.00 crore under its stored lines" in y["notChecked"] and y["layout"] == "bank"


def test_a_wrong_insurer_is_caught_by_the_sign_of_its_eps_only():
    assert ig.check_identities(pl(**{**INSURER, "eps": -5.0})) and ig.check_identities(pl(**{**INSURER, "profit_before_tax": 10.0})) == []


def test_a_period_that_cannot_be_read_is_not_checked_neither_right_nor_wrong():
    ins = ig.read_identities(pl(**INSURER))[0]
    assert (ins["layout"], ins["problems"]) == ("insurer", []) and "policyholders" in ins["notChecked"]
    bare = ig.read_identities(pl(revenue=100.0, net_profit=9.0))[0]
    assert (bare["layout"], bare["problems"], bare["notChecked"]) == ("not known", [], "no expenses are stored")
    half = ig.read_identities(pl(revenue=100.0, expenses=80.0))[0]
    assert half["notChecked"].startswith("neither a profit before tax nor an operating profit")
    assert [ig.read_identities(pl(**x), lender=y)[0]["layout"] for x, y in ((INSIDE, False), (OUTSIDE, False), (LENDER, True), (BANK, True))] == ["ordinary", "outside", "lender", "bank"]
    assert ig.identities_line([ins, bare]) == (None, "2 of 2 years: an insurer's statement: the policyholders' surplus is not stored")
    two = ig.read_identities({"periods": ["FY25", "FY26"], "rows": {k: [v, v] for k, v in {**INSIDE, "operating_profit": 40.0}.items()}})
    assert ig.identities_line(two)[0].endswith("(and 1 more)") and ig.identities_line(two)[1] is None


def test_a_company_that_is_no_lender_may_not_leave_its_interest_out():
    out = ig.check_identities(pl(**LENDER))
    assert len(out) == 1 and "FY26: operating profit 38 but revenue 100 less expenses 80, with finance costs 12 and depreciation 18 added back, is 50.00" in out[0]


def test_other_income_shown_again_as_revenue_stays_visible():
    # no sales: revenue is the other income once more, and the operating profit was struck on revenue of zero
    out = ig.check_identities(pl(revenue=1.9, other_income=1.9, total_income=1.9, expenses=3.89, finance_costs=3.02, operating_profit=-0.86, profit_before_tax=-1.99))
    assert len(out) == 1 and out[0].endswith("is 1.03 (its revenue is its other income shown again)")


def test_declared_results_older_than_three_days_must_not_still_be_updating():
    today, q = date(2026, 10, 26), date(2026, 9, 30)
    assert ig.check_declared(date(2026, 10, 20), q, "2026-06-30", today) is not None
    assert ig.check_declared(date(2026, 10, 24), q, "2026-06-30", today) is None          # inside the grace days
    assert ig.check_declared(date(2026, 10, 20), q, "2026-09-30", today) is None          # figures are in


def test_risk_figures_are_required_once_a_year_of_prices_exists():
    assert ig.check_risk(300, None, 12.0) is not None and ig.check_risk(300, 20.0, 12.0) is None and ig.check_risk(100, None, None) is None


def test_grading_and_wording():
    assert ig.grade(40, 0) == "green" and ig.grade(40, 2) == "amber" and ig.grade(40, 9) == "red"
    c = ig.make_check("price", 10, ["A: x"] * 5)
    assert c["level"] == "red" and "5 of 10" in c["message"] and c["examples"]
    assert ig.overall([ig.make_check("price", 5, []), c]) == "red"
    assert ig.make_check("risk", 0, [])["level"] == "green"


@pytest.mark.integration
async def test_audit_runs_over_a_recorded_company_and_stores_its_result(ingested):  # noqa: F811
    store = ingested
    async with store.pool.acquire() as conn:
        price = await conn.fetchval("SELECT price::float8 FROM scores WHERE symbol = 'RELIANCE' AND model = 'v1' LIMIT 1")
        await conn.execute("INSERT INTO listing_quotes (symbol, price, updated_at) VALUES ('RELIANCE', $1, now()) ON CONFLICT (symbol) DO UPDATE SET price = EXCLUDED.price, updated_at = now()", price * 2)
    async with FinEdgeClient(make_settings()) as client:
        res = await ig.audit(store, client, sample=5)
    by = {c["key"]: c for c in res["checks"]}
    assert by["price"]["bad"] == 1 and by["price"]["level"] in ("amber", "red") and res["sampled"] >= 1
    assert by["basis"]["bad"] == 0 and by["declared"]["checked"] == 0
    assert (await ig.last_result(store.pool))["at"] == res["at"]
