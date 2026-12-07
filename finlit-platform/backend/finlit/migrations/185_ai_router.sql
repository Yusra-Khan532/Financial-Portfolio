-- Global Desk Part 23 (docs/WORLD.md, 7 Dec 2026): the free-quota AI router (finlit/ai/). Every AI call of the desk (impact cards, batched
-- classification, the brief's prose, exposure extraction, member questions) goes through one router that spreads it over free quotas, moves to the
-- next provider on a 429 or quota error, checks every answer, and falls to a facts-only result when nothing passes.
--
-- ai_providers: the provider table, edited in Console > AI quotas (admin, audited). One row per provider and model slot. The provider kind fixes
-- the address and the key's environment name in code (finlit/ai/providers.py), so the Console cannot point a key at another host. The model id is
-- Console data only and starts empty: a row with no model id is never called. Caps are calls (0 = no cap of FinLit's own); reset_clock says when
-- the provider's day turns over; data_class 'member' lets member text through (only kinds that do not keep or train on it may be marked so);
-- priorities maps each task to its place in that task's order (lower first; a task not listed is not served by the row).
CREATE TABLE IF NOT EXISTS ai_providers (
    id             text        PRIMARY KEY CHECK (id ~ '^[a-z0-9][a-z0-9-]*$'),
    provider       text        NOT NULL,
    label          text        NOT NULL,
    model_id       text        NOT NULL DEFAULT '',
    daily_cap      integer     NOT NULL DEFAULT 0 CHECK (daily_cap >= 0),
    minute_cap     integer     NOT NULL DEFAULT 0 CHECK (minute_cap >= 0),
    reset_clock    text        NOT NULL DEFAULT 'utc-midnight' CHECK (reset_clock IN ('pacific-midnight', 'utc-midnight', 'ist-midnight', 'headers')),
    data_class     text        NOT NULL DEFAULT 'public' CHECK (data_class IN ('public', 'member')),
    priorities     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    enabled        boolean     NOT NULL DEFAULT true,
    note           text        NOT NULL DEFAULT '',
    -- written by the daily canary (ai-canary job): the last score (share of the fixed set answered right), the one before, and whether the row is
    -- demoted (moved to the end of every order) with the reason
    canary_score   real,
    canary_prev    real,
    canary_at      timestamptz,
    demoted        boolean     NOT NULL DEFAULT false,
    demoted_reason text        NOT NULL DEFAULT '',
    updated_by     text,
    updated_at     timestamptz NOT NULL DEFAULT now()
);

-- The starting rows (no model ids: they are chosen in the Console). Caps and clocks are the free allowances measured in the zero-budget report;
-- the order per task follows its plan: Groq first for cards, Gemini's light model first for batched classification, Workers AI, SambaNova and
-- OpenRouter as fallbacks, FinLit AI's own engine (paid) off until switched on, Bedrock off until its client is built.
INSERT INTO ai_providers (id, provider, label, daily_cap, minute_cap, reset_clock, data_class, priorities, enabled, note) VALUES
    ('groq',          'groq',       'Groq (free plan)',                  1000, 30, 'headers',          'member', '{"card": 1, "brief": 1, "ask": 1, "classify": 3, "extract": 3}', true,
     'First card writer. Zero data retention switched on in the Groq console, so member text may go here.'),
    ('gemini-light',  'gemini',     'Gemini, light model (free tier)',    500, 15, 'pacific-midnight', 'public', '{"classify": 1, "extract": 1, "brief": 4, "card": 5}', true,
     'Batched classification, 25 stories a call. Free-tier inputs are used to improve Google''s products: public text only.'),
    ('gemini-card',   'gemini',     'Gemini, card model (free tier)',      20,  5, 'pacific-midnight', 'public', '{"card": 2, "brief": 2}', true,
     'Top cards batched 3 to 5 a call. Public text only.'),
    ('workers-ai',    'workers-ai', 'Cloudflare Workers AI',              300, 60, 'utc-midnight',     'public', '{"card": 3, "brief": 3, "classify": 2, "extract": 2}', true,
     'Budgeted share of the 10,000 neurons a day shared with translation and embeddings (resets 05:30 IST).'),
    ('sambanova',     'sambanova',  'SambaNova Cloud (free tier)',         20, 20, 'headers',          'public', '{"card": 4, "brief": 5}', true,
     'Last-resort card writer.'),
    ('openrouter',    'openrouter', 'OpenRouter free models',              50, 20, 'utc-midnight',     'public', '{"card": 5, "brief": 6, "classify": 4}', true,
     'Last resort for public text; the training opt-out is set on the account.'),
    ('finlit-ai',     'anthropic',  'FinLit AI''s own engine (paid)',     200, 20, 'ist-midnight',     'member', '{"ask": 2}', false,
     'The engine FinLit AI already uses; an empty model id means the model chosen in Console > FinLit AI. Costs money: off until switched on.'),
    ('bedrock',       'bedrock',    'Amazon Bedrock (AWS Activate credits)', 100, 10, 'utc-midnight',  'member', '{"card": 6}', false,
     'Top-ten cards while credits last. Its client is not built yet.')
ON CONFLICT (id) DO NOTHING;

-- The card cache: a card is written once per story version and stored, so page views cost nothing. A facts-only card is tried again after an hour.
CREATE TABLE IF NOT EXISTS ai_cards (
    story_id   text        NOT NULL,
    version    text        NOT NULL,
    task       text        NOT NULL DEFAULT 'card',
    result     jsonb       NOT NULL,
    provider   text,
    facts_only boolean     NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (story_id, version, task)
);

-- One row per provider per canary run (provider_id NULL when no provider was configured): the score, how many of the fixed set passed, the detail.
CREATE TABLE IF NOT EXISTS ai_canary_runs (
    id          bigserial   PRIMARY KEY,
    run_at      timestamptz NOT NULL DEFAULT now(),
    provider_id text,
    score       real,
    passed      integer,
    total       integer,
    demoted     boolean     NOT NULL DEFAULT false,
    note        text        NOT NULL DEFAULT '',
    detail      jsonb       NOT NULL DEFAULT '[]'::jsonb
);
CREATE INDEX IF NOT EXISTS ai_canary_runs_at ON ai_canary_runs (run_at DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON ai_providers, ai_cards, ai_canary_runs TO finlit_api;
        GRANT USAGE ON SEQUENCE ai_canary_runs_id_seq TO finlit_api;
    END IF;
END $$;
