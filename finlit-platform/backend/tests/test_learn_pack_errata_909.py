"""Base-page figures corrected through data/pack_errata.json after the cross-report check of 27 Dec 2026 (task #909): each settled from the
company's own filing or FinLit's stored results, and each pinned here in the committed pack.

- L&T: the construction pages said 60% of its Jul-Sep 2026 orders came from abroad. Its Outcome of Board Meeting of 27 Oct 2026 (FinLit filing
  e773240b016d5d62, page 4) gives Rs 92,375 crore of Rs 147,665 crore, 63%; 60% is the half-year's share (Rs 153,077 of Rs 255,678 crore).
- Race Eco Chain and Landmark Cars: their Jul-Sep 2026 rows held the Apr-Jun 2026 quarter (Rs 191 Cr and Rs 1,302 Cr). Jul-Sep 2026 is Rs 175 Cr
  (FinLit's stored 174.5 against 148.4) and Rs 1,452 Cr (Landmark's results of 12 Nov 2026, consolidated: 14,516.08 against 12,109.17 Rs mn).
  The group figures built on the rows are recomputed."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import learn_pack_errata as errata  # noqa: E402

from finlit.learn import content  # noqa: E402

LT_DOCS = ("A-B-construction--construction--civil-construction", "A-I-construction--construction", "A-S-construction")
RACE_DOCS = ("A-I-utilities--other-utilities", "A-S-utilities")
LANDMARK_DOC = "A-I-automobile-and-auto-components--automobiles"


def _text(doc: str, view: str) -> str:
    line = next(ln for ln in errata.read_lines() if ln.startswith(f"{doc}|{view}\t"))
    return json.dumps(json.loads(line.split("\t", 1)[1]), ensure_ascii=False).replace('\\"', '"')


def test_the_filings_give_the_corrected_figures():
    assert round(92375 / 147665 * 100) == 63 and round(153077 / 255678 * 100) == 60          # L&T: quarter, half-year
    assert round((14516.08 / 12109.17 - 1) * 100, 1) == 19.9 and round(14516.08 / 10) == 1452  # Landmark, Rs mn
    assert round((250.23 + 217.59 + 394.15 - 30.44) / 14516.08 * 100, 1) == 5.7               # Landmark's operating margin
    assert round((191.51 + 197.54 + 363.38 - 32.38) / 13023.58 * 100, 1) == 5.5               # the same method gives the old row's Apr-Jun figure
    assert round((184.88 / 15.02 - 1) * 100, 1) == 1130.9
    assert round((174.5 / 148.4 - 1) * 100, 1) == 17.6  # Race: FinLit's stored Jul-Sep 2026 against Jul-Sep 2025 (its profit change, -74.6%, is the store's net_profit_yoy_pct)


def test_lt_pages_give_the_quarters_63_percent():
    for doc in LT_DOCS:
        for view in ("quick", "full"):
            t = _text(doc, view)
            assert "60% international" not in t and "60% of its record" not in t, (doc, view)
            assert "63% of its record ₹1.48 lakh Cr of orders." in t, (doc, view)
        assert "L&T's record orders were 63% international" in _text(doc, "quick")


def test_race_eco_chains_row_is_jul_sep_and_the_group_figures_follow():
    for doc in RACE_DOCS:
        q, f = _text(doc, "quick"), _text(doc, "full")
        for t in (q, f):
            assert "₹191 Cr" not in t and "+214.3%" not in t and "+25.1%" not in t and "+8.0%" not in t, doc
        assert "revenue rose 24.9% and net profit rose 6.7%. Profit grew at 3 of 11; the median company's sales grew 17.6%." in q
        assert '₹175 Cr</td><td class="kd-r"><span class="kd-up">+17.6%</span>' in q and "₹4,436 Cr combined" in q
        assert 'revenue ₹175 Cr (<span class="kd-up">+17.6%</span>), operating profit ₹3 Cr' in f and "<b>3 of 11</b>" in f


def test_landmark_cars_row_is_jul_sep_and_the_group_totals_follow():
    q, f = _text(LANDMARK_DOC, "quick"), _text(LANDMARK_DOC, "full")
    for t in (q, f):
        assert "₹1,302 Cr" not in t and "+22.7%" not in t and "+110.6%" not in t and "2,08,285" not in t and "16,682" not in t
    assert '₹1,452 Cr</td><td class="kd-r"><span class="kd-up">+19.9%</span></td><td class="kd-r">–</td><td class="kd-r">5.7%' in q
    assert "₹2,08,434 Cr combined" in q and "₹16,686 Cr combined" in q and "sales grew 23.7%." in q
    assert "revenue moved +7.8% and operating profit +6.9%." in f and 'revenue ₹1,452 Cr (<span class="kd-up">+19.9%</span>), operating profit ₹83 Cr' in f


def test_the_old_lt_change_lines_are_retired_and_the_feed_says_63():
    for doc, key in (("A-B-construction--construction--civil-construction", "1565345344c34c6029a4"),
                     ("A-I-construction--construction", "b89e3d0604466a7201dc"), ("A-S-construction", "b95f055e2ac4b201c80e")):
        assert (doc, key) in content.RETIRED_LINES
    rows = [r for r in content.all_changes() if r["doc_id"] in LT_DOCS and "/stocks/LT" in r["text_html"]]
    assert len(rows) == 3 and all("63% international" in r["text_html"] for r in rows)
    assert not any("60% international" in r["text_html"] for r in content.all_changes())
