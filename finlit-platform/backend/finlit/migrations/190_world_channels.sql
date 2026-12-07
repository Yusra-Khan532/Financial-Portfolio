-- Global Desk Part 9 (docs/WORLD.md, task #580, 7 Dec 2026): the driver library and the channel rule base.
--
-- For each world driver of Part 2 (world_drivers): the channels through which it reaches Indian sectors and companies, the direction it tends to
-- push each one and why, in one plain line. The FinLit team's first version is the seed in finlit/world/channel_data.py, written on every start by
-- finlit/world/channels.py sync_seed; editors add and change rules in Console > Driver rules (administrators, sign-in code; every change is a new
-- immutable version and an audit event). A seeded rule an editor changed is never rewritten by the seed again. Nothing here is written by a model.

-- The channels (input cost, import bill, export earnings, borrowing cost, investor flows ...), each under one of six mechanisms.
CREATE TABLE IF NOT EXISTS world_channels (
    code        text        PRIMARY KEY CHECK (code ~ '^[a-z0-9][a-z0-9-]*$'),
    name        text        NOT NULL,
    mechanism   text        NOT NULL CHECK (mechanism IN ('input_cost', 'realisation', 'export_demand', 'domestic_demand', 'flows_rates', 'regulation')),
    line        text        NOT NULL,
    sort        integer     NOT NULL DEFAULT 100,
    status      text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'retired')),
    updated_at  timestamptz NOT NULL DEFAULT now()
);

-- One library card per driver: the move every rule reads from ("When crude oil prices rise, ..."), the world_quotes_daily series that shows it (the
-- tracker row of the same key), a caveat for all its rules, its dated sources, and who last reviewed it and when.
CREATE TABLE IF NOT EXISTS driver_library (
    driver       text        PRIMARY KEY CHECK (driver ~ '^[a-z0-9][a-z0-9-]*$'),
    move         text        NOT NULL,
    series       text,
    note         text        NOT NULL DEFAULT '',
    sources      jsonb       NOT NULL DEFAULT '[]'::jsonb,
    version      integer     NOT NULL DEFAULT 1,
    origin       text        NOT NULL DEFAULT 'seed' CHECK (origin IN ('seed', 'editor')),
    edited       boolean     NOT NULL DEFAULT false,
    reviewed_by  text        NOT NULL DEFAULT 'FinLit team',
    reviewed_at  timestamptz NOT NULL DEFAULT now(),
    updated_by   text,
    updated_at   timestamptz NOT NULL DEFAULT now()
);

-- Driver -> channel -> NSE sector, industry or basic industry (level + NSE code from backend/finlit/data/nse_classification.json, the lists
-- company_classification and Sector Pulse use). effect: what the channel does to the business (tailwind, headwind, mixed); tends: the words after
-- "tend to"; why: the plain one-line reason. status draft = saved with open problems, not shown; retired = kept, not shown.
CREATE TABLE IF NOT EXISTS driver_sector_rules (
    id          bigserial   PRIMARY KEY,
    seed_key    text        UNIQUE,
    driver      text        NOT NULL,
    channel     text        NOT NULL REFERENCES world_channels(code),
    level       text        NOT NULL CHECK (level IN ('sector', 'industry', 'basic_industry')),
    nse_code    text        NOT NULL CHECK (nse_code ~ '^IN[0-9]{4,9}$'),
    effect      text        NOT NULL CHECK (effect IN ('tailwind', 'headwind', 'mixed')),
    tends       text        NOT NULL,
    why         text        NOT NULL,
    strength    text        NOT NULL DEFAULT 'moderate' CHECK (strength IN ('strong', 'moderate', 'weak')),
    caveat      text        NOT NULL DEFAULT '',
    sources     jsonb       NOT NULL DEFAULT '[]'::jsonb,
    status      text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'draft', 'retired')),
    version     integer     NOT NULL DEFAULT 1,
    origin      text        NOT NULL DEFAULT 'seed' CHECK (origin IN ('seed', 'editor')),
    edited      boolean     NOT NULL DEFAULT false,
    created_by  text,
    updated_by  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (driver, channel, level, nse_code)
);
CREATE INDEX IF NOT EXISTS driver_sector_rules_driver ON driver_sector_rules (driver, status);
CREATE INDEX IF NOT EXISTS driver_sector_rules_target ON driver_sector_rules (level, nse_code) WHERE status = 'active';

-- Company notes: a listed company whose business differs from its industry's usual one (an exporter, an importer, an overseas unit, a business
-- model), each with its own dated source. Shown under its driver beside the rule of its industry.
CREATE TABLE IF NOT EXISTS driver_company_rules (
    id          bigserial   PRIMARY KEY,
    seed_key    text        UNIQUE,
    driver      text        NOT NULL,
    channel     text        NOT NULL REFERENCES world_channels(code),
    symbol      text        NOT NULL CHECK (symbol ~ '^[A-Z0-9&][A-Z0-9&_.-]{0,29}$'),
    effect      text        NOT NULL CHECK (effect IN ('tailwind', 'headwind', 'mixed')),
    tends       text        NOT NULL,
    why         text        NOT NULL,
    basis       text        NOT NULL CHECK (basis IN ('exporter', 'importer', 'overseas', 'business')),
    strength    text        NOT NULL DEFAULT 'moderate' CHECK (strength IN ('strong', 'moderate', 'weak')),
    caveat      text        NOT NULL DEFAULT '',
    sources     jsonb       NOT NULL DEFAULT '[]'::jsonb,
    status      text        NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'draft', 'retired')),
    version     integer     NOT NULL DEFAULT 1,
    origin      text        NOT NULL DEFAULT 'seed' CHECK (origin IN ('seed', 'editor')),
    edited      boolean     NOT NULL DEFAULT false,
    created_by  text,
    updated_by  text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now(),
    UNIQUE (driver, channel, symbol)
);
CREATE INDEX IF NOT EXISTS driver_company_rules_driver ON driver_company_rules (driver, status);

-- Every version of every rule and library card, as it was saved (modelled on macro_audit_log): never changed or deleted.
CREATE TABLE IF NOT EXISTS driver_rule_versions (
    id          bigserial   PRIMARY KEY,
    kind        text        NOT NULL CHECK (kind IN ('sector', 'company', 'driver')),
    ref         text        NOT NULL,
    version     integer     NOT NULL,
    action      text        NOT NULL,
    snapshot    jsonb       NOT NULL,
    reason      text        NOT NULL DEFAULT '',
    actor       text        NOT NULL,
    at          timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS driver_rule_versions_ref ON driver_rule_versions (kind, ref, version DESC);

CREATE OR REPLACE FUNCTION driver_rule_versions_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'driver_rule_versions rows are never changed or deleted';
END $$;
DROP TRIGGER IF EXISTS driver_rule_versions_immutable ON driver_rule_versions;
CREATE TRIGGER driver_rule_versions_immutable BEFORE UPDATE OR DELETE ON driver_rule_versions FOR EACH ROW EXECUTE FUNCTION driver_rule_versions_immutable();

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON world_channels, driver_library, driver_sector_rules, driver_company_rules TO finlit_api;
        GRANT SELECT, INSERT ON driver_rule_versions TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE driver_sector_rules_id_seq, driver_company_rules_id_seq, driver_rule_versions_id_seq TO finlit_api;
    END IF;
END $$;
