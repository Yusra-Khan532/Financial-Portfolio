# FinLit blog: design spec

Everything here is already built in `assets/blog.css` (web) and `assets/pdf.css` (PDF). The values come from `docs/tokens.json`. When you port the blog to the site's framework, keep these exact values. If something needs a size that is not listed, use the nearest token; do not add a new one.

Screenshots of every page at desktop (1440), tablet (768) and mobile (390), plus the interactive states, are in `docs/screenshots/`.

## 1. Foundations

### Colour

| Role | Token | Hex | Used for |
|---|---|---|---|
| Page (light) | `--bg` | #f5f0e4 | Article page background |
| Surface | `--surface` | #fdfbf6 | Cards, panels, inputs, action bar |
| Surface 2 | `--surface-2` | #efe8d7 | Table headers, newsletter box, cream card covers |
| Border | `--border` | #ddd3bd | All 1px borders on light surfaces |
| Text | `--text` | #1c1a15 | Headings |
| Body text | `--text-body` | #2e2b24 | Article paragraphs |
| Secondary text | `--text-2` | #4a463b | Descriptions, dek |
| Tertiary text | `--text-3` | #675f50 | Meta lines, captions, footnotes (5.3:1 on `--bg`) |
| Brand green | `--green` | #1f6b49 | Links, primary buttons, category labels |
| Gold | `--gold` | #c9a24e | Pull-quote rule, pop-over top rule |
| Highlight | `--highlight` | #f6e7bf | Tough-word background |
| Loss | `--loss` | #a12e26 | Negative figures, errors |
| Night | `--night` | #0f1d17 | Header, blog home, "Keep reading" band |
| Night 3 | `--night-3` | #1b3328 | Blog home listing background |
| Forest | `--forest` | #0e3324 | Key-figure panel, dark card covers, footer, feature block |
| Mint | `--mint` | #7fd8a6 | "Start free", buttons on dark, labels on dark |
| Gold on dark | `--gold-on-dark` | #d4b26a | Active nav underline, focus ring, reading progress |

Text on dark uses `--on-dark` (#fbfaf6), `--on-dark-2` (#d6e9de) and `--on-dark-3` (#b9d9c6). Every pair passes WCAG AA for its size.

### Type

Two families, both self-hosted in `assets/fonts/` (SIL Open Font License):

- **Source Serif 4** (weight 400 and 500) for headlines, card titles, big figures and pull quotes.
- **Inter** (400, 500, 600, 700) for everything else.

| Token | Size | Line height | Where |
|---|---|---|---|
| `--t-12` | 12px | 1.4–1.6 | Meta, captions, category labels, footnotes, tags |
| `--t-14` | 14px | 1.45–1.6 | Buttons, nav, card descriptions, sidebar, sources |
| `--t-16` | 16px | 1.5–1.6 | UI body, summary list, newsletter copy |
| `--t-18` | 18px | 1.45–1.6 | Hero intro, FAQ questions; default reading size |
| `--t-20` | 20px | 1.35–1.55 | Card titles (serif), article h3 (sans 600), dek |
| `--t-24` | 24px | 1.2–1.45 | Stat figures, feature name, pull quote |
| `--t-32` | 32px | 1.15–1.25 | Section h2 (serif 500), KPI figures |
| `--t-40` | 40px | 1.1 | "From" figure in key-figure blocks |
| `--t-56` | 56px | 1.1 | Page h1 (serif 500, -0.02em) |
| `--t-64` | 64px | 1 | The one big result figure |

The article's paragraphs and list items use `--fs` (default 18px, 15–24px with the A−/A+ buttons, line height 1.7). Nothing else changes size with A−/A+.

Below 640px the display sizes step down: 56→36, 40→28, 64→44, 32→26, 24→20, and reading 18→17.

Rules: headings use `text-wrap: balance`; no all-caps except the "FINLIT BLOG" eyebrow and the hero stack labels, which copy the live site; numbers in tables use tabular figures.

### Space, shape, controls

- **Spacing scale (4-point):** 4, 8, 12, 16, 24, 32, 48, 64, 96 (`--s-1` … `--s-9`). Section spacing is 48 or 64; card padding 24; panel padding 24; gaps between cards 24.
- **Radius:** 4 (highlights, focus), 8 (small buttons, inner tiles), 12 (buttons, inputs, KPI tiles, tables), 16 (cards, panels, action bar), 24 (key-figure panel, newsletter box), pill (chips, tags, tabs).
- **Controls:** every button, input, tab, chip and nav link is 44px tall (`--ctl`). Secondary controls (word tags, "See all", "Was this helpful?" buttons, the type switch inside its frame, the pop-over close) are 36px (`--ctl-sm`). Nothing interactive is smaller, except inline text links.
- **Focus:** 2px `--gold-on-dark` outline, 2px offset, on every focusable element.

### Layout

- **Container:** 1240px content width, 24px gutters (16px below 640px). Logo, headings, cards, footer and legal line all start on the same left edge at every width (checked: 100px at 1440, 24px at 768, 16px at 390).
- **Article grid:** 272px sidebar + 64px gap + 720px reading column. Below 1024px the sidebar is hidden and an "On this page" disclosure appears at the top of the article.
- **Card grid:** `repeat(auto-fill, minmax(300px, 1fr))`, 24px gap: three columns at desktop, two at tablet, one at mobile. A section with fewer articles keeps the same card width.
- **Breakpoints:** 1100px (header collapses into the Menu button), 1024px (article sidebar off, featured card stacks, hero illustration off), 640px (mobile sizes, single-column stats and KPIs, category chips scroll sideways).

## 2. Components

| Component | Class | Spec |
|---|---|---|
| Site header | `.site-header` | 72px, `--night`, sticky. Logo 38px tall. Nav links 44px tall, 14px/600, 12px side padding. Current page: 2px gold underline. Actions: Ask FinLit AI (gold-bordered), Sign in (ghost), Start free (mint). Below 1100px: Menu button opens a full-width panel; Esc closes it. |
| Reading progress | `.progress` | 3px bar under the header on articles, gold fill. |
| Eyebrow | `.eyebrow` | 32px pill, 12px/700, 0.06em tracking, mint on dark. |
| Category chip | `.chip` | 44px pill, 14px/600, 24px side padding. Selected: `--chip-on` background, forest text. |
| Type switch | `.seg` | 4px inset frame, 36px buttons, 8px radius. |
| Search | `.search` | 44px, 320px wide (full width on mobile), 16px text. |
| Featured card | `.featured` | Two columns (figure / text), 16px radius, text panel 48px padding, title 32px serif. Stacks below 1024px. |
| Article card | `.card` | 16px radius, 1px border. Cover 168px (dark, cream or mint) with a 84px line icon; "Report & data" tag top-left. Body 24px padding: category 12px/600 green → title 20px serif → description 14px → optional "why" note (green-soft, 8px radius) → meta 12px pinned to the bottom. Hover: lift 2px + shadow. |
| Breadcrumb | `.crumbs` | 14px, `--text-3`, slash separators. |
| Article pills | `.pill` | 28px, 12px/600. Category = forest/mint; topic = gold-soft/gold-ink. |
| Article h1 | `.a-head h1` | 56px serif 500, max 880px wide. Dek 20px, max 760px. |
| Byline | `.byline` | 44px avatar + name (14px/600) + one meta line (date · read time · sources link). |
| Action bar | `.actions` | 16px radius panel, 12px padding, two groups: Listen (+ speed + note) and Download PDF / Copy link / text size. All 44px pills. Mobile: groups stack. |
| Listen player | `.player` | Appears under the action bar while reading aloud: status, progress track (6px), percentage, Stop. |
| Key-figure panel | `.hero-fig` | Forest, 24px radius, 48px padding. Label 14px mint, "from" 40px, "to" 64px serif, sub-line 14px. Three KPI tiles (12px radius, 32px serif figure, 14px label). Caption strip with sources, 12px. Mobile: KPIs become rows. |
| Sidebar panel | `.panel` | 16px radius, 24px padding, 12px/600 heading. Contents list 14px; current section bold green. Word tags 36px gold pills. Sticky at 96px from the top. |
| In 30 seconds | `.summary` | Surface panel, 16px radius, 16px list. |
| Prose | `.prose` | h2 32px serif, 64px above / 16px below; h3 20px sans 600; paragraphs `--fs`/1.7, 24px apart. |
| Tough word | `.gl` | Highlight background, 2px dotted gold underline, 4px radius. Click/tap opens the pop-over. |
| Word pop-over | `.popover` | 320px, 4px gold top rule, 12px radius, 20px serif term, 16px meaning, glossary link. Opens under the word; Esc or outside click closes; focus moves in and back. |
| Pull quote | `blockquote.pull` | 3px gold left rule, 24px serif. |
| Stat tiles | `.stats` | 12px radius tiles, 24px serif figure (green, or red for a fall), 14px label. |
| Table | `.table-box` | 12px radius frame, caption 14px/600, header row on `--surface-2`, 16px cells, numbers right-aligned. Scrolls sideways on narrow screens. |
| Feature block | `.feature` | Forest, 16px radius, 24px padding: tool name 24px serif, plan pill, description 16px, 2×2 tiles, 44px mint button. Whole block is one link to the tool. |
| FAQ | `.faq details` | Ruled rows, 18px/600 question with +/− marker. |
| Glossary list | `.glossary-list` | Two columns of ruled rows: term 16px/600, meaning 14px. |
| Sources | `.sources` | Numbered, 14px; each item has the id the in-text citation links to (`#src-n`). |
| Helpful | `.helpful` | Panel with two 36px pill buttons; replaced by a thank-you line. |
| Keep reading | `.keep` | Night band, 64px padding, three 44px tabs, card grid. |
| Newsletter | `.news .box` | 24px radius, 48px padding, 44px input + button, inline error/success line. |
| Footer | `.site-footer` | Forest. Brand + tagline, four link columns (14px, 32px rows), legal line 12px with a top rule aligned to the content edge. |

## 3. States

- **Hover:** links darken to `--green-hover`; cards lift 2px with shadow; outlined buttons strengthen their border; chips show a lighter border.
- **Selected:** chips, tabs and the type switch use `--chip-on` with forest text and `aria-selected` / `aria-pressed`.
- **Empty search:** "Nothing matches that yet" with a "Show all articles" button.
- **Errors:** newsletter and listen errors show inline in `--loss`, announced to screen readers.
- **Reduced motion:** smooth scrolling and card lift are off.

## 4. PDF

The PDF is built from `blog/<slug>/pdf.html` (A4 pages laid out by `assets/pdf.js`) and saved by Chromium.

- **Page:** A4, no printer margin; content 16mm from the sides.
- **Page 1 cover:** forest band with logo, category and date tags, 24pt serif title, dek, byline, and a "Read it online" box (QR code + link + "Open on FinLit" button).
- **Pages 2+ header:** 20mm, logo (links to the site), short title, "Read online" button; 1.5pt gold rule.
- **Every page footer:** 13mm, article link, "Information only, not investment advice", "Page X of N".
- **Type:** 8pt captions, 9pt small text and tables, 10.5pt body (1.55), 12pt h3 and pull quote, 16pt h2, 24pt h1 and big figures.
- **Breaking rules:** headings stay with the text after them; paragraphs split between pages at a word, keeping at least two lines on each side; lists and tables split by item or row, repeating the table header; no page ends with a heading.
- **Links:** every link is live (header, footer, citations jump to the sources, sources, QR-code boxes, tool links).
