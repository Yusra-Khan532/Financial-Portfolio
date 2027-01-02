"""Task #665 part 3 (live check, 13 Dec 2026): 53 of the 54 public pages opened with their own answer for crawlers, but /companies did not. It is served by
render_directory (the A to Z list read from the database), not render_static, so the answer and the parts written for it in seo_pages.TEXT never reached it.
Made-up company rows only."""
import html
import re

from finlit import seo, seo_pages

BASE = "https://example.test"
GROUPS = {"a": [("ALPHAEX", "Alpha Example Ltd", "Industrials")], "e": [("EXIND", "Example Industries Ltd", "Industrials")]}


def _text(h: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h))).strip()


def test_the_companies_directory_opens_with_its_own_answer_and_parts():
    body = seo.render_directory(BASE, None, GROUPS).body
    own = seo_pages.TEXT["companies"]
    text = _text(body)
    assert own.answer in text
    first_p = re.search(r"<p>(.*?)</p>", body).group(1)
    assert own.answer in html.unescape(first_p)                  # the answer is the first paragraph after the H1
    for heading, lines in own.sections:
        assert f"<h2>{html.escape(heading, quote=True)}</h2>" in body or f"<h2>{heading}</h2>" in body
        for line in lines:
            assert line in text
    for _, href in own.examples:
        assert f'href="{href}"' in body
    assert body.index(own.answer[:40]) < body.index('<nav aria-label="Main pages">')   # before the site's shared links


def test_the_letter_list_the_count_and_the_note_stay():
    r = seo.render_directory(BASE, None, GROUPS)
    assert '<a href="/companies/a">A (1)</a>' in r.body and '<a href="/companies/e">E (1)</a>' in r.body
    assert "Browse listed Indian companies from A to Z" in _text(r.body)   # task #660 (27 Dec 2026, C7): no count of its own beside the screener's
    assert seo.SITE_NOTE in _text(r.body)
    assert r.status == 200 and "index" in r.robots


def test_a_letter_page_is_unchanged_and_has_no_directory_answer():
    body = seo.render_directory(BASE, "e", GROUPS).body
    assert seo_pages.TEXT["companies"].answer not in _text(body)
    assert '<a href="/stocks/EXIND">Example Industries Ltd (EXIND)</a>' in body
