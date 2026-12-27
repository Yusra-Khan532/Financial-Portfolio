"""Report 235, Railway Wagons (A3-auto's line, taken over by A3-odd-2 on 27 Dec 2026): FinLit's stored results now hold all three companies'
five quarters (Titagarh Rail Systems, Jupiter Wagons, Oriental Rail Infrastructure), so the quarter's sums, the P/Es and the statements tables
cover three companies, not one. The fact file was rebuilt with the report's own prices (--prices-from) and the 24 Dec ownership refresh kept."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = "A-B-capital-goods--industrial-manufacturing--railway-wagons"


def _facts():
    return json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{DOC}.json").read_text(encoding="utf-8"))


def _text():
    j = json.loads((ROOT / "backend" / "finlit" / "learn" / "data" / "deep" / f"{DOC}.json").read_text(encoding="utf-8"))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", (s.get("lead") or "") + " " + (s.get("body_html") or ""))) for s in j["sections"])


def test_the_quarter_sums_cover_the_three_companies():
    q = _facts()["aggregate"]["quarter_sums"]
    assert q["companies"] == 3 and q["revenue_text"][-1] == "1,737" and q["net_profit_text"][-1] == "126"
    assert q["revenue_yoy_pct"] == 1.1 and q["net_profit_yoy_pct"] == 34.0
    t = " ".join(_text().split())
    assert "Revenue of the 3 companies with five quarters of results rose 1.1% on a year earlier to ₹1,737 Cr in Jul–Sep 2026." in t
    assert "1 company with five quarters" not in t and "the one company" not in t and "does not yet store" not in t


def test_every_company_has_its_own_pe_and_the_ownership_of_24_dec_stays():
    f = _facts()
    pe = {c["symbol"]: round(c["pe_ttm"], 1) for c in f["companies"]}
    assert pe == {"TITAGARH": 43.5, "JWL": 51.1, "ORIRAIL": 14.4} and f["aggregate"]["median_pe_ttm"] == 43.5
    assert f["refreshed"]["ownership"] == "2026-12-24T07:58:12+00:00"
    t = re.sub(r"\s+×", "×", " ".join(_text().split()))   # a live figure's span leaves a space before ×
    assert "Titagarh Rail Systems traded at 43.5×, Jupiter Wagons at 51.1× and Oriental Rail Infrastructure at 14.4×" in t


def test_one_source_for_all_three_and_no_internal_names():
    """Coordinator, 27 Dec 2026: all three companies' quarters are held, so no sentence says only one is; 'the team's pack' means nothing to a
    reader (the analyst page of 11 Dec 2026 is named as FinLit's sub-industry page); Jupiter Wagons' profit stands as FinLit's figure, unchecked against a filing FinLit cannot read."""
    t = " ".join(_text().split())
    assert "Only Oriental Rail" not in t and "as reported in their filings" not in t
    assert "pack" not in t.replace("packaging", "").replace("packed", "")
    assert "₹46.2 Cr" not in t      # a figure without a source FinLit can read does not stand (coordinator, 27 Dec)
    assert "Jupiter Wagons filed its results on 13 Nov 2026; FinLit hasn't been able to read that filing, so its ₹47.9 Cr isn't checked against it yet." in t
