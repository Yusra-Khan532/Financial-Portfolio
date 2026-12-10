# Task #624 — Mutual funds QA audit, part 1 (P0 and P1)

Area: the Mutual funds section (/funds, /fund-score-screener, /etfs, /sip-pulse, the side menu's Mutual funds flyout). Raised by the team with
`FinLit_Mutual_Funds_QA_Audit.pdf` and annotated screenshots. This part covers P0 and P1; P2 and P3 follow in their own pull requests.

## The task, word for word (P0 and P1)

> You are fixing UI/UX defects in the Mutual Funds section of finlitventures.com (React SPA). Do NOT change any financial data, copy meaning or business logic — presentation/interaction only. Attached: FinLit_Mutual_Funds_QA_Audit.pdf + annotated screenshots (MF-xx.png). Fix in this order:
>
> P0 (Critical)
> - MF-33 /etfs: list never loads — GET /api/etf?sort=turnover&order=desc&limit=40 stays pending 45s+, "Loading ETFs…" forever. Fix endpoint; add 10s client timeout with error + Retry state; dedupe etf-*.js chunk (requested 6x).
>
> P1 (High)
> - MF-01 Sidebar "Mutual funds" flyout (position:fixed) overflows viewport; "SIP Pulse" hidden at 762px height. Clamp top / max-height to viewport.
> - MF-02 Flyout (i) buttons do nothing on hover/click (role=tooltip stays hidden, aria-expanded=false). Wire them up or remove.
> - MF-04 Route change to /funds replaces whole app with full-screen logo splash ~7s. Keep shell mounted; content-area skeleton.
> - MF-10 /funds table: at 1150px only Scheme/Category/Score/NAV visible, return columns cut mid-character; no sticky Scheme column; nested 663px inner scroll. Add sticky first column, edge-fade scroll hint, single page scroll.
> - MF-26 /fund-score-screener search: typing "hdfc" quickly leaves "c". Keep input value in local state, debounce only the query/URL update, don't overwrite focused input from URL.
> - MF-34 Info popover (ETF "Type") persists after navigating to /sip-pulse and ignores outside click. Close all popovers on route change.

## Points

| MF-ID | Point | Result | Evidence |
|---|---|---|---|
| MF-33 | Fix endpoint | Not reproduced | The live `GET /api/etf?sort=turnover&order=desc&limit=40` answered 200 in 0.40–1.44 s (three tries, 10 Dec); live /etfs drew its list in 2.3 s. No server change made, as nothing was slow to fix. |
| MF-33 | 10 s client timeout with error + Retry | Fixed | `lib/etf.ts` `etfGet`: a request not answered in 10 s (`ETF_TIMEOUT_MS`) stops and throws a 408 "The ETF data took too long to answer."; the list's existing error state shows it with its Retry button. Checked with a request held open: before, "Loading ETFs…" after 15 s; after, the error and Retry at 10.8 s. A request the page cancels itself (a new filter) is not reported as slow. |
| MF-33 | Dedupe the etf-*.js chunk | Not reproduced | Live /etfs requested each etf-*.js chunk once (the browser's network log). |
| MF-01 | Clamp the flyout to the screen | Already in place | `placeFlyout` (task #499) clamps it: at 762 px high the flyout's bottom is 748, at 700 it is 686; SIP Pulse shows. No change. |
| MF-02 | Flyout (i) buttons | Already working | Hovering or focusing (i) shows its note and sets `aria-expanded="true"`. No change. |
| MF-04 | Keep the shell; loader in the content area | Fixed | `components/Layout.tsx` and `components/AppShell.tsx` wrap the page in `Suspense` with the page loader, so a page still loading (opening /funds directly, or a slow chunk) waits inside the header and side menu. Before: a full-screen logo with no header or menu; after: header and menu show, the loader is in the content area. Moving between pages already kept the shell (react-router transitions). |
| MF-10 | Sticky first column | Fixed | The Scheme column stays at the table's left edge while the columns scroll sideways, its header cell too (measured: the Scheme head stays at the frame's left edge with the table scrolled 280 px across). |
| MF-10 | Edge-fade scroll hint | Fixed | The right edge fades while more columns are off to the side (`.mf-tw.has-more`, as the score screener and ETF list do); the ◀ ▶ buttons and the first-to-last-column slider now show above the table. |
| MF-10 | Single page scroll | Fixed | The 712 px inner scroll box (`tw-tall`) is gone; the table is as tall as its rows and the page scrolls. The column names follow the page under the top bar (and, on a phone, under the section chips), as the portfolio tables do; each header cell is opaque and above the rows, so nothing shows through. |
| MF-26 | Local input state, debounce only the update, don't overwrite the focused box | Fixed | `SearchBox` keeps what is typed in its own state; the screeners' toolbar sends the search 250 ms after the last key (Enter or leaving the box sends at once); a value read back from the address while the box is in use does not replace it. On /fund-score-screener with the CPU slowed 6×: before, "hdfc" became "c" (address `q=c`); after, "hdfc" stays (address `q=hdfc`). |
| MF-34 | Close popovers on route change | Not reproduced | Opened the ETF "Type" note, then went to /sip-pulse: the note closed; an outside click also closes it. No change. |

## Tests

`frontend/src/components/mfAudit624.test.tsx` (new, 13 tests): the whole word sent once after the pause; a late value does not overwrite the box
in use; Enter and leaving send at once; "Clear filters" empties it; no pause elsewhere; the ETF timeout's 408 and that a self-cancel is not one; the
list passes its cancel signal; both shells wrap the page in Suspense; the funds table's pin line, no inner box, controls shown; the pinned cells'
CSS and the edge fade.

## Views checked

/funds at 1150 and 1440, iPhone 13, light and dark: header pinned under the top bar (desktop 65/109, phone under the chips at 108), the Scheme
column held while scrolled sideways, no rows showing through, the fade at the right edge. /fund-score-screener search with the CPU slowed. /etfs
with the request held open.

## Widths retested (/funds table, dark, scrolled down and 200 px sideways)

| Width | Inner scroll box | Scheme held at the left | Column names pinned under the bars | Edge fade | ◀ ▶ |
|---|---|---|---|---|---|
| 1920 | none | yes | yes (65) | yes | yes |
| 1440 | none | yes | yes (65) | yes | yes |
| 1366 | none | yes | yes (65) | yes | yes |
| 1024 | none | yes | yes (65) | yes | yes |
| 768 | none | yes | yes (under the section chips, 116) | yes | yes |
| 390 | none | yes | yes (under the section chips, 108) | yes | yes |
| 360 | none | yes | yes (under the section chips, 108) | yes | yes |
