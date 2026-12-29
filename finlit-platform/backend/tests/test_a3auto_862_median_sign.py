"""For #862 (A3-auto, 23 Dec 2026): the peer table's median row printed the group's median one-year return without its sign. Found on report
235 Railway Wagons: all three companies' shares fell (−9.0%, −21.4%, −27.3%) and the median row read "21.4%", a gain. The company rows were
already signed; the median row now is too."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _peer_median_row(facts):
    from finlit.learn.autowrite import handles, sections
    reg = handles.Registry(facts)
    doc, _ = sections.assemble(sections.skeleton(facts, reg, doc_id=facts["doc_id"]), reg, {})
    peer = next(s["body_html"] for s in doc["sections"] if s["key"] == "peer")
    row = re.search(r"<tr>(?:(?!</tr>).)*Median, companies worth(?:(?!</tr>).)*</tr>", peer, re.S).group(0)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", row)).strip()


def test_a_negative_median_return_keeps_its_minus_sign_in_the_peer_table():
    facts = json.loads((ROOT / "docs" / "learn-deep" / "facts" / "A-I-capital-goods--industrial-manufacturing.json").read_text("utf-8"))
    facts["aggregate"]["median_return_1y"] = -21.4
    row = _peer_median_row(facts)
    assert row.endswith("−21.4%") or row.endswith("−21.4 %"), row


def test_a_positive_median_return_carries_its_plus_sign_like_the_company_rows():
    facts = json.loads((ROOT / "docs" / "learn-deep" / "facts" / "A-I-capital-goods--industrial-manufacturing.json").read_text("utf-8"))
    facts["aggregate"]["median_return_1y"] = 12.5
    row = _peer_median_row(facts)
    assert row.endswith("+12.5%") or row.endswith("+12.5 %"), row
