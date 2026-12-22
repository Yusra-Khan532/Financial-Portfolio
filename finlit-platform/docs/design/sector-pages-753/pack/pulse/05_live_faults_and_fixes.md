# 05 · Live faults and the fixes built in the preview

Part 1 lists what is wrong on the live pages today (scan of 16–17 Dec 2026, data to the close of Tue 15 Dec 2026). Part 2 lists the faults found and fixed during the UI/UX passes on the preview, so the live build does not bring them back. Every fix is already in `reference/preview/index.html`.

# Part 1 · Faults on the live pages

Pages: Sector Pulse at /sectors and Sector Rotation at /sectors/rotation. The scan covered both pages in Sectors and Industries view, in Simple and Full table view, every section and tab, the Find box, the ⋯ menu and its windows, on desktop (1440 px) and phone (375 px), in light and dark mode.

## A. Wrong or clashing numbers (data)
| # | Where | What is wrong | Fix in the preview |
|---|---|---|---|
| D-01 | Page header vs the How to read window | The header says 1,208 actively traded stocks. The help text says 1,240 (API `stocks_counted`). | One figure everywhere: 1,208 counted at today's close |
| D-02 | Header, Too small window, Rotation header | The header says "23 NSE sectors, 4 too small". The Too small window says "All 22 NSE sectors: 19 with a reading and 4 too small". Rotation says "3 too small to rank". | 19 with a reading + 3 too small = 22 sectors, the same line on both pages |
| D-03 | Rotation: Today, Your sectors, Four boxes, Map, ranking strip | A stray sector "CHEMICALS" (0 counted stocks) shows next to "Chemicals". It produces two rank 15s, "18 sectors" against "17 sectors" on Pulse, and a CHEMICALS heading in the Too small window. | The duplicate is removed. Ranks run 1–19. |
| D-04 | Full table, Bounced column, Healthcare | The last broad bounce is dated 15 Apr 2025, shown as "414d". It should be 15 Apr 2026, about 170 sessions. | The date is corrected and the column now says "Last broad bounce" with a date |
| D-05 | Rotation: Your sectors and Who is ahead | Services is labelled "Ahead and gaining" while its last month is −1.5%. Capital Goods (−0.2%) has no ↺ mark while others do. | The box is worked out from the two numbers shown, so the label always matches. ↺ is shown wherever last month goes against the 6 months. |
| D-06 | Weekly history | One weekly close is dated Sun 8 Nov 2026. The close was Fri 6 Nov. | Week labels use the Friday close |
| D-07 | Stocks rising | The same figure appears three ways: "16 of 36" (All sectors), "44 of 100" (Price checks) and "44%" (Full table). | Always "16 of 36" plus a bar, with the % in the tooltip |
| D-08 | Consumer Durables, Inside a sector | Hindware Home Innovation is listed first with no 6-month return (an empty value sorted to the top). | Stocks with no return go last |
| D-09 | Inside a sector | The #1 stock of 115 (+104%) is labelled "In line" against its peers, with no explanation. | The peer label tooltip explains that it compares with the stock's own sub-industry |
| D-10 | Results | Pulse says "Jul to Sep 2026" and Rotation says "Q2 FY27" for the same quarter. | "Jul–Sep 2026 (Q2 FY27)" on both pages |
| D-11 | Sector names from the API | "Oil Gas & Consumable Fuels" and "Media Entertainment & Publication" have no commas. The UI adds them in some places only. | One display name everywhere |
| D-12 | Rotation ranks | Ranks run "of 20" while 19 sectors have a reading | "of 19" |
| D-13 | Sectors view insight text | The insight reads "0 industries are bouncing back" while the Sectors view is on | The wording follows the Show switch |
| D-14 | Rotation rank | The rank does not follow the 6-month figure shown next to it. For example, Telecommunication (−4.8%) is #11, above Consumer Durables (+0.4%) at #12. The page never says what the rank is built from. | A line under the table says the rank blends several periods. Dev: state the formula in the (i) tip. |
| D-15 | Inside a sector, the summary line | The API sentence says "Most Realty stocks are below trend: 61% of them are above their 50-day average". That reads as a contradiction, and it uses a different measure from the "Stocks rising" count (medium trend). | A plain sentence built from the same numbers the page shows: "Below trend for 16 weeks: 16 of its 36 counted stocks (44%) are above their medium trend…" |
| D-16 | Summary text grammar | "Financial Services's", "Construction Materials's" | "Financial Services'" |

## B. Wording and help text
| # | What is wrong | Fix |
|---|---|---|
| W-01 | How to read: "In All … by state" (a placeholder was left in) | The real section name is used |
| W-02 | How to read: "The market's mood, day by day", but the chart is week by week | "week by week" |
| W-03 | Words on this page: the label and the text run together ("Below trend.Most of…") | The label is set in bold and followed by a space |
| W-04 | Three windows say almost the same thing: How to read, What the labels mean, Words on this page | One Guide window with three tabs: How to use · Labels · Which stocks count |
| W-05 | Today: the headline says "A mixed picture." when 0 sectors are rising and 13 are below trend | The headline is worked out from the counts: "A weak week: no sector is rising" |
| W-06 | Your sectors: a long sentence ("Weak on both pages: losing steam now…") is repeated on every row | A short "Both pages" tag; the full sentence is in the tooltip |
| W-07 | Rotation Your sectors: "2 of 20" is followed by "rank 2 of 20" in the same cell | Shown once: "#2 of 19 ▲2 in 4 wk" |
| W-08 | The search box reads "e.g. INFY" (a ticker) on Pulse and "e.g. Healthcare" on Rotation | "Sector, industry or company" on both (see H-15) |
| W-09 | "FinLit Prism" column name | "Prism Fundamental", matching the search panel |
| W-10 | Full table: "126d · Fall" is hard to read | "126 days ago · after a fall" |
| W-11 | Next-section link reads "Next:" on desktop and "Go deeper:" on phone | "Next:" everywhere |

## C. Layout and use (desktop)
| # | What is wrong | Fix |
|---|---|---|
| U-01 | Ticker codes (KARURVYSYA, COFORGE, LOTUSDEV…) in Your sectors, Inside a sector and Standout stocks | Company names everywhere; the ticker is in the tooltip only |
| U-02 | The URL keeps an old `?tab=time` when you move to other sections, so a shared link opens the wrong view | The URL holds page, show, view, section and tab, and is updated on every change |
| U-03 | Section 4 is called "Price checks" in the bar, but each tab renames the heading ("Momentum and strength…", "Price against results", "The cycle sectors move through") | The heading stays "Price checks"; the tab name sits under it |
| U-04 | Today: the left list of 17 sectors makes the left column much longer than the right, leaving an empty block | The list shows the top 6 with "Show all 17"; the two columns are balanced |
| U-05 | Today: the Last week and This week bars are identical and repeat the legend numbers; the 64/34 bar repeats its own legend | One bar with ▲▼ change markers; the legend is merged into the bar labels |
| U-06 | Your sectors rows are about 78 px tall | Rows are about 52 px: two lines, chips on one line |
| U-07 | Rotation Today: "Top Textiles, Healthcare and Automobile and Auto…" is cut off | It wraps; names are shortened only on phone |
| U-08 | Rotation Your sectors: a stacked bar "18% 36% 13% 32%" has no labels | Each part is labelled with its box name and a legend |
| U-09 | Inside a sector loads in two steps: Prism shows "…" and Technical "–"; the filter count jumps from 0 to 6 | Skeleton cells while loading; counts appear when ready |
| U-10 | The ⋯ menu does not close on an outside click or Esc | It closes on an outside click, Esc or picking an item |
| U-11 | Rotation opens scrolled down to a blank area (scroll kept from the last page); the tab title flashes "Sectors \| FinLit" | Scroll resets on a page switch; the title is set on load |
| U-12 | Rotation Ranking checks: filter chips have no counts (Pulse shows them) | Counts on every chip |
| U-13 | Map: names overlap and 2–3 names are left off | Labels are placed to avoid overlap; any that are hidden are listed under the map |
| U-14 | No loading state: blank page for about 2 s on phone | A skeleton for the header and the first section |
| U-15 | The Rotation page makes about 45 API calls on load (one per industry and sector) | Dev note: one batched endpoint |

## D. Phone (375 px)
| # | What is wrong | Fix |
|---|---|---|
| P-01 | The round + button covers the filter chips and the bottom nav "Menu" | The + button sits above the nav and hides while you scroll |
| P-02 | The section bar opens scrolled to its end with a cut word ("ks") | It scrolls the current section into view, with edge fades |
| P-03 | The header card takes half the first screen; Market backdrop and the sector count are hidden | A compact header: a one-line meta strip that wraps, with backdrop and count kept |
| P-04 | Wide tables (All sectors, Full table) overflow with a sideways scroll and no hint | Rows turn into two-line cards on phone; Full table keeps sideways scroll with a sticky first column and a fade |

## E. Dark mode
| # | What is wrong | Fix |
|---|---|---|
| K-01 | State pills keep their light colours (cream "Below trend" pill on dark green) | Dark pill colours for each state and box |
| K-02 | Legend items with 0 are very faint (contrast below 3:1) | Zero items use the muted text colour (contrast 4.5:1 or more) and a hollow dot |

## F. Full table and consistency (found 17 Dec 2026)
- F-01 "Held up" column (All columns) has no definition anywhere on the page or in its header tip. Users can't tell what the % means or whether higher is better.
- F-02 The expanded sector row shows stocks by ticker-style short names in places (e.g. "Kddl", "Mmtc", "Ifci", "Nhpc", "Kolte - Patil"). Company names need proper casing and spacing.
- F-03 "Pharmaceuticals & Biotechnology"-style industry cards in the expanded row don't say they can be opened; the strip reads as static text.
- F-04 The Sub-industries tab's bar has no scale or zero line; the "line: the whole sector" marker is easy to miss.
- F-05 The table overflows sideways below about 1,440 px with no fixed Sector column, so names scroll out of view.
- F-06 "Six months of every sector": the "Hide" button sits on top of the "2 things to know" chip in the section header, covering its text.
- F-07 The same section shows two "things to know" chips at once (2 in the header, 3 under the subtitle) with different counts. Users can't tell which one to open; there should be one per section.
- F-08 The sticky section bar ("On this page") sits a few pixels below the sticky site header, so rows and table headers show through the gap while scrolling. The pinned table header can also slide part-way under the bar.
- F-09 Numbers are right-aligned in every table while their headers and neighbours are not, so figures read as if they belong to the next column.
- F-10 Sector Rotation's box labels, "weeks in box" and "changed box this week" don't follow its own definition (6-month and last-month return against the average). Example: Textiles is "in Ahead and gaining for 15 weeks", yet on the 13 Nov close its last month was behind the average (−1.3%), which is "Ahead but slowing". Services is labelled Ahead and gaining with last month at −1.5%. The box history, the "last week" bar and the "changed this week" list then disagree with each other. The preview uses one rule everywhere.
- F-11 "For you this week" says "Your 114 shares, in 17 sectors" while 3 of them have no sector (111 in 17 sectors).
- F-12 "37.1 fewer than a month ago" (Today, market card) has no unit; it means 37 fewer stocks in every 100 are rising.
- F-13 Lists with sector names that contain "and" read badly: "Textiles, Healthcare and Automobile and Auto Components".
- F-14 The guide's technical-score note skips "Sideways" (−20 to +20) and "Strong downtrend" (−50 or less), and doesn't define Held up, Bounced, Standout, quarter, middle stock or size.


# Part 2 · Fixed during the preview passes (17 Dec 2026). Build them the same way.

## G. Spacing and wasted space
| # | Where | Was | Now |
|---|---|---|---|
| G-01 | Price checks · Matrix | The Sector Rotation axis, the Behind / Ahead labels and the box pills sat under the matrix, so you read every cell before knowing what the columns meant | The axis is on top, like table headings: axis row, group labels row, box pills row, then the cells |
| G-02 | Inside a sector · figures | Four tall boxes (label, value, note stacked) | One slim line per figure: "Stocks rising **16 of 36** · 44% of its stocks" (label above at 1201–1360 px; 2 × 2 grid below) |
| G-03 | Price checks · Strong, mixed, weak | An empty group was a full-height empty box ("None this week") | An empty group is one slim line at the top; the others widen and show "state · box" on the name's line |
| G-04 | Matrix, four boxes, groups | "+1 more" hid a single name | If only one more is left, it is shown; "+N more" is a button that opens all |
| G-05 | Four boxes (tablet / phone) | Boxes kept the tallest box's height when stacked | Each box is as tall as its list below 1000 px |
| G-06 | How your sectors are doing · phone | Share alone on a line, Your stocks on the next | Share and Your stocks side by side |
| G-07 | Strong, mixed, weak · wide | Name and "state · box" stacked in wide columns | Same line, state · box right-aligned |

## H. Things split across lines or cut off
| # | Where | Was | Now |
|---|---|---|---|
| H-01 | Inside a sector filters | "Sub-industry" label at the end of a line, its dropdown on the next | Label and dropdown kept together (`.fsub`); dropdown 210 px |
| H-02 | Standout stocks filters | "Sector" label split from its dropdown on phone | Kept together |
| H-03 | Inside a sector · Size | "Size All" on one line, Large / Mid / Small on the next | Size label and its chips kept together (`.chgrp`) |
| H-04 | Your sectors · Both pages chips | "Both pages Mixed 9" on one line, "Weak on both 8" on the next | Kept together |
| H-05 | Full table · squares key | Two lines, half empty | One line: "Last 6 months · one square a week · ▯ this week · 8 weeks in its state │ six colours" |
| H-06 | Section titles | The (i) after a title could wrap alone onto a new line | The last word and the (i) never separate |
| H-07 | Today · For you this week (phone) | The (i) sat alone on a third line | The (i) follows "For you this week" |
| H-08 | Your stocks | "Biggest: Multi Commodity Exch…" cut short | "27 stocks · biggest", the full name under it (wraps) |
| H-09 | Rotation · market key | 3 items on one line, 1 alone on the next | Two even rows of two |
| H-10 | Rotation · Ranking checks chips | "No results yet" alone on a second line | "Read together" chips on their own labelled row |
| H-11 | Page header meta (Rotation, 1280 px) | Last item alone on a second line | One line from 1280 px up |
| H-12 | Inside a sector picker (1280 px) | "Sector page →" alone on a second line | Alert me + Sector page move together, aligned right |
| H-13 | Full table pills (1440 px) | "Losing / steam", "Behind and / slowing" in two lines | One line from 1346 px up |
| H-14 | Six months, week by week | The last date header "15 Dec" cut off at the right edge | Right-aligned inside the column |
| H-15 | Find box | Placeholder cut ("…or compan") | "Sector, industry or company", box 300 px (272 px at ≤ 1280) |
| H-16 | Rank moves (phone) | "14 →" / "10" on two lines | "14 → 10" never wraps |
| H-17 | Over time chart | "19 / not / rising" in three lines | "19" over "not rising" (58 px gutter) |
| H-18 | Phone maps | Text about 8 px; top labels overlapped; "+12.5%" cut | Drawn at 400 px wide (text ≥ 11 px); "half rising" hidden on phone; 60 px y-label gutter; quadrant labels 12.5 px |
| H-19 | Phone view tabs | "What happened next" cut off at the edge | Tabs share the width; labels wrap inside the tab |
| H-20 | Price checks matrix (tablet) | Long names ran under the count | Names keep 26 px clear of the count; wider cells below 1000 px |

## I. Alignment
| # | Where | Now |
|---|---|---|
| I-01 | All sectors · Last 6 months | Weeks label fixed width (36 px) so this week's outlined square lines up on every row |
| I-02 | All sectors · Stocks rising | "54 of 157" right-aligned in a 66 px box before the bar, so all bars start at the same x (left-aligned on phone) |
| I-03 | Inside a sector · score rings | Ring + word blocks of fixed width (104 / 146 px), so rings line up row to row |
| I-04 | Results tables | Vs market and Read together centred (header and cells) |
| I-05 | Rotation full table · Box | Rows without the "new" tag keep its space, so all box pills line up |
| I-06 | Your shares against their peers | The number sits next to its label ("● 34 In line"), no wide gap |
| I-07 | Table headers with (i) | 3 px gap between the label and the (i) (it was touching) |
| I-08 | What happened next | Next-state pills at their natural width (they were stretched to 210 px) |
| I-09 | Matrix axis | No stray tick under "Not rising" |
| I-10 | "Biggest share first · select a heading to sort" | Always right-aligned, also when it wraps |

## J. Overflow and tablet
| # | Where | Now |
|---|---|---|
| J-01 | Rotation full table, opened row | The panel was 7 px wider than the visible table and pushed the table past the card. The panel width now uses the table area minus its padding. |
| J-02 | Any table wider than its card | "Scroll sideways for more columns →" above it and a right-edge fade until the end is reached |
| J-03 | Tablet 641–1000 px | Tables squeezed until pills and numbers overlapped. They now keep their columns and scroll sideways (minimum widths in the tablet block of `style.css`). |
| J-04 | Full table · All columns at 1440 px | Tighter (5 px padding, 24 px bars, 3 px squares) so less sideways scrolling |
| J-05 | Results tables on phone | A sideways-scrolling table with tall empty rows. They are now cards. |

## K. Content and wording
| # | Where | Now |
|---|---|---|
| K-01 | Several | "a industry" → "an industry" (the article follows the Show switch) |
| K-02 | Lists | When a name contains a comma, items are split with semicolons ("Capital Goods; Services; Consumer Durables; and Oil, Gas & Consumable Fuels") |
| K-03 | Rank moves · Good sign | "Money is moving into…" (a claim the price data can't back) → "Sectors that had been left behind are catching up." |
| K-04 | Peer labels | "Your shares against their sector" → "Your shares against their **peers**"; dot tips say "against its sub-industry peers" (the label compares with the sub-industry) |
| K-05 | Guide · How to use | "The Market backdrop…" (no such label) → explains "Market" in the header; steps name each page's own sections |
| K-06 | Rotation · Inside a sector | Dropdown, pills and second figure show the **box** first (it showed the Pulse state on the Rotation page) |
| K-07 | Rotation · Today | New **Next week** insight with a link that opens "May change next week" |
| K-08 | Pulse · Today (Industries) | Headline said "only 1 industry is turning up" with no way to see which; now a "1 industry is turning up" list |
| K-09 | Map chips | A state with 0 sectors looked selected (dark); now disabled with a dashed border |
| K-10 | Rotation full table · section 2 | Heading said "Ranking checks" under the bar item "Eight weeks, box by box"; now "Eight weeks, box by box" with its own (i) |
| K-11 | Section bar (Industries) | "All sectors" → "All industries", also in the "Next:" link |
| K-12 | Box history | Subtitle and lead said the same thing twice; one sentence kept, moved into the key |
| K-13 | Results tables | A second expander on the left did the same as "N more industries"; removed |
| K-14 | Today · 8 weeks chart (phone) | Dates "30 Oct, 6 Nov, 13, 20, 27, 4 Dec, 11, 15" (month only where it changes) |
| K-15 | Changed box this week (phone) | Cards had no labels; now This week · Rank · What it means · On Sector Pulse |
| K-16 | Standout stocks (phone) | "21.3%" had no label; now "Sector below its 1-yr high" |
