# Revenue and profit forecasting v2, part 1: measured walk-forward test

Run on 13 Dec 2026. Code: `backend/finlit/forecast/` (models, Prophet adapter, walk-forward test, ranges) and `backend/scripts/forecast_test.py`.
Plan: [PLAN.md](PLAN.md). Nothing here is shown on the site yet; these numbers decide Parts 2-4.

```
cd backend
python scripts/forecast_test.py DATA_DIR --index search-index.json --json out.json > report.md        # about 10 s
python scripts/forecast_test.py DATA_DIR --index search-index.json --prophet --workers 4                 # needs the prophet package
```

## Data used

- Source: the public `/api/stocks/{SYMBOL}/financials` endpoint (default statement), one saved response per company, fetched 13 Dec 2026
  (reports generated 28 Nov to 13 Dec 2026). Company list, size, sector and industry: `/api/stocks/search-index`.
- Companies: the search index lists 5,873 companies, but only **1,150 have a published report**; the others answer "queued" or "not shown".
  We asked for about 1,500 and used every company with a report: **1,149** (one failed twice and was skipped).
  Size buckets by today's market value rank in the index: Large (top 100) 100, Mid (101-250) 148, Small (251 and below) 901.
- Years: FY18 to FY26 for most companies (a few start earlier or end in FY27 because their year does not end in March); median 7 reported years,
  at most 9. **749 companies** have at least 5 unbroken years, enough for one annual test (4 to fit, 1 to check).
- Quarters: up to 12 per company (median 12), latest Sep 2026. **850 companies** have at least 9 unbroken quarters.
- Series: revenue (total income for the 5 companies whose revenue line is missing); profit = net profit with one-off items taken out, by the
  Outlook page's rule (`finlit.outlook.model.adjust_profit`), for years and quarters alike. A series is cut where a value is missing or a period
  is skipped.
- Scored estimates: 240,279 (every model, origin and horizon with a later reported figure).

## How the test works

- **Walk-forward, expanding window.** For each company, kind and frequency, every origin with at least 4 years (annual) or 8 quarters (quarterly)
  behind it is a forecast date. Each model sees only the values up to that origin and estimates 1-5 years or 1-4 quarters ahead. The estimate is
  compared with what the company reported later. Why 4 and 8: the damped trend fits three parameters (it needs three one-year errors), the
  company card's 3-year rate needs 4 years, and seasonal naive with growth and the quarterly pattern need two full years of quarters.
- **Models** (`models.py`): naive (last value); drift (past CAGR over the whole window, the card's arithmetic); damped trend (Holt, fitted in log
  space on a fixed grid); Theta (classic, Hyndman-Billah form); seasonal naive, plain and scaled by trailing-four-quarter growth (quarters);
  damped trend and Theta without the quarterly pattern (quarters, for comparison); the combination (median of drift, damped trend and Theta for
  years; of damped trend, Theta and seasonal naive x growth for quarters). For comparison only, unchanged: the **FinLit Outlook model**
  (`finlit.outlook.model.forecast`, default weights; short weights for 1 year, mid for 3, long for 5; sector medians from the peers in this test,
  as of the origin year) and the **company card's CAGR** (span N carried on N years, so only 1, 3 and 5 years). Losses: models switch to the
  values themselves (no logarithm) and say so; the card and the FinLit model refuse a loss base, as they do on the site.
- **Metrics.** MdAPE = median absolute percentage error (reported figures above zero); MAPE is shown but is dominated by companies with a tiny base
  (a revenue of a few lakh) and is not used to rank. MASE = error / mean one-period change in the training window (scale-free; below 1 means
  smaller than a typical past one-period move). Bias = median of (estimate - actual) / actual. Beats naive = share of estimates with a strictly
  smaller error than naive at the same origin. Models are ranked on **the same forecasts** (only rows where every compared model gave an
  estimate). The "gap" columns give the difference in MdAPE and a 90% interval from resampling companies (300 draws), so a gap whose interval
  includes 0 is not a reliable difference.
- **Ranges** (`calibrate.py`): for each kind, frequency, model, horizon and size bucket, the 10th and 90th percentiles of ln(actual / estimate)
  over the walk-forward rows; 80% range = estimate x exp(q10) .. estimate x exp(q90). A bucket with fewer than 50 rows uses the pooled figures.
  **Coverage check:** fitted on earlier origins only (about 60% of rows), checked on later origins (split by date, not at random). A reported
  loss counts as outside a range above zero. A check with fewer than 100 earlier or 30 later rows is "not testable".

## Key numbers

The models recommended below, per horizon, on the same forecasts as naive (and the FinLit model where it gives a figure):

| Kind | Freq | h | Model | n | MdAPE % / MASE | Naive | Gap to naive (90%) | FinLit model | Gap to FinLit (90%) | Beats naive % | Bias % | Held-out coverage % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| revenue | annual | 1 | Combination (median) | 2898 | 11.8 / 1.80 | 14.0 / 1.97 | -2.3 (-2.7 .. -1.7) | 11.3 / 1.76 | +0.4 (-0.0 .. +1.0) | 60.1 | -4.3 | 84.1 |
| revenue | annual | 2 | Combination (median) | 2155 | 20.1 / 2.81 | 24.0 / 3.12 | -3.9 (-4.8 .. -2.8) | - | - | 59.1 | -8.9 | 81.9 |
| revenue | annual | 3 | Combination (median) | 1470 | 29.9 / 4.43 | 32.6 / 4.71 | -2.7 (-4.2 .. -1.2) | 30.3 / 4.28 | -0.4 (-2.3 .. +1.4) | 56.8 | -15.5 | 74.6 |
| revenue | annual | 4 | Combination (median) | 839 | 37.3 / 6.61 | 40.4 / 6.74 | -3.1 (-5.2 .. -1.4) | - | - | 59.5 | -28.1 | 69.9 |
| revenue | annual | 5 | Combination (median) | 287 | 45.4 / 8.54 | 46.9 / 9.41 | -1.5 (-3.8 .. +0.9) | 48.3 / 8.50 | -2.9 (-5.5 .. +0.5) | 62.0 | -42.3 | not testable |
| profit | annual | 1 | Naive (last value) | 2517 | 25.5 / 1.74 | 25.5 / 1.74 | - | 24.2 / 1.71 | +1.3 (+0.2 .. +2.4) | 0.0 | -14.2 | 82.0 |
| profit | annual | 2 | Naive (last value) | 2155 | 39.9 / 2.84 | 39.9 / 2.84 | - | - | - | 0.0 | -27.0 | 78.9 |
| profit | annual | 3 | Naive (last value) | 1272 | 46.9 / 3.81 | 46.9 / 3.81 | - | 45.1 / 3.97 | +1.9 (-1.5 .. +4.8) | 0.0 | -32.3 | 78.7 |
| profit | annual | 4 | Naive (last value) | 839 | 56.8 / 4.82 | 56.8 / 4.82 | - | - | - | 0.0 | -45.2 | 75.8 |
| profit | annual | 5 | Naive (last value) | 243 | 55.4 / 6.80 | 55.4 / 6.80 | - | 65.7 / 8.02 | -10.3 (-17.1 .. -2.4) | 0.0 | -49.8 | not testable |
| revenue | quarterly | 1 | Combination (median) | 3301 | 8.1 / 1.57 | 9.3 / 1.45 | -1.2 (-1.6 .. -0.8) | - | - | 55.5 | -3.1 | 80.9 |
| revenue | quarterly | 2 | Combination (median) | 2451 | 11.3 / 2.08 | 13.4 / 2.20 | -2.1 (-2.7 .. -1.3) | - | - | 57.7 | -6.1 | 78.0 |
| revenue | quarterly | 3 | Combination (median) | 1620 | 13.4 / 2.72 | 15.8 / 2.85 | -2.4 (-3.2 .. -1.8) | - | - | 60.6 | -8.3 | 80.4 |
| revenue | quarterly | 4 | Combination (median) | 803 | 15.6 / 2.99 | 18.9 / 3.51 | -3.3 (-4.3 .. -2.3) | - | - | 63.6 | -10.1 | not testable |
| profit | quarterly | 1 | Theta, no quarterly pattern | 3301 | 23.6 / 1.36 | 22.8 / 1.41 | +0.8 (-0.2 .. +1.8) | - | - | 52.6 | -7.5 | 76.5 |
| profit | quarterly | 2 | Theta, no quarterly pattern | 2451 | 28.9 / 1.78 | 29.6 / 1.85 | -0.7 (-1.9 .. +0.6) | - | - | 53.0 | -10.5 | 75.4 |
| profit | quarterly | 3 | Theta, no quarterly pattern | 1620 | 30.3 / 1.98 | 31.2 / 2.07 | -0.9 (-2.7 .. +0.8) | - | - | 53.1 | -12.7 | 78.4 |
| profit | quarterly | 4 | Theta, no quarterly pattern | 803 | 29.6 / 2.23 | 32.5 / 2.30 | -2.9 (-4.8 .. +0.4) | - | - | 50.1 | -14.2 | not testable |

All the engine's models, per horizon: the one with the lowest median APE. Ranked on the same forecasts. "Lowest median APE" is among the engine's models (naive included). FinLit model and card: horizons 1, 3, 5 only.
"80% range" is the winner's range from all origins (all sizes pooled; the size buckets differ, see below). Coverage: share of later-origin results
inside a range fitted on earlier origins only.

| Kind | Freq | h | n | Lowest median APE (engine) | MdAPE % / MASE | Naive | Gap to naive, pts (90% interval) | FinLit model | Gap to FinLit, pts (90% interval) | Card CAGR | 80% range | Held-out coverage % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| revenue | annual | 1 | 2894 | Combination (median) | 11.7 / 1.46 | 14.0 / 1.63 | -2.3 (-2.8 .. -1.7) | 11.3 / 1.41 | +0.4 (-0.0 .. +1.0) | 13.3 / 2.37 | -19% .. +47% | 84.1 |
| revenue | annual | 2 | 2155 | Combination (median) | 20.1 / 2.81 | 24.0 / 3.12 | -3.9 (-4.8 .. -2.8) | - | - | - | -29% .. +89% | 81.9 |
| revenue | annual | 3 | 1469 | Drift (past CAGR, full window) | 29.4 / 4.54 | 32.6 / 4.71 | -3.2 (-4.8 .. -1.2) | 30.2 / 4.28 | -0.9 (-2.7 .. +0.7) | 32.0 / 6.66 | -44% .. +137% | 74.6 |
| revenue | annual | 4 | 839 | Combination (median) | 37.3 / 6.61 | 40.4 / 6.74 | -3.1 (-5.2 .. -1.4) | - | - | - | -29% .. +224% | 69.9 |
| revenue | annual | 5 | 287 | Theta | 45.2 / 8.54 | 46.9 / 9.41 | -1.6 (-3.7 .. +0.5) | 48.3 / 8.50 | -3.1 (-6.0 .. +0.1) | - | -6% .. +237% | not testable |
| profit | annual | 1 | 2369 | Combination (median) | 24.3 / 1.72 | 24.8 / 1.72 | -0.5 (-1.5 .. +0.7) | 23.2 / 1.68 | +1.1 (-0.2 .. +2.4) | 31.8 / 7.86 | -47% .. +115% | 81.9 |
| profit | annual | 2 | 2155 | Naive (last value) | 39.9 / 2.84 | 39.9 / 2.84 | - | - | - | - | -45% .. +196% | 78.9 |
| profit | annual | 3 | 1130 | Theta | 44.5 / 3.94 | 45.6 / 3.95 | -1.1 (-3.7 .. +1.1) | 43.5 / 4.07 | +0.9 (-2.4 .. +3.8) | 56.5 / 7.90 | -60% .. +274% | 77.5 |
| profit | annual | 4 | 839 | Naive (last value) | 56.8 / 4.82 | 56.8 / 4.82 | - | - | - | - | -46% .. +370% | 75.8 |
| profit | annual | 5 | 243 | Naive (last value) | 55.4 / 6.80 | 55.4 / 6.80 | - | 65.7 / 8.02 | -10.3 (-17.1 .. -2.4) | - | -19% .. +507% | not testable |
| revenue | quarterly | 1 | 3301 | Combination (median) | 8.1 / 1.57 | 9.3 / 1.45 | -1.2 (-1.6 .. -0.8) | - | - | - | -18% .. +30% | 80.9 |
| revenue | quarterly | 2 | 2451 | Combination (median) | 11.3 / 2.08 | 13.4 / 2.20 | -2.1 (-2.7 .. -1.3) | - | - | - | -18% .. +41% | 78.0 |
| revenue | quarterly | 3 | 1620 | Combination (median) | 13.4 / 2.72 | 15.8 / 2.85 | -2.4 (-3.2 .. -1.8) | - | - | - | -19% .. +53% | 80.4 |
| revenue | quarterly | 4 | 803 | Drift (past CAGR, full window) | 15.4 / 3.14 | 18.9 / 3.51 | -3.5 (-4.7 .. -2.2) | - | - | - | -27% .. +50% | not testable |
| profit | quarterly | 1 | 3301 | Naive (last value) | 22.8 / 1.41 | 22.8 / 1.41 | - | - | - | - | -44% .. +102% | 74.0 |
| profit | quarterly | 2 | 2451 | Theta | 28.2 / 1.93 | 29.6 / 1.85 | -1.3 (-3.4 .. +0.3) | - | - | - | -52% .. +119% | 78.4 |
| profit | quarterly | 3 | 1620 | Theta, no quarterly pattern | 30.3 / 1.98 | 31.2 / 2.07 | -0.9 (-2.7 .. +0.8) | - | - | - | -45% .. +164% | 78.4 |
| profit | quarterly | 4 | 803 | Theta, no quarterly pattern | 29.6 / 2.23 | 32.5 / 2.30 | -2.9 (-4.8 .. +0.4) | - | - | - | -46% .. +165% | not testable |

Short reading:
- **Revenue, annual.** The combination beats naive at 1, 2 and 4 years by 2.3-3.9 points of MdAPE (intervals exclude 0); drift is lowest at 3
  years (the combination is 0.5 points behind). The FinLit model is level with the combination at 1 year (11.3% against 11.7%, interval
  -0.0 .. +1.0) and at 3 years (30.2% against 29.9%). The card's CAGR is behind both: 13.3% and 32.0% MdAPE, and its MASE is the worst
  (2.37 and 6.66) because a single year's swing carried on compounds.
- **Profit, annual.** None of the engine's models beats naive by a reliable margin: the combination is 0.5 points closer at 1 year (interval
  -1.5 .. +0.7) and Theta 1.1 points at 3 years (-3.7 .. +1.1); naive is lowest at 2, 4 and 5 years. The FinLit model is 1.3 points closer than
  naive at 1 year on the forecasts both made (24.2% against 25.5%, interval +0.2 .. +2.4), the only reliable gain over naive for annual
  profit, and not reliable at 3 years (+1.9, -1.5 .. +4.8). The card's CAGR is clearly worse than naive
  for profit: 31.8% against 24.8% at 1 year and 56.5% against 45.6% at 3 years. At 5 years the FinLit model is 10.3 points worse than naive
  (243 forecasts).
- **Revenue, quarterly.** The combination beats naive at every quarter ahead (8.1% against 9.3% one quarter ahead, 13.4% against 15.8% three
  ahead; intervals exclude 0). Removing the quarterly pattern helps revenue (Theta 8.1% with it, 8.8% without).
- **Profit, quarterly.** Naive is lowest one quarter ahead (22.8%). Theta without the quarterly pattern has the lowest MASE at every horizon
  (1.36, 1.78, 1.98, 2.23 against naive's 1.41, 1.85, 2.07, 2.30) and the lowest MdAPE three and four quarters ahead, but by 1-3 points with
  intervals that include 0. The quarterly pattern hurts profit (quarterly profit is too irregular for a pattern fitted on two years).
- **Damped trend** never has the lowest error and sometimes explodes on a series with a jump (MASE 18 and 128 at 3 and 4 years for revenue): with 4-8
  values its three fitted parameters chase noise. It stays in the combination only through the median, which ignores one extreme member.
- **Bias.** Every model's estimates ran low at long horizons (median -15% to -45% at 3-5 years): the test years (FY21 to FY26) were years of
  fast growth after FY20-21. Naive runs lowest of all. This is a property of the period, and the ranges carry it (upper ends far above the
  lower ends).

## Prophet on quarters

Prophet 1.6 (the `prophet_model.py` adapter: yearly pattern with 2 Fourier terms, no weekly or daily pattern, default change points, fitted in
log space when positive) was run on the same quarterly origins as the other models, for all 850 companies with a quarterly test.

- **Accuracy: Prophet does not help on quarters.** It is behind the combination at every quarter ahead, for revenue (MdAPE 11.0% against
  8.1% one quarter ahead, 19.2% against 15.6% four ahead) and for profit (30.3% against 23.8%; 43.0% against 30.7%). It is also behind naive
  for profit at every horizon and for revenue one quarter ahead. Its error was smaller than seasonal naive x growth (the plan's bar) in only
  45.0% of 8,175 paired revenue forecasts and 47.7% of paired profit forecasts, and smaller than the combination in 40.2% and 43.1%.
  With 8 to 11 quarters to fit, its trend with change points follows the last few quarters too closely.
- **Cost:** 6,602 fits took 6,833 s of fitting time: **1.03 s a fit, 8.0 s a company** (up to 4 origins x 2 kinds), 28.5 minutes of wall
  time on 4 workers. A single-process check on 30 companies gave the same 0.99 s a fit. The whole engine without Prophet (every other model,
  every company, every origin, both frequencies) runs in about 10 s. For the nightly job (one fit per company and kind) Prophet would add
  about 2 s a company, about 40 minutes of one core for 1,150 companies, plus the library and its compiled fitting engine in the image.

Companies with a quarterly test: 850. Prophet fits: 6602, fitting time 6833 s in total, 1.03 s a fit, 8.04 s a company (each company has up to 4 origins x 2 kinds). Wall time with 4 worker(s): 1713 s.

### Revenue, quarterly, with Prophet (same forecasts)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 3301 | 17 | 68.8 | 9.3 | 19.4 | 1.45 | 1.04 | -4.4 | 0.0 |
| 1 | Seasonal naive (plain) | 3301 | 17 | 1272.1 | 16.2 | 26.9 | 2.48 | 1.80 | -13.5 | 30.6 |
| 1 | Seasonal naive x growth | 3301 | 17 | 19376.7 | 10.0 | 21.9 | 1.92 | 1.10 | -3.3 | 47.2 |
| 1 | Damped trend | 3301 | 17 | 1923.7 | 8.7 | 20.4 | 2.97 | 0.92 | -2.1 | 52.2 |
| 1 | Theta | 3301 | 17 | 1524.4 | 8.1 | 19.1 | 1.56 | 0.85 | -3.2 | 55.9 |
| 1 | Combination (median) | 3301 | 17 | 1554.9 | 8.1 | 19.3 | 1.57 | 0.85 | -3.1 | 55.5 |
| 1 | Prophet | 3301 | 17 | 5924.7 | 11.0 | 22.6 | 1.88 | 1.14 | -2.1 | 45.9 |
| 2 | Naive (last value) | 2451 | 15 | 96.6 | 13.4 | 23.9 | 2.20 | 1.53 | -8.6 | 0.0 |
| 2 | Seasonal naive (plain) | 2451 | 15 | 1415.8 | 16.9 | 27.5 | 2.84 | 1.95 | -14.4 | 36.3 |
| 2 | Seasonal naive x growth | 2451 | 15 | 20718.3 | 12.2 | 24.7 | 2.43 | 1.33 | -5.0 | 53.4 |
| 2 | Damped trend | 2451 | 15 | 3988.7 | 12.0 | 25.3 | 2.84 | 1.35 | -5.0 | 54.1 |
| 2 | Theta | 2451 | 15 | 1230.6 | 11.3 | 22.7 | 2.07 | 1.21 | -6.7 | 57.6 |
| 2 | Combination (median) | 2451 | 15 | 1326.0 | 11.3 | 22.9 | 2.08 | 1.21 | -6.1 | 57.7 |
| 2 | Prophet | 2451 | 15 | 7305.5 | 13.3 | 25.9 | 2.57 | 1.47 | -3.5 | 49.4 |
| 3 | Naive (last value) | 1620 | 11 | 74.0 | 15.8 | 26.5 | 2.85 | 1.87 | -12.5 | 0.0 |
| 3 | Seasonal naive (plain) | 1620 | 11 | 1812.2 | 18.0 | 28.0 | 3.17 | 2.15 | -15.8 | 36.5 |
| 3 | Seasonal naive x growth | 1620 | 11 | 1294.3 | 13.7 | 26.3 | 2.87 | 1.52 | -6.2 | 57.7 |
| 3 | Damped trend | 1620 | 11 | 451.3 | 15.1 | 28.9 | 5.52 | 1.62 | -7.6 | 52.8 |
| 3 | Theta | 1620 | 11 | 106.7 | 13.8 | 25.6 | 2.58 | 1.54 | -9.3 | 59.4 |
| 3 | Combination (median) | 1620 | 11 | 364.9 | 13.4 | 25.4 | 2.72 | 1.47 | -8.3 | 60.6 |
| 3 | Prophet | 1620 | 11 | 378.2 | 17.2 | 31.1 | 3.40 | 1.86 | -6.1 | 47.8 |
| 4 | Naive (last value) | 803 | 9 | 97.0 | 18.9 | 28.4 | 3.51 | 2.24 | -16.6 | 0.0 |
| 4 | Seasonal naive (plain) | 803 | 9 | 97.0 | 18.9 | 28.4 | 3.51 | 2.24 | -16.6 | 0.0 |
| 4 | Seasonal naive x growth | 803 | 9 | 82.7 | 15.5 | 27.4 | 3.05 | 1.65 | -6.7 | 61.6 |
| 4 | Damped trend | 803 | 9 | 794.7 | 16.9 | 29.7 | 3.37 | 1.92 | -10.7 | 56.4 |
| 4 | Theta | 803 | 9 | 169.4 | 15.7 | 27.3 | 3.03 | 1.87 | -12.1 | 65.3 |
| 4 | Combination (median) | 803 | 9 | 170.3 | 15.6 | 26.9 | 2.99 | 1.73 | -10.1 | 63.6 |
| 4 | Prophet | 803 | 9 | 149.9 | 19.2 | 33.4 | 3.86 | 2.14 | -8.0 | 50.7 |

Prophet's error was smaller than seasonal naive x growth in 45.0% of 8175 paired forecasts, and smaller than the combination in 40.2%.

### Profit, quarterly, with Prophet (same forecasts)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 3301 | 401 | 126.6 | 22.8 | 53.1 | 1.41 | 0.92 | -7.4 | 0.0 |
| 1 | Seasonal naive (plain) | 3301 | 401 | 139.4 | 29.1 | 59.8 | 1.80 | 1.17 | -18.3 | 42.4 |
| 1 | Seasonal naive x growth | 3301 | 401 | 216.8 | 27.5 | 59.3 | 1.73 | 1.08 | -4.5 | 44.2 |
| 1 | Damped trend | 3301 | 401 | 188.2 | 26.2 | 59.1 | 1.83 | 1.07 | -4.2 | 44.1 |
| 1 | Theta | 3301 | 401 | 150.5 | 23.9 | 55.1 | 1.53 | 0.96 | -5.5 | 48.3 |
| 1 | Combination (median) | 3301 | 401 | 150.5 | 23.8 | 55.3 | 1.53 | 0.96 | -5.1 | 48.6 |
| 1 | Prophet | 3301 | 401 | 165.3 | 30.3 | 60.4 | 1.80 | 1.14 | -4.3 | 43.0 |
| 2 | Naive (last value) | 2451 | 297 | 104.0 | 29.6 | 60.4 | 1.85 | 1.23 | -12.2 | 0.0 |
| 2 | Seasonal naive (plain) | 2451 | 297 | 107.1 | 30.2 | 60.1 | 2.02 | 1.26 | -19.1 | 46.3 |
| 2 | Seasonal naive x growth | 2451 | 297 | 150.2 | 31.1 | 62.8 | 2.08 | 1.33 | -5.3 | 46.9 |
| 2 | Damped trend | 2451 | 297 | 185.1 | 34.8 | 66.6 | 2.68 | 1.43 | -6.1 | 43.8 |
| 2 | Theta | 2451 | 297 | 116.7 | 28.2 | 59.5 | 1.93 | 1.19 | -8.8 | 50.0 |
| 2 | Combination (median) | 2451 | 297 | 120.5 | 28.8 | 60.3 | 1.94 | 1.19 | -7.6 | 49.5 |
| 2 | Prophet | 2451 | 297 | 125.2 | 34.3 | 62.9 | 2.20 | 1.30 | -4.7 | 45.9 |
| 3 | Naive (last value) | 1620 | 183 | 97.2 | 31.2 | 60.2 | 2.07 | 1.24 | -16.9 | 0.0 |
| 3 | Seasonal naive (plain) | 1620 | 183 | 95.3 | 30.6 | 59.5 | 2.13 | 1.28 | -20.0 | 46.9 |
| 3 | Seasonal naive x growth | 1620 | 183 | 154.7 | 34.1 | 64.7 | 2.26 | 1.39 | -5.7 | 47.7 |
| 3 | Damped trend | 1620 | 183 | 210.8 | 38.3 | 71.5 | 3.67 | 1.62 | -10.1 | 41.4 |
| 3 | Theta | 1620 | 183 | 129.6 | 32.0 | 64.0 | 2.22 | 1.30 | -12.5 | 49.5 |
| 3 | Combination (median) | 1620 | 183 | 128.3 | 32.0 | 64.1 | 2.22 | 1.30 | -11.4 | 49.9 |
| 3 | Prophet | 1620 | 183 | 145.7 | 38.4 | 67.4 | 2.68 | 1.49 | -7.0 | 43.5 |
| 4 | Naive (last value) | 803 | 87 | 74.9 | 32.5 | 59.8 | 2.30 | 1.36 | -20.1 | 0.0 |
| 4 | Seasonal naive (plain) | 803 | 87 | 74.9 | 32.5 | 59.8 | 2.30 | 1.36 | -20.1 | 0.0 |
| 4 | Seasonal naive x growth | 803 | 87 | 146.6 | 33.6 | 65.0 | 2.54 | 1.42 | -4.3 | 45.1 |
| 4 | Damped trend | 803 | 87 | 481.3 | 37.0 | 67.6 | 3.58 | 1.63 | -11.1 | 42.2 |
| 4 | Theta | 803 | 87 | 104.4 | 31.0 | 62.2 | 2.27 | 1.29 | -13.4 | 48.7 |
| 4 | Combination (median) | 803 | 87 | 136.8 | 30.7 | 63.0 | 2.38 | 1.33 | -10.3 | 47.3 |
| 4 | Prophet | 803 | 87 | 131.7 | 43.0 | 70.4 | 3.00 | 1.59 | -7.7 | 39.4 |

Prophet's error was smaller than seasonal naive x growth in 47.7% of 8175 paired forecasts, and smaller than the combination in 43.1%.

## Ranges and their measured coverage

The rule (conformal style): estimate x exp(q10) .. estimate x exp(q90), q from the walk-forward log-ratios for the same kind, frequency, model,
horizon and size bucket. Held-out coverage of the recommended models (fitted on earlier origins, checked on later ones):

| Kind | Freq | Model | h | 80% range (all sizes) | Coverage 10th-90th | 7.5th-92.5th | 5th-95th |
|---|---|---|---:|---:|---:|---:|---:|
| revenue | annual | Combination | 1 | -19% .. +47% | 84.1 | 88.5 | 91.5 |
| revenue | annual | Combination | 2 | -29% .. +89% | 81.9 | 86.6 | 91.0 |
| revenue | annual | Combination | 3 | -36% .. +140% | 74.6 | 79.3 | 88.0 |
| revenue | annual | Combination | 4 | -29% .. +224% | 69.9 | 75.2 | 82.6 |
| revenue | annual | Combination | 5 | -17% .. +291% | not testable | not testable | not testable |
| profit | annual | Naive (latest figure) | 1 | -38% .. +114% | 82.0 | 84.6 | 88.1 |
| profit | annual | Naive (latest figure) | 2 | -45% .. +196% | 78.9 | 83.3 | 87.8 |
| profit | annual | Naive (latest figure) | 3 | -45% .. +275% | 78.7 | 83.2 | 86.7 |
| profit | annual | Naive (latest figure) | 4 | -46% .. +370% | 75.8 | 81.6 | 88.4 |
| profit | annual | Naive (latest figure) | 5 | -19% .. +507% | not testable | not testable | not testable |
| revenue | quarterly | Combination | 1 | -18% .. +30% | 80.9 | 85.7 | 91.0 |
| revenue | quarterly | Combination | 2 | -18% .. +41% | 78.0 | 84.1 | 89.6 |
| revenue | quarterly | Combination | 3 | -19% .. +53% | 80.4 | 85.4 | 90.5 |
| revenue | quarterly | Combination | 4 | -19% .. +56% | not testable | not testable | not testable |
| profit | quarterly | Theta, no quarterly pattern | 1 | -40% .. +115% | 76.5 | 82.2 | 87.1 |
| profit | quarterly | Theta, no quarterly pattern | 2 | -46% .. +151% | 75.4 | 80.4 | 85.9 |
| profit | quarterly | Theta, no quarterly pattern | 3 | -45% .. +164% | 78.4 | 82.5 | 87.3 |
| profit | quarterly | Theta, no quarterly pattern | 4 | -46% .. +165% | not testable | not testable | not testable |

- Annual 1-2 years and quarterly revenue: the 80% range held 78-84% on later origins.
- Annual revenue 3-4 years: the range was too narrow on later origins (75% and 70%); 7.5th-92.5th percentiles gave 79% at 3 years and
  5th-95th gave 83% at 4 years. Annual profit 4 years: 76%, and 82% with 7.5th-92.5th.
- Quarterly profit: 75-78% with 10th-90th; 80-82% with 7.5th-92.5th.
- Not testable: 5 years ahead (almost all its origins share one date, FY21) and 4 quarters ahead (only 28 earlier rows). Their ranges exist but
  were never checked on later origins.
- Size matters: for the combination one year ahead, revenue ranges are -7%..+38% (Large), -12%..+36% (Mid), -23%..+52% (Small); profit
  -25%..+91%, -39%..+88%, -53%..+130%. Full table below.
- No range is given when the estimate is zero or a loss (a ratio is not defined): 12-14% of the annual and quarterly profit estimates.

## Loss years

Profit outcomes that were a loss are not hidden: they are counted in every table ("loss outcomes"), measured by sMAPE and MASE, and left out
only of MAPE, MdAPE and bias, which need a positive base. 353 of 2,904 annual profit outcomes one year ahead and 401 of 3,301 quarterly ones
were losses. Naive gave a loss estimate for 73% of the annual loss years (it repeats a loss); the other models 65-70%. The FinLit model
gives no estimate from a loss year, so all 96 of its annual loss outcomes came from a profitable base and none was estimated as a loss.
In the coverage check a loss outcome counts as outside the range. The card refused 485 annual profit origins (a loss at an end of its window)
and the FinLit model 387.

## RECOMMENDATION

These are the measured results; they describe past accuracy, not future results.

1. **Revenue, annual, 1-5 years: the combination** (median of drift, damped trend and Theta). Lowest or within 0.5 points of the lowest MdAPE
   among the engine's models at every horizon; beats naive by 2.3-3.9 points with intervals that exclude 0 at 1-4 years (1.5 points at 5
   years, interval includes 0); level with the FinLit model at 1 and 3 years. Show it beside "Our model", not instead of it.
2. **Profit, annual: the latest year held flat (naive) as the statistical estimate**, with its measured range. (Superseded on 15 Dec 2026 by the
   owner's decision, known issue "cz": a flat estimate gave every company the same 0% profit and EPS growth, so the page now shows each year's revenue
   estimate x the company's median net margin of its latest 3 years, and the nightly test scores it against naive; docs/forecast/API.md, "Yearly net
   profit". This part 1 test, scripts/forecast_test.py, did not include that model.) No model beat it by a reliable
   margin at any horizon, and naive is lowest at 2, 4 and 5 years. Say on the page that past tests found no statistical model better than
   the latest figure for profit. The FinLit model ("Our model") was 1.3 points closer at 1 year, so the page already shows the better 1-year
   reference; at 5 years it was 10 points further off than naive. When the latest year is a loss, show the flat estimate without a range and
   say why.
3. **Revenue, quarterly, next 4 quarters: the combination** (median of damped trend, Theta and seasonal naive x growth, the first two with the
   quarterly pattern removed). It beats naive at every quarter ahead.
4. **Profit, quarterly: Theta without the quarterly pattern.** Lowest MASE at every horizon and lowest MdAPE 3-4 quarters ahead; the gain over
   naive is small (1-3 points) and not certain. Naive is an equal choice one quarter ahead.
5. **Range rule** (Part 2 refits it on the latest three outcome years only: see "Part 2 change" below): 80% range = estimate x exp(q10) .. x exp(q90) from the walk-forward log-ratios of the shown model, by kind, frequency,
   horizon and size bucket (pooled under 50 rows), refreshed with each nightly run. Use the 7.5th-92.5th percentiles where the held-out check
   fell below 78% (annual revenue 3 years, annual profit 4 years, quarterly profit) and the 5th-95th for annual revenue 4 years. Label the
   5-year and 4-quarter ranges "not yet checked on later results". No range for an estimate of zero or below.
6. **Horizons:** annual 1-3 years and quarters 1-3 rest on the most evidence (1,100-3,300 forecasts each, coverage checked). Four and five years
   rest on 839 and 287 annual forecasts (profit 243), their ranges are very wide (profit 5 years: -19% .. +507% around naive), and 5 years was
   not checkable. If the page keeps 5 years, show the range and the count of past tests next to it.
7. **Damped trend** stays only inside the combination; do not show it on its own (it explodes on series with a jump).
8. **Prophet: leave it out.** It was less accurate than the combination and than seasonal naive x growth at every quarter ahead, for revenue and profit (see the Prophet section), and costs about 1 s a fit. It does not earn its ~300 MB in the image. The adapter stays in the code (it loads without the package and says so), so the test can be repeated when the quarterly history is longer.
9. **Company card (section 06):** the card's past-CAGR carry-forward was measured too (unchanged here). For revenue it is behind the combination
   (13.3% against 11.7% at 1 year; 32.0% against 29.9% at 3 years); for profit it is worse than holding the latest figure flat (31.8% against
   24.8%; 56.5% against 45.6%). Part 6 should show the measured range under each figure.

## Part 2 change: ranges from the latest three outcome years (lead review, 13 Dec 2026)

**Ranges come from how estimates missed in FY24 to FY26 results** (quarters: FY25 to FY27). The pooled ranges above include FY22 and FY23
outcomes, the rebound after the pandemic, which made them far wider and skewed upward. Measured on the same data (q10 / q90 of actual / estimate - 1,
one year ahead, Large): profit, all years -13% / +103%, by outcome year FY22 -11 / +164, FY23 -26 / +115, FY24 +1 / +89, FY25 -12 / +79, FY26 -8 / +55;
revenue, all years -7 / +38, FY22 -1 / +62, FY25 -7 / +15, FY26 -9 / +16.

The rule the nightly job now uses (`finlit/forecast/accuracy.py`; docs/forecast/API.md):
- Window: per kind and frequency, the newest outcome year N (the latest financial year with at least 50 one-period-ahead results) and the two before it.
  Annual rows go by their outcome year, quarterly rows by the financial year their quarter ends in. The ranges, MdAPE and "closer than flat" all use it.
- Percentile pair: fitted on outcome years N-3 .. N-1, checked on year N (this replaces the split by origin date above); 10/90, then 7.5/92.5, then 5/95
  until at least 78% of year N's results fall inside; never narrower than the horizon before.
- A horizon with fewer than 50 results in the window takes the last horizon with its own range widened by sqrt(h / that horizon) in log space, marked
  not checked (not needed on this data).

New ranges (q10 .. q90 or the chosen pair, as % of the estimate) and held-out coverage on the newest year (in brackets per size); "pooled": the
bucket has under 50 rows and the page uses All. 31,666 scored estimates, 2.4 s.

| Kind | Freq | h | Window | Pair | Large | Mid | Small | All | Held-out (All) | MdAPE % (All) |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| revenue | annual | 1 | FY24-FY26 | 10/90 | -9% .. +21% (84.2) | -13% .. +26% (86.3) | -26% .. +39% (84.5) | -20% .. +34% | 84.74 | 9.95 |
| revenue | annual | 2 | FY24-FY26 | 10/90 | -15% .. +53% (82.5) | -21% .. +58% (79.8) | -36% .. +92% (82.3) | -31% .. +79% | 81.91 | 18.96 |
| revenue | annual | 3 | FY24-FY26 | 7.5/92.5 | -21% .. +122% (68.8) | -29% .. +135% (76.2) | -56% .. +209% (81.4) | -46% .. +177% | 79.04 | 29.93 |
| revenue | annual | 4 | FY24-FY26 | 5/95 | -16% .. +311% (97.4) | -36% .. +228% (87.5) | -69% .. +670% (80.7) | -58% .. +469% | 84.12 | 37.34 |
| revenue | annual | 5 | FY24-FY26 | 5/95 | -9% .. +714% n 48, pooled | -22% .. +490% | -47% .. +775% | -42% .. +778% | not checkable | 45.66 |
| revenue | quarterly | 1 | FY25-FY27 | 10/90 | -5% .. +17% (79.8) | -10% .. +20% (80.4) | -21% .. +35% (81.2) | -17% .. +30% | 80.91 | 8.05 |
| revenue | quarterly | 2 | FY25-FY27 | 10/90 | -4% .. +28% (82.5) | -9% .. +27% (80.0) | -21% .. +49% (78.4) | -18% .. +41% | 79.06 | 11.24 |
| revenue | quarterly | 3 | FY25-FY27 | 10/90 | -1% .. +36% | -7% .. +34% | -26% .. +62% | -18% .. +53% | not checkable | 13.4 |
| revenue | quarterly | 4 | FY25-FY27 | 10/90 | -2% .. +42% | -8% .. +35% | -26% .. +68% | -19% .. +56% | not checkable | 15.56 |
| profit | annual | 1 | FY24-FY26 | 10/90 | -9% .. +81% (85.2) | -20% .. +93% (82.3) | -44% .. +114% (79.7) | -37% .. +103% | 80.84 | 25.29 |
| profit | annual | 2 | FY24-FY26 | 10/90 | -10% .. +152% (81.0) | -27% .. +168% (83.8) | -54% .. +213% (77.2) | -46% .. +192% | 78.88 | 38.27 |
| profit | annual | 3 | FY24-FY26 | 10/90 | +3% .. +242% (92.0) | -21% .. +232% (79.6) | -53% .. +313% (76.5) | -45% .. +275% | 79.2 | 49.22 |
| profit | annual | 4 | FY24-FY26 | 7.5/92.5 | -13% .. +352% (91.8) | -25% .. +392% (90.2) | -65% .. +546% (76.5) | -57% .. +493% | 81.22 | 56.8 |
| profit | annual | 5 | FY24-FY26 | 7.5/92.5 | +17% .. +503% n 43, pooled | -14% .. +1028% n 45, pooled | -48% .. +1025% | -29% .. +941% | not checkable | 61.2 |
| profit | quarterly | 1 | FY25-FY27 | 7.5/92.5 | -25% .. +78% (81.1) | -40% .. +95% (85.7) | -56% .. +175% (81.5) | -50% .. +148% | 82.2 | 23.59 |
| profit | quarterly | 2 | FY25-FY27 | 7.5/92.5 | -27% .. +87% (81.6) | -43% .. +133% (85.8) | -60% .. +240% (80.6) | -53% .. +193% | 81.58 | 28.86 |
| profit | quarterly | 3 | FY25-FY27 | 7.5/92.5 | -27% .. +99% | -38% .. +133% | -58% .. +270% | -53% .. +213% | not checkable | 30.28 |
| profit | quarterly | 4 | FY25-FY27 | 7.5/92.5 | -31% .. +128% | -39% .. +95% | -64% .. +279% | -56% .. +225% | not checkable | 29.64 |

Reading: one year ahead the ranges are narrower than the pooled ones (profit, Large: -9% .. +81% against -13% .. +103% over all years; revenue, Large: -9% .. +21%
against -7% .. +38%) and held 79.7% to 86.3% of FY26 results (by kind and size). Three to five years ahead they stay wide: their FY24-FY26 outcomes were estimated from
FY19-FY23 origins, so the pandemic years are still inside those estimates even though the outcomes are recent. Quarterly 3 and 4 quarters ahead can
no longer be checked (all their window outcomes fall in FY27, so there is nothing to fit on in FY24-FY26).

## Part 2 change: ranges scaled to each company's spread (lead review, 13 Dec 2026)

The ranges above are pooled across companies, so a steady company gets the same relative width as a volatile one. The table below shows what that
does: one year ahead, the pooled revenue range held 95% of the steadiest third's FY26 results and only 71% of the most volatile third's.

The scaled rule (`finlit/forecast/accuracy.py`, `backtest.yearly_sd`):
- Spread `sd` of a company = the standard deviation of its yearly log changes (annual: year on year; quarterly: the same quarter a year earlier).
  It needs at least 3 changes and uses only the values up to the origin, so no later figure is used. It is raised to a floor (the 25th percentile of
  the spreads in the window), and a company with fewer than 3 changes uses the median spread. Floor / median on this data: revenue annual 10.5% /
  17.6%, revenue quarterly 5.2% / 9.8%, profit annual 21.7% / 38.3%, profit quarterly 15.1% / 29.6%.
- Score = ln(actual / estimate) / (sd x sqrt(h)). The percentiles of the score are fitted with the same window, pairs, size buckets and check as
  above, and a company's range is estimate x exp(q x sd x sqrt(h)), with sd taken from its own latest history.
- Adoption, per kind, frequency and horizon, checked on the newest outcome year (fitted on the three years before it). The scaled rule is used only
  where it holds at least 78% overall and at least 75% in each third of companies by spread, and its median width (top / bottom of the range) is
  smaller than the pooled rule's. Otherwise the pooled rule stays. A horizon that cannot be checked keeps the rule of the horizon before.

Comparison on the newest outcome year (FY26; quarters FY27). "Held-out %": share of results inside the range fitted on the three years before. "By
spread third": the same for the steadiest, middle and most volatile third of the companies checked. "Median width": the median of top / bottom.

| Kind | Freq | h | Pooled: pair, held-out % | Pooled by spread third (low / mid / high) | Pooled median width | Scaled: pair, held-out % | Scaled by spread third | Scaled median width | Used |
|---|---|---:|---|---|---:|---|---|---:|---|
| revenue | annual | 1 | 10/90, 84.7 | 94.7 / 88.5 / 71.0 | x2.06 | 10/90, 83.5 | 82.0 / 82.4 / 86.1 | x1.56 | **scaled** |
| revenue | annual | 2 | 10/90, 81.9 | 94.6 / 85.7 / 65.5 | x3.24 | 10/90, 85.9 | 82.5 / 86.1 / 89.2 | x2.57 | **scaled** |
| revenue | annual | 3 | 7.5/92.5, 79.0 | 91.9 / 83.7 / 61.5 | x5.96 | 7.5/92.5, 82.1 | 78.9 / 82.2 / 85.1 | x3.85 | **scaled** |
| revenue | annual | 4 | 5/95, 84.1 | 95.6 / 88.5 / 68.3 | x9.53 | 7.5/92.5, 83.0 | 74.9 / 86.8 / 87.4 | x5.59 | **pooled (a third under 75%)** |
| revenue | annual | 5 | 5/95, not checkable | - | - | 7.5/92.5, not checkable | - | - | **pooled (not checkable: as the horizon before)** |
| revenue | quarterly | 1 | 10/90, 80.9 | 95.4 / 88.8 / 58.5 | x1.75 | 10/90, 82.1 | 78.2 / 81.1 / 87.2 | x1.41 | **scaled** |
| revenue | quarterly | 2 | 10/90, 79.1 | 96.1 / 87.6 / 53.5 | x1.86 | 10/90, 80.9 | 72.7 / 81.2 / 88.7 | x1.50 | **pooled (a third under 75%)** |
| revenue | quarterly | 3 | 10/90, not checkable | - | - | 10/90, not checkable | - | - | **pooled (not checkable: as the horizon before)** |
| revenue | quarterly | 4 | 10/90, not checkable | - | - | 10/90, not checkable | - | - | **pooled (not checkable: as the horizon before)** |
| profit | annual | 1 | 10/90, 80.8 | 93.5 / 81.8 / 67.3 | x4.28 | 10/90, 81.9 | 79.9 / 78.5 / 87.4 | x3.40 | **scaled** |
| profit | annual | 2 | 10/90, 78.9 | 94.9 / 75.4 / 66.3 | x7.23 | 10/90, 82.8 | 84.7 / 73.3 / 90.3 | x5.80 | **pooled (a third under 75%)** |
| profit | annual | 3 | 10/90, 79.2 | 95.1 / 74.2 / 68.3 | x9.36 | 10/90, 82.1 | 83.1 / 72.5 / 90.7 | x7.76 | **pooled (a third under 75%)** |
| profit | annual | 4 | 7.5/92.5, 81.2 | 83.7 / 90.0 / 73.4 | x18.65 | 7.5/92.5, 82.3 | 74.8 / 91.4 / 89.9 | x10.61 | **pooled (a third under 75%)** |
| profit | annual | 5 | 7.5/92.5, not checkable | - | - | 7.5/92.5, not checkable | - | - | **pooled (not checkable: as the horizon before)** |
| profit | quarterly | 1 | 7.5/92.5, 82.2 | 95.9 / 81.4 / 69.3 | x6.19 | 10/90, 80.5 | 78.4 / 74.0 / 89.3 | x3.00 | **pooled (a third under 75%)** |
| profit | quarterly | 2 | 7.5/92.5, 81.6 | 95.4 / 78.0 / 71.3 | x8.21 | 10/90, 79.8 | 77.6 / 71.3 / 90.6 | x3.70 | **pooled (a third under 75%)** |
| profit | quarterly | 3 | 7.5/92.5, not checkable | - | - | 10/90, not checkable | - | - | **pooled (not checkable: as the horizon before)** |
| profit | quarterly | 4 | 7.5/92.5, not checkable | - | - | 10/90, not checkable | - | - | **pooled (not checkable: as the horizon before)** |

Reading:
- The pooled rule over-covers steady companies (84% to 96%) and under-covers volatile ones (54% to 73%) at every horizon. The scaled rule brings the
  three thirds within a few points of each other and narrows the median range by 17% to 55%.
- It passes the rule for revenue 1 to 3 years ahead, revenue 1 quarter ahead and profit 1 year ahead, which are now scaled.
- Elsewhere, one third falls just under 75%, so those horizons keep the pooled rule as set:
  - profit 2 to 4 years: the middle third, 72.5% to 74.8%;
  - profit quarters: the middle third, 71.3% to 74.0%;
  - revenue 4 years: the low third, 74.9%;
  - revenue 2 quarters: the low third, 72.7%.
- Example, TCS revenue 1 year ahead: -6% .. +11% (scaled, at the floor spread) against -9% .. +21% (pooled, Large).

Width rule: a range whose top is more than 3 times its bottom (4 until the review of 13 Dec 2026, when RELIANCE showed a 3.4x three-year revenue range) is not shown. The estimate stays, with "Past estimates this far ahead missed by too much
for a useful range.", and every later horizon of the block has no range either. How often that happens, counted on the latest reports of the 1,149
companies (the rule in use per horizon, size bucket as on the page):

| Kind | Freq | h | Method | Range shown | Too wide (no range) | % too wide | No range, other reason |
|---|---|---:|---|---:|---:|---:|---:|
| profit | annual | 1 | scaled | 549 | 290 | 35% | 96 |
| profit | annual | 2 | pooled | 186 | 653 | 78% | 96 |
| profit | annual | 3 | pooled | 79 | 760 | 91% | 96 |
| profit | annual | 4 | pooled | 0 | 839 | 100% | 96 |
| profit | annual | 5 | pooled | 0 | 839 | 100% | 96 |
| profit | quarterly | 1 | pooled | 209 | 557 | 73% | 95 |
| profit | quarterly | 2 | pooled | 82 | 685 | 89% | 94 |
| profit | quarterly | 3 | pooled | 82 | 682 | 89% | 97 |
| profit | quarterly | 4 | pooled | 82 | 682 | 89% | 97 |
| revenue | annual | 1 | scaled | 848 | 84 | 9% | 0 |
| revenue | annual | 2 | scaled | 753 | 179 | 19% | 0 |
| revenue | annual | 3 | scaled | 548 | 384 | 41% | 0 |
| revenue | annual | 4 | pooled | 0 | 932 | 100% | 0 |
| revenue | annual | 5 | pooled | 0 | 932 | 100% | 0 |
| revenue | quarterly | 1 | scaled | 755 | 101 | 12% | 5 |
| revenue | quarterly | 2 | pooled | 756 | 101 | 12% | 4 |
| revenue | quarterly | 3 | pooled | 757 | 100 | 12% | 4 |
| revenue | quarterly | 4 | pooled | 756 | 99 | 12% | 6 |

So four and five years ahead no range is shown at all (the pooled ranges there run from about x9 to x19), and most profit ranges beyond one year are
not shown. The flat profit estimate ran below later results for Large companies three years ahead, so their pooled range lies above the estimate
(TCS FY29: 49,210, range 50,841 .. 168,481).

Samples (crore; scaled ranges use the company's spread, shown after the bar):
```
TCS (Large)
  revenue annual: FY27 285,880 [267,568..317,822] scaled; FY29 326,359 [286,059..568,066] scaled; FY31 370,620 no range (too wide) | spread 10.5% (floor; own 5.1%)
  revenue quarterly: Dec 2026 73,018 [70,339..81,173] scaled | spread 5.2% (floor)
  profit annual: FY27 49,210 [46,235..65,760] scaled; FY29 49,210 [50,841..168,481] pooled; FY31 no range (too wide)
  profit quarterly: Dec 2026 13,890 [10,377..24,759] pooled
RELIANCE (Large)
  revenue annual: FY27 1,132,432 [1,005,153..1,370,437] scaled; FY29 1,257,154 [991,512..3,411,138] scaled; FY31 no range (too wide) | spread 19.0% (own)
  revenue quarterly: Dec 2026 340,509 [323,060..395,230] scaled | spread 7.3% (own)
  profit annual: FY27 80,775 [75,892..107,940] scaled; FY29 80,775 [83,451..276,551] pooled; FY31 no range (too wide)
  profit quarterly: Dec 2026 21,613 [16,147..38,526] pooled
KEI (Small)
  revenue annual: FY27 13,614 [11,643..15,897] scaled; FY29 18,477 [12,755..34,661] scaled; FY31 no range (too wide) | spread 13.4% (own)
  revenue quarterly: Dec 2026 3,986 [3,753..4,403] scaled | spread 5.2% (floor)
  profit annual: FY27 918 [711..1,327] scaled; FY29 and FY31 no range (too wide)
  profit quarterly: Dec 2026 273 no range (too wide)
GMDCLTD (Small, volatile)
  revenue annual: FY27 2,787 [1,839..4,208] scaled; FY29 and FY31 no range (too wide) | spread 35.7% (own)
  revenue quarterly: Dec 2026 993 [766..1,523] scaled | spread 22.4% (own)
  profit annual: FY27, FY29, FY31 562, no range (too wide) | spread 70.9% (own)
  profit quarterly: Dec 2026 160, no range (too wide)
```

## Caveats

- **Survivors only.** The companies are those listed with a published report today. Companies that were delisted or failed are not in the test,
  so errors are likely understated.
- **One growth period.** Annual outcomes are FY22 to FY26 and quarterly outcomes Dec 2025 to Sep 2026. A slower or falling period would give
  different errors and a different bias; the ranges should be refitted as new results arrive (Part 2).
- **Short histories.** At most 9 years and 12 quarters. Five years ahead rests on 287 revenue forecasts, all from one origin year; four quarters
  ahead on 803, all from about one origin date. Quarterly results describe one year of outcomes.
- **Size buckets** use today's market value (a company's size at the origin may have differed).
- **The FinLit model's sector medians** come from the peers in this test (1,149 companies), not from the full screener, so its sector inputs
  differ somewhat from the site's.
- **Restated figures** are used as stored today; a company that restated a year is tested against the restated value.
- **Tiny bases.** A few companies report revenue or profit of a few lakh; their percentage errors run into thousands and dominate MAPE. Rankings
  use MdAPE and MASE for this reason.
- **Not advice.** These are measured errors of simple methods on past filings. They describe how far past estimates were from what was
  reported; they do not say what a company will report.

## Full output of the test

240279 scored estimates in 7 s.

- Companies loaded: 1149 (Large 100, Mid 148, Small 901); 5 use total income as revenue.
- Financial years seen: FY12 to FY27; reported years per company: median 7, max 9.
- Quarters seen: 2005-06-30 to 2026-09-30; reported quarters per company: median 12, max 12.
- Companies with at least one scored forecast: profit annual 749, profit quarterly 850, revenue annual 749, revenue quarterly 850

### Revenue, annual: all statistical models on the same forecasts

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2904 | 6 | 123.9 | 14.0 | 23.3 | 1.97 | 1.10 | -10.5 | 0.0 |
| 1 | Drift (past CAGR, full window) | 2904 | 6 | 103.3 | 11.8 | 22.0 | 1.78 | 0.90 | -1.4 | 58.3 |
| 1 | Damped trend | 2904 | 6 | 158.4 | 13.3 | 25.1 | 2.09 | 1.03 | -4.2 | 52.0 |
| 1 | Theta | 2904 | 6 | 111.0 | 12.5 | 22.9 | 1.86 | 0.93 | -6.9 | 60.5 |
| 1 | Combination (median) | 2904 | 6 | 103.2 | 11.8 | 22.2 | 1.80 | 0.90 | -4.4 | 60.0 |
| 2 | Naive (last value) | 2155 | 4 | 574.5 | 24.0 | 36.1 | 3.12 | 2.04 | -19.2 | 0.0 |
| 2 | Drift (past CAGR, full window) | 2155 | 4 | 447.4 | 20.6 | 34.6 | 2.85 | 1.67 | -3.4 | 57.3 |
| 2 | Damped trend | 2155 | 4 | 528.6 | 23.0 | 38.4 | 4.45 | 1.92 | -8.2 | 52.8 |
| 2 | Theta | 2155 | 4 | 533.9 | 20.7 | 34.5 | 2.85 | 1.68 | -13.1 | 58.7 |
| 2 | Combination (median) | 2155 | 4 | 492.2 | 20.1 | 34.2 | 2.81 | 1.64 | -8.9 | 59.1 |
| 3 | Naive (last value) | 1473 | 2 | 779.5 | 32.6 | 45.5 | 4.70 | 3.04 | -27.0 | 0.0 |
| 3 | Drift (past CAGR, full window) | 1473 | 2 | 542.8 | 29.4 | 44.9 | 4.56 | 2.63 | -8.0 | 55.4 |
| 3 | Damped trend | 1473 | 2 | 699.8 | 32.7 | 49.6 | 18.29 | 3.01 | -15.1 | 51.4 |
| 3 | Theta | 1473 | 2 | 712.3 | 29.9 | 44.3 | 4.33 | 2.63 | -21.1 | 56.4 |
| 3 | Combination (median) | 1473 | 2 | 540.1 | 29.9 | 44.3 | 4.43 | 2.62 | -15.5 | 56.7 |
| 4 | Naive (last value) | 839 | 1 | 174.6 | 40.4 | 56.9 | 6.74 | 4.42 | -36.3 | 0.0 |
| 4 | Drift (past CAGR, full window) | 839 | 1 | 170.9 | 37.6 | 55.1 | 6.89 | 3.84 | -19.7 | 56.1 |
| 4 | Damped trend | 839 | 1 | 1847.0 | 40.9 | 60.1 | 128.39 | 4.40 | -28.0 | 53.6 |
| 4 | Theta | 839 | 1 | 142.0 | 38.3 | 54.7 | 6.19 | 3.80 | -32.2 | 57.3 |
| 4 | Combination (median) | 839 | 1 | 147.9 | 37.3 | 54.8 | 6.61 | 3.71 | -28.1 | 59.5 |
| 5 | Naive (last value) | 287 | 0 | 116.3 | 46.9 | 66.8 | 9.41 | 6.63 | -45.5 | 0.0 |
| 5 | Drift (past CAGR, full window) | 287 | 0 | 98.3 | 46.0 | 64.4 | 8.43 | 5.71 | -35.3 | 56.4 |
| 5 | Damped trend | 287 | 0 | 74.8 | 47.4 | 69.8 | 9.07 | 6.62 | -42.5 | 51.9 |
| 5 | Theta | 287 | 0 | 100.6 | 45.2 | 62.0 | 8.54 | 5.86 | -42.9 | 64.8 |
| 5 | Combination (median) | 287 | 0 | 92.4 | 45.4 | 64.7 | 8.54 | 5.70 | -42.3 | 62.0 |

### Revenue, annual: origins where a model gave no estimate

| Model | Origins refused |
|---|---:|
| Company card CAGR | 10 |
| FinLit Outlook model | 6 |

### Profit, annual: all statistical models on the same forecasts

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2904 | 353 | 173.5 | 26.8 | 55.3 | 1.79 | 1.07 | -15.9 | 0.0 |
| 1 | Drift (past CAGR, full window) | 2904 | 353 | 243.7 | 29.1 | 58.1 | 1.92 | 1.14 | -0.3 | 46.2 |
| 1 | Damped trend | 2904 | 353 | 301193.9 | 32.5 | 61.4 | 1.99 | 1.16 | -5.1 | 44.2 |
| 1 | Theta | 2904 | 353 | 177119.7 | 27.6 | 58.2 | 1.80 | 1.01 | -10.0 | 49.7 |
| 1 | Combination (median) | 2904 | 353 | 177158.3 | 27.4 | 57.2 | 1.81 | 1.03 | -5.4 | 48.7 |
| 2 | Naive (last value) | 2155 | 259 | 181.6 | 39.9 | 70.4 | 2.84 | 1.69 | -27.0 | 0.0 |
| 2 | Drift (past CAGR, full window) | 2155 | 259 | 380.3 | 47.4 | 75.3 | 3.96 | 2.04 | 1.8 | 42.2 |
| 2 | Damped trend | 2155 | 259 | 651.3 | 47.5 | 77.2 | 3.90 | 1.93 | -8.2 | 42.2 |
| 2 | Theta | 2155 | 259 | 149.7 | 41.0 | 72.5 | 2.86 | 1.68 | -17.5 | 49.6 |
| 2 | Combination (median) | 2155 | 259 | 338.3 | 42.2 | 72.9 | 3.03 | 1.80 | -8.1 | 46.9 |
| 3 | Naive (last value) | 1473 | 174 | 107.3 | 49.2 | 80.2 | 3.77 | 2.17 | -37.2 | 0.0 |
| 3 | Drift (past CAGR, full window) | 1473 | 174 | 262.0 | 56.9 | 84.3 | 5.08 | 2.79 | -0.3 | 42.2 |
| 3 | Damped trend | 1473 | 174 | 3272.2 | 58.3 | 87.0 | 10.85 | 2.69 | -13.1 | 42.0 |
| 3 | Theta | 1473 | 174 | 138.9 | 49.2 | 80.7 | 3.79 | 2.24 | -23.8 | 48.9 |
| 3 | Combination (median) | 1473 | 174 | 192.0 | 49.4 | 81.0 | 4.25 | 2.41 | -13.1 | 47.7 |
| 4 | Naive (last value) | 839 | 85 | 94.2 | 56.8 | 86.1 | 4.82 | 2.66 | -45.2 | 0.0 |
| 4 | Drift (past CAGR, full window) | 839 | 85 | 569.8 | 70.2 | 93.8 | 8.58 | 3.91 | 1.6 | 39.7 |
| 4 | Damped trend | 839 | 85 | 19852.3 | 68.5 | 95.7 | 50.77 | 3.53 | -19.9 | 40.2 |
| 4 | Theta | 839 | 85 | 162.0 | 58.4 | 87.9 | 4.96 | 2.98 | -30.3 | 46.6 |
| 4 | Combination (median) | 839 | 85 | 374.3 | 63.4 | 89.5 | 6.14 | 3.25 | -16.9 | 44.1 |
| 5 | Naive (last value) | 287 | 16 | 90.4 | 61.4 | 94.4 | 6.30 | 3.46 | -55.8 | 0.0 |
| 5 | Drift (past CAGR, full window) | 287 | 16 | 375.4 | 75.0 | 99.8 | 13.02 | 5.38 | -12.4 | 37.6 |
| 5 | Damped trend | 287 | 16 | 302.7 | 73.2 | 102.8 | 12.59 | 4.77 | -37.3 | 39.0 |
| 5 | Theta | 287 | 16 | 115.4 | 67.4 | 94.7 | 6.41 | 3.62 | -44.5 | 46.0 |
| 5 | Combination (median) | 287 | 16 | 166.1 | 70.9 | 96.4 | 7.83 | 4.18 | -37.0 | 42.5 |

### Profit, annual: origins where a model gave no estimate

| Model | Origins refused |
|---|---:|
| Company card CAGR | 485 |
| FinLit Outlook model | 387 |

### Revenue, quarterly: all statistical models on the same forecasts

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 3301 | 17 | 68.8 | 9.3 | 19.4 | 1.45 | 1.04 | -4.4 | 0.0 |
| 1 | Seasonal naive (plain) | 3301 | 17 | 1272.1 | 16.2 | 26.9 | 2.48 | 1.80 | -13.5 | 30.6 |
| 1 | Seasonal naive x growth | 3301 | 17 | 19376.7 | 10.0 | 21.9 | 1.92 | 1.10 | -3.3 | 47.2 |
| 1 | Drift (past CAGR, full window) | 3301 | 17 | 72.2 | 9.0 | 19.9 | 1.38 | 0.93 | -1.4 | 54.0 |
| 1 | Damped trend | 3301 | 17 | 1923.7 | 8.7 | 20.4 | 2.97 | 0.92 | -2.1 | 52.2 |
| 1 | Damped trend, no quarterly pattern | 3301 | 17 | 112.1 | 9.2 | 19.6 | 1.42 | 0.95 | -3.0 | 53.7 |
| 1 | Theta | 3301 | 17 | 1524.4 | 8.1 | 19.1 | 1.56 | 0.85 | -3.2 | 55.9 |
| 1 | Theta, no quarterly pattern | 3301 | 17 | 62.8 | 8.8 | 18.2 | 1.34 | 0.90 | -3.8 | 60.2 |
| 1 | Combination (median) | 3301 | 17 | 1554.9 | 8.1 | 19.3 | 1.57 | 0.85 | -3.1 | 55.5 |
| 2 | Naive (last value) | 2451 | 15 | 96.6 | 13.4 | 23.9 | 2.20 | 1.53 | -8.6 | 0.0 |
| 2 | Seasonal naive (plain) | 2451 | 15 | 1415.8 | 16.9 | 27.5 | 2.84 | 1.95 | -14.4 | 36.3 |
| 2 | Seasonal naive x growth | 2451 | 15 | 20718.3 | 12.2 | 24.7 | 2.43 | 1.33 | -5.0 | 53.4 |
| 2 | Drift (past CAGR, full window) | 2451 | 15 | 114.2 | 12.1 | 24.5 | 2.02 | 1.36 | -3.1 | 56.3 |
| 2 | Damped trend | 2451 | 15 | 3988.7 | 12.0 | 25.3 | 2.84 | 1.35 | -5.0 | 54.1 |
| 2 | Damped trend, no quarterly pattern | 2451 | 15 | 199.7 | 12.8 | 24.7 | 2.13 | 1.37 | -6.0 | 54.0 |
| 2 | Theta | 2451 | 15 | 1230.6 | 11.3 | 22.7 | 2.07 | 1.21 | -6.7 | 57.6 |
| 2 | Theta, no quarterly pattern | 2451 | 15 | 88.1 | 12.3 | 22.4 | 1.98 | 1.30 | -6.8 | 62.5 |
| 2 | Combination (median) | 2451 | 15 | 1326.0 | 11.3 | 22.9 | 2.08 | 1.21 | -6.1 | 57.7 |
| 3 | Naive (last value) | 1620 | 11 | 74.0 | 15.8 | 26.5 | 2.85 | 1.87 | -12.5 | 0.0 |
| 3 | Seasonal naive (plain) | 1620 | 11 | 1812.2 | 18.0 | 28.0 | 3.17 | 2.15 | -15.8 | 36.5 |
| 3 | Seasonal naive x growth | 1620 | 11 | 1294.3 | 13.7 | 26.3 | 2.87 | 1.52 | -6.2 | 57.7 |
| 3 | Drift (past CAGR, full window) | 1620 | 11 | 50.7 | 14.2 | 27.1 | 2.52 | 1.57 | -4.1 | 57.5 |
| 3 | Damped trend | 1620 | 11 | 451.3 | 15.1 | 28.9 | 5.52 | 1.62 | -7.6 | 52.8 |
| 3 | Damped trend, no quarterly pattern | 1620 | 11 | 136.1 | 14.9 | 27.1 | 2.69 | 1.60 | -9.3 | 57.7 |
| 3 | Theta | 1620 | 11 | 106.7 | 13.8 | 25.6 | 2.58 | 1.54 | -9.3 | 59.4 |
| 3 | Theta, no quarterly pattern | 1620 | 11 | 52.5 | 13.7 | 24.6 | 2.48 | 1.48 | -8.9 | 66.4 |
| 3 | Combination (median) | 1620 | 11 | 364.9 | 13.4 | 25.4 | 2.72 | 1.47 | -8.3 | 60.6 |
| 4 | Naive (last value) | 803 | 9 | 97.0 | 18.9 | 28.4 | 3.51 | 2.24 | -16.6 | 0.0 |
| 4 | Seasonal naive (plain) | 803 | 9 | 97.0 | 18.9 | 28.4 | 3.51 | 2.24 | -16.6 | 0.0 |
| 4 | Seasonal naive x growth | 803 | 9 | 82.7 | 15.5 | 27.4 | 3.05 | 1.65 | -6.7 | 61.6 |
| 4 | Drift (past CAGR, full window) | 803 | 9 | 44.3 | 15.4 | 28.3 | 3.14 | 1.69 | -6.3 | 61.1 |
| 4 | Damped trend | 803 | 9 | 794.7 | 16.9 | 29.7 | 3.37 | 1.92 | -10.7 | 56.4 |
| 4 | Damped trend, no quarterly pattern | 803 | 9 | 48.9 | 17.2 | 30.4 | 3.51 | 1.90 | -12.1 | 58.0 |
| 4 | Theta | 803 | 9 | 169.4 | 15.7 | 27.3 | 3.03 | 1.87 | -12.1 | 65.3 |
| 4 | Theta, no quarterly pattern | 803 | 9 | 56.7 | 15.4 | 27.1 | 3.04 | 1.84 | -12.2 | 66.5 |
| 4 | Combination (median) | 803 | 9 | 170.3 | 15.6 | 26.9 | 2.99 | 1.73 | -10.1 | 63.6 |

### Profit, quarterly: all statistical models on the same forecasts

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 3301 | 401 | 126.6 | 22.8 | 53.1 | 1.41 | 0.92 | -7.4 | 0.0 |
| 1 | Seasonal naive (plain) | 3301 | 401 | 139.4 | 29.1 | 59.8 | 1.80 | 1.17 | -18.3 | 42.4 |
| 1 | Seasonal naive x growth | 3301 | 401 | 216.8 | 27.5 | 59.3 | 1.73 | 1.08 | -4.5 | 44.2 |
| 1 | Drift (past CAGR, full window) | 3301 | 401 | 144.8 | 24.0 | 54.5 | 1.47 | 0.94 | -2.0 | 43.5 |
| 1 | Damped trend | 3301 | 401 | 188.2 | 26.2 | 59.1 | 1.83 | 1.07 | -4.2 | 44.1 |
| 1 | Damped trend, no quarterly pattern | 3301 | 401 | 168.4 | 24.9 | 55.0 | 1.49 | 0.91 | -5.8 | 48.9 |
| 1 | Theta | 3301 | 401 | 150.5 | 23.9 | 55.1 | 1.53 | 0.96 | -5.5 | 48.3 |
| 1 | Theta, no quarterly pattern | 3301 | 401 | 112.0 | 23.6 | 53.3 | 1.36 | 0.87 | -7.5 | 52.6 |
| 1 | Combination (median) | 3301 | 401 | 150.5 | 23.8 | 55.3 | 1.53 | 0.96 | -5.1 | 48.6 |
| 2 | Naive (last value) | 2451 | 297 | 104.0 | 29.6 | 60.4 | 1.85 | 1.23 | -12.2 | 0.0 |
| 2 | Seasonal naive (plain) | 2451 | 297 | 107.1 | 30.2 | 60.1 | 2.02 | 1.26 | -19.1 | 46.3 |
| 2 | Seasonal naive x growth | 2451 | 297 | 150.2 | 31.1 | 62.8 | 2.08 | 1.33 | -5.3 | 46.9 |
| 2 | Drift (past CAGR, full window) | 2451 | 297 | 139.0 | 33.0 | 63.6 | 2.01 | 1.34 | -2.8 | 41.2 |
| 2 | Damped trend | 2451 | 297 | 185.1 | 34.8 | 66.6 | 2.68 | 1.43 | -6.1 | 43.8 |
| 2 | Damped trend, no quarterly pattern | 2451 | 297 | 309.9 | 31.2 | 62.3 | 2.63 | 1.21 | -8.5 | 46.7 |
| 2 | Theta | 2451 | 297 | 116.7 | 28.2 | 59.5 | 1.93 | 1.19 | -8.8 | 50.0 |
| 2 | Theta, no quarterly pattern | 2451 | 297 | 94.9 | 28.9 | 59.8 | 1.78 | 1.10 | -10.5 | 53.0 |
| 2 | Combination (median) | 2451 | 297 | 120.5 | 28.8 | 60.3 | 1.94 | 1.19 | -7.6 | 49.5 |
| 3 | Naive (last value) | 1620 | 183 | 97.2 | 31.2 | 60.2 | 2.07 | 1.24 | -16.9 | 0.0 |
| 3 | Seasonal naive (plain) | 1620 | 183 | 95.3 | 30.6 | 59.5 | 2.13 | 1.28 | -20.0 | 46.9 |
| 3 | Seasonal naive x growth | 1620 | 183 | 154.7 | 34.1 | 64.7 | 2.26 | 1.39 | -5.7 | 47.7 |
| 3 | Drift (past CAGR, full window) | 1620 | 183 | 131.7 | 35.8 | 64.4 | 2.29 | 1.41 | -2.4 | 41.2 |
| 3 | Damped trend | 1620 | 183 | 210.8 | 38.3 | 71.5 | 3.67 | 1.62 | -10.1 | 41.4 |
| 3 | Damped trend, no quarterly pattern | 1620 | 183 | 121.5 | 31.5 | 61.5 | 16.13 | 1.25 | -11.2 | 48.5 |
| 3 | Theta | 1620 | 183 | 129.6 | 32.0 | 64.0 | 2.22 | 1.30 | -12.5 | 49.5 |
| 3 | Theta, no quarterly pattern | 1620 | 183 | 111.3 | 30.3 | 60.2 | 1.98 | 1.11 | -12.7 | 53.1 |
| 3 | Combination (median) | 1620 | 183 | 128.3 | 32.0 | 64.1 | 2.22 | 1.30 | -11.4 | 49.9 |
| 4 | Naive (last value) | 803 | 87 | 74.9 | 32.5 | 59.8 | 2.30 | 1.36 | -20.1 | 0.0 |
| 4 | Seasonal naive (plain) | 803 | 87 | 74.9 | 32.5 | 59.8 | 2.30 | 1.36 | -20.1 | 0.0 |
| 4 | Seasonal naive x growth | 803 | 87 | 146.6 | 33.6 | 65.0 | 2.54 | 1.42 | -4.3 | 45.1 |
| 4 | Drift (past CAGR, full window) | 803 | 87 | 139.3 | 37.6 | 66.0 | 2.71 | 1.51 | -1.6 | 41.5 |
| 4 | Damped trend | 803 | 87 | 481.3 | 37.0 | 67.6 | 3.58 | 1.63 | -11.1 | 42.2 |
| 4 | Damped trend, no quarterly pattern | 803 | 87 | 147984.7 | 35.9 | 64.5 | 376.09 | 1.47 | -15.4 | 44.7 |
| 4 | Theta | 803 | 87 | 104.4 | 31.0 | 62.2 | 2.27 | 1.29 | -13.4 | 48.7 |
| 4 | Theta, no quarterly pattern | 803 | 87 | 94.7 | 29.6 | 61.8 | 2.23 | 1.30 | -14.2 | 50.1 |
| 4 | Combination (median) | 803 | 87 | 136.8 | 30.7 | 63.0 | 2.38 | 1.33 | -10.3 | 47.3 |

### Profit: forecasts whose reported figure was a loss (left out of MAPE, shown here)

| Freq | h | Model | Loss outcomes | Estimate was also a loss % | sMAPE % |
|---|---:|---:|---:|---:|---:|
| annual | 1 | Naive (last value) | 353 | 72.8 | 103.8 |
| annual | 1 | Drift (past CAGR, full window) | 353 | 64.6 | 119.4 |
| annual | 1 | Damped trend | 353 | 67.4 | 119.3 |
| annual | 1 | Theta | 353 | 69.7 | 115.8 |
| annual | 1 | Combination (median) | 353 | 68.3 | 117.2 |
| annual | 1 | FinLit Outlook model | 96 | 0.0 | 200.0 |
| annual | 5 | Naive (last value) | 16 | 75.0 | 119.6 |
| annual | 5 | Drift (past CAGR, full window) | 16 | 56.2 | 134.1 |
| annual | 5 | Damped trend | 16 | 56.2 | 147.4 |
| annual | 5 | Theta | 16 | 56.2 | 135.1 |
| annual | 5 | Combination (median) | 16 | 56.2 | 132.6 |
| annual | 5 | FinLit Outlook model | 4 | 0.0 | 200.0 |
| quarterly | 1 | Naive (last value) | 401 | 67.3 | 110.0 |
| quarterly | 1 | Seasonal naive (plain) | 401 | 67.1 | 117.4 |
| quarterly | 1 | Seasonal naive x growth | 401 | 65.6 | 120.3 |
| quarterly | 1 | Drift (past CAGR, full window) | 401 | 64.3 | 114.2 |
| quarterly | 1 | Damped trend | 401 | 65.3 | 120.7 |
| quarterly | 1 | Damped trend, no quarterly pattern | 401 | 65.6 | 112.2 |
| quarterly | 1 | Theta | 401 | 68.8 | 113.6 |
| quarterly | 1 | Theta, no quarterly pattern | 401 | 66.3 | 114.7 |
| quarterly | 1 | Combination (median) | 401 | 67.8 | 114.4 |
| quarterly | 4 | Naive (last value) | 87 | 72.4 | 115.3 |
| quarterly | 4 | Seasonal naive (plain) | 87 | 72.4 | 115.3 |
| quarterly | 4 | Seasonal naive x growth | 87 | 71.3 | 130.2 |
| quarterly | 4 | Drift (past CAGR, full window) | 87 | 63.2 | 129.2 |
| quarterly | 4 | Damped trend | 87 | 65.5 | 124.1 |
| quarterly | 4 | Damped trend, no quarterly pattern | 87 | 73.6 | 114.8 |
| quarterly | 4 | Theta | 87 | 77.0 | 116.2 |
| quarterly | 4 | Theta, no quarterly pattern | 87 | 75.9 | 122.5 |
| quarterly | 4 | Combination (median) | 87 | 70.1 | 123.7 |

### Revenue, annual: against the existing FinLit model and the company card (same forecasts, horizons 1, 3, 5)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2894 | 2 | 123.9 | 14.0 | 23.0 | 1.63 | 1.10 | -10.5 | 0.0 |
| 1 | Drift (past CAGR, full window) | 2894 | 2 | 103.2 | 11.8 | 21.6 | 1.43 | 0.89 | -1.4 | 58.5 |
| 1 | Damped trend | 2894 | 2 | 158.5 | 13.2 | 24.6 | 1.75 | 1.04 | -4.1 | 52.1 |
| 1 | Theta | 2894 | 2 | 111.0 | 12.5 | 22.4 | 1.51 | 0.93 | -6.9 | 60.6 |
| 1 | Combination (median) | 2894 | 2 | 103.1 | 11.7 | 21.7 | 1.46 | 0.90 | -4.3 | 60.1 |
| 1 | Company card CAGR | 2894 | 2 | 288.3 | 13.3 | 25.3 | 2.37 | 1.06 | 0.7 | 50.0 |
| 1 | FinLit Outlook model | 2894 | 2 | 122.3 | 11.3 | 21.0 | 1.41 | 0.87 | 0.9 | 57.6 |
| 3 | Naive (last value) | 1469 | 0 | 780.3 | 32.6 | 45.4 | 4.71 | 3.04 | -27.0 | 0.0 |
| 3 | Drift (past CAGR, full window) | 1469 | 0 | 540.2 | 29.4 | 44.7 | 4.54 | 2.63 | -8.0 | 55.5 |
| 3 | Damped trend | 1469 | 0 | 699.9 | 32.6 | 49.4 | 18.31 | 3.01 | -15.1 | 51.5 |
| 3 | Theta | 1469 | 0 | 712.5 | 29.9 | 44.2 | 4.34 | 2.63 | -21.1 | 56.6 |
| 3 | Combination (median) | 1469 | 0 | 539.8 | 29.9 | 44.2 | 4.43 | 2.62 | -15.5 | 56.8 |
| 3 | Company card CAGR | 1469 | 0 | 562.8 | 32.0 | 46.9 | 6.66 | 2.87 | -5.6 | 52.9 |
| 3 | FinLit Outlook model | 1469 | 0 | 665.4 | 30.2 | 41.8 | 4.28 | 2.73 | 1.2 | 56.3 |
| 5 | Naive (last value) | 287 | 0 | 116.3 | 46.9 | 66.8 | 9.41 | 6.63 | -45.5 | 0.0 |
| 5 | Drift (past CAGR, full window) | 287 | 0 | 98.3 | 46.0 | 64.4 | 8.43 | 5.71 | -35.3 | 56.4 |
| 5 | Damped trend | 287 | 0 | 74.8 | 47.4 | 69.8 | 9.07 | 6.62 | -42.5 | 51.9 |
| 5 | Theta | 287 | 0 | 100.6 | 45.2 | 62.0 | 8.54 | 5.86 | -42.9 | 64.8 |
| 5 | Combination (median) | 287 | 0 | 92.4 | 45.4 | 64.7 | 8.54 | 5.70 | -42.3 | 62.0 |
| 5 | FinLit Outlook model | 287 | 0 | 108.8 | 48.3 | 66.1 | 8.50 | 6.02 | -42.1 | 50.9 |

### Revenue, annual: each model on every forecast it could make (counts differ)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2904 | 6 | 123.9 | 14.0 | 23.3 | 1.97 | 1.10 | -10.5 | 0.0 |
| 1 | Combination (median) | 2904 | 6 | 103.2 | 11.8 | 22.2 | 1.80 | 0.90 | -4.4 | 60.0 |
| 1 | Company card CAGR | 2894 | 2 | 288.3 | 13.3 | 25.3 | 2.37 | 1.06 | 0.7 | 50.0 |
| 1 | FinLit Outlook model | 2898 | 3 | 122.3 | 11.3 | 21.2 | 1.76 | 0.87 | 0.9 | 57.5 |
| 3 | Naive (last value) | 1473 | 2 | 779.5 | 32.6 | 45.5 | 4.70 | 3.04 | -27.0 | 0.0 |
| 3 | Combination (median) | 1473 | 2 | 540.1 | 29.9 | 44.3 | 4.43 | 2.62 | -15.5 | 56.7 |
| 3 | Company card CAGR | 1469 | 0 | 562.8 | 32.0 | 46.9 | 6.66 | 2.87 | -5.6 | 52.9 |
| 3 | FinLit Outlook model | 1470 | 0 | 665.4 | 30.3 | 41.9 | 4.28 | 2.74 | 1.2 | 56.3 |
| 5 | Naive (last value) | 287 | 0 | 116.3 | 46.9 | 66.8 | 9.41 | 6.63 | -45.5 | 0.0 |
| 5 | Combination (median) | 287 | 0 | 92.4 | 45.4 | 64.7 | 8.54 | 5.70 | -42.3 | 62.0 |
| 5 | FinLit Outlook model | 287 | 0 | 108.8 | 48.3 | 66.1 | 8.50 | 6.02 | -42.1 | 50.9 |

### Profit, annual: against the existing FinLit model and the company card (same forecasts, horizons 1, 3, 5)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2369 | 68 | 158.8 | 24.8 | 43.3 | 1.72 | 1.14 | -14.1 | 0.0 |
| 1 | Drift (past CAGR, full window) | 2369 | 68 | 225.0 | 26.2 | 44.3 | 1.83 | 1.18 | 1.6 | 49.0 |
| 1 | Damped trend | 2369 | 68 | 208.0 | 28.2 | 47.7 | 1.92 | 1.23 | -2.5 | 45.3 |
| 1 | Theta | 2369 | 68 | 145.4 | 24.4 | 44.1 | 1.72 | 1.08 | -7.8 | 52.0 |
| 1 | Combination (median) | 2369 | 68 | 179.8 | 24.3 | 43.4 | 1.72 | 1.08 | -3.0 | 51.3 |
| 1 | Company card CAGR | 2369 | 68 | 376.2 | 31.8 | 53.8 | 7.86 | 1.45 | 4.9 | 39.6 |
| 1 | FinLit Outlook model | 2369 | 68 | 199.4 | 23.2 | 42.9 | 1.68 | 1.06 | 0.4 | 49.8 |
| 3 | Naive (last value) | 1130 | 46 | 85.1 | 45.6 | 66.1 | 3.95 | 2.42 | -31.1 | 0.0 |
| 3 | Drift (past CAGR, full window) | 1130 | 46 | 234.2 | 50.7 | 70.9 | 5.42 | 3.07 | 4.0 | 45.8 |
| 3 | Damped trend | 1130 | 46 | 3840.1 | 52.9 | 75.0 | 12.99 | 3.00 | -6.1 | 42.9 |
| 3 | Theta | 1130 | 46 | 108.5 | 44.5 | 66.9 | 3.94 | 2.49 | -18.3 | 50.4 |
| 3 | Combination (median) | 1130 | 46 | 165.8 | 46.3 | 68.0 | 4.47 | 2.64 | -8.0 | 50.3 |
| 3 | Company card CAGR | 1130 | 46 | 442.5 | 56.5 | 76.5 | 7.90 | 3.43 | 9.6 | 40.1 |
| 3 | FinLit Outlook model | 1130 | 46 | 147.8 | 43.5 | 65.3 | 4.07 | 2.69 | 4.4 | 48.0 |
| 5 | Naive (last value) | 243 | 4 | 69.2 | 55.4 | 80.6 | 6.80 | 3.72 | -49.8 | 0.0 |
| 5 | Drift (past CAGR, full window) | 243 | 4 | 365.0 | 68.6 | 89.7 | 14.51 | 5.80 | -4.7 | 39.1 |
| 5 | Damped trend | 243 | 4 | 277.0 | 65.9 | 91.0 | 13.75 | 4.78 | -27.0 | 39.9 |
| 5 | Theta | 243 | 4 | 86.8 | 59.1 | 81.6 | 6.85 | 3.62 | -35.4 | 49.0 |
| 5 | Combination (median) | 243 | 4 | 138.7 | 61.7 | 84.3 | 8.43 | 4.21 | -19.7 | 44.4 |
| 5 | FinLit Outlook model | 243 | 4 | 172.4 | 65.7 | 82.9 | 8.02 | 4.42 | -3.2 | 42.0 |

### Profit, annual: each model on every forecast it could make (counts differ)

| h | Model | n | loss outcomes | MAPE % | MdAPE % | sMAPE % | MASE | MdASE | Bias % | Beats naive % |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | Naive (last value) | 2904 | 353 | 173.5 | 26.8 | 55.3 | 1.79 | 1.07 | -15.9 | 0.0 |
| 1 | Combination (median) | 2904 | 353 | 177158.3 | 27.4 | 57.2 | 1.81 | 1.03 | -5.4 | 48.7 |
| 1 | Company card CAGR | 2369 | 68 | 376.2 | 31.8 | 53.8 | 7.86 | 1.45 | 4.9 | 39.6 |
| 1 | FinLit Outlook model | 2517 | 96 | 204.5 | 24.2 | 46.1 | 1.71 | 1.05 | 0.5 | 49.4 |
| 3 | Naive (last value) | 1473 | 174 | 107.3 | 49.2 | 80.2 | 3.77 | 2.17 | -37.2 | 0.0 |
| 3 | Combination (median) | 1473 | 174 | 192.0 | 49.4 | 81.0 | 4.25 | 2.41 | -13.1 | 47.7 |
| 3 | Company card CAGR | 1130 | 46 | 442.5 | 56.5 | 76.5 | 7.90 | 3.43 | 9.6 | 40.1 |
| 3 | FinLit Outlook model | 1272 | 66 | 157.1 | 45.1 | 68.8 | 3.97 | 2.56 | 4.5 | 48.2 |
| 5 | Naive (last value) | 287 | 16 | 90.4 | 61.4 | 94.4 | 6.30 | 3.46 | -55.8 | 0.0 |
| 5 | Combination (median) | 287 | 16 | 166.1 | 70.9 | 96.4 | 7.83 | 4.18 | -37.0 | 42.5 |
| 5 | FinLit Outlook model | 243 | 4 | 172.4 | 65.7 | 82.9 | 8.02 | 4.42 | -3.2 | 42.0 |

### 80% ranges from the walk-forward errors, and their coverage on later origins

| Freq | Kind | Model | h | Log-ratios | Low end | High end | Fit on origins up to | Rows fitted | Later rows | Coverage % (by size) | Coverage % (pooled) | Later losses (outside) | No range |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| annual | profit | Company card CAGR | 1 | 2301 | -62% | +137% | 2023-12-31 | 1187 | 1182 | 81.6 | 81.0 | 31 | 0 |
| annual | profit | Company card CAGR | 3 | 1084 | -80% | +228% | 2022-12-31 | 664 | 466 | 78.8 | 77.9 | 16 | 0 |
| annual | profit | Combination (median) | 1 | 2422 | -47% | +115% | 2023-12-31 | 1500 | 1240 | 81.9 | 80.8 | 51 | 164 |
| annual | profit | Combination (median) | 2 | 1775 | -61% | +174% | 2023-03-31 | 1483 | 599 | 80.8 | 80.1 | 30 | 73 |
| annual | profit | Combination (median) | 3 | 1209 | -67% | +238% | 2022-12-31 | 854 | 548 | 79.6 | 79.6 | 30 | 71 |
| annual | profit | Combination (median) | 4 | 696 | -72% | +384% | 2021-12-31 | 297 | 474 | 77.2 | 76.8 | 27 | 68 |
| annual | profit | Combination (median) | 5 | 243 | -69% | +742% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | profit | Damped trend | 1 | 2404 | -51% | +135% | 2023-12-31 | 1500 | 1234 | 81.3 | 81.3 | 49 | 170 |
| annual | profit | Damped trend | 2 | 1762 | -66% | +219% | 2023-03-31 | 1483 | 595 | 80.2 | 79.7 | 26 | 77 |
| annual | profit | Damped trend | 3 | 1194 | -72% | +300% | 2022-12-31 | 854 | 535 | 76.3 | 77.0 | 27 | 84 |
| annual | profit | Damped trend | 4 | 690 | -77% | +433% | 2021-12-31 | 297 | 466 | 80.5 | 78.8 | 25 | 76 |
| annual | profit | Damped trend | 5 | 245 | -74% | +1220% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | profit | Drift (past CAGR, full window) | 1 | 2427 | -54% | +96% | 2023-12-31 | 1500 | 1245 | 81.0 | 80.0 | 57 | 159 |
| annual | profit | Drift (past CAGR, full window) | 2 | 1787 | -68% | +156% | 2023-03-31 | 1483 | 606 | 77.9 | 78.2 | 36 | 66 |
| annual | profit | Drift (past CAGR, full window) | 3 | 1221 | -74% | +227% | 2022-12-31 | 854 | 558 | 79.6 | 79.0 | 35 | 61 |
| annual | profit | Drift (past CAGR, full window) | 4 | 706 | -82% | +413% | 2021-12-31 | 297 | 483 | 75.4 | 71.0 | 32 | 59 |
| annual | profit | Drift (past CAGR, full window) | 5 | 249 | -79% | +905% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | profit | FinLit Outlook model | 1 | 2421 | -48% | +104% | 2023-12-31 | 1290 | 1227 | 81.7 | 81.5 | 44 | 0 |
| annual | profit | FinLit Outlook model | 3 | 1206 | -71% | +196% | 2022-12-31 | 731 | 541 | 78.9 | 78.7 | 25 | 0 |
| annual | profit | FinLit Outlook model | 5 | 239 | -74% | +587% | 2021-03-31 | 242 | 1 | not testable | - | 0 | 0 |
| annual | profit | Naive (last value) | 1 | 2421 | -38% | +114% | 2023-12-31 | 1500 | 1227 | 82.0 | 81.3 | 44 | 177 |
| annual | profit | Naive (last value) | 2 | 1775 | -45% | +196% | 2023-03-31 | 1483 | 588 | 78.9 | 78.7 | 24 | 84 |
| annual | profit | Naive (last value) | 3 | 1206 | -45% | +275% | 2022-12-31 | 854 | 541 | 78.7 | 78.0 | 25 | 78 |
| annual | profit | Naive (last value) | 4 | 692 | -46% | +370% | 2021-12-31 | 297 | 467 | 75.8 | 71.9 | 23 | 75 |
| annual | profit | Naive (last value) | 5 | 239 | -19% | +507% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | profit | Theta | 1 | 2408 | -43% | +132% | 2023-12-31 | 1500 | 1243 | 79.2 | 80.0 | 56 | 161 |
| annual | profit | Theta | 2 | 1760 | -54% | +196% | 2023-03-31 | 1483 | 597 | 79.9 | 81.1 | 30 | 75 |
| annual | profit | Theta | 3 | 1193 | -60% | +274% | 2022-12-31 | 854 | 542 | 77.5 | 79.7 | 30 | 77 |
| annual | profit | Theta | 4 | 684 | -63% | +395% | 2021-12-31 | 297 | 464 | 75.2 | 73.7 | 26 | 78 |
| annual | profit | Theta | 5 | 240 | -57% | +628% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | Company card CAGR | 1 | 2892 | -32% | +46% | 2023-12-31 | 1496 | 1398 | 87.1 | 86.6 | 0 | 0 |
| annual | revenue | Company card CAGR | 3 | 1469 | -49% | +135% | 2022-12-31 | 853 | 616 | 69.3 | 69.2 | 0 | 0 |
| annual | revenue | Combination (median) | 1 | 2894 | -19% | +47% | 2023-12-31 | 1500 | 1402 | 84.1 | 85.4 | 2 | 2 |
| annual | revenue | Combination (median) | 2 | 2147 | -29% | +89% | 2023-03-31 | 1483 | 670 | 81.9 | 83.4 | 1 | 2 |
| annual | revenue | Combination (median) | 3 | 1470 | -36% | +140% | 2022-12-31 | 854 | 617 | 74.6 | 76.2 | 0 | 2 |
| annual | revenue | Combination (median) | 4 | 838 | -29% | +224% | 2021-12-31 | 297 | 541 | 69.9 | 70.2 | 0 | 1 |
| annual | revenue | Combination (median) | 5 | 287 | -17% | +291% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | Damped trend | 1 | 2893 | -24% | +56% | 2023-12-31 | 1500 | 1401 | 84.8 | 87.0 | 2 | 3 |
| annual | revenue | Damped trend | 2 | 2147 | -37% | +104% | 2023-03-31 | 1483 | 670 | 83.6 | 85.1 | 1 | 2 |
| annual | revenue | Damped trend | 3 | 1470 | -50% | +167% | 2022-12-31 | 854 | 617 | 77.8 | 78.8 | 0 | 2 |
| annual | revenue | Damped trend | 4 | 838 | -45% | +248% | 2021-12-31 | 297 | 541 | 69.9 | 69.7 | 0 | 1 |
| annual | revenue | Damped trend | 5 | 287 | -20% | +428% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | Drift (past CAGR, full window) | 1 | 2895 | -21% | +43% | 2023-12-31 | 1500 | 1401 | 84.5 | 85.7 | 1 | 3 |
| annual | revenue | Drift (past CAGR, full window) | 2 | 2147 | -34% | +85% | 2023-03-31 | 1483 | 670 | 82.7 | 82.4 | 1 | 2 |
| annual | revenue | Drift (past CAGR, full window) | 3 | 1470 | -44% | +137% | 2022-12-31 | 854 | 617 | 74.6 | 77.0 | 0 | 2 |
| annual | revenue | Drift (past CAGR, full window) | 4 | 838 | -43% | +231% | 2021-12-31 | 297 | 541 | 67.8 | 69.5 | 0 | 1 |
| annual | revenue | Drift (past CAGR, full window) | 5 | 287 | -32% | +361% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | FinLit Outlook model | 1 | 2895 | -24% | +37% | 2023-12-31 | 1497 | 1401 | 87.9 | 86.9 | 1 | 0 |
| annual | revenue | FinLit Outlook model | 3 | 1470 | -48% | +97% | 2022-12-31 | 853 | 617 | 79.4 | 81.0 | 0 | 0 |
| annual | revenue | FinLit Outlook model | 5 | 287 | -16% | +297% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | Naive (last value) | 1 | 2895 | -13% | +49% | 2023-12-31 | 1500 | 1401 | 84.6 | 84.6 | 1 | 3 |
| annual | revenue | Naive (last value) | 2 | 2147 | -17% | +90% | 2023-03-31 | 1483 | 670 | 81.3 | 81.8 | 1 | 2 |
| annual | revenue | Naive (last value) | 3 | 1470 | -19% | +135% | 2022-12-31 | 854 | 617 | 76.8 | 77.8 | 0 | 2 |
| annual | revenue | Naive (last value) | 4 | 838 | -9% | +191% | 2021-12-31 | 297 | 541 | 71.2 | 70.6 | 0 | 1 |
| annual | revenue | Naive (last value) | 5 | 287 | +19% | +232% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| annual | revenue | Theta | 1 | 2894 | -16% | +53% | 2023-12-31 | 1500 | 1402 | 83.2 | 83.8 | 2 | 2 |
| annual | revenue | Theta | 2 | 2147 | -21% | +94% | 2023-03-31 | 1483 | 670 | 81.2 | 82.7 | 1 | 2 |
| annual | revenue | Theta | 3 | 1470 | -26% | +144% | 2022-12-31 | 854 | 617 | 73.7 | 75.5 | 0 | 2 |
| annual | revenue | Theta | 4 | 838 | -22% | +220% | 2021-12-31 | 297 | 541 | 66.2 | 68.8 | 0 | 1 |
| annual | revenue | Theta | 5 | 287 | -6% | +237% | 2021-03-31 | 286 | 1 | not testable | - | 0 | 0 |
| quarterly | profit | Combination (median) | 1 | 2738 | -47% | +100% | 2025-12-31 | 1664 | 1435 | 78.5 | 79.1 | 56 | 202 |
| quarterly | profit | Combination (median) | 2 | 2025 | -52% | +116% | 2025-12-31 | 1649 | 691 | 79.0 | 78.4 | 25 | 111 |
| quarterly | profit | Combination (median) | 3 | 1353 | -54% | +158% | 2025-09-30 | 831 | 692 | 77.5 | 80.2 | 28 | 97 |
| quarterly | profit | Combination (median) | 4 | 668 | -51% | +155% | 2025-06-30 | 28 | 679 | not testable | - | 26 | 96 |
| quarterly | profit | Damped trend | 1 | 2725 | -53% | +103% | 2025-12-31 | 1664 | 1431 | 79.4 | 79.2 | 60 | 206 |
| quarterly | profit | Damped trend | 2 | 2011 | -61% | +130% | 2025-12-31 | 1649 | 688 | 75.9 | 75.9 | 30 | 114 |
| quarterly | profit | Damped trend | 3 | 1339 | -65% | +164% | 2025-09-30 | 831 | 687 | 74.5 | 76.4 | 30 | 102 |
| quarterly | profit | Damped trend | 4 | 671 | -58% | +154% | 2025-06-30 | 28 | 684 | not testable | - | 29 | 91 |
| quarterly | profit | Drift (past CAGR, full window) | 1 | 2763 | -50% | +100% | 2025-12-31 | 1664 | 1443 | 74.8 | 75.1 | 59 | 194 |
| quarterly | profit | Drift (past CAGR, full window) | 2 | 2044 | -58% | +142% | 2025-12-31 | 1649 | 702 | 74.8 | 75.6 | 33 | 100 |
| quarterly | profit | Drift (past CAGR, full window) | 3 | 1372 | -57% | +174% | 2025-09-30 | 831 | 708 | 81.2 | 80.8 | 34 | 81 |
| quarterly | profit | Drift (past CAGR, full window) | 4 | 686 | -59% | +191% | 2025-06-30 | 28 | 700 | not testable | - | 31 | 75 |
| quarterly | profit | Naive (last value) | 1 | 2759 | -44% | +102% | 2025-12-31 | 1664 | 1437 | 74.0 | 75.4 | 55 | 200 |
| quarterly | profit | Naive (last value) | 2 | 2038 | -48% | +138% | 2025-12-31 | 1649 | 697 | 74.6 | 74.2 | 28 | 105 |
| quarterly | profit | Naive (last value) | 3 | 1368 | -41% | +160% | 2025-09-30 | 831 | 698 | 77.9 | 77.5 | 26 | 91 |
| quarterly | profit | Naive (last value) | 4 | 683 | -40% | +163% | 2025-06-30 | 28 | 690 | not testable | - | 24 | 85 |
| quarterly | profit | Seasonal naive x growth | 1 | 2731 | -50% | +114% | 2025-12-31 | 1664 | 1445 | 78.3 | 77.6 | 57 | 192 |
| quarterly | profit | Seasonal naive x growth | 2 | 2033 | -54% | +138% | 2025-12-31 | 1649 | 701 | 79.0 | 77.2 | 25 | 101 |
| quarterly | profit | Seasonal naive x growth | 3 | 1351 | -55% | +167% | 2025-09-30 | 831 | 697 | 78.5 | 78.5 | 28 | 92 |
| quarterly | profit | Seasonal naive x growth | 4 | 668 | -55% | +144% | 2025-06-30 | 28 | 678 | not testable | - | 25 | 97 |
| quarterly | profit | Theta | 1 | 2741 | -47% | +101% | 2025-12-31 | 1664 | 1434 | 78.3 | 78.4 | 54 | 203 |
| quarterly | profit | Theta | 2 | 2033 | -52% | +119% | 2025-12-31 | 1649 | 698 | 78.4 | 76.9 | 26 | 104 |
| quarterly | profit | Theta | 3 | 1356 | -52% | +158% | 2025-09-30 | 831 | 693 | 78.6 | 80.7 | 26 | 96 |
| quarterly | profit | Theta | 4 | 672 | -49% | +157% | 2025-06-30 | 28 | 676 | not testable | - | 20 | 99 |
| quarterly | profit | Theta, no quarterly pattern | 1 | 2780 | -40% | +115% | 2025-12-31 | 1664 | 1455 | 76.5 | 76.9 | 50 | 182 |
| quarterly | profit | Theta, no quarterly pattern | 2 | 2054 | -46% | +151% | 2025-12-31 | 1649 | 715 | 75.4 | 75.7 | 31 | 87 |
| quarterly | profit | Theta, no quarterly pattern | 3 | 1370 | -45% | +164% | 2025-09-30 | 831 | 703 | 78.4 | 79.8 | 23 | 86 |
| quarterly | profit | Theta, no quarterly pattern | 4 | 676 | -46% | +165% | 2025-06-30 | 28 | 680 | not testable | - | 20 | 95 |
| quarterly | revenue | Combination (median) | 1 | 3273 | -18% | +30% | 2025-12-31 | 1664 | 1634 | 80.9 | 81.7 | 9 | 3 |
| quarterly | revenue | Combination (median) | 2 | 2427 | -18% | +41% | 2025-12-31 | 1649 | 799 | 78.0 | 78.5 | 6 | 3 |
| quarterly | revenue | Combination (median) | 3 | 1604 | -19% | +53% | 2025-09-30 | 831 | 787 | 80.4 | 81.3 | 7 | 2 |
| quarterly | revenue | Combination (median) | 4 | 793 | -19% | +56% | 2025-06-30 | 28 | 774 | not testable | - | 7 | 1 |
| quarterly | revenue | Damped trend | 1 | 3271 | -21% | +31% | 2025-12-31 | 1664 | 1633 | 80.5 | 81.5 | 9 | 4 |
| quarterly | revenue | Damped trend | 2 | 2429 | -22% | +45% | 2025-12-31 | 1649 | 799 | 78.3 | 78.8 | 6 | 3 |
| quarterly | revenue | Damped trend | 3 | 1604 | -26% | +60% | 2025-09-30 | 831 | 786 | 79.4 | 81.4 | 7 | 3 |
| quarterly | revenue | Damped trend | 4 | 793 | -21% | +66% | 2025-06-30 | 28 | 773 | not testable | - | 7 | 2 |
| quarterly | revenue | Drift (past CAGR, full window) | 1 | 3278 | -24% | +30% | 2025-12-31 | 1664 | 1633 | 76.7 | 77.0 | 8 | 4 |
| quarterly | revenue | Drift (past CAGR, full window) | 2 | 2432 | -28% | +43% | 2025-12-31 | 1649 | 799 | 78.8 | 78.0 | 6 | 3 |
| quarterly | revenue | Drift (past CAGR, full window) | 3 | 1606 | -28% | +53% | 2025-09-30 | 831 | 787 | 83.1 | 82.5 | 7 | 2 |
| quarterly | revenue | Drift (past CAGR, full window) | 4 | 793 | -27% | +50% | 2025-06-30 | 28 | 773 | not testable | - | 7 | 2 |
| quarterly | revenue | Naive (last value) | 1 | 3278 | -19% | +33% | 2025-12-31 | 1664 | 1633 | 76.9 | 77.6 | 8 | 4 |
| quarterly | revenue | Naive (last value) | 2 | 2432 | -20% | +47% | 2025-12-31 | 1649 | 799 | 78.1 | 77.7 | 6 | 3 |
| quarterly | revenue | Naive (last value) | 3 | 1606 | -15% | +57% | 2025-09-30 | 831 | 787 | 80.9 | 79.8 | 7 | 2 |
| quarterly | revenue | Naive (last value) | 4 | 793 | -9% | +63% | 2025-06-30 | 28 | 773 | not testable | - | 7 | 2 |
| quarterly | revenue | Seasonal naive x growth | 1 | 3275 | -21% | +39% | 2025-12-31 | 1664 | 1633 | 77.6 | 76.9 | 8 | 4 |
| quarterly | revenue | Seasonal naive x growth | 2 | 2428 | -23% | +47% | 2025-12-31 | 1649 | 799 | 78.5 | 79.0 | 6 | 3 |
| quarterly | revenue | Seasonal naive x growth | 3 | 1603 | -23% | +55% | 2025-09-30 | 831 | 786 | 81.2 | 81.2 | 6 | 3 |
| quarterly | revenue | Seasonal naive x growth | 4 | 793 | -25% | +55% | 2025-06-30 | 28 | 772 | not testable | - | 5 | 3 |
| quarterly | revenue | Theta | 1 | 3274 | -17% | +29% | 2025-12-31 | 1664 | 1634 | 80.4 | 81.6 | 9 | 3 |
| quarterly | revenue | Theta | 2 | 2427 | -17% | +41% | 2025-12-31 | 1649 | 799 | 78.2 | 79.0 | 6 | 3 |
| quarterly | revenue | Theta | 3 | 1604 | -18% | +55% | 2025-09-30 | 831 | 787 | 80.2 | 81.1 | 7 | 2 |
| quarterly | revenue | Theta | 4 | 793 | -15% | +60% | 2025-06-30 | 28 | 774 | not testable | - | 7 | 1 |
| quarterly | revenue | Theta, no quarterly pattern | 1 | 3279 | -17% | +31% | 2025-12-31 | 1664 | 1633 | 79.6 | 78.8 | 8 | 4 |
| quarterly | revenue | Theta, no quarterly pattern | 2 | 2432 | -17% | +45% | 2025-12-31 | 1649 | 799 | 82.0 | 81.1 | 6 | 3 |
| quarterly | revenue | Theta, no quarterly pattern | 3 | 1604 | -17% | +54% | 2025-09-30 | 831 | 786 | 82.4 | 83.1 | 6 | 3 |
| quarterly | revenue | Theta, no quarterly pattern | 4 | 793 | -15% | +62% | 2025-06-30 | 28 | 773 | not testable | - | 6 | 2 |

### Held-out coverage with wider percentile pairs (does the 80% range need a margin?)

| Freq | Kind | Model | h | Later rows | 10th-90th % | 7.5th-92.5th % | 5th-95th % |
|---|---:|---:|---:|---:|---:|---:|---:|
| annual | profit | Combination (median) | 1 | 1240 | 81.9 | 85.8 | 88.6 |
| annual | profit | Combination (median) | 2 | 599 | 80.8 | 85.1 | 88.1 |
| annual | profit | Combination (median) | 3 | 548 | 79.6 | 83.4 | 88.3 |
| annual | profit | Combination (median) | 4 | 474 | 77.2 | 81.0 | 84.8 |
| annual | profit | Combination (median) | 5 | 1 | not testable | not testable | not testable |
| annual | profit | FinLit Outlook model | 1 | 1227 | 81.7 | 85.9 | 88.5 |
| annual | profit | FinLit Outlook model | 3 | 541 | 78.9 | 82.3 | 86.9 |
| annual | profit | FinLit Outlook model | 5 | 1 | not testable | not testable | not testable |
| annual | profit | Naive (last value) | 1 | 1227 | 82.0 | 84.6 | 88.1 |
| annual | profit | Naive (last value) | 2 | 588 | 78.9 | 83.3 | 87.8 |
| annual | profit | Naive (last value) | 3 | 541 | 78.7 | 83.2 | 86.7 |
| annual | profit | Naive (last value) | 4 | 467 | 75.8 | 81.6 | 88.4 |
| annual | profit | Naive (last value) | 5 | 1 | not testable | not testable | not testable |
| annual | revenue | Combination (median) | 1 | 1402 | 84.1 | 88.5 | 91.5 |
| annual | revenue | Combination (median) | 2 | 670 | 81.9 | 86.6 | 91.0 |
| annual | revenue | Combination (median) | 3 | 617 | 74.6 | 79.3 | 88.0 |
| annual | revenue | Combination (median) | 4 | 541 | 69.9 | 75.2 | 82.6 |
| annual | revenue | Combination (median) | 5 | 1 | not testable | not testable | not testable |
| annual | revenue | FinLit Outlook model | 1 | 1401 | 87.9 | 90.1 | 93.2 |
| annual | revenue | FinLit Outlook model | 3 | 617 | 79.4 | 83.8 | 88.5 |
| annual | revenue | FinLit Outlook model | 5 | 1 | not testable | not testable | not testable |
| annual | revenue | Naive (last value) | 1 | 1401 | 84.6 | 87.7 | 90.7 |
| annual | revenue | Naive (last value) | 2 | 670 | 81.3 | 86.1 | 90.4 |
| annual | revenue | Naive (last value) | 3 | 617 | 76.8 | 82.8 | 87.7 |
| annual | revenue | Naive (last value) | 4 | 541 | 71.2 | 78.0 | 82.4 |
| annual | revenue | Naive (last value) | 5 | 1 | not testable | not testable | not testable |
| quarterly | profit | Combination (median) | 1 | 1435 | 78.5 | 83.9 | 88.1 |
| quarterly | profit | Combination (median) | 2 | 691 | 79.0 | 84.1 | 90.3 |
| quarterly | profit | Combination (median) | 3 | 692 | 77.5 | 81.9 | 86.7 |
| quarterly | profit | Combination (median) | 4 | 679 | not testable | not testable | not testable |
| quarterly | profit | Naive (last value) | 1 | 1437 | 74.0 | 79.4 | 84.2 |
| quarterly | profit | Naive (last value) | 2 | 697 | 74.6 | 80.2 | 86.5 |
| quarterly | profit | Naive (last value) | 3 | 698 | 77.9 | 83.2 | 89.1 |
| quarterly | profit | Naive (last value) | 4 | 690 | not testable | not testable | not testable |
| quarterly | profit | Theta, no quarterly pattern | 1 | 1455 | 76.5 | 82.2 | 87.1 |
| quarterly | profit | Theta, no quarterly pattern | 2 | 715 | 75.4 | 80.4 | 85.9 |
| quarterly | profit | Theta, no quarterly pattern | 3 | 703 | 78.4 | 82.5 | 87.3 |
| quarterly | profit | Theta, no quarterly pattern | 4 | 680 | not testable | not testable | not testable |
| quarterly | revenue | Combination (median) | 1 | 1634 | 80.9 | 85.7 | 91.0 |
| quarterly | revenue | Combination (median) | 2 | 799 | 78.0 | 84.1 | 89.6 |
| quarterly | revenue | Combination (median) | 3 | 787 | 80.4 | 85.4 | 90.5 |
| quarterly | revenue | Combination (median) | 4 | 774 | not testable | not testable | not testable |
| quarterly | revenue | Naive (last value) | 1 | 1633 | 76.9 | 83.0 | 88.7 |
| quarterly | revenue | Naive (last value) | 2 | 799 | 78.1 | 84.4 | 89.1 |
| quarterly | revenue | Naive (last value) | 3 | 787 | 80.9 | 86.0 | 90.3 |
| quarterly | revenue | Naive (last value) | 4 | 773 | not testable | not testable | not testable |
| quarterly | revenue | Theta, no quarterly pattern | 1 | 1633 | 79.6 | 84.2 | 89.2 |
| quarterly | revenue | Theta, no quarterly pattern | 2 | 799 | 82.0 | 86.0 | 91.1 |
| quarterly | revenue | Theta, no quarterly pattern | 3 | 786 | 82.4 | 88.7 | 92.5 |
| quarterly | revenue | Theta, no quarterly pattern | 4 | 773 | not testable | not testable | not testable |

### Combination: 80% range by size bucket (all origins)

| Freq | Kind | h | Size | Log-ratios | Low end | High end |  |
|---|---:|---:|---:|---:|---:|---:|---:|
| annual | profit | 1 | Large | 349 | -25% | +91% |  |
| annual | profit | 1 | Mid | 440 | -39% | +88% |  |
| annual | profit | 1 | Small | 1633 | -53% | +130% |  |
| annual | profit | 2 | Large | 268 | -35% | +149% |  |
| annual | profit | 2 | Mid | 326 | -53% | +143% |  |
| annual | profit | 2 | Small | 1181 | -66% | +199% |  |
| annual | profit | 3 | Large | 191 | -41% | +220% |  |
| annual | profit | 3 | Mid | 221 | -61% | +212% |  |
| annual | profit | 3 | Small | 797 | -71% | +267% |  |
| annual | profit | 4 | Large | 116 | -51% | +308% |  |
| annual | profit | 4 | Mid | 127 | -69% | +306% |  |
| annual | profit | 4 | Small | 453 | -76% | +437% |  |
| annual | profit | 5 | Large | 243 | -69% | +742% | pooled (few rows) |
| annual | profit | 5 | Mid | 243 | -69% | +742% | pooled (few rows) |
| annual | profit | 5 | Small | 154 | -74% | +831% |  |
| quarterly | profit | 1 | Large | 322 | -20% | +44% |  |
| quarterly | profit | 1 | Mid | 479 | -42% | +68% |  |
| quarterly | profit | 1 | Small | 1937 | -51% | +118% |  |
| quarterly | profit | 2 | Large | 238 | -22% | +54% |  |
| quarterly | profit | 2 | Mid | 353 | -45% | +77% |  |
| quarterly | profit | 2 | Small | 1434 | -56% | +143% |  |
| quarterly | profit | 3 | Large | 159 | -21% | +71% |  |
| quarterly | profit | 3 | Mid | 234 | -40% | +79% |  |
| quarterly | profit | 3 | Small | 960 | -61% | +209% |  |
| quarterly | profit | 4 | Large | 81 | -35% | +89% |  |
| quarterly | profit | 4 | Mid | 116 | -45% | +65% |  |
| quarterly | profit | 4 | Small | 471 | -55% | +197% |  |
| annual | revenue | 1 | Large | 363 | -7% | +38% |  |
| annual | revenue | 1 | Mid | 469 | -12% | +36% |  |
| annual | revenue | 1 | Small | 2062 | -23% | +52% |  |
| annual | revenue | 2 | Large | 281 | -14% | +71% |  |
| annual | revenue | 2 | Mid | 350 | -19% | +67% |  |
| annual | revenue | 2 | Small | 1516 | -35% | +102% |  |
| annual | revenue | 3 | Large | 201 | -17% | +105% |  |
| annual | revenue | 3 | Mid | 240 | -22% | +100% |  |
| annual | revenue | 3 | Small | 1029 | -45% | +162% |  |
| annual | revenue | 4 | Large | 124 | -8% | +176% |  |
| annual | revenue | 4 | Mid | 139 | -16% | +166% |  |
| annual | revenue | 4 | Small | 575 | -40% | +260% |  |
| annual | revenue | 5 | Large | 287 | -17% | +291% | pooled (few rows) |
| annual | revenue | 5 | Mid | 51 | -8% | +224% |  |
| annual | revenue | 5 | Small | 188 | -29% | +299% |  |
| quarterly | revenue | 1 | Large | 334 | -5% | +17% |  |
| quarterly | revenue | 1 | Mid | 497 | -10% | +20% |  |
| quarterly | revenue | 1 | Small | 2442 | -21% | +35% |  |
| quarterly | revenue | 2 | Large | 249 | -4% | +28% |  |
| quarterly | revenue | 2 | Mid | 369 | -9% | +27% |  |
| quarterly | revenue | 2 | Small | 1809 | -21% | +49% |  |
| quarterly | revenue | 3 | Large | 166 | -1% | +36% |  |
| quarterly | revenue | 3 | Mid | 245 | -7% | +34% |  |
| quarterly | revenue | 3 | Small | 1193 | -26% | +63% |  |
| quarterly | revenue | 4 | Large | 83 | -2% | +42% |  |
| quarterly | revenue | 4 | Mid | 122 | -8% | +35% |  |
| quarterly | revenue | 4 | Small | 588 | -26% | +69% |  |
