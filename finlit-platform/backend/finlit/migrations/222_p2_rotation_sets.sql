-- Phase 2, pack 02 (task #632): Company size and My stocks on the Sector Rotation map (step 3, Map view).
-- The nightly job `rotation-sets` (command refresh-rotation-sets, finlit/rotation_sets_job.py) runs, after each sector build, the rotation engine that
-- feeds /api/rotation on two more kinds of group, against the same yardstick (the average group of the Industries view):
--   - four company-size groups (Large, Mid, Small, Micro: the site's one size rule), each the equal-weighted group of the stocks Sector Pulse counts;
--   - every NSE stock with prices as a group of one, so a person's portfolio, watchlist or basket can be drawn from the stored rows.
-- The website only reads these tables (finlit/rotation_sets.py). A person's portfolio and lists are never stored here: their dots are picked from the
-- stock rows when the map is opened.

-- One row per sector build: the four size rows (the same fields as the rows of /api/rotation?show=sectors) and the run's facts.
CREATE TABLE IF NOT EXISTS rotation_set_runs (
    as_of       date        PRIMARY KEY,       -- the latest session of the sector board the rows were worked out for
    week        date        NOT NULL,          -- the weekly close the rows read (the engine's latest week)
    sizes       jsonb       NOT NULL,          -- [{slug: large|mid|small|micro, name, n, corner, corner_name, strength_pts, change_pts, vs_average, tail, ...}]
    stocks      integer     NOT NULL DEFAULT 0,  -- stock rows written for this session
    short       integer     NOT NULL DEFAULT 0,  -- stocks with prices but too little history for the 6-month figure
    made_at     timestamptz NOT NULL DEFAULT now()
);

-- One row per NSE stock, the latest session only (each run replaces the table's rows in one transaction).
CREATE TABLE IF NOT EXISTS rotation_set_stocks (
    sym         text        PRIMARY KEY,       -- NSE symbol, upper case
    as_of       date        NOT NULL,
    row         jsonb,                         -- the engine's row (as /api/rotation?show=sectors) with close and market value; NULL: too little history
    made_at     timestamptz NOT NULL DEFAULT now()
);

-- The pack's switch (RELEASE.md): on by the owner's decision (ship visible); the team can switch it off in this table without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_rotation_sets', true) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON rotation_set_runs TO finlit_api;
        GRANT SELECT, INSERT, UPDATE, DELETE ON rotation_set_stocks TO finlit_api;
    END IF;
END
$$;
