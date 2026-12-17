# FinLit global search panel — UI/UX rework (desktop + phone) — developer pack, 16 Dec 2026

**One zip** (3.6 MB): unzip it and open this file first. Everything sits in one `FinLit_Search_dev_pack_16Dec2026/` folder.

Where it lives: the search panel that opens from the header search bar (`.flh-search` on desktop, `.flh-find` on phone) on every page of **https://finlitventures.com**.
Approved preview: **`reference/preview/index.html`** — open it in Chrome (double-click). It runs offline and is the exact design: every tab, filter, sort, preview card, recently viewed strip, watchlist star, info tip, light/dark and the phone sheets work there. Build the live panel to match it.

## What is in the pack

| File | What it holds |
|---|---|
| `01_Search_panel_spec.md` | Layout and behaviour: panel size, search box, tabs, filters, results table, empty state (recent searches, recently viewed, holdings, movers), each preview card, phone version, keyboard, sizes that adapt to the panel width |
| `02_info_texts_and_labels.md` | Every info (i) tip, column heading, trend word and its meaning, the 9 trend-alignment labels, empty / no-results / footer texts — word for word |
| `03_colours_and_styles.md` | Colour tokens (light + dark), type sizes, the score ring and trend ring, rows, cards, pills, spacing, layout widths |
| `04_search_ranking_and_data_rules.md` | How results are found and ordered (ticker, name, short form, BSE code, intent words, industry browse), group limits, funds one row per scheme, filters, sorts, remembered lists, APIs and fields |
| `05_live_issues_found.md` | 16 layout and search problems found on the live panel (scan of 16 Dec) with the fix for each, 4 back-end data fixes and 3 wording points to align |
| `06_acceptance_checklist.md` | What the team checks before marking the task done |
| `screenshots/` | 20 desktop states in light and dark, 10 phone states in light and dark, laptop sizes and the current live box size (980 × 728) |
| `reference/preview/index.html` | The running preview (single file) |
| `reference/source/` | The preview in parts: `shell.html`, `style.css`, `app.js` (logic), `d_stocks.js` + `d_more.js` (16 Dec live snapshot), `build.sh` (joins them) — for exact values and behaviour, not drop-in code |
| `reference/design_tokens.css` | Light + dark tokens, ready to paste |
| `reference/tests/` | Scripts used to check the preview: click every control, contrast in both themes, overflow + "every row shows its name", keyboard, preview fits without scrolling |

## Order of work
1. **Tokens + dark mode** (03): every colour on tokens; the panel must be fully opaque in both themes.
2. **Panel frame** (01 §1–3): size rules, search box, tabs with counts, footer with keys + status + "Information only, not advice."; phone full-screen sheet with its own header.
3. **Search logic** (04 §1–4): ranking, intent words, industry browse chip, indices as a result type, funds one row per scheme, ETFs separate from funds.
4. **Results table** (01 §5): table header with info tips, Prism Fundamental ring, short- and long-term trend rings with the score inside and the word underneath, watchlist star on hover, sticky header, top N + "See all".
5. **Preview card** (01 §7) per type: stock, fund, ETF, index, news, page / guide; must fit without scrolling.
6. **Empty state** (01 §4): recent searches + try chips on one line, recently viewed cards (up to 10, arrows), holdings moving most, large companies moving most, jump-to pages.
7. **Filters + sorts** (01 §6, 04 §5): only on the tab they belong to; trend alignment filter.
8. **Phone** (01 §8), then the acceptance checklist (06).

## Key points
- **Prism Fundamental vs technical:** the 0–100 score is "Prism Fundamental" (filings only). The short- and long-term trends are the **technical** view (−100 to +100), always shown apart from it, with the periods "5–20 sessions" and "6–18 months" — same as the Prism report.
- **One price per row**, the same in the list and the preview, with its time.
- **Names, not BSE codes;** BSE-only companies show "BSE" in the second line.
- **Lists never get long:** each group shows its top few and "See all N →" opens that tab.
- **Layout follows the panel's own width, not the screen width** (container queries) — so it stays aligned whatever size the box is built at. Recommended box: up to 1240 × 780.
- **Light and dark from the same tokens;** all text passes WCAG AA in both.

## Preview only (do not build)
"Would open …" toasts (open the real page instead); the 16 Dec snapshot numbers; the sample recently viewed list and times; the two grey (i) dots that explain the preview sample ("This preview holds a 290-company sample…", "In this preview only 24 companies have them…"); the page behind the panel.

## Checked in the preview before handover
513 controls clicked from a fresh page (300 desktop, 213 phone) — all respond, 0 script errors. Contrast: 0 text items below WCAG AA in light and dark at 1440, 1024 and 390 px across 12 states incl. phone sheets. Overflow: nothing outside the panel or outside any card; every row shows its company name at every width. Preview card fits without scrolling for 9 companies and every result type at 1920×1080, 1440×900, 1366×768, 1280×800 and 1024×768. Live box size (980 × 728) checked: names visible, nothing cut.
