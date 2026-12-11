-- Task #621, pack 03 (Seasonality and cycles): the page /markets/seasonality and its one link from Markets today go live with this release
-- (the switch was added off by 198_p1_flags.sql). An administrator who already set the switch keeps their setting.
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_season' AND updated_by IS NULL;
