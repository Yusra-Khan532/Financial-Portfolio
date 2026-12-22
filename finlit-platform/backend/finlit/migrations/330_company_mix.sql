-- Task #889 (docs/finlit-ai/UPGRADE-PLAN.md section 3 point 5): a company's revenue mix by segment and by geography, read by rules (no model)
-- from the segment revenue table its own quarterly results filing prints (SEBI Reg 33, Ind AS 108). One row a segment, a period and a document,
-- with the page, the line it was copied from and the column's date. Kept apart from kpi_rule_values (one KPI a row) and from kpi_rule_reads
-- (keyed by the document: a bank's results filing is read by the bank reader and by this one). Reader: finlit/kpireg/segments.py.
CREATE TABLE IF NOT EXISTS company_segment_values (
    id          bigserial   PRIMARY KEY,
    symbol      text        NOT NULL,
    kind        text        NOT NULL,                   -- business | geography (most segment names are places)
    segment     text        NOT NULL,                   -- the segment's name as printed ("Banking, Financial Services and Insurance")
    period      text        NOT NULL,                   -- Q2 FY27 | FY26
    period_end  date        NOT NULL,
    annual      boolean     NOT NULL DEFAULT false,     -- a full year's column
    revenue     double precision NOT NULL,              -- as printed, in the page's unit
    unit        text,                                   -- crore | lakh | million | thousand | billion; NULL when the page names none (or two)
    revenue_cr  double precision,                       -- in Rs crore when the unit is clear
    share       double precision NOT NULL,              -- % of the sum of the segments that period
    basis       text        NOT NULL,                   -- consolidated | standalone
    total_basis text        NOT NULL,                   -- how the segments were checked (the printed total, revenue from operations, or neither)
    link        text        NOT NULL,                   -- document_pages.link
    kind_doc    text        NOT NULL,                   -- Results filing
    filed       date,
    page        integer     NOT NULL,
    quote       text        NOT NULL,                   -- the line the figure was copied from, as printed
    reader      text        NOT NULL,                   -- segments-results-1
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_segment_values_symbol ON company_segment_values (symbol, kind, period_end DESC);
CREATE INDEX IF NOT EXISTS company_segment_values_link ON company_segment_values (link);

-- one row a document read by the segment reader: what came of it (ok | none | failed) and why blocks were not read
CREATE TABLE IF NOT EXISTS company_segment_reads (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    reader      text        NOT NULL,
    status      text        NOT NULL,
    checks      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS company_segment_reads_made ON company_segment_reads (made_at);
