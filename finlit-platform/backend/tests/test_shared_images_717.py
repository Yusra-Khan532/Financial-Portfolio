"""Task #717: FinLit's logos and icons can be shown on other sites (finlit/web.py shared_image).

Claude's connector directory (the founder's prompt P6 part A2, 13 Dec 2026) said "Couldn't load an image from this URL" for
https://finlitventures.com/brand/icon-512.png: the file answered 200, but with Cross-Origin-Resource-Policy: same-site, so a browser on
another site refused to draw it. Logos, icons and the share picture now say cross-origin (and any site may read them); every other file,
page and API answer keeps same-site."""
import httpx
import pytest
from fastapi import FastAPI

from finlit.security import SecurityHeadersMiddleware
from finlit.web import SHARED_ROOT_IMAGES, mount_frontend, shared_image

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16


def site(tmp_path):
    """A website build with the root icons, a /brand/ logo, a script, a page and a robots file, behind the same headers as the live API."""
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "brand" / "social").mkdir(parents=True)
    for name in SHARED_ROOT_IMAGES:
        (dist / name).write_bytes(PNG)
    (dist / "brand" / "icon-512.png").write_bytes(PNG)
    (dist / "brand" / "social" / "x-banner.png").write_bytes(PNG)
    (dist / "blog" / "og").mkdir(parents=True)
    (dist / "blog" / "og" / "blog.png").write_bytes(PNG)
    (dist / "assets" / "index-aaa111.js").write_text("console.log(1)")
    (dist / "robots.txt").write_text("User-agent: *\n")
    (dist / "manifest.webmanifest").write_text("{}")
    (dist / "index.html").write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    app = FastAPI()
    assert mount_frontend(app, dist, None)
    app.add_middleware(SecurityHeadersMiddleware)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://finlitventures.com")


@pytest.mark.parametrize("path", ["/brand/icon-512.png", "/brand/social/x-banner.png", "/blog/og/blog.png", "/icon-512.png", "/favicon.ico",
                                  "/apple-touch-icon.png", "/og-finlit-1200x630.png", "/favicon-theme.svg"])
async def test_a_logo_or_icon_may_be_shown_and_read_on_another_site(tmp_path, path):
    r = await site(tmp_path).get(path, headers={"Origin": "https://claude.ai"})
    assert r.status_code == 200 and r.content == PNG
    assert r.headers["cross-origin-resource-policy"] == "cross-origin"
    assert r.headers["access-control-allow-origin"] == "*"
    assert len(r.headers.get_list("cross-origin-resource-policy")) == 1          # the security headers did not add a second, same-site one
    assert r.headers["x-content-type-options"] == "nosniff"                      # the other protections stay


async def test_a_head_request_for_a_logo_says_the_same(tmp_path):
    r = await site(tmp_path).head("/brand/icon-512.png")
    assert r.status_code == 200 and r.headers["cross-origin-resource-policy"] == "cross-origin"


@pytest.mark.parametrize("path", ["/assets/index-aaa111.js", "/robots.txt", "/manifest.webmanifest", "/", "/stocks/TCS"])
async def test_every_other_file_and_page_stays_same_site(tmp_path, path):
    r = await site(tmp_path).get(path, headers={"Origin": "https://claude.ai"})
    assert r.status_code == 200
    assert r.headers["cross-origin-resource-policy"] == "same-site"
    assert "access-control-allow-origin" not in r.headers


async def test_a_missing_logo_is_a_plain_404(tmp_path):
    r = await site(tmp_path).get("/brand/no-such-logo.png")
    assert r.status_code == 404 and "access-control-allow-origin" not in r.headers


def test_only_logos_icons_and_the_share_picture_count():
    assert shared_image("brand/icon-512.png") and shared_image("brand/social/x-banner.png") and shared_image("icon-512.png")
    for rel in ("assets/index-aaa111.js", "index.html", "robots.txt", "manifest.webmanifest", "llms.txt", ".well-known/mcp.json",
                "brandx/icon.png", "stocks/brand/icon.png", "extension/finlit-extension.zip", "blog/pdf/what-is-repo-rate.pdf", "blog/og", "landing/golive/clips/alerts.mp4"):
        assert not shared_image(rel), rel
