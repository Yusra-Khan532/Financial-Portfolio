-- Task #958 (Alerts, built from the developer pack of 29 Dec 2026), step 1: the switch. Off by default: while it is off every page, job and API answer is as
-- before. An administrator turns it on with PUT /api/admin/features/alerts_v2. Undo: finlit/alerts2/undo.sql.
INSERT INTO feature_flags (name, enabled) VALUES ('alerts_v2', false) ON CONFLICT (name) DO NOTHING;

-- The few members who see the feature while the switch is off, to check it before it opens.
CREATE TABLE IF NOT EXISTS alert_testers (
    user_id  uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    added_by text,
    added_at timestamptz NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, DELETE ON alert_testers TO finlit_api;
    END IF;
END $$;
