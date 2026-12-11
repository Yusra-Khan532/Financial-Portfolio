-- Global Desk Part 19 (docs/WORLD.md D117-D120, task #648, 11 Dec 2026): saved feeds, alerts and exposure digests.
-- Number 225: the number the coordinator assigned (224 and lower are taken or claimed on main and the open branches).
--
--   world_saved_feeds   a member's named desk filters (the desk's own address parameters, checked by world/desk.py parse), at most the plan's
--                       number (auth/entitlements.py WORLD_FEEDS_BY_PLAN, from the plan placement table, D4); "alert" says whether a new
--                       market-moving story that matches it makes an alert
--   world_alert_prefs   a member's choices: in-app alerts for holdings and watchlists, e-mail, quiet hours (IST), the daily cap, the digests
--   world_member_alerts one row per member and story (the story is the cluster: one alert per story per member, never two), with what it reached,
--                       its words, and what became of it: sent, queued (quiet hours), capped (the daily cap; it waits in the digest), withheld
--                       (its words failed the alert wording check; logged with the phrases) or expired (queued too long)
--   world_digests       one stored digest per member, period and period start (daily after the evening wrap, weekly on Sunday)
--   world_alert_runs    one row per run of the world-alerts job, also while the world_alerts switch is off ("held"); kept 90 days
-- Nothing here is filled while the world_alerts switch is off except world_alert_runs (and a member's own feeds and choices).

CREATE TABLE IF NOT EXISTS world_saved_feeds (
    id          bigserial   PRIMARY KEY,
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        text        NOT NULL CHECK (char_length(name) BETWEEN 1 AND 60),
    params      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    alert       boolean     NOT NULL DEFAULT true,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS world_saved_feeds_name_idx ON world_saved_feeds (user_id, lower(name));
CREATE INDEX IF NOT EXISTS world_saved_feeds_user_idx ON world_saved_feeds (user_id, created_at);

CREATE TABLE IF NOT EXISTS world_alert_prefs (
    user_id       uuid        PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    holdings      boolean     NOT NULL DEFAULT true,
    watchlists    boolean     NOT NULL DEFAULT true,
    email_alerts  boolean     NOT NULL DEFAULT false,
    quiet_start   smallint    NOT NULL DEFAULT 22 CHECK (quiet_start BETWEEN 0 AND 23),
    quiet_end     smallint    NOT NULL DEFAULT 7 CHECK (quiet_end BETWEEN 0 AND 23),
    daily_cap     smallint    NOT NULL DEFAULT 5 CHECK (daily_cap BETWEEN 1 AND 10),
    digest_daily  boolean     NOT NULL DEFAULT false,
    digest_weekly boolean     NOT NULL DEFAULT false,
    digest_email  boolean     NOT NULL DEFAULT false,
    updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS world_member_alerts (
    id              bigserial   PRIMARY KEY,
    user_id         uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    story_id        bigint      NOT NULL,
    story_version   integer,
    reached         jsonb       NOT NULL DEFAULT '[]'::jsonb,
    title           text        NOT NULL,
    body            text        NOT NULL DEFAULT '',
    link            text,
    status          text        NOT NULL CHECK (status IN ('sent', 'queued', 'capped', 'withheld', 'expired')),
    reason          text,
    notification_id bigint,
    emailed_at      timestamptz,
    email_status    text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    sent_at         timestamptz,
    UNIQUE (user_id, story_id)
);
CREATE INDEX IF NOT EXISTS world_member_alerts_user_idx ON world_member_alerts (user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS world_member_alerts_status_idx ON world_member_alerts (status, created_at);

CREATE TABLE IF NOT EXISTS world_digests (
    id            bigserial   PRIMARY KEY,
    user_id       uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    period        text        NOT NULL CHECK (period IN ('daily', 'weekly')),
    period_start  timestamptz NOT NULL,
    period_end    timestamptz NOT NULL,
    body          jsonb       NOT NULL,
    stories       integer     NOT NULL DEFAULT 0,
    built_at      timestamptz NOT NULL DEFAULT now(),
    notified      boolean     NOT NULL DEFAULT false,
    emailed_at    timestamptz,
    email_status  text,
    UNIQUE (user_id, period, period_start)
);
CREATE INDEX IF NOT EXISTS world_digests_user_idx ON world_digests (user_id, built_at DESC);

CREATE TABLE IF NOT EXISTS world_alert_runs (
    id           bigserial   PRIMARY KEY,
    started_at   timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz,
    status       text        NOT NULL,
    reason       text,
    counts       jsonb       NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX IF NOT EXISTS world_alert_runs_at_idx ON world_alert_runs (started_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON world_saved_feeds, world_alert_prefs, world_member_alerts, world_digests, world_alert_runs TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE world_saved_feeds_id_seq, world_member_alerts_id_seq, world_digests_id_seq, world_alert_runs_id_seq TO finlit_api;
    END IF;
END $$;
