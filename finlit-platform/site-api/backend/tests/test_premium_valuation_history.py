"""Model 3.6.22 (owner, 15 December 2026; LTM Ltd, the former LTIMindtree).

LTM's Valuation pillar read 0/100: P/E vs sector was 25.35x / 1.41x = 17.98x ("Very weak") against an Upstox "sector" P/E of 1.41x (its 12 IT peers'
median is 22.8x), and P/E vs own history repeated it ("history unavailable": the provider's ratio rows under the renamed symbol held 3 of the 8
quarter-ends needed). These tests replay both on real inputs: an implausible reported benchmark is set aside for the peer median, and the own
history is completed from the model's own closing prices and results."""
from copy import deepcopy
from datetime import date, timedelta
import json
from pathlib import Path

import pytest

from backend import premium_history as H, premium_service
from backend.benchmark_resolution import implausible, reported_benchmarks, screen_reported
from backend.premium_data import adapt_inputs
from backend.premium_model_config import MODEL_VERSION
from backend.premium_presentation import history_text, set_aside_text

AUDIT = Path(__file__).parent / "fixtures" / "premium_stock_audit_2026_10_18.json"


def fixture(i=0):
    return json.loads(AUDIT.read_text())["stocks"][i]


def factors(report):
    return {item["metric"]: item for part in report["review"]["parts"] for bucket in ("pros", "cons", "mixed", "unavailable") for item in part.get(bucket, [])}


def daily(start, end, price):
    out, d = [], start
    while d <= end:
        if d.weekday() < 5:
            out.append((d, price(d), 1000))
        d += timedelta(days=1)
    return out


QEND = [date(2023, 12, 31), date(2024, 3, 31), date(2024, 6, 30), date(2024, 9, 30), date(2024, 12, 31), date(2025, 3, 31),
        date(2025, 6, 30), date(2025, 9, 30), date(2025, 12, 31), date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30)]


def test_model_version():
    assert MODEL_VERSION == "3.6.22"


# ---------------------------------------------------------------- the rebuilt history
def test_quarter_end_pe_is_the_close_over_the_trailing_four_quarters_eps():
    """LTM's own figures (₹): quarterly EPS about 38-45, closes 6,136 (Sep 2024) ... 4,083 (Sep 2026). My hand check: 9 quarter-ends, median 30.9x."""
    eps = [38.0, 38.5, 39.0, 41.65, 35.14, 39.45, 39.04, 50.68, 35.25, 44.32, 46.15, 50.54]
    quarters = [(d, e, e * 29.6) for d, e in zip(QEND, eps)]
    closes = {date(2024, 9, 30): 6136.1, date(2024, 12, 31): 5678.0, date(2025, 3, 31): 4491.4, date(2025, 6, 30): 5293.0, date(2025, 9, 30): 5075.0,
              date(2025, 12, 31): 6035.5, date(2026, 3, 31): 4200.7, date(2026, 6, 30): 3762.6, date(2026, 9, 30): 4083.0}
    prices = daily(date(2023, 1, 2), date(2026, 12, 14), lambda d: next((v for k, v in sorted(closes.items()) if d <= k), 4000.))
    pe = H.quarter_pe(quarters, prices, date(2026, 12, 15))
    assert sorted(pe) == [(d.year, d.month) for d in QEND[3:]]                           # the first window needs four quarters
    assert pe[(2024, 9)] == pytest.approx(6136.1 / sum(eps[0:4]))
    assert pe[(2026, 9)] == pytest.approx(4083.0 / sum(eps[8:12]))


def test_a_split_inside_the_quarters_starts_the_rebuilt_history_after_it():
    eps = [10.] * 6 + [5.] * 6                                                               # a 1:2 split: EPS halves, profit does not
    quarters = [(d, e, 100.) for d, e in zip(QEND, eps)]
    prices = daily(date(2023, 1, 2), date(2026, 12, 14), lambda d: 200.)
    pe = H.quarter_pe(quarters, prices, date(2026, 12, 15))
    assert sorted(pe) == [(2026, 3), (2026, 6), (2026, 9)]                                   # only windows wholly after the split (Jun 2025)
    assert pe[(2026, 3)] == pytest.approx(200. / 20.)


def test_a_gap_in_the_quarters_or_no_close_near_the_date_gives_no_figure():
    eps = [10.] * 12
    quarters = [(d, e, 100.) for i, (d, e) in enumerate(zip(QEND, eps)) if i != 6]           # Jun 2025 missing
    prices = daily(date(2023, 1, 2), date(2026, 12, 14), lambda d: 200.)
    pe = H.quarter_pe(quarters, prices, date(2026, 12, 15))
    assert (2025, 6) not in pe and (2025, 9) not in pe and (2026, 3) not in pe and (2026, 6) in pe
    gap = [p for p in prices if not (date(2026, 9, 15) <= p[0] <= date(2026, 9, 30))]       # no close in the 10 days before 30 Sep 2026
    assert (2026, 9) not in H.quarter_pe([(d, e, 100.) for d, e in zip(QEND, eps)], gap, date(2026, 12, 15))


def test_half_year_pb_uses_the_latest_balance_sheet_and_its_years_share_count():
    balances = [(date(2024, 3, 31), 1000.), (date(2024, 9, 30), 1100.), (date(2025, 3, 31), 1200.), (date(2025, 9, 30), 1300.)]
    annual = [(date(2024, 3, 31), 10., 100.), (date(2025, 3, 31), 12., 120.)]                # 10 crore shares implied both years
    prices = daily(date(2023, 1, 2), date(2025, 12, 31), lambda d: 500.)
    pb = H.half_year_pb(balances, annual, prices, date(2025, 12, 31))
    assert pb[(2024, 6)] == pytest.approx(500. / (1000. / 10.))
    assert pb[(2024, 12)] == pytest.approx(500. / (1100. / 10.))
    assert pb[(2025, 12)] == pytest.approx(500. / (1300. / 10.))


def test_rebuilt_figures_only_fill_empty_dates_and_never_when_they_disagree_with_the_provider():
    provider = {(2026, 3): 25., (2026, 6): 21., (2026, 9): 23.}
    rebuilt = {(2026, 3): 24.8, (2026, 6): 21.3, (2026, 9): 23.2, (2025, 12): 37.6, (2025, 9): 30.9, (2025, 6): 33.2, (2025, 3): 28.9, (2024, 12): 36.8}
    merged, info = H.complete(provider, rebuilt)
    assert merged[(2026, 3)] == 25. and len(merged) == 8                                     # the provider's figure is kept where it has one
    assert info["providerCount"] == 3 and info["rebuiltCount"] == 5 and info["check"] == "agrees"
    merged, info = H.complete(provider, {k: v * 2 for k, v in rebuilt.items()})             # e.g. prices on another share basis
    assert merged == provider and info["rebuiltCount"] == 0 and info["check"] == "disagrees"


def test_a_renamed_company_with_three_provider_quarter_ends_gets_its_own_history_back():
    """Real inputs (the audit fixture's company): its provider P/E rows are cut to the last three quarter-ends (LTM: 3 of 8), and the history prices
    (server._history_prices) are real closes: at each quarter-end the provider's own P/E x the company's own trailing EPS. The rebuilt history must
    find the provider's own 5-year median again."""
    stock = fixture(0)
    raw, as_of = deepcopy(stock["raw"]), date(2026, 10, 18)
    full, _, _, _, _, _ = adapt_inputs(deepcopy(raw), stock["symbol"], as_of, "consolidated")
    assert full["own_5y_median_pe"] is not None
    from backend.financial_records import items, field_date, first
    rows = items(raw["ratios"], "price_ratios", "data")
    quarters = sorted((field_date(r), first(r, "eps", "basicEps", "dilutedEps")) for r in items(raw["quarterly"], "financials", "data"))
    by_end = {}
    for r in sorted(rows, key=field_date):                           # the provider's last P/E row of each quarter
        d = field_date(r)
        end = date(d.year, (d.month - 1) // 3 * 3 + 3, [31, 30, 30, 31][(d.month - 1) // 3])
        if (end - d).days <= 10:
            by_end[end] = r["pe"]
    closes = {}
    for k in range(3, len(quarters)):
        end, window = quarters[k][0], quarters[k - 3:k + 1]
        if end in by_end and all(e is not None for _, e in window):
            closes[end] = by_end[end] * sum(e for _, e in window)
    assert len(closes) >= 8
    raw["historyPrices"] = {"price": [{"date": d.isoformat(), "close": c} for d, c in sorted(closes.items())]}
    keep = sorted(rows, key=field_date)[-3:]
    raw["ratios"] = {"price_ratios": keep}
    short, _, _, _, _, _ = adapt_inputs(raw, stock["symbol"], as_of, "consolidated")
    info = short["benchmark_details"]["own_5y_median_pe"]
    assert info["providerCount"] <= 3 and info["rebuiltCount"] >= 5 and info["rebuildCheck"] in ("agrees", "no common date")
    assert short["own_5y_median_pe"] is not None and info["positiveCount"] >= 8
    assert short["own_5y_median_pe"] == pytest.approx(full["own_5y_median_pe"], rel=.15)
    without, _, _, _, _, _ = adapt_inputs({**raw, "historyPrices": None}, stock["symbol"], as_of, "consolidated")
    assert without["own_5y_median_pe"] is None                       # one year of prices alone cannot rebuild it: the row says so (below)


# ---------------------------------------------------------------- the benchmark check
@pytest.mark.parametrize("key,value,company,aside", [
    ("pe", 1.41, 25.35, True),     # LTM: Upstox's sector P/E
    ("pe", 22.8, 25.35, False),    # its peers' median
    ("pe", 2.9, None, True),       # below the floor whatever the company's own P/E
    ("pe", 4.0, 25.35, True),      # more than 5 times below
    ("pe", 6.0, 25.35, False),
    ("pb", 0.15, 5.08, True), ("pb", 4.0, 5.08, False), ("pb", 30., 5.08, True),
])
def test_an_implausible_reported_benchmark_is_named(key, value, company, aside):
    assert (implausible(key, value, company) is not None) is aside


def test_set_aside_benchmarks_are_dropped_with_their_reason():
    values = {"industry_median_pe": 4.0, "industry_median_pb": 4.0}
    details = {"industry_median_pe": {"provider": "Upstox", "scope": "sector"}, "industry_median_pb": {"provider": "Upstox", "scope": "sector"}}
    kept, kept_d, aside = screen_reported(values, details, {"pe": 25.35, "pb": 5.08})
    assert kept == {"industry_median_pb": 4.0} and aside["industry_median_pe"]["value"] == 4.0
    assert "more than 5 times below the company's own P/E of 25.35x" in aside["industry_median_pe"]["reason"]


def test_report_sets_aside_upstoxs_implausible_sector_pe_and_uses_the_peer_median(monkeypatch):
    """The LTM case end to end on real inputs: Upstox's sector P/E far below the company's own is set aside, the peer median is calculated and
    used, and the factor row says what happened."""
    stock = fixture(1)                                                # TCS: an IT company, like LTM
    raw = deepcopy(stock["raw"])
    raw["benchmarkObservations"] = reported_benchmarks([], [{"name": "P/E", "sector_value": 1.41}, {"name": "P/B", "sector_value": 2.38}], "2026-12-15")
    asked = []

    def peers(*args):
        asked.extend(args[-1])
        return {"industry_median_pe": 22.8}, {"metrics": {"industry_median_pe": {"value": 22.8, "provider": "FinEdge", "scope": "industry",
                                                                             "method": "available peer median", "positiveCount": 12, "observedCount": 12, "universeCount": 12}}}
    monkeypatch.setattr("backend.premium_benchmarks.peer_benchmark", peers)
    report = premium_service.generate_report(None, stock["symbol"], "Example", "consolidated", "a" * 32, "2026-12-15T12:00:00+00:00",
                                             lambda *a: (raw, [], "consolidated", {}))
    assert asked == ["pe"]                                           # only the set-aside P/E is looked up
    assert report["inputs"]["industry_median_pe"] == 22.8 and report["inputs"]["industry_median_pb"] == 2.38
    assert report["benchmark"]["metrics"]["industry_median_pe"]["setAside"]["value"] == 1.41
    pe = factors(report)["PE_VS_INDUSTRY"]
    assert "Upstox's sector P/E of 1.41x was set aside: a P/E of 1.41x is below 3x" in pe["comparisonText"] and "22.80x" in pe["comparisonText"]
    assert report["rating"]["modelVersion"] == "3.6.22"


def test_a_plausible_reported_benchmark_is_used_as_before(monkeypatch):
    stock = fixture(0)
    raw = deepcopy(stock["raw"])
    raw["benchmarkObservations"] = reported_benchmarks([], [{"name": "P/E", "sector_value": 25}, {"name": "P/B", "sector_value": 2.38}], "2026-12-15")
    monkeypatch.setattr("backend.premium_benchmarks.peer_benchmark", lambda *a: (_ for _ in ()).throw(AssertionError("no P/E lookup")) if "pe" in a[-1] else ({}, {}))
    report = premium_service.generate_report(None, stock["symbol"], "Example", "consolidated", "a" * 32, "2026-12-15T12:00:00+00:00",
                                             lambda *a: (raw, [], "consolidated", {}))
    assert report["inputs"]["industry_median_pe"] == 25 and "setAside" not in report["benchmark"]["metrics"]["industry_median_pe"]


# ---------------------------------------------------------------- the words on the page
def test_history_unavailable_is_said_plainly_with_where_the_readings_came_from():
    short = {"positiveCount": 3, "minimumCount": 8, "value": None, "providerCount": 3, "rebuiltCount": 0, "rebuildCheck": "no common date"}
    assert history_text("P/E", short) == (" Own P/E history unavailable: 3 of the 8 quarter-end readings needed in the last 5 years "
                                          "(all from the provider's ratio rows).")
    done = {"positiveCount": 11, "minimumCount": 8, "value": 30.9, "providerCount": 3, "rebuiltCount": 8, "rebuildCheck": "agrees"}
    assert history_text("P/E", done) == (" Own-history median from 11 quarter-end readings (3 from the provider's ratio rows, 8 rebuilt from the "
                                         "closing price and the trailing four quarters' EPS).")
    off = {**short, "rebuildCheck": "disagrees", "rebuildCheckRatio": 2.0}
    assert "differed from the provider's own by 100%" in history_text("P/E", off)
    assert history_text("P/B", {**short, "minimumCount": 8}).startswith(" Own P/B history unavailable: 3 of the 8 half-year-end readings")


def test_set_aside_text():
    info = {"setAside": {"provider": "Upstox", "scope": "sector", "value": 1.41, "reason": "it is more than 5 times below the company's own P/E of 25.35x"}}
    assert set_aside_text("P/E", info) == " Upstox's sector P/E of 1.41x was set aside: it is more than 5 times below the company's own P/E of 25.35x."
    assert set_aside_text("P/E", {}) == ""


def test_a_short_finedge_price_series_is_completed_from_upstox_for_this_history_only():
    """A renamed company's FinEdge series can start at the rename: under ~4.5 years, Upstox's six-year series (by ISIN) is used for the history."""
    from backend import server
    short = [{"date": "2026-03-02", "close": 5000}, {"date": "2026-12-14", "close": 4100}]
    six = [{"date": "2020-12-14", "close": 3000}, {"date": "2026-12-14", "close": 4100}]
    asked = []
    fetch = lambda key: asked.append(key) or six
    assert server._history_prices(short, "NSE_EQ|INE214T01019", fetch) == {"price": six, "source": "upstox"} and asked == ["NSE_EQ|INE214T01019"]
    long_enough = [{"date": "2021-01-04", "close": 3000}, {"date": "2026-12-14", "close": 4100}]
    assert server._history_prices(long_enough, "key", fetch) is None and len(asked) == 1     # FinEdge covers the window: no extra request
    assert server._history_prices(short, None, fetch) is None                               # no Upstox instrument
    assert server._history_prices(short, "key", lambda k: short) is None                    # Upstox is no longer: nothing gained
    assert server._history_prices(short, "key", lambda k: (_ for _ in ()).throw(RuntimeError("down"))) is None   # a failure never stops a report
