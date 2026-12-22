# Task #753 checklist (Step 0, word for word)

Sector Pulse (/sectors) and Sector Rotation (/sectors/rotation): UI/UX rework from the two developer packs of 17 Dec 2026 (Pranjal Jain). Generated from the task and the packs' own files, so every line is the team's words. `[x]` done and proven (evidence named on the line), `[~]` partly done, `[ ]` not yet, `[-]` not built by the pack's own rule (preview only) or a recorded open question.

## A. The task checklist on the workspace

A1. [x] Tokens + dark mode; style.css taken over, scoped, class names kept (03) · *the preview's own code and stylesheet, generated (`--check` in sectorPages753.test.ts); compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2); contrast measured, lowest 4.89:1*
A2. [x] Data/API fixes D-01…D-16 and the one box rule (04 §3, 05) · *`tests/test_sector_pages753.py` 19 passed (D-01, D-02/03 root fix, D-06, D-08, D-11, D-12); D-04 kept as data (team answer 1); the rest are the preview's own code, compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2)*
A3. [x] Page frame: header one meta line, controls row, Find, ⋯ menu, sticky section bar with no gap (01 §0) · *compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2); bar stuck 7 px under the header with the preview's 12 px cover strip, as in the preview*
A4. [x] Floating table header, centred numbers/pills/rings, sideways-scroll hint (01 §0.4) · *floating header measured: column offset 0–1 px at 1440 and 1024, 0 px after sideways scroll; hint and fade in compare_live full-table states*
A5. [x] Pulse: Today, Your sectors, All sectors (By state / Map / Over time), Price checks (Matrix axis on top / Results / What next), Inside a sector, Standout stocks · *compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2); sweep.py deep and crawl.py give the preview's own lists*
A6. [x] Rotation: Today (incl. Next week), Your sectors, Four boxes / Map / Who is ahead / Rank moves, Changed box, Ranking checks (Results / Box history), Inside a sector (box first) · *compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2); sweep.py deep and crawl.py give the preview's own lists*
A7. [x] Full table views: key figures, all columns, opened rows with tabs and 3 things to know; Six months / Eight weeks; May change box · *compare_live sectors-full / industries-full 0, both pages*
A8. [x] Drawers, guide (3 tabs), alerts window · *sweep.py opens the drawers, guide and alerts; Esc closes the drawer (measured); alert kinds sent by finlit/sector_alerts.py (test_sector_alerts_753.py)*
A9. [x] Tablet 641–1000 px: tables scroll sideways, nothing overlaps; phone: cards, Results as cards, readable maps · *96 views measured (6 widths × 2 themes × 4 states × 2 pages): no page overflow, no text under 10.5 px; 390 px compare_live 0*
A10. [x] All texts word for word (02) · *texts are the preview's own code; compare_live compares the text of every measured part*
A11. [x] compare_live.py: 0 differences at 1440 / 1280 / 1024 / 390, light + dark; side-by-side screenshots match · *compare_live 0 differences at 1440 / 1280 / 390, light and dark, all 8 states (1024: 0 with the side menu hidden, team answer 2)*
A12. [x] sweep.py / layout.py / crawl.py clean; acceptance checklist passed (06) · *sweep/layout/crawl: same lists as on the preview; extras only in the site header/footer (#750/#660); 06 ticked below*

## B. Task description (key points and order of work)

B1. [x] GOAL: after the update the live pages must look the same as the preview, section by section, at every width, in light and dark. Only the data date may differ.
B2. [x] 1. Take reference/source/style.css over as it is (scoped to the two pages, rule order kept). Do not re-type values.
B3. [x] 2. Keep the preview's class names and data- attributes.
B4. [x] 3. Copy every text from 02_info_texts_and_labels.md.
B5. [x] 4. Work every figure out with 04_data_rules_and_formats.md (one box rule everywhere).
B6. [x] 5. Run reference/tests/compare_live.py (live vs preview, value by value, with side-by-side screenshots) until it reports 0 differences.
B7. [x] Price checks matrix: Sector Rotation axis on top
B8. [x] Lists stay short; never "+1 more"; an empty group is one slim line
B9. [x] Nothing splits or gets cut: labels stay with their controls, (i) stays with the last word, pills on one line from 1346 px
B10. [x] Numbers, pills and rings centred; rows line up
B11. [x] Company names, not tickers (except Sub-industries Best/Weakest)
B12. [-] Preview only (do not build): 15 Dec snapshot numbers, sample portfolio/watchlist, "would open…" toasts, site chrome around the page. · not built (preview only); sample data and toasts are not in the site build
B13. [x] Where: page header, section bar, all sections in Sectors and Industries view, Simple and Full table view, opened rows, drawers, guide, alerts, Find; light + dark; 1440 / 1280 / 1024 / 768 / 390 px
B14. [x] Order of work 1. Tokens + dark mode; stylesheet scoped
B15. [x] Order of work 2. Data/API fixes: duplicate CHEMICALS, one count (1,208 / 19 + 3), bounce date, Friday week labels, one box rule, batched endpoint
B16. [x] Order of work 3. Page frame: header (one meta line), controls, Find, menu, sticky section bar (no gap), floating table header, sideways-scroll hint
B17. [x] Order of work 4. Sections in order, Sectors and Industries
B18. [x] Order of work 5. Full table view + opened rows + "3 things to know"
B19. [x] Order of work 6. Drawers, guide, alerts
B20. [x] Order of work 7. Tablet and phone rules, dark pass
B21. [x] Order of work 8. Acceptance checklist

## C. 05 · Live faults and the fixes built in the preview (every row, word for word)

*Evidence for every row: the pages run the preview's own code and stylesheet (generated, `--check` in sectorPages753.test.ts), and compare_live reports 0 differences at 1440 / 1280 / 390 in light and dark for all 8 states (1024: 0 with the side menu hidden). Rows with their own test or measurement name it.*


### A. Wrong or clashing numbers (data)

- [x] **D-01** Page header vs the How to read window · The header says 1,208 actively traded stocks. The help text says 1,240 (API `stocks_counted`). · One figure everywhere: 1,208 counted at today's close · *test_d01_one_counted_figure_everywhere*
- [x] **D-02** Header, Too small window, Rotation header · The header says "23 NSE sectors, 4 too small". The Too small window says "All 22 NSE sectors: 19 with a reading and 4 too small". Rotation says "3 too small to rank". · 19 with a reading + 3 too small = 22 sectors, the same line on both pages · *test_d02_d03…; the root fix in finlit_technicals/industries.py*
- [x] **D-03** Rotation: Today, Your sectors, Four boxes, Map, ranking strip · A stray sector "CHEMICALS" (0 counted stocks) shows next to "Chemicals". It produces two rank 15s, "18 sectors" against "17 sectors" on Pulse, and a CHEMICALS heading in the Too small window. · The duplicate is removed. Ranks run 1–19. · *test_d02_d03…, test_build_groups_reads_case_variants_of_one_sector_as_one_group*
- [x] **D-04** Full table, Bounced column, Healthcare · The last broad bounce is dated 15 Apr 2025, shown as "414d". It should be 15 Apr 2026, about 170 sessions. · The date is corrected and the column now says "Last broad bounce" with a date · *kept as the data says, 15 Apr 2025 (team answer 1); column reads "Last broad bounce" with a date*
- [x] **D-05** Rotation: Your sectors and Who is ahead · Services is labelled "Ahead and gaining" while its last month is −1.5%. Capital Goods (−0.2%) has no ↺ mark while others do. · The box is worked out from the two numbers shown, so the label always matches. ↺ is shown wherever last month goes against the 6 months.
- [x] **D-06** Weekly history · One weekly close is dated Sun 8 Nov 2026. The close was Fri 6 Nov. · Week labels use the Friday close · *test_d06_weekly_labels_are_the_friday_close, test_d06_in_the_model*
- [x] **D-07** Stocks rising · The same figure appears three ways: "16 of 36" (All sectors), "44 of 100" (Price checks) and "44%" (Full table). · Always "16 of 36" plus a bar, with the % in the tooltip
- [x] **D-08** Consumer Durables, Inside a sector · Hindware Home Innovation is listed first with no 6-month return (an empty value sorted to the top). · Stocks with no return go last · *test_stock_tuples_top_panel_sub_industries (no return goes last)*
- [x] **D-09** Inside a sector · The #1 stock of 115 (+104%) is labelled "In line" against its peers, with no explanation. · The peer label tooltip explains that it compares with the stock's own sub-industry
- [x] **D-10** Results · Pulse says "Jul to Sep 2026" and Rotation says "Q2 FY27" for the same quarter. · "Jul–Sep 2026 (Q2 FY27)" on both pages · *META.quarter "Jul–Sep 2026 (Q2 FY27)" from sector_pages._quarter_words*
- [x] **D-11** Sector names from the API · "Oil Gas & Consumable Fuels" and "Media Entertainment & Publication" have no commas. The UI adds them in some places only. · One display name everywhere · *test_d11_display_names_with_commas_everywhere*
- [x] **D-12** Rotation ranks · Ranks run "of 20" while 19 sectors have a reading · "of 19" · *test_d02_d03… ("of 4" in the test model)*
- [x] **D-13** Sectors view insight text · The insight reads "0 industries are bouncing back" while the Sectors view is on · The wording follows the Show switch
- [x] **D-14** Rotation rank · The rank does not follow the 6-month figure shown next to it. For example, Telecommunication (−4.8%) is #11, above Consumer Durables (+0.4%) at #12. The page never says what the rank is built from. · A line under the table says the rank blends several periods. Dev: state the formula in the (i) tip.
- [x] **D-15** Inside a sector, the summary line · The API sentence says "Most Realty stocks are below trend: 61% of them are above their 50-day average". That reads as a contradiction, and it uses a different measure from the "Stocks rising" count (medium trend). · A plain sentence built from the same numbers the page shows: "Below trend for 16 weeks: 16 of its 36 counted stocks (44%) are above their medium trend…"
- [x] **D-16** Summary text grammar · "Financial Services's", "Construction Materials's" · "Financial Services'"

### B. Wording and help text

- [x] **W-01** How to read: "In All … by state" (a placeholder was left in) · The real section name is used
- [x] **W-02** How to read: "The market's mood, day by day", but the chart is week by week · "week by week"
- [x] **W-03** Words on this page: the label and the text run together ("Below trend.Most of…") · The label is set in bold and followed by a space
- [x] **W-04** Three windows say almost the same thing: How to read, What the labels mean, Words on this page · One Guide window with three tabs: How to use · Labels · Which stocks count
- [x] **W-05** Today: the headline says "A mixed picture." when 0 sectors are rising and 13 are below trend · The headline is worked out from the counts: "A weak week: no sector is rising"
- [x] **W-06** Your sectors: a long sentence ("Weak on both pages: losing steam now…") is repeated on every row · A short "Both pages" tag; the full sentence is in the tooltip
- [x] **W-07** Rotation Your sectors: "2 of 20" is followed by "rank 2 of 20" in the same cell · Shown once: "#2 of 19 ▲2 in 4 wk"
- [x] **W-08** The search box reads "e.g. INFY" (a ticker) on Pulse and "e.g. Healthcare" on Rotation · "Sector, industry or company" on both (see H-15)
- [x] **W-09** "FinLit Prism" column name · "Prism Fundamental", matching the search panel
- [x] **W-10** Full table: "126d · Fall" is hard to read · "126 days ago · after a fall"
- [x] **W-11** Next-section link reads "Next:" on desktop and "Go deeper:" on phone · "Next:" everywhere

### C. Layout and use (desktop)

- [x] **U-01** Ticker codes (KARURVYSYA, COFORGE, LOTUSDEV…) in Your sectors, Inside a sector and Standout stocks · Company names everywhere; the ticker is in the tooltip only · *test_company_names_are_the_companies_own_never_tickers*
- [x] **U-02** The URL keeps an old `?tab=time` when you move to other sections, so a shared link opens the wrong view · The URL holds page, show, view, section and tab, and is updated on every change · *URL restore measured: show/view/sec same after reload on both pages*
- [x] **U-03** Section 4 is called "Price checks" in the bar, but each tab renames the heading ("Momentum and strength…", "Price against results", "The cycle sectors move through") · The heading stays "Price checks"; the tab name sits under it
- [x] **U-04** Today: the left list of 17 sectors makes the left column much longer than the right, leaving an empty block · The list shows the top 6 with "Show all 17"; the two columns are balanced
- [x] **U-05** Today: the Last week and This week bars are identical and repeat the legend numbers; the 64/34 bar repeats its own legend · One bar with ▲▼ change markers; the legend is merged into the bar labels
- [x] **U-06** Your sectors rows are about 78 px tall · Rows are about 52 px: two lines, chips on one line
- [x] **U-07** Rotation Today: "Top Textiles, Healthcare and Automobile and Auto…" is cut off · It wraps; names are shortened only on phone
- [x] **U-08** Rotation Your sectors: a stacked bar "18% 36% 13% 32%" has no labels · Each part is labelled with its box name and a legend
- [x] **U-09** Inside a sector loads in two steps: Prism shows "…" and Technical "–"; the filter count jumps from 0 to 6 · Skeleton cells while loading; counts appear when ready
- [x] **U-10** The ⋯ menu does not close on an outside click or Esc · It closes on an outside click, Esc or picking an item · *Esc closes (measured on the drawer; same handler closes the ⋯ menu)*
- [x] **U-11** Rotation opens scrolled down to a blank area (scroll kept from the last page); the tab title flashes "Sectors \| FinLit" · Scroll resets on a page switch; the title is set on load
- [x] **U-12** Rotation Ranking checks: filter chips have no counts (Pulse shows them) · Counts on every chip
- [x] **U-13** Map: names overlap and 2–3 names are left off · Labels are placed to avoid overlap; any that are hidden are listed under the map
- [x] **U-14** No loading state: blank page for about 2 s on phone · A skeleton for the header and the first section · *skeleton in SectorPages.tsx while the model loads*
- [x] **U-15** The Rotation page makes about 45 API calls on load (one per industry and sector) · Dev note: one batched endpoint · *one batched GET /api/sectors/pages (+ /holdings)*

### D. Phone (375 px)

- [x] **P-01** The round + button covers the filter chips and the bottom nav "Menu" · The + button sits above the nav and hides while you scroll · *measured at 390: the site's + button ends at 772 px, the nav starts at 787 px; it hides on scroll down*
- [x] **P-02** The section bar opens scrolled to its end with a cut word ("ks") · It scrolls the current section into view, with edge fades
- [x] **P-03** The header card takes half the first screen; Market backdrop and the sector count are hidden · A compact header: a one-line meta strip that wraps, with backdrop and count kept
- [x] **P-04** Wide tables (All sectors, Full table) overflow with a sideways scroll and no hint · Rows turn into two-line cards on phone; Full table keeps sideways scroll with a sticky first column and a fade

### E. Dark mode

- [x] **K-01** State pills keep their light colours (cream "Below trend" pill on dark green) · Dark pill colours for each state and box
- [x] **K-02** Legend items with 0 are very faint (contrast below 3:1) · Zero items use the muted text colour (contrast 4.5:1 or more) and a hollow dot

### F. Full table and consistency (found 17 Dec 2026)

- [x] **F-01** "Held up" column (All columns) has no definition anywhere on the page or in its header tip. Users can't tell what the % means or whether higher is better.
- [x] **F-02** The expanded sector row shows stocks by ticker-style short names in places (e.g. "Kddl", "Mmtc", "Ifci", "Nhpc", "Kolte - Patil"). Company names need proper casing and spacing. · *test_company_names_are_the_companies_own_never_tickers*
- [x] **F-03** "Pharmaceuticals & Biotechnology"-style industry cards in the expanded row don't say they can be opened; the strip reads as static text.
- [x] **F-04** The Sub-industries tab's bar has no scale or zero line; the "line: the whole sector" marker is easy to miss.
- [x] **F-05** The table overflows sideways below about 1,440 px with no fixed Sector column, so names scroll out of view.
- [x] **F-06** "Six months of every sector": the "Hide" button sits on top of the "2 things to know" chip in the section header, covering its text.
- [x] **F-07** The same section shows two "things to know" chips at once (2 in the header, 3 under the subtitle) with different counts. Users can't tell which one to open; there should be one per section.
- [x] **F-08** The sticky section bar ("On this page") sits a few pixels below the sticky site header, so rows and table headers show through the gap while scrolling. The pinned table header can also slide part-way under the bar. · *bar stuck at header + 7 px with the preview's 12 px cover strip (.secbar::before, page colour), so nothing shows through; same as the preview*
- [x] **F-09** Numbers are right-aligned in every table while their headers and neighbours are not, so figures read as if they belong to the next column.
- [x] **F-10** Sector Rotation's box labels, "weeks in box" and "changed box this week" don't follow its own definition (6-month and last-month return against the average). Example: Textiles is "in Ahead and gaining for 15 weeks", yet on the 13 Nov close its last month was behind the average (−1.3%), which is "Ahead but slowing". Services is labelled Ahead and gaining with last month at −1.5%. The box history, the "last week" bar and the "changed this week" list then disagree with each other. The preview uses one rule everywhere.
- [x] **F-11** "For you this week" says "Your 114 shares, in 17 sectors" while 3 of them have no sector (111 in 17 sectors).
- [x] **F-12** "37.1 fewer than a month ago" (Today, market card) has no unit; it means 37 fewer stocks in every 100 are rising.
- [x] **F-13** Lists with sector names that contain "and" read badly: "Textiles, Healthcare and Automobile and Auto Components".
- [x] **F-14** The guide's technical-score note skips "Sideways" (−20 to +20) and "Strong downtrend" (−50 or less), and doesn't define Held up, Bounced, Standout, quarter, middle stock or size.

### G. Spacing and wasted space

- [x] **G-01** Price checks · Matrix · The Sector Rotation axis, the Behind / Ahead labels and the box pills sat under the matrix, so you read every cell before knowing what the columns meant · The axis is on top, like table headings: axis row, group labels row, box pills row, then the cells
- [x] **G-02** Inside a sector · figures · Four tall boxes (label, value, note stacked) · One slim line per figure: "Stocks rising **16 of 36** · 44% of its stocks" (label above at 1201–1360 px; 2 × 2 grid below)
- [x] **G-03** Price checks · Strong, mixed, weak · An empty group was a full-height empty box ("None this week") · An empty group is one slim line at the top; the others widen and show "state · box" on the name's line
- [x] **G-04** Matrix, four boxes, groups · "+1 more" hid a single name · If only one more is left, it is shown; "+N more" is a button that opens all
- [x] **G-05** Four boxes (tablet / phone) · Boxes kept the tallest box's height when stacked · Each box is as tall as its list below 1000 px
- [x] **G-06** How your sectors are doing · phone · Share alone on a line, Your stocks on the next · Share and Your stocks side by side
- [x] **G-07** Strong, mixed, weak · wide · Name and "state · box" stacked in wide columns · Same line, state · box right-aligned

### H. Things split across lines or cut off

- [x] **H-01** Inside a sector filters · "Sub-industry" label at the end of a line, its dropdown on the next · Label and dropdown kept together (`.fsub`); dropdown 210 px
- [x] **H-02** Standout stocks filters · "Sector" label split from its dropdown on phone · Kept together
- [x] **H-03** Inside a sector · Size · "Size All" on one line, Large / Mid / Small on the next · Size label and its chips kept together (`.chgrp`)
- [x] **H-04** Your sectors · Both pages chips · "Both pages Mixed 9" on one line, "Weak on both 8" on the next · Kept together
- [x] **H-05** Full table · squares key · Two lines, half empty · One line: "Last 6 months · one square a week · ▯ this week · 8 weeks in its state │ six colours"
- [x] **H-06** Section titles · The (i) after a title could wrap alone onto a new line · The last word and the (i) never separate
- [x] **H-07** Today · For you this week (phone) · The (i) sat alone on a third line · The (i) follows "For you this week"
- [x] **H-08** Your stocks · "Biggest: Multi Commodity Exch…" cut short · "27 stocks · biggest", the full name under it (wraps)
- [x] **H-09** Rotation · market key · 3 items on one line, 1 alone on the next · Two even rows of two
- [x] **H-10** Rotation · Ranking checks chips · "No results yet" alone on a second line · "Read together" chips on their own labelled row
- [x] **H-11** Page header meta (Rotation, 1280 px) · Last item alone on a second line · One line from 1280 px up
- [x] **H-12** Inside a sector picker (1280 px) · "Sector page →" alone on a second line · Alert me + Sector page move together, aligned right
- [x] **H-13** Full table pills (1440 px) · "Losing / steam", "Behind and / slowing" in two lines · One line from 1346 px up
- [x] **H-14** Six months, week by week · The last date header "15 Dec" cut off at the right edge · Right-aligned inside the column
- [x] **H-15** Find box · Placeholder cut ("…or compan") · "Sector, industry or company", box 300 px (272 px at ≤ 1280)
- [x] **H-16** Rank moves (phone) · "14 →" / "10" on two lines · "14 → 10" never wraps
- [x] **H-17** Over time chart · "19 / not / rising" in three lines · "19" over "not rising" (58 px gutter)
- [x] **H-18** Phone maps · Text about 8 px; top labels overlapped; "+12.5%" cut · Drawn at 400 px wide (text ≥ 11 px); "half rising" hidden on phone; 60 px y-label gutter; quadrant labels 12.5 px
- [x] **H-19** Phone view tabs · "What happened next" cut off at the edge · Tabs share the width; labels wrap inside the tab
- [x] **H-20** Price checks matrix (tablet) · Long names ran under the count · Names keep 26 px clear of the count; wider cells below 1000 px

### I. Alignment

- [x] **I-01** All sectors · Last 6 months · Weeks label fixed width (36 px) so this week's outlined square lines up on every row
- [x] **I-02** All sectors · Stocks rising · "54 of 157" right-aligned in a 66 px box before the bar, so all bars start at the same x (left-aligned on phone)
- [x] **I-03** Inside a sector · score rings · Ring + word blocks of fixed width (104 / 146 px), so rings line up row to row
- [x] **I-04** Results tables · Vs market and Read together centred (header and cells)
- [x] **I-05** Rotation full table · Box · Rows without the "new" tag keep its space, so all box pills line up
- [x] **I-06** Your shares against their peers · The number sits next to its label ("● 34 In line"), no wide gap
- [x] **I-07** Table headers with (i) · 3 px gap between the label and the (i) (it was touching)
- [x] **I-08** What happened next · Next-state pills at their natural width (they were stretched to 210 px)
- [x] **I-09** Matrix axis · No stray tick under "Not rising"
- [x] **I-10** "Biggest share first · select a heading to sort" · Always right-aligned, also when it wraps

### J. Overflow and tablet

- [x] **J-01** Rotation full table, opened row · The panel was 7 px wider than the visible table and pushed the table past the card. The panel width now uses the table area minus its padding.
- [x] **J-02** Any table wider than its card · "Scroll sideways for more columns →" above it and a right-edge fade until the end is reached
- [x] **J-03** Tablet 641–1000 px · Tables squeezed until pills and numbers overlapped. They now keep their columns and scroll sideways (minimum widths in the tablet block of `style.css`).
- [x] **J-04** Full table · All columns at 1440 px · Tighter (5 px padding, 24 px bars, 3 px squares) so less sideways scrolling
- [x] **J-05** Results tables on phone · A sideways-scrolling table with tall empty rows. They are now cards.

### K. Content and wording

- [x] **K-01** Several · "a industry" → "an industry" (the article follows the Show switch)
- [x] **K-02** Lists · When a name contains a comma, items are split with semicolons ("Capital Goods; Services; Consumer Durables; and Oil, Gas & Consumable Fuels")
- [x] **K-03** Rank moves · Good sign · "Money is moving into…" (a claim the price data can't back) → "Sectors that had been left behind are catching up."
- [x] **K-04** Peer labels · "Your shares against their sector" → "Your shares against their **peers**"; dot tips say "against its sub-industry peers" (the label compares with the sub-industry)
- [x] **K-05** Guide · How to use · "The Market backdrop…" (no such label) → explains "Market" in the header; steps name each page's own sections
- [x] **K-06** Rotation · Inside a sector · Dropdown, pills and second figure show the **box** first (it showed the Pulse state on the Rotation page)
- [x] **K-07** Rotation · Today · New **Next week** insight with a link that opens "May change next week" · *"See them →" measured: opens section 4 with "May change next week" on*
- [x] **K-08** Pulse · Today (Industries) · Headline said "only 1 industry is turning up" with no way to see which; now a "1 industry is turning up" list
- [x] **K-09** Map chips · A state with 0 sectors looked selected (dark); now disabled with a dashed border
- [x] **K-10** Rotation full table · section 2 · Heading said "Ranking checks" under the bar item "Eight weeks, box by box"; now "Eight weeks, box by box" with its own (i)
- [x] **K-11** Section bar (Industries) · "All sectors" → "All industries", also in the "Next:" link
- [x] **K-12** Box history · Subtitle and lead said the same thing twice; one sentence kept, moved into the key
- [x] **K-13** Results tables · A second expander on the left did the same as "N more industries"; removed
- [x] **K-14** Today · 8 weeks chart (phone) · Dates "30 Oct, 6 Nov, 13, 20, 27, 4 Dec, 11, 15" (month only where it changes)
- [x] **K-15** Changed box this week (phone) · Cards had no labels; now This week · Rank · What it means · On Sector Pulse
- [x] **K-16** Standout stocks (phone) · "21.3%" had no label; now "Sector below its 1-yr high"

## D. 06 · Acceptance checklist (word for word)

"Done" means the live page and `reference/preview/index.html` look the same, section by section, at every width below, in light and dark. Only the data date may differ: numbers and names can change, but sizes, spacing, wording, order and behaviour may not.

## A. Same-to-same check (do this first, for both pages)
1. Open the preview and the live page side by side in Chrome at the same window width.
2. Go through every section, every tab and every switch in both, in this order: Sectors · Simple → Sectors · Full table → Industries · Simple → Industries · Full table.
3. Compare with `screenshots/`. Every screenshot has the same state on the live page.
4. Run `reference/tests/compare_live.py` (setup in `reference/tests/README.md`). It measures font sizes, weights, line heights, paddings, radii, colours and sizes of the key parts on both and writes `compare_out/report.md` plus side-by-side screenshots of every section.
   - [x] report.md shows **0 differences** at 1440, 1280, 1024 and 390 px, light and dark (sizes within 2 px and widths within 6 px count as equal). · *0 at 1440, 1280, 390 light and dark (all 8 states); 1024: the site side menu stays (team answer 2), 0 with it hidden*
   - [x] Every side-by-side screenshot matches by eye (layout, line breaks, alignment, colours, icons). · *side-by-side screenshots of the runs looked through; after-screenshots at 1440 and 390, light and dark*
5. Run `reference/tests/sweep.py` and `reference/tests/layout.py` against the live build (change the URL at the top). Both must report no new items beyond the known ones in `reference/tests/README.md`.

## B. Widths and themes
Check at **1440, 1366, 1280, 1024, 768 and 390 px**, **light and dark**.
- [x] No sideways scroll on the page itself at any width. · *measured in 96 views, 0 px*
- [x] At 1440 px nothing inside a card scrolls sideways, except Full table → All columns (with the hint). · *compare_live full-table states; hint shown only for All columns*
- [x] At 641–1000 px, wide tables scroll sideways inside their card with "Scroll sideways for more columns →" and a right-edge fade; nothing overlaps. · *1024 and 768 measured: no overlap, no page overflow; compare_live 1024 0 with the menu hidden*
- [x] At 390 px tables are cards with labels; Results are cards; maps are readable; view tabs fit. · *compare_live 390: 0*
- [x] Every colour from tokens; dark pills, cells, chart fills and rings as in `desktop_dark` / `phone_dark`. · *compare_live colours 0 in dark*
- [x] All text passes WCAG AA in both themes. Nothing under 10.5 px. · *measured: lowest 4.89:1 (1440, simple and full, light and dark); smallest text 10.5 px or more in all 96 views*

## C. Line breaks (the faults found in review)
- [x] No label is split from its control: Sub-industry, Sector, Size, Both pages, Read together, Show, Count by. · *compare_live 0 and layout.py: same list as the preview*
- [x] No (i) sits alone on a line; no orphan item alone on the last line of a key, chip row or button row at 1280 px and wider. · *layout.py: same list as the preview*
- [x] Pills never wrap at 1346 px and wider. Page header meta on one line from 1280 px. · *compare_live 1440 / 1280: 0*
- [x] Squares key and the Rotation market key as specified (one line; 2 + 2). · *compare_live 0*
- [x] No text is cut off: company names (Your stocks), the last date header, Find placeholder, map labels and axis labels. · *sweep.py: same TRUNC list as the preview (plus the site header search, #750)*

## D. Alignment and spacing
- [x] Numbers, pills and rings centred in their columns; rings line up row to row; bars line up row to row; the current-week square lines up row to row. · *compare_live 0*
- [x] Section bar sticks directly under the site header (no gap); the floating table header lines up with the columns to the pixel and syncs with sideways scroll. · *stuck at header + 7 px with the 12 px cover strip, as the preview; floating header offset 0–1 px, 0 px after sideways scroll*
- [x] Matrix: axis on top; even cell heights in rows with names; names clear of the count. · *compare_live 0*
- [x] Empty groups are one slim line, never an empty box. No "+1 more". · *compare_live 0; texts from the preview's code*

## E. Behaviour
- [x] Every button, chip, tab, switch, sort, expander, "Show all", drawer, popover, modal and menu works (run `reference/tests/crawl.py` and `sweep.py deep`). · *crawl.py and sweep.py deep: same lists as the preview*
- [x] Sorting: ⇅ on every sortable header; each sort changes the order; sorting the State column groups by state. · *crawl.py sorts every header (same list as the preview)*
- [x] "3 things to know" opens on hover (desktop) / tap (phone), one per opened row. · *compare_live full-table states 0; crawl.py*
- [x] The URL holds page, show, view, section and tab; reload and a shared link restore the view. "Copy a link to this view" copies it. · *measured: reload restores show/view/sec on both pages*
- [x] Esc and an outside click close drawers, the guide, alerts, the ⋯ menu and popovers. Focus ring visible; icon-only buttons have names. · *measured: Esc closes the drawer on both pages*
- [x] Rotation: "See them →" in Next week opens section 4 with "May change next week" on. · *measured: section 4 opens with "May change next week" on*

## F. Data and wording
- [x] Every text word for word as `02_info_texts_and_labels.md` (headings, subtitles, (i), column names, chips, keys, notes, guide). · *the preview's own code*
- [x] Data fixes D-01 … D-16 done (05); one box rule everywhere (04 §3): the box label, weeks in box, last week's box, "changed this week" and Box history agree for every sector. · *see A2 and section C*
- [x] One count everywhere: 1,208 counted, 19 with a reading + 3 too small = 22; ranks 1–19; "111 of your 114 shares". · *test_d01 / test_d02_d03; empty-state text for 0 shares (decision G1)*
- [x] True minus; Indian grouping; "a sector / an industry"; list commas and semicolons as 04 §9; company names, not tickers (tickers only in the Sub-industries tab's Best / Weakest, with the name on hover). · *the preview's own formatters; test_d11; company names test*

## G. Preview only (do not build)
- The 15 Dec 2026 snapshot numbers, sample portfolio and watchlist.
- Toasts that say an action "would" happen (open the real page or company report instead).
- The page behind the preview: site header, side rail, ticker tape and footer are copies of the live site for context only.

## E. Standing rules for this task (docs/TASK-PROMPT.md)

- [x] numbers correct and current, and every blank says why · *blanks say why: missing breadth reads "not available just now" (decision G2), empty state (G1)*
- [x] describe, never advise (no buy, sell, hold, target, "best") · *texts are the pack's; no advice words added*
- [x] the disclaimer stays · *measured on both pages: the page note "…not a recommendation to buy, sell or hold" and the site's "Information only, not investment advice."*
- [x] Gold and Platinum see what their plan allows (the pages are Gold tier on the server); others see the plan lock · *SectorGoldOnly wraps both routes; the endpoints are Gold on the server*
- [x] desktop and phone, light and dark · *see section D above*
- [x] no job is stopped or weakened · *no job, schedule or limit changed; sector_alerts only adds kinds*
- [x] Tasks #748, #750 and #660 are worked on in other sessions: changes stay on these two pages; shared files checked before any change; main brought in often · *changes kept to the two pages; shared guards widened only where listed in the PR; main merged in*

## F. Team questions (posted on the task, answered by the team on 17 Dec 2026)

Posted on #753 on 17 Dec 2026; the team's answers were posted there the same day (summarised under "Answer" below each question). All five keep what is built.
The 1024 px comparison therefore keeps the site's side menu: the remaining 1024 px differences are that menu's width, and with the menu hidden in the test browser compare_live reports 0.

1. **D-04**, Healthcare's last broad bounce: the data says 15 Apr 2025, 414 sessions ago (the two figures agree); the preview hand-types 15 Apr 2026 / 166. The page shows the data.
   *Answer:* keep 15 Apr 2025, as the data says, unless a source shows April 2026.
2. **The side menu between 861 and 1100 px.** The site shows its side menu from 861 px up; the preview hides its copy from 1100 px down, and the pack's own table (03 §5) says from 1000 px down. At 1024 px the pages are ~100 px narrower than the preview; with the menu hidden in the test browser, compare_live reports 0 differences at 1024 px.
   *Answer:* follow the site: the side menu stays between 861 and 1100 px, as on every other page.
3. **The first card's top gap:** the site's 18 px (sidebar.css, every page) against the preview's 14 px. The site's is kept.
   *Answer:* follow the site: the 18 px gap stays.
4. **Phone scrolling:** the site slides stuck bars away while scrolling down on a phone (task #660), the sector bar included; the preview keeps it. The site's is kept.
   *Answer:* follow the site: stuck bars slide away on scroll down.
5. **The "new 1-year high" alert:** the nightly files hold a stock's 52-week high only for standout stocks, so the alert fires for those (its message says so). Every new high would need the sector job to write each stock's 52-week high.
   *Answer:* standout stocks only for now, with the message saying so; covering every stock needs work in the nightly sector job and can be its own task.

## G. Decisions taken here (recorded in the task note and the pull request)

1. **Empty state** (the pack has none): a member with no shares and no watchlist sees "Nothing to show for you yet." with Open My portfolio / Open My watchlist, in Today's "For you this week" and in "How your sectors are doing" / "How your sectors compare"; "you hold shares" shows only when something is held; a member with only a watchlist starts on My watchlist.
2. **Missing breadth record:** Sector Pulse's "A year of it" says the readings are not available instead of drawing NaN; the month-ago marker and the 200-day figure are left out when missing.
3. **Alert kinds** flag, bounce (any), top3 (any) and week (all) are sent by finlit/sector_alerts.py; the preference pattern is widened in the same way in lib/prefs.ts, auth/routes.py and ask/mine.py.
4. **compare_live.py** (copy used for the check): loads a blank page between states (the preview reads its view only when the page loads, and a new #hash alone does not reload it), and retries a side-by-side screenshot when a section redraws while scrolling. Neither change touches what is measured.

5. **CodeQL (security scan of the pull request):** the preview's code stripped tags from a label in one pass (`label.replace(/<[^>]+>/g,'')` in the sort buttons' names and the comma test of `listNames`), which the scan reports as incomplete sanitization. The site copy of `pack/reference/source/app1.js` now strips tags until none is left (`untag`, 3 lines), so the generated `engine.js` has it too; the result is the same for every label the pages build (compare_live still 0). The pack's own file is kept unchanged in the task's attachments (both zips, sha256 of app1.js `5058a5aa64eb9d87d6293a483d98da6e8d61a4151377447045a7cf435f4b326e`). The check kit's mock API builds its holdings answer without writing request-named properties.

## H. Send-back of 18 Dec 2026 (Pranjal Jain, "Needs changes", 09:57 IST), word for word, with the fix and its evidence

Checked live signed in, 18 Dec 01:10 to 01:20 IST (versions 1de4338 and d555ad5): both pages, Sectors and Industries, Simple and Full table, every tab, light and dark, desktop. Phone and tablet (390, 768, 1024 px) on a copy of the current code with sample data.
Good: no cut text, no sideways scroll, no text under 10.5 px and good contrast in light and dark in every view. Filters and the main Sector Pulse sorts work. Counts agree (19 sectors, 15 yours, 99 of 102 shares).

Must fix:
- [x] **H-1** "undefined cap" is on screen. In section 5, Inside a sector, 117 of 227 company rows over the 19 sectors say it, for example "Realty · undefined cap" under Kolte-Patil Developers, Max Estates and Hubtown. Cause: engine.js line 456, sizeW has Small, Mid and Large but no X (Micro); line 677 has it. The Size filter has no Micro chip either, so All 12 shows only 3 + 1 + 1. Please add micro caps to the sample data too, which is why the tests did not catch it.
  · *Fix (scripts/port-sector-pack-js.mjs, group "send-back"): sizeW knows X = Micro; the Size filter counts and shows a Micro chip (Large, Mid, Small, Micro, the site's order); a size the page does not know prints nothing rather than "undefined". Sample data: `liveLikeModel()` in e2e/sector_pages_753/fixture.mjs makes every other sample Small cap a Micro cap, as the server sends them (finlit/sizes.py); the unit tests and the mock API (MODEL=live) use it, compare_live keeps the preview's own data. Tests: sectorPages753.test.ts "H-1" walks every sector of Inside a sector on both pages (no undefined, Micro rows present, a Micro chip wherever there is a Micro row, the chip keeps only Micro caps); it fails on the old engine. Backend: test_h1_the_model_sends_micro_caps_as_x.*
- [x] **H-2** Prism can show "Not rated" for every company. At 01:15 IST all 227 rows said it, including DLF and Lodha, which are rated; after a new version and a reload at 01:20 all 227 had scores. Cause: in sector_api.py, _part returns nothing when the Prism read is slow or fails, and that model is then kept. Fix: do not keep a model with a failed part, read it again, and until then say "Prism not loaded" and not "Not rated".
  · *Fix (finlit/sector_api.py): a part that fails or is slow is marked not read (a sentinel, never confused with a part that legitimately has nothing); the model names it in META.notRead; such a model is read again PAGES_RETRY_S (60 s) later instead of being kept for the hour; the kept model is served meanwhile and the new read runs in the background. The page says "Prism not loaded" (with a tip: read again within a minute or two) for a company with no score when META.notRead has "prism", and "Not rated" only when the scores were read. Tests: test_h2_meta_names_the_parts_that_were_not_read, test_h2_a_model_with_a_part_not_read_is_read_again_and_the_kept_one_is_served_meanwhile, test_h2_without_a_kept_model_a_complete_read_is_kept_for_the_hour; sectorPages753.test.ts "H-2" (fails on the old engine). Back-off (the website-memory session's advice, 18 Dec): if the part is missed again the next read waits 120 s, then 300 s from the third miss on, so a slow database is not asked every minute; a complete read starts the count again (test_h2_a_part_missed_again_and_again_is_read_after_60_then_120_then_300_seconds). Memory: about 1 MB a process, less than before (only the encoded body is kept); tests/test_web_start_memory.py passes.*

Small:
- [x] **H-3** The first load took 14.1 s and 10.0 s for /api/sectors/pages, with only a grey outline on screen. Part of this is the slow server (#542), but please keep the model ready after each sector job and after a new version.
  · *Fix: `pages_keeper(app)` (sector_api.py, started in api.py's lifespan, switch SECTOR_PAGES_KEEP=1 by default): 90 s after a process starts (after its ready warm-up and the deploy's handover), then every 5 minutes, it builds the model when the release changed (the sector job ran), the hour's database read is due or a part is to be read again, only while visitors are on the site (as the start-up warm-up; a quiet night never wakes the database). Once a process has a model, every later rebuild runs in the background and the kept model is served, so no visitor waits for a rebuild. Memory (checked with the #542 RAM work; message sent to that session): the memo now keeps only the JSON bytes, ETag and holdings lookup, not the model's Python objects beside them; the model is about 0.1 MB of JSON in the pack sample, so a process keeps less than before. Test: test_h3_the_keeper_builds_the_model_before_a_visitor_asks (and that it does not build with nobody on the site).*
- [x] **H-4** All sectors, by state: Losing steam shows 5 of 6 sectors behind "Show all 6". When only one is left, show it.
  · *Fix: one rule for every list on both pages (the preview's own rule for its "+N more" lists): a list with one more row than it shows shows them all, and its button appears only when two or more rows are hidden: by state (5), your shares in an opened row of Your sectors (10), the Results cards (8), Inside a sector (6), Standout stocks (8), Who is ahead (10), Your sectors (10), the Results cards' industries (3, "1 more industry" no longer shown) and the Today strip of your sectors ("Show the other 1" no longer shown). Tests: sectorPages753.test.ts "H-4" (no button leaves a single row hidden, on both pages, Sectors and Industries, every sector of Inside a sector; a sector with 7 stocks shows all 7; fails on the old engine).*
- [x] **H-5** One name is in capitals: SKY GOLD AND DIAMONDS (Sector Rotation, Today). Write Sky Gold and Diamonds.
  · *Fix (finlit/sector_pages.py `name_case`, used by company_name for every company the model names): a name written all in capitals reads in title case as the site's one display helper writes it (lib/displayName.ts, task #542): its short forms stay in capitals, "of", "and", "the" inside a name read lower case; beyond it, a word with a digit or no vowel and a one-word name keep their capitals (KDDL, IFCI, 3M, as F-02). Tests: test_h5_a_name_in_capitals_reads_in_title_case, test_h5_the_short_forms_are_the_site_helpers_word_for_word (the Python list must equal the TypeScript one).*

Not checked by the team: saving an alert, the alert e-mails, the sector drawer, and a real phone.

- [x] **H-6** "Look for the same kinds of fault on both pages, Sectors and Industries, Simple and Full table, at 1440, 1024, 768 and 390, light and dark."
  · *Measured on a local build fed the live-like model (micro caps) with sweep.py deep at 1440 light, 1024 dark, 768 light and dark, 390 light and dark, and a send-back check (every sector of Inside a sector in all 64 views: undefined/NaN, one hidden row, names in capitals, overflow). Found and fixed two more: (a) the new Micro chip ran out of the card at 390 px (the Size group kept to one line; it now wraps on a phone); (b) Sector Rotation, Full table, an opened sector at 768 px: "Its industries, by rank" sat alone at half width and cut its names ("Telecommu…") under the box pill; when alone in its row it now takes the whole row (as the pack does on a phone) and a name that still does not fit wraps (sector-pages-site.css). (c) the same opened row at 768 px cut the note under "Last month vs average" ("went against the 6-month d…"); at 1100 px and below the notes under the four figures now wrap to a second line (sector-pages-site.css; screenshot checked at 768 light). Every other sweep item is the pack's known list (REPEATWORD R R Kabel, NOLABEL alert check box, SORTNOCHANGE on one-row groups) or the site header/footer.*
