# Public pages kept at Cloudflare for five minutes (launch stage L7, workspace task #673)

**State: on since 23 Dec 2026, 06:27 IST.** The site's side went live on 23 Dec at about 03:00 IST; the owner then added the Cloudflare rule with the prompt below, with the full expression. The owner reports: CHECK 1 and CHECK 2 passed, UNDO was not used, and there were no Cache Rules or Page Rules before.

**The rule that comes first (the owner, 11 Dec 2026):** a shared cache never mixes people or plans. Only an answer marked `public`, and only for a request without the session cookie, may be kept.

## What may be kept

| Kept (`public, max-age=0, s-maxage=300, must-revalidate`) | Never kept (`private, no-cache`) |
|---|---|
| Every page in `seo.PUBLIC`: home, about, plans, glossary, screener, funds, learn, blog, legal and the rest | Every request with the session cookie or an `Authorization` header, whatever the page |
| One company, fund, ETF, IPO, glossary term, tracked superinvestor, blog post, News Journal post, Learn doc, learning path, data story, Discover page, F&O Academy lesson, company list by letter | Every address in `seo.PRIVATE`: account, login, dashboard, portfolios, watchlists, alerts, forum, console, `/world`, `/mcp` and the rest |
| | Any address with a query (`?...`) |
| | Any page marked noindex (FinLit Prism, one sector or industry, a filed name), any 404, any failed lookup, a 503 |
| | A new kind of page, until it is added to `edgecache.SHARED_FAMILIES` |

- `/api/*`, files (any address with a dot, so also `.md` copies and `sitemap.xml`) and `/mcp` are outside the Cloudflare rule and stay as they are.
- An address that moved for good (301) may be kept for five minutes too (`s-maxage=300`); browsers keep it as before. `/index.html` (301 to `/` since task #917) is not kept at all: Caddy adds `no-cache` to it, and it has a dot, so it is outside the rule.
- The code is `backend/finlit/edgecache.py`. `page_cache()` decides per page. `SharedCacheGuard` wraps the whole app and has the last word: HTML for a signed-in request leaves as `private, no-cache`, and any answer that sets a cookie as `private, no-store`, never as `public`.
- The tests are `backend/tests/test_edge_cache_673.py`.

## Why it is the same for everyone (checked 22 Dec 2026)

- **Code:** a page is drawn from its address and the stored data. `web.py` reads only two request headers: `User-Agent` (only to answer a crawler 503 when the database is busy) and `Accept-Encoding` (build files only). A test fails if it starts to read anything else. A Learn doc is drawn as a signed-out reader gets it.
- **Live:** 12 pages (home, about, TCS, glossary, funds, learn, blog, discover, sectors, companies/a, research/data, screener) were each asked for as a phone, as a crawler and with a made-up session cookie. The three answers were byte for byte the same on every page. The first answer's headers were checked, and none set a cookie. No real signed-in session was used.
- **CSP:** a fixed text with no per-visitor nonce.
- **Vary:** `Accept-Encoding, Origin`. Cloudflare looks at `Accept-Encoding` only. A page's HTML does not depend on `Origin`.

## Why `private` is enough to keep a page out

- Cloudflare's documentation says `private` "[i]ndicates the response message is intended for a single user, such as a browser cache, and must not be stored by a shared cache like Cloudflare or a corporate proxy" ([Cache-Control](https://developers.cloudflare.com/cache/concepts/cache-control/), read 22 Dec 2026).
- The Edge TTL setting in the rule obeys that header: "If a cache-control header is present on the response, follow its directives. If not, skip caching entirely" ([Cache Rules settings](https://developers.cloudflare.com/cache/how-to/cache-rules/settings/), read 22 Dec 2026).
- `private` must stay in the header. `no-cache` alone is not enough: with Origin Cache Control on (the default on the Free plan), the same page says Cloudflare "caches and always revalidates".
- `no-store` is not used for pages because it can switch off the browser's instant Back, and the HTML has nothing personal in it.

## After a deploy

- A kept page can name the previous build's files for up to five minutes. Those files stay on the server for 7 days (`asset_archive.KEEP_DAYS`, task #682), so they still load. The one exception is a server with under 2 GB of disk free: the archive then skips the copy, and an old page's files could be missing for those five minutes.
- After 300 seconds Cloudflare must ask again (`must-revalidate`); no stale copy is served.
- The "new version" bar, the automatic reload after a missing file and the error card's Reload button ask for the page with `?_fresh=...`, which is never kept, so they always get the new version (`frontend/src/lib/freshReload.ts`; the mark is taken off the address at once).

## Measured before (22 Dec 2026, from one place in the US, time to first byte)

Median of 5: home 0.39 s, about 0.34 s, glossary 0.35 s, funds 0.34 s, TCS 0.33 s, learn 0.32 s, blog 0.37 s, ipo 0.34 s. All were `cf-cache-status: DYNAMIC`. A file Cloudflare already keeps (`robots.txt`) took 0.13 s from the same place, which is about what a kept page can reach. Not measured: India, and the server's load.

## Measured after (23 Dec 2026, 06:57 IST, the same way)

| Page | Before | After (kept) |
|---|---|---|
| Home | 0.39 s | 0.13 s |
| About | 0.34 s | 0.12 s |
| Glossary | 0.35 s | 0.13 s |
| Funds | 0.34 s | 0.13 s |
| TCS | 0.33 s | 0.13 s |
| Learn | 0.32 s | 0.14 s |
| Blog | 0.37 s | 0.14 s |
| IPO | 0.34 s | 0.11 s |

- "After" is the middle one of three rounds, each a median of 5. All 120 answers were `HIT`. The first round was uneven for home (0.34 s); the other two gave 0.10 and 0.13 s. `robots.txt` took 0.15 s.
- **Only a kept page is faster.** The first request after five minutes still goes to the server (0.40 to 0.56 s for seven of the pages that morning), so a page that is seldom opened gains little.
- **People stay apart:** with a made-up session cookie (`__Host-fl_session`) all eight pages were `DYNAMIC` and `private, no-cache`. `/dashboard`, `/account` and a missing page were `BYPASS`; `/api/feed` and an address with a question mark were `DYNAMIC`. A cookie of any other name does not count as a session and gets the kept public page, which is right. The coordinator's check the same morning found 49 private addresses private.
- Not measured: India, and the server's load.

## Two things to know

- **Cloudflare's own Browser Cache TTL is 4 hours here** (seen live: `robots.txt` leaves the server with `max-age=3600` and arrives with `max-age=14400`). Applied to pages, it would keep an old page in browsers for 4 hours. The rule therefore sets Browser TTL to "Respect origin". Cloudflare's documentation does not say outright that this wins over the zone setting, so the prompt tries it on `/about` alone first.
- **Console > Monitoring's crawler counts will drop** once the rule is on: a crawler answered by Cloudflare never reaches the server's counter. Cloudflare's AI Crawl Control has the full count. Visits by people are counted by the page itself, so they do not change.

## The owner's prompt (done on 23 Dec 2026; kept for its UNDO and its checks)

Paste it to the browser assistant while signed in to Cloudflare and to FinLit in the same browser.

```
You are working in my browser for FinLit (https://finlitventures.com). I am signed in to Cloudflare, which sits in front of the website, and to FinLit itself.

GOAL: one new Cache Rule, so Cloudflare keeps FinLit's public pages for 5 minutes. Signed-in people must never get a kept page. We try it on one page first, then widen it.

RULES (follow all of them):
1. Create and edit only the one rule named below. Never change or delete another rule, DNS, SSL, WAF, Browser Cache TTL or any other setting. Never purge the cache.
2. STOP before every save or deploy: show me the full rule and wait for my "yes".
3. If a label or option is not there, or a check fails, stop and tell me. Do not improvise.
4. Never type or show passwords, codes, tokens, cookies or account ids.

PART A. BEFORE ANY CHANGE
1. Open https://finlitventures.com/about, open the browser console and run CHECK 1:
   for (const c of ["omit","include"]) { const r = await fetch("/about", {credentials: c, cache: "no-store"}); console.log(c, r.status, r.headers.get("cf-cache-status"), r.headers.get("cache-control"), r.headers.get("age")); }
   Expected: "omit" shows cache-control "public, max-age=0, s-maxage=300, must-revalidate"; "include" shows "private, no-cache"; both show DYNAMIC. If not, stop: the website change is not live, or I am not signed in.
2. In Cloudflare open the zone finlitventures.com > Caching > Cache Rules. Write down every existing rule (name, expression, settings, order). Look at Rules > Page Rules the same way. If any existing rule covers pages of finlitventures.com, stop and show me.

PART B. TRY IT ON ONE PAGE
3. Create a cache rule:
   Name: Public pages 5 minutes (task 673)
   When incoming requests match: Custom filter expression > Edit expression, and paste:
   (http.host eq "finlitventures.com" and http.request.uri.path eq "/about" and http.request.uri.query eq "" and not http.cookie contains "fl_session")
   Cache eligibility: Eligible for cache
   Edge TTL: "Use cache-control header if present, bypass cache if not"
   Browser TTL: "Respect origin"
   Add no other setting (no cache key, no serve stale, no status code TTL).
4. STOP. Show me the whole rule and wait for my "yes". Then deploy it.
5. Wait 30 seconds. On https://finlitventures.com/about run CHECK 1 three times, a few seconds apart. All of this must be true:
   a. "omit": MISS first (or HIT), then HIT, and cache-control still says max-age=0. If it says max-age=14400 or any other number above 0, go to UNDO.
   b. "include" (signed in): DYNAMIC or BYPASS every time, never HIT, and cache-control "private, no-cache". If it ever says HIT, go to UNDO.

PART C. ALL PUBLIC PAGES
6. Edit the same rule. Change only the expression, to this one line:
FULL EXPRESSION:
(http.host eq "finlitventures.com" and http.request.uri.query eq "" and not starts_with(http.request.uri.path, "/api") and not starts_with(http.request.uri.path, "/mcp") and not http.request.uri.path contains "." and not http.cookie contains "fl_session")
7. STOP. Show me the whole rule and wait for my "yes". Then save it.
8. Wait 30 seconds. On https://finlitventures.com run CHECK 2:
   for (const p of ["/", "/stocks/TCS", "/glossary", "/funds", "/account", "/login", "/dashboard", "/about?x=1", "/api/ping"]) for (const c of ["omit","omit","include"]) { const r = await fetch(p, {credentials: c, cache: "no-store"}); console.log(p, c, r.status, r.headers.get("cf-cache-status"), r.headers.get("cache-control")); }
   Expected:
   a. "/", "/stocks/TCS", "/glossary", "/funds": the second "omit" is HIT with max-age=0; "include" is never HIT.
   b. "/account", "/login", "/dashboard", "/about?x=1", "/api/ping": never HIT, with "omit" or "include". The first four show cache-control "private, no-cache"; "/api/ping" shows "no-store".
   If anything differs, go to UNDO.
9. Open https://finlitventures.com/dashboard and one company page. I am still signed in and see my own pages as before.

UNDO (safe at any time; it works at once because the rule only allows keeping): Caching > Cache Rules > switch "Public pages 5 minutes (task 673)" off. Do not delete it. Run CHECK 1 again: both must show DYNAMIC. Tell me what failed.

FINAL REPORT (plain text): the existing rules found; the new rule word for word; the output of CHECK 1 before, CHECK 1 after part B and CHECK 2; whether UNDO was used and why; anything you could not do.
```

After the report, measure the same eight pages again and record the times here.
