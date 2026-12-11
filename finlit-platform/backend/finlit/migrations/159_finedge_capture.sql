-- FinEdge capture (Part 1 of the move to FinLit's own data platform, 29 Nov 2026): a complete raw copy of every FinEdge answer, for FinLit's own use
-- only (never resold; every row keeps its source). finlit/finedge_capture.py fills it; the job "finedge-capture" walks the plan.
-- finedge_plan: one row per request to make (no API key in params, ever). finedge_raw: each distinct answer, gzip-compressed, with its sha256.
CREATE TABLE IF NOT EXISTS finedge_plan (
    req_key      text        PRIMARY KEY,                     -- endpoint path + sorted params (no token): stable and unique
    tier         smallint    NOT NULL,                        -- 0 market-wide .. 5 daily series (lower goes first)
    rank         integer     NOT NULL DEFAULT 0,              -- inside a tier: larger companies first (lower rank first)
    endpoint     text        NOT NULL,                        -- the endpoint's name, e.g. financials:pl:annual
    path         text        NOT NULL,
    params       jsonb       NOT NULL DEFAULT '{}'::jsonb,
    symbol       text,
    basis        text,                                        -- c | s for basis-dependent endpoints, else null
    state        text        NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'ok', 'empty', 'failed', 'split')),   -- split: answered by narrower windows (its children)
    attempts     smallint    NOT NULL DEFAULT 0,
    next_try_at  timestamptz NOT NULL DEFAULT now(),
    last_status  integer,
    reason       text,                                        -- why it is empty or failed, in words
    parent       text,                                        -- a window split from a wider request that FinEdge refused
    meta         jsonb       NOT NULL DEFAULT '{}'::jsonb,    -- window chain state (the next older window is planned only while answers keep coming)
    volatile     boolean     NOT NULL DEFAULT false,          -- a snapshot or a window reaching into the future: its answer changes, so the weekly re-check skips it
    recheck      boolean     NOT NULL DEFAULT false,          -- picked for the weekly 1% re-check: fetched again and its sha256 compared
    done_at      timestamptz,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS finedge_plan_queue ON finedge_plan (tier, rank, req_key) WHERE state = 'pending';
CREATE INDEX IF NOT EXISTS finedge_plan_state ON finedge_plan (tier, endpoint, basis, state);

CREATE TABLE IF NOT EXISTS finedge_raw (
    id            bigserial   PRIMARY KEY,
    req_key       text        NOT NULL,
    endpoint      text        NOT NULL,
    path          text        NOT NULL,
    params        jsonb       NOT NULL DEFAULT '{}'::jsonb,
    symbol        text,
    basis         text,
    fetched_at    timestamptz NOT NULL DEFAULT now(),
    http_status   integer     NOT NULL,
    bytes         integer     NOT NULL,                       -- size of the answer before compression
    sha256        text        NOT NULL,                       -- of the answer as received
    body_gz       bytea       NOT NULL,
    rows          integer,
    first_period  text,
    last_period   text,
    via           text        NOT NULL DEFAULT 'capture',     -- capture | recheck | tee:<job>
    UNIQUE (req_key, sha256)
);
CREATE INDEX IF NOT EXISTS finedge_raw_req ON finedge_raw (req_key, fetched_at DESC);
ALTER TABLE finedge_raw ALTER COLUMN body_gz SET STORAGE EXTERNAL;   -- already gzip-compressed: Postgres does not try to compress it again

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON finedge_plan TO finlit_api;
    END IF;
END $$;
