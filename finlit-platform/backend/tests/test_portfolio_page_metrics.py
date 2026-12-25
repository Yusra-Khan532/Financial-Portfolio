"""The Equity portfolio page engine against the handover pack: its 7 tests, the two stored sample pages reproduced from the pack's CSVs, and the wording check."""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from finlit.portfolio_page import inputs, metrics as pm

DATA = Path(__file__).parent / "fixtures" / "portfolio_page"


def synthetic(n_weeks=105, blocks=((4, 0.8), (3, 0.6), (5, 0.0)), seed=7):
    rng = np.random.default_rng(seed)
    market = rng.normal(0, 0.02, n_weeks)
    cols, meta, k = {}, {}, 0
    for b, (size, rho) in enumerate(blocks):
        f = rng.normal(0, 0.03, n_weeks)
        for _ in range(size):
            e = rng.normal(0, 0.03, n_weeks)
            r = 0.002 + np.sqrt(rho) * f + np.sqrt(1 - rho) * e
            cols[f"S{k:02d}"] = 100 * np.cumprod(1 + r)
            meta[f"S{k:02d}"] = {"name": f"Share {k}", "sector": f"Sector {b}", "size": "L", "mcap_cr": 1000 * (k + 1)}
            k += 1
    idx = pd.date_range("2024-11-01", periods=n_weeks, freq="W-FRI")
    nifty = pd.Series(10000 * np.cumprod(1 + market), index=idx)
    return pd.DataFrame(cols, index=idx), nifty, meta


def test_effective_stocks_limits():
    assert math.isclose(pm.effective_stocks(np.eye(10)), 10, rel_tol=1e-9)
    assert math.isclose(pm.effective_stocks(np.ones((10, 10))), 1, rel_tol=1e-6)
    C = np.full((5, 5), 0.3) + 0.7 * np.eye(5)
    assert math.isclose(pm.effective_stocks(C), 25 / (5 + 20 * 0.09), rel_tol=1e-9)


def test_score_formula_and_bands():
    s = pm.diversification_score(15, 8)
    assert (s["score"], s["band"]) == (100, "Widely spread")
    s = pm.diversification_score(1, 1)
    assert (s["score"], s["band"]) == (0, "Concentrated")
    s = pm.diversification_score(6.3, 4.8)
    assert s["comovement"] == 68 and s["sector_spread"] == 75 and s["score"] == 71


def test_page_on_synthetic_blocks():
    wc, nifty, meta = synthetic()
    p = pm.build_page(wc, nifty, meta)
    assert p["weeks"] == pm.WEEKS
    assert [g["letter"] for g in p["groups"]][:2] == ["A", "B"]
    assert set(p["groups"][0]["members"]) == {"S00", "S01", "S02", "S03"}
    n = len(meta)
    assert p["segments"]["same"]["pairs"] + p["segments"]["cross"]["pairs"] == n * (n - 1) // 2
    assert p["segments"]["same"]["avg"] > p["segments"]["cross"]["avg"]
    for mode in ("eq", "mc"):
        assert abs(sum(p["share_risk"][mode].values()) - 100) < 0.05
        assert len(p["summary"][mode]) <= 5
    assert p["order"][:4] == p["groups"][0]["members"]


def test_wording_limits_on_every_reading():
    wc, nifty, meta = synthetic()
    readings = pm.build_page(wc, nifty, meta)["readings"]
    for name in ("sample_12", "sample_40"):
        readings += json.loads((DATA / f"{name}.json").read_text())["page"]["readings"]
    assert readings
    for x in readings:
        assert not pm.BANNED_WORDS.search(x["text"]), x["text"]


def test_too_few_shares_and_short_history():
    wc, nifty, meta = synthetic(blocks=((2, 0.5),))
    p = pm.build_page(wc, nifty, meta)
    assert [x["rule"] for x in p["readings"]] == ["D3"]
    wc, nifty, meta = synthetic()
    wc.iloc[:70, 0] = np.nan
    p = pm.build_page(wc, nifty, meta)
    assert "S00" in p["short_history"] and "S00" not in p["order"]
    assert any(x["rule"] == "D1" for x in p["readings"])


def test_tied_largest_sector_names_both():
    wc, nifty, meta = synthetic(blocks=((3, 0.5), (3, 0.5), (2, 0.0)))
    texts = [x["text"] for x in pm.build_page(wc, nifty, meta)["readings"] if x["rule"] == "C1" and x["mode"] == "eq"]
    assert texts == ["Sector 0 and Sector 1 are the largest sectors at 37.5% each."]


SAMPLES = [("sample_12", 71, 6.3, 0.55, 0.18, 2), ("sample_40", 84, 8.5, 0.49, 0.23, 7)]


def test_sample_figures():
    for name, score, eff, same, cross, groups in SAMPLES:
        p = json.loads((DATA / f"{name}.json").read_text())["page"]
        assert p["score"]["score"] == score and p["score"]["effective_stocks"] == eff, name
        assert p["segments"]["same"]["avg"] == same and p["segments"]["cross"]["avg"] == cross, name
        assert len(p["groups"]) == groups, name


@pytest.mark.parametrize("name", ["sample_12", "sample_40"])
def test_build_page_reproduces_the_stored_sample(name):
    stored = json.loads((DATA / f"{name}.json").read_text())
    closes = pd.read_csv(DATA / f"{name}_weekly_close.csv", index_col="week_ending", parse_dates=True)
    nifty = closes.pop("NIFTY 50")
    page = pm.build_page(closes, nifty, stored["inputs"]["meta"])
    assert json.dumps(page, sort_keys=True) == json.dumps(stored["page"], sort_keys=True)


@pytest.mark.parametrize("name", ["sample_12", "sample_40"])
def test_site_inputs_give_the_same_page_as_the_csv(name):
    """The same closes arriving as the site stores them (dated bars, mid-week dates, daily NIFTY rows) land on the same Fridays and the same page."""
    stored = json.loads((DATA / f"{name}.json").read_text())
    closes = pd.read_csv(DATA / f"{name}_weekly_close.csv", index_col="week_ending", parse_dates=True)
    nifty = closes.pop("NIFTY 50")
    prices = {s: {"t": [(d - pd.Timedelta(days=2)).strftime("%Y-%m-%d") for d in closes.index], "c": closes[s].tolist()} for s in closes.columns}   # Wednesday bars
    rows = [{"d": d.strftime("%Y-%m-%d"), "c": float(c)} for d, c in nifty.items()]
    week = inputs.iso_key((closes.index[-1] + pd.Timedelta(days=3)).strftime("%Y-%m-%d"))     # the week after the last Friday is the unfinished one
    page = inputs.run(prices, rows, stored["inputs"]["meta"], week)
    extra = page.pop("first_k")                           # the one addition to the pack's object: long lists only
    assert (extra is None) == (page["layout"] == "short") and (extra is None or extra["k"] == 12 and extra["rest"] == 28)
    assert json.dumps(page, sort_keys=True) == json.dumps(stored["page"], sort_keys=True)


# ---------------------------------------------------------------------------------------------------------------
# Developer file 28: the same spread score with each share counted by its value (Your portfolio score and the top cards, once every share has a quantity)
# ---------------------------------------------------------------------------------------------------------------
def test_spread_by_value_limits():
    w = np.array([0.5, 0.3, 0.2])
    assert math.isclose(pm.effective_stocks_by_value(np.eye(3), w), 1 / float((w ** 2).sum()), rel_tol=1e-9)    # unrelated: the equal holdings it is worth
    assert math.isclose(pm.effective_stocks_by_value(np.ones((3, 3)), w), 1, rel_tol=1e-6)                       # move as one: one, whatever the amounts
    C = np.full((5, 5), 0.3) + 0.7 * np.eye(5)
    assert math.isclose(pm.effective_stocks_by_value(C, np.ones(5)), pm.effective_stocks(C), rel_tol=1e-9)        # equal amounts: the page's own figure
    secs = ["Banks", "Banks", "IT", "Energy"]
    assert math.isclose(pm.effective_sectors_by_value(secs, np.ones(4)), pm.effective_sectors(secs), rel_tol=1e-9)
    assert math.isclose(pm.effective_sectors_by_value(secs, np.array([0.1, 0.1, 0.7, 0.1])), 1 / (0.2 ** 2 + 0.7 ** 2 + 0.1 ** 2), rel_tol=1e-9)


def test_spread_by_value_with_equal_amounts_is_the_pages_score_and_money_in_one_share_reads_lower():
    frame, nifty, meta = synthetic()
    page = pm.build_page(frame, nifty, meta)
    r, _, _ = pm.weekly_returns(frame, nifty)
    sector = {s: meta[s]["sector"] for s in meta}
    eq = pm.spread_by_value(r, sector, {s: 1 / len(meta) for s in meta})
    assert eq == page["score"]
    heavy = {s: (0.78 if s == "S00" else 0.02) for s in meta}                      # 78% in one share, 2% in each of the other eleven
    hv = pm.spread_by_value(r, sector, heavy)
    assert hv["score"] < eq["score"] and hv["effective_stocks"] < eq["effective_stocks"] and hv["effective_sectors"] < eq["effective_sectors"]
    assert set(hv) == set(eq)


def test_a_share_with_the_same_price_all_year_is_left_out_of_co_movement_and_the_rest_is_unchanged():
    """24 Dec 2026: a held share whose close never changed in the window has zero variance, so its correlation with everything is NaN; that NaN crashed
    the page (LinAlgError in the eigenvalues) and the spread score. Now it is left out of the co-movement figures, said in a data reading, and every
    figure of the other shares is exactly the page of the list without it (it still counts in the sector spread)."""
    wc, nifty, meta = synthetic()
    flat = wc.copy()
    flat["S03"] = 100.0
    page = pm.build_page(flat, nifty, meta)                                         # crashed before: LinAlgError: Eigenvalues did not converge
    assert page["flat"] == ["S03"] and "S03" not in page["order"] and page["short_history"] == []
    assert [x["text"] for x in page["readings"] if x["rule"] == "D5"] == [
        "S03 had the same price every week of the year, so it is left out of the co-movement figures."]
    without = pm.build_page(wc.drop(columns=["S03"]), nifty, {s: m for s, m in meta.items() if s != "S03"})
    for k in ("order", "corr", "groups", "segments", "within", "avg_with_rest", "near_duplicates"):
        assert page[k] == without[k], k
    assert page["score"]["effective_stocks"] == without["score"]["effective_stocks"]
    assert page["score"]["effective_sectors"] == pm.build_page(wc, nifty, meta)["score"]["effective_sectors"]   # still one of the list's shares by sector
    r, _, _ = pm.weekly_returns(flat, nifty)
    by_value = pm.spread_by_value(r, {s: meta[s]["sector"] for s in meta}, {s: 1 / len(meta) for s in meta})   # crashed before too
    assert by_value == page["score"]
    assert "flat" not in pm.build_page(wc, nifty, meta)                                    # a list without one: the page is exactly as before


def test_moving_splits_out_only_the_shares_with_no_price_change():
    wc, nifty, _ = synthetic(blocks=((3, 0.5),))
    wc["S01"] = 50.0
    r, _, _ = pm.weekly_returns(wc, nifty)
    moved, flat = pm.moving(r)
    assert flat == ["S01"] and list(moved.columns) == ["S00", "S02"]
    assert moved.equals(r[["S00", "S02"]])
