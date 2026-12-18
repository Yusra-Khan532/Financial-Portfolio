-- Task #794 (FinLit AI plan F2, docs/finlit-ai/NO-API.md "The switch"): one mode per outside-AI feature (outside = today's outside model, local = no
-- outside model, off = the feature does nothing new), read once a minute by finlit/ai_modes.py, and one global switch `ai_outside` that, when
-- off, forces every feature to local. A feature without a row is "outside" (today's behaviour): nothing changes until a mode is set.
CREATE TABLE IF NOT EXISTS ai_feature_modes (
    feature    text PRIMARY KEY,
    mode       text NOT NULL CHECK (mode IN ('outside', 'local', 'off')),
    updated_by text,
    updated_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO feature_flags (name, enabled) VALUES ('ai_outside', true) ON CONFLICT (name) DO NOTHING;
