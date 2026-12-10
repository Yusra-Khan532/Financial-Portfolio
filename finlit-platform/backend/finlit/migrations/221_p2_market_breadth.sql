-- Phase 2, pack 01 (task #632): Market breadth on Sector Pulse, step 1 "Today in one minute".
-- The nightly job `breadth` (command refresh-breadth, finlit/breadth_job.py) counts, after each sector build, the stocks Sector Pulse scans (the members of
-- the groups with a reading) that closed above their own simple 20-, 50- and 200-day averages, that rose or fell, and that made a new 52-week high or low.
-- One row per session. A row once written is never rewritten by a later run (only `refresh-breadth --rebuild` does), so re-running the job for a past
-- close gives the same row, counted with the list of that day (no look-ahead).
CREATE TABLE IF NOT EXISTS market_breadth_days (
    d           date        PRIMARY KEY,
    n           integer     NOT NULL,          -- counted stocks that traded that session
    a20         integer     NOT NULL,          -- of them, closed above their own simple 20-day average ("rising", as on the page)
    a50         integer     NOT NULL,
    a200        integer     NOT NULL,
    n200        integer     NOT NULL,          -- of the n, those with 200 sessions of history (the base of a200)
    rose        integer     NOT NULL,
    fell        integer     NOT NULL,
    hi52        integer     NOT NULL,
    lo52        integer     NOT NULL,
    made_at     timestamptz NOT NULL DEFAULT now()
);

-- One row per sector build the job counted: the latest session's figures by company size and the run's own facts.
CREATE TABLE IF NOT EXISTS market_breadth_runs (
    as_of       date        PRIMARY KEY,       -- the session (the sector board's date)
    traded      integer     NOT NULL,
    month_ago   date,                          -- the last session on or before the same date a month earlier
    sizes       jsonb       NOT NULL,          -- [{band, n, a20, a50, a200, n200, rose, fell, hi52, lo52, a50_month_ago_pct, a50_3m_pct: [...]}]
    unsized     integer     NOT NULL DEFAULT 0,
    made_at     timestamptz NOT NULL DEFAULT now()
);

-- The pack's switch (RELEASE.md): on by the owner's decision (ship visible); the team can switch it off in this table without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_breadth', true) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON market_breadth_days TO finlit_api;
        GRANT SELECT, INSERT, UPDATE, DELETE ON market_breadth_runs TO finlit_api;
    END IF;
END
$$;
