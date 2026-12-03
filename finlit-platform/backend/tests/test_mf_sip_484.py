"""Task #484 (team, 1 Dec 2026: "remove this calculator from here. just add it as a calculated column in mutual fund and mutual fund screener section and
also in reports"; founder: the report is a fund's own page). The fund page's payload carries the SIP return (XIRR) over 3 and 5 years, the same stored
figures as the list and the screener (mf_schemes.sip3y / sip5y), and every blank says why."""

import inspect
from datetime import date

from finlit import mf


def row(**k):
    base = {"sip3y": 14.234, "sip5y": 16.7891, "option_class": "Growth", "active": True, "nav_date": date(2026, 12, 2)}
    return {**base, **k}


def test_a_growth_option_shows_both_figures_rounded_with_the_nav_date():
    b = mf.sip_block(row())
    assert b == {"3y": {"value": 14.23, "why": None}, "5y": {"value": 16.79, "why": None}, "asOf": "2026-12-02"}


def test_an_idcw_option_says_why_it_has_none():
    b = mf.sip_block(row(sip3y=None, sip5y=None, option_class="IDCW"))
    for k in ("3y", "5y"):
        assert b[k]["value"] is None and "IDCW" in b[k]["why"] and "payout" in b[k]["why"]


def test_a_young_growth_option_names_the_months_it_needs():
    b = mf.sip_block(row(sip5y=None))
    assert b["3y"]["value"] == 14.23
    assert b["5y"]["value"] is None and "60 months" in b["5y"]["why"]
    assert "36 months" in mf.sip_block(row(sip3y=None))["3y"]["why"]


def test_a_scheme_that_stopped_says_so():
    b = mf.sip_block(row(sip3y=None, sip5y=None, active=False))
    assert "no longer publishes" in b["3y"]["why"]


def test_the_fund_page_payload_carries_it_and_the_row_has_the_columns():
    assert '"sip": sip_block(row)' in inspect.getsource(mf.detail_payload)
    assert "sip3y, sip5y" in mf.LIST_COLS   # _scheme() selects LIST_COLS, so the fund page's row has both figures
