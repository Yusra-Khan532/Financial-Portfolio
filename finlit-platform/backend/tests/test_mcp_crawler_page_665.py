"""Task #665: /mcp has its own crawler page (title, canonical address, one H1, its own text) in the words people see on it, and the MCP route serves it."""

import html
import json
import re
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from finlit import seo
from finlit.mcp import server
from finlit.web import mount_frontend

FRONT = Path(__file__).resolve().parents[2] / "frontend" / "src"
TOOLS_TS = (FRONT / "lib" / "mcpTools.ts").read_text()
PAGE_TSX = (FRONT / "pages" / "ConnectAI.tsx").read_text()
BASE = "https://finlitventures.com"


def _plain(tsx: str) -> str:
    """The page's words without its markup: tags gone, spaces made single."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", tsx))


def test_the_crawler_page_lists_the_same_tools_as_the_page_people_see():
    on_page = re.findall(r'\{ name: "([a-z_]+)", what: "([^"]+)", group: "([^"]+)" \}', TOOLS_TS)
    assert on_page and list(seo.MCP_TOOLS) == on_page
    assert set(seo.MCP_GROUPS) == {g for _, _, g in on_page}
    assert seo.MCP_TEST_PROMPT == re.search(r'MCP_TEST_PROMPT = "([^"]+)";', TOOLS_TS).group(1)


def test_every_line_of_the_crawler_page_is_on_the_page_people_see():
    words = _plain(PAGE_TSX)
    lines = [seo.MCP_ABOUT, seo.MCP_NO_OAUTH, seo.MCP_CHATGPT_NOTE, seo.MCP_TRY, seo.MCP_TOOLS_NOTE, *seo.MCP_LIMIT_LINES, *seo.MCP_FRESH_LINES]
    lines += [name for name, _ in seo.MCP_SETUP] + [step for _, steps in seo.MCP_SETUP for step in steps] + [seo.PUBLIC["mcp"].intro]
    for line in lines:
        assert line in words, line


def test_the_page_has_its_own_head_and_text():
    r = seo.render_static(BASE, "mcp")
    assert r.status == 200 and r.robots == "index" and r.title == seo.PUBLIC["mcp"].title and len(r.title) <= 60
    assert f'<link rel="canonical" href="{BASE}/mcp">' in r.head and "index, follow" in r.head
    assert r.body.count("<h1>") == 1 and "<h1>Connect AI assistants to FinLit data</h1>" in r.body
    crumbs = [json.loads(x) for x in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.head)]
    assert [c["@type"] for c in crumbs] == ["BreadcrumbList"] and crumbs[0]["itemListElement"][-1]["item"] == f"{BASE}/mcp"
    lead = seo.MCP_LEAD.format(n=len(seo.MCP_TOOLS))
    assert 40 <= len(lead.split()) <= 60 and f"<p>{html.escape(lead)}</p>" in r.body   # the opening answer comes first
    for name, what, _ in seo.MCP_TOOLS:
        assert f"<li><code>{name}</code>: {html.escape(what)}</li>" in r.body
    assert f"<code>{BASE}/mcp</code>" in r.body and f"claude mcp add --transport http finlit {BASE}/mcp" in r.body
    own = r.body.split('<nav aria-label="Main pages">')[0]                               # before the site's shared links
    assert len(re.sub(r"<[^>]+>", " ", own).split()) >= 120
    assert not re.search(r"\b(buy|sell|hold|avoid|accumulate|multibagger|top pick|target)\b", re.sub(r"<[^>]+>", " ", own), re.I)


def test_the_limits_and_disclaimer_are_the_servers_own(monkeypatch):
    monkeypatch.setenv("MCP_RATE_PER_MINUTE", "45")
    monkeypatch.setenv("MCP_DAILY_CAP", "2500")
    body = seo.render_static(BASE, "mcp").body
    assert "About 45 requests a minute and 2,500 tool calls a day for each internet address." in body
    assert html.escape(server.DISCLAIMER) in body


@pytest.fixture
def site(tmp_path, monkeypatch):
    monkeypatch.delenv("MCP_ENABLED", raising=False)
    (tmp_path / "index.html").write_text('<html><head><title>x</title></head><body><div id="root"></div></body></html>')
    app = FastAPI()
    app.state.settings = SimpleNamespace(frontend_dist=str(tmp_path), public_site_url=BASE)
    app.include_router(server.router)
    assert mount_frontend(app, tmp_path)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_a_browser_or_crawler_opening_mcp_gets_the_page_with_its_head(site):
    for ua in ("Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)", "Mozilla/5.0 (compatible; GPTBot/1.2; +https://openai.com/gptbot)"):
        r = await site.get("/mcp", headers={"Accept": "text/html,application/xhtml+xml", "User-Agent": ua})
        assert r.status_code == 200 and r.headers["content-type"].startswith("text/html") and r.headers["cache-control"] == "no-cache"
        assert f'<link rel="canonical" href="{BASE}/mcp">' in r.text and "<h1>Connect AI assistants to FinLit data</h1>" in r.text
        assert 'id="root"' in r.text and "default-src 'self'" in r.headers["content-security-policy"]


async def test_an_mcp_client_still_gets_405_not_the_page(site):
    for accept in ("text/event-stream", "application/json"):
        r = await site.get("/mcp", headers={"Accept": accept})
        assert r.status_code == 405 and r.headers["allow"] == "POST" and "<h1>" not in r.text
