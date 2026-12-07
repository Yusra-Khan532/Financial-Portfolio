-- Global Desk Part 24 (docs/WORLD.md, 7 Dec 2026): offload compute. Heavy batch work runs on free machines (GitHub Actions first; Kaggle and an
-- optional Oracle helper on the same contract) and its results come back through one guarded upload route (finlit/world/offload/).
--
-- offload_runs: the run ledger. One row per run, whoever ran it: dispatched by the server's offload-dispatch job, started by a runner on its own
-- (the backup schedule, a Kaggle notebook), or the server's own reduced fallback (runner 'server'). It feeds /api/jobs/status, the freshness
-- report and Console > Data health. Results are written once per run id: a second post of the same run id changes nothing.
CREATE TABLE IF NOT EXISTS offload_runs (
    run_id        text        PRIMARY KEY CHECK (run_id ~ '^[a-z0-9][a-z0-9-]{5,63}$'),
    task          text        NOT NULL,
    runner        text        NOT NULL,                 -- github | kaggle | oracle | manual | server
    scope         text        NOT NULL DEFAULT 'full',  -- full | reduced (the on-box fallback)
    status        text        NOT NULL,                 -- dispatched | running | ok | failed | rejected | expired | not-sent | skipped
    created_at    timestamptz NOT NULL DEFAULT now(),
    dispatched_at timestamptz,
    deadline_at   timestamptz,
    exported_at   timestamptz,
    inputs_n      integer,                              -- what the export held (companies), for the partial-run check
    finished_at   timestamptz,
    rows          integer,
    compute_s     double precision,
    error         text        NOT NULL DEFAULT '',
    note          text        NOT NULL DEFAULT ''
);
CREATE INDEX IF NOT EXISTS offload_runs_task_created ON offload_runs (task, created_at DESC);

-- The first offloaded task's results (decision D20): world betas of Indian companies. One row per company, world factor and window; a full run
-- replaces the table in one transaction, the on-box fallback (top 100 by market value) replaces only its own companies' rows.
CREATE TABLE IF NOT EXISTS world_betas (
    symbol      text             NOT NULL,
    factor      text             NOT NULL,
    win         smallint         NOT NULL,
    beta        double precision NOT NULL,
    corr        double precision NOT NULL CHECK (corr BETWEEN -1 AND 1),
    n           smallint         NOT NULL,
    as_of       date             NOT NULL,
    run_id      text             NOT NULL,
    scope       text             NOT NULL,
    computed_at timestamptz      NOT NULL DEFAULT now(),
    PRIMARY KEY (symbol, factor, win)
);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON offload_runs TO finlit_api;
        GRANT SELECT, INSERT, UPDATE, DELETE ON world_betas TO finlit_api;
    END IF;
END $$;
