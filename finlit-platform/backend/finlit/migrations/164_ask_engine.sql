-- Which engine writes FinLit AI's answers (ask/engine.py; Console > FinLit AI > Engine): Claude only, ChatGPT only, or both (each member kept on one
-- engine by a share), with the other engine standing in when one fails. One row. Claude only until an administrator changes it; ChatGPT also needs
-- OPENAI_API_KEY on the server. The Answer check (ask/check.py) now records which engine each run asked, so Claude and ChatGPT are compared on the
-- same questions.
CREATE TABLE IF NOT EXISTS ask_engine (
    id           int         PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    mode         text        NOT NULL DEFAULT 'claude' CHECK (mode IN ('claude', 'openai', 'both')),
    openai_share int         NOT NULL DEFAULT 50 CHECK (openai_share BETWEEN 0 AND 100),
    fallback     boolean     NOT NULL DEFAULT true,
    openai_model text        NOT NULL DEFAULT '',
    updated_by   text,
    updated_at   timestamptz NOT NULL DEFAULT now()
);
INSERT INTO ask_engine (id) VALUES (1) ON CONFLICT (id) DO NOTHING;
ALTER TABLE ask_check_runs ADD COLUMN IF NOT EXISTS engine text NOT NULL DEFAULT 'claude';
ALTER TABLE ask_check_runs ADD COLUMN IF NOT EXISTS model text;
-- A member's thumbs up or down on a FinLit AI answer records which engine wrote it, so the two are compared on real questions.
ALTER TABLE ai_feedback ADD COLUMN IF NOT EXISTS engine text CHECK (engine IS NULL OR engine IN ('claude', 'openai'));
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON ask_engine TO finlit_api;
    END IF;
END
$$;
