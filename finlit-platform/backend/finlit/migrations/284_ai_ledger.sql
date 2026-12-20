-- FinLit AI plan F0 (task #780, docs/finlit-ai/NO-API.md): every outside AI call measured. ai_cost_log (migration 244) gets the route (the job or
-- web route that made the call) and the outcome (ok, error, quota, timeout: a failed call is a row too, with no tokens), and takes any provider
-- (Gemini and the AI router's providers join Claude, OpenAI and Perplexity). ai_cost_daily is the daily sum per feature, provider and model,
-- rewritten for the last 3 days by the job ai-cost-rollup, read by Console > FinLit AI ("Outside AI by feature"). Nothing is deleted.
ALTER TABLE ai_cost_log ADD COLUMN IF NOT EXISTS route text NOT NULL DEFAULT '';
ALTER TABLE ai_cost_log ADD COLUMN IF NOT EXISTS outcome text NOT NULL DEFAULT 'ok';
ALTER TABLE ai_cost_log DROP CONSTRAINT IF EXISTS ai_cost_log_provider_check;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ai_cost_log_provider_name') THEN
        ALTER TABLE ai_cost_log ADD CONSTRAINT ai_cost_log_provider_name CHECK (provider ~ '^[a-z0-9-]{2,30}$');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_constraint WHERE conname = 'ai_cost_log_outcome') THEN
        ALTER TABLE ai_cost_log ADD CONSTRAINT ai_cost_log_outcome CHECK (outcome IN ('ok', 'error', 'quota', 'timeout'));
    END IF;
END $$;

CREATE TABLE IF NOT EXISTS ai_cost_daily (
    day          date          NOT NULL,
    feature      text          NOT NULL,
    provider     text          NOT NULL,
    model        text          NOT NULL DEFAULT '',
    calls        integer       NOT NULL DEFAULT 0,
    errors       integer       NOT NULL DEFAULT 0,
    input        bigint        NOT NULL DEFAULT 0,
    output       bigint        NOT NULL DEFAULT 0,
    cost_usd     numeric(14,6) NOT NULL DEFAULT 0,
    seconds_sum  real          NOT NULL DEFAULT 0,
    seconds_max  real          NOT NULL DEFAULT 0,
    updated_at   timestamptz   NOT NULL DEFAULT now(),
    PRIMARY KEY (day, feature, provider, model)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON ai_cost_daily TO finlit_api;
    END IF;
END $$;
