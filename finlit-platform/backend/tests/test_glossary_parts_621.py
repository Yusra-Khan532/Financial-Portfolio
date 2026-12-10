"""Task #621, pack 06 (Glossary parts): Where to find it on FinLit and Worked example, kept per term in glossary_data.json.
The save check (backend/finlit/normalize/glossary_parts.py) refuses judging words and malformed parts; the website copy matches the data;
the Query builder lines parse; the worked examples' results are right."""
import json
import re
from pathlib import Path

import pytest

from finlit.normalize.glossary_parts import check_all, check_term, judging_words
from finlit.screener.ql import parse

ROOT = Path(__file__).resolve().parents[2]
DATA = json.loads((ROOT / "backend/finlit/normalize/glossary_data.json").read_text(encoding="utf-8"))
WEB = json.loads((ROOT / "frontend/src/content/glossary.json").read_text(encoding="utf-8"))
T = {t["id"]: t for t in DATA["terms"]}
WITH = [t for t in DATA["terms"] if t.get("where") or t.get("example")]


def test_every_part_passes_the_save_check():
    assert len(WITH) >= 20
    assert check_all(DATA["terms"]) == []


def test_the_website_copy_carries_the_same_parts():
    web = {t["id"]: t for t in WEB["terms"]}
    for t in WITH:
        assert web[t["id"]].get("where") == t.get("where") and web[t["id"]].get("example") == t.get("example"), t["id"]


@pytest.mark.parametrize("text", ["A P/E of 12 is cheap here.", "Fairly priced at 1.", "It looks undervalued.", "An ideal ratio is 2.",
                                  "Above 20 is good for banks.", "under 1.5 means bad", "a healthy level of debt"])
def test_the_save_check_names_judging_words(text):
    assert judging_words(text)
    assert any("judging words" in p for p in check_term({"id": "x", "example": ["a", "b **1**", text]}))


def test_the_save_check_shape_rules():
    assert check_term({"id": "x"}) == []                                   # no parts: nothing to check (the page hides them)
    assert check_term({"id": "x", "where": []})                            # 0 places
    assert check_term({"id": "x", "where": [{"label": "a", "text": "b", "href": "/c"}] * 4})
    assert check_term({"id": "x", "where": [{"label": "a", "text": "b", "href": "https://elsewhere.example"}]})
    assert check_term({"id": "x", "where": [{"label": "a", "text": "b", "href": "/c", "extra": 1}]})
    assert check_term({"id": "x", "example": ["one", "two **3**"]})       # 2 steps
    assert check_term({"id": "x", "example": ["one", "two", "three"]})    # no result marked
    assert check_term({"id": "x", "where": [{"label": "Query builder", "code": "P/E < 9", "text": "t", "href": "/query-builder"}],
                       "example": ["a", "b", "c **1**"]}) == []


def test_query_builder_lines_parse_and_links_stay_on_finlit():
    for t in WITH:
        for w in t.get("where") or []:
            assert w["href"].startswith("/") and not w["href"].startswith("//"), t["id"]
            if w.get("code"):
                node, problems = parse(w["code"])
                assert node is not None and not problems, (t["id"], w["code"], problems)
                assert w["href"].startswith("/query-builder?q="), t["id"]


def test_report_links_name_a_ratio_row():
    rows = {"pe", "pb", "ev-ebitda", "roe", "roce", "de", "icr", "current-ratio", "net-margin", "operating-margin", "dividend-yield",
            "dividend-payout", "revenue-cagr-5y"}
    for t in WITH:
        for w in t.get("where") or []:
            if w["href"].startswith("/stocks/"):
                m = re.fullmatch(r"/stocks/\{company\}#ratios-([a-z0-9-]+)", w["href"])
                assert m and m.group(1) in rows, (t["id"], w["href"])


def _results(tid):
    return re.findall(r"\*\*([^*]+)\*\*", " ".join(T[tid]["example"]))


def test_worked_examples_add_up():
    assert _results("return-on-equity-roe") == [f"{120 / 1000 * 100:.1f}%", f"{120 / 1100 * 100:.1f}%"]
    assert _results("return-on-capital-employed-roce") == [f"{300 / 1500 * 100:.1f}%", f"{300 / 1600 * 100:.1f}%"]
    assert _results("price-to-earnings-ratio-p-e") == [f"{600 / 40:.0f}"]
    assert _results("peg-ratio") == [f"{30 / 20:.1f}", f"{30 / 15:.1f}"] and round(((249 / 100) ** 0.2 - 1) * 100) == 20
    assert _results("debt-to-equity-ratio-d-e") == [f"{(300 + 100) / 1000:.1f}"]
    assert _results("interest-coverage-ratio") == [f"{250 / 50:.1f} times"]
    assert _results("price-to-book-ratio-p-b") == [f"{450 / (3000 / 20):.1f}"]
    assert _results("ev-ebitda") == [f"₹{10000 + 2500 - 500:,} Cr", f"{12000 / 1000:.1f}", f"{(12000 - 800) / 1000:.1f}"]
    assert _results("enterprise-value-to-ebitda-ev-ebitda") == _results("ev-ebitda")
    assert _results("net-debt") == [f"₹{2500 - 500:,} Cr", f"₹{2500 - 500 - 800:,} Cr"]
    assert _results("dividend-yield") == [f"{12 / 400 * 100:.1f}%"] and _results("dividend-payout-ratio") == [f"{12 / 30 * 100:.0f}%"]
    assert _results("earnings-per-share-eps") == [f"₹{(500 - 20) / 40:.0f}"] == _results("basic-eps")
    assert _results("net-margin-profit-margin") == [f"{210 / 2000 * 100:.1f}%", f"{210 / 2100 * 100:.1f}%"]
    assert _results("operating-margin-opm") == [f"{400 / 2000 * 100:.1f}%", f"{(400 - 80 + 50) / 2050 * 100:.1f}%"]
    assert _results("current-ratio") == [f"{900 / 600:.1f}"] and _results("free-cash-flow-fcf") == [f"₹{700 - 250 - 50} Cr"]
    assert _results("cagr-compound-annual-growth-rate") == [f"{(1.611 ** 0.2 - 1) * 100:.1f}%"]
    assert _results("expense-ratio") == [f"{12 / 800 * 100:.1f}%", f"₹{10000 * 12 / 800:.0f}"]
    assert _results("xirr") == [f"{(11000 / 10000 - 1) * 100:.1f}%"]
