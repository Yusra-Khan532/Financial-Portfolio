"""Task #659 (developer pack advanced-screener-update): the All-rounders group and its four screens, the Result and Institutions columns, the daily figures
they read from the site's own prices, and the changed rules of the ready-made screens.

The first part ports every case of the pack's reference/test_rules.py onto the site's own engine (same inputs, same pass or fail); the rest proves each
changed rule, the verdict being the Results page's own, the group order and the edge cases of SPEC-all-rounders section 7."""
import copy
import json
from datetime import date, timedelta

import numpy as np
import pytest
from types import SimpleNamespace

from finlit import result_verdicts as RV
from finlit.pattern_engine import BIG_REVERSAL_FALL, below_52w_before
from finlit.presets import api as papi, engine, modellists as M, service
from finlit.presets.registry import (AR_GROUP, AR_IDS, BY_ID, FEATURED_GROUPS, GROUPS, KEY_COLS, LOW_VOL_CUT, PATTERN_LIVE_TEXT, PATTERN_OWN, REGISTRY_VERSION,
                                    WORDS)
from finlit.screener.compute import compute
from finlit.screener.data import Table
from test_integration import store  # noqa: F401  (fixture)

DAY = date(2026, 12, 11)
N500 = 8.3          # the reference tests' Nifty 500 6-month return
PROV = ["include-provisional"]
S1, S2, S3, S4 = AR_IDS


# ------------------------------------------------------------------------------------------------------------ a company as the reference's base()
def base(**kw):
    """The reference's company that passes screens 1 to 4, in the reference's own field names (mapped onto the site's fields by frame())."""
    c = {"symbol": "TEST", "prism_status": "RATED", "prism_label": "HEALTHY", "prism_fundamental": 80, "prism_valuation": 50, "prism_quality": 75, "prism_risk": 80,
         "prism_st": "Uptrend", "prism_lt": "Uptrend", "lead": "leader", "cls_sector": "Industrials", "debt_to_equity": 0.4, "ret_6m": 30.0, "pct_from_high": 3.0,
         "bars": 400, "close": 500.0, "tv20_cr": 5.0, "sma50": 480.0, "sma200": 420.0, "adr20": 2.5,
         "lists5": {"pattern-tight_range"}, "lists_today": {"strong-results"}}
    c.update(kw)
    return c


def frame(companies, n500=N500, adr_med=None):
    """The site's frame for the reference companies: screener-table metrics (6-month return, % from high, debt to equity), the Prism fields, the daily
    figures the nightly job reads from the site's own prices (sh_*), the peer label, today's and the 4 earlier sessions' Setups and Chart patterns lists,
    today's Strong results list and the Nifty 500's 6-month return."""
    rows, pz = [], {}
    for c in companies:
        m = {"market_cap": 5000, "ret_6m": c.get("ret_6m"), "pct_from_high": c.get("pct_from_high"), "debt_to_equity": c.get("debt_to_equity")}
        rows.append({"symbol": c["symbol"], "name": c["symbol"].title(), "sector": "S", "industry": "I", "band": "mixed",
                     "metrics": json.dumps({k: v for k, v in m.items() if v is not None})})
        pz[c["symbol"]] = {"prism_final": 70, "prism_status": c.get("prism_status"), "prism_label": c.get("prism_label"),
                           **{k: c.get(k) for k in ("prism_fundamental", "prism_valuation", "prism_quality", "prism_risk", "prism_st", "prism_lt", "cls_sector")},
                           "cls_industry": c.get("cls_industry", "Capital goods"),
                           "sh_sessions": c.get("bars"), "sh_close": c.get("close"), "sh_tv20_cr": c.get("tv20_cr"), "sh_sma50": c.get("sma50"),
                           "sh_sma200": c.get("sma200"), "sh_adr20": c.get("adr20"),
                           "sr_lead": 1.0 if c.get("lead") == "leader" else (0.0 if c.get("lead") else None)}
    fr = engine.Frame(Table(rows, {}, {}, None), pz, DAY)
    fr.nifty500_6m, fr.nifty500_day = n500, (DAY.isoformat() if n500 is not None else None)
    fr.setups_marked = True                     # today's Setups and Chart patterns lists given here, not worked out
    fr.setup_today = {c["symbol"]: set(c.get("lists5") or ()) for c in companies}
    fr.setup_hist = {}
    fr.strong_today = {c["symbol"] for c in companies if "strong-results" in (c.get("lists_today") or ())}
    if adr_med is not None:
        fr.__dict__["_adr_med"] = [adr_med]     # the reference passes the day's median in; the site works it out (proved below)
    return fr


def syms(body):
    return [r["symbol"] for r in body.get("exportRows") or body["rows"]]


def t(c, screen, n500=N500, adr_med=3.6, prov=False):
    """The reference's t(): does the company pass screen 1 to 4 (with the common checks), here through the site's own engine."""
    return c["symbol"] in syms(engine.run(frame([c], n500, adr_med), BY_ID[AR_IDS[screen - 1]], PROV if prov else None))


# ------------------------------------------------------------------------------------------------------------ the reference's cases, ported
def test_base_passes_all_four():
    assert all(t(base(), s) for s in (1, 2, 3, 4))


def test_weak_label_fails_everywhere():
    assert not any(t(base(prism_label="WEAK"), s) for s in (1, 2, 3, 4))


def test_provisional_only_with_chip():
    c = base(prism_status="PROVISIONAL")
    assert not t(c, 1)
    assert t(c, 1, prov=True)


def test_not_rated_never_passes():
    assert not t(base(prism_status="NOT RATED"), 1, prov=True)
    assert not t(base(prism_status=None), 1, prov=True)


def test_full_year_of_prices():
    assert t(base(bars=252), 1)
    assert not t(base(bars=251), 1)


def test_price_floor():
    assert t(base(close=30.0, sma50=29.0, sma200=28.0), 1)
    assert not t(base(close=29.99, sma50=29.0, sma200=28.0), 1)


def test_traded_value_floor():
    assert t(base(tv20_cr=1.5), 1)
    assert not t(base(tv20_cr=1.49), 1)


def test_trend_checks():
    assert not t(base(close=410.0), 1)            # below the 200-day average
    assert not t(base(sma50=415.0), 1)            # 50-day below the 200-day
    assert not t(base(sma200=None), 1)            # missing value fails, never guessed


def test_s1_must_beat_nifty500_strictly():
    assert not t(base(ret_6m=N500), 1)
    assert t(base(ret_6m=N500 + 0.01), 1)


def test_s1_ten_percent_from_high_boundary():
    assert t(base(pct_from_high=10.0), 1)
    assert not t(base(pct_from_high=10.01), 1)


def test_s1_needs_setup_or_pattern():
    assert not t(base(lists5={"strong-results"}), 1)
    assert t(base(lists5={"setup-ema9-consolidation"}), 1)


def test_s1_score_floors():
    assert not t(base(prism_quality=59.9), 1)
    assert not t(base(prism_fundamental=59.9), 1)


def test_s1_waits_for_index():
    assert not t(base(), 1, n500=None)


def test_s2_score_floors():
    assert t(base(prism_fundamental=70, prism_valuation=50), 2)
    assert not t(base(prism_fundamental=69.9), 2)
    assert not t(base(prism_valuation=49.9), 2)


def test_s2_both_trend_views():
    assert t(base(prism_st="Strong uptrend", prism_lt="Strong uptrend"), 2)
    assert not t(base(prism_st="Sideways"), 2)
    assert not t(base(prism_lt="Sideways"), 2)


def test_s2_positive_return_and_15_percent():
    assert not t(base(ret_6m=0.0), 2)
    assert t(base(ret_6m=0.1, pct_from_high=15.0), 2)
    assert not t(base(pct_from_high=15.01), 2)


def test_s2_does_not_wait_for_the_index():
    assert t(base(), 2, n500=None)                # screen 2 reads no Nifty 500 figure


def test_s3_debt_rule():
    assert t(base(debt_to_equity=1.0), 3)
    assert not t(base(debt_to_equity=1.01), 3)
    assert not t(base(debt_to_equity=None), 3)                                   # non-financial, blank fails
    assert t(base(debt_to_equity=None, cls_sector="Financial Services"), 3)      # financial, not used
    assert t(base(debt_to_equity=7.5, cls_sector="Financial Services"), 3)


def test_s3_daily_range_vs_median():
    assert t(base(adr20=3.6), 3, adr_med=3.6)
    assert not t(base(adr20=3.61), 3, adr_med=3.6)


def test_s3_must_lead_its_peers():
    assert not t(base(lead="in line"), 3)
    assert not t(base(lead=None), 3)


def test_s3_score_floors():
    assert not t(base(prism_risk=69.9), 3)
    assert not t(base(prism_quality=59.9), 3)


def test_s4_needs_strong_results_today():
    assert not t(base(lists_today=set()), 4)


def test_s4_needs_pattern_and_growth():
    assert not t(base(lists5=set()), 4)
    assert not t(base(prism_fundamental=59.9), 4)


def test_run_order_median_and_combined_column():
    a = base(symbol="AAA", ret_6m=40.0, adr20=2.0)
    b = base(symbol="BBB", ret_6m=40.0, adr20=3.0)       # tie with AAA on 6M -> A to Z
    c = base(symbol="CCC", ret_6m=60.0, adr20=9.0)        # calm check fails (above median)
    d = base(symbol="DDD", ret_6m=20.0, adr20=4.0, prism_fundamental=95)
    e = base(symbol="EEE", bars=100, adr20=0.5)           # not actively traded: excluded from the median too
    fr = frame([a, b, c, d, e])
    lists = {n: syms(engine.run(fr, BY_ID[pid])) for n, pid in enumerate(AR_IDS, 1)}
    assert lists[1] == ["CCC", "AAA", "BBB", "DDD"]
    assert lists[2] == ["DDD", "CCC", "AAA", "BBB"]       # Growth first, then 6M, then A to Z
    assert fr.adr20_median() == 3.5                        # median of 2.0, 3.0, 9.0, 4.0; EEE (100 closes) left out
    assert lists[3] == ["AAA", "BBB"]
    row = {r["symbol"]: r for r in engine.run(fr, BY_ID[S1])["rows"]}["CCC"]
    assert row["ar_on_lines"] == ["3 of 4", "Screens 1 · 2 · 4"] and row["ar_on"] == [1, 2, 4] and row["ar_on_n"] == 3


def test_inputs_not_changed():
    c = base()
    before = copy.deepcopy(c)
    engine.run(frame([c]), BY_ID[S1])
    assert c == before


# ------------------------------------------------------------------------------------------------------------ the verdict: the Results page's own
def _results_row(sym, rev, profit, margin, net=100.0, day="2026-11-10"):
    """A Latest results row as the Results page builds it (the fields result_verdicts reads), declared on `day`."""
    return {"symbol": sym, "sector": "Healthcare", "hasNumbers": True, "status": "declared", "date": day, "revenueYoY": rev, "profitYoY": profit,
            "npmChange": margin, "netProfit": net}


@pytest.fixture
def pharma(monkeypatch):
    RV._BOARD.update(rel="test", ind={}, sec={})            # no Sector Pulse release: NSE industries as they are
    monkeypatch.setattr(RV, "_classes", lambda: {s: ("Pharma & Biotech", "Healthcare") for s in [f"P{i}" for i in range(6)] + ["STR", "INL", "POO", "LOS", "LATE", "NONE"]})


def test_the_result_column_is_the_results_pages_own_verdict(pharma):
    """The list's Result is what the Results page says for the same quarter: the rows the Results page verdicts (result_verdicts.add_verdicts, the page's
    own function, never a copy) are read as they are. Strong, In line, Poor and Loss come through unchanged; Strong ranks 5 down to Poor 1."""
    rows = [_results_row(f"P{i}", 10.0, 10.0, 0.0) for i in range(6)] + [
        _results_row("STR", 30.0, 40.0, 3.0), _results_row("INL", 10.0, 10.0, 0.0), _results_row("POO", -20.0, -30.0, -2.0), _results_row("LOS", -20.0, None, None, net=-5.0)]
    RV.add_verdicts(rows)                                          # what the Results page does with its rows
    page = {r["symbol"]: r["verdict"] for r in rows}
    got = service.verdict_fields([rows], DAY)
    for sym in ("STR", "INL", "POO", "LOS"):
        assert got[sym]["verdict"] == page[sym], sym
    assert [got[s]["verdict"] for s in ("STR", "INL", "POO", "LOS")] == ["Strong", "In line", "Poor", "Loss"]
    assert [got[s]["verdict_rank"] for s in ("STR", "INL", "POO")] == [5, 3, 1]


def test_the_verdict_levels_of_the_reference_by_the_results_pages_balance():
    """The reference's levels (test_verdict_levels), as the balance of the three checks against the typical company. The Results page's own bands decide
    "better" and "worse" (the pack: "the Results page's own code wins"), so the reference's cases are ported as their up / close / down checks."""
    v = lambda r, p, m: RV._verdict({"rev": r, "profit": p, "margin": m})      # noqa: E731
    assert v("up", "up", "up") == "Strong"            # sales, profit and margin all better
    assert v("up", "up", "flat") == "Strong"          # sales and profit better, margin close, none worse
    assert v("up", "flat", "flat") == "Good"          # sales better, profit and margin close
    assert v("flat", "flat", "flat") == "In line"     # all close
    assert v("down", "flat", "up") == "In line"       # sales worse, margin better, profit close
    assert v("down", "flat", "flat") == "Weak"        # sales worse, profit and margin close
    assert v("down", "down", "flat") == "Poor"        # sales and profit worse, margin close
    assert v("down", "down", "down") == "Poor"        # all worse
    assert v(None, None, "up") is None                # one figure is not enough to judge a quarter


def test_the_verdict_needs_numbers_and_a_declared_quarter(pharma):
    rows = [_results_row(f"P{i}", 10.0, 10.0, 0.0) for i in range(6)] + [_results_row("LATE", 30.0, 40.0, 3.0, day="2026-12-20"),
                                                                         {**_results_row("NONE", None, None, None), "hasNumbers": False}]
    RV.add_verdicts(rows)
    got = service.verdict_fields([rows], DAY)
    assert "LATE" not in got and "NONE" not in got           # declared after the list's day, or no numbers: no verdict, never guessed
    newer = [{**_results_row("P0", 10.0, 10.0, 0.0, day="2026-12-01"), "verdict": "Weak"}]
    assert service.verdict_fields([newer, rows], DAY)["P0"]["verdict"] == "Weak"      # the newest declared quarter decides


def test_result_column_sorts_strong_to_poor():
    assert BY_ID["sector-results-leading"].rank[0] == ("verdict_rank", "desc")
    col = [c for c in BY_ID["strong-results"].columns if c.key == "verdict"][0]
    assert col.label == "Result" and WORDS["verdictLabels"]


# ------------------------------------------------------------------------------------------------------------ changed rules, one test each
def _row(sym, mcap=5000, **m):
    m.setdefault("market_cap", mcap)
    return {"symbol": sym, "name": sym.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps(m)}


def _pz(final=70, **extra):
    return {"prism_final": final, "prism_status": "RATED", "prism_label": "HEALTHY" if final >= 55 else "AVERAGE", "prism_fundamental": 60, "prism_valuation": 60,
            "prism_quality": 60, "prism_risk": 60, "prism_st_score": 30, "prism_lt_score": 30, "prism_st": "Uptrend", "prism_lt": "Uptrend", **extra}


def _run(pid, rows, pz, **attrs):
    fr = engine.Frame(Table(rows, {}, {}, None), pz, DAY)
    for k, v in attrs.items():
        setattr(fr, k, v)
    return engine.run(fr, BY_ID[pid])


def test_strong_results_needs_strong_or_good():
    rows = [_row(s, q_sales_yoy=20, q_profit_yoy=25) for s in "ABCD"]
    pz = {"A": _pz(60, verdict="Good", verdict_rank=4), "B": _pz(60, verdict="In line", verdict_rank=3), "C": _pz(60), "D": _pz(54.9, verdict="Strong", verdict_rank=5)}
    assert syms(_run("strong-results", rows, pz)) == ["A"]


def test_weak_results_needs_weak_or_poor():
    rows = [_row(s, q_profit_yoy=-25) for s in "ABC"] + [_row("D", q_profit_yoy=-19.9)]
    pz = {"A": _pz(60, verdict="Poor", verdict_rank=1), "B": _pz(60, verdict="In line", verdict_rank=3), "C": _pz(60, verdict="Weak", verdict_rank=2),
          "D": _pz(60, verdict="Poor", verdict_rank=1)}
    body = _run("weak-results", rows, pz)
    assert sorted(syms(body)) == ["A", "C"] and [c["label"] for c in body["columns"] if c["band"] == "This screen"][:3] == ["Result", "Profit growth", "Sales growth"]


def test_consistent_growers_needs_profit_growth():
    ok = dict(years_sales_up=5, sales_cagr_3y=15, profit_cagr_3y=10)
    rows = [_row("A", **ok), _row("B", **{**ok, "profit_cagr_3y": 9.9}), _row("C", **{**ok, "years_sales_up": 3}), _row("D", **{**ok, "sales_cagr_3y": 11.9}), _row("E", **ok)]
    pz = {s: _pz(55) for s in "ABCD"} | {"E": _pz(49)}
    body = _run("consistent-growers", rows, pz)
    assert syms(body) == ["A"] and body["rows"][0]["years_sales_up"] == 5


def test_strong_healthy_needs_both_views_and_the_market():
    base_pz = dict(sh_counted=1.0, r126=9.0, sh_from_high=10.0, sr_ag=1.0, sr_up=0.0)
    rows = [_row(s) for s in "ABCD"]
    pz = {"A": _pz(**base_pz), "B": _pz(**{**base_pz, "r126": N500}), "C": _pz(**{**base_pz, "prism_st": "Sideways"}), "D": _pz(**{**base_pz, "sr_ag": 0.0})}
    assert syms(_run("sector-strong-healthy", rows, pz, nifty500_6m=N500)) == ["A"]


def test_turning_up_leaders_only():
    base_pz = dict(sr_rank_4w=6.0, sr_lead=1.0, prism_lt="Sideways")
    rows = [_row(s) for s in "ABCD"]
    pz = {"A": _pz(**base_pz), "B": _pz(**{**base_pz, "sr_lead": 0.0}), "C": _pz(**{**base_pz, "prism_lt": "Downtrend"}), "D": _pz(**{**base_pz, "sr_rank_4w": 5.0})}
    assert syms(_run("sector-turning-up", rows, pz)) == ["A"]


def test_rebound_leaders_top_three_in_a_short_term_uptrend():
    base_pz = dict(sr_thrust=1.0, sh_place6=3.0)
    rows = [_row(s) for s in "ABCD"]
    pz = {"A": _pz(**base_pz), "B": _pz(**{**base_pz, "sh_place6": 4.0}), "C": _pz(**{**base_pz, "prism_st": "Sideways"}), "D": _pz(**{**base_pz, "sr_thrust": 0.0})}
    assert syms(_run("sector-rebound-leaders", rows, pz)) == ["A"]


def test_results_leading_reads_the_strong_results_list_and_the_top_10_industries():
    rows = [_row(s) for s in "ABC"]
    pz = {"A": _pz(sr_rank=10.0, verdict="Strong", verdict_rank=5), "B": _pz(sr_rank=11.0, verdict="Strong", verdict_rank=5), "C": _pz(sr_rank=1.0)}
    assert syms(_run("sector-results-leading", rows, pz, strong_today={"A", "B"})) == ["A"]


def test_tight_range_needs_a_long_term_uptrend():
    rows = [_row(s) for s in "AB"]
    pz = {"A": _pz(prism_lt="Uptrend"), "B": _pz(prism_lt="Sideways")}
    run = {"as_of": DAY.isoformat(), "scans": {"tight_range": {s: {"q": 1, "last": DAY.isoformat(), "facts": {}} for s in "AB"}}}
    body = _run("pattern-tight_range", rows, pz, patterns=run)
    assert syms(body) == ["A"]


def test_big_reversal_needs_a_fall_first():
    # the engine's rule: the highest high of the 252 sessions before the move is 15% or more above the close before the move
    s = SimpleNamespace(h=np.array([100.0] * 260 + [86.0]), c=np.array([100.0] * 259 + [84.0, 86.0]))
    assert below_52w_before(s, 260) == pytest.approx(16.0) and below_52w_before(s, 260) >= BIG_REVERSAL_FALL
    s2 = SimpleNamespace(h=np.array([100.0] * 261), c=np.array([100.0] * 259 + [88.0, 95.0]))
    assert below_52w_before(s2, 260) < BIG_REVERSAL_FALL
    # a list saved before task #659: the reference's fallback from the saved % below the high and the day's move
    assert service.stored_setup_member("pattern-big_reversal", REGISTRY_VERSION - 1, {"pct_from_high": 10, "pf2": 8})          # about 16.7% below before
    assert not service.stored_setup_member("pattern-big_reversal", REGISTRY_VERSION - 1, {"pct_from_high": 5, "pf2": 8})       # about 12%
    assert not service.stored_setup_member("pattern-big_reversal", REGISTRY_VERSION - 1, {"pf2": 8})                           # missing: fails
    assert service.stored_setup_member("pattern-big_reversal", REGISTRY_VERSION, {})                                           # saved under the new rule


def test_turnarounds_start_from_a_weak_rating():
    rows = [_row(s, q_profit_yoy=60) for s in "ABC"]
    pz = {"A": _pz(55, prism_before=43), "B": _pz(55, prism_before=55), "C": _pz(43, prism_before=43)}
    assert syms(_run("turnarounds", rows, pz)) == ["A"]


def test_low_volatility_cut():
    assert LOW_VOL_CUT == 18
    rows = [_row("A", volatility=18), _row("B", volatility=18.1), _row("C", volatility=12)]
    pz = {"A": _pz(50), "B": _pz(50), "C": _pz(49)}
    assert syms(_run("low-volatility", rows, pz)) == ["A"]


def test_institutions_foreign_plus_domestic():
    rows = [_row("A", own_fii_chg_1q=0.4, own_dii_chg_1q=0.6), _row("B", own_fii_chg_1q=0.5, own_dii_chg_1q=0.4), _row("C", own_fii_chg_1q=3, own_dii_chg_1q=-1)]
    body = _run("institutions-buying", rows, {s: _pz(55) for s in "ABC"})
    assert syms(body) == ["C", "A"] and [r["inst_chg_both"] for r in body["rows"]] == [2.0, 1.0]       # the combined figure orders the list


def test_fresh_results_means_the_last_two_sessions():
    sessions = ["2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11"]
    rr = [{"symbol": s, "date": d, "verdict": "Strong", "hasNumbers": True, "revenueYoY": 20.0, "profitYoY": 30.0, "npmChange": 1.0}
          for s, d in (("A", "2026-12-11"), ("B", "2026-12-10"), ("C", "2026-12-09"))]
    f = service.results_fields(rr, DAY, sessions=sessions)
    assert (f["A"]["res_fresh2"], f["B"]["res_fresh2"], f["C"]["res_fresh2"]) == (1.0, 1.0, 0.0)


# ------------------------------------------------------------------------------------------------------------ the group, its words and settings
def test_group_order_and_featured():
    assert [g for g, _ in GROUPS] == ["top-rated", "trend", "combined", "sectors", "growth", "themes", "prism-basics", "setups", "chart-patterns", "top-gainers",
                                      "value-income", "safety", "ownership"]
    assert dict(GROUPS)["combined"] == WORDS["group"]["name"] == "All-rounders" and "combined" in FEATURED_GROUPS
    assert AR_IDS == ("combined-quality-momentum", "combined-growth-fair-price", "combined-low-risk-leaders", "combined-strong-results-setup")


def test_all_rounders_words_are_the_packs_and_describe_only():
    by = {w["id"]: w for w in WORDS["presets"]}
    for pid in AR_IDS:
        p = BY_ID[pid]
        assert p.name == by[pid]["name"] and p.card_text == by[pid]["cardText"] and p.meta["keyCol"] == KEY_COLS[pid] and not p.top10 and p.meta["columnsButton"] is False
        assert p.how_it_works[0] == WORDS["commonHowItWorks"][0]
        text = " ".join([p.name, p.card_text, *p.how_it_works]).lower()
        for w in ("buy", "sell", "hold", "target", "entry", "exit", "stop", "best", " tag"):
            assert f" {w.strip()} " not in f" {text} ", (pid, w)
    for w in WORDS["changedPresets"]:          # the team's card text exactly, except the four pattern lines, which carry the live engine's numbers
        assert BY_ID[w["id"]].card_text == PATTERN_LIVE_TEXT.get(w["id"], w["cardText"]), w["id"]
    assert [c.key for c in BY_ID[S1].columns][2:8] == ["ar_fund", "ret_6m", "pct_from_high", "ar_setups", "ar_on", "cls_industry"]


def test_the_group_card_carries_its_settings():
    g = papi.GROUP_EXTRA[AR_GROUP]
    assert g["columnsButton"] is False and g["top10"] is False and g["summaryStrip"] == WORDS["summaryStrip"] and g["waitingForIndex"] == WORDS["waitingForIndex"]
    # fault 50 (29 Dec 2026): "new list" only while it is new (the NEW tag's days), then the count alone
    launch = date.fromisoformat(BY_ID[S1].added)
    assert papi._list_text(BY_ID[S1], {"count": 7}, launch) == WORDS["listText"].replace("{count}", "7") == "7 pass · new list"
    assert papi._list_text(BY_ID[S1], {"count": 0}, launch + timedelta(days=papi.NEW_DAYS + 1)) == "0 pass"


def test_summary_strip_counts_only_on_all_rounders():
    rows = [{"symbol": "A", "sr_lead": 1, "cls_industry": "Banks", "prism_final": 70}, {"symbol": "B", "cls_industry": "Banks", "prism_final": 50},
            {"symbol": "C", "sr_lead": 1, "cls_industry": "Power", "prism_final": 80}]
    s = papi._summary(rows, None, True)
    assert (s["count"], s["leaders"], s["industries"], s["healthyOrStrong"]) == (3, 2, 2, 2)
    assert "leaders" not in papi._summary(rows)


# ------------------------------------------------------------------------------------------------------------ edge cases (SPEC-all-rounders 7)
def test_without_the_index_the_screens_that_need_it_are_empty_and_say_why():
    fr = frame([base()], n500=None)
    for pid in (S1, S3, S4):
        body = engine.run(fr, BY_ID[pid])
        assert body["count"] == 0 and body["waiting"] == WORDS["waitingForIndex"], pid
    assert "waiting" not in engine.run(fr, BY_ID[S2])


def test_a_blank_lead_or_debt_fails_screen_3_and_a_blank_6_month_return_fails_1():
    assert not t(base(lead=None), 3) and not t(base(ret_6m=None), 1) and not t(base(adr20=None), 3)


def test_ties_go_a_to_z_not_by_market_cap():
    a, b = base(symbol="ZED"), base(symbol="ABC")
    assert syms(engine.run(frame([a, b]), BY_ID[S1])) == ["ABC", "ZED"]


def test_the_five_sessions_window():
    """Today's list or any of the 4 sessions before counts; a 6th session back does not (the job reads exactly 4 earlier sessions)."""
    c = base(lists5=set())
    fr = frame([c])
    fr.setup_hist = {"TEST": {"pattern-shakeout"}}
    body = engine.run(fr, BY_ID[S1])
    assert syms(body) == ["TEST"] and body["rows"][0]["ar_setups"] == [BY_ID["pattern-shakeout"].name]
    assert service.SETUP_SESSIONS_BEFORE == 4


def test_the_daily_range_median_counts_only_actively_traded_companies():
    cs = [base(symbol="A", adr20=1.0), base(symbol="B", adr20=2.0), base(symbol="C", adr20=100.0, tv20_cr=1.0), base(symbol="D", adr20=100.0, close=20.0,
                                                                                                                       sma50=19.0, sma200=18.0)]
    assert frame(cs).adr20_median() == 1.5


def test_the_fundamentals_and_setup_cells():
    c = base(prism_quality=75.4, prism_fundamental=80.2, cls_sector="Financial Services", debt_to_equity=None)
    r = engine.run(frame([c]), BY_ID[S3])["rows"][0]
    assert r["ar_fund"] == 80 or r["ar_fund"] == pytest.approx(80.0)          # screen 3 leads with the Risk score
    assert r["ar_fund_lines"][1] == WORDS["presets"][2]["fundamentalsColumn"]["line2"].partition(" | ")[2]
    assert r["ar_setups"] == [BY_ID["pattern-tight_range"].name] and r["cls_industry"] == "Capital goods"


# ------------------------------------------------------------------------------------------------------------ the daily figures, from the site's own prices
def _sessions(n, end=DAY):
    out, d = [], end
    while len(out) < n:
        if d.weekday() < 5:
            out.append(d.isoformat())
        d -= timedelta(days=1)
    return out[::-1]


def test_the_index_6_month_return_is_worked_out_like_ret_6m():
    days = _sessions(200)
    closes = {d: 100.0 + i for i, d in enumerate(days)}
    got = service.index_return_6m(closes, DAY)
    back = max(d for d in days if d <= "2026-06-11")
    assert got == round((closes[DAY.isoformat()] / closes[back] - 1) * 100, 2)
    assert service.index_return_6m({k: v for k, v in closes.items() if k != DAY.isoformat()}, DAY) is None       # no close of the list's day: waits


def test_the_daily_range_and_place_in_the_industry_from_the_candles():
    days = _sessions(300)
    s = {"t": days, "h": [102.0] * 300, "l": [98.0] * 300, "c": [100.0] * 300, "v": [500000.0] * 300, "exch": "NSE"}
    f = M.build({"X": s}, {"X": {"sr_industry": "Steel", "sr_slug": "steel"}}, DAY)["X"]
    assert f["sh_adr20"] == pytest.approx(4.0) and f["sh_from_high"] == pytest.approx(100 * (1 - 100 / 102), abs=1e-3)
    gap = dict(s, h=s["h"][:-1] + [None])
    assert M.build({"X": gap}, {"X": {}}, DAY)["X"]["sh_adr20"] is None              # a missing high in the 20 sessions: no figure, never guessed
    assert M.VERSION >= 2


def test_years_of_rising_sales(reliance_sections):
    """Consistent growers' "Years grown": in how many of the last five years sales rose, counted from the yearly P&L like profit's years."""
    m = compute(reliance_sections)
    rev = [r for r in reliance_sections["pl"]["revenue"]][-6:] if isinstance(reliance_sections.get("pl"), dict) and "revenue" in reliance_sections["pl"] else None
    assert m["years_sales_up"] is not None and 0 <= m["years_sales_up"] <= 5
    if rev and all(isinstance(x, (int, float)) for x in rev):
        assert m["years_sales_up"] == sum(1 for a, b in zip(rev[1:], rev[:-1]) if a > b)


# ------------------------------------------------------------------------------------------------------------ the nightly job (Postgres and Redis)
@pytest.mark.integration
async def test_the_night_keeps_the_last_list_with_its_date_while_the_index_close_is_not_in(store, monkeypatch):  # noqa: F811
    """SPEC-all-rounders 7: with no Nifty 500 close of the list's day, a screen that needs it keeps its last list and date and says why; screen 2,
    which reads no index figure, is built as every night, and its list is stored like every other screen's."""
    from finlit.screener import data
    rows = [{"symbol": s, "name": s.title(), "sector": "S", "industry": "I", "band": "mixed", "metrics": json.dumps({"market_cap": 5000.0})} for s in ("AAA", "BBB")]
    data._table = Table(rows, {}, {})

    async def index(store, fr):
        fr.nifty500_6m, fr.nifty500_day = None, None
    monkeypatch.setattr(service, "set_index_return", index)
    try:
        async with store.pool.acquire() as conn:
            await conn.execute("TRUNCATE preset_results, preset_usage, preset_scores, preset_meta, industry_breadth_daily, industry_clean, theme_tags")
        kept = {"id": S1, "name": BY_ID[S1].name, "asOf": "2026-12-01", "count": 0, "rows": [], "chips": []}
        await service.store_result(store, BY_ID[S1], kept)
        night = await service.refresh_presets(store)
        assert S1 in night["heldStale"] and S2 not in night["heldStale"]
        last = await service.read_cached(store, S1, engine.NO_CHIPS)
        assert last["asOf"] == "2026-12-01" and last["waiting"] == WORDS["waitingForIndex"]
        assert (await service.read_cached(store, S2, engine.NO_CHIPS))["asOf"] == night["asOf"]
    finally:
        data.reset()


# ------------------------------------------------------------------------------------------------------------ the lead's decisions
def test_pattern_cards_carry_the_live_engines_numbers():
    import inspect
    from finlit import pattern_engine as PE
    src = {k: inspect.getsource(getattr(PE, k)) for k in ("tight_range", "big_reversal", "ema50_pullback", "shakeout")}
    assert "abs(d) <= 3" in src["ema50_pullback"] and "s.ret(126) >= 30" in src["ema50_pullback"]
    assert "3%" in BY_ID["pattern-ema50_pullback"].card_text and "30%" in BY_ID["pattern-ema50_pullback"].card_text
    assert "max(7.0, 2.5 * s.adr100)" in src["big_reversal"] and "vx >= 2.5" in src["big_reversal"] and BIG_REVERSAL_FALL == 15.0
    assert all(x in BY_ID["pattern-big_reversal"].card_text for x in ("15%", "7%", "2.5 times"))
    assert "(10, 8, 6, 5, 4)" in src["tight_range"] and "s.ret(63) >= 15" in src["tight_range"]
    assert all(x in BY_ID["pattern-tight_range"].card_text for x in ("4 to 10", "15%", "long-term uptrend"))
    assert "fall < 1.0 * s.adr" in src["shakeout"] and "range(r, r - 4, -1)" in src["shakeout"]
    assert all(x in BY_ID["pattern-shakeout"].card_text for x in ("one usual daily range", "within 3 sessions"))


def test_pattern_own_columns_are_the_packs():
    by = {w["id"]: w for w in WORDS["changedPresets"]}
    for pid, own in PATTERN_OWN.items():
        labels = [c.label for c in BY_ID[pid].columns if c.key.startswith("pf")]
        assert labels == by[pid]["ownColumns"], pid
        assert BY_ID[pid].meta["keyCol"] == own[[x[1] for x in own].index(by[pid]["keyColumn"])][0], pid


def test_all_rounders_and_changed_lines_carry_no_score_thresholds():
    import re
    from finlit.presets.selfcheck import LEAK
    from finlit.presets.registry import ALL
    for p in ALL:
        lines = list(p.how_it_works) + list(p.notes) + ([p.about[0], *p.about[1]] if p.about else [])
        for t in lines:
            assert not LEAK.search(t) and not re.search(r"Prism (score )?(of )?\d", t), (p.id, t)
    for pid in AR_IDS:
        assert not re.search(r"\b\d+ or more\b(?! ?(Cr|crore))", BY_ID[pid].card_text + " ".join(BY_ID[pid].how_it_works).replace("₹30 or more", "")), pid
