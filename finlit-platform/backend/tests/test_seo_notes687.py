"""Task #687 (13 Dec 2026): every crawler page ends with a line that fits what it shows. The company line ("Describes the company's financial health …")
stayed on glossary terms, funds, sectors, the company lists and every static page; it was found while checking the glossary pages Copilot cites for the
AI answers panel (P9). Every company and fund here is made up."""
import datetime
import re

from finlit import seo
from test_seo import BASE
from test_seo_company import page, visible

COMPANY = "Describes the company's financial health"


def _own(r) -> str:
    return visible(r.body.split("<h2>What you can do on FinLit</h2>")[0])   # the page's own text, before the shared block


def test_only_company_pages_speak_of_the_company():
    assert COMPANY in _own(page()) and COMPANY in _own(seo.render_company(BASE, "EXIND", "Example Industries Ltd", None))
    others = [seo.render_static(BASE, p) for p in seo.PUBLIC if p != "blog"]
    others.append(seo.render_term(BASE, "loan-spread") or seo.render_term(BASE, next(iter(seo.TERMS))))
    others.append(seo.render_fund(BASE, 1, {"name": "Example Flexi Cap Fund", "amc": "Example Mutual Fund", "category": "Equity Scheme - Flexi Cap Fund", "plan": "Direct",
                                            "option_class": "Growth", "nav": 10.5, "nav_date": datetime.date(2026, 11, 26), "active": True, "r1y": 12.0, "r3y": None, "r5y": None}))
    others.append(seo.render_directory(BASE, "e", {"e": [("EXIND", "Example Industries Ltd", "Industrials")]}))
    others.append(seo.render_sector(BASE, "example-industry", {"name": "Example Industry", "stocks_counted": 12}, "industry"))
    for r in others:
        assert COMPANY not in r.body, r.title


def test_each_kind_of_page_ends_with_its_own_line():
    term = seo.render_term(BASE, next(iter(seo.TERMS)))
    assert seo.TERM_NOTE in _own(term)
    fund = seo.render_fund(BASE, 1, {"name": "Example Flexi Cap Fund", "amc": "Example Mutual Fund", "category": "Equity Scheme - Flexi Cap Fund", "plan": "Direct",
                                     "option_class": "Growth", "nav": None, "nav_date": None, "active": True})
    assert seo.MF_NOTE in visible(fund.body)
    assert seo.SECTOR_NOTE in visible(seo.render_sector(BASE, "example-industry", {"name": "Example Industry", "stocks_counted": 12}, "industry").body)
    assert seo.SITE_NOTE in _own(seo.render_static(BASE, "screener")) and seo.SITE_NOTE in _own(seo.render_directory(BASE, None, {}))
    for note in (seo.TERM_NOTE, seo.SITE_NOTE, seo.SECTOR_NOTE, seo.MF_NOTE):
        assert note.endswith("Information only, not investment advice.") and re.search(r"not (a recommendation|recommend)|does not recommend", note)
        assert not re.search(r"\b(buy|sell|hold|target|best)\b", note.lower())
