-- Task #850 (FinLit AI plan D11, docs/finlit-ai/NO-METER.md): questions without a meter. The switch, off until the owner turns it on in
-- Console > Data health > Features: with it on, answers served without an outside AI model (the own writer's ready answers, the B3 answer cards,
-- the local mode) never use a question of the plan's month, on every plan; answers an outside model writes still do. No table: the free answers'
-- own limits and counts live in Redis (ask:free:*), a day or an hour at a time.
INSERT INTO feature_flags (name, enabled) VALUES ('ask_no_meter', false) ON CONFLICT (name) DO NOTHING;
