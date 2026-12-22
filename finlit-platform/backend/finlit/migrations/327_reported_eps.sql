-- Task #896 (seen 20 Dec 2026, M5 Q5): FinLit's FY21 EPS for Reliance was Rs 36.33, the data provider's figure restated onto a later share count,
-- while the company's own annual report printed Rs 76.4 (Rs 38.20 after the 1:1 bonus of Oct 2024); a growth rate from the provider's figure read
-- 10.4% where the company's own figures give 9.3%. The EPS each company REPORTED in its own results filing or annual report is kept here, beside the
-- provider's figure (which stays as it is in the stored financials), each with its document, page and basis (docs/finlit-ai/REPORTED-EPS.md).
--
-- reported_eps: one row per value read by rules (finlit/repeps/reader.py, no model) from a document FinLit already keeps (document_pages), and kept
-- only when it checks out against the same page (profit / the weighted shares stated, or profit / EPS against share capital / face value, or the
-- same share count across the table's columns; `checked` says which, with the figures). A row is never updated in place: reading the same document
-- again with a new reader version that gives another value adds a row and the old row gets superseded_at (both kept); a trigger refuses any other
-- change.
--   fiscal_year   FY21 (the Indian financial year the period ends in); period_kind year | quarter; period FY21 or Q4 FY21; period_end its last day
--   basis         consolidated | standalone, from the page's head
--   eps_basic     rupees per share, as printed; eps_diluted as printed (NULL when not printed, or dropped because it was above basic)
--   source_link   document_pages.link; source_kind Results filing | Annual report; filed the document's date; page its page (1-based)
--   quote         the EPS line(s) as printed; role current (the filing's own period) | comparative (an earlier period printed beside it)
CREATE TABLE IF NOT EXISTS reported_eps (
    id             bigserial   PRIMARY KEY,
    symbol         text        NOT NULL,
    fiscal_year    text        NOT NULL CHECK (fiscal_year ~ '^FY[0-9]{2}$'),
    period_kind    text        NOT NULL CHECK (period_kind IN ('year', 'quarter')),
    period         text        NOT NULL,
    period_end     date        NOT NULL,
    basis          text        NOT NULL CHECK (basis IN ('consolidated', 'standalone')),
    eps_basic      numeric     NOT NULL,
    eps_diluted    numeric,
    source_link    text        NOT NULL,
    source_kind    text        NOT NULL,
    title          text,
    filed          date,
    page           integer     NOT NULL CHECK (page >= 1),
    quote          text        NOT NULL,
    role           text        NOT NULL CHECK (role IN ('current', 'comparative')),
    checked        text        NOT NULL CHECK (length(checked) > 0),
    reader         text        NOT NULL,
    read_at        timestamptz NOT NULL DEFAULT now(),
    superseded_at  timestamptz
);
CREATE UNIQUE INDEX IF NOT EXISTS reported_eps_current ON reported_eps (symbol, period_kind, period_end, basis, source_link) WHERE superseded_at IS NULL;
CREATE INDEX IF NOT EXISTS reported_eps_symbol ON reported_eps (symbol, period_end DESC) WHERE superseded_at IS NULL;

-- A row changes once at most: superseded_at from NULL to a time, every other column the same. Anything else is refused.
CREATE OR REPLACE FUNCTION reported_eps_guard() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.superseded_at IS NULL AND NEW.superseded_at IS NOT NULL
       AND (NEW.id, NEW.symbol, NEW.fiscal_year, NEW.period_kind, NEW.period, NEW.period_end, NEW.basis, NEW.eps_basic, NEW.eps_diluted,
            NEW.source_link, NEW.source_kind, NEW.title, NEW.filed, NEW.page, NEW.quote, NEW.role, NEW.checked, NEW.reader, NEW.read_at)
           IS NOT DISTINCT FROM
           (OLD.id, OLD.symbol, OLD.fiscal_year, OLD.period_kind, OLD.period, OLD.period_end, OLD.basis, OLD.eps_basic, OLD.eps_diluted,
            OLD.source_link, OLD.source_kind, OLD.title, OLD.filed, OLD.page, OLD.quote, OLD.role, OLD.checked, OLD.reader, OLD.read_at) THEN
        RETURN NEW;
    END IF;
    RAISE EXCEPTION 'reported_eps rows are never updated in place: a new reading adds a row and supersedes the old one';
END $$;
DROP TRIGGER IF EXISTS reported_eps_no_update ON reported_eps;
CREATE TRIGGER reported_eps_no_update BEFORE UPDATE ON reported_eps FOR EACH ROW EXECUTE FUNCTION reported_eps_guard();

-- reported_eps_reads: one row a document read by the reader: what came of it (ok: values kept | none: nothing kept | failed) and, for each value
-- not kept, the reason ("not read"), counted. Rewritten when the document is read again by a new reader version.
CREATE TABLE IF NOT EXISTS reported_eps_reads (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    kind        text        NOT NULL,
    reader      text        NOT NULL,
    status      text        NOT NULL CHECK (status IN ('ok', 'none', 'failed')),
    kept        integer     NOT NULL DEFAULT 0,
    not_read    jsonb       NOT NULL DEFAULT '{}'::jsonb,
    read_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS reported_eps_reads_symbol ON reported_eps_reads (symbol);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE ON reported_eps, reported_eps_reads TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE reported_eps_id_seq TO finlit_api;
    END IF;
END
$$;
