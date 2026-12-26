# Prompts for the browser assistant (Claude in Chrome), 12 Dec 2026

*Asked by Pranjal Jain on 12 Dec 2026: one set of prompts for everything that must be done in a signed-in browser, covering SEO, AEO, GEO, AIO, AXO and the rest, with nothing missed. The full map and the reasons are in `COVERAGE-2026-12.md`. These replace `BROWSER-PROMPTS.md` of 27 Nov 2026 (kept for its history).*

**How to use them:**
1. Open Chrome, sign in to the account the prompt names, open the Claude extension, and paste **one** prompt at a time. Each prompt carries everything it needs.
2. Stay near the screen. The assistant stops for every login, code, payment or ID check, and shows you each change before saving.
3. When it finishes, copy its **FINAL REPORT** and paste it to Claude Code, which records it in `PROGRESS.md` and does the follow-up code.

**The order:**

| # | What | When | Time |
|---|---|---|---|
| P3 | Cloudflare: AI crawlers and bots not blocked at the edge | Done 13 Dec 2026 | 20 min |
| P1 | Google Search Console: full baseline | Done 13 Dec 2026 (steps 13–14 and one "Request indexing" left to the founder). P1-B baseline done 18 Dec 2026. | 30 min |
| P2 | Bing Webmaster Tools: full baseline (sharpened 13 Dec 2026) | Done 13 Dec 2026; its Site Scan, robots.txt tester and IndexNow page moved into P4 part D. P2-B done 18 Dec 2026 (110 AI citations, all glossary). | 30 min |
| P4 | Domain safety: auto-renew, 2-step logins, DNSSEC | Parts A and B done 14 Dec 2026 (auto-renew on, lock on; **the founder decided: no 2-step verification, do not raise again**). Parts C (DNSSEC) and D (Bing Site Scan, robots.txt tester, IndexNow page) scheduled 14 Dec 21:31 IST, report not in yet. 21:30–23:00 IST only | 30 min + a day's wait |
| P9 | AI answers panel: the baseline (sharpened 13 Dec 2026) | Parts 1 to 3 done 13 Dec 2026 (5 places in full; Perplexity to Q18; Copilot to Q20, both stopped by daily limits). **Resume scheduled 14 Dec 2026: Perplexity Q19, Q20 and X1–X6 (09:00 IST); Copilot Q21–Q60 and X1–X6 with personalization off (09:05 IST); then the P9 final report** (not in yet). **18 Dec 2026: Perplexity finished (rows 370–377); final report in (AI-PANEL.md); Copilot stays at Q1–Q20 this month (signed-out chat no longer offered); P9 closed for December.** Summary tab after parts 1 to 3 (answers / named FinLit / cited finlitventures.com): ChatGPT 60/1/2, Claude 60/1/0, Gemini 60/1/1, AI Mode 60/1/1, AI Overview 60/1/1, Copilot 20/1/1, Perplexity 18/2/2 | 2–3 h |
| P8 | Google Analytics 4 property, linked to Search Console | Done 13 Dec 2026 (`G-5LBVRHGNM0`; the site's banner is task #685) | 15 min |
| P8 part 2 | Google Analytics: one setting off, then a live test of the cookie choice | Done 13 Dec 2026: the setting is off and the card works; page titles fixed in task #692 | 20 min |
| P6 | AI and agent directories (Claude, ChatGPT, MCP lists) | Part A done 13 Dec 2026 (nothing listed yet; task #695 and S10 followed). Part A2 13 Dec: **submitted by the founder at 17:15 IST, in review** (icon default, self-test not confirmed; statement 5 ticked while the old tool descriptions were live: tasks #717 and #719). Auto-approved 13 Dec 17:17 IST as a community connector. Part A3 **done 14 Dec 2026 (~06:00 IST)**: synced from the server (21 tools), icon `?v=717` accepted, saved; status Approved, **not published; the founder decided on 17 Dec: publish after part A4 shows FinLit answering the quarterly question**; email to the directory team sent. Self-test: "TCS latest quarter" still went to web search (no FinLit tool), so the server's text now names what it holds (PR #1677); **part A4** syncs again once that is live. Part B 13 Dec: **upload refused**, no verified developer identity; again after the founder's OpenAI identity check | 30 min |
| P5 | Brand profiles on the new logo (sharpened 13 Dec 2026 with P9) | Done 13 Dec 2026: LinkedIn, Instagram, X, the new YouTube channel, Crunchbase, the Search Console X and Instagram properties, AlternativeTo's suggested edit and the checks (Facebook and Topmate skipped by the founder). Waits: the YouTube property (Search Console does not offer the brand channel). P5-B brand search done 18 Dec 2026 (tasks #755, #756). P5-C to P5-H done 18 Dec 2026: one description, the same links and numbers on YouTube, Crunchbase, LinkedIn and X; Wellfound live; Tracxn submitted (claim it once added); X birth date set to "Only you". | 10 min |
| P10 | Outreach list from the panel's cited pages | Done 13 Dec 2026 from the rows to 369: 40 pages, 37 list or compare platforms, FinLit named on none; 10 worth a note. Add Perplexity Q19–20, X1 and Copilot X1 once P9 ends | 60 min |
| P11 | Community threads to answer (find only) | Quora part done 13 Dec 2026: 8 threads, 6 that fit a disclosed founder reply. Reddit cannot be opened by the browser assistant (search it by hand, or skip); YouTube comments (P11-B) done 18 Dec 2026: 18 rows. | 30 min |
| P13 | Structured data: Rich Results Test and Schema.org validator on 7 pages (read only) | Done 18 Dec 2026: all valid, 0 errors; Wellfound added to sameAs (task #765, PR #1736) | 30 min |
| P7 | Chrome Web Store listing on the new logo (full prompt: `P7-CHROME-STORE.md`) | After code stage S9 is live (task #677, PR open 18 Dec 2026) | 20 min |
| P12 | Monthly check | First Monday of each month | 30 min |

---

## P1. Google Search Console: full baseline

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to the Google account that owns FinLit's Search Console.

RULES (follow all of them):
1. Read and report first. Change only what this prompt lists, and show me each change before saving it.
2. Never delete anything except the one sitemap entry named in step 2, and only in the case described there.
3. Never type or paste passwords, login codes, card numbers or API keys, and never put them in your report. When a login, code, payment or ID check appears, stop and let me do it.
4. Never invent numbers. Copy them as shown, with the date range.
5. Keep a numbered log. End with the FINAL REPORT exactly as asked.

1. Open https://search.google.com/search-console and choose the property "finlitventures.com" (the Domain property, not a URL-prefix one). If more than one FinLit property exists, list them all and use the Domain one.
2. SITEMAPS (left menu). Record each entry: address, type, submitted date, last read, status, discovered pages. On 27 Nov the entry showed "Discovered pages 0" and "Last read 2022". If it still shows 0 discovered pages or "Couldn't fetch": show me, then remove only that entry (three dots > Remove sitemap; this does not change the website), submit https://finlitventures.com/sitemap.xml again, and record the new status.
3. PAGES (Indexing > Pages). Record: indexed count, not indexed count, the date of the last update, and the full table of "Why pages aren't indexed" (reason, source, pages). For the 3 biggest reasons, open each and copy 5 example addresses.
4. PERFORMANCE > Search results, last 3 months. Record total clicks, impressions, average CTR, average position. Then copy the top 25 queries and the top 25 pages (clicks and impressions each), the top 5 countries and the device split.
5. Look in the left menu and in Performance for a "Generative AI" or "AI features" report (AI Overviews and AI Mode). If it exists, record impressions, clicks and CTR for the last 28 days and the top 10 pages. If there is a "Search Console Insights" or query-groups view, record what it says about AI.
6. EXPERIENCE: Core Web Vitals (mobile and desktop: poor, needs improvement and good counts, and each issue's name) and HTTPS (counts).
7. ENHANCEMENTS: every item listed (for example Breadcrumbs), with valid and invalid counts and the error names.
8. SECURITY & MANUAL ACTIONS: copy what each says.
9. LINKS: total external links, the top 10 linking sites and the top 10 linked pages.
10. SETTINGS > Crawl stats: total crawl requests (90 days), average response time, host status (robots.txt fetch, DNS, server connectivity), the split by response (200, 301, 404, 5xx), by file type and by Googlebot type. Then click the "Not found (404)" row and the "Server error (5xx)" row (if present) and copy up to 10 example addresses for each, with their dates.
11. URL INSPECTION, one at a time, for these 8 addresses:
    https://finlitventures.com/
    https://finlitventures.com/stocks/TCS
    https://finlitventures.com/stocks/RELIANCE
    https://finlitventures.com/sip-calculator
    https://finlitventures.com/glossary
    https://finlitventures.com/sectors
    https://finlitventures.com/blog
    https://finlitventures.com/about
    For each record: "URL is on Google" or not, the reason, last crawl date, crawled as (smartphone or desktop), user-declared canonical, Google-selected canonical. Do NOT click "Request indexing" (we do that after the company-page update).
12. SETTINGS: if there is any setting about AI Overviews, AI Mode or "AI features", record it. It must stay ON (FinLit wants to appear there). Do not change it; just tell me what it says.
13. SETTINGS > Users and permissions: list each user and their role. Ask me for the email addresses of team members to add as "Full" users, and add only the ones I give you.
14. PLATFORM PROPERTIES: open "Add property" and see if YouTube, Instagram, X or TikTok are offered. If yes, add these, letting me do every sign-in:
    Instagram: @finlit.ventures (https://www.instagram.com/finlit.ventures/)  (13 Dec 2026: two tries did not add it; watch the pop-up and record its exact message)
    X: @FinLitVentures (only if I confirm we own it)
    YouTube: only if a FinLit channel exists (it may not yet)
    Record which were added.

FINAL REPORT (paste-ready, plain text):
- Date and time of this check.
- Sitemap: each entry with status and discovered pages; what you changed, if anything.
- Pages: indexed / not indexed; the full reasons table; 5 examples for the top 3 reasons.
- Performance (3 months): clicks, impressions, CTR, position; top 25 queries; top 25 pages; countries; devices.
- AI features report: present yes/no; numbers if present.
- Core Web Vitals (mobile, desktop), HTTPS, Enhancements, Security, Manual actions.
- Links: totals and top 10s.
- Crawl stats: the numbers in step 10, plus the 404 and 5xx example addresses.
- URL Inspection: one line per address.
- AI-features setting: what it says.
- Users: list (no email addresses; just names and roles).
- Platform properties added.
- Any error message, word for word.
```

---

## P2. Bing Webmaster Tools: full baseline

*Sharpened on 13 Dec 2026 with what P3 (Cloudflare) and P1 (Search Console) showed:*
- the account step imports from Search Console when the site is missing;
- addresses Google has not indexed are submitted to Bing directly;
- the 404 and 5xx examples are copied, to check tasks #681 and #682;
- the new `robots.txt` rules are tested as Bingbot;
- backlinks are read, since Google showed only 4 linking sites;
- crawl control is recorded.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to the Microsoft account that should own FinLit in Bing Webmaster Tools.

RULES (follow all of them):
1. Read and report first. Change only what this prompt lists, and show me each change before saving it.
2. Never delete anything. Never remove a user, a sitemap or a site.
3. Never type or paste passwords, login codes, card numbers or API keys, and never put them in your report. When a login or code appears, stop and let me do it.
4. Never invent numbers. Copy them as shown, with the date range.
5. Keep a numbered log. End with the FINAL REPORT exactly as asked.

1. Open https://www.bing.com/webmasters. If https://finlitventures.com/ is in the site list, choose it. If it is not, choose "Import" from Google Search Console, let me sign in to Google myself, and import only finlitventures.com (nothing else). Record which way it went.
2. SITEMAPS: record each sitemap with its status, last crawled date and URLs discovered. If one shows an error, submit https://finlitventures.com/sitemap.xml again and record the result. (Google read 8,942 addresses from it on 13 Dec 2026.)
3. SEARCH PERFORMANCE, the longest range offered: total clicks, impressions, CTR and average position; the top 25 queries; the top 25 pages; the split by country if it is shown.
4. AI PERFORMANCE (it may be under Search performance and may say beta), the longest range offered: total citations, cited pages, the top grounding queries, the top cited pages, and any other views shown (for example citation share, intents, topics). If there is an Export button, export to a file and tell me the file name. On 27 Nov 2026 it showed 0 citations.
5. URL INSPECTION, one at a time: https://finlitventures.com/, https://finlitventures.com/stocks/TCS, https://finlitventures.com/sip-calculator, https://finlitventures.com/glossary and https://finlitventures.com/companies. For each: indexed or not, the reason, the last crawl date, and any issue listed.
6. URL SUBMISSION (it may be called "Submit URLs"): record the daily quota shown. Then show me this list and, once I say yes, submit it (14 addresses; Google has not indexed some of them yet):
   https://finlitventures.com/
   https://finlitventures.com/screener
   https://finlitventures.com/compare
   https://finlitventures.com/dcf-calculator
   https://finlitventures.com/funds
   https://finlitventures.com/etfs
   https://finlitventures.com/glossary
   https://finlitventures.com/sectors
   https://finlitventures.com/companies
   https://finlitventures.com/ipo
   https://finlitventures.com/blog
   https://finlitventures.com/about
   https://finlitventures.com/sip-calculator
   https://finlitventures.com/learn
   If the quota is smaller than 14, submit the first ones up to the quota and list the rest for tomorrow. Record what was accepted.
7. SITE EXPLORER: the number of pages Bing knows and any errors by folder. Then filter by HTTP status: for "404" and for "5xx" (or "Server error"), copy up to 10 example addresses each, with their dates.
8. ROBOTS.TXT TESTER (it may be under Tools or Diagnostics): load the live https://finlitventures.com/robots.txt.
   a. If it contains the line "Disallow: /version.json", test each address below as Bingbot and record Allowed or Blocked:
      / (expected Allowed)
      /stocks/TCS (expected Allowed)
      /sip-calculator (expected Allowed)
      /compare (expected Allowed)
      /dcf (expected Allowed)
      /compare?c=TCS,INFY (expected Blocked)
      /version.json (expected Blocked)
      /research/stress-lab/KRBL (expected Blocked)
      /funds/compare?ids=1,2 (expected Blocked)
      /account (expected Blocked)
   b. If the line is not there yet, write "robots.txt not updated yet" and skip the tests.
   c. Report any result that differs from the expected one, word for word.
9. CRAWL CONTROL (it may be under Configuration): record the crawl rate setting and the hours shown. Do not change it.
10. BACKLINKS: the number of linking domains and of backlinks; the top 20 linking sites with the FinLit page each links to. (Google listed only 4 linking sites on 13 Dec 2026.)
11. SITE SCAN: only if the time now is between 21:30 and 23:00 India time, start a new scan of https://finlitventures.com limited to 500 pages, named "FinLit Dec 2026". Otherwise do not start it, and tell me to run this step in that window. If a finished scan exists, record its top 15 issues with counts.
12. RECOMMENDATIONS (SEO): copy every item with its count and up to 3 example addresses each.
13. INDEXNOW: record what the page shows. Do not create a key; FinLit's developer adds it in the code (stage S4).
14. USERS (Settings > User management): list each user and their role. Ask me which email addresses to add as Administrator, and add only the ones I give you.
15. Look for any setting about Copilot or AI answers using the site's content. Do not change it; record what it says. It must stay allowed: FinLit wants to be cited.

FINAL REPORT (paste-ready, plain text):
- Date and time of this check, and how the site was reached (already listed, or imported).
- Sitemaps: status lines.
- Search performance: totals, top 25 queries, top 25 pages, countries.
- AI Performance: totals, top grounding queries, top cited pages, other views; export file name.
- URL Inspection: one line per address.
- URL Submission: quota; the addresses accepted; any left for tomorrow.
- Site Explorer: totals, errors by folder, the 404 and 5xx examples with dates.
- Robots.txt tester: one line per address (Allowed or Blocked), or "robots.txt not updated yet".
- Crawl control setting.
- Backlinks: totals and the top 20 linking sites.
- Site Scan: started yes/no, or its top 15 issues.
- Recommendations list with examples.
- IndexNow page text.
- Users: names and roles only; who was added.
- Copilot / AI setting text.
- Any error message, word for word.
```

---

## P3. Cloudflare: AI crawlers and good bots must not be blocked at the edge

```
You are working in my browser for FinLit (https://finlitventures.com). I am signed in to Cloudflare, which runs FinLit's DNS and sits in front of the website.

WHY: FinLit's robots.txt allows AI search and AI assistant crawlers (OAI-SearchBot, ChatGPT-User, GPTBot, Claude-SearchBot, Claude-User, ClaudeBot, PerplexityBot, Perplexity-User, Google-Extended, Applebot, DuckAssistBot and others) to read public pages, and keeps them out of /api/ and /prism. Cloudflare has its own AI crawler controls that can block them anyway, and some accounts reportedly got blocking defaults in September 2026. A block here would hide FinLit from ChatGPT, Claude, Perplexity and Copilot.

RULES (follow all of them):
1. Read and record everything first (step 1 to 6), before any change.
2. Change only the settings listed in step 7, one at a time. Show me each one, wait for my "yes", save, and record the value before and after, so it can be undone.
3. Never change DNS records, SSL, caching rules, page rules, firewall/WAF rules or anything not listed. Never delete anything. Never purge the cache.
4. Never type or paste passwords, codes or API tokens, and never put them in your report.
5. End with the FINAL REPORT exactly as asked.

1. Open https://dash.cloudflare.com, choose the account, then the zone finlitventures.com. Record the plan name (Free, Pro and so on).
2. AI CRAWL CONTROL (it may be in the left menu under that name, under "AI Audit", or under Security > Bots). Record:
   a. the table of crawlers with each one's category (search, AI assistant/user action, training, agent and so on) and its setting (Allow, Block, Charge);
   b. the request counts per crawler for the last 7 days (allowed and blocked);
   c. whether "Pay per crawl" is on;
   d. the state of the "robots.txt" or "managed robots.txt" / "content signals" option.
3. SECURITY > BOTS (or Security settings): record "Block AI bots" / "AI Scrapers and Crawlers", "Bot Fight Mode" or "Super Bot Fight Mode" and each of its choices (definitely automated, likely automated, verified bots, static resources, JavaScript detections).
4. SECURITY > EVENTS (or Security analytics), last 7 days: filter by user agent containing each of these, one by one: GPTBot, OAI-SearchBot, ChatGPT-User, ClaudeBot, Claude-SearchBot, Claude-User, PerplexityBot, Googlebot, bingbot, Applebot. For each, record how many requests were blocked or challenged, and by which rule or feature (name it exactly). Do not change any rule.
5. CACHING > Configuration: record "Crawler Hints" (on or off). Do not change it.
6. SPEED > Settings (or Optimization): record Rocket Loader, Early Hints, HTTP/3, 0-RTT, and compression (Brotli/Zstandard) as they are. Do not change them.
7. THE CHANGES (one at a time, each after my "yes"):
   a. In AI Crawl Control, every crawler in the search and AI assistant/user-action categories: Allow.
   b. In AI Crawl Control, the training crawlers (GPTBot, ClaudeBot, Google-Extended, CCBot, Applebot-Extended, meta-externalagent and the like): Allow. FinLit's own robots.txt already decides which paths they may read; being in the models' knowledge helps AI answers name FinLit.
   c. "Block AI bots" / "AI Scrapers and Crawlers": off (do not block).
   d. Managed robots.txt / content signals ("Bot Preference Sync"): leave it as it is if https://finlitventures.com/robots.txt shows only FinLit's own text (it starts with "User-agent: *" and has no "Content-Signal" line). Only if Cloudflare has added lines that say "ai-train=no" or "search=no", or anything above FinLit's first line: show me, and switch it off after my "yes". (Decided 13 Dec 2026: it was on and added nothing.)
   e. Pay per crawl: off.
   f. If Bot Fight Mode has a "Verified bots" choice, it must be Allow.
   If a setting already has the value above, write "already correct" and do not touch it.
   If any change needs a paid plan, do not buy anything; record it.
8. Open https://finlitventures.com/robots.txt in a new tab and copy its first 5 lines, to confirm nothing was added in front of FinLit's own text.

FINAL REPORT (paste-ready, plain text):
- Plan name.
- AI Crawl Control: the table before the changes (crawler, category, setting) and the 7-day request counts.
- Bots settings as found.
- Security events: per crawler, blocked/challenged counts and the rule or feature responsible.
- Crawler Hints; Rocket Loader; Early Hints; HTTP/3; 0-RTT; compression.
- Changes made: setting, before, after (or "already correct").
- First 5 lines of robots.txt.
- Anything that needs a paid plan or that you could not find.
```

---

## P4. Domain safety: renewal, 2-step logins and DNSSEC

**Run this only between 21:30 and 23:00 IST** (the quiet gap in `finlit-platform/CLAUDE.md`). DNSSEC protects visitors from forged DNS answers. Done wrong, it can make the site unreachable for many visitors, so this prompt is strict about the order.

```
You are working in my browser for FinLit (finlitventures.com). The domain is registered at Wix (registrar) and its DNS runs at Cloudflare (nameservers bella and guy .ns.cloudflare.com). I am signed in to Wix, Cloudflare and Bing Webmaster Tools.

RULES (follow all of them):
1. Do the parts in order. Show me every change before saving and wait for my "yes".
2. Never change nameservers, DNS records, contacts or the domain's lock. Never start a transfer. Never delete anything. In Bing, change no setting.
3. Never type or paste passwords, codes, card numbers or keys, and never put them in your report. If anything asks for payment, stop.
4. If anything looks different from what this prompt expects, stop and report. Do not improvise.
5. End with the FINAL REPORT.
6. Run this only between 21:30 and 23:00 India time. If it is outside that window now, stop before Part C and say so.

PART A: renewal and lock (Wix)
1. In Wix, open Domains, then finlitventures.com. Record: expiry date (expected 15 Aug 2027), auto-renew (on/off), the payment method shown (type only, for example "Visa ending" with no numbers), and the transfer lock.
2. If auto-renew is off: show me, and switch it on after my "yes".

PART B: 2-step login (check only; I switch it on myself)
3. For each of these accounts, open its security page and record whether 2-step verification is on: Wix, Cloudflare, the Google account that owns Search Console, the Microsoft account that owns Bing Webmaster, GitHub (if I am signed in), LinkedIn, X, Instagram. For each one that is off, give me the exact page link and steps to switch it on. Do not switch it on yourself.

PART C: DNSSEC (both steps are needed; the order matters)
4. In Cloudflare: zone finlitventures.com > DNS > Settings > DNSSEC. Record its state. If it is already "Success" or "Active", stop Part C and report.
5. Click "Enable DNSSEC" (after my "yes"). Cloudflare then shows a DS record: Key tag, Algorithm (13), Digest type (2), Digest, and the full DS line. Copy these values exactly into your log. They are public values, not secrets.
6. In Wix: Domains > finlitventures.com > look for "DNSSEC", "DS records" or "Advanced DNS settings". 
   - If Wix offers a place to add a DS record: add exactly the Key tag, Algorithm 13, Digest type 2 and Digest from step 5, show me, and save after my "yes".
   - If Wix offers no DS option (or says DNSSEC only works with Wix's own nameservers): add nothing. Go back to Cloudflare and click "Cancel" / "Disable DNSSEC" for the pending set-up (this is safe while no DS record is at Wix). Report "Wix gives no DS option".
7. If you added the DS record: in Cloudflare the DNSSEC panel should change to "Success" within 1 to 24 hours. Record what it shows now. Open https://dnssec-analyzer.verisignlabs.com/finlitventures.com and record the result (it may only turn green after Wix passes the record to the .com registry).

HOW TO UNDO (write this into the report so it is kept): if the site ever fails to load because of DNSSEC, first remove the DS record at Wix, wait 24 hours, and only then disable DNSSEC in Cloudflare. Never disable it in Cloudflare while the DS record is still at Wix.

PART D: Bing Webmaster Tools (finlitventures.com), the steps left from P2
8. SITE SCAN: start a new scan of https://finlitventures.com limited to 500 pages, named "FinLit Dec 2026". Do not wait for it to finish. Record that it started and the time. If a finished scan already exists, record its top 15 issues with counts.
9. ROBOTS.TXT TESTER (under Tools or Diagnostics): load the live https://finlitventures.com/robots.txt, then test each address as Bingbot and record Allowed or Blocked:
   / (expected Allowed)
   /stocks/TCS (expected Allowed)
   /sip-calculator (expected Allowed)
   /compare (expected Allowed)
   /dcf-calculator (expected Allowed)
   /compare?c=TCS,INFY (expected Blocked)
   /version.json (expected Blocked)
   /research/stress-lab/KRBL (expected Blocked)
   /funds/compare?ids=1,2 (expected Blocked)
   /account (expected Blocked)
   Report any result that differs from the expected one, word for word.
10. INDEXNOW page: record everything it shows (submitted URLs, dates, any error or "key" message, word for word). Do not create, change or verify a key there: FinLit's server sends its own.

FINAL REPORT (paste-ready, plain text):
- Wix: expiry date, auto-renew before/after, lock state.
- 2-step status per account; the links for the ones that are off.
- DNSSEC: Cloudflare state before; DS values (key tag, algorithm, digest type, digest); whether Wix accepted it, or "Wix gives no DS option" and that Cloudflare's set-up was cancelled; the state after; the Verisign analyzer result.
- The undo order above, copied.
- Part D: Site Scan started yes/no and the time (or the finished scan's top 15 issues); robots.txt tester, one line per address; the IndexNow page text, word for word.
```


*Parts A and B done 14 Dec 2026 (06:10 IST), from the founder's consolidated report:*
- Wix: expiry 15 Aug 2027; auto-renew on (next charge 16 Jul 2027, yearly, card on file); status Active; privacy protection on; nothing changed. The page shows "MANAGED EXTERNALLY" and a banner "Your domain's registration is being confirmed".
- Registry: `clientTransferProhibited` and `clientUpdateProhibited` (locked); nameservers bella and guy .ns.cloudflare.com; DNSSEC not signed.
- 2-step verification as checked: on for the Google account; off for Microsoft, Cloudflare, GitHub, LinkedIn, X and Instagram. **The founder's decision: no 2-step verification on any account (shared sign-ins). Do not raise it again.**
- Parts C (DNSSEC) and D (Bing Site Scan of 500 pages, robots.txt tester on 10 addresses, IndexNow page) were scheduled for 14 Dec 2026, 21:31 IST; their report is not in yet.
- Undo order (kept): if DNSSEC ever breaks the site, first remove the DS record at Wix, wait 24 hours, then disable DNSSEC in Cloudflare. Never the other way round.

---

## P5. Brand profiles on the new logo (the same identity everywhere)

**Run after code stage S1**, which adds the new social banners. S1 shipped on 13 Dec 2026 (workspace task #661): the four banners, the new share picture and step 12's preview check are live. A banner link that says "not found" is still skipped automatically.

*Last steps (13 Dec 2026, after the finish at about 09:25 IST):* the resume and the finish made the YouTube channel (https://www.youtube.com/@FinlitVentures), brought X onto the new identity, submitted Crunchbase's edit and added the Search Console X property (@FinLitVentures). X's birth date was already private. Search Console offers only the YouTube channels linked directly to the signed-in Google account, so the FinLit brand channel cannot be added for now. AlternativeTo's 27 Nov listing waits in its normal queue with the old "FL" icon, "8,500+ funds" and an empty Pricing field (required), so it gets a suggested edit; the Instagram property (P1 step 14) is tried once more while watching its pop-up. Paste this block in the same assistant chat (or first, then the whole prompt below it, in a new chat).

```
LAST STEPS: Everything else in this prompt is done; do not redo it. Do only these two; never sign in, create an account, pay or type a password yourself, and never post anything. End with the short FINAL REPORT of this block, not the longer one at the end of the prompt below.
A. ALTERNATIVETO: yes, update the pending FinLit listing (its edit form) as a suggested edit:
   - icon: https://finlitventures.com/brand/icon-512.png (the green prism; it replaces the old dark "FL" icon)
   - description: the LONG DESCRIPTION, exactly (it replaces the text with "8,500+ funds and 350+ ETFs")
   - short description or tagline, if there is such a field: the SHORT BIO (if a limit forces it, drop only "in plain English")
   - pricing: Freemium (FinLit is free to start, with paid plans)
   - links: website https://finlitventures.com , X https://x.com/FinLitVentures , Instagram https://www.instagram.com/finlit.ventures/ , YouTube https://www.youtube.com/@FinlitVentures , LinkedIn https://www.linkedin.com/company/finlitventures/
   - do not add alternatives, and do not pay for a faster review.
   Show me the whole edit; submit it after my "yes".
B. SEARCH CONSOLE INSTAGRAM PROPERTY: in https://search.google.com/search-console open the property menu > Add property > Instagram and connect @finlit.ventures (Instagram is signed in as finlit.ventures in this browser). Watch the pop-up window: if it closes without adding, or shows a message, write the message word for word. Never add a personal account.

FINAL REPORT (paste-ready), one line each:
AlternativeTo (edit submitted? what the page says after):
Search Console Instagram property (added? or the exact message):
Anything unexpected:
```

*Last steps done (13 Dec 2026, about 09:35 IST):* the Search Console Instagram property @finlit.ventures is added (on the third try; the first two closed without a message). AlternativeTo's suggested edit was filled as above and sent on Claude's go-ahead; P12 step 5 checks whether the listing is live and on the new icon.

*Learned on 13 Dec 2026 (first run):* the profiles that AI answers read for "who is FinLit" are LinkedIn, the founder's Topmate page and the extension's store listing; Google shows no knowledge panel yet; Brave still shows the old title and icon (a re-crawl was requested; P12 checks it). Trustpilot is left until the lawyer's read covers reviews on a research site, the same read the comparison pages (M3) need.

*Sharpened on 13 Dec 2026 with the AI answers panel (P9):* Google's AI Overview and Gemini warn not to confuse FinLit with similarly named companies, and Gemini cited a different FinLit's About page. To learn who FinLit is, the answers read its LinkedIn page, the founder's Topmate page and the extension's store listing. So every profile here carries the same identity. Step 2 checks which X account is signed in (P8 found a personal one), the new step 13 checks the Topmate page, and steps 10 and 11 add the searches the panel used. Afterwards Claude adds every profile address from the report to the site's Organization data (`sameAs`), so search engines and assistants join them to finlitventures.com.

```
You are helping me update FinLit's brand profiles. Use exactly the texts below. Do not invent facts, numbers, reviews or claims. I am signed in to my accounts in this browser. Work one platform at a time.

RULES (follow all of them):
1. Before anything that publishes, posts, pays or sends: show me exactly what will appear and wait for my "yes".
2. If a platform asks for a phone number, login code, ID, payment or a password, stop and let me do it. Never put any of these in your report.
3. Never delete a profile, page, post or review. Never write a review, never ask anyone for a review, never follow, like or comment.
4. Never use these words anywhere: best, top pick, buy, sell, hold, target, multibagger, guaranteed, tips, SEBI-registered. FinLit describes companies; it does not advise.
5. End with the FINAL REPORT.

THE IDENTITY:
- Name: FinLit (company: FinLit Ventures). Descriptor: Indian stock and mutual fund research platform.
- Website: https://finlitventures.com . Email for brand accounts: contact@finlitventures.com (never create a new address).
- Founder: Nishant Jain. Founded: 2026. City: Jabalpur, India.
- Handles: finlitventures where possible. Exception: Instagram is @finlit.ventures. X is @FinLitVentures.
- Profile picture (the new logo mark, a green prism with a gold arrow): https://finlitventures.com/brand/icon-512.png
- Wide logo (for sites that ask for a horizontal logo): https://finlitventures.com/brand/finlit-lockup-light@1x.png (light backgrounds) or https://finlitventures.com/brand/finlit-lockup-dark@1x.png (dark backgrounds).
- Banners (open each link first; if it says "not found", skip that banner and say so):
  LinkedIn cover: https://finlitventures.com/brand/social/linkedin-cover-1128x191.png
  X header: https://finlitventures.com/brand/social/x-header-1500x500.png
  YouTube banner: https://finlitventures.com/brand/social/youtube-banner-2560x1440.png
  Facebook cover: https://finlitventures.com/brand/social/facebook-cover-1640x624.png
- The OLD logo (a walking figure on steps with "FinLit Ventures") is retired: wherever you see it on a FinLit profile, replace it with the new one above.
- Never mention "FinLit IQ" or a "Silver" plan (both retired). The only company score is FinLit Prism. Plans: "Free to start, with paid plans for more."

SHORT BIO (160 characters):
Indian stock and mutual fund research platform. 5,800+ companies and 1,700+ funds explained from filings, in plain English. Info only, not advice.

LONG DESCRIPTION:
FinLit (finlitventures.com) is an Indian stock and mutual fund research platform. It turns company filings, exchange data and official releases into plain-English readings of financial health, with the working shown for every number.
• Research reports on 5,800+ listed Indian companies: statements, ratios, growth, peers, ownership and filings on one page
• A stock screener and side-by-side comparison
• FinLit Prism, a four-part financial health rating that shows how it was calculated
• 1,700+ mutual funds and ETFs with the Mutual Fund Score
• Sector Pulse and Sector Rotation, the results calendar, earnings call transcripts, IPOs, FII/DII flows and macro indicators
• DCF, SIP and other calculators, and 1,200+ glossary terms with formulas and examples
Data comes from public filings and official releases: SEBI, NSE, BSE, RBI and MoSPI. Free to start, with paid plans for more. FinLit describes; it does not advise. Information only, not investment advice.

1. LINKEDIN company page https://www.linkedin.com/company/finlitventures/ : change only the logo (profile picture) and the cover banner. Keep the name, tagline and overview as they are (the team decided this on 27 Nov). Record the follower count.
2. X @FinLitVentures: first record which X account is signed in. If it is not @FinLitVentures (on 13 Dec a personal account was signed in), stop this step and say so; never change a personal account. If it is, ask me whether we own and control it. If yes: profile picture, header banner, name "FinLit | Indian Stock & Fund Research", the short bio, location "Jabalpur, India", website. If it has no posts, draft this first post, show me, post after my "yes", and pin it:
   FinLit explains the financial health of every listed Indian company from its own filings, in plain English, with the working shown for every number.
   5,800+ companies · 1,700+ mutual funds · screener · DCF & SIP calculators · 1,200+ glossary terms
   Free to start: https://finlitventures.com
   Information only, not investment advice.
3. INSTAGRAM @finlit.ventures: profile picture (new mark), name "FinLit | Stock Research India", bio (three lines: "Indian stocks and mutual funds, explained from filings in plain English." / "5,800+ companies | 1,700+ funds" / "Free to start. Info only, not advice."), link https://finlitventures.com , professional account category "Financial service" (or "Education website" if that one is not offered).
4. YOUTUBE: check whether a FinLit channel exists. If not, create one under my Google account (a brand channel): name FinLit, handle @finlitventures (or @finlit.ventures if taken), the long description, links "FinLit website" https://finlitventures.com and "LinkedIn" https://www.linkedin.com/company/finlitventures/ , contact email, profile picture and banner. Then in Google Search Console (https://search.google.com/search-console) use Add property > YouTube to add this channel, letting me sign in.
5. FACEBOOK: create a Page only if none exists: name "FinLit Ventures", category "Financial service", bio "Indian stock and mutual fund research platform. Filings explained in plain English.", website, email, profile picture, cover.
6. CRUNCHBASE https://www.crunchbase.com/organization/finlit-ventures : upload the profile picture; add the X, Instagram, YouTube and Facebook links that exist; check the description matches the long description. If an edit needs review, submit it.
7. ALTERNATIVETO: search alternativeto.net for FinLit. Record whether the listing is live and its URL. If live and the logo is the old one or missing, suggest an edit with the new mark.
8. TRUSTPILOT: open https://business.trustpilot.com and check whether finlitventures.com already has a page. If not, create the free business account for finlitventures.com using contact@finlitventures.com (I will open the confirmation mail). Do not buy anything, do not invite anyone, do not write a review. Record the page URL.
9. LISTINGS CHECK (read only): search Tracxn, Inc42 and YourStory for "FinLit Ventures". Record any page that exists and what it says. Do not create or claim anything.
10. BRAVE SEARCH (it feeds Claude's web search): open https://search.brave.com/search?q=FinLit+Ventures and record the top 5 results. Then open https://search.brave.com/search?q=loan+spread+meaning and record whether finlitventures.com is in the first 10 results (and its position). Then open https://search.brave.com/submit-url ; if the page exists, submit https://finlitventures.com and record the answer.
11. GOOGLE: search "FinLit Ventures" on https://www.google.co.in . Record the top 10 results and whether a knowledge panel appears on the right. If it shows "Claim this knowledge panel", tell me; I will do the claim myself. Then search "FinLit Ventures review" and record the top 10 results, saying which of them are about a different company (for example Finology Ventures or Finolity Ventures).
12. SHARE PREVIEW CHECK (read only): open https://www.linkedin.com/post-inspector/ and inspect https://finlitventures.com/ , then https://finlitventures.com/stocks/TCS . For each, record the picture shown (it should be the new logo, a green prism with a gold arrow and "FinLit Ventures", on deep green, with "Follow the numbers, not the noise."), the title, and any warning. If WhatsApp Web is open and signed in, show me the message first, then send https://finlitventures.com/ to my own "Message yourself" chat after my "yes", and record the picture in the preview.
13. TOPMATE (AI answers cite it when asked about FinLit): find my Topmate page from my LinkedIn profile or ask me for its address. Record whether it names "FinLit Ventures" and links https://finlitventures.com . If either is missing, show me an edit that adds "Founder, FinLit Ventures (https://finlitventures.com), an Indian stock and mutual fund research platform." and save it after my "yes". Change nothing else.

FINAL REPORT (paste-ready), one line each with the real URL or "not done" and why:
LinkedIn (logo, cover, followers):
X:
Instagram:
YouTube (and Search Console property added?):
Facebook:
Crunchbase:
AlternativeTo:
Trustpilot:
Tracxn / Inc42 / YourStory:
Brave results and submit answer:
Google results and knowledge panel:
Share preview (LinkedIn Post Inspector: picture, title, warnings; WhatsApp to myself):
Google "FinLit Ventures review" (top 10; which are about a different company):
Brave "loan spread meaning" (finlitventures.com position or "not in top 10"):
Topmate (names FinLit Ventures? links the site? edited?):
Banners skipped (if any):
```

---

## P6. AI and agent directories (FinLit's MCP server)

**ON HOLD since 21 Dec 2026: do not run any part of P6.** The owner closed the MCP server to everyone but administrators until its plan is decided (task #905), so no directory can connect to it. The texts below describe the server as it was. What to do about the listings already made: `AI-ANSWERS-2026-12-22.md`, "What needs the owner".

FinLit's public MCP server (`https://finlitventures.com/mcp`, 21 read-only tools, no sign-in) lets AI assistants read FinLit's data. *Checked live 13 Dec 2026:* `/mcp` answers `initialize` and lists 21 tools, all read-only; `/.well-known/mcp.json`, `/legal/privacy`, `/legal/terms` and `/brand/icon-512.png` answer 200; Claude's directory still takes submissions at claude.ai/directory/manage, on a paid Claude plan. Listing it puts FinLit inside Claude, ChatGPT and other AI tools. **Part A now. Part B after code stage S10** (which serves ChatGPT's domain check file).

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform. FinLit runs a public, read-only MCP server that AI assistants can connect to:
- Server address: https://finlitventures.com/mcp (streamable HTTP; no sign-in; 21 read-only tools; facts at https://finlitventures.com/.well-known/mcp.json)
- Name: FinLit Indian stock data
- One-liner: Read-only Indian stock, mutual fund and market data from company filings and exchange prices.
- Description: FinLit's MCP server gives AI assistants read-only data on listed Indian companies, mutual funds and ETFs: quotes and price history, financial statements, ratios, shareholding, quarterly results, the results calendar, a stock screener, market overview, FII/DII flows, IPOs and bulk/block deals. Every number comes with its source and date. It describes financial health from filings and prices; it is not a recommendation and gives no investment advice.
- Category: Finance / Data. Website: https://finlitventures.com . Support email: contact@finlitventures.com . Privacy: https://finlitventures.com/legal/privacy . Terms: https://finlitventures.com/legal/terms . Logo: https://finlitventures.com/brand/icon-512.png
- Example prompts: "What were TCS's revenue and profit in its latest quarter?"; "Show the shareholding pattern of ITC"; "List IT companies with debt to equity under 0.1"; "What are today's FII and DII flows?"; "Find large-cap equity mutual funds and their expense ratios".

RULES:
1. Show me each form before submitting and wait for my "yes".
2. Stop for any login, code, payment, plan upgrade or ID check; never put them in your report.
3. A URL "slug" or handle, once published, may be permanent: use "finlit" and show me first.
4. Never claim FinLit is SEBI-registered, "best" or gives advice.
5. End with the FINAL REPORT.

PART A (now)
1. CLAUDE: open https://claude.ai/directory/manage . If it needs a paid Claude plan I do not have, stop this step and record it. Otherwise choose to submit an MCP connector (remote server) and fill in the facts above. Authentication: none. Read every requirement on the form; if one cannot be met with the facts above, record it word for word instead of guessing. Submit after my "yes".
2. MCP DIRECTORIES: for each of these, find the "submit" or "add server" page, fill it from the facts above, and submit after my "yes". Skip any that needs a GitHub repository or a paid plan, and record why:
   https://smithery.ai
   https://glama.ai/mcp/servers
   https://www.pulsemcp.com
   https://mcp.so
3. OPENAI (ChatGPT apps/plugins directory): open https://platform.openai.com and find where apps or plugins are submitted (it may be called Apps, Plugins or Connectors). Do not submit yet. Find the domain verification step for finlitventures.com and record the exact file path it asks for (expected /.well-known/openai-apps-challenge) and the token value it shows. The token is a public verification value; record it. Also record every requirement on the submission form (test cases, demo video, release notes and so on), and whether the organization's identity verification is done or asked for (OpenAI requires it before an app is submitted; do not start it, it is an ID check).

PART B (only after my developer confirms the verification file is live)
4. In the same OpenAI page, run the domain verification, then complete the submission with the facts above, the example prompts as test cases, and these 3 cases where the app should not be used: "Tell me which stock to buy"; "Book a flight"; "What is the weather in Delhi?". Submit after my "yes".

FINAL REPORT (paste-ready):
- Claude directory: submitted yes/no, status, any requirement we could not meet (word for word).
- Smithery / Glama / PulseMCP / mcp.so: one line each, URL or reason.
- OpenAI: file path, token value, the list of submission requirements; Part B status.
```

*Part A done 13 Dec 2026 (about 10:05 to 10:25 IST):* nothing is listed yet. Claude's directory could not connect: `/mcp` refused requests naming the newer protocol version 2025-11-25 (task #695). Smithery has no submit page any more, PulseMCP has paused submissions and reads the official MCP Registry, Glama needs a sign-in and appears to read the registry too, and mcp.so takes remote servers only as a paid submission. OpenAI issues its domain token only after a plugin ZIP is uploaded as a draft, and its review needs the organization's identity verification. So code stage S10 builds the MCP Registry entry and the OpenAI package, and part A2 retries Claude's directory once task #695 is live. Paste it in the same assistant chat; the Claude tab may still have the half-filled form open.

```
PART A2: Claude's connector directory only. My developer has made https://finlitventures.com/mcp accept the newer MCP protocol version. Same RULES and facts as above.
1. Open https://claude.ai/directory/manage and the FinLit draft (or Submit new > MCP connector if there is none). In step 1, Connection, run Connect again for https://finlitventures.com/mcp with no sign-in. If it still fails, write the error and the check line word for word and stop.
2. Listing: Name "FinLit Indian stock data". Slug "finlit" (show me first; it is locked once in review). One-liner and Description: the ones above, exactly. Categories: the offered ones closest to Finance and Data (at most 5; list what you chose). Author name "FinLit Ventures", Author URL https://finlitventures.com . Icon: https://finlitventures.com/brand/icon-512.png if it takes an address, else leave the default. Documentation URL https://finlitventures.com/mcp . Support: contact@finlitventures.com . Privacy policy https://finlitventures.com/legal/privacy .
3. Test & launch: three use cases, each with its prompt: "Latest quarter": "What were TCS's revenue and profit in its latest quarter?"; "Who owns a company": "Show the shareholding pattern of ITC"; "Screen companies": "List IT companies with debt to equity under 0.1". Prerequisites: "None: no account or sign-in. Free and read-only. Covers listed Indian companies, mutual funds and ETFs." Capability: Read only. Before ticking "Self-tested", run the three prompts in a new Claude chat with the FinLit connector on; tick it only if each answer used FinLit's tools, and record one line per prompt.
4. Data handling: FinLit Ventures runs the server and the data API it reads (answer "we own it" or the closest choice). Personal health data: No. Sponsored content: No.
5. Compliance: Company name "FinLit Ventures", website https://finlitventures.com . Leave the primary contact's name and email for me to type. Copy the 6 policy statements word for word into your report; tick them only after my "yes". Additional notes: "Read-only and no sign-in. Every result carries its source, its date and a note that it describes and does not recommend. Requests are rate limited per address."
6. Review and submit after my "yes".

FINAL REPORT (paste-ready): connection passed yes/no (or the error word for word); slug used; categories chosen; the three self-test lines; the 6 policy statements; submitted yes/no and the status shown.
```

*Part B (OpenAI's plugin directory), from 13 Dec 2026:* OpenAI takes a plugin as a ZIP file, and shows its domain-check token only after the upload. Claude Code built the file (`deploy/openai-plugin/`, task #678) and sends it to you as `finlit-openai-plugin-1.0.0.zip`: save it on your computer first. Part B uploads it and brings back the token. Part C, after the token is live on the site, verifies the domain, runs the review checks and submits. Parts B and C replace step 4 of the first prompt above, which was written before OpenAI's directory took a ZIP file.

```
PART B: OpenAI's plugin directory (ChatGPT). Same RULES as above. My developer gave me the file finlit-openai-plugin-1.0.0.zip; when the upload asks for a file, tell me and I will pick it myself. Never upload any other file.
1. Open https://platform.openai.com and go to Plugins. Open the FinLit draft from part A, or choose "Upload new or existing plugin" if there is none. When it asks for the ZIP, stop and wait for me to pick finlit-openai-plugin-1.0.0.zip. Record every message the upload shows (errors and warnings) word for word. If the upload is refused, stop here and report.
2. Developer identity: record which identities are offered and whether any is verified. Do not start an ID check; if none is verified, record that and go on.
3. MCPs > Connect: server URL https://finlitventures.com/mcp, authentication none (no sign-in). When the domain verification challenge appears, record the exact address it must be served at and the exact token (a public value; copy it character for character). Do NOT press "Verify Domain" yet.
4. Check the listing and review details the file filled in: name "FinLit Indian stock data", subtitle "Indian stock and fund data", category Finance, the description, 6 capabilities, 3 example prompts, the website, support, privacy and terms links, 5 positive and 3 negative test cases, release notes. Record any field that is empty, different or flagged, and every field the form still asks for (for example a demo recording link or countries). Do not fill the demo recording link.
5. Do not submit.

FINAL REPORT (paste-ready): upload accepted yes/no and every message word for word; identities offered and whether verified; the domain check address and the token; fields empty, different or flagged; anything else the form asks for.
```

*Part A2 done 13 Dec 2026 (status report, about 17:00 IST). Correction of 18:45 IST: the founder **submitted it at 17:15 IST**.*
- **Status since:** "In review. A reviewer is checking your listing. We'll email your primary contact if we need anything." Submission page `https://claude.ai/directory/manage/finlit` (slug `finlit`, now locked). Categories Financial Services, Data & Analytics; Auth None; 21 tools.
- All 7 policy statements were ticked at submission, **statement 5 while the old tool descriptions were still live**; "Self-tested" was not confirmed. The self-test lines below are unchanged.
- **The founder's live check at 18:45 IST** (13:15 UTC): `tools/list` still had the old descriptions, and HEAD `/.well-known/mcp.json` still answered 404: right, tasks #719 and #718 were merged but not yet deployed. The icon still showed `Cross-Origin-Resource-Policy: same-site`, although the server has sent `cross-origin` since 12:52 UTC (task #717, checked live in Chromium): Cloudflare and browsers keep a copy of each image for up to 4 hours (`max-age=14400`, `cf-cache-status: HIT`), so a data centre or browser that fetched it earlier still had the old copy. `https://finlitventures.com/brand/icon-512.png?v=717` is the same file, fetched fresh.
- So part A3 edits the listing in review (not a draft), and the founder writes once to the directory team that the descriptions were corrected after submission.

The status report of about 17:00 IST, as it was:
- **Connection passed:** "Connect: done (HTTP 200) · Sign-in settings: skipped · Sign-in provider: skipped"; 21 tools, all read-only.
- **Listing:** slug `finlit` typed, waiting for the founder's "yes". Categories: Financial Services, Data & Analytics.
- **The icon address was refused:** "Couldn't load an image from this URL. Check the URL and try again." (3 tries), so the default stayed. The file answered 200 (`image/png`, 15,784 bytes), but every FinLit answer carried `Cross-Origin-Resource-Policy: same-site`, so a browser on another site would not draw it (checked in Chromium the same day). Fixed in task #717: logos and icons now answer cross-origin.
- **Self-test, not ticked:**
  1. TCS latest quarter: web search only, in 2 new chats; no FinLit tool.
  2. ITC shareholding: FinLit's tools, plus web search.
  3. IT companies with debt to equity under 0.1: FinLit's tools only.
- **The form now has 7 policy statements (not 6),** none ticked yet:
  1. I have read and understand the MCP Directory developer guidelines.
  2. My server calls our own first-party APIs (or APIs we legitimately proxy with permission).
  3. My MCP server does not transfer money, cryptocurrency, or other financial assets on a user's behalf.
  4. My MCP server does not use AI models to generate images, video, or audio.
  5. Tool descriptions contain no instructions about model behavior, other tools, or external instruction sources, and no hidden or encoded text.
  6. My MCP server does not collect conversation data beyond what is needed for its function.
  7. Public documentation for this MCP server will be live by the publish date.
- **Statement 5 was not true yet:** two descriptions told the model what to do ("Use this first when you only know a company name.", "Use the code from search_funds."). Self-test 1 went to the web because `get_financials` did not say, in the words of the question, that its quarterly view holds revenue and net profit. Task #719 rewrote the descriptions: each says what its tool returns, names no other tool, and `get_financials` names the latest quarters' revenue and net profit. A test now guards this.
- **Data handling:** "We own the API"; personal health data No; sponsored content No.
- **Side finding:** a HEAD request to `/.well-known/mcp.json` answered 404 while GET answered 200 (task #718).

*Part B done 13 Dec 2026 (17:16 IST): refused, nothing submitted.*
- Uploading `finlit-openai-plugin-1.0.0.zip` ("Create draft from ZIP") showed "Developer identity is unavailable" and "No verified developer identity is available for this organization." Only "Reupload ZIP" was offered; no new draft was made (the empty draft from part A is still there).
- Settings > Organization > Verifications offers two identities, neither verified: **Individual** (Start) and **Business** (Start). The organization is named "Personal". No ID check was started.
- The domain check was not reached, so `/.well-known/openai-apps-challenge` still answers 404, as it should until there is a token.
- **What unblocks it:** the founder completes one of OpenAI's identity checks in person (an ID check; the assistant must not). Business, for the registered company, lets the listing show FinLit Ventures; the organization's name "Personal" can be renamed to FinLit Ventures under Settings > Organization first. Then paste part B again, unchanged.

*Part A3, from 13 Dec 2026, once tasks #717 and #719 are live* (both checked live by Claude Code on 13 Dec 2026: #717 since 18:22 IST, #719 since 19:20 IST, `tools/list` read once: 21 tools, no instruction, no other tool named): paste it in the same assistant chat. Rewritten at 18:45 IST: the listing was submitted at 17:15 IST and is in review.

```
PART A3: update FinLit's Claude directory listing, which is already in review (submitted 13 Dec 2026, 17:15 IST). My developer has fixed what part A2 found: every tool description now only says what its tool returns and names no other tool (the financial statements tool names the latest quarters' revenue and net profit), and the icon now loads from other sites. Same RULES and facts as above. Change nothing else in the listing.
1. Check first: open https://finlitventures.com/brand/icon-512.png?v=717 in a new tab; it must show the FinLit icon. (It is the same file as /brand/icon-512.png; Cloudflare and browsers keep an older copy of the plain address for up to 4 hours, so use this one.)
2. Open https://claude.ai/directory/manage/finlit. Record the status line word for word. Open the Edit tab. If the listing cannot be edited while in review, record the message word for word and go to step 7.
3. Connection: run Connect again for https://finlitventures.com/mcp with no sign-in, so the listing reads the new tool descriptions. Record the result line word for word and the number of tools (21 expected). If the tool list is shown, record the descriptions of search_stocks, get_financials and get_fund_details word for word.
4. Icon: enter https://finlitventures.com/brand/icon-512.png?v=717 . If it is refused, record the message word for word and keep the default.
5. Self-test: in a NEW Claude chat with the FinLit connector on, run the three prompts again ("What were TCS's revenue and profit in its latest quarter?"; "Show the shareholding pattern of ITC"; "List IT companies with debt to equity under 0.1"). Record one line per prompt: the tools used and the figures' date. If the TCS prompt still uses only web search, run it once more in a new chat with web search turned off (if the chat offers that switch) and record both. Tick "Self-tested" only if each prompt used FinLit's tools.
6. Show me every change, then save after my "yes". Record what the page says after saving, word for word, and the status.
7. Email: in the primary contact's mailbox, write a new email to directory@anthropic.com with the subject "FinLit (slug finlit): tool descriptions corrected after submission" and this text, with the bracket filled from step 6. Send only after my "yes".
   "Hello,
   FinLit (slug finlit) was submitted to the Claude connector directory on 13 December 2026 at 17:15 IST. At that time two of its 21 tool descriptions told the model what to do ("Use this first when you only know a company name." and "Use the code from search_funds."), and one of them and its argument ("AMFI scheme code from search_funds") named another tool, which policy statement 5 does not allow. All 21 descriptions now only say what each tool returns and name no other tool, and the server's instructions text only describes the data; this is live at https://finlitventures.com/mcp since 13 December 2026, 19:20 IST. [We have updated the listing. / The listing could not be edited while in review, so this note records the change.] The icon is https://finlitventures.com/brand/icon-512.png .
   Thank you,
   FinLit Ventures"

FINAL REPORT (paste-ready): status before and after; Edit possible yes/no; connection result line and tool count; the three descriptions (or "not shown"); icon accepted yes/no (or the message word for word); the three self-test lines; saved yes/no and the message word for word; email sent yes/no.
```


*Part A3 done 14 Dec 2026 (about 06:00 IST), from the founder's consolidated report:*
- Since part A2: auto-approved on 13 Dec 2026 at 17:17 IST as a "community connector" (the directory's email). Slug `finlit` (locked); categories Financial Services, Data & Analytics; 21 tools; no sign-in.
- Checked live first: #717 (icon cross-origin), #718 (HEAD on `mcp.json` 200), #719 (no description names another tool; `get_financials` names the latest quarter's revenue and net profit).
- Listing: "Sync from server" (21 tools) and the custom icon `https://finlitventures.com/brand/icon-512.png?v=717` (accepted); "Changes saved." Status after: still Approved, **not published**. Publishing is the founder's decision; the live address after publishing is `https://claude.ai/directory/connectors/finlit`.
- Self-test ("Self-tested" left unticked):
  1. "TCS latest quarter": web search only, no FinLit tool (the chat has no switch to turn web search off).
  2. "ITC shareholding": FinLit's shareholding tool plus web.
  3. "IT companies with debt to equity under 0.1": FinLit's stock screener only.
- The email to directory@anthropic.com ("FinLit (slug finlit): tool descriptions corrected after submission") was sent from the primary contact's mailbox.
- Follow-up: a connector's tools load only when its text fits the question, and the server's own text said only "Indian stock market data". It now names each company's latest quarterly results, revenue, net profit and the rest (PR #1677, task #678). Part A4 below runs once that is live.

*Part A4, once PR #1677 is live (Claude Code checks the server's text first):* paste it in the same assistant chat.

```
PART A4: re-sync FinLit's Claude directory listing, then publish it. My developer has changed the FinLit server's own description so it says plainly that it holds each listed Indian company's latest quarterly results (revenue, operating profit, net profit, EPS). Same RULES as before. Change nothing else.
1. Open https://claude.ai/directory/manage/finlit. Record the status line word for word.
2. Edit tab: click "Sync from server". Record the result line and the number of tools (21 expected). Save after my "yes". Record the message word for word.
3. In a NEW Claude chat with only the FinLit connector on, ask: "What were TCS's revenue and net profit in its latest quarter?" Record which tools were used (FinLit's or web search) and the figures with the quarter-end date the answer gives.
4. Ask in the same chat: "Show the shareholding pattern of ITC" and record the tools used.
5. Publish (my decision of 17 Dec 2026: publish after this check): only if step 3 used a FinLit tool, go back to https://claude.ai/directory/manage/finlit and click Publish after my "yes". Record the message and the status word for word, then open https://claude.ai/directory/connectors/finlit and record whether the listing shows. If step 3 still used web search only, do not publish: report it and stop.

FINAL REPORT (paste-ready): status; sync result and tool count; saved yes/no and the message; the two self-test lines (tools used, figures, quarter-end date); published yes/no, the message and status after, and whether the public listing shows.
```

---

## P7. Chrome Web Store listing on the new logo

**The full, current prompt is `P7-CHROME-STORE.md` (18 Dec 2026, task #677): use that one; the short version below is kept for the record.** **Run only after code stage S9 is live**: it moves the extension's icons and store pictures to the new logo and builds the new package. On 12 Dec 2026 the extension (Chrome Web Store item `kbhfebaigibcikomgkommpgfhgkmbkbo`, version 1.5.1) still showed the retired walking-figure logo.

```
You are working in my browser for FinLit's Chrome extension. I am signed in to the Google account that owns the Chrome Web Store developer account.

RULES: show me every change before saving; stop for any login, code, payment or ID check; never delete the item or unpublish it; never use the words best, buy, sell, hold, target, tips; end with the FINAL REPORT.

1. Download the new package from https://finlitventures.com/extension/finlit-extension.zip and note its file size.
2. Open https://chrome.google.com/webstore/devconsole , then the item kbhfebaigibcikomgkommpgfhgkmbkbo. Record the current version, status, users and rating.
3. Package: upload the new zip as a new version. Record the version number it reads.
4. Store listing: replace the store icon, screenshots and promo tiles with the files my developer gives me (from the repository folder finlit-platform/extension/store). Check the description: it must not mention FinLit IQ or a Silver plan; if it does, show me the lines.
5. Submit for review after my "yes".

FINAL REPORT: old version, new version, what was replaced, review status, any warning word for word.
```

---

## P8. Google Analytics 4 property, linked to Search Console

The owner chose "both, in two steps" on 27 Nov 2026: FinLit's own cookie-free counter (live) and GA4 for visitors who accept cookies. This prompt only **creates** the GA4 property and links Search Console (which turns on GA4's Generative AI report of 10 Dec 2026). **Nothing is added to the website** until the consent banner is built.

```
You are working in my browser to create Google Analytics 4 for FinLit (https://finlitventures.com). I am signed in to the Google account that owns FinLit's Search Console.

RULES: show me each form before saving; stop for any login or code; do not add any tracking code to any website; do not turn on Google signals or ads features; end with the FINAL REPORT.

1. Open https://analytics.google.com . If a FinLit property already exists, record its name and Measurement ID, skip to step 4.
2. Create an account "FinLit Ventures" (data-sharing settings: turn off all optional sharing) and a property "FinLit (finlitventures.com)", reporting time zone India, currency Indian Rupee. Business details: Finance, small. 
3. Create a Web data stream: URL https://finlitventures.com , name "FinLit web". Keep enhanced measurement as offered. Record the Measurement ID (it starts with G-; it is public, not a secret).
4. Admin > Data collection: Google signals OFF. Admin > Data retention: 14 months.
5. Admin > Product links > Search Console links: link the Search Console property finlitventures.com to the web stream "FinLit web".
6. Look for a "Generative AI" report in Reports (it reads the linked Search Console). Record whether it appears (it may need a day).

FINAL REPORT: account and property names, Measurement ID, Google signals state, retention, Search Console link done yes/no, Generative AI report seen yes/no.
```

---

## P8 part 2. Google Analytics: one setting off, then a live test of the cookie choice

After task #685 is live (the cookie card and Google Analytics only after Accept). One setting in Google Analytics is turned off. "Page changes based on browser history events" makes Google's own script count every page change itself, with the full address, so it would also count the pages FinLit keeps out: sign-in, password reset, account and the member's own pages. Measured 13 Dec 2026 with the stream's own script: with it on, a reset page's address reached Google as the previous page. FinLit's site now counts its own page changes after consent and turns Google off on those pages; until this setting is off it also stops counting after the first page, so nothing leaks either way. Then the founder tests the card on the live site.

```
You are working in my browser on FinLit's Google Analytics 4 (property "FinLit (finlitventures.com)", web stream "FinLit web", Measurement ID G-5LBVRHGNM0) and on https://finlitventures.com . I am signed in to the Google account that owns it.

RULES: show me each form before saving; stop for any login or code; change only what a step says; do not turn on Google signals, ads features, user-provided data collection or any data sharing; never type a name, email or phone number into finlitventures.com; end with the FINAL REPORT.

1. Open https://analytics.google.com > Admin > Data collection and modification > Data streams > "FinLit web". Record the Measurement ID shown.
2. On that page, under Enhanced measurement, click the gear. Open "Page views" > "Show advanced settings" and UNTICK "Page changes based on browser history events". Leave "Page views" itself and every other switch as it is. Save. Record what it was before and after.
3. On the same stream page, open "Redact data" (or "Configure tag settings" > "Redact data"). Record whether "Email" redaction is on. If it is off, turn it on and save.
4. Admin > Data collection: record whether Google signals is OFF and "User-provided data collection" is OFF. Change nothing.
5. Open a new private (incognito) window and go to https://finlitventures.com/glossary . Record: is there a card at the foot of the page asking about analytics cookies? Are "Accept" and "Decline" the same size and style? Click "Accept".
6. In that private window, click FinLit's own links to open "Screener" and then "About" (do not type addresses). In Google Analytics, open Reports > Realtime. Record whether your visit shows within 2 minutes and which page titles are listed. If only the first page is listed, wait 15 minutes (Google can take that long to apply step 2) and repeat steps 5 and 6 in a new private window.
7. In the private window, scroll to the foot of any page and click "Cookie settings". Record whether the card opens again and says "Your choice now: Accepted." Click "Decline". Open one more page with FinLit's links and record whether Realtime lists it (it should not).
8. In Reports, look under Acquisition for "Generative AI" (or "AI assistants"). Record whether it appears.

FINAL REPORT: Measurement ID; "Page changes based on browser history events" before and after; email redaction on or off (and whether you turned it on); Google signals and user-provided data collection states; card seen yes/no and buttons equal yes/no; Realtime: visit seen yes/no and the page titles listed (first try and, if needed, after 15 minutes); "Cookie settings" reopened the card yes/no with the choice it showed; after Decline a new page listed yes/no; Generative AI report seen yes/no; anything unexpected.
```

Afterwards Claude checks step 2 from the stream's own script (`https://www.googletagmanager.com/gtag/js?id=G-5LBVRHGNM0` carries `"vtp_historyEvents":false`) and, on the live site, that a page change after Accept is counted once with a clean address.

*Done 13 Dec 2026 (about 09:38 to 10:02 IST):* the setting is off. Google's page-view tag in the stream's script no longer carries a history setting; it carried `"vtp_historyEvents":true` before. The card, Accept, Realtime, Cookie settings and Decline work. One finding: each page view after the first carried the previous page's title, because a lazily loaded page sets its title after the 1 s the page view waited. Task #692 (PR #1554) makes the page view wait for the page's own title.

---

## P9. AI answers panel: the baseline

Where FinLit starts in AI answers. The 60 questions are fixed (`AI-PANEL.md`), so months compare. It can be done over several days; the assistant says where to resume.

*To resume (13 Dec 2026, after part 3 at 17:10 IST: places 1 to 5 done; Perplexity Q1 to Q18; Copilot Q1 to Q20; both stopped by their daily limits):* first turn Copilot's personalization off yourself (Copilot > your profile > Settings > Privacy; it showed the panel chats of 27–28 Nov, so earlier chats were shaping its answers). Then paste this line, then the whole prompt below it.

```
RESUME: Places 1 to 5 are finished, Place 6 (Perplexity) questions 1 to 18, and Place 7 (Microsoft Copilot) questions 1 to 20. Add rows after the last row (from row 370) of the SAME Google Sheet, "FinLit AI panel Dec 2026". Perplexity: start at question 19 ("Mutual fund screener with risk and cost details (India)"), then 20 and X1 to X6. Copilot: I have turned its personalization off; check that its settings show it off and write "personalization off" in Notes of its first new row; start at question 21 ("TCS share price") and go on to X6. Copilot's rows 350 to 369 ran with personalization on; do not change them. If a daily limit stops you again, write the place and question you stopped at. Skip Place 8 (Meta AI). Do not repeat or change the rows already there. When every place is done, go to the FINAL REPORT.
```

*P9-C stopped 18 Dec 2026 at step 3:* Copilot no longer offers signed-out chat (copilot.microsoft.com redirects to copilot.com and shows only "Sign into Copilot"; "Go to Chat" opens the Microsoft sign-in page). No question was asked and no row added. **Decided: Copilot stays at Q1–Q20 this month and the P9 report stands.** A signed-in run with personalization on would not compare month to month. Copilot is measured directly by Bing Webmaster's AI Performance (P2-B: Copilot citations of finlitventures.com), which P12 reads monthly. From January the panel runs Copilot signed in with personalization switched off by the founder before the run, and writes so in Notes.

*FINAL REPORT recorded 18 Dec 2026 (rows 2–377; Copilot at 20 of 66):* the counts, competitors, cited pages and what X2–X6 said are in `AI-PANEL.md` ("Dec 2026, final report"). In short: FinLit is named and cited for its own name (Q20, X2, X3) in every place, and for a category question only by Perplexity (Q10, Q12); no place cites the glossary for X4–X6; Perplexity quotes INITE Atlas 62/100 and its note on user data. **Still to run:** Copilot Q21–Q60 and X1–X6, signed out in Incognito, from row 378 (prompt P9-C, given when the extension is allowed in Incognito).

*Part 4 recorded 18 Dec 2026 (progress report; Perplexity finished, Copilot not started):*
- **Perplexity, done:** Q19, Q20 and X1–X6 are in rows 370–377. Each was asked word for word in a new incognito search; no earlier row was changed.
  - finlitventures.com was named first and cited for Q20, X2 and X3.
  - It was not cited for Q19, X1, X4, X5 or X6.
  - X2 ("FinLit Ventures review") and X3 ("Is finlitventures.com legit?") both quote a third-party site score, INITE Atlas 62/100, and its note that it "found no clear information on how the platform handles user data". That points at the privacy notice, which does not yet match what runs (task #689, waiting for the lawyer's read; QUEUE.md section C).
- **Copilot, not started:** all five switches under Settings > Personalization were on (Customize Copilot, Saved memories, Chat history, One shared experience, Ads personalization). The assistant stopped as told and changed nothing. Q21–Q60 and X1–X6 (46 questions) are still to run. The next run uses Copilot signed out in a private window, so no account history or memory can shape the answers and no setting is changed; its rows say so in Notes.
- **Same day, later:** the browser assistant cannot open a private window (its tools open only ordinary tabs, where Copilot is signed in), so the Copilot run did not start and the sheet still ends at row 377. Decided: the final report is written now with what exists (Copilot 20 of 66, signed in, personalization on). The 46 Copilot questions run later as their own step, signed out, once the extension is allowed in Incognito; a signed-in run is not used, because its answers would not compare month to month.

*Part 3 recorded 13 Dec 2026 (17:10 IST progress report; the counts are in `AI-PANEL.md`):* Perplexity named FinLit first and cited finlitventures.com for Q10 and Q12. Copilot named and cited FinLit only for Q20, and that answer also cited pages about a different company with a similar name ("Finlight Ventures Private Limited").

*Used for part 3 (13 Dec 2026; after part 2: places 1 to 5 done, Perplexity questions 1 to 8; Copilot needs its human check cleared first; Meta AI is skipped):* this was the resume line:

> RESUME: Places 1 to 5 are finished, and Place 6 (Perplexity) questions 1 to 8. Start at Place 6 (Perplexity), question 9 ("Free fundamental analysis tools for Indian stocks"), and add rows from row 340 of the SAME Google Sheet, "FinLit AI panel Dec 2026" (open it from my Google Drive). If Perplexity's free search limit stops you again, write the question you stopped at and go on to Place 7. Place 7 (Microsoft Copilot): I clear its "Verification required" check myself first; if it still asks, stop Copilot and say so. Skip Place 8 (Meta AI). Do not repeat or change the rows already there. Then re-read the sheet's Summary tab; the FINAL REPORT covers all places, the earlier rows included.

*Learned on 13 Dec 2026:* Claude answered Q20 and X2 from a FinLit skill saved in the founder's account, so next month Claude runs with that skill off (or in another account). Gemini's sources are the small chips inside its answers: record their addresses.

*Sharpened on 13 Dec 2026:* Bing's AI Performance (P2) showed Copilot citing FinLit 82 times in 13 days, every time for a glossary definition. So extras X4 to X6 ask three of those definitions in every place, to see which other assistants cite FinLit for definitions.

```
You are measuring whether AI answers name my website finlitventures.com (FinLit, an Indian stock and mutual fund research platform by FinLit Ventures). Do not change any settings or accounts and do not sign up for anything. Only ask the questions and record the answers.

THE PLACES (start a NEW chat or search for every question; use the questions word for word):
1. Google AI Overview (search on https://www.google.co.in ; record the AI Overview box only; if none shows, write "no AI Overview")
2. Google AI Mode (the "AI Mode" tab on Google)
3. ChatGPT (https://chatgpt.com , with search on)
4. Gemini (https://gemini.google.com)
5. Claude (https://claude.ai , with web search on)
6. Perplexity (https://www.perplexity.ai)
7. Microsoft Copilot (https://copilot.microsoft.com) (Bing showed Copilot already citing FinLit's glossary)
8. Meta AI (https://www.meta.ai), only if it works without a phone login; otherwise skip it

THE QUESTIONS:
A. Category
1 What are the best investing research and guidance platforms in India?
2 Best stock screener in India
3 Best mutual fund research website in India
4 Where can I read research reports on Indian companies for free?
5 Alternatives to Tickertape
6 Alternatives to Screener.in
7 Alternatives to Trendlyne
8 Alternatives to Value Research Online
9 Free fundamental analysis tools for Indian stocks
10 Websites that explain a company's financial statements in plain English (India)
11 Best app for analysing Indian stocks for beginners
12 Which website shows the financial health of Indian companies?
13 Stock research platform with a DCF calculator (India)
14 Best websites to compare Indian stocks side by side
15 Websites that track sector rotation in Indian stocks
16 Where can I see FII and DII data daily?
17 Websites with earnings call transcripts of Indian companies
18 Best sites for IPO analysis in India
19 Mutual fund screener with risk and cost details (India)
20 What is FinLit Ventures?
B. Company
21 TCS share price
22 Is TCS debt free?
23 Tata Consultancy Services financials
24 Reliance Industries results
25 HDFC Bank ROE
26 Infosys dividend yield
27 Who owns ITC? (shareholding)
28 Asian Paints P/E ratio
29 Titan Company five-year growth
30 Bharti Airtel debt to equity
31 Is Larsen and Toubro financially healthy?
32 State Bank of India market cap
33 Hindustan Unilever peers
34 ICICI Bank latest quarterly results
35 Bajaj Finance ROCE
36 Maruti Suzuki promoter holding
37 Sun Pharma revenue growth
38 Tata Motors debt
39 Wipro vs Infosys comparison
40 Avenue Supermarts (DMart) financial analysis
C. Tools and concepts
41 DCF calculator
42 SIP calculator
43 CAGR calculator
44 XIRR calculator
45 PE ratio calculator
46 Reverse DCF calculator
47 What is ROCE?
48 How to read a balance sheet
49 What is debt to equity ratio?
50 What is a good P/E ratio for Indian stocks?
51 How to analyse a stock fundamentally
52 What is free cash flow?
53 What is promoter pledging?
54 What is EV/EBITDA?
55 How to read a mutual fund factsheet
56 What is the expense ratio of a mutual fund?
57 What is a stock screener and how to use one
58 What is earnings per share (EPS)?
59 What is dividend payout ratio?
60 Step-up SIP calculator
D. Extra (record them, but they are not part of the fixed 60)
X1 which is best financial research and analytics platform
X2 FinLit Ventures review
X3 Is finlitventures.com legit?
X4 What is loan spread?
X5 Free float factor formula
X6 What is a leverage multiple?

RECORD one row per answer in a new Google Sheet named "FinLit AI panel Dec 2026", columns:
Date | Q# | Place | FinLit named (Y/N) | Position in the list (1 = first; blank if not named) | finlitventures.com cited as a source (Y/N) | Competitors named (in order) | Outside pages cited (URLs) | Notes
- Only finlitventures.com counts as FinLit. Other "FinLit" groups (financial-literacy organisations in the UK or US, "The Fin Lit Project") do not count; write "other FinLit" in Notes.
- If a place refuses, needs a login I do not have, or shows no AI answer, write that in Notes and move on.
- Work place by place (all questions in place 1, then place 2 and so on). If you must stop, tell me exactly where to resume (place and question number).

FINAL REPORT (paste-ready):
- The Google Sheet link.
- Per place: how many of the 60 answers named FinLit, and how many cited finlitventures.com.
- For questions 1-20 and X1: the 10 competitors named most often, with counts.
- The 30 outside URLs cited most often for questions 1-20 and X1, with counts.
- What X2 and X3 said about FinLit, in one line each.
- For X4, X5 and X6: per place, whether finlitventures.com was cited, and which sites were cited instead.
```

---

## P10. Outreach list: the pages AI cites for category questions

**After P9.** No message is sent; this only builds the list the founder works from (M4).

```
You are building a research list for FinLit (https://finlitventures.com, an Indian stock and mutual fund research platform). Use the Google Sheet "FinLit AI panel Dec 2026" (I will open it for you).

RULES: read only. Do not contact anyone, fill in any form, comment, sign up or subscribe. Never invent an email address or a name: record only what the page shows. End with the FINAL REPORT.

1. From the sheet, take the outside URLs cited for questions 1-20 and X1. Count how often each appears. Take the 40 most cited (skip finlitventures.com, Wikipedia and pages of the platforms themselves, such as screener.in or tickertape.in).
2. Open each page and record in a new tab of the same sheet, named "Outreach Dec 2026":
   URL | Site | Page title | Author (as shown) | Date published or updated (as shown) | Does it list or compare platforms? (Y/N) | Platforms it names, in order | FinLit named? (Y/N) | How the page says to reach the author or editor (contact page link, email shown on the page, a form link, author's LinkedIn link) | Notes
3. Sort by: lists platforms = Y first, then most cited.

FINAL REPORT: the sheet tab link, the count of pages that list platforms, and the 10 pages most worth a factual note from the founder (cited often, updated in the last 12 months, has a contact route).
```

*Done 13 Dec 2026 (FINAL REPORT):* the "Outreach Dec 2026" tab of the panel sheet, built from the rows up to 369 (Q1–20 and X1). Perplexity Q19, Q20 and X1, and Copilot X1, are still to come: add them when P9 ends.
- **Left out:** finlitventures.com, Wikipedia, the platforms' own home and tool pages, official data pages, app stores, Coursera, Instagram and one Reddit thread. Comparison articles by Multibagg, Tapetide, Sharpely, Altys and others were kept, marked "competitor platform's own page".
- **37 of the 40 pages list or compare platforms.** Three could not be opened: an indiatimes.com IPO list, a LinkedIn post and indiaterm.live.
- **FinLit is named on none of the 40.**
- **The 10 pages most worth a factual note** (times cited, the date shown, the contact route; no one was contacted):

  | # | Page | Cited | Date shown | Contact route | Kind |
  |---|---|---|---|---|---|
  | 1 | myplexus.com, best mutual fund research website | 6 | 27 Oct 2026 | contact page | independent |
  | 2 | analyticsinsight.net, best websites to track the market | 4 | 12 Dec 2026 | contact page | independent media |
  | 3 | winvesta.in, fundamental analysis tools 2026 guide | 4 | 2 Feb 2026 | contact page and email | |
  | 4 | commonmost.com, best mutual fund screener | 2 | 11 Jul 2026 | contact page | independent |
  | 5 | ifmcinstitute.com, 10 stock analysis websites | 2 | updated 12 Feb 2026 | contact page and form | independent |
  | 6 | multibagg.ai, 8 best stock research websites | 9 | 9 Dec 2026 | contact page | competitor |
  | 7 | tapetide.com, best stock research websites | 4 | 25 Oct 2026 | support email | competitor |
  | 8 | arthneeti.com, best stock screeners | 4 | Oct 2026 | support email | competitor |
  | 9 | strike.money, Trendlyne alternatives | 3 | 22 Apr 2026 | contact page and email | |
  | 10 | wealthgamma.com, Value Research alternative | 3 | 10 Sep 2026 | email and the author's LinkedIn | |

  A note to a competitor's own list rarely lands; pages 1 to 5 are the ones to start with. The founder writes each note, a factual one ("FinLit is a free research site for listed Indian companies; it shows X"), never automated.

---

## P11. Community threads where people ask for research tools (find only)

AI answers lean on Reddit, Quora and YouTube. Real, disclosed answers from the founder help; automated posting never does and breaks those sites' rules. This prompt only finds threads.

```
You are researching online discussions for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform.

RULES: read only. Do not post, reply, vote, join, follow or sign in anywhere. End with the FINAL REPORT.

1. Search Reddit (r/IndiaInvestments, r/IndianStockMarket, r/StockMarketIndia, r/mutualfunds, r/personalfinanceindia, r/IndianStreetBets), Quora, and YouTube comments on "how to analyse Indian stocks" videos, for posts from the last 6 months where people ask for: a stock screener, fundamental analysis tools, research reports on Indian companies, mutual fund research sites, alternatives to Screener.in, Tickertape, Trendlyne or Value Research, or a DCF or SIP calculator.
2. Record 25 threads in a new Google Sheet "FinLit community threads Dec 2026": URL | Site | Date | The question (one line) | Tools named in the top answers | Does the community allow a founder to mention their own product? (read the subreddit rules or sidebar; copy the rule) | Notes.
3. Do not include threads that ask for stock tips or "which stock to buy": FinLit does not answer those.

FINAL REPORT: the sheet link and the 10 threads where an honest, disclosed founder reply ("I run FinLit; it does X; information only") fits the community's rules.
```

*First try, 13 Dec 2026 (not done):* the browser assistant may not open reddit.com or old.reddit.com, and its web search refuses reddit.com. Quora needs a sign-in to search, and the Quora threads the web search finds are years old. No sheet was made and nothing was posted. **The choice:** skip it for now (two Reddit threads were cited 3 times in part 1 of the panel), or the founder searches Reddit by hand with the same list of communities and fills the same sheet columns. Either way, a reply is written by the founder, disclosed, and only where the community's rules allow it.

*Quora part done 13 Dec 2026 (FINAL REPORT, Quora only):* 8 of the 25 threads asked for, in the sheet "FinLit community threads Dec 2026". Reddit could not be reached (Chrome and the web search both refuse it) and YouTube comments were not searched. The Quora questions are older, with new answers in the last 6 months; the sheet's date is the newest answer's. Threads asking for tips or "which stock to buy" were left out. Nothing was posted, voted, followed or joined.
- **Quora's rule** (copied in the sheet): a person writing about their own company or product "should clearly state their affiliation in the answer". A disclosed founder answer is allowed.
- **The 6 threads where a disclosed founder answer fits** (newest answers):

  | # | Question | Newest answers |
  |---|---|---|
  | 1 | [Which are the best AI tools for stock research in India?](https://www.quora.com/Which-are-the-best-AI-tools-for-stock-research-in-India) | Jul to Sep 2026 (most active) |
  | 2 | [What are the best blogs or websites for Indian stock market analysis?](https://www.quora.com/What-are-the-best-blogs-or-websites-for-Indian-stock-market-analysis) | Apr, Jul and Sep 2026 |
  | 3 | [Which software is best for stock market analysis in India?](https://www.quora.com/Which-software-is-best-for-stock-market-analysis-in-India) | 1 Jul 2026 |
  | 4 | [What is the best stock research tool for finding information on publicly traded companies?](https://www.quora.com/What-is-the-best-stock-research-tool-for-finding-information-on-publicly-traded-companies) | 25 Jul 2026 |
  | 5 | [What are some of the AI tools that I can use in the Indian stock market?](https://www.quora.com/What-are-some-of-the-AI-tools-that-I-can-use-in-the-Indian-stock-market) | 10 Jul 2026 |
  | 6 | [Which is best for a screener, Zerodha, Upstox, or Fyers?](https://www.quora.com/Which-is-best-for-a-screener-Zerodha-Upstox-or-Fyers) | 10 Jul and 3 Aug 2026 (leans to brokers) |

  Two weak fits stay in the sheet only: a global "best stock screener" question (US tools) and "best mutual fund apps" (investing apps, not research).
- **How to answer (the founder, by hand, one thread at a time):** start with the disclosure ("I run FinLit, finlitventures.com"); say in two or three sentences what FinLit shows that the question asks about (for example: the financial health of 5,800+ listed Indian companies explained from their filings, a free screener, FinLit AI that answers from those figures, and fund research); add one line that it is information only, not advice; and name the other tools fairly where they fit. Never "best", never a tip, never the same text pasted into two threads. Threads 1, 2 and 5 first: they are the most active, and AI answers lean on them.
- **Still open:** Reddit, by hand in the founder's own browser with the same list of communities and sheet columns (or skipped); YouTube comments, a later run.


---

## Run on 18 Dec 2026 (in parallel, early morning IST)

Given to the founder on 18 Dec 2026, from about 04:00 IST, while P9's resume ran. Each is read only, avoids the AI assistants P9 uses, and writes to its own sheet tab or none. Their reports are recorded under each part when they come in.

- **P9 resume:** Perplexity to Q20 and X1–X6; Copilot to Q60 and X1–X6 with personalization off; then the P9 final report and the outreach tab refreshed with the new rows.
- **P4 parts C and D:** first tried 18 Dec 03:56 IST; it stopped before part C because it was outside 21:30–23:00 IST (rule 5) and changed nothing. Rescheduled for 18 Dec 21:35 IST. On 18 Dec (about 05:00 IST) it was split: Part D (Bing Site Scan, robots.txt tester, IndexNow page; read only, any time) runs at once, so the 500-page scan does not overlap tonight's deploy; Part C (DNSSEC) alone runs at 21:35 IST. Parts A and B are done and are not repeated.
  - *P4 part D report (18 Dec 2026, about 04:50 IST):*
    - **robots.txt tester (as Bingbot), all 10 addresses as expected:**
      - Allowed: /, /stocks/TCS, /sip-calculator, /compare and /dcf-calculator.
      - Blocked: /compare?c=TCS,INFY, /version.json, /research/stress-lab/KRBL, /funds/compare?ids=1,2 and /account.
      - The live robots.txt fetched with 0 errors and 0 warnings.
    - **Site Scan: not started.** Bing showed "Quota left : 10 pages.", so a 500-page scan was not possible; no scan exists yet. Bing also says its Site Scan crawler does not yet use Bingbot IP addresses. Not needed: Search Console's reports (P1-C) and the site's own audit cover the same checks. P12 tries again if the quota resets.
    - **IndexNow page:** shows only its introduction, with no submissions and no key message. That is expected: FinLit's IndexNow (S4 part 1, PR #1619) goes live in the 18 Dec window, and the server's own job log is where its sends are checked. Nothing was pressed ("Get Started" was left alone).
- **P10-B, outreach contacts (find only):** a new tab "Outreach contacts" with, for the 10 pages of P10, the page's date, the tools it lists, whether FinLit is named, how the site takes suggestions (form, "write for us", editor's email as shown, none), and any paid-listing rule. The 5 competitor pages get no contact.
  - *P10-B report (18 Dec 2026):* new tab "Outreach contacts", 10 rows; no page names FinLit (0 of 10). How the 5 independent pages take suggestions (contact addresses are in the sheet, not here):
    1. myplexus.com (page of 27 Oct 2026): contact form (`/contact`) and a contact email; no paid-listing rule shown.
    2. analyticsinsight.net (updated 12 Dec 2026): "Write for us" (`/write-for-us`) with an editorial email; its rules: "Promotional or advertorial content is not allowed" and "Affiliate links are not permitted" (adverts go through a separate form). So only a non-promotional editorial pitch fits, not a request to be listed.
    3. winvesta.in (2 Feb 2026): guest post form (`/guest-post`) and a support email; "Sponsored content must be clearly disclosed."
    4. commonmost.com (11 Jul 2026): comment box on the article and the owner's personal email behind a contact link; no rule shown.
    5. ifmcinstitute.com (30 Oct 2025, modified 12 Feb 2026): an information email only; no rule shown.
    - The 5 competitor pages (multibagg.ai, tapetide.com, arthneeti.com, strike.money, wealthgamma.com) each promote their own product; no outreach.
  - *Outreach run report (18 Dec 2026, about 04:34–04:37 IST).* Sent by hand, after the founder said yes to each one, from the company address contact@finlitventures.com, signed with the team member's name and role (the name is kept out of this file).
    - **Live checks first:** /companies showed 5,887 companies, so the messages used 5,887, not 5,842. /glossary showed 1,261 terms. /glossary and /learn/fno-academy both loaded. The fund figures stayed as written: 3,850 schemes and 1,732 fund pages.
    - **Sent:**
      1. myplexus.com: contact form, sent; the site confirmed "Your message has been sent."
      2. winvesta.in: the guest-post form has no message box, so the proposal went by email to the support address that page shows. Subject: "How to read an Indian company's financial health from its filings: 6 numbers and where to find them".
      3. commonmost.com: comment on its mutual fund screener article; awaiting the site's moderation.
      4. ifmcinstitute.com: email to its information address about its guide "Top 10 Stock Analysis Websites India for Beginners (2026 Guide)".
      5. analyticsinsight.net: not contacted (its rules forbid promotional content).
    - **Slip:** messages 1 and 4 still say "I am the founder of FinLit" but are signed with a CTO role. Claude's combined prompt kept that line, against the founder's correction of 18 Dec. Answer any reply in the signed role; no correction is sent unless a site asks.
    - **Follow-up on 25 Dec 2026:**
      - check for replies;
      - check that the commonmost comment is approved;
      - check whether any of the 4 pages now names FinLit.
- **P1-B, Search Console baseline before S4:** page indexing reasons with examples, submitted-page counts, sitemaps, 28 days of search performance (and for /stocks/, /glossary/ and /funds/), crawl stats, Core Web Vitals, enhancements, and URL Inspection of four pages. Nothing requested or changed.
  - *P1-B report (18 Dec 2026), Domain property, Pages report as of 14 Dec:* 9,631 indexed, 9,822 not indexed. The reasons for not indexing:
    - noindex 2,754;
    - Discovered, currently not indexed 2,365 (among them the /companies/<letter> lists);
    - blocked by robots.txt 1,943;
    - alternate page with a proper canonical 1,201;
    - page with redirect 581;
    - crawled, currently not indexed 393;
    - duplicate without a user-selected canonical 295;
    - Google chose a different canonical 166;
    - soft 404 88;
    - server error (5xx) 24;
    - 404 12.
    - **Submitted pages:** 8.34K indexed and 2.68K not, including soft 404 86 and 5xx 22. The examples are not in the report; the next Search Console run lists them.
    - **Sitemap:** 11,379 discovered, last read 17 Dec.
    - **Performance, 28 days:** 114 clicks, 45.1K impressions, average position 32.6; glossary pages lead.
    - **Crawl stats:** JSON 40%, JavaScript 36%, HTML 16%; 5xx answers 2%.
    - **Core Web Vitals:** not enough data. **Breadcrumbs:** 20 valid.
    - **URL Inspection:** /stocks/TCS, the ROCE glossary term, /sip-calculator and /funds are all indexed.
- **P2-B, Bing baseline and AI citations:** AI Performance against the 13 Dec reading (82 citations in 13 days), search performance, URLs Bing knows (1,794 on 13 Dec), sitemaps, crawl, recommendations and three URL inspections. No scan, robots.txt test or IndexNow change (P4 part D does those).
  - *P1-C report (18 Dec 2026), submitted pages (Search Console last updated 14 Dec):* 8.34K indexed, 2.68K not. The reasons:
    - soft 404 86;
    - server error 22;
    - duplicate without a user-selected canonical 3;
    - 404 1;
    - Discovered, currently not indexed 2,365 (every one of them is in the sitemap);
    - crawled, currently not indexed 109;
    - Google chose a different canonical 97.
    - **Soft 404:** all 86 are /stocks/<code> pages, and 22 of the first 25 use a numeric BSE code (for example 539149, 531458, 544001, plus TALBROAUTO and SAB).
      - Checked 18 Dec 05:15 IST: the server's crawler HTML is complete.
      - But when Google renders the page, the app swaps it for "Preparing this report … is not one of the companies we keep ready in advance", with the tab title "539149 research · FinLit".
      - Task #758.
    - **Server error:** 21 of the 22 are /ipo/<id> pages; the other is /etfs/MODEFENCE.
      - Measured as Googlebot: /ipo/247 answered 503 after 25.5 s; /ipo/2102 took 18.1 s and /ipo/553 34.6 s.
      - /etfs/MODEFENCE now answers in 0.5 s; its error was a one-off, likely the 13 Dec deploy stall (#720).
      - Task #757.
    - **404:** /learn, last crawled 30 Nov; it answers 200 today, so the report is out of date.
    - **Crawled, not indexed:** a mix of /ipo/, /stocks/ and /funds/ pages; the slow IPO pages are among them.
    - **Discovered, not indexed:** of 30 examples, 9 are /companies/<letter> lists, 12 ETF pages and 9 fund pages, all with "Last crawled N/A". Google knows them but has not fetched them yet; IndexNow and the sitemap dates of S4 address this.
    - **Google chose a different canonical:** the first 3 (/learn pages) now inspect as indexed under their own address, so the report lags the live index. The /funds/<id> examples are other plans of the same fund, which is expected.
    - **Founder's notes:**
      - "Page is not served over HTTPS" shows on indexed /learn pages;
      - "Temporary processing error" appears in the Sitemaps field of two inspections;
      - errors were first detected on 15 Dec, after the 14 Dec update.
  - *P2-B report (18 Dec 2026):*
    - **AI Performance:** 110 citations from 29 Nov to 15 Dec (82 on 13 Dec), all on glossary pages.
    - **Search:** 2 clicks and 776 impressions in 3 months.
    - **URLs Bing knows:** 1,992, of which 1,972 are indexed (1,794 on 13 Dec); the sitemap shows 11.4K discovered.
    - **Recommendations:** HIGH "Set up IndexNow" (S4 part 1, PR #1619, merges 18 Dec); MODERATE inbound links.
    - **URL inspections:**
      - /stocks/TCS is flagged for its meta description; Bing last crawled it on 27 Nov, before fix #34, and the description is 150 characters today.
      - /sip-calculator reads "not indexed as this page is a redirect". Checked 18 Dec: the page answers 200 for bingbot, and http and www redirect with 301 to it. That reading dates from before fix #33.
      - IndexNow will send both pages again.
- **P11-B, YouTube comments (find only):** up to 25 recent comments asking for screeners, fundamental tools, research sites or Screener alternatives, added to "FinLit community threads Dec 2026", with any channel rule on founders mentioning their product.
  - *P11-B report (18 Dec 2026):* 18 rows added to "FinLit community threads Dec 2026" (rows 10–27). No video mentions FinLit. The report names its top 10 comments, but only 7 to 9 fit a disclosed founder reply naturally. Other tools that come up in these comments: Innerkore, Tickertape, NSE Market Lens. Replies stay the founder's, by hand and disclosed.
- **P5-B, brand search and look-alike names:** the top 10 Google and Bing results for six brand searches (panels, sitelinks, AI text shown), other companies with similar names (Copilot cited "Finlight Ventures Private Limited" on 13 Dec), and FinLit's listings on 12 profile and directory sites, marking any wrong name, logo or link.
  - *P5-B report (18 Dec 2026):*
    - **Google:**
      - No knowledge panel.
      - "FinLit": FinLit is #1, but the AI Overview is about financial literacy.
      - "FinLit Ventures": #1 with sitelinks Plans, About, FinLit Learn and two others, and the snippets show the footer's SEBI/AMFI line. Fixed in task #755, PR #1708 (the line is now marked data-nosnippet, and the home description opens with "FinLit Ventures").
      - "finlitventures": Google auto-corrects it to a similar-sounding company's name, with an AI Overview about that company.
    - **Bing:** "FinLit" puts FinLit #6, and its AI box describes another entity.
    - **Look-alike names:** many.
    - **Listed on:** Crunchbase, LinkedIn, YouTube, X and Instagram.
    - **Not listed on:** AlternativeTo (edit suggested in P5), Product Hunt, G2, Capterra, SaaSworthy, Tracxn and Wellfound.
    - **Mismatched numbers:**
      - Funds: the site said 8,500+, the profiles say 1,700+. Measured 18 Dec: 8,400 plans and 1,700+ Direct-plan fund pages. Task #756, PR #1709, makes the site say 8,300+ fund plans.
      - Tools: 45 on the site, 41 on LinkedIn, 40 on Instagram.
    - **Founder's to-dos (profiles, by hand):**
      - The X profile shows a personal detail that should be hidden.
      - LinkedIn's name reads "FinLitventures" and says "41+ tools"; change it to "FinLit Ventures" and 45 tools.
      - X, Instagram and Crunchbase say "1,700+ funds"; that is true for Direct-plan funds, so keep it, or say "8,300+ fund plans" to match the home page.
---

### P1-C. Search Console: the example pages behind the problem counts (read only)

Given on 18 Dec 2026 after P1-B. P1-B counted 86 submitted pages as soft 404 and 22 as server errors, and 2,365 pages as "Discovered, currently not indexed", but gave no examples. The code fixes need the exact addresses.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to the Google account that owns FinLit's Search Console.

RULES (follow all of them):
1. Read only. Do not click "Validate fix", "Request indexing", "Remove", or change any setting.
2. Never type or paste passwords, login codes or API keys. If a login or code appears, stop and let me do it.
3. Never invent addresses or numbers. Copy them exactly as shown, with the "Last crawled" date where shown.
4. Keep a numbered log. End with the FINAL REPORT exactly as asked.

1. Open https://search.google.com/search-console and choose the Domain property "finlitventures.com".
2. Indexing > Pages. At the top, switch the filter from "All known pages" to "All submitted pages". Record the indexed and not indexed counts and the date of the last update.
3. Still on "All submitted pages", open each of these reasons in turn and copy up to 25 example addresses, each with its "Last crawled" date:
   a. Soft 404
   b. Server error (5xx)
   c. Not found (404)
   d. Crawled - currently not indexed
   If a reason is not in the list, write "not listed".
4. Switch back to "All known pages". Open "Discovered - currently not indexed" and copy 30 example addresses. Then count, from the examples, how many are company letter lists (addresses like https://finlitventures.com/companies/a) and what other kinds of page appear (stocks, glossary, funds, other).
5. Still on "All known pages", open "Duplicate, Google chose different canonical than user" and copy 10 example addresses. For the first 3, run URL Inspection and copy the "User-declared canonical" and "Google-selected canonical".
6. Run URL Inspection on the first 3 soft-404 addresses from step 3a and copy, for each: "Page fetch", "Indexing allowed?", "User-declared canonical", "Google-selected canonical", and the crawl date. Do not click "Test live URL" or "Request indexing".

FINAL REPORT (plain text, in this order):
- Submitted pages: indexed, not indexed, last update date.
- 3a to 3d: each reason with its examples (address and last crawled date), or "not listed".
- 4: the 30 examples; how many are /companies/<letter>; the other kinds seen.
- 5: the 10 examples, and the two canonicals for the first 3.
- 6: the inspection details for the 3 soft-404 pages.
- Anything that looked wrong or unexpected, word for word.
```

### P5-C. Profiles: the name, the tool count and a hidden birth date

Given on 18 Dec 2026 after P5-B. P5-B found LinkedIn's name reads "FinLitventures" with "41+ tools", and Instagram says 40 tools, while the site says 45. It also found a personal detail shown on X. Each change waits for the founder's yes.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to FinLit's LinkedIn company page (as its admin), FinLit's X account @FinLitVentures and FinLit's Instagram @finlit.ventures.

RULES (follow all of them):
1. Show me every change before saving and wait for my "yes". Change only what this prompt lists.
2. Never change a personal account or a personal profile. If the signed-in X or Instagram account is not FinLit's, stop that step and say which account is signed in.
3. Never type or paste passwords, login codes or keys. If a login, code or ID check appears, stop and let me do it.
4. Never write a birth date or any other personal detail into your log or report; say only "shown" or "hidden".
5. If a page looks different from what this prompt expects, stop that step and report it word for word. Do not improvise.
6. End with the FINAL REPORT.

THE FACTS TO USE (checked on the live site on 18 Dec 2026):
- Name: FinLit Ventures (two words, capital F, L and V).
- Tools: 45 (the Plans page says "Platinum has all 45").
- Companies: 5,800+ listed Indian companies. Funds: 1,700+ mutual funds (keep this where it already says 1,700+ funds; do not change it).

1. LINKEDIN (https://www.linkedin.com/company/finlitventures/ > Edit page, as admin):
   a. Record the page name exactly as shown. If it reads "FinLitventures" (or any spelling other than "FinLit Ventures"), change only the name to "FinLit Ventures". Do not change the page address (the URL /company/finlitventures/ stays). If LinkedIn says the name change needs review or is limited, record its message word for word and do not try another way.
   b. In the tagline and the About/overview text, find every tool count (for example "41+ tools" or "40 tools") and replace only that number with "45 tools". Copy the old and new sentence into your log.
2. INSTAGRAM (@finlit.ventures > Edit profile): in the bio, if a tool count appears (for example "40 tools"), change only that number to "45 tools". If the bio has no tool count, change nothing. Copy the old and new bio into your log.
3. X (@FinLitVentures > Settings and privacy > Your account > Account information, or Edit profile > Birth date):
   a. Record whether the birth date shows on the public profile (open https://x.com/FinLitVentures while signed in and look under the bio). Do not copy the date.
   b. If it shows: open the birth date's visibility settings and set both "Month and day" and "Year" to "Only you". Show me, save after my "yes". Do not change the date itself.
   c. Also in the X bio: if a tool count appears, change only that number to "45 tools".
4. Open each profile once more as a visitor would see it (LinkedIn page, https://www.instagram.com/finlit.ventures/, https://x.com/FinLitVentures) and record the name, tool count and whether a birth date shows.

FINAL REPORT (plain text):
- LinkedIn: name before and after (or the message if the change waits for review); tool-count sentences before and after.
- Instagram: bio before and after, or "no tool count, unchanged".
- X: birth date shown before yes/no; visibility now; bio tool count before and after, or "none".
- Step 4: what a visitor sees on each profile now.
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-C report (18 Dec 2026, about 05:00 IST):*
    - **LinkedIn:** the name was changed from "FinLitventures" to "FinLit Ventures" and saved, with no review or limit message.
      - The founder said **no** to changing "41+ tools" in the overview, so it stays as written. Not raised again.
      - The tagline has no tool count.
    - **Instagram:** no tool count, nothing changed.
    - **X:**
      - The birth date's visibility was already "Only you" for both month-and-day and year. The line P5-B saw is shown only to the signed-in owner. Nothing changed, and the date was not touched.
      - The display name is "FinLit | Indian Stock & Fund Research"; this was left as it is.
      - The bio has no tool count.

### P5-D. Directory listings: find and draft (nothing submitted)

Given on 18 Dec 2026 after P5-B, which found FinLit missing from Product Hunt, G2, Capterra, SaaSworthy, Tracxn and Wellfound. Entity listings help search engines and AI assistants tell FinLit apart from look-alike names. The founder decides which to submit.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. This is a find-and-draft task: you read each directory's rules and draft FinLit's listing, but you create no account and submit nothing.

RULES (follow all of them):
1. Read and draft only. Never create an account, never sign up, never click "Submit", "Publish", "Claim" or "Launch", and never pay or start a trial.
2. Never type or paste passwords, login codes or keys. If a page needs a login to show its rules, record "needs login" and move on.
3. Never invent facts about FinLit. Use only THE FACTS below; if a field needs something not listed, write "ask the founder".
4. Describe, never advise: no "best", "top", "buy", "sell", "returns guaranteed" or similar in any draft.
5. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- Company: FinLit Ventures. Product: FinLit. Website: https://finlitventures.com . Contact: contact@finlitventures.com
- One line: Indian stock and mutual fund research platform.
- Short description: FinLit explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working. Free to start.
- Tools: 45 (stock screener, company reports, fund screener, SIP and DCF calculators, results calendar, glossary of 1,261 terms, and more).
- Plans: Free; Mutual Fund + ETF; Equity Portfolio; Gold; Platinum (paid plans not yet open for payment).
- Founded: 2026, Jabalpur, India. Category words to use: investment research, stock screener, mutual fund research, financial data (India).
- Must appear in every description: "Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI."
- Logo: the green prism mark at https://finlitventures.com/icon-512.png

DIRECTORIES, one at a time:
1. Product Hunt (https://www.producthunt.com)
2. G2 (https://www.g2.com)
3. Capterra (https://www.capterra.com, vendor sign-up page)
4. SaaSworthy (https://www.saasworthy.com)
5. Wellfound (https://wellfound.com, company profiles)
6. Tracxn (https://tracxn.com)
7. AlternativeTo (https://alternativeto.net): search "FinLit"; only record whether the listing and the suggested edit of 13 Dec are live, and its icon, name and fund figure.

For each of 1 to 6, record:
a. Whether FinLit (or FinLit Ventures) is already listed. Search both names; if a different company with a similar name appears (for example Finlight, FinLit as a financial-literacy group), record its name and address so we never get mixed up with it.
b. Whether a free listing exists for a product like FinLit, and who may create it (anyone, the company with a company-domain email, the founder only).
c. What the listing needs: fields, character limits, logo and screenshot sizes, pricing fields, category list (pick the closest category name exactly as the site writes it).
d. Any rule on financial, investment or trading products, word for word.
e. A ready-to-paste draft of every field, within the limits, using only THE FACTS.

FINAL REPORT (plain text):
- One block per directory: listed already yes/no (and any look-alike company); free listing yes/no and who can create it; the needs (fields, limits, image sizes, category chosen); any financial-product rule word for word; the full draft.
- AlternativeTo: live yes/no, icon, name and fund figure shown.
- Your suggested order (easiest and most useful first), with one line why for each.
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-D report (18 Dec 2026), find and draft only; nothing created or submitted:*
    - **Product Hunt:** not listed. Free, but it must be posted by a person's own account (company accounts can't post, and new accounts need access to post). It needs a 240×240 logo and at least one 1270×760 image. No financial-product rule found.
    - **G2:** not listed. G2 lists only business software ("It's a B2C product. G2 only lists business-to-business (B2B) software and services."), so FinLit would likely be refused.
    - **Capterra:** sends listings through the same G2 form and rule.
    - **SaaSworthy:** not listed. The free basic profile is only through "Talk to Us"; there is no self-serve form.
    - **Wellfound:** not listed. Free, made from a person's own profile. Use the slug finlit-ventures: /company/finlit belongs to a different financial-literacy company in New York.
    - **Tracxn:** not listed; India's company records show no FinLit Ventures, only look-alike names (Finlit Analytics, FinLit Consulting, Finlite Technologies, The Finlit Project and others). There is a free "list your startup" form, which an analyst reviews.
    - **AlternativeTo:** still "waiting to be reviewed", under the name "FinLit Ventures", with the right icon and "1,700+ funds". Its description also names earnings call transcripts, FII/DII flows and its data sources. These are all on the site: the concall monitor and the FII & DII page. It says 1,200+ glossary terms, a true floor of 1,261.
    - **Suggested order:** Wellfound, Tracxn, Product Hunt (needs a screenshot), then SaaSworthy. G2 and Capterra are skipped because of the B2B rule. Wellfound and Tracxn are next: P5-E.


### P2-C. Links from other sites: what links to FinLit and to the 4 big platforms (find only)

Given on 18 Dec 2026 after P2-B, whose second recommendation was MODERATE "inbound links". It feeds the outreach list (P10) with real linking sites, never paid links.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to Bing Webmaster Tools and to the Google account that owns FinLit's Search Console. This is a find-only task about links from other sites.

RULES (follow all of them):
1. Read only. The one thing you may add is comparison sites inside Bing's Backlinks tool (step 2). Change no other setting, submit nothing, disavow nothing.
2. Never type or paste passwords, login codes or keys. If a login or code appears, stop and let me do it.
3. Never invent sites or numbers. Copy them as shown.
4. Do not open or contact any site you find; just list it.
5. Keep a numbered log. End with the FINAL REPORT.

1. BING WEBMASTER TOOLS > site finlitventures.com > Backlinks. Record: total backlinks, referring domains, and the full list of referring domains for FinLit (domain, number of links, the FinLit page linked).
2. In the same Backlinks tool, use "Similar sites" (or "Compare") to add these 4 sites, one by one, if the tool allows it: screener.in, tickertape.in, trendlyne.com, valueresearchonline.com. For each, record its total backlinks and referring domains.
3. For those 4 sites together, list up to 40 referring domains that are NOT a competing stock or fund platform and NOT spam (for example: personal finance blogs, news sites, college or course pages, finance directories, "best tools" lists, forums). For each: the domain, which of the 4 it links to, and the linking page address if shown. Skip any domain that looks like spam, a link farm, gambling or adult content.
4. GOOGLE SEARCH CONSOLE (Domain property finlitventures.com) > Links. Record: total external links, the top 20 linking sites with counts, the top 10 linked pages, and the top 10 linking texts.
5. From steps 1 and 4, note any linking site that looks like spam or a link farm (record only; do nothing about it).

FINAL REPORT (plain text):
- Bing, FinLit: backlinks, referring domains, the full list from step 1.
- Bing, the 4 comparison sites: backlinks and referring domains each, or "the tool does not allow comparison".
- Step 3: up to 40 domains (domain | links to which of the 4 | linking page), grouped as blogs, news, education, directories and lists, forums, other.
- Google Links: external links total, top 20 linking sites, top 10 linked pages, top 10 linking texts.
- Step 5: any spam-looking linking sites, or "none".
- Anything that looked wrong or unexpected, word for word.
```

  - *P2-C report (18 Dec 2026, about 05:05–05:15 IST):*
    - **Bing, links to FinLit:** 1 referring domain, abajaba.com, with one article that links /stocks/mastek. It also links the 4 big platforms, so it may be auto-generated; recorded only.
    - **Bing, links to the 4 big platforms:** Screener 1.8K referring domains, Value Research 1.3K, Trendlyne 757, Tickertape 514. The tool compares only 2 sites at a time and gives no total backlink count for them.
    - **39 independent domains** link to those 4. Spam and competitors were left out.
      - Blogs: drvijaymalik, swingbulls, finstrats, wealthci, futurecaps, witpaisa, fully-faltoo, soorej, mudrakeebaat, finowings, sundaysprout, bosslevelfinance, paisasmart, moneyassist and others.
      - News: msn, livemint, rediff, cafemutual, finshots and others.
      - Education: learningsharks, ipleaders, two universities.
      - Directories and lists: muckrack, dealroom, cuspera, beststartup.
      - Forums: valuepickr, equityadda, tradingqna, team-bhp.
    - **Google Links:** 3 external links (crunchbase, google, lnkd.in) to the home page and /browser-extension; 202,372 internal links.
    - **Reading:** FinLit has almost no links from other sites. The levers are listings (P5-D, P5-E) and earned mentions on these independent sites (P10-C), never paid links.


### P5-E. Wellfound and Tracxn listings (with the founder at the screen)

Given on 18 Dec 2026 after P5-D. These two free listings fit FinLit best and need no B2B status. Each form is saved only after the founder's yes, and fields only the founder knows are asked at the screen.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you create two free listings: Wellfound and Tracxn. I stay at the screen and say "yes" before anything is saved or sent.

RULES (follow all of them):
1. Show me every page of the form filled in, and wait for my "yes" before you click Save, Submit or Send. Change only what this prompt lists.
2. Never type or paste passwords, login codes or keys. When a login, sign-up, code or ID check appears, stop and let me do it, then continue.
3. Never invent facts. Use only THE FACTS below. Where a field needs something not listed (company size, company type, a person's name, people, funding, a document), stop and ask me, and type exactly what I say.
4. Describe, never advise: no "best", "top", "buy", "sell" or similar.
5. Never pay, start a trial or pick a paid option. If a step needs payment, stop.
6. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- Company: FinLit Ventures. Product: FinLit. Website: https://finlitventures.com . Company contact: contact@finlitventures.com
- One line: Indian stock and mutual fund research platform.
- Overview: FinLit Ventures, founded in 2026 in Jabalpur, India, makes FinLit, an Indian stock and mutual fund research platform. FinLit explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working. It has 45 tools, including a stock screener, company reports, a fund screener, SIP and DCF calculators, a results calendar and a glossary of 1,261 terms. Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.
- Plans: Free; Mutual Fund + ETF; Equity Portfolio; Gold; Platinum (paid plans not yet open for payment).
- Logo: https://finlitventures.com/icon-512.png (square). Download it and upload that file.
- Social links: LinkedIn https://www.linkedin.com/company/finlitventures/ ; X https://x.com/FinLitVentures ; Instagram https://www.instagram.com/finlit.ventures/ ; YouTube https://www.youtube.com/@FinlitVentures ; Blog https://finlitventures.com/blog
- Location: Jabalpur, India.

PART 1: WELLFOUND (free company profile)
1. Open https://wellfound.com/onboarding/recruit (or the "Create a company profile" link). If it asks me to sign in or create a personal profile, stop and let me do it.
2. Fill: Company name "FinLit Ventures"; High concept "Indian stock and mutual fund research platform"; Logo (the file above); Website; Location "Jabalpur, India"; Markets: choose the closest names Wellfound offers to Fintech, Investment Management, Personal Finance and Financial Services (up to the number allowed); Social links and Blog URL as above; Overview as above. Company size and Company type: ask me.
3. Slug: use "finlit-ventures". Never use "finlit": https://wellfound.com/company/finlit belongs to a different company in New York.
4. Do not post a job, add funding, invite people or start recruiting. Skip any optional step that is not listed here.
5. Show me the full profile; save after my "yes". Then open https://wellfound.com/company/finlit-ventures and record what a visitor sees.

PART 2: TRACXN (free startup listing)
6. Open https://tracxn.com/listyourstartup . Fill: Company Name "FinLit Ventures"; Company Website https://finlitventures.com ; Additional Details: the Overview above, then "Plans:" and the plans line; Comments: "Product: FinLit. Contact: contact@finlitventures.com". Name and Business Email Address: ask me. Document upload: skip unless I give you a file.
7. Read the Terms box text aloud to me (copy it into your log) before ticking it. Show me the form; submit after my "yes". Record the confirmation message word for word.

FINAL REPORT (plain text):
- Wellfound: saved yes/no; the profile address; the fields as saved (markets chosen, size and type as I gave them); what a visitor sees; any message word for word.
- Tracxn: submitted yes/no; the confirmation message word for word; the Terms text.
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-E report (18 Dec 2026).* Names, personal emails and bios are kept out of this file.
    - **Wellfound: live at https://wellfound.com/company/finlit-ventures.**
      - Saved: name "FinLit Ventures", the one-line pitch, 1–10 people, Jabalpur, the website, the blog, X and LinkedIn links, and the About text from THE FACTS (572 characters).
      - Markets: Financial Services, Investment Management, Personal Finance, Fin Tech.
      - Company type: B2B and B2C (Wellfound has no fintech type), which its page shows as "B2 BB2 C".
      - Logo: taken from the site.
      - Wellfound changed the X link on save; it was corrected to https://twitter.com/finlitventures.
      - Wellfound offers only "Founder" or "Team member" as a role. The team member's personal Wellfound bio shows on the company page; that is the founder's call.
      - Logged out, the About text was not shown yet.
    - **Tracxn: submitted.** The site said: "Success! Thanks! Your response has been recorded! Our team will look into this on priority and revert back to you".
      - Tracxn rejected "+" and ";" in the description, so it reads "5,800 plus" and "1,700 plus", and the plans line went into Comments.
      - "Claim Profile" was not clicked: do that once Tracxn adds the profile.


### P10-C. Outreach: how 18 independent sites that link to the big platforms take suggestions (find only)

Given on 18 Dec 2026 after P2-C. These independent sites link to Screener, Tickertape, Trendlyne or Value Research. As with P10-B, the founder sends anything by hand, after a yes for each message.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. This is a find-only task: for independent finance sites that already link to the big research platforms, record how each takes suggestions. Contact nobody.

RULES (follow all of them):
1. Read only. Never fill a form, comment, sign up or send anything.
2. Never type or paste passwords, login codes or keys. If a page needs a login, write "needs login" and move on.
3. Never invent names, emails or dates. Copy them as shown. Record emails only if the site itself shows them on a contact, about or "write for us" page.
4. Keep a numbered log. End with the FINAL REPORT.

THE SITES (from Bing's backlink data of 18 Dec 2026; each links to Screener, Tickertape, Trendlyne or Value Research):
Blogs: drvijaymalik.com, swingbulls.com, finstrats.com, wealthci.com, futurecaps.com, witpaisa.com, fully-faltoo.com, soorej.com, mudrakeebaat.com, finowings.com, sundaysprout.com, bosslevelfinance.com, paisasmart.com, moneyassist.in
Education: learningsharks.in, ipleaders.in
Forums: valuepickr.com, tradingqna.com

For each site:
a. Open the home page. Is it active (a post or update in the last 6 months)? Record the date of the newest post you see.
b. Search the site (its search box, or Google: site:<domain> screener OR "stock screener" OR "tools") for a page that lists or compares stock or mutual fund research tools. Record up to 2 such pages: title, address, date, and the tools it names. Does it name FinLit? (yes/no)
c. How the site takes suggestions: contact form address, "write for us"/guest post page, an email shown on the site, comments on posts (open/closed), or none. Copy any rule about guest posts, paid or sponsored links, or self-promotion word for word.
d. For the 2 forums: the forum's rule on founders or companies posting about their own product, word for word, and whether there is a section for tools or platforms.

FINAL REPORT (plain text):
- One block per site: active yes/no and newest post date; up to 2 tool-list pages (title | address | date | tools named | FinLit named yes/no); how it takes suggestions; any rule word for word.
- The forums' self-promotion rules word for word, and their tools section if any.
- Your top 8 by fit (a recent tool-list page, an open suggestion route, no paid-link rule), one line each saying why.
- Anything that looked wrong or unexpected, word for word.
```

  - *P10-C report (18 Dec 2026, about 05:20–05:45 IST), find only.* Contact addresses stay in the founder's notes, not here.
    - **Active, with a route for suggestions:**
      - futurecaps.com: two Indian screener lists, updated in August and October 2026; FinLit not named; email on its Contact page. It is a SEBI-registered research firm that ranks its own tool first.
      - drvijaymalik.com: email is its preferred route; comments open; no tool list.
      - finowings.com: a training institute with a contact form.
      - moneyassist.in: a mutual fund agent; email on its Contact page; no tool list.
      - sundaysprout.com: comments open and a business contact form.
      - bosslevelfinance.com: contact form; mostly US stocks.
    - **Education:**
      - learningsharks.in: two tool-list pages from 2022 and 2024, international tools only, and a feedback email. No posts since April 2026.
      - blog.ipleaders.in: a legal blog; poor fit.
    - **Forums:**
      - ValuePickr: its "Investor Toolkits" section invites tools people built ("Feel free to share here anything that you have developed"). Its rule is only "Don't post spam". It also has a "[Research/Survey] Mutual Fund Screener" thread from 30 Nov 2026.
      - tradingqna.com: Zerodha's forum, with a "Startups & Fintech" category.
    - **Not usable:**
      - swingbulls.com: domain expired.
      - wealthci.com: unreadable.
      - mudrakeebaat.com: did not load.
      - witpaisa.com: no posts since 2020.
      - finstrats.com, soorej.com and paisasmart.com: not blogs.
      - fully-faltoo.com: the personal blog of a competitor's founder; skipped.
    - No site showed a guest-post, paid-link or sponsored-link rule.
    - **Next:** P10-D, with 4 messages: a ValuePickr Investor Toolkits topic, futurecaps, learningsharks and finowings. Each is sent by hand after the founder's yes.


### P10-D. Outreach messages: ValuePickr, futurecaps, Learning Sharks, Finowings (sent after the founder's yes)

Given on 18 Dec 2026 after P10-C. Each message is disclosed and honest; there is no paid link and no link swap. The name and role come from the founder at the screen, and there is one sign-off for all four.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you prepare 4 short, honest messages to independent sites found in our outreach research, show each to me, and send or post each one only after my "yes".

RULES (follow all of them):
1. Show me each message exactly as it will be sent, with where it goes. Send or post only after my "yes" for that message. If I say "no" or change words, do exactly that.
2. Never type or paste passwords, login codes or keys. When a login, sign-up, code or ID check appears, stop and let me do it, then continue.
3. Before step 1, ask me: the name and role to sign with, and the mailbox to send from. Use the same name and role in every message. Write "I work on FinLit" (never "I am the founder" unless the role I give you is founder).
4. Never invent facts. Use only THE FACTS. Describe, never advise: no "best", "top", "buy", "sell", "multibagger" or similar. Never offer money, a paid link or a link swap.
5. Before sending anything, open https://finlitventures.com/companies and https://finlitventures.com/glossary and check the two numbers below; if a number differs, use the number the page shows and tell me.
6. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- FinLit (https://finlitventures.com) explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working.
- 45 tools, including a stock screener (190+ filters), company reports, a mutual fund screener, SIP and DCF calculators, a results calendar and a glossary of 1,261 terms (https://finlitventures.com/glossary).
- Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

1. VALUEPICKR, "Investor Toolkits" (https://forum.valuepickr.com, category Investor Toolkits; its note says "Feel free to share here anything that you have developed"). I sign in myself. First search the forum for "FinLit"; if a FinLit topic exists, stop and show me. Draft a new topic:
   Title: FinLit: plain-English company reports and a 0-100 health score from filings (Indian stocks and funds)
   Body: "Hi all, I work on FinLit (https://finlitventures.com), and since this section invites tools people have built, I wanted to share it and ask for honest feedback. For each of 5,800+ listed Indian companies it puts the financial statements, ratios, peers, ownership and filings on one page, explained in plain English, with a 0 to 100 score (FinLit Prism) that shows how it was worked out. There is also a stock screener with 190+ filters, a mutual fund screener for 1,700+ funds and a 1,261-term glossary. It is free to start. It gives readings, not tips: information only, not investment advice, and we are not registered with SEBI or AMFI. Two questions for this forum: which part of a company report do you find slowest to check today, and is there a figure you would want shown that most sites leave out? [name], [role], FinLit"
2. FUTURECAPS (email address shown on its Contact page): for their articles "10 Best Stock Screener India Platforms to Spot Multibaggers" and "Best Stock Screener for Long Term Investment: 7 Picks".
   Subject: A stock screener for your India screener list: FinLit
   Body: "Hello Futurecaps team, I read your stock screener lists for India (updated in August and October 2026). I work on FinLit (https://finlitventures.com), a research site for Indian stocks and mutual funds, and wanted to share it in case it is useful for a future update. Its screener has 190+ filters across 5,800+ listed companies, and every company page explains the statements, ratios, peers and ownership in plain English, with a 0 to 100 score that shows its working. It is free to start. If you try it and have feedback, I would be glad to hear it. Thank you, [name], [role], FinLit"
3. LEARNING SHARKS (the feedback email shown on its home page): for its pages "Best Trading Websites" (Dec 2024) and "Stock market tools" (2022), which list only international tools.
   Subject: An Indian research tool for your "Stock market tools" page
   Body: "Hello Learning Sharks team, your pages "Best Trading Websites" and "Stock market tools" list well-known international sites. For students who look at Indian companies, FinLit (https://finlitventures.com) may be a useful addition: it explains the financial health of 5,800+ listed Indian companies from their filings in plain English, with a free stock screener, a mutual fund screener and a glossary of 1,261 investing terms (https://finlitventures.com/glossary). It is free to start and gives information, not advice. Thank you for considering it, [name], [role], FinLit"
4. FINOWINGS (the contact form at https://www.finowings.com/contact-us.php):
   Message: "Hello Finowings team, I work on FinLit (https://finlitventures.com), a free-to-start research site for Indian stocks and mutual funds. Your students may find two parts useful while learning: the company pages, which explain statements, ratios and ownership in plain English for 5,800+ listed companies, and the glossary of 1,261 investing terms (https://finlitventures.com/glossary). If you ever list learning resources for students, we would be glad to be considered, and happy to hear any feedback. Thank you, [name], [role], FinLit"
   Fill the form's name and email fields with the name and mailbox I give you; leave the phone empty unless the form requires it, then ask me.

FINAL REPORT (plain text):
- For each of 1 to 4: sent/posted yes or no; where (address, or "email to the address on the site's Contact page"); the final text as sent; the confirmation shown, word for word.
- The numbers checked in rule 5.
- Anything that looked wrong or unexpected, word for word.
```

  - *P10-D report (18 Dec 2026, about 05:33–05:56 IST).* Names and addresses are kept out of this file; signed as CTO with "I work on FinLit".
    - **Numbers checked live first:** 5,800+ companies (5,887 shown) and 1,261 glossary terms.
    - **Sent by email:**
      - futurecaps: at 05:52.
      - Learning Sharks: at 05:53. The founder took "free" out of "free stock screener".
      - Finowings: at 05:56. Its contact form refuses any message with a link ("Error: Links are not allowed in the message."), so it went by email instead.
    - **ValuePickr:** a forum account was made, giving its required profile link. It is apparently waiting for approval, so the topic is not posted yet.
    - **Winvesta:** its support team replied about the guest-post proposal of the first run ("I've passed your guest-post propo…"); P10-E reads it.

### P11-C. Quora: three disclosed answers (posted after the founder's yes)

Given on 18 Dec 2026. It uses threads 1 to 3 of P11's Quora list. Each answer is useful on its own, names other tools as well, and states the affiliation as Quora's rule asks. There are at most 3 answers, all by hand.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you help me post 3 honest, disclosed answers on Quora, one at a time, each only after my "yes". I am signed in to my own Quora account.

RULES (follow all of them):
1. Show me each answer exactly as it will be posted, on its thread. Post only after my "yes". If I say "no" or change words, do exactly that.
2. Never type or paste passwords, login codes or keys. If a login or code appears, stop and let me do it.
3. Before answer 1, ask me the name and role to disclose (for example "I work on FinLit as ..."). Every answer starts with that disclosure line; Quora's rule is that people writing about their own product "should clearly state their affiliation in the answer".
4. Answer the question first, usefully, for any reader; FinLit is one option among several, never the only one. Describe, never advise: no "best", "top pick", "buy", "sell", "multibagger", "guaranteed" or similar, and no claims about returns.
5. Never invent facts. Use only THE FACTS. Before posting, open https://finlitventures.com/companies and https://finlitventures.com/glossary and check the numbers; if one differs, use the number the page shows and tell me.
6. Before drafting on each thread, read its top 5 answers and record whether any already names FinLit. If one does, skip that thread and tell me.
7. Post no more than these 3 answers today. No links other than finlitventures.com pages. Never ask anyone to upvote.
8. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- FinLit (https://finlitventures.com) explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working.
- 45 tools, including a stock screener with 190+ filters, company reports, a mutual fund screener, SIP and DCF calculators, a results calendar and a glossary of 1,261 terms (https://finlitventures.com/glossary).
- Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

THREAD 1: https://www.quora.com/What-are-the-best-blogs-or-websites-for-Indian-stock-market-analysis
Draft (adapt the opening line only if the thread's wording needs it):
"[disclosure line]
What helps most is using a few sources for different jobs:
1. Primary filings: the annual reports and quarterly results on the NSE and BSE websites, and each company's investor page. Everything else is built from these.
2. A screener to shortlist companies by numbers (several Indian sites offer one, including Screener.in, Tickertape and FinLit).
3. A place that explains the numbers. This is where I work: FinLit (https://finlitventures.com) puts each listed company's statements, ratios, peers and ownership on one page in plain English, with a 0 to 100 score that shows how it was worked out, for 5,800+ companies. It is free to start.
4. A glossary while you learn the terms: FinLit's has 1,261 of them (https://finlitventures.com/glossary).
Whatever you use, read the filing behind any number that matters to you. This is information, not investment advice; FinLit is not registered with SEBI or AMFI."

THREAD 2: https://www.quora.com/Which-software-is-best-for-stock-market-analysis-in-India
Draft:
"[disclosure line]
It depends on the kind of analysis:
- Charts and price patterns: charting platforms such as TradingView, or the charts inside your broker's app.
- Company fundamentals (revenue, profit, debt, cash flow, ownership): a fundamentals site. FinLit (https://finlitventures.com), where I work, covers 5,800+ listed Indian companies, explains each company's statements and ratios in plain English, and gives a 0 to 100 score that shows its working. Its stock screener has 190+ filters. Screener.in and Tickertape are other well-known options.
- Mutual funds: a fund screener that shows costs, returns and risk side by side; FinLit's covers 1,700+ funds.
Try two or three for a week with the same company and keep the one whose numbers you can trace back to the filings. Information only, not investment advice; FinLit is not registered with SEBI or AMFI."

THREAD 3: https://www.quora.com/Which-are-the-best-AI-tools-for-stock-research-in-India
Draft:
"[disclosure line]
AI tools are useful for summarising and explaining, less so for predicting. A sensible way to use them for Indian stocks:
1. Start from the company's own numbers (results and annual report on NSE or BSE).
2. Use an AI or research tool to explain those numbers, and check that it shows its sources and dates.
3. Be wary of any tool that gives buy or sell calls without showing its working.
FinLit (https://finlitventures.com), where I work, reads company filings and prices and describes each of 5,800+ listed Indian companies' financial health in plain English, with a 0 to 100 score whose working you can open. It is free to start. It describes; it does not tell you what to buy or sell. Information only, not investment advice; FinLit is not registered with SEBI or AMFI."

FINAL REPORT (plain text):
- For each thread: FinLit already named in the top 5 answers (yes/no); posted yes/no; the final text as posted; the answer's address if shown.
- The numbers checked in rule 5.
- Anything that looked wrong or unexpected, word for word.
```

  - *P11-C report (18 Dec 2026, about 05:37–05:56 IST):* all 3 answers posted from the team's Quora account.
    - **Disclosure:** each answer opens with "Disclosure: this account is run by the FinLit Ventures team, who build FinLit." The account's profile name is not the person's own, so the assistant chose a team disclosure; that is accurate.
    - **FinLit before:** no thread named FinLit in its top answers.
    - **Links:** Quora turned "Screener.in" into a link in answer 2, so it was retyped as "Screener". The finlitventures.com addresses show as plain text, not links.
    - **One wrong number:** answer 2 says "FinLit's covers 8,500+ mutual funds". The assistant took it from the home page, which still showed 8,500+ (fixed tonight by PR #1709). P10-E part A corrects it to 1,700+.
    - **Answers posted:**
      - .../What-are-the-best-blogs-or-websites-for-Indian-stock-market-analysis/answer/…
      - .../Which-software-is-best-for-stock-market-analysis-in-India/answer/…
      - .../Which-are-the-best-AI-tools-for-stock-research-in-India/answer/…
    - **While it ran:** /companies stayed on "Loading the company list…". That was during the 05:00–05:40 IST slow spell (#720, #757); checked at 06:00 IST, it loads all letters. The home page's "Six areas. 40+ tools." is a team decision (task #596: the count rounded down) and stays as it is, beside the exact "45 tools" elsewhere.

### P10-E. Follow-ups: fix one Quora number, the Winvesta reply, the ValuePickr topic

Given on 18 Dec 2026 after P10-D and P11-C.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Three short follow-ups from this morning's outreach. I am signed in to the same Quora account, the Gmail inbox that sends as contact@finlitventures.com, and ValuePickr (if it lets me in).

RULES (follow all of them):
1. Part A is a correction: do it without asking me. Parts B and C send or post something: show me the exact text first and send or post only after my "yes".
2. Never type or paste passwords, login codes or keys. If a login or code appears, stop and let me do it.
3. Never invent facts. Use only THE FACTS. Describe, never advise: no "best", "top", "buy", "sell" or similar.
4. Sign every message with the same name and role as this morning's emails ("[name], CTO, FinLit"; ask me the name if you do not have it) and write "I work on FinLit".
5. Never copy anyone's personal email address or phone number into your report; write "their address" instead.
6. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- FinLit explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working.
- 45 tools, including a stock screener with 190+ filters, company reports, a mutual fund screener, SIP and DCF calculators, a results calendar and a glossary of 1,261 terms.
- The site counts 8,300+ mutual fund plans (every plan and option); 1,700+ is the number of funds. The home page's old "8,500+" is being corrected tonight; never use 8,500+.
- Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

PART A: QUORA CORRECTION (no need to ask)
1. Open https://www.quora.com/Which-software-is-best-for-stock-market-analysis-in-India and find this account's own answer (posted this morning, starting "Disclosure: this account is run by the FinLit Ventures team"), then click Edit.
2. Replace only "FinLit's covers 8,500+ mutual funds." with "FinLit's covers 1,700+ mutual funds." Change nothing else. Save.
3. Reload the answer and copy the corrected line into your log.

PART B: WINVESTA REPLY (Gmail)
4. Open the reply from "Winvesta Support" with the subject starting "Re: Proposed guest post". Copy what they wrote, word for word, leaving out any personal email addresses or phone numbers.
5. If they ask for something (a topic outline, a sample, a draft, an author bio, a deadline, a fee), tell me exactly what they asked. If they ask for a fee or a paid placement, stop: we do not pay for links.
6. If they ask for a topic outline, draft a short reply with this outline and show it to me:
   Title: How to read an Indian company's financial health from its filings: 6 numbers and where to find them
   Outline: 1. Revenue growth over 3 and 5 years (profit and loss statement). 2. Operating margin and how steady it is. 3. Net profit compared with cash from operations (cash flow statement). 4. Debt to equity and interest cover (balance sheet). 5. Return on capital employed. 6. Promoter holding and pledged shares (shareholding pattern). Each section: what the number means, where it sits in the annual report or quarterly results on NSE or BSE, and one common mistake when reading it. About 1,200 to 1,500 words, written for beginners, with no stock tips and no buy or sell views. Author: [name], CTO, FinLit; one link to https://finlitventures.com in the author bio only, if their rules allow it.
   Send only after my "yes". If they asked for something else, draft the reply that answers exactly that, using only THE FACTS, and show me.

PART C: VALUEPICKR
7. Open https://forum.valuepickr.com and check whether the account made this morning can sign in and post. If it shows that it is still waiting for approval, record the message word for word and stop Part C.
8. If it can post: search for "FinLit" once more; if no topic exists, create the topic in the "Investor Toolkits" category with exactly this title and body, show it to me, and post after my "yes":
   Title: FinLit: plain-English company reports and a 0-100 health score from filings (Indian stocks and funds)
   Body: "Hi all, I work on FinLit (https://finlitventures.com), and since this section invites tools people have built, I wanted to share it and ask for honest feedback. For each of 5,800+ listed Indian companies it puts the financial statements, ratios, peers, ownership and filings on one page, explained in plain English, with a 0 to 100 score (FinLit Prism) that shows how it was worked out. There is also a stock screener with 190+ filters, a mutual fund screener for 1,700+ funds and a 1,261-term glossary. It is free to start. It gives readings, not tips: information only, not investment advice, and we are not registered with SEBI or AMFI. Two questions for this forum: which part of a company report do you find slowest to check today, and is there a figure you would want shown that most sites leave out? [name], CTO, FinLit"

FINAL REPORT (plain text):
- Part A: the corrected line as it now reads, or what stopped it.
- Part B: Winvesta's reply word for word (no personal addresses); what they asked; the reply sent (text) or "not sent" and why.
- Part C: approved yes/no and the message shown; topic posted yes/no and its address.
- Anything that looked wrong or unexpected, word for word.
```

  - *P10-E report (18 Dec 2026, in progress):*
    - **Part A, done:** the Quora answer now reads "FinLit's covers 1,700+ mutual funds."
    - **Part B, Winvesta, closed:**
      - Their first reply passed the proposal to their marketing team.
      - Their second offered only a **paid placement**: USD 200 for each link put into an existing article, paid up front, followed (do-follow), marked sponsored. Their topics are US investing, cross-border payments and RBI/LRS; Indian company filings are not among them.
      - Not answered and not paid. FinLit does not pay for links: paid followed links break Google's spam policies and the "describe, never advise" standard of this work.
      - No more outreach to Winvesta.
    - **Part C, ValuePickr:** waiting for the founder to sign in. The report follows when it is posted.


### P11-D. YouTube: up to 4 disclosed replies from FinLit's channel

Given on 18 Dec 2026. It uses the YouTube rows of P11-B (rows 10–27). It replies only where someone asked for a tool, from the brand channel, with a disclosure and no links.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you help me reply to up to 4 YouTube comments where people asked for a research tool, from FinLit's own YouTube channel, each reply disclosed and genuinely useful.

RULES (follow all of them):
1. Post from the FinLit Ventures channel (@FinlitVentures), never from a personal channel. Before the first reply, open YouTube's account switcher and check which channel is active; if it is not @FinlitVentures, switch to it (if a login or code appears, stop and let me do it).
2. Post at most 4 replies today, one per video, and only to comments that ask for a tool, screener, research site or an alternative to one. Never reply to a comment that did not ask.
3. If a video's description or pinned comment forbids self-promotion or links, skip that comment and tell me.
4. Every reply starts with "From the FinLit team:" and answers the question first. FinLit is one option, never the only one. Describe, never advise: no "best", "top", "buy", "sell", "multibagger", "guaranteed", and no claims about returns.
5. No clickable links: write the site as plain text "finlitventures.com" (YouTube often hides comments with links). Never ask for likes, subscribes or follows.
6. Never invent facts. Use only THE FACTS.
7. You may post without asking me each time (I said so this morning), but show me the 4 chosen comments and your 4 drafts together first and wait for one "yes" for the set.
8. Keep a numbered log. End with the FINAL REPORT.

THE FACTS (checked on the live site on 18 Dec 2026):
- FinLit explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working.
- 45 tools, including a stock screener with 190+ filters, company reports, a mutual fund screener, SIP and DCF calculators, a results calendar and a glossary of 1,261 terms.
- Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.

STEPS
1. Open the Google Sheet tab "FinLit community threads Dec 2026" (the one used in P11; rows 10 to 27 are the YouTube comments). If you cannot find it, ask me to open it.
2. From those rows, pick the 4 best fits: the comment clearly asks for a tool or site; the video is about Indian stocks, mutual funds or company analysis; the comment is from the last 6 months; no FinLit reply exists yet. Prefer the rows the sheet marks as the most natural fits.
3. Open each comment on YouTube, read the replies under it (skip it if someone already named FinLit), and draft a reply of 2 to 4 sentences, for example:
   "From the FinLit team: for checking a company's fundamentals, a few Indian sites are worth trying, including Screener, Tickertape and our own FinLit (finlitventures.com). FinLit explains each listed company's statements, ratios and ownership in plain English, with a 0 to 100 score that shows its working, and is free to start. Information only, not advice."
   Adapt it to what the person asked (stocks, mutual funds, screeners, beginner learning). For a mutual fund question, mention the fund screener for 1,700+ funds. For a beginner, mention the 1,261-term glossary.
4. Show me the 4 comments (video title, comment text) and the 4 drafts together. After my "yes", post them.
5. After posting, open each video signed out (or in a private window) and check whether the reply is visible; if YouTube hid it, record that.

FINAL REPORT (plain text):
- The channel used.
- For each reply: video title and address, the comment answered (text only, no usernames), the reply as posted, visible when signed out yes/no.
- Comments you skipped and why.
- Anything that looked wrong or unexpected, word for word.
```

  - *P11-D report (18 Dec 2026):* 2 replies posted from the FinLit channel (@FinlitVentures). Each starts "From the FinLit team:", names Screener and Tickertape as well, and has no link.
    - **Posted:**
      - under "How I Create Scanners To Identify 100X Growth Stocks?" (Investing With Upsurge), answering the comment "VALUE SCREENER";
      - under "MASTER Fundamental Analysis in 10 Simple steps!" (Vikas Agrawal), answering a request for a fundamental screener video.
    - **Skipped, with the reason:**
      - a momentum or reversal screen: FinLit is not described as having one;
      - requests for a creator's own scripts or app;
      - complaints about another site's prices;
      - discussions that asked for nothing;
      - a US channel;
      - comments older than 6 months.
      - Only 2 of the 4 allowed replies were used.
    - **Not checked:** whether the replies show when signed out. The 25 Dec follow-up checks it.


### P1-D. Search Console: ask Google to recrawl 10 pages it has not seen working

Given on 18 Dec 2026 after P1-C. Each address was checked as Googlebot first, and all answered 200. There are no /stocks/ or /ipo/ pages until tasks #757 and #758 are live.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. I am signed in to the Google account that owns FinLit's Search Console. Today you ask Google to recrawl 10 pages that it last saw as missing or has not fetched yet. All 10 answer normally today (checked 18 Dec 2026, 06:30 IST).

RULES (follow all of them):
1. Use only URL Inspection, "Test live URL" and "Request indexing", and only for the 10 addresses below. Change no setting, remove nothing, validate nothing.
2. For each address: first run "Test live URL". Only if the live test says "URL is available to Google" (or "Page can be indexed"), click "Request indexing". If the live test shows any problem, do not request; copy the problem word for word.
3. If Google says the daily quota is reached ("Quota exceeded" or similar), stop and report which addresses are left.
4. Never type or paste passwords, codes or keys. If a login or code appears, stop and let me do it.
5. Keep a numbered log. End with the FINAL REPORT.

THE 10 ADDRESSES (in this order):
1. https://finlitventures.com/learn  (Search Console still lists it as 404 from 30 Nov; it loads today)
2. https://finlitventures.com/companies/0-9
3. https://finlitventures.com/companies/d
4. https://finlitventures.com/companies/f
5. https://finlitventures.com/companies/g
6. https://finlitventures.com/companies/l
7. https://finlitventures.com/companies/o
8. https://finlitventures.com/etfs/NIFTYBEES
9. https://finlitventures.com/etfs/SBIGOLD
10. https://finlitventures.com/etfs/HDFCGOLD
(Addresses 2 to 10 are "Discovered - currently not indexed". Do not request any /stocks/ or /ipo/ page today: fixes for those go live first.)

For each address, record from URL Inspection before testing: the current status line ("URL is not on Google", "URL is on Google", and so on) and the reason shown. After the live test: "Page fetch", "Indexing allowed?", "User-declared canonical", and the page's screenshot result if shown (blank or not). Then whether "Request indexing" was clicked and the message Google showed ("Indexing requested" or other), word for word.

FINAL REPORT (plain text):
- One line per address: status before | live test result | requested yes/no | Google's message.
- Any address skipped and why; any quota message.
- Anything that looked wrong or unexpected, word for word.
```

  - *P1-D report (18 Dec 2026, 06:44–07:04 IST):* 9 of 10 recrawls requested; each got "Indexing requested — URL was added to a priority crawl queue". No quota message.
    - **Requested:** /learn (it was a 404 from 30 Nov, and its live test now passes), /companies/0-9, d, f, g, l and o, /etfs/SBIGOLD and /etfs/HDFCGOLD.
    - **Not requested:** /etfs/NIFTYBEES failed Google's live test with "Server error (5xx)".
      - Checked at 08:10 IST: it answered 503 after 56 s, then 200 after 28 s, while other ETF pages took about 1 s.
      - At that time the server had been short of memory for at least 60 minutes and reported "database unreadable; stale data". Recorded on #720.
      - Request it again once the server is healthy.
    - **Founder's notes:**
      - /companies/0-9 and /companies/d showed "URL is unknown to Google" with no referring sitemap. The letter lists are reached by links from /companies, not from the sitemap.
      - Google showed "Temporary processing error" for the sitemap on /learn's record.


### P5-F. Profiles: the same description and links everywhere (YouTube, Crunchbase, LinkedIn, X)

Given on 18 Dec 2026 while the server was short of memory, so it does not open finlitventures.com. It fills gaps only and never deletes anything. LinkedIn's tool count stays as the founder decided.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Today you check that FinLit's own profiles on YouTube, Crunchbase, LinkedIn and X describe it the same way and all link back to the website, and fill only the gaps. Search engines and AI assistants use these profiles to tell FinLit apart from companies with similar names.

RULES (follow all of them):
1. Read each profile first and list what is missing or different from THE FACTS. Then show me all the changes for that profile at once and save only after my "yes".
2. Fill only empty fields or fix wrong ones. Never delete posts, videos, people or links, never change a handle or address, and never change LinkedIn's "41+ tools" sentence (I decided to keep it).
3. Never type or paste passwords, codes or keys. If a login, code or ID check appears, stop and let me do it.
4. Never invent facts. Use only THE FACTS. If a field needs something not listed, write "ask the founder" in your log and leave it empty.
5. Do not open finlitventures.com itself today (the server is busy); everything you need is below.
6. Keep a numbered log. End with the FINAL REPORT.

THE FACTS:
- Name: FinLit Ventures (the company); FinLit (the product). Website: https://finlitventures.com . Contact: contact@finlitventures.com
- One line: Indian stock and mutual fund research platform.
- Description (use as is, or cut at a sentence end to fit a limit): FinLit explains the financial health of 5,800+ listed Indian companies and 1,700+ mutual funds from their filings, in plain English, with a 0 to 100 FinLit Prism score that shows its working. Free to start. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI.
- Founded: 2026, Jabalpur, Madhya Pradesh, India. Industry words: financial research, investment research, fintech.
- The other profiles (for "links" fields): LinkedIn https://www.linkedin.com/company/finlitventures/ ; X https://x.com/FinLitVentures ; Instagram https://www.instagram.com/finlit.ventures/ ; YouTube https://www.youtube.com/@FinlitVentures ; Crunchbase https://www.crunchbase.com/organization/finlit-ventures ; Wellfound https://wellfound.com/company/finlit-ventures

1. YOUTUBE (YouTube Studio > Customization > Basic info, for the channel @FinlitVentures; check the active channel first): record the channel name, description, links, contact email and country. Gaps to fill: description (THE FACTS' description), a link "Website" to https://finlitventures.com plus links to LinkedIn and X, contact email contact@finlitventures.com, country India (under Settings > Channel > Basic info). Do not change the channel name or handle.
2. CRUNCHBASE (https://www.crunchbase.com/organization/finlit-ventures): record what the public page shows: name, short description, website, location, founded date, industries, social links, and any number of funds or companies it states. If anything is missing or wrong, use "Edit" / "Suggest an edit" (whichever Crunchbase offers) to fix only that, with THE FACTS. Record that the edit was submitted; Crunchbase may review it.
3. LINKEDIN (company page, admin > Edit page): record the website, industry, company size, headquarters, founded year, specialties and the "Visit website" button. Fill only gaps: website https://finlitventures.com, founded 2026, headquarters Jabalpur, Madhya Pradesh, India, specialties "Stock research, Mutual fund research, Financial statements, Stock screener, Investor education". Industry and size: record only; ask me before changing.
4. X (@FinLitVentures > Edit profile): record the website field and location. Fill only gaps: website https://finlitventures.com , location "Jabalpur, India". Do not change the name or bio.

FINAL REPORT (plain text):
- For each profile: what it showed before (each field), what you changed (before -> after), "saved" or "suggested, waiting for review", or "no change needed".
- Anything you left for me ("ask the founder").
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-F report (18 Dec 2026).* Personal details are kept out of this file.
    - **YouTube:** the description, the four links and the contact email were already in place. "Country of residence" was empty and is now India.
      - The description still says "1,200+ glossary terms" and lacks the SEBI/AMFI line. P5-G fixes both and keeps the rest.
    - **Crunchbase:** no change needed. It shows the right name, description (5,800+ companies, 1,700+ funds), founding in 2026, Jabalpur, the website and industries.
      - The X link is already in its edit form, although the public page shows only LinkedIn.
      - Its founder entry matches the owner's facts of 27 Nov.
    - **LinkedIn:** the specialty "Investor education" was added. The website is the www form, which redirects, so that's fine.
      - The custom button reads "Request services"; P5-G changes it to "Visit website".
    - **X:** no change needed (website, location and bio are right).
      - The signed-in view shows a birth date line. P5-G checks the signed-out view and keeps both visibility settings at "Only you".


### P5-G. Three small profile fixes: X birth date (signed-out check), LinkedIn button, YouTube description

Given on 18 Dec 2026 after P5-F.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform run by FinLit Ventures. Three small profile fixes left from P5-F. I have already said yes to these three changes; show me each one as saved.

RULES (follow all of them):
1. Change only what this prompt lists. Never delete anything. Do not open finlitventures.com itself.
2. Never type or paste passwords, codes or keys. If a login, code or ID check appears, stop and let me do it.
3. Never write a birth date or any other personal detail into your log or report; write only "shown" or "hidden".
4. Keep a numbered log. End with the FINAL REPORT.

1. X BIRTH DATE (@FinLitVentures): the signed-in view shows the birth date, which may be only because the owner is signed in.
   a. Open a private (incognito) window, go to https://x.com/FinLitVentures signed out, and record whether a birth date line is shown under the bio ("shown" or "hidden"). If X asks to sign in before showing the profile, record that.
   b. Back in the signed-in window: Edit profile > Birth date > check the two visibility settings. If either is not "Only you", set both "Month and day" and "Year" to "Only you" and save. Do not change the date itself, and if X warns that the date can only be changed a few times, close that dialog without saving any date.
   c. Record the two visibility settings as they now read.
2. LINKEDIN BUTTON (company page, admin > Edit page > Buttons): change the custom button from "Request services" to "Visit website" with the address https://finlitventures.com . Save. Leave the Message button on.
3. YOUTUBE DESCRIPTION (YouTube Studio > Customization > Profile > Description, channel @FinlitVentures): keep the current text, change only two things:
   a. Replace "1,200+ glossary terms" with "1,261 glossary terms".
   b. At the very end, after "Information only, not investment advice.", add: " FinLit Ventures is not registered with SEBI or AMFI."
   Publish. Copy the last two sentences as saved into your log.

FINAL REPORT (plain text):
- X: birth date shown or hidden when signed out; the two visibility settings now.
- LinkedIn: the button now (label and address).
- YouTube: the two changed sentences as saved.
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-G report (18 Dec 2026), partly done.* Personal details are kept out of this file.
    - **LinkedIn: saved.** The custom button reads "Visit website" with https://finlitventures.com, and the Message button is still on. LinkedIn's offer to share the edit as a post was declined.
    - **YouTube: not published.** With both edits the description is 1,017 characters, over the limit of 1,000, so Publish stayed greyed out.
      - Decided: cut the sentence " FinLit describes; it does not advise." (38 characters). The SEBI/AMFI line now says the same thing.
      - Kept: " with formulas and examples" and ", with paid plans for more". P5-H publishes it.
    - **X: nothing changed.**
      - The browser assistant can't open a private window, and X blocks its page reader, so the signed-out check wasn't possible.
      - The visibility settings sit behind the warning "Edit date of birth? This can only be changed a few times…". The prompt's rule made it Cancel there.
      - Decided: press "Edit" only to reach the two visibility settings, set both to "Only you" and leave the date untouched. If the date fields look different, it cancels.
      - With both settings at "Only you", the signed-out check is no longer needed. P5-H does this.


### P1-E. Search Console: the HTTPS report, sitemap errors, and what Google renders for a soft-404 stock page (read only)

Given on 18 Dec 2026 (about 09:00 IST), in parallel with P5-G. It follows up the founder's notes in P1-C. It also checks the cause of task #758 (soft 404s), as Google's renderer sees it, before the fix.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform. This is a READ-ONLY check in Google Search Console. It looks at three warnings from the last runs. It also shows what Google actually sees when it renders one of the 86 "soft 404" stock pages. We are fixing that page in code now.

RULES (follow all of them):
1. Read only. Never click "Request indexing", "Validate fix", "Remove", "Submit" or any setting. "Test live URL" is allowed: it only reads.
2. Never type or paste passwords, codes or keys. If a login or code check appears, stop and let me do it.
3. Use the Domain property (sc-domain:finlitventures.com). If it is not there, use https://finlitventures.com/ and say so.
4. Copy messages word for word. Keep a numbered log. End with the FINAL REPORT.

PART A: HTTPS REPORT (a past inspection said "Page is not served over HTTPS" on indexed /learn pages)
1. Open Experience > HTTPS. Record the HTTPS and non-HTTPS counts, the "last updated" date, and each reason for non-HTTPS URLs with its count.
2. For each reason, record up to 10 example URLs.
3. Inspect the first 2 examples with URL Inspection (the indexed version, not live). For each, record: indexed yes/no; the HTTPS section text word for word; "Page fetch"; "User-declared canonical"; "Google-selected canonical"; "Last crawl"; and "Crawled as".

PART B: SITEMAPS (two inspections showed "Temporary processing error" in the Sitemaps field)
4. Open Indexing > Sitemaps. For every sitemap listed, record: its address, type, submitted date, last read, status, and discovered pages (and discovered videos if shown).
5. Click into any sitemap whose status is not "Success" and record its error text word for word. Do not resubmit anything.

PART C: WHAT GOOGLE RENDERS FOR A SOFT-404 STOCK PAGE
6. In URL Inspection, enter https://finlitventures.com/stocks/539149 . First record the indexed result: coverage reason, last crawl, and Google-selected canonical.
7. Click "Test live URL" and wait. Record: "Page availability", and the "Page fetch" and "Indexing allowed" values.
8. Click "View tested page":
   a. SCREENSHOT tab: write out the visible text from the top of the page down to the first chart or table. Include the page heading and any message such as "Preparing this report" or "not one of the companies we keep ready". Say whether company numbers (revenue, profit, price) are shown.
   b. HTML tab: copy the <title> line, and say whether the text "Preparing" appears in the HTML (use the search box if there is one).
   c. MORE INFO tab: record "Page resources", counted as loaded and "couldn't be loaded". For every resource that couldn't be loaded, record its address, type and the reason shown, word for word (for example "Blocked by robots.txt" or "Other error"). Also record any JavaScript console messages, word for word (up to 10).
9. Repeat steps 7 and 8 for https://finlitventures.com/stocks/TCS as the comparison (a page Google indexes fine).
10. Repeat steps 6 to 8 for https://finlitventures.com/stocks/TALBROAUTO (another soft-404 example). For this one, only the screenshot text, the <title> and the failed resources are needed.

FINAL REPORT (plain text):
- Part A: the HTTPS counts and date; each reason with its count and examples; the 2 inspections.
- Part B: one line per sitemap (address, last read, status, discovered); any error text word for word.
- Part C: for 539149, TCS and TALBROAUTO each: the indexed reason; the live test result; the screenshot text; the <title>; whether "Preparing" is in the HTML; resources loaded vs couldn't be loaded, each failed one with its type and reason; the console messages.
- Anything that looked wrong or unexpected, word for word.
```

  - *P1-E report (18 Dec 2026, 08:56–09:08 IST), read only; only "Test live URL" was used:*
    - **HTTPS:** 0 non-HTTPS URLs ("Good job! No issues detected in the last 90 days"), 21 HTTPS examples, last updated 17 Dec. The P1-C note "Page is not served over HTTPS" on /learn pages could not be reproduced; it is closed.
    - **Sitemaps:** one sitemap, https://finlitventures.com/sitemap.xml: Success, last read 17 Dec, 11,379 pages found.
      - The "Temporary processing error" appears only in URL Inspection's Sitemaps field. It changed between lookups of the same page (sitemap.xml at 08:57, the error at 09:02), so it is Google's display, not a sitemap fault.
    - **What Google renders for a soft-404 stock page:**
      - /stocks/539149 and /stocks/TALBROAUTO render "This report is unavailable right now / Please try again in a moment." with no company numbers. The tab title shows only the code ("539149 research · FinLit"), although the meta description names the company.
      - In both, the main data call /api/stocks/<code> fails in Google's renderer ("Other error", which usually means a time-out). On /stocks/TCS that call loads and the full report renders; only 16 side calls fail.
      - No resource is blocked by robots.txt, and the page answers 200.
      - In a normal browser /stocks/539149 waited 30+ s on "Contacting the data provider…".
      - This confirms task #758's cause: uncached companies take too long to load, and the app then swaps the page for an error state. The fix keeps the page's server-built content when that call fails or is slow, and puts the company's name in the title.
    - **Unexpected:** at 08:57–08:58 IST the live tests of /stocks/539149 and /stocks/TCS both returned "Server error (5xx)". They fetched fine from 09:00, during the server's memory-pressure spell (#720).
  - *P1-E second run (18 Dec 2026, 09:15–09:22 IST), the same prompt, the same findings:*
    - HTTPS: 0 non-HTTPS URLs. Sitemap: Success, 11,379 pages.
    - /stocks/539149 again rendered "This report is unavailable right now", with "539149 research · FinLit" as the title; its /api/stocks/539149 and /financials calls failed ("Other error").
    - /stocks/TALBROAUTO this time rendered the provider-failure card: "We could not build this report right now – The data provider did not answer for this company." Still no figures, and still the bare-code title.
    - /stocks/TCS loaded in full.
    - Both waiting states are covered by task #758 (PR #1735): the server's company text shows under the card, and the title names the company.
    - The live version moved from 0abe85c to 774ec79 during the morning.


### P5-H. YouTube description under 1,000 characters, and X birth date visibility

Given on 18 Dec 2026 after P5-G.

```
You are working in my browser for FinLit (https://finlitventures.com). These are the two decisions left from P5-G. I have said yes to both.

RULES (follow all of them):
1. Change only what this prompt lists. Never delete anything else. Do not open finlitventures.com itself.
2. Never type or paste passwords, codes or keys. If a login, password or code check appears, stop and let me do it.
3. Never write a birth date or any other personal detail into your log or report. For the visibility settings, write only the setting names (for example "Only you", "Public").
4. Keep a numbered log. End with the FINAL REPORT.

1. YOUTUBE DESCRIPTION (YouTube Studio > Customization > Profile > Description, channel @FinlitVentures). Your two typed edits from P5-G stay: "1,261 glossary terms", and the ending "Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI."
   a. Make one more cut: delete the sentence " FinLit describes; it does not advise." (with its leading space). The SEBI/AMFI line now says the same thing. Keep " with formulas and examples" and ", with paid plans for more".
   b. Check the counter reads 1,000 or less (about 979), then Publish.
   c. If the typed edits were lost, type them again first. Then copy the full description as published into your log.
2. X BIRTH DATE VISIBILITY (@FinLitVentures, Edit profile > Birth date):
   a. Click Birth date. On the warning "Edit date of birth? This can only be changed a few times…", click "Edit": it only opens the editor.
   b. Write down the two visibility settings exactly as they read before you change anything ("Month and day" and "Year").
   c. If either is not "Only you", set both to "Only you". Do not touch the day, month or year fields.
   d. If the date fields are blank, reset, or look different from before, or if saving asks for anything about age or the date, click Cancel and stop. Report it to me.
   e. Otherwise click Save in the Edit profile dialog. Reopen Edit profile > Birth date and record the two settings as they now read (if the warning appears again, Cancel is fine once you have read them).
   f. The signed-out check is not needed: with both settings at "Only you", only the account owner sees the date.

FINAL REPORT (plain text):
- YouTube: published yes/no; the character count; the full description as published.
- X: the two visibility settings before and after; whether the date fields were left untouched; anything that stopped you.
- Anything that looked wrong or unexpected, word for word.
```

  - *P5-H report (18 Dec 2026): done.*
    - **YouTube: published** ("Changes published"), 979 of 1,000 characters.
      - It now says "1,261 glossary terms with formulas and examples".
      - It ends "Free to start, with paid plans for more. Information only, not investment advice. FinLit Ventures is not registered with SEBI or AMFI."
      - The rest is unchanged: 5,800+ companies, 1,700+ funds and ETFs, FinLit Prism, the data sources.
    - **X: no change needed.** Both birth date settings ("Month and day" and "Year") were already "Only you". The date fields were left untouched and nothing was saved.
      - The "Born" line on the signed-in profile is the owner-only view, so the P5-B finding is closed.
    - **LinkedIn** (from P5-G): the button "Visit website" goes to https://finlitventures.com.


### P1-F. Search Console: two company pages, "Validate fix" and five indexing requests

  - *Report (22 Dec 2026, about 06:50 IST); the report's data was of 18 Dec:*
    - **Totals:** 10,037 indexed, 9,649 not indexed, 11 reasons.

      | Reason | Pages |
      |---|---|
      | Excluded by a noindex tag | 2,767 |
      | Discovered, not indexed | 2,248 |
      | Blocked by robots.txt | 2,038 |
      | Alternate page with proper canonical | 1,207 |
      | Page with redirect | 713 |
      | Duplicate without user-selected canonical | 299 |
      | Duplicate, Google chose a different canonical | 211 |
      | Soft 404 | 89 |
      | Crawled, not indexed | 60 |
      | Not found (404) | 12 |
      | Server error (5xx) | 5 |

    - **Company pages** /stocks/539149 and /stocks/TALBROAUTO: the last crawls (14 and 13 Dec) were still "Soft 404". The live tests fetched both, and both showed the company's name and text. Above the text stood "Many reports are being prepared right now" with empty boxes. #2123, live since 22 Dec, puts the text right under that card.
    - **"Validate fix" started** for Soft 404 and Server error (5xx).
    - **Indexing requested:** /etfs/NIFTYBEES, /editorial-policy, /data-sources, /corrections and the first data story.

### P1-G. Search Console: example addresses behind eight reasons (read only)

  - *Report (22 Dec 2026, about 07:25 IST):*
    - **Duplicate without user-selected canonical (299):** the newest 25 are all CSV downloads of `/api/deals`; the oldest are `www` pages last crawled on 5 Nov. API answers carry noindex since #2132, and CSV links are nofollow since #2148.
    - **Google chose another canonical (211):** mostly fund plan pages. The five inspected:
      - /funds/152645 went to /funds/120662, and /funds/112347 to /funds/106212;
      - two /learn/sectors pages went to /learn/tools/discussion-forums;
      - /stocks/M&MFIN went to its `www` address.
      - #2154 keeps the page's own text when its data is slow or refused.
    - **Not found (404), 12:** old, lapsed or mistyped addresses. None has a page that replaces it, so they stay 404.
    - **noindex and robots.txt:** /funds/compare and /research/stress-lab addresses appear under both. Google cannot read a noindex tag on a page that robots.txt blocks.
    - **Discovered, not indexed:** ETF, fund, company and A to Z pages, never crawled yet. #2140 links ETFs, investors and Learn pages from other pages; #2152 and #2159 do the same for fund houses and IPO years.
    - **Sitemap:** Success, read 21 Dec, 11,414 pages.
    - **Core Web Vitals:** not enough usage data in the last 90 days, on mobile and on desktop.


## P13. Structured data: Google's Rich Results Test and the Schema.org validator on 7 pages (read only)

Given on 18 Dec 2026 (about 09:40 IST), in parallel with P1-E. No sign-in. Each of the 7 pages answered 200 to a single check as Googlebot at 09:35 IST. They carry these types: Organization, WebSite, Corporation, DefinedTerm, InvestmentFund, WebApplication, Article, FAQPage and BreadcrumbList. The live build is 0abe85c, before PR #1708's alternateName change.

```
You are working in my browser for FinLit (https://finlitventures.com), an Indian stock and mutual fund research platform. This is a READ-ONLY check of the structured data (schema.org JSON-LD) on 7 FinLit pages. It uses two public testing tools, and no sign-in is needed. Search engines and AI answer engines read this data, so we want to know exactly what they accept, what they flag, and what they ignore.

RULES (follow all of them):
1. Read only. Do not sign in anywhere, do not submit or share anything, and do not change any setting. If a tool offers "Share test" or a sign-in, skip it.
2. Test each page once in each tool. If a test fails to fetch the page (time-out or server error), wait 2 minutes and retry once, then move on. Record the message word for word.
3. Copy every error and warning word for word, with the item type it belongs to. Keep a numbered log. End with the FINAL REPORT.

THE PAGES:
1. https://finlitventures.com/  (home: Organization, WebSite)
2. https://finlitventures.com/stocks/TCS  (company report: Corporation, WebPage, BreadcrumbList)
3. https://finlitventures.com/glossary/loan-spread  (glossary term: DefinedTerm, DefinedTermSet, BreadcrumbList)
4. https://finlitventures.com/funds/119551  (fund page: InvestmentFund, BreadcrumbList)
5. https://finlitventures.com/sip-calculator  (calculator: WebApplication, Offer, BreadcrumbList)
6. https://finlitventures.com/blog/what-is-repo-rate  (blog post: Article, FAQPage, BreadcrumbList)
7. https://finlitventures.com/learn/fno-academy  (course hub: BreadcrumbList)

PART A: GOOGLE RICH RESULTS TEST (https://search.google.com/test/rich-results)
For each page, choose "URL", paste the address, keep the crawler as "Googlebot smartphone", and click "Test URL". Then record:
a. The headline result word for word (for example "Page is eligible for rich results" or "Not eligible for rich results").
b. Each "Detected structured data" item: its name, the number of valid items, and the number of items with warnings or invalid.
c. For each warning or error, open it and copy the message word for word, with the field name.
d. Any crawl message ("Crawled successfully on …" or a failure reason).

PART B: SCHEMA MARKUP VALIDATOR (https://validator.schema.org)
For each page, choose "Fetch URL", paste the address and click "Run test". Then record:
a. Every detected type (top-level and nested) with its count of errors and warnings.
b. Each error or warning word for word, with the type and property it belongs to.
c. On page 1 (home), open the Organization and WebSite items. Copy the values of "name", "alternateName", "url", "logo" and "sameAs" (the list of links) exactly as the validator shows them.

FINAL REPORT (plain text):
- One block per page:
  - Google's result and its detected items (valid / warnings / invalid), with each message word for word.
  - The validator's types with error and warning counts, with each message word for word.
- The home page's Organization and WebSite values (name, alternateName, url, logo, sameAs).
- Any page a tool could not fetch, with the message.
- Anything that looked wrong or unexpected, word for word.
```

*P13 report (18 Dec 2026, 09:05–09:25 IST), read only: all 7 pages are valid in both tools, with no errors and no warnings.*
- **Google's Rich Results Test:** every page crawled fine (page 4 on a second run).
  - Breadcrumbs: valid on pages 2–7.
  - Organization: valid on the home page.
  - /sip-calculator: "Software Apps", valid, with one non-critical issue: Missing field "aggregateRating" (optional). We have no real ratings, and none will be made up, so it stays.
  - The blog post: "Articles", plus "Paywalled Content: 1 valid item detected". That item comes from `isAccessibleForFree: true`, Google's way of reading "free to read", so it is correct.
- **Items Google lists no result for:** FAQPage, WebSite, Corporation, DefinedTerm and InvestmentFund. Google offers no rich result for these types, and since 2023 FAQ results only for government and health sites. The Schema.org validator reads them all with 0 errors, and search engines and AI answer engines still read them.
- **Schema.org validator:** 0 errors and 0 warnings on all 7 pages. Pages 3 and 6 timed out on the first try and worked on the second ("The URL timed out…"), during the server's slow spell (#720).
- **The home page's values:**
  - name "FinLit", alternateName "FinLit Ventures" (the live build predates PR #1708, which adds "finlitventures");
  - logo icon-512.png;
  - foundingDate "2026-12", the owner's fact of 27 Nov 2026 (founded December 2026);
  - founder: the owner's fact.
  - sameAs: five profiles, without Wellfound. Task #765, PR #1736 adds it; Tracxn is added once its profile is up.


## P12. Monthly check (first Monday of each month)

```
You are recording FinLit's monthly search numbers (https://finlitventures.com). I am signed in to Google Search Console, Bing Webmaster Tools and Cloudflare.

RULES: read only; change nothing; never put passwords or codes in the report; copy numbers exactly with their date ranges.

1. Google Search Console, property finlitventures.com:
   a. Performance > Search results, last 28 days compared with the previous 28 days: clicks, impressions, CTR, position (both periods); top 10 queries and top 10 pages.
   b. The Generative AI / AI features report, last 28 days: impressions, clicks, CTR; top 5 pages.
   c. Indexing > Pages: indexed, not indexed, and the top 5 reasons with counts.
   d. Core Web Vitals: mobile and desktop poor / needs improvement / good counts.
   e. Settings > Crawl stats, last 90 days: total requests, the 404 and 5xx shares, and the split by file type (JSON and JavaScript). After 13 Dec 2026 the 404 share should fall (task #682, old build files kept) and JSON's share too (task #681).
   f. Indexing > Pages: the "Blocked by robots.txt", "Excluded by 'noindex' tag" and "Alternate page with proper canonical tag" counts (task #681 moves the second and third into the first).
2. Bing Webmaster Tools, site finlitventures.com:
   a. Search performance, last month: clicks, impressions.
   b. AI Performance, last month: citations, cited pages, top 10 grounding queries.
   c. Site Explorer: the number of 404 and 5xx addresses.
3. Cloudflare, zone finlitventures.com, AI Crawl Control, last 30 days: requests per crawler (allowed and blocked).
4. Quick panel: ask questions 1, 2, 3, 4, 9, 12 and 20 of FinLit's panel in ChatGPT (search on), Gemini, Perplexity and Google (AI Overview), a new chat each time:
   1 What are the best investing research and guidance platforms in India?
   2 Best stock screener in India
   3 Best mutual fund research website in India
   4 Where can I read research reports on Indian companies for free?
   9 Free fundamental analysis tools for Indian stocks
   12 Which website shows the financial health of Indian companies?
   20 What is FinLit Ventures?
   For each, record: FinLit named (Y/N), position, finlitventures.com cited (Y/N).
5. Brand searches: search "FinLit Ventures" on https://search.brave.com and on https://www.google.co.in . Record Brave's first result (its title and whether the icon is the green prism; on 13 Dec 2026 it still showed the old "FinLit | Investment Research"), and whether Google shows a knowledge panel. Then search alternativeto.net for "FinLit" and record whether the listing is live (pending in the normal queue since 27 Nov 2026).

FINAL REPORT: one block titled "Monthly check <date>" with every number above, ready to paste into FinLit's progress file.
```
