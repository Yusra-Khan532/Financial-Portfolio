-- Task #621, pack 01 (Screen track record and Changes): "Tell me when this list changes" on a ready-made list of the Advanced stock screener. One row
-- per member and list (with the list's options); the alert run tells the member once after a saved close that changed the list (deduped in
-- auto_alert_sent). Each row counts as one alert against the plan's alert allowance.
CREATE TABLE IF NOT EXISTS screen_list_alerts (
    user_id    uuid        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    preset_id  text        NOT NULL,
    chips      text        NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, preset_id, chips)
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON screen_list_alerts TO finlit_api;
    END IF;
END
$$;
-- The Track record and Changes views go live with this release (the switch was added off by 198_p1_flags.sql). An administrator who already set the
-- switch keeps their setting.
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_track' AND updated_by IS NULL;
