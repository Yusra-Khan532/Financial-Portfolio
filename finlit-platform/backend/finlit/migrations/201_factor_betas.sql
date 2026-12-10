-- Global Desk Part 14a (docs/WORLD.md D65-D68, task #590, 7 Dec 2026): factor statistics. How the 35 FinLit sectors and the 500 largest companies
-- moved with world series (Brent, gold, US yields, the dollar, the rupee, world indices, FinLit's own gauges) over the last 250 and 750 Indian
-- sessions: beta, its Newey-West standard error, t, R², sign stability across five sub-windows, N and the sample period of every figure.
--
-- Immutable snapshots: every run writes a new snapshot (its id is the as-of date and the SHA-256 of its inputs, so the same inputs always give the
-- same snapshot), rows are never updated (a trigger refuses it), and readers take the newest complete snapshot that holds the entity. Old snapshots
-- are removed whole, beyond the newest 15 (finlit/world/offload/tasks.py KEEP_SNAPSHOTS). Written by the impact-stats job's offloaded task
-- factor-betas (GitHub Actions, or the server's reduced fallback); read by GET /api/world/betas (finlit/world/betas_api.py).
CREATE TABLE IF NOT EXISTS factor_beta_snapshots (
    snapshot_id    text        PRIMARY KEY CHECK (snapshot_id ~ '^fb-[0-9]{8}-[0-9a-f]{12}$'),
    as_of          date        NOT NULL,
    method_version integer     NOT NULL CHECK (method_version > 0),
    scope          text        NOT NULL CHECK (scope IN ('full', 'reduced')),
    status         text        NOT NULL CHECK (status IN ('writing', 'complete')),
    run_id         text        NOT NULL,
    inputs_hash    text        NOT NULL CHECK (inputs_hash ~ '^[0-9a-f]{64}$'),
    sectors        integer     NOT NULL DEFAULT 0,
    stocks         integer     NOT NULL DEFAULT 0,
    rows           integer     NOT NULL DEFAULT 0,
    factors        jsonb       NOT NULL,             -- per factor: label, source, kind, session lag, publication lag, unit, observations used
    created_at     timestamptz NOT NULL DEFAULT now(),
    completed_at   timestamptz
);
CREATE INDEX IF NOT EXISTS factor_beta_snapshots_newest ON factor_beta_snapshots (as_of DESC, completed_at DESC) WHERE status = 'complete';

CREATE TABLE IF NOT EXISTS factor_betas (
    snapshot_id    text             NOT NULL REFERENCES factor_beta_snapshots (snapshot_id) ON DELETE CASCADE,
    entity_type    text             NOT NULL CHECK (entity_type IN ('sector', 'stock')),
    entity         text             NOT NULL,
    factor         text             NOT NULL CHECK (factor ~ '^[a-z0-9_]+$'),
    win            smallint         NOT NULL CHECK (win IN (250, 750)),
    status         text             NOT NULL CHECK (status IN ('ok', 'n_too_small')),
    beta           double precision,
    nw_se          double precision CHECK (nw_se IS NULL OR nw_se >= 0),
    t_stat         double precision,
    r2             double precision CHECK (r2 IS NULL OR r2 BETWEEN 0 AND 1),
    sign_stability double precision CHECK (sign_stability IS NULL OR sign_stability BETWEEN 0 AND 1),
    sub_windows    smallint,
    nw_lag         smallint,
    n              integer          NOT NULL CHECK (n >= 0),
    sample_start   date,
    sample_end     date,
    as_of          date             NOT NULL,
    PRIMARY KEY (snapshot_id, entity_type, entity, factor, win),
    CHECK ((status = 'ok') = (beta IS NOT NULL AND nw_se IS NOT NULL AND t_stat IS NOT NULL AND r2 IS NOT NULL)),
    CHECK (sample_start IS NULL OR sample_end IS NULL OR sample_start <= sample_end)
);
CREATE INDEX IF NOT EXISTS factor_betas_entity ON factor_betas (entity_type, entity, snapshot_id);

-- A snapshot's figures never change once written: a new run writes a new snapshot.
CREATE OR REPLACE FUNCTION factor_betas_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'factor_betas rows are immutable: a new run writes a new snapshot';
END $$;
DROP TRIGGER IF EXISTS factor_betas_no_update ON factor_betas;
CREATE TRIGGER factor_betas_no_update BEFORE UPDATE ON factor_betas FOR EACH ROW EXECUTE FUNCTION factor_betas_immutable();

-- A snapshot row changes once, from writing to complete (in the same transaction as its figures); nothing else about it ever changes.
CREATE OR REPLACE FUNCTION factor_beta_snapshots_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.status = 'writing' AND NEW.status = 'complete'
       AND (NEW.snapshot_id, NEW.as_of, NEW.method_version, NEW.scope, NEW.run_id, NEW.inputs_hash, NEW.factors, NEW.created_at)
           IS NOT DISTINCT FROM (OLD.snapshot_id, OLD.as_of, OLD.method_version, OLD.scope, OLD.run_id, OLD.inputs_hash, OLD.factors, OLD.created_at) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'a factor_beta_snapshots row is immutable once complete';
END $$;
DROP TRIGGER IF EXISTS factor_beta_snapshots_once ON factor_beta_snapshots;
CREATE TRIGGER factor_beta_snapshots_once BEFORE UPDATE ON factor_beta_snapshots FOR EACH ROW EXECUTE FUNCTION factor_beta_snapshots_guard();

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON factor_beta_snapshots, factor_betas TO finlit_api;
    END IF;
END $$;
