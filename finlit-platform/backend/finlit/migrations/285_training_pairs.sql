-- FinLit AI plan F1 (task #782, docs/finlit-ai/NO-API.md): what the outside models teach us, kept while the keys work. One row per distinct
-- input and reply of a feature whose input is public (filing documents, company and fund data, news): the exact input and the model's exact
-- reply, zlib-compressed, the verdict of FinLit's own checks (passed, failed, unchecked) and their counts, and where the input came from.
-- No member id and nothing a member wrote or owns. Written by finlit/ai/pairs.py; exported as JSONL for F7. Nothing is deleted (11 Dec rule).
CREATE TABLE IF NOT EXISTS training_pairs (
    id            bigserial    PRIMARY KEY,
    made_at       timestamptz  NOT NULL DEFAULT now(),
    feature       text         NOT NULL,
    model         text         NOT NULL DEFAULT '',
    input_sha     text         NOT NULL CHECK (input_sha ~ '^[0-9a-f]{64}$'),
    output_sha    text         NOT NULL CHECK (output_sha ~ '^[0-9a-f]{64}$'),
    input_z       bytea        NOT NULL,
    output_z      bytea        NOT NULL,
    verdict       text         NOT NULL DEFAULT 'unchecked' CHECK (verdict IN ('passed', 'failed', 'unchecked')),
    grade         jsonb        NOT NULL DEFAULT '{}'::jsonb,
    refs          jsonb        NOT NULL DEFAULT '{}'::jsonb,
    stored_bytes  integer      NOT NULL,
    text_chars    integer      NOT NULL,
    UNIQUE (feature, input_sha, output_sha)
);
CREATE INDEX IF NOT EXISTS training_pairs_feature_idx ON training_pairs (feature, made_at);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT ON training_pairs TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE training_pairs_id_seq TO finlit_api;
    END IF;
END $$;
