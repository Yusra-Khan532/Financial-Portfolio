# Search queue: everything left, and who does it (updated 23 Dec 2026)

*Asked for on 18 Dec 2026: check the workspace and the repo, see whether all of the SEO, AEO, GEO, AIO, AXO and related work is done, and queue whatever is not so that nothing is left or forgotten. Workspace task #783. This file is the one list. It is kept up to date as items close; each item names its workspace task, pull request or browser prompt.*

The full map of what search and AI cover is `COVERAGE-2026-12.md` (12 Dec 2026). The plan is `PLAN.md`, the stage checklist is `PROGRESS.md`, and the browser prompts and their reports are `BROWSER-PROMPTS-2026-12.md`. This file says, for each item, where it stands on 23 Dec 2026, 16:30 IST, and what happens next.

**The words, in one line each:**
- **SEO:** found and ranked in search results.
- **AEO:** chosen as the answer (featured snippets, AI Overviews).
- **GEO and AIO:** named and cited by AI assistants (ChatGPT, Gemini, Claude, Perplexity, Copilot).
- **AXO:** usable by AI agents (the MCP server, plain-HTML pages, labelled controls).
- **SXO:** the visit itself (speed, Core Web Vitals).
- Entity and trust are the base under all of them.

**Status words:**
- **Done:** live and checked.
- **In PR:** built, waiting for its checks or for its turn to merge.
- **Merged:** on main, not live or not checked yet.
- **Building:** a worker session is on it now.
- **Queued:** has a task and a turn, not started.
- **Founder:** waits for a fact, a decision or a click only the founder can give.
- **Later:** waits on something named.

## How the work runs (23 Dec 2026)

- **Code:**
  - one workspace task, one pull request;
  - built by the coordinator session and its worker sessions;
  - merged by the coordinator when the checks are green and the diff is reviewed, all through the day;
  - a change to the web server's own settings goes live in the quiet window, 21:30 to 23:00 IST, or, as allowed on 22 Dec for #1760 and #2128, outside it but never in market hours.
- **Live check:** every part is checked on the live site before its task is set to done.
- **Browser work:**
  - prompts in `BROWSER-PROMPTS-2026-12.md`, one copy block each;
  - the founder's side runs them and pastes the FINAL REPORT back;
  - each report is recorded under its prompt.
- **Launch:** 25 Dec 2026. No risky merge from 24 Dec, 18:00 IST; what is left then waits until 26 Dec.

**Live since the last update:** #1619, #1713, #1735 (20 Dec), and on 22 Dec #1763, #1771, #1780, #1786, #1795, #1801, #2115, #2118, #2119, #2123, #2124, #2125, #2126, #2131, #2132, #2137, #2140, #2145, #2148.

**Live since then (22 Dec evening to 23 Dec 07:43 IST):** #1760, #2116, #2117, #2128, #2134, #2143, #2146, #2154, #2226, #2228, #2232, #2277, #2283, #2284, #2286, #2303, #2304, #2313, #2316. Checked live: the sitemap index, the six home clips.

**Live since 23 Dec, 15:47 IST (9f52f7c), each checked on the live site between 16:00 and 16:13 IST:**

| PR | What | Seen live |
|---|---|---|
| #2328 | The box at the top of a company page keeps its size (#918) | Layout shift 0.0006 to 0.0009 in three loads (0.029 to 0.098 before); desktop only |
| #2308 | IPO and fund pages keep the room of what is still loading (#918) | 0.019, 0.018 and 0.013 (up to 0.26 before) |
| #2332 | Filing titles show ₹ and & in place of web codes (#849) | No code in the newest 3,000 filings |
| #2334 | Dashboard tiles say when results or prices could not be loaded | Tests only: it needs a signed-in member |
| #2337 | Search says "Sign in to see" where it wrongly said "Not rated" (#879) | Passed signed out; the signed-in look is the owner's |
| #2340 | A kept page past its five minutes is shown at once and renewed behind it (#720) | Passed; standing in for a server that gives no answer is proven: 24 Dec, 00:01 to 00:06 IST, /about 32 of 32 |
| #2345 | Home no longer shows for a moment before the opening logo (#666) | Passed in one filmed first visit on a phone size |
| #2352 | Four faults from the first "Errors today" list (#672) | One-filing company and results calendar passed; the next lists are the proof of the rest |

**Open:**

| PR | What | When |
|---|---|---|
| #2379 | The search panel's lists and tabs for screen readers (#918) | Live 24 Dec, 00:06 IST, and checked |
| #2383 | The browser extension's description, short enough for the Chrome Web Store (#677) | Live 24 Dec, 00:06 IST, and checked |
| #2373 | More room for visitors who share one address, a switch that is off; a count of refusals (#720) | Live 24 Dec, 00:06 IST, and checked |
| #2366 | The public figures a company page asks for, kept for a minute (#720) | Live 24 Dec, 00:06 IST, and checked from outside. Open: the owner's Cloudflare rule in `EDGE-CACHE.md`, outside market hours |
| #2476 | A deploy waits up to 15 minutes for its memory before it restarts the website in place (#720). Cause of the gaps of 24 Dec (5 and 2 minutes): 340 and 389 MB free, 400 needed | On main 24 Dec, 03:32 IST; works from the deploy after the one that brings it |
| #2357 | The weekly audit asks one page at a time (about 70 minutes), so it starts earlier on Mondays | 26 Dec, before Monday 28 Dec |
| #2152, #2159, #2369, #2370 | A page per fund house and per year of IPOs; related links; one address per page (#921, #917) | From 26 Dec, in this order; #2370 outside market hours |
| #2310 | Discover's theme pages; sectors and industries follow | From 26 Dec |
| #2278 | Moving the server to Mumbai: a page for the owner's decision, docs only (#670) | From 26 Dec |
| #2287 | Share pictures for each page type | From 26 Dec |
| #2329 | Plain links on home open inside the site from the first draw (#666) | From 26 Dec |
| #2380, #2425 | Waits between retries; one bar where there is only one shareholding filing | From 26 Dec |
| #2291, #2292, #2301 | Second backup, its encryption, the privacy notice's line (#667) | From 26 Dec, after the provider and key holders are chosen |

**Closed without merging:** #2274, a separate style sheet for home: measured twice, no gain a visitor would see. Removing unused style rules is on hold (23 Dec): nothing is removed without the owner's yes.

## A. Crawling and indexing (SEO)

| Item | Status | Next |
|---|---|---|
| robots.txt, AI crawlers allowed on public pages, crawl waste closed (#681) | Done | P12 checks monthly |
| Cloudflare lets AI crawlers and good bots through (P3) | Done 13 Dec | P12 |
| Sitemap, submitted to Google and Bing | Done (Success in Google, 11,426 pages, read 23 Dec; Bing last read it on 20 Dec, before the split, 11.4K pages, 0 errors) | |
| IndexNow (S4 part 1, #664) | Works: the whole backlog, about 11,400 addresses, accepted 22 Dec, 22:20 IST; the first run on the new sitemap sent 9 changed addresses (23 Dec, 07:48 IST) | Runs by itself, every three hours |
| Real `lastmod` dates (S4 part 2) | Live 23 Dec (#2116, #2303): 11,422 addresses, 11,128 dated, at most 9.7% on one day (82% before) | |
| Sitemap index by page type (S4 part 3) | Live 23 Dec (#2117): four parts, 11,426 addresses, none lost against the flat list; Google read all four on 23 Dec: 2,568, 5,849, 1,736 and 1,273 pages, Success, no errors | Bing shows the parts after its next read |
| Soft 404s on company pages not kept ready, 89 pages (#758) | Done; "Validate fix" started 22 Dec | Google's verdict, read in P12 |
| IPO pages 18–35 s for crawlers (#757) | Done; 5 server errors left, "Validate fix" started 22 Dec | Google's verdict, read in P12 |
| `/etfs/NIFTYBEES` slow during the memory spell | Indexing requested 22 Dec | P12 |
| `app.finlitventures.com` full copies (#706) | Done 23 Dec (#1760): pages answer 301 to the main site with path and query; the app addresses still answer | |
| Discovered, not indexed: 2,248 pages (2,365 on 18 Dec) | Being worked on | Links to every page (#921: #2140 live, #2152 and #2159 from 26 Dec), S4; P12 measures |
| Duplicates: 299 without a chosen address, 211 where Google chose another | First 25 of the 299 were CSV download links; kept out of search since 22 Dec (#2132, #2148) | P12 measures |
| Search Console's HTTPS note and sitemap error (P1-C) | Done 18 Dec (P1-E: not reproduced, closed) | |
| Old build files 404 after a deploy (#682) | Done | |
| Weekly live audit (`seo-audit.yml`, #915) | Done, runs weekly. Full run of 23 Dec, 21:35 to 22:43 IST, version a58483b: 0 errors, 0 warnings, 8 wording notes that all describe; 94 pages, 1,458 addresses all 200, company facts 40 of 40 | #2357 before the run of Monday 28 Dec |

## B. What each page says (on-page SEO and AEO)

| Item | Status | Next |
|---|---|---|
| Facts block on every company page (S3, #663) | Done 23 Dec (#1543, #2118): 40 of 40 random company pages carry it (38 needed; 32 on 22 Dec, 8 on 13 Dec) | The weekly audit prints the count |
| Each page's own text first, shorter shared block (S5, #665) | Done 13 Dec (#1622) | |
| Tool pages, `/methodology`, `/mcp` crawler page (S5) | Done | |
| Markdown copies of public pages (S10) | Done | |
| Home description and footer snippet (#755) | Done 20 Dec (#1708) | Read Google's snippet in P12 |
| Fund count 8,300+ fund plans (#756) | Done 20 Dec (#1709) | |
| Glossary live examples, learning paths (#786) | Live (#1762, #1771) | Bing citations compared at the end of January |
| Category hubs (M2: screener, research, funds, sectors, calculators) | Done through S5 (own text first on each hub) | P12 re-checks each hub's opening answer |
| Monthly data stories (Phase 6, #787) | Story 1 done 22 Dec (#1767) | One a month; the founder pitches (M7) |
| Hindi and other Indian languages (`hreflang`) | Later | After S3 to S6; one pilot section first |

## C. Trust for a finance site (E-E-A-T)

| Item | Status | Next |
|---|---|---|
| About, Contact, FAQ, Terms, Privacy, research disclosures | Done | |
| Editorial policy, corrections, data sources (S11, #679) | Done (#1768); indexing requested 22 Dec | |
| Terms of use name the old data provider after 20 Dec; Global Desk says two working days, Contact says one (#847) | Done | |
| Team page, named author and reviewer lines (S8, #784) | Founder | The team's names, roles and finance background, and who may be named; then code |
| Company identity (legal name, CIN, address) on Contact and in Organization data | Founder | FOUNDER-STEPS.md Step 4 |
| Privacy notice matching what runs now (L3, #689) | Founder (lawyer's read) | Launch pipeline |
| Describe, never advise, on every page | Done (tests guard it) | Kept in every task |
| Trustpilot business page | Later | After the lawyer's read (PROGRESS.md) |
| Third-party trust score: INITE Atlas 62/100, "found no clear information on how the platform handles user data" (quoted by Perplexity for "FinLit Ventures review" and "Is finlitventures.com legit?", 18 Dec) | Waits on the privacy notice (#689) | After the lawyer's read and the notice going live, ask INITE Atlas to re-read the site (browser prompt to follow) |

## D. Entity: Google and AI know what FinLit is

| Item | Status | Next |
|---|---|---|
| Organization data (name, alternateName, founder, area, contact, founding date) | Done; P13 (18 Dec) found 0 errors | |
| alternateName adds "finlitventures" (#755) | Done 20 Dec (#1708) | |
| sameAs: LinkedIn, Instagram, X, YouTube, Crunchbase | Done | |
| sameAs: Wellfound (#765) | Done 20 Dec (#1736) | |
| sameAs: Tracxn | Later | When Tracxn adds the profile (checked 25 Dec), then claim it |
| One description and the same links on every profile (P5 to P5-H) | Done 18 Dec | P12 re-checks |
| Wellfound live; About shown when logged out? | Done (live) | 25 Dec reminder checks the logged-out view |
| AlternativeTo listing | Later (in their review queue since 27 Nov; edit suggested 13 Dec) | P12 re-checks |
| Product Hunt (#788) | Pictures and texts ready (#1759) | Prompt P5-I from the founder's own account |
| SaaSworthy (free profile only through "Talk to Us") | Queued (browser) | A short contact message after Product Hunt; prompt to follow |
| G2 and Capterra | Not possible (B2B software only) | |
| Knowledge panel | Later (none yet, 18 Dec) | P12 checks; the founder claims it when one appears |
| Google auto-corrects "finlitventures" to another company's name; Bing ranks FinLit #6 for "FinLit" | Later | Grows with the entity signals above, outreach and mentions; P12 measures |
| Wikidata | Later | Only after independent press coverage |
| Extension icons and store pictures on the new logo (S9, #677) | Site download live 22 Dec, version 1.6.0 (#1763) | Chrome Web Store refused the package on 23 Dec: its description had 178 characters, 132 allowed. Corrected (#2383); the founder keeps the upload on hold until the evening of 25 Dec |
| Website pictures and videos on the 28 Nov logo or the retired FinLit IQ name (#849) | Nine clips recorded again (#2286 and #2316, live and checked) | Market events needs a member session: its own item |

## E. Named and cited by AI (GEO, AIO)

| Item | Status | Next |
|---|---|---|
| Crawler-readable text on every page | Done for S5 pages; companies in S3 | 20 Dec S3 check |
| AI panel, 60 questions in 7 tools (P9) | Done for December, 18 Dec (AI-PANEL.md; Copilot at Q1–Q20: signed-out chat is no longer offered) | January panel: the founder switches Copilot personalization off first; Copilot citations read monthly in Bing AI Performance (P12) |
| Outreach list from the cited pages (P10) | Done 13 Dec; sent to 6 sites (P10-B, P10-D) | **25 Dec reminder:** replies, comment approval, whether pages name FinLit |
| ValuePickr topic (P10-E part C) | Founder (waits for his sign-in) | Run P10-E part C when signed in |
| Quora answers (P11-C) and YouTube replies (P11-D) | Done 18 Dec | 25 Dec reminder checks replies |
| Reddit | Founder by hand (the browser assistant cannot open Reddit) | M6 guide |
| Honest comparison pages (M3, #785) | Founder (OK and a lawyer's read) | Then code |
| Press: data stories and a launch story (M7) | Later | After data story 1 (#787); the founder pitches |
| analyticsinsight.net editorial pitch (non-promotional only) | Queued (browser) | After data story 1 exists, as its pitch |
| AI crawler visits per bot per day | Done (Console > Monitoring) | |
| Bing AI citations (110, all glossary) | Measured 18 Dec | P12 compares after #786 |

## F. Agents (AXO)

| Item | Status | Next |
|---|---|---|
| MCP server, 21 read-only tools | Administrators only since 21 Dec 2026 (the owner, task #905) | The owner decides its plan |
| MCP Registry entry | Still active on 22 Dec, though the server is closed | Founder: withdraw it or leave it (`AI-ANSWERS-2026-12-22.md`) |
| MCP server's own text names what it holds (#678 part) | Merged 20 Dec (#1677) | On hold with the server: do not run P6 part A4 |
| Claude connectors directory | Approved, not published | On hold with the server: do not publish |
| ChatGPT apps directory (P6 part B) | On hold with the server | Do not upload |
| Every page type read as an AI crawler, scored, and the gaps closed (task #913) | Done 22 Dec | `AI-ANSWERS-2026-12-22.md` |
| Pages work without JavaScript | Done (S5) and S3 | |
| Labelled buttons and fields (accessibility tree) | Live, last part merged 22 Dec (#2226) | #671: one more live run on /learn and a company page |
| No bot challenge on public pages | Done (P3) | |

## G. Speed and the visit (SXO)

| Item | Status | Next |
|---|---|---|
| Home 4.5 s, company page 9.4 s and 184 requests (S6, #666) | Two of three aims met (#1773, #1792, #2134, #2304): company page 60 requests or fewer, layout shift under 0.1. Open: home under 2.5 s. Live on a slow phone, first visit, median of 5: home 3.7 s, company 2.7 s, glossary 2.8 s, fund 2.7 s, Screener 2.7 s; home 24 requests (81 before), company 59 (184 before) | Home: what is left is mostly the site's one style sheet; unused rules are removed only with the owner's yes. #2329 from 26 Dec; real visitors' figures in P12 |
| Real-visitor Core Web Vitals and error counts (L6, #672) | Live 22 Dec (#1786, #1801); the mail now goes out just after midnight (#2284) | Done 23 Dec: the first mail was received and a test report was counted; the first list's four faults are fixed in #2352 |
| Edge caching of public HTML (L7, #673) | On since 23 Dec, 06:27 IST: Cloudflare keeps public pages for 5 minutes; signed-in and private pages never | Done: about 0.35 s to the first byte before, 0.13 s now (`docs/launch-readiness/EDGE-CACHE.md`, #2332). Next: Cloudflare shows its last copy while the server does not answer |
| The first screen of 12 entry pages, signed out (#918) | Main faults fixed and live (#2143): `SXO-VISIT-2026-12-22.md` | #2328 and #2308 live and checked 23 Dec; #2379 (search panel, screen readers) live and checked 24 Dec: task done, small points for January in its last note |
| Server memory pressure and the deploy cut-off (#720) | Open (deploy work is held by another session) | Reported 18 Dec; on 23 Dec, about 07:06 IST, the site gave no answer for at least 1.5 minutes while a version was switched in. Search merges are timed so that no deploy falls between 09:00 and 15:30 IST. The same day, 12:06 IST: no answer for about 90 seconds, the website restarted by itself, cause not proven (memory work: #912); 15:46 to 15:48 IST: no answer for nearly two minutes during a version switch |
| Server in Mumbai (L4, #670) | Founder decision | |

## H. Images, video, social search

| Item | Status | Next |
|---|---|---|
| Large image previews, share image, banners | Done | |
| YouTube channel and description (P5-H) | Done 18 Dec | The team makes short "how to read" videos |
| Search Console platform properties: X, Instagram | Done | |
| Search Console property for the YouTube brand channel | Later (Google offers only channels linked to the signed-in account) | P12 re-checks |
| Article data with a named author | Later | S8 (#784) |

## I. Local listings
Google Business Profile, Bing Places and Apple Business Connect: not eligible (online-only business). Skipped.

## J. Measurement

| Item | Status | Next |
|---|---|---|
| Search Console and Bing baselines (P1-B, P2-B) | Done 18 Dec; Search Console read again 22 Dec (P1-F, P1-G) | P12 monthly |
| Structured data check (P13) | Done 18 Dec, all valid | P12 adds a quick re-check |
| GA4 after consent, own visit counter | Done | |
| Monthly check (P12) | Queued | **First run Monday 4 Jan 2027** (reminder set) |

## K. Domain, email and accounts

| Item | Status | Next |
|---|---|---|
| Auto-renew, transfer lock (P4 A, B) | Done 14 Dec | |
| 2-step logins | Founder decided no; not raised again | |
| DNSSEC (P4 part C) | Founder | Not signed yet (no DS record on 22 Dec); quiet window; the prompt is in `BROWSER-PROMPTS-2026-12.md` |
| SPF, DKIM, DMARC, security.txt, CAA | Done | |
| MTA-STS, TLS reports, BIMI | Later (BIMI needs a registered trademark) | |

## L. Launch pipeline items outside search (listed here so nothing is forgotten)

| Item | Status | Next |
|---|---|---|
| One-click unsubscribe on the five member mails (L2, #668) | Done 20 Dec (#1778) | These mails are switched off today; the headers are ready for when they are switched on |
| Privacy notice and terms drafts for the lawyer (L3, #669) | Done 20 Dec (#1828), marked DRAFT; live pages unchanged | The lawyer reads (#689) |
| Incident plan and Mumbai plan (L4, #670) | Incident plan merged (#1812; 9 gaps listed) | Mumbai: founder decision |
| Accessibility audit (L5, #671) | Last part merged 22 Dec | See F |
| Real-visitor speed and error counts (L6, #672) | Live 22 Dec | See G |
| Edge caching at Cloudflare (L7, #673) | Done 23 Dec | See G |
| A 1:1 bonus read as factor 1 in `normalize/events.py` (found by L9, #836) | Merged 20 Dec (#1843) | Run the read-only `scripts/bonus_factor_836.py` on the server |
| The canary compares FinEdge with FinEdge (found by L9, #837) | Done 20 Dec (#1847) | |
| Server alerts that reach a person (L8, #674) | Done 23 Dec: alerts by mail live (#2277), outside monitor every 5 minutes with its test mail received, server clock synchronized | None |
| Data checks: 20 companies against a second source, splits and bonuses, "last updated" (L9, #675) | Live 22 Dec (#1780) | First run 23 Dec, 09:19 IST, finished without an error. Its findings stand in Console > Data health: an administrator reads them |

## Dated steps (each has a reminder)

| When | What |
|---|---|
| 23 Dec | S3 re-measure (40 random company pages); #2117's live check; after 14:45 IST #2328, #2332 and #2334, then #2308 |
| 24 Dec, 00:10 IST | The errors mail's next run (#672) |
| 24 Dec, 18:00 IST | No more risky merges until the launch is over |
| 25 Dec | Launch. Outreach and listing follow-up (replies, commonmost comment, ValuePickr, Quora, Tracxn, Wellfound logged out) |
| From 26 Dec | #2152, #2159 and the rest of #921 |
| 4 Jan 2027 | P12 monthly check (Search Console, Bing, AI panel short run, profiles, structured data) |

## Waiting for the founder (in one place)
1. **Chrome Web Store:** upload version 1.6.0 (prompt given 22 Dec).
2. **Server watch (L8, #674):** done 23 Dec 2026 (alerts by mail, outside monitor, clock).
3. **P5-I, Product Hunt:** from the founder's own account.
4. **P10-E part C:** ValuePickr, after he signs in.
5. **P4 part C:** DNSSEC, in the quiet window.
6. **MCP server's plan:** and whether its Registry entry stays. Until then P6 stays on hold.
7. **S8 team facts:** names, roles and background, and who may be named.
8. **Company identity:** legal name, CIN and address.
9. **The OK and a lawyer's read** for comparison pages (M3) and the per-company DCF link, and the lawyer's read of the privacy notice (#689).
10. **The Mumbai move:** decide whether to plan it.
11. **Who posts and pitches:** Reddit, YouTube and press.
12. **Second backup (#667):** the provider and the two key holders, after 26 Dec.
13. **News sentiments:** it opens News & filings since #752. Does it stay its own tool on the home page (count of 44)? After the launch.
