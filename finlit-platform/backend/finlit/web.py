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

from . import asset_archive, newsjournal, sector_api, seo, seofacts
from .mf import ETF_OF_SCHEME
from .auth.entitlements import redact_section
from .auth.service import ANON

log = logging.getLogger("finlit.web")
SEO_SECTIONS = seofacts.SECTIONS   # the stored report sections the company page's crawler HTML reads (search growth, Phase 1)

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
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' https://widgets.tradingview-widget.com; style-src 'self' 'unsafe-inline'; "
                                "font-src 'self'; img-src 'self' data: https:; connect-src 'self' https://snowplow-pixel.tradingview.com; "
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
            if facts:
                facts = await with_next_results(conn, sym, facts)
        if facts:
            facts = await with_identity(request.app, sym, facts)
        value = (row["name"], row["sector"], facts, group) if row else None
        seo.remember(sym, value)    # type: ignore[arg-type]
        return value

    async def with_next_results(conn, sym: str, facts: dict) -> dict:
        """Task #663: the company's next results date, from FinLit's results calendar (feed_items rows the `refresh-calendars` job stores from the
        provider's results calendar, docs/RESULTS-REFRESH.md): its next board meeting for results, today or later (India time). Left out when none is
        announced; never guessed."""
        from datetime import datetime
        from zoneinfo import ZoneInfo
        from .calendars import SOURCE_RESULTS
        try:
            nxt = await conn.fetchval("SELECT min(item_date) FROM feed_items WHERE kind = 'result' AND symbol = $1 AND source = $2 AND item_date >= $3",
                                      sym, SOURCE_RESULTS, datetime.now(ZoneInfo("Asia/Kolkata")).date())
        except Exception:
            log.warning("seo next results date not read for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
            return facts
        return {**facts, "nextResults": nxt.isoformat()} if nxt else facts

    async def with_identity(app, sym: str, facts: dict) -> dict:
        """Task #663: the company's ISIN and full name, added the way the API adds them to the summary it serves (api.with_isin): stored reports and
        kept facts carry neither the ISIN nor a name the provider cut at 35 characters (task #657). Each list is read once an hour per process."""
        from . import company_names, isin as isin_mod
        out = dict(facts)
        try:
            if not out.get("isin"):
                code = (await isin_mod.symbol_isins(app)).get(sym)
                if code:
                    out["isin"] = code
            full = (await company_names.completed(app)).get(sym)
            if full and len(out.get("legal") or "") == company_names.CUT and len(full) > company_names.CUT:
                out["legal"] = full
        except Exception:
            log.warning("seo company identity not added for %s", sym.replace("\r", "").replace("\n", ""), exc_info=True)
        return out

    async def company_facts(conn, sym: str, consolidated: bool) -> tuple:
        """The facts the crawler HTML shows, from the same stored sections the report reads, trimmed to what a visitor who is not signed in is sent
        (redact_section at the visitor's plan), so the page never says more than the app shows that visitor. One query, and a second for the kept record (seofacts)
        when no report is stored; the parsed facts are small (about 2 KB)."""
        rows = await conn.fetch("SELECT statement, section, body FROM snapshots WHERE symbol = $1 AND section = ANY($2::text[])", sym, list(SEO_SECTIONS))
        statement = seofacts.pick({r["statement"] for r in rows if r["section"] == "summary"}, consolidated)
        if statement is None:
            # task #663: no stored report (the bulk scoring keeps only a score row, the prune drops reports nobody opened): the facts kept on their own
            facts = await seofacts.stored(conn, sym, consolidated)
            if facts is None:
                return None, None
        else:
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

    async def looked_up(request: Request, base: str, head: str, value: str) -> Optional[seo.Rendered]:
        """Task #662 (search pipeline S2): one value of a page type, looked up the way its page looks it up. A value its page does not know is a 404; None when
        the data is not at hand in this process (the plain app is served, as before)."""
        app = request.app
        if head == "etfs":
            from . import etf
            by = (await etf._load(app))["by"]       # the page's own list of active ETFs (this process for two minutes, then Redis, then Postgres)
            sym = value.upper()
            row = by.get(sym)
            if row is None and etf.ISIN_RE.match(sym):     # an ETF's ISIN: the page opens the symbol's, so its address moves there
                hit = next((s for s, r in by.items() if (r.get("isin") or "").upper() == sym), None)
                return seo.moved(f"/etfs/{hit}") if hit else seo.not_found(base)
            if row is None:
                return seo.not_found(base)
            return seo.render_etf(base, {**row, "category_label": etf.CATEGORIES.get(row.get("category") or "", {}).get("label")})
        if head == "ipo":
            from . import ipoapi
            hit, rec = seo.recall(f"ipo:{value}")
            if not hit:
                async with app.state.store.pool.acquire() as conn:
                    r = await conn.fetchrow(ipoapi.ROWS_SQL, int(value))
                rec = ipoapi.row(dict(r), ipoapi._today()) if r else None    # the same fields the IPO report shows
                seo.remember(f"ipo:{value}", rec)  # type: ignore[arg-type]
            return seo.render_ipo(base, int(value), rec) if rec else seo.not_found(base)  # type: ignore[arg-type]
        if head == "sectors":
            from . import sector_data as sd
            rel = sd.live_release()
            if rel is None:
                return None                     # no sector data loaded: the page says so itself
            for show, kind in ((None, "industry"), ("sectors", "sector")):   # a bare address is the industry group; ?show=sectors the sector of that name
                folder = sector_api._base(rel, show)
                board = await sd.aread_json(folder / "sectors" / "_board.json") if folder else None
                rows = [r for r in (board or {}).get("rows", []) if isinstance(r, dict)]
                row = next((r for r in rows if r.get("slug") == sd.resolve_slug(value, sd.board_slugs(board or {}))), None)
                if row:
                    return seo.render_sector(base, value, row, kind)
            return seo.not_found(base)
        if head in ("superinvestors", "superinvestors/name"):
            from . import superinvestors as si
            d = si._mem[1]                      # only what this process already holds: a build takes seconds and a crawler is not kept waiting
            if head == "superinvestors" and seo.tracked_investor(value):
                row = ((d or {}).get("investors") or {}).get(value) or {}       # the free list's row of the same key, when there is one
                facts = {"companies": row.get("companies"), "valueCr": row.get("valueCr"), "asOf": (d or {}).get("asOf"), "pricesAt": (d or {}).get("pricesAt")}
                return seo.render_superinvestor(base, value, seo.tracked_investor(value)["name"], True, facts=facts)  # type: ignore[index]
            if d is None:
                return None
            inv = (d.get("investors") or {}).get(value)
            mark = (d.get("trackedNames") or {}).get(value) if head == "superinvestors" else None
            name = (inv or {}).get("name") or (mark or {}).get("name")
            return seo.render_superinvestor(base, value, name, False, by_name=head != "superinvestors") if name else seo.not_found(base)
        if head in ("timeline", "prism"):
            c = await company(request, value)
            if not c:
                return seo.not_found(base)
            return (seo.render_timeline if head == "timeline" else seo.render_prism)(base, value.upper(), c[0])
        if head == "blog":                      # a post the team published from the admin's content screen: one of the site backend's published list
            site = getattr(app.state.settings, "site_api_url", "") or ""
            if not site:
                return seo.not_found(base)      # no site backend: the page cannot show a post either
            hit, posts = seo.recall("cms:list")
            if not hit:                         # the fixed list address, never one made from the visitor's address
                from . import siteproxy
                resp = await siteproxy._client(app, site).get("/api/content", timeout=8.0)
                posts = resp.json() if resp.status_code == 200 else None
                if not isinstance(posts, list):
                    return None                 # the site backend is unwell: the plain app, never a wrong 404
                seo.remember("cms:list", posts)  # type: ignore[arg-type]
            post = next((x for x in posts if isinstance(x, dict) and x.get("slug") == value), None)  # type: ignore[union-attr]
            return seo.render_cms_post(base, value, post) if post else seo.not_found(base)
        return None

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
                head, _, value = p.rpartition("/")
                if head in seo.LOOKUP_PREFIXES:  # task #662: an ETF, an IPO, a sector, an investor, a timeline, FinLit Prism, a posted article
                    return await looked_up(request, base, head, value)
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
            cached = await redis.get(seo.SITEMAP_KEY)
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
            try:                # task #662: each active ETF (the ETF list's own rows) and each IPO record
                from . import etf
                etfs = tuple((r["symbol"], r.get("price_date")) for r in (await etf._load(request.app))["rows"])
            except Exception:   # nosec B110 - no ETF table yet: the sitemap just leaves ETFs out
                etfs = ()
            try:
                async with request.app.state.store.pool.acquire() as conn:
                    ipos = tuple((r["ig_id"], r["day"]) for r in await conn.fetch("SELECT ig_id, COALESCE(listing_date, close_date, open_date) AS day FROM ipo_gmp ORDER BY ig_id"))
            except Exception:   # nosec B110 - no IPO table yet: the sitemap just leaves IPOs out
                ipos = ()
            from .learn.site import sitemap_paths
            body = seo.sitemap_xml(base_of(request), [(r["symbol"], r["updated_at"].date() if r["updated_at"] else None) for r in rows], datetime.now(timezone.utc).date(),
                                   tuple(k for k in seo.DIR_LETTERS if groups.get(k)), fund_codes, journal, await sitemap_paths(request.app.state.store), etfs, ipos)
            try:
                await redis.set(seo.SITEMAP_KEY, body, ex=3600)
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
