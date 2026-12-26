# A share picture of its own for company, fund, glossary and Learn pages (task #919, 22 Dec 2026)

**Before:** all four page types named the same general picture (`/brand/finlit-share-900-1200x630.png`: the logo and a line). WhatsApp, LinkedIn, X and Google Images showed the same picture for TCS, a fund and a glossary term. Google asks for a picture that represents the page and advises against "a generic image (for example, your site logo)".

**After:** each page names its own, `/share/<page>.png?v=<hash>`, 1200 x 630. Four samples, drawn by this code from the figures live on 22 Dec 2026: `share-samples/company.png`, `fund.png`, `glossary.png`, `learn.png`.

## What a picture says
| Page | Name and lines | Figures |
|---|---|---|
| Company | short name, industry, exchange codes, consolidated or standalone | latest quarter's revenue and net profit (else the last full year's), promoters' holding |
| Fund | name, fund house, category, plan | fund size, expense ratio |
| Glossary term | term, topic, the meaning's opening lines | none |
| Learn doc | title, section, the doc's own summary line | none |

- Every figure is already public on that page and stands beside its own period. The apps keep a picture for months, so there is **no share price, NAV, return, ratio for "the last twelve months" or score** on one.
- It describes, never advises; each says "Information only, not advice".
- A name in letters the file does not hold (Hindi, for example) keeps the general picture, rather than one with a gap.

## How it is drawn, and why this way
- **On request, nothing stored.** A picture takes about 6 ms, so a disk cache or a nightly job over every company and fund would cost more than drawing. Cloudflare already keeps the site's PNG files (the general picture answers `cf-cache-status: HIT`), and may keep each of these for 7 days by its `Cache-Control`. No file is written on the server, so STORAGE.md does not change.
- **No picture library.** Pillow's open advisory is ignored until 29 Dec 2026 on the promise that no FinLit code imports it (`backend/tests/test_audit_ignores.py`). The letters were drawn once on a developer's machine (`frontend/scripts/make-share-glyphs.py`, the site's own font and the logo pack's lockup) into `backend/finlit/assets/share/glyphs.bin.gz` (192 KB). `backend/finlit/share_pictures.py` sets them side by side and writes the PNG with zlib.
- **The address changes only when the picture's words do.** A new price keeps the address; a new quarter changes it, so the apps fetch the new one. When the drawing itself changes, raise `DESIGN`.
- **The general picture goes out for a minute** when the page's lookup is busy, a drawing fails or 8 pictures are already waiting (one is drawn at a time, in a worker thread). A page without a picture of its own (unknown, noindex, another kind) is a 404.

## Measured (22 Dec 2026, a development machine, not the live server)
| | Before | After |
|---|---|---|
| Different share pictures over these page types | 1 | one a page |
| Building the company page's HTML | 1.00 ms | 1.01 ms |
| Building the fund page's / a term's HTML | 0.47 / 0.43 ms | 0.51 / 0.49 ms |
| Drawing one picture | none | median 6.2 ms, 95th percentile 9.4 ms, slowest of 1,473 13.5 ms |
| Size of one picture | 1 file | 15 to 30 KB |
| Memory kept in the website process | none | 3.6 MB (the letters), read once in 6 ms |
| Memory while drawing | none | about 3 MB, given back; 1,473 pictures in a row left the process 0.9 MB larger |

## After the deploy
1. Open the picture named by `/stocks/TCS`, a fund, a term and a Learn doc once: 200 `image/png`; a second request says `cf-cache-status: HIT`.
2. The website process's memory before and after.
3. A link to a company page in the LinkedIn Post Inspector (LinkedIn keeps the old picture for about a week for links it has seen).

Tests: `backend/tests/test_share_pictures_919.py`.

## ETF, IPO and tracked investors' pages (26 Dec 2026)

These still named the general picture: about 370 ETFs, the IPO records (about 1,650 addresses under `/ipo`) and the tracked investors. Each now names its own, by the same rules, code and limits as above. Samples: `share-samples/etf.png`, `ipo.png`, `investor.png`, drawn from what the live pages said on 26 Dec 2026.

| Page | Name and lines | Figures |
|---|---|---|
| ETF | name, category, fund house, NSE symbol, ISIN | expense ratio, with its date |
| IPO | name, mainboard or SME, sector, exchanges | bidding dates, issue size with the month of the offer, listing day once listed |
| Tracked investor | name | in how many listed companies the filings name them with 1% or more, with the filings' quarter |

- **Left out on purpose.** ETF: price, NAV, returns, premium, and the value traded a day (the page gives it no date). IPO: the price band and every later price, the listing gain, the grey market premium, and the times subscribed, which read as a reason to apply. Investor: the value of the stakes (it moves with share prices every day), any holding, the rank, and a photo.
- An issue still to come says "dates as announced", as they can move. A withdrawn issue says so and shows no date.
- An investor's count is shown only when the page says it. A filed name that FinLit's editors do not track stays out of search and has no picture.
- The address stays the same while only prices move.

Measured on a development machine, not the live server, over 269 pictures (201 recent IPOs, 40 ETFs, the tracked investors): median 7.2 ms, 95th percentile 7.6 ms, slowest 9.5 ms; 19 to 26 KB each; 0.1 MB more memory after all of them. Building the page's HTML: ETF 0.43 to 0.46 ms, IPO 0.44 to 0.47 ms, investor 0.23 to 0.24 ms.

Tests: `backend/tests/test_share_pictures_more_919.py`.

## Image sitemap: decided against (26 Dec 2026)

Google's documentation says an image sitemap is for pictures it "might not otherwise find", such as "images your site reaches with JavaScript code" (<https://developers.google.com/search/docs/crawling-indexing/sitemaps/image-sitemaps>). Apart from logos our public pages carry next to no picture files (charts are drawn in the page), and each share picture is already named in its page's `og:image`. Look again when blog articles, company histories or Learn docs get pictures or chart files of their own. The full reasoning is on workspace task #919.
