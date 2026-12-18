-- Task #751 (A1, the change spec of 16 Dec 2026): the "AI summary - SWOT" card on every mutual fund page.
-- One row per scheme, written by the mf-swot job (finlit/mf_ai_swot.py) with the cheapest fast model, never on a page view. The job writes a
-- fund again only when its inputs changed (`fp`: the month of its returns, its size, cost, exit load, managers, category and holdings
-- disclosure, and the prompt version), so a fund costs one short model call a month at most. The page reads `body` as it is; a row whose
-- status is not 'ok' is never shown (the card is hidden). Public fund data only: nothing here holds member data.
--   body        {"s": [...], "w": [...], "o": [...], "t": [...], "asOf": "YYYY-MM-DD", "holdingsAsOf": "YYYY-MM-DD"|null}: at most 2 lines each
--   checks      what the guard dropped (advice words, figures not in the input, too long), and why a failed row failed
--   cost_micro  what the writing cost so far, in millionths of a dollar (all tries)
CREATE TABLE IF NOT EXISTS mf_ai_swot (
    code        integer     PRIMARY KEY,
    fp          text        NOT NULL,
    status      text        NOT NULL CHECK (status IN ('ok', 'failed')),
    body        jsonb,
    checks      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    model       text,
    prompt      text,
    tries       integer     NOT NULL DEFAULT 0,
    cost_micro  bigint      NOT NULL DEFAULT 0,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS mf_ai_swot_made ON mf_ai_swot (made_at);

DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN GRANT SELECT, INSERT, UPDATE, DELETE ON mf_ai_swot TO finlit_api; END IF; END $$;
