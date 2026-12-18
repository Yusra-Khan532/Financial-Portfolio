-- Task #763 (FinLit AI plan, step A2): industry KPIs from filings, one table by company, period and measure (finlit/ask/kpis.py).
-- source 'filing': read from a kept document (document_pages) and checked on its page (link, page and quote kept);
-- source 'statements': cash flow from operations, capex and net debt of every company from its stored yearly statements (no document).
CREATE TABLE IF NOT EXISTS company_kpis (
    id          bigserial   PRIMARY KEY,
    symbol      text        NOT NULL,
    industry    text,                                   -- banks | cement | it | pharma | autos (NULL: a company outside the five)
    measure     text        NOT NULL,
    period      text        NOT NULL,                   -- Q2 FY27 | H1 FY27 | 9M FY27 | FY26 | Oct 2026
    period_end  date        NOT NULL,
    value       double precision NOT NULL,              -- as printed
    unit        text        NOT NULL DEFAULT '',        -- as printed
    value_std   double precision NOT NULL,              -- in the measure's standard unit
    unit_std    text        NOT NULL,                   -- cr | % | mt | mtpa | rs_t | usd_mn | count | units | rs
    source      text        NOT NULL CHECK (source IN ('filing', 'statements')),
    link        text,                                   -- the document (document_pages.link) for a filing value
    kind        text,
    filed       date,
    page        integer,
    quote       text,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_kpis_symbol ON company_kpis (symbol, measure, period_end DESC);
CREATE INDEX IF NOT EXISTS company_kpis_industry ON company_kpis (industry, measure, period_end DESC) WHERE industry IS NOT NULL;
CREATE INDEX IF NOT EXISTS company_kpis_link ON company_kpis (link) WHERE link IS NOT NULL;
CREATE INDEX IF NOT EXISTS company_kpis_source ON company_kpis (source, made_at);

-- one row a document read for its KPIs: what came of it, why values were dropped, and what it cost
CREATE TABLE IF NOT EXISTS doc_kpi_reads (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    status      text        NOT NULL,                   -- ok | none | empty | failed
    checks      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    model       text,
    prompt      text,
    cost_micro  bigint      NOT NULL DEFAULT 0,
    tries       integer     NOT NULL DEFAULT 1,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS doc_kpi_reads_made ON doc_kpi_reads (made_at);
