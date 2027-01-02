"""Task #722 (the forecast studio on /outlook): GET /api/forecast/{symbol} also gives EPS by year (reported diluted EPS, and the shown net profit
estimate divided by the latest reported diluted share count, with the tested profit range divided the same way), each tested yearly method's own
estimate, this company's own one-year check of the latest two years, and the month its financial year ends. Every blank says why."""

import math
import re

import pytest

from finlit.forecast import accuracy as A
from finlit.forecast import models as M
from finlit.forecast import service as SV
from test_forecast_api import fake_table, sections

BANNED = re.compile(r"\b(buy|sell|hold|target|best|will grow|recommend\w*|guarantee\w*)\b", re.I)
EPS = [8.0, 8.8, 9.6, 10.4, 11.2, 12.0]
SHARES = [1.25, 1.25, 1.25, 1.25, 1.25, 1.25]


def with_eps(eps=EPS, shares=SHARES, **kw):
    sec = sections(**kw)
    rows = sec["financials"]["yearly"]["pl"]["rows"]
    rows["eps"], rows["diluted_shares_cr"] = list(eps), list(shares)
    return sec


def build(sec=None, table=None):
    return SV.build_response("ABC", "consolidated", sec or with_eps(), "Large", fake_table() if table is None else table, "2026-12-13T21:40:00Z")


def test_eps_estimate_is_the_profit_estimate_divided_by_the_latest_diluted_shares():
    r = build()
    e, p = r["eps"]["annual"], r["kinds"]["profit"]["annual"]
    assert e["available"] and e["unit"] == "Rs per share" and e["shares"] == {"period": "FY24", "value": 1.25}
    assert len(e["points"]) == len(p["points"]) == 5
    for ep, pp in zip(e["points"], p["points"]):
        assert ep["period"] == pp["period"] and ep["h"] == pp["h"]
        assert ep["value"] == pytest.approx(pp["value"] / 1.25, abs=0.01)
        if pp["lo"] is None:
            assert ep["lo"] is None and ep["hi"] is None and ep["rangeReason"] == pp["rangeReason"]
        else:
            assert ep["lo"] == pytest.approx(pp["lo"] / 1.25, abs=0.01) and ep["hi"] == pytest.approx(pp["hi"] / 1.25, abs=0.01)
            assert ep["percentiles"] == pp["percentiles"] and ep["rangeChecked"] == pp["rangeChecked"]
    assert e["points"][0]["value"] == 13.53                      # profit 176.82 x 14/146.41 = 16.91 / 1.25 crore shares (known issue "cz")
    assert [x["value"] for x in e["points"]] == sorted(x["value"] for x in e["points"])          # it rises with revenue, year by year
    assert "FY24's diluted share count (1.25 crore shares)" in e["note"] and "held flat, so EPS is too" not in e["note"]
    assert e["model"] == "rev_margin" and e["method"].startswith("Net profit: Each year's revenue estimate times")
    assert e["rangeWindow"] == p["rangeWindow"] and e["accuracy"] == p["accuracy"]


def test_eps_history_is_the_reported_diluted_eps_with_the_share_counts():
    e = build()["eps"]["annual"]
    assert [h["period"] for h in e["history"]] == ["FY19", "FY20", "FY21", "FY22", "FY23", "FY24"]
    assert [h["value"] for h in e["history"]] == EPS and [h["shares"] for h in e["history"]] == SHARES
    assert e["latest"] == {"period": "FY24", "reportedEps": 12.0, "shares": 1.25, "netProfit": 15.0, "profitPerShare": 12.0}


def test_eps_blank_says_why_without_shares_or_without_a_profit_estimate():
    e = build(with_eps(shares=[1.25] * 5 + [None]))["eps"]["annual"]
    assert not e["available"] and e["points"] == [] and e["reason"] == SV.EPS_NO_SHARES.format(p="FY24")
    e = build(with_eps(eps=[1.0] * 3, shares=[1.0] * 3, rev=[100, 110, 120], prof=[10, 11, 12]))["eps"]["annual"]
    assert not e["available"] and e["reason"].startswith("No EPS estimate, because there is no net profit estimate: Not enough steady history to forecast this. Needs at least 4 years")
    q = build()["eps"]["quarterly"]
    assert q["available"] is False and q["reason"] == SV.EPS_QUARTERLY


def test_eps_before_the_first_accuracy_run_is_not_shown_and_says_why():
    e = build(table={})["eps"]["annual"]
    assert not e["available"] and e["points"] == [] and e["reason"] == SV.EPS_NO_PROFIT.format(why=SV.NO_CALIBRATION)


def test_each_tested_method_gives_its_own_estimate_and_the_shown_one_is_made_of_them():
    r = build()
    ra, pa = r["kinds"]["revenue"]["annual"], r["kinds"]["profit"]["annual"]
    assert [m["key"] for m in ra["methods"]] == ["naive", "drift", "damped_trend", "theta"]
    assert [m["inEstimate"] for m in ra["methods"]] == [False, True, True, True]
    assert [m["key"] for m in pa["methods"]] == ["naive", "drift", "damped_trend", "theta", "rev_margin"]    # the held-flat line stays beside it
    assert [m["inEstimate"] for m in pa["methods"]] == [False, False, False, False, True]
    assert pa["methods"][4]["label"] == "Revenue estimate x recent net margin" and pa["methods"][0]["values"] == [15.0] * 5
    vals = [x / 1 for x in sections()["financials"]["yearly"]["pl"]["rows"]["revenue"]]
    for m in ra["methods"]:
        assert m["values"] == pytest.approx([round(v, 2) for v in M.run_model(m["key"], vals, 5).values], abs=0.01) and m["reason"] is None
    for h in range(5):   # revenue's estimate is the median of its members, year by year
        members = sorted(m["values"][h] for m in ra["methods"] if m["inEstimate"])
        assert ra["points"][h]["value"] == pytest.approx(members[1], abs=0.02)
    assert pa["methods"][4]["values"] == [p["value"] for p in pa["points"]]       # profit: revenue estimate x recent net margin
    e = r["eps"]["annual"]
    assert e["methods"][1]["values"][0] == pytest.approx(pa["methods"][1]["values"][0] / 1.25, abs=0.01)


def test_a_method_that_cannot_run_says_why():
    rev = [100, 110, 121, 133.1, -5.0, 140]                     # a loss-like value inside the run: drift on logs cannot run on it
    ra = build(with_eps(rev=rev))["kinds"]["revenue"]["annual"]
    for m in ra["methods"]:
        assert (m["values"] is None) == (m["reason"] is not None)


def test_this_companys_own_check_estimates_the_latest_two_years_from_the_years_before():
    ra = build()["kinds"]["revenue"]["annual"]
    rev = sections()["financials"]["yearly"]["pl"]["rows"]["revenue"]
    assert [c["period"] for c in ra["check"]] == ["FY23", "FY24"]
    for c, cut in zip(ra["check"], (4, 5)):
        est = A.estimate("revenue", "annual", rev[:cut], 1).values[0]
        assert c["estimate"] == pytest.approx(est, abs=0.01) and c["reported"] == pytest.approx(rev[cut], abs=0.01)
        assert c["missPct"] == pytest.approx((est - rev[cut]) / rev[cut] * 100, abs=0.01) and c["reason"] is None
    pc = build()["kinds"]["profit"]["annual"]["check"]
    # FY23 from FY19..FY22 only: the revenue estimate from FY19..FY22's revenue x the median of FY20..FY22's margins (11/110, 12/121, 13/133.1)
    est = A.estimate("revenue", "annual", rev[:4], 1).values[0] * 12 / 121
    assert pc[0]["period"] == "FY23" and pc[0]["estimate"] == pytest.approx(est, abs=0.01) and pc[0]["reported"] == 14.0
    assert pc[0]["missPct"] == pytest.approx((est - 14) / 14 * 100, abs=0.01)


def test_the_check_says_why_when_too_few_years_come_before():
    c = build(with_eps(eps=[1.0] * 5, shares=[1.0] * 5, rev=[100, 110, 121, 133.1, 146.4], prof=[10, 11, 12, 13, 14]))["kinds"]["revenue"]["annual"]["check"]
    assert c[0]["estimate"] is None and c[0]["reason"] == "Needs at least 4 years reported before FY22 to estimate it from them."
    assert c[1]["estimate"] is not None


def test_financial_year_end_month_and_the_words_describe_never_advise():
    r = build()
    assert r["fyEndMonth"] == 3
    text = " ".join(str(v) for v in (r["eps"]["annual"]["note"], r["eps"]["annual"]["method"], r["eps"]["annual"]["basis"], SV.EPS_NO_SHARES,
                                     SV.EPS_NO_PROFIT, SV.EPS_QUARTERLY, *SV.METHOD_LABEL.values()))
    assert not BANNED.search(text)
    assert math.isfinite(r["eps"]["annual"]["points"][0]["value"])


def test_the_cache_key_moved_to_the_new_answer_shape():
    src = open(SV.__file__.replace("service.py", "router.py")).read()
    assert 'f"forecast4:{sym}' in src and "forecast3:{sym}" not in src and "forecast1:" not in src
