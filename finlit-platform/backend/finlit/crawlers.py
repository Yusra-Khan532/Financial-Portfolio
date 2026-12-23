"""AI and search crawler visits, counted per bot per day (task #678 part 3, search pipeline S10; docs/search-growth/COVERAGE-2026-12.md).

The server keeps no per-request access log (the app runs with --no-access-log and Caddy's site block writes none), so the crawlers that read
the site are counted here, as requests arrive:

    CrawlerCount     pure ASGI middleware: a request whose User-Agent names a known bot adds 1 to that bot's total for the day (India dates),
                     to the kind of address it asked for (page, robots, sitemap, llms, mcp, api, file) and to the class of the answer it got
                     (2xx, 3xx, 4xx, 5xx). Everything else passes through untouched; a fault here never changes or delays an answer.
    GET /api/admin/crawlers?days=14   administrators: the totals per day, newest first (Console > Monitoring).

Nothing that identifies anyone is kept: no address, no path, no full User-Agent, only the bot's name from the list below and the counts. One
Redis hash a day (crawl:day:YYYY-MM-DD), kept DAYS_KEPT days (docs/STORAGE.md, 13 Dec 2026). The name is what the request claims; it is not
checked against the bot's published addresses, so a request faking a crawler's name counts as that crawler.

Google-Extended and Applebot-Extended are robots.txt tokens, not crawlers: Google and Apple read pages with Googlebot and Applebot and
apply those tokens to what they do with them, so their visits are in the Googlebot and Applebot rows.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .auth.routes import NO_STORE, Ctx, admin_ctx
from .botlane import BOT, DAYS_KEPT, KEY, day_key  # noqa: F401  (#899: the one day hash; BOT routes a crawler's builds to the low queue)

log = logging.getLogger("finlit.crawlers")
IST = ZoneInfo("Asia/Kolkata")

# (name shown in the Console, pattern in the User-Agent). Checked in order: the first match wins, so a specific name comes before a general one
# (OAI-SearchBot and ChatGPT-User before GPTBot; Perplexity-User before PerplexityBot). The last row catches any other self-declared bot.
BOTS: Tuple[Tuple[str, str], ...] = (
    ("OAI-SearchBot", r"OAI-SearchBot"),
    ("ChatGPT-User", r"ChatGPT-User"),
    ("GPTBot", r"GPTBot"),
    ("Claude-SearchBot", r"Claude-SearchBot"),
    ("Claude-User", r"Claude-User"),
    ("ClaudeBot", r"ClaudeBot|anthropic-ai|Claude-Web"),
    ("Perplexity-User", r"Perplexity-User"),
    ("PerplexityBot", r"PerplexityBot"),
    ("Google-InspectionTool", r"Google-InspectionTool"),
    ("GoogleOther", r"GoogleOther"),
    ("Googlebot", r"Googlebot|Storebot-Google|Google-Site-Verification"),
    ("bingbot", r"bingbot|BingPreview|msnbot"),
    ("DuckDuckBot", r"DuckDuckBot|DuckAssistBot"),
    ("Applebot", r"Applebot"),
    ("Amazonbot", r"Amazonbot"),
    ("Meta", r"meta-externalagent|meta-externalfetcher|facebookexternalhit|FacebookBot"),
    ("MistralAI-User", r"MistralAI-User"),
    ("Bytespider", r"Bytespider"),
    ("CCBot", r"CCBot"),
    ("YandexBot", r"YandexBot|YandexAccessibilityBot"),
    ("Baiduspider", r"Baiduspider"),
    ("other bots", r"bot\b|bot/|crawler|spider|slurp"),
)
_RULES = tuple((name, re.compile(pattern, re.I)) for name, pattern in BOTS)
_ANY = re.compile("|".join(f"(?:{p})" for _, p in BOTS), re.I)
KINDS = ("page", "robots", "sitemap", "llms", "mcp", "api", "file")
NAMES = tuple(name for name, _ in BOTS)


def bot_of(user_agent: str) -> Optional[str]:
    """The bot a User-Agent names, or None for a person's browser (and for an empty one)."""
    if not user_agent or not _ANY.search(user_agent):
        return None
    for name, rule in _RULES:
        if rule.search(user_agent):
            return name
    return None


def kind_of(path: str) -> str:
    """The kind of address, never the address itself."""
    if path == "/robots.txt":
        return "robots"
    if path.startswith("/sitemap") and path.endswith(".xml"):
        return "sitemap"
    if path in ("/llms.txt", "/llms-full.txt"):
        return "llms"
    if path in ("/mcp", "/.well-known/mcp.json"):
        return "mcp"
    if path == "/api" or path.startswith("/api/"):
        return "api"
    if "." in path.rsplit("/", 1)[-1]:
        return "file"
    return "page"


async def count(redis: Any, bot: str, kind: str, status: int, now: Optional[datetime] = None) -> None:
    key = day_key(now)
    async with redis.pipeline(transaction=False) as pipe:
        pipe.hincrby(key, bot, 1)
        pipe.hincrby(key, f"{bot}|{kind}", 1)
        pipe.hincrby(key, f"{bot}|{status // 100}xx", 1)
        pipe.expire(key, DAYS_KEPT * 86400)
        await pipe.execute()


class CrawlerCount:
    """Pure ASGI middleware. Reads only the User-Agent header and the answer's status; changes nothing in the request or the answer."""

    def __init__(self, app: Any) -> None:
        self.app = app

    async def __call__(self, scope: dict, receive: Any, send: Any) -> None:
        if scope.get("type") != "http":
            return await self.app(scope, receive, send)
        ua = ""
        for k, v in scope.get("headers") or ():
            if k == b"user-agent":
                ua = v.decode("latin-1")[:400]
                break
        bot = bot_of(ua)
        kind = kind_of(scope.get("path") or "/")
        # #899: a crawler's builds go to the low queue (botlane.py) for this request only. The MCP connector stays on the visitor lane: /mcp is a
        # member's or an administrator's tool call whatever the User-Agent, and the connector's own calls (finlit-mcp) are no bot.
        token = BOT.set(bot if bot is not None and kind != "mcp" else None)
        try:
            if bot is None:
                return await self.app(scope, receive, send)
            await self._counted(scope, receive, send, bot, kind)
        finally:
            BOT.reset(token)

    async def _counted(self, scope: dict, receive: Any, send: Any, bot: str, kind: str) -> None:
        status = [0]

        async def noting(message: dict) -> None:
            if message.get("type") == "http.response.start":
                status[0] = int(message.get("status") or 0)
            await send(message)

        try:
            await self.app(scope, receive, noting)
        except BaseException:
            status[0] = status[0] or 500                  # an answer that failed before it started is counted as a 5xx, then the error goes on
            raise
        finally:
            try:
                store = getattr(scope["app"].state, "store", None) if scope.get("app") is not None else None
                if store is not None and status[0]:
                    await count(store.redis, bot, kind, status[0])
            except Exception:   # nosec B110 - a counter must never break or delay an answer
                log.debug("crawler count skipped", exc_info=True)


def _int(v: Any) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def shape(raw: Dict[Any, Any]) -> Dict[str, Dict[str, Any]]:
    """{bot: {"total": n, "kinds": {kind: n}, "status": {"2xx": n, ...}, "builds": n (when any)}} from one day's hash."""
    out: Dict[str, Dict[str, Any]] = {}
    for k, v in raw.items():
        field = k.decode() if isinstance(k, bytes) else str(k)
        bot, _, part = field.partition("|")
        row = out.setdefault(bot, {"total": 0, "kinds": {}, "status": {}})
        if not part:
            row["total"] = _int(v)
        elif part == "build":            # #899: builds this bot class queued (on the low queue), not a kind of address
            row["builds"] = _int(v)
        elif part.endswith("xx") and part[:1].isdigit():
            row["status"][part] = _int(v)
        else:
            row["kinds"][part] = _int(v)
    return out


admin = APIRouter(prefix="/api/admin")


@admin.get("/crawlers")
async def crawler_counts(request: Request, days: int = 14, ctx: Ctx = Depends(admin_ctx)):
    """Crawler visits per bot per day (India dates), newest first, for the last `days` days (at most DAYS_KEPT)."""
    days = max(1, min(days, DAYS_KEPT))
    redis = request.app.state.store.redis
    today = datetime.now(IST)
    out: List[Dict[str, Any]] = []
    for i in range(days):
        d = today - timedelta(days=i)
        out.append({"date": d.date().isoformat(), "bots": shape(await redis.hgetall(day_key(d)))})
    return JSONResponse({"days": out, "bots": list(NAMES), "kinds": list(KINDS),
                         "note": "Counted as requests arrive, by the name in the User-Agent (not checked against each bot's addresses). "
                                 "No address, path or full User-Agent is kept."}, headers=NO_STORE)
