"""Task #718: HEAD is answered like GET (finlit/head_like_get.py).

Found by the founder's browser prompt P6 part A2 (13 Dec 2026) and checked live: HEAD /.well-known/mcp.json, /api/health, /api/ping and
/api/stocks/TCS/answers answered 404 while GET answered 200, because FastAPI's GET routes do not answer HEAD and the request fell through
to the website's catch-all."""
import httpx
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse

from finlit.api import create_app
from finlit.config import Settings
from finlit.head_like_get import HeadLikeGet


def small_site():
    """An API route, a POST-only route, a route with its own HEAD, and a website catch-all that answers 404 under /api, like the live app."""
    app = FastAPI()
    app.add_middleware(HeadLikeGet)

    @app.get("/api/health")
    async def health():
        return {"ok": True, "status": "up"}

    @app.post("/api/thing")
    async def thing():
        return {"made": True}

    @app.api_route("/api/own-head", methods=["GET", "HEAD"])
    async def own_head():
        return JSONResponse({"own": True}, headers={"x-own": "1"})

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    async def website(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        return HTMLResponse("<html><title>page</title></html>")

    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://finlitventures.com")


async def test_head_on_an_api_get_route_answers_like_get_without_a_body():
    site = small_site()
    get, head = await site.get("/api/health"), await site.head("/api/health")
    assert get.status_code == head.status_code == 200 and get.json() == {"ok": True, "status": "up"}
    assert head.content == b""
    assert head.headers["content-type"] == get.headers["content-type"] == "application/json"
    assert head.headers["content-length"] == get.headers["content-length"]


async def test_everything_that_answered_head_before_answers_the_same():
    site = small_site()
    page = await site.head("/stocks/TCS")
    assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
    own = await site.head("/api/own-head")
    assert own.status_code == 200 and own.headers["x-own"] == "1"
    assert (await site.head("/api/no-such-thing")).status_code == 404     # no API route: the catch-all's 404, as before
    assert (await site.head("/api/thing")).status_code == 404             # a POST-only route is not made to answer HEAD


async def test_head_is_asked_again_as_get_only_when_it_missed():
    calls = []
    app = FastAPI()
    app.add_middleware(HeadLikeGet)

    @app.get("/api/health")
    async def health(request: Request):
        calls.append(("health", request.method))
        return {"ok": True}

    @app.api_route("/{path:path}", methods=["GET", "HEAD"])
    async def website(request: Request, path: str):
        calls.append(("website", request.method))
        return JSONResponse({"detail": "Not Found"}, status_code=404) if path.startswith(("api/", "missing")) else HTMLResponse("<p>page</p>")

    site = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://finlitventures.com")
    assert (await site.head("/stocks/TCS")).status_code == 200 and calls == [("website", "HEAD")]           # answered: asked once
    calls.clear()
    assert (await site.head("/api/health")).status_code == 200 and calls == [("website", "HEAD"), ("health", "GET")]  # missed: asked as GET
    calls.clear()
    r = await site.head("/missing-page")
    assert r.status_code == 404 and r.content == b"" and calls == [("website", "HEAD"), ("website", "GET")]   # GET misses too: its 404, no body


async def test_other_methods_are_untouched():
    site = small_site()
    assert (await site.post("/api/thing")).json() == {"made": True}
    assert (await site.get("/api/health")).json()["status"] == "up"


async def test_the_real_app_answers_head_on_the_addresses_the_directory_checked(monkeypatch):
    # 21 Dec 2026: the MCP discovery file answers administrators only (finlit/mcp/server.py admin_allowed), so the check sends the admin key
    monkeypatch.setenv("MCP_ADMIN_TOKEN", "t" * 32)
    app = create_app(Settings(environment="development"))
    site = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost", headers={"authorization": "Bearer " + "t" * 32})
    for path in ("/api/ping", "/.well-known/mcp.json"):   # (/api/health reads the app's data store, which this test app does not start)
        get, head = await site.get(path), await site.head(path)
        assert get.status_code == 200, path
        assert head.status_code == 200 and head.content == b"", path
        assert head.headers["content-type"] == get.headers["content-type"], path
