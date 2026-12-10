-- Global Desk Part 13a (docs/WORLD.md, task #589, 7 Dec 2026): the company exposure data layer, decisions D61-D64.
--
-- What a listed company discloses about where its revenue, inputs, customers, debt and plants are (revenue by region, export share, customer
-- concentration, imported inputs, FX hedging, US FDA sites, foreign-currency debt, how its prices are set), each figure with the report it came from,
-- the page and the quoted text. A figure is a company fact only once its quoted text is found on that page of the report FinLit stores
-- (document_pages) and an administrator has accepted it in Console > Company exposure. Until then it is pending and never shown as a fact.
--
-- The Stress Lab's industry table (finlit_technicals/data/industry_exposure.json) is seeded here as industry defaults: basis 'industry default',
-- status 'default', no company, no document. They are the FinLit team's judgement for a kind of business, always labelled as such, never a company
-- fact. finlit/world/exposure.py sync_seed writes them on every start from the file.

CREATE TABLE IF NOT EXISTS company_exposure (
    id              bigserial   PRIMARY KEY,
    symbol          text        CHECK (symbol ~ '^[A-Z0-9&][A-Z0-9&_.-]{0,29}$'),           -- NULL for an industry default
    level           text        NOT NULL DEFAULT 'company' CHECK (level IN ('company', 'basic_industry', 'industry', 'sector', 'all')),
    level_name      text        NOT NULL DEFAULT '',                                         -- the NSE name of a default's level; '' for a company row
    fy              integer     CHECK (fy BETWEEN 2000 AND 2100),                            -- the financial year ending in March of this year (2026 = FY26)
    type            text        NOT NULL CHECK (type IN ('revenue_geo', 'export_share', 'customer_concentration', 'input_import_share', 'fx_hedge',
                                                         'usfda_sites', 'debt_fx', 'pricing_regime')),
    metric          text        NOT NULL CHECK (metric ~ '^[a-z0-9][a-z0-9_]{0,47}$'),
    value           numeric,
    value_text      text        CHECK (value_text IS NULL OR length(value_text) <= 200),
    unit            text        NOT NULL CHECK (unit IN ('pct', 'inr_cr', 'usd_mn', 'count', 'text')),
    basis           text        NOT NULL CHECK (basis IN ('disclosed', 'industry default')),
    source_doc_url  text        CHECK (source_doc_url IS NULL OR source_doc_url LIKE 'https://%'),
    source_title    text,
    page            integer     CHECK (page >= 1),                                           -- the page of the stored document (1 = its first page)
    cited_text      text        CHECK (cited_text IS NULL OR length(cited_text) <= 2000),
    quote_check     text        NOT NULL DEFAULT 'not_checked'
                                CHECK (quote_check IN ('found', 'not_found', 'no_document', 'no_page', 'no_quote', 'not_checked')),
    note            text        NOT NULL DEFAULT '',                                         -- the reviewer's working (e.g. 3,457 / 31,580) or a default's note
    extracted_by    text        NOT NULL,
    extracted_at    timestamptz NOT NULL DEFAULT now(),
    verified_by     text,
    verified_at     timestamptz,
    confidence      numeric     CHECK (confidence IS NULL OR confidence BETWEEN 0 AND 1),
    status          text        NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'verified', 'rejected', 'superseded', 'default')),
    reason          text        NOT NULL DEFAULT '',                                         -- why it was rejected, corrected or replaced
    version         integer     NOT NULL DEFAULT 1,
    updated_by      text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK (value IS NOT NULL OR value_text IS NOT NULL),
    CHECK ((unit = 'text') = (value_text IS NOT NULL AND value IS NULL)),
    -- an industry default is never a company's: no company, no document, its own status
    CHECK ((basis = 'industry default') = (status = 'default')),
    CHECK (basis <> 'industry default' OR (symbol IS NULL AND level <> 'company' AND source_doc_url IS NULL AND cited_text IS NULL)),
    CHECK (basis <> 'disclosed' OR (symbol IS NOT NULL AND level = 'company' AND level_name = '' AND fy IS NOT NULL)),
    -- a fact: its quoted text was found on the stored page and a named administrator accepted it
    CHECK (status <> 'verified' OR (source_doc_url IS NOT NULL AND page IS NOT NULL AND coalesce(cited_text, '') <> '' AND quote_check = 'found'
                                    AND verified_by IS NOT NULL AND verified_at IS NOT NULL)),
    CHECK (status NOT IN ('rejected', 'superseded') OR reason <> '')
);
-- one fact per company, year, type and metric; one default per level, type and metric
CREATE UNIQUE INDEX IF NOT EXISTS company_exposure_fact ON company_exposure (symbol, fy, type, metric) WHERE status = 'verified';
CREATE UNIQUE INDEX IF NOT EXISTS company_exposure_default ON company_exposure (level, level_name, type, metric) WHERE status = 'default';
CREATE INDEX IF NOT EXISTS company_exposure_queue ON company_exposure (extracted_at) WHERE status = 'pending';
CREATE INDEX IF NOT EXISTS company_exposure_symbol ON company_exposure (symbol, status, fy DESC) WHERE symbol IS NOT NULL;

-- Every change to every row, as it was: who, when, what it was and what it became (the seed, a reviewer, the extraction of 13b). Never changed or
-- deleted.
CREATE TABLE IF NOT EXISTS company_exposure_changes (
    id           bigserial   PRIMARY KEY,
    exposure_id  bigint      NOT NULL,
    action       text        NOT NULL CHECK (action IN ('seed', 'seed_update', 'seed_remove', 'propose', 'accept', 'correct', 'reject', 'supersede')),
    old          jsonb,
    new          jsonb,
    reason       text        NOT NULL DEFAULT '',
    actor        text        NOT NULL,
    at           timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_exposure_changes_row ON company_exposure_changes (exposure_id, id DESC);

CREATE OR REPLACE FUNCTION company_exposure_changes_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'company_exposure_changes rows are never changed or deleted';
END $$;
DROP TRIGGER IF EXISTS company_exposure_changes_immutable ON company_exposure_changes;
CREATE TRIGGER company_exposure_changes_immutable BEFORE UPDATE OR DELETE ON company_exposure_changes
    FOR EACH ROW EXECUTE FUNCTION company_exposure_changes_immutable();

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON company_exposure TO finlit_api;
        GRANT SELECT, INSERT ON company_exposure_changes TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE company_exposure_id_seq, company_exposure_changes_id_seq TO finlit_api;
    END IF;
END $$;
