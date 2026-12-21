"""Task #872: every fault seen in the owner's Multibagg and FinLit member run of 20 Dec 2026 (parts M1-M8) is an audit check, so no FinLit
deep report repeats it (backend/scripts/deep_report_audit.py faults(), and bases()/bases_rest() for the bank and P/E bases)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import deep_report_audit as A  # noqa: E402

DEEP = Path(__file__).resolve().parents[1] / "finlit" / "learn" / "data" / "deep"


def _doc(body: str, key: str = "money", **kw) -> dict:
    return {"doc_id": "A-I-x", "as_of": kw.get("as_of", "2026-12-20"),
            "sections": [{"key": key, "title": "t", "lead": "", "body_html": body}] + kw.get("more", [])}


def _errs(doc, facts=None):
    return A.faults(doc, facts)[0]


def test_a_figure_with_its_number_missing():
    assert any("number missing" in e for e in _errs(_doc("<p>Revenue rose to ₹ Cr in Jul–Sep 2026.</p>")))
    assert any("number missing" in e for e in _errs(_doc("<p>The margin was % against 12.0%.</p>")))
    assert any("number missing" in e for e in _errs(_doc("<p>It trades at a P/E of ×.</p>")))
    # a table header naming its unit, and a unit conversion, are not missing figures
    ok = '<table><tr><th>Revenue, ₹ Cr</th></tr><tr><td>1,234</td></tr></table><p>₹ lakh converted to ₹ crore (₹1 crore = ₹100 lakh).</p>'
    assert not any("number missing" in e for e in _errs(_doc(ok)))
    assert not _errs(_doc("<p>Revenue rose to ₹1,234 Cr, up 12.0%, at a P/E of 21.0×.</p>"))


def test_one_measure_written_two_ways():
    b = '<p><span class="lv" data-lv="a:total_mcap:1">₹10,000 Cr</span> and later <span class="lv" data-lv="a:total_mcap:1">₹10,100 Cr</span>.</p>'
    assert any("written two ways" in e for e in _errs(_doc(b)))
    same = b.replace("₹10,100 Cr", "₹10,000 Cr")
    assert not any("written two ways" in e for e in _errs(_doc(same)))


def test_the_reports_date_is_its_fact_files_and_an_old_report_is_flagged():
    assert any("fact file's date" in e for e in _errs(_doc("<p>x</p>"), {"as_of": "2026-12-18"}))
    assert not any("fact file's date" in e for e in _errs(_doc("<p>x</p>"), {"as_of": "2026-12-20"}))
    assert any("days old" in w for w in A.faults(_doc("<p>x</p>", as_of="2025-01-01"), None)[1])


def test_the_quarter_section_names_the_latest_quarter():
    facts = {"results_top": [{"quarters": ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"]}]}
    assert any("latest quarter" in e for e in _errs(_doc("<p>In Apr–Jun 2026 revenue rose.</p>", key="quarter"), facts))
    assert not any("latest quarter" in e for e in _errs(_doc("<p>In Jul–Sep 2026 revenue rose.</p>", key="quarter"), facts))


def test_a_bank_kpi_of_zero():
    assert any("0.0%" in e for e in _errs(_doc("<p>Its gross NPA was 0.00% in Sep 2026.</p>")))
    assert not any("0.0%" in e for e in _errs(_doc("<p>Its gross NPA was 2.10% in Sep 2026.</p>")))


def test_a_total_row_whose_parts_do_not_add_up():
    t = "<table><tr><th>Company</th><th>Revenue ₹ Cr</th><th>Op. margin</th></tr><tr><td>A</td><td>100</td><td>10.0%</td></tr>" \
        "<tr><td>B</td><td>50</td><td>20.0%</td></tr><tr><td>Total</td><td>{}</td><td>13.3%</td></tr></table>"
    assert any("Total row" in e for e in _errs(_doc(t.format("170"))))
    assert not any("Total row" in e for e in _errs(_doc(t.format("150"))))          # the margin column is a ratio, never a sum
    left = t.format("100").replace("<td>Total</td>", "<td>Total, 1 without B</td>")
    assert not any("Total row" in e for e in _errs(_doc(left)))


def test_ebit_above_ebitda_needs_the_other_income_note():
    s = "<p>EBIT was ₹1,200 Cr and EBITDA ₹1,000 Cr in Jul–Sep 2026.</p>"
    assert any("EBIT above EBITDA" in e for e in _errs(_doc(s)))
    assert not any("EBIT above EBITDA" in e for e in _errs(_doc(s.replace("2026.", "2026, as other income was large."))))


def test_a_source_needs_its_date():
    meth = lambda li: {"key": "meth", "title": "m", "lead": "", "body_html": f"<ul><li>{li}</li></ul>"}
    bad = _doc("<p>x</p>", more=[meth('<a href="https://gstcouncil.gov.in/">GST Council</a>: GST rates on paint')])
    good = _doc("<p>x</p>", more=[meth('<a href="https://gstcouncil.gov.in/">GST Council</a>: GST rates on paint (rates from 22 Sep 2025)')])
    assert any("no date" in e for e in _errs(bad)) and not any("no date" in e for e in _errs(good))


def test_valuation_labels_are_refused_but_plain_words_are_not():
    assert any("valuation label" in e for e in _errs(_doc("<p>The stock looks cheap at 12×.</p>")))
    assert any("valuation label" in e for e in _errs(_doc("<p>Shares are undervalued.</p>")))
    assert not _errs(_doc("<p>Power is cheap at noon; cheaper imports hurt makers; a CASA deposit is cheap funding.</p>"))


@pytest.mark.parametrize("doc_id", sorted(p.stem for p in DEEP.glob("*.json")))
def test_no_published_deep_report_repeats_a_fault(doc_id):
    doc = json.loads((DEEP / f"{doc_id}.json").read_text())
    fp = Path(__file__).resolve().parents[2] / "docs" / "learn-deep" / "facts" / f"{doc_id}.json"
    facts = json.loads(fp.read_text()) if fp.exists() else None
    assert A.faults(doc, facts)[0] == []


def test_the_learn_wording_check_refuses_valuation_labels():
    from finlit.learn import checks
    assert any(re.search(p, "The stock is overvalued against peers.", re.I) for p, _ in checks.CALLS)
    assert not any(re.search(p, "Its P/E of 21.0× is above the median of 18.0×.", re.I) for p, _ in checks.CALLS)


def test_a_competitor_is_never_a_source():
    assert any("competitor" in e for e in _errs(_doc('<p>Revenue ₹1,234 Cr (<a href="https://www.screener.in/company/X/">x</a>).</p>')))
    assert not any("competitor" in e for e in _errs(_doc('<p>Revenue ₹1,234 Cr (<a href="https://www.nseindia.com/x">NSE</a>).</p>')))


def test_the_listed_iris_regtech_may_be_named_the_competitors_assistant_never():
    # #1911's names_another_site: a listed company of the report's group whose name begins like a banned word is a company, not that site
    facts = {"companies": [{"symbol": "IRIS", "name": "IRIS Regtech Solutions Ltd"}, {"symbol": "IRISDOREME", "name": "Iris Clothings Ltd"}]}
    ok = '<p><a href="/stock/IRIS">IRIS RegTech Solutions</a> earned <span class="lv" data-lv="c:IRIS:pe_ttm:1">30.1×</span>.</p>'
    assert not A.names_another_site(ok, facts)
    assert not A.names_another_site('<p><a href="/stocks/IRISDOREME">Iris Clothings</a> grew 40.3%.</p>', facts)
    assert A.names_another_site("<p>Ask Iris about it.</p>", facts) and A.names_another_site("<p>Multibagg says so.</p>", facts)

def test_the_groups_own_count_is_live_or_dated():
    # task #834: the group's count moves when a listing stops trading, so it is the live mark a:companies:0 or dated in its sentence
    facts = {"aggregate": {"companies": 41}}
    flagged = lambda body: A.bare_counts(_doc(body), facts)                                          # noqa: E731
    assert flagged("<p>FinLit counts 41 listed banks in the industry.</p>")
    assert flagged("<p>The 41 companies earned more.</p>")
    assert not flagged('<p>FinLit counts <span class="lv" data-lv="a:companies:0">41</span> listed banks.</p>')
    assert not flagged("<p>The split adds up to the 41 companies in FinLit's data of 20 Dec 2026.</p>")
    assert not flagged("<p>The RBI counted 41 scheduled banks at end-March 2025.</p>")                    # a regulator's own count
    assert not flagged("<p>Medians cover the 41 companies worth ₹100 Cr or more.</p>")                    # a part of the group
    assert not flagged("<p>FinLit counts 40 listed banks.</p>")                                           # not the group's count
    assert not flagged("<table><tr><td>41 companies</td></tr></table>")                                   # tables are fixed rows
    assert any("task #834" in w for w in A.faults(_doc("<p>The 41 companies earned more.</p>"), facts)[1])   # a warning, for now


def test_a_rights_entitlement_is_never_counted_as_a_company():
    from finlit.learn import measures
    rows = [{"symbol": "SHIVAM", "market_cap": 300.0}, {"symbol": "SHIVAM-RE1", "market_cap": 276.6}, {"symbol": "SUN-RE"}, {"symbol": "RELTD-RE"},
            {"symbol": "REDINGTON"}, {"symbol": "PURE"}]
    assert [r["symbol"] for r in measures.once(rows)] == ["SHIVAM", "REDINGTON", "PURE"]
