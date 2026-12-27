"""Figures two reports gave differently for one company and period, settled from the companies' own filings (task #909, the cross-report check
of 27 Dec 2026). Where both were right on different bases, each place now names its basis; these tests keep it so.

- AIA Engineering: 25.4% is its Jul-Sep 2026 operating margin and 31.1% its trailing-year one (FinLit's data; its results of 3 Nov 2026 print
  revenue from operations of Rs 111,277.09 lakh and other income of Rs 7,169.91 lakh, no margin).
- Quess Corp and TeamLease: 1.9% and 1.2% are their Jul-Sep 2026 operating margins (TeamLease's release of 5 Nov 2026 prints "EBITDA Margin
  1.2%"), 2.0% and 1.5% their trailing-year ones.
- Redington: the Rs 43,002 Cr its results of 4 Nov 2026 call revenue is its total income (page 3: revenue from operations 42,946.91, other
  income 54.64, total income 43,001.55, Rs crore), not a figure FinLit's data cannot explain.
- Varun Beverages: its Rs 6,607.6 Cr is revenue net of excise duty; FinLit's Rs 6,816 Cr is before it (results of 30 Oct 2026).
- D.B. Corp: its Rs 614 Cr equals FinLit's total income for the quarter (revenue from operations Rs 581 Cr plus other income Rs 33 Cr in
  FinLit's data; its results filing of 15 Oct 2026 is listed but hasn't been read by FinLit yet).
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


def test_varun_beverages_reported_revenue_is_named_as_net_of_excise():
    # results of 30 Oct 2026, page 2 (Rs million): revenue from operations 68,155.86, excise duty 2,080.28; 68,155.86 - 2,080.28 = 66,075.58
    t = _text("A-I-fast-moving-consumer-goods--beverages")
    assert "the two figures differ and FinLit's data do not say why" not in t
    assert "The difference is excise duty: the company's figure is its revenue net of excise duty" in t
    for doc in ("A-M-fast-moving-consumer-goods", "A-S-fast-moving-consumer-goods"):
        assert re.search(r"₹6,607\.6 Cr.{0,40}?net of excise duty \(FinLit's ₹6,816 Cr is before it\)", _text(doc)), doc


def test_db_corps_reported_revenue_is_named_as_total_income():
    # D.B. Corp's results filing of 15 Oct 2026 hasn't been read by FinLit yet; FinLit's own data give revenue from operations Rs 581 Cr plus other income Rs 33 Cr = Rs 614 Cr
    t = _text("A-B-media-entertainment-publication--media--print-media")
    assert "₹614 Cr (−3.3%), the company's figure, which equals FinLit's total income for the quarter" in t
    assert "reported revenue of ₹614 Cr (its own figure, equal to FinLit's total income including other income)" in t


def test_redington_profit_bases_are_named_from_its_filing():
    # Results of 4 Nov 2026 (consolidated, Rs crore, page 3): profit for the quarter 422.51 after an exceptional impairment of 80.33 on its
    # Turkish subsidiary Arena; attributable to shareholders 541.32, non-controlling interests (118.81); note 5: the impairment's effect on
    # the shareholders' profit is 39.68, so 541.32 + 39.68 = 581.00 before it.
    assert round(541.32 + 39.68) == 581 and round(541.32 - 118.81, 2) == 422.51
    t = _text("A-B-services--commercial-services-supplies--trading-distributors")
    assert "matches neither" not in t and "FinLit's data does not say why they differ" not in t
    assert "₹581 Cr is the shareholders' share before an exceptional impairment of its Turkish subsidiary Arena" in t
    assert "₹423 Cr is the whole group's profit after it, including the minority shareholders' share, which was a loss" in t
