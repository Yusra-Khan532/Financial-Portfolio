-- Task #831 (FinLit AI plan D10, "the AI comes to you"): a morning brief per member, and alerts when a holding's measure breaks its own trend.
-- Built by code (finlit/brief/), no outside model: the new filings and results of the companies a member holds (equity portfolio) and follows
-- (watchlists), each with its figure and source link; the day's Indian policy releases (FinLit's economic calendar); insider and SAST trades
-- when that table exists (task #820). Delivered in-app: one bell item a morning, the brief at /brief.
--
-- member_brief: one row per member and IST day. items holds the lines as shown (company symbols, figures, links: never anything the member
--   typed); since is the start of the window the brief covers. Personal: read only by its member (/api/me/brief), never cached publicly.
-- member_trend_alert: one row per member, company, quarter and measure already alerted, so an alert is sent once.
-- Size: one row a member a weekday with something to say, at most 25 lines; measured about 830 bytes a row stored (1,000 members, 21 lines each
-- on average, on a local copy): for 1,000 such members about 0.2 GB a year (not measured live). Nothing is removed (the owner's rule: no delete without a verified copy); a prune, after a copy, is the team's decision
-- (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS member_brief (
    id          bigserial   PRIMARY KEY,
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    day         date        NOT NULL,
    since       timestamptz NOT NULL,
    items       jsonb       NOT NULL,
    counts      jsonb       NOT NULL DEFAULT '{}',
    created_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, day)
);
CREATE INDEX IF NOT EXISTS member_brief_user_idx ON member_brief (user_id, day DESC);

CREATE TABLE IF NOT EXISTS member_trend_alert (
    user_id     uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    symbol      text        NOT NULL,
    quarter     text        NOT NULL,
    measure     text        NOT NULL,
    sent_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, symbol, quarter, measure)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON member_brief, member_trend_alert TO finlit_api;
    END IF;
END $$;
