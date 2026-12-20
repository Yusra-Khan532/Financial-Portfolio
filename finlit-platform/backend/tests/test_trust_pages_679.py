"""Task #679 (search pipeline S11): the trust pages of a money site, /editorial-policy, /corrections and /data-sources, which answered 404 on 12 Dec 2026.

Their words live once for people (frontend/src/content/trust.json, read by frontend/src/pages/Trust.tsx) and once for crawlers and the Markdown copies
(backend/finlit/trust_pages.json, the same bytes). These tests keep the copies equal, the pages public, in the sitemap, linked from the footer, About,
the Methodology hub and llms.txt, named in the Organization data, and free of advice words."""
import json
import re
from datetime import date
from pathlib import Path

from finlit import seo, seo_md, seo_pages
from test_seo import BASE
from test_seo_pages_665 import ADVICE, HYPE, OK

ROOT = Path(__file__).resolve().parents[2]
FRONT = ROOT / "frontend" / "src"
PAGES = ("editorial-policy", "corrections", "data-sources")


def test_the_crawler_copy_is_the_page_s_own_words_byte_for_byte():
    assert (ROOT / "backend" / "finlit" / "trust_pages.json").read_bytes() == (FRONT / "content" / "trust.json").read_bytes()
    assert set(seo_pages.TRUST["pages"]) == set(PAGES)


def test_each_page_is_public_with_its_own_head_and_is_in_the_sitemap():
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 18))
    for p in PAGES:
        pg, src = seo.PUBLIC[p], seo_pages.TRUST["pages"][p]
        assert seo.is_known(p) and pg.index and not seo.is_private(p), p
        assert len(pg.title) <= 60 and pg.title.endswith("| FinLit"), p
        assert 120 <= len(pg.description) <= 160 and pg.description == src["description"], p
        assert pg.h1 == src["h1"] and pg.intro == src["lead"], p
        assert f"<loc>{BASE}/{p}</loc>" in xml, p
        r = seo.render_static(BASE, p)
        assert r.status == 200 and r.robots == "index" and f'<link rel="canonical" href="{BASE}/{p}">' in r.head, p
        assert f"<title>{seo._e(pg.title)}</title>" in r.head and f"<h1>{seo._e(pg.h1)}</h1>" in r.body, p
        blocks = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head, re.S)]
        assert blocks[0]["@type"] == "BreadcrumbList" and blocks[0]["itemListElement"][-1]["item"] == f"{BASE}/{p}", p


def test_crawlers_read_every_card_and_every_link_people_see():
    for p in PAGES:
        src, body = seo_pages.TRUST["pages"][p], seo.render_static(BASE, p).body
        own = seo_md.own_part(body)
        assert seo._e(src["answer"]) in own, p
        for s in src["sections"]:
            assert f"<h2>{seo._e(s['heading'])}</h2>" in own, (p, s["heading"])
            for line in s["lines"]:
                assert f"<p>{seo._e(line)}</p>" in own, (p, line[:40])
        for link in src["see"] + [x for x in seo_pages.TRUST["links"] if x["to"] != "/" + p]:
            assert f'<a href="{link["to"]}">' in own, (p, link["to"])
            assert seo.is_known(link["to"].strip("/")) and seo.PUBLIC[link["to"].strip("/")].index, link["to"]   # every link opens for every visitor


def test_each_page_has_a_markdown_copy_with_its_words():
    for p in PAGES:
        assert seo_md.copied(p) and seo_md.page_of(f"{p}.md") == p
        r = seo.render_static(BASE, p)
        md = seo_md.to_markdown(r.body, BASE, seo_md.canonical_of(r.head))
        src = seo_pages.TRUST["pages"][p]
        assert f"# {src['h1']}" in md and src["sections"][0]["heading"] in md and src["sections"][-1]["lines"][-1] in md, p


def test_describe_never_advise_on_every_word_of_the_trust_pages():
    t = seo_pages.TRUST
    words = [t["note"]] + [a["text"] for a in t["about"]]
    for pg in t["pages"].values():
        words += [pg["title"], pg["description"], pg["eyebrow"], pg["h1"], pg["lead"], pg["answer"]] + [s["heading"] + " " + " ".join(s["lines"]) for s in pg["sections"]]
    for w in words:
        clean = OK.sub(" ", w)
        assert not ADVICE.search(clean), (ADVICE.search(clean).group(0), w[:80])
        assert not HYPE.search(w), w[:80]
    assert "not investment advice" in t["note"] and "not registered with SEBI or AMFI" in t["note"]


def test_the_data_provider_is_named_only_where_the_site_already_names_it():
    # the provider changes on 20 Dec 2026 (docs/ops/DATA-SOURCE-CUTOVER.md), so the pages name none; the Terms of use say market data providers (task #847)
    text = json.dumps(seo_pages.TRUST)
    assert "FinEdge" not in text and "Upstox" not in text and "/legal/terms" in [x["to"] for x in seo_pages.TRUST["pages"]["data-sources"]["see"]]
    for name in ("NSE", "BSE", "SEBI", "RBI", "MoSPI", "AMFI", "NSDL"):
        assert name in seo_pages.TRUST["pages"]["data-sources"]["answer"], name


def test_organization_names_the_editorial_and_corrections_policies():
    org = seo.organization(BASE, date(2026, 12, 18))[0]
    assert org["publishingPrinciples"] == f"{BASE}/editorial-policy" and org["correctionsPolicy"] == f"{BASE}/corrections"


def test_routed_and_linked_from_the_footer_about_methodology_and_llms_txt():
    app = (FRONT / "App.tsx").read_text(encoding="utf-8")
    for p, comp in zip(PAGES, ("EditorialPolicyPage", "CorrectionsPage", "DataSourcesPage")):
        assert f'<Route path="{p}" element={{<{comp} />}} />' in app, p
    layout = (FRONT / "components" / "Layout.tsx").read_text(encoding="utf-8")
    phone = (FRONT / "components" / "mobile" / "MobileApp.tsx").read_text(encoding="utf-8")
    llms = (ROOT / "frontend" / "public" / "llms.txt").read_text(encoding="utf-8")
    about = (FRONT / "pages" / "About.tsx").read_text(encoding="utf-8")
    assert "TRUST.about.map(" in about and [a["to"] for a in seo_pages.TRUST["about"]] == ["/" + p for p in PAGES]
    hub = [path for title, items in seo_pages.METHOD_HUB if title == "How FinLit publishes" for path, _, _ in items]
    assert hub == ["/" + p for p in PAGES]
    for p, label in zip(PAGES, ("Editorial policy", "Corrections", "Data sources")):
        assert f'<Link to="/{p}">{label}</Link>' in layout and f'<Link to="/{p}">{label}</Link>' in phone, p
        assert f"(https://finlitventures.com/{p})" in llms, p


def test_every_crawler_page_links_the_three_pages():
    for path in ("", "about", "screener", "glossary"):
        body = seo.render_static(BASE, path).body
        block = body.split("<h2>Where the data comes from</h2>", 1)[1].split("</ul>", 1)[0]
        for p in PAGES:
            assert f'<a href="/{p}">' in body, (path, p)                                   # once per page: the block skips a link the page already has
            assert f'<a href="/{p}">' in block or f'<a href="/{p}">' in seo_md.own_part(body), (path, p)
