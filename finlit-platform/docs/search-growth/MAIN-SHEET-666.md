# The site's one main style sheet: what is used, and what splitting or trimming would save (task #666, 23 Dec 2026)

Measured only; nothing in the product changed. Build of `main` 3c3ee539. The sheet: 810 KB, 116 KB as Brotli, 8,892 rules; every page waits for it.

**Recommendation: remove the 2,141 rules nothing can use, and do not split the sheet.** On a slow phone's first visit that alone shows the company page, a fund and the Screener 0.2 to 0.26 s sooner, as early as a perfect split would. Home does not gain. Its picture was *reported* about 0.2 s later in the trial, but is not seen later (below).

## Used on each page
Chrome's rule coverage: phone and desktop, light and dark, scrolled to the end, signed out. Menus, pop-ups, hover and signed-in views were not opened, so real use is somewhat higher.

| Page | Rules | KB | Share of the sheet | Used by no other page here |
|---|---|---|---|---|
| Home | 1,269 | 143 | 17.7% | 79 KB |
| Company | 934 | 123 | 15.2% | 34 KB |
| Screener | 586 | 90 | 11.1% | 5 KB |
| Fund | 500 | 81 | 10.0% | 1 KB |

All four together use 210 KB, of which 64 KB (313 rules) is shared by all four. Six more page types (Glossary term, Sector Pulse, SIP calculator, IPO, investor, Learn doc) use 9 to 10% each and add 2 KB.

## Rules nothing can use
2,141 rules (24%), 175 KB, 22 KB as Brotli: each names a class or id found in no script of the build, no server page and no stored content file. The test is cautious: a word found anywhere counts as used, and so do names put together at run time. None of these rules was seen in use on the ten pages. Content that lives only in the database was not searched.

The largest groups by class prefix: `lp-` 567 rules, 44 KB; `pzr-` 176, 16 KB; `xt-` 146, 13 KB; `ld-` 104, 7 KB; `ipo-` 80, 6 KB; `fl-` 60, 6 KB; `hpz-` 78, 6 KB.

The largest source file is `src/landing/golive.css`: at least 145 KB of the sheet, sent to every page though it is the landing page's.

## What it would save
Pixel 5, CPU 4x slower, 150 ms, 1.6 Mbps, first visit, cookie notice answered, real answers replayed locally; medians, versions taking turns. "Best case" gives each page only the rules it was seen to use, which no real split can beat.

| | Today | Unusable rules removed | Best case |
|---|---|---|---|
| Sheet, Brotli | 116 KB | 95 KB | 19 to 29 KB |
| **The page itself on screen (7 loads):** company | 5.54 s | **5.28 s** | 5.23 s |
| fund | 3.81 s | **3.59 s** | 3.56 s |
| Screener | 3.67 s | **3.48 s** | 3.46 s |
| home | 2.62 s | 2.65 s | 2.66 s |
| Home's picture | 2.91 s | 3.14 s | not comparable |
| **First paint, the server's text (12 loads):** company | 1.92 s | 1.70 s | 0.99 s |
| fund | 1.87 s | 1.64 s | 0.89 s |
| Screener | 1.88 s | 1.66 s | 0.90 s |
| home | 2.04 s | 1.81 s | 1.08 s |

- **Why not split:** a smaller sheet paints the server's text up to 1 s sooner, but the page itself then waits for its scripts, so it comes no sooner than with the unusable rules removed. The best case also moves the page more as it loads (layout shift 0.009 to 0.08 on the company page). The two real splits tried, home (#1819, #2274) and the company page, were dropped for later taps or no gain.
- On a return visit the sheet is cached: all three are within about 0.1 s.

## Home's picture: reported later, not seen later
On a first visit the browser reported home's picture (largest contentful paint) at 2.91 s with today's sheet and 3.14 s without the unusable rules. Checked on 23 Dec, frame by frame:
- At that moment the opening logo covers the page, until about 7 s, so no visitor sees the difference.
- With no logo (home opened again in the same tab, nothing cached; 6 loads each) the picture is fully visible after 2.66 s today and 2.61 s with the lighter sheet, and reported at 2.96 and 2.83 s.
- The landing script is not the cause: holding it back until the page's fade-in had ended changed nothing (3.18 s), so that was not kept. The reported time falls next to the load event with today's sheet and at the end of the fade with the lighter one; most likely the browser counts the picture at its next repaint.
- What remains: speed tools and Google's field data go by the reported time, so home's figure on first visits may read up to about 0.2 s higher.

## If it is done
Delete from the source, one group per pull request, `golive.css` first; each with screenshots before and after (phone and desktop, light and dark, signed in too), and a search of the database's stored content for the group's prefix.

Group 1, `golive.css`: 583 rules, 46 KB of the built sheet (6 KB as Brotli), prepared on 23 Dec 2026 as a draft pull request with the script that finds them (`frontend/scripts/unused-css.mjs`). Stored articles cannot carry class names (they are stripped on the server and in the browser); Learn docs can, and those are in the database.
