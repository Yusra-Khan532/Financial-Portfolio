-- Task #887 (A14): the generic operating-figures reader (kpireg/ops_results.py, reader ops-generic-1) keeps its own read log, keyed by the
-- document and the reader, so another reader of the same annual report (the BRSR reader, the registry's readers in kpi_rule_reads) never
-- re-reads it. Its values go to kpi_rule_values with its own reader id. New table; nothing removed or moved.
CREATE TABLE IF NOT EXISTS ops_reads (
    link        text        NOT NULL,                   -- document_pages.link
    reader      text        NOT NULL,                   -- ops-generic-1
    symbol      text        NOT NULL,
    status      text        NOT NULL,                   -- ok | none | failed
    checks      jsonb       NOT NULL DEFAULT '{}'::jsonb,   -- what was dropped and why, counted
    made_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (link, reader)
);
CREATE INDEX IF NOT EXISTS ops_reads_made ON ops_reads (made_at);
