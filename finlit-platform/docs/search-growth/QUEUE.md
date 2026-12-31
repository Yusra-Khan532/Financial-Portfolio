# Search queue: everything left, and who does it (updated 29 Dec 2026)

*Asked for on 18 Dec 2026: check the workspace and the repo, see whether all of the SEO, AEO, GEO, AIO, AXO and related work is done, and queue whatever is not so that nothing is left or forgotten. Workspace task #783. This file is the one list. It is kept up to date as items close; each item names its workspace task, pull request or browser prompt.*

The full map of what search and AI cover is `COVERAGE-2026-12.md` (12 Dec 2026). The plan is `PLAN.md`, the stage checklist is `PROGRESS.md`, and the browser prompts and their reports are `BROWSER-PROMPTS-2026-12.md`. This file says, for each item, where it stands on 29 Dec 2026, 17:00 IST, and what happens next. The website runs version 4a0b46d, live since 16:43 IST that day.

**The words, in one line each:**
- **SEO:** found and ranked in search results.
- **AEO:** chosen as the answer (featured snippets, AI Overviews).
- **GEO and AIO:** named and cited by AI assistants (ChatGPT, Gemini, Claude, Perplexity, Copilot).
- **AXO:** usable by AI agents (the MCP server, plain-HTML pages, labelled controls).
- **SXO:** the visit itself (speed, Core Web Vitals).
- Entity and trust are the base under all of them.

**Status words:**
- **Done:** live and checked. The date is the day it was checked.
- **In PR:** built, waiting for its checks or for its turn to merge.
- **Merged:** on main, not live or not checked yet.
- **Building:** a worker session is on it now.
- **Queued:** has a task and a turn, not started.
- **Founder:** waits for a fact, a decision or a click only the founder can give.
- **Later:** waits on something named.

## The owner's decisions of 27 Dec 2026
- **The opening logo stays on every page and gets faster.** Its look, movement and length do not change (#666, section G).
- **Changes to public profiles and listings are paused:** Edge Add-ons, SaaSHub, Product Hunt, LinkedIn's name, AlternativeTo and the rest of `LISTINGS.md`.
- **The phone version of the website is separate work,** in its own group of chats. The search side only gives it rules (#783, notes of 23 Dec) and checks a page type before it goes live, if asked.
- **The founder and the five co-founders are named in public** (#784, section C).

## How the work runs
- **Code:** one workspace task, one pull request; built by the worker sessions; read in full and merged by the coordinator when the checks are green, after the owner's word. No deploy in market hours (09:15 to 15:30 IST); disruptive steps only from 21:30 to 23:00 IST.
- **Live check:** every part is checked on the live site before its task is set to done.
- **Browser work:** prompts in `BROWSER-PROMPTS-2026-12.md` and `LISTINGS.md`, one copy block each; the founder's side runs them and pastes the FINAL REPORT back; each report is recorded under its prompt.

## A. Crawling and indexing (SEO)

| Item | Status | Next |
|---|---|---|
| robots.txt, AI crawlers allowed on public pages, crawl waste closed (#681, PR #1524) | Done 13 Dec | P12 checks monthly |
| Cloudflare lets AI crawlers and good bots through (P3) | Done 13 Dec | P12 |
| Sitemap, submitted to Google and Bing | Done 23 Dec: Success in Google, 11,426 pages; Bing last read it on 20 Dec, before the split, 11.4K pages, 0 errors | |
| IndexNow (#664; PR #1619, #2228) | Done 23 Dec: the backlog of about 11,400 addresses accepted 22 Dec, the first run on the new sitemap sent 9 | Runs by itself, every three hours |
| Real `lastmod` dates (#664; PR #2116, #2303) | Done 23 Dec: 11,128 of 11,422 addresses dated, at most 9.7% on one day (82% before) | |
| A day for the 19 new or changed glossary pages without one (#664, PR #2883) | Done 29 Dec: 1,287 glossary pages in the sitemap, none without a day | |
| Sitemap index by page type (#664; PR #2117) | Done 23 Dec: Google read all four parts, Success, no errors | Bing shows the parts after its next read |
| Company pages not kept ready: 86 soft 404s (#758; PR #1735, #2123) | Done 22 Dec; "Validate fix" started that day | 3 Jan: Google's count |
| IPO pages 18 to 35 s for crawlers (#757; PR #1713) | Done 22 Dec: about half a second; "Validate fix" started for the 5 server errors left | 3 Jan: Google's count |
| `/etfs/NIFTYBEES` slow during the memory spell | Done 22 Dec: indexing requested | P12 |
| `app.finlitventures.com` full copies (#706, PR #1760) | Done 23 Dec: pages answer 301 to the main site with path and query | January: have the pages of that host left the index? |
| Links to every page of the sitemap (#921; PR #2140, #2152, #2159, #2369, #2310, #2659, #2747, #2768) | Done 28 Dec: 11 of the 17 newest Discover pages were not opened one by one; a test walks the links from home | |
| Discovered, not indexed: 2,248 pages on 22 Dec (2,365 on 18 Dec) | Later | 3 Jan: read by page type, now that every page has links |
| One address per page (#917; PR #2132, #2148, #2370) | Done 26 Dec | 3 Jan: the 228 pages where Google chose another address (211 on 22 Dec) and the 299 without a chosen one |
| Pages keep their text when the data is slow or refused (#922, PR #2154) | Done 22 Dec, again 27 Dec; "Validate fix" started in Search Console on 27 Dec | |
| Fund pages say plan and option in title, heading and description (#922) | In PR #2815, read and approved in substance | Main brought in, pictures of the new heading to the owner, then live |
| Investor pages: the list kept for crawlers, the investor's own name (#915; PR #2119, #2313) | Done 23 Dec | |
| Whole fund and glossary names in search titles (#915, PR #2662) | Done 26 Dec, eight pages | |
| A changed symbol leads to the company's one page (#932, PR #2667) | Done 28 Dec: all 17 old addresses answer one 301 | In a few weeks: have they left the index? |
| Screener counts a company with a changed symbol once (#933, PR #2670) | Done 28 Dec: 5,628 companies | |
| The same rule on every list: a page counts as ready only with a stored report (#949) | Building: tested on 27 Dec, not pushed | After PR #2835 |
| Members' saved old symbols moved to the current one (#934, draft PR #2671) | Founder: said yes on 27 Dec, and to tell members afterwards. That day's count on the server found no saved old symbol | Count once more now that #932 is live. If it is still 0, close the task |
| A company that no longer trades is not called "a listed Indian company" (#939) | In PR #2924 | Founder: before and after pictures are with the owner, the yes is open |
| A BSE code opens the company's page, one 301 (#943) | Building: a tested change is kept on the task, not pushed | After #939, together with the accessibility faults (section F) |
| Rights entitlements without a market value, `/pricing` to `/plans`, IPOs of one name told apart (#948) | In PR #2844, draft | After #2815 |
| Companies without a report say what FinLit does hold (#948) | In PR #2845, draft | After #2815 |
| Search Console's HTTPS note and sitemap error (P1-C) | Done 18 Dec (P1-E: not reproduced) | |
| Old build files 404 after a deploy (#682, PR #1525) | Done 13 Dec | |
| Weekly live audit (`seo-audit.yml`, #915; PR #2357) | Done 28 Dec: 0 errors, 1 warning, 1,732 addresses, none reported broken; facts block on 39 of 40 company pages (38 needed) | The one warning is #953, the next line |
| A company page with an empty stored report says why it has no figures (#953) | In PR #2898 | Next group, after the owner's yes |

## B. What each page says (on-page SEO and AEO)

| Item | Status | Next |
|---|---|---|
| Facts block on every company page (S3, #663; PR #1543, #2118) | Done 23 Dec: 40 of 40 random pages (38 needed) | The weekly audit prints the count |
| Each page's own text first, shorter shared block (S5, #665; PR #1622) | Done 13 Dec | |
| Tool pages, `/methodology`, `/mcp` crawler page (S5, #665) | Done 13 Dec; `/mcp` is for administrators since 21 Dec (section F) | |
| Category hubs (M2: screener, research, funds, sectors, calculators; S5) | Done 13 Dec | P12 re-checks each hub's opening answer |
| Markdown copies of public pages (S10, #678; PR #1595) | Done 27 Dec | |
| Title and description stay as the server sent them (PR #2647, #2648) | Done 26 Dec, again 28 Dec on six pages | |
| Discover's themes, sectors, industries, list views, filing groups and call topics have their own words (#913; PR #2310, #2659, #2747) | Done 26, 27 and 28 Dec | |
| Home description and footer snippet (#755, PR #1708) | Done 22 Dec | Read Google's snippet in P12 |
| Home's server text says first what FinLit Ventures is (#666) | In PR #2802, read; today's main brought in, checks running | Next group, after the owner's yes; then one look at the live text |
| Fund count 8,300+ fund plans (#756, PR #1709) | Done 22 Dec | Read again before each launch post |
| Glossary live examples, learning paths (#786; PR #1762, #1771) | Done 27 Dec | End of January: Bing citations against the 110 of December |
| Data story 1 (Phase 6, #787; PR #1767, #2115) | Done 22 Dec | |
| Monthly data stories from January | Founder | The OK for the January story (proposed on #787, 22 Dec); the founder pitches (M7) |
| 33 Learn headings that could say more clearly what the page answers; 117 very short glossary terms | Later: small ideas from the survey (#948), no date | |
| Hindi and other Indian languages (`hreflang`) | Later | One pilot section first |

## C. Trust for a finance site (E-E-A-T)

| Item | Status | Next |
|---|---|---|
| About, Contact, FAQ, Terms, Privacy, research disclosures | Done 12 Dec | |
| Editorial policy, corrections, data sources (S11, #679; PR #1768) | Done 22 Dec; indexing requested that day | |
| Terms of use without the old data provider; one reply promise (#847, PR #1862) | Done 22 Dec | |
| The founder and the five co-founders on `/about` and in the home page's data; four questions about the company; `/team` leads to `/about` (S8, #784; PR #2776, #2788) | Done 28 Dec | |
| Author and reviewer lines on articles (S8, #784) | Founder | Who writes and who reviews them; then code |
| Company identity (legal name, CIN, address) on Contact and in Organization data | Founder | FOUNDER-STEPS.md Step 4 |
| Privacy notice matches what runs now (#689; PR #2163, #2676) | Done 27 Dec | |
| The lawyer's read of the privacy notice and terms (drafts: #669, PR #1828, on main 22 Dec) | Founder | The three draft files go to the lawyer |
| Describe, never advise, on every page | Done (tests guard it) | Kept in every task |
| Trustpilot business page | Later | After the lawyer's read |
| Third-party trust score: INITE Atlas 62/100, "found no clear information on how the platform handles user data" (quoted by Perplexity, 18 Dec) | Later | After the lawyer's read, ask INITE Atlas to read the site again (browser prompt to follow) |

## D. Entity: Google and AI know what FinLit is

| Item | Status | Next |
|---|---|---|
| Organization data (name, alternateName, founder, area, contact, founding date) | Done 18 Dec (P13: 0 errors) | |
| alternateName "finlitventures" (#755, PR #1708) | Done 22 Dec | |
| sameAs: LinkedIn, Instagram, X, YouTube, Crunchbase | Done 18 Dec | |
| sameAs: Wellfound (#765, PR #1736) | Done 22 Dec | |
| One description and the same links on every profile (P5 to P5-H) | Done 18 Dec | P12 re-checks |
| Wellfound: live, About readable when signed out | Done 25 Dec | The founder's side reports the founders' names added on 27 Dec; not read by us yet |
| Tracxn | Later: profile claimed and approved; three edit requests are open with Tracxn since 27 Dec | When Tracxn answers: look at the public profile, then add it to sameAs |
| AlternativeTo | Later: paused by the owner; in their queue since 27 Nov, a refusal is likely (`LISTINGS.md`) | |
| Product Hunt (#788; PR #1759) | Later: paused by the owner. Pictures and texts have been on main since 20 Dec | Prompt P5-I from the founder's own account when the pause ends |
| Edge Add-ons, SaaSHub, SaaSworthy and the other sites of `LISTINGS.md` | Later: paused by the owner | |
| G2 and Capterra | Not possible (B2B software only) | |
| Knowledge panel | Later (none on 18 Dec) | P12 checks; the founder claims it when one appears |
| Google auto-corrects "finlitventures" to another company's name; Bing ranks FinLit #6 for "FinLit" | Later | Grows with the entity signals above, outreach and mentions; P12 measures |
| Wikidata | Later | Only after independent press coverage |
| Browser extension 1.6.0 on the new logo in the Chrome Web Store (S9, #677; PR #1763, #2383) | Done 27 Dec | |
| Old versions of the extension are told about the update (#950, PR #2872) | Done 27 Dec, with a simulated older version | |
| Website pictures and videos on the current logo (#849; PR #2125, #2286, #2316, #2881) | Done 29 Dec, the last clip too | |
| Old brand files and pictures with the old logo that no page shows (#849: 8 and 117) | Founder | Remove them or keep them; nothing is deleted without a yes |

## E. Named and cited by AI (GEO, AIO)

| Item | Status | Next |
|---|---|---|
| Crawler-readable text on every page (S3, S5) | Done 23 Dec | |
| AI panel, 60 questions in 7 tools (P9) | Done 18 Dec (AI-PANEL.md; Copilot at Q1–Q20: signed-out chat is no longer offered) | January panel: the founder switches Copilot personalization off first |
| Outreach list from the cited pages (P10) | Done 13 Dec; sent to 6 sites (P10-B, P10-D) | Replies, comment approval and mentions: the follow-up of 25 Dec is not recorded, so it moves to P12 |
| ValuePickr topic (P10-E part C) | Founder (waits for their sign-in) | Run P10-E part C when signed in |
| Quora answers (P11-C) and YouTube replies (P11-D) | Done 18 Dec | Whether they show when signed out: not recorded, moves to P12 |
| Reddit | Founder by hand (the browser assistant cannot open Reddit) | M6 guide |
| Honest comparison pages (M3, #785) | Founder (OK and a lawyer's read) | Then code |
| Press: data stories and a launch story (M7) | Founder | Story 1 is ready to pitch |
| analyticsinsight.net editorial pitch (non-promotional only) | Queued (browser) | Story 1 is its pitch |
| AI crawler visits per bot per day (#678) | Done 27 Dec (Console > Monitoring) | |
| Bing AI citations (110, all glossary) | Measured 18 Dec | Compared at the end of January (section B) |

## F. Agents (AXO)

| Item | Status | Next |
|---|---|---|
| MCP server, 21 read-only tools, for administrators only (#905, PR #1976) | Done 21 Dec | Founder: its plan |
| MCP Registry entry | Founder: still active on 22 Dec, though the server is closed | Withdraw it or leave it (`AI-ANSWERS-2026-12-22.md`) |
| MCP server's own text names what it holds (#678, PR #1677) | Merged 20 Dec; on hold with the server | Do not run P6 part A4 |
| Claude connectors directory | Later: approved, not published; on hold with the server | Do not publish |
| ChatGPT apps directory (P6 part B) | Later: on hold with the server | Do not upload |
| Every page type read as an AI crawler, scored, and the gaps closed (#913; PR #2124, #2137) | Done 22 Dec (`AI-ANSWERS-2026-12-22.md`) | |
| Pages work without JavaScript (S5, S3; PR #2658) | Done 26 Dec: the logo no longer covers the text when scripts are off | |
| Labelled buttons and fields (L5, #671; PR #1795, #2126, #2226) | Done 22 Dec: 0 faults on the pages looked at | A person with a screen reader tries sign-in, the screener and FinLit AI once |
| Seven accessibility faults on the company page (#913) | Building: a tested change is kept on the task, not pushed | Together with #943 |
| No bot challenge on public pages (P3) | Done 13 Dec | |

## G. Speed and the visit (SXO)

| Item | Status | Next |
|---|---|---|
| Company page: 60 requests or fewer, layout shift under 0.1 (S6, #666; PR #1792, #2134) | Done 23 Dec: 59 requests (184 before) | |
| Home: links open inside the site from the first moment (#666, PR #2329) | Done 26 Dec | |
| Home no longer flashes up before the logo (#666, PR #2345) | Done 23 Dec | |
| Fund page: nothing moves when late parts arrive (#666, PR #2674) | Done 27 Dec: layout shift 0 to 0.017 | |
| Home's main picture under 2.5 s on a slow phone (#666; PR #1773, #2304, #2656) | Open: 3.40 s on 29 Dec, median of three live loads (3.45 s on 26 Dec) | Unlikely while the logo opens the page, which is the owner's choice; real visitors' figures in P12 |
| The opening logo on screen sooner (#666) | In PR #2799, draft, approved: 0.4 s instead of 1.8 to 2.4 s in the lab, slow phone; tried on the main of 29 Dec | An evening of its own, then a few live loads against 2.35 s for home (29 Dec) |
| The page sooner behind the logo (#666) | In PR #2855, draft, approved in substance: 0.12 to 0.39 s in the lab, slow phone; tried on the main of 29 Dec | After #2799: main brought in, measured again |
| Text in place of the second, loading logo (#666) | Founder: a visible change, measured with pictures | Yes or no |
| Company, fund, IPO, Glossary, Learn and home pages opening with their text instead of the logo (#666; PR #2751, #2757, #2766, #2783) | Not wanted by the owner, 27 Dec; the four drafts are not merged | |
| Real-visitor Core Web Vitals and error counts (L6, #672; PR #1786, #1801, #2284) | Done 23 Dec: the first mail was received | |
| Faults from the first "Errors today" list (#672; PR #2352, #2380, #2425) | Done 26 Dec; the longer wait after a busy answer (#2380) rests on its tests | |
| Edge caching of public HTML (L7, #673; PR #2128, #2340) | Done 24 Dec: first byte about 0.13 s (0.35 s before); a kept page stays up while the server gives no answer | |
| Public figures kept for a minute at Cloudflare, link tags dropped (#720, PR #2366) | Done 27 Dec, both rules | |
| Room for visitors who share one address, a count of refusals (#720, PR #2373) | Done 24 Dec; the switch is off | |
| The website's gaps while a version is switched in (#720; PR #2476) | In PR #2594: #2476 is live since 24 Dec and helped, but gaps of one to two minutes came again that day | Quiet window. #2598, which it waited for, is live since 28 Dec |
| Memory on the 2 GB server (#912) | Building, by its own chat: the next trial is planned for 29 Dec, 21:30 to 23:00 IST | |
| Page memory and the ETF list on the server (#920, PR #2146) | Done 27 Dec | |
| The first screen of 12 entry pages, signed out (#918; PR #2143, #2308, #2328, #2379) | Done 24 Dec (`SXO-VISIT-2026-12-22.md`) | January: six small points in the task's last note |
| Table headings stand over their columns while scrolling (#947) | In PR #2917 | Next group, after the owner's yes |
| Search shows the same Prism score as the company page (#879, PR #2337) | Done 27 Dec, signed in and out | |
| Dashboard tiles say when results or prices could not be loaded (PR #2334) | Merged 23 Dec, live; tests only, as it needs a signed-in member | |

## H. Images, video, social search

| Item | Status | Next |
|---|---|---|
| Large image previews, share image, banners (#661) | Done 13 Dec | |
| A share picture of its own for company, fund, glossary, Learn, ETF, IPO and investor pages (#919; PR #2131, #2287, #2655) | Done 26 Dec | An image sitemap was decided against, 26 Dec |
| YouTube channel and description (P5-H) | Done 18 Dec | The team makes short "how to read" videos |
| Search Console platform properties: X, Instagram | Done 13 Dec | |
| Search Console property for the YouTube brand channel | Later (Google offers only channels linked to the signed-in account) | P12 re-checks |
| Article data with a named author | Later | After the author lines (section C) |

## I. Local listings
Google Business Profile, Bing Places and Apple Business Connect: not eligible (online-only business). Skipped.

## J. Measurement

| Item | Status | Next |
|---|---|---|
| Search Console and Bing baselines (P1-B, P2-B) | Done 18 Dec; Search Console read again 22 Dec (P1-F, P1-G) | P12 monthly |
| Structured data check (P13) | Done 18 Dec, all valid | P12 adds a quick re-check |
| GA4 after consent (#685, PR #1540), own visit counter | Done 13 Dec | |
| Monthly check (P12) | Queued | **First run Monday 4 Jan 2027** (reminder set) |

## K. Domain, email and accounts

| Item | Status | Next |
|---|---|---|
| Auto-renew, transfer lock (P4 A, B) | Done 14 Dec | |
| 2-step logins | Founder decided no; not raised again | |
| DNSSEC (P4 part C) | Founder: not signed on 22 Dec, not looked at since | Quiet window; the prompt is in `BROWSER-PROMPTS-2026-12.md` |
| SPF, DKIM, DMARC, security.txt, CAA | Done 12 Dec | |
| MTA-STS, TLS reports, BIMI | Later (BIMI needs a registered trademark) | |

## L. Launch pipeline and data items (listed here so nothing is forgotten)

| Item | Status | Next |
|---|---|---|
| Backups in another region and a monthly restore test (L1, #667; PR #2291, #2292, #2301) | Founder: all three merged 25 Dec, switched off | The provider and who holds the keys; the privacy notice names the place before the first upload |
| One-click unsubscribe on the five member mails (L2, #668; PR #1778) | Done 22 Dec; these mails are switched off, so no real mail was seen | |
| Incident plan (L4, #670; PR #1812) | Done 27 Dec, on main | Founder: the names in it, and the 180 days of logs |
| Server in Mumbai (L4, #670; PR #2278) | Founder: the decision page is on main | Decide on the move and on the hosting account's paid plan by the end of February 2027 |
| Server alerts that reach a person (L8, #674; PR #2277) | Done 23 Dec | |
| Data checks: 20 companies against a second source, splits and bonuses, "last updated" (L9, #675; PR #1780, #2750, #2770) | Merged: live on the website 28 Dec; no result of the nightly run with them is recorded on the task yet | Read the result in Console > Data health and follow up any wrong figure |
| A 1:1 bonus read as factor 1 (#836, PR #1843) | Merged, live since 22 Dec | Run the read-only `scripts/bonus_factor_836.py` on the server |
| The canary compares with the exchange's own close (#837, PR #1847) | Done 22 Dec | |
| News & filings with News sentiments merged in (#752, PR #1761) | Merged 18 Dec; the task is still open on the workspace | Founder: does News sentiments stay its own tool on the home page? |
| IPO pages filled again (#931; PR #2663, #2744) | Done 28 Dec: no issue stays closed after its listing day, 0 of 195 with a wrong times-subscribed figure | |
| A holiday's price file no longer counts as that day: IPOs with a wrong day of their last close (#952) | In PR #2918 | Next group, after the owner's yes |
| A second share keeps its own NSE and BSE code (#936; PR #2672, #2746) | Merged: prices, codes, charts and ISINs of all three shares are right (28 and 29 Dec) | Closes with #956, the next line |
| Companies with two share classes are judged on all their shares (#956) | In PR #2919 | Next group, after the owner's yes |
| Ordinary shares missing from the company list, and new companies after 22 January (#955) | In PR #2920 | Next group, after #2919 |
| Old prices of GATECH that are GATECHDVR's (#954) | In PR #2902, draft: prepared, not run | Founder: a yes of its own, as it writes stored prices |
| Market value after a bonus or split (#935; PR #2737, #2738, #2782, #2820) | Done 28 Dec: all six reports rebuilt on the settled share count | Every settled share count is read again by 20 March 2027 |
| Figures per old share after a bonus or split, and no day change over it (#935; PR #2793, #2808) | Merged: live 29 Dec, no live check recorded yet | |
| Value per share and the nightly checks on the settled share count (#935) | In PR #2835 | |
| The settled share count in the Prism report (#935) | In PR #2842 | |
| Revenue is never a company's other income (#940, PR #2767) | Merged: live 29 Dec, no live check recorded yet. Some companies show a dash until their next rebuild | Corrected reports rebuilt by 10 January |
| The second source's total income is never shown as Revenue (#944, PR #2817) | Merged: live 29 Dec, no live check recorded yet | The same rebuild |
| Banks' exceptional items (#941) | In PR #2796, approved | Its place: after #944, which is live now; the banks are rebuilt only with the owner's yes |
| The official closing price after the close (#942) | Building: a false fall in the charts of two companies is corrected in PR #2891, live 29 Dec, no live check recorded yet. The closing price itself is planned, not built | #2598, which it waited for, is live since 28 Dec |
| Prism's quarters from the second source (#945, PR #2780) | Merged: the look-only count is on main, 29 Dec | Run it on the server; its result decides |
| Filings of companies listed only on BSE are missing for October, November and after 10 December (#946, PR #2882) | Merged: live 29 Dec; it says up to which day they are held and alarms when they stop, no live check recorded yet | One look on the server. Founder, before 22 January 2027: where these filings come from in future |

## Dated steps

| When | What |
|---|---|
| 30 Dec, after 15:30 IST at the earliest | The next group, with the owner's yes: #2917, #2918, #2802, #2919, #2920, #2898 |
| Still without a date | #2799 on an evening of its own, then #2855; #2594 in the quiet window |
| 3 Jan 2027 | Search Console: other address chosen by Google, soft 404s, server errors, discovered but not indexed |
| 4 Jan 2027 | P12 monthly check (Search Console, Bing, AI panel short run, profiles, structured data), with the follow-up that was due on 25 Dec |
| 10 Jan 2027 | The rebuild for #940 and #944 finished |
| 22 Jan 2027 | The present data provider's service ends (#935, #942, #946) |
| End of January 2027 | Bing's citations against 110 |
| End of February 2027 | Mumbai and the hosting account's plan |
| 20 March 2027 | Settled share counts read again (#935) |

## Waiting for the founder (in one place; the item itself stands in its section)
1. **#666:** text in place of the second logo (G).
2. **The next group:** a yes for the pull requests named "after the owner's yes"; pictures of #939; a yes of its own for #954.
3. **#784:** who writes and who reviews the articles (C).
4. **Company identity:** legal name, CIN and address (C).
5. **The lawyer's read:** privacy notice and terms (C), comparison pages (#785, E) and the per-company DCF link (`PROGRESS.md`).
6. **MCP server:** its plan, and whether the Registry entry stays (F).
7. **#667:** the provider for the second backup and the key holders (L).
8. **Mumbai, the hosting account's plan, the names in the incident plan** (L).
9. **#946:** where BSE filings come from in future, before 22 January (L).
10. **#941:** the yes for rebuilding the banks, once it is live (L).
11. **ValuePickr:** sign in for P10-E part C (E). **DNSSEC:** P4 part C, quiet window (K).
12. **Who posts and pitches:** Reddit, YouTube and press (E, H); the January data story (B).
13. **#849:** the old picture files (D). **#752:** News sentiments on the home page (L).

## Closed without merging, and on hold
- **PR #2274,** a style sheet of its own for home: measured twice, no gain a visitor would see.
- **Removing unused style rules:** on hold since 23 Dec; nothing is removed without the owner's yes.

## Smaller finished parts without a line above
Live by 23 Dec 2026, 16:13 IST: PR #2145 (the performance page), #2232 (page questions and Seasonality), #2283 (company logos keep their tile), #2332 (filing titles show ₹ and &, #849).
