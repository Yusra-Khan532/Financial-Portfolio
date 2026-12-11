"""Task #616 (pack 07, The market; FINDINGS 53-54): the index history keeps the provider's open, high and low of each day beside the close, so the
dashboard draws index candles. A day whose open/high/low is missing or does not hold the close keeps the close only; closes are unchanged."""
import json
from pathlib import Path

from finlit import indices

FIX = Path(__file__).parent / "fixtures" / "finedge"


def test_each_day_keeps_open_high_low_with_the_close():
    out = indices.shape_levels({"rows": [
        {"quote_date": "2026-12-04", "close_price": 25698.9, "open_price": 25677.65, "high_price": 25802.65, "low_price": 25457.15},
        {"quote_date": "2026-12-03", "close_price": 25647.1},                                                                        # close only
        {"quote_date": "2026-12-02", "close_price": 25600.0, "open_price": 25610.0, "high_price": 25590.0, "low_price": 25500.0},   # high under the close
        {"quote_date": "2026-12-01", "close_price": 25550.0, "open_price": 0, "high_price": 25600.0, "low_price": 25500.0},         # no open
    ]}, 1)
    assert out["rows"] == [{"d": "2026-12-01", "c": 25550.0}, {"d": "2026-12-02", "c": 25600.0}, {"d": "2026-12-03", "c": 25647.1},
                           {"d": "2026-12-04", "c": 25698.9, "o": 25677.65, "h": 25802.65, "l": 25457.15}]
    assert out["from"] == "2026-12-01" and out["to"] == "2026-12-04"


def test_the_stored_provider_answer_gives_candles_for_nifty_50():
    f = next(FIX.rglob("index_price_nif50.json"))
    rows = indices.shape_levels(json.loads(f.read_text()), 5)["rows"]
    assert len(rows) > 1000
    full = [r for r in rows if {"o", "h", "l"} <= set(r)]
    assert len(full) / len(rows) > 0.95
    assert all(r["l"] <= min(r["o"], r["c"]) and r["h"] >= max(r["o"], r["c"]) for r in full)
