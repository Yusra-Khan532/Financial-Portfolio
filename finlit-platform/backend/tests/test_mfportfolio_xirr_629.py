"""Task #629 (team, 8 Dec 2026): "we need to have xirr calculator here and whenever user clicks on add and he/she adds the information then xirr shall be
calculated automatically as this is a self calculated thing and it shall calcualte in background and show the value just like in other platforms".

The MF portfolio's XIRR: every buy out on its date, every sale (first in, first out) in on its date, the value now in at the latest NAV; worked out on every
read of the list, so it follows each add, edit and delete; a dash with its reason (and a short code for the table) when it cannot be worked out; the list's
XIRR over every fund that has its cash flows. The maths against known answers (a spreadsheet's XIRR), then the endpoints against real Postgres and Redis."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from finlit.mfportfolio import book, calc
from test_auth import PW, anon, app, make_admin, new_client, signed_in  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401
from test_mfportfolio_api import BASE, NAV_DATE, URL, schemes  # noqa: F401

D = date.fromisoformat


def line(i, side, units, amount, d, pf="main"):
    return {"id": i, "side": side, "units": Decimal(str(units)), "invested": None if amount is None else Decimal(str(amount)), "bought_on": d, "pf": pf}


def held(lines, pf=None):
    """A holding as api.holdings_of makes it: what is left of each buy (the units and cost) and the buys and sales (the XIRR)."""
    return {"id": "h", "code": 1, "folio": "", "lots": book.open_lots(lines, pf), "flows": book.cash_lines(lines, pf)}


def scheme(nav, nav_date):
    return {"nav": nav, "nav_date": nav_date, "active": True}


def solve(flows):
    """An independent XIRR (bisection on the yearly rate), to check the page's figure against."""
    t0 = min(d for d, _ in flows)
    npv = lambda r: sum(a / (1 + r) ** ((d - t0) / 365) for d, a in flows)   # noqa: E731
    lo, hi = -0.99, 10.0
    for _ in range(300):
        mid = (lo + hi) / 2
        if npv(lo) * npv(mid) <= 0:
            hi = mid
        else:
            lo = mid
    return (lo + hi) / 2 * 100


# ------------------------------------------------------------------------------------------------------------------ the maths

def test_buys_out_sales_in_and_the_value_now_in_match_the_spreadsheet_example():
    # Excel's own XIRR example: -10,000 on 1 Jan 2008; +2,750 on 1 Mar 2008; +4,250 on 30 Oct 2008; +3,250 on 15 Feb 2009; +2,750 on 1 Apr 2009 = 37.34%.
    # Here: 100 units bought for 10,000; three sales (20, 30 and 25 units, for what they fetched); 25 units left at a NAV of 110 = 2,750 on the NAV date.
    lines = [line("b", "buy", 100, 10000, D("2008-01-01")), line("s1", "sell", 20, 2750, D("2008-03-01")), line("s2", "sell", 30, 4250, D("2008-10-30")),
             line("s3", "sell", 25, 3250, D("2009-02-15"))]
    v = calc.value_holding(held(lines), scheme(110.0, D("2009-04-01")), D("2009-04-01"))
    assert v["current"] == 2750.0 and v["units"] == 25.0
    assert v["xirr"] == pytest.approx(37.34, abs=0.01) and v["xirrKind"] == "xirr" and v["xirrWhy"] is None and v["xirrCode"] is None
    assert v["xirrDays"] == (D("2009-04-01") - D("2008-01-01")).days


def test_two_buys_and_a_known_answer():
    # -10,000 on 1 Jan 2022, -10,000 on 1 Jan 2023, +25,000 on 1 Jan 2024: 25000x² - 10000x - 10000 = 0 with x = 1/(1+r) gives r = 15.83% a year
    lines = [line("a", "buy", 100, 10000, D("2022-01-01")), line("b", "buy", 100, 10000, D("2023-01-01"))]
    v = calc.value_holding(held(lines), scheme(125.0, D("2024-01-01")), D("2024-01-01"))
    assert v["xirr"] == pytest.approx(15.83, abs=0.01) and v["xirrKind"] == "xirr"


def test_a_buy_under_a_year_old_has_its_xirr_now_and_says_how_long():
    # 10,000 on 29 Apr 2026 worth 10,500 on 29 Oct 2026 (183 days): (1.05)^(365/183) - 1 = 10.22% a year, the CAGR of one buy
    v = calc.value_holding(held([line("a", "buy", 100, 10000, D("2026-04-29"))]), scheme(105.0, D("2026-10-29")), D("2026-10-29"))
    assert v["xirr"] == pytest.approx((1.05 ** (365 / 183) - 1) * 100, abs=0.01) and v["xirrKind"] == "cagr" and v["xirrDays"] == 183


def test_a_loss_is_a_negative_rate():
    v = calc.value_holding(held([line("a", "buy", 100, 10000, D("2025-10-29"))]), scheme(90.0, D("2026-10-29")), D("2026-10-29"))
    assert v["xirr"] == pytest.approx(-10.0, abs=0.01)


@pytest.mark.parametrize("lines,nav,nav_date,code,frag", [
    ([line("a", "buy", 10, 100, D("2026-10-25"))], 12.0, D("2026-10-29"), "short", "under a week"),                       # 4 days: too short for a yearly rate
    ([line("a", "buy", 10, 100, D("2026-10-29"))], 12.0, D("2026-10-29"), "short", "under a week"),                       # bought on the NAV date
    ([line("a", "buy", 10, 100, None)], 12.0, D("2026-10-29"), "no_date", "date of this buy"),
    ([line("a", "buy", 10, 100, D("2025-01-01")), line("b", "buy", 5, 50, None)], 12.0, D("2026-10-29"), "no_date", "date of every buy"),
    ([line("a", "buy", 10, 100, D("2025-01-01")), line("s", "sell", 5, 60, None)], 12.0, D("2026-10-29"), "no_date", "every buy and sale"),
    ([line("a", "buy", 10, None, D("2025-01-01"))], 12.0, D("2026-10-29"), "no_price", "buy NAV of this buy"),
    ([line("a", "buy", 10, 100, D("2025-01-01"))], None, None, "no_nav", "no value now"),
    ([line("a", "buy", 10, 100, D("2026-11-01"))], 12.0, D("2026-10-29"), "future", "after the latest NAV"),
    ([line("a", "buy", 10, 0, D("2025-01-01"))], 12.0, D("2026-10-29"), "nothing_paid", "Nothing was paid"),
    ([line("a", "buy", 1, 100, D("2026-10-20"))], 1000000.0, D("2026-10-29"), "no_fit", "No yearly rate fits"),         # 100 to 10 lakh in 9 days: no rate fits
])
def test_no_xirr_says_why_with_a_short_code(lines, nav, nav_date, code, frag):
    v = calc.value_holding(held(lines), scheme(nav, nav_date), D("2026-10-29"))
    assert v["xirr"] is None and v["xirrCode"] == code and frag in v["xirrWhy"]


def test_a_fund_only_followed_says_add_units():
    v = calc.value_holding({"id": "h", "code": 1, "folio": "", "lots": []}, scheme(12.0, D("2026-10-29")), D("2026-10-29"))
    assert v["xirr"] is None and v["xirrCode"] == "no_units" and "No units" in v["xirrWhy"]


def test_cash_lines_keep_the_sales_fifo_applies_in_the_platforms_shown():
    lines = [line("a", "buy", 100, 1000, D("2025-01-01"), "groww"), line("s", "sell", 40, 600, D("2025-06-01"), "groww"),
             line("x", "sell", 99, 9, D("2025-01-02"), "coin"), line("c", "buy", 10, 100, D("2025-01-05"), "coin")]   # x: larger than held then, left out
    assert [l["id"] for l in book.cash_lines(lines)] == ["a", "c", "s"]
    assert [l["id"] for l in book.cash_lines(lines, "groww")] == ["a", "s"] and [l["id"] for l in book.cash_lines(lines, "coin")] == ["c"]
    assert book.cash_lines(lines)[0]["invested"] == Decimal(1000)            # a buy keeps its full amount paid (open_lots cuts it to what is left)


def row(lines, nav, nav_date=D("2026-10-29")):
    return {**calc.value_holding(held(lines), scheme(nav, nav_date), nav_date), "score": {"final": None}}


def test_the_list_xirr_puts_every_fund_s_cash_flows_together():
    a = row([line("a", "buy", 100, 10000, D("2024-10-29"))], 130.0)
    b = row([line("b", "buy", 50, 5000, D("2026-04-29")), line("c", "buy", 50, 5500, D("2026-07-29"))], 105.0)
    s = calc.summarize([a, b], score_locked=True)
    flows = [(D("2024-10-29").toordinal(), -10000), (D("2026-10-29").toordinal(), 13000),
             (D("2026-04-29").toordinal(), -5000), (D("2026-07-29").toordinal(), -5500), (D("2026-10-29").toordinal(), 10500)]
    assert s["xirr"] == pytest.approx(solve(flows), abs=0.01) and s["xirrFunds"] == 2 and s["xirrOf"] == 2 and s["xirrWhy"] is None
    assert s["xirrDays"] == (D("2026-10-29") - D("2024-10-29")).days


def test_the_list_xirr_covers_the_funds_that_have_their_cash_flows_and_says_how_many():
    a = row([line("a", "buy", 100, 10000, D("2024-10-29"))], 130.0)
    undated = row([line("b", "buy", 50, 5000, None)], 105.0)
    follow = {**calc.value_holding({"id": "f", "code": 3, "folio": "", "lots": []}, scheme(10.0, D("2026-10-29")), D("2026-10-29")), "score": {"final": None}}
    s = calc.summarize([a, undated, follow], score_locked=True)
    assert s["xirr"] == pytest.approx(a["xirr"], abs=0.01) and s["xirrFunds"] == 1 and s["xirrOf"] == 2


def test_a_fund_too_young_alone_still_counts_in_the_list():
    a = row([line("a", "buy", 100, 10000, D("2024-10-29"))], 130.0)
    young = row([line("b", "buy", 10, 1000, D("2026-10-27"))], 101.0)
    assert young["xirr"] is None and young["xirrCode"] == "short"
    s = calc.summarize([a, young], score_locked=True)
    assert s["xirrFunds"] == 2 and s["xirr"] is not None


@pytest.mark.parametrize("rows,code,frag", [
    (lambda: [row([line("a", "buy", 10, 100, None)], 12.0), row([line("b", "buy", 10, 100, None)], 12.0)], "no_date", "date of each buy"),
    (lambda: [row([line("a", "buy", 10, None, D("2025-01-01"))], 12.0)], "no_price", "buy NAV of each buy"),
    (lambda: [row([line("a", "buy", 10, None, D("2025-01-01"))], 12.0), row([line("b", "buy", 10, 100, None)], 12.0)], "mixed", "dates and buy NAVs"),
    (lambda: [row([line("a", "buy", 10, 100, D("2026-10-26"))], 12.0)], "short", "under a week"),
    (lambda: [{**calc.value_holding({"id": "f", "code": 3, "folio": "", "lots": []}, scheme(10.0, D("2026-10-29")), D("2026-10-29")), "score": {"final": None}}],
     "no_units", "Add units"),
])
def test_no_list_xirr_says_why(rows, code, frag):
    s = calc.summarize(rows(), score_locked=True)
    assert s["xirr"] is None and s["xirrCode"] == code and frag in s["xirrWhy"]
    assert calc.summarize([], score_locked=True)["xirrWhy"] is None


# ------------------------------------------------------------------------------------------------------------------ the endpoints

async def figures(c, q=""):
    b = (await c.get(URL + q)).json()
    return b, {h["code"]: h for h in b["holdings"]}


@pytest.mark.integration
async def test_add_then_the_xirr_is_there_on_the_next_read_and_follows_each_edit_and_delete(app):  # noqa: F811
    c = await signed_in(app, "s@example.com", plan="silver")
    bought = (NAV_DATE - timedelta(days=200)).isoformat()
    # "Add a fund" with its units, buy NAV and date (the dialog's three boxes): 100 units at 100 = 10,000; the stand-in NAV is 150, so 15,000 now
    hid = (await c.post(URL, json={"code": BASE + 1, "units": "100", "avgCost": "100", "boughtOn": bought, "pf": "main"})).json()["id"]
    b, h = await figures(c)
    want = (1.5 ** (365 / 200) - 1) * 100
    assert h[BASE + 1]["xirr"] == pytest.approx(want, abs=0.01) and h[BASE + 1]["xirrDays"] == 200 and h[BASE + 1]["xirrKind"] == "cagr"
    assert b["summary"]["xirr"] == pytest.approx(want, abs=0.01) and b["summary"]["xirrFunds"] == 1 and b["summary"]["xirrOf"] == 1
    assert all("_flows" not in x for x in b["holdings"])                     # the cash flows stay on the server
    # a sale recorded (Edit / Record a sale): 40 units for 130 each, 100 days ago; the XIRR now has its money in on that date
    sold = (NAV_DATE - timedelta(days=100)).isoformat()
    assert (await c.put(f"{URL}/{hid}", json={"lots": [{"units": "100", "avgCost": "100", "boughtOn": bought, "pf": "main"},
                                                       {"units": "40", "avgCost": "130", "boughtOn": sold, "pf": "main", "side": "sell"}]})).status_code == 200
    _, h = await figures(c)
    o = lambda d: D(d).toordinal()   # noqa: E731
    assert h[BASE + 1]["xirrKind"] == "xirr" and h[BASE + 1]["xirr"] == pytest.approx(solve([(o(bought), -10000), (o(sold), 5200), (NAV_DATE.toordinal(), 60 * 150)]), abs=0.01)
    # the sale removed again: back to the first figure
    await c.put(f"{URL}/{hid}", json={"lots": [{"units": "100", "avgCost": "100", "boughtOn": bought, "pf": "main"}]})
    _, h = await figures(c)
    assert h[BASE + 1]["xirr"] == pytest.approx(want, abs=0.01)
    # the fund removed: no XIRR, and no reason (the list is empty)
    assert (await c.delete(f"{URL}/{hid}")).status_code in (200, 204)
    b, _ = await figures(c)
    assert b["summary"]["xirr"] is None and b["summary"]["xirrWhy"] is None


@pytest.mark.integration
async def test_a_buy_with_no_date_says_so_and_the_xirr_appears_once_the_date_is_added(app):  # noqa: F811
    c = await signed_in(app, "s@example.com", plan="silver")
    hid = (await c.post(URL, json={"code": BASE + 5, "units": "10", "invested": "500", "pf": "main"})).json()["id"]
    b, h = await figures(c)
    assert h[BASE + 5]["xirr"] is None and h[BASE + 5]["xirrCode"] == "no_date" and b["summary"]["xirrCode"] == "no_date" and "date of each buy" in b["summary"]["xirrWhy"]
    await c.put(f"{URL}/{hid}", json={"lots": [{"units": "10", "invested": "500", "boughtOn": (NAV_DATE - timedelta(days=730)).isoformat(), "pf": "main"}]})
    b, h = await figures(c)
    assert h[BASE + 5]["xirr"] == pytest.approx((600 / 500) ** (365 / 730) * 100 - 100, abs=0.01) and b["summary"]["xirr"] == h[BASE + 5]["xirr"]


@pytest.mark.integration
async def test_each_platform_has_its_own_xirr(app):  # noqa: F811
    c = await signed_in(app, "s@example.com", plan="silver")
    await c.put(URL + "/book", json={"portfolios": [{"id": "groww", "name": "Groww"}, {"id": "coin", "name": "Coin by Zerodha"}]})
    g = (NAV_DATE - timedelta(days=365)).isoformat()
    k = (NAV_DATE - timedelta(days=730)).isoformat()
    hid = (await c.post(URL, json={"code": BASE + 1, "units": "100", "invested": "12000", "boughtOn": g, "pf": "groww"})).json()["id"]
    await c.put(f"{URL}/{hid}", json={"lots": [{"units": "100", "invested": "12000", "boughtOn": g, "pf": "groww"}, {"units": "100", "invested": "10000", "boughtOn": k, "pf": "coin"}]})
    groww, gh = await figures(c, "?pf=groww")
    coin, ch = await figures(c, "?pf=coin")
    assert gh[BASE + 1]["xirr"] == pytest.approx(25.0, abs=0.01) and groww["summary"]["xirr"] == pytest.approx(25.0, abs=0.01)                 # 12,000 to 15,000 in a year
    assert ch[BASE + 1]["xirr"] == pytest.approx((1.5 ** (365 / 730) - 1) * 100, abs=0.01)                                                  # 10,000 to 15,000 in two
    both, bh = await figures(c)
    o = lambda d: D(d).toordinal()   # noqa: E731
    assert bh[BASE + 1]["xirr"] == pytest.approx(solve([(o(k), -10000), (o(g), -12000), (NAV_DATE.toordinal(), 30000)]), abs=0.01)
