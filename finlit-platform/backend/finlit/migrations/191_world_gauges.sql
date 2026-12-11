-- Global Desk Part 26 (docs/WORLD.md, task #581, 7 Dec 2026): FinLit-computed gauges.
--
-- world_gauges: one row per gauge, day and formula version. `value` is what the formula gave for that day from exactly the inputs kept beside it
-- (`inputs`, the numbers and the fixed tables it read, with their dates), so any day can be worked out again by hand; `sources` are the register
-- ids the inputs came from. The formulas live in world/gauges.py (each with an id and a version); a new version adds rows beside the old ones and
-- never rewrites them. Filled by the world-gauges job (refresh-world-gauges, hourly); read by GET /api/world/gauges and /api/world/gauges/{id}.
-- A gauge whose inputs are missing has no row for that day: the page shows a dash and the reason the job recorded (macro_meta "world.gauges").
CREATE TABLE IF NOT EXISTS world_gauges (
    gauge        text             NOT NULL CHECK (gauge ~ '^[a-z0-9_]+$'),
    date         date             NOT NULL,
    version      integer          NOT NULL CHECK (version > 0),
    value        double precision NOT NULL,
    inputs       jsonb            NOT NULL,
    sources      text[]           NOT NULL,
    computed_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (gauge, date, version)
);
CREATE INDEX IF NOT EXISTS world_gauges_newest ON world_gauges (gauge, date DESC);

-- The gauges' own inputs join the world data store (migration 183): Indian ADRs abroad are shares (class "stock"), and the daily ship transits
-- through a sea lane (IMF PortWatch) are counts (class "count").
DO $$
BEGIN
    ALTER TABLE world_quotes_daily DROP CONSTRAINT IF EXISTS world_quotes_daily_class_check;
    ALTER TABLE world_quotes_daily ADD CONSTRAINT world_quotes_daily_class_check
        CHECK (class IN ('index', 'fund', 'commodity', 'fx', 'rate', 'stock', 'count'));
END $$;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_gauges TO finlit_api;
    END IF;
END $$;
