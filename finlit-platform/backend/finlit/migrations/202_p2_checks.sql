-- Phase 2 pack 05: the accounting checks (Piotroski F, Beneish M, Altman Z) in company report section 10 and the Stock screener.
-- On for everyone from the start (decided: ship visible); the team can switch it off here without a deploy, and then only administrators see it.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_checks', true) ON CONFLICT (name) DO NOTHING;
