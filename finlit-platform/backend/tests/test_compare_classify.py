"""Part 13R: the comparison's categories and reasons (finlit/compare_classify.py), the row keys that keep quarters apart, the lagging figures and the
page-1 summary, and the compare CSV's new columns."""
from __future__ import annotations

import csv
import io
from datetime import date

from finlit import compare_classify as cc
from finlit import data_source as dsrc
from finlit.dataplatform_compare import flatten, side_by_side


def test_quarters_that_share_a_year_stay_apart():
    payload = {"financials": [{"period_end": "20260630", "year": 2026, "eps": 1.0}, {"period_end": "20260331", "year": 2026, "eps": 2.0},
                              {"period_end": "20251231", "year": 2026, "eps": 3.0}]}
    keys = [k for k in flatten(payload) if k.endswith(".eps")]
    assert len(keys) == 3 and sorted(flatten(payload)[k] for k in keys) == [1.0, 2.0, 3.0]
    ratios = {"ratios": [{"header": "TTM", "year": 2026, "pe": 20}, {"header": "Mar 2026", "year": 2026, "pe": 21}]}
    assert len([k for k in flatten(ratios) if k.endswith(".pe")]) == 2


def test_period_of_reads_every_key_form():
    assert cc.period_of("financials[period_end=20260630,year=2026].eps") == "2026-06-30"
    assert cc.period_of("dividend[date=05-Jun-2026].adj_amount") == "2026-06-05"
    assert cc.period_of("x[ex_date=2024-10-28].ratio") == "2024-10-28"
    assert cc.period_of("x[record_date=28-10-2024].ratio") == "2024-10-28"
    assert cc.period_of("ratios[header=TTM,year=2026].pe") == "TTM"
    assert cc.period_of("ratios[header=Mar 2019,year=2019].pe") == "2019-03-31"
    assert cc.period_of("price_ratios[header=Sep 2018,year=2018].pe") == "2018-09-30"
    assert cc.period_of("rows[name=Promoters].data.Feb 2024") == "2024-02-29"
    assert cc.period_of("x[year=2020].sales") == "2020-03-31"
    assert cc.period_of("RELIANCE.current_price") is None and cc.period_of("peers[0]") is None


def _ctx(**kw):
    base = {"part": "pl_annual", "fdp": "platform", "pf_answered": True, "pf_oldest": "2019-03-31", "pf_newest": "2026-03-31",
            "pf_periods": {"2019-03-31", "2020-03-31", "2026-03-31"}, "fe_newest": "2026-03-31", "actions": []}
    return {**base, **kw}


def _c(field, a, b, **kw):
    return cc.classify({"field": field, "finedge": a, "platform": b}, _ctx(**kw))


def test_the_categories():
    f = "financials[period_end=20260331,year=2026].sales"
    assert _c(f, None, "")[0] == "blank"                                       # blank on both sides: not counted
    assert _c(f, 100.0, 100.4)[:2] == ("same", None)
    assert _c(f, 100.0, 101.0)[:2] == ("differs", None)
    assert _c("profile.name", "Reliance", " Reliance ")[0] == "same"
    assert _c("profile.name", "Reliance", "RIL")[:2] == ("differs", None)
    assert _c(f, None, 5.0)[:2] == ("only_ours", None)
    assert _c("financials[period_end=20260630].sales", None, 5.0, fe_newest="2026-03-31")[:2] == ("only_ours", "platform_ahead")
    assert _c(f, 5.0, None)[:2] == ("missing_ours", None)
    late = _c("financials[period_end=20260630].sales", 5.0, None)
    assert late[:2] == ("lagging", "platform_behind") and "2026-03-31" in late[2]


def test_zero_fill():
    f = "financials[period_end=20260331,year=2026].exceptionalItems"
    assert _c(f, 0, None) == ("missing_ours", "zero_fill", cc.REASONS["zero_fill"], True)    # explained, but not "the same"
    cat, code, _, explained = _c(f, 0, 12.5)
    assert (cat, code, explained) == ("differs", "zero_fill_figure", False)


def test_per_share_figures_adjusted_for_later_bonuses():
    bonus = [{"date": "2024-10-28", "type": "bonus", "ratio": "1:1"}, {"date": "2017-09-07", "type": "bonus", "ratio": "1:1"}]
    assert cc.bonus_factors("1:1") == [2.0] and cc.bonus_factors("1:2") == [1.5, 3.0]
    assert cc.action_factors(bonus, "2016-03-31") == [2.0, 4.0] and cc.action_factors(bonus, "2020-03-31") == [2.0] and cc.action_factors(bonus, "2025-03-31") == []
    f16, f20 = "financials[period_end=20160331].eps", "financials[period_end=20200331].eps"
    assert _c(f16, 25.0, 100.0, actions=bonus)[:2] == ("differs", "eps_adjusted")
    assert _c(f20, 50.0, 100.0, actions=bonus)[:2] == ("differs", "eps_adjusted")
    probable = _c(f20, 50.0, 100.0)                                                    # no action on record, but a usual bonus factor:
    assert probable[:2] == ("differs", "eps_adjusted_probable") and probable[3] is False   # a hint, not an explanation (stays in the top list)
    assert _c(f20, 10.0, 100.0)[:2] == ("differs", "eps_adjusted_probable") and _c(f20, 1.0, 100.0)[:2] == ("differs", None)   # x100: no
    assert _c(f20, 100.0, 170.0)[:2] == ("differs", None)                              # 1.7 is no usual single factor
    assert _c(f20, 100.0, 137.0, actions=bonus)[:2] == ("differs", None)              # 1.37 is no bonus or split
    assert _c(f20, -50.0, 100.0, actions=bonus)[:2] == ("differs", None)              # signs differ
    assert _c("dividend[date=05-Jun-2019].adj_amount", 3.0, 6.0, actions=bonus)[:2] == ("differs", "eps_adjusted")
    assert _c("financials[period_end=20200331].sales", 50.0, 100.0, actions=bonus)[:2] == ("differs", None)   # not a per-share figure


def test_reliances_own_actions_bonus_rights_bonus():
    """Reliance: bonus 1:1 (Sep 2017), rights 1:15 (May 2020, a factor of about 1.03, not 15), bonus 1:1 (Oct 2024)."""
    acts = [{"date": "2024-10-28", "type": "bonus", "ratio": "1:1"}, {"date": "2020-05-14", "type": "rights", "ratio": "1:15"},
            {"date": "2017-09-07", "type": "bonus", "ratio": "1:1"}]
    assert cc.action_factors(acts, "2019-03-31") == [2.0] and cc.later_rights(acts, "2019-03-31")
    f19 = "financials[period_end=20190331].eps"
    assert _c(f19, 32.0, 64.0, actions=acts)[:2] == ("differs", "eps_adjusted")            # the 2024 bonus only
    rights = _c(f19, 31.0, 64.0, actions=acts)                                             # the bonus and the rights issue (64 / 31 = 2 x 1.032)
    assert rights[:2] == ("differs", "eps_adjusted_rights") and rights[3] is True
    assert _c(f19, 25.0, 64.0, actions=acts)[:2] == ("differs", None)                      # 2.56: neither
    assert _c("financials[period_end=20160331].eps", 16.0, 64.0, actions=acts)[:2] == ("differs", "eps_adjusted")   # both bonuses: x4


def test_diluted_shares_balance_sheet_copy_and_periods_not_loaded():
    assert _c("financials[period_end=20260331].dilutedOutstandingShares", 676.0, 1353.0)[:2] == ("differs", "diluted_shares")
    assert _c("financials[period_end=20260331].dilutedOutstandingShares", 676.0, None)[:2] == ("missing_ours", "diluted_shares")
    bs21 = "financials[period_end=20210331].totalAssets"
    assert _c(bs21, 100.0, 110.0, part="bs_annual", fdp="finedge-copy")[:2] == ("differs", "bs_finedge_copy")
    assert _c(bs21, 100.0, 110.0, part="bs_annual", fdp="mixed")[:2] == ("differs", "bs_finedge_copy")
    assert _c(bs21, 100.0, 110.0, part="bs_annual", fdp="platform")[:2] == ("differs", None)
    assert _c("financials[period_end=20230331].totalAssets", 100.0, 110.0, part="bs_annual", fdp="finedge-copy")[:2] == ("differs", None)
    assert _c("financials[period_end=20180331].sales", 5.0, None)[:2] == ("missing_ours", "not_loaded")        # before the platform's oldest
    assert _c("financials[period_end=20220331].sales", 5.0, None)[:2] == ("missing_ours", "not_loaded")        # a period the platform lacks
    assert _c("financials[period_end=20220331].sales", 5.0, None, pf_answered=False)[:2] == ("missing_ours", "no_answer")
    assert _c("financials[period_end=20220331].other", 0, None, pf_answered=False)[:2] == ("missing_ours", "no_answer")   # a zero is not "the same" then
    explained = _c("financials[period_end=20180331].sales", 5.0, None)
    assert explained[3] is True and _c("financials[period_end=20260331].x", 5.0, None)[3] is False


def test_period_span_and_lagging():
    fe = {"financials": [{"period_end": p, "sales": 1} for p in ("20260630", "20260331", "20251231")]}
    pf = {"financials": [{"period_end": p, "sales": 1} for p in ("20251231", "20250930")]}
    assert cc.period_span(fe) == ("2025-12-31", "2026-06-30") and cc.period_span(None) == (None, None)
    ctx = cc.part_context("pl_quarterly", fe, pf, "platform", [], True)
    lag = cc.part_lagging(ctx, date(2026, 12, 1))
    assert lag["lagging"] and lag["behindPeriods"] == 2 and lag["finedgeAgeDays"] == 154 and lag["platformAgeDays"] == 335
    assert not cc.part_lagging(cc.part_context("pl_quarterly", fe, fe, "platform", [], True), date(2026, 12, 1))["lagging"]
    none = cc.part_lagging(cc.part_context("profile", {"name": "x"}, {"name": "x"}, None, [], True), date(2026, 12, 1))
    assert none["hasPeriods"] is False and none["lagging"] is False


def test_summarize_counts_add_up_and_the_top_leaves_out_explained_rows():
    fe = {"financials": [{"period_end": "20260331", "sales": 100.0, "eps": 10.0, "other": 0, "dilutedOutstandingShares": 5.0, "x": 3.0},
                         {"period_end": "20180331", "sales": 90.0}]}
    pf = {"financials": [{"period_end": "20260331", "sales": 120.0, "eps": 20.0, "dilutedOutstandingShares": 9.0}]}
    ctx = cc.part_context("pl_annual", fe, pf, "platform", [], True)
    rows = []
    for r in side_by_side(fe, pf):
        cat, code, why, ok = cc.classify(r, ctx)
        rows.append({**r, "part": "pl_annual", "section": "financials", "category": cat, "reasonCode": code, "reason": why, "explained": ok,
                     "period": cc.period_of(r["field"])})
    s = cc.summarize(rows, [{"part": "pl_annual", **cc.part_lagging(ctx, date(2026, 12, 1))}])
    assert sum(s["categories"].values()) == s["fields"] == len(rows)
    assert sum(v["fields"] for v in s["sections"].values()) == len(rows)
    assert all(not t.get("reason") or "shareholding" not in t["reason"] for t in s["top"])
    top_fields = [t["field"] for t in s["top"]]
    assert any(f.endswith(".sales") and "20260331" in f for f in top_fields)                 # 20% off, unexplained
    assert not any("dilutedOutstandingShares" in f or "20180331" in f for f in top_fields)   # explained ones stay out
    codes = {e["code"]: e for e in s["reasons"]}
    assert codes["zero_fill"]["count"] == 1 and codes["not_loaded"]["example"]["part"] == "pl_annual"
    assert s["categories"]["same"] == 1 and s["sections"]["financials"]["missingExplained"] >= 2      # only the period id is the same; the zero-fill is explained, not "same"


def test_compare_csv_adds_the_category_columns_at_the_end():
    res = {"symbol": "RELIANCE", "rows": [{"part": "pl_annual", "dataset": "financials", "field": "f", "finedge": 1, "platform": 2, "diffPct": 50.0,
                                           "off": True, "finedgeSource": "FinEdge (live)", "platformSource": "p", "category": "differs",
                                           "reason": None, "section": "financials", "period": "2026-03-31"}]}
    rows = list(csv.reader(io.StringIO(dsrc.compare_csv(res))))
    assert rows[0][:10] == ["Company", "Part", "Dataset", "Field", "FinEdge", "FinLit Data platform", "Difference %", "Over 0.5%", "FinEdge source",
                            "Platform source"]
    assert rows[0][10:] == ["Category", "Reason", "Section", "Period"] and rows[1][10:] == ["Differs", "", "financials", "2026-03-31"]


def test_every_compare_part_has_a_section():
    assert set(dsrc.COMPARE_KEYS) <= set(cc.PART_SECTION) and {"cf_annual", "corporate_actions"} <= set(dsrc.COMPARE_KEYS)


def test_the_row_keys_change_what_the_shadow_comparison_sees():
    """1 Dec 2026: quarters of one year are compared one by one (before, the later quarter hid the earlier ones and a difference in them was
    never seen). The shadow job (compare_payloads) now reports it."""
    from finlit.dataplatform_compare import compare_payloads
    fe = {"financials": [{"period_end": "20260630", "year": 2026, "sales": 100}, {"period_end": "20260331", "year": 2026, "sales": 90}]}
    pf = {"financials": [{"period_end": "20260630", "year": 2026, "sales": 100}, {"period_end": "20260331", "year": 2026, "sales": 80}]}
    res = compare_payloads(fe, pf)
    assert res["status"] == "mismatch" and [d["field"] for d in res["diffs"]] == ["financials[period_end=20260331,year=2026].sales"]
