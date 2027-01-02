# Task #752: News & filings developer pack (Chinmay Jain, 17 Dec 2026)

The pack is kept as given in `pack/` (FinLit_News_Filings_Developer_Pack.zip, workspace attachment 822, sha256
ce03e5d6700500133633c4f6ea3e0564788ec1901f4df705ea3112e891d61f35). Every line of the task and of the pack's instructions is below, word for word,
with how it is done and its evidence. A point without evidence is not done.

## A. The task, word for word

- [x] **A-1** "I'm attaching the developer pack zip for FinLit's "News & filings" page. Please start with README.md, then read 01_PROMPT_AND_BRIEF.md, 02_UI_SPEC.md and 03_DATA_AND_LOGIC.md in that order."
- [x] **A-2** "Build the page to the exact fonts, colours and grid in 02_UI_SPEC.md (columns: Tone, Company, Filing, Impact, Save, PDF)."
- [x] **A-3** "Light mode is the default, with a dark mode toggle."
- [x] **A-4** "Use extracted/styles.css as it is, build the markup from extracted/markup.html, and port the logic from extracted/logic.js."
  Done: `frontend/scripts/port-news-pack-css.mjs` turns `extracted/styles.css` into `news-filings-752.css` rule for rule, only scoped to the page (`:is(#content.nf752,#nf752-layer)`) and with the site's style rules applied mechanically (font sizes and colours as variables, `.top` → `.nftop`, `.btn.on` → `aria-pressed`); `desk752.test.ts` proves the file is exactly the generator's output. The markup and `logic.js` are ported to React in `NewsFilingsPage.tsx` and `desk.ts`.
- [x] **A-5** "source/Main.dc.html is only a pixel reference and won't open as a normal web page."
- [x] **A-6** "Replace data/sample-filings.json with the real filings API."
  Done: `GET /api/filings/desk?range=7|30|90` (every filing's facets, one query) and `GET /api/filings/items?ids=` (the words of the rows on screen, at most 60 a call); no sample file is shipped.
- [x] **A-7** "Two things to watch: there is no data for 30D/90D yet, and all chip counts should come from one query."
  Done: F-3 and F-4.

## B. README, "Read this before you build", word for word

- [x] **B-1** "30D and 90D are controls only. The sample holds just 7–13 Dec, so they show a note. A real build needs 30/90 days of filings."
- [x] **B-2** "The topic chips and the heat map show the whole week's exchange volume (for example "All topics 860"), while Impact and Tone chips count only the loaded sample (120). In production all counts must come from one query. Details in `03`, section 10."
- [x] **B-3** "`logic.js` still holds some code from earlier versions that the final page does not show (price-move data `MOVE`, bulk/block deals `DEALS`, `ACTIVE`, `CLIENTS`, `STORY`). It is safe to delete. List in `03`, section 11."
- [x] **B-4** "Dark mode was kept from the earlier approved version and was not re-inspected after the final cream restyle. Check it once in your build."
  Done: every view checked in dark at 1440, 1024, 768 and 390 (section G).
- [x] **B-5** "Filings are the companies' own exchange filings. The page says "Information only, not investment advice"; keep that footer."

## C. 01, the clean prompt, word for word

- [x] **C-1** "Build FinLit's **News & filings** page as one screen that merges the old "News & filings" page and the "News sentiment" page."
- [x] **C-2** "**Purpose.** Show exchange filings for Indian listed companies, each with an **impact** level (High / Medium / Low) and a **tone of the wording** (Neutral–negative / Neutral / Neutral–positive / Not scored), so a reader can tell in seconds which filings matter."
- [x] **C-3** "**Look.** Use the same cream page background and teal accent as FinLit's stock-screener pages. Light mode is the default; dark mode is a toggle. Headings are bold (Source Serif 4, weight 800). Body is Inter. The page must feel simple, with little text, clear column structure and light motion."
- [x] **C-4** "1. Boxed rounded header: logo, breadcrumb, "Updated" stamp, "Live · N new" pill, theme toggle, "Play digest" button."
  Done, with F-5 (no text logo under the site's logo).
- [x] **C-5** "2. Title block: "News & filings", one-line subtitle, "Saved" switch and "Alerts for My names" button."
- [x] **C-6** "3. One filter card: search; Period 7D/30D/90D; Order (Newest first / Important first); a "More" drop box (hidden at first) holding quick views, day pills, switches, row density and the "Surprise me" dice; then Impact chips, Tone chips, and a Topic chip row. Chips carry live counts and use the colour of what they filter."
- [x] **C-7** "4. Workspace in two parts. **The feed** (left, wide): table with columns **Tone · Company · Filing · Impact · Save · PDF**, grouped by day. **Reader pane** (right, 400 px, sticky): the selected filing with tone gauge, "In plain words", more filings from that company, and buttons View PDF / Save for later / Mark read."
- [x] **C-8** "5. Three cards: **Filing pulse** (topic × weekday heat map), **Decode the filing** (6-question quiz with streak), **My names** (watchlist companies with filing counts)."
- [x] **C-9** "6. Footer line: information only, not investment advice."
- [x] **C-10** "**Rules.** Bookmark and View PDF are direct buttons in each row (no action menu, no "since filing" price column, no bulk/block deals). Routine filings are hidden by default with a "show" link per day. Hovering the Impact badge explains the level. Everything must work with the keyboard."
- [x] **C-11** 01 §C, the decisions table (tone first, no price move, no bulk/block deals, direct buttons, filters in a top bar, 7D/30D/90D, More closed, cream and teal light default, serif 800, ticker / header search / progress ring / "How the feed is sorted" removed, Decode the filing and Surprise me kept): each applied as written.
- [x] **C-12** 01 §D, the four open questions: answered by the decisions in section F below.
  Done: F-6 to F-9.

## D. 02, UI spec: every section

- [x] **D-1** §1 Page frame: 1440 px design width, fluid; `--bg`; Inter 13 px / 1.5; `.num` tabular figures; cards 16 px, `--panel`, 1 px `--line`, `--sh` on lift; 16 px gaps.
- [x] **D-2** §2 Fonts: title Source Serif 4 800 42 px / 1.08, −0.02em (24 px on phones); card titles serif 800 (`.h2`); reader title serif 800 22 px; the rest Inter 400–700, 10–15 px; small-caps labels Inter 600 10–10.5 px uppercase 0.07em; the 64 × 5 px accent bar that grows in.
- [x] **D-3** §3 Colour tokens, light and dark, every row of the table; impact never by colour alone (1/2/3 bars + the word).
- [x] **D-4** §4 Header: sticky boxed card; breadcrumb pill "Results, IPO & news / News & filings", "Updated · {date}", "Live · N new", theme toggle, **Play digest**; breadcrumb and Updated hide below 1100 px.
  Done, with F-14: the breadcrumb hides at 1100 px and below; "Updated" stays, so the boxed header is never empty.
- [x] **D-5** §5 Title block: H1, accent bar, one-line subtitle (15 px, max 560 px); **Saved** switch with count, **Alerts for My names**.
- [x] **D-6** §6 Filter card f1 (search max 360 px · Period · Order · More ▾), f2 (Impact chips · Tone chips, side by side, wrapping, no divider), f3 (Topic chips, one sideways-scrolling row), the More panel (closed on load: Quick views, day pills, the switches, row density, Surprise me). Chips: pill, dot, label, bold count; off = tinted band in `--bc`, on = solid with `--accTx` and a lift; counts live. Actives bar with removable pills and **Clear all**. Period note for 30D/90D.
- [x] **D-7** §7 The feed: toolbar ("The feed", "N filings match", the tone tape: one bar per filing, taller for negative/positive, short neutral, shortest not scored, non-matching at 16 %, a click opens it); the new-filings pill; sticky column header `124px 124px minmax(0,1fr) 88px 44px 66px`, gap 10, padding 9 × 14, `--thead`, 10.5 px uppercase; the six columns as in the table; day bars ("Yesterday · Sun, 13 Dec", count, "N worth a look", "N routine hidden · show", "Mark day read"), sticky under the column header; rows: 3 px purple stripe on High, selected tint + teal stripe, read dimmed, fade-up in sequence; each day 6 rows, then "Show 10 more · N left" and "Load the next 50 of N".
- [x] **D-8** §8 Reader pane: 400 px, sticky at top 112 px, max 820 px, scrolls inside; "READER · 1 OF N" with arrows; tile, name, symbol · when; serif title; topic chip + impact chip; Tone of the wording card (gauge 17/50/83 %, one-line explanation); In plain words; More from {company}; View PDF (solid) / Save for later / Mark read. Below 1280 px under the feed, full width, not sticky.
- [x] **D-9** §9 Bottom cards `1.15fr 1fr 1fr`, gap 16 (one column below 1280): Filing pulse (grid `112px repeat(7,1fr) 40px`, gap 4; 6 groups × Mon–Sun + week; shade = count / busiest; `peak` ring; labels wrap to two lines; a click filters group + day); Decode the filing (real headline, 3 answers, instant right/wrong with a reason, streak, 6 questions); My names (filing counts, "Busy this week · add one").
- [x] **D-10** §10 Motion: rowIn, fadeUp, grow, ring2, pulse/ping, pop, shim, tk/tkIn; 160–400 ms, `cubic-bezier(.2,.8,.2,1)`; the `prefers-reduced-motion: reduce` block kept.
- [x] **D-11** §11 Responsive: ≤1280 reader under the feed, bottom cards stacked; ≤1100 column header hidden, rows reflow (Impact under the headline), breadcrumb and Updated hidden; ≤900 two-column grids to one; ≤720 topic chips scroll, heat-map labels 96 px, week column hidden, day bars not sticky, title 24 px.
  Done, with F-13 (the rows become cards at 720 px and below) and F-14. The sticky parts do not stick below about 1024 px: that is the site's own page frame (its body scrolls), the same on every page, not this page.
- [x] **D-12** §12 Accessibility: chips and switches are buttons with `aria-pressed`; rows have an `aria-label` (company, headline, read state); heat cells a full label; icon-only buttons `aria-label`; tooltips `role="tooltip"`; tab order follows reading order; no global key handler.
- [x] **D-13** §13 The audit's 11 findings: the fixed ones stay fixed (heat labels wrap, `peak` not `top`, no lone divider, `--g4`/`--g5` contrast); #9 (counts) closed by F-3; #10 ("–" for not scored); #11 dark mode and < 1100 px checked in this build.
- [x] **D-14** §14 Build checklist, each line: title serif 800 42 px with the bar; token colours light and dark; the grid `124 124 1fr 88 44 66`, gap 10, `--thead`; impact readable without colour; More closed on load, counts live; reader sticky 400 px, drops below 1280; heat labels wrap, never cut; reduced motion; footer disclaimer.

## E. 03, data and logic: every section

- [x] **E-1** §1 The filing record (`id, d, sym, co, t, orig, tp, cat, tone, lv, res`) built from the real API.
- [x] **E-2** §2 `impactOf`: key → High; rtn → Low; else Medium if tp ∈ {results, orders, deals, capital, legal, rating}, otherwise Low; the three `IMPN` explanations, on hover and in the reader; the three labels kept.
- [x] **E-3** §3 Tone: pos "Neutral–positive", neu "Neutral", neg "Neutral–negative"; routine and unscored "Not scored"; gauge 17/50/83 %; "describes the words, not the share" kept.
- [x] **E-4** §4 11 topics in 6 groups, as the table.
- [x] **E-5** §5 `okF`: the ten filters (search, group, day, impact, tone, hide routine (default on), worth a look only, My names, one company, saved only); quick views (`PRE`); Clear all → `TDEF`; chip counts by `nOf(overrides)`, the other filters kept.
- [x] **E-6** §6 Sorting newest first / important first; group by company; per day 6 rows, +10, load the next 50; routine counted in "N routine hidden · show".
- [x] **E-7** §7 Period 7/30/90: real filings for the range, day groups beyond 7, paging per day.
- [x] **E-8** §8 Reader: `sel` starts on the first `key` filing of the latest day; opening a row marks it read; arrows move through the filtered list; View PDF opens the exchange original in a new tab; Save for later; Mark read / unread; "In plain words" `MEANS[cat]` then `TOPIC_MEANS[tp]`.
- [x] **E-9** §9 Filing pulse maths (opacity 0.12 + 0.88 × n / max, empty 0.04); Decode the filing (`QUIZ`, `qi, qp, qr, qs, qb, qdone`, 6 questions, one answer each); My names (`mine` filter, add chips); Surprise me (650 ms dice, an unread High filing not the current one, else any High); Live · N new (the pill; a click shows the new filings at once).
- [x] **E-10** §10 Known gaps: 1 one query for every count; 2 day headers label the loaded part ("6 of 27"); 3 30D/90D data; 4 Saved / Read / My names persisted; 5 Alerts and Play digest given behaviour; 6 impact derived (kept, see F-6).
- [x] **E-11** §11 Deleted: `MOVE`, `mvOf`, `DEALS`, `DEAL_DAYS`, `DSUM`, `ACTIVE`, `CLIENTS`, `STORY`, `tkPause` and the ticker; no `mv*` fields.
- [x] **E-12** §12 The API: items + counts (each chip's count with every filter but its own dimension) + day totals; filters range, day, impact, tone, group, q, hide routine, sort, cursor.
- [x] **E-13** §13 The eight test cases, each as a test (with live data instead of the sample: "one filing (Maruti Suzuki)" and the My names list become the live equivalents).
  Done: `news752.test.tsx`, "the pack's eight test cases (03 §13)", one test each, on a live-like list ("one filing (Maruti Suzuki)" becomes the one Neutral–positive filing; My names is the watchlist).

## F. Decisions (decided, not asked: the owner's rule of 18 Nov 2026; the team checks)

- **F-1 One page.** /news is the merged page. The server answers /timeline with 301 to /news, and /timeline/SYMBOL with 301 to /news?co=SYMBOL&range=90 (the pack's one-company filter `coF`, over 90 days, which is closer to the old page's two years than 7 days), the query kept; a made-up symbol is still a 404. With `co=` the company's own filings section (the old News sentiments company view, `CompanySection`) shows below the page, so its two-year history with tone is not lost. The side menu, the phone menu, the footer, the landing page's tool list and the site search lose "News sentiments" as a separate page; its search words find /news. Why: the brief's first request ("user confuse") and C-1.
- **F-2 Bulk & block deals and Market news.** The pack takes bulk and block deals off this page (01 §C, C-10). They are not deleted: task #751 (merged on main while this task was built) gave them their own page, /markets/block-bulk-deals, and /deals forwards there. /news?desk=deals forwards there too, filters kept (`dealsRedirectTo`), and that page now loads the action-button styles it used to get from the old /news page. The deals questions and answers moved with them (FAQ "Block and Bulk Deals", section Markets). The Market news desk (the News Journal) already has its own page, /news/journal; /news?desk=news forwards there.
- **F-3 One query for every count (A-7, B-2, E-10.1, E-12).** A new public endpoint gives, for the chosen period, every filing's facets (day, topic, impact level, tone, company), read in one database query and kept a minute for everyone (the same for every visitor). Every chip count, quick-view count, day total, routine count, heat-map cell and My names count is worked out from that one list with the pack's own `nOf` rule, so they always agree with each other and with the list. The level rules move to the server word for word (a shared test proves the server and the page give the same level for the same filing).
- **F-4 30D and 90D (A-7, B-1, E-7).** The filings store holds more than 90 days (measured live on 18 Dec: 5,584 filings from 18 Nov, 18,003 from 19 Oct, 17,258 more from 19 Sep to 19 Oct). 30D and 90D are real: day groups for every day of the period, loaded as the reader scrolls, each paged by 50. The sample-only note (`rangeMsg`) is not shown because the data exists.
- **F-5 The header (C-4, D-4, A-3).** The page sits under the site's own header, which already has the FinLit logo, the search and the theme switch. The pack's boxed header keeps the breadcrumb, Updated, Live · N new, its theme toggle (the same switch as the site's, so both stay in step) and Play digest; it leaves out the text "FinLit" logo, which would repeat the logo just above it (the pack's logo is placeholder text, not the brand lockup).
- **F-6 Impact (E-2, 01 §D).** FinLit has no separate impact score, so `impactOf` is used exactly as the pack gives it, with its three labels and the hover line "Based on the type of filing, not on this company or a price call."
- **F-7 Tone for every filing? (01 §D 2).** Tone comes from the site's sentiment job. A routine filing is never scored (as now). A filing not read yet says "–" with its reason on hover (task #736's "Not scored" reasons).
- **F-8 Saved, Read, My names (01 §D 3, E-10.4).** Kept in this browser, as the site does today for this page. My names starts from the visitor's watchlist and portfolio companies.
- **F-9 Alerts for My names and Play digest (01 §D 4, E-10.5).** Alerts for My names opens the site's alerts page for filings. Play digest opens the pack's "Catch me up" (the week's five filings worth a look), which the markup already has.
- **F-10 Not shown from the old pages.** The ticker, the read ring, "How the feed is sorted", the week tiles, the deals snapshot, the tone tiles and the long tone-scale text go (01 §C "reduce content"). The page's questions and answers ("Questions about this page") stay below the page, as on every page of the site. On 1 Jan 2027 task #751 E3 put the tone scale card back, under the title, with Hide (`newsFilings/ToneScale751.tsx`).

- **F-11 One tone scale (found in Step 1).** The two old pages disagreed: News & filings read the tone from the sentiment bands (±0.1) and dropped "clearly negative" to no tone at all, while News sentiments and the company report use the site's tone scale (`newsSentiments/tone.ts`, a score above +0.25 is Neutral–positive, below −0.25 Neutral–negative). The merged page uses the one scale, in the page and on the server, so a label means the same everywhere. "Worth a look because of its wording" follows the same scale (a filing whose tone is Neutral–positive or Neutral–negative), so a clearly negative filing is no longer missed.

- **F-12 The reader keeps what members already have.** Besides the pack's tone gauge and "In plain words", the reader keeps task #737's "In brief" (a fixed template from the filing's own words, labelled "Fixed template, not AI") and task #736's reasons for "Not scored", so nothing shipped earlier is lost in the merge.
- **F-13 Rows on a phone (found in the 390 px check).** The pack's six-column grid needs about 560 px; at 390 px it overflowed the screen by 143 px. At 720 px and below each row becomes a card: company, Save and PDF on the first line, the headline under it, tone and impact on the last line; the column header is hidden there. From 768 px up the pack's grid fits as drawn.
- **F-14 The boxed header at 1100 px and below.** The pack hides the breadcrumb and "Updated" there, which left the box with only buttons. "Updated" stays at the left; the theme switch and Play digest sit at the right. Below 480 px Play digest shows its icon only (its name stays as the button's label), so the box keeps one line.
- **F-15 The tone tape fits its width.** The pack draws up to 120 bars at least 2 px wide with 2 px gaps, which overflowed narrow screens. The tape now shows as many of the newest filings as fit (measured, 20 to 120), and its title says how many.
- **F-16 Small fixes found in the checks.** A space before every count in chips and switches, so a screen reader does not read "business118"; headlines that end in "…" are cut at 140 characters when the exchange sends them, not by this page; the landing page's "News sentiments" tool opens /news; the crawler text of /news describes the merged page and /timeline left the sitemap (`docs/search-growth/PROGRESS.md`, 18 Dec 2026).

## G. Evidence

| What | How | Result |
|---|---|---|
| Server: the facets and items endpoints, one tone scale, impact rule, the pack's 144 sample filings get the pack's own level | `backend/tests/test_filings_desk752.py` | 8 passed |
| Server: the page and the server give the same headline, tone, level and impact | `test_filings_desk752.py` + `desk752.test.ts` (shared cases) | passed |
| Server: /timeline and /timeline/SYMBOL answer 301 (query kept), a made-up symbol 404, /timeline not in the sitemap | `test_seo.py::test_the_company_timeline_is_part_of_news_and_filings`, `test_seo_values_662.py::test_a_company_news_sentiments_address_opens_news_and_filings_for_that_company` | passed |
| Backend tests around the change (seo, web, filings, feed, sentiment) | pytest on Postgres 16 | 1,565 passed; the 3 that fail fail on main too (services this container lacks) |
| The stylesheet is the pack's, as it is | `desk752.test.ts` (file equals the generator's output) | passed |
| The pack's logic: okF, nOf, quick views, impactOf, days, the pulse, catch me up | `desk752.test.ts` | passed |
| The page on the API: one desk call, items in batches of 60 or fewer, no old feed calls; names; routine hidden and counted; reader with In brief; Save kept; range in the address; disclaimer; the old addresses | `news752.test.tsx` | 9 passed |
| The pack's eight test cases (03 §13) | `news752.test.tsx` | 8 passed |
| Every other page test (menus, search, FAQs, landing, styles rules) | `npx vitest run` | all passed (1,145 files before the last edits; the page, styles and News sentiments folders re-run after: 102 files, 833 tests) |
| Types, lint, build | `tsc --noEmit`, `npm run lint`, `npm run build` | 0 errors; 49 warnings (cap 60); built |
| 1440, 1024, 768, 390 px, light and dark | headless Chromium on the built page with saved live data | 0 sideways overflow, no page errors, at every width and theme |
| More, Play digest, bottom cards, pulse drill-down | the same browser, 1440 light and 390 dark | worked; 0 overflow; no errors |
| Text: doubled words, plurals, glued counts | the same browser, page text | none (the one "Medium Medium" is the impact chip plus its tooltip, two elements) |
| Live | `/api/health` version, then /news, /timeline/TCS (301), /news?desk=deals, as a visitor | after the deploy (the pull request and the workspace note) |

## H. The live check of 2 Jan 2027 (taken over by Claude; #1761 had been merged on 18 Dec with no live check)

Every point of sections A to E was checked again on https://finlitventures.com/news as a visitor, at 1440, 1270, 1200, 1090, 890, 710, 470 and 390 px,
light and dark, and with reduced motion. As well as each point, every declaration inside the pack's `max-width` blocks was compared with what the
browser applies just inside its breakpoint. Passed as built: the title (Source Serif 4 800, 42 px, the bar), the feed grid `124px 124px 1fr 88px 44px
66px` with gap 10, More closed on load, every count from the one list (High: the tone chips count again), 30D and 90D on real filings (9,882 and 32,142),
the 400 px sticky reader, Save with its toast, the impact hover, the pulse drill-down, the old addresses, reduced motion, the disclaimer, no page
errors and no sideways scroll. Found and fixed (the pack's own small-screen rules lose to later rules of the same pack stylesheet, which stays as it
is, so each is put back in `news-filings-752-site.css` with the pack's value):

- [x] **H-1** 02 §2 and §11 "title 24 px" at 720 px and below: it stayed 42 px (`.top .h1` comes later than the phone `.h1`). Now 24 px.
- [x] **H-2** 02 §11 "heat-map labels 96 px, week column hidden" and §14 "heat-map labels wrap": on a phone the week cells were hidden but their
  grid track was not (`.botc .hm` and a later `.hm` kept 9 tracks), so every cell moved one place along its row and the labels were cut in a 30 px
  track. Now the pack's phone grid, `96px repeat(7,minmax(0,1fr))`, and 11 px labels.
- [x] **H-3** 02 §8 "below 1280 px under the feed, full width, not sticky": it was, but still capped at about 711 px with its own scrollbar. Now full length.
- [x] **H-4** 02 §11 "day bars not sticky" at 720 px and below: they kept `position: sticky`. Now static. The boxed header's row takes its height from
  its content there (the pack's `height: auto`).
- [x] **H-5** 02 §9 "6 questions": Decode the filing dropped a kind with no filing that week (4 of 6 on 2 Jan). A kind with no filing in the period is
  now asked on the pack's own filing of that kind (a real exchange filing of 9 to 11 Dec 2026, from the pack's QUIZ), labelled "An example: filed by
  {company} on {date}", never "this week". Upgrade: the period's own filings come first, the examples after them.
- Not changed, as recorded in F-13: from 768 px up the six-column grid and its column header stay (the pack hides the header and reflows the rows at
  1100 px; the grid fits there).

| What | How | Result |
|---|---|---|
| H-1 to H-4, the rules | `desk752.test.ts` "the pack's small-screen rules hold on the live page" | fails on main, passes |
| H-5 | `news752.test.tsx` "Decode the filing always has its six questions" | fails on main, passes |
| All page tests | `npx vitest run` | 1,277 files, 11,365 passed (1 skipped, as before) |
| Types, lint, UI check, build | `tsc --noEmit`, `npm run lint`, `scripts/check-ui.mjs`, `npm run build` | 0 errors; 54 warnings (cap 60); OK; built |
| The built page on the live API, 1440 and 390, light and dark | headless Chromium; the same breakpoint scan | title 42 / 24 px; heat map 9 / 8 tracks; reader static, full length below 1280; day bars static on a phone; quiz 1 of 6; 0 overflow; no errors |

