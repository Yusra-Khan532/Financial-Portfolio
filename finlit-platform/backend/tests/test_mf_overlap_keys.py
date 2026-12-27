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
