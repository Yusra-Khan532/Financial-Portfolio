"""Serves the built website (frontend/dist) from the same origin as the API.

One host for pages and /api means no cross-site cookies and no CORS, which is what makes a single free container work.
The API keeps its own strict JSON headers; website files get the site's policy instead (same rules as frontend/public/_headers).
Unknown paths fall back to the app shell so client-side routes (/stocks/TCS) work on refresh; /api/* never does.
"""

from __future__ import annotations

import asyncio
import json
import logging
import mimetypes
import time
import zlib
from collections import OrderedDict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response

from . import asset_archive, crawlers, edgecache, newsjournal, renames, sector_api, seo, seo_md, seofacts, share_pictures, sitemapdays
from .blog_articles import ARTICLES
from .mf import ETF_OF_SCHEME, LIST_COLS, growth_siblings
from .store import TRANSIENT_DB_ERRORS

log = logging.getLogger("finlit.web")

# Task #708: a crawler whose page lookup found the database busy twice gets a 503 with Retry-After instead of the plain shell, whose title is the
# home page's (an indexable copy of the home page under the page's address). Search engines read a 503 as "come back later" and keep the page as
# it was; the crawler visit counter (crawlers.py, Console > Monitoring) counts these answers in its 5xx column.
BUSY_PAUSE_S = 1.0
# Task #664: how long the last good sitemap is kept, and when one that could not be built whole is tried again (sitemap_copy, sitemapdays.py)
SITEMAP_LAST_S, SITEMAP_AGAIN_S = 7 * 86400, 600
BUSY_RETRY_AFTER_S = 120
GOOD_COPIES = 400           # task #917: public pages kept packed (3 to 12 KB each when measured, so a few MB a process at most) for the moments a lookup fails
GOOD_COPY_S = 86400.0       # a copy older than a day is not served: every figure in it carries its own date, but it should not grow old


def _one_line(p: str) -> str:
    return p.replace("\r", " ").replace("\n", " ")[:200]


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
    # Cloudflare Web Analytics (static.cloudflareinsights.com, added to pages by Cloudflare's "automatic setup") is refused on purpose: it is not one of
    # the owner's two analytics (the own counter, GA4 after consent) and would run after "Decline"; it is switched off in Cloudflare instead
    # (docs/launch-readiness/PROGRESS.md, 18 Dec 2026).
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' https://widgets.tradingview-widget.com https://www.googletagmanager.com; "
                                "style-src 'self' 'unsafe-inline'; font-src 'self'; img-src 'self' data: https:; "
                                "connect-src 'self' https://snowplow-pixel.tradingview.com https://*.google-analytics.com https://*.analytics.google.com "
                                "https://www.googletagmanager.com; "
                                "frame-src 'self' https://widgets.tradingview-widget.com https://www.tradingview-widget.com; worker-src 'self'; "
                                "manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
}

# The payment page alone (docs/PAYMENTS.md) may load Razorpay's one script and talk to Razorpay: the member's browser gives the card straight to it, and
# FinLit's server never sees it. In exchange that page loads nobody else's code: no widgets, no analytics. Hosts read from razorpay.js on 31 Dec 2026.
# form-action: a card payment leaves by a form to the bank's step. Every other page keeps SITE_HEADERS unchanged.
PAY_HEADERS = {
    **SITE_HEADERS,
    "Cross-Origin-Opener-Policy": "same-origin-allow-popups",
    "Referrer-Policy": "strict-origin",
    "Content-Security-Policy": ("default-src 'self'; script-src 'self' https://checkout.razorpay.com; style-src 'self' 'unsafe-inline'; font-src 'self'; "
                                "img-src 'self' data: https://cdn.razorpay.com; connect-src 'self' https://*.razorpay.com; frame-src https://*.razorpay.com; "
                                "worker-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; "
                                "form-action 'self' https://*.razorpay.com"),
}


def headers_for(path: str) -> Dict[str, str]:
    return PAY_HEADERS if path.strip("/") == "checkout" else SITE_HEADERS


FUND_KIN_MAX = 6
SHARE_QUEUE = 8     # task #919: share pictures being drawn or waiting; past it the general picture goes out


async def fund_row(pool, code: int) -> Optional[dict]:
    """The stored row behind the crawler page of /funds/<code> (seo.render_fund), None for no such scheme. Task #665 (part 6): the visitor list's columns
    (mf.LIST_COLS), the ISIN, the first day of the stored NAV history, the fund's other active plans and options, and for a payout option the Growth
    option of the same plan (mf.growth_siblings), so the page says what is stored about the scheme instead of two lines."""
    async with pool.acquire() as conn:
        rec = await conn.fetchrow(f"SELECT {LIST_COLS}, isin, family, (SELECT h.d0 FROM mf_history h WHERE h.code = s.code) AS hist_from, "
                                  "(SELECT count(*) FROM mf_schemes t WHERE t.family = s.family AND t.name = s.name AND t.plan = s.plan AND t.option_class = s.option_class "
                                  f"AND t.active AND t.code <> s.code) AS twins, ({ETF_OF_SCHEME}) AS etf FROM mf_schemes s WHERE code = $1", code)  # nosec B608 - fixed columns and sub-queries; the code is a bound parameter
        if not rec:
            return None
        row = dict(rec)
        if row.get("etf"):
            return row          # the page moves to /etfs/<symbol>
        row["kin"] = [dict(k) for k in await conn.fetch(
            f"SELECT code, plan, option_label, nav, nav_date FROM mf_schemes s WHERE family = $1 AND code <> $2 AND active AND ({ETF_OF_SCHEME}) IS NULL "
            f"ORDER BY plan, option_class, code LIMIT {FUND_KIN_MAX}", row["family"], code)] if row.get("family") else []   # nosec B608 - fixed sub-query; values are bound
        row["growth"] = (await growth_siblings(conn, [code])).get(code) if row.get("option_class") != "Growth" else None
    return row


# Logos and icons other sites may show (task #717, 13 Dec 2026). Every answer carries Cross-Origin-Resource-Policy: same-site (security.py), so a
# browser refused to draw a FinLit logo on any other site: Claude's connector directory said "Couldn't load an image from this URL" for
# /brand/icon-512.png (the founder's prompt P6 part A2), and the same held for OpenAI's directory, MCP lists and any page linking a FinLit logo.
# These public images say cross-origin instead (and any site may read them); every other file and page keeps same-site. Task #919 (22 Dec 2026): the
# blog's share pictures too, which each article names in og:image and in its structured data; Google Images' large preview is drawn on Google's page.
SHARED_ROOT_IMAGES = frozenset({"favicon.ico", "favicon-16.png", "favicon-32.png", "favicon-48.png", "favicon-96.png", "favicon-theme.svg",
                                "apple-touch-icon.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "og-finlit-1200x630.png"})


def shared_image(rel: str) -> bool:
    """A public logo, icon or share picture that other sites may show: everything under /brand/, the blog's share pictures
    (/blog/og/) and the icons at the site root."""
    return rel.startswith(("brand/", "blog/og/")) or rel in SHARED_ROOT_IMAGES


def _cache_control(rel: str) -> str:
    if rel.startswith("assets/"):
        return "public, max-age=31536000, immutable"  # hashed file names
    if rel in ("index.html", "sw.js", "theme-init.js", "version.json"):
        return "no-cache"
    return "public, max-age=3600"


def _accepts_br(accept_encoding: str) -> bool:
    """True when the browser lists br in Accept-Encoding without refusing it (q=0)."""
    for part in accept_encoding.lower().split(","):
        name, _, params = part.strip().partition(";")
        if name.strip() == "br":
            return params.replace(" ", "") not in ("q=0", "q=0.0", "q=0.00", "q=0.000")
    return False


def _media_type(path: Path) -> str:
    return mimetypes.guess_type(path.name)[0] or "application/octet-stream"


def brotli_copies(root: Path) -> Dict[str, Path]:
    """The build's Brotli copies, listed once when the website starts (the build inside the image never changes): "assets/<file>" -> its .br copy."""
    assets = root / "assets"
    if not assets.is_dir():
        return {}
    return {f"assets/{p.name[:-3]}": p for p in assets.iterdir() if p.name.endswith(".br") and p.is_file() and (assets / p.name[:-3]).is_file()}


def precompressed(copies: Dict[str, Path], rel: str, accept_encoding: str) -> Optional[Path]:
    """S6 (task #666): a build file's copy compressed once at build time with Brotli at its strongest (frontend/scripts/precompress.mjs, run by the
    Dockerfile), sent when the browser takes br. Caddy's on-the-fly gzip made the home page's code and styles 450 KB; these copies are 369 KB, so a
    phone on a slow line has the first view about 0.4 s sooner. Caddy leaves an answer that is already encoded as it is, and Cloudflare passes br
    through. Only /assets files have copies (`copies`, from brotli_copies); a missing copy, or a browser without br, gets the file as before."""
    return copies.get(rel) if _accepts_br(accept_encoding) else None


def mount_frontend(app: FastAPI, dist: Path, archive: Optional[Path] = None) -> bool:
    """Add the sitemap and the catch-all website route. Call last, after every /api route exists. Returns False when there is no build.
    `archive`: where old build files are kept after a deploy (task #682, finlit/asset_archive.py); this build's files are added to it now."""
    root = dist.resolve()
    index = root / "index.html"
    if not index.is_file():
        return False
    if archive is not None:
        asset_archive.archive_build(root / "assets", archive)
    copies = brotli_copies(root)   # S6 (task #666)
    shell: dict = {"mtime": 0.0, "text": ""}
    sharing: Dict[str, Any] = {"one": asyncio.Lock(), "waiting": 0}   # task #919: share pictures, drawn one at a time

    def shell_text() -> str:
        m = index.stat().st_mtime
        if shell["mtime"] != m:
            shell["text"], shell["mtime"] = index.read_text(encoding="utf-8"), m
        return shell["text"]

    def base_of(request: Request) -> str:
        settings = getattr(request.app.state, "settings", None)
        return getattr(settings, "public_site_url", "") or ""

    async def company(request: Request, symbol: str) -> Optional[tuple]:
        return await seofacts.page(request.app, symbol)   # task #663: shared with GET /api/stocks/{symbol}/answers, so both say the same

    async def directory(request: Request) -> dict:
        """Every company grouped by the first letter of its name; kept for an hour (one query serves the index, every letter page and the sitemap)."""
        hit, value = seo.recall("dir:all")
        if hit and value:
            return value  # type: ignore[return-value]
        async with request.app.state.store.pool.acquire() as conn:
            rows = await conn.fetch("SELECT symbol, name, sector FROM companies ORDER BY lower(name)")
        old = await renames.held(request.app)          # task #932: a company under its current symbol only
        groups = seo.bucket([(r["symbol"], r["name"], r["sector"]) for r in rows if r["symbol"] not in old])
        seo.remember("dir:all", groups, 3600.0)  # type: ignore[arg-type]
        return groups

    async def small_sector(app: Any, board: Dict[str, Any], slug: str) -> Optional[seo.Rendered]:
        """Task #921: a sector with too few counted stocks for a reading has no page of its own today, but had one, or gets one, on another day. Its address
        moves for now to the same sector's page on Discover, when this process knows that page (nothing is built or read from the database for it).
        The same sector by NSE's own tree (taxonomy.py), never by a likeness of names; None for any other address."""
        from . import taxonomy
        from .discovery.api import sector_pages
        from .discovery.board import slug_of
        few = next((g for g in board.get("too_few_stocks") or [] if isinstance(g, dict) and g.get("kind") == "sector" and g.get("slug") == slug), None)
        at = taxonomy.tree()["by"]["sector"].get(taxonomy.key(few.get("name"))) if few else None
        if at is None or any(isinstance(r, dict) and taxonomy.key(r.get("name")) == taxonomy.key(at["sector"]) for r in board.get("rows") or []):
            return None                     # a stray second spelling of a sector that has its page is no sector of its own
        path = f"sectors/{slug_of(at['macro_sector'])}/{slug_of(at['sector'])}"
        there = (await sector_pages(app, build=False) or {}).get(path)
        same = there and there["kind"] == "sector" and taxonomy.key(there["name"]) == taxonomy.key(at["sector"])
        return seo.moved_for_now(f"/discover/{path}") if same else None

    async def looked_up(request: Request, base: str, head: str, value: str) -> Optional[seo.Rendered]:
        """Task #662 (search pipeline S2): one value of a page type, looked up the way its page looks it up. A value its page does not know is a 404; None when
        the data is not at hand in this process (the plain app is served, as before)."""
        app = request.app
        if head == "funds/house":               # task #921: a fund house and its funds, from the list held for an hour
            from . import fundhouses
            house = (await fundhouses.held(app)).get(value)
            return seo.render_fund_house(base, house) if house else seo.not_found(base)
        if head == "etfs":
            from . import etf
            cache = await etf._load(app)
            by = cache["by"]                        # the page's own list of active ETFs (this process for two minutes, then Redis, then Postgres)
            sym = value.upper()
            row = by.get(sym)
            if row is None and etf.ISIN_RE.match(sym):     # an ETF's ISIN: the page opens the symbol's, so its address moves there
                hit = next((s for s, r in by.items() if (r.get("isin") or "").upper() == sym), None)
                return seo.moved(f"/etfs/{hit}") if hit else seo.not_found(base)
            if row is None:
                return seo.not_found(base)
            # task #665 (part 7): the expense ratio as the ETF list shows it (every ETF's, read in bulk and kept half an hour), with the reason when there is none
            t = (await etf._ters(app, cache.get("rows") or list(by.values()))).get(row.get("isin")) or {}
            return seo.render_etf(base, {**row, "category_label": etf.CATEGORIES.get(row.get("category") or "", {}).get("label"), "ter": t.get("value"),
                                         "ter_date": t.get("asOf"), "ter_why": None if t.get("value") is not None else t.get("unavailable")})
        if head == "ipo/year":                  # task #921: a year of IPOs, from the copy of the records the IPO pages read
            from . import ipoyears
            years = await ipoyears.held(app)
            if years is None:                   # the records could not be read (ipoapi has logged why): a failed lookup, not an empty year
                raise LookupError("the IPO records are not at hand")
            return seo.render_ipo_year(base, value, years) if value in years else seo.not_found(base)
        if head == "ipo":
            from . import ipoapi
            hit, rec = seo.recall(f"ipo:{value}")        # a number with no IPO, kept ten minutes, so a made-up address is not looked up again and again
            if not hit:
                # task #757: every IPO's record from one copy in memory (ipoapi.crawler_record), not two statements per page
                rec = await ipoapi.crawler_record(app.state.store, int(value))
                if rec is None:
                    seo.remember(f"ipo:{value}", None)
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
            return await small_sector(app, board or {}, value) or seo.not_found(base)      # `board`: the sectors' own, read last
        if head in ("superinvestors", "superinvestors/name"):
            from . import superinvestors as si
            d = await si.held(app)              # this process's answer or the stored copy, never a build: a build takes seconds and a crawler is not kept waiting
            if head == "superinvestors" and seo.tracked_investor(value):
                row = ((d or {}).get("investors") or {}).get(value) or {}       # the free list's row of the same key, when there is one
                facts = {"companies": row.get("companies"), "valueCr": row.get("valueCr"), "asOf": (d or {}).get("asOf"), "pricesAt": (d or {}).get("pricesAt")}
                if d is not None:   # task #665 part 9: the list's own rows (open to everyone) of the names the investor files under, the free fields only
                    facts["names"] = seo.superinvestor_rows(d, value)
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
            return seo.timeline_moved(value) if head == "timeline" else seo.render_prism(base, value.upper(), c[0])   # task #752: now part of /news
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
                    raise LookupError("the site backend did not answer with its posts")      # a failed lookup, never a wrong 404
                seo.remember("cms:list", posts)  # type: ignore[arg-type]
            post = next((x for x in posts if isinstance(x, dict) and x.get("slug") == value), None)  # type: ignore[union-attr]
            return seo.render_cms_post(base, value, post) if post else seo.not_found(base)
        return None

    async def lookup(request: Request, base: str, p: str) -> Optional[seo.Rendered]:
        """An address whose page depends on stored data (seo.is_known is None, or the company directory), looked up the way its page looks it up."""
        if p == "companies":
            return seo.render_directory(base, None, await directory(request))
        if p.startswith("funds/") and p.count("/") == 1:
            code = int(p.split("/", 1)[1])
            hit, row = seo.recall(f"mf:{code}")
            if not hit:
                row = await fund_row(request.app.state.store.pool, code)
                seo.remember(f"mf:{code}", row, 3600.0)  # type: ignore[arg-type]
            if not row:
                return seo.not_found(base)
            from . import fundhouses        # task #921 (PR D): the link up to its fund house
            house = None if row.get("etf") else await fundhouses.house_of(request.app, row["amc"])  # type: ignore[attr-defined]
            return seo.render_fund(base, code, {**row, "house": house})  # type: ignore[dict-item]
        if p.startswith("companies/"):
            return seo.render_directory(base, p.split("/", 1)[1], await directory(request))
        if p.startswith("stocks/"):
            c = await company(request, p.split("/", 1)[1])
            return seo.render_company(base, p.split("/", 1)[1], c[0], c[1], c[2] if len(c) > 2 else None, c[3] if len(c) > 3 else None) if c else seo.not_found(base)
        if seo.JOURNAL_POST.match(p):   # task #535: a News Journal post, only while it is published
            post = await newsjournal.published_for_seo(request.app.state.store.pool, p.rsplit("/", 1)[1])
            return seo.render_journal_post(base, post) if post else seo.not_found(base)
        if p == seo.DATA_STORIES or seo.DATA_STORY.match(p):   # task #787: the data stories; a story's figures are read once and kept (finlit/datastory.py)
            from . import datastory
            if p == seo.DATA_STORIES:
                return seo.render_data_stories(base, await datastory.read_days(request.app.state.store))
            story = datastory.BY_SLUG.get(p.rsplit("/", 1)[1])
            got = await datastory.figures(request.app.state.store, story) if story else None
            if story is None:
                return seo.not_found(base)
            return seo.render_data_story(base, story, *got) if got else seo.render_story_waiting(base, story)    # no stored figures yet: its name, and that
        if seo.THEME_PAGE.match(p):     # a theme of Discover, from the board the page itself reads
            from .discovery.api import theme_pages
            pages, slug = await theme_pages(request.app), p.rsplit("/", 1)[1]
            if pages is None:
                return None             # no company placed yet: the page says so itself
            t = pages.get(slug)
            if t is None:
                return seo.not_found(base)
            return seo.moved(f"/discover/themes/{t['moved']}") if t.get("moved") else seo.render_theme(base, slug, t)
        if seo.SECTOR_PAGE.match(p):    # a macro sector, sector or industry of Discover, from the same board
            from .discovery.api import sector_pages, theme_pages
            levels, key = await sector_pages(request.app), p[len("discover/"):]
            if levels is None:
                return None
            return seo.render_sector_page(base, key, levels, await theme_pages(request.app) or {}) if key in levels else seo.not_found(base)
        if p.startswith("discover/") and p[len("discover/"):] in seo.discover_looked_up():    # its lists, filing groups and call topics
            from .discovery import api as discover
            view, _, key = p[len("discover/"):].partition("/")
            levels = await discover.sector_pages(request.app)
            if view == "calls":
                calls = await discover.topic_pages(request.app)
                if not calls["companies"]:
                    return None             # no call read yet: the page says so itself
                return seo.render_topic(base, key, calls["topics"][key], levels or {}) if key else seo.render_calls(base, calls)
            if levels is None:
                return None
            if view == "sectors":
                return seo.render_sectors_view(base, levels)
            groups = await discover.group_pages(request.app) or {}
            return seo.render_group(base, key, groups[key], levels) if key else seo.render_changes(base, groups)
        if seo.LEARN_DOC.match(p):      # task #640: a Learn doc, only while it is published (and the learn_docs switch is on)
            from .learn.site import seo_page
            return await seo_page(request, base, p)
        head, _, value = p.rpartition("/")
        if head in seo.LOOKUP_PREFIXES:  # task #662: an ETF, an IPO, a sector, an investor, a timeline, FinLit Prism, a posted article
            return await looked_up(request, base, head, value)
        tid = p.split("/", 1)[1]
        from . import glossary_examples   # task #786: a ratio term's worked example on two listed companies' stored figures (None: no example)
        return seo.render_term(base, tid, await glossary_examples.for_term(request.app, tid) if tid in seo.TERMS else None) or seo.not_found(base)

    good: "OrderedDict[str, tuple]" = OrderedDict()        # task #917: address -> (when, title, share picture's card, the public page's head and body, packed), newest last

    def keep(key: str, r: seo.Rendered) -> None:
        good[key] = (time.monotonic(), r.title, r.card, zlib.compress(json.dumps([r.head, r.body]).encode(), 1))
        good.move_to_end(key)
        while len(good) > GOOD_COPIES:
            good.popitem(last=False)

    def failed(request: Request, base: str, p: str, bot: Optional[str], why: str) -> Optional[seo.Rendered]:
        """What a lookup that failed is answered with: the last good copy, else (for a crawler) "come back later". One log line either way."""
        at, title, card, packed = good.get(f"{base}/{p}", (float("-inf"), "", None, b""))
        if time.monotonic() - at < GOOD_COPY_S:
            log.warning("seo lookup failed (%s) for %s; the last good copy is served, %d minutes old", why, _one_line(p), (time.monotonic() - at) // 60, exc_info=True)
            head, body = json.loads(zlib.decompress(packed))
            return seo.Rendered(200, head, body, "index", title, card=card)      # with its card: /share/<page>.png (task #919) is drawn from it
        log.warning("seo lookup failed (%s) for %s; no copy is kept, %s", why, _one_line(p), "the crawler is asked to come back (503)" if bot else "the app draws the page", exc_info=True)
        if bot:
            request.state.seo_busy = True
        return None

    async def rendered(request: Request, path: str) -> Optional[seo.Rendered]:
        """This address's head and content; the 404 version for an address that does not exist; None when a lookup failed (the plain shell is served).
        Task #708: a crawler's lookup that ends with the database or Redis busy (store.TRANSIENT_DB_ERRORS: the pool's 5 s wait for a connection, a
        dropped connection) is tried once more after BUSY_PAUSE_S; when that fails too, request.state.seo_busy is set and page() asks the crawler to
        come back (503). A visitor is never kept waiting for a second try: the plain shell draws the page itself.
        Task #917: any lookup that truly fails (an error, a time-out, a busy database) is answered from the last good copy when one is kept, and only
        then with that 503. Data that is simply not there yet is no failure: the page answers 200 with its name and what is known."""
        base, p = base_of(request), seo.clean(path)
        known = seo.is_known(p)
        if known is False:
            return seo.not_found(base)
        if p == "companies" or known is None:
            bot = crawlers.bot_of(request.headers.get("user-agent", ""))
            tries = 2 if bot else 1
            for attempt in range(1, tries + 1):
                try:
                    found = await lookup(request, base, p)
                    if found is None:               # task #917: nothing is loaded that could say whether it exists: no failure, no 404, and not for search
                        return seo._held(base, p)
                    if found.status == 200 and found.robots == "index":
                        keep(f"{base}/{p}", found)
                    return found
                except TRANSIENT_DB_ERRORS:
                    if attempt < tries:
                        log.info("seo lookup busy for %s; trying once more", p)
                        await asyncio.sleep(BUSY_PAUSE_S)
                        continue
                    return failed(request, base, p, bot, "busy")
                except Exception:
                    return failed(request, base, p, bot, "error")
        if p in seo.PUBLIC:
            from . import seo_lists
            return seo.render_static(base, p, await seo_lists.of(request.app, p))     # task #921: a hub's own list, linked
        if seo.is_private(p):
            return seo.render_private(base, p)
        return seo.render_generic(base, p)

    async def sitemap_build(request: Request, last_xml: Optional[str], days_try_s: float) -> tuple:
        """(the sitemap index and its parts as one JSON text, the page types that could not be read). Those take their rows from the last good copy; without one they are left out, and the
        list of companies itself then raises."""
        store, missed, last = request.app.state.store, [], sitemapdays.listed(last_xml)

        async def part(name: str, read, kept):
            try:
                return await read()
            except Exception:
                log.warning("sitemap: %s could not be read", name, exc_info=True)
                missed.append(name)
                return kept()

        async def read_letters():
            groups = await directory(request)
            return tuple(k for k in seo.DIR_LETTERS if groups.get(k))

        async def read_funds():
            async with store.pool.acquire() as conn:
                return tuple((r["code"], r["day"]) for r in await conn.fetch(f"SELECT code, GREATEST(aum_asof, ter_date) AS day FROM mf_schemes s WHERE active AND plan = 'Direct' AND option_class = 'Growth' AND ({ETF_OF_SCHEME}) IS NULL ORDER BY code"))  # nosec B608 - a fixed sub-query; ETFs are listed under /etfs

        async def read_journal():                 # task #535: published News Journal posts
            return tuple(await newsjournal.sitemap_rows(store.pool))

        async def read_etfs():                    # task #662: each active ETF (the ETF list's own rows)
            from . import etf
            return tuple((r["symbol"], r.get("price_date")) for r in (await etf._load(request.app))["rows"])

        async def read_ipos():                    # task #662: each IPO record
            async with store.pool.acquire() as conn:
                return tuple((r["ig_id"], r["day"]) for r in await conn.fetch("SELECT ig_id, COALESCE(listing_date, close_date, open_date) AS day FROM ipo_gmp ORDER BY ig_id"))

        async def read_stories():                 # task #787: the data stories, dated by the day their figures were read
            from . import datastory
            return await datastory.read_days(store)

        async def read_learn():
            from .learn import site
            return await site.sitemap_paths(store)

        async def read_themes():                  # the themes of Discover that may be indexed, from the board its page reads
            from .discovery.api import theme_pages
            return tuple((s, seo._day(t["to"])) for s, t in (await theme_pages(request.app) or {}).items() if seo.theme_indexed(t))

        async def read_sectors():                 # its macro sectors, sectors and industries, the same way
            from .discovery.api import sector_pages
            return tuple((k, seo._day(s["to"])) for k, s in (await sector_pages(request.app) or {}).items() if seo.sector_indexed(s))

        def kept_sectors():
            return tuple((p[len("discover/"):], d) for p, d in last.items() if p.startswith(("discover/sectors/", "discover/industries/")))

        async def read_views():                   # its other views, filing groups and call topics that may be indexed, each dated by its newest document
            from .discovery import api as discover
            levels, groups, calls = await discover.sector_pages(request.app) or {}, await discover.group_pages(request.app) or {}, await discover.topic_pages(request.app)
            out = [(f"changes/{k}", seo._day(g["latest"][0][0]) if g["latest"] else None) for k, g in groups.items() if seo.group_indexed(g)]
            out += [("changes", max((d for _, d in out if d), default=None))] if out else []
            if levels:
                out.append(("sectors", max((d for d in (seo._day(s["to"]) for s in levels.values()) if d), default=None)))
            topics = [(f"calls/{k}", seo._day(t["to"])) for k, t in calls["topics"].items() if seo.group_indexed(t)]
            return tuple(out + topics + ([("calls", seo._day(calls["newest"]))] if topics else []))

        def kept_views():
            return tuple((k, last[f"discover/{k}"]) for k in sorted(seo.discover_looked_up()) if f"discover/{k}" in last)

        async def read_houses():                  # task #921: the fund houses' pages, from the list those pages read
            from . import fundhouses
            return tuple(await fundhouses.held(request.app))

        async def read_years():                   # task #921: the years of IPOs, the same way
            from . import ipoyears
            years = await ipoyears.held(request.app)
            if years is None:
                raise LookupError("the IPO records are not at hand")
            return tuple(y for y in years if y)

        def kept_stories():
            from . import datastory
            return {x.slug: last[x.path] for x in datastory.STORIES if last.get(x.path)} if seo.DATA_STORIES in last else None

        def kept_learn():
            from .learn import tree
            return tuple((d["slug"], last[seo.clean(d["slug"])]) for d in tree.phase1() if seo.clean(d["slug"]) in last)

        try:
            companies, dated = await sitemapdays.companies(store, days_try_s)
        except Exception:
            companies, dated = sitemapdays.under(last, "stocks/"), True
            if not companies:
                raise
            missed.append("companies")
        if not dated:
            missed.append("the companies' days")
            companies = [(sym, last.get(f"stocks/{sym}")) for sym, _ in companies]
        letters = await part("letters", read_letters, lambda: tuple(k for k in seo.DIR_LETTERS if f"companies/{k}" in last))
        funds = await part("funds", read_funds, lambda: tuple((int(c), d) for c, d in sitemapdays.under(last, "funds/") if c.isdigit()))
        journal = await part("journal", read_journal, lambda: tuple(sitemapdays.under(last, "news/journal/")))
        etfs = await part("etfs", read_etfs, lambda: tuple(sitemapdays.under(last, "etfs/")))
        ipos = await part("ipos", read_ipos, lambda: tuple((int(i), d) for i, d in sitemapdays.under(last, "ipo/") if i.isdigit()))
        houses = await part("fund houses", read_houses, lambda: tuple(h for h, _ in sitemapdays.under(last, "funds/house/")))
        years = await part("years of IPOs", read_years, lambda: tuple(y for y, _ in sitemapdays.under(last, "ipo/year/")))
        stories = await part("data stories", read_stories, kept_stories)
        learn = await part("learn", read_learn, kept_learn)
        themes = await part("themes", read_themes, lambda: tuple(sitemapdays.under(last, "discover/themes/")))
        sectors = await part("sectors", read_sectors, kept_sectors)
        views = await part("discover views", read_views, kept_views)
        from . import content_dates
        base = base_of(request)
        old = await renames.held(request.app)          # task #932: an old symbol's address leads to the current one, so only that is listed
        companies = [(sym, day) for sym, day in companies if sym not in old]
        return json.dumps(seo.sitemap_set(base, seo.sitemap_rows(base, companies, datetime.now(timezone.utc).date(), letters, funds, journal, learn, etfs,
                                                                 ipos, stories, content_dates.dated(), houses, years, themes, sectors, views))), missed

    async def sitemap_new(request: Request, last: Optional[str], days_try_s: float) -> str:
        """Build the sitemap and keep it: an hour when it is whole, SITEMAP_AGAIN_S when a page type could not be read. The last good copy is replaced by
        a whole one only."""
        redis = request.app.state.store.redis
        body, missed = await sitemap_build(request, last, days_try_s)
        try:
            await redis.set(seo.SITEMAP_KEY, body, ex=SITEMAP_AGAIN_S if missed else 3600)
            if not missed:
                await redis.set(seo.SITEMAP_LAST_KEY, body, ex=SITEMAP_LAST_S)
        except Exception:   # nosec B110 - Redis down: built each time
            pass
        return body

    async def sitemap_behind(request: Request, last: str) -> None:
        """The new sitemap, built after the reader was answered with the last good one; one at a time for all processes. When it fails, the lock stays
        for its SITEMAP_AGAIN_S, so a busy database is asked again then and not by every reader."""
        redis = request.app.state.store.redis
        try:
            if not await redis.set(seo.SITEMAP_LOCK_KEY, "1", nx=True, ex=SITEMAP_AGAIN_S):
                return
            await sitemap_new(request, last, 10.0)
            await redis.delete(seo.SITEMAP_LOCK_KEY)
        except Exception:
            log.warning("sitemap: not rebuilt; the last good copy stays", exc_info=True)

    async def sitemap_files(request: Request) -> dict:
        """The sitemap index and its parts (seo.sitemap_set), always from one and the same build."""
        return json.loads(await sitemap_copy(request))

    async def sitemap_copy(request: Request) -> str:
        """The hour's copy (JSON); else, at once, the last good one while the new one is built behind it. Only when there is neither is it built in the request."""
        redis = request.app.state.store.redis

        async def kept(key: str) -> Optional[str]:
            try:
                v = await redis.get(key)
            except Exception:
                return None
            return v.decode() if isinstance(v, bytes) else v

        async def whole(key: str) -> Optional[str]:
            v = await kept(key)
            try:
                return v if v and "index" in json.loads(v) else None
            except (ValueError, TypeError):   # a damaged copy counts as none
                return None

        body = await whole(seo.SITEMAP_KEY)
        if body:
            try:   # a copy made before there was a last good one (the first hour after the deploy) becomes it, if it was kept as a whole one
                if not await redis.exists(seo.SITEMAP_LAST_KEY) and await redis.ttl(seo.SITEMAP_KEY) > SITEMAP_AGAIN_S:
                    await redis.set(seo.SITEMAP_LAST_KEY, body, ex=SITEMAP_LAST_S)
            except Exception:   # nosec B110 - the next reader tries again
                pass
            return body
        last = await whole(seo.SITEMAP_LAST_KEY)
        if last:
            task = asyncio.create_task(sitemap_behind(request, last))
            behind.add(task)
            task.add_done_callback(behind.discard)
            return last
        async with first_build:   # readers who come together wait for one build
            return await whole(seo.SITEMAP_KEY) or await sitemap_new(request, await kept(seo.SITEMAP_BEFORE_KEY), sitemapdays.WEB_TRY_S)

    behind: set = set()   # a running task is held here, or it could be collected before it ends
    first_build = asyncio.Lock()

    @app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    async def sitemap(request: Request):
        """The sitemap index (task #664 part 3): one sitemap per page type, at /sitemaps/<part>.xml."""
        return Response((await sitemap_files(request))["index"], media_type="application/xml", headers={"Cache-Control": "public, max-age=3600", **SITE_HEADERS})

    @app.api_route("/sitemaps/{part}.xml", methods=["GET", "HEAD"], include_in_schema=False)
    async def sitemap_part(request: Request, part: str):
        body = (await sitemap_files(request)).get(part) if part in seo.SITEMAP_PARTS else None
        if body is None:
            return Response("Not found", status_code=404, media_type="text/plain", headers={"X-Robots-Tag": "noindex"})
        return Response(body, media_type="application/xml", headers={"Cache-Control": "public, max-age=3600", **SITE_HEADERS})

    async def page(request: Request, path: str) -> Response:
        """A page of the app: the shell with this address's head and crawler text in it (the plain shell when a lookup failed; for a crawler whose
        lookup found the database busy twice, a 503 that asks it to come back, task #708)."""
        one = seo.one_address(path)         # task #917: this page's one address, when it was asked for another way (/stocks/tcs/, //stocks//TCS)
        current = await current_page(request, path if one is None else one)
        if current is not None:
            return current
        r = await rendered(request, path if one is None else one)
        if one is not None and r is not None and r.status == 200:       # one 301, with the query; a page that does not exist is a 404 here, not after a move
            q = request.url.query
            return RedirectResponse("/" + quote(one, safe="/&") + (f"?{q}" if q else ""), status_code=301, headers={"Cache-Control": f"public, max-age=3600, s-maxage={edgecache.EDGE_SECONDS}", **SITE_HEADERS})
        if r is not None and r.location and r.status == 302:   # task #921: for now only, so nobody keeps it, and without the query
            return RedirectResponse(r.location, status_code=302, headers={"Cache-Control": edgecache.PRIVATE, **SITE_HEADERS})
        if r is not None and r.location:   # task #542 (item 14): an ETF's fund address opens its one page, /etfs/<symbol>, the query string kept
            q = request.url.query
            return RedirectResponse(r.location + ((("&" if "?" in r.location else "?") + q) if q else ""), status_code=301, headers={"Cache-Control": f"public, max-age=3600, s-maxage={edgecache.EDGE_SECONDS}", **SITE_HEADERS})
        headers = {"Cache-Control": edgecache.page_cache(request.scope, path, r), **headers_for(path)}   # task #673: who may keep this page
        if r is None and getattr(request.state, "seo_busy", False):   # task #708: a crawler, the database busy twice (rendered())
            return Response("FinLit is busy for a moment. Please try this page again in two minutes.\n", status_code=503, media_type="text/plain",
                            headers={"Retry-After": str(BUSY_RETRY_AFTER_S), "Cache-Control": "no-store", **SITE_HEADERS})
        if r is None:
            return FileResponse(index, headers=headers)
        if r.robots == "noindex":
            headers["X-Robots-Tag"] = "noindex, follow" if r.follow else "noindex, nofollow"
        return Response(seo.inject(shell_text(), r), status_code=r.status, media_type="text/html", headers=headers)

    async def current_page(request: Request, p: str, before: str = "", after: str = "") -> Optional[Response]:
        """Task #932: one 301 from a page of a company's old symbol to the same page of its current one (finlit/renames.py), the query kept; None for
        every other page. `before` and `after`: what the address has around the page (/share/<page>.png, <page>.md)."""
        p = seo.clean(p)
        if not p.startswith(tuple(h + "/" for h in renames.PAGES)):
            return None
        to = renames.moved_path(await renames.held(request.app), p)
        if to is None:
            return None
        q = request.url.query
        return RedirectResponse(f"/{before}{quote(to, safe='/&')}{after}" + (f"?{q}" if q else ""), status_code=301,
                                headers={"Cache-Control": f"public, max-age=3600, s-maxage={edgecache.EDGE_SECONDS}", **SITE_HEADERS})

    async def share_picture(request: Request, p: str) -> Response:
        """Task #919: a page's own share picture, /share/<page>.png (seo.py names it in the page's head). Drawn on request in a worker thread, one at a
        time (about 10 ms); nothing is kept here, Cloudflare keeps it. While the lookup is busy, a drawing fails or more than SHARE_QUEUE wait, the site's general
        picture goes out for a minute, so a link never shows without one. A page that has none (unknown, noindex, another kind) is a 404."""
        headers = {**SITE_HEADERS, "Cross-Origin-Resource-Policy": "cross-origin", "Access-Control-Allow-Origin": "*"}
        current = await current_page(request, p, "share/", ".png")
        if current is not None:
            return current
        r = await rendered(request, p)
        if r is not None and (r.card is None or r.status != 200 or r.robots != "index" or r.location or r.card.path != seo.clean(p)):
            return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store", **SITE_HEADERS})
        if r is not None and r.card is not None and sharing["waiting"] < SHARE_QUEUE and share_pictures.address(r.card):
            sharing["waiting"] += 1
            try:
                async with sharing["one"]:
                    body = await asyncio.to_thread(share_pictures.draw, r.card)
                return Response(body, media_type="image/png", headers={"Cache-Control": "public, max-age=604800", **headers})
            except Exception:
                log.warning("share picture failed for %s", p, exc_info=True)
            finally:
                sharing["waiting"] -= 1
        general = root / seo.OG_IMAGE.lstrip("/")
        if not general.is_file():
            return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store", **SITE_HEADERS})
        return FileResponse(general, media_type="image/png", headers={"Cache-Control": "public, max-age=60", **headers})

    async def markdown_copy(request: Request, p: str) -> Response:
        """Task #678: a public page's own crawler text as Markdown (finlit/seo_md.py), at its address with ".md" added. Only a page answering
        200 that may be indexed has one; a 404, a private or noindex page, an address that moved and /prism (seo_md.NO_COPY) answer 404."""
        plain = {"Cache-Control": "no-store", **SITE_HEADERS}
        missing = Response("not found", status_code=404, media_type="text/plain", headers=plain)
        if not seo_md.copied(seo.clean(p)):
            return missing
        current = await current_page(request, p, after=".md")
        if current is not None:
            return current
        r = await rendered(request, p)
        if r is None:                       # a lookup failed: no shell to fall back on here, so a short busy answer the reader can try again
            return Response("FinLit is busy for a moment. Please try this page again in two minutes.", status_code=503, media_type="text/plain",
                            headers={"Retry-After": "120", **plain})
        url = seo_md.canonical_of(r.head) if r.status == 200 and not r.location and r.robots == "index" and r.body else None
        if url is None:
            return missing
        return Response(seo_md.to_markdown(r.body, base_of(request), url), media_type="text/markdown; charset=utf-8",
                        headers={"Cache-Control": "no-cache", "Link": f'<{url}>; rel="canonical"', **SITE_HEADERS})

    app.state.site_page = page   # task #665: /mcp belongs to the MCP server's route, which hands a browser (or a crawler) this page

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    async def website(path: str, request: Request):
        if path == "api" or path.startswith("api/"):
            return JSONResponse({"status": "not_found"}, status_code=404, headers={"Cache-Control": "no-store"})
        if path.endswith(".map"):           # source maps are never served, even if a build leaves one behind: they carry the unminified code (task #79)
            return Response("not found", status_code=404, media_type="text/plain", headers={"Cache-Control": "no-store"})
        moved = seo.redirect_for(seo.one_address(path) or path, request.url.query)      # task #917: /IPO/All/ too goes to its last address at once
        if moved is not None:               # an address that moved for good (seo.REDIRECTS, task #283): a 301, the query string dropped (kept for seo.KEEP_QUERY, task #329)
            return RedirectResponse(moved, status_code=301, headers={"Cache-Control": f"public, max-age=86400, s-maxage={edgecache.EDGE_SECONDS}", **SITE_HEADERS})
        if path.startswith("share/") and path.endswith(".png"):   # task #919
            return await share_picture(request, path[len("share/"):-len(".png")])
        target = (root / path).resolve()
        if path and target.is_file() and root in target.parents:
            rel = target.relative_to(root).as_posix()
        elif not path.startswith("assets/") and seo_md.page_of(path) is not None:   # a page's Markdown copy (task #678): /stocks/TCS.md, /index.md
            return await markdown_copy(request, seo_md.page_of(path) or "")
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
            return await page(request, path)
        response: Response = FileResponse(target)
        squeezed = precompressed(copies, rel, request.headers.get("accept-encoding", ""))
        if squeezed is not None:            # S6 (task #666): the build's Brotli copy, from the list made at start (brotli_copies)
            response = FileResponse(squeezed, media_type=_media_type(target))
            response.headers["Content-Encoding"] = "br"
        if rel.startswith("assets/"):
            response.headers["Vary"] = "Accept-Encoding"
        if rel.startswith(".well-known/") and "." not in rel.rsplit("/", 1)[-1]:
            # an extensionless file under .well-known (the MCP Registry's domain proof, task #678) is one plain-text line, not a download
            response.headers["content-type"] = "text/plain; charset=utf-8"
        response.headers["Cache-Control"] = _cache_control(rel)
        for key, value in SITE_HEADERS.items():
            response.headers[key] = value
        if rel.startswith("blog/pdf/") and rel.endswith(".pdf"):   # an article's PDF is the same text: search engines are pointed at the article
            slug = rel[len("blog/pdf/"):-len(".pdf")]
            if any(a["slug"] == slug for a in ARTICLES):
                response.headers["Link"] = f'<{base_of(request)}/blog/{slug}>; rel="canonical"'
        if shared_image(rel):
            response.headers["Cross-Origin-Resource-Policy"] = "cross-origin"
            response.headers["Access-Control-Allow-Origin"] = "*"
        return response

    return True
