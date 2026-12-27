"""Task #921: /sectors/<slug> of a sector with too few stocks for a reading today leads (302) to the same sector's page on Discover. Any other address
without a page is a 404 as before, and nothing is built or read from the database for it."""
import json

import pytest

from finlit import sector_api, seo
from finlit import sector_data as sd
from finlit.discovery import api
from test_discover_sector_pages import levels  # noqa: F401 (a fixture)
from test_discover_theme_pages import site  # noqa: F401 (a fixture)

DIVERSIFIED = "/discover/sectors/diversified/diversified"


def group(name, slug, kind="sector", n=3):
    return {"name": name, "slug": slug, "kind": kind, "stocks_counted": n}


@pytest.fixture
def pulse(levels, tmp_path, monkeypatch):  # noqa: F811
    """Sector Pulse's release: Construction and Capital Goods have a reading; the rest is too small, or no sector at all."""
    rel = tmp_path / "release"
    boards = {None: {"rows": [], "too_few_stocks": [group("IT - Hardware", "it-hardware", "industry"), group("Diversified", "diversified-industry", "industry")]},
              "sectors": {"rows": [group("Construction", "construction", n=40), group("Capital Goods", "capital-goods", n=60)],
                          "too_few_stocks": [group("Diversified", "diversified"), group("Forest Materials", "forest-materials"), group("CAPITAL GOODS", "capital-goods-2"),
                                             group("Diversified Metals", "diversified-metals"), group("Healthcare", "healthcare", "industry")]}}
    for show, b in boards.items():
        folder = sector_api._base(rel, show) / "sectors"
        folder.mkdir(parents=True)
        (folder / "_board.json").write_text(json.dumps(b), encoding="utf-8")
    monkeypatch.setattr(sd, "live_release", lambda: rel)
    return levels


async def test_a_sector_too_small_today_leads_to_its_discover_page_for_now(pulse):
    await pulse.get("/api/discovery/board")                  # this process knows Discover's pages
    for q in ("", "?show=sectors", "?show=sectors&utm_source=x"):
        r = await pulse.get("/sectors/diversified" + q, follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == DIVERSIFIED, q          # never for good, and without the query
        assert r.headers["cache-control"] == "private, no-cache", q                      # the sector can have its own page again tomorrow
    assert (await pulse.get(DIVERSIFIED)).status_code == 200 and len(pulse.built) == 1


async def test_everything_else_without_a_page_stays_a_404(pulse):
    await pulse.get("/api/discovery/board")
    for slug, why in (("zz-made-up", "no such sector"), ("forest-materials", "Discover has no page for it"), ("it-hardware", "an industry, not a sector"),
                      ("diversified-industry", "an industry of the same name"), ("healthcare", "not listed as a sector"),
                      ("diversified-metals", "a name that only looks like a sector's"), ("capital-goods-2", "a second spelling of a sector that has its page")):
        r = await pulse.get(f"/sectors/{slug}?show=sectors", follow_redirects=False)
        assert r.status_code == 404, (slug, why)
    r = await pulse.get("/sectors/capital-goods?show=sectors", follow_redirects=False)
    assert r.status_code == 200 and "location" not in r.headers                          # a sector with a reading keeps its page


async def test_the_404_builds_nothing_and_reads_no_database_to_find_out(pulse):
    r = await pulse.get("/sectors/diversified", follow_redirects=False)                  # nobody has opened Discover since the start
    assert r.status_code == 404 and pulse.built == []
    await api.sector_pages(pulse.app)
    r = await pulse.get("/sectors/diversified", follow_redirects=False)
    assert r.status_code == 302 and len(pulse.built) == 1


async def test_the_sectors_page_is_as_it_was_when_no_reading_is_loaded(pulse, monkeypatch):
    monkeypatch.setattr(sd, "live_release", lambda: None)
    assert (await pulse.get("/sectors/diversified", follow_redirects=False)).status_code == 200


def test_the_sitemap_lists_no_address_under_sectors_that_moves():
    from datetime import date
    assert "/sectors/diversified" not in seo.sitemap_xml("https://finlitventures.com", [], date(2026, 12, 27))
    assert seo.moved_for_now("/x").status == 302 and seo.moved("/x").status == 301
