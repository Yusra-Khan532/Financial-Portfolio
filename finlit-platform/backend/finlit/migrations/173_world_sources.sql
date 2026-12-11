-- Global Desk Part 0 (docs/WORLD.md, 6 Dec 2026): the source register. One row per source the desk reads or will read: how it is fetched, how often,
-- its limits, which sources stand in for it (fallback group and priority), when it counts as stale, and the credit line printed under its data.
-- The configuration columns are kept in step with finlit/world/register_data.py on every start (world/register.py sync); the health columns
-- (last_success_at, last_error_at, last_error, newest_item_at) are written only by the fetchers, from Part 1 on. An administrator's "off" switch
-- (enabled) survives the sync.
CREATE TABLE IF NOT EXISTS world_sources (
    id              text        PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9-]*$'),
    name            text        NOT NULL,
    kind            text        NOT NULL CHECK (kind IN ('official', 'media', 'aggregator', 'market', 'macro', 'calendar', 'widget', 'reference', 'ai', 'compute')),
    uses            text[]      NOT NULL DEFAULT '{}',
    region          text        NOT NULL,
    homepage        text        NOT NULL,
    endpoint        text,
    method          text        NOT NULL CHECK (method IN ('rss', 'atom', 'json', 'csv', 'xml', 'bulk', 'page', 'api', 'widget', 'computed')),
    relay           boolean     NOT NULL DEFAULT false,
    key_env         text,
    refresh_s       integer     NOT NULL CHECK (refresh_s >= 0),
    delay           text        NOT NULL CHECK (delay IN ('realtime', 'intraday', 'delayed-15m', 'eod', 'daily', 'weekly', 'monthly', 'release', 'static')),
    limits          text        NOT NULL DEFAULT '',
    grp             text        NOT NULL,
    priority        smallint    NOT NULL DEFAULT 1,
    max_age_h       integer     NOT NULL,
    attribution     text        NOT NULL,
    evidence        text        NOT NULL,
    part            smallint    NOT NULL,
    status          text        NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'active', 'retired')),
    note            text        NOT NULL DEFAULT '',
    enabled         boolean     NOT NULL DEFAULT true,
    last_success_at timestamptz,
    last_error_at   timestamptz,
    last_error      text,
    newest_item_at  timestamptz,
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS world_sources_group ON world_sources (grp, priority);

-- The Global Desk's switch: the World menu group and the desk pages show to members once the owner turns it on in the Console; administrators
-- always see them. The Sources page is public from the start.
INSERT INTO feature_flags (name, enabled) VALUES ('world_desk', false) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_sources TO finlit_api;
    END IF;
END $$;
