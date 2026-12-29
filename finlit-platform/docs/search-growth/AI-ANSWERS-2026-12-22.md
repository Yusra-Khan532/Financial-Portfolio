# Ready for AI answers and agents: every public page type, 22 Dec 2026

*Workspace task #913, asked by the owner's team on 22 Dec 2026. One live page of each public page type (74 pages), fetched once each as GPTBot, 1.5 seconds apart, on 22 Dec 2026. `/prism` was not read: `robots.txt` asks AI crawlers to stay out. `BROWSER-PROMPTS-2026-12.md` P9 and P12 measure whether AI tools name FinLit; this file measures whether the pages are ready to be quoted.*

**Result: 6.2 of 10 before, 8.0 of 10 after this pull request.** "After" is worked out from this branch, not measured live: the Learn, glossary, fund, ETF and IPO rows are rendered from the branch (funds, ETF and IPO with the tests' made-up figures, Learn from the repo's stored text), and the other rows add the two changes every page of their kind gets. Run the live check after the deploy.

## What each column asks (one point each)
| Column | A point when |
|---|---|
| Answer first | the first paragraph is a sentence of 12 words or more, not a label such as "Economy · Inflation" |
| Question headings | at least one H2 or H3 of the page's own is a question or a how, why or what line |
| 3+ headings | the page's own text has three headings or more |
| Data | JSON-LD beyond the breadcrumb, saying only what the page shows |
| Copy named | the page's head names its Markdown copy |
| Dated | the page's own text carries a year |
| Sources | the text names where the figures come from (SEBI, NSE, BSE, AMFI, RBI, MoSPI, filings) |
| Links | three links or more in the page's own text |

Two more points are not columns: half or more of the crawler text is the page's own ("own words of all words" shows the counts), and labels for agents. Labels were read in a browser on 13 of these pages: every visible link, button and field had a name (0 without one, of 2,285), and each page had one H1 and one main area. That point is given to every row; the other pages were not read in a browser. The accessibility audit (task #671) covers contrast and roles.

A script gives the points, so they find missing parts; they do not judge how good the writing is.

| Page | Own words of all words | Answer first | Question headings | 3+ headings | Data | Copy named | Dated | Sources | Links | Before | After |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `/about` | 385 of 662 | yes | yes | yes | no | no | yes | yes | yes | 8 | 10 |
| `/blog` | 249 of 526 | yes | no | no | yes | no | yes | yes | yes | 6 | 7 |
| `/blog/what-is-repo-rate` | 774 of 1057 | yes | yes | yes | yes | no | yes | yes | yes | 9 | 10 |
| `/browser-extension` | 317 of 598 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/calculators` | 418 of 686 | yes | no | no | no | no | no | yes | yes | 5 | 7 |
| `/companies` | 364 of 638 | yes | no | yes | yes | no | no | yes | yes | 7 | 8 |
| `/companies/t` | 2505 of 2782 | yes | no | no | yes | no | no | yes | yes | 6 | 7 |
| `/compare` | 308 of 587 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/concalls` | 322 of 600 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/contact` | 223 of 505 | yes | yes | yes | no | no | no | yes | no | 5 | 7 |
| `/corrections` | 706 of 976 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/data-sources` | 929 of 1200 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/dcf-calculator` | 345 of 621 | yes | yes | yes | yes | no | no | yes | yes | 8 | 9 |
| `/discover` | 370 of 653 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/documents` | 232 of 508 | yes | no | yes | no | no | no | yes | yes | 5 | 7 |
| `/editorial-policy` | 1137 of 1414 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/eps-calculator` | 326 of 599 | yes | no | yes | yes | no | no | yes | yes | 7 | 8 |
| `/etfs` | 340 of 621 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/etfs/NIFTYBEES` | 335 of 619 | yes | no | no | yes | no | yes | yes | yes | 7 | 9 |
| `/faq` | 326 of 599 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/fii-dii` | 310 of 585 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/fund-score-screener` | 311 of 581 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/funds` | 332 of 603 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/funds/103490` | 314 of 598 | yes | no | no | yes | no | yes | yes | yes | 7 | 9 |
| `/glossary` | 334 of 614 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/glossary/loan-spread` | 97 of 389 | yes | no | no | yes | no | no | no | no | 3 | 7 |
| `/glossary/mcp-model-context-protocol` | 97 of 389 | yes | no | no | yes | no | no | no | no | 3 | 7 |
| `/glossary/return-on-capital-employed-roce` | 522 of 806 | yes | yes | yes | yes | no | yes | yes | yes | 9 | 10 |
| `/` | 357 of 638 | yes | yes | yes | yes | no | no | yes | yes | 8 | 9 |
| `/ipo` | 338 of 617 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/ipo/1913` | 375 of 659 | no | no | no | no | no | yes | yes | yes | 5 | 8 |
| `/leadership-label` | 305 of 582 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/learn` | 334 of 614 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/learn/economy/cpi-inflation` | 457 of 745 | no | yes | yes | yes | no | yes | yes | no | 7 | 10 |
| `/learn/fno-academy` | 361 of 643 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/learn/fno-academy/delta` | 327 of 611 | yes | no | no | yes | no | no | yes | no | 5 | 6 |
| `/learn/indices/nifty-50` | 333 of 621 | no | yes | yes | yes | no | yes | yes | no | 7 | 10 |
| `/learn/sector-rotation` | 333 of 611 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/learn/sector-signals` | 316 of 594 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/learn/sectors/chemicals/chemicals-petrochemicals/specialty-chemicals` | 857 of 1145 | no | yes | yes | yes | no | yes | yes | no | 7 | 10 |
| `/learn/tools/stock-screener` | 503 of 791 | no | yes | yes | yes | no | yes | no | no | 6 | 9 |
| `/legal/disclosures` | 364 of 648 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/legal/privacy` | 499 of 783 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/macro` | 303 of 577 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/markets` | 341 of 616 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/markets/block-bulk-deals` | 251 of 526 | yes | no | yes | no | no | no | yes | yes | 5 | 7 |
| `/markets/seasonality` | 320 of 598 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/methodology` | 446 of 692 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/methodology/mf-score` | 347 of 618 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/news` | 362 of 635 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/news/journal` | 276 of 548 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/plans` | 305 of 589 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/research` | 249 of 521 | yes | no | yes | no | no | no | yes | yes | 5 | 7 |
| `/research/data` | 105 of 395 | yes | no | no | yes | no | yes | yes | no | 5 | 6 |
| `/research/data/debt-free-listed-companies-india-december-2026` | 572 of 855 | yes | no | yes | yes | no | yes | yes | yes | 8 | 9 |
| `/results` | 312 of 594 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/screener` | 324 of 608 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/sectors` | 261 of 544 | yes | no | yes | no | no | no | yes | no | 4 | 6 |
| `/services` | 308 of 588 | yes | yes | yes | no | no | no | yes | no | 6 | 8 |
| `/sharpe-ratio-calculator` | 343 of 619 | yes | no | yes | yes | no | no | yes | yes | 7 | 8 |
| `/sip-calculator` | 348 of 625 | yes | yes | yes | yes | no | no | yes | no | 7 | 8 |
| `/sip-pulse` | 342 of 619 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/sortino-ratio-calculator` | 342 of 618 | yes | no | yes | yes | no | no | yes | yes | 7 | 8 |
| `/status` | 246 of 528 | yes | no | yes | no | no | no | yes | no | 4 | 6 |
| `/stocks/539149` | 64 of 348 | yes | no | no | yes | no | no | yes | no | 4 | 5 |
| `/stocks/HDFCBANK` | 569 of 835 | yes | yes | yes | yes | no | yes | yes | yes | 9 | 10 |
| `/stocks/TCS` | 615 of 873 | yes | yes | yes | yes | no | yes | yes | yes | 9 | 10 |
| `/superinvestors` | 348 of 628 | yes | no | yes | no | no | no | yes | no | 5 | 7 |
| `/superinvestors/rekha-jhunjhunwala` | 108 of 392 | yes | no | no | yes | no | no | yes | no | 4 | 5 |
| `/tools` | 297 of 573 | yes | no | yes | no | no | no | yes | yes | 6 | 8 |
| `/why-we-exist` | 278 of 559 | yes | no | yes | no | no | no | yes | no | 4 | 6 |
| `/world/gauges` | 303 of 577 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/world/sources` | 343 of 617 | yes | yes | yes | no | no | no | yes | yes | 7 | 9 |
| `/xirr-calculator` | 346 of 624 | yes | no | yes | yes | no | no | yes | yes | 7 | 8 |

The columns show the state **before**.

## What was wrong for a whole page type, and what changed
| Page type | Pages in the sitemap | Before | After |
|---|---|---|---|
| Learn docs | 372 | Opened with a label ("Economy · Inflation"). Each section was one paragraph with every tag removed, cut at 1,500 characters: tables became a row of numbers, questions were not headings, source links were lost | Opens with its answer, then its release line or "Data as of". Tables, lists, questions as headings, source links and related docs are kept, and nothing is cut. The Article data says when some parts need a plan |
| Glossary terms | 1,273 | No heading on most terms, no link to another term, and a definition that did not name the term. This is the only page type Bing cites (110 citations) | The definition names its term. Why it matters, How to use it, Formula and How FinLit measures it are headings, as on the card. Six terms of the same topic are linked, so every term is reached from another one |
| Funds, ETFs, IPOs | 1,734, 369 and 1,639 | One run of up to 20 sentences with no heading | Named parts (NAV, Past returns, Ups and downs, Fund size and expense ratio; Subscription, Listing and trading, From the offer document). A part with no figure has no heading |
| Fixed pages (hubs, guides, policies) | about 60 | Only a breadcrumb in the data | WebPage data with the page's own H1 and description, tied to FinLit's one identity |
| Company pages | 5,849 | "P/E ratio was 17.60 as of last twelve months" | "was 17.60 on the earnings of the last twelve months" (the report shows the same words) |
| Every page that may be indexed | about 11,400 | Markdown copies existed, but only `llms.txt` said so | Each page's head names its copy (`rel="alternate" type="text/markdown"`) |

**Second part (same pull request; not counted in the scores above):**
- `/research/data` had 105 words of its own. It now opens with what the data stories are, how often they come and what they are made from, then lists each story with the day its figures were read, then says how a story is made. The page shows the same words.
- An IPO page opened with its name and board only. Its first paragraph now says what the issue is, its bidding dates, its price, its size and where it stands. A figure that is not stored is left out.

## Texts that still promised a public MCP server
The server, its page and `/.well-known/mcp.json` are for administrators only since 21 Dec 2026 (the owner, task #905).
- **Public, fixed here:** the glossary term "MCP (Model Context Protocol)" offered "a free, read-only MCP connection". It was on its page, in its JSON-LD, in the Markdown copy, in FinLit AI's glossary and in the browser extension. It now only explains the term.
- **Public and right already:** `llms.txt`, the menus, `/plans`, the Learn guide (unpublished) and the privacy notice, which says only administrators can use the connector.
- **Prompts and texts to paste, fixed here:** browser prompt P6, the Product Hunt text in both profile checklists, the terms draft for the lawyer and its facts list, `COVERAGE-2026-12.md`, `QUEUE.md`, and the two listing packages' READMEs.
- **Outside, not changed:** see the owner's list.

## What needs the owner
1. **The official MCP Registry** still lists `com.finlitventures/finlit` 1.0.0 as active, "Free, read-only ..." (read 22 Dec 2026), and Glama shows a page made from it (`glama.ai/mcp/connectors/com.finlitventures/finlit`). Anyone who follows it is refused. Decide: withdraw it, or leave it until the plan for the server is decided. To withdraw, tell Claude Code "withdraw the MCP Registry entry": it needs a new key pair and one deploy, because the first key was deleted (`deploy/mcp-registry/README.md`).
2. **Claude's connector directory:** the listing was "Approved, not published" when last recorded (17 Dec). Its public page could not be read from here (403). Open https://claude.ai/directory/manage/finlit , check that the status is still not published, and do not click Publish. Do not run prompt P6 part A4.
3. **ChatGPT's plugin directory:** do not upload the package (prompt P6 part B) while the server is closed.
4. **Named authors** (task #784): the names, roles and finance background of the people who write and check the pages, and who may be named. No page can carry a true author line without them.
5. **Being named in category answers** (0 of 103 in December) depends mostly on other sites. The site cannot fix it. The open steps are the comparison pages' OK and lawyer's read (task #785) and the outreach replies due 25 Dec.

## Left open, with the reason
- **No date on the fixed pages:** none is stored for them, and an invented one would be wrong. Their figures are drawn in the browser; the crawler text describes the page.
- **Company pages without figures** (`/stocks/539149`): stage S3 (task #663) owns them.
- **`/superinvestors/<name>` had 108 words** of its own on the page read: its holdings were not in the crawler text on that request. Not looked into here.
- **Question headings on hubs:** not added, because the pages do not answer such questions in their text.
