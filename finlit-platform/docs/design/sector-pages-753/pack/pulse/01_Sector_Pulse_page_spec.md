# 01 · Sector Pulse page spec (/sectors)

The approved design is the running preview `reference/preview/index.html` (open it in Chrome; it runs offline). It opens on Sector Pulse; for Sector Pulse use the page tab or open `index.html#page=pulse&show=sectors&sec=all`. Build the live page so it looks and behaves the same, section by section. Exact values: `03_colours_and_styles.md` and `03b_computed_style_reference.md`. Texts: `02_info_texts_and_labels.md`. Rules: `04_data_rules_and_formats.md`.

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
1 Today · 2 Your sectors · 3 All sectors · 4 Price checks · 5 Inside a sector · 6 Standout stocks (with count). Full table view: 1 Every number · 2 Six months, week by week · 3 Standout stocks.

## 2. Section 1 · Today in one minute (`#s-p1`)
Screen `02_s1_today_in_one_minute.png` (industries: `20_industries_s1_today.png`).
Subtitle "Week to Tue 15 Dec · readings as of the close". Two columns of equal height inside one bordered box, then the "Two pages, two time spans" note.

**Left: For you this week**
- Eyebrow: green dot · "For you this week" (i) · "111 of your 114 shares, in 17 sectors" (muted). The (i) sits right after "For you this week" (on phone the count goes to the next line, never the (i)).
- Headline (serif): "None of your 17 sectors changed state this week." (or which ones did).
- "66% of your portfolio value is in sectors below trend · same as a week ago" + one stacked bar with % labels inside + key under it.
- **Your sectors** by share of your portfolio: list with a header row **SECTOR | SHARE | SECTOR PULSE**. Grid columns `minmax(0,1fr) 124px 156px`; a 1 px divider before the Sector Pulse column. Row: name + wallet, share bar + %, state pill. The list shows as many rows as keep the left column no taller than the right; "Show the other N" opens the rest. Links: See how each is doing → (goes to section 2) · 🔔 Alert me when one changes.

**Right: The market this week**
- Eyebrow + (i); headline worked out from the counts ("A weak week: no sector is rising.").
- Last week / This week stacked bars (dates under the labels); "No change from last week…" when equal.
- State key with counts and ▲▼ change markers (zero items muted with a hollow dot).
- Box "The index is up, most stocks are not" (i): "+6.5%" (green, serif) "Nifty 50 against its 200-day average" | bar with a tick at half | "40 of every 100 stocks rising · 1,208 counted", "down from 77 a month ago · 45 of every 100 above their 200-day average". Expander "A year of it, and by company size".
- **The last 8 weeks** "above the line: turning up · below: not rising" · See 6 months → (goes to section 3, Over time). Eight stacked columns, counts above and below, dates under (phone: "30 Oct, 6 Nov, 13, 20, 27, 4 Dec, 11, 15": the month only where it changes). Each column has a tooltip with the counts.
- Expandable lists under the chart: "N sectors are turning up" (only when there are any; dots of the up states), "6 sectors are losing steam", "13 sectors still below trend". Each opens the names with "N wk · X of Y rising" (and the state for the turning-up list).

**Two pages note:** "Two pages, two time spans. …" + Open Sector Rotation → · What the labels mean.

## 3. Section 2 · How your sectors are doing (`#s-p2`)
Screens `03_s2_how_your_sectors_are_doing.png`, `04_s2_row_opened.png`.
- Head right: Why it matters · Alert me. Subtitle "17 sectors hold 111 of your 114 shares; 3 have no NSE sector (i)".
- Controls: **Sectors of** [My portfolio 114 | My watchlist 4 | Both] · **Count by** (i) [Value | Number of shares].
- Summary box, two parts: left "66% of your portfolio value is in sectors that are below trend." + stacked bar with labels; right "Your shares against their peers" (i) + bar + key "● 50 Leaders ● 34 In line ● 24 Laggards ○ 3 No label" (number right next to its label).
- Chips: All 17 · Losing steam 5 · Below trend 12 · │ · **Both pages** Mixed 9 · Weak on both 8 (the label and its chips stay together). Right-aligned hint: "Biggest share first · select a heading to sort".
- Table: group headers **This week on both pages** (Sector Pulse, Sector Rotation, Both pages) | **Breadth** (Stocks rising) | **Your portfolio** (Share, Your stocks).
  - Columns: expander · Sector · Sector Pulse (pill + "14 weeks · usually 3") · Sector Rotation (pill + "#7 of 19 · ▲4", or "no change") · Both pages (dot + Mixed / Weak on both / Strong on both) · Stocks rising (bar + % + "79 of 224 stocks") · Share (% + bar) · Your stocks ("27 stocks · biggest", then dot + full company name; wraps, never cut).
  - 10 rows, then "Show the other 7 sectors". Opened row: the holdings in that sector as name chips with peer dots and values.
- Phone: each row is a card; Share and Your stocks sit side by side.

## 4. Section 3 · All sectors (`#s-p3`), three views
Tabs: **By state** · **Map** · **Over time**. The heading stays "All sectors, by state" / "The map: every sector at a glance" / "The market's mood, week by week" with each tab.

**By state** (`05_s3_all_sectors_by_state.png`)
- "How to read a row" expander. Lead: "13 sectors are below trend. 6 are losing steam."
- Chips All states 19 · Losing steam 6 · Below trend 13; right: [All | My sectors 17].
- One group box per state: pill + its meaning + count (serif, right). Table: Sector | Last 6 months (26 squares + "4 wk", right-aligned so this week's outlined square lines up row to row; the weeks label has a fixed 36 px width) | Stocks rising ("54 of 157" right-aligned in a 66 px box, then the bar, so bars line up) | Below 1-yr high ("8.1% below", "at its high" in green). 5 rows per group, then "Show all N".

**Map** (`06_s3_map.png`, phone `09_s3_map.png`)
- Chips per state with counts (a state with 0 is a disabled chip with a dashed border and no fill); right: Only my sectors · Names.
- Scatter: x = out of every 100 of its stocks, how many are rising (0–100, dashed line at 50, "half rising" label on desktop); y = below its 1-year high (0% to −25% or lower). Green zone "Rising and near its high" (≥ 50, within 5%); red zone "Falling and far from its high" (< 50, below −15%).
- Dots coloured by state, ringed when you hold shares. Labels are placed to avoid overlap (right, left, above, below, and corners). Any left off are named under the map as links: "Names left off where dots sit close together: …".
- Phone: the chart is drawn at 400 × 390 so text stays readable (≥ 11 px on screen); "half rising" and zone labels are hidden.

**Over time** (`07_s3_over_time.png`)
- Lead "No sector is turning up at this week's close; 19 not rising. Four weeks ago it was 2 and 17."
- Key: the three up states "above the line", the two down states "below", "No clear signal: not drawn".
- One stacked column per week for 26 weeks; y labels in a 58 px gutter: "10" over "up", "19" over "not rising" (each on one line). Month labels under the first week of each month.

## 5. Section 4 · Price checks (`#s-p4`), three views
Tabs: **Against other sectors** · **Against results** · **What happened next**. The heading stays "Price checks"; the tab name is the bold start of the subtitle.

**Against other sectors** (`08_s4_price_checks_matrix.png`, `09_s4_strong_mixed_weak.png`)
- Lead sentence from the counts. **Show as** [Matrix | Strong, mixed, weak] and the zone key (Strong on both · Mixed · Weak on both).
- **Matrix:** the horizontal axis is **on top**: row 1 "Weaker ─── SECTOR ROTATION · 6 MONTHS ──→ Stronger"; row 2 group labels "Behind the average over 6 months" | "Ahead of the average over 6 months" (2 px line under each); row 3 the four box pills with (i). Then the cell rows. The vertical axis on the left: "Turning up" at the top, "SECTOR PULSE · NOW" vertical text, "Not rising" at the bottom, with an arrow line between them.
  - Grid: `44px 168px repeat(4, minmax(150px,1fr))`, gaps 6 px; a 14 px gap after row 2 and after column 2 (between Behind and Ahead).
  - Row labels: state pill + "turning up now" / "incl. after a deep fall" / "not rising now".
  - Cells: zone colour, count (serif 22 px, top right), up to 4 names with wallets. If only one more is left, show it instead of "+1 more". "+N more" opens every name in every box (same as "Show every sector in each box"). Names keep 26 px clear of the count.
  - All cells in rows that have names share one height (even box sizes); a row with no names at all is compact.
  - Note under the matrix: "Up the side: Sector Pulse … Across the top: Sector Rotation …".
- **Strong, mixed, weak:** a group with no sectors becomes one slim line at the top ("Strong on both pages 0 · turning up now and ahead over 6 months: none this week") instead of an empty box. The other groups share the width. With two groups each row shows the name left and "state · box" on the right on the same line. 5 names per group, then "+N more" (a button) and "Show all in every group".

**Against results** (`10_s4_against_results.png`, phone `05_s4_against_results_cards.png`)
- Chips: All · My sectors │ Read together: Price weak, results ahead · Price weak, results in line · Both behind · Mixed by industry · No results yet (only categories with sectors, each with its count).
- Table (fixed column widths 19 / 14 / 23 / 10.5 / 10.5 / 8 / 15 %): group headers **Price: its state now** | **Results, Jul–Sep 2026 (Q2 FY27) · market's typical company: revenue +16.8%, profit +10.8%** | (blank).
  - Sector (name only; no expander) | State and stocks rising | Industry (i) ("Auto Components · 172 cos") | Revenue growth | Profit growth (bar + %; green when at or above the market, red below zero) | Vs market (pill, centred) | Read together (pill, centred).
  - Up to 3 industries per sector; "N more industries" opens the rest in place. 8 sectors, then "Show all 19".
- **Phone:** cards, not a table. Card: name + Read together pill; state pill + "50 of 82 rising"; each industry: "name · N cos", then "Revenue +27.5% Profit +26.7%" and the Vs market pill on the right. A line above the cards gives the market's typical company.

**What happened next** (`11_s4_what_happened_next.png`)
- Four state cards in cycle order (Below trend → Bouncing back → Rising together → Losing steam ↺), each with count and meaning; the picked one is outlined.
- Panel: "Below trend · entered 32 times in 6 months · usually stayed about 3 weeks · 23 moved on, to:" and one row per next state: → pill (natural width, left) · bar · count · %.
- Note "Counted over 19 sectors and 27 weekly closes…".

## 6. Section 5 · Inside a sector: its strongest stocks (`#s-p5`)
Screen `12_s5_inside_a_sector.png` (1280: `laptop_1280/02_s5_inside_a_sector.png`).
- **Picker bar** (sticky inside the section): ‹ · sector dropdown ("Realty · Below trend") · › · "2 of 19" · state pill · box pill · rank badge "#4" · wallet · then **Alert me** and **Sector page →** kept together on the right (they move to a right-aligned second line together when space runs out).
- **Figures strip** (one slim line per figure, 4 cells): "Stocks rising **16 of 36** · 44% of its stocks" | "Below trend **16 weeks** · usually about 3" | "Below 1-yr high **7.7%** · equal weight" | "Counted (i) **36 of 96** · 1 sub-industry". Label 12 px, value 14 px bold, note 12 px. At 1201–1360 px the label goes above value + note; at ≤ 1200 px it is a 2 × 2 grid; phone 2 × 2 stacked.
- Filters: **Show** All 12 · Leaders · Prism: Healthy or Strong · Technical: rising on both │ **Size** All · Large · Mid · Small (label and chips kept together) · **Sub-industry** [dropdown, 210 px] (label and dropdown kept together; shown when the sector has more than one sub-industry).
- Table: group headers **Price, 6 months** (Return, Against its peers) | **Scores today** (Prism Fundamental, Short-term technical, Long-term technical).
  - Company (name; second line "sub-industry · size cap") | Return (bar + %) | Against its peers (tag) | Prism ring + word | Short-term ring + word | Long-term ring + word.
  - Score cells: the ring and its word form a block of fixed width (Prism 104 px, technical 146 px) so the rings line up row to row; the block is centred in the column.
  - 6 rows, then "Show all 12". Note: "The strongest 12 of its 36 counted stocks by 6-month return. Each company name opens its company report in a new tab."
- Phone: cards (name, sub-industry · size, return bar, tag, three rings with words underneath).

## 7. Section 6 · Standout stocks in weak sectors (`#s-p6`)
Screen `13_s6_standout_stocks.png`.
- Head right: Why it matters. Chips: **Show** All 58 · Strong 29 · Early 29 · In my sectors 57 │ **Sector** [All sectors (12) ▾] (label + dropdown together).
- Table: **The stock** (Company | How strong (tag) | New 1-year high: "Today" bold / "1 session ago" / "N sessions ago") | **Its sector** (Sector | State | Below 1-yr high). 8 rows, then "Show the other 50 standout stocks".
- Phone cards: the last value carries its label "Sector below its 1-yr high".

## 8. Full table view
**Section 1 · Every sector, every number** (`#s-f1`): screens 14–18 (1440), `laptop_1280/01…`, industries `22_…`.
- Subtitle "Grouped by state. Open a sector with the arrow on the left." Head right: **Columns** [Key figures | All columns].
- Chips: All 19 · one per state with a dot · │ Changed state this week · With standout stocks · My sectors.
- **Squares key, one line:** "**Last 6 months** one square a week · ▯ this week · **8** weeks in its state │ ■ Bouncing back after a deep fall ■ Bouncing back ■ Rising together ■ Losing steam ■ Below trend ■ No clear signal". At 1280–1360 px it uses 11.5 px text and smaller gaps to stay on one line.
- Key figures columns: expander | Sector (+ "157 stocks") | **Sector Pulse**: State · Last 6 months | **Breadth**: Stocks rising | **Depth of fall**: Below high · Bounced ("126d ago / after a fall") | Standouts (count tag, opens the Standout stocks tab of the row; "–" when none) | **Vs other sectors**: Box · Rank | Alert (bell).
- All columns adds Above their trend: Short · Medium · Longer, and Held up. At 1440 px it may scroll sideways (with the hint).
- Pills never wrap at 1346 px and wider ("Bouncing back after a deep fall" wraps inside 150 px). At 1346–1439 px: 7 px cell padding, 11.5 px pills, 3 px squares. At 1101–1345 px pills may wrap inside 168 px.
- **Opened row** (sector or industry): the row turns light gold; a panel opens under it, the width of the visible table area:
  - Context strip: "4 industries in Financial Services · each read on its own stocks this week · select one for its page": one card per industry (name, stocks, state pill + % rising, box pill + rank). Under it, industries too small for a reading. For an industry: "Part of" its sector.
  - Tabs: **Stocks N** · **Sub-industries N** · **Standout stocks N**, and the "3 things to know" chip (three coloured dots) on the right: hover or tap opens the popover (Heads-up: state and its three trend figures; Insight: leaders of the last 6 months; Stocks rising, 6 months: sparkline).
  - Stocks: "Its 157 counted stocks, by 6-month return · the top 10 and the bottom 5 · middle stock −4.7%": Rank | Company | Size | **Price, 6 months**: 6 months · In its sector · Vs peers | **Scores today**: Prism Fundamental · Short-term · Long-term (ring with its word underneath) | Standout.
  - Sub-industries: per sub-industry: middle return bar (dark tick = whole sector), stocks counted, Best and Weakest stock as **tickers** (full name on hover). Key under the table.
  - Standout stocks: its standout stocks with tier and sessions ago.
- **Section 2 · Six months, week by week** (`#s-f2`): one row per sector, 26 squares; header dates every 4 weeks and the last column "15 Dec" right-aligned so it is never cut off.
- **Section 3 · Standout stocks**: as section 6 of the Simple view.
