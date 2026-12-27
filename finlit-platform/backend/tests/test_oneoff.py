"""One-off items inside the P/E and ROCE shown (finlit/oneoff.py; coordinator, 27 Dec 2026). The figure is never changed: the field says whether
exceptional items make it, and the page adds one line. Real cases are FinLit's stored rows of 27 Dec 2026."""
from __future__ import annotations

from finlit import oneoff
from finlit.auth.entitlements import redact_section

Q4 = ["Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]


def q(exc, pbt, np_):
    return {"periods": Q4, "rows": {"exceptional_items": exc, "profit_before_tax": pbt, "net_profit": np_}}


def y(exc, pbt, fc, eq, debt, assets=None, cl=None, year="FY26"):
    pl = {"periods": [year], "rows": {"exceptional_items": [exc], "profit_before_tax": [pbt], "finance_costs": [fc]}}
    bs = {"periods": [year], "rows": {"total_equity": [eq], "borrowings": [debt], "total_assets": [assets], "current_liabilities": [cl]}}
    return pl, bs


# Vodafone Idea (IDEA), consolidated, the four quarters to Sep 2026: a gain of Rs 57,491 Cr in Jan-Mar 2026 among other items
IDEA_Q = q([1078.0, 57491.0, 1611.0, -462.0], [-5290.0, 51976.0, -3747.0, -5961.0], [-5286.0, 51970.0, -3754.0, -5975.0])
IDEA_MCAP, IDEA_PE = 116468.77, 3.15
# Biocon (BIOCON): a charge of Rs 394 Cr over the four quarters lifts its P/E to 155.5
BIOCON_Q = q([-293.4, -80.4, -13.5, -6.7], [-67.8, 247.5, 127.6, 54.8], [143.8, 125.9, 141.1, 41.3])
BIOCON_MCAP, BIOCON_PE = 70321.3, 155.54


def test_vodafone_idea_p_e_is_made_by_a_gain_and_would_be_a_loss_without_it():
    e = oneoff.pe_entry(IDEA_Q, IDEA_PE, IDEA_MCAP)
    assert e == {"kind": "gain", "level": "most", "exceptionalCr": 59718.0, "period": "the four quarters to Sep 2026", "pbtWithoutCr": -22740.0}
    assert oneoff.line(e) == ("One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. "
                              "Without it, profit before tax would have been a loss of ₹22,740 crore.")


def test_a_charge_raises_the_p_e_and_says_so_neutrally():
    e = oneoff.pe_entry(BIOCON_Q, BIOCON_PE, BIOCON_MCAP)
    assert e["kind"] == "charge" and e["level"] == "most" and e["exceptionalCr"] == 394.0 and e["pbtWithoutCr"] == 756.1
    assert oneoff.line(e).startswith("One-off items are inside this figure: a charge of ₹394 crore in the four quarters to Sep 2026.")
    assert "Lowered" not in oneoff.line(e)                  # a charge makes P/E higher: the same neutral opening for every case


def test_jsw_dulux_roce_on_another_basis_is_unproven_with_no_amounts_and_no_line():
    # FY26: exceptional Rs 1,845.9 Cr inside EBIT Rs 2,377.6 Cr; the page shows the provider's 19.28%, which neither of FinLit's bases gives
    pl, bs = y(1845.9, 2365.48, 12.12, 2451.64, None, assets=3795.32, cl=1143.15)
    e = oneoff.roce_entry(pl, bs, 19.28)
    assert e == {"kind": "gain", "level": "unproven"} and oneoff.line(e) is None
    own = round((2365.48 + 12.12) / (3795.32 - 1143.15) * 100, 2)                          # FinLit's own basis: 89.65%
    assert oneoff.roce_entry(pl, bs, own) == {"kind": "gain", "level": "most", "exceptionalCr": 1845.9, "period": "FY26", "pbtWithoutCr": 519.58}


def _level(exc, pbt=(50.0, 50.0, 0.0, 0.0)):
    e = oneoff.pe_entry(q(list(exc), list(pbt), [40.0, 40.0, 0.0, 0.0]), 10.0, 800.0)
    return e and (e["kind"], e["level"])


def test_the_level_is_most_from_half_and_some_from_15_percent():
    assert _level([25.0, 25.0, 0.0, 0.0]) == ("gain", "most")          # E = 50 of P = 100
    assert _level([24.9, 25.0, 0.0, 0.0]) == ("gain", "some")          # 49.9
    assert _level([15.0, 0.0, 0.0, 0.0]) == ("gain", "some")           # 15
    assert _level([14.9, 0.0, 0.0, 0.0]) is None                       # 14.9: no line
    assert _level([-50.0, 0.0, 0.0, 0.0], (25.0, 25.0, 0.0, 0.0)) == ("charge", "most")   # -E = 50 of the 100 without it
    assert _level([-15.0, 0.0, 0.0, 0.0], (60.0, 25.0, 0.0, 0.0)) == ("charge", "some")   # 15 of 100
    assert _level([-14.9, 0.0, 0.0, 0.0], (60.1, 25.0, 0.0, 0.0)) is None
    some = oneoff.pe_entry(q([20.0, 0.0, 0.0, 0.0], [50.0, 50.0, 0.0, 0.0], [40.0, 40.0, 0.0, 0.0]), 10.0, 800.0)
    assert oneoff.line(some) == ("One-off items are inside this figure: a gain of ₹20 crore in the four quarters to Sep 2026. "
                                 "Without it, profit before tax would have been ₹80 crore.")   # the same line for both levels


def test_a_loss_turned_into_a_profit_is_a_gain_whatever_its_share():
    e = oneoff.pe_entry(q([0.0, 0.0, 30.0, 0.0], [-5.0, -5.0, 25.0, -5.0], [-4.0, -4.0, 20.0, -4.0]), 100.0, 800.0)
    assert e["kind"] == "gain" and e["level"] == "most" and e["pbtWithoutCr"] == -20.0 and "a loss of ₹20 crore" in oneoff.line(e)


def test_a_missing_quarter_or_exceptional_row_is_unknown_never_free_of_one_offs():
    # the test can't be made: "unknown", no line (an answer may use the figure but never says it is free of one-off items)
    unknown = {"level": "unknown"}
    assert oneoff.pe_entry(q([1078.0, None, 1611.0, -462.0], IDEA_Q["rows"]["profit_before_tax"], IDEA_Q["rows"]["net_profit"]), IDEA_PE, IDEA_MCAP) == unknown
    three = {"periods": Q4[1:], "rows": {k: v[1:] for k, v in IDEA_Q["rows"].items()}}
    assert oneoff.pe_entry(three, IDEA_PE, IDEA_MCAP) == unknown
    assert oneoff.pe_entry({"periods": Q4, "rows": {"profit_before_tax": [1, 1, 1, 1], "net_profit": [1, 1, 1, 1]}}, 10.0, 40.0) == unknown
    pl, bs = y(None, 400.0, 100.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)
    assert oneoff.roce_entry(pl, bs, 25.0) == unknown and oneoff.line(unknown) is None
    assert oneoff.pe_entry(None, None, IDEA_MCAP) is None and oneoff.roce_entry(None, None, None) is None   # no figure shown: nothing to say


def test_a_company_with_nothing_at_15_percent_gives_none():
    assert _level([5.0, 0.0, 0.0, 0.0]) is None
    pl, bs = y(10.0, 400.0, 100.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)            # 10 of EBIT 500
    assert oneoff.roce_entry(pl, bs, 25.0) is None and oneoff.roce_entry(pl, bs, 12.0) is None   # checked, nothing: None on either basis


def test_no_line_unless_our_inputs_give_the_figure_shown_within_one_percent():
    unproven = {"kind": "gain", "level": "unproven"}
    assert oneoff.pe_entry(IDEA_Q, round(IDEA_PE * 1.02, 2), IDEA_MCAP) == unproven    # a P/E of another basis or date
    assert oneoff.pe_entry(IDEA_Q, IDEA_PE, None) == unproven and oneoff.line(unproven) is None
    assert oneoff.pe_entry(IDEA_Q, None, IDEA_MCAP) is None                             # no P/E shown


def test_vodafone_idea_roce_of_38_percent_is_unproven():
    # FY26 stored: exceptional Rs 58,607 Cr, profit before tax Rs 34,548 Cr, finance costs Rs 21,495 Cr; negative equity; the page's 38.47%
    # is the provider's own, which neither FinLit basis gives (EBIT 56,043 / 1,51,949 = 36.9%)
    pl, bs = y(58607.0, 34548.0, 21495.0, -35758.0, 149455.0, assets=191638.0, cl=39689.0)
    assert oneoff.roce_entry(pl, bs, 38.47) == {"kind": "gain", "level": "unproven"}


def test_roce_gain_on_finlits_own_basis_and_a_lender_without_roce():
    pl, bs = y(300.0, 400.0, 100.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)          # EBIT 500 on 2,000 capital: 25%
    e = oneoff.roce_entry(pl, bs, 25.0)
    assert e == {"kind": "gain", "level": "most", "exceptionalCr": 300.0, "period": "FY26", "pbtWithoutCr": 100.0}
    got = oneoff.one_off(pl, IDEA_Q, bs, {"pe": {"value": IDEA_PE}}, IDEA_MCAP)        # a lender: no ROCE shown, so only the P/E line
    assert got["roce"] is None and got["pe"]["kind"] == "gain"


def test_a_plan_that_cannot_see_a_ratio_does_not_get_its_line():
    data = {"latest": {"pe": {"value": 3.15}, "roce": {"value": 38.0}},
            "groups": [{"id": "efficiency", "keys": ["asset_turnover", "inventory_days", "roce"]}],
            "history": {"rows": {}}, "valuationHistory": {"rows": {}, "periods": []},
            "oneOff": {"pe": {"kind": "gain"}, "roce": {"kind": "gain"}}}
    out = redact_section("ratios", data, "free")
    assert "roce" not in out["latest"] and out["oneOff"] == {"pe": {"kind": "gain"}, "roce": None}
    for hidden in ({"kind": "gain", "level": "unproven"}, {"level": "unknown"}):          # the plan redaction drops both new states too
        data["oneOff"] = {"pe": {"level": "unknown"}, "roce": hidden}
        assert redact_section("ratios", data, "free")["oneOff"] == {"pe": {"level": "unknown"}, "roce": None}


def test_a_small_p_e_shown_to_two_decimals_is_judged_by_its_rounding():
    # Kiri Industries (KIRIINDUS): P/E shown 0.54 on a Rs 5,854 Cr gain in Dec 2025; market value / four quarters' profit is 0.535
    kiri = q([5854.37, 26.86, 0.0, 0.0], [5828.78, -96.74, 288.52, -33.48], [5600.0, -90.0, 260.0, -30.0])
    mcap = round(0.535 * sum(kiri["rows"]["net_profit"]), 2)
    e = oneoff.pe_entry(kiri, 0.54, mcap)
    assert e["kind"] == "gain" and e["exceptionalCr"] == 5881.23 and e["pbtWithoutCr"] == 105.85     # 98% of profit before tax
    assert oneoff.pe_entry(kiri, 0.56, mcap) == {"kind": "gain", "level": "unproven"}


def test_the_report_ratios_section_carries_the_field(reliance_bundle):
    from finlit.snapshot import build
    s = build(reliance_bundle)
    assert set(s["ratios"]["oneOff"]) == {"pe", "roce"}
    assert s["ratios"]["oneOff"] == {"pe": None, "roce": None}       # the recorded Reliance quarters carry no one-off at 15% of its profit
    assert "pe" in s["ratios"]["latest"]                               # nothing renamed, no figure changed


def test_a_row_dropped_as_all_zero_is_nil_only_where_the_provider_sent_zero():
    # the statements drop an all-zero row, so a missing row is "reported as nil" only if the raw quarters carry 0 (the recorded Reliance case)
    no_row = {"periods": Q4, "rows": {"profit_before_tax": [50.0, 50.0, 50.0, 50.0], "net_profit": [40.0, 40.0, 40.0, 40.0]}}
    raw = [{"period_end": f"2026-0{m}-30", "exceptionalItemsBeforeTax": 0} for m in (3, 6, 9)] + [{"period_end": "2025-12-31", "exceptionalItemsBeforeTax": 0}]
    latest = {"pe": {"value": 10.0}}
    assert oneoff.one_off(None, no_row, None, latest, 1600.0, None, raw)["pe"] is None                    # checked: nothing
    assert oneoff.one_off(None, no_row, None, latest, 1600.0, None, None)["pe"] == {"level": "unknown"}     # no raw rows: can't tell
    unsent = [{k: v for k, v in r.items() if k != "exceptionalItemsBeforeTax"} for r in raw]
    assert oneoff.one_off(None, no_row, None, latest, 1600.0, None, unsent)["pe"] == {"level": "unknown"}  # not reported
    pl = {"periods": ["FY26"], "rows": {"profit_before_tax": [400.0], "finance_costs": [100.0]}}
    _, bs = y(0.0, 0.0, 0.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)
    assert oneoff.one_off(pl, None, bs, {"roce": {"value": 25.0}}, None, [{"period_end": "2026-03-31", "exceptionalItemsBeforeTax": 0}])["roce"] is None
