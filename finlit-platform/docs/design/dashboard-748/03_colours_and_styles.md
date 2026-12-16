# 03 · Colours and styles (light + dark)

All colours are **tokens** (CSS custom properties). Components never use a raw hex; the dark theme only redefines the token values. Switch: `html[data-theme="light" | "dark"]` (same attribute the live site already uses). Full CSS: `reference/design_tokens.css` and `reference/source/styles.css`.

## Tokens

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--hover` | `#faf6ec` | `#1c3128` | Row hover |
| `--border-strong` | `#b09d72` | `#39604f` | Hover borders, see-all buttons, popover border |
| `--neutral` | `#cfc4a8` | `#4a6b5c` | Unchanged bars, neutral edge |
| `--strong-bg` | `#e4dbc6` | `#1c3128` | Strong / Healthy pill fill |
| `--gold-bg2` | `#f6ebcd` | `#3a321c` | Gold soft background 2 |
| `--tape` | `#1c1a15` | `#0a1510` | Ticker tape (always dark) |
| `--foot` | `#17262e` | `#0a1510` | Footer (always dark) |
| `--fii` | `#2a78d6` | `#60a5fa` | FII bars |
| `--dii` | `#eda100` | `#fbbf24` | DII bars |
| `--on-accent` | `#fff` | `#0d1b15` | Text on coloured tags (price tag) |
| `--pop` | `#fdfbf6` | `#152820` | Popover / menu background |
| `--healthy` | `#1e4933` | `#9ad9b2` | Healthy pill text |
| `--scrim` | `rgba(20,18,12,.45)` | `rgba(0,0,0,.6)` | Modal backdrop |
| `--hm1` | `#17583b` | `#24935d` | Heatmap tile step 1 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf1` | `#fff` | `#f3fff8` | Text on heatmap step 1 |
| `--hm2` | `#2e7d57` | `#1c7349` | Heatmap tile step 2 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf2` | `#fff` | `#eefaf3` | Text on heatmap step 2 |
| `--hm3` | `#4f9271` | `#185c3d` | Heatmap tile step 3 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf3` | `#fff` | `#dff3e7` | Text on heatmap step 3 |
| `--hm4` | `#b7d3c1` | `#1d4033` | Heatmap tile step 4 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf4` | `#17402c` | `#bfe8cf` | Text on heatmap step 4 |
| `--hm5` | `#e4dbc6` | `#25382f` | Heatmap tile step 5 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf5` | `#4a463b` | `#c3d0c7` | Text on heatmap step 5 |
| `--hm6` | `#efc9c3` | `#46252a` | Heatmap tile step 6 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf6` | `#6b1e18` | `#f7c0c4` | Text on heatmap step 6 |
| `--hm7` | `#cf7368` | `#6e2b31` | Heatmap tile step 7 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf7` | `#fff` | `#ffe3e5` | Text on heatmap step 7 |
| `--hm8` | `#b5473d` | `#923239` | Heatmap tile step 8 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf8` | `#fff` | `#fff` | Text on heatmap step 8 |
| `--hm9` | `#a12e26` | `#b8363e` | Heatmap tile step 9 (1 = up 1.5 %+, 5 = flat, 9 = down 1.5 %+) |
| `--hmf9` | `#fff` | `#fff` | Text on heatmap step 9 |
| `--bg` | `#f5f0e4` | `#173125` | Page background |
| `--surface` | `#fdfbf6` | `#0d1b15` | Cards, tables, panels |
| `--surface-2` | `#efe8d7` | `#14241d` | Inner boxes (cream), table head, chips |
| `--surface-3` | `#efe8d7` | `#1c3128` | Selected / hover fill |
| `--soft` | `#f7f3ea` | `#14241d` | Total rows, soft fills |
| `--border` | `#ddd3bd` | `#254135` | Card and table borders |
| `--border-soft` | `#e9e1cf` | `#1f382d` | Row dividers |
| `--ink` | `#1c1a15` | `#f3eee2` | Main text; active pill fill (light) |
| `--ink-2` | `#4a463b` | `#dce4de` | Secondary text |
| `--muted` | `#5f574a` | `#c3d0c7` | Labels, subtitles |
| `--faint` | `#6a6354` | `#a6b8ad` | Small notes, axis text |
| `--gold` | `#7a5b16` | `#e8c46a` | Section numbers, links, gold text |
| `--gold-2` | `#c9a24e` | `#c6a76a` | Gold fills (setup bar, Ask AI, verdict mixed edge) |
| `--gold-bg` | `#fbf0d4` | `#2c2814` | Gold soft background |
| `--green` | `#1f6b49` | `#4ade80` | Gains, good signs, positive text |
| `--green-2` | `#1f7a55` | `#22764f` | Primary button fill |
| `--green-bg` | `#e8efe6` | `#0f3a2a` | Green soft background |
| `--green-line` | `#a4b49a` | `#2b5a45` | Green soft border |
| `--red` | `#a12e26` | `#fca5a5` | Losses, warnings |
| `--red-2` | `#a12e26` | `#c2343d` | Badge fill |
| `--red-bg` | `#fbe4e4` | `#4a1d24` | Red soft background |
| `--red-line` | `#efc3be` | `#7a3a40` | Red soft border |
| `--amber` | `#8f5400` | `#fdba74` | Average pill / mixed text |
| `--amber-bg` | `rgba(204,122,0,.12)` | `#4a2a12` | Amber soft background |
| `--amber-line` | `rgba(204,122,0,.45)` | `#8a5a2a` | Amber border |
| `--teal` | `#12727a` | `#7cc7d2` | Insight tag |
| `--slate` | `#17262e` | `#0a1510` | Tour popover |
| `--blue` | `#12727a` | `#7cc7d2` | Info text |
| `--blue-bg` | `rgba(18,114,122,.1)` | `#13343a` | Info background |

Dark page background: `#173125` with the live radial glow `radial-gradient(110% 120% at 80% 0%, #5d997f33, #17312500 72%)`. Focus ring: `#7a5b16` light / `#a78bfa` dark. Contrast: every text item passes WCAG AA (4.5:1, 3:1 for large text) in both themes, including popovers, side panels, menus, the expanded view and the busy-week preview (checked with `reference/tests/contrast.py`).

## Type
- Serif (titles, big numbers in the brief, section numbers): `"Source Serif 4 Variable","Source Serif 4",Georgia,serif`.
- Sans (everything else): `"Inter Variable",Inter,system-ui,-apple-system,"Segoe UI",Roboto,sans-serif`.
- Sizes (measured in the preview): body 14 px; section title 26/32 serif 600 (Compact 20/26); section subtitle 13.5 px; top box title 30/36 semibold (phone 24/30); label caps 12 px, 0.07em; table cells 14 px (phone 13), head 12 px 600; small notes 12 px; numbers tabular (`font-variant-numeric: tabular-nums`).

## Shape and spacing
- Card radius 22 px (`--r`), inner boxes 12–14 px, pills 999 px, tags 4–6 px. Shadow `0 1px 2px rgba(28,26,21,.04),0 8px 24px rgba(28,26,21,.06)`.
- Card padding 20 px desktop, 14 px phone (Compact 14/16), card radius 22 px desktop / 14 px phone, gaps 16 px (Compact 10), table cell 10 px vertical × 10 px (equity tab 8, Compact 5).
- Breakpoints: 1000 px (top box wraps), 900 px (2-column layouts stack, phone tabs for alerts rows), 640 px (phone rules: tabs per column, 2×2 summary bars, swipe rows).

## Components (light values; dark uses the same tokens)
- **Score pills** (min 96 px, 24 px tall, 700): Strong `--strong-bg`/`--green` · Healthy `--strong-bg`/`--healthy` · Average `--amber-bg`/`--amber` + `--amber-line` · Weak `--red-bg`/`--red` · Not rated `--surface-2`/`--muted`.
- **Tags** (Sector Pulse states, alert types): Below trend red, Losing steam amber, Bouncing back / Rising together green, Industry teal, Results amber.
- **Info dot**: 17 px, `--surface` fill, 1 px `--gold` border, italic serif "i" 11.5 px; popover `--pop`, 1 px `--border-strong`, radius 12, title 10.5 px gold caps.
- **See all button**: full width, 36 px, 1 px `--border-strong`, radius 11, label + gold arrow.
- **Segments / tabs**: `--surface-2` track, active = `--ink` fill with `--surface` text.
- **Verdict bar**: `--surface-2`, 1 px `--border`, 4 px left edge (`--gold-2` mixed / `--green` good / `--red` warning).
- **Charts**: candles/bars `--green` up / `--red` down; 50-day `--dii` amber, 200-day `--fii` blue; grid lines `--border-soft`; axis text `--faint`; previous close dashed `--faint`; price tag fill green/red with `--on-accent` text. FII `--fii`, DII `--dii`. Dividend bars `--gold`.
- **Heatmap**: 9 steps `--hm1…--hm9` with text `--hmf1…9`; held = 2 px `--ink` ring + dot.
