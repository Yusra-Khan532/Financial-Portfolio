# Forecast v2: API contract (parts 2-4)

Parts 2 and 3 are built as written here (13 Dec 2026). Code: `backend/finlit/forecast/` (`accuracy.py`, `job.py`, `service.py`, `router.py`),
migration `246_forecast_calibration.sql`, tests `tests/test_forecast_api.py` and `tests/test_forecast_job.py`.

## Design
- The estimates are computed on request from the company's stored `financials` and `summary` sections (pure functions in `finlit/forecast/`; no
  provider calls), like `/api/outlook`. They are cached in Redis for 10 minutes keyed by symbol, statement, the stored sections' etags and the
  stamp of the latest accuracy run (Redis `forecast:calibrated-at`, written by the job), so a new run is served at once.
- The ranges and accuracy come from the nightly job `forecast-calibrate` (docs/JOBS.md) that runs the walk-forward test (`finlit/forecast/backtest.py`)
  over every company with stored financials (the default statement: consolidated where stored, else standalone) and replaces the rows of
  `forecast_calibration` in one transaction. A run that fails or finds nothing to measure writes nothing; the previous rows stay. The API reads that table.
  If the table is empty (first deploy, before the first run), estimates are served WITHOUT ranges and say why
  ("The range appears after tonight's accuracy test has run.").
- Models (from docs/forecast/TEST.md, RECOMMENDATION): revenue annual and quarterly = `combination` (annual: median of drift, damped trend and Theta;
  quarterly: median of damped trend, Theta and seasonal naive x growth); profit annual = `naive` (latest year held flat, saying that in past tests no
  statistical model came closer); profit quarterly = `theta_nsa` (Theta without the quarterly pattern). Prophet is not used.
- Series: revenue is the reported revenue line; for a bank or lender (the stored summary's `dataQuality.isBank`, as on the Outlook page) it is total
  income wherever total income is stored, and for any company whose revenue line is missing. Profit is net profit without one-off items (the Outlook
  page's rule). The job and the API build the series with the same function (`backtest.from_financials`), so the ranges describe what is shown.
- Size bucket: SEBI style by market value rank in the screener table (Large = the 100 largest, Mid = 101-250, Small = the rest), as in Part 1's test.
  A company without a market value has none (`sizeBucket: null`, with `sizeNote`) and uses the 'All' rows.
- Range rule: estimate x exp(q_lo) .. estimate x exp(q_hi), q the percentiles of the past ln(actual/estimate) for the same kind, frequency, horizon and
  size bucket; the API uses the 'All' row when the bucket's row has n < 50. The target is that about 80% of later results land inside (`rangeLevel` 80).
- Rolling window (lead review, 13 Dec 2026): only the outcomes of the latest 3 financial years count, for the ranges and for the accuracy figures alike.
  The newest outcome year N is, per kind and frequency, the latest financial year (April to March) with at least 50 one-period-ahead results; the window
  is N-2 .. N. Annual rows go by their outcome year, quarterly rows by the financial year the quarter ends in. On the data of Dec 2026: annual FY24 to
  FY26, quarterly FY25 to FY27. Why: the FY22 and FY23 outcomes (the rebound after the pandemic) made the ranges far wider and skewed upward (profit,
  Large, 1 year: q90 +164% for FY22 outcomes, +55% for FY26). Each block says it: `rangeWindow.text` "Ranges come from how estimates missed in FY24 to
  FY26 results."
- The percentile pair is chosen each night by the held-out check: fitted on the 3 outcome years ending one year earlier (N-3 .. N-1), checked on year N.
  10th-90th; 7.5th-92.5th when fewer than 78% of year N's results fell inside; 5th-95th when still fewer. The pair never narrows as the horizon grows
  (each horizon starts from the pair the one before needed). A horizon that cannot be checked (fewer than 100 rows to fit on or 30 to check: annual 5
  years, quarterly 3 and 4 quarters on today's data) keeps that pair and carries `rangeChecked: false`.
- Too few recent results: a horizon whose window holds fewer than 50 results in all does not use older years. It takes the last horizon with its own
  range and widens it by sqrt(h / that horizon) in log space (`scaledFrom`), with `rangeChecked: false` and a reason. (Not needed on today's data.)
- No range for an estimate of zero or below, and none while even the 'All' row has fewer than 50 past tests (a new database; the reason gives the count).

## Table `forecast_calibration` (migration 246)
`(kind, freq, h, size)` primary key; `size` is `Large | Mid | Small | All` (about 72 rows). `q_lo`, `q_hi` (log-ratio percentiles), `level` (the
pair's width: 80, 85 or 90), `n` (log-ratios behind them), `coverage` (held-out %, null when not checkable or fewer than 30 later rows in the group),
`mdape`, `beats_naive_pct` (null for the flat estimate itself), `range_checked`, `companies` (companies with at least one scored forecast in the group;
the profit note's N), `window_from` / `window_to` (the outcome years, e.g. FY24 / FY26), `scaled_from` (the horizon a too-thin horizon's range was
widened from), `computed_at`. Every figure in a row describes the window only.

## Endpoint
`GET /api/forecast/{symbol}?statement=consolidated|standalone` (default: consolidated, else standalone, as `/api/outlook`).
Same plan gate as `POST /api/outlook/{symbol}` (the dependency `gold_ctx`: Platinum), 403 `plan_required` otherwise; 401 signed out; 400 not a symbol;
404 `not_ready` when the report is not stored; 422 for another statement. `Cache-Control: private, no-store`.

```json
{
  "symbol": "TCS", "name": "Tata Consultancy Services Ltd", "statement": "consolidated", "isLender": false,
  "sizeBucket": "Large", "sizeNote": null,                 // sizeNote says why when sizeBucket is null
  "asOf": {"yearly": "FY26", "quarterly": "Sep 2026"},
  "calibratedAt": "2026-12-13T21:40:00Z",                  // null before the first run
  "kinds": {
    "revenue": {
      "annual": {
        "available": true, "reason": null,
        "model": "combination", "modelLabel": "Combination of tested models",
        "method": "Median of 3 models (drift, damped trend, theta), period by period.",   // as the engine made this estimate
        "basis": "revenue",                                   // or "total income (a bank or lender)", "net profit without one-off items"
        "unit": "Cr",
        "history": [{"period": "FY26", "value": 267021.0}],   // reported, oldest first (up to 10 years, 12 quarters); null where not stored
        "points": [{"period": "FY27", "h": 1, "value": 285880.3, "lo": 259259.4, "hi": 346036.71, "percentiles": [10.0, 90.0],
                    "rangeChecked": true, "rangeReason": null}],          // h = 1..5 (quarters: 1..4)
        "rangeLevel": 80,                                     // the target: % of later results the range aims to hold
        "rangeWindow": {"from": "FY24", "to": "FY26", "text": "Ranges come from how estimates missed in FY24 to FY26 results."},
        "accuracy": [{"h": 1, "n": 239, "companies": 82, "sizeUsed": "Large",
                      "window": {"from": "FY24", "to": "FY26"}, "scaledFrom": null, "mdape": 6.54, "coverage": 84.15, "beatsNaivePct": 70.71,
                      "rangeChecked": true, "reason": null}],              // measured, per horizon, from the row the range used
        "note": null                                          // the flat-profit sentence; the lender sentence for a lender's revenue
      },
      "quarterly": { "...": "same shape, periods like 'Dec 2026', h = 1..4" }
    },
    "profit": { "annual": {}, "quarterly": {} }
  },
  "disclaimer": "Estimates from the company's own reported history, with ranges from how far such estimates missed in past tests. Not a prediction or advice."
}
```
Every missing figure says why in plain English: `reason` when a block has no estimate (too few years or quarters reported one after another, the latest
period not stored, no quarterly results stored, a lender whose total income is not stored); `rangeReason` on a point without a range (before the first
run; an estimate of zero or below; the latest year a loss, held flat; fewer than 50 past tests) or with a range never checked on later results; `reason` on an accuracy entry
for each null in it. Numbers are rupees crore, rounded to 2 decimals. Profit, annual `note`: "In past tests on N companies, no statistical model came
closer than holding the latest year's profit flat, so this estimate holds it flat; the range shows how far profit moved in those tests." (N =
`companies` of the profit, annual, 1-year, All row; before the first run the sentence ends "...holds it flat. The range appears after tonight's
accuracy test has run.").

Changes from the first draft of this contract, and why: `rangeLevel` is the 80% target, and each point carries its own `percentiles` (the pair
differs by horizon, so one block-level figure could not describe it); points also carry `h` and `rangeReason`; blocks carry `basis`; accuracy
entries carry `companies`, `sizeUsed`, `window`, `scaledFrom`, `rangeChecked` and `reason`; blocks carry `rangeWindow` (the rolling window, lead
review); the table has `window_from`, `window_to`, `scaled_from`; the response carries `sizeNote`; the table has a `companies` column (the profit
note needs a count of companies, which `n`, a count of forecasts, is not); the cache key also carries the accuracy run's stamp; the first draft's
"Median of 4 models (naive, ...)" was wrong: the annual combination is the median of drift, damped trend and Theta (models.py).

## Page (part 4)
On `/outlook/:symbol`, a third choice "Statistical models (tested)" next to "Our model" and "Build your own growth model". With it chosen, each
chart (Profit, Revenue) shows the reported years as a continuous solid line with filled dots, the estimate as a DOTTED line (stroke-dasharray
"2 5", round caps) with hollow dots, and the range as a light band; a Yearly | Quarterly switch (quarterly: the last 12 quarters solid, the
next 4 dotted); a table with estimate, range and "range checked on later results" per period; and "How accurate has this been" from `accuracy`.
"Our model" and "Build your own growth model" stay exactly as they are, except that their estimate strokes become dotted (the owner's rule).
