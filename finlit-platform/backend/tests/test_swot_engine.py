"""Task #551: the portfolio summary's rules engine, metrics, writer guard and the spec's test portfolios T1-T10 (no database).

  - every rule of swot_rules.json fires exactly at its threshold edge (just inside fires, just outside does not), its `and` conditions hold, and its
    template has no advice word;
  - the metrics are computed from the inputs (overlap, look-through, cost, tax, SIP runs, XIRR against an index, the combined look-through);
  - T1-T10 of the spec ("Test portfolios") give the SWOT the spec asks for;
  - across 50 generated portfolios, no summary uses an advice word or a number that is not in its own metrics;
  - the writer keeps the model to wording: advice words, invented numbers, long or unbolded sentences are rejected and the rules' sentence stays.
"""

from __future__ import annotations

import asyncio
import json
import random
import re
from datetime import date, timedelta

import pytest

from finlit.swot import engine as E
from finlit.swot import metrics as M
from finlit.swot import summary as S
from finlit.swot import words as w
from finlit.swot import writer as WR
from finlit.swot.etf import etf_metrics

from swot_fakes import TODAY, eq_input, fund, look, mf_input, monthly, series, stock

CFG = E.load_rules()
RULES = CFG["rules"]


# ============================================================================================== the rules file

def test_rules_file_is_complete_and_consistent():
    ids = [r["id"] for r in RULES]
    assert len(ids) == len(set(ids)), "rule ids are unique"
    need = {"id", "portfolio_type", "quadrant", "focus", "metric", "comparator", "threshold", "severity", "say", "headline", "page", "spec"}
    for r in RULES:
        assert need <= set(r), r["id"]
        assert r["portfolio_type"] in ("mf", "eq", "combined", "etf")
        assert r["quadrant"] in "SWOT"
        assert r["severity"] in (1, 2, 3)
        assert r["page"] in E.PAGES
        assert r["comparator"] in (">", ">=", "<", "<=", "==", "within", "outside")
    # every row of the spec's tables is a check: each quadrant of each table has its rows
    focus = {(r["portfolio_type"], r["quadrant"], r["focus"]) for r in RULES}
    count = {k: len([f for f in focus if f[:2] == k]) for k in {(f[0], f[1]) for f in focus}}
    assert count[("mf", "S")] == 7 and count[("mf", "W")] == 9 and count[("mf", "O")] == 7 and count[("mf", "T")] == 9
    assert count[("eq", "S")] == 7 and count[("eq", "W")] == 8 and count[("eq", "O")] == 7 and count[("eq", "T")] == 7
    assert {f[2] for f in focus if f[0] == "combined"} == {"Hidden double exposure", "Total sector weight", "Total equity share", "Total cost",
                                                           "Who is doing better", "Role clarity"}


@pytest.mark.parametrize("rule", RULES, ids=[r["id"] for r in RULES])
def test_rule_templates_never_advise(rule):
    assert w.advice_words(rule["say"]) == [], rule["say"]
    assert w.advice_words(rule["headline"]) == [], rule["headline"]
    # a headline may name only fields its sentence also needs, so a point that was written always has its headline filled (never "{e.x}")
    assert set(E._FIELD.findall(rule["headline"])) <= set(E._FIELD.findall(rule["say"])) - {"name"}, rule["headline"]


# ============================================================================================== threshold edges, one test per rule

def _scopes():
    m = M.mf_metrics(mf_input([fund(1, "A", 100000), fund(2, "B", 50000)]), CFG)
    e = M.eq_metrics(eq_input([stock("AAA", 100000), stock("BBB", 50000), stock("CCC", 60000)]), CFG)
    c = M.combined_metrics(mf_input([fund(1, "A", 1)]), eq_input([stock("AAA", 1)]), m, e, CFG)
    out = {}
    f = etf_metrics({"etfs": [{"symbol": "E1", "name": "E One", "value": 10.0}, {"symbol": "E2", "name": "E Two", "value": 5.0}]}, CFG)
    for src in (m, e, f):
        out.update({k: v["scope"] for k, v in src.items() if not k.startswith("_")})
    out["__combined"] = {k: v["scope"] for k, v in c.items() if not k.startswith("_")}
    return out


SCOPES = _scopes()
GOAL = {"years": 6}          # band 5 to 7 years: equity 50-75%, small and mid under 45%
BAND = M.horizon_band(CFG, GOAL)
EPS = 0.01


def _metric(mid, scope, value, extra):
    if scope == "portfolio":
        return {"id": mid, "label": mid, "unit": "%", "scope": "portfolio", "value": value, "source": "test", "asOf": TODAY.isoformat(), "why": None,
                "share": 40.0, "rupees": None, "extra": extra, "ref": None, "name": "Holding One"}
    return {"id": mid, "label": mid, "unit": "%", "scope": scope, "source": "test", "asOf": TODAY.isoformat(), "missing": [], "why": None,
            "items": [{"key": "k1", "name": "Holding One", "ref": {"kind": "fund", "code": 1}, "value": value, "share": 40.0, "yard": "", "rupees": None,
                       "extra": extra, "asOf": TODAY.isoformat()}]}


def _passing(cond):
    t = E.threshold_of(cond, BAND)
    return {">": t + 1, ">=": t, "<": t - 1, "<=": t, "==": t}[cond["comparator"]]


def _fires(rule, value):
    extra = {k: "1" for k in re.findall(r"\{e\.([a-zA-Z0-9_]+)\}", rule["say"])}
    kind = rule["portfolio_type"]
    scope_of = (lambda k: SCOPES["__combined"][k]) if kind == "combined" else (lambda k: SCOPES[k])
    metrics = {rule["metric"]: _metric(rule["metric"], scope_of(rule["metric"]), value, extra)}
    for cond in rule.get("and") or []:
        metrics[cond["metric"]] = _metric(cond["metric"], scope_of(cond["metric"]), _passing(cond), {})
    res = E.run(kind, metrics, GOAL, holdings_count=10)
    return any(p["id"] == rule["id"] for p in res["fired"])


@pytest.mark.parametrize("rule", RULES, ids=[r["id"] for r in RULES])
def test_rule_fires_at_its_threshold_edge(rule):
    t = E.threshold_of(rule, BAND)
    c = rule["comparator"]
    if c == "within":
        lo, hi = t
        assert _fires(rule, lo) and _fires(rule, hi) and _fires(rule, (lo + hi) / 2)
        assert not _fires(rule, lo - EPS) and not _fires(rule, hi + EPS)
        return
    inside, outside = {">": (t + EPS, t), ">=": (t, t - EPS), "<": (t - EPS, t), "<=": (t, t + EPS), "==": (t, t + 1)}[c]
    assert _fires(rule, inside), f"{rule['id']} should fire at {inside}"
    assert not _fires(rule, outside), f"{rule['id']} must not fire at {outside}"


@pytest.mark.parametrize("rule", [r for r in RULES if r.get("and")], ids=[r["id"] for r in RULES if r.get("and")])
def test_rule_needs_every_and_condition(rule):
    t = E.threshold_of(rule, BAND)
    c = rule["comparator"]
    inside = {">": t + EPS, ">=": t, "<": t - EPS, "<=": t, "==": t}[c]
    kind = rule["portfolio_type"]
    scope_of = (lambda k: SCOPES["__combined"][k]) if kind == "combined" else (lambda k: SCOPES[k])
    extra = {k: "1" for k in re.findall(r"\{e\.([a-zA-Z0-9_]+)\}", rule["say"])}
    for broken in rule["and"]:
        metrics = {rule["metric"]: _metric(rule["metric"], scope_of(rule["metric"]), inside, extra)}
        for cond in rule["and"]:
            v = _passing(cond)
            if cond is broken:
                ct = E.threshold_of(cond, BAND)
                v = {">": ct, ">=": ct - 1, "<": ct, "<=": ct + 1, "==": ct + 1}[cond["comparator"]]
            metrics[cond["metric"]] = _metric(cond["metric"], scope_of(cond["metric"]), v, {})
        res = E.run(kind, metrics, GOAL, holdings_count=10)
        assert not any(p["id"] == rule["id"] for p in res["fired"]), f"{rule['id']} fired although {broken['metric']} fails"


def test_goal_only_rules_wait_for_a_goal():
    rule = next(r for r in RULES if r["id"] == "mf.W.goal.smallmid_guide")
    metrics = {"smallmid_share": _metric("smallmid_share", "portfolio", 90.0, {"horizon": "x", "limit": "1"})}
    res = E.run("mf", metrics, {}, holdings_count=5)
    assert not any(p["id"] == rule["id"] for p in res["fired"])
    assert any(s["id"] == rule["id"] and "goal" in s["why"] for s in res["skipped"])
    assert res["goalNote"] == w.NO_GOAL


def test_missing_metric_is_skipped_with_its_reason_never_zero():
    m = _metric("max_position", "portfolio", None, {})
    m["why"] = "Prices are not on file."
    res = E.run("eq", {"max_position": m}, {}, holdings_count=5)
    assert any(s["id"] == "eq.S.spread" and s["why"] == "Prices are not on file." for s in res["skipped"])


# ============================================================================================== ranking and layout

def test_ranking_share_times_severity_ties_to_rupees_and_three_per_quadrant():
    def pm(mid, v, share, rupees=None):
        m = _metric(mid, "portfolio", v, {"names": "x", "count": "1", "limit": "1", "value": "1"})
        m["share"], m["rupees"] = share, rupees
        return m
    metrics = {
        "top3_share": pm("top3_share", 60, 60),                 # W sev 3 -> 180
        "speculative_share": pm("speculative_share", 30, 30),   # W sev 2 -> 60
        "tiny_positions": pm("tiny_positions", 6, 60),          # W sev 1 -> 60, no rupees
        "stock_count": pm("stock_count", 40, 60, rupees=5.0),   # W sev 1 -> 60, with rupees: wins the tie
    }
    res = E.run("eq", metrics, {}, holdings_count=40)
    ids = [p["id"] for p in res["points"]["W"]]
    assert ids[0] == "eq.W.big.top3"
    assert len(ids) == 3
    assert ids[1] == "eq.W.many.count", "a tie goes to the point with a rupee figure"
    assert res["points"]["S"] == [] and res["points"]["O"] == []
    assert [r["id"] for r in res["review"]] == ids[:2]


def test_combined_view_keeps_two_points_a_quadrant():
    assert CFG["limits"]["points_per_quadrant_combined"] == 2


def test_few_holdings_show_strengths_and_weaknesses_only():
    one = mf_input([fund(1, "Solo Flexi Cap", 200000, ckey="sectoral-thematic", category="Sectoral/Thematic", fall3y=-35.0)])
    s = S.build("mf", mf_in=one)
    assert s["status"] == "few"
    assert s["points"]["O"] == [] and s["points"]["T"] == []
    assert "only Strengths and Weaknesses" in s["note"]
    two = eq_input([stock("AAA", 100000), stock("BBB", 90000)])
    s = S.build("eq", eq_in=two)
    assert s["status"] == "few" and "fewer than 3 stocks" in s["note"]


def test_no_holdings_explains_itself():
    s = S.build("mf", mf_in=mf_input([]))
    assert s["status"] == "empty" and "Add your mutual fund holdings" in s["message"]
    s = S.build("combined", mf_in=mf_input([fund(1, "A", 1000)]), eq_in=eq_input([]))
    assert s["status"] == "empty" and "both funds and stocks" in s["message"]


# ============================================================================================== metrics

def test_overlap_and_look_through_stock_and_sector_shares():
    a = fund(1, "A Fund", 60000, look=look(("HDFCBANK", "HDFC Bank", 10, "Financial Services", "Large"), ("INFY", "Infosys", 20, "Information Technology", "Large")))
    b = fund(2, "B Fund", 40000, look=look(("HDFCBANK", "HDFC Bank", 30, "Financial Services", "Large"), ("TCS", "TCS", 15, "Information Technology", "Mid")))
    m = M.mf_metrics(mf_input([a, b]), CFG)
    pair = m["pair_overlap"]["items"][0]
    assert pair["value"] == 10.0, "common weight = the smaller weight of each stock both hold: min(10, 30)"
    assert pair["share"] == 100.0
    hdfc = next(i for i in m["stock_share"]["items"] if i["key"] == "HDFCBANK")
    assert hdfc["value"] == 18.0, "60% x 10% + 40% x 30%"
    fin = next(i for i in m["sector_share"]["items"] if i["key"] == "Financial Services")
    # equity seen: 60% x 30% + 40% x 45% = 36%; financials 18% of it = 50%
    assert fin["value"] == 50.0
    assert m["smallmid_share"]["value"] == round(6 / 36 * 100, 1)


def test_missing_look_through_is_null_with_reason():
    m = M.mf_metrics(mf_input([fund(1, "A", 1000), fund(2, "B", 1000)]), CFG)
    assert m["max_pair_overlap"]["value"] is None and "holdings files" in m["max_pair_overlap"]["why"]
    assert m["stock_share"]["items"] == [] and m["stock_share"]["why"]


def test_regular_plan_cost_a_year_and_over_ten_years():
    f = fund(1, "Reg Fund", 1000000, plan="Regular", ter=1.7, directTer=0.7)
    m = M.mf_metrics(mf_input([f]), CFG)
    assert m["regular_cost_year"]["value"] == 10000.0
    ten = 1000000 * ((1.12 - 0.007) ** 10 - (1.12 - 0.017) ** 10)
    assert m["regular_cost_year"]["extra"]["ten"] == w.rupees(ten)
    assert m["direct_share"]["value"] == 0.0


def test_weighted_cost_against_the_direct_median():
    m = M.mf_metrics(mf_input([fund(1, "A", 75000, ter=0.5, terMedianDirect=0.8), fund(2, "B", 25000, ter=1.0, terMedianDirect=0.6)]), CFG)
    assert m["weighted_ter"]["value"] == 0.62
    assert m["ter_vs_direct_median"]["value"] == round(0.625 - 0.75, 2)


def test_sip_run_reads_monthly_purchases_and_needs_them_running():
    assert M.sip_run([date(2024, 1, 5) + timedelta(days=31 * i) for i in range(30)], date(2026, 6, 20)) == 30
    assert M.sip_run([date(2023, 1, 5), date(2023, 2, 5), date(2023, 4, 5), date(2023, 5, 5)], date(2023, 5, 20)) == 2
    assert M.sip_run([date(2023, 1, 5), date(2023, 2, 5)], date(2024, 1, 1)) == 0, "a run that stopped is not running"


def test_xirr_against_the_same_money_in_each_funds_index():
    idx = series(date(2019, 1, 1), TODAY, yearly=0.10)
    lots = [{"units": 1000.0, "invested": 100000.0, "date": "2021-12-01"}]
    f = fund(1, "Idx Beater", 100000 * 1.15 ** 5, lots=lots, nav=100 * 1.15 ** 5, bench={"index": "Nifty 500", "series": idx},
             navDate=TODAY.isoformat())
    f["value"] = 1000 * f["nav"]
    m = M.mf_metrics(mf_input([f]), CFG)
    gap = m["xirr_vs_blend"]["value"]
    assert gap is not None and 4.0 < gap < 6.0, gap      # about 15% vs 10% a year
    assert m["portfolio_xirr"]["value"] == pytest.approx(15.0, abs=0.3)


def test_tax_lots_harvest_and_maturing_units():
    lt = {"units": 1000.0, "invested": 50000.0, "date": "2023-01-10"}
    soon = {"units": 500.0, "invested": 40000.0, "date": (TODAY - timedelta(days=340)).isoformat()}
    f = fund(1, "Tax Fund", 150000, nav=100.0, lots=[lt, soon], exitDays=0, exitPct=0)
    m = M.mf_metrics(mf_input([f]), CFG)
    assert m["ltcg_harvestable"]["value"] == 50000.0          # 1000 x 100 - 50,000
    item = m["units_maturing_60d"]["items"][0]
    assert item["value"] == 50000.0 and item["extra"]["what"] == "turn long-term"


def test_direct_plan_comparison_nets_tax_and_exit_load():
    lot = {"units": 1000.0, "invested": 80000.0, "date": (TODAY - timedelta(days=100)).isoformat()}
    f = fund(1, "Reg Fund", 100000, plan="Regular", ter=1.6, directTer=0.6, nav=100.0, lots=[lot], exitPct=1.0, exitDays=365)
    m = M.mf_metrics(mf_input([f]), CFG)
    it = m["direct_switch_net"]["items"][0]
    tax = 20000 * 0.20
    load = 100000 * 0.01
    save = 100000 * ((1.12 - 0.006) ** 10 - (1.12 - 0.016) ** 10)
    assert it["value"] == round(save - tax - load)
    assert it["extra"]["costs"] == w.rupees(tax + load)


def test_equity_quality_balance_sheet_and_concentration():
    st = [stock("AAA", 450000, roe3=20, roce3=22), stock("BBB", 300000, roe3=9, roce3=10, de=2.2, ic=1.5),
          stock("CCC", 250000, isBank=True, de=None, ic=None, sector="Financial Services")]
    m = M.eq_metrics(eq_input(st), CFG)
    assert m["max_position"]["value"] == 45.0
    assert m["quality_share"]["value"] == round(450 / 1000 * 100 / 1.0, 1) or m["quality_share"]["value"] == 70.0
    # non-financials: AAA strong, BBB weak -> 450 / 750
    assert m["strong_bs_share"]["value"] == 60.0
    assert [i["key"] for i in m["debt_to_equity"]["items"]] == ["AAA", "BBB"], "banks are left out of debt checks"
    assert next(i for i in m["position_weight"]["items"] if i["key"] == "AAA")["extra"]["fall20"] == "9%"


def test_combined_look_through_adds_direct_and_fund_exposure():
    """T7's arithmetic: HDFC Bank 8% of everything directly and 5% through three funds = 13%."""
    total = 1000000
    direct = stock("HDFCBANK", 80000, name="HDFC Bank", sector="Financial Services")
    others = [stock("S%d" % i, 40000, sector="Information Technology") for i in range(5)]
    eqi = eq_input([direct] + others)                                    # stocks: 280,000
    fund_total = total - 280000                                          # funds: 720,000
    funds = [fund(i, f"Fund {i}", fund_total / 3, split={"equity": 100, "debt": 0, "cash": 0, "other": 0},
                  look=look(("HDFCBANK", "HDFC Bank", 50000 / fund_total * 100, "Financial Services", "Large"),
                            ("X%d" % i, "Other %d" % i, 60, "Industrials", "Large"))) for i in range(1, 4)]
    mfi = mf_input(funds)
    s = S.build("combined", mf_in=mfi, eq_in=eqi)
    pt = next(p for p in s["points"]["W"] if p["id"] == "combined.W.double")
    assert "**HDFC Bank** is 8% directly and 5% through your funds: 13% in total." == pt["text"]


# ============================================================================================== the spec's test portfolios

COMMON = [("HDFCBANK", "HDFC Bank", 9, "Financial Services", "Large"), ("ICICIBANK", "ICICI Bank", 8, "Financial Services", "Large"),
          ("INFY", "Infosys", 7, "Information Technology", "Large"), ("RELIANCE", "Reliance", 7, "Energy", "Large"),
          ("TCS", "TCS", 6, "Information Technology", "Large"), ("LT", "L&T", 6, "Industrials", "Large"), ("ITC", "ITC", 5, "Consumer Goods", "Large"),
          ("AXISBANK", "Axis Bank", 5, "Financial Services", "Large"), ("SUNPHARMA", "Sun Pharma", 4, "Healthcare", "Large"),
          ("MARUTI", "Maruti", 3, "Consumer Goods", "Large")]


def _ids(s, q):
    return [p["id"] for p in s["points"][q]]


def test_T1_duplicates_lead_weaknesses_and_low_cost_is_a_strength():
    fs = [fund(1, "Alpha Flexi Cap", 400000, look=look(*COMMON, ("A1", "A one", 40, "Materials", "Mid"))),
          fund(2, "Beta Flexi Cap", 350000, look=look(*COMMON[:9], ("B1", "B one", 7, "Commodities", "Mid"), ("B2", "B two", 30, "Healthcare", "Mid"))),
          fund(3, "Gamma Flexi Cap", 250000, look=look(*COMMON[:9], ("C1", "C one", 43, "Healthcare", "Small")))]
    s = S.build("mf", mf_in=mf_input(fs))
    pairs = [p["value"] for p in M.mf_metrics(mf_input(fs), CFG)["pair_overlap"]["items"]]
    assert all(55 <= v <= 65 for v in pairs), pairs
    assert _ids(s, "W")[0] == "mf.W.dup.overlap"
    assert "overlap" in s["points"]["W"][0]["text"]
    assert "mf.S.cost.low" in _ids(s, "S")
    assert s["review"][0]["page"] == "compare"


def test_T2_regular_plans_rupee_cost_first_and_direct_comparison_with_caveat():
    lot = lambda v: [{"units": v / 100.0, "invested": v * 0.7, "date": "2021-05-10"}]   # noqa: E731
    fs = [fund(i, n, 300000, plan="Regular", ter=1.6, directTer=0.6, terMedian=1.7, terPctile=40, rank3={"rank": 3, "of": 40}, rank5={"rank": 2, "of": 30},
               lots=lot(300000), ckey=k, category=c, look=[])
          for i, (n, k, c) in enumerate([("Good Large Cap", "large-cap", "Large Cap"), ("Good Flexi Cap", "flexi-cap", "Flexi Cap"),
                                         ("Good Mid Cap", "mid-cap", "Mid Cap"), ("Good ELSS", "elss", "ELSS")], start=1)]
    s = S.build("mf", mf_in=mf_input(fs))
    w0 = s["points"]["W"][0]
    assert w0["id"] == "mf.W.cost.regular" and "₹12,000 a year" in w0["text"]
    o = next(p for p in s["points"]["O"] if p["id"] == "mf.O.direct")
    assert "tax and exit load" in o["text"] and "current rules; confirm with a tax adviser" in o["text"]
    assert "mf.S.category.top" in _ids(s, "S")


def test_T3_short_goal_risky_mix_flags_the_goal_first_and_small_caps_as_threat():
    small = [("SM%d" % i, "Small %d" % i, 7, "Industrials", "Small") for i in range(7)] + [("MD%d" % i, "Mid %d" % i, 7, "Materials", "Mid") for i in range(3)]
    fs = [fund(1, "Fast Small Cap", 500000, ckey="small-cap", category="Small Cap", look=look(*small[:10], ("HDFCBANK", "HDFC Bank", 30, "Financial Services", "Large"))),
          fund(2, "Quick Mid Cap", 500000, ckey="mid-cap", category="Mid Cap", look=look(*small[3:10], ("TCS", "TCS", 30, "Information Technology", "Large"),
                                                                                           ("MD9", "Mid 9", 21, "Healthcare", "Mid")))]
    s = S.build("mf", mf_in=mf_input(fs), goal={"years": 2})
    m = M.mf_metrics(mf_input(fs, goal={"years": 2}), CFG)
    assert m["smallmid_share"]["value"] == 70.0
    assert s["points"]["W"][0]["id"] in ("mf.W.goal.smallmid_guide", "mf.W.goal.equity")
    assert s["points"]["W"][0]["focus"] == "Mix does not fit the goal"
    assert "mf.T.smallcap" in _ids(s, "T")
    assert "small caps have fallen 40% or more" in next(p["text"] for p in s["points"]["T"] if p["id"] == "mf.T.smallcap")
    assert s["goalNote"] is None


def test_T4_thematic_heavy_threat_with_the_fall_figure():
    fs = [fund(1, "Defence Theme", 180000, ckey="sectoral-thematic", category="Sectoral/Thematic", fall3y=-38.0),
          fund(2, "PSU Theme", 120000, ckey="sectoral-thematic", category="Sectoral/Thematic", fall3y=-30.0),
          fund(3, "Core Flexi Cap", 700000)]
    s = S.build("mf", mf_in=mf_input(fs))
    t = {p["id"]: p["text"] for p in s["points"]["T"]}
    assert "mf.T.theme.share" in t
    assert "30%" in t["mf.T.theme.share"] and "38%" in t["mf.T.theme.share"]
    for txt in S.texts(s):
        assert not re.search(r"\b(continue|will|future)\b", txt, re.I), txt


def test_T5_one_stock_portfolio_concentration_first_with_a_20pc_fall():
    st = [stock("BIG", 450000, name="Big Co")] + [stock("S%d" % i, 550000 / 7, sector=sec) for i, sec in
                                                  enumerate(["Energy", "Healthcare", "Industrials", "Consumer Goods", "Materials", "Financial Services", "Energy"])]
    s = S.build("eq", eq_in=eq_input(st))
    w0 = s["points"]["W"][0]
    assert w0["id"] == "eq.W.big.one"
    assert w0["text"] == "**Big Co** is 45% of your portfolio: a 20% fall in it would cut the whole portfolio by 9%."


def test_T6_weak_balance_sheets_debt_in_weaknesses_pledge_in_threats():
    st = [stock("D%d" % i, 100000, name=f"Debtor {i}", de=2.3 + i / 10, ic=3.0, pledge=12.0 + i, pledgeRise=True) for i in range(3)]
    st += [stock("OK%d" % i, 100000, sector="Healthcare") for i in range(3)]
    s = S.build("eq", eq_in=eq_input(st))
    wd = next(p for p in s["points"]["W"] if p["focus"] == "Heavy debt")
    assert re.search(r"debt of 2\.\d+× its equity", wd["text"])
    tp = next(p for p in s["points"]["T"] if p["id"] == "eq.T.pledge")
    assert re.search(r"1\d% of promoter shares are pledged \(30 Sep 2026\), up over the last year", tp["text"])


def test_T8_missing_data_is_said_not_estimated():
    young = fund(1, "New Flexi Cap", 200000, ageMonths=8, launch="2026-04-01", rank3=None, rank5=None, winRate=None, fall3y=None, r3y=None, r5y=None)
    old = fund(2, "Old Flexi Cap", 300000)
    s = S.build("mf", mf_in=mf_input([young, old]))
    wtxt = [p["text"] for p in s["points"]["W"]]
    assert any("8 months old: too early to judge its record" in t for t in wtxt)
    assert any(n["name"] == "New Flexi Cap" for n in s["notes"])
    sme = stock("SMEX", 50000, name="Tiny SME", size="Micro", roe3=None, roce3=None, sectorRoe=None, sectorRoce=None, de=None, ic=None, cfoPat=None,
                qUp=None, qProfitYoy=None, ttmProfit=None, pe=None, peMedian=None, beta=None, pledge=None, promoterChg=None, divTtm=None)
    e = S.build("eq", eq_in=eq_input([sme, stock("AAA", 100000), stock("BBB", 100000)]))
    note = next(n for n in e["notes"] if n["name"] == "Tiny SME")
    assert "short or missing" in note["text"]
    m = e["metrics"]
    assert m["pledged_count"]["value"] is None and m["pledged_count"]["why"]


def test_T10_clean_index_portfolio_has_nothing_notable_in_weaknesses():
    fs = [fund(1, "Nifty 50 Index", 500000, amc="House A", ckey="index-funds", tab="equity", category="Index Funds", tracks="Nifty 50", ter=0.1, terMedianDirect=0.3,
               terPctile=10, rank3=None, rank5=None, winRate=None),
          fund(2, "Next 50 Index", 300000, amc="House B", ckey="index-funds", tab="equity", category="Index Funds", tracks="Nifty Next 50", ter=0.2,
               terMedianDirect=0.3, terPctile=20, rank3=None, rank5=None, winRate=None),
          fund(3, "Midcap 150 Index", 200000, amc="House C", ckey="index-funds", tab="equity", category="Index Funds", tracks="Nifty Midcap 150", ter=0.2,
               terMedianDirect=0.3, terPctile=20, rank3=None, rank5=None, winRate=None)]
    s = S.build("mf", mf_in=mf_input(fs))
    assert s["points"]["W"] == []
    assert s["nothing"] == "Nothing notable"
    assert "mf.S.cost.low" in _ids(s, "S")


def test_combined_snapshot_xirr_blends_both_sides():
    """Overall's snapshot XIRR runs over every dated purchase of funds and stocks: it lies between the two sides' own XIRRs."""
    st = [stock("AAA", 400000), stock("BBB", 300000, sector="Energy"), stock("CCC", 200000, sector="Healthcare")]
    fs = [fund(1, "One Flexi", 300000), fund(2, "Two Flexi", 200000)]
    mfi, eqi = mf_input(fs), eq_input(st)
    m, e = M.mf_metrics({**mfi, "goal": {}}, CFG), M.eq_metrics({**eqi, "goal": {}}, CFG)
    c = M.combined_metrics(mfi, eqi, m, e, CFG)
    fx, sx, cx = m["portfolio_xirr"]["value"], e["portfolio_xirr"]["value"], c["portfolio_xirr"]["value"]
    assert fx is not None and sx is not None and cx is not None
    assert min(fx, sx) - 0.1 <= cx <= max(fx, sx) + 0.1
    s = S.build("combined", mf_in=mfi, eq_in=eqi)
    assert f"XIRR {w.pct(cx)} a year" in s["snapshot"]["text"]


def test_combined_both_sides_and_role_threat():
    st = [stock("AAA", 400000), stock("BBB", 300000, sector="Energy"), stock("CCC", 200000, sector="Healthcare")]
    fs = [fund(1, "One Flexi", 100000, look=look(("AAA", "Aaa", 20, "Information Technology", "Large")))]
    s = S.build("combined", mf_in=mf_input(fs), eq_in=eq_input(st))
    assert "combined.T.role" in _ids(s, "T")
    assert all(len(s["points"][q]) <= 2 for q in "SWOT")


# ============================================================================================== advice and invented numbers across 50 summaries

SECTORS = ["Financial Services", "Information Technology", "Energy", "Healthcare", "Industrials", "Consumer Goods", "Materials", "Commodities"]
CKEYS = [("flexi-cap", "Flexi Cap"), ("large-cap", "Large Cap"), ("mid-cap", "Mid Cap"), ("small-cap", "Small Cap"), ("sectoral-thematic", "Sectoral/Thematic"),
         ("elss", "ELSS"), ("liquid", "Liquid"), ("credit-risk", "Credit Risk"), ("long-duration", "Long Duration"), ("index-funds", "Index Funds")]


def _random_portfolio(rng: random.Random):
    pool = [(f"S{i}", f"Stock {i}", SECTORS[i % 8], rng.choice(["Large", "Mid", "Small", "Micro"])) for i in range(40)]
    funds = []
    for i in range(rng.randint(1, 9)):
        ck, cat = rng.choice(CKEYS)
        tab = "debt" if ck in ("liquid", "credit-risk", "long-duration") else "equity"
        picks = rng.sample(pool, 12)
        lk = look(*[(sym, nm, round(rng.uniform(2, 12), 1), sec, sz) for sym, nm, sec, sz in picks]) if tab == "equity" and rng.random() < 0.85 else []
        start = date(2020 + rng.randint(0, 5), rng.randint(1, 12), 5)
        n = rng.randint(1, 60)
        lots = monthly(start, n, amount=rng.choice([2000, 5000, 10000]), nav0=rng.uniform(10, 200), growth=rng.uniform(-0.01, 0.02))
        units = sum(l["units"] for l in lots)
        nav = rng.uniform(10, 300)
        plan = rng.choice(["Direct", "Regular"])
        ter = round(rng.uniform(0.1, 2.2), 2)
        funds.append(fund(100 + i, f"Fund {i} {cat}", units * nav, ckey=ck, category=cat, tab=tab, plan=plan, ter=ter, directTer=round(ter * 0.5, 2),
                          nav=nav, lots=lots, look=lk, option=rng.choice(["Growth", "Growth", "IDCW"]), amc=rng.choice(["House A", "House B", "House C"]),
                          rank3=rng.choice([None, {"rank": rng.randint(1, 40), "of": 40}]), rank5={"rank": rng.randint(1, 30), "of": 30},
                          winRate=rng.choice([None, rng.uniform(10, 90)]), terPctile=rng.uniform(0, 100), terMedian=round(rng.uniform(0.3, 2), 2),
                          terMedianDirect=round(rng.uniform(0.3, 1.2), 2), fall3y=-rng.uniform(5, 45), fallMedian=-rng.uniform(5, 40),
                          ageMonths=rng.randint(4, 240), aumCr=rng.uniform(50, 60000), tracks=rng.choice(["Nifty 50", "Nifty Next 50"]) if ck == "index-funds" else None,
                          split={"equity": 0 if tab == "debt" else rng.uniform(60, 100), "debt": 100 if tab == "debt" else 0, "cash": 0, "other": 0},
                          bench={"index": "Nifty 500", "series": series(date(2019, 1, 1), TODAY, yearly=rng.uniform(0.05, 0.15))} if rng.random() < 0.5 else None,
                          scoreDrop={"from": 70, "to": 60, "since": "2026-06-30"} if rng.random() < 0.2 else None))
    stocks = []
    for i in range(rng.randint(0, 35)):
        sym, nm, sec, sz = pool[i]
        price = rng.uniform(50, 5000)
        stocks.append(stock(sym, rng.uniform(5000, 500000), name=nm, sector=sec, size=sz, price=price, buy=price * rng.uniform(0.4, 1.8),
                            bought=(TODAY - timedelta(days=rng.randint(10, 2000))).isoformat(), de=rng.choice([None, rng.uniform(0, 3)]),
                            ic=rng.uniform(0.5, 30), roe3=rng.uniform(-5, 35), pe=rng.uniform(5, 90), peMedian=rng.uniform(10, 60),
                            pledge=rng.choice([0.0, 0.0, rng.uniform(1, 40)]), pledgeRise=rng.random() < 0.3, promoterChg=rng.uniform(-4, 3),
                            qUp=rng.randint(0, 4), beta=rng.uniform(0.5, 1.8), ret1y=rng.uniform(-40, 80), sectorRet1y=rng.uniform(-10, 30),
                            resultsDate=(TODAY + timedelta(days=rng.randint(1, 60))).isoformat() if rng.random() < 0.3 else None,
                            avgTraded=rng.uniform(1e5, 1e10), ttmProfit=rng.choice([1000.0, -50.0])))
    goal = rng.choice([{}, {"years": rng.choice([2, 4, 6, 10])}])
    return funds, stocks, goal


def _all_summaries(n=50):
    rng = random.Random(551)
    out = []
    for _ in range(n):
        funds, stocks, goal = _random_portfolio(rng)
        mfi, eqi = mf_input(funds), eq_input(stocks)
        for kind in ("mf", "eq", "combined"):
            s = S.build(kind, mf_in=mfi, eq_in=eqi, goal=goal)
            if s["status"] != "empty":
                out.append(s)
    return out


SUMMARIES = _all_summaries()


def test_fifty_portfolios_give_many_summaries():
    assert len(SUMMARIES) >= 100
    assert sum(len(s["points"][q]) for s in SUMMARIES for q in "SWOT") > 600


def test_no_advice_word_in_any_generated_summary():
    for s in SUMMARIES:
        for t in S.texts(s):
            assert w.advice_words(t) == [], t


def test_no_invented_number_in_any_generated_summary():
    for s in SUMMARIES:
        ok = w.allowed_numbers(s["_model"]["metrics"], s["_model"]["summary"]["fired"], s["snapshot"], CFG["tax"], CFG["rule_changes"])
        for t in S.texts(s):
            assert w.invented(t, ok) == [], (t, w.invented(t, ok))


def test_every_point_carries_its_source_and_date():
    for s in SUMMARIES:
        for q in "SWOT":
            for p in s["points"][q]:
                assert p["how"]["source"], p["id"]
                assert p["how"]["date"] or p["asOf"], p["id"]
        assert s["disclaimer"] == w.DISCLAIMER and s["disclaimer"].endswith("General information, not investment advice.") and "not a recommendation" in s["disclaimer"]
        assert s["dates"], "every summary lists its data dates"


def test_quadrant_limits_hold_everywhere():
    for s in SUMMARIES:
        cap = 2 if s["kind"] == "combined" else 3
        assert all(len(s["points"][q]) <= cap for q in "SWOT")
        assert len(s["review"]) <= 2
        assert all(r["quadrant"] in ("W", "T") for r in s["review"])


# ============================================================================================== the advice guard itself

@pytest.mark.parametrize("text", ["You should sell this fund.", "Hold HDFC Bank.", "Buy more of it", "Consider switching to Direct.", "Book profit now",
                                  "This is the best fund", "Exit the scheme", "We recommend it", "Target price 500", "Add more on dips", "Reduce your stake",
                                  "Avoid small caps", "Accumulate slowly", "A multibagger", "Our top pick", "It holds up", "Time to exit."])
def test_advice_guard_catches(text):
    assert w.advice_words(text)


@pytest.mark.parametrize("text", ["Your holdings are spread well.", "The exit load is 1%.", "It is down 30% from your buy price.", "an exit-load window",
                                  "The address of the fund house", "additional units", "your shareholding", "householder"])
def test_advice_guard_allows_plain_facts(text):
    assert w.advice_words(text) == []


# ============================================================================================== the writer

def _summary_for_writer():
    fs = [fund(1, "Alpha Flexi Cap", 600000, plan="Regular", ter=1.6, directTer=0.6, look=look(*COMMON)),
          fund(2, "Beta Flexi Cap", 400000, look=look(*COMMON))]
    return S.build("mf", mf_in=mf_input(fs))


def _call(reply):
    async def call(system, user):
        call.seen.append((system, user))
        return reply if isinstance(reply, str) else reply(len(call.seen))
    call.seen = []
    return call


def test_writer_sends_the_spec_prompt_word_for_word():
    s = _summary_for_writer()
    m = s["_model"]
    pl = WR.payload("mf", m["summary"], m["metrics"], m["holdings"], {})
    system, user = WR.prompt("mf", pl)
    assert system.startswith("You are FinLit AI. Write a SWOT summary of the user's MF portfolio.")
    for line in ("1. Use only checks_fired and metrics. Never invent or estimate a number; skip a check whose data is missing.",
                 '5. Tax points say "current rules; confirm with a tax adviser".', "6. If user_goal is not given, say the view assumes a 5+ year horizon.",
                 "user_goal: not given, risk: not given"):
        assert line in system
    assert not re.search(r"\bfolio", system, re.I)


def test_writer_keeps_good_model_sentences():
    s = _summary_for_writer()
    m = s["_model"]
    pid = s["points"]["W"][0]["id"]
    good = s["points"]["W"][0]["text"].replace(" (overlap: the same stocks held by two funds)", "")
    reply = json.dumps({"headline": "Two flexi-cap funds with low overlap costs.", "points": {pid: good}})
    out = asyncio.run(WR.reword(_call(reply), "mf", m["summary"], m["metrics"], m["holdings"], {}))
    assert out["wording"] == "model"
    assert out["texts"][pid] == good


def test_writer_rejects_advice_and_invented_numbers_and_regenerates_once():
    s = _summary_for_writer()
    m = s["_model"]
    pids = [p["id"] for q in "SWOT" for p in s["points"][q]]
    bad = {"headline": "You should switch to Direct plans.", "points": {pids[0]: "**Alpha Flexi Cap**: sell it and buy the best index fund.",
                                                                        pids[1]: "**Beta Flexi Cap** returned 97.3% last year."}}
    call = _call(json.dumps(bad))
    out = asyncio.run(WR.reword(call, "mf", m["summary"], m["metrics"], m["holdings"], {}))
    assert len(call.seen) == 2, "one regeneration"
    assert "broke the rules" in call.seen[1][1]
    assert out["texts"][pids[0]] == m["summary"]["points"][s["points"]["W"][0]["quadrant"]][0]["text"] or out["texts"][pids[0]] in [p["text"] for q in "SWOT" for p in s["points"][q]]
    for t in out["texts"].values():
        assert w.advice_words(t) == []
        assert "97.3" not in t
    assert out["headline"] == s["headline"]


def test_writer_without_model_or_on_error_keeps_rules_wording():
    s = _summary_for_writer()
    m = s["_model"]
    out = asyncio.run(WR.reword(None, "mf", m["summary"], m["metrics"], m["holdings"], {}))
    assert out["wording"] == "rules"

    async def boom(system, user):
        raise RuntimeError("down")
    out = asyncio.run(WR.reword(boom, "mf", m["summary"], m["metrics"], m["holdings"], {}))
    assert out["wording"] == "rules" and out["headline"] == s["headline"]


def test_writer_checks_length_bold_and_tax_caveat():
    p = {"holding": "Alpha", "tax": True}
    ok = {1.0, 2.0}
    assert "holding not in bold" in WR.check_sentence("Alpha has 1 point.", p, ok)
    assert "tax caveat missing" in WR.check_sentence("**Alpha** has 1 point.", p, ok)
    long = "**Alpha** " + " ".join(["word"] * 30) + "."
    assert any("words" in x for x in WR.check_sentence(long, {"holding": "Alpha"}, ok))
    assert WR.check_sentence("**Alpha** has 2 points.", {"holding": "Alpha"}, ok) == []


def test_two_plans_of_one_fund_are_told_apart_by_name():
    from finlit.swot.data import distinct_names
    fs = [{"code": 1, "name": "Alpha Bluechip", "plan": "Direct", "option": "Growth"}, {"code": 2, "name": "Alpha Bluechip", "plan": "Regular", "option": "Growth"},
          {"code": 3, "name": "Beta Flexi Cap", "plan": "Direct", "option": "Growth"}, {"code": 4, "name": "Beta Flexi Cap", "plan": "Direct", "option": "IDCW"}]
    distinct_names(fs)
    assert [f["name"] for f in fs] == ["Alpha Bluechip (Direct)", "Alpha Bluechip (Regular)", "Beta Flexi Cap (Growth)", "Beta Flexi Cap (IDCW)"]


def test_the_headline_never_pairs_a_strength_with_its_own_mirror():
    """Overall: "stocks ahead" (S) and "funds behind" (W) are one comparison; the headline names the next issue, or the strength alone."""
    def p(q, focus, head, score, order):
        return {"quadrant": q, "focus": focus, "headline": head, "score": score, "severity": 1, "share": score, "order": order}
    lead = p("S", "Who is doing better", "one side clearly ahead", 50, 1)
    trail = p("W", "Who is doing better", "one side trailing the other", 50, 2)
    role = p("T", "Role clarity", "a few direct stocks carrying most of the equity", 40, 3)
    assert E.headline({"S": [lead], "W": [trail], "O": [], "T": [role]}) == "One side clearly ahead, but a few direct stocks carrying most of the equity."
    assert E.headline({"S": [lead], "W": [trail], "O": [], "T": []}) == "One side clearly ahead."
    assert E.headline({"S": [lead], "W": [], "O": [], "T": []}) == "One side clearly ahead, and no weakness or threat met a check."


def test_the_advice_question_pattern_is_linear_on_long_input():
    """CodeQL (polynomial regex): the T9 question pattern matches the same questions and stays fast on a long run of spaces."""
    import time

    from finlit.swot import ask as A

    class T:
        role, content = "assistant", "Worth reviewing first: ..."

    for q in ("which fund should I exit?", "Which should i sell", "what one do I redeem", "should I switch", "exit which one?"):
        assert A.asks_advice_after(q, [T()]), q
    assert not A.asks_advice_after("which fund is larger?", [T()])
    # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
    start = time.thread_time()
    A.asks_advice_after("which" + " " * 50000 + "x", [T()])
    A.asks_swot("summarise my" + " " * 50000 + "x")
    assert time.thread_time() - start < 0.5
