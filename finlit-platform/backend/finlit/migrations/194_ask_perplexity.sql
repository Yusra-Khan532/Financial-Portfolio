-- FinLit AI on three engines (ask/engine.py, ask/perplexity_engine.py; the owner, 7 Dec 2026: "i have to also check the perpexility in our AI ...
-- put option in backend of switching and multipl model working ... also its cost monitoring table").
--
-- ask_engine (one row, Console > FinLit AI > Engine) gains:
--   mode 'perplexity' (every answer by Perplexity), 'split' (each member kept on one engine by the shares below) and 'route' (the engine by the
--   kind of question, ask/routing.py: news to one, a company's figures to another ...). 'both' (Claude and ChatGPT by openai_share) still reads.
--   perplexity_model ('' = the server's ASK_PERPLEXITY_MODEL), shares {"claude": 50, "openai": 50, "perplexity": 0} for 'split',
--   routes {"news": "perplexity", "default": "claude"} for 'route', fallback_order (who stands in, in turn, when an engine fails before any word
--   reached the member), budgets {"perplexity": 2.5} (US dollars a day per engine; at the cap that engine is skipped until midnight IST).
ALTER TABLE ask_engine DROP CONSTRAINT IF EXISTS ask_engine_mode_check;
ALTER TABLE ask_engine ADD CONSTRAINT ask_engine_mode_check CHECK (mode IN ('claude', 'openai', 'perplexity', 'both', 'split', 'route'));
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS perplexity_model text  NOT NULL DEFAULT '';
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS shares           jsonb NOT NULL DEFAULT '{"claude": 50, "openai": 50, "perplexity": 0}'::jsonb;
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS routes           jsonb NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS fallback_order   text[] NOT NULL DEFAULT ARRAY['claude', 'openai', 'perplexity'];
ALTER TABLE ask_engine ADD COLUMN IF NOT EXISTS budgets          jsonb NOT NULL DEFAULT '{}'::jsonb;

-- A member's thumbs up or down keeps which engine wrote the answer: Perplexity too.
DO $$
DECLARE c text;
BEGIN
    FOR c IN SELECT conname FROM pg_constraint WHERE conrelid = 'ai_feedback'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%engine%'
    LOOP
        EXECUTE format('ALTER TABLE ai_feedback DROP CONSTRAINT %I', c);
    END LOOP;
END $$;
ALTER TABLE ai_feedback ADD CONSTRAINT ai_feedback_engine_check CHECK (engine IS NULL OR engine IN ('claude', 'openai', 'perplexity'));

-- ask_cost_log: one row per answer written fresh for a member (repeats from the cache, the guard's replies and test questions are not written).
-- What it cost and why: the engine and model that answered (and the one that failed first, if another stood in), the kind of question (the
-- routing types), the tokens, the web searches, the cost in US dollars (exact when the provider reports it, as Perplexity does; else worked out
-- from the price list in ask/engine.py), the seconds it took and how it ended. Console > FinLit AI > Cost reads it by day, engine, model and kind.
-- No question text is kept here (the question memory and the votes keep what they keep); member ids only to count members and the heaviest users.
CREATE TABLE IF NOT EXISTS ask_cost_log (
    id           bigserial     PRIMARY KEY,
    at           timestamptz   NOT NULL DEFAULT now(),
    day          date          NOT NULL,
    engine       text          NOT NULL CHECK (engine IN ('claude', 'openai', 'perplexity')),
    model        text          NOT NULL DEFAULT '',
    fell_back    text          CHECK (fell_back IS NULL OR fell_back IN ('claude', 'openai', 'perplexity')),
    kind         text          NOT NULL DEFAULT 'question',
    qtype        text          NOT NULL DEFAULT '',
    user_id      uuid          REFERENCES users(id) ON DELETE SET NULL,
    plan         text,
    input        integer       NOT NULL DEFAULT 0,
    output       integer       NOT NULL DEFAULT 0,
    cache_read   integer       NOT NULL DEFAULT 0,
    cache_write  integer       NOT NULL DEFAULT 0,
    web_searches integer       NOT NULL DEFAULT 0,
    cost_usd     numeric(12,6) NOT NULL DEFAULT 0,
    exact        boolean       NOT NULL DEFAULT false,
    seconds      real,
    stop         text
);
CREATE INDEX IF NOT EXISTS ask_cost_log_day ON ask_cost_log (day, engine);
CREATE INDEX IF NOT EXISTS ask_cost_log_user ON ask_cost_log (user_id, day);

-- The Global Desk router (finlit/ai/providers.py) may use the same Perplexity key for public text: a row, switched off, with no model id until
-- one is chosen in Console > AI quotas.
INSERT INTO ai_providers (id, provider, label, daily_cap, minute_cap, reset_clock, data_class, priorities, enabled, note) VALUES
    ('perplexity', 'perplexity', 'Perplexity (paid)', 200, 20, 'ist-midnight', 'public', '{"brief": 7, "card": 6}', false,
     'Paid, the same key as FinLit AI''s Perplexity engine. Off until a model id is chosen and it is switched on. Public text only.')
ON CONFLICT (id) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, DELETE ON ask_cost_log TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE ask_cost_log_id_seq TO finlit_api;
    END IF;
END $$;
