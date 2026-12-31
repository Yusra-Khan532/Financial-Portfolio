"""Task #660 (O7; the owner, 27 Dec 2026): Services is hidden until the legal adviser has read it. Its address leads to Contact for now (a 302, kept by
nothing), and it is in no list, sitemap or Markdown copy. The page's words are kept, so it can come back."""
from datetime import date

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo
from finlit.web import mount_frontend
from test_seo import BASE, INDEX


def test_services_is_in_no_list_and_its_words_are_kept():
    assert "services" not in seo.PUBLIC and "services" in seo.HIDDEN_PAGES
    assert f"{BASE}/services<" not in seo.sitemap_xml(BASE, [], date(2026, 12, 28)) and f"{BASE}/contact<" in seo.sitemap_xml(BASE, [], date(2026, 12, 28))
    assert seo.temporary_for("/services/") == "/contact" and seo.temporary_for("/contact") is None
    assert seo.redirect_for("services") is None                  # never the 301 a browser keeps for good
    assert seo.is_known("services") is True


@pytest.mark.parametrize("path", ["/services", "/services/", "/Services", "/services?utm_source=x"])
async def test_services_opens_contact_with_a_302(tmp_path, path):
    (tmp_path / "index.html").write_text(INDEX)
    app = FastAPI()
    mount_frontend(app, tmp_path)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t") as c:
        r = await c.get(path)
        assert (r.status_code, r.headers["location"], r.headers["cache-control"]) == (302, "/contact", "no-store")
        assert 'href="/services"' not in (await c.get("/contact")).text
