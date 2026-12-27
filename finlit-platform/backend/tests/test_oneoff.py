"""One-off items inside the P/E and ROCE shown (finlit/oneoff.py; coordinator, 27 Dec 2026). The figure is never changed: the field says whether
exceptional items make it, and the page adds one line. Real cases are FinLit's stored rows of 27 Dec 2026."""
from __future__ import annotations

import json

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
    assert e == {"kind": "gain", "level": "most", "basis": "reported", "exceptionalCr": 59718.0, "period": "the four quarters to Sep 2026", "pbtWithoutCr": -22740.0}
    assert oneoff.line(e) == ("One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. "
                              "Without it, profit before tax would have been a loss of ₹22,740 crore.")


def test_a_charge_raises_the_p_e_and_says_so_neutrally():
    e = oneoff.pe_entry(BIOCON_Q, BIOCON_PE, BIOCON_MCAP)
    assert e["kind"] == "charge" and e["level"] == "most" and e["exceptionalCr"] == 394.0 and e["pbtWithoutCr"] == 756.1
    assert oneoff.line(e).startswith("One-off items are inside this figure: a charge of ₹394 crore in the four quarters to Sep 2026.")
    assert "Lowered" not in oneoff.line(e)                  # a charge makes P/E higher: the same neutral opening for every case


def test_jsw_dulux_roce_on_another_basis_is_unproven_with_no_amounts_and_says_why_it_is_not_rated():
    # FY26: exceptional Rs 1,845.9 Cr inside EBIT Rs 2,377.6 Cr; the page shows the provider's 19.28%, which neither of FinLit's bases gives
    pl, bs = y(1845.9, 2365.48, 12.12, 2451.64, None, assets=3795.32, cl=1143.15)
    e = oneoff.roce_entry(pl, bs, 19.28)
    assert e == {"kind": "gain", "level": "unproven"} and oneoff.line(e) == oneoff.UNPROVEN_LINE     # no amounts; why it isn't rated (27 Dec 2026)
    own = round((2365.48 + 12.12) / (3795.32 - 1143.15) * 100, 2)                          # FinLit's own basis: 89.65%
    assert oneoff.roce_entry(pl, bs, own) == {"kind": "gain", "level": "most", "basis": "assets_less_current_liabilities", "exceptionalCr": 1845.9, "period": "FY26", "pbtWithoutCr": 519.58}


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
    assert oneoff.pe_entry(IDEA_Q, IDEA_PE, None) == unproven and oneoff.line(unproven) == oneoff.UNPROVEN_LINE   # no amounts
    assert oneoff.pe_entry(IDEA_Q, None, IDEA_MCAP) is None                             # no P/E shown


def test_vodafone_idea_roce_of_38_percent_is_unproven():
    # FY26 stored: exceptional Rs 58,607 Cr, profit before tax Rs 34,548 Cr, finance costs Rs 21,495 Cr; negative equity; the page's 38.47%
    # is the provider's own, which neither FinLit basis gives (EBIT 56,043 / 1,51,949 = 36.9%)
    pl, bs = y(58607.0, 34548.0, 21495.0, -35758.0, 149455.0, assets=191638.0, cl=39689.0)
    assert oneoff.roce_entry(pl, bs, 38.47) == {"kind": "gain", "level": "unproven"}


def test_roce_gain_on_finlits_own_basis_and_a_lender_without_roce():
    pl, bs = y(300.0, 400.0, 100.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)          # EBIT 500 on 2,000 capital: 25%
    e = oneoff.roce_entry(pl, bs, 25.0)
    assert e == {"kind": "gain", "level": "most", "basis": "assets_less_current_liabilities", "exceptionalCr": 300.0, "period": "FY26", "pbtWithoutCr": 100.0}
    got = oneoff.one_off(pl, IDEA_Q, bs, {"pe": {"value": IDEA_PE}}, IDEA_MCAP)        # a lender: no ROCE shown, so only the P/E line
    assert got["roce"] is None and got["pe"]["kind"] == "gain"


def test_a_plan_that_cannot_see_a_ratio_does_not_get_its_line():
    # the group's first two ratios carry figures, as in a real report (#2830: a group never lists a ratio without one), so ROCE is the third
    data = {"latest": {"pe": {"value": 3.15}, "asset_turnover": {"value": 0.6}, "inventory_days": {"value": 40.0}, "roce": {"value": 38.0}},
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
    assert set(s["ratios"]["oneOff"]) == {"pe", "roce", "peLeftOut", "ratios", "items"}
    one = s["ratios"]["oneOff"]
    assert (one["pe"], one["roce"], one["peLeftOut"]) == (None, None, None)
    # the recorded Reliance years: a one-off gain of Rs 4,304 Cr in FY21, the year its 5-year profit growth is compared with
    assert one["ratios"]["profit_cagr_5y"]["line"] == "The year it's compared with (FY21) held a one-off gain of ₹4,304 crore."
    assert one["ratios"]["roe"] is None and one["ratios"]["profit_cagr_3y"] is None       # the recorded Reliance quarters carry no one-off at 15% of its profit
    assert "pe" in s["ratios"]["latest"]                               # nothing renamed, no figure changed
    assert [i["keys"] for i in one["items"]] == [[k for k, v in one["ratios"].items() if v and v.get("line")]]   # the list: the growth item alone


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


# Kotak Mahindra Bank's shape (FY25): its exceptional gain of Rs 3,803.40 Cr comes under the provider's bank field exceptionalItems, which the
# statements don't read (task #941), while exceptionalItemsBeforeTax is 0; so our table holds no exceptional row at all
KQ = ["Sep 2024", "Dec 2024", "Mar 2025", "Jun 2025"]
KQ_ENDS = ["2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30"]
KOTAK_Q = {"periods": KQ, "periodEnds": KQ_ENDS, "rows": {"profit_before_tax": [5000.0, 4300.0, 4400.0, 4200.0], "net_profit": [3800.0, 3300.0, 3400.0, 3200.0]}}


def _kraw(ex_at=None, ex=0, before=0, send_ex=True):
    rows = []
    for i, end in enumerate(KQ_ENDS):
        r = {"period_end": end.replace("-", ""), "exceptionalItemsBeforeTax": before}
        if send_ex:
            r["exceptionalItems"] = ex if i == ex_at else 0
        rows.append(r)
    return rows


def test_a_bank_gain_under_the_other_field_is_unknown_never_checked_nothing():
    latest, mcap = {"pe": {"value": 20.0}}, 20.0 * 13700.0
    got = oneoff.one_off(None, KOTAK_Q, None, latest, mcap, None, _kraw(ex_at=0, ex=3803.40 * 1e7))
    assert got["pe"] == {"level": "unknown"}
    assert oneoff.one_off(None, KOTAK_Q, None, latest, mcap, None, _kraw())["pe"] is None                    # both fields 0: nil, checked
    assert oneoff.one_off(None, KOTAK_Q, None, latest, mcap, None, _kraw(send_ex=False))["pe"] is None       # the second field not sent
    null_ex = [{**r, "exceptionalItems": None} for r in _kraw()]
    assert oneoff.one_off(None, KOTAK_Q, None, latest, mcap, None, null_ex)["pe"] == {"level": "unknown"}    # sent as null: can't tell


def test_a_table_row_that_does_not_hold_the_banks_figure_is_unknown():
    latest, mcap = {"pe": {"value": 20.0}}, 20.0 * 13700.0
    held = {**KOTAK_Q, "rows": {**KOTAK_Q["rows"], "exceptional_items": [100.0, 0.0, 0.0, 0.0]}}
    assert oneoff.one_off(None, held, None, latest, mcap, None, _kraw(ex_at=0, ex=3803.40 * 1e7))["pe"] == {"level": "unknown"}
    same = {**KOTAK_Q, "rows": {**KOTAK_Q["rows"], "exceptional_items": [3803.40, 0.0, 0.0, 0.0]}}
    e = oneoff.one_off(None, same, None, latest, mcap, None, _kraw(ex_at=0, ex=3803.40 * 1e7, before=0))["pe"]
    assert e["kind"] == "gain" and e["level"] == "some" and e["exceptionalCr"] == 3803.4                     # the row holds it: tested


def test_amounts_under_a_crore_are_written_in_lakh():
    e = {"kind": "gain", "level": "some", "exceptionalCr": 0.09, "period": "the four quarters to Sep 2026", "pbtWithoutCr": 0.5}
    assert oneoff.line(e) == ("One-off items are inside this figure: a gain of ₹9 lakh in the four quarters to Sep 2026. "
                              "Without it, profit before tax would have been ₹50 lakh.")
    assert oneoff.line({**e, "exceptionalCr": 0.3, "pbtWithoutCr": -0.125}).endswith("a loss of ₹12.5 lakh.")


def test_the_page_line_rides_with_some_and_most_and_unproven_says_why_it_is_not_rated():
    got = oneoff.with_lines({"pe": oneoff.pe_entry(IDEA_Q, IDEA_PE, IDEA_MCAP), "roce": {"kind": "gain", "level": "unproven"}})
    assert got["pe"]["line"] == oneoff.line(oneoff.pe_entry(IDEA_Q, IDEA_PE, IDEA_MCAP)) and got["pe"]["level"] == "most"
    assert got["roce"] == {"kind": "gain", "level": "unproven", "line": oneoff.UNPROVEN_LINE}   # no amounts; the line says why it isn't rated
    assert oneoff.with_lines({"pe": None, "roce": {"level": "unknown"}}) == {"pe": None, "roce": {"level": "unknown"}}


# Discontinued operations (coordinator, 27 Dec 2026): the page's own 15% rule now runs on the four quarters alone
DBOL_Q = {"periods": Q4, "rows": {"exceptional_items": [0.0, 0.0, 0.0, 0.0], "profit_before_tax": [22.0, 60.0, 0.0, 38.0],
                                  "net_profit": [16.9, 46.27, 36.79, 29.13], "discontinued_profit": [0.0, 0.0, 50.54, 0.0]}}   # DBOL's stored quarters
NO_YEARS = {"periods": ["FY26"], "rows": {"net_profit": [130.0]}}                     # no annual discontinued line: the old gate never ran


def _view(pe):
    return {"history": {"periods": ["FY26"], "rows": {}}, "latest": {"pe": {"value": pe}}, "notes": []}


def test_a_discontinued_profit_in_the_quarters_only_now_leaves_the_p_e():
    from finlit import snapshot
    mcap = round(9.86 * 129.09, 2)
    view = _view(9.86)
    snapshot._adjust_for_discontinued(view, NO_YEARS, DBOL_Q, {}, mcap)
    assert view["latest"]["pe"]["value"] == round(mcap / (129.09 - 50.54), 2)                  # 16.2: continuing profit only
    assert view["latest"]["pe"]["note"] == ("FinLit used profit from continuing operations only: profit from a business it has sold or closed "
                                            "(₹50.54 crore in the four quarters to Sep 2026) is left out.")
    one = oneoff.with_lines(oneoff.one_off(None, DBOL_Q, None, view["latest"], mcap))
    assert one["pe"] is None and one["peLeftOut"] == {"kind": "profit", "amountCr": 50.54, "period": "the four quarters to Sep 2026",
                                                       "line": "Profit from a business it has sold or closed (₹50.54 crore in the four quarters to Sep 2026) is left out of this figure."}


def test_a_continuing_loss_removes_the_p_e_with_its_reason_and_a_discontinued_loss_is_worded_as_a_loss():
    from finlit import snapshot
    lossy = {**DBOL_Q, "rows": {**DBOL_Q["rows"], "discontinued_profit": [0.0, 0.0, 140.0, 0.0]}}
    view = _view(9.86)
    snapshot._adjust_for_discontinued(view, NO_YEARS, lossy, {}, 1272.83)
    assert "pe" not in view["latest"] and view["notes"][-1] == ("No P/E: without profit from a business it has sold or closed (₹140 crore in the four quarters to Sep 2026), the last four quarters' profit is a loss of ₹10.91 crore.")
    loss_q = {**DBOL_Q, "rows": {**DBOL_Q["rows"], "discontinued_profit": [0.0, 0.0, -40.0, 0.0]}}
    mcap = round(10.0 * 129.09, 2)
    view = _view(10.0)
    snapshot._adjust_for_discontinued(view, NO_YEARS, loss_q, {}, mcap)
    assert view["latest"]["pe"]["value"] == round(mcap / 169.09, 2)
    assert oneoff.left_out_line(oneoff.left_out(loss_q, view["latest"]["pe"]["value"], mcap)).startswith("A loss from a business it has sold or closed (₹40 crore")


def test_an_annual_line_with_quarters_under_15_percent_changes_nothing():
    from finlit import snapshot
    from finlit.normalize import statements
    years = statements.with_continuing({"periods": ["FY26"], "rows": {"net_profit": [100.0], "discontinued_profit": [40.0]}})   # material in the year
    small = {**DBOL_Q, "rows": {**DBOL_Q["rows"], "discontinued_profit": [0.0, 0.0, 15.0, 0.0]}}                             # 11.6% of 129.09
    view = _view(9.86)
    snapshot._adjust_for_discontinued(view, years, small, {}, round(9.86 * 129.09, 2))
    assert view["latest"]["pe"] == {"value": 9.86}
    assert oneoff.one_off(None, small, None, view["latest"], round(9.86 * 129.09, 2))["peLeftOut"] is None


def test_the_exceptional_line_names_its_basis_and_both_lines_go_together():
    # one-off gain inside, discontinued profit left out: the P/E on the continuing basis; profit before tax is the continuing operations' already
    q = {"periods": Q4, "rows": {"exceptional_items": [0.0, 30.0, 0.0, 0.0], "profit_before_tax": [20.0, 50.0, 20.0, 20.0],
                                 "net_profit": [15.0, 40.0, 15.0, 15.0], "discontinued_profit": [0.0, 0.0, 0.0, 40.0]}}
    mcap = 10.0 * (85.0 - 40.0)
    one = oneoff.with_lines(oneoff.one_off(None, q, None, {"pe": {"value": 10.0}}, mcap))
    assert one["pe"]["basis"] == "continuing" and one["pe"]["level"] == "some" and one["pe"]["pbtWithoutCr"] == 80.0
    assert one["peLeftOut"]["line"].startswith("Profit from a business it has sold or closed (₹40 crore") and "inside" not in one["peLeftOut"]["line"]


def test_the_left_out_line_goes_with_the_p_e_under_a_plan():
    data = {"latest": {"pe": {"value": 16.2}}, "groups": [], "history": {"rows": {}}, "valuationHistory": {"rows": {}, "periods": []},
            "oneOff": {"pe": None, "roce": None, "peLeftOut": {"kind": "profit", "amountCr": 50.54, "period": "x"}}}
    assert redact_section("ratios", data, "free")["oneOff"]["peLeftOut"]["amountCr"] == 50.54
    data["latest"] = {}
    data["oneOff"]["peLeftOut"] = {"kind": "profit", "amountCr": 50.54, "period": "x"}
    assert redact_section("ratios", data, "free")["oneOff"]["peLeftOut"] is None


# ------------------------------------------------------------------ the other profit ratios: each on its own base and period
def _latest(**kw):
    return {k: {"value": v[0], "period": v[1]} for k, v in kw.items()}


def test_roe_and_margins_on_the_four_quarters_take_the_level_of_their_own_base():
    # Vodafone Idea's quarters: a gain of Rs 59,718 Cr inside a profit before tax of Rs 36,978 Cr; EBIT adds finance costs
    q = {**IDEA_Q, "rows": {**IDEA_Q["rows"], "finance_costs": [6000.0, 6000.0, 6000.0, 6000.0]}}
    got = oneoff.with_lines({"ratios": oneoff.ratio_entries(None, q, _latest(roe=(25.0, "TTM"), pretax_margin=(80.0, "TTM"), ebit_margin=(90.0, "TTM")))})["ratios"]
    assert got["roe"]["level"] == "most" and got["roe"]["base"] == "net_profit" and got["pretax_margin"]["level"] == "most"
    assert got["roe"]["line"] == ("One-off items are inside this figure: a gain of ₹59,718 crore in the four quarters to Sep 2026. "
                                  "Without it, profit before tax would have been a loss of ₹22,740 crore.")
    assert got["ebit_margin"]["base"] == "ebit" and got["ebit_margin"]["pbtWithoutCr"] == -22740.0 + 24000.0                      # own base: EBIT
    assert "profit before interest and tax would have been ₹1,260 crore" in got["ebit_margin"]["line"]


def test_a_ratio_of_a_year_reads_that_year_and_some_against_most_follows_its_own_share():
    pl = {"periods": ["FY25", "FY26"], "rows": {"exceptional_items": [0.0, 20.0], "profit_before_tax": [80.0, 100.0], "finance_costs": [0.0, 100.0]}}
    got = oneoff.ratio_entries(pl, None, _latest(npm=(10.0, "FY26"), interest_coverage=(2.0, "FY26")))
    assert got["npm"]["level"] == "some" and got["npm"]["period"] == "FY26"                      # 20 of PBT 100
    assert got["interest_coverage"] is None                                                       # 20 of EBIT 200: under 15%, nothing


def test_growth_says_which_end_holds_the_one_off():
    pl = {"periods": ["FY21", "FY22", "FY23", "FY24", "FY25", "FY26"],
          "rows": {"exceptional_items": [40.0, 0.0, 0.0, 0.0, 0.0, -60.0], "profit_before_tax": [100.0, 90.0, 95.0, 100.0, 110.0, 100.0]}}
    got = oneoff.with_lines({"ratios": oneoff.ratio_entries(pl, None, _latest(profit_cagr_5y=(1.0, "5Y"), profit_growth_latest=(-9.0, "FY26")))})["ratios"]
    assert got["profit_cagr_5y"]["level"] == "some" and set(got["profit_cagr_5y"]["growth"]) == {"start", "end"}
    assert got["profit_cagr_5y"]["line"] == ("The latest year of this growth figure (FY26) held a one-off charge of ₹60 crore. "
                                             "The year it's compared with (FY21) held a one-off gain of ₹40 crore.")
    assert set(got["profit_growth_latest"]["growth"]) == {"end"}


def test_missing_rows_are_unknown_and_a_plan_that_cannot_see_a_ratio_does_not_get_its_entry():
    got = oneoff.ratio_entries({"periods": ["FY26"], "rows": {"profit_before_tax": [10.0]}}, None, _latest(npm=(5.0, "FY26"), roe=(3.0, "TTM")))
    assert got == {"npm": {"level": "unknown"}, "roe": {"level": "unknown"}}
    data = {"latest": {"pe": {"value": 3.15}, "roe": {"value": 25.0}}, "groups": [], "history": {"rows": {}}, "valuationHistory": {"rows": {}, "periods": []},
            "oneOff": {"pe": None, "roce": None, "ratios": {"roe": {"level": "most"}, "pretax_margin": {"level": "most"}}}}
    out = redact_section("ratios", data, "free")
    assert out["oneOff"]["ratios"] == {k: v for k, v in {"roe": {"level": "most"}}.items() if k in out["latest"]}


def test_ev_ebitda_carries_the_one_off_on_its_ebitda():
    # Vodafone Idea's shape: the EBITDA behind EV/EBITDA holds the gain (implied 80,418 Cr = PBT + finance costs + depreciation with it)
    q = {**IDEA_Q, "rows": {**IDEA_Q["rows"], "finance_costs": [6000.0] * 4, "depreciation": [5832.0] * 4}}
    got = oneoff.with_lines({"ratios": oneoff.ratio_entries(None, q, _latest(ev_ebitda=(3.29, "TTM")))})["ratios"]["ev_ebitda"]
    assert got["base"] == "ebitda" and got["level"] == "most" and got["pbtWithoutCr"] == round(36978.0 + 24000.0 + 23328.0 - 59718.0, 2)
    assert "Without it, EBITDA would have been ₹24,588 crore." in got["line"]


# Coordinator, 27 Dec 2026 (#2828 point 2): a figure the base needs (finance costs for EBIT, depreciation for EBITDA) that is blank makes the base
# unknown, never 0, since a base too small makes a one-off look bigger; zero stays zero, also where the statements dropped a row the provider sent as 0
Q4_ENDS = ["2025-12-31", "2026-03-31", "2026-06-30", "2026-09-30"]


def test_a_blank_finance_cost_or_depreciation_makes_its_base_unknown_never_zero():
    blank_q = {**IDEA_Q, "rows": {**IDEA_Q["rows"], "finance_costs": [6000.0, None, 6000.0, 6000.0], "depreciation": [5832.0] * 4}}
    got = oneoff.ratio_entries(None, blank_q, _latest(roe=(25.0, "TTM"), ebit_margin=(90.0, "TTM"), ev_ebitda=(3.29, "TTM")))
    assert got["ebit_margin"] == {"level": "unknown"} and got["ev_ebitda"] == {"level": "unknown"}
    assert got["roe"]["level"] == "most"                                                     # net profit needs neither: unchanged
    no_dep = {**IDEA_Q, "rows": {**IDEA_Q["rows"], "finance_costs": [6000.0] * 4}}               # depreciation not held at all
    got = oneoff.ratio_entries(None, no_dep, _latest(ebit_margin=(90.0, "TTM"), ebitda_margin=(20.0, "TTM")))
    assert got["ebit_margin"]["level"] == "most" and got["ebitda_margin"] == {"level": "unknown"}
    pl = {"periods": ["FY25", "FY26"], "rows": {"exceptional_items": [0.0, 20.0], "profit_before_tax": [80.0, 100.0], "finance_costs": [0.0, None]}}
    got = oneoff.ratio_entries(pl, None, _latest(npm=(10.0, "FY26"), interest_coverage=(2.0, "FY26")))
    assert got["interest_coverage"] == {"level": "unknown"} and got["npm"]["level"] == "some"
    pl_ok = {**pl, "rows": {**pl["rows"], "finance_costs": [0.0, 0.0]}}                         # zero stays zero
    assert oneoff.ratio_entries(pl_ok, None, _latest(interest_coverage=(2.0, "FY26")))["interest_coverage"]["level"] == "some"


def test_a_finance_cost_row_dropped_as_all_zero_is_zero_only_where_the_provider_sent_zero():
    q4 = {**IDEA_Q, "periodEnds": Q4_ENDS}                                                     # no finance costs row: dropped, or not sent
    sent = [{"period_end": e, "financeCosts": 0, "exceptionalItemsBeforeTax": 1} for e in Q4_ENDS]
    got = oneoff.ratio_entries(None, q4, _latest(ebit_margin=(90.0, "TTM")), None, sent)
    assert got["ebit_margin"]["level"] == "most" and got["ebit_margin"]["pbtWithoutCr"] == -22740.0     # a company with no borrowings: EBIT = PBT
    unsent = [{"period_end": e, "exceptionalItemsBeforeTax": 1} for e in Q4_ENDS]
    assert oneoff.ratio_entries(None, q4, _latest(ebit_margin=(90.0, "TTM")), None, unsent)["ebit_margin"] == {"level": "unknown"}
    assert oneoff.ratio_entries(None, q4, _latest(ebit_margin=(90.0, "TTM")))["ebit_margin"] == {"level": "unknown"}   # no raw rows: can't tell


def test_the_roce_line_needs_finance_costs_too():
    pl, bs = y(300.0, 400.0, None, 2000.0, 500.0, assets=3000.0, cl=1000.0)
    assert oneoff.roce_entry(pl, bs, 20.0) == {"level": "unknown"}
    pl, bs = y(300.0, 400.0, 0.0, 2000.0, 500.0, assets=3000.0, cl=1000.0)
    assert oneoff.roce_entry(pl, bs, 20.0)["level"] == "most"                                 # 400 over 2,000: zero finance costs stay zero


# Coordinator, 27 Dec 2026 (#2828 point 4): one item per one-off and period under the meters, not one paragraph per ratio
def _idea_view():
    q = {**IDEA_Q, "rows": {**IDEA_Q["rows"], "finance_costs": [6000.0] * 4, "depreciation": [5832.0] * 4}}
    latest = {"pe": {"value": IDEA_PE, "period": "TTM", "label": "P/E"}, "roce": {"value": 38.47, "period": "FY26", "label": "ROCE"},
              "roa": {"value": 9.0, "period": "TTM", "label": "ROA"}, "net_margin": {"value": 30.0, "period": "TTM", "label": "Net margin"},
              "ebit_margin": {"value": 90.0, "period": "TTM", "label": "EBIT margin"}, "ev_ebitda": {"value": 3.29, "period": "TTM", "label": "EV/EBITDA"}}
    one = {"pe": oneoff.pe_entry(IDEA_Q, IDEA_PE, IDEA_MCAP), "roce": {"kind": "gain", "level": "unproven"},
           "ratios": oneoff.ratio_entries(None, q, {k: v for k, v in latest.items() if k not in ("pe", "roce")})}
    return oneoff.with_lines(one), latest


def test_the_list_under_the_meters_has_one_item_per_one_off_and_period():
    one, latest = _idea_view()
    items = oneoff.period_items(one, latest)
    assert items[0] == {"keys": ["pe", "roa", "net_margin", "ebit_margin", "ev_ebitda"], "label": None, "text": (
        "A one-off gain of ₹59,718 crore in the four quarters to Sep 2026 is inside: P/E, ROA, net margin, EBIT margin and EV/EBITDA. "
        "Without it: profit before tax would have been a loss of ₹22,740 crore, profit before interest and tax ₹1,260 crore, EBITDA ₹24,588 crore.")}
    assert items[1] == {"keys": ["roce"], "label": "ROCE", "text": oneoff.UNPROVEN_LINE}          # the unrated ROCE says why
    assert len(items) == 2


def test_a_one_off_in_one_ratio_keeps_its_own_line_and_a_plan_sees_only_its_ratios():
    one, latest = _idea_view()
    only_pe = {"pe": latest["pe"]}
    assert oneoff.period_items(one, only_pe) == [{"keys": ["pe"], "label": "P/E", "text": one["pe"]["line"]}]   # "this figure": one ratio only
    data = {"latest": dict(latest), "groups": [], "history": {"rows": {}}, "valuationHistory": {"rows": {}, "periods": []},
            "oneOff": {**one, "items": oneoff.period_items(one, latest)}}
    data["latest"] = {k: v for k, v in latest.items() if k in ("pe", "roce", "roa")}
    out = redact_section("ratios", json.loads(json.dumps(data)), "free")
    named = " ".join(i["text"] for i in out["oneOff"]["items"])
    assert all(k in out["latest"] for i in out["oneOff"]["items"] for k in i["keys"]) and "EBIT margin" not in named


def test_the_ratios_that_are_not_rated_share_one_item():
    # coordinator, 27 Dec 2026: one item for every unrated ratio, not the same sentence once each; every key keeps its anchor
    latest = {"roce": {"value": 38.47, "period": "FY26", "label": "ROCE"}, "roe": {"value": 25.0, "period": "TTM", "label": "ROE"},
              "net_margin": {"value": 30.0, "period": "TTM", "label": "Net margin"}}
    one = {"pe": None, "roce": {"kind": "gain", "level": "unproven", "line": oneoff.UNPROVEN_LINE},
           "ratios": {"roe": {"kind": "gain", "level": "unproven", "line": oneoff.UNPROVEN_LINE},
                      "net_margin": {"kind": "gain", "level": "unproven", "line": oneoff.UNPROVEN_LINE}}}
    assert oneoff.period_items(one, latest) == [{"keys": ["roce", "roe", "net_margin"], "label": "ROCE, ROE and net margin", "text": (
        "FinLit can't rebuild these figures from the statements it holds, and one-off items fell in their period, so they aren't rated.")}]
    assert oneoff.period_items(one, {"roce": latest["roce"]}) == [{"keys": ["roce"], "label": "ROCE", "text": oneoff.UNPROVEN_LINE}]
