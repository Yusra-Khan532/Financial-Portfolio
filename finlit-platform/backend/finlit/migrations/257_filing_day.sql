-- Task #768 (FinLit AI plan C2, filing-day updates): one row per new results filing, investor presentation or call transcript the evening job
-- `filing-day` (finlit/filingday.py) handled, with the time of each step, so the time from filing to update is measured per filing, not guessed.
--   link          the filing's exchange link (document_pages.link, doc_history.link)
--   filed_at      when the company filed it: the exchange's own stamp in an NSE archive file name (..._DDMMYYYYHHMMSS_..., IST), stored as a timestamp;
--                 NULL when the link carries none (BSE's archive)
--   seen_at       when FinLit first stored it (feed_items.created_at, the earliest row with this link)
--   kept_at       its pages kept (document_pages) and searchable by keyword (doc_passages are made in the same step)
--   meaning_at    its passages given their meaning (Perplexity's embeddings), when the key is set
--   article_at    its checked, page-cited article written (doc_articles)
--   changed_at    its line written in its industry's "What changed" (doc_change), with the doc ids in changed_docs
--   state         new | kept | letter | scan | failed | skipped (the read's outcome, as doc_history's) and reason
-- Nothing here holds member data and nothing is removed: a few hundred small rows a day in results season (about 60,000 a year, a few MB).
CREATE TABLE IF NOT EXISTS filing_day (
    link          text        PRIMARY KEY,
    symbol        text        NOT NULL,
    kind          text        NOT NULL,
    title         text,
    filed         date,
    fy            smallint,
    quarter       smallint,
    filed_at      timestamptz,
    seen_at       timestamptz NOT NULL,
    kept_at       timestamptz,
    meaning_at    timestamptz,
    article_at    timestamptz,
    changed_at    timestamptz,
    changed_docs  text[]      NOT NULL DEFAULT '{}',
    figures       boolean     NOT NULL DEFAULT false,      -- the What changed line carries FinLit's results figures for the filing's quarter
    state         text        NOT NULL DEFAULT 'new',
    reason        text,
    tries         smallint    NOT NULL DEFAULT 0,
    updated_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS filing_day_seen_idx ON filing_day (seen_at DESC);
CREATE INDEX IF NOT EXISTS filing_day_state_idx ON filing_day (state) WHERE state IN ('new', 'failed');

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON filing_day TO finlit_api;
    END IF;
END $$;
