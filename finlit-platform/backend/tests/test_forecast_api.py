"""GET /api/forecast/{symbol} (finlit/forecast/service.py, router.py): the range rule, the response for hand-made companies with a fake accuracy table
(pinned numbers), banks and lenders, too few years, a loss year, the answer before the first accuracy run, and the Platinum gate."""

import json
import math
import re

import pytest

from finlit.forecast import accuracy as A
from finlit.forecast import backtest as BT
from finlit.forecast import service as SV
from test_auth import anon, app, signed_in  # noqa: F401  (fixtures and helpers)
from test_forecast_backtest import payload
from test_integration import ingested, store  # noqa: F401  (fixtures)

REV = [100 * 1.1 ** k for k in range(6)]                       # FY19..FY24, 10% a year
PROF = [10, 11, 12, 13, 14, 15]
QREV = [50, 40, 45, 60, 55, 44, 50, 66, 60, 48, 55, 72]        # 12 quarters, Dec 2023 .. Sep 2026
QPROF = [5, 4, 4.5, 6, 5.5, 4.4, 5, 6.6, 6, 4.8, 5.5, 7.2]
BANNED = re.compile(r"\b(buy|sell|hold|target|best|will grow|recommend\w*|guarantee\w*)\b")


def row(kind, freq, h, size="All", q_lo=-0.2, q_hi=0.3, level=80, n=500, coverage=81.0, mdape=12.0, beats=58.0, checked=True, companies=700,
        scaled_from=None, method="pooled", floor=None, typical=None):
    wf, wt = ("FY24", "FY26") if freq == "annual" else ("FY25", "FY27")
    return A.CalRow(kind, freq, h, size, q_lo, q_hi, level, n, coverage, mdape, beats, checked, companies, wf, wt, scaled_from, method, floor, typical)


def fake_table(**over):
    t = {}
    for (kind, freq) in A.SHOWN:
        for h in range(1, (5 if freq == "annual" else 4) + 1):
            last = h == (5 if freq == "annual" else 4)
            t[(kind, freq, h, "All")] = row(kind, freq, h, level=85 if h >= 3 else 80, checked=not last, coverage=None if last else 81.0,
                                            beats=None if (kind, freq) == ("profit", "annual") else 58.0, companies=749)
            t[(kind, freq, h, "Large")] = row(kind, freq, h, "Large", q_lo=-0.1, q_hi=0.2, n=over.get("large_n", 120), companies=90,
                                              beats=None if (kind, freq) == ("profit", "annual") else 61.0)
    return t


def sections(rev=REV, prof=PROF, qrev=QREV, qprof=QPROF, bank=False, **kw):
    return {"summary": {"profile": {"name": "ABC Ltd"}, "dataQuality": {"isBank": bank}},
            "financials": payload(rev, prof, qrev=qrev, qprof=qprof, **kw)}


# ------------------------------------------------------------------------------------------------------------- the range rule
def test_range_is_estimate_times_exp_of_the_percentiles_and_none_at_zero_or_below():
    r = row("revenue", "annual", 1, q_lo=-0.1, q_hi=0.2)
    lo, hi = A.band(r, 100.0)
    assert lo == pytest.approx(100 * math.exp(-0.1)) and hi == pytest.approx(100 * math.exp(0.2))
    assert (round(lo, 2), round(hi, 2)) == (90.48, 122.14)
    assert A.band(r, 0.0) is None and A.band(r, -5.0) is None and A.band(None, 100.0) is None and A.band(r, float("nan")) is None


def test_a_size_bucket_under_50_rows_uses_all_companies():
    t = fake_table(large_n=49)
    assert A.pick(t, "revenue", "annual", 1, "Large").size == "All"
    t = fake_table(large_n=50)
    assert A.pick(t, "revenue", "annual", 1, "Large").size == "Large"
    assert A.pick(t, "revenue", "annual", 1, "Mid").size == "All"         # no Mid row at all
    assert A.pick(t, "revenue", "annual", 1, None).size == "All"          # size not known
    assert A.pick({}, "revenue", "annual", 1, "Large") is None


def test_sebi_sizes_rank_by_market_value():
    syms = [f"S{i}" for i in range(300)] + ["NOCAP"]
    caps = [float(1000 - i) for i in range(300)] + [float("nan")]
    s = A.sebi_sizes(syms, caps)
    assert s["S0"] == s["S99"] == "Large" and s["S100"] == s["S249"] == "Mid" and s["S250"] == s["S299"] == "Small" and "NOCAP" not in s


# ------------------------------------------------------------------------------------------------------------- the response
def test_response_with_a_calibration_pins_the_numbers():
    r = SV.build_response("ABC", "consolidated", sections(), "Large", fake_table(), "2026-12-13T21:40:00Z")
    assert r["symbol"] == "ABC" and r["name"] == "ABC Ltd" and r["sizeBucket"] == "Large" and r["calibratedAt"] == "2026-12-13T21:40:00Z"
    assert r["asOf"] == {"yearly": "FY24", "quarterly": "Q11"} and r["isLender"] is False and r["disclaimer"] == SV.DISCLAIMER
    ra = r["kinds"]["revenue"]["annual"]
    assert ra["available"] and ra["model"] == "combination" and ra["unit"] == "Cr" and ra["rangeLevel"] == 80
    assert ra["method"] == "Median of 3 models (drift, damped trend, theta), period by period."
    assert [p["period"] for p in ra["points"]] == ["FY25", "FY26", "FY27", "FY28", "FY29"]
    assert [p["value"] for p in ra["points"]] == [176.82, 193.77, 211.95, 231.43, 252.25]       # median of drift, damped trend and Theta
    p1 = ra["points"][0]
    assert p1["lo"] == pytest.approx(176.82 * math.exp(-0.1), abs=0.01) and p1["hi"] == pytest.approx(176.82 * math.exp(0.2), abs=0.01)   # Large row
    assert p1["percentiles"] == [10.0, 90.0] and p1["rangeChecked"] and p1["rangeReason"] is None and p1["rangeMethod"] == "pooled"
    assert ra["spread"] is None                                                  # no scaled range in this block
    assert ra["accuracy"][0] == {"h": 1, "n": 120, "companies": 90, "sizeUsed": "Large", "method": "pooled",
                                 "window": {"from": "FY24", "to": "FY26"}, "scaledFrom": None,
                                 "mdape": 12.0, "coverage": 81.0, "beatsNaivePct": 61.0, "rangeChecked": True, "reason": None}
    assert ra["rangeWindow"] == {"from": "FY24", "to": "FY26", "text": "Ranges come from how estimates missed in FY24 to FY26 results."}
    assert r["kinds"]["revenue"]["quarterly"]["rangeWindow"]["text"] == "Ranges come from how estimates missed in FY25 to FY27 results."
    assert ra["history"][-1] == {"period": "FY24", "value": 161.05} and len(ra["history"]) == 6
    # profit, annual: the latest year held flat, with the note and N from the table
    pa = r["kinds"]["profit"]["annual"]
    assert [p["value"] for p in pa["points"]] == [15.0] * 5 and pa["model"] == "naive"
    assert (pa["points"][0]["lo"], pa["points"][0]["hi"]) == (round(15 * math.exp(-0.1), 2), round(15 * math.exp(0.2), 2)) == (13.57, 18.32)
    assert pa["note"] == ("In past tests on 749 companies, no statistical model came closer than holding the latest year's profit flat, so this "
                          "estimate holds it flat; the range shows how far profit moved in those tests.")
    assert pa["accuracy"][0]["beatsNaivePct"] is None and "nothing to compare" in pa["accuracy"][0]["reason"]
    # quarters: the next four quarter ends after Sep 2026, Theta without the quarterly pattern for profit
    rq, pq = r["kinds"]["revenue"]["quarterly"], r["kinds"]["profit"]["quarterly"]
    assert [p["period"] for p in rq["points"]] == ["Dec 2026", "Mar 2027", "Jun 2027", "Sep 2027"] and pq["model"] == "theta_nsa"
    assert len(rq["history"]) == 12 and rq["points"][3]["rangeChecked"] is True   # the Large row says checked
    text = json.dumps(r).lower()
    assert not BANNED.search(text)


def test_a_horizon_never_checked_says_so():
    r = SV.build_response("ABC", "consolidated", sections(), None, fake_table(), "2026-12-13T21:40:00Z")
    assert r["sizeBucket"] is None and r["sizeNote"]
    p5 = r["kinds"]["revenue"]["annual"]["points"][4]
    assert p5["lo"] is not None and p5["rangeChecked"] is False and p5["rangeReason"] == SV.NOT_CHECKED and p5["percentiles"] == [7.5, 92.5]
    acc5 = r["kinds"]["revenue"]["annual"]["accuracy"][4]
    assert acc5["sizeUsed"] == "All" and acc5["coverage"] is None and acc5["reason"].startswith("Coverage:")


def test_before_the_first_accuracy_run_estimates_come_without_ranges_and_say_why():
    r = SV.build_response("ABC", "consolidated", sections(), "Large", {}, None)
    assert r["calibratedAt"] is None
    for kind in ("revenue", "profit"):
        for freq in ("annual", "quarterly"):
            b = r["kinds"][kind][freq]
            assert b["available"] and b["points"]
            assert all(p["lo"] is None and p["hi"] is None and p["rangeReason"] == "The range appears after tonight's accuracy test has run."
                       for p in b["points"])
            assert all(a["reason"] == SV.NO_CALIBRATION for a in b["accuracy"])
    assert r["kinds"]["profit"]["annual"]["note"] == SV.PROFIT_NOTE_NO_TABLE


def test_a_lender_uses_total_income_and_says_so():
    s = sections(bank=True, total_income=[150 * 1.08 ** k for k in range(6)])
    r = SV.build_response("BANK", "standalone", s, "Large", fake_table(), "x")
    ra = r["kinds"]["revenue"]["annual"]
    assert r["isLender"] and ra["basis"] == "total income (a bank or lender)" and ra["note"] == SV.LENDER_NOTE
    assert ra["history"][0]["value"] == 150.0
    none = sections(rev=[None] * 6, bank=True, qrev=None)
    rn = SV.build_response("BANK", "standalone", none, "Large", fake_table(), "x")["kinds"]["revenue"]
    assert not rn["annual"]["available"] and rn["annual"]["reason"].startswith("For a bank or lender, revenue here is its total income")
    assert rn["quarterly"]["reason"] == "No quarterly results are stored for this company."


def test_too_few_years_gives_the_reason():
    r = SV.build_response("NEW", "consolidated", sections(rev=REV[:3], prof=PROF[:3], qrev=QREV[:6], qprof=QPROF[:6]), "Small", fake_table(), "x")
    ra, pq = r["kinds"]["revenue"]["annual"], r["kinds"]["profit"]["quarterly"]
    assert not ra["available"] and not ra["points"] and ra["history"]
    assert ra["reason"] == "Needs at least 4 years reported one after another for a tested estimate; the latest unbroken run has 3."
    assert pq["reason"] == "Needs at least 8 quarters reported one after another for a tested estimate; the latest unbroken run has 6."
    gap = SV.build_response("GAP", "consolidated", sections(rev=[100, 110, None, 130, 140, 150]), "Small", fake_table(), "x")
    assert gap["kinds"]["revenue"]["annual"]["reason"].endswith("has 3 (an earlier figure is missing or a period was skipped).")


def test_no_range_from_too_few_past_tests_even_pooled():
    t = {k: (row(*k[:3], k[3], n=30) if k[3] == "All" and k[:3] == ("revenue", "annual", 2) else v) for k, v in fake_table(large_n=10).items()}
    p = SV.build_response("ABC", "consolidated", sections(), "Large", t, "x")["kinds"]["revenue"]["annual"]["points"]
    assert p[0]["lo"] is not None and p[1]["lo"] is None and p[1]["value"] is not None
    assert p[1]["rangeReason"] == "Only 30 past tests for this horizon so far (at least 50 are needed), so no measured range yet."


def test_a_range_scaled_from_a_shorter_horizon_says_so():
    t = fake_table()
    t[("revenue", "annual", 5, "All")] = row("revenue", "annual", 5, n=12, q_lo=-0.2 * math.sqrt(5 / 4), q_hi=0.3 * math.sqrt(5 / 4), level=85,
                                             coverage=None, checked=False, scaled_from=4)
    del t[("revenue", "annual", 5, "Large")]
    r = SV.build_response("ABC", "consolidated", sections(), "Large", t, "x")["kinds"]["revenue"]["annual"]
    p5, a5 = r["points"][4], r["accuracy"][4]
    assert p5["lo"] == pytest.approx(p5["value"] * math.exp(-0.2 * math.sqrt(1.25)), abs=0.01) and p5["rangeChecked"] is False
    assert p5["rangeReason"] == ("Too few results 5 years ahead in FY24 to FY26 to measure this range directly, so it is the 4-year range widened by "
                                 "the square root of 5/4; not yet checked on later results.")
    assert a5["scaledFrom"] == 4 and a5["n"] == 12 and a5["reason"].startswith("Coverage: Too few results 5 years ahead")


def scaled_table(q=0.5, floor=0.01, typical=0.15):
    t = fake_table()
    for h in range(1, 6):
        t[("profit", "annual", h, "All")] = row("profit", "annual", h, q_lo=-q, q_hi=q, method="scaled", floor=floor, typical=typical, beats=None)
        del t[("profit", "annual", h, "Large")]
    return t


def test_a_steady_company_gets_a_narrower_scaled_range_than_a_volatile_one_with_the_same_estimate():
    steady, volatile = [100, 105, 108, 115, 118, 125], [100, 80, 110, 90, 120, 125]
    got = {}
    for name, prof in (("steady", steady), ("volatile", volatile)):
        b = SV.build_response(name, "consolidated", sections(prof=prof), "Large", scaled_table(), "x")["kinds"]["profit"]["annual"]
        sd = BT.yearly_sd(prof, 1)
        assert b["spread"]["own"] == round(sd, 4) and b["spread"]["basis"] == "own" and "spread (standard deviation)" in b["spread"]["text"]
        p1, p3 = b["points"][0], b["points"][2]
        assert p1["value"] == 125.0 and p1["rangeMethod"] == "scaled" and b["accuracy"][0]["method"] == "scaled"
        assert p1["lo"] == pytest.approx(125 * math.exp(-0.5 * sd), abs=0.01) and p1["hi"] == pytest.approx(125 * math.exp(0.5 * sd), abs=0.01)
        assert p3["hi"] == pytest.approx(125 * math.exp(0.5 * sd * math.sqrt(3)), abs=0.01)          # wider with sqrt(h)
        got[name] = p1["hi"] / p1["lo"]
    assert got["steady"] < got["volatile"]
    assert not BANNED.search(json.dumps(b).lower())


def test_the_spread_floor_and_the_typical_spread_when_too_few_changes():
    b = SV.build_response("S", "consolidated", sections(prof=[100, 101, 102, 103, 104, 105]), "Large", scaled_table(floor=0.05), "x")
    p = b["kinds"]["profit"]["annual"]
    assert p["spread"]["basis"] == "floor" and p["spread"]["used"] == 0.05 and "at least 5.0%" in p["spread"]["text"]
    assert p["points"][0]["hi"] == pytest.approx(105 * math.exp(0.5 * 0.05), abs=0.01)
    b = SV.build_response("T", "consolidated", sections(prof=[-1, -2, 10, -3, 20, 125]), "Large", scaled_table(), "x")   # one yearly change
    p = b["kinds"]["profit"]["annual"]
    assert p["spread"]["basis"] == "typical" and p["spread"]["own"] is None and p["spread"]["used"] == 0.15
    assert p["spread"]["text"].startswith("Fewer than 3 yearly changes of this company's profit")
    assert p["points"][0]["hi"] == pytest.approx(125 * math.exp(0.5 * 0.15), abs=0.01)


def test_a_range_whose_top_is_over_three_times_its_bottom_is_not_shown():   # 4x until the lead review of 13 Dec 2026
    t = fake_table()
    t[("revenue", "annual", 3, "Large")] = row("revenue", "annual", 3, "Large", q_lo=-0.56, q_hi=0.56, n=120)   # e^1.12 = 3.06
    t[("revenue", "annual", 2, "Large")] = row("revenue", "annual", 2, "Large", q_lo=-0.54, q_hi=0.54, n=120)   # e^1.08 = 2.94
    p = SV.build_response("ABC", "consolidated", sections(), "Large", t, "x")["kinds"]["revenue"]["annual"]["points"]
    assert p[2]["value"] is not None and p[2]["lo"] is None and p[2]["hi"] is None and p[2]["rangeMethod"] is None
    assert p[2]["rangeReason"] == SV.TOO_WIDE == "Past estimates this far ahead missed by too much for a useful range."
    assert p[1]["lo"] is not None and p[1]["rangeReason"] is None
    assert all(x["lo"] is None and x["rangeReason"] == SV.TOO_WIDE for x in p[3:])   # the 4- and 5-year ranges (narrower rows) do not come back
    assert A.too_wide((1.0, 3.01)) and not A.too_wide((1.0, 3.0)) and not A.too_wide(None)
    # scaled: the same row is too wide for a volatile company and fine for a steady one
    s = SV.build_response("V", "consolidated", sections(prof=[100, 50, 120, 60, 140, 125]), "Large", scaled_table(q=1.0), "x")
    assert s["kinds"]["profit"]["annual"]["points"][0]["rangeReason"] == SV.TOO_WIDE
    s = SV.build_response("S", "consolidated", sections(prof=[100, 105, 108, 115, 118, 125]), "Large", scaled_table(q=1.0), "x")
    assert s["kinds"]["profit"]["annual"]["points"][0]["lo"] is not None


def test_a_loss_year_is_held_flat_without_a_range():
    r = SV.build_response("LOSS", "consolidated", sections(prof=[10, 11, 12, 13, 14, -5]), "Mid", fake_table(), "x")
    pa = r["kinds"]["profit"]["annual"]
    assert pa["available"] and [p["value"] for p in pa["points"]] == [-5.0] * 5
    assert all(p["lo"] is None and p["hi"] is None and p["rangeReason"] == SV.LOSS_FLAT for p in pa["points"])


# -------------------------------------------------------------------------------------------------------------- API
@pytest.mark.integration
async def test_forecast_is_platinum_only_and_answers(app, anon):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:     # the table outlives the test database's reset: start from "before the first run"
        await conn.execute("DELETE FROM forecast_calibration")
    assert (await anon.get("/api/forecast/RELIANCE")).status_code == 401
    gold = await signed_in(app, "fg@example.com", plan="gold")
    r = await gold.get("/api/forecast/RELIANCE")
    assert r.status_code == 403 and r.json()["detail"]["status"] == "plan_required" and '"points"' not in r.text
    plat = await signed_in(app, "fp@example.com", plan="platinum")
    ok = await plat.get("/api/forecast/reliance")
    assert ok.status_code == 200 and ok.headers["cache-control"] == "private, no-store"
    j = ok.json()
    assert j["symbol"] == "RELIANCE" and j["calibratedAt"] is None and j["kinds"]["revenue"]["annual"]["available"]
    assert j["kinds"]["revenue"]["annual"]["points"][0]["rangeReason"] == SV.NO_CALIBRATION
    assert (await plat.get("/api/forecast/NOTSTORED")).status_code == 404
    assert (await plat.get("/api/forecast/bad%20sym")).status_code == 400
    assert (await plat.get("/api/forecast/RELIANCE?statement=other")).status_code == 422
    again = await plat.get("/api/forecast/RELIANCE")
    assert again.status_code == 200 and again.json() == j
    # the nightly job on the stored report: one company is too few results for a range, so nothing is replaced and the job says why
    from finlit.forecast import job as J
    store = app.state.store
    res = await J.run(store)
    assert res["status"] == "ok" and res["companies"] >= 1 and res["scored"] > 0 and res["written"] == 0 and "previous rows are kept" in res["reason"]
    assert (await plat.get("/api/forecast/RELIANCE")).json()["calibratedAt"] is None
    # rows written by a run are read at once (the cache key carries the run's stamp), and a second write replaces them, never adds to them
    rows = [A.CalRow(k, f, h, "All", -0.1, 0.2, 80, 500, 81.0, 10.0, None if (k, f) == ("profit", "annual") else 55.0, True, 300,
                     "FY24" if f == "annual" else "FY25", "FY26" if f == "annual" else "FY27", None,
                     "scaled" if (k, f) == ("profit", "annual") else "pooled", 0.05, 0.2)
            for (k, f) in A.SHOWN for h in range(1, (6 if f == "annual" else 5))]
    assert await J.write(store.pool, rows, store.redis) == 18
    after = (await plat.get("/api/forecast/RELIANCE")).json()
    assert after["calibratedAt"] and after["calibratedAt"].endswith("Z")
    b = after["kinds"]["revenue"]["annual"]
    p1 = b["points"][0]
    assert p1["lo"] == pytest.approx(p1["value"] * math.exp(-0.1), abs=0.01) and b["rangeWindow"]["text"].endswith("FY24 to FY26 results.")
    assert b["accuracy"][0]["sizeUsed"] == "All" and after["kinds"]["profit"]["annual"]["note"].startswith("In past tests on 300 companies")
    pa = after["kinds"]["profit"]["annual"]                 # a scaled row: the API scales it by the company's own spread from the stored report
    sd = pa["spread"]["used"]
    assert pa["accuracy"][0]["method"] == "scaled" and sd >= 0.05
    if pa["points"][0]["lo"] is not None:
        p0 = pa["points"][0]
        assert p0["rangeMethod"] == "scaled" and p0["lo"] == pytest.approx(p0["value"] * math.exp(-0.1 * sd), rel=1e-4)   # sd shown to 4 places
    assert await J.write(store.pool, rows, store.redis) == 18
    table, at = await J.read(store.pool)
    pa1 = table[("profit", "annual", 1, "All")]
    assert len(table) == 18 and at and pa1.method == "scaled" and pa1.spread_floor == 0.05
    for c in (gold, plat):
        await c.aclose()
