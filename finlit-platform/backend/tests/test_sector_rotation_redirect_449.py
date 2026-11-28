"""Task #449, the Gold check of 29 Nov 2026: /sector-rotation was a 404, while the stock page's "Open Sector Rotation" link (task #390, PR #963) pointed
there. The page lives at /sectors/rotation; the old address now answers a 301 to it and is never listed in the sitemap."""
from datetime import date

from finlit import seo


def test_sector_rotation_moves_to_sectors_rotation():
    assert seo.redirect_for("/sector-rotation") == "/sectors/rotation"
    assert seo.redirect_for("/sector-rotation/") == "/sectors/rotation"
    assert seo.is_known("/sector-rotation") is True
    assert seo.redirect_for("/sectors/rotation") is None          # the page itself is not redirected
    assert seo.redirect_for("/learn/sector-rotation") is None     # nor the guide


def test_the_sitemap_does_not_list_the_old_address():
    xml = seo.sitemap_xml("https://finlitventures.com", [], date(2026, 11, 29))
    assert "https://finlitventures.com/sector-rotation<" not in xml
