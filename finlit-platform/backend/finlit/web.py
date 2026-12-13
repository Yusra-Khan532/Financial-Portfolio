"""Serves the built website (frontend/dist) from the same origin as the API.

One host for pages and /api means no cross-site cookies and no CORS, which is what makes a single free container work.
The API keeps its own strict JSON headers; website files get the site's policy instead (same rules as frontend/public/_headers).
Unknown paths fall back to the app shell so client-side routes (/stocks/TCS) work on refresh; /api/* never does.
"""

from __future__ import annotations

import json
import logging
import time
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from . import asset_archive, newsjournal, sector_api, seo
from .mf import ETF_OF_SCHEME
from .auth.entitlements import redact_section
from .auth.service import ANON

log = logging.getLogger("finlit.web")
SEO_SECTIONS = ("summary", "financials", "ownership", "peers", "events")   # the stored report sections the company page's crawler HTML reads (search growth, Phase 1)

SITE_HEADERS = {
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), usb=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    # Global Desk Part 25 (world/widgets.py): the TradingView widgets' ES modules and data frame come from widgets.tradingview-widget.com, the
    # economic calendar's frame from www.tradingview-widget.com, and the widgets post their usage count to snowplow-pixel.tradingview.com (blocked,
    # it leaves a console error on every load). Their logos are images (https: already). Seen with a browser on 6 Dec 2026; nothing else is needed.
    # Task #685: Google Analytics 4, loaded only after a visitor accepts the cookie banner (frontend lib/analytics.ts): its one script from
    # www.googletagmanager.com, and its hits to region1.google-analytics.com / region1.analytics.google.com (Google's own CSP guide for GA4,
    # without Google signals). Nothing else from Google is allowed.
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' https://widgets.tradingview-widget.com https://www.googletagmanager.com; "
                                "style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: https:; "
                                "connect-src 'self' https://snowplow-pixel.tradingview.com https://*.google-analytics.com https://*.analytics.google.com "
                                "https://www.googletagmanager.com; "
                                "frame-src 'self' https://widgets.tradingview-widget.com https://www.tradingview-widget.com; worker-src 'self'; "
                                "manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
}


def _cache_control(rel: str) -> str:
    if rel.startswith("assets/"):
        return "public, max-age=31536000, immutable"  # hashed file names
    if rel in ("index.html", "sw.js", "theme-init.js", "version.json"):
        return "no-cache"
    return "public, max-age=3600"


def mount_frontend(app: FastAPI, dist: Path, archive: Optional[Path] = None) -> bool:
    """Add the sitemap and the catch-all website route. Call last, after every /api route exists. Returns False when there is no build.
    `archive`: where old build files are kept after a deploy (task #682, finlit/asset_archive.py); this build's files are added to it now."""
    root = dist.resolve()
    index = root / "index.html"
    if not index.is_file():
        return False
    if archive is not None:
        asset_archive.archive_build(root / "assets", archive)
    shell: dict = {"mtime": 0.0, "text": ""}

    def shell_text() -> str:
        m = index.stat().st_mtime
        if shell["mtime"] != m:
            shell["text"], shell["mtime"] = index.read_text(encoding="utf-8"), m
        return shell["text"]

    def base_of(request: Request) -> str:
        settings = getattr(request.app.state, "settings", None)
        return getattr(settings, "public_site_url", "") or ""

    async def company(request: Request, symbol: str) -> Optional[tuple]:
        sym = symbol.upper()
        if not seo.SYMBOL.match(sym):
            return None
        hit, value = seo.recall(sym)
        if hit:
            return value
        async with request.app.state.store.pool.acquire() as conn:
            row = await conn.fetchrow("SELECT name, sector, has_consolidated FROM companies WHERE symbol = $1", sym)
            facts, group = None, None
            if row:
                try:    # search growth, Phase 1: the company's own stored figures; any failure here leaves the page with its name and sector, never an error
                    facts, group = await company_facts(conn, sym, row.get("has_consolidated") is not False)
                except Exception:
                    log.warning("seo company facts failed for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)   # SYMBOL already allows no line break; stripped for the log anyway
        value = (row["name"], row["sector"], facts, group) if row else None
        seo.remember(sym, value)    # type: ignore[arg-type]
        return value

    async def company_facts(conn, sym: str, consolidated: bool) -> tuple:
        """The facts the crawler HTML shows, from the same stored sections the report reads, trimmed to what a visitor who is not signed in is sent
        (redact_section at the visitor's plan), so the page never says more than the app shows that visitor. One query; the parsed facts are small (about 2 KB)."""
        rows = await conn.fetch("SELECT statement, section, body FROM snapshots WHERE symbol = $1 AND section = ANY($2::text[])", sym, list(SEO_SECTIONS))
        want = "consolidated" if consolidated else "standalone"
        got = {r["statement"] for r in rows if r["section"] == "summary"}
        statement = want if want in got else next(iter(sorted(got)), None)
        if statement is None:
            return None, None
        sections = {}
        for r in rows:
            if r["statement"] == statement:
                body = r["body"]
                sections[r["section"]] = redact_section(r["section"], json.loads(body if isinstance(body, str) else bytes(body)), ANON.plan)
        facts = seo.company_facts(sections)
        try:
            group = sector_api.group_of(sym)
        except Exception:
            group = None
        return facts, group

    async def directory(request: Request) -> dict:
        """Every company grouped by the first letter of its name; kept for an hour (one query serves the index, every letter page and the sitemap)."""
        hit, value = seo.recall("dir:all")
        if hit and value:
            return value  # type: ignore[return-value]
        async with request.app.state.store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, name, sector FROM companies ORDER BY lower(name)")
        groups = seo.bucket([(r["symbol"], r["name"], r["sector"]) for r in rows])
        seo.remember("dir:all", groups, 3600.0)  # type: ignore[arg-type]
        return groups

    async def rendered(request: Request, path: str) -> Optional[seo.Rendered]:
        """This address's head and content; the 404 version for an address that does not exist; None when a lookup failed (the plain shell is served)."""
        base, p = base_of(request), seo.clean(path)
        known = seo.is_known(p)
        if known is False:
            return seo.not_found(base)
        try:
            if p == "companies":
                return seo.render_directory(base, None, await directory(request))
            if known is None:
                if p.startswith("funds/"):
                    code = int(p.split("/", 1)[1])
                    hit, row = seo.recall(f"mf:{code}")
                    if not hit:
                        async with request.app.state.store.pool.acquire() as conn:
                            rec = await conn.fetchrow("SELECT name, amc, category, plan, option_class, nav, nav_date, active, r1y, r3y, r5y, "
                                                      f"({ETF_OF_SCHEME}) AS etf FROM mf_schemes s WHERE code = $1", code)  # nosec B608 - a fixed sub-query; the code is a bound parameter
                        row = dict(rec) if rec else None
                        seo.remember(f"mf:{code}", row, 3600.0)  # type: ignore[arg-type]
                    return seo.render_fund(base, code, row) if row else seo.not_found(base)  # type: ignore[arg-type]
                if p.startswith("companies/"):
                    return seo.render_directory(base, p.split("/", 1)[1], await directory(request))
                if p.startswith("stocks/"):
                    c = await company(request, p.split("/", 1)[1])
                    return seo.render_company(base, p.split("/", 1)[1], c[0], c[1], c[2] if len(c) > 2 else None, c[3] if len(c) > 3 else None) if c else seo.not_found(base)
                if seo.JOURNAL_POST.match(p):   # task #535: a News Journal post, only while it is published
                    post = await newsjournal.published_for_seo(request.app.state.store.pool, p.rsplit("/", 1)[1])
                    return seo.render_journal_post(base, post) if post else seo.not_found(base)
                if seo.LEARN_DOC.match(p):      # task #640: a Learn doc, only while it is published (and the learn_docs switch is on)
                    from .learn.site import seo_page
                    return await seo_page(request, base, p)
                return seo.render_term(base, p.split("/", 1)[1]) or seo.not_found(base)
        except Exception:
            log.warning("seo lookup failed for %s", p, exc_info=True)
            return None
        if p in seo.PUBLIC:
            return seo.render_static(base, p)
        if seo.is_private(p):
            return seo.render_private(base, p)
        return seo.render_generic(base, p)

    @app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    async def sitemap(request: Request):
        redis = request.app.state.store.redis
        try:
            cached = await redis.get("seo:sitemap:v1")
        except Exception:
            cached = None
        if cached:
            body = cached.decode() if isinstance(cached, bytes) else cached
        else:
            async with request.app.state.store.pool.acquire() as conn:
                rows = await conn.fetch("SELECT c.symbol, c.updated_at FROM companies c WHERE EXISTS (SELECT 1 FROM scores s WHERE s.symbol = c.symbol AND s.model = 'v1') ORDER BY c.symbol")
            groups = await directory(request)
            try:
                async with request.app.state.store.pool.acquire() as conn:
                    fund_codes = tuple(r["code"] for r in await conn.fetch(f"SELECT code FROM mf_schemes s WHERE active AND plan = 'Direct' AND option_class = 'Growth' AND ({ETF_OF_SCHEME}) IS NULL ORDER BY code"))  # nosec B608 - a fixed sub-query; ETFs are listed under /etfs
            except Exception:   # nosec B110 - no fund table yet: the sitemap just leaves funds out
                fund_codes = ()
            try:
                journal = tuple(await newsjournal.sitemap_rows(request.app.state.store.pool))   # task #535: published News Journal posts
            except Exception:   # no journal table yet: the sitemap just leaves posts out
                journal = ()
            from .learn.site import sitemap_paths
            body = seo.sitemap_xml(base_of(request), [(r["symbol"], r["updated_at"].date() if r["updated_at"] else None) for r in rows], datetime.now(timezone.utc).date(),
                                   tuple(k for k in seo.DIR_LETTERS if groups.get(k)), fund_codes, journal, await sitemap_paths(request.app.state.store))
            try:
                await redis.set("seo:sitemap:v1", body, ex=3600)
            except Exception:   # nosec B110 - Redis down: built each time
                pass
        return Response(body, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600", **SITE_HEADERS})

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def website(path: str, request: Request):
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"status": "not_found"}, status_code=404, headers={"Cache-Control": "no-store"})
        if path.endswith(".map"):           # source maps are never served, even if a build leaves one behind: they carry the unminified code (task #79)
            return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store"})
        moved = seo.redirect_for(path, request.url.query)
        if moved is not None:               # an address that moved for good (seo.REDIRECTS, task #283): a 301, the query string dropped (kept for seo.KEEP_QUERY, task #329)
            return RedirectResponse(moved, status_code=301, headers={"Cache-Control": "public, max-age=86400", **SITE_HEADERS})
        target = (root / path).resolve()
        if path and target.is_file() and root in target.parents:
            rel = target.relative_to(root).as_posix()
        elif path.startswith("assets/") or "." in path.rsplit("/", 1)[-1]:
            kept = asset_archive.find(archive, path[len("assets/"):]) if path.startswith("assets/") else None
            if kept is not None:            # an older build's file, asked for by a page drawn after a deploy (task #682): same name, same content
                response = FileResponse(kept)
                response.headers["Cache-Control"] = _cache_control("assets/" + kept.name)
                for key, value in SITE_HEADERS.items():
                    response.headers[key] = value
                return response
            return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store"})
        else:
            r = await rendered(request, path)
            if r is not None and r.location:   # task #542 (item 14): an ETF's fund address opens its one page, /etfs/<symbol>, the query string kept
                q = request.url.query
                return RedirectResponse(r.location + (f"?{q}" if q else ""), status_code=301, headers={"Cache-Control": "public, max-age=3600", **SITE_HEADERS})
            headers = {"Cache-Control": _cache_control("index.html"), **SITE_HEADERS}
            if r is None:
                return FileResponse(index, headers=headers)
            if r.robots == "noindex":
                headers["X-Robots-Tag"] = "noindex, nofollow"
            return Response(seo.inject(shell_text(), r), status_code=r.status, media_type="text/html", headers=headers)
        response: Response = FileResponse(target)
        response.headers["Cache-Control"] = _cache_control(rel)
        for key, value in SITE_HEADERS.items():
            response.headers[key] = value
        return response

    return True
