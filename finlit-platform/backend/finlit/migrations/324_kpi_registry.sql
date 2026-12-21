-- Task #887 (docs/finlit-ai/UPGRADE-PLAN.md L1a, the Industry KPI registry; Banks first, it takes over task #870).
-- Values read by rules (no model) from the tables every company of an industry must print in a filing, kept apart from company_kpis
-- (task #763) so the model's job, which replaces a document's rows when it reads it, never removes them. First reader: the analytical ratios
-- of a bank's quarterly results filing (SEBI's format for banks: capital adequacy ratio, CET1 ratio, % gross and net NPA, return on assets),
-- each value with its document, page, the line it was copied from and the column's date. The registry itself (which KPIs an industry is judged
-- by, where each is filed, the reason shown when a company does not file it) is code: finlit/kpireg/registry.py.
CREATE TABLE IF NOT EXISTS kpi_rule_values (
    id          bigserial   PRIMARY KEY,
    symbol      text        NOT NULL,
    kpi         text        NOT NULL,                   -- the registry's KPI id (car, cet1, gnpa, nnpa, roa, ...: the measure keys of company_kpis)
    period      text        NOT NULL,                   -- Q2 FY27
    period_end  date        NOT NULL,
    value       double precision NOT NULL,              -- as printed, in the KPI's unit
    unit        text        NOT NULL,
    basis       text,                                   -- standalone | consolidated; annualised | not annualised (RoA)
    link        text        NOT NULL,                   -- document_pages.link
    kind        text        NOT NULL,                   -- Results filing
    filed       date,
    page        integer     NOT NULL,
    quote       text        NOT NULL,                   -- the line the value was copied from, as printed
    reader      text        NOT NULL,                   -- bank-results-1
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kpi_rule_values_symbol ON kpi_rule_values (symbol, kpi, period_end DESC);
CREATE INDEX IF NOT EXISTS kpi_rule_values_link ON kpi_rule_values (link);

-- one row a document read by a rule reader: what came of it (ok | none | failed) and why values were dropped
CREATE TABLE IF NOT EXISTS kpi_rule_reads (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    reader      text        NOT NULL,
    status      text        NOT NULL,
    checks      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS kpi_rule_reads_made ON kpi_rule_reads (made_at);
