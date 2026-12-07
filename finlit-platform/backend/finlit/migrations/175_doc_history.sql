-- Task #560 (6 Dec 2026): FinLit AI's filing history. FinLit AI used to read only each company's newest results filing, presentation and transcript
-- (document_pages kept one document of each kind per company). Now the last 8 quarters of results filings, investor presentations and call
-- transcripts, plus annual reports and investor-day / analyst-meet decks, of the 500 largest companies are kept (finlit/dochistory.py).
--
-- doc_history is the index of those filings and the state of each read: one row per filing link, found in the filings FinLit already stores (the
-- Documents and News & filings feed, the market-wide weekly announcements of the provider's stored copy, the earnings-call list). The job reads
-- each 'pending' row once from the exchange archive, gently (one request at a time, off-peak, yielding to every other job), and keeps its text in
-- document_pages, where FinLit AI reads it by company and period. A filing the exchange does not give is tried again later (attempts, reason).
CREATE TABLE IF NOT EXISTS doc_history (
    link        text        PRIMARY KEY,
    symbol      text        NOT NULL,
    kind        text        NOT NULL,                     -- Results filing | Investor presentation | Call transcript | Annual report | Investor day
    title       text,
    filed       date        NOT NULL,
    fy          smallint    NOT NULL,                     -- the fiscal year the document is about (FY27 = April 2026 to March 2027 -> 2027)
    quarter     smallint    NOT NULL DEFAULT 0,           -- 1 to 4; 0 for an annual report
    source      text        NOT NULL,                     -- feed | provider-weekly | provider-transcripts | earnings-calls | nse
    state       text        NOT NULL DEFAULT 'pending',   -- pending | kept | letter | scan | failed | skipped
    attempts    smallint    NOT NULL DEFAULT 0,
    reason      text,
    pages       integer,
    chars       integer,
    found_at    timestamptz NOT NULL DEFAULT now(),
    tried_at    timestamptz,
    kept_at     timestamptz
);
CREATE INDEX IF NOT EXISTS doc_history_symbol ON doc_history (symbol, kind, fy DESC, quarter DESC);
CREATE INDEX IF NOT EXISTS doc_history_todo ON doc_history (state, filed DESC) WHERE state IN ('pending', 'failed');
-- FinLit AI lists a company's kept documents by date (all kinds), not only the newest of one kind
CREATE INDEX IF NOT EXISTS document_pages_symbol_filed ON document_pages (symbol, filed DESC);
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT ON doc_history TO finlit_api;
    END IF;
END
$$;
