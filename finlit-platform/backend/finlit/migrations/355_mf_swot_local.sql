-- Task #751 A1: the mutual fund pages' SWOT (job write-mf-swot) has its own AI mode, "mf_swot" (finlit/ai_modes.py FEATURES). Migration 345 set every
-- feature but FinLit AI's answers to "local", so that turning on the global switch `ai_outside` lets only "ask" reach an outside model (the decision
-- of 25 Dec 2026). A feature added later has no row and would run as "outside" then: this row holds "mf_swot" to the same rule. FinLit's own rules
-- write the card while it is local. The same terms as 345: only an "outside" row changes; "local" and "off" are kept, whoever set them; an
-- administrator can still choose another mode in the Console afterwards.
INSERT INTO ai_feature_modes (feature, mode, updated_by)
SELECT f, 'local', 'migration 355' FROM unnest(ARRAY['mf_swot']) AS f
ON CONFLICT (feature) DO UPDATE SET mode = 'local', updated_by = 'migration 355', updated_at = now()
 WHERE ai_feature_modes.mode = 'outside';
