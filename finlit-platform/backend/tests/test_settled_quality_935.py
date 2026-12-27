"""Task #935 (27 Dec 2026): the quality gate on a report built on a settled share count. The gate holds price x the accounts' shares against the market value and
refuses the report when they are more than 60% apart. Bosch's accounts keep 2.95 crore shares while its filing says 58.99: every rebuild would have been refused."""
import copy
import json

import pytest

from finlit import quality
from finlit import settled_shares as SS
from finlit.snapshot import build
from test_integration import store  # noqa: F401  (fixture)

OLD = {"BOSCHLTD": 2.95, "CHOICEIN": 22.28, "SBCL": 5.76, "KAPSTON": 3.04, "VGL": 5.15, "512014": 1.04, "CKKRETAIL": 1.94}


def report(base, sym, count, monkeypatch):
    from finlit.normalize import statements
    real = statements.profit_and_loss

    def with_count(*a, **k):
        t = real(*a, **k)
        t["rows"]["diluted_shares_cr"] = [count] * len(t["periods"])
        return t
    monkeypatch.setattr(statements, "profit_and_loss", with_count)
    b = copy.deepcopy(base)
    b["symbol"], b["symbol_row"] = sym, {**(b.get("symbol_row") or {}), "symbol": sym}
    b["quote"] = {sym: {**b["quote"]["RELIANCE"], **({"current_price": SS.ROWS[sym].price} if sym in SS.ROWS else {})}}
    return build(b)


def cap_check(sections):
    return next((i for i in quality.run(sections)["issues"] if i["key"] == "market_cap_consistent"), None)


@pytest.mark.parametrize("sym", sorted(OLD))
def test_a_settled_company_is_not_refused(reliance_bundle, sym, monkeypatch):
    s = report(reliance_bundle, sym, OLD[sym], monkeypatch)
    assert s["summary"]["quote"]["marketCapCr"] and cap_check(s) is None
    s["summary"]["profile"].pop("marketCapShares")                                       # what the gate said before
    was = cap_check(s)
    assert was and was["severity"] == ("warning" if sym == "CHOICEIN" else "critical")


def test_it_still_refuses_a_unit_slip(reliance_bundle, monkeypatch):
    s = report(reliance_bundle, "BOSCHLTD", 2.95, monkeypatch)
    s["summary"]["quote"]["marketCapCr"] /= 100
    assert cap_check(s)["severity"] == "critical" and quality.run(s)["status"] == "rejected"


def test_every_other_company_is_held_against_its_accounts(reliance_bundle, monkeypatch):
    assert cap_check(build(copy.deepcopy(reliance_bundle))) is None                         # its own accounts
    assert cap_check(report(reliance_bundle, "RELIANCE", 2.95, monkeypatch))["severity"] == "critical"


@pytest.mark.parametrize("change", [{"until": "past"}, {"price": 100.0}])
def test_a_row_that_no_longer_holds_is_a_company_without_a_market_value(reliance_bundle, monkeypatch, change):
    """Past its last day, or with the price far from the one it was settled at, the row says "checking": no market value, so nothing to hold against."""
    from dataclasses import replace
    from datetime import date
    row = SS.ROWS["BOSCHLTD"]
    monkeypatch.setitem(SS.ROWS, "BOSCHLTD", replace(row, until=date(2026, 1, 1)) if "until" in change else row)
    b = copy.deepcopy(reliance_bundle)
    b["symbol"], b["symbol_row"] = "BOSCHLTD", {"symbol": "BOSCHLTD"}
    b["quote"] = {"BOSCHLTD": {**b["quote"]["RELIANCE"], "current_price": change.get("price", row.price)}}
    s = build(b)
    assert s["summary"]["quote"]["marketCapCr"] is None and s["summary"]["profile"]["marketCapSource"] == "checking"
    got = quality.run(s)
    assert not any(i["key"] == "market_cap_consistent" for i in got["issues"]) and got["status"] != "rejected"


def test_the_verdict_on_another_company_is_the_same_with_and_without_the_rows(reliance_bundle, monkeypatch):
    sections = build(copy.deepcopy(reliance_bundle))
    with_rows = quality.run(sections)
    monkeypatch.setattr(SS, "ROWS", {})
    assert quality.run(sections) == with_rows


@pytest.mark.integration
async def test_a_rebuild_is_stored_with_its_own_pe(store, reliance_bundle, monkeypatch):  # noqa: F811
    """Bosch's shape: price 2,910, accounts of 2.95 crore shares, the filing's 58.99. The whole way: build, gate, database, and what the page is given."""
    s = report(reliance_bundle, "BOSCHLTD", 2.95, monkeypatch)
    assert quality.run(s)["status"] != "rejected"
    async with store.pool.acquire() as conn:
        await conn.execute("INSERT INTO companies(symbol, name) VALUES ('BOSCHLTD', 'Bosch') ON CONFLICT DO NOTHING")
    try:
        await store.save_snapshot("BOSCHLTD", "consolidated", {k: v for k, v in s.items()}, None, s["price"]["daily"])
        got = {k: json.loads((await store.get_section("BOSCHLTD", "consolidated", k))[0]) for k in ("summary", "ratios")}
        cap, pe = got["summary"]["quote"]["marketCapCr"], got["ratios"]["latest"]["pe"]
        assert cap == 171667.3 and "pe" not in got["ratios"]["blanks"]
        profit = sum(v for v in s["financials"]["quarterly"]["pl"]["rows"]["net_profit"][-4:])
        assert pe["value"] == pytest.approx(cap / profit, rel=0.03)                             # on the settled count, not a twentieth of it
    finally:
        async with store.pool.acquire() as conn:
            for t in ("snapshots", "price_daily", "companies"):
                await conn.execute(f"DELETE FROM {t} WHERE symbol = 'BOSCHLTD'")
