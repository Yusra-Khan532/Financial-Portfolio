-- Global Desk Part 14b (docs/WORLD.md D85-D88, task #639, 10 Dec 2026): analogs and event studies. What FinLit's 35 sectors did, against the
-- Nifty 500, in the 1, 5 and 20 sessions after past episodes of a sharp move in Brent, the US 10-year yield, the rupee and the broad dollar
-- (analog_triggers, analog_stats), and their cumulative abnormal returns around dated events: US FDA warning letters and import alerts on Indian
-- pharma companies, tariff announcements in the official wire, and global peers' guidance cuts (event_study_stats, event_study_events).
--
-- Immutable snapshots, exactly like Part 14a's factor_betas (migration 201): the snapshot id is the as-of date and the SHA-256 of the inputs, so
-- the same inputs always give the same snapshot; rows are never updated (a trigger refuses it); readers take the newest complete snapshot; the
-- newest 15 are kept (and always the newest full one), older ones removed whole (finlit/world/offload/analog_tasks.py KEEP_SNAPSHOTS). Written by
-- the impact-stats job's offloaded task analog-stats (GitHub Actions, or the server's reduced fallback); read by GET /api/world/analogs and
-- GET /api/world/events (finlit/world/analogs_api.py).
CREATE TABLE IF NOT EXISTS analog_snapshots (
    snapshot_id    text        PRIMARY KEY CHECK (snapshot_id ~ '^an-[0-9]{8}-[0-9a-f]{12}$'),
    as_of          date        NOT NULL,
    method_version integer     NOT NULL CHECK (method_version > 0),
    scope          text        NOT NULL CHECK (scope IN ('full', 'reduced')),
    status         text        NOT NULL CHECK (status IN ('writing', 'complete')),
    run_id         text        NOT NULL,
    inputs_hash    text        NOT NULL CHECK (inputs_hash ~ '^[0-9a-f]{64}$'),
    episodes       integer     NOT NULL DEFAULT 0,
    sectors        integer     NOT NULL DEFAULT 0,
    events         integer     NOT NULL DEFAULT 0,
    rows           integer     NOT NULL DEFAULT 0,
    meta           jsonb       NOT NULL,             -- the trigger series (source, publication lag, first and last), the benchmark, placebo draws
    created_at     timestamptz NOT NULL DEFAULT now(),
    completed_at   timestamptz
);
CREATE INDEX IF NOT EXISTS analog_snapshots_newest ON analog_snapshots (as_of DESC, completed_at DESC) WHERE status = 'complete';

-- One row per episode of a trigger, found in the series as known on the as-of date. 'open': still past the threshold on the last observation
-- known (its end is not known yet; never used). cool_until: no later episode of the same trigger starts on or before it (null: not before the
-- as-of date). size: the largest move of the episode (per cent, or basis points for a yield); start_move: the move on its first day.
CREATE TABLE IF NOT EXISTS analog_triggers (
    snapshot_id    text             NOT NULL REFERENCES analog_snapshots (snapshot_id) ON DELETE CASCADE,
    trigger        text             NOT NULL CHECK (trigger ~ '^[a-z0-9_]+$'),
    episode        smallint         NOT NULL CHECK (episode > 0),
    status         text             NOT NULL CHECK (status IN ('closed', 'open')),
    start_date     date             NOT NULL,
    end_date       date             NOT NULL,
    base_date      date             NOT NULL,
    peak_date      date             NOT NULL,
    size           double precision NOT NULL,
    start_move     double precision NOT NULL,
    cool_until     date,
    sessions_after integer          NOT NULL CHECK (sessions_after >= 0),
    as_of          date             NOT NULL,
    PRIMARY KEY (snapshot_id, trigger, episode),
    CHECK (base_date < start_date AND start_date <= peak_date AND peak_date <= end_date AND end_date <= as_of)
);

-- Per trigger, entity and horizon (1, 5, 20 sessions after the episode's end): a sector's excess return over the Nifty 500 (measure 'excess'),
-- or the Nifty 500's own return (entity_type 'index', measure 'return'). 'n_too_small' (fewer than 8 episodes): N and the sample, no figure.
CREATE TABLE IF NOT EXISTS analog_stats (
    snapshot_id    text             NOT NULL REFERENCES analog_snapshots (snapshot_id) ON DELETE CASCADE,
    trigger        text             NOT NULL CHECK (trigger ~ '^[a-z0-9_]+$'),
    entity_type    text             NOT NULL CHECK (entity_type IN ('sector', 'index')),
    entity         text             NOT NULL,
    horizon        smallint         NOT NULL CHECK (horizon IN (1, 5, 20)),
    measure        text             NOT NULL CHECK (measure IN ('excess', 'return')),
    status         text             NOT NULL CHECK (status IN ('ok', 'n_too_small')),
    n              integer          NOT NULL CHECK (n >= 0),
    median         double precision,
    q1             double precision,
    q3             double precision,
    hit_rate       double precision CHECK (hit_rate IS NULL OR hit_rate BETWEEN 0 AND 1),
    mean           double precision,
    sample_start   date,
    sample_end     date,
    as_of          date             NOT NULL,
    PRIMARY KEY (snapshot_id, trigger, entity_type, entity, horizon),
    CHECK ((status = 'ok') = (median IS NOT NULL AND q1 IS NOT NULL AND q3 IS NOT NULL AND hit_rate IS NOT NULL)),
    CHECK (status = 'ok' OR (median IS NULL AND q1 IS NULL AND q3 IS NULL AND hit_rate IS NULL AND mean IS NULL)),
    CHECK (q1 IS NULL OR q1 <= q3),
    CHECK (sample_start IS NULL OR sample_end IS NULL OR (sample_start <= sample_end AND sample_end <= as_of))
);
CREATE INDEX IF NOT EXISTS analog_stats_entity ON analog_stats (entity_type, entity, snapshot_id);

-- Per event kind, entity and window ('0_1' [0,+1], '0_5' [0,+5], 'm1_5' [-1,+5] sessions around day 0): N events, the mean and median
-- cumulative abnormal return (per cent), the share positive, the sign test, the placebo share and how it was drawn (draws and seed).
CREATE TABLE IF NOT EXISTS event_study_stats (
    snapshot_id    text             NOT NULL REFERENCES analog_snapshots (snapshot_id) ON DELETE CASCADE,
    event_kind     text             NOT NULL CHECK (event_kind ~ '^[a-z0-9_]+$'),
    entity_type    text             NOT NULL CHECK (entity_type IN ('stocks', 'sector')),
    entity         text             NOT NULL,
    win            text             NOT NULL CHECK (win IN ('0_1', '0_5', 'm1_5')),
    status         text             NOT NULL CHECK (status IN ('ok', 'n_too_small')),
    n              integer          NOT NULL CHECK (n >= 0),
    mean_car       double precision,
    median_car     double precision,
    pos_share      double precision CHECK (pos_share IS NULL OR pos_share BETWEEN 0 AND 1),
    sign_p         double precision CHECK (sign_p IS NULL OR sign_p BETWEEN 0 AND 1),
    placebo_p      double precision CHECK (placebo_p IS NULL OR placebo_p BETWEEN 0 AND 1),
    placebo_draws  integer,
    placebo_seed   bigint,
    beta_median    double precision,
    sample_start   date,
    sample_end     date,
    as_of          date             NOT NULL,
    PRIMARY KEY (snapshot_id, event_kind, entity_type, entity, win),
    CHECK ((status = 'ok') = (mean_car IS NOT NULL AND median_car IS NOT NULL AND pos_share IS NOT NULL)),
    CHECK (sample_start IS NULL OR sample_end IS NULL OR (sample_start <= sample_end AND sample_end <= as_of))
);

-- The events themselves, after merging repeats (merged: how many more items named the same event within 5 sessions). The CARs are of the
-- event's own entity (the named company, or the peer's sector); a tariff is market-wide, so its row carries none (event_study_stats has each
-- sector). status: used | pending (day 0 not reached by the as-of date) | short_history (too few sessions before day 0) | no_prices.
CREATE TABLE IF NOT EXISTS event_study_events (
    snapshot_id    text             NOT NULL REFERENCES analog_snapshots (snapshot_id) ON DELETE CASCADE,
    event_kind     text             NOT NULL CHECK (event_kind ~ '^[a-z0-9_]+$'),
    event_no       integer          NOT NULL CHECK (event_no > 0),
    day0           date,
    published_on   date             NOT NULL,
    entity_type    text             NOT NULL CHECK (entity_type IN ('stock', 'sector', 'market')),
    entity         text             NOT NULL,
    source_id      text             NOT NULL,
    item_id        bigint           NOT NULL,
    merged         integer          NOT NULL DEFAULT 0 CHECK (merged >= 0),
    status         text             NOT NULL CHECK (status IN ('used', 'pending', 'short_history', 'no_prices')),
    beta           double precision,
    est_n          integer,
    car_0_1        double precision,
    car_0_5        double precision,
    car_m1_5       double precision,
    as_of          date             NOT NULL,
    PRIMARY KEY (snapshot_id, event_kind, event_no),
    CHECK (published_on <= as_of AND (day0 IS NULL OR day0 <= as_of))
);

-- Snapshots never change once written: a new run writes a new snapshot.
CREATE OR REPLACE FUNCTION analog_rows_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION '% rows are immutable: a new run writes a new snapshot', TG_TABLE_NAME;
END $$;
DROP TRIGGER IF EXISTS analog_triggers_no_update ON analog_triggers;
CREATE TRIGGER analog_triggers_no_update BEFORE UPDATE ON analog_triggers FOR EACH ROW EXECUTE FUNCTION analog_rows_immutable();
DROP TRIGGER IF EXISTS analog_stats_no_update ON analog_stats;
CREATE TRIGGER analog_stats_no_update BEFORE UPDATE ON analog_stats FOR EACH ROW EXECUTE FUNCTION analog_rows_immutable();
DROP TRIGGER IF EXISTS event_study_stats_no_update ON event_study_stats;
CREATE TRIGGER event_study_stats_no_update BEFORE UPDATE ON event_study_stats FOR EACH ROW EXECUTE FUNCTION analog_rows_immutable();
DROP TRIGGER IF EXISTS event_study_events_no_update ON event_study_events;
CREATE TRIGGER event_study_events_no_update BEFORE UPDATE ON event_study_events FOR EACH ROW EXECUTE FUNCTION analog_rows_immutable();

-- A snapshot row changes once, from writing to complete (in the same transaction as its rows); nothing else about it ever changes.
CREATE OR REPLACE FUNCTION analog_snapshots_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'writing' AND NEW.status = 'complete'
       AND (NEW.snapshot_id, NEW.as_of, NEW.method_version, NEW.scope, NEW.run_id, NEW.inputs_hash, NEW.meta, NEW.created_at)
           IS NOT DISTINCT FROM (OLD.snapshot_id, OLD.as_of, OLD.method_version, OLD.scope, OLD.run_id, OLD.inputs_hash, OLD.meta, OLD.created_at) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'an analog_snapshots row is immutable once complete';
END $$;
DROP TRIGGER IF EXISTS analog_snapshots_once ON analog_snapshots;
CREATE TRIGGER analog_snapshots_once BEFORE UPDATE ON analog_snapshots FOR EACH ROW EXECUTE FUNCTION analog_snapshots_guard();

-- The events found so far, kept for good (news_items keeps an item 180 days, D35; an event study needs every past event). One row per kind,
-- entity and item, written by the export when it applies the rules (rule_version) to the stored items; the headline, link and source are kept
-- so a past event still names where it was read. Never updated: a rule change adds rows under its new version.
CREATE TABLE IF NOT EXISTS world_event_log (
    id             bigserial   PRIMARY KEY,
    event_kind     text        NOT NULL CHECK (event_kind ~ '^[a-z0-9_]+$'),
    entity_type    text        NOT NULL CHECK (entity_type IN ('stock', 'sector', 'market')),
    entity         text        NOT NULL,
    sector         text,
    item_id        bigint      NOT NULL,
    source_id      text        NOT NULL,
    title          text        NOT NULL,
    url            text        NOT NULL CHECK (url ~ '^https?://'),
    published_at   timestamptz NOT NULL,
    time_precision text        NOT NULL CHECK (time_precision IN ('minute', 'day')),
    fetched_at     timestamptz NOT NULL,
    rule_version   text        NOT NULL,
    logged_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (event_kind, entity_type, entity, item_id)
);
CREATE INDEX IF NOT EXISTS world_event_log_kind ON world_event_log (event_kind, published_at);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON analog_snapshots, analog_triggers, analog_stats, event_study_stats, event_study_events TO finlit_api;
        GRANT SELECT, INSERT ON world_event_log TO finlit_api;
        GRANT USAGE ON SEQUENCE world_event_log_id_seq TO finlit_api;
    END IF;
END $$;
