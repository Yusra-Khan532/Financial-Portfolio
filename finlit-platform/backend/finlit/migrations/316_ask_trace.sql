-- Task #840 part 2 (FinLit AI plan D7, "every answer can be replayed on the same data"; finlit/ask/replay.py): what each written answer read, kept
-- so it can be replayed exactly. Off until the team switches it on (Console > Features, "ask_trace"): measured growth may be above 50 MB a month.
--   ask_trace       one row per kept answer: the question and answer text, the engine, and its reads as a list of {name, args, ref | sha}; a filing
--                   read is a reference to the kept filing's pages (document_pages, unchanged by link), live data a compressed copy shared by sha.
--                   No member id is kept; an answer that read the member's own lists keeps those reads out (it says so).
--   ask_trace_blob  each distinct read's text once (zlib), by its sha256.
-- Kept 30 days, pruned as answers are written (at most hourly).
CREATE TABLE IF NOT EXISTS ask_trace (
    id         text        PRIMARY KEY,                -- a random id, given to the panel with the answer
    at         timestamptz NOT NULL DEFAULT now(),
    question   text        NOT NULL,
    answer     text        NOT NULL,
    engine     text,
    model      text,
    reads      jsonb       NOT NULL DEFAULT '[]'::jsonb,
    left_out   integer     NOT NULL DEFAULT 0,        -- reads of the member's own lists, not kept
    figures    jsonb                                  -- the figure check's counts at the time
);
CREATE INDEX IF NOT EXISTS ask_trace_at ON ask_trace (at);
CREATE TABLE IF NOT EXISTS ask_trace_blob (
    sha        text        PRIMARY KEY,
    body       bytea       NOT NULL,
    first_at   timestamptz NOT NULL DEFAULT now()
);
INSERT INTO feature_flags (name, enabled) VALUES ('ask_trace', false) ON CONFLICT (name) DO NOTHING;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON ask_trace, ask_trace_blob TO finlit_api;
    END IF;
END
$$;
