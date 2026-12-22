# Task #753: checking Sector Pulse and Sector Rotation against the approved preview

The site build is compared with the preview using the preview's own data: the 15 Dec 2026 snapshot in the pack, `docs/design/sector-pages-753/pack/reference/source`. `fixture.mjs` converts it to the shape `GET /api/sectors/pages` returns, and adds the preview's sample member as a portfolio and a watchlist. Because the data is the same, any difference that remains comes from the page and not from the data.

## Run it (from `finlit-platform/frontend`)

1. Start the mock API (port 8790). It plays a Platinum member and serves only the sector pages, holdings, quotes and alerts:

   ```bash
   node e2e/sector_pages_753/mock_api.mjs 8790
   ```

2. Start the site in development mode against the mock API:

   ```bash
   RESEARCH_API=http://127.0.0.1:8790 SITE_API=http://127.0.0.1:8790 npx vite --port 5199
   ```

3. The approved preview is `docs/design/sector-pages-753/pack/reference/preview/index.html`. Running `sh build.sh` in `reference/source/` rebuilds the same file byte for byte, as `source/index.html`; do not commit that copy.

4. Write the member seed. The theme is the placeholder `THEME`:

   ```bash
   node e2e/sector_pages_753/seed.mjs > /tmp/seed.js
   ```

5. Run the pack's checks against the site:

   ```bash
   cd e2e/sector_pages_753 && python3 compare_live.py --preview ../../../docs/design/sector-pages-753/pack/reference/preview/index.html --out /tmp/cmp --widths 1440,1280,1024,390 --themes light,dark --live-pulse http://127.0.0.1:5199/sectors --live-rot http://127.0.0.1:5199/sectors/rotation --theme-js "$(cat /tmp/seed.js)"
   ```

   ```bash
   cd e2e/sector_pages_753 && SEED_JS="$(sed s/THEME/light/g /tmp/seed.js)" TARGET=http://127.0.0.1:5199/sectors python3 sweep.py 1440 light deep
   ```

   `layout.py WIDTH` and `crawl.py WIDTH` are run the same way as `sweep.py`.

The scripts need Python Playwright and Pillow. Set `CHROME=<path>` to use a Chromium that is already installed.

## How these copies differ from the pack's `tests/`

- **`compare_live.py`**
  - It loads a blank page between states. The preview reads its view only when the page loads, and a new `#hash` on the same file does not reload the page, so without this step the preview stayed in its first view.
  - It retries a side-by-side screenshot when a section redraws while it is being scrolled into view.
  - Neither change affects what is measured.
- **`sweep.py`, `layout.py`, `crawl.py`**
  - They open pages through `live_go.py`. That file turns the preview's `#page=rot&show=…` into the site's `/sectors/rotation?show=…`, adds the member seed before the first page loads, and waits until the data has arrived.
  - The rest of each script is the pack's.

## Known frame difference (answered by the team on task #753, 17 Dec 2026: follow the site)

- **1024 px.** The site shows its side menu from 861 px up on every page, while the preview hides its copy below 1100 px. At 1024 px the pages are therefore about 100 px narrower than the preview. The team decided to keep the site's menu. With the menu hidden in the test browser, compare_live reports 0 differences at 1024 px.
- **Gap above the first card.** The site leaves 18 px above the first card; the preview leaves 14 px. The team kept the site's gap.
- **Sticky bars on a phone.** On a phone the site slides its sticky bars away when you scroll down. The team kept this behaviour.
