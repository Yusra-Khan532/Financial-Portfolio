-- Task #551 (AI portfolio summary, SWOT): thumbs up / down and "Report a mistake" on each point of a member's portfolio summary, logged with the
-- input metrics the point was built from (spec: "logged with the input metrics"), so the team can check the rule and its figures. One vote per member
-- per point and summary day; a report keeps the member's note (up to 500 letters). No holding amounts or folio numbers are stored: only the point's
-- sentence, its metric, value, yardstick, source and date.
CREATE TABLE IF NOT EXISTS swot_feedback (
    id            bigserial   PRIMARY KEY,
    user_id       uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind          text        NOT NULL CHECK (kind IN ('mf', 'eq', 'combined')),
    point_id      text        NOT NULL,                     -- the rule id, e.g. 'mf.W.dup.overlap'
    vote          text        NOT NULL CHECK (vote IN ('up', 'down', 'report')),
    note          text,                                     -- "Report a mistake": what the member says is wrong
    point         jsonb       NOT NULL,                     -- the point as shown: sentence, holding, metric, value, yardstick, source, date
    metrics       jsonb,                                    -- the input metrics of that point (value, unit, source, date)
    rules_version text,
    summary_day   date        NOT NULL DEFAULT CURRENT_DATE,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS swot_feedback_one_vote ON swot_feedback (user_id, kind, point_id, summary_day) WHERE vote <> 'report';
CREATE INDEX IF NOT EXISTS swot_feedback_recent ON swot_feedback (created_at DESC);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON swot_feedback TO finlit_api;
        GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO finlit_api;
    END IF;
END $$;
