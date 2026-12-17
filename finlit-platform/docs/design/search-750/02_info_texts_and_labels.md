# 02 · Info texts and labels (word for word)

Use these exactly. Trend wording, periods, bands and the 9 alignment labels are the same as the live Prism report (`scoreBands` bundle, finlit_technicals v1.1) — keep both in step.

## 1. Info (i) tips
| Where | Text |
|---|---|
| Table header "Prism Fundamental"; preview card "PRISM FUNDAMENTAL" | A 0–100 score built only from the company's filings: growth & profit, valuation, quality and risk. Price moves do not change it. |
| Table header "Short-term trend"; preview "TECHNICAL TREND" | Technical short term, 5–20 sessions. Describes recent price and trend behaviour from past prices; it does not predict prices and is not a recommendation. Kept apart from the Prism Fundamental score. Updated after every close. |
| Table header "Long-term trend" | Technical long term, 6–18 months. Describes price and trend behaviour from past prices; it does not predict prices and is not a recommendation. Kept apart from the Prism Fundamental score. Updated after every close. |
| Table header "Fund score"; preview "FUND SCORE" | FinLit's 0–100 fund rating from performance, risk, cost and quality, compared with funds in the same category. |
| *Preview only* — Stocks list heading | This preview holds a 290-company sample taken from the live site on 16 Dec. The live list has all 5,878 companies. |
| *Preview only* — stock card without detail | On the live site these load from the company file when the row is hovered. In this preview only 24 companies have them (TD Power, HDFC Bank, TCS, Titan…). |

## 2. Column headings
- Companies: **Price · today | Prism Fundamental | Short-term trend | Long-term trend** (narrower list: Price · today | Fundamental | Technical trend)
- Funds: **NAV · today | Fund score | 1Y return | 3Y a year**
- ETFs: **Price · today | 1Y return | 3Y a year | Traded a day**

## 3. Ratings and trend words
**Prism Fundamental / fund score words:** Strong · Healthy · Average · Weak · Poor (from the API label).

**Trend words** (from the trend score, −100 to +100 — show the word the API sends; it is worked out on the unrounded score, so a rounded ±20 can be either word):
| Score | Word | Meaning (hover text) | Ring colour |
|---|---|---|---|
| 50 or more | Strong uptrend | Price has been rising clearly and steadily | green, deeper fill |
| above 20, under 50 | Uptrend | Price has mostly been rising | green |
| −20 to +20 | Sideways | No clear direction: price is flat or the signals disagree | gold |
| below −20, above −50 | Downtrend | Price has mostly been falling | red |
| −50 or less | Strong downtrend | Price has been falling clearly and steadily | red, deeper fill |
| missing | Not available | No score: a required signal is missing | grey "—" |

Hover text format: "Short-term trend: Uptrend (+41 on a −100 to +100 scale) — Price has mostly been rising".
Periods: **Short term · 5–20 sessions**, **Long term · 6–18 months**. Phone row: "ST Uptrend · LT Downtrend".

## 4. Trend alignment (short-term band × long-term band)
Bands: **+20 or more = up, −20 or less = down, otherwise sideways.** Info line on the report: "Each score falls in a band: up, sideways or down."
| Short | Long | Label (pill + filter option) | Hover text | Colour |
|---|---|---|---|---|
| up | up | Rising on both | Price has been rising in recent weeks and over the past year | green |
| up | sideways | Rising lately | Price has picked up in recent weeks; the longer trend is flat | green |
| up | down | Bounce in a downtrend | Price has risen in recent weeks, but the longer trend is still down | gold |
| sideways | up | Uptrend, pausing | The longer trend is up; recent weeks have gone sideways | green |
| sideways | sideways | No clear trend | Price has moved sideways in recent weeks and over the past year | gold |
| sideways | down | Downtrend, pausing | The longer trend is down; recent weeks have gone sideways | red |
| down | up | Dip in an uptrend | Price has fallen in recent weeks, but the longer trend is still up | green |
| down | sideways | Falling lately | Price has weakened in recent weeks; the longer trend is flat | red |
| down | down | Falling on both | Price has been falling in recent weeks and over the past year | red |
The colour is only a shape and a colour, never advice. Filter label: "Any trend alignment".

## 5. Other texts
- Placeholder: "Company, ticker, fund, ETF, index or page"
- Empty All tab headings: "RECENT SEARCHES" · "TRY" · "RECENTLY VIEWED" · "YOUR HOLDINGS MOVING MOST TODAY" · "LARGE COMPANIES MOVING MOST TODAY" · "JUMP TO A PAGE"
- Try chips: gold etf · nifty 50 · hdfc · bank · flexi cap fund · sector pulse
- Intent lines: "Showing ETFs first because you typed "etf"." / "Showing mutual funds first because you typed "fund"."
- Browse chip: "Browse [Banks · 41 companies →]"; message after click: "Showing Banks companies — clear the filter to see all"
- No results: "No results for "…"" / "Check the spelling, or search by company name, ticker, fund house or page." / "Did you mean"
- Filters, no match: "Nothing matches these filters" / ""…" has results without them." / "Try fewer filters." / "Clear filters"
- Load more: "Show 40 more · 223 left"
- Watchlist messages: "HDFC Bank added to your watchlist" / "HDFC Bank removed from your watchlist"
- Funds second line: "HDFC · Flexi Cap Fund · Direct (regular also)"
- Index list note: "Search any of the 279 NSE and BSE indices by name."
- Footer: "Information only, not advice."
- Tones: Positive · Neutral · Routine · Negative (never "Sentiment 0.00")
- Times on cards: "Just now" · "25 min ago" · "2 h ago" · "Yesterday" · "3 days ago"
