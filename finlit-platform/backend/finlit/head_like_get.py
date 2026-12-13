"""HEAD answered like GET (task #718, 13 Dec 2026).

FastAPI's GET routes do not answer HEAD. A HEAD request for /api/health, /api/ping, /.well-known/mcp.json or /api/stocks/TCS/answers
passed them by and reached the website's catch-all (or the site-backend forward), which answered 404 while GET answered 200. Link checkers,
directory forms and uptime tools often send HEAD first (found by the founder's browser prompt P6 part A2 on Claude's connector directory),
and a 404 can mark the address broken.

A HEAD request is answered as it always was, unless that answer is 404 or 405: then the same request is asked again as GET, and GET's
status and headers are sent without its body (HTTP's rule for HEAD). So every address answers HEAD as its GET does, whichever route or
router holds it, with no list of routes to keep. Only HEAD requests that missed are asked twice; a GET route does not change anything
(the unsubscribe link, for one, only sends the browser on to a page that asks for the click). Pure ASGI; other methods pass straight through.
"""
from __future__ import annotations

from starlette.types import ASGIApp, Message, Receive, Scope, Send

MISSED = (404, 405)


class HeadLikeGet:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send):
        if scope["type"] != "http" or scope.get("method") != "HEAD":
            return await self.app(scope, receive, send)
        missed = False

        async def as_head(message: Message):
            nonlocal missed
            if message["type"] == "http.response.start" and message["status"] in MISSED:
                missed = True
            if not missed:
                await send(message)

        await self.app(scope, receive, as_head)
        if not missed:
            return
        asked = False

        async def no_body() -> Message:
            nonlocal asked
            if not asked:           # the HEAD request had no body, and the first answer may have read the request already
                asked = True
                return {"type": "http.request", "body": b"", "more_body": False}
            return await receive()  # then the client's own messages (a disconnect)

        async def headers_only(message: Message):
            if message["type"] == "http.response.body":
                message = {"type": "http.response.body", "body": b"", "more_body": message.get("more_body", False)}
            await send(message)

        await self.app(dict(scope, method="GET"), no_body, headers_only)
