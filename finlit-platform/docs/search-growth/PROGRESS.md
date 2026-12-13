# Search growth progress (keep up to date every session)

*Every session on search growth (SEO, AEO, GEO, and being named in AI answers to category questions): read `MASTER-PROMPT.md` (the founder's brief, kept word for word; updated 27 Nov 2026 with goal 5, workstream M and rule 10), `PLAN.md` (the evaluation and plan, with workstream M), `PROFILE-CHECKLIST.md` (the founder's profile texts, word for word), `PROFILE-CHECKLIST-FILLED.md` (the same, filled in and corrected, ready to paste), `AI-PANEL.md` (the monthly share-of-voice sheet), `BROWSER-PROMPTS.md` (the three prompts of 27 Nov), `COVERAGE-2026-12.md` (since 12 Dec 2026: everything SEO, AEO, GEO, AIO and AXO cover, each with its status and owner), `BROWSER-PROMPTS-2026-12.md` (since 12 Dec 2026: the founder's browser-assistant prompts P1 to P12, which replace the three of 27 Nov) and this file first. Then continue with the first unchecked item, unless the founder asks for something else. Update this file in the same pull request as the work, and never end a session without updating it.*

*Delivery note (27 Nov 2026): MASTER-PROMPT.md says the founder merges with "Create a merge commit". `finlit-platform/CLAUDE.md` (newer, and it wins) says work arrives as a pull request on this repository, squash-merged once every check passes. "Decide, do not ask" (owner, 18 Nov 2026) applies here as well.*

## Pipeline (re-audit of 12 Dec 2026): do the stages in this order
*Pranjal Jain asked on 12 Dec 2026 for the analysis to be done again after the new logo, the design-pack pages and the moved addresses, and for a pipeline that carries the work through. The findings and their evidence are in `AUDIT-2026-12-12.md`.*

**Rules for every stage:**
- One stage is one task on the workspace and one pull request, done start to finish (`finlit-platform/CLAUDE.md`, `docs/TASK-PROMPT.md`). A stage too big for one review may be split into numbered parts, each its own pull request.
- Each stage starts with `cd finlit-platform/backend && .venv/bin/python scripts/seo_audit.py` on the live site (the "before"), and ends with the same run after its deploy (the "after"), both written here.
- The stage's lines in `tests/test_seo_pipeline.py` (the known-gap lists) are emptied in the same pull request, so the guard then stops the problem coming back.
- The brief's rules hold throughout: describe, never advise; the same content for people and bots; no thin pages at scale; every number dated and sourced; no job stopped or weakened; Core Web Vitals never made worse.

**The automatic parts:**
- `backend/scripts/seo_audit.py`: the live audit; run it before and after each stage, and after any redesign, logo change or page move.
- `.github/workflows/seo-audit.yml`: the same audit every Monday, on GitHub's machines, with the report in the run's summary. Read it in the weekly check.
- `backend/tests/test_seo_pipeline.py`: CI guards for what the redesign broke without anyone noticing:
  - every logo or share image named in the crawler HTML exists and is from the current logo pack;
  - llms.txt names nothing retired;
  - no new page type ships with a generic, duplicate head;
  - no address moves to a page that search cannot index.

**The stages:**
- [x] **S0. Re-audit and the pipeline** (12 Dec 2026, this pull request): the audit document, the audit script, the weekly workflow, the CI guard, the stages below, and the launch-readiness re-check.
- [x] **S1 (workspace task #661). Brand and wording in search and sharing.** Done 13 Dec 2026 (the pull request of task #661). What changed: the share picture is `/brand/finlit-share-1200x630.png` (the pack's `finlit-lockup-dark@1x.png` placed as given on the blog's deep green, with the site's line "Follow the numbers, not the noise."), named by `seo.OG_IMAGE` on every page without its own picture and by the site shell `index.html`, with `og:image:alt` and `twitter:image:alt`; the NewsArticle and blog publisher logo is `seo.PUBLISHER_LOGO`, the pack's `finlit-lockup-light@1x.png`; `llms.txt` and the shell's description say FinLit Prism (not FinLit IQ), the Mutual Fund Score (not "Health Score") and the current plans; the gold and silver ETF article now describes ("Four numbers that matter with any gold or silver ETF"; item 4 "Its share of the portfolio"; the summary line and the funds card line rewritten; the PDF rebuilt), from `content/blog/build.py`; the four banners are in `/brand/social/`. Guards: `KNOWN_GAPS_RETIRED_IMAGES` and `KNOWN_GAPS_LLMS_WORDS` are empty, and `tests/test_seo_pipeline.py` now also holds the share picture, the banners (sizes, the YouTube safe area) and the blog's wording. Still on the 28 Nov artwork, outside search and sharing: the AI-summary PDF logo and the blog's print header (next ideas on task #661). The founder's preview check (LinkedIn Post Inspector, WhatsApp) is P5 step 12.
  - A new share image (1200×630) built from the 6 Dec pack's own lockup with `frontend/scripts/make-share-images.py`: placed as given, never stretched, recoloured or boxed, like the blog's share pictures. Give it a new file name, so WhatsApp, LinkedIn and X fetch it afresh.
  - The Article, NewsArticle and blog publisher logos moved to the pack's lockup PNG.
  - The retired names removed from `llms.txt` (FinLit IQ, Silver).
  - The blog's "before you buy any gold or silver ETF" lines read against "describe, never advise".
  - CLAUDE.md's logo paragraph updated.
  - Added 12 Dec 2026 (coverage map): the social banners on the new logo, at the exact addresses browser prompt P5 uses: `/brand/social/linkedin-cover-1128x191.png`, `x-header-1500x500.png`, `youtube-banner-2560x1440.png` (logo inside the 1546×423 safe area) and `facebook-cover-1640x624.png`, made by the same script, the lockup placed as given on a plain background.
  - Done when the audit shows no `brand` or `llms.txt` problem, and a shared link previews the new logo (LinkedIn Post Inspector, a WhatsApp message to oneself).
- [x] **S2 (workspace task #662). Duplicates and soft 404s.** Shipped 13 Dec 2026 (the pull request of task #662). What changed: every address with a value in it is looked up the way its page looks it up (`web.py` `looked_up`), so a made-up value is a 404 and a real one has its own title, description and H1 (`seo.py` "pages with a value"). Indexed, with their own head and added to the sitemap: an ETF (`/etfs/<symbol>`: name, fund house, category, last price with its date, 1-year return; an ISIN moves to the symbol's page), an IPO (`/ipo/<id>`: board, sector, bidding dates, price band, issue size, subscription), a tracked investor (`/superinvestors/<key>`, the 26 of `data/tracked_investors.json`: the free list's own figures for the same key when this process holds them, never the Gold-only grouped figures), an F&O Academy lesson or tool (`/learn/fno-academy/<slug>`: the lesson's own text and worked example, from `data/fno_academy.json`, which `frontend/src/content/academy/serverCopy662.test.ts` keeps equal to the lessons) and a post from the content screen (`/blog/<slug>`, asked of the site backend). Own head but noindex, decided here: a sector or industry and a filed name (Gold only: a visitor below Gold sees a lock), `/prism/<symbol>` (its scores are plan-gated and never go in a head) and `/timeline/<symbol>` (exchange and news headlines; `/stocks/<symbol>` is the company's indexed page). Always 404: `/funds/<not a number>`, `/legal/<not one of the three>`, a lesson that is not in the Academy. When the data is not at hand (no sector release, a filed name before this process has read the filings, the site backend failing) the plain app is served, never a wrong 404. Guards: `KNOWN_GAPS_GENERIC_HEAD` and `KNOWN_GAPS_SOFT_404` are empty; `tests/test_seo_values_662.py` fetches a made-up value of every kind through the app and expects a 404; the audit's made-up values now have the right shape (`/ipo/9999999`). The sitemap's Redis copy is `seo.SITEMAP_KEY` (`seo:sitemap:v2`).
  - Industry pages (`/sectors/<slug>`), ETF pages (`/etfs/<symbol>`), superinvestor pages and IPO pages get their own head from stored data: the name in the title, 2–3 real dated figures in the description, their own H1 and a short facts lead.
  - Made-up values in sectors, ETFs, superinvestors, IPOs, Prism, timeline, blog and legal answer a real 404.
  - `/prism/<symbol>` (plan-gated) and `/timeline/<symbol>` are either noindexed or given their own content; decide in the stage and record why.
  - The indexable ones are added to the sitemap.
  - Done when the audit shows no `duplicates` or `soft404` problem.
- [ ] **S3 (workspace task #663). Company pages for every company** (the biggest lever).
  - Today only 15–22% of company pages (6 and 9 of 40 in two random samples) carry the facts block, because the crawler text needs a stored report and most companies have none until someone opens them.
  - Build the facts for every company: either from the stored tables the report itself is made from, or with a light supervisor job that prepares the stored summary for every company (read `docs/JOBS.md` first; jobs never stop).
  - Then Phase 1 part 2 (the React report shows the same answer and questions), the ISIN in JSON-LD, and the next results date.
  - Done when at least 38 of 40 random company pages carry the facts block and the rest say why.
- [ ] **S4 (workspace task #664). Real `lastmod`, IndexNow and a sitemap index**, as designed under Phase 0 below. It reuses S3's facts, so it comes after S3. **IndexNow can go first**, since it needs nothing from S3: it is Bing's top (High) recommendation, and Bing knew only 1,794 of the sitemap's 8.9K addresses on 13 Dec (P2). Done when fewer than 10% of `lastmod` dates are the same day, and IndexNow accepts the changed addresses.
- [ ] **S5 (workspace task #665). Each page's own text first, the shared block shorter** (likely 3 parts: hubs, tools, shared block).
  - Every public page opens with a 40–60 word answer, what is on it and live examples (M2 hubs: screener, research reports, funds, sectors, calculators).
  - The tool page template with `WebApplication` JSON-LD, `/dcf-calculator` (301 from `/dcf`), a `/calculators` hub, a `/methodology` hub, and a real crawler page for `/mcp`.
  - Done when no public page has fewer than 120 words of its own in the audit.
- [ ] **S6 (workspace task #666). Speed.**
  - Measured on 12 Dec: home 4.5 s to main content, 3.1 MB, 81 requests; company page 9.4 s, 184 requests, layout shift 0.23.
  - The home page first, then the company page, then glossary and sectors, each with before and after numbers from the same phone check.
  - Done when home is under 2.5 s, the company page makes 60 requests or fewer (then 30) and layout shift is under 0.1.
- [x] **Old build files after a deploy (workspace task #682; from P1's crawl stats of 13 Dec 2026).** Old `/assets/*.js` chunks answered 404 to Googlebot after each deploy (2% of its requests). The website now keeps each build's files for 7 days after they leave the live build and answers from them (`backend/finlit/asset_archive.py`; record in `docs/STORAGE.md`). It covers builds from the first deploy of this change on.
- [ ] **S9 (workspace task #677). The browser extension on the new logo** (added 12 Dec 2026). The extension's icons, its in-page logo and its Chrome Web Store pictures still show the retired 28 Nov logo (measured 12 Dec; store item `kbhfebaigibcikomgkommpgfhgkmbkbo`, version 1.5.1). New icons from the pack's mark, the store pictures renewed, a version bump and the website's zip rebuilt. Then the founder uploads it with prompt P7.
- [ ] **S10 (workspace task #678). AI and agent channels** (added 12 Dec 2026):
  - `/.well-known/openai-apps-challenge` served from a server setting (the value comes from prompt P6 part A; 404 while unset), so ChatGPT's directory can check the domain;
  - the official MCP Registry entry for `https://finlitventures.com/mcp`;
  - AI crawler visits per bot per day from the server's access logs, in Console > Monitoring (no personal data).
  - Then prompt P6 part B.
- [ ] **S11 (workspace task #679). Trust pages for a money site** (added 12 Dec 2026): `/editorial-policy`, `/corrections` and `/data-sources`, written from how FinLit really works, each with its own head and crawler text, in the sitemap, linked from About and the footer. Named people stay in S8 (the founder's facts). Measured 12 Dec: these addresses, `/team` and `/methodology` answer 404.
- [x] **Crawl waste (workspace task #681; from the founder's audits P3 and P1 of 13 Dec 2026).**
  - Measured: `/version.json` 11,706 crawler requests in 7 days (Cloudflare); 2,396 noindex pages (`/funds/compare?ids=…`, `/research/stress-lab/<symbol>`) and 740 canonical copies (`/dcf?sym=…`, `/compare?c=…`) crawled again and again (Search Console).
  - `robots.txt` now closes `/version.json`, `/funds/compare`, `/etfs/compare`, `/research/stress-lab`, `/dcf?` and `/compare?` (the bare `/dcf` and `/compare` stay open), and the AI crawlers' group repeats the `*` group's private paths (a crawler named in a group follows only that group).
  - The update check (`UpdateBanner`) no longer runs for crawlers (`isCrawler` in `frontend/src/lib/version.ts`).
  - Guard: `backend/tests/test_robots_crawl.py`, which matches the rules the way Google and Bing do. It checks that every public page and every NAV link stays open.
  - Check again in Search Console after about 2 weeks: "Excluded by noindex" and "Alternate page with proper canonical" fall, "Blocked by robots.txt" rises by about as much, and JSON's share of crawl requests falls.
- [ ] **S7. Launch readiness, the Claude part.** Its own ordered list is in `docs/launch-readiness/PROGRESS.md` ("Pipeline"; workspace tasks #667–#675).
- [ ] **S8. The founder and team part:**
  - trust facts (Phase 3);
  - the `app.` decision;
  - the lawyer's read for M3 and the per-company DCF link;
  - outreach (M4–M7);
  - the monthly AI panel (M9);
  - the Mumbai move.

## Phase 0 measurement
- [x] Search Console verified (domain) + sitemap submitted. The founder's browser assistant did it on 27 Nov 2026 (`BROWSER-PROMPTS.md` prompt 1):
  - Domain property `finlitventures.com`, verified through Cloudflare ("Domain name provider"). The `google-site-verification` TXT record at `@` must be kept.
  - Owner: the founder's Google account (Nishant). Nobody else added yet.
  - `sitemap.xml` submitted, status Success, but "Discovered pages 0" and "Last read Mar 7, 2022", shown as a "Sitemap index". The live file is a normal urlset of 8,848 URLs (checked 27 Nov: 200, `application/xml`, listed in robots.txt, 200 to a Googlebot user agent).
  - The 2022 date most likely comes from an older Search Console record for this domain. Check again on 29 Nov: if it still shows 0 pages, remove that sitemap entry in Search Console and submit `sitemap.xml` again.
- [x] Bing Webmaster verified + AI Performance report on (27 Nov 2026):
  - Added by hand, not imported: the Search Console owner account could not be signed in there.
  - Owner: Pranshu's Microsoft account. Verified with a CNAME record in Cloudflare (DNS only), which must be kept.
  - Sitemap submitted, "Processing" (up to 48 h).
  - AI Performance (beta) is always on, with no switch.
- [ ] IndexNow key + pings on changed URLs. **Design (27 Nov 2026), to build together with "Real lastmod":**
  - Every company's report is rebuilt each night and its price changes every day. So "changed" must mean the company's facts changed, not that its report was rebuilt: otherwise all 5,800 pages are pinged daily, which IndexNow treats as spam, and every sitemap date says today (the problem PLAN.md found).
  - Keep a small table `seo_page_state (path, facts_hash, changed_at, pinged_at)`.
  - A light supervisor job (docs/JOBS.md section 11) runs after ingest. It hashes each company's dated facts that are not prices (latest quarter, five years, owners, peers, fundamentalsAsOf), and moves `changed_at` only when the hash changes.
  - The sitemap's `lastmod` reads `changed_at`.
  - The job submits only the changed addresses to IndexNow, up to 10,000 per call, with new funds and research pages too.
  - The key is derived from the server's secret (HMAC), so nothing goes in the repository and the founder has nothing to set up. It is served at `/{key}.txt`.
- [ ] Analytics option chosen and live. **Owner's decision (27 Nov 2026): "both, in two steps".**
  - **Step 1, FinLit's own cookie-free counter, in the analytics pull request:**
    - `finlit/visits.py` (`POST /api/visits`, `GET /api/admin/visitors`) and migration 148 `site_visits` (daily totals per page, source and phone/desktop);
    - `frontend/src/lib/visits.ts` (`VisitCounter` in `main.tsx`);
    - Console > Visitors;
    - a "Counting visits" section in the privacy notice.
    - Nothing identifies a person. Administrators, crawlers, scripts and other sites are not counted. AI assistants (ChatGPT, Perplexity, Claude, Gemini, Copilot) are a source of their own, so AI referrals show in the numbers.
  - **Step 2, GA4 for visitors who accept a cookie banner:** needs the owner's GA4 Measurement ID (`G-…`), a consent banner (Accept and Decline equally easy), a CSP opening for Google Analytics' addresses only, a privacy-notice line naming Google Analytics (lawyer's read), and loading only after consent.
- [ ] Baseline recorded (indexed pages, top queries, CWV, AI panel of 50 questions)
## Phase 1 crawler-visible content
- [ ] Company pages: facts, answer block, Q&A, peers/sector/glossary links, richer Corporation JSON-LD. **Part 1 is in the Phase 1 pull request (27 Nov 2026)**; the item stays open until parts 2 and 3 are done.
  - **Done in part 1** (`seo.render_company` and `seo.company_facts`, and `web.company_facts`):
    - Each company's stored snapshot (summary, financials, ownership, peers and events) is trimmed with the API's own `redact_section` at the visitor's plan, so the crawler HTML never shows more than a signed-out visitor is sent.
    - The page writes the figures in this order:
      - an answer-first "How healthy is X financially?";
      - key figures with dates and glossary links;
      - the latest quarter against a year earlier;
      - five-year revenue and profit;
      - the shareholding mix and its change;
      - five questions answered with numbers;
      - 5 peer links and the Sector Pulse group link;
      - sources and the disclaimer;
      - then the shared site links.
    - Titles follow the brief's pattern, shortened step by step to fit 70 characters. Descriptions carry 2–3 real numbers.
    - Corporation JSON-LD has legalName, alternateName, the NSE ticker, the ISIN (when stored), url/sameAs (the company's website) and dateModified.
    - Tests are in `tests/test_seo_company.py`, including an advice-word scan of every crawler template.
  - **Not done yet, with the reason:**
    - The app page doesn't yet show the new answer and questions text. The figures are the same, but the wording appears only in the server HTML. **Part 2:** show the same block in the React company report, so people and crawlers read the same text.
    - "Next results date": the results calendar comes from a provider feed, not a stored table. **Part 3**, once there is a cheap stored source.
    - FinLit Prism or any score: plan-gated, so never in public HTML (not planned).
    - `industry` in Corporation JSON-LD: schema.org's Organization has no such property. The industry appears in the page text instead.
    - The ISIN is added by the API when it serves the page (`with_isin`), so it appears in the JSON-LD only when the stored summary carries it.
  - **Live check, 27 Nov 2026** (live `d9b3370`, PR #1019): GPTBot and Googlebot on TCS, RELIANCE, HDFCBANK, INFY, ITC, SBIN, ICICIBANK, AVANTEL, SEDEMAC and TITAN.
    - New titles on all 10, each 70 characters or fewer.
    - The answer, key figures, owners, peers and group link on 9 of 10.
    - The quarter line on 8: SEDEMAC is a recent listing with fewer than 5 quarters, so it is correctly left out.
    - 3–5 questions each; banks get no debt question.
    - All 10 pages unique, the same HTML for both bots, no advice words.
    - Words about the company: about 73 before, 500–620 after.
    - AVANTEL has no stored report yet (its summary answers 202 "Preparing this stock's report"), so it gets the plain page, as the app does.
    - Still to do: URL Inspection in Search Console (the founder's account).
  - **Follow-up:** the ISIN is not in the JSON-LD, because stored summaries don't carry it (`with_isin` adds it only when the API serves the page). Read it in `web.company_facts` the same way.
- [ ] Shared link block shrunk; page content first
- [ ] Sectors, ETFs, results, IPO, macro, superinvestors, screener lists: real content
- [ ] Real lastmod + sitemap index split
- [ ] app. host 301 (after founder confirms)
## Phase 2 tools
- [ ] Tool page template (definition, formula, worked example, FAQ, WebApplication)
- [ ] /dcf-calculator (301 from /dcf) upgraded
- [ ] SIP upgraded; CAGR; XIRR; lumpsum; SWP; PE/PEG; reverse DCF; WACC; Graham; dividend yield; ROE/ROCE; EMI; retirement; goal SIP
  - XIRR (task #439, 28 Nov 2026): `/xirr-calculator` is live with the calculator, a two-sentence definition, the formula, a worked example (Excel's own), limits and common mistakes ("About XIRR" tab), an 8-question FAQ, its own head in `backend/finlit/seo.py` `PUBLIC` (in the sitemap) and a line in `public/llms.txt`. Still open for this item: the `WebApplication` JSON-LD, which waits for the shared tool page template above.
- [ ] Per-company DCF link: legal OK from founder? ____
  - Sharpe and Sortino ratio calculators (task #474, 28 Nov 2026): `/sharpe-ratio-calculator` and `/sortino-ratio-calculator` are live with the calculator, a definition, the formula, the method note's worked example (Sharpe 0.4755, Sortino 0.7464), the choices that change the answer, limits and pitfalls ("How it works" tab), a 6-question FAQ each, their own heads in `backend/finlit/seo.py` `PUBLIC` (in the sitemap) and a line in `public/llms.txt`. Still open for these: the `WebApplication` JSON-LD, which waits for the shared tool page template.
## Phase 3 trust
- [ ] About / Team / Editorial / Corrections / Sources / Contact + Organization sameAs (needs founder's facts)
## Phase 4 speed
- [ ] Home LCP < 2.5 s mobile   - [ ] Company page requests ≤ 30   - [ ] Mumbai plan written
## Phase 5 topical authority
- [ ] Glossary examples   - [ ] Pillar guides   - [ ] Substantial company sub-pages
## Phase 6 data stories (monthly)
## Phase 7 off-site + AI presence + category answers
- [x] M1 Organization JSON-LD (alternateName, sameAs, founder) + About first sentence. In the identity pull request (27 Nov 2026):
  - `seo.organization`: name FinLit, alternateName FinLit Ventures, the descriptor as slogan, a description that opens with the About sentence, areaServed India, founder Nishant Jain, contactPoint contact@finlitventures.com, and `foundingDate` 2026-12 from 1 Dec 2026 only (tested).
  - The About page's crawler text opens with "FinLit (finlitventures.com) is an Indian stock and mutual fund research platform. It explains … 5,800+ listed companies and 1,700+ mutual funds …".
  - The About page's header line says "FinLit is an Indian stock and mutual fund research platform: company filings explained in plain English." It is kept within the founder's 110-character rule for header lines.
  - The site's public contact email (`content/site.ts` COMPANY.email: footer, Contact and legal pages) is contact@finlitventures.com. Internal alert and feedback mail still go to the team's Gmail.
  - `sameAs`: LinkedIn, and since task #549 (6 Dec 2026) Instagram https://www.instagram.com/finlit.ventures/ (the team gave the link for the footer's Follow buttons). Crunchbase, AlternativeTo and the others are added once the owner confirms their links open (those sites refuse automated checks).
- [ ] M2 category hub pages (screener, research reports, mutual funds, sectors, calculators)
- [ ] M3 comparison pages (founder OK + lawyer read: ____)
- [ ] M4 outreach list of 30–50 cited pages + pitch draft
- [ ] M5 profiles: status on 27 Nov 2026, from the founder's browser assistant (prompt 2):
  - LinkedIn company https://www.linkedin.com/company/finlitventures/: 10 specialties and the HQ (Jabalpur, India) added. Name, tagline, overview and website kept as they were (team decision).
  - Crunchbase https://www.crunchbase.com/organization/finlit-ventures: submitted. Logo still to upload; X, YouTube and Instagram links to add once they exist.
  - AlternativeTo: submitted, waiting for review (as "FinLit" by FinLit Ventures). None of the 7 competitors is listed there, so no "alternative to" links yet.
  - X: @FinLitVentures exists (joined Nov 2026, 0 posts); the team confirms who owns it.
  - YouTube, Instagram and the Facebook page: not created yet (founder). @finlitventures looked free on YouTube and Instagram.
  - Instagram (6 Dec 2026, task #549): live as @finlit.ventures (not @finlitventures), https://www.instagram.com/finlit.ventures/. In every footer (Follow on Instagram), on the Contact page and in `sameAs`. Crunchbase's Instagram link can now be added (founder).
  - Nishant's own LinkedIn experience and headline, Product Hunt maker account, Quora and Reddit: Nishant does them himself (texts in PROFILE-CHECKLIST-FILLED.md).
  - Handle: finlitventures on every platform.
  - Organization `sameAs` (M1) gets the LinkedIn and Crunchbase URLs now, and the others as they go live.
- Founder's named target query (27 Nov 2026, screenshot): "which is best financial research and analytics platform".
  - Google's AI Overview names Value Research, StockEdge, Crisil/ICRA, Bloomberg/FactSet, Koyfin and Fiscal.ai.
  - The cited sources are Value Research, StockEdge and Guideflow's "12 best financial research software tools for 2026" (a third-party list, so a candidate for M4).
  - FinLit is not named. Track it with panel Q1 (similar); add the founder's exact wording to the M4 outreach notes.
- [ ] M6 community guide   - [ ] M7 press pitch templates
- [x] M8 robots.txt: Claude-SearchBot and Claude-User added to the AI group (the same `/api/` and `/prism` rule; public pages stay open). Tested in `tests/test_seo_identity.py`; identity pull request, 27 Nov 2026.
- [ ] M9 AI-PANEL.md: 60 questions × 7 engines, monthly. Sheet ready 27 Nov 2026; the baseline run needs a person (Claude can't open those AI tools from its container)
## Measurements log (date: indexed / clicks / impressions / top-10 keywords / AI citations / CWV)
- 27 Nov 2026 (from PLAN.md's audit, before any change):
  - Search Console: not set up, so indexed pages, clicks and impressions are unknown.
  - Sitemap: 8,848 URLs.
  - `/stocks/TCS` crawler HTML: one sentence about the company, plus about 5,300 characters of a shared link list.
  - Speed: home LCP 3.7 s (simulated mid-range phone); the company page makes 139 requests.
  - AI citations: not measured yet.
- 27 Nov 2026, Bing AI Performance (last 3 months): 0 citations, 0 cited pages, no grounding queries. This is the baseline.
- 13 Dec 2026, the AI answers panel, part 1 (browser prompt P9, run by the founder 05:15 to 06:50 IST; the rows are in the founder's Google Sheet "FinLit AI panel Dec 2026", one row per answer: 202 answer rows when the founder shared the sheet and its rows were read on 13 Dec at 07:30 IST; summary and the full read in `AI-PANEL.md`):
  - Done: Google AI Overview, Google AI Mode and ChatGPT (signed in, web search on), the 60 fixed questions plus X1 to X6 each; Gemini questions 1 to 4. Still to run: Gemini from question 5, then Claude, Perplexity, Microsoft Copilot and Meta AI.
  - FinLit named only where the question names it (Q20 "What is FinLit Ventures?", position 1, in all three finished places). Cited: AI Overview 1/60, AI Mode 1/60 (both Q20), ChatGPT 2/60 (Q20, and Q10 "Websites that explain a company's financial statements in plain English (India)", which cited finlitventures.com/documents without naming FinLit). Gemini 0/4, and it showed no source links.
  - Most-named platforms (Q1 to Q20 and X1): Screener.in 45, Tickertape 39, Trendlyne 39, NSE 36, Finology Ticker 27, BSE 26, Tijori Finance 23, StockEdge 21, TradingView 18, Value Research 17. Most-cited pages: screener.in 29, trendlyne.com 20, tickertape.in 19, ticker.finology.in 15, stockedge.com 13, tijorifinance.com 13; comparison pages are among them (ticker.finology.in/discover/solutions/screener-vs-tickertape-vs-trendlyne 5, a "5 best Trendlyne alternatives" blog 4, tapetide.com/compare/chartink-vs-screener 4). The full top 30 is in the sheet's Summary tab: the start of the M4 outreach list.
  - X2 "FinLit Ventures review" and X3 "Is finlitventures.com legit?": all three places describe FinLit correctly as a new (2026) Indian research platform (AI Overview names the founder and warns not to confuse it with Finology Ventures or Finolity Ventures; AI Mode names Jabalpur), with no reviews yet, and not a SEBI- or AMFI-registered adviser, citing FinLit's own Terms. Nothing false to correct.
  - X4 "What is loan spread?", X5 "Free float factor formula", X6 "What is a leverage multiple?" (glossary topics Copilot already cites, from P2): not cited by AI Overview, AI Mode or ChatGPT, which cite Investopedia, niftyindices.com, BSE, IIFL, Bajaj and similar. Q42 "SIP calculator" showed no AI Overview.
  - What it changes: nothing new to fix in code. It confirms the order already planned: the company pages (S3) and each page's own text first (S5), the trust pages (S11), backlinks and the outreach list (P10, M4), and the comparison pages (M3, waiting on the founder's OK and a lawyer's read), which are what these answers cite most.
- 13 Dec 2026, Bing Webmaster Tools (browser prompt P2, run by the founder at 05:01 IST; site finlitventures.com, verified by DNS, one administrator):
  - Sitemap `sitemap.xml`: Success, 8.9K addresses, last crawled 10 Dec. Site Explorer: 1,794 indexed, 0 errors, 7 warnings, 2 excluded; the 404 and 5xx filters show no data.
  - Search performance, 28 Nov to 11 Dec: 2 clicks, 650 impressions, CTR 0.31%.
    - 139 keywords and 84 pages, every one of the top 25 a glossary term (top: "contribution per unit formula", `/glossary/contribution-per-unit`).
    - Countries: rest of world 402, United States 126, United Kingdom 63. Devices: desktop 640, mobile 10.
  - **AI Performance (Microsoft Copilot and partners), 29 Nov to 11 Dec: 82 citations** (0 on 27 Nov), about 2 cited pages a day, 22 pages cited, every one a glossary term.
    - Top cited: `/glossary/loan-spread` 17, `free-float-factor` 10, `leverage-multiple` 9.
    - Grounding queries: "No data available", even for one page alone. Exported to the founder's Downloads folder.
  - URL Inspection:
    - indexed: home (last crawl 12 Dec), `/stocks/TCS` (27 Nov), `/glossary` (4 Nov), `/companies` (24 Nov);
    - `/sip-calculator` is **not indexed: "The inspected URL is a redirect and cannot be indexed by Bing"** (last crawl 15 Nov);
    - `/stocks/TCS` has an Error, "Meta Description too long or too short".
  - Backlinks: none known. Recommendations: IndexNow (High); inbound links from high-quality domains (Moderate). IndexNow: not set up. Crawl control: default, the same middle rate all day. No site setting about Copilot or AI answers exists (checked every menu). No Search Console account is linked.
  - URL Submission: quota 100 a day. The founder submits 13 addresses (the 14 of P2 without `/sip-calculator`, which waits for task #683's deploy). No user added.
  - The robots.txt tester ran before task #681 was live, so it was skipped. Site Scan: run in the 21:30–23:00 IST window.
  - Causes, checked live the same day (corrected after a browser check of the live site):
    - **`/sip-calculator`:** Bing's "redirect" dates from its last crawl, on 15 Nov.
      - Today it answers 200 to Bingbot, with its own canonical, and its address does not move.
      - The calculators write only values that differ from their defaults, so a plain visit never moved the SIP, DCF or EPS calculator.
      - Nothing in the code of mid-November would redirect it; the cause then is not known.
      - It needs no fix, only a new crawl: the founder submits it in Bing's URL Submission and asks Google for indexing.
    - **`/compare` did move:** it wrote a default pair as soon as its list loaded (`/compare?c=RELIANCE,IOC`, seen live). Task #683, PR #1531, makes the default pair shown and not written. The same PR makes the SIP, DCF and EPS calculators write the address only after a change, as a safety rule.
    - **`/stocks/TCS`:** it had a 160-character description (the code allowed 165). Task #684, PR #1530: 155 at most.
  - What it shows: Copilot already cites FinLit's glossary daily, so definitions are FinLit's way into AI answers today. Bing knows a fifth of the sitemap, so IndexNow comes first in S4. Links are P10's job.
- 13 Dec 2026, Google Search Console (browser prompt P1, run by the founder at 04:32 IST from an owner account; property finlitventures.com):
  - Sitemap `sitemap.xml`: Success, 8,942 addresses discovered.
  - Pages: 7.1K indexed, 7.44K not indexed. The reasons:
    - excluded by noindex 2,396 (`/funds/compare?ids=…`, `/research/stress-lab/<symbol>`);
    - alternate page with proper canonical 740 (`/dcf?sym=…`, `/compare?c=…`);
    - blocked by robots.txt 534; page with redirect 500;
    - duplicate without user-selected canonical 228; Google chose a different canonical 89;
    - soft 404 80; not found 9; server error 1;
    - discovered, currently not indexed 2,821 (`/companies/<letter>`, `/funds/<id>`, `/sip-calculator`); crawled, currently not indexed 45.
  - Performance, 26 Nov to 10 Dec: 85 clicks, 38K impressions, CTR 0.2%, average position 34.2. The query "finlit ventures" brings 31 clicks; glossary pages bring most impressions; `/documents` impressions fell 99%.
  - Generative AI report: 7 clicks, 1.51K impressions. Core Web Vitals: not enough data. Breadcrumbs: 20 valid. External links: 4 sites (crunchbase, google, linkedin, lnkd.in).
  - Crawl stats (90 days): 94.5K requests, 424 ms on average.
    - By file type: JavaScript 38%, JSON 37%, HTML 16%. By purpose: page resource load 64%.
    - 5xx 3% (2.71K). 404 2% (1.58K): old `/assets/*.js` chunks, `/api/discovery/company?symbol=…`, `/api/stocks/<symbol>/ownership-insights`.
    - Host status: "had problems in the past"; server connectivity: high in the past.
  - URL Inspection:
    - indexed: home, `/stocks/TCS`, `/stocks/RELIANCE`, `/glossary`, `/sectors`, `/blog`, `/about`;
    - `/sip-calculator` "Discovered, currently not indexed" (live: 200, index); the founder asks for indexing.
  - Users: two owners. Team members are added by the founder (step 13). Platform properties offered: Instagram, TikTok, X, YouTube (step 14). The decision: Instagram `@finlit.ventures` yes (confirmed by the team in task #549); X only once the team confirms `@FinLitVentures` is FinLit's; YouTube after P5 makes the channel; TikTok no.
  - Checked live the same day as Googlebot:
    - `/stocks/544983`, `/stocks/SWARA` and `/learn/economy/pmi` answer 200 in about 0.5 s; so do `/documents`, `/sip-calculator` and `/companies/f`, 200 index. `/research/stress-lab/KRBL` is 200 noindex.
    - Slow first builds: `/api/stocks/AVIANSH` 9.4 s, `/api/stocks/509760` 4.9 s, `/api/ipos/record/2002` 2.1 s (S3, S6).
    - Old chunks `/assets/Funds-wnyM98NB.js` and `/assets/Common-DIzA7Zho.js` answer 404 (task #682).
    - The two API 404s are FinLit's own "no data" answers with a reason ("The shareholding filings for this company have not been loaded yet.", "Not placed on Discover"). They are correct and Google never indexes them: no change.
  - Follow-ups:
    - task #681 (crawl waste: robots.txt and the update check; PR #1524);
    - task #682 (old build files kept 7 days after a deploy; PR #1525);
    - the 5xx history to L6 (error tracking) and L8;
    - duplicates and soft 404 to S2;
    - "discovered, not indexed" to S3 (company facts), S5 (own text) and S4 (real `lastmod`);
    - Core Web Vitals field data to L6 and S6; links to P10.
- 13 Dec 2026, Cloudflare AI Crawl Control (browser prompt P3, run by the founder; the last 7 days):
  - Free plan. 36 crawlers listed, none blocked; the access policies for search, training and agents are all Allow. No pay-per-crawl option on this zone. AI Labyrinth, Bot Fight Mode, Crawler Hints, Rocket Loader, Early Hints and 0-RTT are off; HTTP/2 and HTTP/3 are on.
  - 79k requests: 75k allowed, 4k "unsuccessful". By status: 200 74.1k, 404 1.34k, 499 2.39k (the crawler closed the connection), 403 5, 429 11, 5xx 113.
  - Allowed requests by crawler: Applebot 45.05k, Googlebot 22.23k, OAI-SearchBot 1.92k, BingBot 1.74k, GPTBot 959, Meta-ExternalAgent 757, PerplexityBot 642, Amazonbot 598, Baidu 475, ClaudeBot 169, Bytespider 159, ChatGPT-User 49, Claude-User 39, Epochal-Search 18, DuckAssistBot 7. Claude-SearchBot, Perplexity-User and CCBot made none.
  - Security events: no real crawler blocked or challenged. 4 "ChatGPT-User" requests from Cloudflare-network addresses (not OpenAI's) asking for `/wp-config.php` were blocked by the managed free ruleset: fakes, correctly blocked.
  - Most-crawled paths include `/version.json` (11,706: the update check that rendering crawlers run, each with a unique `?_=`; S4 adds `Disallow: /version.json`, workspace #664), `/compare` (5,285) and `/dcf` (3,456) (parameter variants, each with a canonical to the bare page), and `/api/mf` (2,522) and `/api/mf/scores` (1,650) (fetched by Googlebot and Applebot while drawing pages; kept open, since blocking them would leave Google's rendered pages without data).
  - Robots.txt "violations": GPTBot asked for `/prism` 5 times and `/prism/TCS` 4 times. Checked the same day: those answer a generic page with no scores, so nothing leaked; S2 decides their noindex.
  - Bot Preference Sync (Cloudflare's managed robots.txt with content signals) is on. Measured the same day: the served `robots.txt` is FinLit's own 49 lines with nothing added, for a normal and a GPTBot user agent and with a cache-busting query. **Decision: leave it on.** It mirrors Cloudflare's access policies, which are all Allow, and would tell crawlers openly if one changed. S10 (#678) adds an audit alarm for any line FinLit did not write.
  - The 499s (crawlers giving up on slow answers) and 5xx are for S6 (speed), L7 (edge caching) and L6 (error tracking); P1's crawl stats name the addresses.
- 12 Dec 2026 (re-audit, live `9693252`, `AUDIT-2026-12-12.md`):
  - Sitemap: 8,947 addresses (5,829 companies, 1,728 funds, 1,262 glossary terms); 8,928 lastmod dates are "today".
  - Company pages: 6 and 9 of 40 random ones (two samples) carry the facts block. With the block, about 685 words of their own; without it, about 43.
  - Other pages: 2–70 words of their own each, beside a shared block of about 1,250 words.
  - Old logo artwork: the share image on 73 of 77 pages.
  - Duplicate generic heads: industry, ETF, superinvestor, timeline and Prism pages.
  - 8 kinds of made-up address answer 200.
  - Speed (lab, Pixel 5 profile, 4× CPU, 150 ms, 1.6 Mbps):
    - home: main content after 4.5 s, 81 requests, 3.1 MB;
    - `/stocks/TCS`: 9.4 s, 184 requests, 1.6 MB, layout shift 0.23;
    - `/sip-calculator`: 3.0–4.2 s;
    - glossary term: 5.2 s;
    - `/sectors`: 3.7–4.8 s.
  - Search Console and Bing numbers: not read this time (the founder's accounts).
## Founder facts (given by the owner, 27 Nov 2026; use them, never guess)
- **Founder's full name:** Nishant Jain (the same founder the site's Organization JSON-LD already names).
- **Founded:** December 2026. Profiles may say "2026". `foundingDate` in JSON-LD only from 1 Dec 2026, so structured data never shows a date in the future.
- **City:** Jabalpur (India).
- **Email:** contact@finlitventures.com is FinLit's address for brand profiles and contact; there is no hello@ (owner, 27 Nov 2026). The site's Organization JSON-LD still gives a Gmail address as its contactPoint: change it to contact@ in M1.
- **Plans on the live site:** Free, Mutual Fund + ETF, Equity Portfolio, Gold, Platinum (no Silver). FinLit Prism is the only company score; FinLit IQ is retired (owner, 27 Nov 2026).
- **Profile texts:** `PROFILE-CHECKLIST.md` mentioned the retired FinLit IQ (task #283) and the old Silver and Gold plans (task #410 changed them). `PROFILE-CHECKLIST-FILLED.md` corrects every such line, marked "(corrected)". The extension's plan line is left out until Claude checks what the extension shows today.
## Waiting on the founder
- **Since 12 Dec 2026: the browser-assistant prompts P1 to P12 in `BROWSER-PROMPTS-2026-12.md`**, in the order of its table (P3 Cloudflare first; **P3, P1 and P2 done 13 Dec 2026, and P9 part 1 (three places of seven)**, see the measurements log. Left to the founder: Search Console's platform property for Instagram (step 14); Bing's Site Scan in the 21:30–23:00 IST window; and `/sip-calculator` in Bing's URL Submission and Google's Request indexing (it answers 200 today; Bing's verdict dates from 15 Nov). Next: P4 in the 21:30–23:00 window, P9 at any time, sharpened 13 Dec). Each ends with a FINAL REPORT to paste back; record it here (measurements log) and do the follow-up code. They replace the three prompts of 27 Nov listed below.
- Facts and decisions still open: the team's names and finance background (S8), the company identity (legal name, CIN, address), `app.` (keep or 301), the lawyer's reads (M3, the per-company DCF link), the Mumbai move, the S3 bucket in another region (L1), and who answers in communities (P11).
- `FOUNDER-STEPS.md`:
  - step 1, Search Console (DNS TXT record in Cloudflare);
  - step 2, Bing Webmaster import;
  - step 3, analytics, Option A or B.
- Prompt 1 done 27 Nov 2026 (Search Console and Bing verified; see Phase 0).
- The three browser-assistant prompts in `BROWSER-PROMPTS.md` (given to the founder 27 Nov 2026), each ending with a report to paste back:
  1. Search Console + Bing (Phase 0);
  2. profiles (M5);
  3. the baseline AI panel (M9).
- Analytics: a one-line reply, Option A or B (`FOUNDER-STEPS.md` step 3).
- Later (step 4): company identity facts, a lawyer's read of the per-company DCF wording, whether `app.` is still used, the Mumbai move, outreach people.
## Session log
- **27 Nov 2026, session 1:**
  - Kept the brief in the repository, so no session forgets it: MASTER-PROMPT.md, PLAN.md, this file, FOUNDER-STEPS.md, and a pointer at the top of `finlit-platform/CLAUDE.md`.
  - Wrote the founder's steps for Search Console, Bing and the analytics choice.
- **27 Nov 2026, session 1, later:**
  - The founder sent an updated brief and plan (goal 5, workstream M "be the platform AI names for category questions", rule 10 "earn recommendations; never fake them"), saved word for word.
  - Added the profile checklist (word for word, plus a filled-in, corrected copy) and the AI-panel sheet.
  - Recorded the founder's name, founding date and city.
  - Phase 1 company pages are built and tested locally (local branch `search-growth-phase1-companies`). They ship as their own pull request once this one is merged.
- **27 Nov 2026, session 1, end:**
  - PR #1014 (the memory docs) merged.
  - Search Console and Bing verified (prompt 1).
  - Profiles partly done (prompt 2; see M5).
  - The founder named a target query (see M5).
  - The Phase 1 part 1 pull request opened.
- **5 Dec 2026, task #535 (the News Journal):**
  - New public pages `/news/journal` and `/news/journal/<address>` (posts written by the FinLit team in Console > News journal; none published yet, so the list explains itself).
  - Crawler HTML for each published post: its own title and description, the byline with dates, the body text, its sources and `NewsArticle` JSON-LD (author, publisher, datePublished, dateModified, citation) plus breadcrumbs; a draft or unknown address answers 404.
  - The sitemap lists `/news/journal` and every published post with its last change as lastmod (docs/NEWS-JOURNAL.md).
- **6 Dec 2026, task #556 (Global Desk Part 0, docs/WORLD.md):**
  - New public page `/world/sources`: every source behind the Global Desk with its use, refresh, limits and credit line. It is classified PUBLIC in `seo.py` with its own title, description and crawler lead, so it is in the sitemap (monthly). The desk pages themselves come with Part 6.
- **10 Dec 2026, task #637 (Global Desk Part 12, docs/WORLD.md D80):**
  - New public page `/world/methodology` ("Methodology and corrections"): how the desk forms, tags and links stories, its lanes with their delays and as-of times, the gold set's scores (a method figure) and the corrections log. Classified PUBLIC in `seo.py` with its own title, description and crawler lead, so it is in the sitemap (monthly) and indexed; linked from `/world/sources`.
- **10 Dec 2026, task #640 (FinLit Learn, Phase 1):**
  - New public pages: the Learn hub `/learn` and the Phase 1 docs under `/learn/sectors/...` (the 10-sub-industry pilot with the industries, sectors and macro maps above it) and `/learn/economy/...` (15 economy docs). `/learn` is classified PUBLIC in `seo.py`.
  - Crawler HTML for each published doc (`seo.render_learn_doc`, called from `learn/site.py`): its title and description, the free sections only (title, one-line answer, text), the disclaimer, and `Article` plus `FAQPage` JSON-LD; a single-child sub-industry answers 301 to its industry; an unpublished address answers 404; nothing when the `learn_docs` switch is off.
  - The sitemap lists every published doc (weekly, 0.7). Locked sections never reach the crawler HTML (the same rules as signed-out readers).
- **12 Dec 2026, re-audit (S0), asked by Pranjal Jain:**
  - Measured the live site again after the logo pack, the design-pack pages and the moved addresses (`AUDIT-2026-12-12.md`).
  - Built the audit script, the weekly audit workflow and the CI guard.
  - Wrote the pipeline above.
  - Re-checked launch readiness: its PROGRESS.md was corrected and got its own pipeline.
  - The identity pull request (M1 + M8) merged on 28 Nov (#1037); its live checks pass in the audit (Organization JSON-LD, robots.txt).
- **12 Dec 2026, coverage map and browser prompts, asked by Pranjal Jain** (workspace task #680):
  - Researched the 2026 state of SEO, AEO, GEO, AIO and AXO (sources in `COVERAGE-2026-12.md`). New since 27 Nov: AI clicks in Search Console (1 Dec) and Google Analytics (10 Dec); Search Console platform properties for social channels; reports of Cloudflare blocking AI crawlers by default for some accounts since 15 Sep 2026; ChatGPT's and Claude's app directories for MCP servers.
  - Measured live: DNSSEC off (no DS record; registrar Wix, expiry 15 Aug 2027, transfer lock on); SPF, DKIM and DMARC present; `/mcp` answers with 21 read-only tools, each annotated; the extension still shows the retired logo; `/editorial-policy`, `/corrections`, `/data-sources`, `/team` and `/methodology` answer 404; `robots.txt` has no Cloudflare-added lines.
  - Wrote `COVERAGE-2026-12.md` (every item with its status and owner) and `BROWSER-PROMPTS-2026-12.md` (P1 to P12), added stages S9 to S11 (workspace tasks #677 to #679), and the social banners to S1 (#661).
- **13 Dec 2026, the founder's P3 and P1 reports**:
  - Recorded both in the measurements log.
  - Fixed what they showed, one task and pull request each: crawl waste (task #681, PR #1524) and old build files kept after a deploy (task #682, PR #1525).
  - Sharpened P2 (Bing) and P12 (monthly) with what the two reports taught.
  - Then the founder's P2 report: recorded; `/compare` no longer moves to a default pair (task #683, PR #1531; `/sip-calculator`'s "redirect" turned out to be Bing's crawl of 15 Nov, and the page is fine today), and the description length is fixed (task #684, PR #1530); P9 gained three glossary questions where Copilot already cites FinLit.
- **13 Dec 2026, stage S1 (task #661, PR #1532):** the share picture, the publisher logos and the social banners on the 6 Dec logo pack; `llms.txt` and the site shell without retired names; the gold and silver ETF article reworded to describe. Details in S1 above.
- **13 Dec 2026, stage S2 (task #662):** each value under ETFs, IPOs, sectors, superinvestors, timeline, Prism, the F&O Academy, the blog, funds and legal is looked up; a made-up one is a 404, a real one has its own head; ETFs, IPOs, tracked investors and the Academy's 58 lessons and tools joined the sitemap. Details in S2 above.

## Next step
1. The first unchecked stage of the pipeline at the top of this file (S3, company pages for every company, task #663), as its own task and pull request. After S1 is live: the founder's P5 (profiles on the new logo; step 12 checks the share preview).
2. When the owner sends the GA4 Measurement ID: analytics step 2 (consent banner + GA4 after consent).
3. The founder: P3, P1 and P2 are done (13 Dec 2026). Next: P9 (the AI answers panel, at any time) and P4 (in the 21:30–23:00 IST window), then the rest of `BROWSER-PROMPTS-2026-12.md` in its order, pasting each FINAL REPORT here. Still open: the Instagram platform property (P1 step 14); `/sip-calculator` in Bing's URL Submission and Google's Request indexing (now); Bing's Site Scan in the evening window; team members whenever the founder chooses.
