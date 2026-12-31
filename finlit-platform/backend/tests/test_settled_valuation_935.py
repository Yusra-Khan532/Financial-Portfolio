"""Task #935: a value per share, the canary and the nightly checks use the share count settled from a company's filing, not the accounts' count from
before its bonus or split (Bosch 2.95 against 58.99 crore: a value per share about 20 times too high)."""
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from finlit import datachecks, dcf, settled_shares as S, sharecheck
from finlit.jobs import canary
from test_integration import store  # noqa: F401  (fixture)
from test_sharecheck_935 import _put, _wipe

FAR = date(2099, 1, 1)
LINK = "https://nsearchives.nseindia.com/corporate/x.pdf"


@pytest.fixture(autouse=True)
def rows(monkeypatch):
    monkeypatch.setitem(S.ROWS, "ZZSET", S.Settled(full=589922000, day=date(2026, 12, 24), until=FAR, price=2910.0, link=LINK))
    monkeypatch.setitem(S.ROWS, "ZZCHECK", S.Settled(full=None, day=date(2026, 12, 24), until=FAR, link=LINK))


def report(sym, price=2910.0, cap=8583.37):
    fin = {"yearly": {"cf": {"periods": ["FY26"], "rows": {"free_cash_flow": [1500], "operating": [2000], "capex": [-500]}},
                      "bs": {"periods": ["FY26"], "rows": {"borrowings": [100], "cash": [600]}},
                      "pl": {"periods": ["FY26"], "periodEnds": ["2026-03-31"], "rows": {"diluted_shares_cr": [2.95]}}}}
    return {"meta": {"symbol": sym}, "profile": {"name": sym}, "quote": {"price": price, "marketCapCr": cap}}, fin


def test_price_market_value_and_shares_come_from_the_one_settled_count():
    c = dcf.company_inputs(*report("ZZSET"))
    assert c["shares"]["implied"] == pytest.approx(58.9922) and c["shares"]["diluted"] is None and c["shares"]["period"] is None
    assert c["marketCap"] == pytest.approx(171667.3, abs=0.1)                       # not the stored 8,583 on the old count
    assert c["marketCap"] / c["shares"]["implied"] == pytest.approx(c["price"])
    assert "58,99,22,000 fully paid shares" in c["shares"]["note"] and any("58,99,22,000" in n for n in c["notes"])


@pytest.mark.parametrize("sym,price", [("ZZCHECK", 100.0), ("ZZSET", 20000.0), ("ZZSET", None)])      # not settled; the price is far from the settled one; no price
def test_being_checked_gives_no_value_per_share_but_the_reason(sym, price):
    c = dcf.company_inputs(*report(sym, price))
    assert c["shares"]["implied"] is None and c["shares"]["diluted"] is None and c["marketCap"] is None
    assert c["shares"]["note"] == S.CHECKING and any(n.startswith("No value per share") and S.CHECKING in n for n in c["notes"])


def test_every_other_company_keeps_its_accounts_count_and_has_no_note():
    c = dcf.company_inputs(*report("ZZOTHER", 100.0, 300.0))
    assert c["shares"] == {"diluted": 2.95, "period": "FY26", "implied": 3.0} and c["marketCap"] == 300.0 and c["notes"] == []
    assert S.count("ZZOTHER", 100.0) is None


def test_a_listing_value_answers_for_without_a_row_has_no_count_and_raises_nothing(monkeypatch):
    real = S.value
    monkeypatch.setattr(S, "value", lambda sym, price, today=None: (None, "none", "No market value of its own.") if sym == "ZZ-RE" else real(sym, price, today))
    assert "ZZ-RE" not in S.ROWS and S.count("ZZ-RE", 12.0) == (None, "No market value of its own.")
    c = dcf.company_inputs(*report("ZZ-RE", 12.0, 500.0))
    assert c["shares"]["implied"] is None and c["marketCap"] is None and any("No market value of its own." in n for n in c["notes"])
    assert datachecks.shares_of("ZZ-RE", 12.0, report("ZZ-RE")[1])["shares_cr"] is None
    assert S.count("ZZSET", 2910.0)[0] == pytest.approx(58.9922)


def test_the_nightly_check_takes_the_settled_count_and_says_where_it_is_from():
    _, fin = report("ZZSET")
    ex = {"day": "2026-12-24", "close": 2910.0, "exch": "NSE"}
    v = {"exchange": ex, "stored_close_on": 2910.0, "market_cap": 171667.3, **datachecks.shares_of("ZZSET", 2910.0, fin)}
    assert not [f for f in datachecks.check_sources("ZZSET", v, None)[0] if f["field"] == "marketCap"]
    wrong = [f for f in datachecks.check_sources("ZZSET", {**v, "market_cap": 8583.0}, None)[0] if f["field"] == "marketCap"]      # still caught
    assert len(wrong) == 1 and "58.99 crore shares of the company's filing" in wrong[0]["message"]
    assert datachecks.shares_of("ZZCHECK", 10.0, fin)["shares_cr"] is None
    assert datachecks.shares_of("ZZOTHER", 10.0, fin) == {"shares_cr": 2.95, "shares_from": "the annual accounts"}


class Conn:
    def __init__(self, fin):
        self.fin = json.dumps(fin)

    async def fetchrow(self, *_):
        return {"day": date(2026, 12, 24), "close": 2910.0, "exch": "NSE"}

    async def fetchval(self, *_):
        return self.fin


@pytest.mark.parametrize("sym,cap", [("ZZSET", 171667.3), ("ZZCHECK", None), ("ZZOTHER", 8584.5)])
async def test_the_canary_raises_no_false_alarm_for_a_settled_count(sym, cap):
    ref = await canary.reference_view(Conn(report(sym)[1]), sym)
    assert ref["marketCapCr"] == (None if cap is None else pytest.approx(cap, abs=0.1))
    at = datetime(2026, 12, 24, 15, 30, tzinfo=canary.IST)
    stored = {"price": 2910.0, "marketCap": 171667.3, "priceAt": at, "marketOpen": False}
    bad = [m for m in canary.compare_company(sym, stored, ref, canary.tolerances(datetime(2026, 12, 25, tzinfo=timezone.utc))) if m["field"] == "marketCap"]
    assert bool(bad) == (sym == "ZZOTHER")


@pytest.mark.integration
async def test_the_nightly_count_check_is_quiet_on_a_settled_count_and_speaks_when_the_value_leaves_it(store, monkeypatch):  # noqa: F811
    monkeypatch.setattr(sharecheck, "LIST_SQL", sharecheck.LIST_SQL.replace("WHERE price > 0", "WHERE symbol LIKE 'ZZ%' AND price > 0"))
    today = date(2026, 12, 27)
    async with store.pool.acquire() as conn:
        await _wipe(conn)
        try:
            await _put(conn, "ZZSET", 2910.0, 171667.3, 2.95, 2.95)
            await _put(conn, "ZZ-RE", 12.0, 24.0, 2.0, 2.0)                      # answered by value() without a row: the run goes on
            real = S.value
            monkeypatch.setattr(S, "value", lambda sym, price, today=None: (None, "none", "No market value of its own.") if sym == "ZZ-RE" else real(sym, price, today))
            assert (await sharecheck.run(conn, today, pause_s=0))["findings"] == []
            await conn.execute("UPDATE listing_quotes SET market_cap = 8583.4 WHERE symbol = 'ZZSET'")
            (f,) = (await sharecheck.run(conn, today + timedelta(days=1), pause_s=0))["findings"]
            assert (f["symbol"], f["source"], f["second"]) == ("ZZSET", "filing", 58.9922)
        finally:
            await _wipe(conn)


def test_mitsus_count_is_the_one_in_its_shareholding_pattern():
    assert S.value("MITSU", 169.99, date(2026, 12, 27))[:2] == (230.81, "filing")       # shown before: 274.11
    assert S.count("MITSU", 169.99, date(2026, 12, 27))[0] == pytest.approx(1.3577956)
