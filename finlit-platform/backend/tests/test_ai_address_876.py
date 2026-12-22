"""Task #876 (seen 20 Dec 2026): opening https://finlitventures.com/ai showed "Page not found" (a true 404 from the server). /ai now answers a 301 to
/?ask=1 (its query kept, so /ai?q=... carries a question), the home page opens with FinLit AI's panel open as the header's button does (frontend
AssistantLauncher, tested in frontend/src/components/aiDeepLink876.test.tsx), and the address is never listed in the sitemap."""
from datetime import date

from finlit import seo
from test_seo import BASE, site  # noqa: F401  (the crawler-page app with a made-up database)


def test_ai_is_a_known_address_that_opens_the_panel():
    assert seo.is_known("/ai") is True and seo.is_known("/ai/") is True
    assert seo.redirect_for("/ai") == "/?ask=1"
    assert seo.redirect_for("/ai", "q=What%20is%20P%2FE") == "/?ask=1&q=What%20is%20P%2FE"
    assert seo.redirect_for("/aix") is None and seo.is_known("/aix") is False
    xml = seo.sitemap_xml(BASE, [], date(2026, 12, 22))
    assert f"<loc>{BASE}/ai</loc>" not in xml


async def test_the_server_answers_301_not_404(site):  # noqa: F811
    for path, to in (("/ai", "/?ask=1"), ("/ai?q=What%20is%20ROE", "/?ask=1&q=What%20is%20ROE")):
        for r in (await site.get(path, follow_redirects=False), await site.head(path, follow_redirects=False)):
            assert r.status_code == 301 and r.headers["location"] == to, path
