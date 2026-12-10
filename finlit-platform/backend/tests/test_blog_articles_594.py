"""Task #594 (Chinmay, 7 Dec 2026: "add this in blog section", the blog handoff): the server's side of the blog.

Each article answers with the handoff's own head (title, description, canonical without a trailing slash, Open Graph and Twitter tags with its own
share image, and the three JSON-LD blocks: Article or Report, BreadcrumbList, FAQPage) and a crawler copy of its words; the blog home lists every
article; the sitemap carries them; the server's copy of the articles is the page's own; and the newsletter box puts an address on the mail list
without ever undoing an unsubscribe. Information only, not investment advice."""
import json
import os
import re
from datetime import date

import pytest

from finlit import mailer, seo
from finlit.blog_articles import ARTICLES, BLOG_UPDATED
from test_auth import app, new_client  # noqa: F401
from test_integration import ingested, make_settings, store  # noqa: F401

BASE = "https://finlitventures.com"
FRONT = os.path.join(os.path.dirname(__file__), "..", "..", "frontend")
SLUGS = ("rbi-repo-rate-hike-december-2026", "sip-stoppage-ratio-october-2026", "gold-silver-etf-inflows-2026", "what-is-repo-rate")


def ld_blocks(head: str):
    return [json.loads(x.replace("<\\/", "</")) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', head, flags=re.S)]


def test_the_four_articles_of_the_handoff_are_there():
    assert sorted(a["slug"] for a in ARTICLES) == sorted(SLUGS)
    assert BLOG_UPDATED == max(a["date"] for a in ARTICLES)


@pytest.mark.parametrize("slug", SLUGS)
def test_each_article_has_its_own_head_and_the_three_json_ld_blocks(slug):
    a = seo.blog_article(slug)
    r = seo.render_generic(BASE, f"blog/{slug}")
    assert r.status == 200 and r.robots == "index"
    assert r.head.count("<title>") == 1 and f"<title>{a['seoTitle']} | FinLit</title>" in r.head.replace("&#x27;", "'")
    assert f'<link rel="canonical" href="{BASE}/blog/{slug}">' in r.head          # the live address, no trailing slash
    assert f'<meta property="og:image" content="{BASE}/blog/og/{slug}.png">' in r.head and f'<meta name="twitter:image" content="{BASE}/blog/og/{slug}.png">' in r.head
    assert '<meta property="og:type" content="article">' in r.head and "article:published_time" in r.head
    kinds = [b["@type"] for b in ld_blocks(r.head)]
    assert kinds == ["Report" if a["type"] == "report" else "Article", "BreadcrumbList", "FAQPage"]
    art, crumbs, faq = ld_blocks(r.head)
    assert art["headline"] == a["title"] and art["mainEntityOfPage"] == f"{BASE}/blog/{slug}" and art["citation"] == [s["url"] for s in a["sources"]]
    assert [x["name"] for x in crumbs["itemListElement"]] == ["Home", "Blog", a["cat"], a["title"]]
    assert [q["name"] for q in faq["mainEntity"]] == [f["q"] for f in a["faq"]]
    # one h1, and the crawler reads the article's own words: every section heading, the questions, the sources and the disclaimer
    assert r.body.count("<h1>") == 1
    for sec in a["sections"]:
        assert seo._e(sec["heading"]) in r.body
    assert all(seo._e(s["url"]) in r.body for s in a["sources"])
    assert "not a recommendation to buy, sell or hold" in r.body


@pytest.mark.parametrize("slug", SLUGS)
def test_the_handoffs_own_address_with_a_trailing_slash_opens_the_same_article(slug):
    # the PDFs, their QR codes and the RSS readers of the handoff's build point at /blog/<slug>/: the server reads it as /blog/<slug>
    p = seo.clean(f"/blog/{slug}/")
    assert p == f"blog/{slug}" and seo.is_known(p) is True
    assert f'<link rel="canonical" href="{BASE}/blog/{slug}">' in seo.render_generic(BASE, p).head


def test_a_post_from_the_content_screen_keeps_the_generic_head():
    r = seo.render_generic(BASE, "blog/a-post-from-the-admin")
    assert r.title == "Blog | FinLit" and "/blog/og/" not in r.head


def test_the_blog_home_lists_every_article_with_the_handoffs_title():
    r = seo.render_static(BASE, "blog")
    assert r.title == "FinLit Blog: Investing Explained in Plain Language"
    blog, crumbs = ld_blocks(r.head)
    assert blog["@type"] == "Blog" and sorted(p["url"] for p in blog["blogPost"]) == sorted(f"{BASE}/blog/{s}" for s in SLUGS)
    assert all(f'href="/blog/{s}"' in r.body for s in SLUGS) and 'href="https://finlitventures.com/blog/rss.xml"' in r.head


def test_the_sitemap_carries_each_article_dated_by_its_publishing_day():
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 10))
    for a in ARTICLES:
        assert f"<loc>{BASE}/blog/{a['slug']}</loc><lastmod>{a['date']}</lastmod>" in xml


def test_the_servers_copy_is_the_pages_own():
    path = os.path.join(FRONT, "src", "content", "blog594", "articles.json")
    if not os.path.exists(path):
        pytest.skip("the website's files are not in this checkout")
    page = {a["slug"]: a for a in json.load(open(path, encoding="utf-8"))["articles"]}
    for a in ARTICLES:
        for k, v in a.items():
            assert page[a["slug"]][k] == v, (a["slug"], k)
    for s in SLUGS:   # the share image and the PDF each article points to are served
        assert os.path.exists(os.path.join(FRONT, "public", "blog", "og", f"{s}.png")) and os.path.exists(os.path.join(FRONT, "public", "blog", "pdf", f"{s}.pdf"))
    rss = open(os.path.join(FRONT, "public", "blog", "rss.xml"), encoding="utf-8").read()
    assert all(f"<link>{BASE}/blog/{s}</link>" in rss for s in SLUGS)


@pytest.mark.integration
async def test_the_newsletter_box_adds_an_address_and_never_undoes_an_unsubscribe(app):  # noqa: F811
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("TRUNCATE mail_sends, mail_campaigns, mail_contacts RESTART IDENTITY CASCADE")
        await conn.execute("INSERT INTO mail_contacts (email, source, status, unsubscribed_at) VALUES ('gone@example.com', 'Old list', 'unsubscribed', now())")
    await app.state.store.redis.flushdb()
    async with new_client(app) as c:
        assert (await c.post("/api/mail/subscribe", json={"email": "abc"})).status_code == 422
        assert (await c.post("/api/mail/subscribe", json={"email": "someone@gmial.com"})).status_code == 422     # a misspelt mail domain
        r = await c.post("/api/mail/subscribe", json={"email": "Reader@Example.com"})
        assert r.status_code == 200 and r.json() == {"status": "subscribed"}
        again = await c.post("/api/mail/subscribe", json={"email": "gone@example.com"})
        assert again.status_code == 200 and again.json() == r.json()        # the same answer: nobody learns who is on the list
        for _ in range(3):
            await c.post("/api/mail/subscribe", json={"email": "more@example.com"})
        assert (await c.post("/api/mail/subscribe", json={"email": "sixth@example.com"})).status_code == 429   # five an hour from one visitor
    async with app.state.store.pool.acquire() as conn:
        rows = {r["email"]: (r["source"], r["status"]) for r in await conn.fetch("SELECT email, source, status FROM mail_contacts")}
    assert rows["reader@example.com"] == (mailer.BLOG_LIST, "active")
    assert rows["gone@example.com"] == ("Old list", "unsubscribed")
    assert "sixth@example.com" not in rows
