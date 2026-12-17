# 03 · Colours and styles (both pages)

Sector Pulse and Sector Rotation share one stylesheet. The exact values are in `reference/source/style.css` (the preview's only stylesheet) and, measured element by element, in `03b_computed_style_reference.md`. This file is the summary to build from.

**Same-to-same rule:** keep the preview's class names (`.card.sec`, `.sht`, `.chip`, `.tbl`, `.pill`, `.mx-c` …) and take `style.css` over as it is, scoped to the two pages (for example under `.sector-pages`). The file has later rules that override earlier ones on purpose; keep the order. Do not re-type values by hand. Then run `reference/tests/compare_live.py`, which measures the live page against the preview and lists every value that differs.

## 1. Tokens
`reference/design_tokens.css` holds the light and dark tokens, ready to paste. The theme follows `html[data-theme="dark"]`, the same switch as the rest of the site.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--bg` | #f5f0e4 | #173125 | Page background (dark adds a soft radial glow, see `body`) |
| `--surface` | #fdfbf6 | #0d1b15 | Cards, tables, popovers |
| `--surface-2` | #efe8d7 | #14241d | Switch tracks, tab tracks, table header band |
| `--soft` | #f7f3ea | #122219 | Insight boxes, "Two pages" note, figure strips |
| `--hover` / `--sel` | #f6efe0 / #f1e6c8 | #172b22 / #20382d | Row hover / opened row, selected |
| `--border` / `--border-soft` / `--border-strong` | #ddd3bd / #e9e1cf / #b09d72 | #254135 / #1f382d / #39604f | Lines |
| `--ink` / `--ink-2` / `--muted` / `--faint` | #1c1a15 / #4a463b / #5f574a / #6a6354 | #f3eee2 / #dce4de / #c3d0c7 / #a6b8ad | Text, strongest to weakest. `--faint` still passes WCAG AA on `--surface`. |
| `--gold` / `--gold-2` / `--gold-bg` | #7a5b16 / #c9a24e / #fbf0d4 | #e8c46a / #c6a76a / #2c2814 | Links, "Show more", brand accents, focus ring on brand controls |
| `--green` / `--red` | #1f6b49 / #a12e26 | #5fd98f / #fca5a5 | Up / down numbers |
| `--ring-track` | #e6dfcc | #24392f | Score ring track |

### State colours (Sector Pulse)
Each state has a fill (squares, bars, dots), a pill background and pill text.

| State | Fill `--sX` | Pill bg `--pX` | Pill text `--tX` | Dark fill / bg / text |
|---|---|---|---|---|
| D Bouncing back after a deep fall | #2e7d57 | #d6ecdf | #17583b | #3fa673 / #123d2a / #8fe0b0 |
| U Bouncing back | #7cc79b | #e3f4ea | #1f6b49 | #7cc79b / #163d2b / #a6e6c1 |
| R Rising together | #4370b8 | #e1eaf8 | #1f4787 | #6f9be0 / #1a2d4f / #a9c4f0 |
| L Losing steam | #d9727c | #f8d0d2 | #70111b | #e0848d / #4a1d24 / #f6b3b8 |
| B Below trend | #e9b949 | #f7dfa9 | #5e4100 | #e3b648 / #3d3212 / #f0cf7a |
| N No clear signal | #cbc3ae | #ece6d8 | #4a463b | #5f7268 / #26352d / #c3d0c7 |

### Box colours (Sector Rotation)
| Box | Fill `--bXX` | Pill bg `--qXX` | Pill text `--uXX` | Dark fill / bg / text |
|---|---|---|---|---|
| BG Behind but gaining | #4370b8 | #e1eaf8 | #1f4787 | #6f9be0 / #1a2d4f / #a9c4f0 |
| AG Ahead and gaining | #2e7d57 | #dcefe3 | #17583b | #3fa673 / #123d2a / #8fe0b0 |
| AS Ahead but slowing | #c9a24e | #fbf0d4 | #7a5b16 | #d2ad55 / #3a3014 / #ecc96f |
| BS Behind and slowing | #c2453d | #fbe4e4 | #a12e26 | #e0646a / #4a1d24 / #f6b3b8 |

### Matrix and group cells (Price checks)
| Zone | Background | Border | Dark |
|---|---|---|---|
| Strong on both `--cs` | #e3f1e7 | #bfdcc8 | #12321f / #24583a |
| Mixed `--cm` | #f6f1e4 | #e5dcc6 | #1a2a21 / #2f4438 |
| Weak on both `--cw` | #fbe8e6 | #f1c6c1 | #36191c / #5c2a2f |

## 2. Type
- **Sans:** Inter (variable), 14 px / 20 px body. **Serif:** Source Serif 4 (variable) for the page title, section titles and big counts.
- Page title 28 px / 34 px serif 500 (phone 24 / 30). Section title 22 px / 28 px serif 600. Subtitles 13 px / 18 px `--muted`.
- Table header 12 px 600 `--ink-2`; group header 11 px 700 uppercase, letter-spacing .06em, `--faint`, one line.
- Table cells 13.5 px / 20 px; second line in a cell (`.sub2`) 12 px `--faint`.
- Pills 12 px 600 / 17 px, padding 2 px 6 px (11.5 px at 1101–1439 px in the full tables). Chips 13 px 500; their count 13 px `--faint`. Control labels (Show, Size, Sector…) 12.5 px `--muted`.
- Numbers use tabular figures (`font-variant-numeric: tabular-nums`) and a true minus sign (−).
- Nothing on the page is smaller than 10.5 px.

## 3. Components (what to reuse)
| Component | Classes | Notes |
|---|---|---|
| Page header card | `.phead` `.pht` `.meta` `.pctl` | Title and subtitle on one line; one meta line; tabs, switches, Find and ⋯ on one row (Find + ⋯ move to a right-aligned second row below 1100 px) |
| Section bar | `.secbar` `.sb` `.sb.on` | Sticky under the site header with no gap; edge fades when it scrolls; "One at a time / All sections" button |
| Section card | `.card.sec` `.sh` `.sn` `.sht` `.shr` | Number badge, title with (i) kept on the title's last word, subtitle, right-side controls |
| View tabs | `.vtabs` | One per section that has views; on phone the tabs share the width equally and labels wrap inside the tab |
| Switch | `.seg` | Two or three options; the "on" option is the dark pill |
| Chip | `.chip` `.chip.on` `.chip.zero` `.chip:disabled` | Count inside the chip. A state with 0 sectors on the map is a disabled chip with a dashed border |
| Chip group | `.chgrp` | A label and its chips never split across lines ("Size", "Both pages") |
| Label + dropdown | `.fsub` `.selw.sm` | "Sub-industry" / "Sector" label and its dropdown always stay together |
| Table | `.tbl` `.tw` | Group header row + header row; numbers, pills and rings centred; sortable headers show ⇅; (i) after the label |
| Pill | `.pill.st-X` `.pill.bx-XX` | Arrow icon + label; never wraps on screens 1346 px and wider |
| Score rings | `.pscore` `.tcell` | 32 px ring; Prism 0–100, technical −100…+100; label beside (Inside a sector) or under (opened full-table rows) |
| Insight box | `.in1.good` `.in1.watch` `.in1.next` | Coloured small caps label + one or two sentences |
| Sideways scroll hint | `.scxh` + `.tw.scx` | Shown only when a table is wider than its card; the right edge fades until scrolled to the end |
| Floating table header | `#fhead` | A copy of the header that sticks under the section bar while the table scrolls past; same column widths to the pixel |
| "3 things to know" | `.ttk` `#ttkPop` | One per opened row; a three-dot chip that opens a popover on hover or tap |

## 4. Spacing and shape
- Card radius 18 px (phone 16), padding 16 px top/bottom and 22 px left/right (phone 14 px); gap between cards 10–12 px.
- Inner boxes radius 12 px (insight boxes 10 px); pills radius 7 px; chips 30 px tall, fully rounded.
- Table cells 11 px / 12 px padding; header row 35 px; group header row 29 px; rows 41–63 px depending on whether a cell has a second line.
- Section number badge 26 px circle, 12.5 px 600.
- Lists stay short: each list shows a fixed number of rows plus "Show all N" (see each section in 01). A box never hides just one item: if only one more is left, it is shown.

## 5. Widths the layout changes at
| Width | What changes |
|---|---|
| ≥ 1440 px | Content max 1440 px wide; tables fit without sideways scroll (All columns view excepted) |
| 1346–1439 px | Full table: 7 px cell padding, 11.5 px pills, 3 px week squares |
| 1101–1345 px | Full table pills may wrap to two lines inside a 168 px max width; "Inside a sector" figures go to label-above layout |
| 1001–1100 px | Header: Find + ⋯ go to a right-aligned second row |
| 641–1000 px (tablet) | Side rail hidden; wide tables keep their columns and scroll sideways with the hint; matrix scrolls |
| ≤ 640 px (phone) | Tables become cards (label above each value); Results become cards; maps use a 400 px drawing so text stays readable; view tabs share the width |

## 6. Dark mode
Every colour comes from a token, including pills, matrix cells, chart fills and rings. Check every screen in `screenshots/desktop_dark` and `screenshots/phone_dark`. All text passes WCAG AA in both themes.
