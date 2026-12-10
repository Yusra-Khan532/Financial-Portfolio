-- Task #620 (the owner, 7 Dec 2026: "read this very deep ... understand deeply how its working" of Multibagg's "LLM articles from long documents",
-- and "what about multibagg next steps"): an article written ONCE for each kept company document, in fixed sections by the kind of document, every
-- point with the page it comes from and a word-for-word quote that was found on that page (ask/articles.py). FinLit AI reads the article of the
-- documents a question is about before their pages.
--
-- status: ok       - written and checked; `article` holds only points whose quote is on the cited page (a wrong page number is corrected to the
--                    page the quote is on; a point whose quote is on no page is dropped and counted in `checks`)
--         empty    - the document has no readable text (a scan): nothing to write, never tried again
--         failed   - the model's reply could not be used; tried again after a day, at most three times (`tries`)
-- A row goes when its document goes (document_pages is pruned after 400 days).
CREATE TABLE IF NOT EXISTS doc_articles (
    link        text        PRIMARY KEY REFERENCES document_pages(link) ON DELETE CASCADE,
    symbol      text        NOT NULL,
    kind        text        NOT NULL,
    filed       date,
    status      text        NOT NULL CHECK (status IN ('ok', 'empty', 'failed')),
    article     jsonb,
    checks      jsonb,
    model       text,
    prompt      text,                                   -- the prompt version that wrote it (a new version rewrites, newest documents first)
    cost_micro  bigint      NOT NULL DEFAULT 0,         -- US dollars x 1,000,000 for writing it
    tries       smallint    NOT NULL DEFAULT 1,
    made_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS doc_articles_symbol ON doc_articles (symbol, kind, filed DESC);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'finlit_api') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON doc_articles TO finlit_api;
    END IF;
END $$;
