-- Task #632, Phase 2 packs 05 and 04: one switch per pack, in one file because 204 is the one number left in this task's range.
-- p2_checks: the accounting checks (Piotroski F, Beneish M, Altman Z) in company report section 10 and the Stock screener (finlit/acc_checks.py).
-- p2_compare: "Compare two figures" and the 11 new fields in Query builder (finlit/screener/qcompare.py, finlit/compare_fields.py).
-- Both on for everyone from the start (decided: ship visible); set enabled = false here to give everyone but administrators today's page, without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_checks', true) ON CONFLICT (name) DO NOTHING;
INSERT INTO feature_flags (name, enabled) VALUES ('p2_compare', true) ON CONFLICT (name) DO NOTHING;
