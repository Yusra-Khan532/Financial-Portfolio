"""Task #665 part 5 (search plan Phase 2, "URLs: /dcf -> /dcf-calculator, 301, keep the old one working"): the DCF calculator's address says what it is.
/dcf-calculator is the page (its own head, WebApplication data, in the sitemap); /dcf and its query copies answer a 301 to it with the query kept, so
an old link such as /dcf?sym=TCS&load=1 still opens the company. Every link on the site and in robots.txt and llms.txt names the new address."""
import re
from datetime import date
from pathlib import Path

from finlit import seo
from test_seo import BASE, site  # noqa: F401  (the crawler-page app with a made-up database)

ROOT = Path(__file__).resolve().parents[2]


def test_dcf_moves_for_good_with_its_query():
    assert seo.redirect_for("/dcf") == "/dcf-calculator"
    assert seo.redirect_for("/dcf/") == "/dcf-calculator"
    assert seo.redirect_for("/dcf", "sym=TCS&load=1") == "/dcf-calculator?sym=TCS&load=1"
    assert seo.redirect_for("/dcf-calculator") is None


def test_the_new_address_is_the_page():
    r = seo.render_static(BASE, "dcf-calculator")
    assert r.status == 200 and f'<link rel="canonical" href="{BASE}/dcf-calculator"' in r.head
    assert '"@type": "WebApplication"' in r.head and f'"url": "{BASE}/dcf-calculator"' in r.head
    assert "dcf" not in seo.PUBLIC and "dcf-calculator" in seo.PUBLIC
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 13))
    assert f"<loc>{BASE}/dcf-calculator</loc>" in xml and f"<loc>{BASE}/dcf</loc>" not in xml


async def test_the_server_answers_301(site):  # noqa: F811
    for path, to in (("/dcf", "/dcf-calculator"), ("/dcf?sym=TCS&load=1", "/dcf-calculator?sym=TCS&load=1")):
        for r in (await site.get(path, follow_redirects=False), await site.head(path, follow_redirects=False)):
            assert r.status_code == 301 and r.headers["location"] == to, path
    r = await site.get("/dcf-calculator")
    assert r.status_code == 200 and "DCF" in r.text


def test_no_link_names_the_old_address():
    old = re.compile(r"""["'`(]/dcf(?:["'`?)#]|$)|finlitventures\.com/dcf(?![-\w])""", re.M)
    found = []
    for base in ("frontend/src", "frontend/public", "frontend/e2e", "frontend/scripts", "backend/finlit", "scripts"):
        for f in (ROOT / base).rglob("*"):
            if f.is_file() and f.suffix in (".ts", ".tsx", ".js", ".mjs", ".json", ".py", ".txt") and "node_modules" not in f.parts \
                    and ".test." not in f.name:          # a test of the move names the old address on purpose (MovedTo.test.tsx)
                for i, line in enumerate(f.read_text(errors="ignore").splitlines(), 1):
                    if old.search(line) and "MovedTo" not in line and '"dcf": "/dcf-calculator"' not in line:
                        found.append(f"{f.relative_to(ROOT)}:{i}")
    assert not found, found
