# 02 · UI spec

All values below come from `extracted/styles.css` and `extracted/markup.html`. If a value here and the CSS ever disagree, the CSS wins.

## 1. Page frame

- Design width **1440 px**, fluid. Page background is the theme `--bg` (cream in light mode).
- Base text: **Inter 13 px / 1.5**, antialiased. Numbers use the class `.num` (tabular figures).
- Cards are rounded **16 px**, filled with `--panel`, 1 px `--line` border, soft shadow `--sh` on lift.
- Section gap between cards: 16 px (bottom row uses `gap:16px`).

## 2. Fonts

| Use | Font | Weight | Size |
|---|---|---|---|
| Page title "News & filings" | Source Serif 4 | 800 | 42 px / 1.08, letter-spacing −0.02em, 24 px on phones |
| Card titles (h2/h3) e.g. "The feed", "Filing pulse" | Source Serif 4 | 800 | per class `.h2` |
| Reader title | Source Serif 4 | 800 | 22 px |
| Everything else | Inter | 400 / 500 / 600 / 700 | 10 px to 15 px |
| Small caps labels (`.lbl`, column heads) | Inter | 600 | 10 – 10.5 px, uppercase, letter-spacing 0.07em |

Google Fonts link (see `extracted/fonts.html`): Inter 400–800, Source Serif 4 600–800.
Under the title is a 64 × 5 px accent bar that grows in on load.

## 3. Colour tokens

Set on `.th-light` or `.th-dark` on the root. Components only use the variables.

| Token | Light | Dark | Used for |
|---|---|---|---|
| `--bg` | #F3EEE2 | #10251E | page |
| `--panel` | #FDFBF6 | #142820 | cards |
| `--raise` | #F7F2E6 | #193329 | inner boxes, hover |
| `--thead` | #EFE8D8 | #1b362b | table head, day bars |
| `--line` / `--line2` | #E6DDC8 / #D6CCB6 | #23382d / #30483B | borders |
| `--tx` / `--tx2` / `--tx3` | #1C1A15 / #3F3B31 / #6B665A | #E8F0EA / #A1B5A9 / #7C9486 | text, secondary, muted |
| `--acc` | #0E6471 (teal) | #8FD9B5 | primary actions, selected chips |
| `--accTx` | #FFFFFF | #0b2a1d | text on accent |
| `--pos` / `--neg` / `--warn` | #0F6B3A / #A8342B / #8A5A06 | #39B77C / #E46C6C / #E8B65C | tone and alerts |
| Impact High / Medium / Low | #6D4BD8 / #1D6FA5 / #5F6D65 | #A78BFA / #6CB6E8 / #7C9486 | impact badges and chips |
| Topic groups `--g1`…`--g6` | #0E6471, #2F5A9E, #7D4FA8, #6A4203, #8C2F62, #6B665A | #8FD9B5, #7FB2F0, #C9A2E8, #E8B65C, #F0A6C8, #A1B5A9 | topic dots, heat map |

Contrast: body text and chips meet 4.5:1 on the cream panel. `--g4` and `--g5` were darkened in this pass so the white numbers in the heat map pass.
Impact is never shown by colour alone: the badge also carries 1 / 2 / 3 bars and the words High / Medium / Low.

## 4. Header (boxed, rounded)

Sticky card at the top. Left to right: **FinLit** logo, breadcrumb pill "Results, IPO & news / News & filings", then on the right "Updated · 13 Dec", "Live · 3 new" pill, theme toggle (moon), **Play digest** (solid accent button). The breadcrumb and Updated stamp hide below 1100 px.

## 5. Title block

H1, accent bar, one-line subtitle (15 px, max width 560 px). On the right: **Saved** switch with count, **Alerts for My names** button.

## 6. Filter card (one card, three rows + drop box)

| Row | Content |
|---|---|
| f1 | Search box (flex, max 360 px) · **Period** 7D / 30D / 90D segmented control · **Order** Newest first / Important first · **More ▾** |
| f2 | **Impact** chips: All impacts, High, Medium, Low · **Tone of the wording** chips: All tones, Neutral–negative, Neutral, Neutral–positive, Not scored. The two groups sit side by side and wrap under each other when the card is narrow (no divider between them) |
| f3 | **Topic** chips in one horizontally scrolling row |
| More panel | Closed on load. Holds Quick views (Everything, High impact, Results & meetings, Orders & deals, Leaning positive, Leaning negative, My names), day pills (Mon–Sun), switches (hide routine, worth a look only, group by company), row density, and the "Surprise me" dice |

Chips: pill shape, a coloured dot, label, count in bold. Off state is a tinted band in the chip's own colour (`--bc`). On state is solid with `--accTx` text and a small lift. Counts update live with the other filters.
Active filters appear as removable pills in an "actives" bar above the feed, with a **Clear all** link.
Period note: choosing 30D or 90D shows a one-line note that older filings are not loaded (sample only).

## 7. The feed card

- Toolbar: title "The feed", "120 filings match", and a **tone tape**: one thin bar per filing (taller for negative/positive, short for neutral, shortest for not scored). Bars that do not match the filters fade to 16 %. Clicking a bar opens that filing.
- New-filings pill "↑ 3 new filings since you opened" appears under the toolbar.
- **Column header row** (`.colh`), sticky inside the card: grid `124px 124px minmax(0,1fr) 88px 44px 66px`, column gap 10 px, padding 9 × 14 px, background `--thead`, 10.5 px uppercase.

| # | Column | Width | Content |
|---|---|---|---|
| 1 | Tone | 124 px | Tone chip (dot + word), or "–" when not scored |
| 2 | Company | 124 px | Name (wraps to 3 lines max) and symbol/code in muted text |
| 3 | Filing | flex | Plain headline (600), then a topic dot + topic name |
| 4 | Impact | 88 px | Badge with bars and word; hover shows the reason |
| 5 | Save | 44 px | Bookmark icon button |
| 6 | PDF | 66 px | "PDF" button with file icon |

- **Day bars** between groups: "Yesterday · Sun, 13 Dec", filing count, "N worth a look", at right "N routine hidden · show" and "Mark day read". Sticky below the column header.
- Rows: left accent stripe (3 px, purple) on High-impact rows; selected row has a tinted background and teal stripe; read rows are dimmed. Rows fade up in sequence on load.
- Each day shows its first 6 rows, then "Show 10 more · N left" (adds 10 per click) and "Load the next 50 of N".

## 8. Reader pane (right, 400 px)

Sticky at `top: 112px`, max height 820 px, scrolls inside. Contents in order: "READER · 1 OF 120" with previous/next arrows; company tile (two letters), name, symbol · when; serif title; topic chip + impact chip; **Tone of the wording** card (label, value, three-segment gauge with a marker at 17 / 50 / 83 %, one-line explanation); **In plain words** card; "More from {company}" list; footer buttons **View PDF** (solid), **Save for later**, **Mark read**.
Below 1280 px the pane drops under the feed at full width and stops being sticky.

## 9. Bottom cards

Grid `1.15fr 1fr 1fr`, gap 16 px (single column below 1280 px).

1. **Filing pulse**: heat map. Grid `112px repeat(7, 1fr) 40px`, gap 4 px. Rows are the 6 topic groups, columns Mon–Sun plus a week total. Cell shade = count / busiest cell. Busiest cell gets a pulsing ring (class `peak`). Row labels wrap to two lines. Clicking a cell filters the feed to that group and day.
2. **Decode the filing**: headline from a real filing, three answers, instant right/wrong with a one-line reason, streak counter, 6 questions.
3. **My names**: watchlist companies with filing counts, plus "Busy this week · add one" chips.

## 10. Motion

Keyframes in the CSS: `rowIn` (rows, staggered by `nth-of-type`), `fadeUp` (reader), `grow` (title bar), `ring2` (peak cell), `pulse`/`ping` (Live dot), `pop` (chip select), `shim`, `tk`/`tkIn`. Typical duration 160–400 ms, easing `cubic-bezier(.2,.8,.2,1)`. A `prefers-reduced-motion: reduce` block turns all of it off; keep it.

## 11. Responsive rules in the CSS

| Width | Change |
|---|---|
| ≤ 1280 px | Reader pane goes under the feed, full width; bottom cards stack |
| ≤ 1100 px | Column header hidden, rows reflow (Impact moves under the headline); breadcrumb and Updated stamp hidden |
| ≤ 900 px | Two-column grids become one |
| ≤ 720 px | Topic chips scroll sideways; heat map label column 96 px, week column hidden; day bars stop being sticky; title 24 px |

## 12. Accessibility

Chips and switches are real buttons with `aria-pressed`. Rows have an `aria-label` with company, headline and read state. Heat-map cells carry a full label ("Wed 9 Dec · Results & meetings: 52 filings"). Icon-only buttons have `aria-label`. Tooltips are `role="tooltip"`. Tab order follows reading order; nothing uses a global key handler.

## 13. UI/UX audit run before this pack (17 Dec 2026)

Checked on the live build at the 1440 px frame (full page, three screens) and a 1200 px close-up of the top.

| # | Finding | Status |
|---|---|---|
| 1 | Heat-map row labels were cut off ("Results & meeting", "Orders, deals & bu") | **Fixed**: label column 112 px, labels wrap to two lines |
| 2 | Busiest heat cell (Wed, 56) had its number pushed down because the class name `top` collided with the page-header class `.top` | **Fixed**: renamed to `peak` |
| 3 | A lone vertical divider hung after the Impact chips when the Tone group wrapped to the next line | **Fixed**: divider removed, the row gap does the separating |
| 4 | White numbers on two heat-map shades had 2.9:1 contrast | **Fixed**: `--g4` → #6A4203, `--g5` → #8C2F62 |
| 5 | Fonts: serif titles, Inter body, sizes match the table above | Pass |
| 6 | Column header and row cells line up on the six-column grid | Pass |
| 7 | Cards, chips, buttons share the same radii, borders and shadows | Pass |
| 8 | Text-vs-background contrast on the cream panels | Pass (the checker flagged only the heat cell, item 4) |
| 9 | Topic chip counts (e.g. All topics 860) use full-week volume while Impact/Tone counts use the 120 loaded filings | **Open**, data issue, see `03` section 10 |
| 10 | Tone column shows "–" for about a third of rows | By design (routine filings are not scored); consider a softer "Not scored" label if testers read it as a bug |
| 11 | Dark mode and widths below 1100 px | **Not re-inspected** in this pass. The CSS rules exist (section 11); test them in your build |

The checker also reports a "path attribute d" error for the theme icon. That is a placeholder `{{themeIcon}}` in the design tool and does not exist once the icon is real SVG.

## 14. Build checklist

- [ ] Title is Source Serif 4 800 at 42 px with the accent bar
- [ ] Page, panel and border colours match the token table in light and dark
- [ ] Feed grid is exactly `124 124 1fr 88 44 66`, gap 10, head background `--thead`
- [ ] Impact is readable without colour (bars + word)
- [ ] Filter card: More panel closed on load; counts update live
- [ ] Reader is sticky at 400 px and drops below 1280 px
- [ ] Heat-map labels wrap and are never cut
- [ ] Reduced-motion setting disables animation
- [ ] Footer disclaimer present
