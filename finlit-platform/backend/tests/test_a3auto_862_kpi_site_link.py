"""For #862 (A3-auto, 23 Dec 2026): in the older KPI list (a fact file without the registry's table), a KPI whose filing sits on the company's
own site kept its document as plain text, unlinked, because the host is not on checks.OFFICIAL. The coordinator's rule (23 Dec 2026): never
unlink to clear a warning. A filing on a company site keeps its link, says where it is, and takes the audit's known official_source warning;
an exchange filing is linked as before. A13 confirmed nothing in the KPI registry relies on the plain-text form."""
import json
import re
from pathlib import Path

from finlit.learn import checks
from finlit.learn.autowrite import handles, sections

ROOT = Path(__file__).resolve().parents[2]
DOC = "A-I-capital-goods--industrial-manufacturing"
SITE = "https://www.mazagondock.in/investors/annual-report-2025-26.pdf"
EXCHANGE = "https://nsearchives.nseindia.com/corporate/COCHINSHIP_AR_2026.pdf"


def _bs(site=SITE):
    f = json.loads((ROOT / "docs" / "learn-deep" / "facts" / f"{DOC}.json").read_text(encoding="utf-8"))
    f["kpis"] = {"status": "ok", "companies": [
        {"symbol": "MAZDOCK", "values": {"orders": {"source": "filing", "asPrinted": "₹ 28,000 Cr", "label": "Order book", "period": "FY26",
                                                     "document": {"kind": "Annual report", "page": 12, "link": site}}}},
        {"symbol": "COCHINSHIP", "values": {"orders": {"source": "filing", "asPrinted": "₹ 6,400 Cr", "label": "Order book", "period": "FY26",
                                                "document": {"kind": "Annual report", "page": 9, "link": EXCHANGE}}}}]}
    reg = handles.Registry(f)
    rep = sections.skeleton(f, reg, doc_id=DOC)
    doc, _held = sections.assemble(rep, reg, {})
    return next(s["body_html"] for s in doc["sections"] if s["key"] == "bs")


def test_a_filing_on_the_company_site_keeps_its_link_and_says_where_it_is():
    bs = _bs()
    assert f'href="{SITE}"' in bs
    row = re.search(r"<tr>(?:(?!</tr>).)*mazagondock\.in(?:(?!</tr>).)*</tr>", bs, re.DOTALL).group(0)
    assert "on the company’s own site" in row


def test_an_exchange_filing_is_linked_as_before_without_the_note():
    bs = _bs()
    assert f'href="{EXCHANGE}"' in bs
    row = re.search(r"<tr>(?:(?!</tr>).)*nsearchives(?:(?!</tr>).)*</tr>", bs, re.DOTALL).group(0)
    assert "own site" not in row


def test_the_site_link_is_the_audits_known_warning_not_an_error():
    issues = checks.check_links("bs", _bs())
    assert [i.rule for i in issues] == ["official_source"] and all(i.level == "warn" for i in issues)


def test_a_link_that_is_not_https_stays_plain_text():
    bs = _bs(site="http://www.mazagondock.in/ar.pdf")
    assert "http://www.mazagondock.in" not in bs and "Annual report, page 12" in bs
