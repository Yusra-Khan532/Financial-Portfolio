-- Task #923 (RESULTS-READER, 22 Dec 2026): FinEdge access ends 26 Dec 2026 and the data platform then serves a stored copy of its statements,
-- so every company's quarterly profit and loss would stop at the last quarter FinEdge sent. FinLit reads the quarters itself from the results
-- filings it already keeps (document_pages), by rules (finlit/resultsread/pl.py, no model): every figure kept is tied to the filing's own totals
-- (income, expenses, profit before tax, tax, profit after tax, owners and minorities, EPS); anything else is dropped with its reason, never guessed
-- (docs/finlit-ai/RESULTS-READER.md).
--
-- filing_statement_rows: one row per company, basis, statement and period read from a filing, in FinEdge's field names (rupees; EPS in rupees per
-- share), so the site's own normalisation and guards read it unchanged. source is 'filing'.
--   statement   pl_quarterly (the quarters, step 4) | bs, cf (the balance sheet and cash flow of the half year and the year, step 5: read by
--               resultsread/bs.py and cf.py, merged into the yearly tables by resultsread/statements.py)
--   role        current (the filing's own period, its first column) | comparative (an earlier period printed beside it) | restated (a
--               comparative the filing's notes say was restated: kept, never merged as the year's figures as first reported)
--   overrides   the fields of a period the stored provider copy already holds that the filing's own column ties and gives differently (each also
--               in filing_statement_changes); empty for a period the copy lacks, which the row fills whole
-- A row is never updated in place: a new reading that gives other figures adds a row and the old one gets superseded_at (both kept).
CREATE TABLE IF NOT EXISTS filing_statement_rows (
    id             bigserial   PRIMARY KEY,
    symbol         text        NOT NULL,
    basis          text        NOT NULL CHECK (basis IN ('consolidated', 'standalone')),
    statement      text        NOT NULL DEFAULT 'pl_quarterly' CHECK (statement IN ('pl_quarterly', 'bs', 'cf')),
    period_end     date        NOT NULL,
    row            jsonb       NOT NULL,
    overrides      text[]      NOT NULL DEFAULT '{}',
    source         text        NOT NULL DEFAULT 'filing' CHECK (source = 'filing'),
    role           text        NOT NULL CHECK (role IN ('current', 'comparative', 'restated')),
    source_link    text        NOT NULL,
    filed          date,
    page           integer     CHECK (page IS NULL OR page >= 1),
    reader         text        NOT NULL,
    read_at        timestamptz NOT NULL DEFAULT now(),
    superseded_at  timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS filing_statement_rows_current
    ON filing_statement_rows (symbol, basis, statement, period_end) WHERE superseded_at IS NULL;
CREATE INDEX IF NOT EXISTS filing_statement_rows_link ON filing_statement_rows (source_link);

CREATE OR REPLACE FUNCTION filing_statement_rows_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.superseded_at IS NULL AND NEW.superseded_at IS NOT NULL
       AND (NEW.id, NEW.symbol, NEW.basis, NEW.statement, NEW.period_end, NEW.row, NEW.overrides, NEW.source, NEW.role, NEW.source_link, NEW.filed,
            NEW.page, NEW.reader, NEW.read_at)
           IS NOT DISTINCT FROM
           (OLD.id, OLD.symbol, OLD.basis, OLD.statement, OLD.period_end, OLD.row, OLD.overrides, OLD.source, OLD.role, OLD.source_link, OLD.filed,
            OLD.page, OLD.reader, OLD.read_at) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'filing_statement_rows are never updated in place: a new reading adds a row and supersedes the old one';
END $$;
DROP TRIGGER IF EXISTS filing_statement_rows_no_update ON filing_statement_rows;
CREATE TRIGGER filing_statement_rows_no_update BEFORE UPDATE ON filing_statement_rows FOR EACH ROW EXECUTE FUNCTION filing_statement_rows_guard();

-- filing_statement_reads: one row per document read: what came of it (ok: rows kept | none: nothing kept | failed), the counts of figures kept
-- and dropped, and each dropped figure's reason, counted. Rewritten when the document is read again by a new reader version.
CREATE TABLE IF NOT EXISTS filing_statement_reads (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    reader      text        NOT NULL,
    status      text        NOT NULL CHECK (status IN ('ok', 'none', 'failed')),
    kept        integer     NOT NULL DEFAULT 0,
    dropped     integer     NOT NULL DEFAULT 0,
    not_read    jsonb       NOT NULL DEFAULT '{}'::jsonb,
    read_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS filing_statement_reads_symbol ON filing_statement_reads (symbol);

-- filing_statement_changes: every field of a period the stored provider copy holds that a filing gives differently (the filing's own column, all
-- its ties holding), with both figures in crore (EPS in rupees), the document and the reader. Append only.
CREATE TABLE IF NOT EXISTS filing_statement_changes (
    id           bigserial   PRIMARY KEY,
    symbol       text        NOT NULL,
    basis        text        NOT NULL,
    statement    text        NOT NULL,
    period_end   date        NOT NULL,
    field        text        NOT NULL,
    stored       numeric,
    filing       numeric     NOT NULL,
    source_link  text        NOT NULL,
    reader       text        NOT NULL,
    changed_at   timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX IF NOT EXISTS filing_statement_changes_once
    ON filing_statement_changes (symbol, basis, statement, period_end, field, filing, source_link);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON filing_statement_rows, filing_statement_reads TO finlit_api;
        GRANT SELECT, INSERT ON filing_statement_changes TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE filing_statement_rows_id_seq, filing_statement_changes_id_seq TO finlit_api;
    END IF;
END
$$;
