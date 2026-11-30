-- Part 13 (30 Nov 2026): the switch from FinEdge to the FinLit Data Platform (data.finlitventures.com/compat/finedge/v1). finlit/dataplatform.py
-- routes each FinEdge request by its dataset's mode; finlit/data_source.py keeps these tables. Every dataset starts on 'finedge' (today's behaviour).
CREATE TABLE IF NOT EXISTS data_source_mode (
    dataset     text        PRIMARY KEY,
    mode        text        NOT NULL DEFAULT 'finedge' CHECK (mode IN ('finedge', 'shadow', 'platform', 'frozen')),
    changed_by  text,                                         -- the admin's email (never a key)
    changed_at  timestamptz NOT NULL DEFAULT now()
);

-- every switch: who, when, from what to what; undo writes a new row (undo_of names the row it undoes)
CREATE TABLE IF NOT EXISTS data_source_log (
    id          bigserial   PRIMARY KEY,
    at          timestamptz NOT NULL DEFAULT now(),
    actor       text,
    dataset     text        NOT NULL,
    from_mode   text        NOT NULL,
    to_mode     text        NOT NULL,
    via         text        NOT NULL DEFAULT 'dataset',       -- dataset | main | undo | safety-net
    undo_of     bigint,
    batch       text                                          -- one main switch: every dataset it moved (undone together)
);
CREATE INDEX IF NOT EXISTS data_source_log_at ON data_source_log (at DESC);

-- one row: FinEdge refused the key (confirmed by a second request), so datasets on 'finedge' or 'shadow' fall through to the platform, then the
-- stored copy. Cleared from the Console, or when a FinEdge call goes through again (the canary).
CREATE TABLE IF NOT EXISTS data_source_state (
    key         text        PRIMARY KEY,
    body        jsonb       NOT NULL DEFAULT '{}'::jsonb,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- the shadow comparison, per night and dataset: the nightly job (stored FinEdge answers vs the platform) and the live sample (visitors' requests)
CREATE TABLE IF NOT EXISTS data_source_night (
    night       date        NOT NULL,
    dataset     text        NOT NULL,
    source      text        NOT NULL DEFAULT 'night',         -- night | live
    compared    integer     NOT NULL DEFAULT 0,
    matched     integer     NOT NULL DEFAULT 0,
    mismatched  integer     NOT NULL DEFAULT 0,
    failed      integer     NOT NULL DEFAULT 0,               -- the platform had no answer (404, empty, error, timeout)
    fields      integer     NOT NULL DEFAULT 0,
    fields_off  integer     NOT NULL DEFAULT 0,               -- figures more than 0.5% apart
    done        boolean     NOT NULL DEFAULT false,           -- the nightly job went through every company for this dataset
    updated_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (night, dataset, source)
);

-- the worst differences (capped per night and dataset): what the Console shows next to the match rates
CREATE TABLE IF NOT EXISTS data_source_diff (
    id          bigserial   PRIMARY KEY,
    night       date        NOT NULL,
    dataset     text        NOT NULL,
    source      text        NOT NULL DEFAULT 'night',
    req_key     text        NOT NULL,                         -- path + sorted params, never a key (finedge_capture.req_key)
    symbol      text,
    field       text        NOT NULL,
    finedge     text,
    platform    text,
    diff_pct    double precision,
    at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS data_source_diff_night ON data_source_diff (night DESC, dataset);

-- Part 13 safety rule: the capture copies FinEdge's own answers only, from FinEdge's own host; each answer keeps the host it came from (exported
-- with its fetched time on every record). Every answer stored before this column was taken by the capture from FinEdge (data.finedgeapi.com):
-- the job had no other source until Part 13.
-- A default, not an UPDATE: PostgreSQL adds it without rewriting the table (no long lock while the capture runs), and a capture still running the
-- previous code during the deploy stores the same host too.
ALTER TABLE finedge_raw ADD COLUMN IF NOT EXISTS source_host text DEFAULT 'data.finedgeapi.com';

-- the stored copy ('frozen'): a windowed request is found by its path (equality), then the window. finedge_raw has a few hundred thousand
-- narrow rows (the answers are stored out of line), so the index builds in seconds and the nightly comparison's prefix scan is cheap.
CREATE INDEX IF NOT EXISTS finedge_raw_path ON finedge_raw (path text_pattern_ops, fetched_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON data_source_mode, data_source_log, data_source_state, data_source_night, data_source_diff TO finlit_api;
        GRANT SELECT ON finedge_plan TO finlit_api;
        GRANT USAGE ON SEQUENCE data_source_log_id_seq, data_source_diff_id_seq TO finlit_api;
        GRANT SELECT ON finedge_raw TO finlit_api;
    END IF;
END $$;
