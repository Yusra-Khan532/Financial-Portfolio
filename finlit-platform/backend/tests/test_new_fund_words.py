"""27 Dec 2026 (the coordinator): of 37 schemes in loaded houses without holdings, about 20 are new funds (started 16 Nov to 18 Dec 2026). Their page
said "not loaded yet". A fund house publishes a month's portfolio within 10 days of its end (fund_files.month_due): a fund that started after the newest
month due has no portfolio due yet ("not published yet"); one that started within that month may be in the house's file of that month, so FinLit says
only that it does not have it yet."""
from datetime import date

from finlit.mf import new_fund_why

TODAY = date(2026, 12, 27)          # the newest month due is November 2026 (out by 10 Dec)


def test_a_fund_started_after_the_newest_month_due_has_no_portfolio_published_yet():
    assert new_fund_why(date(2026, 12, 4), TODAY) == "This fund started on 4 Dec 2026: its first monthly portfolio is not published yet."


def test_a_fund_started_within_that_month_is_not_in_finlit_yet():
    assert new_fund_why(date(2026, 11, 27), TODAY) == "This fund started on 27 Nov 2026: its first monthly portfolio is not in FinLit yet."


def test_an_older_fund_or_no_date_keeps_the_usual_words():
    assert new_fund_why(date(2026, 10, 31), TODAY) is None and new_fund_why(None, TODAY) is None


def test_before_the_10th_the_month_before_is_the_newest_due():
    assert new_fund_why(date(2026, 11, 20), date(2026, 12, 5)).endswith("is not published yet.")   # November's portfolios are not out until 10 Dec
