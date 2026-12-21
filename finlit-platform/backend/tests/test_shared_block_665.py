"""Task #665 (S5, the shared block shorter): the block every crawler page ends with keeps its links to every part of the site and drops the words around
them, so a page's own text is most of what it says. Before, the block was about 1,240 words (each page's one-line summary beside its link)."""
import re

from finlit import seo

BASE = "https://finlitventures.com"
SHARED = "<h2>What you can do on FinLit</h2>"
WORD = re.compile(r"\b\w[\w'-]*\b")


def words(html: str) -> int:
    return len(WORD.findall(re.sub(r"<[^>]+>", " ", html)))


def pages():
    return [p for p in seo.PUBLIC if p not in ("blog", "mcp")]   # those two have their own builders


def split(p: str):
    body = seo.render_static(BASE, p).body
    i = body.index(SHARED)
    return body[:i], body[i:], body


def test_the_block_is_short_and_comes_after_the_page_s_own_text():
    for p in pages():
        own, block, _ = split(p)
        assert words(block) <= 300, (p, words(block))   # 244-276 on 13 Dec 2026, from about 1,240
        assert words(own) >= 200, (p, words(own))


def test_every_part_of_the_site_is_still_linked_from_every_page():
    hubs = {"/" + k for k, pg in seo.PUBLIC.items() if k and pg.index and not k.startswith("legal/")}
    companies = {f"/stocks/{sym}" for _, sym in seo.POPULAR}
    for p in pages():
        _, _, body = split(p)
        hrefs = set(re.findall(r'href="([^"]+)"', body))
        assert hubs - {"/" + p} <= hrefs, (p, sorted(hubs - {"/" + p} - hrefs))
        assert companies <= hrefs, p


def test_pages_that_share_a_name_are_both_linked():
    _, block, body = split("about")
    assert 'href="/pricing">Plans and pricing</a>' in block   # /plans is in the menu as "Plans"; /pricing keeps its own link
    assert 'href="/plans"' in body
    own, block, _ = split("glossary")                            # the glossary's own text links the term "FinLit Prism"
    assert 'href="/glossary/finlit-prism">FinLit Prism</a>' in own and 'href="/prism">The FinLit Prism page</a>' in block


def test_the_block_repeats_no_link_text_or_address_of_the_page():
    link = re.compile(r'<a href="([^"]+)"[^>]*>([^<]+)</a>')
    for p in pages():
        own, block, _ = split(p)
        above = link.findall(own)
        taken = {h for h, _ in above} | {t.lower() for _, t in above}
        mine = link.findall(block)
        for h, t in mine:
            assert h not in taken and t.lower() not in taken, (p, h, t)
        assert len({h for h, _ in mine}) == len(mine) and len({t.lower() for _, t in mine}) == len(mine), p


def test_the_block_carries_no_page_summaries():
    _, block, _ = split("sip-calculator")
    for k, pg in seo.PUBLIC.items():
        if k and k != "sip-calculator" and pg.index and not k.startswith("legal/"):
            assert pg.intro not in block, k            # each page's summary is on that page, not on every page
    assert " on FinLit</a>" not in block and "share analysis</a>" not in block


def test_reading_the_page_s_links_stays_fast_on_odd_text():
    import time
    for odd in ("<a " * 20000, '<a href=""' * 20000, "<a href=" + '"x"' * 20000):
        # this thread's own CPU time, not the wall clock: a busy CI runner cannot fail it, a slow (polynomial) pattern still does (CI, 21 Dec 2026)
        t = time.thread_time()
        seo._body("Example", ["Text."], seo.NAV, "about", lead=odd)
        assert time.thread_time() - t < 2, odd[:12]          # the parser reads it once; a regular expression took polynomial time (CodeQL)


def test_link_texts_are_read_as_people_see_them():
    assert seo._links_in('<p><a href="/learn/fno-academy">F&amp;O <b>Academy</b></a></p>') == [("/learn/fno-academy", "F&O Academy")]
    body = seo._body("Example", ["Text."], seo.NAV, "about", lead='<p><a href="/learn">F&amp;O Academy</a></p>')
    assert body.count(">F&amp;O Academy</a>") == 1 and 'href="/learn/fno-academy">The F&amp;O Academy page</a>' in body
