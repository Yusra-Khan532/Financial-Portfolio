# 01 · Sector Rotation page spec (/sectors/rotation)

The approved design is the running preview `reference/preview/index.html` (open it in Chrome; it runs offline). It opens on Sector Pulse; for Sector Rotation use the page tab or open `index.html#page=rot&show=sectors&sec=all`. Build the live page so it looks and behaves the same, section by section. Exact values: `03_colours_and_styles.md` and `03b_computed_style_reference.md`. Texts: `02_info_texts_and_labels.md`. Rules: `04_data_rules_and_formats.md`.

## 0. Page frame (shared by Sector Pulse and Sector Rotation)
Screens: `screenshots/desktop_light/01_page_header_and_section_bar.png`, `phone_light/00_page_header.png`.

### 0.1 Header card (`.phead`)
- **Line 1:** page title (serif 28 px) and the subtitle on the **same line** (`.pht`). Pulse: "Which sectors are below trend, bouncing back or rising together, as of the latest close." Rotation: "Which sectors lead the market, which lag, and which are changing places over the months."
- **Line 2, one meta line** (`.meta`, items split by thin dividers, each with an (i) where shown):
  - Pulse: `15 Dec 2026 close · updated daily` | `1,208 stocks` (i) | `19 sectors read, 3 too small` (i) | `Market: +6.5% above Nifty 50's 200-day avg` (i) | wallet icon `you hold shares`.
  - Rotation: `15 Dec 2026 weekly close` | `1,208 stocks` (i) | `19 sectors ranked, 3 too small` (i) | `Yardstick: average sector` (i) | `Market: …` (i) | wallet `you hold shares`.
  - The line must stay on one line at 1280 px and wider (12 px text and 8 px spacing at 1360 px and below).
- **Line 3, controls row** (`.pctl`): page tabs **Sector Pulse · Sector Rotation** (underlined current) · **Show** (i) [Sectors | Industries] · **View** [Simple | Full table] · Find box (placeholder **"Sector, industry or company"**, 300 px; 272 px at 1280 and below) · ⋯ menu.
  - Below 1100 px the Find box and ⋯ move to a second row, aligned right.
  - ⋯ menu: How to read and use this page · What the labels mean · Which stocks are counted · Copy a link to this view · Download this table (CSV). It closes on an outside click, Esc or picking an item.
- **Find:** results grouped as Sector / Industry / Company, best matches first (see `29_find_results.png`). Picking one opens its drawer (sector, industry) or company report.

### 0.2 Section bar (`.secbar`)
- Its own card, **sticky directly under the site header with no gap** (nothing may show through between them while scrolling).
- "On this page" + numbered items. The current item has the filled number. A button on the right switches **One at a time** (default: shows one section, the bar picks it) and **All sections** (all sections stacked; the bar follows the scroll).
- When the items overflow (tablet / phone), the bar scrolls sideways with edge fades and scrolls the current item into view.
- Simple view items: see each page's spec. Full table view has its own items.

### 0.3 Section card (`.card.sec`)
- **Head:** number badge · title (serif 22 px) with the (i) kept on the title's last word (it never wraps alone) · subtitle (13 px, muted) · right-side controls (`.shr`: view tabs, "Why it matters", "Alert me").
- One (i) per heading; one "3 things to know" per opened row at most.
- "Why it matters" opens a short paragraph under the head.

### 0.4 Tables (`.tbl`)
- Group header row (11 px caps, one line) over the header row. Vertical dividers between groups.
- Sortable headers show ⇅; the sorted one shows ▲ or ▼. Sorting never changes the group order unless the table is grouped by state (then sorting groups by state).
- **Numbers, pills and rings are centred** in their columns where the column is not text (State, Box, Stocks rising, Share, %, Rank, rings, tags). Names are left-aligned.
- **Floating header:** when a table scrolls under the section bar, a copy of its header sticks under the bar with the exact column widths (`#fhead`); on phone the group row is hidden.
- A table wider than its card scrolls sideways inside the card with the hint "Scroll sideways for more columns →" above it and a fade on the right edge until the end is reached. At 1440 px no table scrolls except Full table → All columns.
- **Phone (≤ 640 px):** rows become cards: name on top, each value under its small label (`data-l`).
- **Tablet (641–1000 px):** wide tables keep their columns and scroll sideways (minimum widths in `style.css`, "tablet" block).

### 0.5 Sector drawer and industry drawer
Opens from any sector or industry name. Screens `23_drawer_sector.png`, `24_drawer_industry.png`.
- Pills (state, box, rank), a plain summary sentence built from the numbers ("Below trend for 14 weeks: 23 of its 31 counted stocks (74%) are above their medium trend…").
- Eight figure tiles (Stocks rising, Above short · medium · longer trend, Below 1-year high, In this state, 6 months vs average, Last month vs average, Last broad bounce, Counted / listed), the 26 weekly squares.
- Strongest 5 stocks over 6 months; its industries with their states (sector) or its sector (industry); holdings chips with the Leader / In line / Laggard key when you hold shares in it.
- Buttons: See its 12 strongest stocks · Alert me · **Open the full sector page** ↗.
- Closes on ×, Esc, or a click outside.

### 0.6 Guide window (one window, three tabs)
"Guide to Sector Pulse and Sector Rotation": **How to use** · **What the labels mean** · **Which stocks count**. It replaces the three overlapping live windows. The texts are in `02_info_texts_and_labels.md` §Guide. The How to use steps differ per page (Pulse names its sections; Rotation names its own).

### 0.7 Alerts window
"Alerts for <sector>": three checkboxes (changes state on Sector Pulse; changes box on Sector Rotation; a stock in it makes a new 1-year high) · Cancel · Save alerts. Opened from "Alert me" buttons and the bell in the Full table.

### 0.8 Theme, phone frame
- Light and dark from the tokens (03). The round + button sits above the phone bottom nav and never covers chips or the nav.
- Phone header: compact; the meta line wraps item by item.

## 1. Simple view: section bar items
1 Today · 2 Your sectors · 3 All sectors ("All industries" when Show = Industries) · 4 What changed · 5 Ranking checks · 6 Inside a sector. Full table view: 1 Every number · 2 Eight weeks, box by box · 3 May change box.

## 2. Section 1 · Today in one minute (`#s-r1`)
Screen `02_s1_today_in_one_minute.png` (industries `20_…`, 1280 `laptop_1280/02_…`).
Subtitle "Week to Tue 15 Dec · boxes at the weekly close". Two equal-height columns, then the "Two pages" note.

**Left: For you this week**
- Eyebrow "For you this week · 111 of your 114 shares, in 17 sectors". Headline "3 of your 17 sectors changed box this week."
- Two bars: "A week ago 51%" / "Now 58%", then "of your portfolio value is in sectors ahead of the average sector over 6 months".
- One card per changed sector: name + wallet, share (right); "was [old box pill] → [new box pill]"; your stocks in it as chips (green = Leader, grey = In line / Laggard by peer colour).
- **All your sectors now** by share of your portfolio: header row **SECTOR | SHARE | SECTOR ROTATION**, rows with a "changed" tag where it changed; same grid as Pulse (`minmax(0,1fr) 124px 156px`, divider before the last column). Fits the left column to the right column's height; "Show the other N". Links: See how each compares → · 🔔 Alert me when one changes box.

**Right: The market this week**
- Headline from the moves ("Leadership is shifting."). Moves line: "▲1 to a better box ▼2 to a weaker box ◌2 may move next week (i)".
- Last week / This week stacked bars (box colours, counts inside). Key in **two even rows** (2 + 2): Behind but gaining 2 · Ahead and gaining 6 ▼2 / Ahead but slowing 4 ▲3 · Behind and slowing 7 ▼1. (Phone: the items wrap one per line.)
- **This week's ranking** "1 is the strongest; each square coloured by its box" · See the four boxes →. 19 numbered squares in box colours; your sectors underlined. "Top …" and "Bottom …" lists under it. "Underlined squares: sectors in your portfolio."
- Insight boxes, stacked: **Good sign** (biggest jump), **Insight** / **Worth watching** (top three steady or changed), and **Next week** (only when a sector may change box): "Chemicals (Behind but gaining) and Construction Materials (Behind and slowing) are within 0.3 points of the average over the last month, so a small move could change their box. See them →". "See them" opens section 4 with the "May change next week" filter on.

## 3. Section 2 · How your sectors compare (`#s-r2`)
Screens `03_…`, `04_s2_row_opened.png`.
- As Pulse section 2 (same controls, chips with **Both pages** kept with its chips, the hint "Strongest rank first · select a heading to sort" aligned right).
- Summary: "39% of your portfolio value is in sectors that are ahead but slowing." + stacked bar by box (labels inside wide parts; small parts named in the key under it) | "Your shares against their peers" (same as Pulse).
- Table groups: **This week on both pages** (Sector Rotation · Rank · Sector Pulse · Both pages) | **Return** (Vs average) | **Your portfolio** (Share · Your stocks).
  - Sector Rotation: box pill + "3 weeks · usually 6" ("8+ weeks" when it filled the whole history). Rank: "#2" + "no change" / "▼2 · 4 wks". Sector Pulse: state pill. Both pages: dot + word. Vs average: last month (big, green/red) + "6 mo +13.8%" under it. Share, Your stocks as Pulse.
  - 10 rows, then "Show the other 7 sectors". A row with one stock has no expander.

## 4. Section 3 · All sectors (`#s-r3`), four views
Tabs: **Four boxes** · **Map** · **Who is ahead** · **Rank moves**. Headings: "The four boxes, in the order sectors usually move" / "The map: where every sector stands" / "Who is ahead, and which way they are moving" / "Biggest rank moves in 4 weeks".

**Four boxes** (`05_…`, `06_…show_all`)
- Four box cards in cycle order with arrows between them: Behind but gaining → Ahead and gaining → Ahead but slowing → Behind and slowing. Each: coloured top edge, pill + (i), count (serif), "6 months ▼ behind / Last month ▲ gaining", list of "rank + name + wallet".
- 5 names per box; if only one more is left it is shown (so a box of 6 shows 6); "+N more" (a button) and "Show every sector in each box" open all. On desktop the four cards share one height; on tablet and phone each card is only as tall as its list.
- Note "Sectors usually go round clockwise: … Many turn back before finishing the round."

**Map** (`07_…`, `08_…8_week_paths`, phone `04_s3_map.png`)
- Chips per box with counts; right: Ring my sectors · Show 8-week paths.
- Scatter: x = 6 months against the average (−25% … +25%), y = last month against the average (−12.5% … +12.5%); quadrants tinted and labelled with the box names (12.5 px on phone so the two top labels never touch).
- Labels avoid overlap; any left off are named under the map. Play / week slider replays the last 8 weekly closes; "15 Dec" shows the week. Good sign box under the map.
- Phone: drawn at 400 × 420; axis title shortened to "← behind · 6 months vs average · ahead →"; y labels have a 60 px gutter so "+12.5%" is never cut.

**Who is ahead** (`09_…`, phone `05_…`)
- Chips: All · My sectors · each box with a dot. Key: Ahead over 6 months · Behind over 6 months · Thin bar: last month · ↺ last month went the other way.
- Rows: name | bars from a centre line ("◀ behind · average · ahead ▶"): thick = 6 months, thin = last month | 6 months % | Last month % (↺ when opposite). 10 rows, then "Show every sector".
- Two insight boxes side by side (desktop; stacked on phone): **Worth watching** (leaders that slipped last month) and **Good sign** (laggards that gained). No divider line between them. Names in lists follow the list rule in 04 §9 (semicolons when a name has a comma).

**Rank moves** (`10_…`, phone `06_…`)
- Key **at the top**: "○ 4 weeks ago (20 Nov) · ● Now (15 Dec), coloured by its box · Rank 1 is the strongest, on the right".
- Two cards: **Climbed most** · places gained / **Fell most** · places lost. Row: name (240 px column on desktop) | track 19 → 1 with the old and new dots joined | ▲8 / ▼9 | "13 → 5" (never wraps).
- Good sign: "The climbers were near the bottom: a month ago … Sectors that had been left behind are catching up."

## 5. Section 4 · Changed box this week (`#s-r4`)
Screens `11_…`, `12_s4_may_change_next_week.png`, phone `07_…`.
- Title "Changed box this week: 3 sectors". Chips: **Changed this week 3** · **May change next week 2**. Subtitle "What changed, and what each change means."; the lead sentence follows the chip ("2 sit right at the line between two boxes, so a small move next week would change their box.")
- Lead: "3 sectors changed box this week, 3 of them yours. 1 moved to a better box and 2 to a weaker one."
- Table: Sector | This week (i) (new box pill + "was Ahead and gaining", or for May change: "last month +0.1%: could slip to …") | Rank ("#7 of 19") | What it means ("**Slowing.** ⌄ Why" opens the reason with the two numbers) | On Sector Pulse (i) (state pill + "Pulse still weak" / "Pulse also turning up").
- Phone cards carry the labels This week · Rank · What it means · On Sector Pulse.

## 6. Section 5 · Ranking checks (`#s-r5`), two views
Tabs: **Against results** · **Box history**. Heading stays "Ranking checks"; the tab name is the bold start of the subtitle.

**Against results** (`13_…`, phone `08_…cards`)
- Chips row 1: All 19 · My sectors 17. Row 2: **Read together** Price behind, results ahead · Price behind, results in line · Both ahead · Both behind · Price ahead, results behind · Mixed by industry · No results yet (each with its count). Two rows so no chip is left alone on a line.
- Table as Pulse "Against results", with **Price: its box today** (Box and rank) in place of the state. Note: "Your sectors come first. Each shows up to three of its industries, largest first; use "more industries" for the rest."
- Phone: cards (as Pulse).

**Box history** (`14_…`)
- Key **at the top**: "A run of one colour is a steady trend; a change of colour is a turn. │ ■ Behind but gaining ■ Ahead and gaining ■ Ahead but slowing ■ Behind and slowing".
- Table: Sector | 8 weekly closes (one coloured square each, with tooltip "date: box · 6 months x · last month y") | Now (pill). Sorted by rank. Sectors only (Industries view shows a one-line note).

## 7. Section 6 · Inside a sector (`#s-r6`)
Screen `15_s6_inside_a_sector.png`. Same as Pulse section 5 with these Rotation differences:
- The dropdown reads "Realty · Ahead and gaining" (the box, not the state); the pills show the **box first**, then the state.
- The second figure is the box: "Ahead and gaining **5 weeks** · usually about 6".

## 8. Full table view
**Section 1 · Every sector, every number** (`#s-g1`): screens `16_…`, `17_…row_opened`, 1280 `laptop_1280/01_…`, industries `22_…`.
- Subtitle "1 is the strongest. The rank blends several periods against the average sector, so it can differ from the 6-month order. Open a sector with the arrow on the left."
- Chips: All · one per box with a dot · │ Changed box this week · My sectors.
- Columns: expander | Rank | Sector | **Ranking**: Box (pill + a "new" tag when it changed this week; rows without the tag keep the same space so all pills line up) · 4-week move · Weeks in box · Best / worst | **Vs the average**: 6 months · Last month (↺ when opposite) | **Sector Pulse**: State · Stocks rising.
- **Opened row** panel: summary line ("Textiles is rank #1 of 19, ahead and gaining for 5 weeks. …"); five tiles (Rank · In its box · 6 months vs average · Last month vs average · Stocks rising); Strongest 5 and Weakest 3 over 6 months with bars; Its industries, by rank (or "Part of" for an industry); "See it on Sector Pulse →" · **Open the Textiles page ↗**. The panel is exactly the width of the visible table area (it must not push the table wider than its card).
- **Section 2 · Eight weeks, box by box** (`18_full_s2_eight_weeks_box_by_box.png`): the Box history table (title and (i) of their own).
- **Section 3 · May change box next week: N sectors** (`19_…`): the May change list from section 4.
