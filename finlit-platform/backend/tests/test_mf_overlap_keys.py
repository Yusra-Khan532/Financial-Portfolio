"""27 Dec 2026 (the coordinator): one stock-matching rule for fund overlap on both pages. My mutual funds (spread.stock_key) and the compare page
(frontend/src/lib/fundOverlap.ts stockKey) are tested on the same cases, tests/fixtures/overlap_keys.json: by issuer, never by name, derivatives left out."""
import json
from pathlib import Path

import pytest

from finlit.mfportfolio.spread import spread, stock_key

FX = json.loads((Path(__file__).parent / "fixtures" / "overlap_keys.json").read_text())


@pytest.mark.parametrize("case", FX["cases"], ids=[c["why"] for c in FX["cases"]])
def test_the_shared_rule(case):
    assert stock_key(case["h"], FX["fund"]) == case["key"]


def test_bharti_airtel_fully_and_partly_paid_overlap_as_one_stock_and_a_name_alone_never_matches():
    def H(name, isin, pct, cls="equity"):
        return {"name": name, "isin": isin, "pct": pct, "assetClass": cls, "stockSymbol": None, "industry": None}
    a = {"code": 1, "name": "A Fund", "amc": "A", "category": "Flexi Cap", "assetSplit": {"equity": 100}, "series": None,
         "holdings": [H("Bharti Airtel Limited", "INE397D01024", 4), H("Infosys Limited", "INE009A01021", 50), H("HDFC Bank Limited", None, 2),
                      H("Nifty 50 Index Futures", None, 3)]}     # 2 of 56 share points without an ISIN: under 5%, so the fund stays in
    b = {"code": 2, "name": "B Fund", "amc": "B", "category": "Large Cap", "assetSplit": {"equity": 100}, "series": None,
         "holdings": [H("Bharti Airtel Limited (Partly Paid)", "IN9397D01014", 1.5), H("Tata Consultancy Services Limited", "INE467B01029", 40),
                      H("HDFC Bank Limited", None, 1.5), H("Nifty 50 Index Futures", None, 2)]}
    out = spread([a, b], lambda isin, sym: None)
    assert len(out["overlap"]) == 1
    assert out["overlap"][0]["pct"] == pytest.approx(1.5) and out["overlap"][0]["n"] == 1   # min(4, 1.5) on Bharti Airtel only


# ---------------------------------------------------------------------------------------- a fund whose holdings are not loaded (27 Dec 2026)
def _f(code, holdings, category="Large Cap"):
    return {"code": code, "name": f"Fund {code}", "amc": f"House {code}", "category": category, "assetSplit": {"equity": 100} if holdings else None,
            "series": None, "holdings": holdings}


def _h(isin, pct):
    return {"name": isin, "isin": isin, "pct": pct, "assetClass": "equity", "stockSymbol": isin, "industry": "Banks"}


def test_one_known_fund_and_one_not_loaded_overlap_is_not_known_never_low_and_not_in_the_overall_word():
    """Kotak Large Cap 120152 had no November disclosure: with one other fund, no pair is known. The overlap used to read "Low" at the best level
    and count in the overall word; now it is "Not known", without a level, and the fund is counted as not loaded."""
    out = spread([_f(1, [_h("INE040A01034", 10.0), _h("INE009A01021", 8.0)]), _f(120152, None)], lambda *_: None)
    ov = out["readings"]["overlap"]
    assert ov == {"word": "Not known", "level": None, "top": None, "notLoaded": 1, "noIsin": [], "noIsinPct": {}}
    assert out["overlap"] == [] and out["coverage"]["missing"] == [120152]
    known = [r["level"] for k, r in out["readings"].items() if r["level"] is not None]
    assert "overlap" not in [k for k, r in out["readings"].items() if r["level"] is not None]
    avg = sum(known) / len(known)
    want = "Widely spread" if avg >= 1.5 else "Spread" if avg >= 1.0 else "Partly spread" if avg >= 0.5 else "Concentrated"
    assert out["overall"] == want                                                     # the known readings only


def test_with_one_fund_not_loaded_only_known_pairs_count_and_the_fund_is_named():
    a, b = _f(1, [_h("INE040A01034", 10.0), _h("INE009A01021", 8.0)]), _f(2, [_h("INE040A01034", 20.0)])
    out = spread([a, b, _f(120152, None)], lambda *_: None)
    assert [(o["a"], o["b"], o["pct"]) for o in out["overlap"]] == [(1, 2, 10.0)]   # never a pair with the fund not loaded, never a 0 for it
    ov = out["readings"]["overlap"]
    assert ov["word"] == "Low" and ov["top"]["pct"] == 10.0 and ov["notLoaded"] == 1 and ov["level"] == 2


def test_together_with_no_pair_of_funds_with_navs_is_not_known_never_move_on_their_own():
    """27 Dec 2026: one fund with a year of NAVs and one without, so no pair to compare. It read "Move on their own" at level 2; now "Not known"."""
    t = [f"2025-{m:02d}-{d:02d}" for m in range(1, 13) for d in (1, 8, 15, 22)]
    a = {**_f(1, [_h("INE040A01034", 10.0)]), "series": {"t": t, "v": [100 + i for i in range(len(t))]}}
    out = spread([a, _f(2, [_h("INE009A01021", 8.0)])], lambda *_: None)
    tg = out["readings"]["together"]
    assert tg["word"] == "Not known" and tg["level"] is None and tg["range"] is None


def test_underneath_with_no_stock_known_is_not_known_never_concentrated():
    """No fund's holdings are loaded: no stock is known. It read "Concentrated" at level 0; now "Not known", and the overlap too."""
    out = spread([_f(120152, None), _f(119775, None)], lambda *_: None)
    r = out["readings"]
    assert r["underneath"]["word"] == "Not known" and r["underneath"]["level"] is None and r["underneath"]["stocks"] == 0
    assert r["overlap"]["word"] == "Not known" and r["overlap"]["notLoaded"] == 2


def test_the_overall_word_counts_known_readings_only_and_is_not_known_when_none_is():
    from finlit.mfportfolio.spread import overall_word
    assert overall_word([None, None, None, None, None, None]) == "Not known"
    assert overall_word([2, None, None, 2, 1, None]) == "Widely spread"          # (2 + 2 + 1) / 3
    assert overall_word([0, 0, 1, None, None, None]) == "Concentrated"            # 1 / 3
    assert overall_word([2, 2, 2, 2, 1, 1]) == "Widely spread"


def test_a_fund_whose_share_lines_have_no_isin_is_left_out_of_every_overlap_figure_and_named():
    """HDFC's factsheet gives no ISINs. Such a fund is never paired as a 0% overlap: it is left out of the pairs and named (coverage.noIsin)."""
    def noisin(name, pct):
        return {"name": name, "isin": None, "pct": pct, "assetClass": "equity", "stockSymbol": None, "industry": "Banks"}
    a, b = _f(1, [_h("INE040A01034", 10.0), _h("INE009A01021", 8.0)]), _f(2, [_h("INE040A01034", 20.0)])
    hd = _f(118955, [noisin("HDFC Bank Limited", 9.0), noisin("Infosys Limited", 7.0)])
    out = spread([a, b, hd], lambda *_: None)
    assert [(o["a"], o["b"]) for o in out["overlap"]] == [(1, 2)]                    # no pair with the fund without ISINs, so no false 0%
    assert out["coverage"]["noIsin"] == [118955] and out["readings"]["overlap"]["noIsin"] == [118955]
    alone = spread([a, hd], lambda *_: None)["readings"]["overlap"]
    assert alone["word"] == "Not known" and alone["level"] is None and alone["noIsin"] == [118955]


def test_asset_mix_counts_only_funds_whose_split_is_loaded_and_is_not_known_with_none():
    """A fund whose split is not loaded used to count as all shares ("Mostly equity" with no data). Now it is left out and counted."""
    eq = {**_f(1, [_h("INE040A01034", 10.0)]), "assetSplit": {"equity": 40, "debt": 60}}
    no_split = {**_f(2, [_h("INE009A01021", 8.0)]), "assetSplit": None}
    r = spread([eq, no_split], lambda *_: None)["readings"]["assets"]
    assert r["equityShare"] == 0.4 and r["word"] == "Balanced" and r["notLoaded"] == 1   # 40% of the fund whose split is known, not 70%
    none = spread([no_split, {**_f(3, None), "assetSplit": None}], lambda *_: None)["readings"]["assets"]
    assert none == {"word": "Not known", "level": None, "equityShare": None, "notLoaded": 2}


@pytest.mark.parametrize("case", FX["weights"], ids=[c["why"][:40] for c in FX["weights"]])
def test_the_no_isin_weight_rule_shared_with_the_compare_page(case):
    """By weight: share lines without a usable ISIN above 5% of the share part leave the fund out of the overlap, named with the weight."""
    from finlit.mfportfolio.spread import NO_ISIN_MAX, no_isin_weight
    assert NO_ISIN_MAX == FX["noIsinMax"]
    w = no_isin_weight(case["h"] if "h" in case else case["holdings"], FX["fund"])
    assert w == pytest.approx(case["share"])
    hs = [{**h, "stockSymbol": None, "industry": None} for h in case["holdings"]]
    other = _f(2, [_h("INE040A01034", 30.0), _h("US02079K3059", 10.0)])
    out = spread([_f(FX["fund"], hs), other], lambda *_: None)
    assert (FX["fund"] in out["coverage"]["noIsin"]) is case["leftOut"]
    if case["leftOut"]:
        assert out["overlap"] == [] and out["coverage"]["noIsinPct"] == {str(FX["fund"]): round(case["share"] * 100)}
    else:
        assert len(out["overlap"]) == 1
