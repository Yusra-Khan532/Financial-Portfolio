"""The company that runs the site (its certificate of incorporation, 30 Dec 2026): the pages people read (frontend content/site.ts REGISTERED) and the
text crawlers read (finlit/seo_pages.py COMPANY) say the same, and no private tax number is ever on the site."""
import json
import re
from pathlib import Path

from finlit import seo, seo_pages

SRC = Path(__file__).resolve().parents[2] / "frontend" / "src"
SITE = (SRC / "content" / "site.ts").read_text()


def _said(page: str) -> str:
    return " ".join(s for _, ss in seo_pages.TEXT[page].sections for s in ss)


def test_the_site_and_the_crawler_text_name_the_same_company():
    block = SITE[SITE.index("export const REGISTERED"):SITE.index("export const GRIEVANCE_LINE")]
    for key, value in seo_pages.COMPANY.items():
        assert f'{key}: "{value}"' in block, key


def test_the_cin_is_well_formed():
    # unlisted (U), five-digit activity code, state, year, private company (PTC), six-digit number
    assert re.fullmatch(r"U\d{5}MP2026PTC\d{6}", seo_pages.COMPANY["cin"])


def test_terms_privacy_and_contact_say_who_runs_the_site():
    for page in ("legal/terms", "legal/privacy", "contact"):
        text = _said(page)
        for value in seo_pages.COMPANY.values():
            assert value in text, (page, value)
    assert seo_pages.COMPANY["name"] in _said("legal/disclosures")


def test_the_same_grievance_officer_is_named_everywhere():
    assert f'grievance: "{seo_pages.GRIEVANCE}"' in SITE
    line = SITE[SITE.index("export const GRIEVANCE_LINE"):].split("`")[1]
    said = line.replace("${REGISTERED.grievance}", seo_pages.GRIEVANCE).replace("${COMPANY.email}", "contact@finlitventures.com")
    assert said == seo_pages.GRIEVANCE_LINE
    for page in ("legal/terms", "legal/privacy", "contact"):
        assert seo_pages.GRIEVANCE_LINE in _said(page), page


def test_the_search_data_gives_the_legal_name():
    org = seo.organization("https://finlitventures.com")[0]
    assert org["name"] == seo.BRAND and org["legalName"] == seo_pages.COMPANY["name"]


def test_no_pan_or_tan_is_written_anywhere():
    text = SITE + json.dumps(seo_pages.COMPANY) + (SRC / "pages" / "Legal.tsx").read_text() + (SRC / "pages" / "Contact.tsx").read_text()
    assert not re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b|\b[A-Z]{4}\d{5}[A-Z]\b", text)


def test_the_companys_own_documents_have_a_page_each_that_search_engines_can_read():
    """The owner's documents of 31 Dec 2026, in full on the site (frontend content/legalDocs.json); the text for crawlers sums each one up."""
    docs = json.loads((SRC / "content" / "legalDocs.json").read_text(encoding="utf-8"))
    assert set(docs) == {"terms", "privacy", "cookies", "refunds", "disclaimer"}
    for doc in docs:
        page = seo.render_static("https://finlitventures.com", f"legal/{doc}")
        assert page.status == 200 and f"legal/{doc}" in seo_pages.TEXT, doc
    assert "36 numbered parts" in seo_pages.TEXT["legal/terms"].answer and len(docs["terms"]) == 36
    assert not re.search(r"\b[A-Z]{5}\d{4}[A-Z]\b|\b[A-Z]{4}\d{5}[A-Z]\b", json.dumps(docs))      # no PAN or TAN


def test_the_cookie_page_names_the_cookies_the_site_sets():
    package = Path(seo.__file__).parent
    assert '"__Host-fl_session"' in (package / "auth" / "service.py").read_text()
    assert sum(f.read_text(encoding="utf-8").count(".set_cookie(") for f in package.rglob("*.py")) == 1      # the server sets the sign-in cookie and no other
    ga = re.search(r'GA_ID = "G-(\w+)"', (SRC / "lib" / "analytics.ts").read_text()).group(1)
    for text in (_said("legal/cookies"), (SRC / "pages" / "Legal.tsx").read_text()):
        assert "__Host-fl_session" in text and f"_ga_{ga}" in text
