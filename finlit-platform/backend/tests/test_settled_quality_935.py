"""Task #935 (27 Dec 2026): the quality gate on a report built on a settled share count. The gate holds price x the accounts' shares against the market value and
refuses the report when they are more than 60% apart. Bosch's accounts keep 2.95 crore shares while its filing says 58.99: every rebuild would have been refused."""
import copy

import pytest

from finlit import quality
from finlit import settled_shares as SS
from finlit.snapshot import build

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
