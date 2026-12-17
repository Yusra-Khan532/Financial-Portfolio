# FinLit Dashboard — UI/UX rework (desktop + phone) — developer pack, 16 Dec 2026

**Two zips** (upload size limit): **Part 1** = all documents, `reference/` (running preview, source, tokens, tests), desktop section screenshots and `screenshots/states/`; **Part 2** = phone section screenshots and `screenshots/full_page/`. Unzip both into the same folder — they fill one `FinLit_Dashboard_dev_pack_16Dec2026/` tree.

Page: **https://finlitventures.com/dashboard**
Approved preview: **`reference/preview/index.html`** — open it in Chrome (double-click). It runs offline and is the exact design: every section, tab, filter, picker, panel, popover, light/dark and Compact/Detailed works there. Build the live page to match it.

## What is in the pack

| File | What it holds |
|---|---|
| `01_Dashboard_page_spec.md` | Full layout, section by section: top box, five figures, section bar, 11 sections, density, themes, layout presets, what is preview-only |
| `02_i_button_texts.md` | Every (i), hover tip, signal popover and the 9 FAQ answers, word for word (122 texts) |
| `03_colours_and_styles.md` | All colour tokens with light and dark values, type, spacing, radii, components, breakpoints |
| `04_data_rules_and_formats.md` | APIs, how every figure is worked out, ranking and limits, formats, remembered choices |
| `05_live_bugs_and_data_fixes.md` | 20 problems found (live scan + review rounds) with the fix, 12 data fixes for the back end |
| `06_acceptance_checklist.md` | What the team checks before verifying |
| `07_market_breadth_and_heatmap_options.md` (+ `.json`) | The complete option lists added to Market breadth (114) and Heatmap (115 + 4 sorts), with keys |
| `screenshots/` | Every section on desktop and phone in light and dark, full pages (incl. Compact and the busy-week preview; Part 2) and 36 open states (tabs, filters, menus, popovers, panels, chart modes, pickers, tour) |
| `reference/preview/index.html` | The running preview (single file) |
| `reference/source/` | The preview split into its parts: `shell.html`, `styles.css`, `data1–4.js` (15 Dec snapshot), `app1–6.js` (logic), `build.sh` (joins them into the single file) — for exact values and behaviour, not drop-in code |
| `reference/design_tokens.css` | Light + dark tokens, ready to paste |
| `reference/tests/` | The scripts used to check the preview (click every control, contrast in both themes, phone overflow, scroll jumps, busy week) |

## Order of work
1. **Tokens and theme switch** (03): put every colour on tokens; `html[data-theme]`; sun/moon button; no flash.
2. **Data/API** (04, 05-B): held vs followed, short names for BSE-only holdings, alert groups, week-ahead feeds, Sensex history, member lists.
3. **Page frame**: top box, five figures, section bar (+ sections panel), side panel component with search and groups, (i) popover component, See-all button.
4. **01 Your money** (summary bar, tabs, picker, All / Equity / Mutual funds / ETFs / Watchlist, signals, movers).
5. **02 Alerts, 03 Week ahead, 04 News** (the list rules).
6. **05 Brief, 06 Market** (chart modes, breadth with all scopes, readings panel, verdict bar).
7. **07 Sectors, 08 Dividends, 09 Flows, 10 Global, 11 Heatmap** (all scopes, sorts, Grid/List).
8. Phone rules, Compact, dark mode pass, FAQ/footer; then `06_acceptance_checklist.md`.

## Key points
- **Lists never lengthen the page:** top few + "See all N →" in the side panel. Limits in 01 §0.
- **No in-place expanding**; tabs and filters only.
- **Names not BSE codes; true minus; Indian grouping; dates on every non-live figure.**
- **Light and dark from the same tokens**; all text passes WCAG AA in both.
- Plain words, no buy/sell wording.

## Preview only (do not build)
"Preview a busy results week" (Customise) and its striped bar; "would open …" toasts; sample portfolio names (Portfolio A · Upstox …) and the 15 Dec snapshot numbers.

## Checked in the preview before handover
260 clickable elements on desktop and 228 on phone each clicked from a fresh page — all respond, 0 script errors. Contrast: 0 text items below WCAG AA in light and dark (page, popovers, menus, panels, expanded view, busy week). Phone: nothing outside the screen. Scrolling: 0 backward jumps. Page height: 7,350 px desktop / 11,592 px phone (Detailed); busy week +5 % desktop.
