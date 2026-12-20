"""Task #758: a company listed only on BSE has a numeric code, so its crawler page names it as a BSE code, never "NSE: 500002".
Every company here is made up."""
import re

from finlit import seo
from test_seo import BASE
from test_seo_company import sections


def desc(r) -> str:
    return re.search(r'<meta name="description" content="([^"]*)"', r.head).group(1)


def text(body: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", body))


def test_a_numeric_code_with_no_nse_listing_reads_as_bse_in_the_text_and_the_description():
    s = sections()
    s["summary"]["profile"].pop("nse")
    s["summary"]["profile"]["bse"] = "500002"
    r = seo.render_company(BASE, "500002", "Made Up Bse Ltd", "Industrials", seo.company_facts(s), None)
    body = text(r.body)
    assert "NSE: 500002" not in body and "NSE: 500002" not in desc(r)
    assert "(BSE: 500002)" in body                       # once, not "BSE: 500002, BSE: 500002"
    assert "(BSE: 500002)" in desc(r)


def test_a_numeric_code_with_no_stored_facts_still_reads_as_bse():
    r = seo.render_company(BASE, "500003", "Another Made Up Ltd", "Industrials", seo.company_facts({}), None)
    assert "NSE: 500003" not in text(r.body)


def test_an_nse_company_keeps_both_codes():
    r = seo.render_company(BASE, "EXIND", "Example Industries Ltd", "Industrials", seo.company_facts(sections()), None)
    body = text(r.body)
    assert "NSE: EXIND, BSE: 500001" in body and desc(r).startswith("Example Industries (NSE: EXIND)")
