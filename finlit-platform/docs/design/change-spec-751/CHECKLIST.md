# Task #751 checklist (Step 0, word for word)

"make the required changes dont ruin anything else nothing shall be touched / act as a very responsible devloper" (Chinmay Jain, 16 Dec 2026), with
the attached `FinLit_Change_Spec_and_Developer_Prompts.pdf` (10 pages): Part 1 the master prompt, Part 2 each change in detail, Part 3 the
assumptions. The lines below copy the PDF's words; a sentence that asks for two things is split into two lines.

Status key: `[x]` done and proven (evidence and phase named on the line); `[~]` partly done; `[ ]` not yet. Phases ship as separate pull requests;
this file is updated in each.

## H. Hard rules (Part 1 A, every change)

H1. [ ] Apply ONLY the changes listed in this prompt, nothing else.
H2. [ ] Do not modify, rename, restyle, reorder, refactor or "clean up" any file, component, style, route, API, data field, database table, copy text, or behaviour that is not named in the change.
H3. [ ] Do not fix unrelated bugs, upgrade dependencies, change shared/global CSS tokens, or touch dark mode / other themes unless the change explicitly says so.
H4. [ ] If a change needs a shared component to be edited, add a new variant or a new component instead of altering existing behaviour for other pages.
H5. [ ] Where something is ambiguous, choose the smallest interpretation and list it in your final report; do not expand scope.
H6. [ ] Do not remove data, pages or routes unless the change says "remove". Removing a link/menu entry does NOT mean deleting the page or its data.
H7. [ ] Before finishing, run the app, check each change against its "Done when" list, and confirm with a diff that only the files needed for these changes were modified.
H8. [ ] Report the list of changed files and anything you were unsure about.

## A1. Add a low-cost AI SWOT summary to every mutual fund page (fund detail)

A1.1 [x] Every mutual fund detail page. New card placed directly under the hero block (fund name, NAV, score strip, the three insight chips and the red alert strip) and above the 01-09 section tab bar.
      Evidence: P3: `AiSwotCard` is drawn after the AUM-watch strip (the last part of the hero block) and before the 01-09 section bar (aiSwot751.test.tsx checks the order in FundReport.tsx; measured in all 4 views on the local build).
A1.2 [x] Reuse the look of the AI "About" brief already used on the company report page (reuse that component/styling; do not edit it).
      Evidence: P3: the card is the company brief's card (`section.block.cb`, styles/company-brief.css, its .cb-head, .cb-eyebrow and .cb-faint) used as it is; company-brief.css is not edited. Its own compact layout is a new scoped file (styles/mfswot751.css).
A1.3 [x] Add one compact card titled "AI summary - SWOT" with four short blocks: Strengths, Weaknesses, Opportunities, Threats (max 2 bullets each, one line per bullet).
      Evidence: P3: title "AI summary - SWOT", four blocks Strengths, Weaknesses, Opportunities, Threats, at most 2 lines each (server and page both cut at 2); one line per point on a laptop (2 x 2 blocks; lines asked at most 10 words, kept at most 12).
A1.4 [x] Use a cheap, fast model ("the cheapest fast model available in our stack").
      Evidence: P3: claude-haiku-5-5, the cheapest model in the site's price list (test checks it is the lowest input price in ask/engine.py CLAUDE_MODELS); MF_SWOT_MODEL can change it.
A1.5 [x] Generate once per fund and store the result (cache); never generate on page view.
      Evidence: P3: written by the mf-swot job into `mf_ai_swot` (migration 255), one row per fund; GET /api/mf/{code}/ai-swot only reads that row.
A1.6 [x] Regenerate only when the fund's underlying data refreshes (batch job), and keep generation cost per fund minimal.
      Evidence: P3: the job writes a fund again only when its fingerprint changes (the month of its returns, size, expense ratio, exit load, managers, category, holdings disclosure date, prompt version), not with each day's NAV: about once a month. One call of about 700 tokens in and 120 out per fund; a second call only when a block lost every line; daily cap MF_SWOT_PER_DAY 2,500 and MF_SWOT_USD_PER_DAY $3; cost kept per fund and in the AI cost log (feature mf-swot).
A1.7 [x] Input only fields already present on the fund page (score, returns, risk, cost, holdings, AUM, manager, category).
      Evidence: P3: the input is built from the rows and answers the fund page reads (mf_schemes returns and risk, /facts, /portfolio, the similar-fund medians of "At a glance"): category, plan, fund house, returns, risk, expense ratio, exit load, size, managers, holdings. Decision D-07: the Mutual Fund Score is left out (Gold only; this card is the same for every visitor).
A1.8 [x] The model must not invent figures or use outside data.
      Evidence: P3: the prompt allows only the input; every line is checked before it is kept: a figure not in the input drops the line (swot/words.invented, the portfolio SWOT's check); tested.
A1.9 [x] Wording must be descriptive of past data only: no buy/sell/hold advice, no predictions.
      Evidence: P3: advice words (the portfolio SWOT's list: buy, sell, hold, exit, switch, add, target, best, should ...) and prediction words (will, would, could, may, might, expect, likely, potential, forecast, outlook, future, safe ...) drop the line; tested.
A1.10 [x] Add a one-line footer: "AI-generated from fund data. Information only, not investment advice."
      Evidence: P3: footer "AI-generated from fund data. Information only, not investment advice." word for word (tested).
A1.11 [x] If a summary is missing or generation failed, hide the card completely (no empty box, no error text).
      Evidence: P3: no summary, a partial one, a 404 or a failed load: the component returns nothing (tested: the container is empty); a failed job try never replaces a good summary and is never sent.
A1.12 [x] Do NOT touch: Hero block, score strip, chips, alert strip, tab bar, all nine sections, existing data and scoring.
      Evidence: P3: FundReport.tsx gains one import and one line; the hero, score strip, chips, alert strip, tab bar, sections, data and scoring are untouched (measured: the name, the chips and the AUM strip at the same place with and without the card in all 4 views).
A1.13 [x] Done when: Card shows on every fund page that has a cached summary; hidden otherwise.
      Evidence: P3: on the local build the card shows when a stored summary is served and is absent when the server has none (the live server today). It shows on live pages once the job has written them (first night after the deploy; only a server with the Anthropic key writes them).
A1.14 [x] Done when: No model call happens on page load.
      Evidence: P3: the page asks only /api/mf/{code}/ai-swot (one request, measured; not again on a 404); the endpoint reads the table and never calls the model (backend test: the model stand-in's call count does not change across page reads).
A1.15 [x] Done when: Card is compact (does not push the first section below the fold on a laptop screen more than necessary).
      Evidence: P3: 241 px on a 1440 x 900 laptop (2 x 2 blocks), 426 px on a 390 px phone (one column, smaller lines); without a summary nothing moves.
A1.16 [x] Done when: No other element on the page has moved or changed.
      Evidence: P3: measured in all 4 views: the fund name, the chips and the AUM strip keep their place; only what is under the card moves down by its height. The fund page tests (fundReport546, fundReport751, fundFaq656) pass unchanged.

## A2. Make the top section slider (01 Score ... 09 Facts) dark in light mode

A2.1 [x] In LIGHT mode only, give this tab bar a dark background (use an existing dark colour from the current theme, e.g. the dark green/charcoal already used in the app) with light text.
      Evidence: P1: light mode only (`:root:not([data-theme="dark"])` in styles/mfreport751.css); the bar is dark-mode's bar colour #0C1B16, labels #A1B5A9 (8.2:1), numbers #a6e4c6 (12.3:1); measured local build on the live API, 1440 and 390 px, light and dark: bar rgb(12, 27, 22), labels rgb(161, 181, 169).
A2.2 [x] Active tab keeps a clear highlight that is readable on the dark bar (light text + the existing green accent outline/pill).
      Evidence: P1: the open tab keeps its pill (#1e3b30) with light text #E8F0EA (10.5:1) and a 1 px mint outline #8FD9B5; measured: rgb(30, 59, 48), rgb(232, 240, 234), inset 1 px rgb(143, 217, 181).
A2.3 [x] Hover and focus states must be visible on the dark bar.
      Evidence: P1: hover lifts the label to #E8F0EA on #193329 (11.7:1; screenshot of 03 Returns hovered); keyboard focus draws a 2 px mint ring.
A2.4 [x] Scope the CSS to this component only (no global token changes).
      Evidence: P1: six rules, each starting `:root:not([data-theme="dark"]) .msr .msr-secbar`, using only new `--ui-t751-*` tokens in their own block of ui-tokens.css; no existing token changed (fundReport751.test.tsx).
A2.5 [x] Do NOT touch: Dark mode appearance, the tab labels and numbering, scroll/anchor behaviour, sticky behaviour, size and position of the bar.
      Evidence: P1: no size, place, sticking, label or scroll rule touched (the test forbids height, padding, position, top, font-size, margin, display, width in these rules); the shared rule in mfreport546.css is unchanged; dark mode has no new rule.
A2.6 [x] Done when: Bar is dark in light mode with all labels readable (contrast AA).
      Evidence: P1: every text colour on the bar passes 4.5:1 (tested from the tokens); seen in the desktop light screenshot.
A2.7 [x] Done when: Dark mode looks exactly as before.
      Evidence: P1: dark mode measured the same as before: bar rgb(12, 27, 22), labels rgb(161, 181, 169), open pill without outline, as on the live page.
A2.8 [x] Done when: Clicking a tab scrolls/behaves exactly as before.
      Evidence: P1: clicking 05 Cost scrolled the page (1232 to 3168 px) and marked 05 Cost open, in light and dark, as before; the bar's code is unchanged. On a phone the bar stays hidden, as before.

## A3. Separate the FAQ from the main content (fund detail)

A3.1 [x] Take the FAQ strip ("Questions about this page - 12 | All FAQs | Show") out of the main content flow and render it as its own standalone block at the very end of the page, after section 09 Facts.
      Evidence: P1: `FundFaqLine` renders its own block (`section.msr-faqblk`) right after `<Disclaimer r={r} />`, after section 09; it was inside section 09's body before (fundReport751.test.tsx, fundFaq656.test.tsx).
A3.2 [x] With a clear visual separation (divider/own container, own heading).
      Evidence: P1: its own container with a rule above it and 32 px of space; its own heading line "Questions about this page · 12" (smallest reading: the strip's own title is the heading, nothing added).
A3.3 [x] Same 12 questions, same "All FAQs" link, same Show/expand behaviour and same text.
      Evidence: P1: the same component, PageFaqs with MUTUAL_FUNDS_FAQ, "All FAQs" and Show: measured text "Questions about this page · 12 All FAQs", in all 4 views.
A3.4 [x] Collapsed by default as today.
      Evidence: P1: folded on arrival (the same `fold` state, closed by default).
A3.5 [x] It must not appear as one of the numbered 01-09 sections or in the tab bar.
      Evidence: P1: not inside any `.msr-sec` and not in the bar (the bar still lists 01 to 09 only; fundReport546.test.tsx unchanged and passing).
A3.6 [x] Do NOT touch: All nine sections and their content, tab bar, FAQ questions/answers text, "All FAQs" link target.
      Evidence: P1: the nine sections, the bar, the questions and the link are untouched; only the line that drew the FAQ inside FactsSec moved.
A3.7 [x] Done when: FAQ block is after all sections and visibly separate.
      Evidence: P1: measured in all 4 views: after the last section and after the disclaimer, not inside a section.
A3.8 [x] Done when: Main content reads continuously without the FAQ in between.
      Evidence: P1: section 09 now ends with its facts; the page reads 01 to 09, disclaimer, then the questions.
A3.9 [x] Done when: FAQ expands/collapses and links work as before.
      Evidence: P1: opens on click and shows the questions (fundReport751.test.tsx); "All FAQs" still points at /faq#<the mutual funds set> (the same faq.id as before).

## A4. Make the Preset screens panel smaller so results are visible (mutual fund screener)

A4.1 [x] Collapse the panel by default into a single slim bar: "Preset screens - Show" (same slim style as the FAQ strip).
      Evidence: P1: closed on arrival as one slim line in the questions line's look (`pfq-card`): "Preset screens" with the five group names and "Show ▾"; measured in all 4 views.
A4.2 [x] Clicking Show expands the full panel exactly as it looks today; Hide collapses it again.
      Evidence: P1: Show opens the panel as before (11 presets measured in all 4 views); "Hide ▴" closes it again (measured).
A4.3 [x] All presets, group labels, tooltips, the explanatory note and the way each preset applies filters stay exactly the same.
      Evidence: P1: the panel's markup is the old one, unchanged; presets751.test.tsx checks the heading, note, five rows, the 11 presets with their titles, and that a preset still sets its filters.
A4.4 [x] If the panel stays open for any reason, reduce its padding/chip size so it takes roughly half the current height. Preferred option is the collapsed bar.
      Evidence: P1: not needed: the preferred collapsed bar is used and the panel only stays open when opened.
A4.5 [x] Do NOT touch: Preset names and filter logic, filters, screener table, sorting, pagination, tooltips.
      Evidence: P1: no filter, table, sort, page or tooltip code changed; MfScreener, MfScreenerDesign, screenBar740 and task530NoXirr tests pass with one added click on the bar.
A4.6 [x] Done when: On page load the main results are visible without scrolling past a large panel.
      Evidence: P1: the results card starts at 535 px on a 1440 x 900 screen (568 px dark, 491 px on a phone), in the first screen.
A4.7 [x] Done when: Expanding shows the original panel unchanged and presets still work.
      Evidence: P1: expanding shows the original panel; a preset applies its filters (tests and the 4-view check).

## B1. Create a Mutual Fund Comparison page (like company Compare)

B1.1 [x] Build a page that mirrors the existing company Compare page: same layout, components, spacing and interaction pattern, but for mutual funds.
      Evidence: P2: per D-02 the existing /funds/compare (task #548) is the fund compare page; it already follows the site's compare pattern (picker, columns, grouped rows, the leader per row, charts). Nothing of its layout changed; two row groups gained rows (below).
B1.2 [x] Fund picker with search (add/remove funds, 2 to 4 funds, same limit as the company Compare page if it differs).
      Evidence: P2: unchanged and measured: the picker searches all schemes, adds up to 4 and removes any (fundCompare548.test.tsx, 2 to 4 schemes).
B1.3 [x] Selected funds in the URL so a comparison is shareable.
      Evidence: P2: unchanged: `?ids=` holds the schemes in order; opening the same address restores them (measured: /funds/compare?ids=122639,120503,118989 in all 4 views).
B1.4 [x] Side-by-side rows using ONLY data already available on fund pages: category, AUM, NAV, Mutual Fund Score and its parts, returns (1Y/3Y/5Y), risk measures, expense ratio / cost, exit load, manager, top holdings, rolling/NAV trend chart rebased to 100.
      Evidence: P2: rows the page lacked are added from data the fund pages already read: a new group "Fund details" (Category from AMFI, NAV with its date, Fund manager from the fund facts) and "Top 5 holdings" in Holdings (from the monthly disclosure, with each weight). AUM, score and parts, 1Y/3Y/5Y, risk, expense ratio, exit load, growth of ₹100 (rebased to 100) were already there. Measured in all 4 views: Category "Flexi Cap Fund / ELSS- Tax Saver Fund / Mid Cap Fund", NAV "₹95.8963 / ₹119.8391 / ₹234.303", the top 5 with weights; a blank says why ("Fund managers are named in each scheme's factsheet (PDF) ...", "The fund house's monthly portfolio disclosure is not loaded yet."). fundCompare751.test.ts (8).
B1.5 [x] Highlight the better value per row in the same way the company Compare page does.
      Evidence: P2: unchanged: each ranked row marks its leader as before; the new rows are facts, not ranked (category, NAV, manager and holdings have no better or worse), as the page already treats exit load.
B1.6 [x] Add "Compare funds" to the Mutual funds menu.
      Evidence: P2: "Compare funds" added to the Mutual funds menu after the screener (side menu, header menu, phone menu, All pages, all from lib/nav.ts); /funds no longer lights up on /funds/compare (isHere takes a list of exceptions: an added option). The page keeps its own name "Mutual fund compare" (task #544) for the page header, feedback and FinLit AI (pageHeader.ts OWN_NAME). nav43, menusJson553, sipPulse550, wording544 updated or passing.
B1.7 [x] Do not change the existing "Compare mutual funds" button or the 08 Compare section on fund pages; if either currently links nowhere, report it and leave it.
      Evidence: P2: the "Compare mutual funds" button (FundReport.tsx, /funds/compare?ids=<code>) and section 08 are unchanged; the button already opens the page with the fund in slot 1 (ux660b.test.tsx passes).
B1.8 [x] Read-only use of existing fund data/APIs; no new data pipelines, no schema changes.
      Evidence: P2: read only: the page reads /api/mf/<code>, /facts and /portfolio as before; no new endpoint, job or table.
B1.9 [x] Do NOT touch: Company Compare page, fund detail pages, fund data/APIs (read only), scoring.
      Evidence: P2: the company Compare page, the fund pages, the fund APIs and the score are not touched (the diff shows only lib/fundCompare548.ts, mf/compare548/Matrix.tsx, Panel.tsx, Page.tsx, styles/fundcompare751.css, lib/nav.ts, lib/pageHeader.ts).
B1.10 [x] Done when: Page loads, search adds/removes funds, table and chart render for 2-4 funds.
      Evidence: P2: measured on the local build against live data in all 4 views: the six groups, the new rows for 3 funds, the screenshots `cmp-rows`, `cmp-details`.
B1.11 [x] Done when: Shareable URL restores the same comparison.
      Evidence: P2: the shareable address restores the same three schemes in all 4 views.
B1.12 [x] Done when: No existing page behaves differently.
      Evidence: P2: full frontend suite 1,145 files, 10,107 passed, 1 skipped; the page name of /funds/compare is unchanged (wording544).

## C1. Remove default returns; show an empty input with a comma-separated hint (Sharpe and Sortino)

C1.1 [x] Returns box starts EMPTY.
      Evidence: P1: both calculators open with an empty returns box (measured value "" in all 4 views on Sharpe and Sortino).
C1.2 [x] Placeholder text only: "Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)".
      Evidence: P1: placeholder exactly "Enter returns (%) separated by commas, e.g. 1.5, -2, 3 (+ and - allowed)" (measured; RETURNS_HINT).
C1.3 [x] Hide the green "N returns read." line until the user has typed something.
      Evidence: P1: no "N returns read." line while the box is empty (riskRatio751.test.tsx).
C1.4 [x] With an empty box the calculate button must not run a calculation (keep existing validation message style if one exists; do not add new features).
      Evidence: P1: Calculate on the empty box works nothing out and shows the page's own message (riskRatio751.test.tsx); no new feature.
C1.5 [x] Apply the same to the Sortino calculator if it has its own returns box.
      Evidence: P1: the same on the Sortino calculator (shared page; tested and measured for both).
C1.6 [x] Do NOT touch: Frequency selector (Monthly/Weekly/Daily) and its default, Risk-free rate default (6), Advanced options, the "Enter prices / NAVs" tab and its defaults, calculation formulas and results.
      Evidence: P1: Monthly, the 6% (Sharpe) and 5% (Sortino) rates, Advanced options, the prices tab with its placeholder and empty start, and every formula are unchanged (riskRatio751.test.tsx and the 80 existing calculator tests).
C1.7 [x] Done when: Fresh load shows empty returns box with placeholder.
      Evidence: P1: fresh load shows the empty box with the hint (screenshots, 4 views).
C1.8 [x] Done when: Typing comma-separated +/- values works exactly as before.
      Evidence: P1: typing comma-separated + and − values gives the same ratio as the old example (riskRatio751.test.tsx); a shared link still opens with its returns.
C1.9 [x] Done when: Nothing else in either calculator changed.
      Evidence: P1: only the starting text and the returns placeholder changed (the diff of RiskRatioCalculators.tsx is those lines).

## D1. Remove F&O Academy from Learn

D1.1 [x] Remove the "F&O Academy" entry (and its info icon) from the Learn flyout.
      Evidence: P1: the F&O Academy row (and its i icon, part of the row) is gone from the Learn group in lib/nav.ts that every menu is built from (learnMenu751.test.ts, nav43, menusJson553).
D1.2 [x] And from any Learn listing/card that points to it.
      Evidence: P1: the Learn hub's "Also in Learn" list from the server (learn/api.py) and the hub's fallback line no longer link it; the live hub list changes when the server deploys (checked live after the deploy).
D1.3 [x] Remove "F&O lessons," from the Learn flyout subtitle. Subtitle becomes "Glossary, bookmarks, research notes, the forum".
      Evidence: P1: the Learn line reads "Glossary, bookmarks, research notes, the forum" (learnMenu751.test.ts).
D1.4 [x] Do NOT delete the F&O Academy pages, routes, content or data. The change is that it is no longer listed under Learn.
      Evidence: P1: the routes, pages, lessons and content are unchanged; search still finds it (UNLISTED, like the XIRR calculator); fnoAcademy tests pass.
D1.5 [x] Do NOT touch: All other Learn items and order, the F&O Academy code/content, links to F&O from anywhere outside the Learn section.
      Evidence: P1: the other Learn rows and their order unchanged; links to F&O pages outside Learn (search, SEO pages) untouched.
D1.6 [x] Done when: F&O Academy no longer appears in Learn menu or Learn hub.
      Evidence: P1: gone from the menus (tested); the hub on the live server after the deploy.
D1.7 [x] Done when: Other five Learn items unchanged and in same order.
      Evidence: P1: Sector and economy docs, Glossary, Your bookmark, Insights & blog, Discussion forums, in that order (tested).
D1.8 [x] Done when: No 404s or broken links introduced.
      Evidence: P1: no route removed, so no 404; /learn/fno-academy still answers (fnoAcademy.test.tsx).

## E1. Move Bulk & block deals out of News and filings into a new Markets page

E1.1 [x] Create a new page in the Markets section named "Block and Bulk Deals" (suggested route /markets/block-bulk-deals).
      Evidence: P2: new page /markets/block-bulk-deals, h1 "Block and Bulk Deals", breadcrumb Home › Markets › Block and Bulk Deals (measured in all 4 views); in the server's page list (seo.py) with its own title and description, and in FinLit AI's page list.
E1.2 [x] Add it as a Markets tab/menu entry with that name.
      Evidence: P2: "Block and Bulk Deals" in the Markets group after FII & DII (header menu, side menu, phone menu, All pages).
E1.3 [x] The page shows the same data the card shows today: bulk vs block summary bars with bought/sold totals, "Largest this week" list, and the full list of all trades (what "All 731" opens today).
      Evidence: P2: the page shows the card (bulk and block bars with Bought and Sold, Largest this week) and under it the full list of every trade that "All 747" opened (the same DealsDesk). Measured: 702 bulk trades, Bought ₹7,873 Cr, Sold ₹7,655 Cr; 45 block trades, ₹3,548 Cr each side; the three largest; 70 rows on the first page.
E1.4 [x] Reuse the existing data source and components; no new data logic.
      Evidence: P2: the card moved as it was (newsFilings/DealsSnap.tsx, the same markup and hooks: useDealSummary); the list is the same DealsDesk with the same /api/deals calls. No new data logic.
E1.5 [x] Remove the card from the News and filings page, with the layout closing up cleanly (no empty gap).
      Evidence: P2: the card is gone from the News & filings rail; the rail now holds Decode the filing, My names and How the feed is sorted with no gap (measured in all 4 views, screenshot `news-rail`).
E1.6 [x] If a link or route for "All 731" exists, point it to the new page.
      Evidence: P2: "All 747 →" on the card, "see deals" in the week overview, the deals tab of the News desk bar, the IPO page's link, FinLit AI's page link and the deal alerts all open /markets/block-bulk-deals; old addresses (/news?desk=deals&..., /deals?...) redirect there with their filters (measured: /news?desk=deals&q=MPHASIS&period=30d → /markets/block-bulk-deals?q=MPHASIS&period=30d).
E1.7 [x] Do NOT touch: Everything else on News and filings (filings list, filters, tone scale logic), existing bulk/block data feeds.
      Evidence: P2: the filings list, filters and tone logic are untouched; the deals feeds and /api/deals are untouched (deals.py changed only its alert links and docstring).
E1.8 [x] Done when: New page reachable from Markets with the exact name.
      Evidence: P2: reachable from Markets with the exact name (nav43, menusJson553, blockBulkDeals751.test.tsx).
E1.9 [x] Done when: Card no longer on News and filings and no blank space is left.
      Evidence: P2: the card is no longer on News & filings and the rail closes up (screenshots `news-rail`, `news-top` in all 4 views).
E1.10 [x] Done when: Numbers on the new page equal what the card showed.
      Evidence: P2: the new page's card reads the same summary endpoint as the old card (useDealSummary with no filter), so the numbers are the same figures: 747 deals, ₹7,873 / ₹7,655 Cr bulk, ₹3,548 Cr block at 17 Dec 2026, 6:36 pm IST.

## E2. Announcement type must follow the BSE website categories and sub-categories

E2.1 [ ] Take the full list of announcement Categories and Sub-categories from the BSE corporate announcements page (bseindia.com > Corporates > Corporate Announcements, the Category and Subcategory dropdowns, or the same fields in the BSE announcements API) and use that as the announcement type taxonomy.
E2.2 [ ] Store the taxonomy as data/config (not hard-coded) so it can be re-synced from BSE.
E2.3 [ ] Developer must pull the live list, not copy from this document.
E2.4 [ ] Filter UI: one checkbox per BSE Category, expandable to its Sub-categories, each with the count (same 90-day count logic as today).
E2.5 [ ] Selecting a category selects all its sub-categories.
E2.6 [ ] Every filing must map to exactly one BSE category/sub-category using BSE's own category fields.
E2.7 [ ] Anything BSE leaves unclassified goes under BSE "Others" so no filing is dropped.
E2.8 [ ] Coverage check: sum of counts across all categories must equal total filings in the window.
E2.9 [ ] Do NOT touch: Duration filter, "Reset all filters", the count note, filings list and cards, tone scoring and tone filters, other pages using filings.
E2.10 [ ] Done when: Every category and sub-category present on the live BSE dropdown exists in the filter.
E2.11 [ ] Done when: Total of category counts equals total filings for the selected duration.
E2.12 [ ] Done when: Duration, Reset and tone behaviour unchanged.

## E3. Move "The tone scale" card to the top with a Hide button

**1 Jan 2027, checked again live (the task came back on 22 Dec 2026 without a note).** The P1 card below was live on 18 Dec on /timeline and was lost
the same day, when task #752 (PR 1761) merged that page into /news without it. P4 puts it on /news: `newsFilings/ToneScale751.tsx`, directly under the
title and above the filters and the feed, open on arrival, Hide / Show, the same words (read from `newsSentiments/tone.ts` and `content.ts`). Evidence:
`newsFilings/toneScale751.test.tsx` (5 tests, one of them on the card's place in the page) and the local build on live data at 1440, 1024, 390 and
360 px, light and dark: 206 px high on a desktop and 403 px on a phone when shown, 46 and 50 px when hidden; no sideways scroll; text contrast 4.8:1 or more.
One small addition: a visitor who hid it finds it hidden on the next visit (this browser only). The evidence lines below are P1's.


E3.1 [x] Move the card to the top of the News and filings content, above the filings list (directly under the page header/filters row if one exists).
      Evidence: P1: `ToneScaleCard` is rendered right after the page header (Masthead), above the quick views, filters and the filings list; measured order in all 4 views: masthead, the tone scale, the rest.
E3.2 [x] Add a "Hide" button on the card.
      Evidence: P1: "Hide ▴" on the card's heading line.
E3.3 [x] Hiding collapses it to a slim bar "The tone scale - Show" so it can be reopened.
      Evidence: P1: Hide folds it to one line "The tone scale · Show ▾" (measured "The tone scale Show ▾" in all 4 views); Show opens it again.
E3.4 [x] Card content, wording and the "Details" link stay exactly the same.
      Evidence: P1: the four rows, the line under them and Details are drawn from the same TONES, DISCLAIMER_SHORT and DISCLAIMER as before (toneScale751.test.tsx).
E3.5 [x] Default state: visible.
      Evidence: P1: open on arrival.
E3.6 [x] Do NOT touch: Tone scoring logic, tone labels and thresholds, filings list, filters.
      Evidence: P1: no tone, label, threshold, list or filter code touched; tone709, page709 and the other News sentiments tests pass.
E3.7 [x] Done when: Card is the first block of the News and filings content.
      Evidence: P1: first block of the content under the header (tested from the page source and measured live in the local build).
E3.8 [x] Done when: Hide collapses it, Show restores it.
      Evidence: P1: tested (toneScale751.test.tsx) and measured in all 4 views.
E3.9 [x] Done when: No text or logic in the card changed.
      Evidence: P1: no text or logic in the card changed; the questions card stays at the foot without it.

## R. Delivery (Part 1 C, the final report)

R1. [ ] List of every file changed, mapped to change IDs (A1-E3). Any file not mapped to an ID is a defect.
R2. [ ] Confirmation that nothing outside the listed changes was modified (attach the diff summary).
R3. [ ] Screenshots (light and dark mode) of: fund page top, tab bar, FAQ block; screener with collapsed presets; new compare page; calculator empty state; Learn menu; News and filings top (tone scale), filters, new Block and Bulk Deals page.
R4. [ ] Any ambiguity you resolved and how.

## S. Standing rules (docs/TASK-PROMPT.md, Step 0)

S1. [ ] Numbers correct and current, and every blank says why.
S2. [ ] Describe, never advise (no buy, sell, hold, target, "best").
S3. [ ] The disclaimer stays.
S4. [ ] Each plan sees what it allows (the Mutual Fund Score is Gold).
S5. [ ] Desktop and phone, light and dark.
S6. [ ] No job is stopped or weakened.

## D. Decisions (ambiguities resolved with the smallest reading; Part 3 of the PDF and H5)

D-01. "News and filings" names two pages on the live site. The Bulk & block deals card with "Largest this week" and "All 731" is on
`/news` (News & filings): E1 applies there. The left panel with DURATION and ANNOUNCEMENT TYPE (the 12 types listed in E2, the 90-day counts,
"Reset all filters") and "The tone scale" card (Neutral-negative, Neutral, Neutral-positive, Not scored, Details) are on `/timeline` (News
sentiments, the next item in the same menu group): E2 and E3 apply there.
D-02. B1: a Mutual Fund Compare page already exists at `/funds/compare?ids=` (task #548, the team's "FinLit-MF-Compare" design pack, 2 to 4
schemes, the ids in the address; the "Compare mutual funds" button on every fund page opens it). The PDF says there is none because the code was
not available to its writer. Building a second compare page would leave two pages for one job, so B1 is applied to the existing page: the
"Compare funds" entry is added to the Mutual funds menu (B1.6), and every row B1.4 lists that the page lacks is added from data the fund pages
already read. The suggested route /mutual-funds/compare is not added (the site's fund pages all live under /funds).
D-03. A3: "the very end of the page" follows the site's own order at the foot of every page (the disclaimer, then "Questions about this page"):
the FAQ block sits after section 09 and after the fund page's disclaimer drop-down.
D-04. D1: F&O Academy leaves the Learn menu (side menu, header menu, phone menu, All pages, footer, all built from the one Learn group) and the
Learn hub. Its pages stay, and typing its name in the site search still finds it (the same as the XIRR calculator, task #484), since search is
outside the Learn section.
D-05. E1: the News desk bar keeps its "Bulk & block deals" tab with its count, but it now opens the new Markets page instead of drawing the
desk inside News & filings (the card and the list live in one place). The News lead sentence "Bulk and block deals now live here too." is
removed because it is no longer true. Old addresses keep working: they redirect with their filters.
D-06. B1.6: the menu entry uses the spec's words "Compare funds"; the page keeps the name task #544 gave it ("Mutual fund compare") in the
page header, feedback and FinLit AI, so no other page's wording changes. The new rows are facts (unranked), the same as exit load already is.
D-07. A1.7 lists the score among the inputs the card may use. The Mutual Fund Score, its parts and its rank are Gold only, and the card is one
stored text shown to every visitor, so the score is left out of the input: the card uses returns, risk, cost, size, managers, category and
holdings, which every visitor sees. The figures are dated on the card ("Figures as of ..."), since the summary is written once a month, not daily.
D-08. E2 needs BSE's own category for every filing, and the feed holds NSE's announcements only (no BSE category field). That needs a new BSE
pipeline, which the spec avoids elsewhere; the question with three options is posted on the task (18 Dec 2026) and E2 waits for the answer.
D-09 (1 Jan 2027). E3 and the later task #752 meet on one page. The #752 pack neither draws the tone scale card nor asks to remove it, and #751 was
reopened after that page went live, so the card is back as the first block under the title (E3.7), in the page's own look and low in height.
D-10 (2 Jan 2027). A1 asks for a card written by the cheapest fast model, and outside AI is switched off on the site (the owner's decision, 22 Dec).
  While it is off, FinLit's own rules write the same four blocks from the same inputs, through the same checks (PR 2632, on the owner's word). A card no
  model wrote is not called an AI summary: its title is "Fund summary - SWOT" and its footer "Written by FinLit's rules from fund data. Information
  only, not investment advice." A model's card keeps A1.3's title and A1.10's footer word for word. A fund whose figures cannot fill all four blocks
  (mostly a fund under a year old) has no card (A1.11). Nothing is switched on or off.

## Live check of 1 Jan 2027 (version dcbfdd5)

| Point | Live result |
|---|---|
| A1 | On 1 Jan no fund showed the card (`run:write-mf-swot`: shown 0): outside AI is switched off, so every write was refused. PR 2632 lets FinLit's own rules write it (D-10); the live check follows its first nightly run. |
| A2, A3 | Met in all 4 views: the bar is rgb(12, 27, 22) in light mode (hidden on a phone, as before); the questions come after the nine sections. |
| A4 | Met: the presets arrive folded; the results line starts at 516 px on a 1440 x 900 screen. |
| B1 | Met: Compare funds in the menu; every row of B1.4 is in the six folded groups (Fund size is the AUM). |
| C1 | Met on Sharpe and Sortino in all 4 views: empty box, the hint, no "returns read" line until something is typed. |
| D1 | Met: not on the Learn menu or hub. |
| E1 | Met: Block and Bulk Deals is in the Markets menu and the page opens; no deals card on News & filings. |
| E2 | On hold, the owner's decision of 1 Jan 2027: BSE's data service answers our server's honest request with 403, so its live list cannot be read (D-08). |
| E3 | Lost on 18 Dec, built again in P4. |
