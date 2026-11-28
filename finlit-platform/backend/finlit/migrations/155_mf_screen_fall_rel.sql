-- Task #454 (28 Nov 2026): the Mutual fund screener colours Biggest fall against its category, like Volatility 3 yrs (x_vol_rel).
--   x_fall_rel  3-year biggest fall depth (-mf_schemes.mdd3y_m) / median depth of the same category and plan (Growth, active; at least the peer minimum).
--               NULL when the fund has no 3-year fall figure or the peer group is too small. Filled by the nightly mf_screen job.
ALTER TABLE mf_screen ADD COLUMN IF NOT EXISTS x_fall_rel double precision;
