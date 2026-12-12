-- Task #656 (F, "Data freshness and validation rules"): the nightly check of every mutual fund and ETF figure against its public source
-- (finlit/fundcheck.py, `python -m finlit.worker check-funds`; docs/FUND-CHECKS.md).
--
-- fund_check_limits    the limits each rule uses, one row each, so the team can tune them after the first week of reports without a deploy
--                      (UPDATE fund_check_limits SET value = ... WHERE param = ...). Seeded with the brief's starting limits; a row already there is kept.
-- fund_check_findings  the latest run's failures, one row per scheme (or ETF), figure and rule: the source's value, the site's value and how many days
--                      stale. Rewritten whole by every run; `first_seen` carries over while the same failure stays, so the report shows how long it has.
-- fund_check_runs      one row per run: the counts per figure and rule and how many were checked (the history for tuning the limits).
-- mf_schemes.ret_hold, etf_funds.ret_hold
--                      the returns the run held back because a recalculation from the stored NAV (price) history did not give the shown value:
--                      {"date": the day the figures were worked out for, "keys": ["r1y", ...]}. The list hides those cells only while the stored figures
--                      are still of that day (a newer refresh replaces them, and the next run checks again). NULL for every other row.
-- Undo: DROP TABLE fund_check_findings, fund_check_runs, fund_check_limits; ALTER TABLE mf_schemes DROP COLUMN ret_hold;
--       ALTER TABLE etf_funds DROP COLUMN ret_hold. Nothing else reads them.
CREATE TABLE IF NOT EXISTS fund_check_limits (
    param  text PRIMARY KEY,
    value  double precision NOT NULL,
    unit   text NOT NULL,
    note   text NOT NULL
);
INSERT INTO fund_check_limits (param, value, unit, note) VALUES
    ('aum_pct',      1.0,  '%',     'AUM: the site''s figure within this many percent of the source''s figure for the same month'),
    ('ter_pp',       0.01, 'pp',    'Expense ratio: the site''s figure within this many percentage points of the source''s'),
    ('ret_pp',       0.01, 'pp',    'Returns: the recalculated return within this many percentage points of the shown one'),
    ('premium_pct',  10.0, '%',     'ETF premium to NAV: beyond this either way the figure goes to review'),
    ('price_days',   0,    'days',  'ETF price: this many trading days behind the last trading day are allowed'),
    ('nav_days',     0,    'days',  'NAV: this many days behind the latest NAV date are allowed')
ON CONFLICT (param) DO NOTHING;

CREATE TABLE IF NOT EXISTS fund_check_findings (
    kind          text NOT NULL,              -- 'mf' or 'etf'
    key           text NOT NULL,              -- AMFI scheme code, or the ETF's NSE symbol
    figure        text NOT NULL,              -- nav, aum, ter, r1y, r3y, r5y, price, premium, index
    rule          text NOT NULL,              -- stale, late, mismatch, missing, review
    name          text,
    house         text,
    source        text NOT NULL,              -- what the figure was compared with
    source_value  text,
    site_value    text,
    source_date   date,
    site_date     date,
    days_stale    integer,
    note          text,
    first_seen    date NOT NULL DEFAULT CURRENT_DATE,
    checked_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, key, figure, rule)
);
CREATE INDEX IF NOT EXISTS fund_check_findings_fig_idx ON fund_check_findings (figure, rule);

CREATE TABLE IF NOT EXISTS fund_check_runs (
    run_at   timestamptz PRIMARY KEY DEFAULT now(),
    counts   jsonb NOT NULL,
    checked  jsonb NOT NULL,
    seconds  real
);

ALTER TABLE mf_schemes ADD COLUMN IF NOT EXISTS ret_hold jsonb;
ALTER TABLE etf_funds ADD COLUMN IF NOT EXISTS ret_hold jsonb;

DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON fund_check_limits, fund_check_findings, fund_check_runs TO finlit_api;
    END IF;
END $$;
