-- Daily closes from 2018 for the Stress Lab's past shocks (finlit/stress/nse_daily.py). price_history_long keeps one close a week, so a fall measured on it misses
-- the lows inside a week (23 March 2020 was a Monday). NSE's own closes, adjusted for splits, bonuses, rights issues and demergers and followed through symbol
-- changes, copied from the market panel the sector job keeps. One row per company, two parallel arrays, about 18 KB a company.
CREATE TABLE IF NOT EXISTS price_history_daily (
    symbol      text PRIMARY KEY,
    dates       date[] NOT NULL DEFAULT '{}',
    closes      real[] NOT NULL DEFAULT '{}',
    updated_at  timestamptz NOT NULL DEFAULT now()
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON price_history_daily TO finlit_api;
    END IF;
END
$$;
