# Everything search and AI covers, and who does each part (12 Dec 2026)

*Pranjal Jain asked on 12 Dec 2026 for a prompt for the browser assistant (Claude in Chrome) covering all of SEO, AEO, AXO, AIO, GEO "and everything else, so nothing is missed", and for deeper research into what more can be done. This file is the full map. Every line has a status and an owner. The prompts for the browser parts are in `BROWSER-PROMPTS-2026-12.md`; the code parts are stages of the Pipeline in `PROGRESS.md`; the measured problems are in `AUDIT-2026-12-12.md`.*

*Statuses corrected on 28 Dec 2026 where they contradicted `QUEUE.md`, which holds the current state of every item. The rest is the map as it was drawn on 12 Dec.*

**Status words:**
- **Done**: live and checked (the date says when).
- **S1–S11**: a code stage in `PROGRESS.md` (one workspace task and one pull request each).
- **L1–L9**: a launch-readiness stage in `docs/launch-readiness/PROGRESS.md`.
- **P1–P12**: a browser-assistant prompt in `BROWSER-PROMPTS-2026-12.md`, run by the founder in his signed-in browser.
- **Founder**: a decision, a fact or an action only the founder or the team can give.
- **Later**: worth doing, not now, with the reason.

**The words, in one line each:**
- **SEO**: rank in normal search results (Google, Bing).
- **AEO** (answer engine optimisation): be the direct answer (featured snippets, "People also ask", voice answers).
- **GEO / LLMO** (generative engine optimisation): be named and cited in AI answers (ChatGPT, Gemini, Claude, Perplexity, Copilot, Meta AI, Grok).
- **AIO**: Google's AI Overviews and AI Mode in particular.
- **AXO** (agent experience optimisation): AI agents that act for a person (open pages, fill forms, call tools) can use FinLit.
- **SXO**: the visit itself is fast and useful once someone arrives.
- Plus entity work (Google and the AI models know what "FinLit" is), off-site work (other sites talk about FinLit), measurement, and the rules for a finance site.

---

## What the research of 12 Dec 2026 adds to the 27 Nov brief

Each point was checked against the sources listed at the end; where sources disagree, the line says so.

1. **Google AI features need nothing special.** Google's guide (first published May 2026) says AI Overviews and AI Mode only need a page that is indexed and allowed a snippet. It lists `llms.txt`, "AI schema" and AI-only rewrites as not needed. So the code work stays normal SEO done well: S2 to S6.
2. **Search Console now reports AI clicks.** The generative-AI report (AI Overviews and AI Mode together) gained clicks and CTR on 1 Dec 2026. Google Analytics gained a matching report on 10 Dec 2026, read from a linked Search Console property. P1 and P8 read and link them.
3. **Search Console takes social channels.** "Platform properties" for YouTube, Instagram, TikTok and X show how those channels do in Google Search (global since July 2026). P1 and P5 add them.
4. **Cloudflare can block AI crawlers even when `robots.txt` allows them.** Several sources report new defaults from 15 Sep 2026 that block AI training and agent crawlers for some accounts (new domains, free plans or pages with ads); one source says the defaults allow everything. The only proof is FinLit's own dashboard. **This is the first thing to check (P3)**: a block there would hide FinLit from ChatGPT, Claude and Perplexity whatever the code does.
5. **Each AI tool reads a different index:**
   - Google AI Overviews, AI Mode and Gemini read Google's index.
   - ChatGPT search and Copilot read Bing plus OpenAI's own crawler.
   - Claude's web search is reported to use Brave Search; Anthropic lists Brave as a sub-processor for web search.
   - Perplexity has its own crawler.

   Brave has no webmaster console; a submit page (`search.brave.com/submit-url`) is reported (P5).
6. **Where AI answers take their brands from:** Reddit, YouTube, LinkedIn, Wikipedia and review sites (Trustpilot) are the most-cited domains across many 2026 studies; for finance, publishers such as Forbes and NerdWallet. FinLit must be talked about on those sites, honestly (P5, P10, P11; M4–M7).
7. **AI tools now have app directories:**
   - ChatGPT's directory (MCP apps, now called plugins) takes submissions with a domain check file at `/.well-known/openai-apps-challenge`.
   - Claude's connectors directory takes remote MCP servers (submitted from `claude.ai/directory/manage`, needs a paid Claude plan).
   - FinLit's `/mcp` server is live and ready: 21 read-only tools, each with annotations, checked 12 Dec 2026. Listing it is AXO and GEO at once (P6, S10).
8. **`llms.txt` is low value.** Studies of 2026 find most `llms.txt` files are never fetched by AI assistants; coding tools do read them. Keep it correct (S1), spend nothing more.
9. **Rich results keep shrinking.** FAQ rich results ended in May 2026; seven more types went in June 2025, and Practice Problem and Dataset in Nov 2025. Breadcrumb, Organization, Article and the normal snippets remain. FinLit keeps honest Q&A sections, because AI answers read them, with no expectation of rich results.
10. **Rules for an Indian finance site:**
    - SEBI's ban on regulated firms working with unregistered advisers is in force since 2024.
    - A circular of 26 Feb 2026 makes regulated firms show their registration on social media from 1 May 2026.
    - SEBI and Google work together against unregistered advice in ads; Google Play's verified badge is for broker apps only today.

    FinLit is not registered, so it must keep describing and never advise, and must never imply a registration (existing guard; Founder and lawyer for the wording on profiles).

---

## The map

### A. Crawling and indexing (technical SEO)
| Item | Status |
|---|---|
| `robots.txt`: private areas closed; AI crawlers (26 names, incl. OAI-SearchBot, Claude-SearchBot, PerplexityBot, Google-Extended) allowed on public pages, kept out of `/api/` and `/prism` | Done (checked 12 Dec) |
| Cloudflare's own AI-crawler settings agree with `robots.txt` (nothing blocked at the edge) | Done 13 Dec (P3): 36 crawlers, none blocked; Bot Preference Sync left on, because the served `robots.txt` is unchanged (measured) |
| Sitemap: 8,947 addresses, listed in `robots.txt`, submitted to Google and Bing | Done; **P1 (13 Dec 2026): Success, 8,942 discovered** |
| Real `lastmod` dates, a sitemap index, IndexNow pings for changed addresses only | Done 23 Dec (S4, task #664) |
| Duplicate heads on industry, ETF, superinvestor, timeline and Prism pages | Done 13 Dec (S2, task #662): each has its own head; ETFs, IPOs, tracked investors and F&O lessons indexed, the rest noindex |
| Made-up addresses answering 200 (soft 404) | Done 13 Dec (S2, task #662): every value is looked up; a made-up one is a 404 |
| `app.finlitventures.com` serving the whole site | Done 23 Dec (task #706): pages and site files 301 to the same path and query on `finlitventures.com`; `/api`, `/mcp`, `/.well-known`, `/assets`, `/version.json`, `/sw.js` stay (the extension and open tabs call them) |
| Canonicals, real 404s, HTTPS, HSTS, www to apex | Done |
| Google's view of each page type (URL Inspection: indexed? Google's chosen canonical?) | **P1, done 13 Dec 2026** (`/sip-calculator` not indexed yet: the founder asks for indexing) |
| Google's crawl health (crawl stats, response codes, host status) | **P1, done 13 Dec 2026**; follow-ups task #681 (crawl waste) and #682 (old build files) |
| Bing's crawl and index view; Bing Site Scan | **P2, done 13 Dec 2026** (1,794 indexed; Site Scan left for the evening window) |
| Weekly live audit of all of the above | Done (`seo-audit.yml`, first run 12 Dec) |

### B. What each page says (on-page SEO and AEO)
| Item | Status |
|---|---|
| Company pages: facts block on every company | Done 23 Dec (S3, task #663): 40 of 40 random pages (7 of 40 on 12 Dec) |
| Answer-first opening (40–60 words), question headings, tables, dated numbers | Done: S5 13 Dec, S3 23 Dec |
| Each page's own words first, the shared link block shorter | Done 13 Dec (S5, task #665) |
| Tool pages: definition, formula, worked example, FAQ, `WebApplication`; `/dcf-calculator`, `/calculators` hub | Done 13 Dec (S5) |
| `/methodology` hub and a crawler page for `/mcp` | Done 13 Dec (S5); `/mcp` is for administrators since 21 Dec |
| Glossary with live examples; pillar guides | Done 27 Dec (Phase 5, task #786): company examples on 22 ratio terms, five learning paths |
| Monthly original data stories (earn links and citations) | Story 1 done 22 Dec (Phase 6, task #787); the January story needs the founder's OK |
| Hindi and other Indian languages (real translation, `hreflang`) | Later: after S3 to S6, one pilot section first |

### C. Trust for a money site (E-E-A-T, YMYL)
| Item | Status |
|---|---|
| About, Contact, FAQ, Terms, Privacy, Research disclosures | Done (live) |
| Editorial policy, corrections policy, data sources page | Done 22 Dec (S11, task #679) |
| Team page with named people and their finance background; author and reviewer lines on articles with `Person` data | The founder and co-founders on `/about`: done 28 Dec (S8, task #784). Author and reviewer lines: Founder, who writes and reviews |
| Company identity (legal name, CIN, address) on Contact and in `Organization` | Founder facts (L-checklist item 3) |
| Privacy notice with today's facts (hosting, processors) | Done 27 Dec (task #689); the lawyer's read: Founder |
| "Describe, never advise" guard on every crawler page | Done (tests), kept in every stage |

### D. Entity: Google and the AI models know what FinLit is
| Item | Status |
|---|---|
| `Organization` data: name FinLit, alternateName FinLit Ventures, founder, area India, contact | Done (27 Nov) |
| `sameAs`: LinkedIn and Instagram today; X, YouTube, Crunchbase, Facebook, Chrome Web Store as each is confirmed | Done 18 Dec: LinkedIn, Instagram, X, YouTube, Crunchbase; Wellfound 22 Dec (task #765) |
| Same name, descriptor and new logo on every profile | **P5** (sharpened 13 Dec: AI answers warn about similarly named companies). 13 Dec: LinkedIn, Instagram, X, the new YouTube channel and Crunchbase done; no Facebook Page (founder's choice) |
| The site says who FinLit is, apart from similar names (Organization data, `llms.txt`, About) | Code, workspace task #686 (from P9, 13 Dec 2026) |
| The extension's icon and store pictures on the current logo | Done 27 Dec (S9, task #677): version 1.6.0 is in the Chrome Web Store |
| Share image, article logos and social banners on the new logo | Done in S1 (task #661, 13 Dec): `/brand/finlit-share-1200x630.png`, publisher logo `finlit-lockup-light@1x.png`, banners in `/brand/social/` |
| Knowledge panel: claim it once one appears for "FinLit Ventures" | P5 checks (13 Dec: none yet); P12 re-checks; Founder claims |
| Wikidata entry | Later: only after independent press coverage exists (never self-written Wikipedia) |
| Crunchbase, AlternativeTo, Tracxn, Inc42 listings | P5 (13 Dec: Crunchbase updated with the new logo and our texts; AlternativeTo pending in its normal queue since 27 Nov, with a suggested edit sent 13 Dec (the new icon, our texts, pricing, the profile links); none on Inc42, YourStory). 27 Dec: Tracxn claimed, its edits are open; further changes to profiles are paused by the owner |

### E. Being named and cited by AI (GEO, AIO)
| Item | Status |
|---|---|
| Crawler-readable text without JavaScript on every page | Done 23 Dec (S3, S5) |
| Present in Google (AI Overviews, AI Mode, Gemini), Bing (ChatGPT, Copilot), Brave (Claude) | P1, P2, P5 (Brave) |
| AI-feature clicks in Search Console; citations in Bing's AI Performance | P1, P2, monthly P12 |
| Fixed panel of 60 questions in 7 AI tools (plus Meta AI), monthly | **P9**: Dec 2026 baseline, parts 1 and 2 run 13 Dec (5 places done, Perplexity to Q8; Copilot and the rest of Perplexity to resume). FinLit named only for its own name (Q20); 0 of 103 category answers. Read in `AI-PANEL.md` |
| The 30–50 outside pages AI cites for category questions, with how to reach each | **P10** (then M4 pitches, sent by the founder) |
| Honest comparison pages (dated facts, FinLit not ranked first) | M3, needs Founder OK and a lawyer's read |
| Reddit, Quora, YouTube, LinkedIn: real people, always disclosed, education only | **P11** finds threads; Founder answers (M6 guide) |
| Reviews (Trustpilot profile claimed; no incentives, no fake reviews) | P5 claims; real users review over time |
| Data stories pitched to finance media (M7) | Phase 6 + Founder |
| AI crawler visits counted per bot per day (are they reading FinLit?) | Done 27 Dec (S10, task #678): Console > Monitoring |
| AI-assistant referrals counted as their own source | Done (own visit counter) |
| Never opt out of Google's AI features in Search Console | P1 confirms |

### F. Agents (AXO)
| Item | Status |
|---|---|
| MCP server `/mcp`, 21 read-only tools with annotations, `/.well-known/mcp.json` | Administrators only since 21 Dec 2026 (the owner, task #905); the three listing rows below are on hold until its plan is decided |
| Listed in Claude's connectors directory | **P6** |
| Listed in ChatGPT's apps/plugins directory: domain check file `/.well-known/openai-apps-challenge` | **S10** serves it from a server setting; **P6** gets the value, then submits |
| Listed in the official MCP Registry (`server.json`) and the main MCP directories (Smithery, Glama, PulseMCP, mcp.so) | S10 (registry), **P6** (directories). 13 Dec, P6 part A: none listed. Claude's directory could not connect (fixed by task #695; part A2 retries); Smithery closed, PulseMCP paused and reads the registry, Glama appears to read it, mcp.so paid only; OpenAI needs a plugin ZIP (S10) |
| Pages work without JavaScript for agents that only read HTML | Done 26 Dec |
| Labelled buttons and fields (agents use the accessibility tree) | Done 22 Dec (L5, task #671) |
| No CAPTCHA or bot challenge on public pages for verified agents | Done 13 Dec (P3) |
| Plans and prices readable as text on `/plans` | Done (one source, `goliveData.js`) |

### G. Speed and the visit (SXO, Core Web Vitals)
| Item | Status |
|---|---|
| Home 4.5 s, company page 9.4 s to main content on a mid phone (lab, 12 Dec) | S6 (task #666): the company page's aims are met, home is open |
| Real-visitor Core Web Vitals in the admin console | Done 23 Dec (L6, task #672) |
| Search Console's Core Web Vitals report (real Chrome users) | **P1**, monthly P12 |
| Edge caching of public pages, never mixing people | Done 24 Dec (L7, task #673) |
| Server in Mumbai instead of Sydney | The decision page is written (L4, task #670); Founder decides by the end of February 2027 |

### H. Images, video, social search, Discover
| Item | Status |
|---|---|
| `max-image-preview:large` on pages (Discover, large previews) | Done |
| New share image, social banners | Done in S1 (13 Dec); the preview check is P5 step 12 |
| YouTube channel with short "how to read" videos from real filings | Made 13 Dec (P5): https://www.youtube.com/@FinlitVentures ; Founder and team make videos |
| Search Console platform properties for YouTube, Instagram, X | **P1 / P5** (13 Dec: X added; YouTube: Search Console offers only channels linked directly to the signed-in account, so the FinLit brand channel waits; Instagram @finlit.ventures added in P5's last steps) |
| Article data with a named author for Discover and Top Stories | S8 after Founder facts |
| Google "preferred sources" | Later: only sites that show in Top Stories qualify |

### I. Local listings
| Item | Status |
|---|---|
| Google Business Profile | Not eligible: Google's rules exclude online-only businesses. Skip. |
| Bing Places, Apple Business Connect | Skip for the same reason |

### J. Measurement
| Item | Status |
|---|---|
| Search Console (Domain property, sitemap) | Done 27 Nov; full baseline **P1, done 13 Dec 2026** (PROGRESS.md measurements log) |
| Bing Webmaster (AI Performance: 0 citations on 27 Nov) | Done 27 Nov; full baseline **P2, done 13 Dec 2026: 82 Copilot citations, 29 Nov to 11 Dec, all glossary** |
| Own cookie-free visit counter (Console > Visitors) | Done |
| GA4 after consent (owner's "both, in two steps") | **P8 done 13 Dec 2026**: property made (Measurement ID `G-5LBVRHGNM0`), Search Console linked. **Built 13 Dec 2026 (task #685, PR #1540)**: the cookie card, GA4 only after Accept, the CSP and the privacy section. **P8 part 2 done 13 Dec 2026**: Google's history setting is off (checked in the stream's script); the card, Accept, Realtime, Cookie settings and Decline work; page titles fixed by task #692 (PR #1554). The Generative AI report is not there yet (P12) |
| Weekly audit on GitHub | Done |
| Monthly numbers into `PROGRESS.md` | **P12** each month |

### K. Domain, email and accounts (protects everything above)
| Item | Status |
|---|---|
| DNSSEC: off (no DS record at the registry, checked 12 Dec); registrar is Wix, DNS at Cloudflare | **P4** (in the quiet gap 21:30–23:00 IST) |
| Domain renewal: expires 15 Aug 2027; auto-renew and transfer lock on | Done 14 Dec (P4) |
| 2-step login on Google, Microsoft, Cloudflare, Wix, GitHub and every social account | The founder decided no; not raised again |
| Email: SPF, DKIM (Resend) and DMARC (`p=quarantine`) present (checked 12 Dec) | Done |
| MTA-STS and TLS reports; BIMI (logo in Gmail, needs a registered trademark) | Later |
| `security.txt`, CAA records | Done |

---

## The order (what to do first)

1. **P3 Cloudflare** (a block there hides FinLit from AI answers whatever else is done), then **P1 Search Console** and **P2 Bing** (the baseline).
2. **P4 domain safety** in the next quiet gap (21:30–23:00 IST).
3. Code, one stage at a time: **S1** (logo in shares, `llms.txt`, banners), **S2**, **S3**, **S4**, **S5**, **S6**, then **S9** (extension logo), **S10** (agent channels, AI crawler counts) and **S11** (trust pages).
4. **P5 profiles** once S1's banners are live. **P6 directories** part A now and part B after S10. **P7 Chrome Web Store** after S9. **P8 GA4** any time.
5. **P9 AI panel** baseline now (it shows where FinLit starts), then **P10** and **P11** from its results.
6. **P12** on the first Monday of every month.

## Sources (12 Dec 2026)
- Google, generative-AI reports in Search Console (June 2026): https://developers.google.com/search/blog/2026/06/gen-ai-performance-reports
- AI clicks in Search Console (Dec 2026): https://searchengineland.com/google-search-console-adds-ai-click-data-query-groups-impression-share-more-503204
- Platform properties: https://developers.google.com/search/blog/2026/07/platform-properties-social-video-guide and https://support.google.com/webmasters/answer/17148418
- Google's AI optimisation guide, summarised: https://www.webfx.com/blog/ai/how-to-optimize-for-ai-search/
- Structured data retirements: https://developers.google.com/search/updates
- Cloudflare AI crawler defaults (secondary, conflicting): https://hosting.com/learn/cloudflares-new-ai-crawler-defaults-and-what-they-mean-for-site-owners/ and https://kagentx.com/guides/cloudflare-ai-crawl-control/
- Cloudflare Crawler Hints: https://developers.cloudflare.com/cache/advanced-configuration/crawler-hints/
- Bing AI Performance: https://www.searchenginejournal.com/bing-webmaster-tools-adds-ai-citation-performance-data/566874/
- AI crawler names: https://citecheck.torontosoft.com/guides/ai-crawlers-robots-txt
- Claude web search and Brave: https://techcrunch.com/2025/03/21/anthropic-appears-to-be-using-brave-to-power-web-searches-for-its-claude-chatbot/
- Brave submit page (community answer): https://community.brave.com/t/how-to-add-website-brave-search-engine/419225/3
- Most-cited domains: https://searchengineland.com/ai-search-engines-cite-reddit-youtube-and-linkedin-most-study-473138 and https://kime.ai/blog/the-5-most-cited-domains-in-ai-answers-2026-kime-research
- `llms.txt` use: https://ahrefs.com/blog/llmstxt-study/
- ChatGPT app submissions: https://openai.com/index/developers-can-now-submit-apps-to-chatgpt/ ; Claude connector submissions: https://claude.com/docs/connectors/building/submission
- AXO: https://www.agentexperiences.com/websites/what-is-axo
- SEBI finfluencer rules, 2026: https://blog.primelegal.in/sebi-finfluencer-regulations-2026-guide/
- Google Business Profile eligibility: https://support.google.com/business/answer/13763036
- Google preferred sources: https://developers.google.com/search/docs/appearance/preferred-sources
