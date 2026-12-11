"""Readiness gate (11 Dec 2026, zero-downtime deploys round 2): a new website process reports ready only once its start-up warm-up is done, so Caddy
and deploy.sh send visitors to it only when it is warm (finlit/ready.py)."""
import asyncio
from pathlib import Path

import httpx
import yaml
from fastapi import FastAPI
from fastapi.responses import JSONResponse

from finlit import ready
from finlit.api import create_app
from test_integration import make_settings, store  # noqa: F401  (fixtures)

ROOT = Path(__file__).resolve().parents[2]


def test_ready_after_warm_up_or_after_the_cap():
    r = ready.Readiness(max_s=60, now=100.0)
    assert not r.ready(now=100.0) and not r.ready(now=159.9)
    assert r.ready(now=160.0)                  # a warm-up that hangs never keeps a website out of service
    r2 = ready.Readiness(max_s=60, now=100.0)
    r2.done(now=104.0)
    assert r2.ready(now=104.0) and r2.done_at == 104.0
    r2.done(now=200.0)
    assert r2.done_at == 104.0                 # the first "done" counts


def test_warm_host_is_one_the_host_check_accepts():
    assert ready.warm_host(["*"]) == "localhost"
    assert ready.warm_host(["*.example.com", "finlitventures.com", "www.finlitventures.com"]) == "finlitventures.com"
    assert ready.warm_host([]) == "localhost"


def test_warm_paths_asks_each_path_in_memory_and_survives_failures():
    app = FastAPI()
    seen = []

    @app.get("/a")
    async def a(limit: int = 0):
        seen.append(("a", limit))
        return JSONResponse({"ok": True})

    @app.get("/slow")
    async def slow():
        await asyncio.sleep(5)
        return JSONResponse({"ok": True})

    @app.get("/boom")
    async def boom():
        raise RuntimeError("x")

    out = asyncio.run(ready.warm_paths(app, "localhost", ["/a?limit=1", "/slow", "/boom", "/missing"], timeout=0.5))
    assert seen == [("a", 1)]
    assert [(p, r) for p, r, _ in out] == [("/a?limit=1", 200), ("/slow", "TimeoutError"), ("/boom", "RuntimeError"), ("/missing", 404)]


def test_the_warm_up_covers_what_the_uptime_checks_ask():
    cfg = yaml.safe_load((ROOT / "deploy/aws/gatus/config.yaml").read_text())
    api_urls = [e["url"].replace("${PUBLIC_SITE_URL}", "") for e in cfg["endpoints"] if "/api/" in e["url"]]
    for u in api_urls:
        if u in ("/api/health",):
            continue
        assert u in ready.WARM_PATHS, u
    for p in ("/api/stocks/search-index", "/api/screener/universe", "/api/screener/presets", "/api/feed?limit=1"):
        assert p in ready.WARM_PATHS


async def test_ping_ready_is_503_until_the_warm_up_is_done(store):  # noqa: F811
    app = create_app(make_settings(), store=store)
    async with app.router.lifespan_context(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as c:
            for _ in range(50):                                   # the warm-up (skipped here: no visitor) finishes at once
                if app.state.readiness.done_at is not None:
                    break
                await asyncio.sleep(0.05)
            assert (await c.get("/api/ping?ready=1")).json() == {"ok": True, "ready": True}
            app.state.readiness = ready.Readiness(max_s=60)        # a process that is still warming up
            r = await c.get("/api/ping?ready=1")
            assert r.status_code == 503 and r.json()["ready"] is False and r.headers["cache-control"] == "no-store"
            assert (await c.get("/api/ping")).status_code == 200   # alive all the same: the container's healthcheck never restarts it
            app.state.readiness = ready.Readiness(max_s=0)         # the cap
            assert (await c.get("/api/ping?ready=1")).status_code == 200


def test_caddy_and_deploy_ask_ready_and_the_healthcheck_asks_alive():
    caddy = (ROOT / "deploy/aws/Caddyfile").read_text()
    assert "health_uri /api/ping?ready=1" in caddy
    compose = yaml.safe_load((ROOT / "deploy/aws/docker-compose.aws.yml").read_text())
    test = " ".join(compose["services"]["app"]["healthcheck"]["test"])
    assert "/api/ping " in test and "ready" not in test
    deploy = (ROOT / "deploy/aws/deploy.sh").read_text()
    assert "/api/ping?ready=1" in deploy and "ready_in" in deploy
