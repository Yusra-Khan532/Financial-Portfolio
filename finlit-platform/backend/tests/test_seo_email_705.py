"""Task #705: the live audit of 13 Dec 2026 found /contact, /legal/privacy and /legal/terms linking to /cdn-cgi/l/email-protection (404 to crawlers).
Cloudflare's email obfuscation rewrote the address in the crawler text into "[email protected]" and that link, with a value that changed on every
answer (so Googlebot and GPTBot were told the pages differ). Cloudflare leaves anything between <!--email_off--> and <!--/email_off--> alone, so the
crawler text goes into the page between them and the address reaches crawlers and AI answers as written."""
from pathlib import Path

from finlit import seo

BASE = "https://finlitventures.com"
INDEX = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text()


def test_every_page_with_the_address_keeps_it_inside_email_off():
    for path in ("contact", "legal/privacy", "legal/terms"):
        page = seo.inject(INDEX, seo.render_static(BASE, path))
        root = page[page.index('<div id="root">'):]
        assert root.startswith('<div id="root"><!--email_off-->'), path
        inside = root[len('<div id="root"><!--email_off-->'):root.index("<!--/email_off-->")]
        assert seo.CONTACT_EMAIL in inside, path                           # the address is written out, between the two comments
        assert seo.CONTACT_EMAIL not in root[root.index("<!--/email_off-->"):], path


def test_any_page_is_wrapped_once_and_the_shell_is_otherwise_unchanged():
    r = seo.render_static(BASE, "screener")
    page = seo.inject(INDEX, r)
    assert page.count("<!--email_off-->") == 1 and page.count("<!--/email_off-->") == 1
    assert f'<div id="root"><!--email_off-->{r.body}<!--/email_off--></div>' in page
    assert "<!--email_off-->" not in page[:page.index("</head>")]          # the head (title, tags, JSON-LD) is not touched


def test_no_body_no_comments():
    r = seo.render_static(BASE, "screener")
    page = seo.inject(INDEX, seo.Rendered(r.status, r.head, "", r.robots, r.title))
    assert "email_off" not in page and '<div id="root"></div>' in page
