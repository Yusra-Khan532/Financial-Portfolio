"""Figures two reports gave differently for one company and period, settled from the companies' own filings (task #909, the cross-report check
of 27 Dec 2026). Where both were right on different bases, each place now names its basis; these tests keep it so.

- AIA Engineering: 25.4% is its Jul-Sep 2026 operating margin and 31.1% its trailing-year one (FinLit's data; its results of 3 Nov 2026 print
  revenue from operations of Rs 111,277.09 lakh and other income of Rs 7,169.91 lakh, no margin).
- Quess Corp and TeamLease: 1.9% and 1.2% are their Jul-Sep 2026 operating margins (TeamLease's release of 5 Nov 2026 prints "EBITDA Margin
  1.2%"), 2.0% and 1.5% their trailing-year ones.
- Redington: the Rs 43,002 Cr its results of 4 Nov 2026 call revenue is its total income (page 3: revenue from operations 42,946.91, other
  income 54.64, total income 43,001.55, Rs crore), not a figure FinLit's data cannot explain.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

DEEP = Path(__file__).resolve().parents[2] / "backend" / "finlit" / "learn" / "data" / "deep"


def _text(doc: str) -> str:
    j = json.loads((DEEP / f"{doc}.json").read_text())
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", " ".join((s.get("lead") or "") + " " + (s.get("body_html") or "")
                                                                  for s in j["sections"]))).split())


def test_aia_engineerings_two_margins_are_named():
    t = _text("A-B-capital-goods--industrial-products--castings-forgings")
    assert "operating margin (25.4% in Jul–Sep 2026, 31.1% over the trailing year)" in t
    assert not re.search(r"sits outside its operating margin of 31\.1%", t), "31.1% is the trailing-year margin, not the quarter's"


def test_quess_and_teamlease_trailing_margins_are_named():
    t = _text("A-M-services")
    assert "Quess Corp has an operating margin of 2.0% and Teamlease Services 1.5% over the trailing year" in t
    assert "(1.9% and 1.2% in Jul–Sep 2026)" in t


def test_redingtons_reported_revenue_is_named_as_total_income():
    t = _text("A-B-services--commercial-services-supplies--trading-distributors")
    assert "FinLit's data does not say why its figure differs" not in t
    assert "₹43,002 Cr, which is FinLit's total income (revenue plus ₹54.6 Cr of other income)" in t
