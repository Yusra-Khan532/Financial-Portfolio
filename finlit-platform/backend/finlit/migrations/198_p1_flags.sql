-- Task #621 (FinLit vs Kalpi, phase 1, the eight packs of 8 Dec 2026): one switch per pack, in the feature_flags table of 060. A switch that is off
-- shows its part to administrators only, so the site stays exactly as it was until a pack is switched on (Console > Feature switches).
-- p1_hide (04, Hide amounts) ships on: it changes nothing until a member presses the eye, and it was checked in all four views first.
-- Each later pack's pull request turns its own switch on the same way, only while no administrator has set it (updated_by IS NULL).
INSERT INTO feature_flags (name, enabled) VALUES
    ('p1_hide', true),
    ('p1_gloss', false),
    ('p1_ai_card', false),
    ('p1_season', false),
    ('p1_assume', false),
    ('p1_baskets_log', false),
    ('p1_track', false),
    ('p1_listchart', false)
ON CONFLICT (name) DO NOTHING;
