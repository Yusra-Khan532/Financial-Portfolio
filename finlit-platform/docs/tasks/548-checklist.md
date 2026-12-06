# Task #548: Fund compare rebuilt to the team's design pack (docs/TASK-PROMPT.md)

Task (workspace, 6 Dec 2026, word for word): "use this to make mutual fund compare". Attachment: `FinLit-MF-Compare.zip`, the team's design and
developer pack for /funds/compare (README, DEVELOPER_PROMPT, docs/DATA_SPEC, INTERACTIONS, UI_AUDIT, design-tokens.json, the prototype in src/,
index.html and 8 screenshots). The pack's DEVELOPER_PROMPT is the brief; its points are copied below in its words. The page it replaces is the task
#492 compare (with #491's overlap, #513's score cards and #518's overview tiles, PR #1235): the pack now governs, so that layout is removed, not kept
beside it.

Shots: `548-shots/<state>-<view>.jpg`, made from a local build of this branch reading the live API (finlitventures.com) for
ids=135106,122639,108466,121366 (SBI Nifty 50 ETF, Parag Parikh Flexi Cap Direct, ICICI Prudential Large Cap Regular, ICICI Prudential Nifty 50 ETF),
signed out (so scores show the Gold lock). Views: desk = 1440 px, phone = 390 px, light and dark. The pack's own screenshots are its `screenshots/`.
Before: the live page of 6 Dec 2026 (task #492 layout).

| # | Point (pack's words) | Done | Evidence |
| --- | --- | --- | --- |
| 1 | "Title 'Compare mutual funds' + i (how to use) + 'New here? Take a 30-second tour' button + one-line intro" | yes | `closed-*`; `info-desk-light.jpg` (the i note under its button); `tour-*` |
| 2 | Picker step 1 "Pick schemes": one chip per scheme (tick adds/removes from the table; × removes from the list), "+ Add a scheme" search (max 4), Select all / Clear all / Remove all | yes | `closed-*`, `two-*`; `fundCompare548.test.tsx` (Remove all) |
| 3 | "Fewer than 2 picked: replace table and charts with an empty state (3 suggested pairs)" | yes | `empty-*`: the pairs of the list just removed, "Compare all four"; test "Remove all leaves an explained empty state" |
| 4 | Step 2 "Compare against": 1 ticked = differences from it (green better, orange worse, base column says "base"); 2+ ticked = ranks and "Leads on" among ticked only | yes | `diff-*` (Parag Parikh as base); `two-*`, `three-*` ("Leads, between ticked"); lib tests "ranks, leads and differences" |
| 5 | Quick take: 5 cards (grew most in 1 year, smoothest ride = lowest 3-year volatility, fell least, cheapest with rupees on ₹1 lakh, score); click opens that measure's chart | yes | `closed-*`; lib test "the quick take picks the leader…". Card 5 reads "Highest health score" (not "best", standing rule) and shows "Gold plan" below Gold |
| 6 | Growth of ₹100 as a drop-down, closed at first; summary shows the period and what ₹100 became per fund | yes | `closed-*` (closed, "1 year: 4 Dec 2025 to 4 Dec 2026", ₹101.5 / ₹99.7 / ₹99.7 / ₹98.5) |
| 7 | Open: 6M/1Y/3Y/5Y, one colour + marker per fund, end labels pushed apart, crosshair tooltip sorted, zoom + / − / Reset, the window starts again at ₹100, period label follows | yes | `zoom-*` ("Zoomed in: …", tooltip); lib test "zoomed: the window starts again at ₹100" |
| 8 | Table + chart panel side by side, same top and height (min 560 px), each scrolling inside | yes | `open-desk-*`; ui audit "pair" check OK at 1440 and 1280 |
| 9 | Table: sticky header (name, ×, AMC/plan, score + label, parts fingerprint, 1-year sparkline, colour top bar), sticky label column, sticky 40 px → column | yes | `open-*`, `closed-*`; Gold view: test "Gold sees the score with one decimal and its band" |
| 10 | Row "Leads on"; five groups as drop-downs, all closed at first, each closed group "n/m lead" per fund | yes | `closed-*` (0/7/0/4 of 11; "3/5 lead" …); test "no chart open, every group closed" |
| 11 | Opening a group opens the panel on its first measure; a row or its → charts that row; ↑↓ move, Enter selects; charted row lit mint | yes | `open-*`, `score-*`, `holdall-*`; test opens Returns → panel |
| 12 | Panel: Close chart ×, group tabs, measure menu, ‹ ›, a one-line plain reading, then the chart (returns ladder, risk scatter, largest fall, score over time + parts, cost, fund size, exit load, holdings) | yes | `open-*` (ladder), `diff-*` (largest fall), `three-*` (cost on ₹1 lakh), `two-*` / `holdall-*` (overlap, money split, common stocks), `score-*` (Gold lock) |
| 13 | Under 1100 px the panel stacks above the table and the page scrolls to it | yes | `open-phone-*`, `w1000` audit run |
| 14 | Footnote; Methodology and Common questions drop-downs; Disclaimer drop-down whose key sentence stays visible when closed | yes | `closed-*`; test "the disclaimer and the describe-only line stay" |
| 15 | i buttons: open on hover and click (click pins), Esc closes, note 8 px under, aligned with the heading | yes | `info-*`; the site's one InfoButton (task #542) with the pack's 44 px hit area |
| 16 | Tour: 4 steps (Pick, Compare against, Quick take, a group) | yes | `tour-*` |
| 17 | First load: no chart open, every group closed, Growth closed, all funds picked and ticked | yes | `closed-*`; test |
| 18 | Data from /api/mf/compare, scores, scores/history, facts, portfolio; ranks, leads, differences, return per 1% of swing, yearly cost, zoom rebasing, overlap, quick take computed as DATA_SPEC says | yes | `src/lib/fundCompare548.test.ts` (15 tests, live-shaped inputs) |
| 19 | Tokens: type 11–28, spacing scale, desktop controls 32/36, phone 44, radii, tabular numerals, min 11 px | yes, on the site's tokens | the pack's ui_audit checks, ported (`font`, `touch`, `heights`): OK in every state at 1440, 1280, 1000, 390, 320. Sizes and radii are the site's tokens (`ui-check`, task #310): 11 px text is 12 px (the site's floor, task #227), 15 → 16, 17 → 18; radii 4 / 8 / 12 / pill through `--ui-r-mark`, `--r-ctl`, `--r-card`, `--ui-r-pill` set to the pack's values inside the page |
| 20 | Fund colours #4A90E8 circle, #E0703A square, #17A583 triangle, #C78F1A diamond by pick slot, never by rank | yes | lib test "each fund keeps its slot's colour and shape" |
| 21 | Accessibility: real buttons, focus, tooltips on hover/tap/focus, aria-labels, keyboard, reduced motion | yes | code (`ui.tsx` listeners, `Matrix.tsx` row keys); reduced-motion rules in `fundcompare548.css` |
| 22 | Charts at the container's real width, redrawn on resize | yes | `useWidth` (ResizeObserver) in `charts.tsx`; `w1280` / `w1000` / `w320` runs |
| 23 | "Done when: ui_audit prints OK for every width and state" | yes | 11 states × 1440 light/dark, 390 light/dark, 1280, 1000, 320: all OK (no small text, no clipped text, no sideways scroll, table and panel aligned, phone controls ≥ 44 px, desktop controls 32/36 only), no console errors |
| 24 | Brief: real data and APIs only, every blank says why, each figure its source and date | yes | footnote with the real dates (NAVs 4 Dec 2026, expense ratios 5 and 8 Nov 2026, holdings 31 Oct 2026); blanks carry the API's reason (`three-*`: exit load "…has not been read for this scheme yet", Direct expense ratio "AMFI's TER file shows no figure…"); a scheme without holdings is named in one note and never counted as zero (lib test) |
| 25 | Brief: old ?ids= links keep working with 2, 3 and 4 funds | yes | test "old ?ids= links keep working" (2, 3, 4) |
| 26 | Brief: data the backend lacks gets an explained empty state, listed as open | yes | exit load missing for 3 of the 4 schemes in AMFI's scheme details (shown with the reason); ETFs have no Mutual Fund Score ("No score" with why). Listed as open in the PR |

Standing rules
- Numbers correct and current; every blank says why: the reasons come from the API; a missing portfolio is named once and never counted as zero (lib test).
- Describe, never advise: no buy / sell / hold / switch / target / best on the page (test scans every visible string; "best" in the pack is "Highest health score", "leads", "fell least").
- The disclaimer stays (with the AMFI risk line and the Mutual Fund Score compliance line).
- Plans: the score, its parts, its history and its rank show only on Gold; below Gold each shows "Gold" (test). Signed-in Gold view: for the team to check.
- Desktop and phone, light and dark: the shots above.
- No job touched.

Decisions (owner unavailable; recorded here and in the PR)
- The pack's "Best health score" and "best" words became "Highest health score" and "leads" / "fell least" (site rule: never "best").
- Yearly cost on ₹1 lakh uses each scheme's own plan's expense ratio (Direct plan → Direct TER; Regular → Regular; ETF → the one AMFI lists).
- An IDCW option has no returns of its own; its cell stays blank and the reason names the same plan's Growth option's figure (task #281 wording), so an
  IDCW option is never ranked on another option's figures.
- "Overlap with the others" shows the largest pair overlap (with which scheme); the panel shows every pair.
- The site's one InfoButton (task #542) is used for every i; the table's headings follow the site's 12 px semibold rule (#542 R1).
- The site's design rules win where the pack differs: the title is the site's title (`ui-title`, task #310), headings use the role tokens,
  no text under 12 px (task #227), colours and radii through tokens (the slot colours live in `lib/palettes.ts`, the token file), and the site's
  !important centring of table cells is overridden inside this table only so it reads left to right as the pack draws it.
- Removed with the old layout: compare492/*, FundOverlap.tsx, fundCompare492.ts, fundcompare492.css, task491.css and their tests (#491, #492, #513,
  #518). lib/fundOverlap.ts (the overlap maths) is kept and reused.
