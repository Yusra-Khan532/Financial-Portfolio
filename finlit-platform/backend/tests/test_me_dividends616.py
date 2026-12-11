"""Task #616 (pack 05, Dividends): POST /api/me/dividends, each company's dividends with an ex-date from 1 April of this financial year to 120 days
ahead, from the stored corporate actions. The rule (myinvest/dividends.pick), the year (fy_start, fy_label) and the route: signed-in members only,
symbols checked, a company with no stored actions listed as missing, never cached."""
from datetime import date

import pytest

from finlit.myinvest import dividends as dv
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

URL = "/api/me/dividends"
TODAY = date(2026, 12, 11)
ACTIONS = [
    {"date": "2027-01-16", "type": "interim_dividend", "title": "Interim dividend", "amount": 11.0, "adjustedAmount": 11.0},
    {"date": "2026-10-16", "type": "interim_dividend", "title": "Interim dividend", "amount": 10.0, "adjustedAmount": 10.0},
    {"date": "2026-10-16", "type": "interim_dividend", "title": "Interim dividend", "amount": 10.0, "adjustedAmount": 10.0},   # sent twice by the source
    {"date": "2026-09-20", "type": "split", "title": "Split 10:2", "ratio": "10:2"},
    {"date": "2026-06-04", "type": "final_dividend", "title": "Final dividend", "amount": 30.0, "adjustedAmount": 6.0},
    {"date": "2026-03-20", "type": "special_dividend", "title": "Special dividend", "amount": 66.0, "adjustedAmount": 13.2},     # last financial year
    {"date": "2026-07-01", "type": "buyback", "title": "Buyback", "amount": 4150.0},
    {"date": "2027-06-01", "type": "final_dividend", "title": "Final dividend", "amount": 25.0},                                # beyond 120 days
    {"date": "bad", "type": "final_dividend", "amount": 1.0}, "junk",
]


def test_the_financial_year_runs_from_1_april():
    assert dv.fy_start(date(2026, 12, 11)) == date(2026, 4, 1) and dv.fy_label(date(2026, 12, 11)) == "FY27"
    assert dv.fy_start(date(2027, 3, 31)) == date(2026, 4, 1) and dv.fy_label(date(2027, 3, 31)) == "FY27"
    assert dv.fy_start(date(2026, 4, 1)) == date(2026, 4, 1) and dv.fy_label(date(2026, 4, 1)) == "FY27"
    assert dv.fy_label(date(2026, 3, 31)) == "FY26"


def test_pick_keeps_this_years_and_announced_dividends_once_with_both_amounts():
    out = dv.pick(ACTIONS, dv.fy_start(TODAY), date(2027, 4, 10))
    assert out["dividends"] == [
        {"date": "2026-06-04", "type": "final_dividend", "amount": 30.0, "adjusted": 6.0},
        {"date": "2026-10-16", "type": "interim_dividend", "amount": 10.0, "adjusted": 10.0},
        {"date": "2027-01-16", "type": "interim_dividend", "amount": 11.0, "adjusted": 11.0},
    ]
    assert dv.pick([], dv.fy_start(TODAY), TODAY) == {"dividends": []}
    assert dv.pick([{"date": "2026-05-01", "type": "final_dividend", "amount": 0}], dv.fy_start(TODAY), TODAY)["dividends"] == []   # no amount, no row


@pytest.fixture
def stub(monkeypatch):
    async def company_actions(_app, sym):
        return ACTIONS if sym == "TCS" else [] if sym == "NODIV" else None
    monkeypatch.setattr(dv, "company_actions", company_actions)
    monkeypatch.setattr(dv, "today_ist", lambda: TODAY)


async def test_visitors_are_refused(app):  # noqa: F811
    assert (await new_client(app).post(URL, json={"symbols": ["TCS"]})).status_code in (401, 403)


async def test_a_member_on_any_plan_gets_each_company_and_the_missing_ones(app, stub):  # noqa: F811
    c = await signed_in(app, "div616@example.com")
    r = await c.post(URL, json={"symbols": ["tcs", "NODIV", "NOSUCH"]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["today"] == "2026-12-11" and b["fyStart"] == "2026-04-01" and b["fy"] == "FY27" and b["ahead"] == 120
    assert [d["date"] for d in b["companies"]["TCS"]["dividends"]] == ["2026-06-04", "2026-10-16", "2027-01-16"]
    assert b["companies"]["NODIV"] == {"dividends": []}
    assert b["missing"] == ["NOSUCH"]
    assert r.headers["cache-control"].startswith("private")


async def test_bad_symbols_and_unknown_fields_are_refused(app, stub):  # noqa: F811
    c = await signed_in(app, "div616b@example.com")
    assert (await c.post(URL, json={"symbols": ["TCS; DROP"]})).status_code == 422
    assert (await c.post(URL, json={"symbols": [], "extra": 1})).status_code == 422
