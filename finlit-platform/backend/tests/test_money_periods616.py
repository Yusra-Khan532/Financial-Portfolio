"""Task #616 (pack 01, Your money): POST /api/me/money-periods, each holding's change this week, this month and over a year from stored daily prices.
The rule (myinvest/periods.changes) against known series, and the route: signed-in members only, symbols checked, a blank always with its reason."""
from datetime import date, timedelta

import pytest

from finlit.myinvest import periods as mp
from test_auth import app, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401  (fixtures)

URL = "/api/me/money-periods"
TODAY = date(2026, 12, 11)          # a Friday


def series(n_days: int, start: float = 100.0, step: float = 1.0, end: date = TODAY):
    """Weekday closes up to `end`, rising by `step` a day."""
    days, vals, d, v = [], [], end - timedelta(days=n_days), start
    while d <= end:
        if d.weekday() < 5:
            days.append(d.toordinal())
            vals.append(v)
            v += step
        d += timedelta(days=1)
    return days, vals


def test_week_month_and_year_against_the_close_before_each_began():
    days, vals = series(400)
    out = mp.changes(days, vals, TODAY)
    last = vals[-1]
    before_monday = mp._before(days, vals, date(2026, 12, 7).toordinal())       # Friday 4 Dec
    before_first = mp._before(days, vals, date(2026, 12, 1).toordinal())        # Monday 30 Nov
    assert out["asOf"] == "2026-12-11" and out["why"] is None
    assert out["w"] == pytest.approx((last / before_monday - 1) * 100, abs=0.01)
    assert out["m"] == pytest.approx((last / before_first - 1) * 100, abs=0.01)
    assert out["y"] is not None and out["y"] > out["m"] > out["w"] > 0


def test_under_a_year_of_prices_gives_no_year_figure_but_keeps_week_and_month():
    out = mp.changes(*series(60), TODAY)
    assert out["y"] is None and out["w"] is not None and out["m"] is not None


def test_no_close_yet_this_week_reads_zero_not_blank():
    days, vals = series(60, end=date(2026, 12, 4))       # last close Friday; today Monday 7 Dec before any close
    out = mp.changes(days, vals, date(2026, 12, 7))
    assert out["w"] == 0.0


def test_an_old_last_price_is_blank_with_its_reason():
    out = mp.changes(*series(60, end=date(2026, 11, 1)), TODAY)
    assert out["w"] is None and out["m"] is None and out["y"] is None and "2026-10-30" in out["why"]


def test_no_history_says_so():
    assert mp.changes([], [], TODAY)["why"] == "No price history stored yet."


@pytest.fixture
def stub(monkeypatch):
    async def share_series(_app, sym):
        return series(400) if sym == "TCS" else ([], [])
    monkeypatch.setattr(mp, "share_series", share_series)
    monkeypatch.setattr(mp, "today_ist", lambda: TODAY)


async def test_visitors_are_refused(app):  # noqa: F811
    assert (await new_client(app).post(URL, json={"shares": ["TCS"]})).status_code in (401, 403)


async def test_a_member_on_any_plan_gets_each_share_with_a_reason_for_every_blank(app, stub):  # noqa: F811
    c = await signed_in(app, "free616@example.com")
    r = await c.post(URL, json={"shares": ["tcs", "NOSUCH"]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["today"] == "2026-12-11" and set(b["shares"]) == {"TCS", "NOSUCH"}
    assert b["shares"]["TCS"]["w"] is not None and b["shares"]["TCS"]["y"] is not None
    assert b["shares"]["NOSUCH"]["w"] is None and b["shares"]["NOSUCH"]["why"]
    assert r.headers["cache-control"].startswith("private")


async def test_bad_symbols_and_unknown_fields_are_refused(app, stub):  # noqa: F811
    c = await signed_in(app, "free616b@example.com")
    assert (await c.post(URL, json={"shares": ["TCS; DROP"]})).status_code == 422
    assert (await c.post(URL, json={"shares": [], "extra": 1})).status_code == 422


def test_the_closes_run_to_the_latest_quote_so_every_share_has_the_same_day():
    """Task #616 rework (11 Dec 2026): the stored 1-year charts are rebuilt one company at a time, so at night A to K held 11 Dec and the rest 10 Dec and
    one portfolio's week figures mixed two days. Each series now runs to the company's latest quote, the price section 01 shows."""
    behind = series(60, end=date(2026, 12, 10))                     # this company's chart was not rebuilt yet
    q = {"price": 200.0, "previousClose": behind[1][-1], "asOf": "2026-12-11T15:30:00+05:30"}
    days, vals = mp.with_quote(*behind, q)
    assert days[-1] == TODAY.toordinal() and vals[-1] == 200.0 and len(days) == len(behind[0]) + 1
    assert mp.changes(days, vals, TODAY)["asOf"] == "2026-12-11"
    ahead = series(60)                                              # already rebuilt: the quote of the same day replaces that day's close
    d2, v2 = mp.with_quote(*ahead, {**q, "price": ahead[1][-1] + 0.5, "previousClose": ahead[1][-2]})
    assert d2 == ahead[0] and v2[-1] == ahead[1][-1] + 0.5
    assert mp.with_quote(*ahead, {**q, "asOf": "2026-12-09T15:30:00+05:30"}) == ahead      # an older quote changes nothing
    assert mp.with_quote(*ahead, {**q, "price": 9999.0, "previousClose": 9990.0}) == ahead  # a wrong match (far from the stored close) is not used
    assert mp.with_quote(*ahead, None) == ahead and mp.with_quote([], [], q) == ([], [])
    assert mp.with_quote(*ahead, {**q, "asOf": "not a time"}) == ahead


async def test_the_route_uses_the_latest_quote_for_every_share(app, stub, monkeypatch):  # noqa: F811
    from finlit import livequote

    days, vals = series(400)
    now = round(vals[-2] * 1.05, 2)

    async def read(_redis, syms=None):
        return {"TCS": {"price": now, "previousClose": vals[-2], "asOf": "2026-12-11T21:30:00+05:30"}}
    monkeypatch.setattr(livequote, "read", read)
    c = await signed_in(app, "rework616@example.com")
    b = (await c.post(URL, json={"shares": ["TCS"]})).json()
    base = mp._before(days, vals, date(2026, 12, 7).toordinal())
    assert b["shares"]["TCS"]["asOf"] == "2026-12-11" and b["shares"]["TCS"]["w"] == pytest.approx((now / base - 1) * 100, abs=0.01)
    assert b["shares"]["TCS"]["w"] != mp.changes(days, vals, TODAY)["w"]     # the quote's price, not the stored close
