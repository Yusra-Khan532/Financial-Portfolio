-- Task #927: the offer documents of an IPO, as links (finlit/ipodocs/). Only the link and what was read about it are kept, never the PDF.
--   ipo_id      the IPO record (ipo_gmp.ig_id, the number in /ipo/<id>)
--   doc_type    DRHP, UDRHP, RHP, DRAFT PROSPECTUS or PROSPECTUS, as the document's own first page says once it has been read
--   found_url   the link as the source gives it (SEBI gives a page that wraps the PDF); source_url the PDF itself, the address the reader streams
--   filing_date the date the document carries on its first page
--   status      new (not checked yet), ok, broken, blocked (the site refuses our server), not_public (a confidential filing: no link), review (not
--               certain it is this company's document: an administrator decides), rejected (an administrator said it is not)
--   first_parts the parts of the file (ipodocs/remote.PART bytes each) that hold its index and first page, so the reader can ask for them at once
CREATE TABLE IF NOT EXISTS ipo_docs (
    id           bigserial PRIMARY KEY,
    ipo_id       integer NOT NULL,
    doc_type     text NOT NULL CHECK (doc_type IN ('DRHP', 'UDRHP', 'RHP', 'DRAFT PROSPECTUS', 'PROSPECTUS')),
    found_url    text NOT NULL DEFAULT '',
    source_url   text,
    source_name  text NOT NULL DEFAULT '',
    found_by     text NOT NULL,
    filing_date  date,
    status       text NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'ok', 'broken', 'blocked', 'not_public', 'review', 'rejected')),
    reason       text,
    bytes        bigint,
    ranges       boolean,
    pages        integer,
    first_parts  integer[],
    accepted     boolean NOT NULL DEFAULT false,
    fails        integer NOT NULL DEFAULT 0,
    last_checked timestamptz,
    next_check   timestamptz NOT NULL DEFAULT now(),
    created_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (ipo_id, found_url)
);
CREATE INDEX IF NOT EXISTS ipo_docs_due_idx ON ipo_docs (next_check);
-- What SEBI's three public-issue lists named (draft offer documents, red herring documents, final offer documents), so a company whose IPO record
-- comes months after its DRHP still finds it.
CREATE TABLE IF NOT EXISTS ipo_doc_filings (
    url        text PRIMARY KEY,
    company    text NOT NULL,
    name_key   text NOT NULL,
    doc_type   text NOT NULL,
    filed_on   date,
    seen_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ipo_doc_filings_key_idx ON ipo_doc_filings (name_key);
-- When a company's and its lead managers' own websites were last looked through for an issue that has no readable document.
CREATE TABLE IF NOT EXISTS ipo_doc_hunts (
    ipo_id   integer PRIMARY KEY,
    asked_at timestamptz NOT NULL DEFAULT now(),
    found    integer NOT NULL DEFAULT 0,
    note     text
);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON ipo_docs, ipo_doc_filings, ipo_doc_hunts TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE ipo_docs_id_seq TO finlit_api;
    END IF;
END
$$;
