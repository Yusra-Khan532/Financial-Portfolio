import httpx
import pytest
from fastapi import FastAPI

from finlit.web import mount_frontend


@pytest.fixture
def site(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html><head><title>x</title></head><body><div id=\"root\"></div></body></html>")
    (tmp_path / "assets" / "app-abc123.js").write_text("console.log(1)")
    (tmp_path / "robots.txt").write_text("User-agent: *")
    (tmp_path.parent / "secret.txt").write_text("do not serve")
    app = FastAPI()

    @app.get("/api/ping")
    async def ping():
        return {"ok": True}

    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_files_shell_and_api(site):
    home = await site.get("/")
    assert "<h1>" in home.text and "<title>" in home.text           # the home page now carries its own title and content
    deep = await site.get("/stocks/TCS")  # a company address: the app shell (without a database here, the plain shell)
    assert deep.status_code == 200 and 'id="root"' in deep.text and deep.headers["cache-control"] == "private, no-cache"
    asset = await site.get("/assets/app-abc123.js")
    assert asset.text == "console.log(1)" and "immutable" in asset.headers["cache-control"]
    assert "default-src 'self'" in deep.headers["content-security-policy"] and deep.headers["x-frame-options"] == "DENY"
    assert (await site.get("/api/ping")).json() == {"ok": True}


async def test_unknown_api_paths_are_json_404_never_the_website(site):
    r = await site.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json() == {"status": "not_found"}


async def test_cannot_read_files_outside_the_site_folder(site):
    for path in ("/../secret.txt", "/%2e%2e/secret.txt", "/assets/../../secret.txt"):
        r = await site.get(path)
        assert "do not serve" not in r.text


async def test_source_maps_are_never_served(site, tmp_path):
    (tmp_path / "assets" / "app-abc123.js.map").write_text('{"sourcesContent":["const ERP = 6.0"]}')
    r = await site.get("/assets/app-abc123.js.map")
    assert r.status_code == 404 and "ERP" not in r.text
    assert (await site.get("/assets/app-abc123.js")).status_code == 200      # the bundle itself still loads


def test_the_server_build_deletes_source_maps():
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    assert "find dist -name '*.map' -delete" in docker


def test_no_build_means_no_website(tmp_path):
    assert mount_frontend(FastAPI(), tmp_path) is False


async def test_build_files_go_out_as_their_brotli_copy_when_the_browser_takes_br(site, tmp_path):
    """S6 (task #666): frontend/scripts/precompress.mjs writes <file>.br next to each build file; the site sends it, marked br, to a browser that
    takes br, and the plain file (which Caddy compresses as before) to every other browser and for a file without a copy."""
    body = b"console.log(1)"
    (tmp_path / "assets" / "app-abc123.js.br").write_bytes(b"BROTLI-BYTES")      # what is inside does not matter to the server
    (tmp_path / "assets" / "only-plain-x1.css").write_text("a{}")
    (tmp_path / "assets" / "stray-zz9.js.br").write_bytes(b"x")                  # a copy without its file is never listed
    (tmp_path / "robots.txt.br").write_bytes(b"x")
    app = FastAPI()
    assert mount_frontend(app, tmp_path)                                           # the copies are listed when the website starts
    site = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")
    r = await site.get("/assets/app-abc123.js", headers={"accept-encoding": "gzip, deflate, br, zstd"})
    assert r.status_code == 200 and r.headers["content-encoding"] == "br" and r.headers["content-type"].startswith("text/javascript")
    assert "immutable" in r.headers["cache-control"] and "accept-encoding" in r.headers["vary"].lower()
    for no_br in ("gzip, deflate", "", "br;q=0, gzip"):
        plain = await site.get("/assets/app-abc123.js", headers={"accept-encoding": no_br})
        assert plain.content == body and "content-encoding" not in plain.headers, no_br
    assert (await site.get("/assets/stray-zz9.js", headers={"accept-encoding": "br"})).status_code == 404
    css = await site.get("/assets/only-plain-x1.css", headers={"accept-encoding": "br"})
    assert css.text == "a{}" and "content-encoding" not in css.headers
    # only build files: a page and a root file never take a .br copy
    robots = await site.get("/robots.txt", headers={"accept-encoding": "br"})
    assert robots.text == "User-agent: *" and "content-encoding" not in robots.headers


def test_the_server_build_writes_the_brotli_copies():
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    assert "node scripts/precompress.mjs dist/assets" in docker
    assert docker.index("vite build") < docker.index("precompress.mjs") < docker.index("COPY --from=web /web/dist ./web")


def _plan_site(tmp_path, plan: str):
    (tmp_path / "assets").mkdir(exist_ok=True)
    (tmp_path / "index.html").write_text('<html><head><title>x</title><link rel="stylesheet" crossorigin href="/assets/frontend-a1.css"></head>'
                                         '<body><div id="root"></div></body></html>')
    (tmp_path / "critical-css.json").write_text(plan)
    app = FastAPI()
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


PLAN = ('{"full": "/assets/frontend-a1.css", "later": "/assets/css-later-b2.js", "routes": ['
        '{"name": "home", "path": "^/$", "sheet": "/assets/critical-home-c3.css"},'
        '{"name": "company", "path": "^/stocks/[^/]+/?$", "sheet": "/assets/critical-company-d4.css"}]}')


async def test_a_page_with_its_own_first_sheet_links_it_then_the_whole_sheet_after_it(tmp_path):
    """S6 (task #666): the page's own sheet first, then the whole sheet (not holding the first paint, turned on by css-later.js); the whole sheet
    after the page's own keeps every rule winning where it did (frontend/scripts/critical-css.mjs)."""
    site = _plan_site(tmp_path, PLAN)
    for path, sheet in (("/", "critical-home-c3"), ("/stocks/TCS", "critical-company-d4")):
        html = (await site.get(path)).text
        own, whole = html.index(f'<link rel="stylesheet" crossorigin href="/assets/{sheet}.css">'), html.index(
            '<link rel="stylesheet" crossorigin data-href="/assets/frontend-a1.css" media="print" data-css-later>')
        assert ' href="/assets/frontend-a1.css"' not in html   # not fetched beside the main script: css-later.js asks for it after the load
        assert own < whole < html.index('<script src="/assets/css-later-b2.js" async></script>')
        assert html.count("frontend-a1.css") == 1
    for path in ("/screener", "/stocks/TCS/extra", "/glossary/pe-ratio"):        # every other page: the whole sheet, as before
        html = (await site.get(path)).text
        assert '<link rel="stylesheet" crossorigin href="/assets/frontend-a1.css">' in html and "critical-" not in html and "data-css-later" not in html


async def test_a_missing_or_odd_plan_leaves_every_page_on_the_whole_sheet(tmp_path):
    for plan in ("", "{", '{"full": "https://elsewhere.example/x.css", "later": "/assets/l.js", "routes": []}',
                 '{"full": "/assets/frontend-a1.css", "later": "/assets/l.js", "routes": [{"path": "(", "sheet": "/assets/c.css"}]}'):
        site = _plan_site(tmp_path, plan)
        html = (await site.get("/")).text
        assert '<link rel="stylesheet" crossorigin href="/assets/frontend-a1.css">' in html and "data-css-later" not in html, plan


def test_the_server_build_writes_the_first_sheets_before_the_brotli_copies():
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    assert docker.index("vite build") < docker.index("node scripts/critical-css.mjs dist") < docker.index("node scripts/precompress.mjs dist/assets")
