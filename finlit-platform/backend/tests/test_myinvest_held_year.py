"""The 1-year figure of a list is what today's quantities did over the year (developer file, 25 Dec 2026)."""
from finlit.myinvest import calc


def test_same_quantities_all_year():
    # 100 rupees became 200 (+100%) and 100 rupees became 50 (-50%): 200 then, 250 now
    assert round(calc.held_year([100.0, -50.0], [200.0, 50.0]), 6) == 25.0
    assert round(calc.weighted_mean([100.0, -50.0], [200.0, 50.0]), 6) == 70.0        # the old way read 70%


def test_holdings_without_a_year_or_a_value_are_left_out():
    assert round(calc.held_year([10.0, None, 40.0], [110.0, 500.0, 0.0]), 6) == 10.0
    assert calc.held_year([None], [100.0]) is None
