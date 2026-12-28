"""B50 refreshed to the IMF's COFER brief of 21 Dec 2026 (Jul-Sep 2026), read openly by KC-2 on 27 Dec 2026 and kept (sha256 58a5cffe...).
The coordinator, 27 Dec 2026: June is described only as the two briefs print it, never as "revised"; the exchange-rate part is the brief's own.
Also B53: its housing figures refreshed to November 2026 (the Census Bureau's release of 23 Dec 2026, read 27 Dec 2026)."""
import html
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "finlit/learn/data/concepts"
B50 = json.loads((DATA / "B50.json").read_text())


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)))


def _sec(doc, key):
    return next(s for s in doc["sections"] if s["key"] == key)


def test_the_lead_tiles_and_table_give_end_september_as_the_brief_prints_it():
    glance = _sec(B50, "glance")
    assert "56.33%" in glance["lead"] and "end of September 2026" in glance["lead"] and "56.82% in June" in glance["lead"]
    assert "56.33% Jul–Sep 2026 · IMF" in _text(glance["body_html"])
    shares = _text(_sec(B50, "what")["body_html"])
    for row in ("US dollar 56.82% 56.33% −0.49", "Euro 20.65% 20.60% −0.05", "Japanese yen 5.20% 5.50% +0.30"):
        assert row in shares


def test_june_is_what_the_two_briefs_print_never_called_revised():
    whole = _text(json.dumps(B50, ensure_ascii=False))
    assert "The December brief gives 56.82% for June; the September brief had given 56.70%" in whole
    assert "revis" not in whole.lower()


def test_the_exchange_rate_part_is_the_briefs_own_and_the_next_release_has_no_invented_date():
    whole = _text(json.dumps(B50, ensure_ascii=False))
    assert "0.10 point" in whole and "0.49 point" in whole
    meta = _text(B50["meta"])
    assert "Jul–Sep 2026" in meta and "21 Dec 2026" in meta and "expected end of March 2027, by the usual pattern" in meta
    assert "the IMF has published no date" in meta and "end-December" not in meta
    assert "imf%20data%20brief%20december%2021" in _sec(B50, "src")["body_html"]


def test_b53_housing_is_novembers_release_and_october_is_what_each_release_prints():
    b53 = json.loads((DATA / "B53.json").read_text())
    housing = _sec(b53, "housing")
    assert "562,000 a year in November 2026" in housing["lead"] and "newest FinLit has read" not in housing["lead"]
    body = _text(housing["body_html"])
    for row in ("Sales, annual rate 562,000 632,000 757,000", "Median sale price $411,800 $388,900 $402,500",
                "For sale at month end 471,000 470,000 486,000", "Months of supply 10.1 8.9 7.7"):
        assert row in body
    assert "November's release gives 632,000 for October's sales; the October release had given 701,000" in body
    assert "revis" not in body.lower()
