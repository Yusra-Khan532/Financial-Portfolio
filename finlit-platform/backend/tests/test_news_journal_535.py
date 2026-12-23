"""Task #535: the FinLit News Journal (finlit/newsjournal.py): world and market news posts written by the FinLit team, shown on /news/journal beside
the live exchange feed. Nothing is seeded: a post is shown only once an administrator publishes it, never without a dated https source, never with
advice wording; the body's Markdown is rendered escape-first so no markup a writer types reaches the page. The posts here are made up for the test
(example.com sources) and exist only in the test database."""
import html.parser
import time
from datetime import date
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from finlit import newsjournal as N
from finlit import seo
from finlit.web import mount_frontend
from test_auth import anon, app, make_admin, signed_in  # noqa: F401  (fixtures and helpers)
from test_integration import ingested, store  # noqa: F401  (fixtures)
from test_seo import every_sitemap  # noqa: E402

pytestmark = pytest.mark.integration
BASE = "https://finlitventures.com"
INDEX = (Path(__file__).resolve().parents[2] / "frontend" / "index.html").read_text()
SUMMARY = ("Central banks in three large economies kept their policy rates unchanged this week, and bond yields moved within a narrow range "
           "as traders waited for the next inflation figures.")                                   # 29 words
BODY = "\n\n".join([
    "## What happened",
    "The central banks of the United States, the euro area and Japan each left their policy rates where they were at meetings held this week. "
    "Each statement repeated that the next decision would depend on inflation and jobs figures due over the coming weeks.",
    "- Ten-year yields moved less than ten basis points over the week.",
    "- The rupee traded in a narrow band against the dollar.",
    "## Why it matters for India",
    "Indian bond yields usually take their cue from global rates, and the Reserve Bank of India's next policy meeting is scheduled for "
    "later this month, according to its published calendar ([RBI calendar](https://example.com/rbi-calendar)).",
])
SRC = [{"title": "Example central bank statement", "url": "https://example.com/statement", "publisher": "Example Central Bank", "date": "2026-12-03"}]


def post(**kw):
    out = {"title": "Central banks hold rates steady as yields stay range-bound", "summary": SUMMARY, "body": BODY, "region": "Global",
           "tags": ["Rates", "Bonds"], "sources": SRC, "author": "FinLit News Desk", "status": "draft"}
    out.update(kw)
    return out


async def admin(app):
    from finlit.auth import crypto
    a = await make_admin(app, "journal-editor@example.com")
    secret = (await a.post("/api/me/mfa/setup")).json()["secret"]
    assert (await a.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return a


async def _wipe(app):
    async with app.state.store.pool.acquire() as conn:
        await conn.execute("DELETE FROM news_journal_posts")


class _Tags(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags, self.attrs = set(), []

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        self.attrs += [(tag, k, v) for k, v in attrs]


# ------------------------------------------------------------------ the Markdown renderer: no XSS

def test_markdown_renders_the_small_set_and_escapes_everything_else():
    md = ("# Title <script>alert(1)</script>\nA line with **bold**, *italic* and [a source](https://example.com/a?b=1&c=2).\n"
          "<img src=x onerror=alert(1)> <iframe src=https://evil.example></iframe>\n[click](javascript:alert(1)) [data](data:text/html,hi) "
          "[http](http://example.com) [quote](https://example.com/\" onmouseover=\"alert(1))\n\n- one\n- two\n1. first\n> a quote\n---\n### Small")
    out = N.render_markdown(md)
    p = _Tags()
    p.feed(out)
    assert p.tags <= {"h2", "h3", "p", "strong", "em", "a", "ul", "ol", "li", "blockquote", "hr"}, p.tags     # no script, img, iframe, h1
    for tag, k, v in p.attrs:                                                                                # links only, https only, no handlers
        assert tag == "a" and k in ("href", "target", "rel"), (tag, k)
        if k == "href":
            assert v.startswith("https://") and '"' not in v and " " not in v, v
    hrefs = [v for t, k, v in p.attrs if k == "href"]
    assert hrefs[0] == "https://example.com/a?b=1&c=2" and not any("javascript" in h or h.startswith(("data:", "http:")) for h in hrefs)
    assert "&lt;script&gt;" in out and "&lt;img" in out and "onerror" not in out.replace("onerror=alert(1)&gt;", "")   # shown as text, never as markup
    assert 'rel="noopener noreferrer nofollow"' in out and "<h2>Title" in out and "<h3>Small</h3>" in out
    assert "<ul><li>one</li><li>two</li></ul><ol><li>first</li></ol><blockquote><p>a quote</p></blockquote><hr>" in out
    assert N.plain_text("**b** [x](https://example.com) ## no\n## Head\n- item") == "b x ## no\nHead\nitem"


def test_hostile_bodies_render_fast():
    """The patterns a slow regular expression would choke on (CodeQL's polynomial-regex cases) finish at once."""
    import time
    for bad in ("#" + " " * 30000 + "x", "* " + " " * 30000, "1. " + " " * 30000, "[" * 30000, "[\\" * 15000, "\t" * 30000 + "x\n",
                "-" * 30000 + " x", "**" * 15000, "[a](" + "(" * 30000,
                "\t\xa0" * 15000, "*\t!" + "\t\xa0" * 15000, "#" * 30000 + " x", "1" * 30000 + ". x"):
        # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
        t = time.thread_time()
        N.render_markdown(bad)
        N.plain_text(bad)
        N._clean(N.PostIn(**post(body=bad)))
        assert time.thread_time() - t < 1.0, bad[:12]


# ------------------------------------------------------------------ the rules that keep a post off the page

def test_the_rules_that_keep_a_post_unpublished():
    ok = N.PostIn(**post())
    assert N.words(SUMMARY) == 29 and N.problems(ok) == []
    has = lambda kw, words: any(words in p for p in N.problems(N.PostIn(**post(**kw))))   # noqa: E731
    assert has({"sources": []}, "at least one source")                                                   # never without a source
    assert has({"sources": [{"title": "A report", "url": "https://example.com/r"}]}, "at least one source")   # the source needs its date
    assert has({"sources": [{"title": "A report", "url": "http://example.com/r", "date": "2026"}]}, "https://")
    assert has({"summary": "Too short."}, "The summary is 2 words")
    assert has({"body": "A short body."}, "The body is 3 words")
    assert has({"author": ""}, "writer's name")
    assert has({"region": "Mars"}, "Choose a region")
    assert has({"title": "Short"}, "The title is 5 characters")
    assert has({"tags": ["a", "b", "c", "d", "e", "f", "g"]}, "At most 6 tags")
    for advice in ("Investors should buy banks now.", "This is a strong buy.", "Our top picks for 2027.", "The stock looks undervalued.", "Time to sell IT."):
        assert has({"body": BODY + "\n\n" + advice}, "reads as advice"), advice
    # market nouns that only describe what happened are not advice
    assert N.problems(N.PostIn(**post(body=BODY + "\n\nA global sell-off followed, and two companies announced share buybacks."))) == []


# ------------------------------------------------------------------ the API

async def test_admin_routes_need_an_administrator_with_mfa(app, anon):  # noqa: F811
    for method, path in (("get", "/api/admin/news-journal"), ("post", "/api/admin/news-journal"), ("put", "/api/admin/news-journal/1"),
                         ("delete", "/api/admin/news-journal/1"), ("post", "/api/admin/news-journal/preview")):
        assert (await getattr(anon, method)(path)).status_code in (401, 403, 422), path
    member = await signed_in(app, "member535@example.com")
    assert (await member.get("/api/admin/news-journal")).status_code == 403
    assert (await member.post("/api/admin/news-journal", json=post(status="published"))).status_code == 403


async def test_write_publish_edit_unpublish_remove_and_what_a_reader_sees(app, anon):  # noqa: F811
    await _wipe(app)
    a = await admin(app)
    # empty: the list says why, never a blank
    r = await anon.get("/api/news-journal")
    assert r.status_code == 200 and r.json()["items"] == [] and r.json()["total"] == 0 and r.json()["note"].startswith("No journal posts yet")
    assert "not investment advice" in r.json()["disclaimer"] and "max-age" in r.headers["cache-control"]
    # a draft is saved with its open problems, and nobody sees it
    d = await a.post("/api/admin/news-journal", json=post(sources=[]))
    assert d.status_code == 200, d.text
    draft = d.json()
    assert draft["status"] == "draft" and any("source" in p for p in draft["problems"]) and draft["slug"] == "central-banks-hold-rates-steady-as-yields-stay-range-bound"
    assert draft["publishedAt"] is None and draft["slugLocked"] is False
    assert (await anon.get("/api/news-journal")).json()["items"] == []
    assert (await anon.get(f"/api/news-journal/{draft['slug']}")).status_code == 404
    # publishing without a source is refused, with the reason
    no = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(sources=[], status="published"))
    assert no.status_code == 422 and "source" in no.json()["detail"]["detail"] and no.json()["detail"]["problems"]
    # with a dated source it is published
    ok = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(status="published", slug=draft["slug"]))
    assert ok.status_code == 200 and ok.json()["status"] == "published" and ok.json()["problems"] == [] and ok.json()["publishedAt"]
    first_published = ok.json()["publishedAt"]
    # a second post, India, published straight away
    two = await a.post("/api/admin/news-journal", json=post(title="Rupee steadies after a week of foreign outflows", region="India", status="published"))
    assert two.status_code == 200, two.text
    # the reader's list: newest first, cards only (no body), the region counts for the chips
    lst = (await anon.get("/api/news-journal")).json()
    assert [i["slug"] for i in lst["items"]] == ["rupee-steadies-after-a-week-of-foreign-outflows", draft["slug"]] and lst["total"] == 2 and "note" not in lst
    assert set(lst["items"][0]) == {"id", "slug", "title", "summary", "region", "tags", "author", "publishedAt", "updatedAt", "sourceCount", "readMinutes"}
    assert lst["regions"] == [["India", 1], ["Global", 1]]
    assert [i["region"] for i in (await anon.get("/api/news-journal?region=India")).json()["items"]] == ["India"]
    # one post: the rendered body (safe HTML), the sources with their dates, the writer
    one = (await anon.get(f"/api/news-journal/{draft['slug']}")).json()
    assert one["bodyHtml"].startswith("<h2>What happened</h2>") and '<a href="https://example.com/rbi-calendar"' in one["bodyHtml"]
    assert one["sources"] == SRC and one["author"] == "FinLit News Desk" and "not investment advice" in one["disclaimer"]
    # the address is fixed once published, so links keep working
    moved = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(status="published", slug="another-address"))
    assert moved.status_code == 409 and moved.json()["detail"]["status"] == "slug_locked"
    # a second post cannot take the same address
    dup = await a.post("/api/admin/news-journal", json=post())
    assert dup.status_code == 409 and dup.json()["detail"]["status"] == "slug_taken"
    # an edit keeps the first publication time and moves "updated"
    edited = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(status="published", summary=SUMMARY + " Markets were quiet."))
    assert edited.status_code == 200 and edited.json()["publishedAt"] == first_published and edited.json()["updatedAt"] >= first_published
    # taken down: gone for the reader at once; put back: the same address and first date
    down = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(status="draft"))
    assert down.status_code == 200 and (await anon.get(f"/api/news-journal/{draft['slug']}")).status_code == 404
    assert [i["slug"] for i in (await anon.get("/api/news-journal")).json()["items"]] == ["rupee-steadies-after-a-week-of-foreign-outflows"]
    back = await a.put(f"/api/admin/news-journal/{draft['id']}", json=post(status="published"))
    assert back.json()["slug"] == draft["slug"] and back.json()["publishedAt"] == first_published
    # the Console's list has drafts too, with what is left to fix; the preview renders without saving
    al = (await a.get("/api/admin/news-journal")).json()
    assert len(al["items"]) == 2 and al["regions"][0] == "India" and al["summaryWords"] == [15, 60]
    pv = (await a.post("/api/admin/news-journal/preview", json={"body": "Hi <b>there</b> **you**", "title": "x"})).json()
    assert pv["html"] == "<p>Hi &lt;b&gt;there&lt;/b&gt; <strong>you</strong></p>" and pv["problems"]
    # removed: gone everywhere
    assert (await a.delete(f"/api/admin/news-journal/{two.json()['id']}")).status_code == 200
    assert (await a.delete(f"/api/admin/news-journal/{two.json()['id']}")).status_code == 404
    assert (await anon.get("/api/news-journal/rupee-steadies-after-a-week-of-foreign-outflows")).status_code == 404
    # every change is in the audit log
    async with app.state.store.pool.acquire() as conn:
        actions = {r["action"] for r in await conn.fetch("SELECT action FROM audit_events WHERE action LIKE 'news_journal.%'")}
    assert {"news_journal.add", "news_journal.publish", "news_journal.edit", "news_journal.unpublish", "news_journal.delete"} <= actions
    # odd addresses are a plain 404
    assert (await anon.get("/api/news-journal/..%2Fetc")).status_code == 404
    await _wipe(app)


# ------------------------------------------------------------------ search engines: the journal page, each published post, the sitemap

def test_the_journal_is_a_public_page_and_a_post_address_needs_a_lookup():
    assert "news/journal" in seo.PUBLIC and seo.is_known("news/journal") is True and not seo.is_private("news/journal")
    assert seo.is_known("news/journal/central-banks-hold-rates") is None                       # answered only while the post is published
    for bad in ("news/journal/Bad_Slug", "news/journal/a/b", "news/other"):
        assert seo.is_known(bad) is False, bad
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 5), journal=(("central-banks-hold-rates", date(2026, 12, 4)), ("Bad Slug", None)))
    assert f"<loc>{BASE}/news/journal</loc>" in xml
    assert f"<url><loc>{BASE}/news/journal/central-banks-hold-rates</loc><lastmod>2026-12-04</lastmod>" in xml and "Bad Slug" not in xml


async def test_crawlers_get_a_published_post_and_a_404_for_a_draft(app, anon):  # noqa: F811
    await _wipe(app)
    a = await admin(app)
    pub = (await a.post("/api/admin/news-journal", json=post(status="published"))).json()
    await a.post("/api/admin/news-journal", json=post(title="A draft nobody should see yet", status="draft"))
    site = FastAPI()
    site.state.settings, site.state.store = app.state.settings, app.state.store
    import tempfile
    with tempfile.TemporaryDirectory() as tmp:
        (Path(tmp) / "index.html").write_text(INDEX)
        assert mount_frontend(site, Path(tmp))
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=site), base_url="http://test") as c:
            r = await c.get(f"/news/journal/{pub['slug']}")
            assert r.status_code == 200 and r.headers.get("x-robots-tag") is None
            t = r.text
            assert "<title>Central banks hold rates steady as yields stay range-bound | FinLit</title>" in t   # a long title drops "News Journal" to stay short
            assert '"@type": "NewsArticle"' in t and '"datePublished"' in t and '"author": {"@type": "Person", "name": "FinLit News Desk"}' in t
            assert "Indian bond yields usually take their cue from global rates" in t and "Example central bank statement" in t and "2026-12-03" in t
            assert "By FinLit News Desk · Published" in t and "not investment advice" in t
            assert (await c.get("/news/journal/a-draft-nobody-should-see-yet")).status_code == 404
            assert (await c.get("/news/journal/no-such-post")).status_code == 404
            j = await c.get("/news/journal")
            assert j.status_code == 200 and "<h1>FinLit News Journal</h1>" in j.text
            await app.state.store.redis.delete(seo.SITEMAP_KEY, seo.SITEMAP_LAST_KEY)
            sm = (await every_sitemap(c))
            assert f"/news/journal/{pub['slug']}</loc>" in sm and "a-draft-nobody" not in sm
    await _wipe(app)
