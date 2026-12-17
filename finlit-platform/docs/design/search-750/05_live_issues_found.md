# 05 · Problems found on the live search panel (scan of 16 Dec 2026) and the fix

## A. Layout and UI
| # | Problem on live | Fix (in the preview) |
|---|---|---|
| L-01 | Phone: panel is see-through — dashboard shows behind; site header overlaps the search box; bottom bar and floating button cover results | Opaque full-screen sheet with its own back / search / clear header; site chrome hidden while open (01 §8) |
| L-02 | Dark mode: panel translucent too; company logos render as blank squares | Opaque `--surface`; logos on a white tile in dark; initials fallback from the name |
| L-03 | Preview card only 320 px: labels wrap ("Growth & Profitability", "Sideways" on its own line); content 629 px in 517 px, so "Open Prism" is cut and the footer text is truncated; a tooltip spills out | 400 px card (340 in a smaller box) that fits without scrolling; buttons pinned at the bottom (01 §7) |
| L-04 | Phone: preview card hidden completely; rows 131 px tall; tab row 697 px wide in a 351 px screen | Details sheet on tap; two-line rows (~60 px); tabs scroll with a fade |
| L-05 | Sector / Industry / Market cap filters shown on the All tab | Filters only on Stocks / Mutual funds / ETFs (01 §6) |
| L-06 | Default view: scores on only some rows; footer "Showing 40 of 5,878 companies · Keep sc…" cut off | Every row has its score; footer status never truncated; recent searches + recently viewed + holdings + movers instead of a raw list |
| L-07 | Page result label "MF portfolio — My portfolio & watchlists" does not match the page | Pages list with correct titles and areas (d_more.js `PAGE_RAW`) |
| L-08 | Live box is 980 × 728 — the new wide table would not fit if laid out by screen width | Layout follows the panel width (container queries); recommended box 1240 × 780 |

## B. Search results
| # | Problem on live | Fix |
|---|---|---|
| L-09 | List price differs from preview price (TD Power ₹621.30 in the list, ₹618.05 in the card — two sources) | One price per row, same in the card, with its time (04 §9) |
| L-10 | BSE codes shown as tickers (544937 NSE, 540062 Golden Crest) | Name first; second line shows "BSE"; BSE code still searchable |
| L-11 | "gold etf" returns stocks (Goldstar Power, Golden Tobacco) | ETF intent (04 §2) |
| L-12 | "nifty 50" has no index result; none of the 279 indices is searchable | Indices as a result type + tab (04 §1) |
| L-13 | "hdfc" puts HDFC Life (held) above HDFC Bank | Held is only a tie-breaker (04 §1) |
| L-14 | Mutual funds tab lists ETFs ("SBI Nifty 50 ETF" first, category "Other ETFs"); Direct and Regular plans repeat | ETFs only in ETFs; one row per scheme (04 §4) |
| L-15 | News shows a raw "Sentiment 0.00 Neutral" | Tone words only (Positive / Neutral / Routine / Negative) |
| L-16 | "YOURS" shown for TD Power on phone but not on desktop | Same holdings source on both (`/api/me/companies`) |

## C. Data (back end)
| # | Problem | Fix |
|---|---|---|
| D-01 | Search-index sector list has 30 values incl. duplicates and stray spacing: " Industrials", "Industrials ", "Consumer Discretionary\n", "Fast Moving Consumer Goods ", "SERVICES", plus 12 one-company sectors | Trim / case-fold and map to the 12 main sectors (map in app.js `cleanSector`) — better: clean at source |
| D-02 | 3,240 of 5,878 companies have no industry, so the Industry filter misses 55% of the market | Fill industry for all rated companies |
| D-03 | Opening search requests `/api/stocks/<SYM>` for ~60 holdings + every visible hit (N + 1, ~6 KB each) | Load detail on hover / selection only, cache (04 §9) |
| D-04 | `/api/prism/scores` returns `plan_required` when signed out — search then has no scores or trends | Decide what a signed-out user sees (e.g. score hidden with "Sign in to see"); never an empty ring |

## D. Wording to align across the site
| # | Where | Note |
|---|---|---|
| W-01 | Score name | Search: "Prism Fundamental". Prism report: section "Fundamental analysis" but the score is "Prism score"; page title "FinLit Prism"; help text "financial-health score". Use "Prism Fundamental" everywhere for the 0–100 score. |
| W-02 | Long-term period | Landing page + search: "6–18 months". Prism report sentence: "over the past year or so". Pick one (suggest "6–18 months"). |
| W-03 | Signed-out Prism report | Shows "This stored report does not include the technical view… Recalculate to add it" for TD Power / HDFC Bank; signed in, the technical view is there. Check the signed-out copy. |
