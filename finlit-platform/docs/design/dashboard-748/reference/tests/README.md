# Test scripts used on the preview

Python 3 + Playwright (`pip install playwright && playwright install chromium`).
Set `PAGE` to the page to test, e.g. `PAGE=https://staging.finlitventures.com/dashboard` or
`PAGE=file:///path/to/reference/preview/index.html`.

| Script | Checks |
|---|---|
| `crawl.py 1440 detailed` / `crawl.py 390 detailed` | Clicks every clickable element from a fresh page; lists anything that does nothing, fails, or changes the page height; small tap targets; buttons without a name |
| `contrast.py light,dark` | Every text item against the real background behind it (page, popovers, menus, side panels, expanded view, busy week); prints anything below WCAG AA |
| `ovf.py` | Phone (390 px): anything running outside the screen |
| `scrolltest.py` | Wheel-scrolls the page at 1440 and 390; counts backward jumps and long tasks |
| `busy.py` | Section heights with normal and busy data (preview only: uses the busy-week switch) and that every See-all panel opens |

The preview passed all of them on 16 Dec 2026 (results in `00_START_HERE.md`). Some selectors are the preview's ids (`#sec-money`, `[data-see]` …); adjust them if the live markup differs.

**Not copied into the repository (task #748):** the preview's `reference/source/data1.js` to `data4.js` (holdings, scores, market snapshot of 15 Dec).
They hold a member's portfolio snapshot, so they stay in the developer pack the team keeps (FinLit_Dashboard_dev_pack_16Dec2026.zip) and are never published.
