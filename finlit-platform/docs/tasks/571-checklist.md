# Task #571: Global Desk Part 25, widget layer (live FX, crypto, CFD indices, calendar)

Task words, verbatim: The owner in chat, 7 Dec 2026: "Continue the work with full speed. Run multiple agents parallelly and with full focus. Don't
compromise with quality." Earlier: "Start your work on mm, implementing the feature of global news." This task is Part 25 of docs/WORLD.md (the
zero-budget plan): the free embeddable widgets for live FX, crypto, CFD world indices and the economic calendar, behind one wrapper with consent,
lazy loading, theme and a fallback.

Part 25's lines from the plan, word for word, then the build guidance that came with the task. Shots are in `docs/tasks/571-shots/` (before: the
live site's /markets on 6 Dec 2026; after: a local build of this branch served by the backend, so the real Content-Security-Policy headers apply, with
the live site's own API answers and the real TradingView widgets).

| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | "Goal: Live display of real-time FX, crypto, CFD indices and the economic calendar at zero server cost" | Done | The browser loads the widgets straight from TradingView; FinLit's server serves only the small settings answer `GET /api/world/widgets` (cached 5 minutes in Redis and by the browser). Strip: USD/INR, EUR/USD, USD/JPY, the dollar index, Bitcoin, Ether, S&P 500 / Nasdaq 100 / Dow / FTSE 100 / DAX / Nikkei 225 / Hang Seng CFDs, Brent, gold. Shots `after-prices-*.png`, `after-board-*.png`, `after-calendar-*.png` |
| 2 | "User sees: A "Live" strip above the world-markets tiles" | Done | Markets today (`/markets`), World markets section, Prices tab: the "Live" strip, then FinLit's world tiles below it (`pages/MarketsToday.tsx` `WorldSec`); vitest "Markets today: the Live strip sits above the world tiles..."; shots `after-prices-{desktop,phone}-{light,dark}.png` |
| 3 | "and a calendar tab" | Done | Same section, tab "Calendar" (`tv-economic-calendar`, India, US, euro area, UK, Japan, China); a third tab "Live board" holds the Market Overview. Shots `after-calendar-*.png`, `after-board-*.png` |
| 4 | "both theme-matched to light and dark" | Done | The wrapper passes `theme` (from `html[data-theme]`) and a transparent background, and draws the widget again when the reader switches (vitest "draws the element with ... the site theme", which flips light to dark and checks the element is made afresh with `theme="dark"`); shots in both themes |
| 5 | "Data: TradingView's free widgets, with default branding" | Done | The widgets are TradingView's own, unchanged (their "by TradingView" link and logo stay); every head names its source and delay ("Delayed 15 min · Market data and widget by TradingView") from the register's delay and attribution, as `public_row` does |
| 6 | "Backend: None beyond config: a symbol map in `world_sources`" | Done | Migration 182 (`world_sources.widget jsonb`); the three widget rows in `world/register_data.py` hold the element, slot, fixed attributes, symbols or board sections with FinLit's labels, and the fallback rows; `world/register.py` `validate_widget` checks every map at sync; tests test_sync_writes_the_symbol_map, test_validate_widget_names_each_bad_map, test_three_widgets_one_per_slot_in_use |
| 7 | "and the partner referral ID" | Done | `TRADINGVIEW_REFERRAL_ID` (env, `config.py`; checked to letters, digits, `-` and `_`, else ignored); set, every symbol link carries `?aff_id=`; unset, TradingView's own links. Tests test_build_without_and_with_the_referral_id, test_the_widgets_route_is_public_and_follows_the_console_switch, vitest "carries the partner referral id from the configuration" |
| 8 | "Frontend: Components: lazy-loaded web components or script tags for Ticker Tape, Market Overview and Economic Calendar" | Done | One wrapper `components/world/LiveWidget.tsx` (+ `lib/liveWidgets.ts`) loads TradingView's web components `tv-ticker-tape`, `tv-market-overview`, `tv-economic-calendar` from `widgets.tradingview-widget.com/w/en/<element>.js`, once per page; reusable as is by Part 7 and Part 8 (props: slot, height, fallback) |
| 9 | "lazy-loaded" (desktop) | Done | IntersectionObserver, 200 px ahead of the screen; vitest "desktop: no script is requested until the widget comes on screen, then exactly one from the widget host" |
| 10 | "Phones: widgets load on tap" | Done | Phone width (760 px) or a touch screen: a "Show live prices" button (board: "Show the live board", calendar: "Show the live calendar"); the tap is kept for the visit; vitest "phone: nothing loads, even on screen, until the reader taps"; shots `after-phone-before-tap-phone-{light,dark}.png` |
| 11 | "Fallback: if a widget is blocked, a static tile from FinLit's own data shows instead" | Done | Strip and board: FinLit's world tiles (`/api/global-markets`, the register's fallback rows) with "as of" date and the one-line reason; calendar: India's latest official releases from FinLit's India macro page. Shown when the script errors or is blocked, when it or the element does not start within 12 s, when FinLit pauses the widget in the Console, or when the settings do not load. vitest: "the script errors (blocked)...", "the script never answers...", "the script loads but the widget never starts...", "a widget FinLit paused...", "the calendar's fallback..."; shots `after-fallback-*.png`, `after-calendar-fallback-*.png` (the widget host blocked in the browser) |
| 12 | "Proof: Lighthouse budget unchanged on phones" | Done | Playwright page-weight check of /markets (390 x 844 phone and 1440 x 900 desktop), main vs this branch, `571-shots/weight.json`: phone on load, TradingView 0 requests / 0 bytes both before and after; own scripts 1,133,389 to 1,146,503 bytes (+13,114 bytes decoded, the wrapper, fallback and CSS, in the page's own chunk); 2 more requests (the settings answer and nothing else). After the tap: 46 TradingView requests, 222 KB. Desktop: the World markets section is on screen at load at 1440 x 900, so the strip loads at once there (46 requests, 222 KB), as intended |
| 13 | "the fallback tile renders when the widget script is blocked" | Done | Item 11: vitest with the script erroring, and the browser shots with `widgets.tradingview-widget.com` blocked (`after-fallback-*`, `after-calendar-fallback-*`) |
| 14 | "Depends: 0, 22" | Done | Builds on the register (Part 0) and the Console switch from Part 22: switching a widget source off in Console > World sources pauses the widget site-wide within 5 minutes ("FinLit has paused this live widget."); test_the_widgets_route_is_public_and_follows_the_console_switch |
| 15 | "Risks: Page weight: handled by lazy loading" | Done | Items 9, 10, 12 |
| 16 | "Missing exchanges: widgets lack NSE, NSE IX and MCX, which FinLit's own tiles cover" | Done | The note under each widget: "NSE, NSE IX and MCX are not in the widget; FinLit's own figures cover them."; FinLit's tiles stay under the strip; the board's first section is "India abroad" (India ETFs and ADRs listed in New York) |
| 17 | Guidance: "put the Live strip above its world tiles there; add the calendar as a tab/section on that same page ... Do not add header-menu entries" | Done | `/markets` World markets section; `lib/nav.ts` untouched; no new route |
| 18 | Guidance: "passes theme ..., locale, symbols from config, and the partner referral id from config" | Done | `widgetAttributes` (`lib/liveWidgets.ts`); the script URL takes the register's locale (checked, else `en`); vitest "the pure helpers..." |
| 19 | Guidance: "a one-line reason" and "as-of time" on the fallback | Done | "Live widget not shown: <reason>. FinLit's own figures are shown instead, as of 6 Dec." (shots) |
| 20 | Guidance: "CSP: ... Add exactly the hosts the widgets need ... and update any test that pins the CSP" | Done | `backend/finlit/web.py`: script-src `https://widgets.tradingview-widget.com`; frame-src that host and `https://www.tradingview-widget.com`; connect-src `https://snowplow-pixel.tradingview.com` (the only refusal a browser showed under the new policy); images were already allowed. test_csp_allows_exactly_the_widget_hosts; no console errors in the after shots with the real headers |
| 21 | Guidance: "Wording: describe, never advise; label the strip with its delay/source" | Done | test_widget_labels_describe_never_advise (the register's `finlit.wording` check over every label); vitest "every line the layer writes describes; none advises" |
| 22 | Guidance: "Proof: vitest tests ...; 4-view screenshots ...; a phone ... page-weight check before/after" | Done | 13 vitest tests in `components/world/liveWidget571.test.tsx`; 9 backend tests in `tests/test_world_widgets.py`; shots below; item 12 |

## Shots (`docs/tasks/571-shots/`)

- `before-{desktop,phone}-{light,dark}.png`: the live site's /markets, 6 Dec 2026 (World markets: FinLit's tiles only).
- `after-prices-*`: Prices tab, the Live strip above FinLit's tiles.
- `after-phone-before-tap-phone-*`: a phone before the tap: "Show live prices", nothing loaded from TradingView.
- `after-board-*`: the Live board (India abroad, indices, FX, commodities, crypto).
- `after-calendar-*`: the Calendar tab.
- `after-fallback-*`, `after-calendar-fallback-*`: the widget host blocked: FinLit's own figures with the reason and the as-of date.
- `weight.json`: the page-weight check, main ("before") and this branch ("after").

## Standing rules checked

- Wording describes, never advises; no buy/sell words (tests above).
- No header-menu entry, no new public route (nothing to classify for SEO).
- Headings: the section keeps the page's existing `h2`; no new heading sizes.
- Secrets: none in the repo; the referral id is an env value and the layer works without it.
- Lint 0 errors, warnings unchanged (53); `tsc -b` clean; `npm run build` passes; check-ui passes.
- Migration 182 only; decisions D23 to D25 only (docs/WORLD.md).
