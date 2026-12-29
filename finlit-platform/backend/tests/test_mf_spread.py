"""The Diversification readings for a member's funds (mfportfolio/spread.py): a port of the design package's self-check."""
import math
from datetime import date, timedelta

from finlit.mfportfolio.spread import public_view, spread


def _days(n):
    return [(date(2025, 11, 3) + timedelta(days=i)).isoformat() for i in range(n)]


def _funds():
    t = _days(364)
    x = y = z = 100.0
    v1, v2, v3, v4 = [], [], [], []
    for i in range(len(t)):
        m = math.sin(i / 3) * 0.01
        x *= 1 + m
        y *= 1 + m * 0.9 + 0.001 * math.cos(i)
        z *= 1 + 0.0002
        v1.append(x); v2.append(y); v3.append(z); v4.append(100 * (1 + 0.004 * math.sin(i / 2 + 1)))

    # 27 Dec 2026 (the coordinator, one overlap matching rule): the stand-in stocks carry valid ISINs (INE000A01011 ... for A ...). The shared rule
    # matches shares by issuer and never by a value that is not an ISIN, so "A" as an ISIN would stay each fund's own; every assertion is unchanged
    def H(rows):
        return [{"isin": f"INE000{i}01011", "stockSymbol": i, "name": i, "pct": p, "industry": s, "assetClass": "equity"} for i, p, s in rows]
    return [
        {"code": 1, "name": "Alpha MNC Fund", "amc": "Alpha Mutual Fund", "category": "Sectoral / Thematic", "holdings": H([("A", 10, "Banks"), ("B", 5, "Auto"), ("C", 85, "IT - Software")]),
         "assetSplit": {"equity": 100}, "series": {"t": t, "v": v1}},
        {"code": 2, "name": "Beta MNC Fund", "amc": "Beta Mutual Fund", "category": "Sectoral / Thematic", "holdings": H([("A", 20, "Banks"), ("D", 80, "IT - Software")]),
         "assetSplit": {"equity": 100}, "series": {"t": t, "v": v2}},
        {"code": 3, "name": "Gamma Liquid Fund", "amc": "Alpha Mutual Fund", "category": "Liquid", "holdings": [], "assetSplit": {"debt": 100}, "series": {"t": t, "v": v3}},
        {"code": 4, "name": "Delta Flexi Cap Fund", "amc": "Delta Mutual Fund", "category": "Flexi Cap", "holdings": None, "assetSplit": None, "series": {"t": t, "v": v4}},
    ]


def test_readings_match_the_design_package_check():
    out = spread(_funds(), lambda isin, sym: {"A": "Large", "B": "Mid", "C": "Small", "D": "Small"}.get(sym))   # keyed by the stand-in symbol (27 Dec 2026, see H)
    assert out["basis"] == "equal"
    assert len(out["overlap"]) == 1 and abs(out["overlap"][0]["pct"] - 10) < 1e-9 and out["overlap"][0]["n"] == 1   # min(10, 20) on stock A
    assert out["readings"]["theme"]["theme"] == "MNC"
    assert out["together"]["codes"] == [1, 2, 4]                                                                     # the liquid fund is left out
    assert out["readings"]["together"]["range"][1] > 0.9
    it = next(s for s in out["industries"] if s["name"] == "IT - Software")   # NSE's industry, one spelling (taxonomy.holding_level, task #192)
    assert abs(it["share"] - (0.85 * 0.25 + 0.8 * 0.25) / out["knownShares"]) < 1e-9
    assert abs(out["mix"]["sharesUnknown"] - 0.25) < 1e-9 and abs(out["mix"]["debt"] - 0.25) < 1e-9
    assert out["coverage"]["missing"] == [3, 4]


def test_public_view_has_no_levels_or_rule():
    out = spread(_funds(), lambda *_: None)
    pub = public_view(out)
    assert all("level" not in r for r in pub["readings"].values())
    assert pub["overall"] in ("Widely spread", "Spread", "Partly spread", "Concentrated")
    assert "level" in out["readings"]["overlap"]          # the full result keeps them on the server


def test_weights_by_value_once_units_are_in():
    fs = _funds()
    for f, u in zip(fs, (10, 30, 10, 50)):
        f["units"], f["nav"] = u, 1.0
    out = spread(fs, lambda *_: None)
    assert out["basis"] == "value"
    assert abs(out["mix"]["debt"] - 0.1) < 1e-9


def test_single_fund_and_no_history_do_not_break():
    f = [{"code": 9, "name": "Solo Fund", "amc": "Solo", "category": "Large Cap", "holdings": None, "assetSplit": None, "series": None}]
    out = spread(f, lambda *_: None)
    assert out["together"]["codes"] == [] and out["readings"]["together"]["of"] == 0
    assert out["knownShares"] == 0 and out["size"]["Large"] == 0


def test_task_183_holdings_are_read_by_their_isin():
    """COMMON-RULES 9: a line filed as a share whose ISIN is the company's bond or paper (INE040A08…) counts as debt, never as the share; a share ISIN
    with no listed company behind it is counted as not matched; foreign ISINs stay shares (listed abroad)."""
    from finlit.mfportfolio.spread import by_isin
    lines = [{"isin": "INE040A01034", "stockSymbol": "HDFCBANK", "name": "HDFC Bank", "pct": 6.0, "assetClass": "equity"},
             {"isin": "INE040A08AB1", "stockSymbol": None, "name": "HDFC Bank NCD", "pct": 2.0, "assetClass": "equity"},
             {"isin": "INE999Z01011", "stockSymbol": None, "name": "Unlisted Co", "pct": 1.0, "assetClass": "equity"},
             {"isin": "US0378331005", "stockSymbol": None, "name": "Apple Inc", "pct": 1.5, "assetClass": "equity"}]
    out, unmatched = by_isin(lines)
    assert [h["assetClass"] for h in out] == ["equity", "debt", "equity", "equity"] and unmatched == 1
    fund = {"code": 9, "name": "Epsilon Banking Fund", "amc": "E", "category": "Sectoral / Thematic", "holdings": lines, "assetSplit": {"equity": 100}, "series": None}
    res = spread([fund], lambda isin, sym: "Large" if sym else None)
    stocks = {t["name"] for t in res["topStocks"]}
    assert "HDFC Bank NCD" not in stocks and "HDFC Bank" in stocks and res["coverage"]["notMatched"] == 1
    assert abs(res["knownShares"] - (6.0 + 1.0 + 1.5) / 100) < 1e-9                    # the bond's 2% is not counted as shares


def test_task_183_look_through_grid_adds_up_at_both_levels_and_lists_every_company():
    """Pack 02: the macro sector x size and sector x size grids carry every company per cell, biggest first, and add up to the list's share in shares."""
    def H(isin, sym, pct, macro, sector):
        return {"isin": isin, "stockSymbol": sym, "name": sym, "pct": pct, "assetClass": "equity", "macroSector": macro, "sector": sector, "industry": sector}
    a = {"code": 1, "name": "A Fund", "amc": "A", "category": "Flexi Cap", "assetSplit": {"equity": 60, "debt": 40}, "series": None,
         "holdings": [H("INE000A01011", "HDFCBANK", 30, "Financial Services", "Financial Services"), H("INE000B01011", "TCS", 20, "Information Technology", "Information Technology"),
                      H("INE000C01011", "SMALLCO", 10, "Financial Services", "Capital Markets"), {"isin": "INE000A08011", "name": "HDFC NCD", "pct": 40, "assetClass": "debt"}]}
    b = {"code": 2, "name": "B Fund", "amc": "B", "category": "Small Cap", "assetSplit": {"equity": 100}, "series": None,
         "holdings": [H("INE000C01011", "SMALLCO", 70, "Financial Services", "Capital Markets"), H("US0378331005", None, 30, None, None)]}
    sizes = {"INE000A01011": "Large", "INE000B01011": "Large", "INE000C01011": "Small"}
    out = spread([a, b], lambda isin, sym: sizes.get(isin))
    lt = out["lookThrough"]
    for lvl in ("macro", "sector"):
        assert abs(sum(c["w"] for c in lt[lvl].values()) - out["knownShares"]) < 1e-12        # the grid adds up to the list's share in shares, at both levels
    fs = lt["macro"]["Financial Services|Large"]
    assert fs["n"] == 1 and abs(fs["w"] - 0.15) < 1e-12                                            # 30% of fund A, which is half the list
    sm = lt["macro"]["Financial Services|Small"]
    assert sm["n"] == 1 and abs(sm["w"] - (0.05 + 0.35)) < 1e-12 and sm["stocks"][0]["symbol"] == "SMALLCO"   # one company, held by both funds
    assert "Listed abroad|Unsized" in lt["macro"] and lt["sector"]["Capital Markets|Small"]["n"] == 1 and out["sectorMacro"]["Capital Markets"] == "Financial Services"
    assert out["perFund"]["1"]["macro"] == {"Financial Services": 0.4, "Information Technology": 0.2} and out["perFund"]["2"]["size"] == {"Small": 0.7, "Unsized": 0.3}


# ------------------------------------------------------------------------------------------------------------------ task #493 (C3, C4)

def test_task_493_a_fund_with_no_units_is_left_out_of_every_reading_and_named():
    """C3 (seen live: "basis":"equal" with a followed fund in the list): a fund with no units is left out of the mix, the overlap, "moves like N of M" and
    the overall word, the funds with units count by value, and the answer says how many were left out and which."""
    fs = _funds()
    for f, u in zip(fs, (10, 30, 10, None)):          # Delta Flexi Cap is only followed (no units)
        f["units"], f["nav"] = u, 1.0
    out = spread(fs, lambda *_: None)
    assert out["basis"] == "value" and out["basisWhy"] is None
    assert out["leftOut"] == {"count": 1, "names": ["Delta Flexi Cap"], "codes": [4]}
    assert [f["code"] for f in out["_funds"]] == [1, 2, 3] and abs(sum(f["w"] for f in out["_funds"]) - 1) < 1e-12
    assert 4 not in out["together"]["codes"] and out["readings"]["together"]["of"] == 2             # "moves like N of 2", not of 3
    assert out["coverage"]["missing"] == [3] and out["coverage"]["funds"] == 3
    assert abs(out["mix"]["debt"] - 10 / 50) < 1e-9 and out["mix"]["sharesUnknown"] == 0           # by value over the three funds with units
    assert "_funds" not in public_view(out)


def test_task_493_equal_weights_only_when_no_fund_has_units_and_it_says_so():
    out = spread(_funds(), lambda *_: None)
    assert out["basis"] == "equal" and out["basisWhy"] == "No fund has units yet, so each fund counts the same."
    assert out["leftOut"]["count"] == 0 and out["coverage"]["funds"] == 4
    fs = _funds()                                       # units in two funds, one of them without a NAV: equal over those two, with the reason
    fs[0].update(units=10, nav=1.0)
    fs[1].update(units=5, nav=None)
    out = spread(fs, lambda *_: None)
    assert out["basis"] == "equal" and out["basisWhy"] == "Beta MNC has no NAV yet, so each fund with units counts the same."
    assert out["leftOut"]["count"] == 2 and [f["code"] for f in out["_funds"]] == [1, 2]


def _hdfc_flexi():
    """Three plans and options of HDFC Flexi Cap (one family: one portfolio) and one other fund, every one with units."""
    t = _days(364)
    v = [100 * (1 + 0.01 * math.sin(i / 3)) for i in range(len(t))]
    w = [100 * (1 + 0.004 * math.cos(i / 2)) for i in range(len(t))]
    hold = [{"isin": "INE040A01034", "stockSymbol": "HDFCBANK", "name": "HDFC Bank", "pct": 9.0, "industry": "Banks", "assetClass": "equity"},
            {"isin": "INE009A01021", "stockSymbol": "INFY", "name": "Infosys", "pct": 6.0, "industry": "IT - Software", "assetClass": "equity"}]
    fam = "hdfc|Equity Scheme - Flexi Cap Fund|hdfc flexi cap fund"
    base = {"amc": "HDFC Mutual Fund", "category": "Flexi Cap", "family": fam, "assetSplit": {"equity": 95, "cash": 5}, "series": {"t": t, "v": v}}
    return [
        {**base, "code": 101762, "name": "HDFC Flexi Cap Fund - Growth Plan", "plan": "Regular", "option": "Growth", "units": 10.0, "nav": 2000.0, "holdings": [dict(h) for h in hold]},
        {**base, "code": 118955, "name": "HDFC Flexi Cap Fund - Growth Option - Direct Plan", "plan": "Direct", "option": "Growth", "units": 20.0, "nav": 2200.0, "holdings": [dict(h) for h in hold]},
        {**base, "code": 118954, "name": "HDFC Flexi Cap Fund - IDCW Option - Direct Plan", "plan": "Direct", "option": "IDCW", "units": 5.0, "nav": 80.0, "holdings": [dict(h) for h in hold]},
        {"code": 120503, "name": "Axis Small Cap Fund - Direct Plan - Growth", "amc": "Axis Mutual Fund", "category": "Small Cap", "family": "axis|small", "plan": "Direct", "option": "Growth",
         "units": 100.0, "nav": 100.0, "assetSplit": {"equity": 100}, "series": {"t": t, "v": w},
         "holdings": [{"isin": "INE040A01034", "stockSymbol": "HDFCBANK", "name": "HDFC Bank", "pct": 2.0, "industry": "Banks", "assetClass": "equity"}]},
    ]


def test_task_493_plans_and_options_of_one_scheme_are_one_row_labelled_with_its_holdings():
    """C4 (seen live: three "HDFC Flexi Cap" rows and columns in "How your funds move together", reading 1.00 against each other): Regular Growth, Direct
    Growth and Direct IDCW of HDFC Flexi Cap are one row "HDFC Flexi Cap (3 holdings)", units and value added up, counted once in "moves like N of M"."""
    out = spread(_hdfc_flexi(), lambda *_: None)
    rows = out["_funds"]
    assert [r["label"] for r in rows] == ["HDFC Flexi Cap (3 holdings)", "Axis Small Cap"]
    hdfc = rows[0]
    assert hdfc["code"] == 118955 and sorted(hdfc["codes"]) == [101762, 118954, 118955] and hdfc["holdingCount"] == 3   # the largest plan stands for it
    assert hdfc["units"] == 35.0 and hdfc["value"] == 10 * 2000 + 20 * 2200 + 5 * 80
    assert abs(hdfc["w"] - 64400 / (64400 + 10000)) < 1e-12
    assert out["together"]["codes"] == [118955, 120503] and out["readings"]["together"]["of"] == 2    # one scheme counts once
    assert len(out["together"]["C"]) == 2 and len(out["overlap"]) == 1                                  # no plan set against its own scheme (1.00)
    assert out["coverage"]["funds"] == 2 and out["holdings"] == 4 and out["readings"]["houses"]["count"] == 1
    bank = next(s for s in out["topStocks"] if s["symbol"] == "HDFCBANK")
    assert sorted(bank["funds"]) == [118955, 120503]


def test_task_493_folios_of_one_scheme_add_up_and_a_followed_plan_is_named_apart():
    """The same scheme across folios counts once too; a followed plan of a held scheme is left out by its plan and option ("Direct · IDCW")."""
    fs = _hdfc_flexi()[:3]
    fs[0]["holdingCount"] = 2                           # Regular Growth in two folios
    fs[2]["units"] = None                               # Direct IDCW only followed
    out = spread(fs, lambda *_: None)
    assert [r["label"] for r in out["_funds"]] == ["HDFC Flexi Cap (3 holdings)"] and out["_funds"][0]["value"] == 10 * 2000 + 20 * 2200
    assert out["leftOut"] == {"count": 1, "names": ["HDFC Flexi Cap · Direct · IDCW"], "codes": [118954]}
