-- Task #820 (FinLit AI plan A10): insider and SAST trades, by company.
-- First route (this migration's reader, finlit/insider/): the "Insider Trading / SAST" filings already in FinLit's filing feed (feed_items),
-- each PDF read by rules: SEBI's Form C (Prohibition of Insider Trading Regulations 2015, Regulation 7(2)) and the Regulation 29(1)/(2)
-- disclosure of the SAST Regulations 2011. A row is kept only when the form's own sum agrees (held before +/- traded = held after).
-- Second route (later, same table): the exchanges' own insider-trading and SAST lists (source 'exchange'), once the server's fetch is measured.
--
-- insider_trade: one row per trade as filed. Never a PAN, an address or a telephone number: only the person's name and category as the form
--   prints them (the exchanges publish both). value_rs is the value the filer wrote, never one FinLit works out from a price.
--   form       pit_form_c | sast_29_1 | sast_29_2
--   direction  acquired | disposed (from the holding before and after)
--   how        purchase | sale | gift | esop | allotment | conversion | pledge | pledge_release | invocation | transfer | other
--   checked    which sum of the form agreed: shares (before +/- traded = after), shares:total (row e of a SAST form), percent (the change's
--              percentage when its number could not be read)
--   doc_key    the filing's link (lower case, no query); row_no its place in the file, so a file read again replaces nothing twice
-- insider_read: one row per filing tried, so a file is not fetched every night: ok (rows kept), none (no row added up: the reason), not_form
--   (neither form), no_text (a scan), failed (not fetched: tried again after 3, 9 and 27 days, then never).
-- Size (estimate, not measured on the live feed): about 150 to 300 such filings a day, 1 to 3 rows each: some 100,000 rows a year, about
-- 40 MB with the indexes. Nothing is removed (docs/STORAGE.md).
CREATE TABLE IF NOT EXISTS insider_trade (
    id            bigserial   PRIMARY KEY,
    symbol        text        NOT NULL,
    company       text,
    source        text        NOT NULL DEFAULT 'filing_pdf' CHECK (source IN ('filing_pdf', 'exchange')),
    form          text        NOT NULL CHECK (form IN ('pit_form_c', 'sast_29_1', 'sast_29_2')),
    person        text,
    category      text,
    promoter      boolean,
    direction     text        NOT NULL CHECK (direction IN ('acquired', 'disposed')),
    how           text,
    mode          text,
    shares        bigint      NOT NULL CHECK (shares > 0),
    value_rs      numeric,
    before_shares bigint,
    before_pct    numeric,
    after_shares  bigint,
    after_pct     numeric,
    change_pct    numeric,
    trade_from    date,
    trade_to      date,
    intimated     date,
    filed         date        NOT NULL,
    checked       text        NOT NULL,
    feed_id       bigint      REFERENCES feed_items (id) ON DELETE SET NULL,
    doc_key       text        NOT NULL,
    row_no        integer     NOT NULL DEFAULT 0,
    sha           text,
    read_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, doc_key, row_no)
);
CREATE INDEX IF NOT EXISTS insider_trade_symbol_idx ON insider_trade (symbol, filed DESC, id DESC);
CREATE INDEX IF NOT EXISTS insider_trade_filed_idx ON insider_trade (filed DESC);

CREATE TABLE IF NOT EXISTS insider_read (
    feed_id     bigint      PRIMARY KEY REFERENCES feed_items (id) ON DELETE CASCADE,
    status      text        NOT NULL CHECK (status IN ('ok', 'none', 'not_form', 'no_text', 'failed')),
    form        text,
    rows        integer     NOT NULL DEFAULT 0,
    reason      text,
    tries       integer     NOT NULL DEFAULT 1,
    read_at     timestamptz NOT NULL DEFAULT now(),
    retry_after timestamptz
);
CREATE INDEX IF NOT EXISTS insider_read_retry_idx ON insider_read (retry_after) WHERE retry_after IS NOT NULL;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON insider_trade, insider_read TO finlit_api;
    END IF;
END $$;
