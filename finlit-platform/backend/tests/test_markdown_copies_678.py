"""Task #678 (search pipeline S10, docs/search-growth/PROGRESS.md): every public page that may be indexed is also served as plain Markdown at its
address with ".md" added (/glossary/loan-spread.md, /stocks/TCS.md, /index.md for the home page), holding the page's own crawler text and naming
its source page; nothing else gets a copy. Every company, fund and figure here is made up or one of the test site's own invented rows."""
import re
from pathlib import Path

import pytest

from finlit import seo, seo_md
from test_seo import BASE, site  # noqa: F401  (the test site: a made-up TCS row, a made-up debt fund, an ETF's scheme code)

ROOT = Path(__file__).resolve().parents[2]
TAG = re.compile(r"</?[a-z][a-z0-9]*\b[^>]*>", re.I)


async def test_a_glossary_page_has_a_markdown_copy_of_its_own_text(site):  # noqa: F811
    seo._cache.clear()
    r = await site.get("/glossary/52-week-high-and-low.md")
    page = seo.render_term(BASE, "52-week-high-and-low")
    assert r.status_code == 200 and r.headers["content-type"] == "text/markdown; charset=utf-8"
    assert r.headers["link"] == f'<{BASE}/glossary/52-week-high-and-low>; rel="canonical"'      # the HTML page stays the one to index
    assert r.headers["cache-control"] == "no-cache" and r.headers["x-content-type-options"] == "nosniff"
    h1 = re.search(r"<h1>(.*?)</h1>", page.body).group(1)
    assert r.text.startswith(f"# {h1}\n") and not TAG.search(r.text)
    assert "What you can do on FinLit" not in r.text and "What you can do on FinLit" in page.body     # the block every page shares is left out
    assert f"Source: [{BASE}/glossary/52-week-high-and-low]({BASE}/glossary/52-week-high-and-low), FinLit Ventures. Information only, not investment advice." in r.text
    assert "](/" not in r.text                                                                        # every link is a full address


async def test_a_company_page_and_the_home_page_have_copies(site):  # noqa: F811
    seo._cache.clear()
    tcs = await site.get("/stocks/TCS.md")
    assert tcs.status_code == 200 and tcs.text.startswith("# ") and "Tata Consultancy Services" in tcs.text
    assert tcs.headers["link"] == f'<{BASE}/stocks/TCS>; rel="canonical"' and f"Source: [{BASE}/stocks/TCS]" in tcs.text
    home = await site.get("/index.md")
    assert home.status_code == 200 and home.text.startswith("# Every listed Indian stock") and home.headers["link"] == f'<{BASE}/>; rel="canonical"'
    assert (await site.head("/stocks/TCS.md")).status_code == 200


@pytest.mark.parametrize("path", [
    "/stocks/NOSUCHCO.md",             # a company that does not exist: the page is a 404
    "/glossary/not-a-term.md",
    "/this-page-does-not-exist.md",
    "/account.md", "/account/profile.md", "/dashboard.md",   # private pages (noindex): never copied
    "/funds/140084.md",                # an ETF's fund address moved to /etfs/<symbol>: the move is not followed
    "/prism.md", "/prism/TCS.md",      # FinLit Prism: robots.txt keeps the AI crawlers out, so no copy is made for them
    "/stocks/TCS.md.md", "/index/index.md", "/.md", "/glossary/index.md",
])
async def test_pages_that_are_not_public_have_no_copy(site, path):  # noqa: F811
    seo._cache.clear()
    r = await site.get(path)
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/plain") and r.headers["cache-control"] == "no-store", path
    assert "link" not in r.headers


async def test_a_failed_lookup_answers_busy_not_a_wrong_404(site):  # noqa: F811
    site._transport.app.state.store = None      # the database cannot be reached
    seo._cache.clear()
    r = await site.get("/stocks/TCS.md")
    assert r.status_code == 503 and r.headers["retry-after"] == "120" and r.headers["cache-control"] == "no-store"


def test_every_public_page_that_may_be_indexed_converts_to_clean_markdown():
    done = 0
    for p in seo.PUBLIC:
        if not seo_md.copied(p):
            continue
        r = seo.render_static(BASE, p)
        url = seo_md.canonical_of(r.head)
        if r.status != 200 or r.robots != "index" or not url or not r.body:
            continue
        md = seo_md.to_markdown(r.body, BASE, url)
        assert md.startswith("# ") and not TAG.search(md) and "What you can do on FinLit" not in md, p
        assert md.count("\n# ") == 0 and md.rstrip().endswith("Information only, not investment advice."), p    # one H1, the source line last
        assert "](/" not in md and "[](" not in md, p
        done += 1
    assert done >= 50                                     # 57 on 13 Dec 2026: the check really ran over the public pages


def test_the_converter_keeps_headings_lists_links_and_tables():
    body = ('<main data-seo="1"><h1>Example &amp; Co</h1><p>Opening <strong>text</strong> with a <a href="/glossary/roe">term</a>.</p>'
            '<nav aria-label="Main pages"><ul><li><a href="/screener">Screener</a></li></ul></nav>'
            '<h2>Figures</h2><table><thead><tr><th>Figure</th><th>Value</th></tr></thead><tbody><tr><td>P/E | TTM</td><td>25.4</td></tr></tbody></table>'
            '<ul><li>One<ul><li>One point one</li></ul></li><li>Two</li></ul><ol><li>First</li><li>Second</li></ol><script>x()</script>'
            '<h2>What you can do on FinLit</h2><p>Shared block</p></main>')
    md = seo_md.to_markdown(body, BASE, f"{BASE}/x")
    assert md.startswith("# Example & Co\n\nOpening **text** with a [term](https://finlitventures.com/glossary/roe).\n\n## Figures\n\n")
    assert "| Figure | Value |\n| --- | --- |\n| P/E \\| TTM | 25.4 |" in md
    assert "- One\n  - One point one\n- Two" in md and "1. First\n2. Second" in md
    assert "Screener" not in md and "Shared block" not in md and "x()" not in md
    assert seo_md.page_of("index.md") == "" and seo_md.page_of("stocks/TCS.md") == "stocks/TCS" and seo_md.page_of("stocks/TCS") is None
    assert seo_md.canonical_of('<link rel="canonical" href="https://finlitventures.com/a?b=1&amp;c=2">') == "https://finlitventures.com/a?b=1&c=2"
    assert seo_md.canonical_of('<meta name="robots" content="noindex, nofollow">') is None


def test_llms_txt_tells_assistants_about_the_copies():
    text = (ROOT / "frontend" / "public" / "llms.txt").read_text()
    section = text.split("## Markdown copies", 1)[1].split("\n## ", 1)[0]
    for example in ("/glossary/loan-spread.md", "/stocks/TCS.md", "/index.md"):
        assert f"https://finlitventures.com{example}" in section, example
    assert "cite the page" in section.lower()
