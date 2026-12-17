# Test scripts

All scripts use Playwright (Python): `pip install playwright pillow && playwright install chromium`.
By default they open the preview in `../preview/index.html`. Set `TARGET` to test another build, e.g.
`TARGET=https://staging.finlitventures.com/sectors python3 sweep.py 1440 light`.
(The view keys `page, show, view, sec, tab` go after `#`, as in the preview. Drawers, the guide and the alerts window are opened through the preview's own functions; on another build those steps are skipped if the functions are missing.)

| Script | What it checks | Run |
|---|---|---|
| `compare_live.py` | **Same-to-same:** measures the key parts on the preview and on the live page (font, size, padding, radius, colour) and lists every difference; saves side-by-side screenshots of every section | see its header; needs a signed-in session (`auth.json`) |
| `sweep.py` | Visits every page state, clicks every tab (deep: chips, expanders, sorts), opens drawers / guide / alerts, and lints: bad tokens (undefined, NaN), plurals, double spaces, hyphen used as minus, repeated words, empty cells, cut-off text, page overflow, unlabelled controls, duplicate ids, items outside their card, text under 10.5 px, text overlapping text, sorts that change nothing, script errors | `python3 sweep.py 1440 light deep` |
| `layout.py` | Fine layout: a label split from its control, a last line holding only one or two items, squeezed text, boxes with large empty space, headers wrapping to three lines, widows in headings, a separator dot starting a line, wrong articles (a/an) | `python3 layout.py 1440` |
| `crawl.py` | Clicks every clickable element from a fresh page and reports any that do nothing or throw | `python3 crawl.py 1440` |
| `multi.py` | Screenshots of given states (`jobs.json`: name, hash, js, selector) | `python3 multi.py 1440 3000 light jobs.json` |

Known items that are fine (the preview reports them too):
- sweep: `REPEATWORD R R Kabel` (a company name), `NOLABEL input` in the alerts window (the checkbox sits inside its label), `SORTNOCHANGE` on tables with one row per group.
- layout: `SQUEEZE` on two-line table headers and the site menu, `EMPTYBOX` on matrix cells (even heights on purpose) and on insight boxes whose text is a plain text node.
