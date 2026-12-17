# 04 · Search ranking and data rules

Logic as in `reference/source/app.js` (functions `runSearch`, `scoreStock`, `scoreText`, `build`). On the live site run this against the full search index (5,878 companies) — the preview runs it on a 290-company sample.

## 1. Text matching
- Normalise: lower case, "&" → "and", drop punctuation, single spaces. Tokens = words.
- Stop words removed for company matching: ltd, limited, the, of, india, share, shares, stock, stocks, price.
- **Company score** (highest that applies), then `+ 10 × log10(market cap ₹ Cr)` and `+ 5` if held (held is only a tie-breaker — it must never jump a much larger exact match: "hdfc" → HDFC Bank before HDFC Life):
  | Match | Score |
  |---|---|
  | Exact NSE ticker, or exact BSE code (544937 → National Stock Exchange of India) | 1000 |
  | Exact name | 950 |
  | Exact short form (initials of name words without of / and / the / ltd / co), 3+ letters — "sbi", "nse", "lic", "ongc" | 900 |
  | Ticker starts with the query (2+ letters) | 640 |
  | Name starts with the query | 640 |
  | Short form starts with the query (single word, 3+ letters) | 560 |
  | Every query word starts a word of the name — first word | 520 |
  | … any word | 420 |
  | Query (4+ letters, spaces removed) inside the name | 260 |
- "m&m" works (normalises to "m and m" and matches the ticker M&M exactly).
- Funds: name + AMC + category + plan; ETFs: name + ticker + category + fund house; indices: name + aliases ("banknifty", "sensex", "nifty fifty"); pages: title + keywords + area; guides: title + area; news: headline + company + category. Each word of the query must start a word; +120 if the text starts with the whole query, +80 if it contains it as a phrase.
- Match highlighting: the matched start of each word (and of the ticker).

## 2. Intent words
- **ETF intent:** "etf", "etfs", "bees" → ETF group first (+5000 to the group), companies −400, intent line shown. "gold etf" → Gold BeES, ICICI Gold ETF, Tata Gold ETF… (live today returns Goldstar Power, Golden Tobacco).
- **Fund intent:** "fund", "funds", "mf", "mutual", "sip", "scheme" → funds group first, companies −300, ETFs −100. With only the intent word ("sip", "fund") all funds are listed by size + score.
- The intent words are removed before matching the rest ("gold etf" matches "gold" against ETFs).

## 3. Industry / sector browse
- If every query word (3+ letters) starts a word of an **industry** name (58) — else of a **sector** (12) — and there is no exact ticker / name / short-form hit: show the "Browse [Banks · 41 companies →]" chip and re-order companies: exact hits first, then members of that industry by market cap, then the rest by market cap. "bank" → HDFC Bank, ICICI Bank, SBI, Kotak, Axis… (not "Bank of Baroda" first just because the name starts with "Bank").
- Counts come from the full search index (Banks 41, Power 35 …).

## 4. Groups, limits, de-duplication
- Group order on All = best score in each group (intent group +5000; news −50).
- Rows per group on All: first group 6 (companies) or 4; then companies 5, indices 3, funds 3, ETFs 3, learn & pages 3, news 2. "See all N →" opens the tab.
- **Funds: one row per scheme name** — keep the Direct plan, note "(regular also)"; if only a Regular plan matched, show its Direct twin instead. The Plan filter "Regular plans" shows Regular rows.
- **ETFs never appear in the Mutual funds tab** (live today lists "SBI Nifty 50 ETF" there).
- A guide with the same name as an index or a page is hidden (reach it from that card).
- Stocks tab without a query: 40 rows, then "Show 40 more" / load near the bottom. Sorts: Size (market cap), Fundamental (Prism score, unrated last), Today (% change), A–Z.

## 5. Filters
- Stocks: sector (clean list), industry, size (rank by market cap: top 100 Large, 101–250 Mid, 251+ Small), Prism Fundamental band (S/H/A/W/P), trend alignment (02 §4, from the two trend scores), Only mine.
- Funds: category, plan. ETFs: category.
- Filters apply to the tab only (never on All). Counts in tab pills follow the filters.

## 6. Trend data
- From `/api/prism/scores`: `shortTerm {score, word}`, `longTerm {score, word}`, `technicalAsOf`. Show the API word; show the score rounded with a sign and a true minus.
- Alignment band: score ≥ 20 up, ≤ −20 down, else sideways; label from the 3 × 3 table (02 §4).
- If a score is missing: grey ring with "—", word "Not available", no alignment pill.

## 7. Remembered lists (per browser; per account later if wanted)
| Key | What | Max |
|---|---|---|
| `flsearch-recentq` | Typed searches that led to an open | 6 |
| `flsearch-seen10`, `flsearch-seenT10` | Opened stocks / funds / ETFs / indices + time opened | 10 |
| `flsearch-watch` | Preview stand-in for the watchlist — **use the real watchlist API on the live site** | — |
All reads / writes inside try/catch (storage can be blocked).

## 8. APIs used (live, 16 Dec)
| Need | Endpoint | Fields |
|---|---|---|
| Company index | `/api/stocks/search-index` | `fields[symbol,name,bse,ready]`, `rows`, `sec` + `sectors`, `ind` + `industries`, `mc` (₹ Cr), `isin`, `bseId` |
| List prices | `/api/search/quotes` | `price, changePct, priceDate, score, band, logo, logoBackup` |
| Live prices for visible rows | `/api/search/live?symbols=` | `price, change, changePct, previousClose, open, high, low, volume, asOf` |
| Scores + trends | `/api/prism/scores?symbols=` (≤ 40 per call; Gold plan) | `final, label, parts{fundamental,valuation,quality,risk}, shortTerm, longTerm, technicalAsOf` |
| Preview detail (on hover / selection only) | `/api/stocks/<SYM>` | `profile, quote(high52, low52), sparkline{t,c}, returns, keyMetrics(market_cap, pe, pb, roe, debt_to_equity …), strengths, watchouts` |
| Funds | `/api/mf?q=&size=`, `/api/mf/hot`, `/api/mf/scores?codes=` | `code, name, amc, category, plan, nav, change, navDate, r1y, r3y, r5y, aum, ter`; score `final, label, rank, rankOf, pillars` |
| ETFs | `/api/etf?q=&limit=&sort=turnover` | `symbol, name, fundHouse, categoryLabel, price, changePct, ret1y, cagr3y, high52, low52, avgTurnover` |
| Indices | `/api/indices` (279) | `code, name, close, changePct, date` |
| Guides | `/api/learn/search?q=` | `title, sub, to` |
| News | `/api/feed?kind=news&q=&limit=` | `title, symbol, company, date, category, sentiment.band` |
| Holdings | `/api/me/companies` | held symbols (for "Yours" and "Your holdings moving") |

## 9. Performance
- Do **not** fetch `/api/stocks/<SYM>` for every holding when the panel opens (live today fires ~60 such calls, ~6 KB each). Fetch detail only for the selected / hovered row, after 150 ms, and cache it.
- Debounce typing ~90 ms. Batch live prices for the rows on screen. Keep one price per row (live if available, else quote with its time) and use the **same** number in the preview.
