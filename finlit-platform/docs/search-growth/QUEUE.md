# Search queue: everything left, and who does it (18 Dec 2026)

*Asked by Pranjal Jain on 18 Dec 2026: check the workspace and the repo, see whether all of the SEO, AEO, GEO, AIO, AXO and related work is done, and queue whatever is not so that nothing is left or forgotten. Workspace task #783. This file is the one list. It is kept up to date as items close; each item names its workspace task, pull request or browser prompt.*

The full map of what search and AI cover is `COVERAGE-2026-12.md` (12 Dec 2026). The plan is `PLAN.md`, the stage checklist is `PROGRESS.md`, and the browser prompts and their reports are `BROWSER-PROMPTS-2026-12.md`. This file says, for each item, where it stands on 18 Dec 2026 and what happens next.

**The words, in one line each:**
- **SEO:** found and ranked in search results.
- **AEO:** chosen as the answer (featured snippets, AI Overviews).
- **GEO and AIO:** named and cited by AI assistants (ChatGPT, Gemini, Claude, Perplexity, Copilot).
- **AXO:** usable by AI agents (the MCP server, plain-HTML pages, labelled controls).
- **SXO:** the visit itself (speed, Core Web Vitals).
- Entity and trust are the base under all of them.

**Status words:**
- **Done:** live and checked.
- **In PR:** built, CI green, waiting for the quiet window.
- **Building:** a worker session is on it now.
- **Queued:** has a task and a turn, not started.
- **Founder:** waits for a fact, a decision or a click only the founder can give.
- **Later:** waits on something named.

## How the work runs (18 Dec 2026)

- **Code:**
  - one workspace task, one pull request;
  - built by the coordinator session and six worker sessions (one task each, listed below);
  - merged only by the coordinator, in the quiet window 21:30–23:00 IST, after a server health check.
- **Browser work:**
  - prompts in `BROWSER-PROMPTS-2026-12.md`, one copy block each;
  - the founder runs them and pastes the FINAL REPORT back;
  - each report is recorded under its prompt.
- **Blocked right now:** deploys.
  - On 18 Dec the server was short of memory, and every automatic deploy was cut off after 45 minutes during its pre-deploy backup (task #720).
  - Until that is fixed, merged work does not reach the live site, so the window check moves merges to the next day.

**Worker sessions started 18 Dec 2026, about 12:37 IST:**

| Task | Worker session | What | PR (13:45 IST check) |
|---|---|---|---|
| #677 S9, then #672 | `session_01RdUi2nuK33QvCNNRUCEzrZ` | Extension and store pictures on the new logo; then real-visitor speed and error counts | #1763 green (b833350a, all 15 checks); #672: #1786 (Web Vitals) green ff32bca4; #1801 (errors today and the daily mail) green 4994f3c2 |
| #679 S11 | `session_01RdUi2mwuXU5qb9xrZ5KLmG` | `/editorial-policy`, `/corrections`, `/data-sources` | #1768 green (d65e1534) but the gate job; FinLit AI page list fixed |
| #666 S6 | `session_01RdUi2ogmWFr4dntazXJPFp` | Speed: home page, then the company page; next the style sheet split | #1773 (home 3.98 s to 2.94 s), #1792 (company page 71 to 60 requests, layout shift 0.232 to 0.009, green), #1819 (critical CSS per page, build-time with a safe fallback); #1773 and #1819 green but the gate job |
| #786 | `session_01RdUi2oXmn6MKYTD2bSTJJ2` | Live company examples on glossary terms; learning paths | #1762 (examples) green 05466258, merge first; #1771 (paths) green ee44c7fe, merge after #1762 |
| #788, #787 | `session_01RdUi2ovJbfSHXVXHoZjUh9` | Product Hunt pictures and texts; data story 1 | #1759 (Product Hunt, docs only) green 6ca6ad66; #1767 (data story) green; #1780 (L9 data checks) CI running |
| #706, then #671 | `session_01RdUi2mwN38Wu8gNHmdDVhg` | `app.finlitventures.com` pages 301 to the main site; then the accessibility audit | #1760 green 9df0c550 (live checks in the PR; signed-in members on the app host sign in again once); #671: stacked #1784 (audit tool), #1795 (shell), #1797 (SIP), #1799 (plans), #1806 (company, screener, fund), #1811 (heading order, landmarks), merge in that order; 13 of 15 pages clean (open: home Video badge, FAQ summary link, both recorded); accessibility check blocks PRs only, not deploys |

Every worker PR is merged by the coordinator in the 21:30 to 23:00 IST window, after its CI is green and its diff is reviewed.

## A. Crawling and indexing (SEO)

| Item | Status | Next |
|---|---|---|
| robots.txt, AI crawlers allowed on public pages, crawl waste closed (#681) | Done | P12 checks monthly |
| Cloudflare lets AI crawlers and good bots through (P3) | Done 13 Dec | P12 |
| Sitemap, submitted to Google and Bing | Done (Success, 11,379 pages, read 17 Dec) | |
| IndexNow (S4 part 1, #664) | In PR #1619 | Merge in the window; check the key file and the first run |
| Real `lastmod` dates (S4 part 2) | Built, branch `claude/s4-lastmod` | PR after part 1 is live, next window |
| Sitemap index by page type (S4 part 3) | Built, branch `claude/s4-index` | PR after part 2 is live |
| Soft 404s on company pages not kept ready, 86 pages (#758) | In PR #1735 | After live: Test live URL on `/stocks/539149`, then "Validate fix" in Search Console |
| IPO pages 18–35 s for crawlers, 21 server errors (#757) | In PR #1713 | After live: "Validate fix" on Server error (5xx) |
| `/etfs/NIFTYBEES` slow during the memory spell | Founder | Request indexing once the server is healthy (prompt given after the window) |
| `app.finlitventures.com` full copies (#706) | In PR #1760 (green) | Merge in the window; 301 checks on 3 pages, 200 on /api/health, /.well-known/mcp.json, /sw.js |
| Discovered, not indexed: 2,365 pages | Later | S4 parts 1–3 and S3 address it; P12 measures |
| Search Console's HTTPS note and sitemap error (P1-C) | Done 18 Dec (P1-E: not reproduced, closed) | |
| Old build files 404 after a deploy (#682) | Done | |
| Weekly live audit (`seo-audit.yml`) | Done, runs weekly | |

## B. What each page says (on-page SEO and AEO)

| Item | Status | Next |
|---|---|---|
| Facts block on every company page (S3, #663) | Parts 1 and 2 live 13 Dec | **20 Dec:** re-measure 40 random pages with `seo_audit.py`; build what is left (reminder set) |
| Each page's own text first, shorter shared block (S5, #665) | Done 13 Dec; the record is PR #1622 | Merge #1622 in the window |
| Tool pages, `/methodology`, `/mcp` crawler page (S5) | Done | |
| Markdown copies of public pages (S10) | Done | |
| Home description and footer snippet (#755) | In PR #1708 | Merge; check Google's snippet in about 2 weeks |
| Fund count 8,300+ fund plans (#756) | In PR #1709 | Merge |
| Glossary live examples, learning paths (#786) | Building | Worker 4 |
| Category hubs (M2: screener, research, funds, sectors, calculators) | Done through S5 (own text first on each hub) | P12 re-checks each hub's opening answer |
| Monthly data stories (Phase 6, #787) | Building (story 1) | Then one a month, founder pitches (M7) |
| Hindi and other Indian languages (`hreflang`) | Later | After S3 to S6; one pilot section first |

## C. Trust for a finance site (E-E-A-T)

| Item | Status | Next |
|---|---|---|
| About, Contact, FAQ, Terms, Privacy, research disclosures | Done | |
| Editorial policy, corrections, data sources (S11, #679) | In PR #1768 (green) | Merge; live checks; seo_audit after-measure |
| Terms of use name the old data provider after 20 Dec; Global Desk says two working days, Contact says one (#847) | Building (worker 2) | One PR, wording pinned by tests |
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
| alternateName adds "finlitventures" (#755) | In PR #1708 | Merge |
| sameAs: LinkedIn, Instagram, X, YouTube, Crunchbase | Done | |
| sameAs: Wellfound (#765) | In PR #1736 | Merge |
| sameAs: Tracxn | Later | When Tracxn adds the profile (checked 25 Dec), then claim it |
| One description and the same links on every profile (P5 to P5-H) | Done 18 Dec | P12 re-checks |
| Wellfound live; About shown when logged out? | Done (live) | 25 Dec reminder checks the logged-out view |
| AlternativeTo listing | Later (in their review queue since 27 Nov; edit suggested 13 Dec) | P12 re-checks |
| Product Hunt (#788) | Building (pictures and texts) | Then prompt P5-I from the founder's own account |
| SaaSworthy (free profile only through "Talk to Us") | Queued (browser) | A short contact message after Product Hunt; prompt to follow |
| G2 and Capterra | Not possible (B2B software only) | |
| Knowledge panel | Later (none yet, 18 Dec) | P12 checks; the founder claims it when one appears |
| Google auto-corrects "finlitventures" to another company's name; Bing ranks FinLit #6 for "FinLit" | Later | Grows with the entity signals above, outreach and mentions; P12 measures |
| Wikidata | Later | Only after independent press coverage |
| Extension icons and store pictures on the new logo (S9, #677) | In PR #1763 (green) | After merge: check the site download says version 1.6.0, then the founder runs prompt P7 (`P7-CHROME-STORE.md`) |
| Website pictures still on the 28 Nov logo and the retired FinLit IQ name (landing tools extension picture; the golive clip and poster), task #849 | Building (worker 1): every picture and video frame checked, replaced in place at the same name, size and format | One PR |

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
| MCP server's own text names what it holds (#678 part) | In PR #1677 | On hold with the server: do not run P6 part A4 |
| Claude connectors directory | Approved, not published | On hold with the server: do not publish |
| ChatGPT apps directory (P6 part B) | On hold with the server | Do not upload |
| Every page type read as an AI crawler, scored, and the gaps closed (task #913) | In review 22 Dec | `AI-ANSWERS-2026-12-22.md`; live check after the deploy |
| Pages work without JavaScript | Done (S5) and S3 | |
| Labelled buttons and fields (accessibility tree) | Building | L5 accessibility audit (#671), worker 6 (given 18 Dec, 14:00 IST) |
| No bot challenge on public pages | Done (P3) | |

## G. Speed and the visit (SXO)

| Item | Status | Next |
|---|---|---|
| The first screen of 12 entry pages, signed out (#918) | Measured 22 Dec, main faults fixed: `SXO-VISIT-2026-12-22.md` | The rest is listed there |
| Home 4.5 s, company page 9.4 s and 184 requests (S6, #666) | Building | Worker 3, one PR per page |
| Real-visitor Core Web Vitals and error counts (L6, #672) | Building | Worker 1 (given 18 Dec, 14:00 IST); two PRs |
| Edge caching of public HTML (L7, #673) | Site's side built 22 Dec; the owner's Cloudflare step is open | `docs/launch-readiness/EDGE-CACHE.md` |
| Server memory pressure and the deploy cut-off (#720) | Open (deploy work is held by another session) | Reported 18 Dec; window checks health first |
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
| Search Console and Bing baselines (P1-B, P2-B) | Done 18 Dec | P12 monthly |
| Structured data check (P13) | Done 18 Dec, all valid | P12 adds a quick re-check |
| GA4 after consent, own visit counter | Done | |
| Monthly check (P12) | Queued | **First run Monday 4 Jan 2027** (reminder set) |

## K. Domain, email and accounts

| Item | Status | Next |
|---|---|---|
| Auto-renew, transfer lock (P4 A, B) | Done 14 Dec | |
| 2-step logins | Founder decided no; not raised again | |
| DNSSEC (P4 part C) | Founder | **18 Dec 21:35 IST** in the quiet window |
| SPF, DKIM, DMARC, security.txt, CAA | Done | |
| MTA-STS, TLS reports, BIMI | Later (BIMI needs a registered trademark) | |

## L. Launch pipeline items outside search (listed here so nothing is forgotten)

| Item | Status | Next |
|---|---|---|
| One-click unsubscribe on the five member mails (L2, #668) | In PR #1778 (green 57f33fe5) | Worker 4. These mails are switched off today (mailpolicy.ALERT_EMAILS is False); the headers are ready for when they are switched on |
| Privacy notice and terms drafts for the lawyer (L3, #669) | In PR #1828 (one unrelated auth test flake; re-run asked): a data facts inventory plus DPDP-shaped drafts, marked DRAFT; live pages unchanged | Then the lawyer reads (#689) |
| Incident plan and Mumbai plan (L4, #670) | Incident plan in PR #1812 (green but the gate job; 9 gaps listed); Mumbai: founder decision | The gaps become their own tasks after the plan merges |
| Accessibility audit (L5, #671) | Building | See F |
| Real-visitor speed and error counts (L6, #672) | Building | See G |
| Edge caching at Cloudflare (L7, #673) | Site's side built 22 Dec | The Cloudflare setting is the founder's browser step (`docs/launch-readiness/EDGE-CACHE.md`) |
| A 1:1 bonus read as factor 1 in `normalize/events.py` (found by L9, #836) | In PR #1843 (CI running) | In the window: run the read-only `scripts/bonus_factor_836.py`; affected reports correct themselves at their next nightly reload |
| The canary compares FinEdge with FinEdge (found by L9, #837) | In PR #1847 (CI running) | Merge after #1780 |
| Server alerts that reach a person (L8, #674) | Held | Server work belongs to the deploy session (#720) |
| Data checks: 20 companies against a second source, splits and bonuses, "last updated" (L9, #675) | In PR #1780 (green) | Worker 5 (given 18 Dec, 14:10 IST), measured locally first |

## Dated steps (each has a reminder)

| When | What |
|---|---|
| 18 Dec, 21:25 IST | Window: health check; if healthy, merge #1619 with #1622 and #1679, then #1677, #1620, #1708, #1709, #1713, #1735, #1736 and the workers' green PRs; live checks; done notes; then prompts P6 A4 and the Search Console follow-up (NIFTYBEES, the soft 404 "Validate fix") |
| 18 Dec, 21:35 IST | P4 part C, DNSSEC |
| 20 Dec | S3 re-measure (40 random company pages) and the rest of S3 |
| 25 Dec | Outreach and listing follow-up (replies, commonmost comment, ValuePickr, Quora, Tracxn, Wellfound logged out) |
| 4 Jan 2027 | P12 monthly check (Search Console, Bing, AI panel short run, profiles, structured data) |

## Waiting for the founder (in one place)
1. **P9 final report:** the panel's resume run of 18 Dec.
2. **P10-E part C:** ValuePickr, after he signs in.
3. **P4 part C:** DNSSEC, 18 Dec 21:35 IST.
4. **P6 A4,** then publishing the Claude directory listing.
5. **P6 part B:** after the OpenAI identity check.
6. **S8 team facts:** names, roles and background, and who may be named.
7. **Company identity:** legal name, CIN and address.
8. **The OK and a lawyer's read** for comparison pages (M3) and the per-company DCF link.
9. **The Mumbai move:** decide whether to plan it.
10. **Who posts and pitches:** Reddit, YouTube and press.
