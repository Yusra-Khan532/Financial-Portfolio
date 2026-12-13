"""Task #678 part 3: AI and search crawler visits per bot per day (finlit/crawlers.py), counted as requests arrive because the server keeps no
access log. Only the bot's name, the kind of address and the class of the answer are kept: never an address, a path or a full User-Agent."""
import time

import pytest

from finlit import crawlers
from finlit.auth import crypto
from finlit.crawlers import bot_of, kind_of
from test_auth import app, make_admin, new_client  # noqa: F401  (fixtures + helpers)
from test_integration import ingested, make_settings, store  # noqa: F401

# Each bot's published User-Agent (or the part of it that names the bot).
SAMPLES = {
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.3; +https://openai.com/gptbot)": "GPTBot",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; OAI-SearchBot/1.3; +https://openai.com/searchbot": "OAI-SearchBot",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko); compatible; ChatGPT-User/1.0; +https://openai.com/bot": "ChatGPT-User",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; ClaudeBot/1.0; +claudebot@anthropic.com)": "ClaudeBot",
    "Mozilla/5.0 (compatible; Claude-SearchBot/1.0; +https://www.anthropic.com)": "Claude-SearchBot",
    "Mozilla/5.0 (compatible; Claude-User/1.0; +https://www.anthropic.com)": "Claude-User",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)": "PerplexityBot",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Perplexity-User/1.0; +https://perplexity.ai/perplexity-user)": "Perplexity-User",
    "Mozilla/5.0 (Linux; Android 6.0.1; Nexus 5X Build/MMB29P) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)": "Googlebot",
    "Mozilla/5.0 (compatible; GoogleOther)": "GoogleOther",
    "Mozilla/5.0 (compatible; Google-InspectionTool/1.0;)": "Google-InspectionTool",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; bingbot/2.0; +http://www.bing.com/bingbot.htm) Chrome/116.0.1938.76 Safari/537.36": "bingbot",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/13.1.1 Safari/605.1.15 (Applebot/0.1; +http://www.apple.com/go/applebot)": "Applebot",
    "Mozilla/5.0 (compatible; DuckDuckBot-Https/1.1; https://duckduckgo.com/duckduckbot)": "DuckDuckBot",
    "Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; Amazonbot/0.1; +https://developer.amazon.com/support/amazonbot)": "Amazonbot",
    "meta-externalagent/1.1 (+https://developers.facebook.com/docs/sharing/webmasters/crawler)": "Meta",
    "CCBot/2.0 (https://commoncrawl.org/faq/)": "CCBot",
    "Mozilla/5.0 (compatible; Bytespider; spider-feedback@bytedance.com)": "Bytespider",
    "Mozilla/5.0 (compatible; SemrushBot/7~bl; +http://www.semrush.com/bot.html)": "other bots",
}
PEOPLE_AND_OUR_OWN = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.1 Mobile/15E148 Safari/604.1",
    "finlit-mcp",                    # the connector's own calls to the site's routes (mcp/gateway.py)
    "Gatus/1.0", "Uptime-Kuma/1.23.16", "Go-http-client/1.1", "curl/8.5.0", "",
)


def test_each_bot_is_named_and_people_are_not_counted():
    for ua, name in SAMPLES.items():
        assert bot_of(ua) == name, ua
    for ua in PEOPLE_AND_OUR_OWN:
        assert bot_of(ua) is None, ua


def test_the_kind_of_address_never_the_address():
    assert [kind_of(p) for p in ("/", "/stocks/TCS", "/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt", "/mcp",
                                 "/.well-known/mcp.json", "/api/stocks/TCS", "/icon-512.png")] == \
        ["page", "page", "robots", "sitemap", "llms", "llms", "mcp", "mcp", "api", "file"]
    assert set(crawlers.KINDS) == {"page", "robots", "sitemap", "llms", "mcp", "api", "file"}


async def admin_with_mfa(app, email="boss@example.com"):
    admin = await make_admin(app, email)
    secret = (await admin.post("/api/me/mfa/setup")).json()["secret"]
    assert (await admin.post("/api/me/mfa/enable", json={"code": crypto.totp_code(secret, int(time.time()) // 30)})).status_code == 200
    return admin


async def _clear(app):
    async for k in app.state.store.redis.scan_iter(crawlers.KEY + "*"):
        await app.state.store.redis.delete(k)


async def test_a_crawler_request_is_counted_by_name_kind_and_answer_only(app):  # noqa: F811
    await _clear(app)
    gpt = SAMPLES["Mozilla/5.0 AppleWebKit/537.36 (KHTML, like Gecko; compatible; GPTBot/1.3; +https://openai.com/gptbot)"]
    async with new_client(app, headers={"user-agent": next(u for u, n in SAMPLES.items() if n == gpt)}) as bot, \
            new_client(app, headers={"user-agent": PEOPLE_AND_OUR_OWN[0]}) as person:
        assert (await bot.get("/api/ping")).status_code == 200
        assert (await bot.get("/api/does-not-exist")).status_code == 404
        assert (await bot.get("/api/ping")).status_code == 200
        assert (await person.get("/api/ping")).status_code == 200
    raw = await app.state.store.redis.hgetall(crawlers.day_key())
    fields = {k.decode(): int(v) for k, v in raw.items()}
    assert fields == {"GPTBot": 3, "GPTBot|api": 3, "GPTBot|2xx": 2, "GPTBot|4xx": 1}
    keys = [k.decode() async for k in app.state.store.redis.scan_iter(crawlers.KEY + "*")]
    assert keys == [crawlers.day_key()]                       # one hash a day; no address, path or User-Agent in any key or field
    ttl = await app.state.store.redis.ttl(crawlers.day_key())
    assert 0 < ttl <= crawlers.DAYS_KEPT * 86400


async def test_a_counter_fault_never_changes_the_answer(app, monkeypatch):  # noqa: F811
    async def broken(*a, **k):
        raise ConnectionError("redis is down")
    monkeypatch.setattr(crawlers, "count", broken)
    async with new_client(app, headers={"user-agent": "Mozilla/5.0 (compatible; ClaudeBot/1.0; +claudebot@anthropic.com)"}) as c:
        r = await c.get("/api/ping")
    assert r.status_code == 200


async def test_administrators_read_the_counts_per_day(app):  # noqa: F811
    await _clear(app)
    async with new_client(app, headers={"user-agent": "Mozilla/5.0 (compatible; PerplexityBot/1.0; +https://perplexity.ai/perplexitybot)"}) as c:
        await c.get("/api/ping")
    async with new_client(app) as anon:
        assert (await anon.get("/api/admin/crawlers")).status_code in (401, 403)
    admin = await admin_with_mfa(app)
    r = await admin.get("/api/admin/crawlers?days=3")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert len(body["days"]) == 3 and body["days"][0]["date"] == crawlers.day_key()[len(crawlers.KEY):]
    assert body["days"][0]["bots"] == {"PerplexityBot": {"total": 1, "kinds": {"api": 1}, "status": {"2xx": 1}}}
    assert body["days"][1]["bots"] == {} and "GPTBot" in body["bots"] and "not checked" in body["note"]
    await admin.aclose()


@pytest.mark.parametrize("days", [0, 1000])
async def test_the_window_is_kept_within_what_is_stored(app, days):  # noqa: F811
    admin = await admin_with_mfa(app)
    r = await admin.get(f"/api/admin/crawlers?days={days}")
    assert r.status_code == 200 and 1 <= len(r.json()["days"]) <= crawlers.DAYS_KEPT
    await admin.aclose()
