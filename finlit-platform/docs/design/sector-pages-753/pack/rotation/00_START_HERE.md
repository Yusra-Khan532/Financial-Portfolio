# FinLit Sector Rotation (/sectors/rotation): UI/UX rework (desktop, tablet, phone; light and dark): developer pack, 17 Dec 2026

Unzip and open this file first. Everything sits in one `FinLit_SectorRotation_dev_pack_17Dec2026/` folder.
**The other page, Sector Pulse (/sectors), has its own pack: `FinLit_SectorPulse_dev_pack_17Dec2026.zip`.** Both pages share one page frame, one stylesheet and one data model, so the two packs carry the same `03`, `04`, `06` and `reference/` files. Build them together.

**Goal:** after the update, the live page must look the same as the approved preview, section by section, at every width, in light and dark. Only the data date may differ.

Approved preview: **`reference/preview/index.html`**. Open it in Chrome (double-click; it runs offline; fonts load from jsDelivr when online). It is the exact design: every section, tab, chip, sort, expander, drawer, guide, alert window, the Find box, the floating table header, light / dark and the phone and tablet layouts work there.

## What is in the pack
| File | What it holds |
|---|---|
| `01_Sector_Rotation_page_spec.md` | Page frame (header, section bar, cards, tables, drawers, guide, alerts) and every section, tab and view of Sector Rotation, with sizes, limits and phone / tablet rules |
| `02_info_texts_and_labels.md` | Every heading, subtitle, (i) text, column name, chip, key, note and button, word for word; the state, box, peer and score labels; the guide window |
| `03_colours_and_styles.md` | Tokens (light + dark), state / box / zone colours, type, components, spacing, the widths where the layout changes |
| `03b_computed_style_reference.md` | Measured values of 61 parts of the page (font, size, padding, radius, colour) at 1440 light, 1440 dark and 390 px |
| `04_data_rules_and_formats.md` | How every figure is worked out: counted stocks, states, **one box rule**, ranks, may-change, both-pages zones, results read-together, peers, scores, your shares, formats, the URL |
| `05_live_faults_and_fixes.md` | What is wrong on the live pages today (data, wording, layout, phone, dark) and every fault found and fixed in the preview passes |
| `06_acceptance_checklist.md` | The same-to-same check the team runs before marking the task done |
| `screenshots/` | desktop_light (every section, tab and opened state), desktop_dark, phone_light, phone_dark, tablet_768, laptop_1280 |
| `reference/preview/index.html` | The running preview (one file, both pages) |
| `reference/source/` | The preview in parts: `shell.html`, `style.css` (the stylesheet to take over), `app1.js` (rules, data model, shared parts), `app2.js` (Sector Pulse sections), `app3.js` (Sector Rotation sections), `app4.js` (full tables, page frame, drawers, guide, events), `data*.json` (15–16 Dec snapshot), `build.sh` (joins them into index.html) |
| `reference/design_tokens.css` | Light + dark tokens, ready to paste |
| `reference/tests/` | `compare_live.py` (live vs preview, value by value, with side-by-side screenshots), `sweep.py`, `layout.py`, `crawl.py`, `multi.py` and a README |

## How to get the same look (important)
1. **Take the stylesheet over, do not re-type it.** Use `reference/source/style.css` for both pages, scoped under one wrapper class, and keep its rule order (later rules override earlier ones on purpose).
2. **Keep the preview's class names and `data-` attributes** (`.card.sec`, `.sht`, `.chip`, `.tbl`, `.pill`, `.mx-c`, `data-l` labels for phone cards …). The CSS depends on them, and so does `compare_live.py`.
3. **Copy every text from `02`**, not from the live page.
4. **Work the figures out with the rules in `04`.** Every section must agree with every other section (box, weeks in box, changed this week, ranks, counts).
5. **Check with `06`:** run `compare_live.py` at 1440, 1280, 1024 and 390 px in light and dark until it reports 0 differences, then compare the side-by-side screenshots by eye.

## Order of work
1. Tokens + dark mode (03); the stylesheet, scoped.
2. Data / API fixes (05 part 1 · A; 04 §1, §3, §12): duplicate CHEMICALS, counts, the bounce date, Friday week labels, one box rule, one batched endpoint.
3. Page frame (01 §0): header card (one meta line), controls row, Find, ⋯ menu, sticky section bar with no gap, section cards, floating table header, sideways-scroll hint.
4. Sections in order (01 §2 onwards), each in Sectors and Industries view.
5. Full table view (01 §8): key figures, all columns, opened rows with their tabs and "3 things to know".
6. Drawers, guide, alerts.
7. Tablet (641–1000 px) and phone (≤ 640 px) rules; dark-mode pass.
8. Acceptance checklist (06).

## Key points
- **Price checks matrix:** the Sector Rotation axis is on top (axis, group labels, box pills), the Sector Pulse axis on the left.
- **One box rule** for Sector Rotation everywhere (6-month and last-month return against the average); the live labels disagree with their own definition today.
- **Lists stay short:** fixed rows + "Show all N"; never "+1 more"; an empty group is one slim line.
- **Nothing splits or gets cut:** labels stay with their controls, the (i) stays with the last word, pills stay on one line from 1346 px, company names wrap instead of being cut.
- **Centred numbers, pills and rings;** rows line up (rings, bars, this-week squares).
- Company names, not tickers (tickers only in the Sub-industries tab's Best / Weakest, with the name on hover). True minus; Indian grouping; "of every 100".
- Plain words, no buy / sell wording; "not a recommendation" notes stay.

## Preview only (do not build)
The 15 Dec 2026 snapshot numbers, the sample portfolio and watchlist, "would open…" toasts, and the page behind the content (site header, side rail, ticker tape, footer are copies of the live site for context).

## Checked in the preview before handover
- `sweep.py` (every state, tab, chip, expander, sort, drawer, guide, alerts) at 1440, 1024, 900, 768 and 390 px, light and dark: **0 script errors**, no overflow, no overlap, nothing under 10.5 px, every sort changes the order (one-row groups excepted).
- `layout.py` at 1440, 1280, 1024, 768 and 390 px: no label split from its control and no orphan items at 1280 px and wider.
- `crawl.py`: every clickable element responds, 0 errors. Every opened row checked in both views at 1440 and 390 px.
- Visual review of every section, tab and opened state at 1440, 1280, 1024, 768 and 390 px in light and dark.
