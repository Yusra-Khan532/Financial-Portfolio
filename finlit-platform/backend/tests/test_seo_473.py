"""Task #473: a fund's full list of plans and similar funds (/funds/<code>/similar) is a real address (no 404), kept out of search results and of the sitemap."""
from datetime import date

from finlit import seo
from finlit.visits import page_of

BASE = "https://finlitventures.com"


def test_the_similar_list_of_a_fund_is_a_known_address():
    assert seo.is_known("funds/122639/similar") is True
    assert seo.is_known("/funds/122639/similar/") is True
    assert seo.is_known("funds/x/similar") is True   # like /funds/<anything>: the app says when a code does not exist
    for bad in ("funds/122639/other", "funds/122639/similar/more"):
        assert seo.is_known(bad) is False, bad


def test_it_is_served_with_a_real_head_and_noindex():
    r = seo.render_generic(BASE, "funds/122639/similar")
    assert r.status == 200 and r.robots == "noindex"
    assert "All plans and similar funds" in r.title
    assert 'content="noindex, nofollow"' in r.head and "canonical" not in r.head


def test_it_is_counted_as_a_page_view_and_not_in_the_sitemap():
    assert page_of("/funds/122639/similar") == "/funds/122639/similar"
    xml = seo.sitemap_xml(BASE, [], date(2026, 11, 28), funds=((122639, None),))
    assert "similar" not in xml
