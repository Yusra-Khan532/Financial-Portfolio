# Task #750 checklist (Step 0, word for word)

Global search panel – UI/UX rework (desktop + phone) – developer pack 16 Dec (Pranjal Jain). The pack's text is in this folder; the running
preview and its data files stay out of the repository (the preview's sample holds a holdings snapshot).

Status key: `[x]` done and proven (evidence and phase named on the line); `[~]` partly done (the note says which part and which phase does the
rest); `[ ]` not yet. Phases ship as separate pull requests (P1 back-end data, P2 the panel, P3 Prism report wording, P4 acceptance run); this
file is updated in each.

## A. The task checklist on the workspace (Pranjal Jain, 16 Dec 2026)

A1. [~] Tokens + dark mode: panel fully opaque in both themes  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A2. [~] Panel size up to 1240 × 780; compact top on 820 px tall screens; layout by panel width (container queries)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A3. [~] Phone: full-screen sheet with own header; site header / bottom bar / FAB hidden; details sheet on tap; filter sheet  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A4. [~] Search ranking: ticker, BSE code, short form, name; hdfc → HDFC Bank; held only a tie-breaker  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A5. [~] Intent words: "etf" → ETFs first, "fund / sip" → funds first; intent line  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A6. [~] Indices as a result type and tab (279 indices)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A7. [~] Industry / sector Browse chip ("bank" → Banks · 41 companies)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A8. [~] Funds one row per scheme (Direct, "regular also"); ETFs never in Mutual funds  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A9. [~] Results table: Price · today | Prism Fundamental | Short-term | Long-term trend rings with score inside; divider; (i) tips; sticky header  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A10. [~] Watchlist star on row hover (real watchlist API)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A11. [~] Preview cards for stock / fund / ETF / index / news / page — fit without scrolling  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A12. [~] Technical trend block: periods 5–20 sessions / 6–18 months + trend-alignment pill (9 labels, bands ±20)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A13. [~] One price per row, same in the preview, with time  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A14. [~] Empty box: recent searches + try (one line), Recently viewed up to 10 with arrows, holdings / movers / jump to  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A15. [~] Filters only on own tab incl. trend alignment; sorts Size / Fundamental / Today / A–Z  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
A16. [~] Back end: clean sector names, fill missing industries, load /api/stocks/<SYM> on hover only  _(P1 sector and industry; P2 loads a company's detail on hover or selection only)_
A17. [ ] Rename score to "Prism Fundamental" on Prism report too; align long-term wording (6–18 months)
A18. [ ] Run 06_acceptance_checklist.md on desktop, live box size and phone, light + dark

## B. Task description, "What changes" (word for word)

B1. [~] Opaque panel in light and dark; on phone a full-screen sheet with its own back / search / clear header (today the panel is see-through and the site header, bottom bar and floating button cover it).  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B2. [~] Box up to 1240 × 780. Layout follows the PANEL width, not the screen width (container queries) — the live box is 980 × 728 and the wide table breaks in it otherwise.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B3. [~] Results as a table: Price · today | Prism Fundamental (ring + word) | Short-term trend | Long-term trend (trend rings with the signed score inside + word). Divider between fundamental and technical. Info (i) tips on the headings. Watchlist star on hover.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B4. [~] Rename the 0–100 score to "Prism Fundamental"; technical trends shown apart, with the periods 5–20 sessions / 6–18 months and the 9 trend-alignment labels — same as the Prism report.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B5. [~] Search logic: exact ticker / BSE code / short form (sbi, nse, lic), "hdfc" → HDFC Bank first, "gold etf" → ETFs first, "nifty 50" → index result (279 indices searchable), "bank" → Browse Banks chip + largest banks first, typo suggestions. ETFs never in the Mutual funds tab; one row per fund scheme.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B6. [~] Preview card (right) for stock, fund, ETF, index, news and page — must fit without scrolling (today 629 px of content in 517 px, "Open Prism" cut). One price per row, same in the card.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B7. [~] Empty box: recent searches + try chips on one line, Recently viewed cards (up to 10, ‹ › arrows), holdings moving most, large companies moving most, jump to a page.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B8. [~] Filters only on their own tab (Stocks / Funds / ETFs) incl. a trend-alignment filter; sorts Size / Fundamental / Today / A–Z.  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
B9. [~] Back end: clean the 30 dirty sector names, fill industry for the 3,240 companies without one, stop loading /api/stocks/<SYM> for ~60 holdings on open (load on hover only).  _(P1 sector and industry; P2 loads detail on hover only)_

## C. 05 Live issues found (each with the pack's fix)

C1. [~] L-01 Phone: panel is see-through — dashboard shows behind; site header overlaps the search box; bottom bar and floating button cover results → Opaque full-screen sheet with its own back / search / clear header; site chrome hidden while open (01 §8)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C2. [~] L-02 Dark mode: panel translucent too; company logos render as blank squares → Opaque `--surface`; logos on a white tile in dark; initials fallback from the name  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C3. [~] L-03 Preview card only 320 px: labels wrap; content 629 px in 517 px, so "Open Prism" is cut and the footer text is truncated; a tooltip spills out → 400 px card (340 in a smaller box) that fits without scrolling; buttons pinned at the bottom (01 §7)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C4. [~] L-04 Phone: preview card hidden completely; rows 131 px tall; tab row 697 px wide in a 351 px screen → Details sheet on tap; two-line rows (~60 px); tabs scroll with a fade  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C5. [~] L-05 Sector / Industry / Market cap filters shown on the All tab → Filters only on Stocks / Mutual funds / ETFs (01 §6)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C6. [~] L-06 Default view: scores on only some rows; footer "Showing 40 of 5,878 companies · Keep sc…" cut off → Every row has its score; footer status never truncated; recent searches + recently viewed + holdings + movers instead of a raw list  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C7. [~] L-07 Page result label "MF portfolio — My portfolio & watchlists" does not match the page → Pages list with correct titles and areas  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C8. [~] L-08 Live box is 980 × 728 — the new wide table would not fit if laid out by screen width → Layout follows the panel width (container queries); recommended box 1240 × 780  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C9. [~] L-09 List price differs from preview price (two sources) → One price per row, same in the card, with its time (04 §9)  _(P2: list and card read the same live quote; the server's second figure is posted on the task as an observation)_
C10. [~] L-10 BSE codes shown as tickers (544937 NSE, 540062 Golden Crest) → Name first; second line shows "BSE"; BSE code still searchable  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C11. [~] L-11 "gold etf" returns stocks (Goldstar Power, Golden Tobacco) → ETF intent (04 §2)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C12. [~] L-12 "nifty 50" has no index result; none of the 279 indices is searchable → Indices as a result type + tab (04 §1)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C13. [~] L-13 "hdfc" puts HDFC Life (held) above HDFC Bank → Held is only a tie-breaker (04 §1)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C14. [~] L-14 Mutual funds tab lists ETFs ("SBI Nifty 50 ETF" first, category "Other ETFs"); Direct and Regular plans repeat → ETFs only in ETFs; one row per scheme (04 §4)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C15. [~] L-15 News shows a raw "Sentiment 0.00 Neutral" → Tone words only (Positive / Neutral / Routine / Negative)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C16. [~] L-16 "YOURS" shown for TD Power on phone but not on desktop → Same holdings source on both  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
C17. [x] D-01 Search-index sector list has 30 values incl. duplicates and stray spacing → clean at source, the 12 main sectors  _(P1, #1678, live 18 Dec 00:20 IST, version 32b33c3: /api/stocks/search-index lists exactly NSE's 12 sectors, none with stray spaces or capitals (was 32 values); 5,817 of 5,887 companies placed)_
C18. [x] D-02 3,240 of 5,878 companies have no industry → Fill industry for all rated companies  _(P1 live: 5,804 of 5,887 companies have an industry, 58 industries (was 2,639 with one). Of the 83 without, 17 are rights entitlements (-RE); one rated company, Tanfac Industries (TANFACIND), has none in NSE's classification or quote page: posted on the task)_
C19. [~] D-03 Opening search requests `/api/stocks/<SYM>` for ~60 holdings + every visible hit → Load detail on hover / selection only, cache (04 §9)  _(P2: the panel asks for `/api/stocks/<SYM>` only for the row in the preview, after 150 ms on it, and keeps it)_
C20. [~] D-04 `/api/prism/scores` returns `plan_required` when signed out → Decide what a signed-out user sees; never an empty ring  _(team's answer on the task, nishant jain, 17 Dec: option (a), keep the lock and today's plan rule, Prism stays a Gold feature. P2 shows the lock, "Sign in to see" for a visitor and "Gold plan" for a member without Prism; live check after deploy)_
C21. [ ] W-01 Use "Prism Fundamental" everywhere for the 0–100 score
C22. [ ] W-02 Long-term period: "6–18 months" (Prism report sentence said "over the past year or so")
C23. [ ] W-03 Signed-out Prism report shows "This stored report does not include the technical view… Recalculate to add it"; check the signed-out copy

## D. Spec 01 to 04, every rule (see the files in this folder; ticked by phase in the PRs)

D1. [~] 01 §1 Opening and closing (header bar, phone icon, Ctrl K / ⌘K, "/"; Esc clears then closes; focus returns; page does not scroll)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D2. [~] 01 §2 Panel size and layout (box, scrim, ≤ 820 px tall compact top, preview pane 400 / 340 / hidden ≤ 900, container queries)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D3. [~] 01 §3 Search row, tabs (with counts, dimmed at 0, Global SOON), footer (keys · status · "Information only, not advice.")  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D4. [~] 01 §4 Empty box: recent + try line, recently viewed cards, holdings moving most, large companies moving most, jump to a page  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D5. [~] 01 §5 Results list: browse and intent lines, groups and limits, See all, highlight; table rows per kind; tab views without a query; no results  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D6. [~] 01 §6 Filters and sorts on their own tabs  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D7. [~] 01 §7 Preview pane per type, fits without scrolling, buttons at the bottom  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D8. [~] 01 §8 Phone sheet, two-line rows, details sheet, filter sheet  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D9. [~] 01 §9 Keyboard and accessibility (combobox, options with full aria-label, (i) buttons, focus ring, reduced motion)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D10. [~] 02 every text word for word  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D11. [~] 03 colours from tokens, type sizes, rings, pills, widths  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
D12. [~] 04 §1–§9 ranking, intent, browse, groups, filters, trend data, remembered lists, APIs, performance  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_

## E. Standing rules

E1. [~] Numbers correct and current; every blank says why  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
E2. [~] Describe, never advise; the disclaimer stays ("Information only, not advice.")  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
E3. [~] Each plan sees what it allows (Prism scores and trends: Gold and Platinum; others see the lock)  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
E4. [~] Desktop and phone, light and dark  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
E5. [~] No job stopped or weakened  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_
E6. [~] Only the search panel and its data change; shared files (the header) untouched unless checked against main  _(P2: built, unit-tested and checked locally on live data, 1440 / 1366 / 980 / 390 px, light and dark, visitor and Gold; live check after deploy)_

## Decisions recorded (Step 2)

- "Held" (the Yours pill, "Your holdings moving most today"): the equity portfolio's open holdings (`lib/worldAlerts.heldSymbols` over the
  synced portfolio store), the same source as the Dashboard, on desktop and phone alike (L-16). `/api/me/companies` also lists watchlist and
  recently opened companies, so it is not used for "held".
- Watchlist star: stocks on the member's first stock watchlist (`lib/watchlist.watch`, synced to the account); funds on the fund
  wishlist (`lib/fundWishlist`). The pack's `flsearch-watch` was a preview stand-in. ETF rows have no star: the team's answer on the
  task (nishant jain, 17 Dec) is no star for now, add it only once an ETF watchlist exists, and never put ETFs in the funds wishlist.
- D-04, what a visitor or a plan without Prism sees: the team's answer on the task (nishant jain, 17 Dec) is option (a), keep the lock and
  today's plan rule; Prism stays a Gold feature (Gold and Platinum).
- Sector and industry (D-01, D-02): read from `company_classification` (NSE's 12 macro sectors and 58 industries in use, already placed for
  5,806 of 5,887 companies on 17 Dec), falling back to NSE's quote pages and then to the older field mapped to the 12 names.
- The index count is read from `/api/indices` (278 on 17 Dec), never typed in.
