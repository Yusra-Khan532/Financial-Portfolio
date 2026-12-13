-- Forecast v2 part 2 (13 Dec 2026, docs/forecast/API.md): the measured accuracy behind the ranges on the forecast page. Written only by the nightly job
-- forecast-calibrate (finlit/forecast/job.py), which replaces every row in one transaction; read by GET /api/forecast/{symbol}. One row per kind
-- (revenue, profit), frequency (annual, quarterly), horizon h (1-5 years, 1-4 quarters) and size bucket (Large, Mid, Small, or All companies): about
-- 72 rows. q_lo and q_hi are percentiles of ln(reported / estimate) from the walk-forward test, over the outcomes of the latest three financial
-- years only (window_from .. window_to); level is the percentile pair's width (80, 85 or 90). Where the held-out check favours it (method 'scaled'),
-- the percentiles are of the miss divided by the company's own spread of yearly changes x sqrt(h), and the API scales them back per company.
-- No member data.
CREATE TABLE IF NOT EXISTS forecast_calibration (
    kind             text             NOT NULL,
    freq             text             NOT NULL,
    h                int              NOT NULL,
    size             text             NOT NULL,
    q_lo             double precision NOT NULL,
    q_hi             double precision NOT NULL,
    level            int              NOT NULL,
    n                int              NOT NULL,
    coverage         double precision,
    mdape            double precision,
    beats_naive_pct  double precision,
    range_checked    boolean          NOT NULL DEFAULT false,
    companies        int              NOT NULL DEFAULT 0,
    window_from      text,                                  -- the outcome years the row describes (the latest three: FY24 .. FY26 in Dec 2026)
    window_to        text,
    scaled_from      int,                                   -- set when too few results: the range of that horizon widened by sqrt(h / scaled_from)
    method           text             NOT NULL DEFAULT 'pooled',  -- 'pooled': q of ln(reported / estimate); 'scaled': q of that / (spread x sqrt(h))
    spread_floor     double precision,                      -- scaled: the lowest spread used (25th percentile of companies' yearly-change spreads)
    spread_typical   double precision,                      -- scaled: the spread for a company with too few yearly changes (the median)
    computed_at      timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, freq, h, size)
);
