# 03 · Colours and styles

Tokens: `reference/design_tokens.css` (same base values as the dashboard pack). Theme: `html[data-theme="light|dark"]`, set before first paint from `localStorage["flp-theme"]`, falling back to the system setting. Everything below uses tokens only — no hard-coded colours.

## 1. Key tokens
| Token | Light | Dark | Used for |
|---|---|---|---|
| `--surface` | #fdfbf6 | #0d1b15 | panel, list, cards (opaque in both themes) |
| `--soft` | #f7f3ea | #14241d | preview pane, footer of sheets |
| `--surface-2` | #efe8d7 | #14241d | ring tracks, neutral pills |
| `--hover` / `--sel` | #f6efe0 / #f1e6c8 | #172b22 / #20382d | row hover / selected row |
| `--border` / `--border-soft` / `--border-strong` | #ddd3bd / #e9e1cf / #b09d72 | #254135 / #1f382d / #39604f | lines |
| `--ink` / `--ink-2` / `--muted` / `--faint` | #1c1a15 / #4a463b / #5f574a / #6a6354 | #f3eee2 / #dce4de / #c3d0c7 / #a6b8ad | text |
| `--gold` / `--gold-2` / `--gold-bg` | #7a5b16 / #c9a24e / #fbf0d4 | #e8c46a / #c6a76a / #2c2814 | active tab, links, focus of box, selected bar |
| `--green` / `--green-bg` | #1f6b49 / #e8efe6 | #4ade80 / #0f3a2a | up, positive |
| `--red` / `--red-bg` | #a12e26 / #fbe4e4 | #fca5a5 / #4a1d24 | down, negative |
| `--s-strong / -healthy / -average / -weak / -poor` | #17583b / #1f6b49 / #7a5b16 / #8f4a0e / #a12e26 | #4ade80 / #86d9a8 / #e8c46a / #fdba74 / #fca5a5 | rating colours (ring + word) |
| `--mark` | #f6e3a8 | #5a4a1a | highlighted match |
| `--scrim` | rgba(28,24,14,.42) | rgba(0,0,0,.62) | page behind the panel |

## 2. Type
Sans: Inter Variable; serif (names in preview card, sheet titles): Source Serif 4. Figures: `font-variant-numeric: tabular-nums`; minus is a true minus (−); Indian grouping (₹1,34,627).
| Element | Size / weight |
|---|---|
| Search input | 17 px (phone 16) |
| Tabs | 13.5 / 600; count pill 11.5 |
| Group title, table header | 11.5 / 700 caps, .07em (header 10.5–11, .03em) |
| Row name / second line | 14.5 / 600 · 12.5 |
| Row price / change | 14 / 600 · 12.5 / 600 |
| Ring word / trend word | 11.5 / 650 |
| Preview name | serif 19 / 600 |
| Preview price | 23 / 650 |
| Card titles ("PRISM FUNDAMENTAL") | 11 / 700 caps |
| Recently viewed card | name 12.5 / 650 · price 14.5 / 650 · small 10.5–11 |

## 3. Components
- **Score ring (Prism Fundamental, fund score):** 34 px in rows (48 px in the preview, 20 px on recently viewed cards), stroke 3.5, track `--surface-2`, arc = score / 100 starting at 12 o'clock, colour = rating colour, number inside 12 px / 700 in the same colour, rating word under it.
- **Trend ring (technical):** 36 px, stroke 3.5. Number inside with sign (+41, −9; 10.5 px when it has 4 characters). Arc length = |score| / 100 (minimum 5%); **clockwise for up, anticlockwise for down** (mirror the arc). Colour: up `--green`, down `--red`, sideways `--s-average`. Fill inside the ring: up = 70% `--green-bg`, down = 70% `--red-bg`, strong = full `--green-bg` / `--red-bg`, sideways = none. Under it: line icon (12 px: rising / flat / falling) + word in the same colour.
- **Trend-alignment pill:** 22 px, radius 999, tinted (`--green-bg` / `--red-bg` / `--surface-2`), 7 px diamond + label 11.5 / 650.
- **Rows:** min height 64 (table) / 56 (others), radius 10 on hover/selection, 1 px `--border-soft` between rows; selected: `--sel` + 3 px `--gold-2` bar on the left.
- **Recently viewed card:** radius 12, 1 px `--border`, background gradient `--surface → --soft`; hover: translateY(−2px), shadow `0 12px 28px −10px rgba(28,26,21,.22)`, border `--gold-2`; selected: 3 px gold ring.
- **Pills:** "Yours" — `--green` on `--green-bg`, 10.5 / 700 caps; "ETF" / "Index" tag — `--teal` on `--teal-bg`; tone pills same width (74 px).
- **Buttons:** primary — ink (dark: gold) 40 px, radius 10; secondary — `--surface` with border. Round ‹ › buttons 28 px.
- **Info (i):** 15 px circle, italic serif "i", tip 250 px wide, dark on light / light on dark, opens below.
- **Logos:** use the real logo (on a white tile in dark mode so transparent logos stay visible). Fallback: two-letter initials from the **name** (not the ticker) on a tile tinted from the name.

## 4. Widths (recap)
| | Wide list (≥ 800 px) | Narrower list (< 800 px) | Phone (≤ 640 px screen) |
|---|---|---|---|
| Company grid | 36 · 1fr · 100 · 132 · 124 · 124 · 28 (gap 14) | 36 · 1fr · 88 · 100 · 116 · 28 (gap 12) | 36 · 1fr · auto · auto (gap 10) |
| Trend display | two columns, ring + word | one column, two rings, "Short" / "Long" | text line "ST … · LT …" |
| Preview pane | 400 px (340 when box ≤ 1,200) | — | details sheet |
| Recently viewed | ≈ 4½ cards across | ≈ 3½ | 140 px cards |
