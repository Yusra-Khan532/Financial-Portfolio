"""Larsen & Toubro's share of international orders in Jul-Sep 2026, as its results filing of 27 Oct 2026 gives it (task #909).

The filing FinLit holds (Outcome of Board Meeting, 27 Oct 2026, page 4 of 33) gives two shares: "International orders stood at Rs 92,375 crore,
contributing 63% to the total order inflow" for the quarter, and "International orders stood at Rs 153,077 crore, accounting for 60% of the total
order inflow" for the half-year to 30 Sep 2026. Three construction reports had put the half-year's 60% on the quarter while A-M Industrials gave
63%. These tests keep every report that quotes the quarter's share on the filing's 63%.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEEP = ROOT / "backend" / "finlit" / "learn" / "data" / "deep"
FACTS = ROOT / "docs" / "learn-deep" / "facts"
DOCS = ["A-M-industrials", "A-S-construction", "A-I-construction--construction", "A-B-construction--construction--civil-construction"]
# a share of L&T's orders said to be international, abroad or from outside India (not of its order book)
SHARE = re.compile(r"(\d+)%(?: of (?:them|its|L&T's|the)\b[^.;%]{0,60}?)?(?: (?:were|came))? (?:international|from abroad|outside India|overseas)"
                   r"|(\d+)% of (?:L&T's|its|the) (?:record )?(?:₹[\d.,]+ (?:lakh )?Cr )?(?:of )?(?:Jul–Sep 2026 )?orders"
                   r"|won (\d+)% of its Jul–Sep 2026 orders outside India")


def _text(h: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", h or "")).split())


def _shares(doc: str) -> list:
    j = json.loads((DEEP / f"{doc}.json").read_text())
    out = []
    for s in j["sections"]:
        for part in ("lead", "body_html"):
            for sent in re.split(r"(?<=[a-z%)0-9])[.;]\s+", _text(s.get(part))):
                if not re.search(r"L&T|Larsen|\bIt won\b", sent) or "order book" in sent and not re.search(r"orders? (?:won|in Jul)", sent):
                    continue
                for m in SHARE.finditer(sent):
                    v = next(g for g in m.groups() if g)
                    if re.search(r"order book|8\.54 lakh|8,53,514|30 Sep 2026", sent[max(0, m.start() - 60):m.end()]):
                        continue   # the order book's share (54%), not the quarter's orders
                    out.append((s["key"], int(v), sent[:160]))
    return out


def test_each_report_quotes_the_filings_63_percent_for_the_quarter():
    for doc in DOCS:
        shares = _shares(doc)
        assert shares, f"{doc}: no L&T international-order share found"
        wrong = [x for x in shares if x[1] != 63]
        assert not wrong, f"{doc}: L&T's Jul-Sep 2026 international order share must be 63% (filing of 27 Oct 2026), found {wrong[:3]}"


def test_no_report_or_fact_file_gives_the_half_years_60_percent_as_the_quarters():
    for doc in DOCS:
        for path in (DEEP / f"{doc}.json", FACTS / f"{doc}.json"):
            text = _text(path.read_text())
            assert not re.search(r"60% (?:of them )?(?:were )?international|60% of (?:L&T's|its) (?:record )?(?:₹[\d.,]+ (?:lakh )?Cr )?(?:of )?(?:Jul–Sep 2026 )?orders", text), \
                f"{path.name}: the half-year's 60% is quoted as the quarter's"


def test_the_order_book_share_stays_54_percent():
    for doc in DOCS:
        text = _text((DEEP / f"{doc}.json").read_text())
        assert re.search(r"54%[^.;]{0,40}(?:order book|international|abroad)|order book[^.;]{0,60}54%", text), f"{doc}: the 54% order-book share is missing"
