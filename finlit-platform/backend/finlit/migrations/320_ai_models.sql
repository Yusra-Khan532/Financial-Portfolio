-- FinLit AI plan F7 (task #848, docs/finlit-ai/NO-API.md): our own trained models. One row per model file, named by its SHA-256, with how it was
-- made (manifest: base model and revision, data, recipe) and its eval on held-out pairs (per feature: how often its replies and the outside
-- model's pass the same checks). go_features: the only features it may serve (finlit/ai/own_model.allowed); none until its eval says go.
-- Small: one row per trained model; nothing is deleted.
CREATE TABLE IF NOT EXISTS ai_models (
    sha256         text         PRIMARY KEY CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    name           text         NOT NULL DEFAULT '',
    base           text         NOT NULL DEFAULT '',
    manifest       jsonb        NOT NULL,
    eval           jsonb        NOT NULL,
    go_features    text[]       NOT NULL DEFAULT '{}',
    registered_at  timestamptz  NOT NULL DEFAULT now(),
    evaluated_at   timestamptz  NOT NULL DEFAULT now()
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON ai_models TO finlit_api;
    END IF;
END $$;
