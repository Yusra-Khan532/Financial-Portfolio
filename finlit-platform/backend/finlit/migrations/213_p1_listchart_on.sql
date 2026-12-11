-- Task #621, pack 08 (Screener List + chart): the Advanced screener's List + chart view previews a row's chart on hover, shows the figure's label once
-- in the list header and draws the chart in a trading-terminal style. The switch was added off by 198_p1_flags.sql; this release turns it on. An
-- administrator who already set the switch keeps their setting. No table and no endpoint change (the pack's api.md: no new endpoint).
UPDATE feature_flags SET enabled = true, updated_at = now() WHERE name = 'p1_listchart' AND updated_by IS NULL;
