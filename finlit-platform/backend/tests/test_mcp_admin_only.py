"""21 Dec 2026 (the owner: "the MCP thing can be only accessed through the admin only, like that MCP page. It should not be open. We will decide
those things later about its subscription"): the MCP server, its discovery file, the /mcp page and its Learn guide are closed to everyone but
administrators. Replaces task #665's crawler page for /mcp (the page is private now: no crawler text, kept out of search)."""

from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo
from finlit.learn import tree
from finlit.mcp import server
from finlit.web import mount_frontend

ROOT = Path(__file__).resolve().parents[2]
BASE = "https://finlitventures.com"
KEY = "k" * 40
PING = {"jsonrpc": "2.0", "id": 1, "method": "ping"}


def test_bearer_key_rules():
    assert server.bearer_ok(f"Bearer {KEY}", KEY) and server.bearer_ok(f"bearer   {KEY} ", KEY)
    assert not server.bearer_ok(f"Bearer {KEY}x", KEY) and not server.bearer_ok(KEY, KEY) and not server.bearer_ok(f"Basic {KEY}", KEY)
    assert not server.bearer_ok(None, KEY) and not server.bearer_ok("Bearer ", "")
    assert not server.bearer_ok("Bearer short", "short")          # a key under 24 characters never opens it, even when it matches


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.delenv("MCP_ENABLED", raising=False)
    monkeypatch.setenv("MCP_ADMIN_TOKEN", KEY)
    (tmp_path / "index.html").write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    app = FastAPI()
    app.state.settings = SimpleNamespace(frontend_dist=str(tmp_path), public_site_url=BASE, allowed_hosts=["*"], cors_origins=[],
                                         client_ip_header="x-forwarded-for")
    class Limiter:
        async def hit(self, *a, **k):
            return True, 0
    app.state.limiter = Limiter()
    app.include_router(server.router)
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_a_visitor_is_refused_and_the_page_has_no_crawler_text(site, monkeypatch):
    async def visitor(request):
        return SimpleNamespace(authed=False, role="visitor", mfa_ok=False)
    monkeypatch.setattr("finlit.auth.service.current", visitor)
    r = await site.post("/mcp", json=PING)
    assert r.status_code == 403 and server.ADMIN_ONLY_MESSAGE in r.text
    r = await site.post("/mcp", json=PING, headers={"authorization": "Bearer wrong-key-wrong-key-wrong-key"})
    assert r.status_code == 403
    assert (await site.get("/.well-known/mcp.json")).status_code == 404
    r = await site.get("/mcp", headers={"Accept": "text/html", "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1)"})
    assert r.status_code == 200 and 'id="root"' in r.text
    assert "Connect AI assistants to FinLit data" not in r.text and "claude mcp add" not in r.text


async def test_a_signed_in_member_who_is_not_an_administrator_is_refused(site, monkeypatch):
    async def member(request):
        return SimpleNamespace(authed=True, role="investor", mfa_ok=True)
    monkeypatch.setattr("finlit.auth.service.current", member)
    assert (await site.post("/mcp", json=PING)).status_code == 403


async def test_the_key_or_an_administrator_gets_in(site, monkeypatch):
    async def visitor(request):
        return SimpleNamespace(authed=False, role="visitor", mfa_ok=False)
    monkeypatch.setattr("finlit.auth.service.current", visitor)
    r = await site.post("/mcp", json=PING, headers={"authorization": f"Bearer {KEY}"})
    assert r.status_code == 200 and r.json()["result"] == {}
    w = await site.get("/.well-known/mcp.json", headers={"authorization": f"Bearer {KEY}"})
    assert w.status_code == 200 and w.headers["cache-control"] == "no-store" and "administrators" in w.json()["authentication"]

    async def admin(request):
        return SimpleNamespace(authed=True, role="admin", mfa_ok=True)
    monkeypatch.setattr("finlit.auth.service.current", admin)
    assert (await site.post("/mcp", json=PING)).status_code == 200

    async def admin_no_code(request):
        return SimpleNamespace(authed=True, role="admin", mfa_ok=False)
    monkeypatch.setattr("finlit.auth.service.current", admin_no_code)
    assert (await site.post("/mcp", json=PING)).status_code == 403   # an administrator without the authenticator code is not let in


async def test_no_key_set_means_no_key_works(site, monkeypatch):
    monkeypatch.delenv("MCP_ADMIN_TOKEN")
    async def visitor(request):
        return SimpleNamespace(authed=False, role="visitor", mfa_ok=False)
    monkeypatch.setattr("finlit.auth.service.current", visitor)
    assert (await site.post("/mcp", json=PING, headers={"authorization": "Bearer "})).status_code == 403


def test_the_page_is_private_and_out_of_search():
    assert "mcp" not in seo.PUBLIC and seo.is_private("mcp")
    assert not hasattr(seo, "render_mcp")
    assert "/mcp" not in (ROOT / "frontend" / "public" / "llms.txt").read_text()
    assert "/mcp" not in (ROOT / "backend" / "finlit" / "seo_pages.py").read_text().split("21 Dec 2026: Connect AI")[0].rsplit("\n", 1)[-1]


def test_the_learn_guide_is_unpublished():
    d = tree.by_id()["D45"]
    assert d["slug"] == "/learn/tools/connect-ai-assistants" and d["phase"] == 2 and "D45" in tree.UNPUBLISHED
    assert all(x["doc_id"] != "D45" for x in tree.phase1())


def test_the_website_shows_the_page_to_administrators_only():
    page = (ROOT / "frontend" / "src" / "pages" / "ConnectAI.tsx").read_text()
    assert "isAdmin ? <ConnectAIAdmin /> : <NotFound />" in page
    nav = (ROOT / "frontend" / "src" / "lib" / "nav.ts").read_text()
    assert 'i("/mcp"' not in nav
    assert 'to="/mcp"' not in (ROOT / "frontend" / "src" / "components" / "Layout.tsx").read_text()
    assert '"/mcp"' not in (ROOT / "frontend" / "src" / "landing" / "goliveData.js").read_text()
