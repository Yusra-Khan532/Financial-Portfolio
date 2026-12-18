"""Task #707 (live audit, 13 Dec 2026): /discover/themes answered 200 with its own canonical, the title "Discover | FinLit" and 17 words of its own, and
it was not in the sitemap. It is Discover's Themes view, which the site writes as /discover (frontend discovery/model.ts pathOf), so it was a thin copy
of /discover. It now answers a 301 to /discover with its query string kept (the table's filters and sort mean the same there). A theme's own page
(/discover/themes/<slug>) and the other views stay."""
from finlit import seo
from test_seo import site  # noqa: F401  (the crawler-page app with a made-up database)


def test_the_bare_themes_address_opens_discover_with_its_query():
    assert seo.redirect_for("/discover/themes") == "/discover"
    assert seo.redirect_for("/discover/themes/") == "/discover"
    assert seo.redirect_for("/discover/themes", "q=Example&sort=name") == "/discover?q=Example&sort=name"


def test_a_theme_and_the_other_views_stay():
    for p in ("/discover", "/discover/themes/ai-and-genai", "/discover/sectors", "/discover/changes", "/discover/companies"):
        assert seo.redirect_for(p) is None, p


def test_the_ipo_moves_still_join_their_query_after_the_view():
    assert seo.redirect_for("/ipo/all", "board=sme") == "/ipo?view=all&board=sme"
    assert seo.redirect_for("/deals", "view=now&q=x") == "/markets/block-bulk-deals?q=x"   # task #751 E1: the deals' Markets page


async def test_the_server_answers_301(site):
    for path, to in (("/discover/themes", "/discover"), ("/discover/themes?q=Example", "/discover?q=Example")):
        for r in (await site.get(path, follow_redirects=False), await site.head(path, follow_redirects=False)):
            assert r.status_code == 301 and r.headers["location"] == to, path
