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


def test_a_release_stores_only_what_changed():
    """2 Jan 2027 (the disk alert): a `chown -R finlit /app` stored everything under /app twice, and the models, copied after the code, were stored
    again by every release: about 437 MB a release, packed, where about 101 MB was new."""
    import re
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text()
    last = docker[docker.rindex("\nFROM "):]
    steps = [x for x in last.splitlines() if not x.startswith("#")]
    assert not any("chown -R" in x and "/app" in x for x in steps)
    after = steps[next(i for i, x in enumerate(steps) if "useradd" in x) + 1:]
    copies = [x for x in after if x.startswith("COPY")]
    assert copies and all(x.startswith("COPY --chown=finlit:root ") for x in copies)
    at = {m: i for i, x in enumerate(copies) for m in re.findall(r"(\./models/\w+|\./finlit|\./web)$", x)}
    assert max(i for m, i in at.items() if "models" in m) < min(at["./finlit"], at["./web"]) and sum("models" in m for m in at) == 4


def test_the_server_build_writes_the_brotli_copies():
    from pathlib import Path
    docker = (Path(__file__).resolve().parents[2] / "Dockerfile").read_text().replace("--chown=finlit:root ", "")     # each COPY sets its owner (2 Jan 2027)
    assert "node scripts/precompress.mjs dist/assets" in docker
    assert docker.index("vite build") < docker.index("precompress.mjs") < docker.index("COPY --from=web /web/dist ./web")
