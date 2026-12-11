-- Global Desk Part 11 (docs/WORLD.md D89-D92, task #641, 10 Dec 2026): the India pre-open brief and the evening wrap (/world/brief,
-- GET /api/world/brief, the Dashboard card).
--
-- world_briefs: one row per edition, kept so the page can show past editions. `day` is the IST day the edition is for; `edition` is the morning
-- brief (built from 07:50 IST, before NSE's 09:00 pre-open) or the evening wrap (from 20:30 IST). `day_kind` says what kind of day it was for
-- India's market: a trading day, a weekend, or an NSE holiday named in the economic calendar (D91). `headlines` is the free headline version (one
-- line each, every figure in it with its source and as-of); `body` is the full version: every section, every figure with its value, change, unit,
-- source, delay and as-of time or day, or a dash and the reason; nothing is filled in. Both are built by FinLit's template (world/brief.py) from
-- FinLit's own tables. `ai` holds the optional prose from the AI router (task "brief", Part 23) only when a provider answered and the text passed
-- the router's checks and the brief's own wording check (no advice, no opening call, no forecast); otherwise it is NULL and `ai_note` says why.
-- `problems` lists any template line the wording check refused (it should stay empty; a refused line is left out of the page). A rebuilt edition
-- (the job asked again the same day) replaces its row; another day or edition never does.
CREATE TABLE IF NOT EXISTS world_briefs (
    id                bigserial   PRIMARY KEY,
    day               date        NOT NULL,
    edition           text        NOT NULL CHECK (edition IN ('morning', 'evening')),
    day_kind          text        NOT NULL CHECK (day_kind IN ('trading', 'weekend', 'holiday')),
    built_at          timestamptz NOT NULL,
    template_version  text        NOT NULL,
    headlines         jsonb       NOT NULL DEFAULT '[]'::jsonb,
    body              jsonb       NOT NULL DEFAULT '{}'::jsonb,
    ai                jsonb,
    ai_note           text,
    problems          jsonb       NOT NULL DEFAULT '[]'::jsonb,
    sources           jsonb       NOT NULL DEFAULT '[]'::jsonb,
    run               jsonb       NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (day, edition)
);
CREATE INDEX IF NOT EXISTS world_briefs_built ON world_briefs (built_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON world_briefs TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE world_briefs_id_seq TO finlit_api;
    END IF;
END $$;
