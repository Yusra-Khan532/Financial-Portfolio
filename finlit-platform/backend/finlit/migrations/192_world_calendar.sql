-- Global Desk Part 8 (docs/WORLD.md, task #582): the economic calendar and the forecasts beside it.
--
-- econ_events: one row per scheduled release, meeting or result. Times are stored in UTC (scheduled_at) and shown in IST. Where a row comes from:
--   * the official schedules (source_id fomc-calendar, ecb-mpm-calendar, boj-mpm-schedule: read from their pages by the world-calendar job), and
--     the dates FinLit's editors enter in Console > World calendar from an official page (RBI MPC, MoSPI, BLS, a global peer's results date);
--   * Nasdaq's economic-calendar JSON (source_id nasdaq-econ-calendar): the next 14 days with each release's time, actual, consensus and previous,
--     polled again for 35 minutes after each scheduled release to fill the actual. A Nasdaq row for a meeting already held from an official schedule
--     fills that row instead of adding a second one (D49).
-- Values are kept as the source writes them ("56.6", "1,730K", "6.00%"); a blank stays NULL and the page shows a dash with its reason. Each cell
-- group names its source and when it was read: values_source / values_at (actual, consensus, prior), forecast_* (a nowcast or survey median an
-- editor or the job put in the forecast cell, D51). importance, category, driver (a world_drivers code, Part 2), event_type and india_angle come
-- from FinLit's catalogue (world/calendar_data.py, D50) or an editor. An editor's row or value is never overwritten by a fetch (edited = true).
CREATE TABLE IF NOT EXISTS econ_events (
    id              bigserial   PRIMARY KEY,
    key             text        NOT NULL UNIQUE,                    -- nasdaq:2026-12-04:08:30:US:initial-jobless-claims:1, fomc:2026-12-09, editor:<n> ...
    country         text        NOT NULL CHECK (country ~ '^[A-Z]{2}$'),   -- ISO 3166 (EA: the euro area; OT: another country, named in country_name)
    country_name    text        NOT NULL,
    code            text,                                           -- FinLit's event code (us-cpi, in-rbi-policy, fomc ...); NULL: not in the catalogue
    title           text        NOT NULL,
    scheduled_at    timestamptz NOT NULL,
    all_day         boolean     NOT NULL DEFAULT false,             -- the source gives the day but no time
    time_note       text,                                           -- "Tentative until the meeting before it", "Time not fixed" ...
    importance      smallint    NOT NULL DEFAULT 1 CHECK (importance BETWEEN 1 AND 3),   -- FinLit's India relevance: 3 high, 2 medium, 1 low
    category        text        NOT NULL DEFAULT 'other' CHECK (category IN ('policy', 'inflation', 'growth', 'jobs', 'pmi', 'consumer', 'trade',
                                                                             'energy', 'bonds', 'earnings', 'speech', 'other')),
    driver          text,                                           -- world_drivers.code (Part 2)
    event_type      text,                                           -- event_types.code (Part 2)
    india_angle     text,
    source_id       text        NOT NULL,                           -- the register row the date came from
    source_url      text,
    actual          text,
    consensus       text,
    prior           text,
    values_source   text,                                           -- register id of the actual / consensus / prior
    values_at       timestamptz,                                    -- when they were read
    forecast        text,                                           -- the forecast cell when no consensus exists: a nowcast or a survey median
    forecast_kind   text        CHECK (forecast_kind IS NULL OR forecast_kind IN ('nowcast', 'survey')),
    forecast_source text,
    forecast_as_of  date,
    forecast_url    text,
    note            text,
    status          text        NOT NULL DEFAULT 'scheduled' CHECK (status IN ('scheduled', 'released', 'cancelled')),
    edited          boolean     NOT NULL DEFAULT false,             -- an editor wrote or changed it: a fetch never overwrites it
    updated_by      text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS econ_events_when ON econ_events (scheduled_at);
CREATE INDEX IF NOT EXISTS econ_events_code ON econ_events (code, scheduled_at DESC) WHERE code IS NOT NULL;
CREATE INDEX IF NOT EXISTS econ_events_waiting ON econ_events (scheduled_at) WHERE actual IS NULL AND status = 'scheduled' AND NOT all_day;

-- The nowcasts FinLit reads beside a release (the Cleveland Fed's inflation nowcasts): one row per series, target month and measure, the newest
-- reading kept with the day it was made. History builds from launch day.
CREATE TABLE IF NOT EXISTS econ_nowcasts (
    series      text             NOT NULL,                          -- cpi, core-cpi, pce, core-pce
    target      text             NOT NULL CHECK (target ~ '^[0-9]{4}-[0-9]{2}$'),
    measure     text             NOT NULL,                          -- m/m
    value       double precision NOT NULL,
    as_of       date             NOT NULL,
    source      text             NOT NULL,
    fetched_at  timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (series, target, measure)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON econ_events TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE econ_events_id_seq TO finlit_api;
        GRANT SELECT, INSERT, UPDATE ON econ_nowcasts TO finlit_api;
    END IF;
END $$;
