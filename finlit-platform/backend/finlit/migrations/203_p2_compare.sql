-- Task #632, Phase 2 pack 04: the switch for "Compare two figures" and the 11 new fields in Query builder (finlit/screener/qcompare.py,
-- finlit/compare_fields.py). Seeded on (decided: ship visible); set enabled = false in this table to give everyone but administrators today's page
-- and today's query language, without a deploy.
INSERT INTO feature_flags (name, enabled) VALUES ('p2_compare', true) ON CONFLICT (name) DO NOTHING;
