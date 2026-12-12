-- What FinLit's background AI features cost (12 Dec 2026): one row per paid model call that is not a FinLit AI answer (those stay in
-- ask_cost_log, whose rows count answers and feed the daily budgets). Written by finlit/ai/costlog.py from the token counts each provider sends
-- back with its reply: the concall AI summary, the portfolio AI summary, the document search's embeddings (documents and questions) and its
-- weekly test questions. Read by Console > FinLit AI and GET /api/admin/ai-costs. No member, question or document text is kept here.
CREATE TABLE IF NOT EXISTS ai_cost_log (
    id           bigserial     PRIMARY KEY,
    at           timestamptz   NOT NULL DEFAULT now(),
    day          date          NOT NULL,
    feature      text          NOT NULL,
    provider     text          NOT NULL CHECK (provider IN ('claude', 'openai', 'perplexity')),
    model        text          NOT NULL DEFAULT '',
    input        integer       NOT NULL DEFAULT 0,
    output       integer       NOT NULL DEFAULT 0,
    cache_read   integer       NOT NULL DEFAULT 0,
    cache_write  integer       NOT NULL DEFAULT 0,
    cost_usd     numeric(12,6) NOT NULL DEFAULT 0,
    exact        boolean       NOT NULL DEFAULT false,
    seconds      real
);
CREATE INDEX IF NOT EXISTS ai_cost_log_day ON ai_cost_log (day, feature);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, DELETE ON ai_cost_log TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE ai_cost_log_id_seq TO finlit_api;
    END IF;
END $$;
