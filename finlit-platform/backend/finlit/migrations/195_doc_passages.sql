-- Task #615 (the owner, 7 Dec 2026: "see as multibag has its proper strategies ... what about multibag strategies"): FinLit AI searches every company
-- document it keeps, by keywords and by meaning, and answers from the best pages, each cited. Multibagg answers from passages found across all of a
-- company's documents (dense and keyword search, fused); FinLit AI read at most three whole documents per question.
--
-- doc_passages: the pieces of every document in document_pages (8 quarters of results filings, presentations and transcripts, and the two newest
-- annual reports; task #560), one row per page or part of a long page, with:
--   tsv  - the words for keyword search (Postgres full text, made by the database from `text`), ready the moment the document is kept;
--   emb  - the meaning (Perplexity's contextual embedding, pplx-embed-v2-context-0.6b, 1,024 signed bytes), filled by the doc-index job; NULL until then.
-- A row goes when its document goes (document_pages is pruned after 400 days).
CREATE TABLE IF NOT EXISTS doc_passages (
    id        bigserial   PRIMARY KEY,
    link      text        NOT NULL REFERENCES document_pages(link) ON DELETE CASCADE,
    symbol    text        NOT NULL,
    kind      text        NOT NULL,
    filed     date,
    page      integer     NOT NULL,                 -- the page number in the document, from 1
    part      smallint    NOT NULL DEFAULT 0,       -- 0 for a whole page; 1, 2 ... for the parts of a long page
    text      text        NOT NULL,
    tsv       tsvector    GENERATED ALWAYS AS (to_tsvector('english', text)) STORED,
    emb       bytea,
    emb_model text,
    made_at   timestamptz NOT NULL DEFAULT now(),
    UNIQUE (link, page, part)
);
CREATE INDEX IF NOT EXISTS doc_passages_tsv ON doc_passages USING gin (tsv);
CREATE INDEX IF NOT EXISTS doc_passages_symbol ON doc_passages (symbol, kind, filed DESC);
CREATE INDEX IF NOT EXISTS doc_passages_pending ON doc_passages (id) WHERE emb IS NULL;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_passages TO finlit_api;
        GRANT USAGE, SELECT ON SEQUENCE doc_passages_id_seq TO finlit_api;
    END IF;
END $$;
