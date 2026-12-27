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
         "holdings": [H("Bharti Airtel Limited", "INE397D01024", 4), H("HDFC Bank Limited", None, 6), H("Nifty 50 Index Futures", None, 3)]}
    b = {"code": 2, "name": "B Fund", "amc": "B", "category": "Large Cap", "assetSplit": {"equity": 100}, "series": None,
         "holdings": [H("Bharti Airtel Limited (Partly Paid)", "IN9397D01014", 1.5), H("HDFC Bank Limited", None, 5), H("Nifty 50 Index Futures", None, 2)]}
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
    assert ov == {"word": "Not known", "level": None, "top": None, "notLoaded": 1}
    assert out["overlap"] == [] and out["coverage"]["missing"] == [120152]
    known = [r["level"] for k, r in out["readings"].items() if k != "overlap"]
    avg = sum(known) / len(known)
    want = "Widely spread" if avg >= 1.5 else "Spread" if avg >= 1.0 else "Partly spread" if avg >= 0.5 else "Concentrated"
    assert out["overall"] == want                                                     # the five known readings only


def test_with_one_fund_not_loaded_only_known_pairs_count_and_the_fund_is_named():
    a, b = _f(1, [_h("INE040A01034", 10.0), _h("INE009A01021", 8.0)]), _f(2, [_h("INE040A01034", 20.0)])
    out = spread([a, b, _f(120152, None)], lambda *_: None)
    assert [(o["a"], o["b"], o["pct"]) for o in out["overlap"]] == [(1, 2, 10.0)]   # never a pair with the fund not loaded, never a 0 for it
    ov = out["readings"]["overlap"]
    assert ov["word"] == "Low" and ov["top"]["pct"] == 10.0 and ov["notLoaded"] == 1 and ov["level"] == 2
