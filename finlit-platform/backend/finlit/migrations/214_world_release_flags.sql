-- Global Desk Part 16 (docs/WORLD.md D106-D108, task #645, 10 Dec 2026): the desk's release switches, stored like world_desk (migration 173).
-- Each is off until the owner turns it on in the Console (Data health > Feature switches, or World health > Release switches); while it is off,
-- what it gates is shown to administrators only (finlit/world/flags.py):
--   world_company_stats   company-level statistics (Part 14a's per-company betas, Part 14b's company event figures, later parts' company rows)
--   world_alerts          Global Desk alerts (Part 19 checks it before it sends or shows an alert)
--   world_public_metrics  new public metrics (today the impact engine v2's gold-set scores on /world/methodology)
-- Number 214: free on main and on every open branch on 10 Dec 2026 (208, 209, 211, 213, 216 and 220 to 223 are taken or claimed).
INSERT INTO feature_flags (name, enabled) VALUES ('world_company_stats', false) ON CONFLICT (name) DO NOTHING;
INSERT INTO feature_flags (name, enabled) VALUES ('world_alerts', false) ON CONFLICT (name) DO NOTHING;
INSERT INTO feature_flags (name, enabled) VALUES ('world_public_metrics', false) ON CONFLICT (name) DO NOTHING;
