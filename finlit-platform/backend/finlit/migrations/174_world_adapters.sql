-- Global Desk Part 22 (docs/WORLD.md, 6 Dec 2026): source adapters. Every source is read through one interface (finlit/world/adapters/), and each
-- figure or feed is served from the first healthy source of its fallback group (finlit/world/resolver.py).
--
-- world_sources gains the back-off and health thresholds the resolver works with. backoff_s and fail_after are settings (not in the seed file, so
-- the start-up sync never touches them); fail_count, retry_at, last_attempt_at and items_last are written by the resolver only.
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS backoff_s       integer     NOT NULL DEFAULT 900 CHECK (backoff_s >= 60);
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS fail_after      smallint    NOT NULL DEFAULT 1 CHECK (fail_after >= 1);
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS fail_count      integer     NOT NULL DEFAULT 0;
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS retry_at        timestamptz;
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS last_attempt_at timestamptz;
ALTER TABLE world_sources ADD COLUMN IF NOT EXISTS items_last      integer;

-- One row per fallback group: which source serves it now, since when, the items it last gave (each carries its source_id), and what was tried.
CREATE TABLE IF NOT EXISTS world_groups (
    grp           text        PRIMARY KEY,
    serving       text,
    serving_since timestamptz,
    checked_at    timestamptz,
    newest_at     timestamptz,
    items         jsonb       NOT NULL DEFAULT '[]'::jsonb,
    tried         jsonb       NOT NULL DEFAULT '[]'::jsonb,
    note          text        NOT NULL DEFAULT ''
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_groups TO finlit_api;
    END IF;
END $$;
