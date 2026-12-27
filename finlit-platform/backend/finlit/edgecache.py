"""Which website pages Cloudflare may keep for a few minutes (task #673, launch stage L7; docs/launch-readiness/EDGE-CACHE.md).

The owner's rule of 11 Dec 2026: a shared cache never mixes people or plans. A page may be kept only when its HTML is the same for everyone, the
answer says `public`, and the request carried no session cookie. Two layers hold it:

    page_cache()        decides for one page of the site (web.py). A page is refused unless every condition below is met, so a new kind of page stays
                        out until it is added to SHARED_FAMILIES (or seo.PUBLIC, whose pages are fixed text).
    SharedCacheGuard    the last word, around the whole app: HTML answered to a signed-in request, and any answer that sets a cookie, never leaves
                        as `public`, whatever route made it. It also gives a kept page, and nothing else, the EDGE header below.

The website keeps no HTML at Cloudflare without the owner's cache rule. Browsers ask every time (max-age=0).

When the server does not answer (23 Dec 2026: 1.5 minutes without the site during a deploy). `s-maxage` and `must-revalidate` in Cache-Control both forbid
Cloudflare to use a copy that is past its five minutes, so a kept page failed with the server. Cloudflare reads its own header first, ignores
Cache-Control when that one is there, and does not pass it on to browsers; EDGE says what Cloudflare may do with an older copy, for a limited time.
Because it wins over `private`, it must never be on any other answer: only SharedCacheGuard writes it. Sources: docs/launch-readiness/EDGE-CACHE.md.

The figures behind a page (task #720). API_ROUTES is the whole list of /api addresses Cloudflare may keep, for a minute and nothing older. Every other
/api answer tells Cloudflare "no-store" in that same header, also the many that say `public` for browsers: nobody has checked those for a shared cache.
By itself this changes nothing: Cloudflare keeps no /api answer until the owner adds a second cache rule, and browsers never see the header.
"""
from __future__ import annotations

import re
from typing import Any, List, Tuple

from . import seo

# Five minutes: long enough to take a rush of visitors or a crawl, short enough that a deploy, a corrected figure or an unpublished post is out
# everywhere five minutes later. The build files an older copy names stay for 7 days (asset_archive.KEEP_DAYS, task #682).
EDGE_SECONDS = 300
SHARED = f"public, max-age=0, s-maxage={EDGE_SECONDS}, must-revalidate"
# After the five minutes: for ten more a visitor gets the kept copy at once while Cloudflare fetches the new one, so a server that hangs is not
# noticed; and for an hour the kept copy stands in when the server answers with an error or cannot be reached. Then the error shows.
BEHIND_SECONDS = 600
ERROR_SECONDS = 3600
EDGE_HEADER = b"cloudflare-cdn-cache-control"
EDGE = f"public, max-age={EDGE_SECONDS}, stale-while-revalidate={BEHIND_SECONDS}, stale-if-error={ERROR_SECONDS}"
# /api answers that are the same for everyone, by address and exact query (task #720). An address belongs here only when its route never looks at who
# is asking: tests/test_edge_api_720.py calls each one with the member lookup and the cookies set to fail. No prices: /api/search/live is left out.
# /leadership looks for an administrator while its switch is off, and then answers `private`, which keeps it out (see _kept_api).
API_SECONDS = 60
_SYMBOL = r"[A-Za-z0-9&_\-]{1,24}"          # no dot: an address with a dot is outside both cache rules
API_ROUTES: Tuple[Tuple[Any, bytes], ...] = tuple((re.compile(rx), q) for rx, q in (
    (rf"/api/stocks/{_SYMBOL}/(?:answers|financials|trading|leadership|milestones|ownership-insights)", b""),
    (r"/api/stocks/search-index", b""),
    (rf"/api/taxonomy/company/{_SYMBOL}", b""),
    (rf"/api/batch/stocks/{_SYMBOL}/sections", b"names=events,ownership"),
    (r"/api/mf/[0-9]{1,7}(?:/facts|/portfolio|/aum-watch|/ai-swot)?", b""),
))
API_EDGE = f"public, max-age={API_SECONDS}, stale-if-error=0"     # without the last part Cloudflare may show an older copy after an error, for as long as it has one
API_NEVER = "no-store"
# Never in a shared cache. The browser may hold the page for Back and Forward, but asks before using it again: the HTML has nothing personal in it.
PRIVATE = "private, no-cache"
NEVER = "private, no-store"        # an answer that sets a cookie: not even in the browser

# The session cookie's name with and without its __Host- prefix (auth/service.py cookie_name). Cloudflare's rule looks for the same text.
SESSION_MARK = b"fl_session"

# Pages with a value in the address. Each is drawn from the address and the stored data alone: nothing in web.py's lookups reads the session.
SHARED_FAMILIES: Tuple[str, ...] = (
    "stocks/", "companies/", "funds/", "etfs/", "ipo/", "glossary/", "superinvestors/", "blog/", "news/journal/", "learn/", "research/data/", "discover/",
)


def shared_route(path: str) -> bool:
    """A page address whose HTML is the same for everyone. `path` as asked for, with or without slashes around it."""
    p = seo.clean(path)
    if seo.is_private(p):
        return False
    return p in seo.PUBLIC or p == seo.DATA_STORIES or p.startswith(SHARED_FAMILIES)


def _signed(headers: Any) -> bool:
    """The request carries a session cookie or a token. `headers`: the raw (name, value) pairs of an ASGI scope."""
    return any((k == b"cookie" and SESSION_MARK in v) or k == b"authorization" for k, v in headers)


def signed(scope: dict) -> bool:
    """Someone who is (or was) signed in asks: the server must not send them what is for visitors only (task #666, the home page)."""
    return _signed(scope.get("headers") or ())


def page_cache(scope: dict, path: str, page: Any) -> str:
    """The Cache-Control of one page of the site. `page` is its seo.Rendered, or None when the lookup failed and the plain shell is sent."""
    ok = (page is not None and page.status == 200 and page.robots == "index" and shared_route(path)
          and not scope.get("query_string")               # a query can carry anything (a reset token, a filter): never kept
          and not _signed(scope.get("headers") or ()))
    return SHARED if ok else PRIVATE


def _kept_page(scope: dict, message: dict, headers: List[Tuple[bytes, bytes]]) -> bool:
    """The answer is one page_cache() lets Cloudflare keep, and nothing about it or its request says otherwise."""
    names = [k.lower() for k, _ in headers]
    return (message.get("status") == 200 and scope.get("method") in ("GET", "HEAD") and not scope.get("query_string")
            and [v for k, v in headers if k.lower() == b"cache-control"] == [SHARED.encode()]
            and any(k.lower() == b"content-type" and v.lower().startswith(b"text/html") for k, v in headers)
            and b"set-cookie" not in names and b"x-robots-tag" not in names)


def api_route(path: str, query: bytes) -> bool:
    """An /api address on the list. `path` decoded, `query` as sent."""
    return any(rx.fullmatch(path) and query == q for rx, q in API_ROUTES)


def _kept_api(scope: dict, path: str, message: dict, headers: List[Tuple[bytes, bytes]]) -> bool:
    """An answer on the list, to a request with nothing of a person in it, that the route itself calls public. A 304 counts: it is how the server tells
    Cloudflare that its copy is still right."""
    asked = {k.lower() for k, _ in scope.get("headers") or ()}
    names = [k.lower() for k, _ in headers]
    cache = [v.lower() for k, v in headers if k.lower() == b"cache-control"]
    return (message.get("status") in (200, 304) and scope.get("method") in ("GET", "HEAD") and api_route(path, scope.get("query_string") or b"")
            and not asked & {b"cookie", b"authorization", b"origin"} and b"set-cookie" not in names
            and len(cache) == 1 and cache[0].startswith(b"public"))


def _public(value: bytes) -> bool:
    v = value.lower()
    return b"public" in v or b"s-maxage" in v


class SharedCacheGuard:
    """Pure ASGI middleware: turns `public` into `private, no-store` on an answer that sets a cookie, and into `private, no-cache` on
    HTML answered to a signed-in request. Then EDGE goes on a kept page, API_EDGE on a listed /api answer and API_NEVER on
    every other one, and any header of that kind comes off all the rest."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        signed = _signed(scope.get("headers") or ())
        path = scope.get("path") or ""                       # read now: a retired symbol's address is rewritten further in
        api = path.startswith("/api/") and "." not in path     # a file (a logo) is kept by its ending, as before

        async def guarded(message: dict) -> None:
            if message.get("type") == "http.response.start":
                headers: List[Tuple[bytes, bytes]] = list(message.get("headers") or ())
                if any(k.lower() == b"cache-control" and _public(v) for k, v in headers):
                    html = any(k.lower() == b"content-type" and v.lower().startswith(b"text/html") for k, v in headers)
                    sets_cookie = any(k.lower() == b"set-cookie" for k, _ in headers)
                    if sets_cookie or (signed and html):
                        kept = [(k, v) for k, v in headers if k.lower() != b"cache-control"]
                        headers = kept + [(b"cache-control", (NEVER if sets_cookie else PRIVATE).encode())]
                headers = [(k, v) for k, v in headers if k.lower() not in (EDGE_HEADER, b"cdn-cache-control")]
                if not signed and _kept_page(scope, message, headers):
                    headers.append((EDGE_HEADER, EDGE.encode()))
                elif api:
                    headers.append((EDGE_HEADER, (API_EDGE if _kept_api(scope, path, message, headers) else API_NEVER).encode()))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, guarded)
