# Layout guard

`frontend/e2e/layout_guard.mjs` is a Playwright script that opens the main pages at many widths and fails when a page collapses,
goes blank, scrolls sideways, clips text or throws. It exists because the stock screener once collapsed to a ~40-160 px results
column (black screen) when the saved filter-panel width, the app sidebar and the window width met in the wrong combination.

## Run it

```
cd frontend
npx playwright install chromium        # once
npm run layout-guard                   # builds the demo site, serves it, runs every case; exit 1 on any failure
npm run layout-guard:api               # normal build with /api mocked: the server-side screener (ScreenerPro) and friends
node e2e/layout_guard.mjs http://127.0.0.1:5199 ./out   # against a server you already run
```

Env: `CHROME=/path/to/chrome`, `GUARD_FULL=1` (every width x theme for every storage state), `GUARD_ONLY=screener`
(page-name substring), `GUARD_SHOTS=1` (screenshot every case; failures are always saved as `FAIL-*.png`),
`GUARD_LEGACY=1` (write the pre-versioning bare storage values, to test an older build).

## What it checks

Pages: home, screener, score screener, advanced score screener, fund screener, query builder, stock, prism, compare, portfolio,
holdings, funds, fundamentals, plans, FAQ. Widths 1440 / 1055 / 768 / 390 / 360 in both themes, plus 865, 900, 945, 1000, 1093,
1229, 1366 (Windows display scaling: 1366 at 125% = 1093 CSS px) at device pixel ratio 1 / 1.25 / 1.5.

Per case it fails on: blank page (< 200 px / no text) or the error card showing; horizontal page scroll; a main container
(results card, table box, query results) narrower than 320 px at widths >= 768; text squeezed to one word per line; text sticking
out of its card; a screener without a results table; uncaught page errors or console errors.

Storage states (screener pages): sidebar folded, saved panel width 620 / 0 / absurd, **stale values from an older release**,
**corrupt JSON**, wrong types and a future version. Saved UI state is versioned (`{"v":2,"d":...}`, `src/lib/persist.ts`);
anything else is discarded and the default used.

## When it fails

Open the `FAIL-*.png` named in the output. Typical causes: a fixed-width panel in a flex/grid row without `min-width: 0`, a
grid track in px that does not leave the content a minimum, an item that moves to the wrong track when its sibling is `display:none`.
See the comment above `.scr` in `src/styles/tools.css` for the rules the screener layout follows.

---

# Layout and overlay guards

## Overlay guard (dialogs, menus, drawers, popovers, tips, toasts, trays)

Every floating surface must be **opaque**, sit **above** what it covers and stay **on screen**. Page text must never show through a dialog or tip.

### The rules (one place: `frontend/src/styles/overlay.css`, imported last in `main.tsx`)

- Surfaces paint `--ov-surface` (an opaque colour). Glass/blur is allowed only on top of that colour.
- `--ov-*` tokens are resolved on `:root`. A hero, `.band`, `.report` or `.plan` remaps `--s1/--s2/--s3` to translucent white for its own children; an overlay rendered inside one used to inherit that. This was the see-through "Create new alert" dialog: `.alx-modal { background: var(--s2) }` inside `.band.hero` got `--s2: rgba(255,255,255,.075)` (`finlit.css` `.band`).
- Z-index scale: `--z-header 40 < --z-tray 50 < --z-dropdown 200 < --z-tip 260 < --z-backdrop 300 < --z-modal 310 < --z-drawer 320 < --z-popover 400 < --z-toast 500`. Do not use bare numbers for overlays.
- Dialogs are portalled to `<body>` (`createPortal`). Tips use `lib/floating.ts` (`placeFloating`): below, above, right or left of the anchor, kept inside the viewport, preferring a side that does not cover another button or link.
- `@supports not (backdrop-filter)` and `prefers-reduced-transparency: reduce` fall back to solid colours (machines without GPU acceleration, remote desktops, Windows "transparency effects" off).
- New overlay class: add it to the surface list in `overlay.css`. The unit test fails if a floating rule with a see-through background is not covered.

### Running it

```
cd frontend
VITE_DEMO=1 npm run dev -- --port 5301          # demo mode: no backend, signed in as Gold
npm run overlay-guard -- http://127.0.0.1:5301  # dark + light at 1280, 947, 390
FULL=1 npm run overlay-guard -- http://127.0.0.1:5301   # also 1229/1093/1055/945 px, GPU off, Windows scaling 125% and 150%
```

Environment: `CHROME=/path/to/chrome`, `SHOTS=/dir` (screenshot of every overlay), `ONLY=alert,leadtip`, `THEMES=dark`, `SIZES=1280x800`, `NOGPU=1`.

Per overlay it checks: background alpha is 1 (or an opaque layer under it), the topmost element on a 5x5 grid of the surface belongs to the surface (nothing painted above or visible through it), inside the viewport, a full-viewport backdrop with alpha >= .5 under the surface and above the header (modals, drawers), Esc closes, page scroll is locked and focus is inside (modals), and a tip does not sit on top of another control. Exit code 1 on any failure.

Unit test (no browser): `npx vitest run src/styles/overlay.test.ts`.

## Width guard (task #660, the 13 Dec UI/UX pack: SW-31 / N-16)

`npm run width-guard` (or `node e2e/width_guard.mjs https://finlitventures.com` against the live site) checks that nothing on a page is wider
than the screen, at 360, 375 and 1,440 px, as a visitor and as a Gold member (the Gold-only views get their data from saved examples: the
fictional FinLit Prism report in `src/lib/__fixtures__/prismReport.json` and a full pre-open brief written in the script). It scrolls the whole
page first, then requires `document.documentElement.scrollWidth === clientWidth` and no element's right edge past the screen, unless the element
sits inside a box that scrolls or clips sideways and that box fits. It does not trust `body { overflow-x: hidden }`, which hides a page that is
too wide (the content is cut at the right edge and the phone's bottom-bar "Menu" button is pushed off).

Paths written `a>b` open `a`, then move to `b` inside the app, so `b` is measured with `a`'s style sheets loaded too. That is how the FinLit Prism
bug of 13 Dec was found: the score screener's sheet gave every `.pzs` a flex row, and the report's part sections are `section.pzr-sec.pzs`, so
the report was 545 px wide on a 375 px phone only after a member had opened a screener. Every non-GET call is refused; nothing is written.
Env: `WG_ONLY` (part of a path), `WG_WIDTHS`, `WG_PLANS`, `WG_API` (where a local build's `/api` calls go; default the live site), `WG_OUT`.
It also opens `/dcf` (the result bar a member sees, SW-5) and a Learn sector doc (35-ph1).

## Phone bars guard (task #660: SW-33 with N-09 and GS-2)

`npm run phone-bars` (or `node e2e/phone_bars.mjs https://finlitventures.com`) opens 16 pages as a phone in portrait (375 x 812) and held sideways
(740 x 360), scrolls down like a thumb, and measures the rows of the screen under a fixed or stuck sticky bar; then it scrolls up a little.
Portrait, scrolling down: the bars at the top cover 20% of the screen or less. Sideways, scrolling down: all bars together 30% or less, and no two
tool bars stacked. Scrolling up: the site header is back (sideways, with no more than one bar under it).

What moves the bars is `src/lib/stuckBars.ts`, run by `components/StuckBars.tsx` (mounted once in Layout). It finds the bars stuck to the top
(and, on a short screen, the bottom) by probing the screen, so a new bar needs no list, and moves them with the CSS `translate` property (a bar's
own `top`, `transform` and height stay as they are, so the pages that measure their bars keep working). On a phone in portrait the tool bars under
the header slide away while the page scrolls down; under 500 px tall the header and the bottom bar go too, and scrolling up brings back the header,
one bar and the bottom bar. A bar marked `data-bar-keep` (the Advanced screener's column names) stays and moves up under what is still shown.
Nothing moves within 80 px of the top of the page, while a bar holds the focus or an open menu, while something covers the whole screen, or on a
computer.

## On-screen guard (task #660: SW-30 with N-02 / N-17, and SW-32 / SW-4 / N-10)

`npm run on-screen` (or `node e2e/on_screen.mjs https://finlitventures.com`) opens the stock page, Results, a fund page, ETFs, IPO, FII/DII, the
screener, Macro, Learn, SIP Pulse and the Dashboard (as a Gold member with sample answers) at 1,440 and 375 px. On each page it moves every (i) button,
every button that opens something and every `<summary>` near the bottom of the window (and, on the phone, near the left and right edges), clicks it,
and requires whatever opened to lie inside the window, 7 px or more from each edge and below the stuck bars. A phone bottom sheet (fixed, full
width, held to the bottom edge) passes. It also checks tap room: a tap 15 px (computer) or 21 px (phone) from an (i) button's centre must land on
that button, and the footer's fine-print links must be 24 px tall or more.

What keeps things on screen is `src/lib/onScreen.ts`, run by `components/OnScreen.tsx` (mounted once in Layout). When a menu, tip, list box,
non-modal dialog, note, Dashboard `.fd-menu` or anything marked `data-on-screen` opens, it measures it and moves it (CSS `translate`) 8 px in from
a side edge, flips it above its button when it would run off the bottom, or below when it would go under the bars, and caps its height (at least
120 px, then it scrolls) when neither side has room. It never moves a bottom sheet or a full-width bar, and resets its own changes before measuring
again on scroll and resize.

## Pinned table headers (task #660, the 13 Dec UI/UX pack: SW-29 / N-07)

A long table sits in a box that scrolls sideways, and a sticky header inside such a box sticks to the box, never to the page, so its column
names scrolled away. A table now opts in with the attribute `data-pin-head`; `PinnedTables` (mounted once in `components/Layout.tsx`) runs
`lib/pinnedTable.ts` for each one: while the real header row has gone up under the bars stuck at the top (site header, phone hub, a page's own
sticky bar: read from what is drawn there, so any bar counts) and the table is still on screen, a copy of its `<thead>` is shown fixed just
under them. The copy has the real column widths and looks (computed styles are copied), follows sideways scrolling, keeps a sticky first
column in place, is clipped to the table's box (a box with a height limit ends it early), is `aria-hidden`, takes no focus and passes a click
on to the same control in the real header. It is made only when it first has to show. Give a new long table (12 rows or more) the attribute.

`npm run pinned-heads` (or `node e2e/pinned_heads.mjs https://finlitventures.com`) scrolls every table with 12 or more rows until its header row
is up to 300 px past the bars and checks that what is drawn just under them is a header cell with the table's own names, that the copy's cells
sit within 1 px of the real ones (also after a sideways scroll) and that no copy is left once the table has gone. Env: `PH_ONLY`, `PH_WIDTHS`
(default 1440,375), `PH_THEMES` (default light; `light,dark`), `PH_SHOTS=1`, `PH_OUT`, `PH_API`. Unit test: `npx vitest run src/lib/pinnedTable.test.tsx`.

**320 and 344 px (task #660, 29 Dec 2026).** The guard now starts at 320 px: a small phone, or a normal one with a larger "display size". `GUARD_WIDTHS=344,320` checks only the widths named, without the saved-state runs.
