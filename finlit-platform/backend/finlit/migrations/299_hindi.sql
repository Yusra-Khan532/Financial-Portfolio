-- FinLit AI plan D8 part 2 (Hindi): a "What changed" line written by code keeps its Hindi beside its English (finlit/hindi.py), written from the
-- same facts and kept only when every figure matches the English and no call word is in it. Shown only while the switch `hindi` is on (off until
-- the 50-line measurement, scripts/hindi_measure.py). Nothing is deleted.
ALTER TABLE doc_change ADD COLUMN IF NOT EXISTS text_hi text;
INSERT INTO feature_flags (name, enabled) VALUES ('hindi', false) ON CONFLICT (name) DO NOTHING;
