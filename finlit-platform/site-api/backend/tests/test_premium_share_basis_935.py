"""Task #935: after a bonus or split the price is per new share, while the filed share count and the EPS stay per old one until the next filings. With the
count settled from the company's own filing both inputs are on one count; without it, and for every other company, nothing changes."""
from copy import deepcopy
from datetime import date
from io import BytesIO
import json
from pathlib import Path

from pypdf import PdfReader
import pytest
from backend import premium_service
from backend.premium_data import adapt_inputs
from backend.premium_pdf import render_premium_pdf
from backend.premium_share_basis import per_new_share, usable

STOCKS = json.loads((Path(__file__).parent / "fixtures" / "premium_stock_audit_2026_10_18.json").read_text())["stocks"]
AS_OF = date(2026, 10, 18)
CR = 10_000_000
QUARTERS = (20251231, 20260331, 20260630, 20260930)
WHY = "Not available, being checked: the share count could not be settled from the filings yet."


def raw(eps=(20, 20, 20, 20), shares=2.0, price=100.0):
    """A company with 2 crore old shares and Rs 40 crore profit a quarter, after 9 new shares for each old one: 20 crore shares, the price already per new one."""
    return {"profile": {"industry": "Auto Components"},
            "quarterly": {"financials": [{"period_end": q, "revenueFromOperations": 400 * CR, "profitLossForPeriod": 40 * CR, "basicEps": e} for q, e in zip(QUARTERS, eps)]},
            "annual": {"financials": [{"period_end": 20250331, "revenueFromOperations": 1400 * CR, "profitLossForPeriod": 120 * CR, "basicEps": 60},
                                      {"period_end": 20260331, "revenueFromOperations": 1600 * CR, "profitLossForPeriod": 160 * CR, "basicEps": 80}]},
            "balance": {"financials": [{"period_end": 20260331, "totalEquity": 500 * CR}]},
            "summary": {"summary": [{"header": "Sep 2026", "paidUpEquityShares": shares * CR}]},
            "quote": {"TEST": {"price": price, "market_cap": 200, "shares": 2 * CR, "tradetime": "2026-10-16T15:30:00Z"}}}


BASIS = usable({"sharesCr": 20.0, "newPerOld": 10, "mark": "200000000"})


def adapt(basis=None, **kw):
    return adapt_inputs(raw(**kw), "TEST", AS_OF, "consolidated", basis)


def test_price_shares_and_eps_are_on_the_settled_count():
    before, after = adapt()[0], adapt(BASIS)[0]
    assert premium_service.company_multiples(before) == {"pe": pytest.approx(100 / 80), "pb": pytest.approx(0.4)}        # the fault
    assert premium_service.company_multiples(after) == {"pe": pytest.approx(12.5), "pb": pytest.approx(4.0)}
    assert after["shares"] == 20 and after["eps_q"] == [2, 2, 2, 2] and after["eps_y"] == [6, 8] and after["eps_fy"] == 8
    per_share = {"shares", "eps_q", "eps_y", "eps_y_standalone", "eps_fy"}
    assert {k: v for k, v in after.items() if k not in per_share} == {k: v for k, v in before.items() if k not in per_share}
    d, _, _, meta, warnings, trends = adapt(BASIS)
    assert meta["shareBasis"] == "200000000" and [t["eps"] for t in trends] == [6, 8] and any("own filing" in w for w in warnings)


def test_a_quarter_already_filed_on_the_new_shares_is_not_divided_again():
    assert adapt(BASIS, eps=(20, 20, 20, 2))[0]["eps_q"] == [2, 2, 2, 2]
    assert adapt(BASIS, eps=(2, 2, 2, 2))[0]["eps_q"] == [2, 2, 2, 2]


def test_one_period():
    assert per_new_share(-20, -40, BASIS) == -2 and per_new_share(-2, -40, BASIS) == -2      # a loss
    assert per_new_share(20, None, BASIS) == 2                                                # no profit to tell by: an old one
    assert per_new_share(None, 40, BASIS) is None and per_new_share(0, 0, BASIS) == 0
    assert per_new_share(20, 40, {"sharesCr": 2.0, "newPerOld": 1}) == 20                     # a settled count without a bonus or split
    tenth = {"sharesCr": 0.2, "newPerOld": 0.1}                                               # ten old shares became one
    assert per_new_share(20, 40, tenth) == pytest.approx(200) and per_new_share(200, 40, tenth) == 200


@pytest.mark.parametrize("bad", [None, "x", 5, [], {}, {"sharesCr": 0, "newPerOld": 2}, {"sharesCr": "a", "newPerOld": 2}, {"sharesCr": 5}, {"checking": " "}, {"checking": 7}])
def test_anything_unusable_is_ignored(bad):
    assert usable(bad) is None


def report(monkeypatch, basis):
    stock = STOCKS[2]
    monkeypatch.setattr("backend.premium_benchmarks.peer_benchmark", lambda *a, **k: ({}, {}))
    return premium_service.generate_report(None, stock["symbol"], "Example", "consolidated", "a" * 32, "2026-10-18T12:00:00+00:00",
                                           lambda *a: (deepcopy(stock["raw"]), [], "consolidated", {}), None, None, basis)


def test_being_checked_gives_no_valuation_part_but_the_reason_and_the_total_follows_the_rule_for_a_missing_part(monkeypatch):
    plain, held = report(monkeypatch, None)["rating"], report(monkeypatch, usable({"checking": WHY, "mark": "checking"}))
    r = held["rating"]
    assert plain["parts"]["valuation"] is not None and r["parts"]["valuation"] is None and r["coverage"]["valuation"] == 0
    left = [p for p in r["parts"] if p != "valuation"]
    assert {p: r["parts"][p] for p in left} == {p: plain["parts"][p] for p in left}
    weights = r["partWeights"]
    if r["final"] is not None:
        assert r["final"] == pytest.approx(sum(weights[p] * r["parts"][p] for p in left) / sum(weights[p] for p in left))
    assert r["confidence"] == pytest.approx(plain["confidence"] - weights["valuation"] * plain["coverage"]["valuation"])
    rows = [m for m in r["metrics"] if m["part"] == "valuation"]
    assert rows and all(m["status"] == "L" and m["points"] is None and m["value"] is None and m["share"] == 0 and m["details"]["note"] == WHY for m in rows)
    assert any(WHY in a for a in r["alerts"]) and "Valuation accounts" not in r["headline"]
    assert not [m for m in r["strengths"] + r["weaknesses"] + r["flags"] if m["part"] == "valuation"]
    json.dumps(held, allow_nan=False)
    assert "\n".join(p.extract_text() for p in PdfReader(BytesIO(render_premium_pdf(held))).pages)


def test_without_a_basis_the_whole_report_is_as_before(monkeypatch):
    r = report(monkeypatch, None)
    assert "shareBasis" not in r["inputMeta"] and "share_count_unsettled" not in r["inputs"] and "eps_fy_profit" not in r["inputs"]


def test_the_request_takes_the_field_and_a_bad_one_never_refuses_it():
    from backend.server import PremiumReportRequest
    assert PremiumReportRequest(query="TEST").shareBasis is None
    assert usable(PremiumReportRequest(query="TEST", shareBasis=[1]).shareBasis) is None
    assert usable(PremiumReportRequest(query="TEST", shareBasis={"sharesCr": 5, "newPerOld": 2, "mark": "x"}).shareBasis)["sharesCr"] == 5
