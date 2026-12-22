-- Task #839 (FinLit AI plan D3, the management promise tracker, finlit/ask/promises.py): each guidance or margin point of a checked call-transcript
-- article (doc_articles, task #620), read by rules as a claim (measure, range, period) and checked against what the company reported next (its
-- stored quarterly results). Rebuilt each night by the job "promise-tracker", one company at a time in one transaction; read by
-- GET /api/stocks/{symbol}/promises. Holds no member data: the same for every visitor.
CREATE TABLE IF NOT EXISTS promise_claims (
    id             bigserial   PRIMARY KEY,
    symbol         text        NOT NULL,
    link           text        NOT NULL,                 -- the transcript (document_pages.link)
    filed          date,                                 -- the transcript's filing date
    page           integer,                              -- the transcript page the point's quote is on
    point          text        NOT NULL,                 -- the article's point, in management's words
    quote          text        NOT NULL DEFAULT '',      -- its quote, as checked on the page
    section        text        NOT NULL,                 -- guidance | margins
    metric         text,                                 -- revenue_growth | opm | profit_growth | NULL (not measured by FinLit's figures)
    low            real,
    high           real,                                 -- NULL: no upper end ("at least")
    period         text,                                 -- FY27 | H2 FY27 | Q3 FY27 | NULL
    verdict        text        NOT NULL CHECK (verdict IN ('in line', 'above', 'below', 'not reported yet', 'not measured')),
    actual         real,
    actual_period  text,
    detail         text        NOT NULL DEFAULT '',
    rules          text        NOT NULL,
    checked_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS promise_claims_symbol ON promise_claims (symbol, filed DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON promise_claims TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE promise_claims_id_seq TO finlit_api;
    END IF;
END
$$;
