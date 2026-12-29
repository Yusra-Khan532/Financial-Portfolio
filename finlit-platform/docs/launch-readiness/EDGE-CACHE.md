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
- After 300 seconds Cloudflare asks again. For how long an older copy may still be shown, see "When the server does not answer" at the end.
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

## When the server does not answer (23 Dec 2026)

At 07:06 IST the site gave no answer for at least 1.5 minutes while a deploy switched versions, and kept pages failed with it. A kept page now also carries a header that only Cloudflare reads; `Cache-Control` stays as it was, so browsers behave as before:

`Cloudflare-CDN-Cache-Control: public, max-age=300, stale-while-revalidate=600, stale-if-error=3600`

| Age of the kept copy | The server answers | The server hangs, fails or cannot be reached |
|---|---|---|
| up to 5 minutes | kept copy | kept copy |
| 5 to 15 minutes | kept copy at once, the new one fetched behind it | kept copy at once |
| 15 to 65 minutes | the new page, as before | kept copy, but only once Cloudflare has its error: up to 19 s when it cannot connect, about 90 s when Caddy holds the request |
| over 65 minutes | the new page | the error |

- **What a visitor gets then:** the page's HTML, and its scripts if Cloudflare holds them. Figures the app asks for from `/api` still fail until the server is back. Signed-in people, addresses with a query and pages Cloudflare has no copy of still fail; a page seldom opened may have been dropped or never kept at that Cloudflare location.
- **How old a figure can be:** the text in the HTML is at most 15 minutes old in normal running and 65 minutes during a failure. Prices and scores on the open page come from `/api`, as before.
- **A page taken down or corrected:** the old copy can be shown for up to 15 minutes (before: 5), or 65 minutes if the server also fails. If it cannot wait, the owner purges that one address in Cloudflare. A 404 is never hidden by the error rule.
- **A crawler's 503** (database busy) may be answered with the kept copy, up to 65 minutes old: a real public page, not a wrong 200.
- **The guard:** Cloudflare puts this header before `Cache-Control`, so next to `private` it would undo it. Only `SharedCacheGuard` writes it, on a 200 HTML page with exactly the public header, no query, no session, no cookie set and no noindex; it takes it off every other answer.

What Cloudflare's documentation says (read 23 Dec 2026):
- `s-maxage` "Implies `proxy-revalidate` semantics, so shared caches cannot serve stale content", and `must-revalidate` "Prohibits serving stale content" ([Revalidation](https://developers.cloudflare.com/cache/concepts/revalidation/)). `stale-if-error` is ignored next to either ([Cache-Control](https://developers.cloudflare.com/cache/concepts/cache-control/)). So taking out `must-revalidate` alone would not have helped.
- With `Cloudflare-CDN-Cache-Control`, `Cache-Control` "is proxied as is and does not affect caching decisions made by Cloudflare", and the header itself is not passed on ([CDN-Cache-Control](https://developers.cloudflare.com/cache/concepts/cdn-cache-control/)).
- Serving the old copy while fetching the new one "is live for all Free, Pro, and Business zones" ([changelog, 26 Feb 2026](https://developers.cloudflare.com/changelog/post/2026-02-26-async-stale-while-revalidate/)).
- `stale-if-error` "triggers when your origin returns a `5xx` status code (`500`, `502`, `503`, `504`). Other responses such as `404` are not considered errors". An expired copy can be served when the "origin returns a `5xx` error or cannot be reached" ([Invalidate cached content](https://developers.cloudflare.com/cache/guides/invalidate-cache/)).
- **"If Always Online is enabled, then the `stale-while-revalidate` and `stale-if-error` directives are ignored."** It must stay off (Caching > Configuration). The owner looked on 23 Dec 2026 at about 07:28 IST: **off**. It cannot be seen from outside.
- **Browser Cache TTL (4 hours here) does not reach these pages.** Site-wide it raises a lower `max-age` to 4 hours, but cache rules "take precedence over website-wide settings on requests they match against" ([Order and priority](https://developers.cloudflare.com/cache/how-to/cache-rules/order/)), and our rule says "Respect origin". The new header does not change that: Browser Cache TTL "only modifies the `Cache-Control` response header", which stays `max-age=0`. Seen live on 23 Dec: `max-age=0` on `HIT` and on `EXPIRED`. An address outside the rule still gets the 4 hours; our private pages say `no-cache` there.

What it does not say: that the rule's "Use cache-control header if present, bypass cache if not" also reads the CDN header (it says so only for a rule that ignores the headers); whether a 524 time-out counts like a 502; what happens to the old copy when the new answer may not be kept. The live check settles the first; the others are only seen in a real failure. If Cloudflare ignored the header, everything would be as before this change.

**Live check after the deploy (a handful of single requests, no load):**
1. A kept page, with this one line: `curl -sI https://finlitventures.com/about | grep -iE "cache-control|cf-cache-status|^age"`. Ask it in each of the three states, a few minutes apart. **In every one `cache-control` must be `public, max-age=0, s-maxage=300, must-revalidate`, and no `cloudflare-cdn-cache-control` line may show:**
   - **not kept yet:** `MISS` (a page nobody opened for a while, for example a small company or a glossary term), or `EXPIRED`;
   - **kept:** ask again within five minutes: `HIT`;
   - **an old copy while the new one is fetched:** ask again 6 to 14 minutes after the copy was made: **`UPDATING`**, where it said `EXPIRED` before. That proves Cloudflare reads the new header. A few seconds later: `HIT` with a small `age`. If another visitor refreshed it in between, take a quieter page.
   If any of them shows another `max-age` (14400 is the site-wide setting), the rule's Browser TTL is no longer "Respect origin": tell the owner.
2. With `-H 'Cookie: __Host-fl_session=made-up'`: `private, no-cache`, never `HIT`, `STALE` or `UPDATING`. The same for `/login` and `/about?x=1` without the cookie.
3. At the next deploy, one kept page asked for every 10 s: only `HIT`, `UPDATING` or `STALE`.

## The figures behind a page: public /api answers for one minute (task #720, 23 Dec 2026)

**State: built, nothing is kept yet.** It needs a second cache rule from the owner, and only after the live check above has shown that Cloudflare reads our header.

Cloudflare keeps the page's HTML, but each visitor's browser then asks about 19 `/api` addresses for a company page. Ten of them are the same for everyone; nine of those (not the price) may be kept for one minute, and nothing older:

`Cloudflare-CDN-Cache-Control: public, max-age=60, stale-if-error=0`

| Kept for a minute | What it holds |
|---|---|
| `/api/stocks/<symbol>/` `answers`, `financials`, `trading`, `leadership`, `milestones`, `ownership-insights` | text and filed figures, surveillance and lot size (daily), weekly label, history, shareholding |
| `/api/stocks/search-index` | the list the search box reads |
| `/api/taxonomy/company/<symbol>` | its place in NSE's sectors |
| `/api/batch/stocks/<symbol>/sections?names=events,ownership` | dividends and events, shareholding |
| `/api/mf/<code>`, and its `/facts`, `/portfolio`, `/aum-watch`, `/ai-swot` | a fund's page (NAV once a day) |

- **Never kept:** anything that follows the person or the plan (summary, price chart, peers, ratios, `search/quotes`, scores, forum, `auth/me`), and every request with any cookie, an `Authorization` or an `Origin` header. `/api/search/live` (the price) is the same for everyone but is left out: an idea for January, at its own 15 seconds and with its trade time shown.
- **One list decides:** `API_ROUTES` in `backend/finlit/edgecache.py`. Every other `/api` answer says `no-store` in the same header, also those that say `public` to browsers, so a rule that reached too far would still keep nothing.
- **`/api/mf/filters` answers `BYPASS`, as designed** (seen live 27 Dec 2026). The rule covers every address under `/api/mf/`, but `filters` is not on the list, so the server tells Cloudflare `no-store` in its own header and nothing is kept. Browsers still see `public, max-age=300`. The same holds for `/api/mf/<code>/score`. It also shows that Cloudflare reads that header.
- **Leadership** is on the list only while its switch is on for everyone. While it is off the route looks for an administrator and answers `private`, and is refused.
- **The code changes nothing by itself.** Cloudflare "does not cache HTML or JSON by default" ([Default cache behavior](https://developers.cloudflare.com/cache/concepts/default-cache-behavior/), read 23 Dec 2026), no rule covers `/api`, and the header is not passed on to browsers. Status, body and all other headers are as before (tested). Files under `/api` with a dot in the address (logos) are left alone. So the rule can be switched off without a deploy, and the code taken out without touching the rule.
- **What is counted less while an answer is kept:** the per-address request limit, the crawler and model guards, and the openings of a fund that choose the nightly list of busy funds.
- **Tests:** `backend/tests/test_edge_api_720.py`. Each listed address is called with the member lookup and the cookies set to fail; a route that starts to read either breaks the build.

**Live since 27 Dec 2026** (rule "Public figures 1 minute (task 720)"). Checked from outside at 07:08 IST with single requests: financials, taxonomy, a fund and the two-section batch answer `HIT` on the second call and are renewed after a minute; with a made-up session cookie or an `Origin` header always `DYNAMIC`; `/api/auth/me`, a company's summary, the live price and an address with an unknown query never kept.

**The owner's prompt (only after the check above passed and this change is live):**

```
In Cloudflare open finlitventures.com > Caching > Cache Rules. Create one new rule and change nothing else: not the existing rule, no other setting, no purge. Show me the whole rule and wait for my "yes" before you save. If a label is missing or Cloudflare refuses the expression, stop and tell me.

Name: Public figures 1 minute (task 720)
When incoming requests match: Custom filter expression > Edit expression, this one line:
API EXPRESSION:
(http.host eq "finlitventures.com" and http.cookie eq "" and not any(http.request.headers.names[*] == "authorization") and not any(http.request.headers.names[*] == "Authorization") and not any(http.request.headers.names[*] == "origin") and not any(http.request.headers.names[*] == "Origin") and not http.request.uri.path contains "." and ((http.request.uri.query eq "" and (http.request.uri.path eq "/api/stocks/search-index" or starts_with(http.request.uri.path, "/api/taxonomy/company/") or starts_with(http.request.uri.path, "/api/mf/") or (starts_with(http.request.uri.path, "/api/stocks/") and (ends_with(http.request.uri.path, "/answers") or ends_with(http.request.uri.path, "/financials") or ends_with(http.request.uri.path, "/trading") or ends_with(http.request.uri.path, "/leadership") or ends_with(http.request.uri.path, "/milestones") or ends_with(http.request.uri.path, "/ownership-insights"))))) or (http.request.uri.query eq "names=events,ownership" and starts_with(http.request.uri.path, "/api/batch/stocks/") and ends_with(http.request.uri.path, "/sections"))))
Cache eligibility: Eligible for cache
Edge TTL: "Use cache-control header if present, bypass cache if not"
Browser TTL: "Respect origin"
Add no other setting (no cache key, no serve stale, no status code TTL).

After saving, wait 30 seconds. On https://finlitventures.com, signed in, run this in the browser console:
for (const p of ["/api/stocks/TCS/financials","/api/taxonomy/company/TCS","/api/mf/120586","/api/mf/filters","/api/mf/120586/score","/api/auth/me","/api/stocks/TCS","/api/search/live?symbols=TCS"]) for (const c of ["omit","omit","include"]) { const r = await fetch(p, {credentials: c, cache: "no-store"}); console.log(p, c, r.status, r.headers.get("cf-cache-status"), r.headers.get("cache-control")); }
Expected: the first three: MISS, then HIT with "omit"; never HIT with "include". The other five: never HIT, with either.
If any of the other five, or any "include", says HIT: switch this rule off at once and tell me.

UNDO: switch the rule "Public figures 1 minute (task 720)" off. It works at once.
```
